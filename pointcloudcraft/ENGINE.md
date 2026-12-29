# PointCloudCraft CAD engine

Open [Run Source Engine.command](Run%20Source%20Engine.command) to launch the local desktop app with the C++ engine. Its window title starts with **PointCloudCraft [source engine]**. Close that window before rebuilding. The installed 3DSRE app is unchanged.

| Local launcher | CAD helper | Six WebAssembly modules |
| --- | --- | --- |
| [Source Engine](Run%20Source%20Engine.command) | New C++ helper and 15 freshly compiled OCCT libraries | C++ compiled to WebAssembly with matching new JavaScript loaders where needed |
| [Rebuilt Engine](Run%20Rebuilt%20Engine.command) | Same C++ helper | Assembled from the recovered WebAssembly text. All six unedited outputs match the original files byte for byte. |
| [PointCloudCraft](Run%20PointCloudCraft.command) | Original local helper | Original installed modules, for comparison |

The app shell, renderer, model tools and desktop bridge use the recovered JavaScript from 3DSRE 1.3.375 on Apple Silicon. The C++ build has its own executable, libraries and WebAssembly files. No change to the installed application or original binary directory is needed.

## Where to edit

| Component | Source and build notes |
| --- | --- |
| Native CAD helper | [kernel.cpp](native/kernel.cpp) implements the observed process protocol. [Protocol and shape formats](native/PROTOCOL.md) describes CLI and server commands. [OCCT 7.8.1](.local/occt/src/) implements geometry. |
| Replicad single and multithreaded CAD | [Build configuration](wasm-source/replicad.cmake), [256 C++ bindings](.local/wasm-source/replicad-build/bindings/), [Replicad wrappers](.local/wasm-source/replicad/packages/replicad-opencascadejs/build-config/custom_build_single.yml) and [OCCT 7.6.2](.local/wasm-source/replicad-occt/src/). See [provenance and differences](wasm-source/README.md). |
| Extended OpenCascade.js | [8,573 C++ registrations](.local/wasm-full/bindings/), [OCCT 7.5.3](.local/wasm-full/occt/src/) and [build notes](wasm-full/README.md). The released JS and WASM match the npm distribution of 2.0.0-beta.cf920ba. |
| STEP / IGES / BRep importer | [occt-import-js 0.0.23](.local/wasm-source/occt-import-js/occt-import-js/src/) and [OCCT 7.6.1](.local/wasm-source/occt-import-js/occt/src/). Both original distribution files match npm. |
| QuadriFlow single and threaded | [WASI interface](quadriflow/wrapper.cpp), [flow solver](quadriflow/bk.hpp), [thread pool](quadriflow/parallel.hpp), [upstream code](.local/quadriflow/QuadriFlow/src/) and [adaptations](quadriflow/prepare.py). The [test matrix](quadriflow/README.md) includes the GoTrax hook. |
| WebAssembly text | [Six WAT modules](.local/wasm/) with [hashes](.local/wasm/inventory.json). [function.py](wasm/function.py) lets you inspect one function without opening a large file. |

The helper is an independent implementation. The C++ sources combine pinned upstream versions, recovered public binding files and new code. The original vendor repository, internal changes, compiler settings, comments and complete test suite remain unavailable. Replicad's shipped modules differ from the npm single build, and that release contains no multithreaded module. The C++ builds have different hashes and sizes. The WAT build is the reference for exact shipped WebAssembly behavior.

## Build and verify

Use the `pointcloudcraft` directory on macOS arm64 with Xcode command-line tools, Python 3.9+, Node 24, make and network access for initial setup. Dependencies are cached under `.local`. The SDK build uses Emscripten 3.1.74 and WASI SDK 24. Use `JOBS=4` to reduce the number of compiler processes. The WAT build also needs OpenSSL 3 for WABT 1.0.42. On this Mac the scripts use Inkscape’s copy when the Homebrew library is absent.

```sh
make native           # compile OCCT and the native helper
make kernel-test      # exercise the local helper with generated fixtures
make cpp-wasm         # compile all six WASM files from C++, including upstream tests
make source-smoke     # assemble and exercise the desktop app, then exit
make source-run       # assemble and launch the C++ version
make compare          # optional comparison with .local/kern from make build
make wasm             # assemble from WAT, extracting missing WAT inputs once
make engine-smoke     # test the byte-identical WAT version in Electron
```

The native and C++ WebAssembly builds work without the proprietary app. To run the desktop integration or recover WAT on a fresh copy, first follow [the local extraction instructions](README.md) with the matching app installed. Run `make recover` once. The source launcher compiles missing modules on first launch. For later C++ changes run `make cpp-wasm` or the corresponding component script before restarting. After changing OCCT itself use `make occt native`. Generated files under `.local/source` and `.local/rebuilt` are replaced on every staging run.

## Tests and evidence

- [Native checks](.local/kernel-tests.json) cover 23 cases including Boolean operations, file formats, fillets, chamfers, offsets, thickening, mesh streams, lofting and server recovery. The vendor helper rejects `vol` and `loft`. These extensions use the renderer contracts and known test geometry.
- [C++ integration report](.local/source-smoke.json) and [WAT integration report](.local/rebuilt-smoke.json) cover a 20 × 10 × 5 mm solid, a Ø4 mm through-hole, save and reload, and, if present, the two visible solids from a copy of the GoTrax clamp project. Both Replicad builds exchange BRep data with the helper. The expected drilled volume is 937.168147 mm³. The extended module writes STEP and the importer reads it. The GoTrax STEP test expects two meshes.
- [C++ build inputs](.local/source/build.json) and [WAT build inputs](.local/rebuilt/build.json) identify each staged file. [check-engine.py](check-engine.py) compares hashes and the actual paths of the 15 dynamic libraries loaded by macOS.
- The importer passed 22 upstream tests. Replicad passed the box union and BRep round trip, including a run with two workers. Both QuadriFlow builds matched every coordinate and index on six fixtures. These samples do not establish equivalence for every scan, malformed mesh, thread count or CAD feature.

## Working with WAT

```sh
python3 wasm/function.py qf --exports
python3 wasm/function.py qf qf_threads
python3 wasm/function.py replicad_single 634 > /tmp/replicad-634.wat
# After editing that one declaration and preserving its identifier
python3 wasm/function.py replicad_single 634 --replace /tmp/replicad-634.wat
make engine-smoke
```

QuadriFlow's compiler left extra bytes in some LEB128 operands. [encoding.py](wasm/encoding.py) records only offsets, padding widths and signs. It regenerates lengths from assembled WAT so that the original debug addresses remain valid. Changed code uses canonical encoding. Historical debug addresses may then be stale.

## Local backup

[PointCloudCraft-engine-source.tar.gz](.local/PointCloudCraft-engine-source.tar.gz) contains the editable C++ trees, binding sources, project scripts, tests and documentation. Extract it into a new directory. The upstream source trees are inside the hidden `.local` folder, visible in Finder with **Command–Shift–Period**. The kit excludes app assets, recovered WAT, compiled CAD libraries and toolchains. Initial builds fetch pinned dependencies. Run `make source-kit` to refresh the archive after edits. Back up edited WAT and recovered application files separately. Git ignores `.local`.

The installed app remains proprietary. Keep its assets and any local adaptations subject to their license. Upstream components retain their own licenses, including OCCT's LGPL terms and exception. No application files were published.
