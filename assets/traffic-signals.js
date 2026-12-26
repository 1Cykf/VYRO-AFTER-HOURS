// Indicators, hazard lights, headlight flashes and horns for AI traffic.
// The planner in traffic-ai.js decides when; this file shows and plays them.


// Lens centres in local metres, measured from the front and rear lamp
// materials of each variant. The fragment shader lights the shell itself.
// A fourth number limits the light to the whole lens, never the trim round it:
// 2 flashes amber, 3 flashes the red tail lamp, as American cars of the 1960s do,
// 4 flashes only the amber or clear bowl and leaves the lamps beside it alone,
// 4.2 is 4 with a brighter amber glass while it is off, for old cars.
// 4.3 is 4 for every amber or clear lens at that end, such as a strip and a wing repeater.
// 5 lights three red bars at the rear one after another, as American Mustangs do.
// 5.5 lights four clear cells over the tail lamp amber, going out one by one towards the outside.
// 6 is 4 with a white running light in the same strip, which the indicator takes over.
// 7 is 6 for a lamp wider than the indicator: all of it is white, one part flashes.
// 3.07 is 3 for a tall, narrow lamp.
// 7.2 is 7 for a lamp whose light line stays white while amber corners beside it flash.
// 3.4 and 6.2 are 3 and 6 for a lamp up to half a metre wide.
// 2.2 is 2 for a tall, narrow lamp.
// 4.05 and 6.25 are 4 and 6.2 for a car whose body is painted in the lamps' cream: only its amber lenses signal.
// A fifth number shrinks the glow round a small lamp.
const lenses=[
  [[.86,1.17,-2.52,6,.55],[.90,1.30,2.80,4,.6]],
  [[.91,1.11,-2.55,6,.6],[.90,1.14,2.80,3,.6]],
  [[.70,1.19,-2.07],[.76,.83,2.06]],
  [[.71,.63,-1.72],[.69,.69,2.03]],
  [[.70,.58,-1.96,6,.6],[.645,.715,2.02,4,.4]],
  [[.70,.60,-1.88,6,.5],[.71,.75,1.92,4,.5]],
  [[.755,.65,-2.17],[.76,.83,2.19]],
  [[.81,.79,-2.22],[.74,.87,2.29]],
  [[.73,.67,-2.17],[.81,.78,2.13]],
  [[.72,.54,-2.05],[.655,.727,2.05]],
  [[.527,.932,-2.12,4,.6],[.74,1.14,2.09,4,.6]],
  [[.868,.98,-2.33,6,.35],[.785,1.0,2.28,4,.5]],
  [[.655,.745,-1.93,4.2,.5],[.568,.59,2.24,4.2,.4]],
  [[.565,.428,-1.82],[.535,.50,1.88]],
  [[.80,1.03,-2.04],[.76,.61,2.46]],
  [[.61,.407,-2.45,4.2,.4],[.76,.69,2.53,3.2,.4]],
  [[.599,.2325,-2.385,4,.4],[.593,.626,2.44,3.2,.4]],
  [[.491,.44,-2.14,4.2,.4],[.64,.727,1.985,4.2,.4]],
  [[.641,.438,-2.1,4.2,.5],[.549,.805,2.05,4.2,.5]],
  [[.637,.452,-2.23,4.2,.45],[.613,.793,2.19,4.2,.45]],
  [[.7,.585,-1.93,4],[.66,.81,2.03,4]],
  [[.773,.700,-2.00,4,.4],[.666,.845,2.12,4.2,.45]],
  [[.735,.627,-2.24,4,.5],[.625,.797,2.37,4,.5]],
  [[.642,.437,-1.90,4,.45],[.632,.689,1.95,4.2,.4]],
  [[.537,.525,-1.893,4,.42],[.77,.67,2.13]],
  [[.718,1.09,-1.975,4,.5],[.709,.735,2.11,4,.4]],
  [[.568,1.029,-2.09,6,.5],[.7525,1.0725,1.82,4,.4]],
  [[.90,.455,-1.80,7,.01],[.765,.70,2.29,2,.01]],
  [[.80,.683,-2.08,7,.01],[.62,.820,2.33,4,.01]],
  [[.7085,.4705,-2.34,6,.01],[.64,.561,2.215,3.2,.01]],
  [[.75,.533,-2.06,6,.01],[.862,.655,2.12,2,.01]],
  [[.79,.402,-2.127,6,.01],[.90,.383,2.237,2.2,.01]],
  [[.81,1.03,-2.26,7,.01],[.83,1.105,2.20,4,.01]],
  [[.7475,.577,-2.07,6,.01],[.862,.662,2.11,2,.01]],
  [[.87,.598,-1.96,6,.01],[.90,.404,2.30,2,.01]],
  [[.687,.378,-2.335,4.2,.01],[.735,.70,2.37,2,.01]],
  [[.64,.618,-2.46,4.3,.01],[.68,.797,2.51,4,.01]],
  [[.749,.624,-1.912,4,.01],[.639,.379,2.192,4,.01]],
  [[.80,.585,-1.78,6,.01],[.744,.693,1.996,4,.01]],
  [[.69,.625,-1.86,6.2,.01],[.62,.75,1.985,3.4,.01]],
  [[.64,.665,-1.80,6.2,.01],[.714,.842,2.05,5.5,.01]],
  [[.908,.517,-1.497,4.2,.01],[.7265,.678,2.20,4.2,.01]],
  [[.86,.50,-1.95],[.75,.67,2.12]],
  [[.81,.59,-1.75],[.66,.765,1.88]],
  [[.69,.56,-1.86],[.77,.62,2.24]],
  [[.725,.60,-1.86,6.2,.01],[.751,.638,2.10,3,.01]],
  [[.654,.532,-2.19,6,.01],[.624,.760,2.17,4.2,.01]],
  [[.81,.545,-1.76],[.73,.64,2.06]],
  [[.795,.655,-1.75,6.2,.01],[.842,.719,2.05,4,.01]],
  [[.725,.525,-1.83,6.2,.01],[.57,.755,2.12,3.4,.01]],
  [[.76,.64,-1.97],[.66,.86,2.17]],
  [[.705,.447,-2.11],[.61,.83,2.13,5]],
  [[.76,.69,-1.98],[.66,.77,2.27]],
  [[.735,.56,-2.10,6.2,.3],[.687,.741,2.13,4,.5]],
  [[.69,.66,-2.07,6.2,.3],[.691,.8365,2.17,4,.5]],
  [[.893,.71,-2.65,4,.45],[.845,.715,2.60,3,.6]],
  [[.71,.44,-2.03,6.2,.35],[.792,.795,2.09,4,.45]],
  [[.892,.294,-2.80,2],[.852,.815,2.80,3]],
  [[.745,.735,-1.72,4],[.69,.797,2.12,4]],
  [[.52,.28,-2.08,4],[.80,.74,2.13,4]],
  [[.705,.622,-1.85,6.2,.4],[.655,.8114,2.08,4,.4]],
  [[.69,.425,-1.93,6.2,.4],[.715,.746,2.06,4,.4]],
  [[.83,.45,-2.11,6.2,.4],[.642,.629,2.33,4,.4]],
  [[.72,.405,-1.99,6.2,.4],[.649,.6426,2.17,4,.4]],
  [[.72,.482,-1.88,6.2,.4],[.712,.738,1.98,4,.4]],
  [[.75,.44,-1.90],[.03,.32,1.55,3]],
  [[.66,.71,-1.82,6.2,.4],[.695,.853,1.88,4,.4]],
  [[.69,.70,-2.12,6.2,.4],[.672,.743,2.19,4,.4]],
  [[.65,.56,-1.84,6.2,.4],[.715,.660,1.96,4,.4]],
  [[.69,.70,-2.11,6.2,.4],[.670,.794,2.25,4,.4]],
  [[.71,.74,-2.38,6.25,.4],[.709,.927,2.49,4.05,.4]],
  [[.80,1.03,-2.30,6.2,.4],[.808,1.215,2.47,4,.4]],
  [[.91,1.12,-2.56,7.2,.4],[.822,1.18,2.75,3,.4]],
  [[.895,1.085,-2.245,7.2,.4],[.7865,1.169,2.17,3.07,.4]],
  [[.69,.87,-2.13,6.2,.4],[.832,1.066,2.06,4,.4]],
  [[.790,.435,-1.755,4.2,.4],[.570,.570,2.04,4.2,.5]],
  [[.75,.72,-1.75,4.2,.5],[.72,.80,2.03]],
  [[.74,.38,-2.27,4.2,.6],[.70,.65,2.28,4.2,.6]],
  [[.52,.587,-1.92,4,.45],[.755,.80,1.92,4,.6]],
  [[.50,.60,-1.82,4,.5],[.515,.783,1.88,4,.5]],
  [[.555,.638,-2.05,4,.5],[.615,.895,2.10,4,.5]],
  [[.77,.50,-1.75,4,.5],[.70,.47,2.0,4,.5]],
  [[.69,.716,-2.26,4,.5],[.66,1.05,2.26,4,.5]],
  [[.84,1.00,-2.42,4.3,.5],[.77,1.04,2.64,4,.5]],
  [[.768,.690,-1.80,6,.5],[.640,.737,2.108,4,.5]],
  [[.548,.378,-1.48,6,.5],[.545,.569,2.065,4,.5]],
  [[.759,.656,-1.730,4.3,.5],[.612,.748,2.115,4,.5]],
  [[.47,.39,-1.93,4,.6],[.65,.70,2.04,4]],
  [[.79,.53,-1.85,1,.6],[.64,.80,2.06]],
  [[.847,.6765,-2.005,6.2,.5],[.535,.755,2.771,2.2,.5]],
  [[.873,.639,-2.636,4.2],[.867,.686,2.692,3.07]],
  [[.866,.993,-2.07,4.2],[.838,1.043,2.37,4.2]],
  [[.765,.598,-1.90,6.2,.6],[.755,.789,2.02,4,.5]],
  [[.833,.666,-1.767,6],[.745,.867,1.965,4]],
  [[.728,.553,-2.041,6.2],[.770,.868,2.212,4]],
  [[.724,.545,-1.771,4.05],[.630,.755,2.00,4.05]],
  [[.523,.444,-2.013,6.2],[.640,.700,2.080,4]],
  [[.716,.407,-2.067,4],[.631,.734,2.269,3.2]],
  [[.751,1.122,-2.379,6.2],[.845,1.022,2.516,3.4]],
  [[.788,.554,-1.953,6.2],[.76,.81,2.10,3.2]],
  [[.696,.963,-2.243,6.2],[.797,1.144,2.373,4]]
];

// Keep a short tap visible across relay polling intervals. Bits 0–1 select
// auto/off/low/high and bit 2 carries the momentary high beam.
export function beamCode(car,now=performance.now()){
  if(car.flashBeam)car.flashUntil=now+220;
  return ((car.driverSettings?.lights??0)&3)|(car.flashBeam||now<car.flashUntil?4:0);
}
export function beamLevel(code,ambient){
  return code&4?2.5:code===3?1.85:code===2?.85:code===1?0:ambient;
}

export function signalUniforms(variant,Vector4){
  const [front,rear]=lenses[variant];
  return {
    signalFront:{value:new Vector4(...front.slice(0,3),0),halo:front[4]??1},
    signalRear:{value:new Vector4(...rear.slice(0,3),0),halo:rear[4]??1},
    // X and Y: how the front and rear flash. Z and W: left and right switched on.
    signalMode:{value:new Vector4(front[3]??1,rear[3]??1,0,0)}
  };
}

// W stores the left and right switches respectively. Reset both on reuse.
export function signalLamps(model,car,lampsOn,time=performance.now()/1000){
  const on=!car.remote&&(car.blinkOn??(time*1.5)%1<.55);
  const {signalFront,signalRear,signalMode}=model.params;
  if(signalFront){
    const left=!car.remote&&(car.hazard||car.signal<0),right=!car.remote&&(car.hazard||car.signal>0);
    // From 1 at the start of a flash to 2 once the last of a row of bars is lit.
    if(!on)model.flashAt=null;else model.flashAt??=time;
    const lit=on?1+Math.min(1,Math.max(0,(time-model.flashAt)/(signalMode?.value.y===5.5?.36:.27))):0;
    signalFront.value.w=left?lit:0;
    signalRear.value.w=right?lit:0;
    if(signalMode){signalMode.value.z=left?1:0;signalMode.value.w=right?1:0}
  }
  if(car.remote)return beamLevel(car.beamCode??0,lampsOn);
  if(!(car.flashT>0))return lampsOn;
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
