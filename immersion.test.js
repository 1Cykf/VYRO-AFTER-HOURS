import {test} from 'node:test';
import assert from 'node:assert/strict';
import {drivetrain} from './assets/immersion.js';
import {wiper,sunlight} from './assets/tour.js';
import {phase,trafficStep} from './assets/city.js';
import {padValue} from './assets/driver.js';
import {fitBlades} from './assets/blades.js';
import {distantWheel} from './assets/distant-wheels.js';
test('traffic shares indexed low-detail tyres with valid bounds',()=>{
  class Geometry{setIndex(i){this.index=i}setAttribute(k,v){this[k]=v}}
  class Attribute{constructor(array,n){this.array=array;this.count=array.length/n}}
  const car={wheel:{},radius:.35};
  const g=distantWheel(car,Geometry,Attribute);
  assert.equal(g,distantWheel(car,Geometry,Attribute));
  assert.equal(g.position.count,g.finish.count);
  assert.equal(g.position.count,g.normal.count);
  assert.ok(Math.max(...g.index)<g.position.count);
  assert.ok(g.index.length<300);
});

const state=()=>({tour:{transmission:2,lug:0,clutch:0,boost:0,litres:1},gear:1,started:true});
test('wheel pedal centred on +1 gives full travel down to -1',()=>{
  assert.equal(padValue({axes:[1]},'a0-',[1]),0);
  assert.equal(padValue({axes:[0]},'a0-',[1]),.5);
  assert.equal(padValue({axes:[-1]},'a0-',[1]),1);
});
test('new blades preserve cabin triangles and only add eight triangles per cabin',()=>{
  class Attribute{constructor(array,itemSize){Object.assign(this,{array,itemSize,count:array.length/itemSize})}}
  for(const id of [0,1,2,9,10,11,12,13,14]){
    const cabin={index:new Attribute(new Uint32Array([0,1,2]),1),attributes:{},
      setAttribute(k,v){this.attributes[k]=v},setIndex(v){this.index=v}};
    for(const key of ['position','normal','uv','finish']){
      const n=key==='uv'?2:3;
      cabin.setAttribute(key,new Attribute(new Float32Array(n*3),n));
    }
    fitBlades({cabin},id,Attribute);
    assert.equal(cabin.index.count,27);
    assert.deepEqual([...cabin.index.array.slice(0,3)],[0,1,2]);
    for(const a of Object.values(cabin.attributes))assert.equal(a.count,19);
    assert.equal(Math.max(...cabin.index.array),18);
  }
});
test('manual stalls when lugging, restarts with clutch and gas, no torque while disengaged',()=>{
  const s=state();
  drivetrain(s,.4,0,0,1,8000,0);
  assert.equal(s.tour.free,0);
  s.tour.clutch=1;
  drivetrain(s,.1,0,.5,0,8000,0);
  assert.equal(s.tour.stalled,false);
  assert.equal(s.tour.link,0);
  assert.equal(s.tour.free,4450);
});
test('brake launch holds revs, releases torque and times out',()=>{
  const s=state();s.tour.launch=1;
  drivetrain(s,.1,0,1,1,8000,0);
  assert.ok(s.tour.free>4000);
  assert.equal(s.tour.link,0);
  drivetrain(s,.1,0,1,0,8000,0);
  assert.equal(s.tour.link,1);
  assert.ok(s.tour.boost>0);
  drivetrain(s,1,10,1,0,8000,2400);
  assert.equal(s.tour.boost,0);
});
test('fuel floors at zero and stops drive until refuelled',()=>{
  const s=state();s.tour.fuel=1;
  drivetrain(s,500,35,1,0,8000,5000);
  assert.equal(s.tour.litres,0);assert.equal(s.tour.link,0);
  s.tour.litres=45;drivetrain(s,.1,35,1,0,8000,5000);
  assert.equal(s.tour.link,1);
});
test('wipers park when disabled, auto responds to rain and high outruns low',()=>{
  assert.equal(wiper(.95,.1,1,1),0);
  assert.equal(wiper(0,.1,0,0),0);
  assert.ok(wiper(0,.1,0,1)>0);
  assert.ok(wiper(0,.1,4,0)>wiper(0,.1,3,0));
});
test('daylight wraps and changes at dawn',()=>{
  const f={cycle:1,hour:0};
  assert.equal(sunlight(f,0),0);assert.equal(sunlight(f,90),.5);
  assert.equal(sunlight(f,180),1);assert.equal(sunlight(f,360),0);
});
test('traffic stops in both directions on red and yields to the player',()=>{
  for(const sign of [-1,1]){
    const a={x:sign*2,z:sign*25,sign,speed:13};
    for(let j=0;j<300;j++)trafficStep(a,14,.02,{x:20,z:0});
    assert.ok(Math.abs(a.z)>=14);
    const at=a.z;
    trafficStep(a,24,.02,{x:a.x,z:sign*10});
    assert.equal(a.z,at);
    trafficStep(a,24,.02,{x:20,z:0});
    assert.ok(Math.abs(a.z)<Math.abs(at));
  }
  assert.equal(phase(11),'amber');
});
