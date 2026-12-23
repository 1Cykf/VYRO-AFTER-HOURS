import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,readdirSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {actions,defaultMap,axis,bind,padValue,readConfig} from '../assets/driver.js';

test('keyboard and gamepad defaults are unique and swaps preserve both actions',()=>{
  for(const device of ['key','pad']){
    const map=defaultMap(device),values=Object.values(map).filter(Boolean);
    assert.equal(values.length,new Set(values).size);
    assert.equal(actions.length,Object.keys(map).length);
    const {horn,brake}=map;
    bind(map,'horn',brake);
    assert.equal(map.brake,horn);
    assert.equal(map.horn,brake);
    bind(map,'horn','');
    assert.equal(map.horn,'');
  }
});

test('P recovers, photo mode is gone, and only the old defaults migrate',()=>{
  const keys=defaultMap('key');
  assert.equal(keys.recover,'KeyP');
  assert.equal('photo' in keys,false);
  const saved={key:{...keys,recover:'KeyR',photo:'KeyP'}};
  const played=({photo,...rest})=>rest;
  const original=Object.getOwnPropertyDescriptor(globalThis,'localStorage');
  try{
    Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{getItem:()=>JSON.stringify(saved)}});
    assert.deepEqual(readConfig().key,keys);
    saved.recoveryKeys=1;
    assert.deepEqual(readConfig().key,played(saved.key));
    delete saved.recoveryKeys;
    saved.key.recover='F8';
    assert.deepEqual(readConfig().key,played(saved.key));
  }finally{
    if(original)Object.defineProperty(globalThis,'localStorage',original);
    else delete globalThis.localStorage;
  }
});

test('stick dead zones, response curves and analog triggers',()=>{
  const pad={axes:[-.75,0],buttons:[{value:.4}]};
  assert.equal(padValue(pad,'a0-'),.75);
  assert.equal(padValue(pad,'a0+'),0);
  assert.equal(padValue(pad,'b0'),.4);
  assert.equal(padValue(pad,'b12'),0);
  assert.equal(axis(.05,10,100),0);
  assert.equal(axis(1,15,180),1);
  assert.ok(axis(.6,10,140)<axis(.6,10,100));
});

test('driver settings load safely when storage is unavailable',()=>{
  const cfg=readConfig();
  assert.equal(cfg.traction,true);
  assert.equal(cfg.key.horn,'KeyJ');
});

test('all fifteen NPCs use consistent materials on each triangle',()=>{
  const manifest=JSON.parse(readFileSync('index.html','utf8').match(/id="vyro-packs">([^<]+)/)[1]);
  const pool=gunzipSync(readFileSync(manifest.groups[1][0]));
  const meshes=readdirSync('models').filter(f=>f.endsWith('-lite.car')).map(f=>[f,readFileSync('models/'+f)]);
  for(const id of [3,4,5]){
    const name='models/'+id+'-lite.car';
    const [,offset,size]=manifest.files[name];
    meshes.push([name,pool.subarray(offset,offset+size)]);
  }
  assert.ok(meshes.length>=37);
  for(const [name,data] of meshes){
    let offset=28;
    for(let mesh=0;mesh<2;mesh++){
      const count=data.readUInt32LE(offset),size=data.readUInt32LE(offset+4);
      offset+=8;
      const tags=offset+12;
      offset+=16*count;
      const tag=i=>data.readInt16LE(tags+16*data.readUInt32LE(i));
      for(let i=0;i<size;i+=3,offset+=12){
        if(tag(offset)!==tag(offset+4)||tag(offset)!==tag(offset+8))
          assert.fail(name+' mixes finishes on triangle '+i/3);
      }
    }
    assert.equal(offset,data.length);
  }
});
