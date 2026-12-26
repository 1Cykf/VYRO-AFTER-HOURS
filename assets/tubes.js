// Where the road tunnels that join two places are, for physics, scenery and light.
// `joints` are the points inside them, in road stations, where the car changes road.
import {valley} from "./valley.js";

// The lighthouse tunnel starts at the end of the road and comes out short of the start.
export const lapEnd=80,lapStart=-224,lapMouth=-80;
// Tunnels at either end of the Bay Expressway, in its own stations. The first comes
// from the exit off the valley road, the second leads to the start of that road.
const cityEnd=52*1609.344;
export const cityTube={arrive:-320,mouth:-200,exit:84000,leave:84120,end:cityEnd};
// The same for Aurora Pass.
export const auroraTube={arrive:-320,mouth:-200,exit:18320,leave:18440,end:18000};
// And for the Furka Pass.
export const furkaTube={arrive:-320,mouth:-200,exit:15320,leave:15440,end:15000};
export const farTube=(city=valley.city)=>city==="aurora"?auroraTube:city==="furka"?furkaTube:cityTube;

// One entry per tunnel structure: {sakura, boxes:[{x,y,z,u,v,half,rise}], x,z,r}.
// A box runs along (u,v); `half` is half its length and `rise` its gradient.
export const structures=[];
export const live={open:false,free:false,l:0,length:24000,mouth:0,inside:()=>-1/0};

const ramp=x=>{x=Math.max(0,Math.min(1,(x+7)/16));return x*x*(3-2*x)};
// How far into the tunnel's own light a station is, from 0 to 1.
export function tubeShade(d,l=live.l){
  if(valley.city)return Math.max(ramp(farTube().mouth-d),ramp(d-farTube().exit));
  if(live.open&&d>live.length-9)return ramp(d-live.length);
  if(live.open&&d<lapMouth+9)return ramp(lapMouth-d);
  if(!live.free)return 0;
  if(valley.road)return d<live.mouth+9?ramp(live.mouth-d):0;
  return ramp(live.inside(d,l)*1.118);
}

// True for scenery that would stand in a tunnel or hang across its mouth.
export function inTube(x,z,pad){
  for(const s of structures){
    if(s.sakura!=null&&s.sakura!==valley.road||Math.abs(x-s.x)>s.r||Math.abs(z-s.z)>s.r)continue;
    for(const b of s.boxes){
      const dx=x-b.x,dz=z-b.z;
      // Trees near a mouth stand further back, so no branch reaches across it.
      const tree=pad>2&&b.end;
      if(Math.abs(dx*b.u+dz*b.v)<b.half+(tree?14:b.end?5:1)&&Math.abs(dz*b.u-dx*b.v)<7.4+pad+(tree?3:0))return true;
    }
  }
  return false;
}

// Shader test for the same boxes. World metres.
export const boreSize=12;
export const boreCode=`
uniform vec4 boreAt[${boreSize}],boreAlong[${boreSize}];
uniform int boreCount;
bool bored(vec3 p,float side){
  for(int i=0;i<${boreSize};i++){
    if(i>=boreCount)break;
    vec3 q=p-boreAt[i].xyz;
    float a=dot(q.xz,boreAlong[i].xy),x=q.z*boreAlong[i].x-q.x*boreAlong[i].y,y=q.y-a*boreAlong[i].w;
    if(abs(a)<boreAlong[i].z&&abs(x)<side&&y<side&&y>-1.2)return true;
  }
  return false;
}
`;
