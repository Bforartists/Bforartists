import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import fs from 'fs'; import path from 'path';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder': MeshoptDecoder});
const [src, dst] = process.argv.slice(2);
function walk(d){ let o=[]; for (const f of fs.readdirSync(d,{withFileTypes:true})){ const p=path.join(d,f.name); if(f.isDirectory()) o=o.concat(walk(p)); else if(p.endsWith('.glb')) o.push(p);} return o;}
let n=0, fail=[];
for (const f of walk(src)) {
  const out = path.join(dst, path.relative(src,f));
  fs.mkdirSync(path.dirname(out),{recursive:true});
  try {
    const doc = await io.read(f);
    for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName==='EXT_meshopt_compression') e.dispose();
    await io.write(out, doc); n++;
  } catch(e){ fail.push([f,String(e)]); }
}
console.log('decoded',n,'failed',JSON.stringify(fail));
