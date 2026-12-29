// Reimplementation of the 3DSRE native helper's observable command protocol.
// Geometry algorithms are supplied by Open CASCADE. See PROTOCOL.md.
#include <BRepAlgoAPI_Common.hxx>
#include <BRepAlgoAPI_Cut.hxx>
#include <BRepAlgoAPI_Fuse.hxx>
#include <BRepBndLib.hxx>
#include <BRepCheck_Analyzer.hxx>
#include <BRepFilletAPI_MakeChamfer.hxx>
#include <BRepFilletAPI_MakeFillet.hxx>
#include <BRepGProp.hxx>
#include <BRepMesh_IncrementalMesh.hxx>
#include <BRepOffsetAPI_MakeOffsetShape.hxx>
#include <BRepOffsetAPI_MakeThickSolid.hxx>
#include <BRepOffsetAPI_ThruSections.hxx>
#include <BRepPrimAPI_MakeBox.hxx>
#include <BRepPrimAPI_MakeCylinder.hxx>
#include <BRepTools.hxx>
#include <BRep_Builder.hxx>
#include <BRep_Tool.hxx>
#include <BinTools.hxx>
#include <Bnd_Box.hxx>
#include <GProp_GProps.hxx>
#include <GeomAPI_ProjectPointOnCurve.hxx>
#include <OSD_Parallel.hxx>
#include <Poly_Triangulation.hxx>
#include <Standard_Version.hxx>
#include <TopExp.hxx>
#include <TopExp_Explorer.hxx>
#include <TopTools_IndexedDataMapOfShapeListOfShape.hxx>
#include <TopTools_MapOfShape.hxx>
#include <TopoDS.hxx>
#include <TopoDS_Face.hxx>
#include <TopoDS_Wire.hxx>

#include <chrono>
#include <cmath>
#include <cstring>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

namespace {
using Args = std::vector<std::string>;
using Clock = std::chrono::steady_clock;
struct Error {
    int code;
    std::string message;
};

long long elapsed(Clock::time_point start) {
    return std::llround(std::chrono::duration<double, std::milli>(Clock::now() - start).count());
}

double number(const std::string& token) {
    std::istringstream in(token);
    double value;
    if (!(in >> value) || !in.eof() || !std::isfinite(value))
        throw Error{2, "Parameter ungültig"};
    return value;
}

bool binary(const std::string& name) {
    return name.size() >= 4 && name.compare(name.size() - 4, 4, ".bin") == 0;
}

TopoDS_Shape readShape(const std::string& name) {
    TopoDS_Shape shape;
    BRep_Builder builder;
    std::ifstream file(name, std::ios::binary);
    if (!file) throw Error{4, "Form nicht lesbar: " + name};
    if (binary(name)) BinTools::Read(shape, file);
    else BRepTools::Read(shape, file, builder);
    if (shape.IsNull()) throw Error{4, "Form nicht lesbar: " + name};
    return shape;
}

void writeShape(const TopoDS_Shape& shape, const std::string& name) {
    if (shape.IsNull()) throw Error{3, "leeres Ergebnis"};
    // The bridge caches triangulations separately. Do not serialize stale
    // display meshes alongside the analytic geometry.
    const bool ok = binary(name)
        ? BinTools::Write(shape, name.c_str(), false, false, BinTools_FormatVersion_VERSION_4)
        : BRepTools::Write(shape, name.c_str(), false, false, TopTools_FormatVersion_VERSION_3);
    if (!ok) throw Error{4, "Form nicht schreibbar: " + name};
}

double volume(const TopoDS_Shape& shape) {
    GProp_GProps props;
    BRepGProp::VolumeProperties(shape, props);
    return props.Mass();
}

void result(const TopoDS_Shape& shape, Clock::time_point start, std::ostream& out) {
    const bool valid = BRepCheck_Analyzer(shape).IsValid();
    const double mass = volume(shape);
    out << "OK ms=" << elapsed(start) << " valid=" << valid
        << " vol=" << std::fixed << std::setprecision(6) << mass;
}

TopoDS_Shape booleanOp(const std::string& op, const TopoDS_Shape& base,
                       const TopTools_ListOfShape& tools, double fuzzy) {
    std::unique_ptr<BRepAlgoAPI_BooleanOperation> builder;
    if (op == "cut") builder = std::make_unique<BRepAlgoAPI_Cut>();
    else if (op == "union" || op == "fuse") builder = std::make_unique<BRepAlgoAPI_Fuse>();
    else if (op == "int" || op == "common") builder = std::make_unique<BRepAlgoAPI_Common>();
    else throw Error{2, "unbekannte Operation"};
    TopTools_ListOfShape arguments;
    arguments.Append(base);
    builder->SetArguments(arguments);
    builder->SetTools(tools);
    builder->SetRunParallel(true);
    builder->SetFuzzyValue(fuzzy);
    builder->Build();
    if (!builder->IsDone() || builder->HasErrors()) throw Error{3, "Boolesche Operation fehlgeschlagen"};
    return builder->Shape();
}

void selftest(std::ostream& out) {
    const auto box = BRepPrimAPI_MakeBox(100, 100, 100).Shape();
    TopTools_ListOfShape tools;
    tools.Append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(50,50,-1), gp::DZ()), 20, 102).Shape());
    const auto cut = booleanOp("cut", box, tools, 0);
    const double v = volume(cut);
    if (std::abs(v - (1e6 - std::acos(-1.) * 40000.)) > .001)
        throw Error{3, "Selbsttest: Volumen " + std::to_string(v)};
    out << "OK selftest vol=" << std::fixed << std::setprecision(3) << v;
}

// The desktop renderer consumes a little-endian stream of 32-bit words.
void word(std::ostream& file, uint32_t value) {
    const unsigned char bytes[] = {static_cast<unsigned char>(value),
        static_cast<unsigned char>(value >> 8), static_cast<unsigned char>(value >> 16),
        static_cast<unsigned char>(value >> 24)};
    file.write(reinterpret_cast<const char*>(bytes), 4);
}

void xyz(std::ostream& file, const gp_XYZ& v) {
    for (int k = 1; k <= 3; ++k) {
        const float coord = static_cast<float>(v.Coord(k));
        uint32_t bits;
        static_assert(sizeof(bits) == sizeof(coord));
        std::memcpy(&bits, &coord, sizeof(bits));
        word(file, bits);
    }
}

int count(const TopoDS_Shape& shape, TopAbs_ShapeEnum type) {
    int n = 0;
    for (TopExp_Explorer it(shape, type); it.More(); it.Next()) ++n;
    return n;
}

void mesh(const TopoDS_Shape& shape, const std::string& path, double linear,
          double angle, Clock::time_point start, std::ostream& out) {
    BRepMesh_IncrementalMesh mesher(shape, linear, false, angle, true);
    if (!mesher.IsDone()) throw Error{3, "Triangulierung fehlgeschlagen"};
    const auto faces = count(shape, TopAbs_FACE);
    size_t triangles = 0;
    std::ofstream file(path, std::ios::binary);
    if (!file) throw Error{4, "Form nicht schreibbar: " + path};
    word(file, faces);
    for (TopExp_Explorer it(shape, TopAbs_FACE); it.More(); it.Next()) {
        const auto& face = TopoDS::Face(it.Current());
        const bool reversed = face.Orientation() == TopAbs_REVERSED;
        TopLoc_Location loc;
        const auto& tri = BRep_Tool::Triangulation(face, loc);
        if (tri.IsNull()) {
            word(file, 0); word(file, 0);
            continue;
        }
        word(file, tri->NbNodes());
        word(file, tri->NbTriangles());
        triangles += tri->NbTriangles();
        tri->ComputeNormals();
        for (int i = 1; i <= tri->NbNodes(); ++i)
            xyz(file, tri->Node(i).Transformed(loc.Transformation()).XYZ());
        for (int i = 1; i <= tri->NbNodes(); ++i) {
            auto normal = tri->Normal(i).Transformed(loc.Transformation());
            if (reversed) normal.Reverse();
            xyz(file, normal.XYZ());
        }
        for (int i = 1; i <= tri->NbTriangles(); ++i) {
            int a, b, c;
            tri->Triangle(i).Get(a,b,c);
            if (reversed) std::swap(b,c);
            word(file, a - 1); word(file, b - 1); word(file, c - 1);
        }
    }
    file.close();
    if (!file) throw Error{4, "Form nicht schreibbar: " + path};
    out << "OK ms=" << elapsed(start) << " faces=" << faces << " tris=" << triangles;
}

TopoDS_Edge nearest(const TopTools_IndexedMapOfShape& edges, const TopTools_MapOfShape& used,
                    const gp_Pnt& p, double tolerance) {
    TopoDS_Edge best;
    for (int i = 1; i <= edges.Extent(); ++i) {
        const auto& edge = TopoDS::Edge(edges(i));
        if (used.Contains(edge) || BRep_Tool::Degenerated(edge)) continue;
        double first, last;
        auto curve = BRep_Tool::Curve(edge, first, last);
        if (curve.IsNull()) continue;
        const double mid = p.Distance(curve->Value((first + last) * .5));
        if (mid <= Precision::Confusion()) return edge;
        GeomAPI_ProjectPointOnCurve proj(p, curve, first, last);
        const auto d = proj.NbPoints() ? proj.LowerDistance() : mid;
        if (d <= tolerance) {
            tolerance = d;
            best = edge;
        }
    }
    return best;
}

TopoDS_Shape fillet(const TopoDS_Shape& shape, const std::string& filename, bool poly, int& n) {
    std::ifstream file(filename);
    if (!file) throw Error{2, "spec fehlt"};
    TopTools_IndexedMapOfShape edges;
    TopExp::MapShapes(shape, TopAbs_EDGE, edges);
    Bnd_Box bounds;
    BRepBndLib::Add(shape, bounds);
    const double tolerance = std::max(0.05, std::sqrt(bounds.SquareExtent()) * 0.002);
    TopTools_MapOfShape used;
    // Chamfer is a property of the whole operation, even if the C row
    // occurs after other rows. Delay builder selection until we know it.
    std::vector<std::string> rows;
    bool chamfer = false;
    for (std::string line; std::getline(file, line);) {
        const auto first = line.find_first_not_of(" \t\r");
        if (first == std::string::npos) continue;
        if (line[first] == 'C') chamfer = true;
        rows.push_back(std::move(line));
    }
    if (rows.empty()) throw Error{2, "keine Kanten"};
    std::unique_ptr<BRepFilletAPI_MakeFillet> round;
    std::unique_ptr<BRepFilletAPI_MakeChamfer> bevel;
    if (chamfer) bevel = std::make_unique<BRepFilletAPI_MakeChamfer>(shape);
    else round = std::make_unique<BRepFilletAPI_MakeFillet>(
        shape, poly ? ChFi3d_Polynomial : ChFi3d_Rational);
    for (const auto& line : rows) {
        std::istringstream in(line);
        char kind;
        in >> kind;
        double x, y, z, r1, r2;
        if (!(in >> x >> y >> z >> r1)) throw Error{2, "Verlauf ungültig"};
        auto edge = nearest(edges, used, gp_Pnt(x,y,z), tolerance);
        if (edge.IsNull()) throw Error{3, "Kante " + std::to_string(n) + " nicht gefunden"};
        used.Add(edge);
        if (chamfer) bevel->Add(r1, edge);
        else if (kind == 'V') {
            if (!(in >> r2)) throw Error{2, "Verlauf ungültig"};
            round->Add(r1, r2, edge);
        } else if (kind == 'L') {
            if (r1 < 2 || r1 > static_cast<double>(line.size()) || r1 != std::floor(r1))
                throw Error{2, "Verlauf ungültig"};
            TColgp_Array1OfPnt2d law(1, static_cast<int>(r1));
            for (int j = 1; j <= law.Upper(); ++j) {
                double t, radius;
                if (!(in >> t >> radius)) throw Error{2, "Verlauf ungültig"};
                law.SetValue(j, gp_Pnt2d(t, radius));
            }
            round->Add(law, edge);
        } else if (kind == 'F') round->Add(r1, edge);
        else throw Error{2, "Verlauf ungültig"};
        ++n;
    }
    if (chamfer) {
        bevel->Build();
        if (!bevel->IsDone()) throw Error{3, "Fase nicht möglich"};
        return bevel->Shape();
    }
    round->Build();
    if (!round->IsDone()) throw Error{3, "Verrundung nicht möglich (" +
        std::to_string(round->NbFaultyContours()) + " Fehlstellen)"};
    return round->Shape();
}

// The renderer operates on the first shell (or, failing that, the first
// face) of a compound. Preserve complete solids for the offset command.
TopoDS_Shape surface(const TopoDS_Shape& shape) {
    if (shape.ShapeType() != TopAbs_SOLID) {
        for (const auto type : {TopAbs_SHELL, TopAbs_FACE}) {
            TopExp_Explorer it(shape, type);
            if (it.More()) return it.Current();
        }
    }
    return shape;
}

TopoDS_Shape offset(const TopoDS_Shape& shape, double distance) {
    BRepOffsetAPI_MakeOffsetShape builder;
    builder.PerformBySimple(shape, distance);
    builder.Build();
    if (!builder.IsDone()) throw Error{3, "Versatz fehlgeschlagen"};
    return builder.Shape();
}

TopoDS_Shape thickSolid(const TopoDS_Shape& shape, double distance) {
    BRepOffsetAPI_MakeThickSolid builder;
    builder.MakeThickSolidBySimple(shape, distance);
    builder.Build();
    if (!builder.IsDone()) throw Error{3, "Verdicken fehlgeschlagen"};
    auto solid = builder.Shape();
    if (volume(solid) < 0) solid.Reverse();
    return solid;
}

TopoDS_Shape thicken(const TopoDS_Shape& shape, double distance, const std::string& side) {
    if (shape.ShapeType() == TopAbs_SOLID) throw Error{3, "schon geschlossen"};
    if (side != "both") return thickSolid(shape, side == "in" ? -distance : distance);
    // A single span avoids splitting side faces at the source surface.
    try {
        auto solid = thickSolid(offset(shape, distance * .5), -distance);
        if (volume(solid) > 0) return solid;
    } catch (const Standard_Failure&) {
        // If the intermediate offset fails, build the halves independently.
    } catch (const Error&) {}
    auto outer = thickSolid(shape, distance * .5);
    auto inner = thickSolid(shape, -distance * .5);
    BRepAlgoAPI_Fuse fuse(outer, inner);
    if (!fuse.IsDone()) throw Error{3, "Verdicken fehlgeschlagen"};
    return fuse.Shape();
}

int freeEdges(const TopoDS_Shape& shape) {
    TopTools_IndexedDataMapOfShapeListOfShape links;
    TopExp::MapShapesAndAncestors(shape, TopAbs_EDGE, TopAbs_FACE, links);
    int n = 0;
    for (int i = 1; i <= links.Extent(); ++i) {
        const auto& edge = TopoDS::Edge(links.FindKey(i));
        if (links(i).Extent() == 1 && !BRep_Tool::Degenerated(edge)
            && !BRep_Tool::IsClosed(edge, TopoDS::Face(links(i).First()))) ++n;
    }
    return n;
}

void dispatch(const Args& args, std::ostream& out) {
    const auto start = Clock::now();
    auto require = [&](size_t n) {
        if (args.size() < n) throw Error{2, "Parameter fehlen"};
    };
    if (args.empty()) throw Error{2, "kein Befehl"};
    const auto& cmd = args[0];
    if (cmd == "serve") throw Error{2, "verschachtelt"};
    if (cmd == "ping") {
        out << "OK version=" OCC_VERSION_COMPLETE " threads=" << OSD_Parallel::NbLogicalProcessors();
    } else if (cmd == "selftest") selftest(out);
    else if (cmd == "bool") {
        require(6);
        auto base = readShape(args[4]);
        TopTools_ListOfShape tools;
        for (size_t i = 5; i < args.size(); ++i) tools.Append(readShape(args[i]));
        auto shape = booleanOp(args[1], base, tools, number(args[3]));
        writeShape(shape, args[2]);
        result(shape, start, out);
    } else if (cmd == "mesh") {
        require(5);
        mesh(readShape(args[1]), args[2], number(args[3]), number(args[4]), start, out);
    } else if (cmd == "vol") {
        require(2);
        auto shape = readShape(args[1]);
        result(shape, start, out);
        out << " solids=" << count(shape, TopAbs_SOLID) << " faces=" << count(shape, TopAbs_FACE)
            << " free=" << freeEdges(shape);
    } else if (cmd == "offset") {
        require(4);
        writeShape(offset(surface(readShape(args[1])), number(args[3])), args[2]);
        out << "OK ms=" << elapsed(start);
    } else if (cmd == "fillet" || cmd == "thick" || cmd == "loft") {
        require(5);
        auto input = readShape(args[1]);
        TopoDS_Shape shape;
        int n = 0;
        if (cmd == "fillet") shape = fillet(input, args[3], args[4] == "poly", n);
        else if (cmd == "thick") shape = thicken(surface(input), number(args[3]), args[4]);
        else {
            if (count(input, TopAbs_WIRE) < 2) throw Error{3, "Zu wenige Profile"};
            BRepOffsetAPI_ThruSections loft(number(args[3]) != 0, number(args[4]) != 0, 1e-6);
            loft.CheckCompatibility(false);
            for (TopExp_Explorer it(input, TopAbs_WIRE); it.More(); it.Next())
                loft.AddWire(TopoDS::Wire(it.Current()));
            loft.Build();
            if (!loft.IsDone()) throw Error{3, "Loft fehlgeschlagen"};
            shape = loft.Shape();
        }
        writeShape(shape, args[2]);
        result(shape, start, out);
        if (n) out << " edges=" << n;
    } else throw Error{2, "unbekannter Befehl"};
}

int run(const Args& args, std::ostream& protocol) {
    try {
        std::ostringstream out;
        dispatch(args, out);
        protocol << out.str() << std::endl;
        return 0;
    } catch (const Error& e) {
        protocol << "ERR " << e.message << std::endl;
        return e.code;
    } catch (const Standard_Failure& e) {
        const char* reason = e.GetMessageString();
        protocol << "ERR OCC: " << (reason ? reason : "Standard_Failure") << std::endl;
    } catch (const std::exception& e) {
        protocol << "ERR " << e.what() << std::endl;
    }
    return 4;
}
} // namespace

int main(int argc, char** argv) {
    OSD_Parallel::SetUseOcctThreads(true);
    // Some OCCT readers print diagnostics on stdout. The renderer expects
    // exactly one line per request, so separate its replies from diagnostics.
    std::ostream protocol(std::cout.rdbuf());
    std::cout.rdbuf(std::cerr.rdbuf());
    if (argc < 2 || std::string(argv[1]) != "serve") return run(Args(argv+1, argv+argc), protocol);
    protocol << "OK ready" << std::endl;
    for (std::string line; std::getline(std::cin, line);) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        if (line == "quit") break;
        std::istringstream in(line);
        Args args;
        for (std::string arg; std::getline(in, arg, '\t');) args.push_back(arg);
        run(args, protocol);
    }
}
