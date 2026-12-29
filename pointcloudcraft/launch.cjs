// Label the development window without patching recovered application source.
const {app} = require('electron');
const variant = process.env.PCC_ENGINE;
if (variant && !['rebuilt','source'].includes(variant)) throw Error('Unknown engine');
const buildLabel = variant ? variant + ' engine' : 'local build';
app.once('browser-window-created',(_,win)=>{
  const label = title => 'PointCloudCraft ['+buildLabel+'] • ' + title;
  win.on('page-title-updated',(event,title)=>{
    event.preventDefault();
    win.setTitle(label(title));
  });
  win.once('ready-to-show',()=>{
    if(!win.getTitle().startsWith('PointCloudCraft')) win.setTitle(label(win.getTitle()));
  });
});
require('./.local/' + (variant ? variant + '/' : '') + 'app/main.js');
