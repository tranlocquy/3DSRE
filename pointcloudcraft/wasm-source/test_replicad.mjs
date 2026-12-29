// Exercise the browser builds with the Node supplied by the project SDK.
// Adapt just the Worker messaging contract for the Emscripten 3.1.74 pthread test.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';

const work = new URL('../.local/wasm-source/', import.meta.url);
const vendor = new URL('../.local/src/web/vendor/cdn.jsdelivr.net/npm/replicad-opencascadejs@0.20.2/src/', import.meta.url);
const workers = [];

if (!isMainThread) {
  globalThis.self = globalThis;
  globalThis.name = workerData.name;
  globalThis.WorkerGlobalScope = Object;
  globalThis.location = { href: workerData.url };
  globalThis.postMessage = (...args) => parentPort.postMessage(...args);
  await import(workerData.url);
  parentPort.on('message', data => globalThis.onmessage({ data }));
} else {
  globalThis.Worker = class {
    constructor(url, { name }) {
      const worker = this.worker = new Worker(new URL(import.meta.url), { workerData: { url, name } });
      workers.push(worker);
      worker.on('message', data => this.onmessage({ data }));
    }
    postMessage(...args) { this.worker.postMessage(...args); }
    terminate() { return this.worker.terminate(); }
  };
  try {
    await run(process.argv[2] || 'single');
  } finally {
    await Promise.all(workers.map(worker => worker.terminate()));
  }
}

async function load(base, moduleName) {
  // The older vendor ES module expects these CommonJS globals when hosted by Node.
  globalThis.__dirname = fileURLToPath(base);
  globalThis.require = createRequire(base);
  const { default: factory } = await import(new URL(moduleName + '.js', base));
  const wasm = await WebAssembly.compile(fs.readFileSync(new URL(moduleName + '.wasm', base)));
  return factory({
    pthreadPoolSize: 2,
    locateFile: name => new URL(name, base).href,
    instantiateWasm: (imports, receive) => {
      const instance = new WebAssembly.Instance(wasm, imports);
      receive(instance, wasm);
      return instance.exports;
    },
  });
}

function names(oc) {
  const result = new Set();
  for (const key of Object.keys(oc)) {
    if (!/^[A-Z]|^gp_/.test(key) || /^(BindingError|InternalError|ExitStatus|PThread)$/.test(key)) continue;
    result.add(key);
    const value = oc[key];
    for (const member of Object.keys(value?.prototype ?? {})) result.add(key + '.' + member);
    if (typeof value === 'function') {
      for (const member of Object.keys(value)) result.add(key + '::' + member);
    }
  }
  return result;
}

function exercise(oc) {
  const a = new oc.BRepPrimAPI_MakeBox_2(10, 10, 10).Shape();
  const b = new oc.BRepPrimAPI_MakeBox_2(5, 5, 20).Shape();
  const fuse = new oc.BRepAlgoAPI_Fuse_3(a, b, new oc.Message_ProgressRange_1());
  assert(fuse.IsDone());
  const packet = oc.BRepToolsWrapper.Write(fuse.Shape());
  const restored = oc.BRepToolsWrapper.Read(packet);
  assert(!restored.IsNull());
  const props = new oc.GProp_GProps_1();
  oc.BRepGProp.VolumeProperties_1(restored, props, true, false, false);
  assert(Math.abs(props.Mass() - 1250) < 1e-8, 'Expected union volume 1250');
  return props.Mass();
}

async function run(mode) {
  assert(['single', 'multi'].includes(mode));
  const target = new URL('build-replicad' + (mode === 'multi' ? '-multi' : '') + '/', work);
  const actual = await load(target, 'replicad_' + mode);
  if (mode === 'multi') assert.equal(workers.length, 2, 'Expected two worker threads');
  console.log(mode, 'box union after BREP round trip', exercise(actual), 'workers', workers.length);
  if (process.env.COMPARE_VENDOR === '1') {
    const original = await load(vendor, 'replicad_single');
    console.log('vendor volume', exercise(original));
    const expected = names(original);
    const observed = names(actual);
    const pkg = new URL('replicad/packages/replicad-opencascadejs/src/', work);
    // The source-only backup intentionally excludes npm binaries.
    if (fs.existsSync(new URL('replicad_single.wasm', pkg))) {
      const upstream = await load(pkg, 'replicad_single');
      console.log('npm source tree volume', exercise(upstream));
      assert.deepEqual(expected, names(upstream));
    }
    assert.deepEqual([...expected].filter(key => !observed.has(key)), []);
    console.log('Matched all', expected.size, 'selected runtime names from the vendor build');
  }
}
