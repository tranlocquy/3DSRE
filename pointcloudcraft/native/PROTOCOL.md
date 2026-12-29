# Native CAD helper

[Kernel source](kernel.cpp) implements the file and command interface used by the PointCloudCraft desktop bridge. It was written from observed command behavior and renderer code. The geometry algorithms come from Open CASCADE Technology (OCCT) 7.8.1. This is an independent implementation. The original helper's source code, comments, build flags and internal algorithms were unavailable.

## Build and try it

Run these commands from `pointcloudcraft/` on macOS with Clang, CMake, Ninja and Python 3 available.

```sh
native/occt.sh
native/build.sh
python3 native/test_kernel.py
.local/native/3dsre-kern selftest
```

The first command downloads the pinned OCCT source, verifies its archive and builds the library targets. The second builds the helper and [fixture generator](fixtures.cpp) and copies the needed dynamic libraries into `.local/native/`. The new helper runs without the vendor executable. Use `python3 native/test_kernel.py --compare` when the original executable and libraries are also available under `.local/kern/`. The [tests](test_kernel.py) compare responses, geometry summaries and mesh dimensions, excluding elapsed time. They check `vol` and `loft` against known geometry because the original macOS helper rejects those commands.

Generate samples and cut a through-hole in a 20 × 10 × 5 block in a temporary directory.

```sh
bin="$PWD/.local/native"
work="$(mktemp -d)"
(
  cd "$work" || exit 1
  "$bin/fixtures"
  "$bin/3dsre-kern" bool cut drilled.bin 0 block.bin bore.bin
  "$bin/3dsre-kern" vol drilled.bin
  "$bin/3dsre-kern" mesh drilled.bin drilled.mesh 0.1 0.3
  printf 'F 10 0 0 1\n' > edge.txt
  "$bin/3dsre-kern" fillet block.bin rounded.bin edge.txt rational
  printf 'ping\nvol\tdrilled.bin\nquit\n' | "$bin/3dsre-kern" serve
)
```

The expected drilled volume is 937.168147 cubic model units. The files remain in `$work`.

## Transport and files

Pass the command as separate CLI arguments, or run `3dsre-kern serve`. The server writes `OK ready` and reads one tab-separated request per line from standard input. Spaces in paths are literal in server mode. There is no quoting convention for tabs or newlines. The server ignores empty lines, processes requests sequentially, flushes a reply after each request and exits on `quit` or EOF. Each request reads its own inputs. No model handle persists across requests.

A successful CLI request exits with status 0. Failure replies start with `ERR ` and use the existing German diagnostics where known. Exit codes are 2 for command or parameter errors, 3 for modeling failures and 4 for file errors or OCCT exceptions. A failed request leaves the server available. Diagnostic output from OCCT may go to standard error. Trust output files only after a successful reply. Use fresh output paths.

For shape arguments, a lowercase `.bin` suffix selects OCCT BinTools binary BRep V4. Other paths select BRepTools text BRep V3. Inputs may mix these formats. Analytic shape outputs omit cached tessellations. The mesh command always produces the mesh format below, even when the output filename ends in `.bin`. The helper performs no length-unit conversion.

## Command reference

In replies, `ms` is elapsed time rounded to milliseconds. The common shape reply is `OK ms=N valid=V vol=M`. A value of 1 for `valid` means the shape passed `BRepCheck_Analyzer`. A result can have `valid=0` and still be written. Volume is signed and printed to six decimal places. An open surface does not establish a physical enclosed volume.

| Invocation | Behavior and reply |
| --- | --- |
| `ping` | Returns `OK version=7.8.1 threads=N` using the OCCT version and logical processor count. |
| `selftest` | Cuts a cylindrical bore through a cube and checks the analytical volume. Expects `OK selftest vol=874336.294`. |
| `bool OP OUT FUZZ BASE TOOL [TOOL ...]` | Runs one OCCT Boolean with the given fuzzy tolerance. Operations are `cut`, `union` (alias `fuse`) and `int` (alias `common`). Returns the shape reply. A valid empty compound can have zero volume. |
| `mesh IN OUT LINEAR ANGLE` | Uses absolute linear deflection in model units and angular deflection in radians. Returns `OK ms=N faces=F tris=T`. |
| `fillet IN OUT SPEC MODE` | Applies one edge operation. Mode is `poly` or `rational`. Appends `edges=E` to the shape reply. |
| `offset IN OUT DISTANCE` | Applies a simple signed offset. Returns `OK ms=N`. |
| `thick IN OUT DISTANCE SIDE` | `in` or `out` selects the direction relative to the surface normal. `both` centers the full requested thickness on the source. Returns the shape reply. |
| `vol IN` | Reports the shape reply followed by `solids=S faces=F free=E`. Free edges have a single incident face, excluding degenerate edges and seams. |
| `loft IN OUT SOLID RULED` | Takes an ordered compound of at least two section wires. Flags use 1 or 0. The renderer supplies matched sections, so automatic compatibility adjustment is off. Returns the shape reply. |

The `vol` and `loft` extensions follow the bridge contracts and JavaScript fallback in the recovered renderer. The tested vendor executable answers `ERR unbekannter Befehl` for both. Surface operations use the first shell or face of a compound. For best results supply a single intended surface. A direct solid input to `thick` is rejected.

### Edge specifications

Write one whitespace-separated request per line in the file named by `SPEC`.

| Row | Meaning |
| --- | --- |
| `F x y z radius` | Constant-radius fillet |
| `V x y z startRadius endRadius` | Varying radius along the selected edge |
| `L x y z n t1 r1 ... tn rn` | Radius law with at least two position and radius pairs, typically from 0 to 1 |
| `C x y z distance` | Equal-distance chamfer |

Use an interior point on each edge, preferably its midpoint as supplied by the renderer. Each edge is selected once. The replacement projects points onto candidate curves using a tolerance estimated from behavior on scaled models. Ambiguous intersections, very short edges and coincident geometry can select differently. Use a separate request for chamfers. A file containing a `C` row puts the entire request into chamfer mode.

### Mesh stream

All integers are unsigned little-endian 32-bit words. All coordinates are little-endian IEEE 754 binary32 values. The stream begins with a face count. Each face follows in OCCT traversal order, without padding.

1. Vertex count `v`, then triangle count `t`.
2. `v` triples of world-space positions.
3. `v` triples of world-space normals.
4. `t` triples of zero-based indices local to the face.

A face without triangulation has two zero counts. Reversed faces use inverted normals and reversed triangle winding. There are no colors, UV coordinates or global vertex indices in this stream.

## Compatibility limits

The command set covers the helper consumed by the desktop bridge. It accepts serialized CAD shapes, not point-cloud, STL or STEP files directly. The renderer still handles scan processing, feature history, other operations and conversions. The caller manages timeouts. Do not rely on byte-identical files across platforms, OCCT builds or parallel Boolean runs. The replacement rejects malformed numbers and detects mesh write failures. Some malformed requests have different errors than the vendor build.
