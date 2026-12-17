export function newRun(mode=0){
  return {mode,points:0,chain:0,grace:0,sectionStart:0,best:0};
}

export function breakChain(run){
  run.chain=run.grace=0;
}

export function multiplier(run){
  return Math.min(5,1+Math.floor(run.chain/2));
}

// Physics runs at a fixed step. Use body-relative slip and rear tyre slip
// so normal steering, handbrake stops and wheelspin alone earn no points.
export function scoreSlide(car,dt){
  const run=car.run;
  if(run?.mode!==2)return;
  const speed=car.vel;
  const angle=Math.atan2(Math.abs(car.sideVel),Math.max(1,speed));
  if(car.wrecked||car.autopilot||car.hitTimer>0||car.scrape>.15||angle>1.1){
    breakChain(run);
    return;
  }
  if(speed>6&&angle>.085&&Math.abs(car.rearSlip)>.065){
    run.grace=1.1;
    run.chain+=dt;
    run.points+=dt*speed*angle*20*multiplier(run);
    run.best=Math.max(run.best,run.chain);
  }else if((run.grace-=dt)<=0)breakChain(run);
}

export function formatPoints(score){
  return Math.floor(score).toLocaleString("en-US")+" pts";
}

export function sectionScore(run){
  const points=run.points-run.sectionStart;
  run.sectionStart=run.points;
  return formatPoints(points)+"  /  "+formatPoints(run.points)+" total";
}
