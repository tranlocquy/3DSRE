"""Avoid sharing inherited overload tables across sibling OCCT subclasses."""
from pathlib import Path

# Emscripten 3.1.74 looks up the nearest inherited overload dispatcher on a
# prototype and mutates it in place. For example, registering a STEP time unit
# after a length unit overwrites the latter's three-argument Init method.
# Keep inherited overloads while giving each subclass its own dispatch table.
file = Path(__file__).resolve().parents[1] / ".local/wasm-full/build/opencascade.full.js"
js = file.read_text()
changes = [
    (
        """var ensureOverloadTable = (proto, methodName, humanName) => {
  if (undefined === proto[methodName].overloadTable) {""",
        """var ensureOverloadTable = (proto, methodName, humanName) => {
  // PointCloudCraft: inherited overloads belong to the parent class.
  var inherited = !Object.prototype.hasOwnProperty.call(proto, methodName) && proto[methodName].overloadTable;
  if (inherited || undefined === proto[methodName].overloadTable) {"""
    ),
    (
        """    proto[methodName].overloadTable = [];
    proto[methodName].overloadTable[prevFunc.argCount] = prevFunc;""",
        """    proto[methodName].overloadTable = inherited ? inherited.slice() : [];
    if (!inherited) proto[methodName].overloadTable[prevFunc.argCount] = prevFunc;"""
    )
]
for old, new in changes:
    if js.count(new) == 1:
        continue
    if js.count(old) != 1:
        raise RuntimeError("Unexpected Embind glue. Use the pinned Emscripten 3.1.74 SDK.")
    js = js.replace(old, new)
if js != file.read_text():
    file.write_text(js)
