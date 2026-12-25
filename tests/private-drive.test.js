import test from "node:test";
import assert from "node:assert/strict";
import {handleDriveRequest} from "../api/drive.js";

for (const size of [2,3,4,5]) {
  test("Private Drive seats and relay for " + size + " drivers", async () => {
    const request = (op,i,extra={}) => handleDriveRequest({
      room:String(size).repeat(64), key:String(i).repeat(43),
      seat:op==="join"?1:i, op, pin:"1234", ...extra
    });
    assert.equal((await request("create",0,{setup:{size}})).payload.setup.size,size);
    for(let i=1;i<size;i++) {
      assert.equal((await request("admit",0)).status,400);
      assert.equal((await request("join",i)).payload.seat,i);
      assert.equal((await request("join",i)).payload.seat,i);
    }
    assert.equal((await request("join",size)).status,409);
    const start = (await request("admit",0)).payload.start;
    assert.ok(start);
    for(let i=0;i<size;i++) {
      assert.equal((await request("sync",i,{frame:String(i)})).payload.start,start);
    }
    for(let i=0;i<size;i++) {
      const {payload} = await request("resume",i);
      assert.equal(payload.count,size);
      if(size===2) assert.equal(payload.frame,String(1-i));
      else assert.deepEqual(payload.peers.map(p=>p.frame),Array.from({length:size},(_,j)=>String(j)).filter(v=>v!==String(i)));
    }
    await request("close",0);
  });
}

// Vercel runs several copies of the server, and each remembers only what it has seen.
for (const size of [2,4]) {
  test("Private Drive keeps going when every request may reach another copy of the server: " + size + " drivers", async () => {
    const copies = [new Map(),new Map(),new Map()], room = String(size).repeat(63)+"a";
    let turn = 7; const random = n => (turn = turn*1103515245+12345 & 0x7fffffff, (turn>>8) % n);
    const drivers = Array.from({length:size},(_,i)=>({key:String.fromCharCode(97+(i*5)%size).repeat(43),seat:i?1:0,pin:i?String(1000+i):undefined}));
    const ask = async (op,me,extra={}) => {
      const {status,payload} = await handleDriveRequest({op,room,key:me.key,seat:me.seat,
        keep:me.setup&&{setup:me.setup,start:me.start||0,pin:me.pin},...extra},copies[random(3)]);
      if(status===200&&payload.setup) { me.seat=payload.seat; me.setup=payload.setup; me.shown=payload.pin||me.shown;
        if(!me.start&&payload.start&&payload.count===size) me.start=payload.start; me.last=payload; }
      return {status,payload};
    };
    assert.equal((await ask("create",drivers[0],{setup:{size}})).status,200);
    for(const me of drivers.slice(1)) for(let i=0;!me.setup;i++) {
      assert.ok(i<40); await ask("join",me,{pin:me.pin}); await ask("sync",drivers[0]);
    }
    for(let i=0;i<30;i++) for(const me of drivers) assert.equal((await ask("sync",me)).status,200);
    assert.equal(new Set(drivers.map(me=>me.seat)).size,size,"one seat each");
    assert.equal(new Set(drivers.map(me=>me.shown)).size,1,"everyone sees the same digits");
    assert.equal((await ask("admit",drivers[0],{pin:drivers[0].shown})).status,200);
    const heard = drivers.map(()=>new Set());
    for(let i=0;i<60;i++) for(const [n,me] of drivers.entries()) {
      assert.equal((await ask("sync",me,{frame:me.key[0]+i})).status,200);
      for(const f of me.last.peers?.map(p=>p.frame)||[me.last.frame]) if(f) heard[n].add(f[0]);
    }
    assert.equal(new Set(drivers.map(me=>me.start)).size,1); assert.ok(drivers[0].start);
    for(const [n,me] of drivers.entries()) assert.deepEqual([...heard[n]].sort(),drivers.filter(d=>d!==me).map(d=>d.key[0]).sort());
    await ask("close",drivers[0]); let ended=false;
    for(let i=0;i<20&&!ended;i++) ended=(await ask("sync",drivers[1])).status===410;
    assert.ok(ended,"leaving still ends the drive");
  });
}
