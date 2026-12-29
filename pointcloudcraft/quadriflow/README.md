# QuadriFlow from C++

Both remeshing modules build from the upstream C++ implementation plus this directory’s changes. No original WASM file, extracted renderer, Electron installation or native CAD kernel is needed to compile or run the standalone tests. The optional comparison uses the original modules from the local app extraction.

## Rebuild and verify

Run from `pointcloudcraft/` on an Apple Silicon Mac with Python 3, Node.js 20+, Make, curl, shasum and tar.

```sh
./quadriflow/build.sh
node quadriflow/test.cjs
node quadriflow/test.cjs --compare
QF_STL=../hook/source.stl node quadriflow/test.cjs --compare
QF_STL=../samples/rocker-arm-100mm.stl node quadriflow/test.cjs --compare
```

The script caches and checks the SHA-256 of the three input archives under `.local/quadriflow/`. For another host set `WASI_SDK_PATH` to an absolute WASI SDK 24 directory with the threads sysroot. `JOBS` defaults to four. The build writes `qf.wasm` and `qf_mt.wasm` into `.local/quadriflow/` next to the licenses. The generated `src/` tree in that directory is regenerated from the pinned upstream. Make permanent edits in `quadriflow/`. The source build of PointCloudCraft takes both WASM files from the cache without modifying the installed application.

## Implementation

- [Upstream QuadriFlow](https://github.com/hjwdzh/QuadriFlow/tree/810b7a0967c35b0dc85b4464e3835e26a756c967) supplies the algorithm and bundled PCG32. This build uses [Eigen 3.3.7](https://gitlab.com/libeigen/eigen/-/tree/3.3.7) and [WASI SDK 24](https://github.com/WebAssembly/wasi-sdk/releases/tag/wasi-sdk-24).
- `prepare.py` extracts the solver pipeline from upstream main.cpp, removes disk input, Boost, LEMON and external SAT execution, and adds bounds to several topology walks. It converts independent OpenMP ranges to calls to the pool. Ranges writing shared non-manifold flags or using mutable maps remain serial.
- `bk.hpp` implements Boykov–Kolmogorov flow with two trees, a FIFO active queue, a stack of orphans and cached parent distances. The packaged module’s named WebAssembly functions and control flow inform the tie-breaking order. Upstream’s small-flow solver remains in use below 20 units of supply, except when flag 8 requests the large solver at the coarsest level.
- `wrapper.cpp` implements the renderer’s in-memory interface. `parallel.hpp` and the WASI pool distribute ranges of at least 4,096 iterations across the calling thread and its workers. The serial build needs no thread imports. Both builds are WASI reactors with only the exports used by this worker. The released binaries also expose numerous C++ standard-library symbols.
- These are source reconstructions. They do not reproduce the developers’ original code, exact build options, diagnostics, scheduling or every guard for malformed meshes. The WASM binaries themselves differ from the release.

## Worker interface

Call `_initialize()` once. For the threaded build supply shared `env.memory` (the app uses 2,048 initial and 65,536 maximum pages), implement `wasi.thread-spawn` using a second instance per worker with the same memory, and call `qf_threads(n)` before remeshing. Each spawned worker enters `wasi_thread_start(tid, arg)`. The host waits for readiness before running, terminates the group after its job and can cancel on a timeout.

Use `qf_alloc(bytes)` for each input and call `qf_free(ptr)` after the run. `qf_run(vertices, nv, triangles, nf, requestedQuads, flags, seed)` takes interleaved float32 XYZ triples and zero-based int32 index triples. It returns the actual quad count. Copy `3 * qf_out_nv()` floats from `qf_out_v()` and `4 * qf_out_nf()` indices from `qf_out_f()` before another run. Output memory belongs to the module. Reacquire the memory buffer after any call that may grow memory.

| Flag bit | Behavior |
| --- | --- |
| 1 | Preserve sharp features |
| 2 | Constrain boundaries |
| 4 | Adaptive scale |
| 8 | Route the coarsest solve to Boykov–Kolmogorov. No LEMON minimum-cost solver is linked. |
| 16 | Request the upstream SAT phase. External MiniSAT is unavailable in this WASI build. |

## Verification

`test.cjs` runs an isolated worker for each module, spawns two extra workers for MT and checks return counts, finite positions, index bounds and distances to a known torus and plane. It compares all quad indices and reports the largest absolute coordinate difference. Passing requires identical indices and a maximum coordinate difference below 0.0001 in input units. The host uses a deterministic `random_get` stub for comparisons. The test terminates the worker after 30 seconds. With `QF_STL` it also welds exactly equal vertex positions in a binary STL and tests the result. Set `QF_FACES`, `QF_FLAGS` and `QF_SEED` to vary that test. Set `QF_VERBOSE=1` to show WASI stderr.

| Test mesh | Triangles | Target | Flags | Seed | Output vertices | Output quads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Translated torus | 2,304 | 500 | 0 | 0 | 494 | 494 |
| Open planar grid | 968 | 121 | 2 | 0 | 144 | 121 |
| GoTrax hook | 1,592 | 1,000 | 0 | 0 | 998 | 1,000 |
| GoTrax hook | 1,592 | 1,000 | 1 | 9 | 988 | 990 |
| GoTrax hook | 1,592 | 1,000 | 2 | 0 | 1,055 | 1,057 |
| Rocker arm | 20,088 | 1,000 | 0 | 0 | 860 | 860 |

On these cases the rebuilt serial and three-thread modules matched their packaged counterparts at every index and coordinate. A requested face count is an optimization target. Other inputs, particularly damaged or non-manifold meshes, can fail, trap or produce different output.

A separate host C++ test compares the reconstructed large-flow solver to the upstream small-flow solver on 500 deterministic networks. It checks the total flow, reverse and forward capacities and flow conservation.

```sh
clang++ -O2 -std=c++17 -isystem .local/quadriflow/eigen-git-mirror-3.3.7 \
    -I.local/quadriflow/src quadriflow/test_flow.cpp -o .local/quadriflow/test_flow
.local/quadriflow/test_flow
```

## Third-party notices

QuadriFlow © 2018 Jingwei Huang, Yichao Zhou, Matthias Niessner, Jonathan Shewchuk and Leonidas Guibas. The upstream BSD-3-Clause license is in `LICENSE.txt`. The bundled PCG32 header credits Wenzel Jakob and Melissa O’Neill under Apache-2.0. See `PCG32-LICENSE-APACHE2.txt`. The build preserves the unmodified Eigen source and copies its MPL-2.0 license into the output directory. Retain all notices with any redistribution.
