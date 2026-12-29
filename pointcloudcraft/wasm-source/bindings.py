"""Extract only the requested generated C++ sources from OpenCascade.js' public build layer."""
from pathlib import Path
import json
import re
import shutil
import tarfile
import tempfile
from urllib.request import Request, urlopen
from upstream import WORK, digest

REPO = "donalffons/opencascade.js"
# 2.0.0-beta.b5ff984, manifest sha256:3069f4c2e3ab62bb82d81843bad2c0f8552ee92373208f8f655ef9bf71c0524d
LAYER = "718ff4f930184ca70a0e8d199eb001dc4a95b43a52724734a280de1e1b1b6a41"
CONFIG = WORK / "replicad/packages/replicad-opencascadejs/build-config/custom_build_single.yml"
WRAPPERS = ("BRepToolsWrapper", "GeomToolsWrapper")


def get_layer():
    archive = WORK / "bindings-layer.tgz"
    if archive.exists():
        if digest(archive) != LAYER:
            raise ValueError(f"Unexpected SHA256 for {archive}")
        return archive
    print("Retrieving the pinned OpenCascade.js bindings layer (817 MB)", flush=True)
    with urlopen(f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{REPO}:pull",
                 timeout=60) as data:
        token = json.load(data)["token"]
    req = Request(f"https://registry-1.docker.io/v2/{REPO}/blobs/sha256:{LAYER}")
    req.add_unredirected_header("Authorization", "Bearer " + token)
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        name = Path(temp) / archive.name
        with urlopen(req, timeout=120) as stream, name.open("wb") as out:
            shutil.copyfileobj(stream, out, length=1024 * 1024)
        if digest(name) != LAYER:
            raise ValueError("OpenCascade.js layer verification failed")
        name.rename(archive)
    return archive


def get_sources(destination):
    destination.mkdir(parents=True, exist_ok=True)
    wanted = set(re.findall(r"^  - symbol: (\w+)\s*$", CONFIG.read_text(), re.M)) - set(WRAPPERS)
    if not wanted:
        raise ValueError("No bindings found in Replicad YAML")
    sources = sorted(destination / (symbol + ".cpp") for symbol in wanted)
    missing = {file.stem for file in sources if not file.exists()}
    if missing:
        print(f"Extracting {len(missing)} selected C++ sources", flush=True)
        with tarfile.open(get_layer(), "r|gz", bufsize=1024 * 1024) as layer:
            for member in layer:
                if not member.isfile() or not member.name.startswith("opencascade.js/build/bindings/"):
                    continue
                path = Path(member.name)
                if path.suffix != ".cpp" or path.stem not in missing:
                    continue
                (destination / path.name).write_bytes(layer.extractfile(member).read())
                missing.remove(path.stem)
                if not missing:
                    break
    if missing:
        raise ValueError(f"Missing binding sources for {sorted(missing)}")
    return sources
