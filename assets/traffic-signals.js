// Indicators, hazard lights, headlight flashes and horns for AI traffic.
// The planner in traffic-ai.js decides when; this file shows and plays them.

const BLINK=1/1.5;           // indicators flash about 90 times a minute

// Called for each visible traffic car every frame. Adds four amber lamps to
// the model the first time, switches them with the car's signals and returns
// the headlight level to use (raised while the driver flashes the lights).
export function signalLamps(model,car,lampsOn,kit){
  let lamps=model.userData.signalLamps;
  if(!lamps){
    lamps=model.userData.signalLamps=makeLamps(model,kit);
  }
  const t=performance.now()/1000;
  const on=(t%BLINK)<BLINK*.55;
  const left=!car.remote&&(car.hazard||car.signal<0)&&on;
  const right=!car.remote&&(car.hazard||car.signal>0)&&on;
  lamps[0].visible=lamps[2].visible=left;
  lamps[1].visible=lamps[3].visible=right;
  if(car.remote||!(car.flashT>0))return lampsOn;
  // Two quick flashes of the main beam, like a driver pulling the stalk.
  const phase=(1.3-car.flashT)%.65;
  return phase<.18||(phase>.3&&phase<.46)?Math.max(1.6,lampsOn*1.8):lampsOn;
}

function makeLamps(model,{Mesh,Box,Basic}){
  // Sit the lamps on the body's corners, using the shell's own outline.
  const g=model.shell?.geometry;
  if(g&&!g.boundingBox)g.computeBoundingBox();
  const box=g?.boundingBox;
  const d=model.data||{};
  const half=box?box.max.x-.15:(d.offset??.8)+.13;
  const rearZ=box?box.max.z-.015:(d.rear??1.3)+.95;
  const frontZ=box?box.min.z+.015:(d.front??-1.25)-1.02;
  const high=(d.radius??.33)*2+.2;
  const geometry=new Box(.17,.075,.06);
  const material=new Basic({color:0xffa21a,toneMapped:false});
  const layer=model.shell?.layers?.mask;
  const out=[];
  // Order: front left, front right, rear left, rear right (car faces -z, right is +x).
  for(const [x,z,y] of [[-half,frontZ,high-.12],[half,frontZ,high-.12],[-half,rearZ,high],[half,rearZ,high]]){
    const m=new Mesh(geometry,material);
    m.position.set(x,y,z);
    m.visible=false;
    if(layer!=null)m.layers.mask=layer;
    model.add(m);
    out.push(m);
  }
  return out;
}

// Plays a short car horn when a traffic driver honks.
export function installHorn(app){
  setInterval(()=>{
    const state=app.state,audio=app.audio;
    for(const car of state.traffic||[]){
      if(!car.honk)continue;
      car.honk=false;
      const ac=audio?.ac;
      if(!ac||ac.state!=="running"||app.prefs.muted||!app.prefs.sfx||app.menu.page)continue;
      const dist=Math.hypot(car.d-state.d,car.l-state.l);
      if(dist>160)continue;
      honk(ac,app.prefs.sfx*.34*Math.min(1,22/Math.max(8,dist)),car);
    }
  },60);
}

function honk(ac,level,car){
  const t=ac.currentTime,len=car.speed>8?.55:.32;
  const gain=ac.createGain();
  gain.gain.setValueAtTime(0,t);
  gain.gain.linearRampToValueAtTime(level,t+.02);
  gain.gain.setValueAtTime(level,t+len);
  gain.gain.linearRampToValueAtTime(0,t+len+.06);
  const tone=ac.createBiquadFilter();
  tone.type="lowpass";tone.frequency.value=2600;
  tone.connect(gain);gain.connect(ac.destination);
  const pitch=car.id===2?1.12:car.id===1?.94:1;
  for(const f of [392*pitch,494*pitch]){
    const o=ac.createOscillator();
    o.type="square";o.frequency.value=f;
    o.connect(tone);o.start(t);o.stop(t+len+.08);
  }
}
