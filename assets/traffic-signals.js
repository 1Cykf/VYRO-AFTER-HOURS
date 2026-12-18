// Indicators, hazard lights, headlight flashes and horns for AI traffic.
// The planner in traffic-ai.js decides when; this file shows and plays them.


// Lens centres in local metres, measured from the front and rear lamp
// materials of each variant. The fragment shader lights the shell itself.
const lenses=[
  [[.87,1.10,-2.65],[.90,1.19,2.76]],
  [[.84,1.18,-2.68],[.89,1.15,2.73]],
  [[.70,1.19,-2.07],[.76,.83,2.06]],
  [[.71,.63,-1.72],[.69,.69,2.03]],
  [[.74,.55,-1.93],[.73,.71,2.08]],
  [[.76,.60,-1.88],[.77,.73,1.96]],
  [[.755,.65,-2.17],[.76,.83,2.19]],
  [[.81,.79,-2.22],[.74,.87,2.29]],
  [[.73,.67,-2.17],[.81,.78,2.13]],
  [[.72,.54,-2.05],[.655,.727,2.05]],
  [[.55,1.09,-2.10],[.76,1.16,2.07]],
  [[.68,.97,-2.33],[.76,1.07,2.29]]
];

export function signalUniforms(variant,Vector4){
  const [front,rear]=lenses[variant];
  return {
    signalFront:{value:new Vector4(...front,0)},
    signalRear:{value:new Vector4(...rear,0)}
  };
}

// W stores the left and right switches respectively. Reset both on reuse.
export function signalLamps(model,car,lampsOn,time=performance.now()/1000){
  const on=!car.remote&&(time*(car.blinkRate??90)/60)%1<.55;
  const {signalFront,signalRear}=model.params;
  if(signalFront){
    signalFront.value.w=on&&(car.hazard||car.signal<0)?1:0;
    signalRear.value.w=on&&(car.hazard||car.signal>0)?1:0;
  }
  if(car.remote||!(car.flashT>0))return lampsOn;
  // Two quick flashes of the main beam, like a driver pulling the stalk.
  const phase=(1.3-car.flashT)%.65;
  return phase<.18||(phase>.3&&phase<.46)?Math.max(1.6,lampsOn*1.8):lampsOn;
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
