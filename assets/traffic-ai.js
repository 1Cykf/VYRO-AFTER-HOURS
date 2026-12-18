// Decision making for AI traffic on the alpine road.
//
// Each traffic car has a direction `sign` (+1 travels with the player's start
// direction, -1 is oncoming), a station `d` along the road and a lateral
// offset `l` (positive is the right-hand side when looking along +d).
// Here lanes are worked out in each car's own frame: `own = l * sign`, so a
// positive value is always that car's right-hand side and its normal lane is
// about +2.03 on a narrow section, +3.49 on the open road.
//
// The planner sets targetSpeed and targetLane, which the existing motion code
// follows, plus driver signals for the renderer and audio:
//   signal  -1 left indicator, +1 right indicator, 0 off
//   hazard  hazard lights
//   flashT  seconds of headlight flashing left
//   honk    set when the driver sounds the horn (audio clears it)

const {abs,min,max,sqrt,sign,sin}=Math;
const HOME=2.033,SHOULDER=2.95,PASS_LANE=-1.95;
const SIGNAL_LEAD=1.1;      // seconds of indicator before a planned lane change
const LOOK=90;              // normal look-ahead in metres

export function planTraffic(state,h){
  const now=state.time,dt=min(.25,max(0,now-(state.aiTime??now)));
  state.aiTime=now;
  const list=state.traffic;
  for(const e of list){
    if(!e.active)continue;
    init(e,h);
    if(e.wrecked){e.signal=0;e.hazard=true;e.pass=null;continue}
    if(e.delay>0){e.hazard=true;continue}
    drive(e,state,list,h,dt);
  }
}

function init(e,h){
  if(e.react!=null)return;
  const r=((e.phase*9301+49297)%233280)/233280;
  e.react=.45+.6*r;                 // reaction delay, seconds
  e.patience=1.2+2.2*((r*7.13)%1);  // how long they wait before going round
  e.laneGoal=HOME+laneShift(e,h);e.signal=0;e.sigDir=0;e.sigT=0;e.hazard=false;
  e.flashT=0;e.flashCool=0;e.honkCool=0;e.blockT=0;e.pass=null;e.stopT=0;
}

// Fastest speed now that still lets the car slow for every bend in view.
function bendSpeed(e,h){
  let v=40;
  for(let k=8;k<=110;k+=9){
    const c=abs(h.curve(e.d+e.sign*k));
    if(c<.0008)continue;
    const corner=sqrt(6.78/c);
    v=min(v,sqrt(corner*corner+2*2.6*max(0,k-14)));
  }
  return v;
}

// Everything another road user needs to know about `o`, seen from car `e`.
function view(e,o,player){
  const n=e.sign;
  const ahead=(o.d-e.d)*n;
  const own=o.l*n;
  const along=player?o.vel*n:(o.sign===n?o.speed:-o.speed);
  const width=abs(sin(o.yaw))*2.7;
  return {o,player,ahead,own,along,width,
    stopped:player?(abs(o.vel)<2.2||o.wrecked||o.parked):(o.wrecked||o.speed<2.2)};
}

// Start following a taper before reaching it. Limit anticipation at low speed.
function laneShift(e,h){
  const ahead=e.d+e.sign*min(32,max(0,e.speed)*1.4);
  return (h.extra?.(ahead)??0)*.5;
}

function drive(e,state,list,h,dt){
  const shift=laneShift(e,h),passLane=PASS_LANE-shift;
  // Changes in road width are not lane changes and need no indicator.
  if(e.lastShift!=null)e.laneGoal+=(shift-e.lastShift)*sign(e.laneGoal);
  e.lastShift=shift;
  const n=e.sign;
  const zone=h.slowZone(e.d)?16.9:26.7;
  let speed=min(e.desired+2.12*sin(e.phase+e.d*.00631),bendSpeed(e,h),zone);
  let want=HOME+shift+.103*sin(e.phase+e.d*.0231);
  let urgent=false,blocker=null,headOn=null;
  const others=[];
  for(const f of list)if(f!==e&&f.active)others.push(view(e,f,false));
  others.push(view(e,state,true));

  const myLane=e.l*n;
  const look=max(LOOK,(e.speed+30)*5);
  for(const v of others){
    if(v.ahead<=0||v.ahead>look)continue;
    const inPath=abs(v.own-myLane)-v.width<2.55||abs(v.own-e.laneGoal)-v.width<2.55;
    if(!inPath)continue;
    if(v.along>-1){
      // Same direction or standing still: keep a safe gap.
      // Leave extra room behind a stopped car so there is space to pull out.
      if(v.ahead<=84)speed=min(speed,h.follow(v.stopped?v.ahead-4:v.ahead,e.speed,max(0,v.along)));
      if(v.stopped&&v.ahead<60&&(!blocker||v.ahead<blocker.ahead))blocker=v;
    }else{
      // Coming straight at us in our lane.
      const closing=e.speed-v.along;
      const ttc=v.ahead/max(1,closing);
      if(ttc<7&&(!headOn||ttc<headOn.ttc))headOn={...v,ttc};
    }
  }

  // Oncoming car in our lane: flash, honk, pull right and brake.
  if(headOn){
    e.pass=null;
    want=SHOULDER+min(shift*2,h.extra?.(e.d)??0);urgent=true;
    if(headOn.player||headOn.ttc<5){
      if(e.flashCool<=0){e.flashT=1.3;e.flashCool=4}
      if(headOn.ttc<3.6&&e.honkCool<=0){e.honk=true;e.honkCool=3.5}
    }
    speed=min(speed,h.follow(headOn.ahead,e.speed,0));
    if(headOn.ttc<2.4)speed=0;
  }

  // Stopped car or crash ahead: wait, then go round when it is safe.
  if(!headOn){
    if(e.pass){
      const t=e.pass.target;
      const beyond=(e.d-t.d)*n;
      const gone=t===state?abs(t.vel)>6&&!t.wrecked&&!t.parked:!t.active||(!t.wrecked&&t.speed>6);
      if(beyond>10||gone){
        e.pass=null;                       // passed: indicate back in
      }else if(!clearToPass(e,state,others,h,beyond<-3)){
        e.pass=null;e.blockT=0;            // something coming: abort
      }else{
        want=passLane;
        // Creep out while still behind it, then drive past at a calm pace.
        const gap=-beyond-5.95;
        const toClear=max(0,myLane-(t.l*n-2.65));
        if(abs(e.laneGoal-passLane)>.35&&gap<16)speed=0;          // indicate before moving off
        else if(toClear>0&&gap<14)speed=gap>toClear*1.7?2.6:1.1;     // steer out round it
        else speed=min(max(bendSpeed(e,h)*.8,6),11.5);
      }
    }else if(blocker){
      e.blockT+=dt*(e.speed<3||blocker.ahead<26?1:0);
      if(blocker.player&&e.blockT>e.react+1.4&&e.honkCool<=0){e.honk=true;e.honkCool=6;e.flashT=Math.max(e.flashT,.8)}
      if(e.blockT>e.react+e.patience&&clearToPass(e,state,others,h,true))
        e.pass={target:blocker.o};
    }else e.blockT=0;
  }

  // Courtesy: let a faster car behind get by, and never race someone overtaking.
  for(const v of others){
    if(!v.player)continue;
    const behind=-v.ahead;
    if(behind>0&&behind<42&&v.along>e.speed+1.6&&abs(v.own-myLane)<3.1&&!e.pass&&!urgent)
      want=max(want,shift+2.39);
    if(abs(v.ahead)<9&&v.own<.4&&v.along>e.speed)speed=min(speed,e.speed);
  }
  if(state.passing&&state.autopilot&&n===1&&e.d<=state.passing.d&&e.d>state.d-12){
    speed=min(speed,max(15.42,e.speed-1.11));want=max(want,shift+2.426);
  }

  steer(e,want,urgent,dt,shift-(h.extra?.(e.d)??0)*.5);
  e.targetSpeed=max(0,speed);
  e.targetLane=e.laneGoal*n;

  // Hazard lights for a sudden stop on the open road.
  e.stopT=e.speed<.6&&headOn?e.stopT+dt:0;
  e.hazard=e.stopT>.8||!!(headOn&&headOn.ttc<2.4&&e.speed>4);
  if(e.hazard)e.signal=0;
  e.flashT=max(0,e.flashT-dt);e.flashCool-=dt;e.honkCool-=dt;
}

// Lane changes: indicate first, then move (no waiting in an emergency).
function steer(e,want,urgent,dt,lead){
  const diff=want-e.laneGoal,dir=sign(diff);
  if(urgent){e.laneGoal=want;e.sigDir=dir;e.sigT=0}
  else if(abs(diff)>.35){
    if(e.sigDir!==dir){e.sigDir=dir;e.sigT=0}
    e.sigT+=dt;
    if(e.sigT>=SIGNAL_LEAD)e.laneGoal=want;
  }else{e.laneGoal+=diff*min(1,dt*2);e.sigT=0}
  // Compare to the lane at the axles, allowing for the steering look-ahead.
  const localGoal=e.laneGoal-lead*sign(e.laneGoal);
  const moving=abs(e.l*e.sign-localGoal)>.3;
  const pending=abs(want-e.laneGoal)>.35;
  e.signal=(pending||moving)&&!urgent?(pending?e.sigDir:sign(localGoal-e.l*e.sign)):0;
  if(!pending&&!moving)e.sigDir=0;
}

// Is the oncoming lane free for long enough to get round?
function clearToPass(e,state,others,h,starting){
  const n=e.sign;
  if(starting){
    for(let k=0;k<=80;k+=10)if(abs(h.curve(e.d+n*k))>.022)return false;   // blind bend
    if(h.slowZone(e.d+n*40)&&!h.slowZone(e.d))return false;
  }
  const passTime=starting?8.5:5.5;     // be choosier before committing
  for(const v of others){
    if(v.own>.9)continue;                       // stays in our normal lane
    if(v.ahead>-10&&v.ahead<14&&!v.stopped&&v.along>-1)return false; // someone beside us
    if(v.along< -1){
      const reach=v.ahead+v.along*passTime;     // where it will be after the pass
      if(v.ahead>-6&&reach<(starting?60:30))return false;
    }
    if(v.stopped&&v.ahead>0&&v.ahead<55&&v.own<.5&&starting)return false;  // blocked on that side too
  }
  return true;
}
