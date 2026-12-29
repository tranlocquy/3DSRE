// Exercise the same ES module factory the desktop renderer loads, using
// wasmBinary so no HTTP server or browser is required for this test.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const local = path.resolve(__dirname, "../.local");
const built = path.join(local, "wasm-full/build");
const vendor = path.join(local, "src/web/vendor/cdn.jsdelivr.net/npm/opencascade.js/dist");

async function inspect(directory) {
    const stem = path.join(directory, "opencascade.full");
    globalThis.require = require;  // the 2021 Emscripten Node loader uses CommonJS
    globalThis.__dirname = directory;
    globalThis.__filename = stem + ".js";
    const code = fs.readFileSync(stem + ".js").toString("base64");
    const factory = (await import("data:text/javascript;base64," + code)).default;
    const oc = await factory({
        wasmBinary: fs.readFileSync(stem + ".wasm"),
        locateFile: name => path.join(directory, name)
    });
    const a = new oc.BRepPrimAPI_MakeBox_2(20, 10, 5).Shape();
    const b = new oc.BRepPrimAPI_MakeBox_3(new oc.gp_Pnt_3(10, 0, 0), 20, 10, 5).Shape();
    const cut = new oc.BRepAlgoAPI_Cut_3(a, b);
    assert.equal(cut.IsDone(), true);
    const solid = cut.Shape();
    const props = new oc.GProp_GProps_1();
    oc.BRepGProp.VolumeProperties_1(solid, props, false, false, false);
    assert.ok(Math.abs(props.Mass() - 500) < 1e-6);
    const mesh = new oc.BRepMesh_IncrementalMesh_2(solid, 0.1, false, 0.3, false);
    assert.equal(mesh.IsDone(), true);
    oc.FS.writeFile("/probe.txt", "ok");
    assert.equal(oc.FS.readFile("/probe.txt", {encoding: "utf8"}), "ok");
    // Both STEP subclasses declare a three-argument Init. Accidentally
    // sharing their overload table dispatches a length call as a time call.
    const length = new oc.StepBasic_SiUnitAndLengthUnit();
    const time = new oc.StepBasic_SiUnitAndTimeUnit();
    const milli = oc.StepBasic_SiPrefix.StepBasic_spMilli;
    length.Init(true, milli, oc.StepBasic_SiUnitName.StepBasic_sunMetre);
    time.Init(true, milli, oc.StepBasic_SiUnitName.StepBasic_sunSecond);
    assert.equal(length.LengthUnit().IsNull(), false);
    assert.equal(time.TimeUnit().IsNull(), false);
    assert.equal(length.Name(), oc.StepBasic_SiUnitName.StepBasic_sunMetre);
    assert.equal(time.Name(), oc.StepBasic_SiUnitName.StepBasic_sunSecond);
    const names = new Map();
    function record(key, fn) {
        // The two SDKs spell a bound method's debug name as Type$Method
        // and Type.Method. Check the specific class, not the inherited table.
        let arity = fn?.argCount;
        if (fn?.overloadTable) {
            const owner = key.replace("::", ".");
            const pos = fn.overloadTable.findIndex(f =>
                f?.name === owner || f?.name === owner.replace(".", "$"));
            if (pos >= 0) arity = pos;
        }
        names.set(key, arity);
    }
    for (const key of Object.keys(oc)) {
        const type = oc[key];
        // Classes inherit Embind's delete(), while enum types carry values.
        // This excludes runtime helpers such as get_first_emval and BindingError.
        if (typeof type !== "function" || !(type.prototype?.delete || type.values)) continue;
        names.set(key, undefined);
        for (const method of Object.keys(type.prototype || {})) {
            const fn = Object.getOwnPropertyDescriptor(type.prototype, method).value;
            record(key + "." + method, fn);
        }
        for (const method of Object.keys(type)) {
            if (method === "argCount" || method === "values") continue;
            const fn = Object.getOwnPropertyDescriptor(type, method).value;
            record(key + "::" + method, fn);
        }
    }
    console.log(stem, "volume", props.Mass(), "mesh", mesh.IsDone(), "API entries", names.size);
    return names;
}

(async () => {
    const actual = await inspect(built);
    if (process.argv.includes("--compare")) {
        const reference = await inspect(vendor);
        const missing = [...reference.keys()].filter(k => !actual.has(k));
        const added = [...actual.keys()].filter(k => !reference.has(k));
        const methods = [...reference].filter(([, arity]) => Number.isInteger(arity));
        const changed = methods.filter(([key, arity]) => actual.get(key) !== arity);
        console.log("Missing CAD entries", missing.length, missing.slice(0, 12));
        console.log("Additional CAD entries", added.length, added.slice(0, 12));
        console.log("Checked", methods.length, "arities. Mismatches", changed.length, changed.slice(0, 12));
        assert.equal(missing.length, 0);
        assert.equal(changed.length, 0);
    }
})().catch(e => {
    console.error(String(e).slice(0, 500));
    process.exitCode = 1;
});
