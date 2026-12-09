import { NodeIO } from '@gltf-transform/core';
import fs from 'fs';
const io=new NodeIO();
for (const f of process.argv.slice(2)){
  const d=await io.read(f); const a=d.getRoot().listAnimations()[0];
  let tmin=1e9,tmax=0,dts=new Set(),n=0;
  for (const s of a.listSamplers()){ const t=s.getInput().getArray(); n=Math.max(n,t.length); tmin=Math.min(tmin,t[0]); tmax=Math.max(tmax,t[t.length-1]); if(t.length>2) dts.add(+(t[1]-t[0]).toFixed(5)); }
  console.log(f, 'tmin',tmin,'tmax',tmax,'maxkeys',n,'first dts',[...dts].slice(0,5).join(','));
}
