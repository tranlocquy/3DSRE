#!/usr/bin/env python3
"""Fetch pinned upstream CAD source archives and compare npm distributions to local assets."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".local" / "wasm-source"
VENDOR = ROOT / ".local/src/web/vendor/cdn.jsdelivr.net/npm"

# Source archives use commit IDs rather than movable branch or Docker tags.
SOURCES = {
    "import": [
        ("occt-import-js", "kovacsv/occt-import-js", "c2148e54b456b571238d35cac037d304053d64b2",
         "2bd3799b2ac56cbf3f0df6300a51c8890e137bd001462702b356f621e33ff192"),
        ("import-occt", "Open-Cascade-SAS/OCCT", "d2abb6d844231cb8f29be6894440874a4700e4a5",
         "2715d89a1bc44dfd34dab88f729c445ea93f6b57d6539b0c89614a80ae144a6c"),
    ],
    "full": [
        ("opencascade-full", "donalffons/opencascade.js", "7e765f945dc9edbd17afec82464bfd3c3eb3e6ad",
         "efb21f8faae9368156ee90cd659509315e27879fbeb36ed166f8750926990a92"),
        ("full-occt", "Open-Cascade-SAS/OCCT", "fecb042498514186bd37fa621cdcf09eb61899a3",
         "1c93a10ef7f40bc1099b388f568dd5f523dda686384a6db8f226defebf4c8cfe"),
    ],
    "replicad": [
        ("rapidjson", "Tencent/rapidjson", "083f359f5c36198accc2b9360ce1e32a333231d9",
         "8862445fde95d39a5c194cf60bcac661f93713dba8f3f66af62c73c472d71b19"),
        ("replicad", "sgenoud/replicad", "24b0570eda7090dd06f76a8083979647be62010e",
         "c1777eb56f8c38fcd456d050f433131ab993a8856410158c5a1b32f9ac3e0af6"),
        ("opencascade.js", "donalffons/opencascade.js", "15445938357138fd30f07a126a9bd874054af7d8",
         "441476d2fd26b79b38dd9aa38177bb809047d76a0ce94bd63ae2e55e85edbc15"),
        ("replicad-occt", "Open-Cascade-SAS/OCCT", "bb368e271e24f63078129283148ce83db6b9670a",
         "fabda9f139f2c09e675d5b9717110175b0ad5d9fb09187e3d56687220d2687e6"),
    ],
}
PACKAGES = {
    "import": ("occt-import-js", "0.0.23", "dist/occt-import-js",
               "eaab9ca7bf02799360d8fc70468dc8bf78eb2073c3fafb1ff982006e558fc1f3"),
    "full": ("opencascade.js", "2.0.0-beta.cf920ba", "dist/opencascade.full",
             "7fd0a248b06fda40bf4bd3b75bcccd36b924844754cedbe7be44b79ce96d38ce"),
    "replicad": ("replicad-opencascadejs", "0.20.2", "src/replicad_single",
                 "9f3956c7838151ac47300a6386551e5168eb13345ff01d206727c009e98c61b9"),
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download(filename, url, expected):
    path = WORK / filename
    if path.exists():
        if digest(path) != expected:
            raise ValueError(f"Unexpected SHA256 for {path}")
        return path
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        part = Path(tmp) / filename
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(part), url], check=True)
        if digest(part) != expected:
            raise ValueError(f"Unexpected SHA256 for {url}")
        part.rename(path)
    return path


def sources(group):
    for name, repo, revision, sha in SOURCES[group]:
        print(f"{repo} @ {revision}", flush=True)
        archive = download(name + ".tar.gz", f"https://codeload.github.com/{repo}/tar.gz/{revision}", sha)
        target = WORK / ("occt-import-js/occt" if name == "import-occt" else name)
        if target.exists() and any(target.iterdir()):
            continue  # Preserve local edits, including OCCT header patches.
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            staged = Path(tmp) / "source"
            staged.mkdir()
            subprocess.run(["tar", "-xzf", str(archive), "-C", str(staged), "--strip-components=1"], check=True)
            os.replace(staged, target)


def compare(group):
    name, version, stem, sha = PACKAGES[group]
    archive = f"{name}-{version}.tgz"
    npm = download(archive, f"https://registry.npmjs.org/{name}/-/{archive}", sha)
    vendor = VENDOR / (name if group == "full" else f"{name}@{version}")
    with tarfile.open(npm) as ar:
        for suffix in (".js", ".wasm"):
            filename = stem + suffix
            upstream = ar.extractfile("package/" + filename).read()
            local = (vendor / filename).read_bytes()
            exact = upstream == local
            print(f"{name}@{version} {filename}  {len(local)} bytes  "
                  f"{'identical' if exact else 'differs from npm'}  {hashlib.sha256(local).hexdigest()}")
            if not exact and group != "replicad":
                raise ValueError(f"Vendor mismatch for {filename}")
        if group == "replicad":
            if "package/src/replicad_multi.wasm" in ar.getnames():
                raise ValueError("Unexpected parallel build in upstream package")
            print("replicad_multi.wasm absent from npm 0.20.2")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component", choices=[*SOURCES, "all"], default="all", nargs="?")
    parser.add_argument("--compare", action="store_true", help="also compare packaged JS/WASM to the recovered files")
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    for component in (SOURCES if args.component == "all" else [args.component]):
        sources(component)
        if args.compare:
            compare(component)
