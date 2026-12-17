import {offRoad} from "./branches.js";
const {abs,sin,cos,hypot,PI}=Math;
export function insideCar(x,z,car){
  const dx=x-car.x,dz=z-car.z;
  return abs(dx*cos(car.yaw)+dz*sin(car.yaw))<1.19&&abs(dx*sin(car.yaw)-dz*cos(car.yaw))<2.58;
}

// Try the driver's door, then the passenger door or either bumper near a wall.
export function stepOut(car,blocked){
  const c=cos(car.yaw),s=sin(car.yaw);
  for(const [side,back] of [[-1.9,.28],[1.9,.28],[0,3.6],[0,-3.6],[-1.35,0],[1.35,0]]){
    const x=car.x+side*c-back*s,z=car.z+side*s+back*c;
    if(!blocked(x,z))return {x,z,yaw:Math.atan2(car.x-x,z-car.z),pitch:-.26,stride:0,bob:0};
  }
}
export function walk(w,car,input,dt,blocked){
  w.yaw+=(input.turn+input.look)*dt*2.05;
  const dist=(input.throttle-input.brake)*dt*(input.hand?4.8:2.55);
  const x=w.x+dist*sin(w.yaw),z=w.z-dist*cos(w.yaw);
  const free=(a,b)=>!blocked(a,b)&&!insideCar(a,b,car);
  const oldX=w.x,oldZ=w.z;
  if(free(x,w.z))w.x=x;
  if(free(w.x,z))w.z=z;
  const step=hypot(w.x-oldX,w.z-oldZ);
  w.stride+=step*5.4;
  w.bob+=((step>.001?.035:0)-w.bob)*(1-Math.exp(-dt*10));
}

export function installWalking(app,point,heading,length){
  const car=app.state,game=app.game,root=app.hud.root;
  const control=document.createElement("button");
  control.className="walkControl";
  control.type="button";control.hidden=true;
  document.body.append(control);
  const pose=()=>({x:car.l,z:-car.d,yaw:car.yaw,v:car.vel,side:car.sideVel});
  const blocked=(x,z)=>{
    if(z>0||z< -length||abs(-z-car.d)>115)return true;
    if(car.run?.mode===1?offRoad(-z,x,.32):abs(x)>3.96)return true;
    return car.nearby.some(o=>o.active&&abs(o.d+z)<2.65&&abs(o.l-x)<1.15);
  };
  let walker,drag,notice=0;
  function clear(){
    walker=null;drag=null;game.pedestrian=null;car.parked=false;
    root.classList.remove("walking");control.hidden=true;
    app.clearInput();app.invalidate();game.force=true;
  }
  function toggle(){
    if(app.district||app.menu.page||app.duo.locked||car.racing||car.competing)return;
    const p=pose();
    if(walker){
      if(hypot(walker.x-p.x,walker.z-p.z)>3.85){notice=performance.now()+2000;return}
      clear();return;
    }
    if(car.wrecked||hypot(p.v,p.side)>.8){notice=performance.now()+1900;return}
    walker=stepOut(p,blocked);
    if(!walker){notice=performance.now()+1900;return}
    car.parked=true;car.autopilot=false;
    car.vel=car.sideVel=car.rot=car.throttle=car.lat=0;
    car.brakeLight=0;car.rpm=950;
    p.v=p.side=0;
    app.clearInput();root.classList.add("walking");game.force=true;
    notice=0;app.invalidate();
  }
  control.onclick=()=>{control.blur();toggle()};
  addEventListener("pointerdown",e=>{
    if(walker&&!app.menu.page&&!e.target.closest?.("button,[data-hold],#touch,input"))drag=[e.pointerId,e.clientX,e.clientY];
  });
  addEventListener("pointermove",e=>{
    if(!walker||!drag||e.pointerId!==drag[0]||app.menu.page)return;
    walker.yaw-=(e.clientX-drag[1])*.006;
    walker.pitch=Math.max(-1.2,Math.min(1.15,walker.pitch+(e.clientY-drag[2])*.005));
    drag=[e.pointerId,e.clientX,e.clientY];
  });
  for(const event of ["pointerup","pointercancel","blur"])addEventListener(event,()=>{drag=null});
  function update(input,elapsed){
    const p=pose(),slow=hypot(p.v,p.side)<=.8;
    const dt=Math.min(.08,Math.max(0,elapsed)),now=performance.now();
    const paused=app.district||app.menu.page||app.duo.locked;
    control.hidden=!!(paused||car.racing||car.competing||app.hideHud||(!walker&&now>notice));
    if(!walker){
      if(!control.hidden)control.textContent=car.wrecked?"Repair first":!slow?"Stop to exit":"Move clear of the wall";
      return;
    }
    if(!paused)walk(walker,p,input,dt,blocked);
    const range=hypot(p.x-walker.x,p.z-walker.z);
    const relative=Math.atan2(p.x-walker.x,walker.z-p.z)-walker.yaw;
    const arrow=["↑","↗","→","↘","↓","↙","←","↖"][(Math.round(relative*4/PI)%8+8)%8];
    control.textContent=range<=3.85?"G   Enter car":arrow+"   Car   "+Math.round(range)+" m";
    game.pedestrian=walker;
  }
  function camera(cam){
    const w=walker;
    if(!w)return;
    const eye=1.66+w.bob*sin(w.stride);
    cam.position.copy(point(-w.z,w.x,eye-.00117*w.x*w.x));
    const a=w.yaw+heading(-w.z);
    cam.rotation.set(w.pitch,-a,0,"YXZ");cam.fov=68;cam.near=.065;
    cam.updateProjectionMatrix();cam.updateMatrixWorld();
  }
  game.footCamera=camera;
  return {update,toggle,clear,camera,get current(){return walker}};
}
