import test from "node:test";
import assert from "node:assert/strict";
import {planTraffic} from "./assets/traffic-ai.js";

// A straight, open road: no bends and no village speed limit.
const road={curve:()=>0,slowZone:()=>false,follow:(gap,speed,lead)=>Math.max(0,lead+(gap-10)*.6)};

const car=extra=>({active:true,wrecked:false,delay:0,sign:1,d:1000,l:2.03,speed:0,desired:20,yaw:0,phase:1,...extra});
const player=extra=>({time:0,d:1012,l:2,vel:0,yaw:0,wrecked:false,parked:false,traffic:[],...extra});

function run(state,seconds){
  for(let t=0;t<seconds;t+=.1){state.time=+(state.time+.1).toFixed(2);planTraffic(state,road)}
}

test("waits behind a stopped car, indicates, then goes round when the road is clear",()=>{
  const e=car();
  const state=player({traffic:[e]});
  run(state,.3);
  assert.equal(e.pass,null,"does not pull out straight away");
  run(state,6);
  assert.ok(e.pass,"starts to go round");
  assert.equal(e.signal,-1,"left indicator on");
  assert.ok(e.laneGoal<0,"heads for the other lane");
});

test("does not go round while an oncoming car is close",()=>{
  const e=car();
  const oncoming=car({sign:-1,d:1090,l:-2.03,speed:18,phase:2});
  const state=player({traffic:[e,oncoming]});
  run(state,6);
  assert.equal(e.pass,null);
  assert.ok(e.laneGoal>1.5,"stays in its own lane");
});

test("pulls over, flashes and honks when the player comes at it in its lane",()=>{
  const e=car({speed:18,d:1000,l:2.03});
  const state=player({d:1080,l:2,vel:-20,traffic:[e]});
  run(state,.3);
  assert.ok(e.laneGoal>2.8,"moves towards the edge");
  assert.ok(e.flashT>0,"flashes its headlights");
  assert.ok(e.targetSpeed<e.speed,"brakes");
  run(state,1);
  assert.equal(e.honk,true,"sounds the horn");
});

test("a crashed car shows hazard lights",()=>{
  const e=car({wrecked:true});
  planTraffic(player({traffic:[e],time:1}),road);
  assert.equal(e.hazard,true);
});

test("normal driving uses no indicators",()=>{
  const e=car({speed:18});
  const state=player({d:1400,vel:20,traffic:[e]});
  run(state,5);
  assert.equal(e.signal,0);
  assert.equal(e.hazard,false);
  assert.equal(e.pass,null);
});
