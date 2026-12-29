// Use syntax-tree boundaries so code inside template strings and workers is never split.
const fs = require('node:fs');
const path = require('node:path');
const parser = require('./.local/prettier/plugins/acorn.js').parsers.acorn;
const web = path.resolve(process.argv[2]);
const file = path.join(web,'renderer.mjs');
const text=fs.readFileSync(file,'utf8');
const program=parser.parse(text,{});
const starts = new Map(Object.entries({
  Eh:'features-and-booleans',yt:'feature-creation',F$:'sketch-editing',
  Sc:'profiles',jC:'slots-and-sketch-tools',fb:'step-export',Rw:'project-format',
  Sa:'version-and-i18n',fI:'translation-and-ui',RI:'scene-state-and-tool-specs',
  Fs:'cad-commands',Xr:'command-wrappers',Ke:'command-routing',
  iL:'section-tools',bte:'scan-construction',Kte:'automatic-extrude',
  K2:'dimensions-and-fit',NK:'model-analysis',qj:'alignment-and-inspection',
  Hie:'application-bridge',S7:'assistant-integrations',HV:'surface-tools',
  Xp:'body-operations',B5:'opencascade-helpers',ghe:'large-shape-tools'
}));
const parts=[{name:'imports-and-scene',start:0}];
for(const stmt of program.body){
  const symbol=stmt.type==='FunctionDeclaration'?stmt.id.name:stmt.declarations?.[0]?.id?.name;
  if(starts.has(symbol)){
    parts.push({name:starts.get(symbol),start:stmt.start});
    starts.delete(symbol);
  }
}
if(starts.size) throw Error('Unknown bundle version. Missing anchors: '+[...starts.keys()]);
const out=path.join(web,'renderer');
fs.mkdirSync(out);
const names=parts.map(({name,start},i)=>{
  const dest=String(i).padStart(2,'0')+'-'+name+'.js';
  fs.writeFileSync(path.join(out,dest),text.slice(start,parts[i+1]?.start));
  return dest;
});
fs.writeFileSync(path.join(out,'order.json'),JSON.stringify(names,null,2)+'\n');
if(names.map(n=>fs.readFileSync(path.join(out,n),'utf8')).join('')!==text) throw Error('Source changed during split');
fs.unlinkSync(file);
console.log('Verified lossless split:',names.length,'source sections');
