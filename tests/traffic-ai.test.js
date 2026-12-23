import test from "node:test";
import assert from "node:assert/strict";
import {planTraffic} from "../assets/traffic-ai.js";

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

test("cars follow both sides of a widening road without signalling a lane change",()=>{
  for(const sign of [-1,1]){
    const e=car({sign,l:2.03*sign,speed:20});
    const state=player({traffic:[e],d:1700});
    const h={...road,extra:d=>Math.min(2.915,Math.max(0,(d-1000)*sign*.06))};
    for(let step=0;step<80;step++){
      state.time+=.1;
      planTraffic(state,h);
      assert.equal(e.signal,0);
      e.d+=2*sign;
      e.l=(2.033+h.extra(e.d)*.5)*sign;
    }
    assert.ok(e.l*sign>3.48&&e.l*sign<3.50);
  }
});

test("wider passing lane and shoulder leave room for a pickup",()=>{
  const h={...road,extra:()=>2.915};
  const e=car({l:3.49}),state=player({traffic:[e],l:3.49});
  for(let step=0;step<65;step++){
    state.time+=.1;
    planTraffic(state,h);
  }
  assert.ok(e.targetLane<-3.4);
  const f=car({speed:18,l:3.49});
  planTraffic(player({traffic:[f],d:1080,l:3.49,vel:-20}),h);
  assert.ok(f.targetLane>5.8&&f.targetLane+1.25<4.31+2.915);
});

import {signalUniforms,signalLamps} from "../assets/traffic-signals.js";

test("indicators light the correct side of every model and clear on reuse",()=>{
  class Vec{constructor(x,y,z,w){Object.assign(this,{x,y,z,w})}}
  for(let variant=0;variant<15;variant++){
    const params=signalUniforms(variant,Vec);
    const front=params.signalFront.value,rear=params.signalRear.value;
    assert.ok(front.z<0&&rear.z>0);
    for(const [car,time,left,right] of [
      [{signal:-1},0,1,0],[{signal:1},0,0,1],[{hazard:true},0,1,1],
      [{hazard:true},.48,0,0],[{remote:true,hazard:true},0,0,0],[{},0,0,0]
    ]){
      signalLamps({params},car,0,time);
      assert.deepEqual([front.w,rear.w],[left,right]);
    }
  }
});
