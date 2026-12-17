import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {drive,spawn,blocked,readFrame} from "./assets/district.js";
import handler from "./api/drive.js";

test("Porsche wheel bounds stay around the hub at both detail levels",()=>{
  for(const suffix of ["","-lite"]){
    const file=readFileSync("models/porsche911"+suffix+".car");
    const h=36+16*file.readUInt32LE(28)+4*file.readUInt32LE(32);
    let radius=0;
    for(let j=0;j<file.readUInt32LE(h);j++){
      const i=h+8+16*j;
      assert.ok(Math.abs(file.readInt16LE(i)/12000)<.17);
      radius=Math.max(radius,Math.hypot(file.readInt16LE(i+2),file.readInt16LE(i+4))/12000);
    }
    assert.ok(Math.abs(radius-file.readFloatLE(8))<.003);
  }
});
test("drift chains require a moving slide and expire on straightening",()=>{
  for(const drift of [true,false]){
    const p=spawn();
    const step=turn=>drive(p,{turn,throttle:1,brake:0,hand:0},1/120,drift);
    for(let i=0;i<240;i++)step(0);
    assert.equal(p.score,0);
    for(let i=0;i<360;i++)step(1);
    assert.equal(p.score>100,drift);
    assert.equal(p.chain>1,drift);
    for(let i=0;i<240;i++)step(0);
    assert.equal(p.chain,0);
    assert.ok(!blocked(p.x,p.z));
  }
  assert.ok(blocked(150,150)&&blocked(0,400)&&!blocked(0,360));
});
for(const mode of [0,1,2,3,4,99])test("room setup and relay for mode "+mode,async()=>{
  const room=String(mode).padStart(64,"0");
  const call=async(op,seat,extra={})=>{
    const body={op,room,seat,key:String(seat).repeat(43),...extra};
    if(process.env.TEST_LOCAL){
      const response=await fetch("http://127.0.0.1:8220/api/drive",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
      assert.equal(response.status,200);return response.json();
    }
    let data;
    await handler({method:"POST",body},{setHeader(){},status(n){assert.equal(n,200);return this},json(d){data=d}});
    return data;
  };
  await call("create",0,{setup:{mode}});
  const pin="4321";
  const guest=await call("join",1,{pin});
  assert.equal(guest.setup.mode,mode===99?0:mode);
  const start=await call("admit",0,{pin});
  assert.ok(start.start);
  const frame=JSON.stringify([start.start,3,1,1,1,12,24,0,11,.3,150]);
  await call("sync",0,{frame});
  const packet=await call("sync",1);
  assert.equal(readFrame(packet.frame,start.start,0).score,150);
  assert.equal(readFrame(packet.frame,start.start,start.start),undefined);
  await call("close",0);
});

import {newRun,scoreSlide,breakChain,multiplier,sectionScore} from "./assets/road-modes.js";
test("native drifting rewards actual slip, independent of physics step",()=>{
  const scores=[];
  for(const hz of [60,120,240]){
    const run=newRun(2),car={run,vel:21,sideVel:5,rearSlip:.22};
    for(let i=0;i<hz*9;i++)scoreSlide(car,1/hz);
    assert.equal(multiplier(run),5);
    scores.push(run.points);
    assert.match(sectionScore(run),/pts.*total/);
    assert.equal(run.sectionStart,run.points);
    car.sideVel=0;
    for(let i=0;i<hz;i++)scoreSlide(car,1/hz);
    assert.equal(multiplier(run),5);
    for(let i=0;i<hz;i++)scoreSlide(car,1/hz);
    assert.equal(multiplier(run),1);
    assert.equal(run.points,scores.at(-1));
  }
  assert.ok(Math.max(...scores)-Math.min(...scores)<scores[0]*.005);
});
test("no farming on straights, spins, impacts, cruise or Free Roam",()=>{
  for(const change of [{vel:0},{sideVel:0},{rearSlip:0},{sideVel:60},{hitTimer:.1},{autopilot:true},{wrecked:true},{run:newRun(1)}]){
    const car={run:newRun(2),vel:21,sideVel:5,rearSlip:.22,...change};
    scoreSlide(car,.01);
    assert.equal(car.run.points,0);
  }
  const run=newRun(2);
  scoreSlide({run,vel:20,sideVel:5,rearSlip:.2},.05);
  breakChain(run);
  assert.equal(run.chain,0);
  assert.ok(run.points>0);
});

import {cuts,offset,boundary,localLane,forkHint} from "./assets/branches.js";
import {readings} from "./assets/condition.js";

test("all bypasses split and merge with clearance for a vehicle on either road",()=>{
  assert.equal(cuts.length,11);
  let end=0;
  for(const [a,b,peak] of cuts){
    assert.ok(a>end);end=b;
    assert.equal(offset(a),0);assert.equal(offset(b),0);
    assert.equal(offset((a+b)/2),peak);
    assert.equal(forkHint({d:a-32,l:0}).distance,32);
    for(let d=a;d<=b;d+=.5){
      const x=offset(d),s=Math.sign(peak);
      assert.ok(Math.abs(offset(d+.5)-x)<.14);
      assert.equal(localLane(d,x),0);
      for(const l of [s*1.6,x+s*1.6,x-s*1.6]){
        const barrier=boundary(d,l);
        if(barrier)assert.ok(barrier.limit(d)-barrier.sign*l>2);
      }
      if(Math.abs(x)>10){
        const median=boundary(d,x-s);
        assert.equal(median.sign,-s);
        assert.ok(median.limit(d)<0);
      }
    }
  }
});

test("car diagram separates engine, body, brake fade and all four tyre readings",()=>{
  const car={engineDamage:.43,bodyWear:.14,tyreDamage:[0,.13,.25,0],
    ride:{wheels:[{rotorC:70},{rotorC:55},{pressure:.63},{burst:true}],rearFade:.2,frontFade:.05}};
  assert.deepEqual(readings(car),{tyres:[100,87,63,"BURST"],engine:57,body:86,brakes:80,temp:70,alignment:0});
  assert.deepEqual(readings({}).tyres,[100,100,100,100]);
});
