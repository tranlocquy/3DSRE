"""Restore the separately addressable worker module expected by the recovered renderer."""
from pathlib import Path
import sys

out = Path(sys.argv[1])
main = out / "replicad_multi.js"
worker = out / "replicad_multi.worker.js"
# emsdk 3.1.74 uses the same ES module as both the entry point and worker.
# Route the worker through the app's locateFile callback, which returns a Blob URL.
old = "worker = new Worker(pthreadMainJs, workerOptions);"
new = "worker = new Worker(locateFile('replicad_multi.worker.js'), workerOptions);"
script = main.read_text()
if script.count(old) == 1:
    script = script.replace(old, new)
    main.write_text(script)
if script.count(new) != 1 or "isPthread && Module();" not in script:
    raise ValueError("Unexpected Emscripten worker template. Use emsdk 3.1.74.")
worker.write_text(script)
