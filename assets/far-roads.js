// Roads that lie in a space of their own, reached through a tunnel. `far()` is the
// one being driven; ask only while `valley.city` is set.
import * as highway from "./expressway.js?v=22";
import * as aurora from "./aurora.js?v=1";
import * as furka from "./furka.js?v=1";
import {valley} from "./valley.js";
const bay={...highway,kind:"bay",title:"Bay Expressway",
  time:highway.expresswayTime,map:highway.cityMap,verge:d=>highway.width(d)-.68};
export const roads={bay,aurora,furka};
export const far=()=>roads[valley.city]||bay;
export const onAurora=()=>valley.city==="aurora";
// Roads that bend, climb and widen by a survey of their own. The highway is straight.
export const onPass=()=>valley.city==="aurora"||valley.city==="furka";
// What the driver reads on coming out of the tunnel.
export const welcome={bay:"Bay Expressway  /  52 mi",aurora:"Aurora Pass  /  Northern Lights",furka:"Furka Pass  /  2429 m"};
// Names used by private drives and their invitations.
export const roadKind=name=>name==="expressway"?"bay":name==="aurora"||name==="furka"?name:false;
export function buildFar(kind,T,game,shown=true){
  const road=kind==="aurora"?aurora.build(T,game,shown):kind==="furka"?furka.build(T,game,shown):highway.expressway(T,game,shown);
  road.kind=kind;
  return road;
}
