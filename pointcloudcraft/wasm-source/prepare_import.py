"""Use the original target and module list, with a common include dir and precompiled headers."""
from pathlib import Path
import re

src = Path("occt-import-js")
stage = Path("ci")
inc = stage / "include"
inc.mkdir(parents=True, exist_ok=True)
for name in ("occt", "occt-import-js"):
    if not (stage / name).exists():
        (stage / name).symlink_to((src / name).resolve())
cmake = (src / "CMakeLists.txt").read_text()
for module in re.findall(r"^AddOcctModule \((\w+)\)", cmake, re.M):
    for hdr in (src / "occt/src" / module).glob("*"):
        link = inc / hdr.name
        if hdr.suffix not in (".c", ".cxx", ".cpp", ".cc") and not link.exists():
            link.symlink_to(hdr.resolve())
cmake = cmake.replace('PUBLIC\t${OcctIncludeDirs}', 'PUBLIC include')
# The uint64_t HashCode overload must be visible before OCCT instantiates its default hasher.
cmake += """
target_precompile_headers(OcctImportJS PRIVATE "$<$<COMPILE_LANGUAGE:CXX>:${CMAKE_CURRENT_SOURCE_DIR}/pch.hxx>")
set_source_files_properties(occt/src/BinTools/BinTools_ShapeReader.cxx PROPERTIES SKIP_PRECOMPILE_HEADERS ON)
"""
headers = ("Standard", "Standard_Type", "gp_Pnt", "gp_Dir", "TopoDS_Shape")
pch = "".join(f"#include <{hdr}.hxx>\n" for hdr in headers)
for file, text in [(stage / "CMakeLists.txt", cmake), (stage / "pch.hxx", pch)]:
    if not file.exists() or file.read_text() != text:
        file.write_text(text)
