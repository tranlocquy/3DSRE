"""Stage the opencascade.js 2.0.0-beta.cf920ba build outside Docker."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / ".local/wasm-full"
UPSTREAM = ROOT / ".local/wasm-source"
GEN = UPSTREAM / "opencascade-full/src"
OCCT = STAGE / "occt"
# From the donalffons/opencascade.js:2.0.0-beta.cf920ba image manifest
# sha256:3c2c5d6b6f2f851fab8938c6aadc579dc8f047b8c0cde912c9dfd46137e44c43.
# Fetch only the source-bearing layers, never run this image or use its objects.
LAYERS = {
    "rapidjson": "86fadeaffdddaa0a6175f66ecc4e42b8f68c377089ed457c48bf39b8ca4612ef",
    "freetype": "a67b3da532b17318b23e4510c94258ece20b90112ffd12dab55121bf8378aa55",
    "bindings": "d7077b096414875f0d06c1bd5448fb4adf0cd6b2fbf944ffa8c4e41d3699ddb7",
}


def archive(name):
    path = STAGE / (name + ".tgz")
    if not path.exists():
        repo = "donalffons/opencascade.js"
        auth = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:"
        with urllib.request.urlopen(auth + repo + ":pull", timeout=90) as response:
            token = json.load(response)["token"]
        req = urllib.request.Request(
            f"https://registry-1.docker.io/v2/{repo}/blobs/sha256:{LAYERS[name]}",
            headers={"Authorization": "Bearer " + token})
        with tempfile.TemporaryDirectory(dir=STAGE) as tmp:
            part = Path(tmp) / path.name
            with urllib.request.urlopen(req, timeout=120) as response, part.open("wb") as output:
                shutil.copyfileobj(response, output, 1024 * 1024)
            verify(part, LAYERS[name])
            part.rename(path)
    else:
        verify(path, LAYERS[name])
    return path


def verify(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"Unexpected SHA-256 for {path}")


def write(path, text):
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def headers(name):
    if (STAGE / name).exists():
        return
    with tempfile.TemporaryDirectory(dir=STAGE) as tmp, tarfile.open(archive(name)) as layer:
        for entry in layer:
            if not entry.isfile() or ".." in Path(entry.name).parts:
                continue
            if not entry.name.startswith((name + "/include/", name + "/docs/", name + "/license",
                                          name + "/LICENSE", name + "/COPYING", name + "/README")):
                continue
            path = Path(tmp) / entry.name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(layer.extractfile(entry).read())
        (Path(tmp) / name).rename(STAGE / name)


def prepare_core():
    if not OCCT.exists():
        # Preserve the pristine OCCT download beside the separately patched tree.
        with tempfile.TemporaryDirectory(dir=STAGE) as tmp:
            tree = Path(tmp) / "occt"
            tree.mkdir()
            subprocess.run(["tar", "-xzf", UPSTREAM / "full-occt.tar.gz", "--strip-components=1",
                            "-C", tree], check=True)
            for patch in sorted((GEN / "patches").glob("*.patch")):
                data = re.sub(rb"/occt/(original/)?occt-fecb042/", b"", patch.read_bytes())
                subprocess.run(["patch", "-p0"], cwd=tree, input=data, check=True)
            tree.rename(OCCT)
    for name in ("rapidjson", "freetype"):
        headers(name)
    sys.path.insert(0, str(GEN))
    from filter.filterPackages import filterPackages
    from filter.filterSourceFiles import filterSourceFile

    include = STAGE / "include"
    include.mkdir(exist_ok=True)
    modules = {}
    for packages in sorted((OCCT / "src").glob("*/PACKAGES")):
        for package in packages.read_text().splitlines():
            modules[package.strip()] = packages.parent.name
    sources = []
    for folder in sorted((OCCT / "src").iterdir()):
        if not folder.is_dir():
            continue
        enabled = filterPackages(folder.name) and filterPackages(modules.get(folder.name, ""))
        for file in sorted(folder.iterdir()):
            if not file.is_file():
                continue
            if filterSourceFile(str(file)):
                if enabled:
                    sources.append(str(file.relative_to(STAGE)))
            elif file.suffix and not (include / file.name).exists():
                (include / file.name).symlink_to(Path("..") / file.relative_to(STAGE))
    write(STAGE / "core.hxx", "".join(f"#include <{h}.hxx>\n" for h in
        ["Standard", "Standard_Type", "gp_Pnt", "gp_Dir", "TopoDS_Shape"]))
    return """cmake_minimum_required(VERSION 3.15)
project(FullOCCT)
set(CMAKE_CXX_STANDARD 17)
include_directories(include rapidjson/include freetype/include/freetype freetype/include)
add_compile_options(-frtti -w)
add_compile_definitions(IGNORE_NO_ATOMICS=1 OCCT_NO_PLUGINS HAVE_RAPIDJSON)
add_library(occt STATIC
""" + "\n".join(sources) + """
)
target_precompile_headers(occt PRIVATE "$<$<COMPILE_LANGUAGE:CXX>:${CMAKE_CURRENT_SOURCE_DIR}/core.hxx>")
"""


def freetype_sources():
    # Match the FreeType headers used by the 2021 build. Compile FT from the
    # same source revision instead of fetching the current Emscripten port.
    target = STAGE / "ft-source"
    if target.exists():
        return
    with tempfile.TemporaryDirectory(dir=STAGE) as tmp, tarfile.open(archive("freetype")) as layer:
        for entry in layer:
            path = Path(entry.name)
            if (not entry.isfile() or path.parts[0] != "freetype" or
                    ".." in path.parts or ".git" in path.parts):
                continue
            file = Path(tmp) / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(layer.extractfile(entry).read())
        (Path(tmp) / "freetype").rename(target)


def extract_bindings():
    bindings = STAGE / "bindings"
    if bindings.exists():
        return
    with tempfile.TemporaryDirectory(dir=STAGE) as tmp, tarfile.open(archive("bindings"), "r:gz") as layer:
        common = None
        staged = Path(tmp) / "bindings"
        staged.mkdir()
        for entry in layer:
            if not entry.isfile() or not entry.name.startswith("opencascade.js/build/bindings/"):
                continue
            if not entry.name.endswith(".cpp"):
                continue
            path = staged / Path(entry.name).name
            payload = layer.extractfile(entry).read()
            if common is None:
                end = payload.index(b"#include <functional>") + len(b"#include <functional>")
                common = payload[:end]
                (staged / "prefix.hxx").write_bytes(common + b"\n")
            if not payload.startswith(common) or path.exists():
                raise ValueError(f"Unexpected binding layout in {entry.name}")
            path.write_bytes(payload[len(common):])
        staged.rename(bindings)


def prepare_bindings():
    extract_bindings()
    freetype_sources()
    source = STAGE / "bindings"
    files = sorted(source.glob("*.cpp"))
    if len(files) != 8573:
        raise ValueError(f"Expected 8573 generated binding files, found {len(files)}")
    # The generator repeated the same includes and two helper templates in
    # every file. Compile this prefix once and batch the short registrations.
    prelude = files[0].read_text().split("EMSCRIPTEN_BINDINGS(")[0]
    # OCCT 7.5 leaks a CONSTRUCTOR macro which conflicts with newer Embind.
    includes = (source / "prefix.hxx").read_text().replace(
        "#include <emscripten/bind.h>", "#undef CONSTRUCTOR\n#include <emscripten/bind.h>")
    write(STAGE / "bindings.hxx", includes + prelude)
    units = STAGE / "groups"
    units.mkdir(exist_ok=True)
    outputs = []
    batch = 24
    for i in range(0, len(files), batch):
        group = []
        for file in files[i:i+batch]:
            body = file.read_text()
            if not body.startswith(prelude):
                raise ValueError(f"Unexpected helper preamble in {file.name}")
            group.append(f'#line {prelude.count(chr(10))+2} "bindings/{file.name}"\n')
            group.append(body[len(prelude):] + "\n")
        dest = units / f"group{i//batch:04}.cpp"
        write(dest, "".join(group))
        outputs.append(str(dest.relative_to(STAGE)))
    return """
set(CMAKE_POLICY_VERSION_MINIMUM 3.5)
foreach(dep IN ITEMS ZLIB BZIP2 PNG HARFBUZZ BROTLI)
    set(FT_DISABLE_${dep} ON CACHE BOOL "")
endforeach()
add_subdirectory(ft-source EXCLUDE_FROM_ALL)
target_compile_definitions(freetype PRIVATE HAVE_UNISTD_H HAVE_FCNTL_H)
add_executable(opencascade.full
""" + "\n".join(outputs) + """
)
target_precompile_headers(opencascade.full PRIVATE bindings.hxx)
target_link_libraries(opencascade.full PRIVATE occt freetype)
target_link_options(opencascade.full PRIVATE --bind --no-entry
    -sEXPORT_ES6 -sUSE_ES6_IMPORT_META=0 -sMODULARIZE -sEXPORT_NAME=Module
    -sENVIRONMENT=web,worker -sEXPORTED_RUNTIME_METHODS=FS
    -sINITIAL_MEMORY=100MB -sMAXIMUM_MEMORY=4GB -sSTACK_SIZE=5242880
    -sALLOW_MEMORY_GROWTH)
"""


if __name__ == "__main__":
    STAGE.mkdir(parents=True, exist_ok=True)
    cmake = prepare_core()
    if sys.argv[1:] != ["core"]:
        cmake += prepare_bindings()
    write(STAGE / "CMakeLists.txt", cmake)
