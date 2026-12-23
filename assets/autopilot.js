// The autopilot drives like it is late: flat out between bends, hard and late
// on the brakes, across its lane for a straighter line, and past slower cars
// as soon as the oncoming lane has room.
const {abs,min,max,sqrt,sign}=Math;
const clamp=(x,a,b)=>min(b,max(a,x));
const LANE=1.886,HALF=2.36;

export function lateral(car,h){
  // Hold back some grip for bumps, kerbs and a wet line; heavy
  // cars and soft tyres run wide.
  const heavy=clamp((car.car.weight-1650)/900,0,1);
  return (9.6-1.5*car.wetness-2.2*heavy)*clamp(.8+.05*(h.corner(car)-9.5),.8,1)*car.car.grip*(car.tuneGrip||1);
}

// Speed that still makes every bend within reach, braking hard for each one.
function cornerSpeed(car,h,top){
  const grip=lateral(car,h),brake=(8.2-1.9*car.wetness)*min(car.car.attackCruise?1.35:1.1,car.car.grip);
  const reach=min(car.car.attackCruise?1500:430,40+car.vel*car.vel/(2*brake)*1.25);
  const side=h.turnoff?.(car);
  let speed=top;
  for(let x=0;x<reach;x+=x<90?5:9){
    const c=abs(h.curve(car.d+x)+(side?side.bend(car.d+x):0));
    if(c>.0007)speed=min(speed,sqrt(grip/c+2*brake*max(0,x-6-car.vel*.12)));
    if(x>12&&h.village(car.d+x,10))speed=min(speed,sqrt(27*27+2*brake*(x-12)));
  }
  return speed;
}

// Nearest car that comes towards us in the lane we would use, or null.
function oncoming(car,past,reach){
  let found=null;
  for(const t of car.traffic){
    if(!t.active||t.sign>0||t.wrecked)continue;
    const gap=t.d-car.d;
    if(gap>-9&&gap<reach&&(past||t.l>-.2)&&(!found||gap<found.d-car.d))found=t;
  }
  return found;
}

function canPass(car,lead,h){
  let last=lead,count=1;
  // Take a whole queue in one go when it leaves nowhere to pull in.
  for(;;){
    let next=null;
    for(const t of car.traffic)if(t.active&&t.sign>0&&t.d>last.d&&t!==last&&(!next||t.d<next.d))next=t;
    if(!next||next.d-last.d>46)break;
    if(++count>4)return null;
    last=next;
  }
  const speed=min(car.vel+9,cornerSpeed(car,h,car.car.speed/3.6)),gain=speed-last.speed;
  if(!last.wrecked&&gain<4.2||car.l<1)return null;
  const time=(last.d-car.d+15)/max(2,gain)+1.5;
  if(car.d+time*speed>h.end-160||h.village(car.d,60))return null;
  const need=time*(speed+24)+34;
  // Never pull out of a bend that hides what is coming.
  let turn=0;
  for(let x=0;x<min(need,260);x+=12)turn=max(turn,abs(h.curve(car.d+x)));
  if(turn>.0125)return null;
  return oncoming(car,true,need)?null:last;
}

export function plan(car,h){
  const top=min(car.car.speed*(car.tuneSpeed||1)/3.6*.98,car.car.attackCruise?145:86);
  let speed=cornerSpeed(car,h,top);
  if(h.village(car.d,10))speed=min(speed,27);
  // On the way off to a side road the traffic stays behind on the main one.
  const side=h.turnoff?.(car),away=side&&car.d>side.start+36;
  let lead=null;
  if(away)car.passing=null;
  else for(const t of car.nearby){
    const gap=t.d-car.d;
    if(gap>0&&(t.sign>0||t.wrecked)&&abs(t.l-LANE)<HALF&&(!lead||gap<lead.d-car.d))lead=t;
  }
  if(car.passing&&(!car.passing.active||car.d>car.passing.d+9))car.passing=null;
  if(!car.passing&&lead&&!(side&&car.d>side.start-420)){
    const gap=lead.d-car.d,closing=car.vel-lead.speed;
    if(gap<(car.car.attackCruise?34:24)+max(0,closing)*(car.car.attackCruise?3.2:2.6)&&(lead.wrecked||car.vel>9))car.passing=canPass(car,lead,h);
  }
  const clear=car.passing&&car.l<-.35;
  if(car.passing){
    // Give up while there is still somewhere to go back to.
    const threat=oncoming(car,true,(car.vel+26)*2.3+20);
    const beside=car.traffic.some(t=>t.active&&t.sign>0&&abs(t.d-car.d)<7);
    if(threat&&!beside&&(threat.d-car.d)/(car.vel+threat.speed)<(car.passing.d-car.d+12)/max(2,car.vel-car.passing.speed)+.7)car.passing=null;
  }
  if(lead&&!clear){
    const gap=lead.d-car.d-(car.passing?6.2:7.4),pace=lead.wrecked?0:lead.speed;
    speed=min(speed,gap<0?max(0,pace-3):sqrt(pace*pace+2*6.4*gap),pace+max(0,gap)*1.15);
  }
  // Someone overtaking towards us: brake and give them the road.
  const head=car.passing||away?null:oncoming(car,false,(car.vel+26)*2.4);
  if(head)speed=min(speed,max(7,car.vel-9));
  car.pilotDodge=!!head;
  car.cruiseTarget=speed;
}

export function drive(car,dt,h){
  if(car.time>=car.nextPlan){plan(car,h);car.nextPlan=car.time+.05}
  const wide=.5*h.extra(car.d+min(32,car.vel));
  // Everything below is measured from the centre of the road being followed.
  const side=h.turnoff?.(car),off=side?side.offset(car.d):0;
  if(side)car.cruiseLane+=off-(car.sideOffset||0);
  car.sideOffset=off;
  const l=car.l-off,lat=side?car.lat-car.vel*side.slip(car.d):car.lat;
  let lane=(car.passing?-1:1)*(LANE+wide);
  if(!car.passing){
    // Run wide before a bend and clip its inside, without leaving the lane.
    const here=side?0:h.curve(car.d+car.vel*.35),next=side?0:h.curve(car.d+car.vel*1.7+18);
    const room=car.traffic.some(t=>t.active&&t.sign<0&&t.d>car.d-8&&t.d-car.d<(car.vel+25)*1.6)?.12:.62;
    const line=clamp(here*62,-1,1)-.6*clamp(next*62,-1,1)*(1-min(1,abs(here)*62));
    lane+=line>0?line*.5:line*room;
    if(car.pilotDodge)lane=2.55+wide;
    lane=min(lane,3.42+wide-car.car.edge);
  }
  const pull=car.passing||l<0?3.6:2.6;
  car.cruiseLane+=(lane+off-car.cruiseLane)*(1-Math.exp(-pull*dt));
  const gain=car.cruiseTarget-car.vel;
  // The One:1 needs less steering gain as downforce builds at speed.
  const fast=car.car.attackCruise?clamp((car.vel-14)/50,0,1):0;
  const turn=clamp((car.cruiseLane-car.l)*(.5-.12*fast)-lat*(.118+.0006*car.vel+.022*fast),-.963,.963);
  // Pushed wide towards the wall: lift, then brake, until the car tucks back in.
  const wideBy=l+clamp(lat,-2,3)*.3-(4.02+wide-car.car.edge);
  if(wideBy>0&&car.vel>14)return {turn,throttle:clamp(.3-wideBy,0,.3),brake:clamp(wideBy*.9,0,.5),hand:0};
  if(car.cruiseTarget<.38&&car.vel<.85)return {turn,throttle:0,brake:.32,hand:0};
  return {turn,throttle:clamp((car.car.attackCruise?.48:.34)+gain*.62,0,1),brake:gain<-.35?clamp(-gain*.34,0,.96):0,hand:0};
}
