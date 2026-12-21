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

import {cuts,offset,boundary,localLane,forkHint,offRoad,roadContact,buildCuts} from "./assets/branches.js";
import {readings} from "./assets/condition.js";

test("all bypasses split and merge with clearance for a vehicle on either road",()=>{
  assert.equal(cuts.length,29);
  // One side road per bypass: never more than two ways at a fork.
  assert.equal(cuts.filter(c=>c.other).length,0);
  let end=0;
  for(const cut of cuts){
    const [a,b,peak]=cut;
    assert.ok(a>end);end=b;
    // The torii road is the one that never comes back. It has its own tests.
    const leaves=gates.includes(cut);
    assert.equal(offset(a),0);
    if(!leaves){assert.equal(offset(b),0);assert.equal(offset((a+b)/2),peak)}
    assert.equal(forkHint({d:a-32,l:0}).distance,32);
    for(let d=a;d<=b-(leaves?1:0);d+=.5){
      const x=offset(d),s=Math.sign(peak);
      assert.ok(Math.abs(offset(d+.5)-x)<(leaves?.26:.23));
      assert.equal(localLane(d,x),0);
      for(const l of [s*1.6,x+s*1.6,x-s*1.6]){
        const barrier=boundary(d,l);
        if(barrier)assert.ok(barrier.limit(d)-barrier.sign*l>2);
      }
      if(Math.abs(x)>10&&offRoad(d,x*.5)){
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

import {stepOut,walk,insideCar} from "./assets/on-foot.js";

const roads=cuts;
const hull=[[-2.4,-1],[-2.4,1],[2.4,-1],[2.4,1],[0,1],[0,-1]];
const straight=()=>0;
test("drivable two-way forks and solid divider ends in both directions",()=>{
  assert.equal(roads.length,29);
  for(const route of roads){
    const [a,b,peak]=route;
    const side=Math.sign(peak);
    const leaves=gates.includes(route);
    for(let d=a;d<=b-(leaves?6:0);d+=.5){
      const l=offset(d,route);
      assert.equal(localLane(d,l),0);
      assert.ok(!offRoad(d,l,1.1));
      assert.ok(!offRoad(d,l+(4.15+route.pad)*side));
      assert.ok(offRoad(d,l+(4.5+route.pad)*side*(leaves?1.13:1)));
      const yaw=Math.atan(offset(d+.5,route)-offset(d-.5,route));
      for(const turn of [yaw,yaw+Math.PI]){
        assert.equal(roadContact({d,l,yaw:turn},hull,straight,straight),undefined);
      }
    }
    // A divider, once it starts, runs unbroken until the merge.
    assert.ok(route.islands.length<=1);
    for(const [start,end] of route.islands){
      const d=(start+end)/2,l=offset(d,route)/2;
      assert.ok(offRoad(d,l));
      const hit=roadContact({d:start-2.3,l:offset(start,route)/2,yaw:0},[[2.4,0]],straight,straight);
      assert.ok(hit&&hit.nx>.99);
    }
  }
});

test("every road triangle connects adjacent survey rows even at a crossing",()=>{
  class Builder{
    pos=[];
    vertex(p){this.pos.push(...p);return this.pos.length/3-1}
    quad(...indices){
      const pts=indices.slice(0,4).map(i=>this.pos.slice(i*3,i*3+3));
      assert.ok(pts.flat().every(Number.isFinite));
      const rows=pts.map(p=>p[0]);
      assert.ok(Math.max(...rows)-Math.min(...rows)<=2);
      assert.ok(Math.max(...pts.map(p=>p[1]))-Math.min(...pts.map(p=>p[1]))<4);
    }
    box(){}
    face(){}
    packet(){return {index:[]}}
  }
  const groups=[];
  const game={scene:{add:g=>groups.push(g)},u:{openCuts:{value:0}},nature:{}};
  const metal={geometry:{attributes:{position:{count:0}},setAttribute(){}}};
  const update=buildCuts(game,{point:(d,x,y)=>[d,x,y],heading:straight,Builder,
    chunk:()=>({getObjectByName:()=>metal,updateMatrixWorld(){}}),Attribute:class{}});
  assert.equal(groups.length,29);
  update({d:840,run:{mode:1}});
  assert.equal(groups.filter(g=>g.visible).length,1);
  update({d:840,run:{mode:2}});
  assert.ok(groups.every(g=>!g.visible));
  assert.equal(game.u.openCuts.value,0);
});

test("walking uses the open door and cannot pass through the car or the rail",()=>{
  const car={x:-3.25,z:-20,yaw:0};
  const blocked=(x,z)=>offRoad(-z,x,.32);
  const w=stepOut(car,blocked);
  assert.ok(w.x>car.x);
  const input={turn:0,look:0,hand:true,throttle:1,brake:0};
  for(let i=0;i<75;i++)walk(w,car,input,1/60,blocked);
  assert.ok(w.x>car.x&&!insideCar(w.x,w.z,car));
  for(let i=0;i<200;i++)walk(w,car,{...input,throttle:0,brake:1},1/60,blocked);
  assert.ok(w.x>3.8&&!blocked(w.x,w.z));
});

import {roads as streets,squares,junction,nearest,initSurvey,projectPoint,localXZ,grade} from "./assets/crossroads.js";
import {spawnSync} from "node:child_process";

test("both street networks connect to the pass and stay open for a full vehicle",()=>{
  const nodes=new Map([[String([0,junction]),[]]]);
  for(const {x,y} of squares)nodes.set(String([x,y]),[]);
  const h=.36,c=Math.cos(h),s=Math.sin(h);
  class Point{
    set(x,y,z){Object.assign(this,{x,y,z});return this}
    clone(){return new Point().set(this.x,this.y,this.z)}
  }
  initSurvey((d,x=0,e=0,p=new Point())=>p.set(x*c+d*s,70+e,x*s-d*c),()=>h);
  for(const road of streets){
    const {path}=road,a=String(path[0]),b=String(path.at(-1));
    nodes.get(a).push(b);nodes.get(b).push(a);
    for(let i=1;i<path.length;i++){
      const [l,d]=path[i],[u,v]=path[i-1];
      assert.ok(Math.hypot(l-u,d-v)<=2.001);
      assert.ok(nearest(l,d).dist<1e-6);
      const p=projectPoint(d,l),[x,y]=localXZ(p.x,p.z);
      assert.ok(Math.hypot(x-l,y-d)<.001);
      assert.ok(Math.hypot(...grade(d,l))<.18);
      for(const yaw of [Math.atan2(l-u,d-v),Math.atan2(u-l,v-d)]){
        assert.ok(!roadContact({d,l,yaw},hull,()=>h,straight),road.name);
      }
    }
  }
  const seen=new Set([String([0,junction])]);
  for(const key of seen){
    assert.ok(nodes.get(key).length>=2);
    for(const other of nodes.get(key))seen.add(other);
  }
  assert.equal(seen.size,nodes.size);
  for(const side of [-1,1]){
    const extent=Math.max(...streets.flatMap(r=>r.path.map(([l])=>side*l)));
    assert.ok(extent>(side<0?1700:1900));
    assert.ok(offRoad(junction+6,side*42));
    assert.ok(!offRoad(junction,side*42));
  }
  for(let d=76;d<=100;d+=.2)assert.ok(!roadContact({d,l:1.4,yaw:0},hull,()=>h,straight));
});

function runGame(checks){
  // Run the bundled simulator without launching the WebGL application.
  const body=readFileSync("assets/index-CobbB2bV.js","utf8");
  assert.match(body,/oL\(\);\s*$/);
  const script=`
    import assert from "node:assert/strict";
    const document={createElement:()=>({relList:{supports:()=>true}}),getElementById:()=>({})};
    const window={},location=new URL("http://localhost/");
    ${body.slice(0,body.lastIndexOf("oL();"))}
    ${checks}`;
  const result=spawnSync(process.execPath,["--input-type=module"],{cwd:"assets",input:script,encoding:"utf8"});
  assert.equal(result.status,0,result.stderr.slice(-1000));
}

test("native Free Roam steering, recovery and peer positions work at right angles to the pass",()=>{
  runGame(`
    for(const side of [-1,1]){
      const car=new PR();
      car.select(3);
      car.reset(84);
      Object.assign(car,{run:{mode:1},vel:6});
      let turned=false;
      for(let i=0;i<430;i++){
        if((car.yaw+roadHeading(car.d,car.l)-Ct(88))*side>1.46)turned=true;
        O7(car,{turn:turned?0:side,throttle:.065},1/120);
        Lh(car);
      }
      assert.ok(side*car.l>16&&Math.abs(car.d-88)<1);
      assert.equal(car.bodyWear,0);
      car.recover();
      assert.ok(side*car.l>16&&Math.abs(car.d-88)<.01);
      car.reset(88);
      Object.assign(car,{run:{mode:1},l:side<0?-676:790,yaw:side*Math.PI/2});
      for(let i=0;i<500;i++){O7(car,{throttle:1},1/120);Lh(car)}
      assert.ok(side*car.l>(side<0?726:830)&&Math.abs(car.d-88)<1);
      assert.equal(car.bodyWear,0);
      const packet=[1,1,0,0,0,0,0,car.d,car.l,car.vel,car.sideVel,car.yaw,car.rot,car.steer,0,0,0,0,0,0,0,0,0,0,0,[]];
      const peer=v3(JSON.stringify(packet));
      assert.equal(peer.l,car.l);
      f5(peer,.05);
      assert.ok(side*(peer.l-car.l)>0);
      packet[8]=1e5;
      assert.equal(v3(JSON.stringify(packet)),null);
    }`);
});

import {gates,gateAt,forksOpen,forkLane,torii,passTorii,noSignal} from "./assets/branches.js";
import {valley,setValley} from "./assets/valley.js";

test("the everyday road opens the torii roads and nothing else",()=>{
  const road={run:{mode:0,gates:true}},roam={run:{mode:1}},race={run:{mode:0}};
  for(const cut of cuts){
    const gate=gates.includes(cut),mid=(cut[0]+cut[1])/2,at={d:mid,l:offset(mid,cut)};
    assert.equal(forksOpen({...at,...road}),gate);
    assert.equal(forkLane({...at,...road}),gate?offset(at.d,cut):0);
    assert.ok(forksOpen({...at,...roam}));
    assert.ok(!forksOpen({...at,...race}));
    assert.equal(!!forkHint({d:cut[0]-20,l:0,...road}),gate||gates.some(([a,b])=>cut[0]-20>=a-400&&cut[0]-20<b));
    assert.equal(forkHint({d:cut[0]-20,l:0,...race}),null);
  }
});

test("the torii road leaves the bridge for good and only its tunnel reaches Sakura Pass",()=>{
  assert.equal(gates.length,1);
  const [cut]=gates;
  let last=0;
  for(let d=cut[0]+1;d<=cut[1];d++){
    const x=offset(d,cut);
    assert.ok(x>last,"never turns back towards the bridge");
    last=x;
  }
  assert.ok(offset(torii.portal,cut)>40);
  assert.ok(torii.portal<torii.leave&&torii.leave<cut[1]&&cut[1]<torii.arrive&&torii.arrive<torii.mouth);
  const car={mode:"drive",run:{gates:true},d:torii.leave,l:1.9,yaw:0};
  assert.equal(passTorii(car),0,"the main road carries straight on");
  assert.ok(gateAt(840,offset(840,cut)));
  Object.assign(car,{l:offset(torii.leave,cut)+2,yaw:.46});
  assert.equal(passTorii(car),1);
  assert.ok(Math.abs(car.d-torii.arrive)<1.5);
  assert.ok(Math.abs(car.l)<2.1&&Math.abs(car.yaw)<.01);
  valley.road=true;
  assert.equal(passTorii(car),0);
  assert.ok(!forksOpen({...car,d:800}));
  car.d=torii.arrive-2;car.yaw=Math.PI;
  assert.equal(passTorii(car),-1);
  assert.ok(car.d<torii.leave&&Math.abs(car.l-offset(car.d,cut))<2.6);
  valley.road=false;
  assert.equal(passTorii(car),0);
  // Going there and back again ends where it began, to the centimetre.
  for(const across of [-3,0,3]){
    const from={d:torii.leave+.3-across*.4,l:offset(torii.leave,cut)+across,yaw:.5};
    Object.assign(car,from);
    assert.equal(passTorii(car),1);
    const s=car.d-torii.arrive;
    assert.ok(s>=0&&Math.abs(car.l-across)<1);
    valley.road=true;car.d-=3;
    assert.equal(passTorii(car),-1);
    const k=Math.hypot(1,torii.slope);
    assert.ok(Math.abs(car.d+3/k-from.d)<.01&&Math.abs(car.l+3*torii.slope/k-from.l)<.01&&Math.abs(car.yaw-from.yaw)<1e-9);
    valley.road=false;
  }
  assert.equal(passTorii({...car,mode:"trial",run:{mode:0},d:torii.leave}),0);
});

test("the map has no signal from the torii turn until the far side of the tunnel",()=>{
  const cut=gates[0],run={mode:0,gates:true},at=(d,x=0,yaw=.46)=>noSignal({run,d,l:x+(valley.road?0:offset(d,cut)),yaw});
  valley.road=false;
  assert.ok(!noSignal({run,d:cut[0]-5,l:1.9,yaw:0}));
  for(let d=cut[0];d<torii.mouth;d+=5)assert.ok(!noSignal({run,d,l:1.9,yaw:0}),"main road at "+d);
  for(let d=cut[0]+75;d<cut[1];d+=5)assert.ok(at(d,-2)&&at(d,2),"torii road at "+d);
  assert.ok(!noSignal({run:{mode:0},d:900,l:offset(900,cut),yaw:.46}));
  // Coming back it stays lost in the tunnel and returns in the open.
  assert.ok(at(torii.portal+5,0,Math.PI+.46)&&!at(torii.portal-5,0,Math.PI+.46));
  valley.road=true;
  assert.ok(at(torii.arrive)&&at(torii.mouth-1)&&!at(torii.mouth+1));
  valley.road=false;
});

test("a car drives through the torii tunnel and back without touching anything",()=>{
  runGame(`
    for(const speed of [14,24,34])for(const back of [false,true]){
      const seen=[],car=new PR((name,x)=>{
        if(name==="torii"){seen.push(x);setValley(x>0);selectDriftRoad(x>0?"sakura":false)}
        if(name==="impact")seen.push("impact at "+car.d);
      });
      if(back){setValley(1);selectDriftRoad("sakura")}
      car.trafficEnabled=false;car.reset(back?1100:690);
      Object.assign(car,{run:{...newRun(0),gates:true},vel:speed,started:true,l:back?-1.9:1.9,yaw:back?Math.PI:0});
      const way=back?-1:1,lane=way*1.9;
      for(let i=0;i<1500&&(back?car.d>705:car.d<1160);i++){
        const side=d=>!valley.road&&d>718&&car.d<940?bridgeOffset(Math.min(930,d),gates[0])+Math.max(0,d-930)*.5:0;
        const reach=6+car.vel*.55,to=car.d+way*reach*.93;
        const aim=Math.atan2(side(to)+lane-car.l,to-car.d)-car.yaw,off=Math.atan2(Math.sin(aim),Math.cos(aim));
        car.tick({turn:N(2*Math.sin(off)/reach*car.vel**2/9+off*1.4,-1,1),throttle:car.vel<speed?.6:0,brake:0,hand:0},1/60);
      }
      assert.deepEqual(seen,[way],speed+" "+back);
      assert.equal(valley.road,!back);
      setValley(0);selectDriftRoad(false);
    }
  `);
});

test("Sakura Pass has bends of its own, leaves the pass as it was",()=>{
  runGame(`
    const original=roadTables.map(row=>row.slice());
    assert.ok(selectDriftRoad("sakura"));
    assert.ok(valley.road);
    for(const [a,b] of [...driftFixed,[700,1050]])
      for(let d=Math.max(0,a);d<=Math.min(Nt,b);d++)
        for(let i=0;i<roadTables.length;i++)assert.equal(roadTables[i][Oa+d],original[i][Oa+d]);
    for(let start=0;start<Nt;start+=Ci){
      let changed=0;
      for(let d=start;d<start+Ci;d++){
        assert.ok(Math.abs(Ne(d))/stationScale(d)<1/29);
        if(Math.abs(e0[Oa+d]-original[0][Oa+d])>.5)changed++;
      }
      assert.ok(changed>100);
    }
    const far={d:2000,run:{mode:1}};
    assert.ok(!forksOpen(far));
    selectDriftRoad(false);
    assert.ok(forksOpen(far));
    assert.deepEqual(roadTables,original);
  `);
});

test("the everyday road comes round to the start at speed and events still finish",()=>{
  runGame(`
    for(const [mode,run] of [["drive",{mode:0,gates:true}],["drive",{mode:1}],["trial",{mode:0}]]){
      const events=[],car=new PR((t,e)=>events.push([t,e]));
      car.trafficEnabled=false;
      car.reset(23900,mode);
      Object.assign(car,{run:{...newRun(0),...run},vel:30,started:true});
      for(let i=0;i<600&&!events.some(e=>e[0]==="lap"||e[0]==="finish");i++)car.tick({turn:0,throttle:.3,brake:0,hand:0},1/60);
      if(mode==="trial"){assert.ok(car.finished);continue}
      assert.deepEqual(events.filter(e=>e[0]==="lap"),[["lap",2]]);
      // It changes place inside the tunnel, well before the mouth.
      assert.ok(!car.finished&&car.d>=lapStart&&car.d<lapStart+2&&car.vel>12&&car.sector===0);
      assert.equal(Jr(car.d),0,"no tunnel light until the scenery is built");
      Object.assign(car,{yaw:0,l:1.9});
      for(let i=0;i<60;i++)car.tick({turn:0,throttle:.3,brake:0,hand:0},1/60);
      assert.ok(car.d>lapStart+15);
      car.vel=-5;car.throttle=0;
      for(let i=0;i<900;i++)car.tick({turn:0,throttle:0,brake:1,hand:0},1/60);
      assert.ok(car.d>lapStart,"reversing never leaves the tunnel the wrong way");
    }
  `);
});

test("Drift adds linked bends in all six sections and restores the pass exactly",()=>{
  runGame(`
    import {runInNewContext} from "node:vm";
    const baseline=roadTables.map(row=>row.slice());
    assert.ok(selectDriftRoad(true));
    for(const [a,b] of driftFixed){
      for(let d=a;d<=b;d++){
        for(let i=0;i<roadTables.length;i++)
          assert.equal(roadTables[i][d+Oa],baseline[i][d+Oa]);
      }
    }
    for(let start=0;start<Nt;start+=Ci){
      let old=0,total=0;
      for(let d=start;d<start+Ci;d++){
        old+=Math.abs(baseline[3][Oa+d]);
        total+=Math.abs(Ne(d));
        assert.ok(Math.abs(Ne(d))/stationScale(d)<1/29);
      }
      assert.ok(total>old*1.15);
      const car=new PR();
      car.trafficEnabled=false;
      car.reset(start);
      car.run=newRun(2);
      car.toggleCruise();
      for(let i=0;i<24000&&car.d<start+Ci;i++)car.tick(undefined,1/60);
      assert.ok(car.d>=start+Ci);
      assert.equal(car.bodyWear,0);
    }
    // The background worker and synchronous fallback must agree across
    // chunk boundaries, including barriers, banks and direction signs.
    for(const drift of [true,false]){
      selectDriftRoad(drift);
      const worker={postMessage({data}){this.result=data}};
      runInNewContext(roadWorkerSource(),{self:worker});
      worker.onmessage({data:[roadTables,roadWidths]});
      for(const index of [0,1,80,236]){
        worker.onmessage({data:{kind:"road",index}});
        for(const {name,packet} of m7(index*de)){
          const result=worker.result.find(r=>r.name===name);
          assert.deepEqual(Array.from(result.packet.position),Array.from(packet.position));
        }
      }
    }
    assert.deepEqual(roadTables,baseline);
  `);
});

test("the pass eases its bends but keeps bridges, tunnels and villages in place",()=>{
  runGame(`
    const eased=[e0,i0,Vs].map(row=>row.slice()),scale=roadScale.slice();
    tb();
    const fixedAt=d=>passFixed.some(([a,b])=>d>=a&&d<=b);
    const radius=(X,Z,i)=>{
      const ux=X[i]-X[i-3],uz=Z[i]-Z[i-3],vx=X[i+3]-X[i],vz=Z[i+3]-Z[i];
      return Math.hypot(ux,uz)*Math.hypot(vx,vz)*Math.hypot(ux+vx,uz+vz)/(2*Math.abs(ux*vz-uz*vx));
    };
    let before=0,after=0,oldMin=Infinity,newMin=Infinity;
    for(let d=0;d<Nt;d++){
      const i=d+Oa;
      if(fixedAt(d)){
        // tb() restarts from the recentred origin, so allow rounding.
        assert.ok(Math.abs(eased[0][i]-e0[i])<1e-9&&Math.abs(eased[1][i]-i0[i])<1e-9,"moved at "+d);
        assert.equal(eased[2][i],Vs[i],"heading "+d);
        continue;
      }
      const old=radius(e0,i0,i),now=radius(eased[0],eased[1],i);
      if(old<90)before++;
      if(now<90)after++;
      oldMin=Math.min(oldMin,old);newMin=Math.min(newMin,now);
      // Stays within the corridor that terrain, rails and scenery follow.
      let near=Infinity;
      for(let j=i-12;j<=i+12;j++)near=Math.min(near,Math.hypot(eased[0][i]-e0[j],eased[1][i]-i0[j]));
      assert.ok(near<8.1,"moved "+near.toFixed(2)+" m at "+d);
      assert.ok(scale[i]>.95&&scale[i]<=1);
    }
    assert.ok(after<before*.65,"tight bends "+before+" -> "+after);
    assert.ok(newMin>=oldMin-1e-6,"tightest bend "+oldMin+" -> "+newMin);
  `);
});

test("all thirty-five vehicle meshes keep their wheels on the road at both detail levels",()=>{
  for(const name of ["amg-g63","amg-gt3","apollo-evo","aston-valiant","aston-valour","aventador-svj","bentley-batur","bentley-continental-gt","bmw-m3-gtr","challenger-hellcat","charger-f9","chevelle-recoil","defender-130","ferrari-599xx","delorean-bttf","ford-bronco","g700","koenigsegg-one1","ktm-xbow-gtx","land-cruiser-300","mazda-rx7-tcp","mb-770k","pagani-huayra-r-evo","peugeot-9x8","pontiac-gto","porsche911","ram-trx","raptor-r","rolls-royce-ghost","shelby-cobra","skyline-r33-lm","sl300-roadster","supra-bomex","trans-am","wrangler"]){
    for(const suffix of ["","-lite"]){
      const file=readFileSync("models/"+name+suffix+".car");
      const scale=file.readUInt32LE()===827479124?10000:12000;
      let offset=28;
      for(const wheel of [false,true]){
        const count=file.readUInt32LE(offset),indices=file.readUInt32LE(offset+4);
        offset+=8;
        assert.ok(count>0&&indices>0&&indices%3===0);
        if(wheel){
          let radius=0;
          for(let i=offset;i<offset+count*16;i+=16){
            assert.ok(Math.abs(file.readInt16LE(i)/scale)<.24,name);
            radius=Math.max(radius,Math.hypot(file.readInt16LE(i+2),file.readInt16LE(i+4))/scale);
          }
          assert.ok(Math.abs(radius-file.readFloatLE(8))<.017,name+suffix);
        }
        offset+=count*16;
        for(let j=0;j<indices;j++,offset+=4)
          if(file.readUInt32LE(offset)>=count)assert.fail(name+" invalid index");
      }
      assert.equal(offset,file.length);
    }
  }
});

test("road taper keeps tyres, walls, scenery and spawning traffic aligned",()=>{
  runGame(`
    for(const d of [0,58,88,130,400,740,1510,2200,4920,12000,22400]){
      const w=profile.extra(d);
      if([88,1510,2200].includes(d))assert.equal(w,0);
      if(d===0||d===400||d===740){
        const road=m7(d).find(({name})=>name==="road").packet.position;
        const width=Math.hypot(road[18]-road[0],road[20]-road[2]);
        assert.ok(Math.abs(width-12)<.001,"asphalt width "+width);
      }
      for(const sign of [-1,1]){
        const npc=T0(()=>.5,d,sign);
        assert.ok(Math.abs(npc.l*sign-2.033-w*.5)<.001);
        assert.ok(Y2(d,sign)-Math.abs(npc.l)>2);
        for(const x of [0,2,3.96,4.585,8,12,24,32]){
          const l=x*sign;
          assert.ok(Math.abs(profile.original(d,profile.lateral(d,l))-l)<1e-6);
        }
      }
    }
  `);
});

test("NPCs stay inside their lanes along the entire pass in both directions",()=>{
  runGame(`
    for(const sign of [1,-1]){
      const npc=T0(()=>.4,sign===1?0:Nt,sign);
      const state={traffic:[npc],time:0,d:-5000,l:0,vel:0,yaw:0};
      for(let j=0;j<120000&&npc.d>=0&&npc.d<=Nt;j++){
        state.time=j/60;
        if(j%6===0)wR(state);
        AR(npc,1/60);
        const l=npc.l*sign;
        if(!(l>1.2&&l+1.25<Y2(npc.d,sign)))
          assert.fail("lane clearance at "+npc.d+" offset "+l);
      }
      assert.ok(sign===1?npc.d>Nt:npc.d<0);
    }
  `);
});

test("Aventador hood has no glass inlays and both LED assemblies survive simplification",()=>{
  for(const suffix of ["","-lite"]){
    const file=readFileSync("models/aventador-svj"+suffix+".car");
    const sides=new Set();
    for(let i=36;i<36+file.readUInt32LE(28)*16;i+=16){
      const x=file.readInt16LE(i)/12000,y=file.readInt16LE(i+2)/12000,z=file.readInt16LE(i+4)/12000;
      const material=file.readInt16LE(i+12);
      if(z< -1.47&&Math.abs(x)<.53&&y>.48)assert.notEqual(material,1);
      if(z>1.3&&y>.78&&Math.abs(x)>.84)assert.notEqual(material,7);
      if(z< -1.7&&material===10)sides.add(Math.sign(x));
    }
    assert.equal(sides.size,2);
  }
});

test("Aventador rear light strips remain visible from the chase camera at both detail levels",()=>{
  for(const suffix of ["","-lite"]){
    const data=readFileSync("models/aventador-svj"+suffix+".car");
    const start=36+16*data.readUInt32LE(28);
    const rear=[],lamps=[];
    function vertex(offset){
      const v=36+16*data.readUInt32LE(offset);
      const x=data.readInt16LE(v)/12000,z=data.readInt16LE(v+4)/12000;
      return [x,data.readInt16LE(v+2)/12000-.4*z,z,data.readInt16LE(v+12)];
    }
    for(let p=start;p<start+data.readUInt32LE(32)*4;p+=12){
      const a=vertex(p);
      if(a[2]<1.7)continue;
      const tri=[a,vertex(p+4),vertex(p+8)];
      if(a[3]===8)lamps.push(tri);
      else rear.push(tri);
    }
    assert.equal(lamps.length,40);
    // Project each light triangle centre against the rear body and test depth.
    for(const [a,b,c] of lamps){
      const [x,y,z]=a.map((v,k)=>(v+b[k]+c[k])/3);
      for(const [p,q,r] of rear){
        const dx=q[0]-p[0],dy=q[1]-p[1],ex=r[0]-p[0],ey=r[1]-p[1];
        const det=dx*ey-dy*ex;
        if(Math.abs(det)<1e-10)continue;
        const u=((x-p[0])*ey-(y-p[1])*ex)/det;
        const v=((y-p[1])*dx-(x-p[0])*dy)/det;
        if(u>=0&&v>=0&&u+v<=1)
          assert.ok(p[2]*(1-u-v)+q[2]*u+r[2]*v<z,"blocked lamp at "+x+suffix);
      }
    }
  }
});

test("traction, ABS, limiter and vibration settings affect the live simulator",()=>{
  runGame(`
    function drive(config,brake=0){
      const car=new PR();
      car.select(3);car.reset(400);
      Object.assign(car,{vel:25,driverSettings:config,throttle:brake?0:1,brake,driveLoad:1,tcs:.7,abs:.7});
      return Ok(car,i1[3],1/120);
    }
    const assisted=drive({traction:true,tractionPower:75});
    assert.ok(assisted[0]>0&&assisted[0]<drive({traction:false})[0]);
    assert.ok(drive({abs:true},1)[1]<drive({abs:false},1)[1]);
    assert.equal(drive({limiter:true,limit:70})[0],0);
    const motor=new NR(),events=[];
    motor.attach({connected:true,vibrationActuator:{playEffect:(type,s)=>events.push([type,s])}});
    motor.strength=.5;motor.weak=.6;motor.strong=.4;motor.flush(100);
    assert.equal(events[0][0],"dual-rumble");
    assert.equal(events[0][1].weakMagnitude,.3);
    assert.equal(events[0][1].strongMagnitude,.2);
    motor.attach(null);motor.flush(200);
    assert.equal(events.length,1);
  `);
});

test("procedural towns build without the old settlement pack or facade atlas",()=>{
  const html=readFileSync("index.html","utf8");
  const packs=JSON.parse(html.match(/id="vyro-packs">(.+?)<\/script>/)[1]);
  assert.doesNotMatch(html,/set-settlements|villages\.bin/);
  for(const [index,offset,size] of Object.values(packs.files)){
    assert.ok(offset+size<=packs.groups[index][1]);
  }
  for(const [path,,count] of packs.groups){
    const index=packs.groups.findIndex(g=>g[0]===path);
    assert.equal(Object.values(packs.files).filter(entry=>entry[0]===index).length,count);
  }
  runGame(`
    import {buildWorld as createSideTowns} from "./long-roads.js";
    const uniforms={sight:{value:650},openCuts:{value:1}};
    const pass=buildTerraces(branchTypes,uniforms,Ye);
    assert.equal(pass.root.children.length,Ye.length);
    for(const group of pass.root.children){
      const {normal,uv}=group.getObjectByName("terraces").geometry.attributes;
      // The pavement is built first on each street. Both sides must face up.
      let paved=0;
      for(let i=0;i<uv.count;i++){
        if(uv.getX(i)===5&&normal.getY(i)>.9)paved++;
      }
      assert.ok(paved>100);
    }
    pass.update(Ye[2][0]);
    const trims=pass.root.children[2].children.filter(child=>!child.isMesh);
    assert.ok(trims.some(child=>child.visible)&&trims.some(child=>!child.visible));
    for(const [a,b] of Ye){
      pass.update(a);
      assert.ok(pass.plots.some(p=>p.d>a&&p.d<b));
    }
    const dummy=()=>({uniforms:{},fragmentShader:"void main(){}"});
    const scene=new ye();
    const update=createSideTowns({scene,u:uniforms,materials:{hill:dummy(),bankDepth:dummy(),hard:dummy(),road:dummy()},
      nature:{rock:dummy(),crag:dummy()},crinale:{root:{material:dummy()}}},branchTypes);
    for(const l of [-950,1050]){
      update({run:{mode:1},d:88,l});
      assert.ok(scene.children.some(group=>group.visible&&group.getObjectByName("terraces")));
    }
    for(const root of [pass.root,scene])root.traverse(obj=>{
      if(obj.name!=="terraces")return;
      const {position,normal,tone,uv}=obj.geometry.attributes;
      for(const attr of [position,normal,tone,uv]){
        assert.equal(attr.count,position.count);
        assert.ok(attr.array.every(Number.isFinite));
      }
    });
    pass.dispose();
  `);
});

test("multiplayer keeps high beams and flashes separate from nearby vehicles",()=>{
  runGame(`
    const car=new PR();car.reset(2150);car.carId=0;
    const prefs={designs:[B0()],paints:[0]};
    const sender=new WP(0),receiver=new WP(1);
    const lamp=car=>signalLamps({params:{}},car,.14,0);
    const npc={active:true,flashT:0};
    let now=1000;
    function transfer(){
      now+=100;
      const msg=sender.frame(car,prefs,now,false);
      assert.ok(receiver.receive(msg,now),msg);
      assert.equal(lamp(npc),.14);
      return lamp(receiver.peer);
    }
    car.driverSettings={lights:2};
    assert.equal(transfer(),.85);
    car.flashBeam=true;
    assert.equal(transfer(),2.5);
    car.flashBeam=false;
    assert.equal(transfer(),2.5);
    car.flashUntil=0;
    assert.equal(transfer(),.85);
    car.driverSettings.lights=3;
    assert.equal(transfer(),1.85);
    car.driverSettings.lights=1;
    assert.equal(transfer(),0);
    car.driverSettings.lights=0;
    assert.equal(transfer(),.14);
    assert.equal(lamp({flashT:1.28}),1.6);
  `);
});
test("street grid accepts old frames and validates the light code",()=>{
  const frame=[100,0,.5,.5,.5,0,1,0,0,0,0];
  const receive=data=>readFrame(JSON.stringify(data),100,0);
  assert.equal(receive(frame).beamCode,0);
  assert.equal(receive([...frame,6]).beamCode,6);
  assert.equal(receive([...frame,8]),undefined);
});

test("street lighting stays off in daylight and limits dusk pools to nearby active roads",async()=>{
  const {streetLighting}=await import("./assets/terraces.js");
  const u={dusk:{value:0}},system=streetLighting(u),car={x:0,z:0};
  for(let x=11;x>=1;x--)system.lights.push({x,y:6.74,z:0,sideRoad:x===1});
  system.update(car,true);
  assert.equal(u.streetCount.value,0);
  u.dusk.value=1;
  system.update(car,false);
  assert.equal(u.streetCount.value,8);
  assert.deepEqual([...u.streetCenters.value.filter((_,i)=>i%3===0)],[2,3,4,5,6,7,8,9]);
  system.update(car,true);
  assert.equal(u.streetCenters.value[0],1);
  system.update({x:200,z:0},true);
  assert.equal(u.streetCount.value,0);
});

test("bridge spans use shaded geometry in both road layouts",()=>{
  runGame(`
    {
      const uniforms={openCuts:{value:0}};
      const system=buildBridges(branchTypes,uniforms,oe,bridgeOffset);
      for(const mode of [0,1]){
        uniforms.openCuts.value=mode;
        for(const [start,end] of oe){
          assert.ok(Math.abs(profile.extra((start+end)/2)-1.415)<.001);
          system.update((start+end)/2,{ahead:0,back:0},true);
          const visible=system.root.children.filter(o=>o.visible);
          assert.equal(visible.length,1);
          const mesh=visible[0].getObjectByName("span");
          assert.ok(mesh.material.isShaderMaterial);
          assert.ok(mesh.geometry.attributes.position.array.every(Number.isFinite));
        }
      }
    }
  `);
});

test("the autopilot drives hard, overtakes and keeps the car off the walls",()=>{
  runGame(`
    for(const id of [37,3,36]){
      let worst=0,top=0,time=0;
      const car=new PR((name,hit)=>{if(name==="impact")worst=Math.max(worst,hit.deltaV||0)});
      car.carId=id;car.reset(40);car.wetness=0;car.toggleCruise();
      for(;time<300;time+=1/60){car.tick(CR,1/60);top=Math.max(top,car.vel)}
      assert.ok(car.autopilot&&!car.wrecked,ei[id].name);
      assert.ok((car.d-40)/time*3.6>102,ei[id].name+" averages "+(car.d-40)/time*3.6);
      assert.ok(top*3.6>165,ei[id].name+" reaches "+top*3.6);
      assert.ok(car.passes>3,ei[id].name+" passes "+car.passes);
      assert.ok(worst<3,ei[id].name+" hits "+worst);
    }
  `);
});

test("every per-car table covers the whole garage",()=>{
  runGame(`
    for(const table of [i1,Lk,zk,fd])assert.ok(table.length>=ei.length,table.length+" of "+ei.length);
    assert.equal(ei[37].name,"Ferrari 599XX Evo");
    assert.equal(rP(48000)[37].spacing.length,12);
  `);
});
