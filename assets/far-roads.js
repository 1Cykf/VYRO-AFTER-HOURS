// Roads that lie in a space of their own, reached through a tunnel. `far()` is the
// one being driven; ask only while `valley.city` is set.
import * as highway from "./expressway.js?v=22";
import * as aurora from "./aurora.js?v=1";
import {valley} from "./valley.js";
const bay={...highway,kind:"bay",title:"Bay Expressway",
  time:highway.expresswayTime,map:highway.cityMap,verge:d=>highway.width(d)-.68};
export const roads={bay,aurora};
export const far=()=>roads[valley.city]||bay;
export const onAurora=()=>valley.city==="aurora";
// Names used by private drives and their invitations.
export const roadKind=name=>name==="expressway"?"bay":name==="aurora"?"aurora":false;
export function buildFar(kind,T,game,shown=true){
  const road=kind==="aurora"?aurora.build(T,game,shown):highway.expressway(T,game,shown);
  road.kind=kind;
  return road;
}
