import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';

// Triangles of the cabin mesh with one surface code, as corners in metres.
function surface(name,code){
  const b=gunzipSync(readFileSync(`models/${name}-cockpit.bin`)),nv=b.readUInt32LE(20),ni=b.readUInt32LE(24),out=[];
  for(let i=0,o=28+16*nv;i<ni;i+=3,o+=12){
    const at=[0,4,8].map(k=>28+16*b.readUInt32LE(o+k));
    if(b[at[0]+9]===code)out.push(at.map(a=>[0,2,4].map(k=>b.readInt16LE(a+k)/12000)));
  }
  return out;
}
const mid=tris=>[0,1,2].map(k=>{const v=tris.flat().map(p=>p[k]);return (Math.min(...v)+Math.max(...v))/2});

test('both door mirrors are live, one the mirror image of the other',()=>{
  for(const name of ['ram-trx','raptor-r','g700','aventador-svj','wrangler','defender-130','ferrari-599xx','koenigsegg-jesko','viper-acr','corvette-c8','ferrari-f40-lm','lamborghini-veneno','aston-db5']){
    const glass=surface(name,25),sides=[-1,1].map(s=>glass.filter(t=>t.every(p=>p[0]*s>0)));
    assert.ok(sides[0].length&&sides[1].length,name);
    const [l,r]=sides.map(mid);
    assert.ok(Math.abs(l[0]+r[0])<.04&&Math.abs(l[1]-r[1])<.03&&Math.abs(l[2]-r[2])<.04,name+' '+l+' '+r);
  }
});

test('the inside mirrors added to three cars face the driver on the left',()=>{
  for(const name of ['wrangler','defender-130','koenigsegg-jesko']){
    const [a,b,c]=surface(name,24)[0],u=b.map((v,k)=>v-a[k]),v=c.map((w,k)=>w-a[k]);
    const x=u[1]*v[2]-u[2]*v[1],z=u[0]*v[1]-u[1]*v[0];
    assert.ok(x/z<-.2&&x/z>-.45,name+' '+x/z);
  }
});

test('the live map lies on the car\'s own screen, not across the driver',()=>{
  for(const name of ['aston-valour','aston-valiant','rolls-royce-ghost','land-cruiser-300']){
    const map=surface(name,21);
    assert.equal(map.length,2,name);
    assert.ok(Math.abs(mid(map)[0])<.06,name+' '+mid(map));
  }
});
