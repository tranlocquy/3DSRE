"""Prepare a local CMake build of OpenCascade.js and the Replicad binding set."""
from pathlib import Path
import subprocess
import sys
from textwrap import dedent

from bindings import CONFIG, WRAPPERS, get_sources
from upstream import WORK

OCCT = WORK / "replicad-occt"
GENERATOR = WORK / "opencascade.js/src"
STAGE = WORK / "replicad-build"
sys.path.insert(0, str(GENERATOR))
from filter.filterPackages import filterPackages
from filter.filterSourceFiles import filterSourceFile


def write(filename, text):
    dest = STAGE / filename
    if not dest.exists() or dest.read_text() != text:
        dest.write_text(text)


def prepare_occt():
    include = STAGE / "include"
    include.mkdir(parents=True, exist_ok=True)
    for patch in sorted((GENERATOR / "patches").glob("*.patch")):
        stamp = OCCT / ("." + patch.name)
        if not stamp.exists():
            subprocess.run(["patch", "-p2", "-d", str(OCCT)], input=patch.read_bytes(), check=True)
            stamp.touch()
    if not (include / "rapidjson").exists():
        (include / "rapidjson").symlink_to(WORK / "rapidjson/include/rapidjson")

    # Reuse the build generator's package and file selection without absolute Docker paths.
    modules = {}
    for f in sorted((OCCT / "src").glob("*/PACKAGES")):
        for package in f.read_text().splitlines():
            modules[package.strip()] = f.parent.name
    sources = []
    for folder in sorted((OCCT / "src").iterdir()):
        if not folder.is_dir():
            continue
        enabled = filterPackages(folder.name) and filterPackages(modules.get(folder.name, ""))
        for f in sorted(folder.iterdir()):
            if not f.is_file():
                continue
            if filterSourceFile(str(f)):
                if enabled:
                    sources.append("../replicad-occt/src/" + folder.name + "/" + f.name)
            elif f.suffix and not (include / f.name).exists():
                (include / f.name).symlink_to(f)
    headers = ("Standard", "Standard_Type", "gp_Pnt", "gp_Dir", "TopoDS_Shape")
    write("pch.hxx", "".join(f"#include <{hdr}.hxx>\n" for hdr in headers))
    return sources


def prepare_bindings():
    # The generated files share 7,711 OCCT includes. Precompile that prefix once.
    files = get_sources(STAGE / "bindings")
    prefix = files[0].read_text().split("#include <functional>")[0] + "#include <functional>"
    # IntCurve_IntConicConic.lxx leaks CONSTRUCTOR into the Emscripten 3.1.74 enum.
    write("bind-pch.hxx", prefix.replace("#include <emscripten/bind.h>",
                                        "#undef CONSTRUCTOR\n#include <emscripten/bind.h>") + "\n")
    (STAGE / "generated").mkdir(exist_ok=True)
    for f in files:
        text = f.read_text()
        if not text.startswith(prefix):
            raise ValueError(f"Unexpected binding prologue in {f}")
        write("generated/" + f.name, text[len(prefix):])

    # These two custom wrappers are supplied directly by Replicad, outside the image.
    wrappers = dedent(CONFIG.read_text().split("additionalCppCode: |\n")[1])
    for name in WRAPPERS:
        wrappers += f"""
EMSCRIPTEN_BINDINGS({name}) {{
    class_<{name}>("{name}")
        .class_function("Read", &{name}::Read)
        .class_function("Write", &{name}::Write);
}}
"""
    write("generated/wrappers.cpp", wrappers)
    return ["generated/" + f.name for f in files] + ["generated/wrappers.cpp"]


if __name__ == "__main__":
    occt = prepare_occt()
    bindings = prepare_bindings()
    cmake = Path(__file__).with_name("replicad.cmake").read_text()
    cmake = cmake.replace("@OCCT@", "\n".join(occt)).replace("@BINDINGS@", "\n".join(bindings))
    write("CMakeLists.txt", cmake)
    print(f"{len(occt)} OCCT files, {len(bindings) - 1} binding files and {len(WRAPPERS)} wrappers")
