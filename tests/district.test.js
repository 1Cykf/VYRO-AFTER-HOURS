import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import handler from "../api/drive.js";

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
for(const mode of [0,1,4])test("rooms are always on the road, asked for mode "+mode,async()=>{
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
  const highway=mode===4?{road:"expressway",sector:5,cityCycle:3,hour:22}:{};
  await call("create",0,{setup:{mode,...highway}});
  const pin="4321";
  const guest=await call("join",1,{pin});
  assert.equal(guest.setup.mode,0);
  assert.equal(guest.setup.road,highway.road??"valley");
  for(const [key,value] of Object.entries(highway))assert.equal(guest.setup[key],value);
  const start=await call("admit",0,{pin});
  assert.ok(start.start);
  const frame=JSON.stringify([start.start,3,1,1,1,12,24,0,11,.3,150]);
  await call("sync",0,{frame});
  const packet=await call("sync",1);
  assert.equal(packet.frame,frame);
  await call("close",0);
});

import {offset,boundary,localLane,forkHint,offRoad,roadContact,buildCuts} from "../assets/branches.js";
import {readings} from "../assets/condition.js";

test("car diagram separates engine, body, brake fade and all four tyre readings",()=>{
  const car={engineDamage:.43,bodyWear:.14,tyreDamage:[0,.13,.25,0],
    ride:{wheels:[{rotorC:70},{rotorC:55},{pressure:.63},{burst:true}],rearFade:.2,frontFade:.05}};
  assert.deepEqual(readings(car),{tyres:[100,87,63,"BURST"],engine:57,body:86,brakes:80,temp:70,alignment:0});
  assert.deepEqual(readings({}).tyres,[100,100,100,100]);
});

import {stepOut,walk,insideCar} from "../assets/on-foot.js";

const hull=[[-2.4,-1],[-2.4,1],[2.4,-1],[2.4,1],[0,1],[0,-1]];
const straight=()=>0;
test("walking starts beside the car and cannot pass through the car or the rail",()=>{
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

import {spawnSync} from "node:child_process";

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

import {gates,gateAt,forksOpen,forkLane,torii,passTorii,noSignal} from "../assets/branches.js";
import {valley,setValley} from "../assets/valley.js";
import {length as expresswayLength, mile, merges, width, expresswayTime, LANE, SHOULDER, FULL, NARROW} from "../assets/expressway.js";

test("highway sky moves from day through dusk and night back to daylight",()=>{
  for(const [cityCycle,seconds] of [[1,360],[2,1200],[3,3600]]){
    const settings={cityCycle,hour:12,origin:11};
    assert.equal(expresswayTime(settings,11).day,1);
    const dusk=expresswayTime(settings,11+seconds/4);
    assert.ok(dusk.day>0&&dusk.day<1);
    assert.equal(expresswayTime(settings,11+seconds/2).night,1);
    assert.equal(expresswayTime(settings,11+seconds).day,1);
  }
  assert.equal(expresswayTime({cityCycle:0},40),null);
});

test("Space hold turns once and settles forward on both roads",()=>{
  runGame(`
    for(const city of [false,true]){
      setExpressway(city);
      const car=new PR();car.select(5);car.reset();car.trafficEnabled=false;
      car.vel=32;car.l=0;
      let rotations=0,active=false;
      for(let i=0;i<180;i++){
        car.tick({...CR,hand:1,spaceSpin:true},1/60);
        if(i===10)assert.ok(!car.spin360);
        if(car.spin360&&!active)rotations++;
        active=!!car.spin360;
        if(i===79)assert.ok(Math.abs(car.yaw)>2.8);
      }
      assert.equal(rotations,1);
      assert.ok(!active&&Math.abs(car.yaw)<.3&&car.vel>0);
      car.tick(CR,1/60);assert.equal(car.spaceHold,0);
    }
  `);
});

test("highway traffic models always produce a usable engine sound",()=>{
  runGame(`
    setExpressway(true);
    const car=new PR();
    car.reset(0,"drive");
    for(let id=0;id<ei.length;id++){
      car.nearby=[{active:true,d:12,l:2,speed:27,variant:id,id}];
      const sound={voices:[null],gears:[0],serial:0,packet:new Float32Array(128)};
      xP.prototype.sampleTraffic.call(sound,car,0);
      assert.ok(sound.packet[22]>0 && sound.packet.every(Number.isFinite),"model "+id);
      assert.ok(sound.packet[62]<9);
    }
  `);
});

test("Bay Expressway tapers leave the two centre lanes open across all 52 miles",()=>{
  assert.equal(expresswayLength,83685.888);
  for(const start of merges){
    assert.equal(width(start),FULL);
    assert.ok(Math.abs(width(start+700)-NARROW)<.001);
    assert.equal(width(start+1420),FULL);
  }
  for(let d=0;d<52*mile;d+=5){
    assert.ok(width(d)>=NARROW-.01 && width(d)<=FULL);
    // Room to sway: over two metres from the outside of any lane to the barrier.
    assert.ok(width(d)-LANE>=SHOULDER-.01);
    assert.ok(Math.abs(width(d)-width(d+5))<.071);
  }
});

test("Bay Expressway drives all six districts without a gap, collision or unwanted loop",()=>{
  runGame(`
    const oldPoint=ft(1524).clone();
    setExpressway(true);
    const car=new PR();
    car.run={gates:false};car.select(5);car.reset();
    car.wetness=0;car.toggleCruise();
    let count=0,peakTraffic=0;
    for(let step=0;step<90000 && !car.finished;step++){
      car.tick(CR,1/60);
      if(step%60===0){
        assert.equal(ft(car.d).z,-car.d);
        peakTraffic=Math.max(peakTraffic,car.traffic.length);
        assert.ok(car.traffic.length<=52);
        assert.ok(car.traffic.every(t=>t.sign===1));
        assert.ok(Math.abs(car.l)<far().width(car.d)-1);
        if(car.d>1000)assert.ok(Math.abs(car.lat)<.3);
        count++;
      }
    }
    assert.ok(count>500 && car.finished && !car.wrecked);
    assert.ok(peakTraffic>=32 && car.passes>1000);
    assert.equal(car.bodyWear,0);
    assert.equal(car.d,cityLength);
    assert.equal(car.sectorTimes.length,6);
    setExpressway(false);
    assert.equal(Nt,24000);
    assert.ok(ft(1524).equals(oldPoint));
  `);
});

test("Aurora Pass bends gently, climbs gently and is walled by its canyon",async()=>{
  const aurora=await import("../assets/aurora.js");
  let last=aurora.heading(0);
  for(let d=2;d<aurora.length;d+=2){
    const turn=aurora.heading(d);
    assert.ok(Math.abs(turn-last)/2<1/235,"bend at "+d);
    last=turn;
    assert.ok(Math.abs(aurora.height(d+1)-aurora.height(d-1))/2<.085,"slope at "+d);
    assert.ok(aurora.width(d)>4.5);
  }
  assert.equal(aurora.length,18000);
});

test("a car drives Aurora Pass from its exit in the valley, round to the valley start",()=>{
  runGame(`
    setExpressway("aurora");
    const car=new PR();
    car.run={gates:true,highway:true};car.select(5);car.reset();
    car.wetness=0;car.toggleCruise();
    let traffic=0,step=0;
    for(;step<50000 && car.d<farTube("aurora").exit-60;step++){
      car.tick(CR,1/60);
      if(step%60===0)traffic=Math.max(traffic,car.traffic.length);
    }
    assert.ok(step<50000 && !car.wrecked,"stopped at "+car.d);
    assert.equal(car.bodyWear,0);
    assert.ok(traffic>=4,"traffic "+traffic);
    setExpressway(false);
    assert.equal(Nt,24000);
  `);
});

test("the Furka Pass climbs by wide hairpins, and its ground never covers the road",async()=>{
  const furka=await import("../assets/furka-land.js");
  assert.equal(furka.length,15000);
  assert.equal(furka.hairpins.length,8);
  // Belvédère stands on the last of the six above Gletsch; the summit is the highest point.
  assert.equal(furka.belvedere,furka.hairpins[5][0]);
  let last=furka.heading(-300),top=0;
  for(let d=-298;d<furka.length+400;d+=2){
    const turn=furka.heading(d),bend=Math.abs(turn-last)/2;last=turn;
    const near=furka.hairpins.some(([at])=>Math.abs(d-at)<90);
    assert.ok(bend<=(near?1/33.9:1/180),"bend at "+d);
    assert.ok(Math.abs(furka.height(d+1)-furka.height(d-1))/2<.077,"slope at "+d);
    assert.ok(furka.width(d)>=4.5);
    if(furka.height(d)>furka.height(top))top=d;
  }
  assert.ok(Math.abs(top-furka.summit)<200);
  for(const [at] of furka.hairpins)assert.ok(furka.width(at)>8,"hairpins are wider");
  // Legs that lie one above the other keep well apart.
  const seen=[];
  for(let d=-320;d<=15440;d+=10){
    const x=furka.east(d),z=furka.south(d);
    for(const [e,u,v] of seen)if(d-e>170)assert.ok(Math.hypot(x-u,z-v)>50,d+" meets "+e);
    seen.push([d,x,z]);
  }
  furka.survey();
  for(let d=-190;d<15310;d+=5)for(let k=-4;k<=4;k++){
    const l=k/4*furka.width(d),p=furka.place(d,l);
    assert.ok(furka.terrain(p.x,p.z)<p.y-.02,"ground over the road at "+d+", "+l);
  }
  // The ground meets the edge of the road and is one surface between its legs.
  for(let d=40;d<14960;d+=20)for(const s of [-1,1]){
    const w=furka.width(d);
    assert.ok(Math.abs(furka.ground(d,s*(w+.4))-furka.place(d,s*w).y)<.4,"gap beside the road at "+d);
  }
});

test("the scenery of the Furka Pass is laid a step at a time, and stands on its ground",()=>{
  runGame(`
    class Plain{constructor(){this.children=[];this.visible=true;this.userData={};this.layers={set(){}}}
      add(...m){for(const c of m){this.children.push(c);c.parent=this}}removeFromParent(){if(this.parent)this.parent.children=this.parent.children.filter(c=>c!==this);this.parent=null}
      traverse(f){f(this);this.children.forEach(c=>c.traverse(f))}updateMatrixWorld(){}}
    const T={...branchTypes,Group:Plain,Mesh:class extends Plain{constructor(g,m){super();this.geometry=g;this.material=m}},
      Texture:class{dispose(){}},chunk:(i,m,parts)=>{const g=new Plain();g.packets=parts;return g}};
    const pen=new Proxy({},{get:(_,k)=>()=>{},set:()=>true});
    globalThis.document={createElement:()=>({getContext:()=>pen})};
    const u={streetCount:{value:0},...new Vw({}).u},scene=new Plain(),road=buildFar("furka",T,{u,scene,materials:{}},false);
    let ready=null,steps=0,worst=0;
    for(;steps<900&&!ready;steps++){const t=performance.now();ready=road.warm(farTube("furka").arrive);worst=Math.max(worst,performance.now()-t)}
    assert.ok(ready&&steps<500,"ready after "+steps);
    assert.equal(scene.children[0],ready);
    assert.equal(ready.visible,false);
    road.show();assert.equal(ready.visible,true);
    for(const d of [-200,60,1883,5048,7700,10556,13450,15300]){
      road.update(d);
      let faces=0;
      ready.traverse(m=>{const p=m.geometry?.getAttribute("position");if(!p)return;faces+=p.count;for(let i=0;i<p.array.length;i+=7)assert.ok(Number.isFinite(p.array[i]),m.name+" at "+d)});
      assert.ok(faces>1e5&&faces<4e6,"faces "+faces);
    }
    road.light(100,null);assert.equal(u.furkaView.value,1);assert.equal(u.auroraView.value,0);
    assert.equal(farRoads.furka.time(null),null,"the player's lighting is kept");
    assert.equal(farRoads.furka.time({cycle:1,day:.3}).day,.3);
    road.dispose();assert.equal(u.furkaView.value,0);assert.equal(scene.children.length,0);
  `);
});

test("a car drives the Furka Pass from its exit in the valley, round to the valley start",()=>{
  runGame(`
    setExpressway("furka");
    assert.equal(Nt,15000);
    assert.equal(ft(5048,2).y,farRoads.furka.place(5048,2).y);
    const car=new PR();
    car.run={gates:true,highway:true};car.select(5);car.reset();
    car.wetness=0;car.toggleCruise();
    let traffic=0,step=0,wide=-99;
    for(;step<60000 && car.d<farTube("furka").exit-60;step++){
      car.tick(CR,1/60);
      if(step%60===0)traffic=Math.max(traffic,car.traffic.length);
      wide=Math.max(wide,Math.abs(car.l)-far().width(car.d));
    }
    assert.ok(step<60000 && !car.wrecked,"stopped at "+car.d);
    assert.equal(car.bodyWear,0);
    assert.ok(wide<-1.5,"keeps clear of the wall by "+-wide);
    assert.ok(traffic>=4,"traffic "+traffic);
    setExpressway(false);
    assert.equal(Nt,24000);
  `);
});

test("the Furka exit leads through its tunnel to the pass, back again, and round to the start",()=>{
  runGame(`
    import {offset as bridgeOffset} from "./branches.js?v=14";
    const exit=gates[3],tube=farTube("furka");
    assert.equal(exit.city,"furka");
    function trip(start,{back=false,city=false},done){
      const seen=[],car=new PR((name,x)=>{if(name==="highway")seen.push([x,car.bound]);if(name==="impact")seen.push("impact at "+car.d)});
      setValley(0);setExpressway(city);
      car.trafficEnabled=false;car.reset(Math.max(0,start));
      Object.assign(car,{d:start,run:{gates:!city,expressway:!!city,highway:true},vel:24,started:true,l:back?-1.9:1.9,yaw:(city?far().heading(start):0)+(back?Math.PI:0)});
      if(city)car.yaw=back?Math.PI:0;
      const way=back?-1:1,lane=way*1.9;
      for(let i=0;i<3000&&!done(car);i++){
        const side=d=>!cityDrive&&d>exit[0]&&car.d<exit[1]+10?bridgeOffset(Math.min(exit[1],d),exit)+Math.max(0,d-exit[1])*.5:0;
        const reach=6+car.vel*.55,to=car.d+way*reach*.93;
        const aim=Math.atan2(side(to)+lane-car.l,to-car.d)-car.yaw,off=Math.atan2(Math.sin(aim),Math.cos(aim));
        car.tick({turn:N(2*Math.sin(off)/reach*car.vel**2/9+off*1.4,-1,1),throttle:car.vel<24?.6:0,brake:0,hand:0},1/60);
      }
      return {seen,car};
    }
    const out=trip(exit[0]-30,{},c=>cityDrive&&c.d>60);
    assert.deepEqual(out.seen,[[1,"furka"]]);
    assert.equal(valley.city,"furka");
    const home=trip(-100,{back:true,city:"furka"},c=>!cityDrive&&c.d<exit[0]-10);
    assert.deepEqual(home.seen,[[-1,"furka"]]);
    assert.ok(!cityDrive&&Math.abs(home.car.l)<4);
    const round=trip(tube.end-60,{city:"furka"},c=>!cityDrive&&c.d>5);
    assert.deepEqual(round.seen,[[2,"furka"]]);
    assert.ok(!cityDrive&&!round.car.finished&&round.car.sector===0);
  `);
});

test("private drives can be set on every road, and the menus name them all",async()=>{
  const {privateOptions}=await import("../assets/private-drive.js");
  const text=(...a)=>a.join(" ");
  for(const [road,name] of [["valley","Autumn Valley"],["expressway","Bay Expressway"],["sakura","Sakura Pass"],["aurora","Aurora Pass"],["furka","Furka Pass"]]){
    const room="f"+String(name.length).padStart(63,"0");let data;
    await handler({method:"POST",body:{op:"create",room,seat:0,key:"0".repeat(43),setup:{road,sector:2}}},{setHeader(){},status(){return this},json(d){data=d}});
    assert.equal(data.setup.road,road);assert.equal(data.setup.sector,2);
    assert.ok(privateOptions({road,size:2},text,"",text,text,"","").includes(name));
  }
  runGame(`
    assert.equal(roadKind("furka"),"furka");
    const rows=farRows("furka");
    assert.ok(rows.includes("cityStart")&&rows.includes("auroraStart")&&!rows.includes("furkaStart"));
    assert.ok(farRows().includes("furkaStart"));
    for(const road of Object.values(farRoads))assert.equal(road.districts.length,6);
  `);
});

test("the torii road and the three exits are the only forks, and events keep them shut",()=>{
  const open={run:{gates:true,highway:true}},shut={run:{}};
  assert.equal(gates.length,4);
  for(let d=0;d<24000;d+=20)if(!gates.some(([a,b])=>d>=a&&d<=b))assert.equal(offset(d),0);
  for(const cut of gates){
  const [a,b]=cut;
  const at={d:(a+b)/2,l:offset((a+b)/2,cut)};
  assert.ok(forksOpen({...at,...open})&&!forksOpen({...at,...shut}));
  assert.equal(forkLane({...at,...open}),at.l);
  assert.equal(forkLane({...at,...shut}),0);
  assert.equal(forkHint({d:a-20,l:0,...open}).distance,20);
  assert.equal(forkHint({d:a-20,l:0,...shut}),null);
  for(let d=a;d<=b-6;d+=.5){
    const l=offset(d,cut),yaw=Math.atan(offset(d+.5,cut)-offset(d-.5,cut));
    assert.equal(localLane(d,l),0);
    assert.ok(!offRoad(d,l,1.1)&&!offRoad(d,l+4.15+cut.pad)&&offRoad(d,l+(4.5+cut.pad)*1.13));
    for(const turn of [yaw,yaw+Math.PI])assert.equal(roadContact({d,l,yaw:turn},hull,straight,straight),undefined);
    if(l>10&&offRoad(d,l*.5)){
      const median=boundary(d,l-1);
      assert.ok(median.sign===-1&&median.limit(d)<0);
    }
  }
  assert.equal(cut.islands.length,1);
  const [start]=cut.islands[0];
  const hit=roadContact({d:start-2.3,l:offset(start,cut)/2,yaw:0},[[2.4,0]],straight,straight);
  assert.ok(hit&&hit.nx>.99);
  }
  // The two cars of a private drive share one road, so the exit stays shut.
  for(const exit of gates.slice(1)){
    const pair={d:exit[0]+100,l:offset(exit[0]+100,exit),run:{gates:true,highway:false}};
    assert.ok(!forksOpen(pair)&&forkLane(pair)===0&&forkHint(pair)===null);
  }
});

test("the torii road is built from adjacent rows and shown only while it is open",()=>{
  class Builder{
    pos=[];
    vertex(p){this.pos.push(...p);return this.pos.length/3-1}
    quad(...indices){
      const pts=indices.slice(0,4).map(i=>this.pos.slice(i*3,i*3+3)),rows=pts.map(p=>p[0]);
      assert.ok(pts.flat().every(Number.isFinite));
      assert.ok(Math.max(...rows)-Math.min(...rows)<=2);
    }
    box(){}
    face(){}
    packet(){return {index:[]}}
  }
  const groups=[],game={scene:{add:g=>groups.push(g)},u:{openCuts:{value:0}},nature:{}};
  const metal={geometry:{attributes:{position:{count:0}},setAttribute(){}}};
  const update=buildCuts(game,{point:(d,x,y)=>[d,x,y],heading:straight,Builder,
    chunk:()=>({getObjectByName:()=>metal,updateMatrixWorld(){}}),Attribute:class{}});
  update({d:840,run:{gates:true}});
  assert.ok(groups.length===4&&groups[0].visible&&groups.slice(1).every(g=>!g.visible)&&game.u.openCuts.value===1);
  update({d:840,run:{}});
  assert.ok(!groups[0].visible&&game.u.openCuts.value===0);
});

test("the Drive modes are gone from the menus and cannot be started",()=>{
  const code=readFileSync("assets/index-CobbB2bV.js","utf8");
  for(const gone of [/Free Roam/,/"Drift"/,/[Ss]kid pad/,/street grid/,/raceNow/,/trialNow/,/duo-mode/,/ie\("(roam|drift|race|trial)"/,/restart\([^()]*"(race|trial)"/])
    assert.ok(!gone.test(code),String(gone));
});

test("the torii road leaves the bridge for good and only its tunnel reaches Sakura Pass",()=>{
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
  assert.equal(passTorii({...car,mode:"trial",run:{},d:torii.leave}),0);
});

test("the map has no signal from the torii turn until the far side of the tunnel",()=>{
  const cut=gates[0],run={gates:true},at=(d,x=0,yaw=.46)=>noSignal({run,d,l:x+(valley.road?0:offset(d,cut)),yaw});
  valley.road=false;
  assert.ok(!noSignal({run,d:cut[0]-5,l:1.9,yaw:0}));
  for(let d=cut[0];d<torii.mouth;d+=5)assert.ok(!noSignal({run,d,l:1.9,yaw:0}),"main road at "+d);
  for(let d=cut[0]+75;d<cut[1];d+=5)assert.ok(at(d,-2)&&at(d,2),"torii road at "+d);
  assert.ok(!noSignal({run:{},d:900,l:offset(900,cut),yaw:.46}));
  // Coming back it stays lost in the tunnel and returns in the open.
  assert.ok(at(torii.portal+5,0,Math.PI+.46)&&!at(torii.portal-5,0,Math.PI+.46));
  valley.road=true;
  assert.ok(at(torii.arrive)&&at(torii.mouth-1)&&!at(torii.mouth+1));
  valley.road=false;
});

test("the highway tunnels have no signal either, from the turn to the far side",()=>{
  const cut=gates[1],run={gates:true,highway:true},city={expressway:true,highway:true};
  const at=(d,yaw=.46,r=run)=>noSignal({run:r,d,l:offset(d,cut),yaw});
  for(let d=cut[0]-50;d<cut[1]+50;d+=5)assert.ok(!noSignal({run,d,l:1.9,yaw:0}),"main road at "+d);
  for(let d=cut[0]+75;d<cut[1];d+=5)assert.ok(at(d)&&!at(d,.46,{gates:true}),"exit at "+d);
  assert.ok(at(cut.portal+5,Math.PI+.46)&&!at(cut.portal-5,Math.PI+.46));
  valley.city="bay";
  for(const [d,lost] of [[-320,1],[-201,1],[-199,0],[0,0],[40000,0],[83999,0],[84001,1],[84119,1]])
    assert.equal(noSignal({run:city,d,l:0,yaw:0}),!!lost,"highway at "+d);
  assert.ok(!noSignal({run:{expressway:true,highway:false},d:-250,l:0}));
  valley.city=false;
  // Coming home it returns at the mouth. Going round the valley alone never loses it.
  assert.ok(noSignal({run,d:-200,l:0,offAir:true})&&!noSignal({run,d:-79,l:0,offAir:true})&&!noSignal({run,d:-200,l:0}));
});

test("a car drives through the torii tunnel and back without touching anything",()=>{
  runGame(`
    import {offset as bridgeOffset} from "./branches.js?v=14";
    for(const speed of [14,24,34])for(const back of [false,true]){
      const seen=[],car=new PR((name,x)=>{
        if(name==="torii"){seen.push(x);setValley(x>0);selectDriftRoad(x>0?"sakura":false)}
        if(name==="impact")seen.push("impact at "+car.d);
      });
      if(back){setValley(1);selectDriftRoad("sakura")}
      car.trafficEnabled=false;car.reset(back?1100:690);
      Object.assign(car,{run:{gates:true},vel:speed,started:true,l:back?-1.9:1.9,yaw:back?Math.PI:0});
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

test("a car keeps its heading and its way through a joint on a bend",()=>{
  runGame(`
    import {offset as bridgeOffset} from "./branches.js?v=14";
    for(const stretch of [.9,1,1.2]){
      setValley(0);selectDriftRoad(false);
      const cut=gates[0],was=cut.stretch;cut.stretch=stretch;
      const car=new PR(()=>{});car.trafficEnabled=false;car.reset(900);
      Object.assign(car,{run:{gates:true},started:true,d:cut.leave+.5});
      car.l=bridgeOffset(car.d,cut);
      const slope=torii.slope/stretch,yaw=car.yaw=Math.atan(slope),view=car.camYaw=yaw;
      assert.equal(passTorii(car),1,"stretch "+stretch);
      assert.ok(Math.abs(car.yaw)<1e-9&&Math.abs(car.camYaw)<1e-9,"points along the new road");
      const gone=.5*stretch*Math.hypot(1,slope);
      assert.ok(Math.abs(car.d-torii.arrive-gone)<.02,car.d+" "+gone);
      cut.stretch=was;setValley(0);selectDriftRoad(false);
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
    const fork={d:800,run:{gates:true}};
    assert.ok(!forksOpen(fork));
    selectDriftRoad(false);
    assert.ok(forksOpen(fork));
    assert.deepEqual(roadTables,original);
  `);
});

test("the everyday road comes round to the start at speed and events still finish",()=>{
  runGame(`
    for(const [mode,run] of [["drive",{gates:true}],["trial",{}]]){
      const events=[],car=new PR((t,e)=>events.push([t,e]));
      car.trafficEnabled=false;
      car.reset(23900,mode);
      Object.assign(car,{run,vel:30,started:true});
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

test("the background worker lays the same road as the page, on the pass and in Sakura",()=>{
  runGame(`
    import {runInNewContext} from "node:vm";
    for(const shape of ["sakura",false]){
      selectDriftRoad(shape);
      const worker={postMessage({data}){this.result=data}};
      runInNewContext(roadWorkerSource(),{self:worker});
      worker.onmessage({data:[roadTables,roadWidths]});
      for(const index of [0,1,8,9,80,236]){
        worker.onmessage({data:{kind:"grove",index}});
        const grove=r7(index);
        assert.equal(worker.result.length,grove.length);
        assert.ok(grove.every((x,i)=>Number.isFinite(x)&&x===worker.result[i]),"grove mismatch at "+index+" on "+shape);
        worker.onmessage({data:{kind:"road",index}});
        for(const {name,packet} of m7(index*de)){
          const result=worker.result.find(r=>r.name===name);
          assert.deepEqual(Array.from(result.packet.position),Array.from(packet.position));
        }
      }
    }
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

test("all ninety-eight vehicle meshes keep their wheels on the road at both detail levels",()=>{
  for(const name of ["lamborghini-urus-se","jaguar-e-type","jaguar-f-type-r","jaguar-xj220","lexus-lfa","subaru-brz","subaru-wrx-sti","mazda-furai","jeep-grand-commander","jeep-gladiator","rimac-nevera-r","mercedes-silver-lightning","mercedes-slr","mclaren-f1-lm","mclaren-720s","mclaren-x2","lincoln-continental-mark-v","lincoln-navigator","ferrari-roma","honda-civic-type-r","byd-yangwang-u9","mitsubishi-eclipse-95","lykan-hypersport","shelby-gt350","gmc-canyon-at4x","cadillac-ct5v-blackwing","mercedes-gls","lamborghini-diablo-gt","mclaren-gt","mclaren-elva","mclaren-speedtail","mclaren-senna","mclaren-765lt","vw-id-r","vw-golf-r","audi-rs-etron-gt","audi-r8-green-hell","audi-rs7","mercedes-maybach-s","gmc-yukon","gmc-sierra-at4x","gmc-hummer-ev","cadillac-eldorado-68","ferrari-daytona-sp3","cadillac-biarritz-59","nissan-gtr-pandem","hennessey-venom-f5","hennessey-exorcist","mustang-gt","mustang-gtd","bmw-m4-gt3","bmw-m4-competition","bugatti-bolide","pagani-zonda-revolucion","ford-gt-heritage","aston-db5","aston-valkyrie-spider","aston-valhalla","amg-g63","amg-gt3","apollo-evo","aston-valiant","aston-valour","aventador-svj","bentley-batur","bentley-continental-gt","bmw-m3-gtr","challenger-hellcat","charger-f9","chevelle-recoil","corvette-c8","defender-130","ferrari-599xx","ferrari-f40-lm","koenigsegg-jesko","lamborghini-veneno","viper-acr","delorean-bttf","ford-bronco","g700","koenigsegg-one1","ktm-xbow-gtx","land-cruiser-300","mazda-rx7-tcp","mb-770k","pagani-huayra-r-evo","peugeot-9x8","pontiac-gto","porsche911","ram-trx","raptor-r","rolls-royce-ghost","shelby-cobra","skyline-r33-lm","sl300-roadster","supra-bomex","trans-am","wrangler"]){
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
    pass.root.traverse(obj=>{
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
test("the driver's head turns 45 degrees at most, and the outside camera still goes all the way round",()=>{
  runGame(`
    const degrees=a=>a*180/Math.PI;
    for(const side of [-1,1]){
      const look=new TC();VFC.drag=true;VFC.yaw=side*9;
      look.update({look:side},.1,false,false,true);
      assert.ok(Math.abs(degrees(look.angle*HEAD_TURN)-side*45)<.01);
      VFC.yaw-=side*.3;
      look.update({look:0},.1,false,false,true);
      assert.ok(Math.abs(degrees(look.angle*HEAD_TURN))<45);
    }
    VFC.yaw=3;
    const look=new TC();
    look.update({look:0},.1,false,false,false);
    assert.equal(look.angle,3);
    look.update({look:0,back:true},.1,false,false,true);
    assert.equal(look.rear,true);
    VFC.yaw=0;VFC.drag=false;
  `);
});
test("the other player sees when you are out of the car, and your lamps still read right",()=>{
  runGame(`
    const car=new PR();car.reset(2150);car.carId=0;car.steer=.3;
    const prefs={designs:[B0()],paints:[0]};
    const sender=new WP(0),receiver=new WP(1);
    let now=1000;
    const send=()=>{now+=100;const msg=sender.frame(car,prefs,now,false);assert.ok(receiver.receive(msg,now),msg);return receiver.peer};
    const before=send(),beams=before.beamCode;
    assert.equal(before.parked,false);
    car.parked=true;
    assert.equal(send().parked,true);
    assert.equal(receiver.peer.beamCode,beams);
    assert.equal(receiver.peer.paused,false);
    car.parked=false;
    assert.equal(send().parked,false);
  `);
});
test("street lighting stays off in daylight and limits dusk pools to nearby active roads",async()=>{
  const {streetLighting}=await import("../assets/terraces.js");
  const u={dusk:{value:0}},system=streetLighting(u),car={x:0,z:0};
  for(let x=11;x>=1;x--)system.lights.push({x,y:6.74,z:0});
  system.update(car);
  assert.equal(u.streetCount.value,0);
  u.dusk.value=1;
  system.update(car);
  assert.equal(u.streetCount.value,8);
  assert.deepEqual([...u.streetCenters.value.filter((_,i)=>i%3===0)],[1,2,3,4,5,6,7,8]);
  system.update({x:200,z:0});
  assert.equal(u.streetCount.value,0);
});

test("bridge spans use shaded geometry in both road layouts",()=>{
  runGame(`
    {
      const uniforms={openCuts:{value:0}};
      const system=buildBridges(branchTypes,uniforms,oe,bridgeShift);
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

test("One:1 minimises sideslip across the garage and settles at high speed",()=>{
  runGame(`
    function measure(id,speed,wetness,assist){
      const car=new PR();
      car.select(id);car.reset(8620);
      Object.assign(car,{assist,wetness,vel:speed/3.6});
      car.setRatio(true);
      let slip=0,peak=0,rotation=0;
      // Use the same road sample and speed for every car. Reverse the
      // steering after 300 ms, then release it and allow 900 ms to settle.
      for(let j=-60;j<180;j++){
        car.d=8620;car.l=1.38;car.vel=speed/3.6;
        const turn=j<0?0:j<36?.55:j<72?-.55:0;
        O7(car,{turn,throttle:.35},1/120);
        if(j<0)continue;
        slip+=Math.abs(car.sideVel);
        peak=Math.max(peak,Math.abs(car.sideVel));
        rotation=Math.max(rotation,Math.abs(car.rot));
      }
      return {slip,peak,rotation,residual:Math.abs(car.rot)};
    }
    for(const assist of ["tour","sport"])for(const wet of [0,1]){
      const one=measure(5,160,wet,assist);
      assert.ok(one.rotation>.3,"must still turn promptly");
      ei.forEach((model,id)=>{
        if(model && id!==5)assert.ok(one.slip<measure(id,160,wet,assist).slip,model.name);
      });
      for(const speed of [300,500]){
        const result=measure(5,speed,wet,assist);
        assert.ok(result.peak<(speed===300?2.5:7.5));
        assert.ok(result.residual<.06);
      }
    }
  `);
});

test("One:1 launches hard, settles after steering and withstands heavy impacts",()=>{
  runGame(`
    const car=new PR();
    car.select(5);car.reset(8620);car.wetness=0;car.assist="sport";
    // Hold the road sample fixed to isolate acceleration from bends and traffic.
    function step(turn=0){
      car.d=8620;car.l=1.38;car.yaw=0;car.time+=1/120;
      O7(car,{throttle:1,turn},1/120);
    }
    for(let j=0;j<600;j++)step();
    assert.ok(car.kmh>290);
    for(let j=600;j<3600;j++)step();
    assert.ok(car.kmh>510 && car.kmh<=521);
    for(let j=0;j<36;j++)step(.35);
    assert.ok(car.rot>.2);
    for(let j=0;j<120;j++)step();
    assert.ok(Math.abs(car.rot)<.06 && Math.abs(car.sideVel)<.5);
    car.impact(20,1);
    assert.ok(!car.wrecked && car.bodyWear<.3 && car.engineDamage<.2);
    assert.ok(car.tyreDamage.every(d=>d<.5));
    car.impact(48,1);
    assert.ok(car.wrecked);
  `);
});

test("One:1 tyres resist rail abrasion, heat and puncture fatigue",()=>{
  runGame(`
    function wear(id){
      const car=new PR();
      car.select(id);car.reset(40);
      const wheel=car.ride.wheels[3];
      car.scrape=1;car.hand=1;
      Object.assign(wheel,{l:wheel.x,shoulder:1,film:0});
      for(let j=0;j<120;j++)Sk(car,wheel,3,1/120,60,.25,1);
      const damage=car.tyreDamage[3];
      car.scrape=0;car.tyreDamage[3]=.55;wheel.pressure=.6;
      Sk(car,wheel,3,1/120,60,.25,1);
      return [damage,wheel.treadHeat,wheel.fatigue];
    }
    const stock=wear(3);
    wear(5).forEach((v,j)=>assert.ok(v>0 && v<=stock[j]*.51));
  `);
});

test("the autopilot drives hard, overtakes and keeps the car off the walls",()=>{
  runGame(`
    for(const [id,wet] of [[37,0],[3,0],[36,0],[5,0],[5,1]]){
      let worst=0,top=0,time=0,steeringChange=0,samples=0;
      const car=new PR((name,hit)=>{if(name==="impact")worst=Math.max(worst,hit.deltaV||0)});
      car.carId=id;car.reset(40);car.wetness=wet;car.toggleCruise();
      for(;time<300;time+=1/60){
        const previous=car.angle;
        car.tick(CR,1/60);top=Math.max(top,car.vel);
        if(!car.passing && car.l>0 && car.vel>20){
          steeringChange+=Math.abs(car.angle-previous);
          samples++;
        }
      }
      assert.ok(car.autopilot&&!car.wrecked,ei[id].name);
      assert.ok((car.d-40)/time*3.6>102,ei[id].name+" averages "+(car.d-40)/time*3.6);
      assert.ok(top*3.6>165,ei[id].name+" reaches "+top*3.6);
      assert.ok(car.passes>3,ei[id].name+" passes "+car.passes);
      assert.ok(worst<3,ei[id].name+" hits "+worst);
      if(id===5){
        assert.ok(top*3.6>250 && car.passes>=8);
        assert.ok(steeringChange/samples<.0036);
        assert.equal(worst,0);
      }
    }
  `);
});

test("every per-car table covers the whole garage",()=>{
  runGame(`
    for(const table of [i1,Lk,zk,fd])assert.ok(table.length>=ei.length,table.length+" of "+ei.length);
    assert.equal(ei[37].name,"Ferrari 599XX Evo");
    assert.equal(rP(48000)[37].spacing.length,12);
    assert.equal(ei[38].name,"Koenigsegg Jesko Sadair's Spear");
    assert.equal(ei[42].name,"Lamborghini Veneno Roadster");
    assert.equal(ei[43].name,"Bugatti Bolide Concept");
    assert.equal(ei[48].name,"Aston Martin Valhalla");
    assert.equal(ei[54].name,"BMW M4 Competition");
    assert.equal(ei[58].name,"Pandem Nissan GT-R R35");
    assert.equal(ei[73].name,"GMC Hummer EV SUV");
    assert.equal(ei[89].name,"McLaren X2");
    assert.equal(ei[100].name,"Mercedes-Benz GLS 580");
    for(const [id,cylinders] of [[38,8],[39,10],[40,8],[41,8],[42,12],[43,16],[44,12],[45,6],[46,6],[47,12],[48,8],[49,8],[50,8],[51,8],[52,8],[53,6],[54,6],[55,8],[56,12],[57,8],[58,6],[59,12],[60,8],[61,8],[62,8],[63,8],[64,8],[65,8],[66,4],[67,8],[68,10],[69,8],[70,12],[71,8],[72,8],[73,8],[74,8],[75,6],[76,8],[77,6],[78,10],[79,4],[80,4],[81,6],[82,4],[83,6],[84,8],[85,8],[86,8],[87,12],[88,8],[89,8],[90,8],[91,6],[92,8],[93,4],[94,8],[95,4],[96,6],[97,8],[98,4],[99,8],[100,8]]){
      const sound=rP(48000)[id];
      for(const list of [sound.spacing,sound.gain,sound.mountArm])assert.equal(list.length,cylinders,ei[id].name);
      if(sound.bank)assert.equal(sound.bank.length,cylinders,ei[id].name);
      assert.ok(TRUCK_HELM[id]&&COCKPITS[id],ei[id].name);
      assert.ok(signalUniforms(id,Array).signalFront,ei[id].name);
    }
  `);
});

test("private Bay Expressway peers keep full distance, outer lanes and top speed",()=>{
  runGame(`
    setExpressway(true);
    const cars=[0,1].map(seat=>{
      const car=new PR();car.select(5);car.reset(0,"pair");car.run={gates:false,expressway:true};car.started=true;
      car.pair=new WP(seat,2);car.d=77000-70*seat;return car;
    });
    const prefs={designs:ei.map(()=>[0,0,0]),paints:ei.map(()=>0)};
    for(let i=0;i<120;i++){
      const now=1e6+i*1000/60;
      for(const [seat,car] of cars.entries()){
        car.vel=144.44;car.yaw=0;car.l=seat?6.75:-6.75;
        car.tick({throttle:1,brake:0,hand:0,turn:0},1/60);
        if(i%3===0)assert.ok(cars[1-seat].pair.receive(car.pair.frame(car,prefs,now,false),now),"at "+car.d);
      }
    }
    for(const car of cars){
      assert.ok(car.pair.peer.d>75000);
      assert.ok(Math.abs(car.pair.peer.l)>5);
      assert.equal(car.nearby.length,1);
    }
    assert.equal(lapsApart(0,75000),0);
    const car=cars[0];car.d=75000;car.l=far().width(car.d)+.5;
    assert.ok(v3(car.pair.frame(car,prefs,2e6,false)),"rounded guardrail contact");
    car.l=far().width(car.d)+1.3;
    assert.equal(v3(car.pair.frame(car,prefs,2e6,false)),null);
  `);
});

test("a private drive goes round, and both cars keep sight of each other",()=>{
  runGame(`
    const cars=[0,1].map(seat=>{
      const car=new PR();car.reset(0,"pair");car.run={gates:true};car.started=true;
      car.pair=new WP(seat,2);car.d=Nt-260-70*seat;return car;
    });
    const prefs={designs:ei.map(()=>[0,0,0]),paints:ei.map(()=>0)};
    const drive=(steps,each)=>{for(let i=0;i<steps;i++){
      cars.forEach((car,seat)=>{car.vel=38;car.yaw=0;car.l=seat?1.7:-1.7;car.tick({throttle:.4,brake:0,hand:0,turn:0},1/60)});
      const now=drive.now=(drive.now??1e6)+1000/60;
      if(i%3===0)cars.forEach((car,seat)=>assert.ok(cars[1-seat].pair.receive(car.pair.frame(car,prefs,now,false),now),"frame at "+car.d));
      each?.(i);
    }};
    drive(30);
    drive(1200,()=>{
      const [a,b]=cars,gap=(a.d-b.d+1.5*lapLength)%lapLength-lapLength/2;
      assert.ok(Math.abs(a.d-a.pair.peer.d-gap)<1&&Math.abs(b.pair.peer.d-b.d-gap)<1,"gap at "+a.d);
      assert.ok(a.nearby.length===1&&b.nearby.length===1,"in sight at "+a.d);
    });
    for(const car of cars)assert.ok(car.laps===2&&!car.finished&&car.d<500);
    // A car on the other road is out of sight.
    cars[0].pair.peer.sakura=true;kR(cars[0],0);
    assert.equal(cars[0].nearby.length,0);
  `);
});

test("the other car stays on the tunnel road beyond the joint",()=>{
  runGame(`
    const draw=(d,l)=>{
      const f={remote:true,active:true,d,l,yaw:0,sign:1,time:0};
      const body=Object.assign(new ye(),{panelDamage:true,rims:[],data:{lite:true},poseTraffic(){},params:{lamps:{},brake:{value:0}}});
      const at={value:Array.from({length:9},()=>new Ut())};
      tR.prototype.updateTraffic.call({trafficPool:new Map([[f,body]]),look:{},partner:()=>null,camera:body,localCars:[],
        u:{cars:at,axes:{value:at.value.map(()=>new B())},trafficBeams:{value:[]}}},{d,nearby:[f]},0);
      return body;
    };
    for(const joint of [Nt+lapEnd,lapStart]){
      const a=draw(joint-.02,1.7),b=draw(joint+.02,1.7);
      assert.ok(a.position.distanceTo(b.position)<.08,"no step at "+joint);
      assert.ok(a.quaternion.angleTo(b.quaternion)<.03,"no turn at "+joint);
    }
  `);
});

test("the GT3 RS wheel has a rebuilt centre and keeps its rim and paddles",()=>{
  runGame(`
    const {readFileSync}=await import("node:fs"),{gunzipSync}=await import("node:zlib");
    let file=readFileSync("../models/porsche911-cockpit.bin");
    if(file[0]===31)file=gunzipSync(file);
    const part=kM(file.buffer.slice(file.byteOffset,file.byteOffset+file.length),1)[0],old=part.wheel;
    const count=(g,m)=>{let n=0;for(const i of g.index.array)n+=g.attributes.finish.getX(i)===m;return n};
    porscheWheel(part,{Geometry:te,Attribute:lt});
    const {position:p,normal:n}=part.wheel.attributes;
    assert.ok(p.array.every(Number.isFinite)&&part.wheel.index.array.every(i=>i<p.count));
    for(const m of [67,81,9])assert.equal(count(part.wheel,m),count(old,m));
    for(let i=0;i<p.count;i++){
      assert.ok(Math.hypot(p.getX(i),p.getY(i))<.19&&Math.abs(p.getZ(i))<.09);
      assert.ok(Math.abs(Math.hypot(n.getX(i),n.getY(i),n.getZ(i))-1)<.03);
    }
  `);
});

test("the One:1's whole steering wheel turns and its dash parts are in place",()=>{
  runGame(`
    const {readFileSync}=await import("node:fs"),{gunzipSync}=await import("node:zlib");
    let file=readFileSync("../models/koenigsegg-one1-cockpit.bin");
    if(file[0]===31)file=gunzipSync(file);
    const part=koenigseggCabin(kM(file.buffer.slice(file.byteOffset,file.byteOffset+file.length),1)[0],{Geometry:te,Attribute:lt});
    for(const g of [part.wheel,part.cabin]){
      const {position:p,normal:n}=g.attributes;
      assert.ok(p.array.every(Number.isFinite)&&g.index.array.every(i=>i<p.count));
      for(let i=0;i<p.count;i++)assert.ok(Math.abs(Math.hypot(n.getX(i),n.getY(i),n.getZ(i))-1)<.03);
    }
    const uses=(g,m)=>g.index.array.reduce((s,i)=>s+(g.attributes.finish.getX(i)===m),0);
    for(const m of [20,21,24,25])assert.ok(uses(part.cabin,m)>0,"live surface "+m);
    // Rim, hub and paddles belong to the wheel, and nothing of a hub stays behind.
    const w=part.wheel.attributes,c=part.cabin.attributes,roles=new Set();
    let hub=0,left=0;
    for(let i=0;i<w.position.count;i++){roles.add(w.finish.getZ(i));hub+=Math.hypot(w.position.getX(i),w.position.getY(i))<.06}
    for(let i=0;i<c.position.count;i++)left+=Math.abs(c.position.getX(i)-part.x)<.14&&Math.abs(c.position.getY(i)-part.y)<.06&&c.position.getZ(i)>part.z-.01&&c.position.getZ(i)<-.3;
    assert.ok(hub>500&&left===0,hub+" "+left);
    assert.deepEqual([...roles].sort(),[0,1,2]);
  `);
});

test("the garage lists every drivable car and names its maker",()=>{
  const body=readFileSync("assets/index-CobbB2bV.js","utf8");
  const order=readFileSync("assets/car-picker.js","utf8").match(/carOrder=\[([\d,]+)\]/)[1];
  const lists=[...body.matchAll(/\[(3,4,5,9,0,1,2,10,[\d,]+)\]/g)].map(m=>m[1]);
  assert.ok(lists.length>=2);
  for(const list of lists)assert.equal(list,order);
  const ids=order.split(",").map(Number),last=Math.max(...ids);
  const makers=body.match(/\[([^\[\]]*"Rolls-Royce"[^\[\]]*)\]\[t\.carId\]/)[1].split(",");
  for(const id of ids)assert.ok(makers[id],"maker of car "+id);
  runGame(`assert.equal(ei.length,${last+1})`);
});

test("the exit leads to the highway, back again, and round from its far end",()=>{
  runGame(`
    import {offset as sideOffset} from "./branches.js?v=14";
    const exit=gates[1];
    function trip(start,speed,{back=false,city=false,l=back?-1.9:1.9},done,steps=3000){
      const seen=[],car=new PR((name,x)=>{if(["highway","arrived","finish","lap"].includes(name))seen.push([name,x]);if(name==="impact")seen.push(["impact",car.d])});
      setValley(0);setExpressway(city);
      car.trafficEnabled=false;car.reset(Math.max(0,start));
      Object.assign(car,{d:start,run:{gates:!city,expressway:city,highway:true},vel:speed,started:true,l,yaw:back?Math.PI:0});
      const way=back?-1:1,lane=way*1.9;
      for(let i=0;i<steps&&!done(car);i++){
        const side=d=>!cityDrive&&d>exit[0]&&car.d<exit[1]+10?sideOffset(Math.min(exit[1],d),exit)+Math.max(0,d-exit[1])*.5:0;
        const reach=6+car.vel*.55,to=car.d+way*reach*.93;
        const aim=Math.atan2(side(to)+lane-car.l,to-car.d)-car.yaw,off=Math.atan2(Math.sin(aim),Math.cos(aim));
        car.tick({turn:N(2*Math.sin(off)/reach*car.vel**2/9+off*1.4,-1,1),throttle:car.vel<speed?.6:0,brake:0,hand:0},1/60);
      }
      return {seen,car};
    }
    for(const speed of [14,24,34]){
      const on=trip(exit[0]-30,speed,{},c=>cityDrive&&c.d>120);
      assert.deepEqual(on.seen,[["highway",1]],"on at "+speed);
      assert.ok(cityDrive&&on.car.sector===0&&on.car.run.expressway&&!on.car.run.gates);
      const home=trip(-100,speed,{back:true,city:true},c=>!cityDrive&&c.d<exit[0]-10);
      assert.deepEqual(home.seen,[["highway",-1]],"back at "+speed);
      assert.ok(!cityDrive&&Math.abs(home.car.l)<4&&home.car.run.gates);
      const round=trip(cityLength-150,speed,{city:true},c=>!cityDrive&&c.d>5,4500);
      assert.deepEqual(round.seen.map(e=>e[0]),["arrived","highway"],"round at "+speed);
      assert.equal(round.seen[1][1],2);
      assert.equal(round.car.offAir,false);
      assert.ok(!cityDrive&&!round.car.finished&&round.car.sector===0&&Nt===24000);
    }
    // Staying on the bridge passes the exit by.
    const straight=trip(exit[0]-30,24,{},()=>true).car;
    straight.trafficEnabled=false;straight.toggleCruise();
    for(let i=0;i<1200;i++)straight.tick(CR,1/60);
    assert.ok(!cityDrive&&straight.d>exit[1]+100&&!straight.bodyWear);
    // The autopilot goes round by itself, on to the right-hand side of the valley road.
    setExpressway(true);
    const pilot=new PR();pilot.reset(cityLength-1200);pilot.run={gates:false,expressway:true,highway:true};pilot.toggleCruise();
    for(let i=0;i<60*90&&(cityDrive||pilot.d<60);i++)pilot.tick(CR,1/60);
    assert.ok(!cityDrive&&pilot.autopilot&&!pilot.wrecked&&pilot.l>.5,"pilot at "+pilot.d+" "+pilot.l);
    // A private drive stays on the highway to the finish.
    setExpressway(true);
    const pair=new PR();pair.reset(cityLength-40);pair.run={gates:false,expressway:true,highway:false};Object.assign(pair,{vel:30,started:true});
    for(let i=0;i<200;i++)pair.tick(CR,1/60);
    assert.ok(cityDrive&&pair.finished&&pair.d===cityLength);
    setExpressway(false);
  `);
});

test("the route map can be opened inside every tunnel",()=>{
  runGame(`
    const ctx=new Proxy({},{get:(_,k)=>k==="createLinearGradient"?()=>({addColorStop(){}}):()=>{},set:()=>true});
    document.getElementById=()=>({getContext:()=>ctx});
    for(const [city,stations] of [[false,[lapStart+1,0,Nt,Nt+lapEnd]],...["bay","aurora","furka"].map(kind=>{const tube=farTube(kind);return [kind,[tube.arrive,0,farRoads[kind].length,tube.leave]]})]){
      setExpressway(city);
      for(const d of stations)EP({d},true,d);
    }
    setExpressway(false);
  `);
});

test("expressway drivers flash, sound the horn and go round a slow player",()=>{
  runGame(`
    setExpressway(true);
    const car=new PR();car.reset(20000);car.wetness=0;car.started=true;
    const follower=T0(car.trafficRandom,car.d-60,1);
    Object.assign(follower,{flow:1,outer:false,l:1.95,targetLane:1.95,speed:26,desired:28,changeAfter:0,signalUntil:0,signal:0,laneIntent:null});
    car.traffic=[follower];car.l=1.95;
    let flashed=false,honked=false,signalled=false,round=false;
    for(let i=0;i<60*14;i++){
      car.vel=6;car.l=1.95;car.yaw=0;car.tick(CR,1/60);
      flashed||=follower.flashT>0;honked||=!!follower.honk;signalled||=follower.signal!==0;
      round||=follower.outer;
    }
    assert.ok(flashed,"flash");
    assert.ok(signalled&&round,"goes round with an indicator");
    assert.ok(!follower.wrecked&&!car.bodyWear);
    // With no room to pass, the driver waits behind, flashes and then honks.
    const stuck=new PR();stuck.reset(20000);stuck.started=true;
    const waiting=T0(stuck.trafficRandom,stuck.d-60,1);
    Object.assign(waiting,{flow:-1,outer:true,l:-6.75,targetLane:-6.75,speed:26,desired:35,changeAfter:0,signalUntil:0,signal:0,laneIntent:null});
    stuck.traffic=[waiting];
    for(let i=0;i<60*12;i++){stuck.vel=6;stuck.l=-6.75;stuck.yaw=0;stuck.tick(CR,1/60);honked||=!!waiting.honk}
    assert.ok(honked,"horn");
    assert.ok(!waiting.wrecked&&!stuck.bodyWear&&waiting.d<stuck.d);
    waiting.wrecked=true;stuck.time+=1;for(let i=0;i<20;i++)stuck.tick(CR,1/60);
    assert.equal(waiting.hazard,true);
    setExpressway(false);
  `);
});

test("steering calms down at speed, and stays quick in town and on the handbrake",()=>{
  runGame(`
    setExpressway(true);
    const drive=(mph,id=5)=>{
      const car=new PR();car.select(id);car.reset(30000,"drive");
      Object.assign(car,{run:{gates:false,expressway:true},started:true,wetness:0,trafficEnabled:false,vel:mph/2.237,l:2.25,yaw:0});
      return car;
    };
    const steer=(car,turn,time,hand=0)=>{for(let i=0;i<time*60;i++){car.traffic.length=0;car.tick({throttle:.4,brake:0,hand,turn},1/60)}};
    // Swing right, left and back at full lock, held for half a second and longer.
    for(const id of [5,36])for(const mph of [120,160])for(const hold of [.25,.5]){
      const car=drive(mph,id);let far=0;
      for(const [turn,time] of [[1,hold],[-1,hold*2],[1,hold],[0,.6]])for(let i=0;i<time*60;i++){steer(car,turn,1/60);far=Math.max(far,Math.abs(car.l-2.25))}
      assert.ok(far<(hold>.4?7:2),id+" at "+mph+" sways "+far);
      assert.equal(car.bodyWear,0);
    }
    const after=(mph,hand)=>{const car=drive(mph);steer(car,1,.15,hand);return car.angle};
    assert.ok(after(25,0)>.8);
    assert.ok(after(120,0)<.55 && after(120,0)>.3);
    assert.ok(after(120,1)>.6);
    // Holding the key still reaches a firm turn.
    const car=drive(100);steer(car,1,.4);assert.ok(car.angle>.6);
    setExpressway(false);
  `);
});

test("wrong-way driving, U-turns and camera views stay stable without self-steering or flipping",()=>{
  runGame(`
    // 1. Slow/medium wrong-way driving, mid-U-turn angles, and >2*PI yaw stay calm and do not tilt the handle.
    setExpressway(true);
    for(const [yaw,vel] of [[Math.PI,2],[Math.PI,30],[1.5,15],[2.0,15],[2*Math.PI,20],[2*Math.PI+0.1,20]]){
      const car=new PR();car.select(3);car.reset(30000,"drive");
      Object.assign(car,{run:{gates:false,expressway:true},started:true,wetness:0,trafficEnabled:false,yaw,vel});
      for(let i=0;i<60;i++)car.tick({throttle:.3,brake:0,hand:0,turn:0},1/60);
      assert.ok(Math.abs(car.steer)<.005,"steer "+car.steer+" at yaw="+yaw);
      assert.ok(Math.abs(car.rot)<(yaw>6.2&&yaw!==2*Math.PI?.08:.02),"rot "+car.rot+" at yaw="+yaw);
      assert.ok(Math.abs(car.yaw)<=Math.PI+1e-6,"wrapped yaw "+car.yaw);
    }
    setExpressway(false);

    // 2. Chase, hood, bumper and cockpit cameras all stay aligned with the car at 0, 60 deg, and 180 deg wrong-way.
    const cam=new nn();cam.aspect=16/9;
    const dummyCar=Object.assign(new ye(),{
      shell:new ye(),visible:true,data:{id:3},
      params:{cabinClear:{value:0},paintRGB:{value:new ve()},coachFinish:{value:new Ut()},coatState:{value:new Ut()},sillState:{value:new B()}},
      pose(){},updateAero(){},
    });
    const dummyRefl=Object.assign(new ye(),{params:{paintRGB:{value:new ve()},coachFinish:{value:new Ut()}},pose(){}});
    const dummyCockpit={
      prime(){},root:{visible:false},inside:false,own:()=>false,
      update(t,a,car,f,ang){
        const A=new xn(-.13-(t.pitch||0)*.59,N(-N(angDiff(t.camYaw??t.yaw??0,t.yaw||0),-.22,.22)*.33-ang*HEAD_TURN,-HEAD_LIMIT,HEAD_LIMIT),-.58*(t.roll||0),"YXZ");
        a.quaternion.copy(car.quaternion).multiply(new je().setFromEuler(A));
      }
    };
    const game={
      camera:cam,camIndex:0,car:dummyCar,reflector:dummyRefl,look:new TC(),cockpit:dummyCockpit,
      u:{eyePos:{value:new B()},playerPos:{value:new B()},playerDir:{value:new B()},brakePower:{value:0},lampsOn:{value:0},forest:{value:0},under:{value:0},dusk:{value:0},cityNight:{value:0},rainCloud:{value:0}},
      showCabin(){},
    };
    for(const yaw of [0,1.05,Math.PI]){
      const s=new PR();s.select(3);s.reset(1000);s.yaw=yaw;s.vel=20;
      for(let i=0;i<60;i++)V7(s,1/60);
      const carFwd=new B(Math.sin(roadHeading(s.d,s.l)+s.yaw),0,-Math.cos(roadHeading(s.d,s.l)+s.yaw));
      for(const idx of [0,1,2,3,4]){
        game.camIndex=idx;game.look.angle=0;game.look.enabled=false;
        tR.prototype.updateCar.call(game,s,false);
        tR.prototype.positionCamera.call(game,s,null);
        const fwd=new B(0,0,-1).applyQuaternion(cam.quaternion);
        assert.ok(fwd.dot(carFwd)>.9,"cam "+idx+" dot "+fwd.dot(carFwd)+" at yaw="+yaw);
      }
    }
    // 3. Outer-lane look-around on Bay Expressway keeps chase distance and does not collapse onto the car, and inside look clears stale pitch.
    setExpressway(true);
    const s=new PR();s.select(3);s.reset(30000);s.l=6;s.vel=20;
    for(let i=0;i<10;i++)V7(s,1/60);
    game.camIndex=0;game.look.angle=.5;game.look.enabled=true;
    tR.prototype.updateCar.call(game,s,false);
    tR.prototype.positionCamera.call(game,s,null);
    assert.ok(cam.position.distanceTo(dummyCar.position)>4);
    VFC.pitch=.4;
    game.look.update({look:0},.1,false,false,true);
    assert.equal(VFC.pitch,0);
    setExpressway(false);
  `);
});
