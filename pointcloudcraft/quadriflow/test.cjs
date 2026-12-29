// Exercise the same WASI reactor and WASI threads ABI used by the web worker.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { Worker, workerData, isMainThread, parentPort } = require("node:worker_threads");

function torus(n = 48, m = 24) {
    const xyz = [], triangles = [];
    const id = (i, j) => i % n * m + j % m;
    for (let i = 0; i < n; ++i) {
        for (let j = 0; j < m; ++j) {
            const u = 2 * Math.PI * i / n, v = 2 * Math.PI * j / m;
            const r = 10 + 3 * Math.cos(v);
            xyz.push(7 + r * Math.cos(u), 2 + r * Math.sin(u), -1 + 3 * Math.sin(v));
            const a = id(i, j), b = id(i+1, j), c = id(i+1, j+1), d = id(i, j+1);
            triangles.push(a, b, c, a, c, d);
        }
    }
    return { xyz, triangles };
}

function grid(n = 22) {
    const xyz = [], triangles = [];
    const id = (x, y) => x * (n + 1) + y;
    for (let x = 0; x <= n; ++x) {
        for (let y = 0; y <= n; ++y) xyz.push(x, y, 0);
    }
    for (let y = 0; y < n; ++y) {
        for (let x = 0; x < n; ++x) {
            const a = id(x, y), b = id(x+1, y), c = id(x+1, y+1), d = id(x, y+1);
            triangles.push(a, b, c, a, c, d);
        }
    }
    return { xyz, triangles };
}

function binarySTL(file) {
    const stl = readFileSync(file);
    const count = stl.readUInt32LE(80);
    assert.equal(stl.length, 84 + 50 * count, "Expected a binary STL");
    const xyz = [], triangles = [], ids = new Map();
    for (let i = 0; i < count; ++i) {
        for (let j = 0; j < 3; ++j) {
            const at = 96 + 50 * i + 12 * j;
            const point = [0, 4, 8].map(d => stl.readFloatLE(at + d));
            const key = point.join(",");
            if (!ids.has(key)) {
                ids.set(key, xyz.length / 3);
                xyz.push(...point);
            }
            triangles.push(ids.get(key));
        }
    }
    return { xyz, triangles };
}

async function run({ name, module, memory, tid, arg, fixture }) {
    let ex;
    const children = [];
    const buf = () => (memory || ex.memory).buffer;
    const wasi = {
        fd_write(fd, iov, n, written) {
            const d = new DataView(buf());
            let len = 0;
            for (let i = 0; i < n; ++i) {
                const size = d.getUint32(iov + i * 8 + 4, true);
                len += size;
                if (fd === 2 && process.env.QF_VERBOSE) {
                    const offset = d.getUint32(iov + i * 8, true);
                    console.error(Buffer.from(buf(), offset, size).toString());
                }
            }
            d.setUint32(written, len, true);
            return 0;
        },
        fd_prestat_get: () => 8,
        fd_prestat_dir_name: () => 8,
        path_open: () => 76, // ENOTCAPABLE, no filesystem
        clock_time_get(_, __, p) {
            new DataView(buf()).setBigUint64(p, process.hrtime.bigint(), true);
            return 0;
        },
        random_get(p, n) {
            new Uint8Array(buf(), p, n).fill(42);
            return 0;
        },
        proc_exit(code) { throw Error("WASI exit " + code); }
    };
    const imports = {
        wasi_snapshot_preview1: new Proxy(wasi, {get: (target, key) => target[key] || (() => 0)}),
        env: { memory },
        wasi: {
            "thread-spawn"(arg) {
                const tid = children.length + 1;
                const child = new Worker(__filename, { workerData: { module, memory, tid, arg } });
                children.push(new Promise((resolve, reject) => {
                    child.once("message", resolve);
                    child.on("error", reject);
                }));
                return tid;
            }
        }
    };
    ex = new WebAssembly.Instance(module, imports).exports;
    if (tid) {
        parentPort.postMessage("ready");
        ex.wasi_thread_start(tid, arg);
        return;
    }
    ex._initialize();
    assert.equal(ex.qf_run.length, 7);
    if (memory) {
        assert.equal(ex.qf_threads(3), 3);
        assert.equal(children.length, 2);
        await Promise.all(children);
    }
    const { file, shape, faces, flags, seed } = fixture;
    const { xyz, triangles } = file ? binarySTL(file) : shape === "grid" ? grid() : torus();
    const p = ex.qf_alloc(4 * xyz.length), f = ex.qf_alloc(4 * triangles.length);
    new Float32Array(buf(), p, xyz.length).set(xyz);
    new Int32Array(buf(), f, triangles.length).set(triangles);
    const result = ex.qf_run(p, xyz.length/3, f, triangles.length/3, faces, flags, seed);
    ex.qf_free(p);
    ex.qf_free(f);
    const nv = ex.qf_out_nv(), nf = ex.qf_out_nf();
    assert.equal(result, nf);
    const V = new Float32Array(buf(), ex.qf_out_v(), nv * 3).slice();
    const F = new Int32Array(buf(), ex.qf_out_f(), nf * 4).slice();
    const stats = { nv, nf, threads: children.length + 1 };
    if (shape === "grid") {
        assert.equal(nv, 144);
        assert.equal(nf, 121);
        for (let i = 2; i < V.length; i += 3) assert(Math.abs(V[i]) < 1e-5);
    } else if (shape === "torus") {
        assert.equal(nv, 494);
        assert.equal(nf, 494);
        let total = 0;
        for (let i = 0; i < V.length; i += 3) {
            const r = Math.hypot(V[i] - 7, V[i + 1] - 2);
            total += Math.abs(Math.hypot(r - 10, V[i + 2] + 1) - 3);
        }
        stats.meanError = total / nv;
        assert(stats.meanError < 0.5);
    }
    console.log(name, stats);
    assert(nf > 0 && nv > 0);
    assert(V.every(Number.isFinite));
    assert(F.every(i => i >= 0 && i < nv));
    parentPort.postMessage({ V, F });
}

async function check(name, file, mt, fixture) {
    const module = await WebAssembly.compile(readFileSync(file));
    const memory = mt ? new WebAssembly.Memory({initial: 2048, maximum: 65536, shared: true}) : null;
    const host = new Worker(__filename, { workerData: { name, module, memory, fixture } });
    const timeout = setTimeout(() => host.terminate(), 30000);
    try {
        return await new Promise((resolve, reject) => {
            host.once("message", resolve);
            host.once("error", reject);
            host.once("exit", code => reject(new Error(name + " exited early " + code)));
        });
    } finally {
        clearTimeout(timeout);
        await host.terminate();
    }
}

function compare(a, b) {
    const identicalIndices = require("node:util").isDeepStrictEqual(a.F, b.F);
    let maxDelta = a.V.length === b.V.length ? 0 : Infinity;
    if (maxDelta === 0) {
        for (let i = 0; i < a.V.length; ++i)
            maxDelta = Math.max(maxDelta, Math.abs(a.V[i] - b.V[i]));
    }
    console.log({ identicalIndices, maxDelta });
    return identicalIndices && maxDelta < 1e-4;
}

async function main() {
    const dir = path.resolve(__dirname, "../.local/quadriflow");
    const shipped = path.resolve(__dirname, "../.local/src/web/vendor/quadriflow");
    const fixtures = [
        {shape: "torus", faces: 500, flags: 0, seed: 0},
        {shape: "grid", faces: 121, flags: 2, seed: 0}
    ];
    if (process.env.QF_STL) fixtures.push({
        file: process.env.QF_STL,
        faces: Number(process.env.QF_FACES || 1000),
        flags: Number(process.env.QF_FLAGS || 0),
        seed: Number(process.env.QF_SEED || 0)
    });
    for (const fixture of fixtures) {
        console.log(fixture);
        const st = await check("rebuilt", path.join(dir, "qf.wasm"), false, fixture);
        const mt = await check("rebuilt MT", path.join(dir, "qf_mt.wasm"), true, fixture);
        let matches = compare(mt, st);
        if (process.argv.includes("--compare")) {
            for (const multi of [false, true]) {
                const file = multi ? "qf_mt.wasm" : "qf.wasm";
                const ref = await check("shipped " + file, path.join(shipped, file), multi, fixture);
                matches = compare(ref, multi ? mt : st) && matches;
            }
        }
        assert(matches, "Geometry differs");
    }
}

if (isMainThread) main();
else run(workerData);
