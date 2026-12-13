// Re-encode a GLB's vertex/index bufferViews with EXT_meshopt_compression (in place). Usage: node pack.mjs file.glb [...]
import fs from 'fs';
import { MeshoptEncoder } from 'meshoptimizer';
await MeshoptEncoder.ready;
const pad=n=>(n+3)&~3;
for (const fn of process.argv.slice(2)) {
  const b=fs.readFileSync(fn); const jl=b.readUInt32LE(12); const J=JSON.parse(b.slice(20,20+jl).toString());
  const binStart=20+jl+8; const bin=b.slice(binStart, binStart+b.readUInt32LE(20+jl));
  // reorder each primitive for better compression (vertex cache + fetch order)
  for (const m of J.meshes) for (const p of m.primitives){
    const ia=J.accessors[p.indices], iv=J.bufferViews[ia.bufferView];
    const I32=ia.componentType===5125; const raw=bin.slice(iv.byteOffset||0,(iv.byteOffset||0)+iv.byteLength);
    const idx=I32?new Uint32Array(raw.buffer.slice(raw.byteOffset,raw.byteOffset+ia.count*4)):Uint32Array.from(new Uint16Array(raw.buffer.slice(raw.byteOffset,raw.byteOffset+ia.count*2)));
    const [remap,unique]=MeshoptEncoder.reorderMesh(idx,true,true);
    // idx is rewritten in place; remap[old]=new
    const nOld=J.accessors[p.attributes.POSITION].count;
    for (const a of Object.values(p.attributes)){
      const ac=J.accessors[a], v=J.bufferViews[ac.bufferView], st=v.byteStride, o=v.byteOffset||0;
      const src=Buffer.from(bin.slice(o,o+nOld*st)); const dst=Buffer.alloc(unique*st);
      for(let k=0;k<nOld;k++){const r=remap[k]; if(r!==0xffffffff) src.copy(dst,r*st,k*st,k*st+st);}
      dst.copy(bin,o); v.byteLength=unique*st; ac.count=unique;
    }
    const outI=I32?Buffer.from(idx.buffer):Buffer.from(Uint16Array.from(idx).buffer); outI.copy(bin,iv.byteOffset||0);
    if(J.accessors[p.attributes.POSITION].min){ /* min/max unchanged: same set of vertices */ }
  }
  // which views are vertex attributes / indices
  const role={};
  for (const m of J.meshes) for (const p of m.primitives){ for (const a of Object.values(p.attributes)) role[J.accessors[a].bufferView]={mode:'ATTRIBUTES',acc:J.accessors[a]}; role[J.accessors[p.indices].bufferView]={mode:'TRIANGLES',acc:J.accessors[p.indices]}; }
  const out=[]; let off=0; const fbLen=bin.length;
  const push=buf=>{const o=off; out.push(buf); off+=buf.length; const p=pad(off)-off; if(p){out.push(Buffer.alloc(p)); off+=p;} return o;};
  J.bufferViews.forEach((v,i)=>{
    const src=bin.slice(v.byteOffset||0,(v.byteOffset||0)+v.byteLength);
    const r=role[i];
    if(r){
      const stride=r.mode==='TRIANGLES'?(r.acc.componentType===5125?4:2):v.byteStride;
      const count=r.mode==='TRIANGLES'?r.acc.count:r.acc.count;
      const enc=r.mode==='TRIANGLES'?MeshoptEncoder.encodeGltfBuffer(new Uint8Array(src),count,stride,'TRIANGLES'):MeshoptEncoder.encodeGltfBuffer(new Uint8Array(src),count,stride,'ATTRIBUTES');
      const o=push(Buffer.from(enc));
      v.buffer=1; // fallback addressing keeps original offsets
      v.extensions={EXT_meshopt_compression:{buffer:0,byteOffset:o,byteLength:enc.length,byteStride:stride,count,mode:r.mode}};
    } else { const o=push(Buffer.from(src)); v.buffer=0; v.byteOffset=o; }
  });
  J.buffers=[{byteLength:off},{byteLength:fbLen,extensions:{EXT_meshopt_compression:{fallback:true}}}];
  J.extensionsUsed=[...new Set([...(J.extensionsUsed||[]),'EXT_meshopt_compression'])];
  J.extensionsRequired=[...new Set([...(J.extensionsRequired||[]),'EXT_meshopt_compression'])];
  let js=Buffer.from(JSON.stringify(J)); js=Buffer.concat([js,Buffer.alloc(pad(js.length)-js.length,0x20)]);
  const body=Buffer.concat(out);
  const hdr=Buffer.alloc(12); hdr.writeUInt32LE(0x46546C67,0); hdr.writeUInt32LE(2,4); hdr.writeUInt32LE(12+8+js.length+8+body.length,8);
  const c0=Buffer.alloc(8); c0.writeUInt32LE(js.length,0); c0.writeUInt32LE(0x4E4F534A,4);
  const c1=Buffer.alloc(8); c1.writeUInt32LE(body.length,0); c1.writeUInt32LE(0x004E4942,4);
  fs.writeFileSync(fn,Buffer.concat([hdr,c0,js,c1,body]));
}
