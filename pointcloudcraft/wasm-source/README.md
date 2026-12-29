# CAD WebAssembly sources

Run the following from `pointcloudcraft/`. The setup scripts place the toolchain in `.local/`. The source downloads, editable trees and builds are under `.local/wasm-source/`. These commands preserve existing extracted source trees.

```bash
bash engine-setup.sh --native
bash wasm-source/sdk.sh
python3 wasm-source/upstream.py --compare
COMPARE_VENDOR=1 bash wasm-source/import.sh
COMPARE_VENDOR=1 bash wasm-source/replicad.sh single
COMPARE_VENDOR=1 bash wasm-source/replicad.sh multi
```

The three builds also work without a recovered app. In that case omit the comparison command and the `COMPARE_VENDOR=1` prefixes. Use `JOBS=4` to limit concurrency. Run single and multi sequentially because they share their source preparation directory. For the full OCCT module, see [wasm-full](../wasm-full/).

## Provenance

| Shipped component | Evidence | Editable paths under `.local/wasm-source/` |
| --- | --- | --- |
| `occt-import-js` | JS and WASM match npm 0.0.23 byte for byte. Its git submodule points to OCCT 7.6.1. | `occt-import-js/occt-import-js/src/`, `occt-import-js/occt/src/` |
| `opencascade.full` | JS and WASM match npm `opencascade.js@2.0.0-beta.cf920ba`. The same bytes occur in `beta.bab6bec` and `beta.fb983cd`, so a unique release cannot be inferred from the assets. The selected source pins OCCT 7.5.3. | `opencascade-full/src/`, `opencascade-full/builds/`, `full-occt/src/` |
| `replicad_single`, `replicad_multi` | The renderer requests `replicad-opencascadejs@0.20.2`. The packaged single JS/WASM differ from that npm release, which has no multi build. Its custom binding list and C++ wrappers produce a compatible API in both modes. | `replicad/packages/replicad-opencascadejs/build-config/custom_build_single.yml`, `replicad-occt/src/`, `replicad-build/bindings/` |

[upstream.py](upstream.py) pins full revisions and archive SHA-256 values. Its `--compare` option independently reads the pinned npm archives and compares the recovered files under `.local/src/web/vendor/cdn.jsdelivr.net/npm/`. It checks exact matches for the importer and full OCCT pair. The Replicad difference is expected.

## Rebuilding from C++

The importer build uses the source project's CMake target with a shared header directory and a precompiled header for speed. The source project lists Emscripten 3.1.69, while this build uses the project's common SDK 3.1.74 at `-O1`. Output is `build/MinSizeRel/occt-import-js.{js,wasm}`. The original upstream test file runs using Node's built-in test API, with only the loader path substituted. It covers 22 tests in six suites including STEP, IGES, BREP, tessellation deflection and unit conversions.

Replicad upstream names an unversioned OpenCascade.js build image. This reconstruction selects the public `donalffons/opencascade.js:2.0.0-beta.b5ff984` generator and its pinned OCCT 7.6.2. [bindings.py](bindings.py) verifies an 817 MB image layer by digest and extracts 256 selected generated C++ files. It needs neither a Docker installation nor upstream object files. The layer is cached locally. Edits to the extracted C++ files are retained on subsequent builds. [prepare_replicad.py](prepare_replicad.py) applies the generator's OCCT patches, uses its source filters, and registers the two serialization classes supplied by Replicad's YAML. The build compiles 5,387 OCCT translation units per mode.

The project uses Emscripten 3.1.74, `-O1`, standard C++ exceptions with JS catching disabled and browser/worker ES modules. The exact original Replicad toolchain and threaded configuration are unknown. These rebuilds are larger than the packaged binaries and do not aim at byte-for-byte equality. The multi build uses pthreads and a separate worker URL through the renderer’s `locateFile` callback. Emscripten emits an ES module that runs in either context, so [worker.py](worker.py) also writes it to the filename the renderer fetches. It requires shared memory and an isolated browser context.

- `build-replicad/replicad_single.{js,wasm}`
- `build-replicad-multi/replicad_multi.{js,wasm,worker.js}`

[test_replicad.mjs](test_replicad.mjs) fuses overlapping solids, serializes and reloads the BREP, and verifies volume 1,250. In multi mode two Node workers handle the browser worker messages. With `COMPARE_VENDOR=1`, the test repeats the geometry operation in the vendor and upstream single builds and checks that the rebuilt module retains 6,292 selected runtime names. These checks cover the observed API surface and specific operations. They do not verify every CAD operation or measure parallel speedup.

Keep the upstream licenses and notices with any redistributed builds. Each downloaded source tree contains its own license files, including OCCT's LGPL terms and exception.
