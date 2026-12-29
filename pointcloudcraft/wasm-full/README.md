# Rebuilding opencascade.full from C++

The desktop app loads this extended CAD kernel as an ES module. The source build uses the original OCCT revision and generated C++ registrations for `opencascade.js@2.0.0-beta.cf920ba`. It runs on macOS without a Docker daemon.

## Build and test

Run from `pointcloudcraft/`. A fresh build needs a network connection for the pinned archives, several GB of disk space and a C++ toolchain.

```sh
bash engine-setup.sh --native
bash wasm-source/sdk.sh
JOBS=8 bash wasm-full/build.sh
node wasm-full/test.cjs
```

If the desktop resources have been extracted to `.local/src`, compare the rebuilt module with the bundled one.

```sh
python3 wasm-source/upstream.py full --compare
node wasm-full/test.cjs --compare
```

The first comparison checks the published JavaScript and WebAssembly files against the desktop resources. The second compares exported CAD names and visible members and runs a Boolean difference, volume check, triangulation, STEP length and time unit initialization and a filesystem round trip in both modules. Those checks cannot prove equivalence for all bodies, overloads or error paths.

The output pair is `.local/wasm-full/build/opencascade.full.js` and `.local/wasm-full/build/opencascade.full.wasm`. Keep both files from the same build. The renderer imports the first as an ES module, then calls its default export with a `locateFile` callback to resolve the second. The build defaults to four Ninja workers. Set `JOBS` to tune memory and CPU use. Pass `core` to build just the OCCT static library.

## Recovered inputs

[upstream.py](../wasm-source/upstream.py) verifies the pinned GitHub source archives. [prepare.py](prepare.py) applies the published OCCT patches, uses the original package and file selection rules and fetches three source-bearing layers from the public `donalffons/opencascade.js` image. Each layer is pinned by SHA-256. The build extracts source files, discards precompiled objects and never runs the image.

| Input | Where to edit after first build |
| --- | --- |
| [OCCT 7.5.3, commit fecb042](https://github.com/Open-Cascade-SAS/OCCT/tree/fecb042498514186bd37fa621cdcf09eb61899a3) | `.local/wasm-full/occt/src/` holds the patched implementation. |
| [opencascade.js, commit 7e765f9](https://github.com/donalffons/opencascade.js/tree/7e765f945dc9edbd17afec82464bfd3c3eb3e6ad) | `.local/wasm-source/opencascade-full/src/` holds the generator, filters and upstream patches. |
| Generated Embind C++ sources | `.local/wasm-full/bindings/` contains 8,573 editable registrations and their shared `prefix.hxx`. |
| FreeType and RapidJSON | `.local/wasm-full/ft-source/` holds FreeType source. `.local/wasm-full/freetype/include/` and `.local/wasm-full/rapidjson/include/` supply headers for OCCT. |

Edit the input files above and rerun the build. The CMake lists, precompiled headers and `groups/` files are regenerated. Persist important edits outside the ignored `.local/` directory as patches or by changing the build recipes. The OCCT patches apply only on first extraction. The generated bindings come from the published build image, so editing the upstream binding generator does not regenerate registrations automatically. The bundled licenses and notices remain in their upstream source trees.

## Differences from the historical build

The upstream Dockerfile used Emscripten 2.0.29 on Linux. The local build uses 3.1.74, compiles FreeType directly from the header source revision, groups registrations for compilation and removes a leaked `CONSTRUCTOR` macro before including modern Embind. It uses different optimization flags and targets browser and worker loading. The generated binaries and JavaScript runtime differ from the 2021 distribution.

[fix-embind.py](fix-embind.py) adjusts the emitted JavaScript so a subclass registering an overload receives its own copy of the inherited dispatch table. The default modern Embind code allowed a sibling STEP class to replace another class's `Init` method. The adjustment is local to this module. The system SDK remains unchanged.

The comparison on the recovered macOS files found all 95,204 detected CAD types and members in the new module. The 67,661 methods with an identifiable argument count matched. The rebuild exposed 309 additional entries including static methods on derived classes. The test omits Emscripten runtime helpers and class metadata. For example, the 2021 loader's `get_first_emval` and enumerable error prototype functions differ from the rebuilt loader's runtime interface. Passing the comparison does not prove equivalent overload behavior for every call.
