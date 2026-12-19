import {extraWidth,EXTRA} from "./road-width.js";
import {junction,mouths,across,crossHit,surfaceDistance,crossingContact,crossHint,drawNetwork} from "./crossroads.js";
import {buildWorld} from "./long-roads.js";
import {valley,valleyNames} from "./valley.js";
// The existing route uses survey distance d and signed lateral offset l in
// metres. Keep that same frame for physics, tyres, scenery, map and both peers.
const viaducts=[
  [718,1022,22],[2902,3056,-12],[5902,6074,13],
  [8942,9240,-22],[11310,11504,-15],[14110,14450,-25],
  [17838,18072,18],[19718,19874,12],[20612,20970,-26],
  [22526,22698,13],[23598,23762,-12]
];
// Surveyed open slopes between the forest, settlements and tunnel portals.
const ledges=[
  [1956,2060,-13],[8582,8908,-28],[9958,10368,-28],
  [11148,11278,-16],[12006,12094,-12],[12436,12550,-15],
  [13162,13262,-13],[13958,14078,-16],[14484,14766,-25],
  [15686,15896,-21],[16756,16900,-17],[17082,17450,-26],
  [17516,17704,-19],[18172,18314,-16],[19176,19332,-17],
  [19956,20572,-28],[21004,21104,-12],[22732,22928,-21]
];
export const cuts=[...viaducts,...ledges].sort((a,b)=>a[0]-b[0]);
const edge=4.585,divider=10;
// The torii road: right for Sakura Pass, straight on for Autumn Valley.
export const gates=[viaducts[0]];
const routes=[];
// Every bypass is a single side road: one fork, one merge and nothing in
// between, so the driver only ever chooses between two ways. The main road
// keeps going straight through each fork.
for(const cut of cuts){
  const [a,b]=cut,len=b-a;
  cut.pad=viaducts.includes(cut)?EXTRA:0;
  cut.other=null;
  cut.ramp=len/2;
  routes.push(cut);
}
export function branchAt(d,l=0){
  return cuts.find(([a,b])=>d>=a&&d<=b);
}
export function offset(d,cut=branchAt(d)){
  if(!cut||d<=cut[0]||d>=cut[1])return 0;
  const t=Math.min(1,(d-cut[0])/cut.ramp,(cut[1]-d)/cut.ramp);
  return cut[2]*Math.sin(Math.PI*.5*t)**2;
}
export function laneCenter(d,l){
  const x=offset(d,branchAt(d,l));
  return Math.abs(l-x)<Math.abs(l)?x:0;
}
export function localLane(d,l){
  if(across(d,l))return surfaceDistance(d,l);
  const cut=branchAt(d,l);
  if(!cut||cut[2]*l<=0)return l;
  const shift=offset(d,cut);
  return Math.abs(l-shift)<Math.abs(l)?l-shift:l;
}

// Rendered median ends and collision faces use the same two-metre stations.
for(const cut of routes){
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
    if(q<w)return {sign:-sign,limit:x=>4.31+cut.pad-Math.abs(offset(x,cut))};
  }
  return {sign,limit:x=>4.31+cut.pad+Math.abs(offset(x,cut))};
}
// Distance inside a parapet. At a crossover the end face can stop the
// car longitudinally, so resolving only its side would snap it to a lane.
function penetration(d,l,r=0){
  const cut=branchAt(d,l);
  const side=l<0?-1:1,q=Math.abs(l);
  if(!cut)return q+r>4.31+extraWidth(d)?[q+r-4.31-extraWidth(d),0,side]:undefined;
  const w=cut[2]*l>0?Math.abs(offset(d,cut)):0;
  const slope=()=>Math.abs(offset(d+.5,cut))-Math.abs(offset(d-.5,cut));
  const limit=4.31+cut.pad;
  if(q+r>w+limit)return [q+r-w-limit,w?-slope():0,side];
  if(!w||q+r<limit||q-r>w-limit)return;
  for(const [a,b] of cut.islands){
    const start=d-a+r,end=b-d+r;
    if(start<0||end<0)continue;
    const inner=q+r-limit,outer=w-limit-q+r;
    const depth=Math.min(inner,outer,start,end);
    if(depth===start)return [depth,1,0];
    if(depth===end)return [depth,-1,0];
    return depth===inner?[depth,0,side]:[depth,slope(),-side];
  }
}
export function offRoad(d,l,r=0){return (across(d,l)||mouths(d))?!!crossHit(d,l,r):!!penetration(d,l,r)}
export function roadContact(car,hull,heading,curve){
  const {d,l,yaw}=car;
  if(across(d,l)||mouths(d))return crossingContact(car,hull);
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
  const cut=gates.find(([a,b])=>d>=a&&d<=b);
  const span=cut&&islandAt(cut,d);
  return span&&laneCenter(d,l)?span:null;
}
// Free Roam opens every fork, but they were surveyed along the autumn road. The
// everyday road and Sakura Pass open only the torii road.
const allOpen=car=>car.run?.mode===1&&!valley.road;
const gatesOpen=car=>!!car.run?.gates||car.run?.mode===1;
export const forksOpen=car=>allOpen(car)||gatesOpen(car)&&gates.some(([a,b])=>car.d>=a&&car.d<=b);
// Centre of the side road under the car, or 0 on the main carriageway.
export const forkLane=car=>forksOpen(car)?laneCenter(car.d,car.l):0;
// How far a gate road veers from the main one here, so that the steering aid
// and camera of the everyday road follow the way the driver has taken.
export function gateYaw(car){
  if(!car.run?.gates||car.l<=0||!forksOpen(car))return 0;
  const x=offset(car.d);
  return x>0?Math.atan(offset(car.d+.5)-offset(car.d-.5))*Math.min(1,car.l/x):0;
}
export const gateStations=gates.map(([a,b])=>`(d>${a}.&&d<${b}.)`).join("||");
export const beyond=()=>valleyNames[1-valley.to];

export function drawCuts(ctx,d,project,run){
  const all=allOpen({run});
  if(all&&d<1040)drawNetwork(ctx,project);
  for(const cut of all?routes:gatesOpen({run})?gates:[]){
    if(cut[0]>d+540||cut[1]<d-220)continue;
    ctx.beginPath();
    for(let s=cut[0];s<=cut[1];s+=2)ctx.lineTo(...project(s,offset(s,cut)));
    ctx.lineWidth=4.2;ctx.strokeStyle="#15232b";ctx.stroke();
    ctx.lineWidth=2.45;ctx.strokeStyle=gates.includes(cut)?"#ff9dbb":"#79e2da";ctx.stroke();
  }
}
export function forkHint(car){
  const all=!car.run||allOpen(car);
  if(all&&(across(car.d,car.l)||car.d<=junction+8))return crossHint(car);
  const cut=(all?cuts:gatesOpen(car)?gates:[]).find(cut=>car.d>=cut[0]-(gates.includes(cut)?400:200)&&car.d<cut[1]);
  if(!cut)return null;
  const [a,b,side]=cut;
  if(gates.includes(cut)){
    if(gateAt(car.d,car.l))return {label:valleyNames[Math.round(valley.bloom)],distance:b-car.d};
    const ahead=cut.islands[0][0]-car.d;
    return ahead>0?{label:beyond()+" · keep right",distance:car.d<a?a-car.d:ahead}:{label:"Merge",distance:b-car.d};
  }
  const dir=side<0?"left":"right";
  if(car.d<a)return {label:"Bypass "+dir+" · main ahead",distance:a-car.d};
  const separated=Math.abs(offset(car.d,cut))>=divider;
  if(!separated&&car.d<(a+b)/2)return {label:"Bypass "+dir+" · main ahead",distance:Math.max(0,(cut.islands[0]?.[0]??(a+b)/2)-car.d)};
  return {label:laneCenter(car.d,car.l)?"Bypass rejoins":"Merge",distance:b-car.d};
}

// Cache by streamed vegetation batch. The original records stay untouched
// so all trees and roadside objects return outside Free Roam.
const masks=new WeakMap();
export function roadside(batch,index,station,T,open=1){
  let mask=masks.get(batch);
  if(!mask){mask=new Uint8Array(batch.length/20);masks.set(batch,mask)}
  const i=index/20;
  if(mask[i])return mask[i]>=(open===1?2:3);
  mask[i]=1;
  if(station>160&&!cuts.some(([a,b])=>station>=a-100&&station<=b+20))return false;
  const x=batch[index+12],z=batch[index+14];
  let d=station+40;
  for(let j=0;j<4;j++){
    const p=T.point(d),h=T.heading(d);
    d+=(x-p.x)*Math.sin(h)-(z-p.z)*Math.cos(h);
  }
  const p=T.point(d),h=T.heading(d),l=(x-p.x)*Math.cos(h)+(z-p.z)*Math.sin(h);
  if(Math.abs(d-junction)<11&&Math.abs(l)>3.65){mask[i]=2;return open===1}
  const cut=branchAt(d,l);
  if(!cut||cut[2]*l<0||Math.abs(l)<3.9)return false;
  const pad=batch[index+19]<9?3:1;
  if(Math.abs(l)>Math.abs(offset(d,cut))+edge+cut.pad+pad)return false;
  mask[i]=gates.includes(cut)?3:2;
  return mask[i]>=(open===1?2:3);
}

// Fade the shoulder and solid white line where the rail opens. Store
// only negative values in the unused daylight colour channel, so the
// main track and tunnel lights render exactly as before outside Free Roam.
export function markAsphalt(mesh){
  const {uv,tone}=mesh.geometry.attributes;
  for(let i=0;i<uv.count;i++){
    const l=uv.getX(i),d=uv.getY(i),cut=branchAt(d,l);
    if(mouths(d)&&Math.abs(l)>3.5){tone.setY(i,-1);continue}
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
  if((start>junction+10||end<junction-10)&&!cuts.some(([a,b])=>start<=b&&end>=a))return;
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
    if(!bridge&&mouths(d)&&Math.abs(l)>3.8){mask[i]=1;continue}
    const cut=branchAt(d,l);
    if(!cut)continue;
    const side=l*Math.sign(cut[2]),height=y-point(d,l).y;
    if(!bridge){
      if(side>3.95&&height>-.4)mask[i]=gates.includes(cut)?3:1;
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
    mask[4*i+3]=+gates.includes(cut);
  }
}

export function buildCuts(game,T){
  const {point,heading,Builder,chunk}=T;
  const world=T.Mesh?buildWorld(game,T):null;
  const spans=routes.map(cut=>{
    const [a,b,peak]=cut,side=Math.sign(peak);
    const road=new Builder(),hard=new Builder();
    const at=(d,l,y=0)=>point(d,l,y-.00117*l*l);
    const width=d=>Math.abs(offset(d,cut)),half=edge+cut.pad,railX=4.45+cut.pad;
    const sep=d=>!!islandAt(cut,d);
    const steel=gates.includes(cut)?[.62,.105,.05]:[.39,.405,.415],concrete=[.32,.315,.306];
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
    for(let d=a;d<=b;d+=2){
      const row=road.pos.length/3;
      const w=width(d),inner=Math.max(half,w-half),outer=w+half;
      for(let j=0;j<=6;j++){
        const l=side*(inner+(outer-inner)*j/6);
        const apron=(!sep(d)&&j<3)?Math.min(1,w*.55):0;
        const k=road.vertex(at(d,l),(l-side*w)*edge/half,d,[0,-apron,-40-side*w]);
        if(j&&d>a)road.quad(previous+j-1,previous+j,k,k-1,side<0);
      }
      previous=row;
      if(d===b)break;
      rail(d,t=>side*(width(t)+railX),side);
      if(sep(d)&&sep(d+2)){
        rail(d,()=>side*railX,side);
        rail(d,t=>side*(width(t)-railX),-side);
      }
      if(!sep(d)||!sep(d+2)){
        // Span the gap between the road decks at junctions. Subdivide
        // across the camber as well as along the original centreline.
        const gap=t=>Math.max(0,width(t)-half*2);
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
        const t=sep(d)?d:d+2,span=width(t)-2*railX;
        const count=Math.max(1,Math.ceil(span/1.4));
        for(let j=0;j<count;j++){
          const l=side*(railX+span*(j+.5)/count);
          hard.box(at(t,l,.34),span/count+.025,.72,.28,heading(t),concrete,.15);
          hard.box(at(t,l,.64),span/count+.035,.12,.32,heading(t),steel,.84);
          if(j%2===0)hard.box(at(t,l,.53),.23,.16,.34,heading(t),[.96,.56,.075],.78);
        }
      }
      if(d%24===0&&w>9){
        const h=Math.max(4,point(d).y+2);
        hard.box(at(d,side*w,-h/2-.2),2.2,h,3,heading(d),concrete,.12);
        hard.box(at(d,side*w,-.87),2*railX,1.34,2.8,heading(d),concrete,.12);
      }
    }
    const works=hard.packet();
    works.far=works.index.length;
    const group=chunk(a,game.materials,[{name:"road",packet:road.packet()},{name:"hard",packet:works}]);
    const metal=group.getObjectByName("hard");
    metal.geometry.setAttribute("gate",new T.Attribute(new Uint8Array(metal.geometry.attributes.position.count),1));
    group.name="Free Roam / "+a;group.visible=false;
    game.scene.add(group);group.updateMatrixWorld(true);
    return {a,b,gate:gates.includes(cut),group};
  });
  return car=>{
    world?.(car);
    // 1 opens every fork. At .3 the shaders open only what markGate() tags
    // as belonging to a gate road.
    const open=allOpen(car)?1:gatesOpen(car)?.3:0;
    if(game.u.openCuts.value!==open)game.nature.last=-999;
    game.u.openCuts.value=open;
    for(const {a,b,gate,group} of spans)group.visible=(open===1||open>0&&gate)&&car.d>a-900&&car.d<b+540;
  };
}
