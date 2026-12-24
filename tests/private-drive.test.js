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
