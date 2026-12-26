import {extraWidth,EXTRA} from "./road-width.js";
import {valley} from "./valley.js";
import {inTube,farTube,lapStart,lapMouth} from "./tubes.js";
// The existing route uses survey distance d and signed lateral offset l in
// metres. Keep that same frame for physics, tyres, scenery, map and both peers.
const edge=4.585,divider=10;
// The torii road: right for Sakura Pass, straight on for Autumn Valley. It never
// comes back to the bridge. It crosses the gorge on a viaduct of its own, goes
// into the rock at `portal`, and comes out on Sakura Pass at `mouth`. Stations
// `leave` and `arrive` are the same place, deep in the tunnel that joins them.
export const torii={portal:860,leave:920,mouth:1200,arrive:1056,ease:80,slope:.5};
// Start and end stations, and the side it leaves on. Both forks leave the first
// span of a bridge, up to `spanEnd`, and run into the hill beyond it at `portal`.
const fork=(start,spanEnd,name)=>Object.assign([start,start+212,22],
  {pad:EXTRA,portal:start+142,leave:start+202,spanEnd,name});
const toriiRoad=fork(718,818,"Sakura Pass");
// The exit to the Bay Expressway, through a tunnel to the start of the highway.
export const highwayExit=Object.assign(fork(2902,3011,"Bay Expressway"),{city:"bay"});
// And the one to Aurora Pass, off the long bridge past San Luca.
export const auroraExit=Object.assign(fork(8942,9061,"Aurora Pass"),{city:"aurora"});
// The last one, to the Furka Pass, leaves the high bridge beyond that.
export const furkaExit=Object.assign(fork(11310,11439,"Furka Pass"),{city:"furka"});
export const gates=[toriiRoad,highwayExit,auroraExit,furkaExit];
export const exitTo=city=>gates.find(cut=>cut.city===city);
const forkBy=(d,past=0)=>valley.city?undefined:gates.find(([a,b])=>d>=a&&d<=b+past);
export function branchAt(d){return forkBy(d)}
export function offset(d,cut=branchAt(d)){
  return !cut||d<=cut[0]||d>cut[1]?0:sideLine(d,cut);
}
// Offsets are measured square to the main road, so a road that leaves it at an
// angle needs a wider slice to keep its width.
const veer=(d,cut=forkBy(d,12))=>cut?torii.slope*Math.max(0,Math.min(1,(d-cut[0])/torii.ease)):0;
const flare=d=>Math.hypot(1,veer(d));
// The road falls away from its centre line. Carried out along the torii road that
// fall would tilt it more and more, so there it levels off around its own lanes.
function level(d,l){
  const cut=forkBy(d,12);
  if(!cut||d<=cut[0])return 0;
  const w=sideLine(d,cut);
  if(l<w*.5)return 0;
  const k=Math.max(0,Math.min(1,(w-12)/18));
  return k*k*(3-2*k)*w;
}
function sideLine(d,cut){
  const x=d-cut[0],{ease,slope}=torii;
  return slope*(x<ease?x*x/(2*ease):x-ease/2);
}
export function crown(d,l){const w=level(d,l);return .00117*(l*l-2*w*(l-w))}
export const crownSlope=(d,l)=>.00234*(l-level(d,l));
// A point `x` metres to the right of the torii road and `s` metres further on.
export function beside(T,d,x=0,y=0,s=0){
  const v=veer(d),k=Math.hypot(1,v),at=d+(s-x*v)/k,l=offset(d)+(s*v+x)/k;
  return T.point(at,l,y-crown(at,l));
}
export const toriiYaw=(T,d)=>T.heading(d)+Math.atan(veer(d));

// Moves the car through the tunnel. Returns 1 on to Sakura Pass, -1 back to the
// torii road, or 0 when it is not in the tunnel.
export function passTorii(car){
  if(!gatesOpen(car)||car.mode!=="drive"&&car.mode!=="pair")return 0;
  if(!valley.road)return enter(car,toriiRoad,torii.arrive);
  return car.d<torii.arrive-1?comeBack(car,toriiRoad,torii.arrive):0;
}
// The same for the exits to the highway and Aurora Pass: 1 on to it, -1 back to the
// exit, and 2 from its far end to the start of the valley road. `car.bound` is which.
export function passHighway(car){
  if(!car.run?.highway||car.mode!=="drive")return 0;
  if(!valley.city){
    const cut=branchAt(car.d);
    if(!cut?.city||!isOpen(car.run,cut)||!enter(car,cut,farTube(cut.city).arrive))return 0;
    car.bound=cut.city;
    return 1;
  }
  const {arrive,leave}=farTube();
  car.bound=valley.city;
  if(car.d<arrive-1)return comeBack(car,exitTo(valley.city),arrive);
  if(car.d<leave)return 0;
  car.d+=lapStart-leave;
  return 2;
}
// `along` and `across` are metres from the joint, square to the side road. Out there
// the main road's bend makes one station `cut.stretch` metres long, which the game
// fills in, so that the car points the same way on both sides of the joint.
function joint(cut){
  const c=cut.stretch??1,v=torii.slope/c;
  return {leave:cut.leave,x:sideLine(cut.leave,cut),v,c,k:Math.hypot(1,v),turn:Math.atan(v)};
}
function enter(car,cut,arrive){
  const {leave,x,v,c,k,turn}=joint(cut);
  if(car.d>=leave-8&&car.d<=cut[1]+4&&laneCenter(car.d,car.l)){
    const s=(car.d-leave)*c,l=car.l-x,along=(s+v*l)/k;
    if(along<0)return 0;
    car.d=arrive+along;car.l=(l-v*s)/k;car.yaw-=turn;car.camYaw-=turn;
    return 1;
  }
  return 0;
}
function comeBack(car,cut,arrive){
  const {leave,x,v,c,k,turn}=joint(cut),along=car.d-arrive,across=car.l;
  car.d=leave+(along-across*v)/k/c;car.l=x+(along*v+across)/k;car.yaw+=turn;car.camYaw+=turn;
  return -1;
}
// How far the suspension bridge moves its right side out to clear a fork. Only the
// first span makes way for the side road; the ones after it are untouched.
export const bridgeShift=d=>d>(branchAt(d)?.spanEnd??0)?0:offset(d);
export function laneCenter(d,l){
  const x=offset(d,branchAt(d,l));
  return Math.abs(l-x)<Math.abs(l)?x:0;
}
export function localLane(d,l){
  const cut=branchAt(d,l);
  if(!cut||cut[2]*l<=0)return l;
  const shift=offset(d,cut);
  return Math.abs(l-shift)<Math.abs(l)?l-shift:l;
}

// Rendered median ends and collision faces use the same two-metre stations.
for(const cut of gates){
  cut.islands=[];
  let island;
  for(let d=cut[0];d<=cut[1];d+=2){
    if(Math.abs(offset(d,cut))>=divider+2*cut.pad){
      if(!island){island=[d,d];cut.islands.push(island)}
      island[1]=d;
    }else island=null;
  }
  cut.islands=cut.islands.filter(([a,b])=>b>a);
}
function islandAt(cut,d){return cut.islands.find(([a,b])=>d>=a&&d<=b)}
export function boundary(d,l){
  const cut=branchAt(d,l);
  if(!cut||cut[2]*l<0)return;
  const sign=Math.sign(cut[2]),q=l*sign,w=Math.abs(offset(d,cut));
  if(islandAt(cut,d)){
    if(q<w*.5)return {sign,limit:()=>4.31+cut.pad};
    if(q<w)return {sign:-sign,limit:x=>(4.31+cut.pad)*flare(x)-Math.abs(offset(x,cut))};
  }
  return {sign,limit:x=>(4.31+cut.pad)*flare(x)+Math.abs(offset(x,cut))};
}
// Distance inside a parapet. At a crossover the end face can stop the
// car longitudinally, so resolving only its side would snap it to a lane.
function penetration(d,l,r=0){
  const cut=branchAt(d,l);
  const side=l<0?-1:1,q=Math.abs(l);
  if(!cut)return q+r>4.31+extraWidth(d)?[q+r-4.31-extraWidth(d),0,side]:undefined;
  const w=cut[2]*l>0?Math.abs(offset(d,cut)):0;
  const slope=()=>Math.abs(offset(d+.5,cut))-Math.abs(offset(d-.5,cut));
  const limit=4.31+cut.pad,far=w?limit*flare(d):limit;
  if(q+r>w+far)return [q+r-w-far,w?-slope():0,side];
  if(!w||q+r<limit||q-r>w-far)return;
  for(const [a,b] of cut.islands){
    const start=d-a+r,end=b-d+r;
    if(start<0||end<0)continue;
    const inner=q+r-limit,outer=w-far-q+r;
    const depth=Math.min(inner,outer,start,end);
    if(depth===start)return [depth,1,0];
    if(depth===end)return [depth,-1,0];
    return depth===inner?[depth,0,side]:[depth,slope(),-side];
  }
}
export function offRoad(d,l,r=0){return !!penetration(d,l,r)}
export function roadContact(car,hull,heading,curve){
  const {d,l,yaw}=car;
  if(Math.abs(l)<1.45||!branchAt(d,l))return;
  const h=curve(d),stretch=Math.max(.5,1-h*l);
  const c=Math.cos(yaw),s=Math.sin(yaw),theta=heading(d);
  const C=Math.cos(theta),S=Math.sin(theta);
  let best;
  for(const [x,y] of hull){
    const f=c*x-s*y,r=s*x+c*y;
    const sample=d+f/stretch;
    const hit=penetration(sample,l+r-.5*h*f*f/stretch);
    if(!hit)continue;
    const [depth,forward,right]=hit,len=Math.hypot(forward/stretch,right);
    if(best&&best.depth>=depth/len)continue;
    const angle=heading(sample)+Math.atan2(right,forward/stretch);
    best={nx:Math.cos(angle),ny:Math.sin(angle),depth:depth/len,x:C*f-S*r,y:S*f+C*r};
  }
  return best;
}

// The walled stretch of gate road under the car, if it is on one.
export function gateAt(d,l){
  if(valley.road)return null;
  const cut=gates.find(([a,b])=>d>=a&&d<=b);
  const span=cut&&islandAt(cut,d);
  return span&&laneCenter(d,l)?span:null;
}
// The everyday road and Sakura Pass open the torii road. Events and Drift do not.
const gatesOpen=car=>!!car.run?.gates;
// A private drive keeps both cars in the valley, so only solo runs have the exits.
const isOpen=(run,cut)=>!!run?.gates&&!valley.road&&!valley.city&&(!cut.city||!!run.highway);
export const forksOpen=car=>{const cut=branchAt(car.d);return !!cut&&isOpen(car.run,cut)};
// Whether the fork nearest to the car is open. They are far enough apart that
// only one is ever in sight.
const middle=cut=>(cut[0]+cut[1])/2;
export const nearestOpen=car=>isOpen(car.run,gates.reduce((a,b)=>Math.abs(middle(b)-car.d)<Math.abs(middle(a)-car.d)?b:a));
// Centre of the side road under the car, or 0 on the main carriageway.
export const forkLane=car=>forksOpen(car)?laneCenter(car.d,car.l):0;
// How far a gate road veers from the main one here, so that the steering aid
// and camera of the everyday road follow the way the driver has taken.
export function gateYaw(car){
  if(car.l<=0||!forksOpen(car))return 0;
  const x=offset(car.d);
  return x>0?Math.atan((offset(car.d+.5)-offset(car.d-.5))/(torii.stretch?.(car.d,x)??1))*Math.min(1,1.25*car.l/x):0;
}
// Slope of the side road under the car: metres to the right per metre along the
// main road. 0 anywhere else.
export function toriiSlope(car){
  const cut=branchAt(car.d);
  if(!cut||!isOpen(car.run,cut)||car.d<=cut[0])return 0;
  const w=sideLine(car.d,cut);
  return veer(car.d)*Math.max(0,Math.min(1,2*car.l/w-1));
}
// The map loses reception once the car has taken a side road and finds it again on
// the far side of the tunnel, whichever way it is driven. The tunnel at the end of
// the highway does the same; `offAir` carries it over to the start of the valley.
export function noSignal(car){
  if(valley.city)return !!car.run?.highway&&(car.d<farTube().mouth||car.d>farTube().exit);
  if(!gatesOpen(car))return false;
  if(car.offAir&&car.d<lapMouth)return true;
  if(valley.road)return car.d<torii.mouth;
  const cut=branchAt(car.d);
  if(!cut||!laneCenter(car.d,car.l)||toriiSlope(car)<.25)return false;
  return car.d>cut.portal||Math.cos(car.yaw||0)>0;
}

export function drawCuts(ctx,d,project,run){
  for(const cut of gates){
    if(!isOpen(run,cut)||cut[0]>d+540||cut[1]<d-220)continue;
    ctx.beginPath();
    for(let s=cut[0];s<=cut[1];s+=2)ctx.lineTo(...project(s,offset(s,cut)));
    ctx.lineWidth=4.2;ctx.strokeStyle="#15232b";ctx.stroke();
    ctx.lineWidth=2.45;ctx.strokeStyle=cut.city==="aurora"?"#8f9bff":cut.city==="furka"?"#6fb4ff":cut.city?"#7fe0c4":"#ff9dbb";ctx.stroke();
  }
}
export function forkHint(car){
  const cut=gates.find(([a,b])=>car.d>=a-400&&car.d<b);
  if(!cut||!isOpen(car.run,cut))return null;
  const [a]=cut;
  if(gateAt(car.d,car.l))return {label:"Tunnel to "+cut.name,distance:Math.max(0,cut.portal-car.d)};
  const ahead=cut.islands[0][0]-car.d;
  return ahead>0?{label:cut.name+" · keep right",distance:car.d<a?a-car.d:ahead}:null;
}

// Cache by streamed vegetation batch. The original records stay untouched
// so all trees and roadside objects return during events.
const masks=new WeakMap();
export function roadside(batch,index,station,T){
  let mask=masks.get(batch);
  if(!mask){mask=new Uint8Array(batch.length/20);masks.set(batch,mask)}
  const i=index/20;
  if(mask[i])return mask[i]===2;
  mask[i]=1;
  if(inTube(batch[index+12],batch[index+14],batch[index+19]<9?6:1)){mask[i]=2;return true}
  if(valley.road||!gates.some(([a,b])=>station>=a-100&&station<=b+20))return false;
  const x=batch[index+12],z=batch[index+14];
  let d=station+40;
  for(let j=0;j<4;j++){
    const p=T.point(d),h=T.heading(d);
    d+=(x-p.x)*Math.sin(h)-(z-p.z)*Math.cos(h);
  }
  const p=T.point(d),h=T.heading(d),l=(x-p.x)*Math.cos(h)+(z-p.z)*Math.sin(h);
  const cut=branchAt(d,l);
  if(!cut||cut[2]*l<0||Math.abs(l)<3.9)return false;
  const pad=(batch[index+19]<9?3:1)+(d>cut.portal-24?4:0);
  if(Math.abs(l)>Math.abs(offset(d,cut))+(edge+cut.pad)*flare(d)+pad)return false;
  // Trees keep the ground between the bridge and the torii viaduct.
  if(l>edge+cut.pad+pad&&l<offset(d,cut)-(edge+cut.pad)*flare(d)-pad)return false;
  mask[i]=2;
  return true;
}

// Fade the shoulder and solid white line where the rail opens. Store
// only negative values in the unused daylight colour channel, so the
// main track and tunnel lights render exactly as before during events.
export function markAsphalt(mesh){
  const {uv,tone}=mesh.geometry.attributes;
  for(let i=0;i<uv.count;i++){
    const l=uv.getX(i),d=uv.getY(i),cut=branchAt(d,l);
    if(!cut||cut[2]*l<=0||Math.abs(l)<3.5||islandAt(cut,d))continue;
    tone.setY(i,-Math.min(1,Math.abs(offset(d,cut))*.55));
  }
}

// Mask existing metalwork only at the ramps. Project vertices back to
// station and offset, including the bridge meshes' local origin.
export function markGate(mesh,start,end,T){
  const {point,heading,Attribute}=T;
  const g=mesh.geometry,xyz=g.attributes.position;
  const bridge=!!g.attributes.packedNormal;
  const mask=bridge?new Float32Array(xyz.count*4):new Uint8Array(xyz.count);
  g.setAttribute(bridge?"widen":"gate",new Attribute(mask,bridge?4:1));
  if(!gates.some(([a,b])=>start<=b&&end>=a))return;
  const center=point(start),origin=mesh.position;
  for(let i=0;i<xyz.count;i++){
    const x=xyz.getX(i)+origin.x,z=xyz.getZ(i)+origin.z,y=xyz.getY(i)+origin.y;
    let d=start+(center.z-z);
    for(let j=0;j<3;j++){
      const p=point(d),h=heading(d);
      d+=(x-p.x)*Math.sin(h)-(z-p.z)*Math.cos(h);
    }

    const p=point(d),h=heading(d);
    const l=(x-p.x)*Math.cos(h)+(z-p.z)*Math.sin(h);
    const cut=branchAt(d,l);
    if(!cut)continue;
    const side=l*Math.sign(cut[2]),height=y-point(d,l).y;
    if(!bridge){
      if(side>3.95&&height>-.4)mask[i]=1;
      continue;
    }
    // Flare the existing walkway and its cable anchors with the ramp.
    // Keep the piers and overhead trusses fixed to their original survey.
    const base=Math.max(0,Math.min(1,(side-2.7)/1.6,(height+3.5)/3.35));
    const factor=base*Math.max(0,Math.min(1,(35-height)/32));
    const shift=offset(d,cut)*factor;
    mask[4*i]=Math.cos(h)*shift;
    mask[4*i+1]=point(d,l+shift).y-point(d,l).y-.00117*shift*(2*l+shift);
    mask[4*i+2]=Math.sin(h)*shift;
  }
}

export function buildCuts(game,T){
  const {point,heading,Builder,chunk}=T;
  const spans=gates.map(cut=>{
    const [a,b,peak]=cut,side=Math.sign(peak);
    const road=new Builder(),hard=new Builder();
    const at=(d,l,y=0)=>point(d,l,y-crown(d,l));
    const width=d=>Math.abs(offset(d,cut)),half=edge+cut.pad,railX=4.45+cut.pad;
    const broad=d=>flare(d);
    const sep=d=>!!islandAt(cut,d);
    const steel=cut.city?[.29,.33,.35]:[.62,.105,.05],concrete=[.32,.315,.306];
    function rail(d,base,s){
      const p=(t,x,y)=>at(t,base(t)+s*x,y);
      const section=[[0,-.72],[0,.12],[.33,.12],[.33,-.72]];
      const beam=[[.18,.35],[.12,.42],[.17,.49],[.12,.56],[.18,.63],[.23,.63]];
      for(const profile of [section,beam]){
        for(let i=1;i<profile.length;i++){
          const v=profile[i-1],w=profile[i];
          hard.face(p(d,...v),p(d,...w),p(d+2,...w),p(d+2,...v),
            profile===beam?steel:concrete,profile===beam?.84:.15);
        }
      }
      if(d%4===0){
        hard.box(p(d,.24,.42),.11,.8,.12,heading(d),steel,.66);
        if(d%12===0)hard.box(p(d,.15,.76),.14,.1,.08,heading(d),[.92,.41,.064],.78);
      }
    }
    let previous;
    // The tunnel has a floor of its own.
    const last=cut.portal;
    for(let d=a;d<=last;d+=2){
      const row=road.pos.length/3;
      const w=width(d),k0=half*broad(d),inner=Math.max(half,w-k0),outer=w+k0;
      for(let j=0;j<=6;j++){
        const l=side*(inner+(outer-inner)*j/6);
        const apron=(!sep(d)&&j<3)?Math.min(1,w*.55):0;
        const k=road.vertex(at(d,l),(l-side*w)*edge/k0,d,[0,-apron,-40-side*w]);
        if(j&&d>a)road.quad(previous+j-1,previous+j,k,k-1,side<0);
      }
      previous=row;
      if(d===last)break;
      rail(d,t=>side*(width(t)+railX*broad(t)),side);
      if(sep(d)&&sep(d+2)){
        rail(d,()=>side*railX,side);
        rail(d,t=>side*(width(t)-railX*broad(t)),-side);
      }
      if(!sep(d)||!sep(d+2)){
        // Span the gap between the road decks at junctions. Subdivide
        // across the camber as well as along the original centreline.
        const gap=t=>Math.max(0,width(t)-half*(1+broad(t)));
        if(gap(d)>0||gap(d+2)>0){
          const start=road.pos.length/3;
          for(const t of [d,d+2])for(let j=0;j<=10;j++){
            const l=side*(half+gap(t)*j/10);
            road.vertex(at(t,l),l,t,[0,-1,-40]);
          }
          for(let k=start;k<start+10;k++)road.quad(k,k+1,k+12,k+11,side<0);
        }
      }
      if(sep(d)!==sep(d+2)){
        const t=sep(d)?d:d+2,span=width(t)-railX*(1+broad(t));
        const count=Math.max(1,Math.ceil(span/1.4));
        for(let j=0;j<count;j++){
          const l=side*(railX+span*(j+.5)/count);
          hard.box(at(t,l,.34),span/count+.025,.72,.28,heading(t),concrete,.15);
          hard.box(at(t,l,.64),span/count+.035,.12,.32,heading(t),steel,.84);
          if(j%2===0)hard.box(at(t,l,.53),.23,.16,.34,heading(t),[.96,.56,.075],.78);
        }
      }
      const under=(t,s)=>at(t,side*(width(t)+s*railX*broad(t)),-.75);
      if(w>5)hard.face(under(d,-1),under(d,1),under(d+2,1),under(d+2,-1),concrete,.12);
      if(d%24===0&&w>20&&d<cut.portal-6){
        const p=at(d,side*w),q=toriiYaw(T,d),h=Math.max(8,point(d).y+2);
        hard.box({x:p.x,y:p.y-h/2-1.6,z:p.z},2.2,h,3,q,concrete,.12);
        hard.box({x:p.x,y:p.y-1.7,z:p.z},2*railX,1.3,2.8,q,concrete,.12);
      }
    }
    const works=hard.packet();
    works.far=works.index.length;
    const group=chunk(a,game.materials,[{name:"road",packet:road.packet()},{name:"hard",packet:works}]);
    const metal=group.getObjectByName("hard");
    metal.geometry.setAttribute("gate",new T.Attribute(new Uint8Array(metal.geometry.attributes.position.count),1));
    group.name=cut.name+" road / "+a;group.visible=false;
    game.scene.add(group);group.updateMatrixWorld(true);
    return {cut,a,b,group};
  });
  return car=>{
    const open=+nearestOpen(car);
    if(game.u.openCuts.value!==open)game.nature.last=-999;
    game.u.openCuts.value=open;
    for(const {cut,a,b,group} of spans)group.visible=isOpen(car.run,cut)&&car.d>a-900&&car.d<b+540;
  };
}
