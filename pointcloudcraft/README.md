# PointCloudCraft local recovery workspace

This is a working development build reconstructed from 3DSRE 1.3.375 Alpha on Apple Silicon. Open **Run PointCloudCraft.command** to build and launch the editable copy. The window title starts with “PointCloudCraft [local build]”. Close it before rebuilding. The installed 3DSRE app is unchanged.

## CAD engine

See [CAD engine and WebAssembly](ENGINE.md) to run the reconstructed native helper with all six WASM modules. [Run Source Engine.command](Run%20Source%20Engine.command) launches the C++ builds. [Run Rebuilt Engine.command](Run%20Rebuilt%20Engine.command) uses the same new helper with WebAssembly reassembled from text. The original local launcher remains available as a baseline.

## Start here

- [Source index](.local/src/INDEX.md) links the 26 renderer sections, tool references and function declarations.
- [Desktop process](.local/src/main.js) handles Electron windows, file access, the native kernel and IPC. [Preload](.local/src/preload.js) defines the renderer bridge.
- [HTML and styles](.local/src/web/index.html) contains the UI and a renderer insertion marker. The original inline script is split at top-level syntax boundaries and joined in [this order](.local/src/web/renderer/order.json). These files share lexical scope. Edit them as sections of a single ES module.
- [Model features](.local/src/web/renderer/02-feature-creation.js), [project serialization](.local/src/web/renderer/07-project-format.js), [STEP export](.local/src/web/renderer/06-step-export.js), [CAD commands](.local/src/web/renderer/11-cad-commands.js), [OpenCascade helpers](.local/src/web/renderer/24-opencascade-helpers.js).
- [MCP server](.local/src/mcp/3dsre-mcp.js) and [439 tool schemas](.local/src/mcp/app-tools.json). The source index finds candidate dispatch references for 403 tools. It is a navigation aid and does not assert that every tool works.

## Build and run

Use the pointcloudcraft directory. The existing workspace is ready for use. Only a fresh checkout needs the recovery step. Requirements are macOS arm64, Python 3.9+, Node 24, make, and a local 3DSRE installation at /Applications/3DSRE.app matching this version.

```sh
make recover   # once on a fresh checkout, refuses to overwrite .local/src
make build     # re-index, syntax check and assemble the loose Electron app
make smoke     # build, exercise CAD and project I/O, then close the test app
make run       # build and open the local window
```

The first recovery downloads Electron 45.2.3 and Prettier 3.5.3 with pinned SHA-256 checksums. The installer reads the local ASAR and checks entry digests when present. The renderer split is verified by joining its sections and comparing with the formatted script before publishing the editable tree. Rebuilds use the files in .local/src. Make changes there, never in .local/app, which is regenerated. Back up edited sources separately since .local is ignored by Git.

The launcher uses Electron's development entry and sets HOME for child processes. This is not a security sandbox. Normal desktop and network features remain in the recovered code. The test harness never requires an external debugging port. The packaged metadata reports 1.3.88-alpha.1 while the running interface reports 1.3.375 Alpha. The desktop shell can report the development runtime version. Avoid using the packaged updater on this development build.

## What was verified

[Last smoke result](.local/smoke.json) records a 20 × 10 × 5 mm block, a Ø4 mm through cut, and the reloaded project. The expected volumes are 1000 and 937.168147 mm³. Each result must contain one valid solid with zero free edges. If available, the test opens a copy of the GoTrax split clamp project and validates both visible solids. The renderer loaded and the native kernel reported 7.8.1. The tests do not cover every feature, drawing, export format or hardware integration.

## Recovery limits

The recovery preserves distributed JavaScript, HTML, CSS, bundled libraries and runtime assets. Names of sections and build tooling are new. Minified symbols, missing comments and the original module structure cannot be restored exactly from the available files. The baseline launcher continues to use the distributed CAD binaries. The two [engine builds](ENGINE.md) use a new native C++ helper and source-built OpenCascade libraries. Reconstructed and upstream code, compiler settings and tests can differ from the vendor’s original project. This workspace has no vendor signing keys.

This directory contains locally authored tooling. Recovered application files are proprietary and remain local. See [license](../LICENSE.md) and the installed application's terms before modifying or sharing. No application files have been published.
