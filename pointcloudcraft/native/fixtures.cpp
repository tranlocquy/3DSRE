// Independent input shapes for command-line and Electron tests.
#include <BinTools.hxx>
#include <BRep_Builder.hxx>
#include <BRepBuilderAPI_MakeFace.hxx>
#include <BRepBuilderAPI_MakePolygon.hxx>
#include <BRepPrimAPI_MakeBox.hxx>
#include <BRepPrimAPI_MakeCylinder.hxx>
#include <BRepTools.hxx>
#include <TopoDS_Compound.hxx>
#include <TopoDS_Wire.hxx>
#include <gp_Pln.hxx>
#include <gp_Ax2.hxx>
#include <stdexcept>

static void save(const char* name, const TopoDS_Shape& shape) {
    if (!BinTools::Write(shape, name)) throw std::runtime_error(name);
}

int main() {
    auto box = BRepPrimAPI_MakeBox(20,10,5).Shape();
    save("block.bin", box);
    if (!BRepTools::Write(box, "block.brep")) return 1;
    save("tool.bin", BRepPrimAPI_MakeBox(gp_Pnt(10,0,0),20,10,5).Shape());
    save("bore.bin", BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(5,5,-1),gp_Dir(0,0,1)),2,7).Shape());
    save("plane.bin", BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0,0,0),gp_Dir(0,0,1)),0,20,0,10).Shape());
    TopoDS_Compound profiles;
    BRep_Builder builder;
    builder.MakeCompound(profiles);
    for (double z : {0.,5.}) {
        BRepBuilderAPI_MakePolygon rect;
        rect.Add(gp_Pnt(0,0,z)); rect.Add(gp_Pnt(20,0,z));
        rect.Add(gp_Pnt(20,10,z)); rect.Add(gp_Pnt(0,10,z));
        rect.Close();
        builder.Add(profiles,rect.Wire());
    }
    save("profiles.bin",profiles);
}
