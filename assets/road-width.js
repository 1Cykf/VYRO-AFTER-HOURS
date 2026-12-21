// Metres added on each side. Precompute the tapers once for both mesh builders.
// The existing asphalt mesh ends at ±4.585 m, including both shoulders.
export const EXTRA=12/2-4.585;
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
export function roadProfile(widths){
  const lateral=(d,l)=>widen(widths,d,l);
  const extra=d=>lateral(d,4)-4;
  function original(d,l){
    const w=extra(d),x=Math.abs(l);
    if(x<3.96+w)return l*3.96/(3.96+w);
    return l-Math.sign(l)*w*Math.max(0,Math.min(1,(32-x)/(22-w)));
  }
  extraWidth=extra;
  return {lateral,extra,original};
}
