"""Prepare a WASI-only version of the pinned QuadriFlow sources."""
from pathlib import Path
import re

local = Path(__file__).resolve().parent.parent / ".local/quadriflow"
src = local / "QuadriFlow/src"
out = local / "src"
out.mkdir(exist_ok=True)


def body(s, start):
    """Locate a simple block delimited by braces in the pinned sources."""
    op = s.index("{", s.index(start))
    depth = 1
    for end in range(op + 1, len(s)):
        if s[end] == "{":
            depth += 1
        if s[end] == "}":
            depth -= 1
        if depth == 0:
            return op, end
    raise ValueError(start)


def write(name, text):
    dest = out / name
    if not dest.exists() or dest.read_text() != text:
        dest.write_text(text)


def parallel_loops(text, name):
    """Adapt independent OpenMP ranges in this revision to a WASI pool."""
    pragma = "#ifdef WITH_OMP\n#pragma omp parallel for\n#endif\n"
    pattern = re.compile(re.escape(pragma) +
        r"(\s*)for \(int (\w+) = 0; \2 < (.+?); \+\+\2\) \{")
    changes = []
    for match in pattern.finditer(text):
        indent, var, count = match.groups()
        # These loops write shared nonManifold flags or access mutable maps.
        if (name == "dedge.cpp" and var == "f") or count in {"O_compact.size()", "num"}:
            continue
        pos = match.end() - 1
        _, b = body(text[pos:], "{")
        inner = text[pos:pos + b + 1]
        if name in {"dedge.cpp", "adjacent-matrix.cpp", "parametrizer-mesh.cpp"}:
            # Here every continue in the pinned loop targets the outer loop.
            inner = inner.replace("continue;", "return;")
        replacement = f"{indent}qf_parallel({count}, [&](int {var}) {inner});"
        changes.append((match.start(), pos + b + 1, replacement))
    for start, end, replacement in reversed(changes):
        text = text[:start] + replacement + text[end:]
    return '#include "parallel.hpp"\n' + text.replace(pragma, "") if changes else text


for path in src.glob("*.*pp"):
    name = path.name
    if name in ("post-solver.cpp", "loader.cpp"):
        continue
    s = path.read_text()
    if name == "main.cpp":
        # Preserve the upstream algorithm, excluding CLI arguments, disk I/O and timing.
        s = s[s.index("    field.Initialize(faces);"):s.index("    if (output_obj.size()")]
        s = re.sub(r"^ *(?:printf\(|t[12] = ).*\n", "", s, flags=re.M)
        write("pipeline.inc", s)
        continue
    if name == "flow.hpp":
        s = s[:s.index("#include <boost")] + s[s.index("using namespace Eigen;"):]
        s = s[:s.index("class Boykov")] + s[s.index("class ECMaxFlowHelper"):]
    if name == "optimizer.cpp":
        a = s.index("            std::unique_ptr<MaxFlowHelper>")
        b = s.index("            solver->resize", a)
        s = s[:a] + """            std::unique_ptr<MaxFlowHelper> solver;
            bool force_bk = use_minimum_cost_flow && level == mRes.mToUpperEdges.size();
            if (!force_bk && supply < 20)
                solver = std::make_unique<ECMaxFlowHelper>();
            else
                solver = std::make_unique<BKMaxFlowHelper>();
""" + s[b:]
        s = '#include "bk.hpp"\n' + s
    if name == "parametrizer-mesh.cpp":
        a = s.index("void Parametrizer::Load(")
        b = s.index("void Parametrizer::Initialize(")
        s = s[:a] + s[b:]
    if name == "dedge.cpp":
        s = re.sub(r'throw std::runtime_error\(\s*"Mesh data .*?"\);', '__builtin_trap();', s)
    if name == "localsat.cpp":
        a, b = body(s, "SolverStatus RunCNF(")
        s = s[:a + 1] + "\n    return SolverStatus::Timeout;\n" + s[b:]
    if name == "hierarchy.cpp":
        a, b = body(s, "int Hierarchy::FixFlipSat(")
        s = s[:a + 1] + "\n    return 0;  // External MiniSAT unavailable.\n" + s[b:]
    if name == "subdivide.cpp":
        s = s.replace("while (rshift90(D01, orient) != Ds10) orient += 1;",
                      "while (rshift90(D01, orient) != Ds10) "
                      "if (++orient == 4) __builtin_trap();")
    if name in {"dedge.cpp", "adjacent-matrix.cpp", "parametrizer-mesh.cpp"}:
        # A vertex ring cannot traverse more half-edges than exist.
        limit = len(s)
        if name == "parametrizer-mesh.cpp":
            limit = s.index("\n}", s.index("void Parametrizer::ComputeVertexArea()"))
        matches = list(re.finditer(r"^([ \t]*)do \{", s[:limit], flags=re.M))
        for i, match in reversed(list(enumerate(matches))):
            indent = match.group(1)
            guard = (f"{indent}int steps{i} = E2E.size();\n"
                     f"{indent}do {{\n{indent}    if (--steps{i} < 0) __builtin_trap();")
            s = s[:match.start()] + guard + s[match.end():]
    write(name, parallel_loops(s, name))
