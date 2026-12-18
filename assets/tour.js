import {accessories} from './accessories.js';
export function wiper(phase,elapsed,mode,rain){
  const rate=[rain>.003?.535+rain*.642:0,0,.31,.8,1.46][mode];
  if(!rate)return phase&&phase+elapsed<1?phase+elapsed:0;
  return (phase+elapsed*rate)%1;
}
export function sunlight(f,t){
  if(!f.cycle)return 1;
  const hour=f.hour+(t-(f.origin||0))*24/[1,360,1200,3600][f.cycle];
  return Math.min(1,Math.max(0,.5+Math.sin((hour-6)*Math.PI/12)*2.7));
}
export function installTour(app,T,f){
  const s=app.state,game=app.game,history=[],kit=accessories(T);
  const overlay=document.createElement('canvas'),ctx=overlay.getContext('2d');
  overlay.id='weatherFX';overlay.width=960;overlay.height=540;
  const status=document.createElement('aside');status.id='tourStatus';
  document.body.append(overlay,status);
  let replay,gear,flash=0,storm=-1,oldCar,entry=0,walking=false;
  function sound(low,seconds){
    const ac=app.audio.ac;
    if(!ac||app.prefs.muted||!app.prefs.sfx)return;
    const at=ac.currentTime;
    for(const h of [1,1.49,2]){
      const v=ac.createOscillator(),g=ac.createGain();
      v.type='triangle';v.frequency.value=h*low;
      v.frequency.exponentialRampToValueAtTime(h*low*1.8,at+seconds*.16);
      v.frequency.exponentialRampToValueAtTime(h*low*.58,at+seconds);
      g.gain.value=0;g.gain.linearRampToValueAtTime(app.prefs.sfx*.105,at+.025);
      g.gain.exponentialRampToValueAtTime(.0001,at+seconds);
      v.connect(g);g.connect(ac.destination);v.start(at);v.stop(at+seconds);
    }
  }
  function play(){
    if(replay){stop();return}
    if(s.pair||app.district||s.racing||s.competing||s.parked||history.length<3){
      app.hud.toast('Record a solo mountain drive first');return;
    }
    replay={time:history[0].time,i:0,hidden:app.hud.root.hidden};
    app.hud.root.hidden=true;app.clearInput();
  }
  function stop(){
    app.hud.root.hidden=replay.hidden;replay=null;status.hidden=true;
    app.clearInput();app.invalidate();game.force=true;
  }
  function playback(dt){
    if(!replay)return false;
    if(app.menu.page||s.carId!==oldCar||app.district){stop();return false}
    const r=replay;r.time+=Math.min(.1,dt);
    while(history[r.i+1]?.time<=r.time)r.i++;
    if(!history[r.i+1]){stop();return false}
    const a=history[r.i],b=history[r.i+1],k=(r.time-a.time)/(b.time-a.time);
    const pose=Object.assign(Object.create(s),a);
    for(const key of ['d','l','time','vel','steer','pitch','roll','heave','yaw','camYaw']){
      if(Number.isFinite(a[key]+b[key]))pose[key]+=k*(b[key]-a[key]);
    }
    const t=r.time-history[0].time;
    status.hidden=false;status.textContent='REPLAY   /   '+t.toFixed(1)+' s    ·    F4 to exit';
    game.draw(pose,r.time,{azimuth:Math.sin(t*.36)*1.5,pitch:.49+.23*Math.cos(t*.63),radius:10+3*Math.sin(t*.6),height:.64,fov:47,shift:0},false);
    return true;
  }
  function frame(dt){
    app.tour.sync();
    const c=f.car,t=s.time;
    if(app.menu.page||app.district){
      overlay.hidden=status.hidden=true;return;
    }
    const last=history.at(-1);
    if(oldCar!==s.carId||last?.time>t||last&&Math.abs(last.d-s.d)>40){
      oldCar=s.carId;gear=s.gear;history.length=0;
    }
    if(!f.replay)history.length=0;
    if(f.replay&&!s.pair&&!s.parked&&!s.competing&&!s.racing&&s.started&&t-(history.at(-1)?.time??-1)>=.04){
      const a={};
      for(const key of ['d','l','time','vel','steer','pitch','roll','heave','yaw','camYaw','brakeLight','wheel','frontWheel','rearWheel','rpm','gear','throttle','lamps','sideVel','odometer'])a[key]=s[key];
      history.push(a);while(history[0].time<t-20)history.shift();
    }
    if(gear>s.gear&&s.gear>0&&Math.abs(s.vel)>7&&f.pop){
      flash=.19;sound(Math.min(205,65+s.rpm/70),.32);
    }
    gear=s.gear;flash=Math.max(0,flash-dt);f.flame=flash;
    if(walking!==!!s.parked){walking=!!s.parked;entry=1;f.open=walking}
    entry=Math.max(0,entry-dt*1.6);
    if(Math.abs(s.vel)>.6)f.open=false;
    f.door+=(Number(!!f.open)-f.door)*Math.min(1,dt*7);
    f.fold+=(Number(!!f.folded)-f.fold)*Math.min(1,dt*8);
    if(entry||Math.abs(f.door-Number(!!f.open))>.005||Math.abs(f.fold-Number(!!f.folded))>.005||f.cycle||f.climate||f.wipers>1)app.invalidate();
    f.day=sunlight(f,t);
    const fog=f.climate===1,stormy=f.climate===2,snow=f.climate===3;
    const strike=Math.floor(t/13);
    if(stormy&&strike!==storm){storm=strike;if(t>1)sound(37,1.85)}
    const lightning=stormy&&t>1&&t%13<.27;
    const fade=Math.max(entry,f.entryFade||0);
    overlay.hidden=!(fog||snow||lightning||fade||f.day<1);
    if(!overlay.hidden){
      ctx.clearRect(0,0,960,540);
      if(f.day<1){ctx.fillStyle='rgba(6,14,43,'+(.37*(1-f.day))+')';ctx.fillRect(0,0,960,540)}
      if(fog||snow){
        const g=ctx.createLinearGradient(0,0,0,540);
        g.addColorStop(0,'#b2c3cf44');g.addColorStop(.43,fog?'#c7d5ddbb':'#c7d5dd55');g.addColorStop(.85,'#dae4ee00');
        ctx.fillStyle=g;ctx.fillRect(0,0,960,540);
      }
      if(snow&&!s.lamps){
        ctx.fillStyle='#ffffffba';
        for(let j=0;j<185;j++){
          const r=1+j%3;
          ctx.fillRect((j*37+Math.sin(j+t)*12+1000+t*20)%960,(j*137+t*(36+r*20))%540,r,r);
        }
      }
      if(lightning){ctx.fillStyle='#dbebff77';ctx.fillRect(0,0,960,540)}
      if(fade){ctx.fillStyle='rgba(0,0,0,'+(.86*fade)+')';ctx.fillRect(0,0,960,540)}
    }
    const dist=1000-(s.d%1000);
    if(app.hud.root.classList.contains('tourCabin')!==(game.camIndex===4))
      app.hud.root.classList.toggle('tourCabin',game.camIndex===4);
    const label=[f.stalled?'STALLED · CLUTCH + GAS':f.launching?'LAUNCH READY':f.clutch>.5?'CLUTCH':'',
      f.fuel?f.litres.toFixed(1)+' L  /  '+(dist<24||dist>976?'SHOULDER · F6':'FUEL '+Math.round(dist)+' m'):'',
      f.open&&!walking?'DOOR OPEN':''].filter(Boolean).join('   ·   ');
    status.hidden=!label||app.hideHud;
    if(status.textContent!==label)status.textContent=label;
  }
  return {frame,play,playback,kit};
}
