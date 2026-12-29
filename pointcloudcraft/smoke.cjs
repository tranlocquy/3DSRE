// Integration harness for the local build only. No remote debugging socket.
const { app } = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const base = path.join(__dirname, ".local");
const variant = process.env.PCC_ENGINE;
const prefix = variant ? variant+"-" : "";
const report = { electron: process.versions.electron, errors: [] };
function done(error) {
  if (error) report.error = String(error.stack || error);
  fs.writeFileSync(path.join(base, prefix+"smoke.json"), JSON.stringify(report, null, 2));
  if (report.error) console.error(report.error);
  console.log(JSON.stringify(report).slice(0,1800));
  app.exit(error ? 1 : 0);
}
async function exercise(project, fixture) {
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  for (let i = 0; i < 160 && !window.__sw?.aiRunTool; i++) await sleep(250);
  if (!window.__sw?.aiRunTool) throw Error("Renderer unavailable: "+document.title);
  const call = async (name, params = {}) => {
    const result = await window.__sw.aiRunTool(name, params);
    if (!result || result.error || result.ok === false)
      throw Error(name + ": " + JSON.stringify(result).slice(0, 400));
    return result;
  };
  const initial = await call("get_state");
  if (initial.cadBodies.length || initial.scan) throw Error("Expected an empty test scene");
  await call("new_sketch", {plane:"XY",offset:0});
  await call("sketch_add", {entities:[{type:"rect",center:[0,0],w:20,h:10}]});
  await call("extrude", {length:5,name:"Test block",boolean:"new"});
  const block = await call("check_geometry",{body:"Test block"});
  await call("new_sketch", {plane:"XY",offset:0});
  await call("sketch_add", {entities:[{type:"circle",center:[0,0],r:2}]});
  await call("extrude", {length:6,name:"Through bore",boolean:"cut",target:"Test block"});
  const bored = await call("check_geometry",{body:"Through bore"});
  await call("save_project",{path:project,reason:"Local development smoke test"});
  await call("open_project",{path:project});
  const reopened = await call("check_geometry",{body:"Through bore"});
  const assembly = [];
  if (fixture) {
    await call("open_project",{path:fixture});
    const scene = await call("get_state");
    for (const b of scene.cadBodies.filter(item=>item.visible)) {
      assembly.push(await call("check_geometry",{body:b.name}));
    }
    if (assembly.length!==2 || assembly.some(b=>!b.valid || b.solids!==1 || b.free))
      throw Error("Invalid fixture geometry: "+JSON.stringify(assembly));
  }
  const kernel = await call("kernel_status");
  return {app: initial.app, block, bored, reopened, assembly, native: kernel.native_kernel,
    canvasCount: document.querySelectorAll("canvas").length};
}
setTimeout(()=>done(Error("Launch timed out")),90000);
app.once("browser-window-created", (_,win)=>{
  win.webContents.on("console-message", (details)=>{
    if (details.level === "error" && report.errors.length < 5)
      report.errors.push(String(details.message).slice(0,240));
  });
  win.webContents.on("preload-error", (_e, _path, err)=>done(err));
  win.webContents.once("did-finish-load",async()=>{
    try {
      const project = path.join(base, prefix+"smoke.3dsre");
      const source=path.join(__dirname,"../hook/extended/split/GoTrax-Split-M4.3dsre");
      let fixture=null;
      if (fs.existsSync(source)) {
        fixture=path.join(base,prefix+"fixture.3dsre");
        fs.copyFileSync(source,fixture);
      }
      report.scene=await win.webContents.executeJavaScript("("+exercise.toString()+")(..."+JSON.stringify([project,fixture])+")");
      const b=report.scene.block;
      if (!b.valid || b.solids!==1 || b.free!==0 || Math.abs(b.vol-1000)>0.01)
        throw Error("Unexpected geometry");
      for (const shape of [report.scene.bored, report.scene.reopened]) {
        if (!shape.valid || shape.solids!==1 || shape.free!==0 || Math.abs(shape.vol-(1000-20*Math.PI))>0.01)
          throw Error("Bore volume mismatch");
      }
      if (variant) {
        const expected = path.join(base,variant,"kern","3dsre-kern");
        if (report.scene.native?.path!==expected || !report.scene.native.enabled)
          throw Error("Wrong kernel "+JSON.stringify(report.scene.native));
        const dir=fs.mkdtempSync(path.join(base,"shapes-"));
        try {
          require("node:child_process").execFileSync(path.join(base,"native","fixtures"),[],{cwd:dir});
          const data = name=>fs.readFileSync(name).toString("base64");
          const step=source.replace(/\.3dsre$/,".stp");
          const inputs={bore:data(path.join(dir,"bore.bin")),block:data(path.join(dir,"block.bin")),tool:data(path.join(dir,"tool.bin")),
            step:fs.existsSync(step)?data(step):null};
          const fn=require("./engine-test.cjs");
          report.engine=await win.webContents.executeJavaScript("("+fn.toString()+")("+JSON.stringify(inputs)+")");
        } finally {
          fs.rmSync(dir,{recursive:true,force:true});
        }
      }
      done();
    } catch(e) {done(e);}
  });
});
require("./launch.cjs");
