// The route has two faces: Autumn Valley (0) and Sakura Pass (1). A torii gate
// road turns one into the other, in step with the car's progress along it.
// `road` is set while the Sakura centreline, with its own bends, is laid out.
export const valley={to:0,bloom:0,road:false};
export const valleyNames=["Autumn Valley","Sakura Pass"];
let crossing=null;

export function setValley(to){
  valley.to=valley.bloom=to?1:0;
  crossing=null;
}

// `span` is the walled stretch [start,end] of the gate road the car is on, or
// null anywhere else. Turning back on it undoes the change.
export function followGate(span,d){
  if(!span){
    if(crossing){valley.to=valley.bloom>.5?1:0;crossing=null}
    valley.bloom=valley.to;
    return;
  }
  const [a,b]=span;
  if(crossing?.start!==a)crossing={start:a,from:valley.to,ahead:d<(a+b)/2};
  let t=(d-a)/(b-a);
  if(!crossing.ahead)t=1-t;
  t=Math.max(0,Math.min(1,(t-.06)/.88));
  t*=t*(3-2*t);
  valley.bloom=crossing.from+(1-2*crossing.from)*t;
}
