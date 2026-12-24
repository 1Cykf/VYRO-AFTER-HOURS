// Metres added on each side. Precompute the tapers once for both mesh builders.
// The existing asphalt mesh ends at ±4.585 m, including both shoulders.
export const EXTRA=12/2-4.585;
// Stretches that keep the original width, chosen to suit the ground beside them.
export const narrows=[
  [74,102],[718,930],[2902,3056],[5902,6074],[8942,9240],[11310,11504],[14110,14450],
  [17838,18072],[19718,19874],[20612,20970],[22526,22698],[23598,23762],
  [1956,2060],[8582,8908],[9958,10368],[11148,11278],[12006,12094],[12436,12550],
  [13162,13262],[13958,14078],[14484,14766],[15686,15896],[16756,16900],[17082,17450],
  [17516,17704],[18172,18314],[19176,19332],[19956,20572],[21004,21104],[22732,22928]
];
export function widthSurvey(length,fixed,bridges=[]){
  const widths=new Float32Array(length+1).fill(EXTRA);
  for(const [start,end] of fixed){
    for(let d=Math.max(0,Math.floor(start)-64);d<=Math.min(length,end+64);d++){
      const t=Math.min(1,Math.max(0,start-d,d-end)/64);
      widths[d]=Math.min(widths[d],EXTRA*t*t*(3-2*t));
    }
  }
  // Restore full carriageway width on the spans, easing into fixed approaches.
  for(const [a,b] of bridges){
    for(let d=Math.max(0,a-24);d<=Math.min(length,b+24);d++){
      const t=Math.max(a-d,d-b,0)/24;
      widths[d]=Math.max(widths[d],EXTRA*(1-t*t*(3-2*t)));
    }
  }
  return widths;
}

// Self-contained so the embedded scenery worker can use the identical mapping.
export function widen(widths,d,l){
  const x=Math.abs(l);
  if(!x||x>=32)return l;
  const station=Math.max(0,Math.min(widths.length-1,d));
  const i=Math.floor(station);
  // Short of the start, the road narrows again towards the tunnel at -80.
  const t=d<0?Math.max(0,Math.min(1,(d+76)/60)):1;
  const extra=(widths[i]+((widths[i+1]??widths[i])-widths[i])*(station-i))*t*t*(3-2*t);
  // Preserve shoulder width, blending back into the distant landscape.
  return l+Math.sign(l)*extra*Math.min(1,x/3.96,(32-x)/22);
}

export let extraWidth=()=>0;
let elsewhere=null;
// A road of its own, such as Aurora Pass, sets its widths itself.
export function setWidths(extra){elsewhere=extra}
const spread=(l,w)=>{const x=Math.abs(l);return !x||x>=32?l:l+Math.sign(l)*w*Math.min(1,x/3.96,(32-x)/22)};
export function roadProfile(widths){
  const lateral=(d,l)=>elsewhere?spread(l,elsewhere(d)):widen(widths,d,l);
  const extra=d=>lateral(d,4)-4;
  function original(d,l){
    const w=extra(d),x=Math.abs(l);
    if(x<3.96+w)return l*3.96/(3.96+w);
    return l-Math.sign(l)*w*Math.max(0,Math.min(1,(32-x)/(22-w)));
  }
  extraWidth=extra;
  return {lateral,extra,original};
}
