// Runs inside the isolated local renderer. Exercise the desktop bridge and
// optional CAD libraries separately so a fallback cannot mask a missing helper.
async function verifyEngine(inputs) {
  const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const cut = await window.desktop.kernBool({
    op:"cut", a:bytes(inputs.block), tools:[bytes(inputs.tool)], fuzzy:[0]
  });
  if (!cut.valid || cut.vol!==500) throw Error('IPC cut failed '+cut.error);
  const volume = await window.desktop.kernOp({args:["vol","$A"],a:cut.data});
  if (!volume.valid || volume.vol!==500 || volume.solids!==1 || volume.free!==0)
    throw Error('IPC volume check failed '+JSON.stringify(volume));
  const mesh = await window.desktop.kernOp({args:["mesh","$A","$OUT","0.1","0.3"],a:cut.data});
  if (!mesh.ok || new DataView(mesh.data.buffer,mesh.data.byteOffset).getUint32(0,true)!==6)
    throw Error('IPC mesh check failed '+mesh.error);

  const exchange = async (oc) => {
    const shape = new oc.BRepPrimAPI_MakeBox_2(20,10,5).Shape();
    if (!oc.BinTools.Write_3(shape,"/block.bin",new oc.Message_ProgressRange_1()))
      throw Error("WASM BRep writer failed");
    const a = oc.FS.readFile("/block.bin");
    oc.FS.unlink("/block.bin");
    const reply = await window.desktop.kernBool({op:"cut",a,tools:[bytes(inputs.bore)]});
    if (!reply.valid) throw Error("Native bore cut failed "+reply.error);
    oc.FS.writeFile("/drilled.bin",reply.data);
    const drilled = new oc.TopoDS_Shape();
    if (!oc.BinTools.Read_2(drilled,"/drilled.bin",new oc.Message_ProgressRange_1()) || drilled.IsNull())
      throw Error("WASM failed to load the native result");
    oc.FS.unlink("/drilled.bin");
    const mass = new oc.GProp_GProps_1();
    oc.BRepGProp.VolumeProperties_1(drilled,mass,false,false,false);
    const vol = mass.Mass();
    if (Math.abs(vol - (1000 - 20*Math.PI))>1e-6 || Math.abs(vol - reply.vol)>1e-6)
      throw Error("Unexpected exchanged volume "+vol);
    return vol;
  };
  const primaryVolume = await exchange(window.__oc);
  const base = "https://cdn.jsdelivr.net/npm/";
  // Instantiate the worker variant with the renderer's URL and Blob conventions.
  const rep = base+"replicad-opencascadejs@0.20.2/src/";
  const worker = await (await fetch(rep+"replicad_multi.worker.js")).text();
  const url = URL.createObjectURL(new Blob([worker],{type:"text/javascript"}));
  const mt = await (await import(rep+"replicad_multi.js")).default({
    pthreadPoolSize:2, mainScriptUrlOrBlob:rep+"replicad_multi.js",
    locateFile:name=>name.endsWith(".worker.js") ? url : rep+name
  });
  const first = new mt.BRepPrimAPI_MakeBox_2(10,10,10).Shape();
  const second = new mt.BRepPrimAPI_MakeBox_2(5,5,20).Shape();
  const fuse = new mt.BRepAlgoAPI_Fuse_3(first,second,new mt.Message_ProgressRange_1());
  if (!fuse.IsDone() || fuse.Shape().IsNull()) throw Error("Replicad multi fuse failed");
  const multiVolume = await exchange(mt);
  URL.revokeObjectURL(url);
  const ocUrl = base+"opencascade.js/dist/";
  const full = await (await import(ocUrl+"opencascade.full.js")).default({locateFile:n=>ocUrl+n});
  const solid = new full.BRepPrimAPI_MakeBox_2(20,10,5).Shape();
  if (solid.IsNull()) throw Error("opencascade.full made a null box");
  const writer = new full.STEPControl_Writer_1();
  writer.Transfer(solid,full.STEPControl_StepModelType.STEPControl_AsIs,true,new full.Message_ProgressRange_1());
  writer.Write("/box.stp");
  const step = full.FS.readFile("/box.stp");
  full.FS.unlink("/box.stp");
  const importUrl = base+"occt-import-js@0.0.23/dist/";
  await new Promise((resolve,reject)=>{
    const s=document.createElement("script");
    s.src=importUrl+"occt-import-js.js";
    s.onload=resolve;
    s.onerror=()=>reject(Error("Cannot load STEP importer"));
    document.head.appendChild(s);
  });
  const importer = await window.occtimportjs({locateFile:n=>importUrl+n});
  const read = (data, count) => {
    const r = importer.ReadStepFile(data,null);
    if (!r.success || r.meshes.length!==count)
      throw Error("Unexpected STEP import mesh count "+r.meshes?.length);
    return r.meshes.map(m=>m.index.array.length/3);
  };
  const box = read(step,1);
  if (box[0]!==12) throw Error("Unexpected triangulation "+box);
  const assembly = inputs.step ? read(bytes(inputs.step),2) : [];
  return {volume,primaryVolume,multiVolume,meshBytes:mesh.data.length,stepBytes:step.length,box,assembly,
    replicadThreads:window.__ocThreads||1, multiFuse:true};
}
module.exports = verifyEngine;
