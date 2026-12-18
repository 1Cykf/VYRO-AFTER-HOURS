import {trafficWheel} from './traffic-wheel.mjs';
// Run from the project root with meshoptimizer 1.3 installed as a build tool.
// Keep original quantized positions, finish codes and normals on every retained vertex.
// The supplied SVJ uses its native mesh in both slots. See build-svj.py.
import {MeshoptSimplifier as mesh} from 'meshoptimizer';
import {readFileSync,writeFileSync,readdirSync} from 'node:fs';
await mesh.ready;

function encode(vertices,indices){
  const [map,count]=mesh.compactMesh(indices);
  const block=Buffer.alloc(8+16*count+4*indices.length);
  block.writeUInt32LE(count);
  block.writeUInt32LE(indices.length,4);
  for(let i=0;i<map.length;i++)if(map[i]<count)
    vertices.copy(block,8+16*map[i],16*i,16*i+16);
  block.set(new Uint8Array(indices.buffer,indices.byteOffset,indices.byteLength),8+16*count);
  return block;
}

for(const name of readdirSync('models').filter(n=>n!=='aventador-svj.car'&&n.endsWith('.car')&&!n.endsWith('-lite.car'))){
  const path='models/'+name, data=readFileSync(path);
  const lite=[data.subarray(0,28)];
  let offset=28;
  for(const wheel of [false,true]){
    const count=data.readUInt32LE(offset),size=data.readUInt32LE(offset+4);
    offset+=8;
    const vertices=data.subarray(offset,offset+count*16);
    offset+=count*16;
    let indices=new Uint32Array(data.buffer,data.byteOffset+offset,size);
    offset+=size*4;
    const xyz=new Float32Array(count*3);
    const scale=data.readUInt32LE()===827479124?10000:12000;
    for(let i=0;i<count;i++)for(let j=0;j<3;j++)
      xyz[i*3+j]=vertices.readInt16LE(i*16+j*2)/scale;
    if(wheel){
      const spokes=name.startsWith('amg')?12:name.startsWith('ram')?8:name.startsWith('wrangler')?5:10;
      lite.push(trafficWheel(data.readFloatLE(8),scale,spokes));
      continue;
    }
    // Keep glass, paint, metal and lens IDs constant across each triangle.
    // Mixing finish IDs makes the fragment shader select unrelated materials.
    const batches=new Map(),reduced=[];
    const normals=new Float32Array(count*3);
    for(let j=0;j<count;j++)for(let c=0;c<3;c++)
      normals[3*j+c]=vertices.readInt16LE(j*16+6+2*c)/32767;
    for(let i=0;i<indices.length;i+=3){
      const tag=vertices.readInt16LE(16*indices[i]+12);
      if(!batches.has(tag))batches.set(tag,[]);
      batches.get(tag).push(indices[i],indices[i+1],indices[i+2]);
    }
    const budget=17500;
    for(const [tag,batch] of batches){
      const lens=!wheel&&[7,8,9,10,13].includes(tag);
      const target=Math.min(batch.length/3,Math.max(lens?240:48,
        Math.ceil(budget*batch.length/indices.length)));
      const [part]=mesh.simplifyWithAttributes(Uint32Array.from(batch),xyz,3,
        normals,3,[.12,.12,.12],null,3*target,.12,['Permissive','Prune','Sparse']);
      for(const index of part)reduced.push(index);
    }
    const packed=Buffer.from(vertices);
    if(!wheel&&name==='raptor-r.car'){
      // The original groups the arches, bed liner and grille with polished alloy.
      for(let j=12;j<packed.length;j+=16)
        if(packed.readInt16LE(j)===4)packed.writeInt16LE(3,j);
    }
    // Collapsing adjacent faces can leave duplicate coplanar triangles.
    const seen=new Set(),unique=[];
    for(let i=0;i<reduced.length;i+=3){
      const tri=reduced.slice(i,i+3);
      const key=tri.slice().sort((a,b)=>a-b).join(',');
      if(!seen.has(key)){seen.add(key);unique.push(...tri)}
    }
    lite.push(encode(packed,Uint32Array.from(unique)));
    console.log(name,wheel?'wheel':'body',unique.length/3);
  }
  if(offset!==data.length)throw Error('Unexpected mesh data in '+name);
  writeFileSync(path.replace('.car','-lite.car'),Buffer.concat(lite));
}
