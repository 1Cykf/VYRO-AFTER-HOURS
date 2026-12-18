import {installTour} from './tour.js';

export const garage={
  power:['Engine stage', ['Stock','1','2','3']], turbo:['Turbo',['Stock','Street','Race']],
  tyres:['Tyres',['Road','Sport','Slick']], brakes:['Brakes',['Stock','Sport','Carbon']],
  spring:['Spring stiffness',65,150,5,'%'],height:['Ride height',-35,35,5,' mm'],camber:['Negative camber',0,5,.5,'°'],
  tint:['Window tint',0,95,5,'%'], vinyl:['Vinyl',['Factory','Twin stripes','Centre stripe','Two tone','Diagonal repeat','Side band']],
  lamp:['Headlight colour','color'],glow:['Underglow','color'],brightness:['Underglow strength',0,100,5,'%'],
  ambient:['Cabin RGB','color'],light:['Cabin brightness',0,100,5,'%'],plate:['Rear plate','text']
};
const drive={
  transmission:['Transmission',['Automatic','Paddles','Clutch manual']],launch:['Launch control',['Off','Brake + throttle']],
  fuel:['Fuel simulation',['Off','On']],wipers:['Wipers',['Auto','Off','Intermittent','Low','High']],
  pop:['Exhaust overrun',['Off','On']],shake:['Camera shake',0,100,5,'%']
};
const world={
  cycle:['Day length',['Fixed sky','6 minutes','20 minutes','60 minutes']],hour:['Start time',0,23,1,':00'],
  climate:['Atmosphere',['Game weather','Fog','Thunderstorm','Snow']],
  profile:['Rendering',['Custom','Performance','Cinematic']],replay:['Replay buffer',['Off','20 seconds']]
};
const base={power:0,turbo:0,tyres:0,brakes:0,spring:100,height:0,camber:0,tint:0,vinyl:0,ink:'#171c22',width:9,offset:0,slant:0,opacity:100,
  lamp:'#fff6ea',ambient:'#28cdff',glow:'#40ffd0',brightness:0,light:25,plate:''};
const initial={launch:1,fuel:0,wipers:0,pop:1,shake:15,cycle:0,hour:16,climate:0,profile:0,replay:1};
export function drivetrain(s,dt,speed,pedal,brake,redline,ratio){
  const f=s.tour;
  if(!f)return;
  const manual=f.transmission===2&&!s.autopilot&&!s.wrecked;
  const clutch=manual?f.clutch:0;
  f.launching=!!(f.launch&&!s.autopilot&&speed<1&&brake>.65&&pedal>.75&&s.gear===1);
  if(f.launching)f.boost=.85;
  else f.boost=Math.max(0,f.boost-dt);
  if(!manual||clutch>.8&&pedal>.15||!s.started)f.stalled=false;
  if(manual&&s.started&&s.gear>0&&clutch<.25&&ratio<625&&pedal<.13&&!f.launching){
    f.lug+=dt;if(f.lug>.38)f.stalled=true;
  }else f.lug=0;
  if(f.fuel&&!f.stalled)f.litres=Math.max(0,f.litres-dt*(.00032+speed*(.000065+.00022*pedal)+pedal*.0017));
  f.off=f.stalled||!!(f.fuel&&!f.litres);
  f.link=f.off||f.launching?0:1-clutch;
  f.free=f.off?0:f.launching?redline*.57:clutch>.1?Math.max(900+pedal*(redline-900),ratio*(1-clutch)):null;
}
export function installTourSettings(app,T){
  let saved={};
  try{saved=JSON.parse(localStorage.getItem('vyro.tour')||'{}')||{}}catch{}
  const cars=saved.cars||{},slots=saved.slots||{},tanks=saved.tanks||{};
  const s=app.state, f=s.tour={...initial,...saved.options,transmission:app.prefs.gearbox?(saved.options?.transmission===2?2:1):0,
    clutch:0,lug:0,boost:0,litres:65,fold:0,door:0};
  let id=-1;
  const toast=m=>app.hud.toast(m,2);
  function sync(){
    if(id===s.carId)return;
    if(id>=0)tanks[id]=f.litres;
    id=s.carId;f.car=cars[id]={...base,...cars[id]};f.litres=tanks[id]??65;
    f.stalled=f.off=f.open=f.folded=false;f.lug=f.door=f.fold=f.boost=0;
  }
  sync();
  function save(){
    tanks[id]=f.litres;
    const options=Object.fromEntries([...Object.keys(drive),...Object.keys(world),'previous','custom'].map(k=>[k,f[k]]));
    try{localStorage.setItem('vyro.tour',JSON.stringify({options,cars,slots,tanks}))}catch{toast('Session only · storage unavailable')}
    app.invalidate();
  }
  addEventListener('pagehide',save);
  function change(k){
    if(k==='transmission')app.prefs.gearbox=Number(f.transmission>0);
    if(k==='cycle'||k==='hour')f.origin=s.time;
    if(k==='climate'){
      if(f.climate&&f.previous==null)f.previous=app.prefs.weather;
      app.prefs.weather=f.climate?[0,1,2,1][f.climate]:f.previous??app.prefs.weather;
      if(!f.climate)delete f.previous;
    }
    if(k==='profile'){
      if(f.profile){
        if(!f.custom)f.custom={dynamic:app.prefs.dynamic,quality:app.prefs.quality};
        app.prefs.dynamic=true;app.prefs.quality=f.profile===1?1:4;
      }else if(f.custom){Object.assign(app.prefs,f.custom);delete f.custom}
    }
    if(['transmission','profile','climate'].includes(k)){app.applyPrefs();app.save()}
    save();
  }
  const panel=document.createElement('dialog');
  panel.id='tourPanel';
  panel.innerHTML='<header><div><small>VYRO  /  2.0</small><h2>Immersion</h2></div><button>Done</button></header><nav></nav><section></section><footer></footer>';
  document.body.append(panel);
  const rows=panel.querySelector('section'),footer=panel.querySelector('footer');
  function button(parent,text,fn){
    const b=document.createElement('button');b.textContent=text;b.onclick=fn;parent.append(b);return b;
  }
  const tabs=['Driving','Garage','World','Presets'].map((name,i)=>button(panel.querySelector('nav'),name,()=>draw(i)));
  function presetRows(container,notify){
    const list=slots[id]??=[];
    for(let j=0;j<3;j++){
      const row=document.createElement('div');row.className='presetSlot';
      container.append(row);row.append('Build 0'+(j+1));
      button(row,'Save current',()=>{
        list[j]={car:{...f.car},paint:app.prefs.paints[id],design:[...app.prefs.designs[id]]};
        save();notify('Build saved');
      });
      button(row,'Load',()=>{
        const a=list[j];cars[id]=f.car={...base,...a.car};
        app.prefs.paints[id]=a.paint;app.prefs.designs[id]=[...a.design];app.setPaint();
        save();notify('Build loaded');
      }).disabled=!list[j];
    }
  }
  function draw(i){
    tabs.forEach((b,j)=>b.setAttribute('aria-pressed',j===i));rows.replaceChildren();rows.scrollTop=0;
    footer.textContent=['F3 · Immersion   /   F2 · Bindings   /   Hold clutch + throttle to restart','Use the main garage for body paint, wheels and wraps.','F4 · Replay   /   Tap again to exit. Use the street grid for city services.','Three local slots per car, including the main garage design.'][i];
    if(i===3){
      presetRows(rows,message=>{draw(i);footer.textContent=message});
      return;
    }
    const data=i===1?f.car:f;
    for(const [k,[name,type,max,step,unit]] of Object.entries([drive,garage,world][i])){
      const row=document.createElement('label');rows.append(row);row.append(name);
      if(Array.isArray(type)){
        const b=button(row,type[data[k]],()=>{data[k]=(data[k]+1)%type.length;b.textContent=type[data[k]];change(k)});
      }else{
        const input=document.createElement('input'),out=document.createElement('output');
        if(typeof type==='number')Object.assign(input,{type:'range',min:type,max,step});
        else Object.assign(input,{type,maxLength:8});
        input.value=data[k];row.append(input);
        if(input.type==='range'){row.append(out);out.value=data[k]+unit}
        input.oninput=()=>{
          if(type==='text')input.value=input.value.toUpperCase().replace(/[^A-Z0-9 -]/g,'');
          data[k]=input.type==='range'?+input.value:input.value;
          if(unit)out.value=data[k]+unit;
          change(k);
        };
      }
    }
  }
  panel.querySelector('header button').onclick=()=>panel.close();
  panel.onclose=()=>{app.clearInput();app.menu.build()};
  addEventListener('keydown',e=>{
    if(!panel.open)return;
    e.stopImmediatePropagation();
    if(e.code==='Escape'||e.code==='F3'){e.preventDefault();if(!e.repeat)panel.close()}
  },true);
  function show(tab=0){
    sync();if(!app.menu.page)app.action('pause');
    app.clearInput();draw(tab);panel.showModal();
  }
  const tour=installTour(app,T,f);
  function action(key){
    sync();
    if(key==='tour')show();
    else if(key==='replay')tour.play();
    else if(key==='wipers'){f.wipers=(f.wipers+1)%5;toast('Wipers · '+drive.wipers[1][f.wipers]);save()}
    else if(key==='fold'){f.folded=!f.folded;toast(f.folded?'Mirrors folded':'Mirrors extended')}
    else if(key==='door'){
      if(Math.abs(s.vel)>.4)toast('Stop to open the door');
      else f.open=!f.open;
    }else if(key==='service'){
      if(app.district?.service)return app.district.service();
      if(!f.fuel)return toast('Enable fuel simulation in Immersion');
      if(Math.abs(s.vel)>.4)return toast('Stop to refuel');
      if(Math.abs(s.d-1000*Math.round(s.d/1000))<24&&Math.abs(s.l)>4){f.litres=65;save();toast('Tank full')}
      else if(f.litres<1){f.litres+=3;save();toast('Roadside reserve · 3 L')}
      else toast('Pull to the shoulder at a kilometre marker');
    }else return false;
    app.invalidate();return true;
  }
  return {...tour,action,show,save,sync,presetRows,texture:T.texture};
}
