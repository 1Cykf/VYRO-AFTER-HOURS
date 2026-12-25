// Driving bindings are independent of the menu navigation keys. Each input
// has one owner. Assigning a used control swaps its previous action.
export const actions=[
  ['tour','Immersion & garage','F3',''],['replay','Drone replay','F4',''],
  ['service','Use service / refuel','F6',''],['clutch','Clutch · hold','ShiftRight',''],
  ['throttle','Accelerate','KeyW','b7'],['brake','Brake / reverse','KeyS','b6'],
  ['left','Steer left','KeyA','a0-'],['right','Steer right','KeyD','a0+'],
  ['hand','Handbrake','Space','b0'],['downshift','Shift down','KeyZ','b4'],
  ['upshift','Shift up','KeyX','b5'],['pilot','Cruise','KeyV','b10'],
  ['limiter','Speed limiter','KeyU',''],['traction','Traction control','KeyT',''],['absSwitch','Anti-lock brakes','KeyY',''],
  ['horn','Horn · hold','KeyJ','b1'],['lights','Cycle headlights','KeyL','b12'],
  ['dip','High / dipped beams','KeyK',''],['flash','Flash beams · hold','ShiftLeft','b11'],
  ['leftSignal','Left indicator','KeyQ','b14'],['rightSignal','Right indicator','KeyE','b15'],
  ['hazard','Hazard lights','Slash','b13'],['radio','Radio on / off','KeyO','b8'],
  ['next','Next song','KeyN',''],['previous','Previous built-in track','KeyI',''],['sound','Mute all sound','KeyM',''],
  ['camera','Camera','KeyC','b3'],['lookLeft','Look left','Comma','a2-'],
  ['lookRight','Look right','Period','a2+'],['back','Look back','KeyB','a3+'],
  ['recover','Recover / repair','KeyR','b2'],['onFoot','Walk / enter car','KeyG',''],
  ['hud','Show / hide HUD','KeyH',''],
  ['full','Fullscreen','KeyF',''],['pause','Pause','Escape','b9'],
  ['driver','Driver settings','F2','']
];
const held=new Set(['clutch','left','right','throttle','brake','hand','lookLeft','lookRight','back','horn','flash']);
const defaults={traction:true,abs:true,radio:true,cancel:true,click:true,lights:0,
  limiter:false,limit:100,tractionPower:75,lookSpeed:100,invert:false,sensitivity:100,deadzone:10,response:120,rumble:75,hornVolume:65,blink:90,overlay:true};
const storage='vyro.driver.v2';
const modes=['Auto','Off','Dipped','High'];
const arrows={ArrowUp:'throttle',ArrowDown:'brake',ArrowLeft:'left',ArrowRight:'right'};
export function defaultMap(device){
  return Object.fromEntries(actions.map(a=>[a[0],a[device==='key'?2:3]]));
}
export function bind(map,action,value){
  const owner=value&&Object.keys(map).find(a=>map[a]===value);
  if(owner)map[owner]=map[action];
  map[action]=value;
}
export function axis(raw,deadzone,response){
  return Math.pow(Math.min(1,Math.max(0,(raw-deadzone/100)/(1-deadzone/100))),response/100);
}
export function padValue(pad,code,rest){
  if(!code)return 0;
  if(code[0]==='b')return pad.buttons[Number(code.slice(1))]?.value||0;
  const index=Number(code.slice(1,-1)),sign=code.endsWith('-')?-1:1;
  const zero=rest?.[index]||0;
  if(!Number.isFinite(pad.axes[index]))return 0;
  return Math.min(1,Math.max(0,(pad.axes[index]-zero)*sign/Math.max(.05,1-zero*sign)));
}
export function readConfig(){
  const settings={...defaults,recoveryKeys:2,signalKeys:1,key:defaultMap('key'),pad:defaultMap('pad')};
  try{
    const saved=JSON.parse(localStorage.getItem(storage));
    if(!saved)return settings;
    if(Array.isArray(saved.rest)&&saved.rest.every(v=>Number.isFinite(v)&&Math.abs(v)<=1)){
      settings.rest=saved.rest;settings.wheel=saved.wheel;
    }
    for(const k in defaults)if(typeof saved[k]===typeof defaults[k])settings[k]=saved[k];
    for(const device of ['pad','key'])for(const [id] of actions){
      const v=saved[device]?.[id];
      if(typeof v==='string'&&/^[a-zA-Z0-9+-]{0,25}$/.test(v))settings[device][id]=v;
    }
    // Saves from before Q / E became the indicators: swap them over once,
    // unless the player had already chosen their own keys.
    const k=settings.key;
    // Recover was on P for a while: bring it back to R once, unless the player
    // has put something else there.
    if(!(saved.recoveryKeys>=2)&&k.recover==='KeyP'&&!Object.values(k).includes('KeyR'))k.recover='KeyR';
    if(!saved.signalKeys&&k.lookLeft==='KeyQ'&&k.lookRight==='KeyE'&&k.leftSignal==='Comma'&&k.rightSignal==='Period'){
      bind(k,'leftSignal','KeyQ');bind(k,'rightSignal','KeyE');
    }
  }catch{}
  return settings;
}
// `menu` hands over the main settings: their groups, the names of their values,
// and why one cannot be changed just now.
export function installDriver(app,menu={groups:[],values:{},blocked:()=>''}){
  const cfg=readConfig(),keys=new Map(),padHeld=new Map(),active=new Set();
  let indicator=0,turned=false,lastBlink=false,blinkStart=0,hornGain,voices=[],dialog,settings;
  const hud=document.createElement('div');
  hud.id='driverStatus';document.body.append(hud);
  // Shown in the views where the speedometer and its arrows are hidden.
  const arrowsHud=document.createElement('div');
  arrowsHud.id='turnArrows';arrowsHud.hidden=true;arrowsHud.setAttribute('aria-hidden','true');
  arrowsHud.innerHTML='<svg viewBox="0 0 16 14"><path d="M1.2 7L8 1.5V4.8H14.5V9.2H8V12.5Z"/></svg><svg viewBox="0 0 16 14"><path d="M14.8 7L8 1.5V4.8H1.5V9.2H8V12.5Z"/></svg>';
  document.body.append(arrowsHud);
  // The hazard button sits in the icon row at the top right.
  const hazardButton=document.createElement('button');
  hazardButton.type='button';hazardButton.className='hazardButton';
  hazardButton.setAttribute('aria-label','Hazard lights');hazardButton.setAttribute('aria-pressed','false');
  hazardButton.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M12 3.2 21.6 20H2.4Z"/><path d="M12 9.6 16 16.7H8Z"/></svg>';
  hazardButton.addEventListener('click',event=>{
    event.stopPropagation();hazardButton.blur();app.audio.start();fire('hazard');
  });
  const quick=app.hud.root.querySelector('.quick');
  quick?.insertBefore(hazardButton,quick.querySelector('#sound'));
  const toast=text=>app.hud.toast?.(text);
  function save(){
    try{localStorage.setItem(storage,JSON.stringify(cfg))}catch{toast('Settings available for this session only')}
    app.state.driverSettings=cfg;
    app.audio.radioOff=!cfg.radio;
    app.input.feedback.strength=cfg.rumble/100;
    hazardButton.title='Hazard lights'+(cfg.key.hazard?' · '+label(cfg.key.hazard,'key').replace('Slash','/'):'');
    keys.clear();
    for(const [id] of actions)if(cfg.key[id])keys.set(cfg.key[id],id);
    for(const [code,id] of Object.entries(arrows))if(!keys.has(code))keys.set(code,id);
    app.invalidate();
  }
  function toggleRadio(on){
    cfg.radio=on;
    app.audio.radioOff=!on;
    if(on&&!app.prefs.music)app.prefs.music=.38;
    save();app.audio.apply();app.save();
  }
  function signal(value){
    indicator=indicator===value?0:value;turned=false;lastBlink=false;blinkStart=performance.now();app.state.blinkOn=false;
    app.state.signal=indicator===2?0:indicator;app.state.hazard=indicator===2;
    hazardButton.setAttribute('aria-pressed',indicator===2);hazardButton.classList.remove('lit');
    app.invalidate();
  }
  function fire(id){
    if(app.tour?.action(id))return;
    if(id==='driver'){if(!app.menu.page)app.action('pause');dialog.show();return}
    if(id==='leftSignal'||id==='rightSignal'||id==='hazard'){
      signal(id==='hazard'?2:id==='leftSignal'?-1:1);return;
    }
    if(id==='lights'||id==='dip'){
      cfg.lights=id==='dip'?(cfg.lights===3?2:3):(cfg.lights+1)%4;
      save();toast('Headlights · '+modes[cfg.lights]);return;
    }
    if(id==='traction'||id==='absSwitch'){
      const name=id==='traction'?'traction':'abs';
      cfg[name]=!cfg[name];save();toast((name==='abs'?'ABS':'Traction control')+(cfg[name]?' on':' off'));return;
    }
    if(id==='limiter'){
      cfg.limiter=!cfg.limiter;save();toast(cfg.limiter?'Limiter · '+cfg.limit+' km/h':'Limiter off');return;
    }
    if(id==='previous'){
      toggleRadio(true);app.action('previous');return;
    }
    if(id==='radio'){toggleRadio(!cfg.radio);toast(cfg.radio?'Radio on':'Radio off');return}
    if(id==='next'&&!cfg.radio)toggleRadio(true);
    app.action(id);
  }
  function horn(on){
    const ac=app.audio.ac;
    if(!on||!ac||app.prefs.muted||!app.prefs.sfx){
      if(hornGain){
        hornGain.gain.setTargetAtTime(0,ac.currentTime,.015);
        voices.forEach(v=>v.stop(ac.currentTime+.08));voices=[];hornGain=null;
      }
      return;
    }
    if(hornGain)return;
    hornGain=ac.createGain();hornGain.connect(ac.destination);
    hornGain.gain.value=0;hornGain.gain.setTargetAtTime(app.prefs.sfx*cfg.hornVolume*.00095,ac.currentTime,.015);
    for(const hz of [392,493.88]){
      const v=ac.createOscillator();v.type='triangle';v.frequency.value=hz;
      v.connect(hornGain);v.start();voices.push(v);
    }
  }
  function clear(){
    active.clear();padHeld.clear();horn(false);app.state.flashBeam=false;app.state.flashUntil=0;
  }
  function key(event){
    const id=keys.get(event.code);
    if(!id){
      if(event.code==='Escape')fire('pause');
      return;
    }
    event.preventDefault();
    if(event.repeat)return;
    app.audio.start();
    if(held.has(id)){active.add(event.code);if(id==='horn')horn(true)}
    else fire(id);
  }
  function pad(p,input){
    if(dialog.open){dialog.poll(p);return}
    if(app.menu.page)return;
    for(const [id] of actions){
      const code=cfg.pad[id],v=padValue(p,code,cfg.wheel===p.id?cfg.rest:null);
      if(!code)continue;
      const down=v>.55,was=input.pressed[code];
      input.pressed[code]=down;
      if(held.has(id)){
        const amount=code[0]==='a'?axis(v,cfg.deadzone,cfg.response):v;
        if(amount>.001)padHeld.set(id,amount);
      }else if(down&&!was){
        input.controller=true;app.audio.start();fire(id);
        if(app.menu.page)break;
      }
    }
    if(padHeld.size){input.controller=true;if(!app.audio.ac)app.audio.start()}
  }
  function apply(e){
    const s=app.state;
    if(app.menu.page||document.hidden||dialog.open){clear();hud.hidden=true;return}
    const amount=id=>{
      if(active.has(cfg.key[id])||(active.has(arrowFor[id])&&keys.get(arrowFor[id])===id))return 1;
      return padHeld.get(id)||0;
    };
    e.turn+=(amount('right')-amount('left'))*cfg.sensitivity/100;
    if(s.tour)s.tour.clutch=amount('clutch');
    e.look+=(amount('lookRight')-amount('lookLeft'))*cfg.lookSpeed/100*(cfg.invert?-1:1);
    for(const id of ['throttle','brake','back','hand'])e[id]=Math.max(e[id],amount(id));
    horn(amount('horn')>.3);
    const flash=amount('flash')>.3;
    if(flash)s.flashUntil=performance.now()+220;
    if(s.flashBeam!==flash){s.flashBeam=flash;app.invalidate()}
    if(cfg.cancel&&Math.abs(indicator)===1&&Math.abs(s.vel)>2){
      if(s.angle*indicator>.42)turned=true;
      if(turned&&Math.abs(s.angle)<.12)signal(0);
    }
    // Real time, because the driving clock stands still until the car sets off.
    const blink=indicator!==0&&((performance.now()-blinkStart)*cfg.blink/6e4)%1<.55;
    s.blinkOn=blink;
    arrowsHud.hidden=!indicator||!!app.menu.page||app.hideHud||app.prefs.camera!==4;
    if(blink!==lastBlink){
      if(indicator&&cfg.click)app.audio.cue('tap');
      lastBlink=blink;app.invalidate();
      hazardButton.classList.toggle('lit',blink&&indicator===2);
      arrowsHud.children[0].classList.toggle('on',blink&&indicator!==1);
      arrowsHud.children[1].classList.toggle('on',blink&&indicator!==-1);
    }
    if(!hud.hidden)hud.hidden=true;
    if(hud.style.display!=='none')hud.style.display='none';
    if(hud.textContent)hud.textContent='';
  }
  const arrowFor=Object.fromEntries(Object.entries(arrows).map(([code,id])=>[id,code]));
  save();app.audio.musicPlay();
  const panel=driverDialog(app,cfg,save,toggleRadio,menu);
  settings=settingsDialog(app,menu);
  // Only one of the two is ever open.
  dialog={get open(){return panel.open||settings.open},show:panel.show,poll:p=>(settings.open?settings:panel).poll(p)};
  addEventListener('blur',clear);
  return {key,pad,apply,clear,fire,dialog,settings,
    get mouseLook(){return cfg.lookSpeed/100*(cfg.invert?-1:1)},release:code=>active.delete(code),begin:()=>padHeld.clear()};
}

const buttonNames=['A / Cross','B / Circle','X / Square','Y / Triangle','LB / L1','RB / R1','LT / L2','RT / R2','View / Share','Menu / Options','L3','R3','D-pad up','D-pad down','D-pad left','D-pad right'];
function label(code,device){
  if(!code)return 'Unbound';
  if(device==='key')return code.replace(/^Key|^Digit/,'').replace('ShiftLeft','Left Shift');
  if(code[0]==='b')return buttonNames[+code.slice(1)]||'Button '+code.slice(1);
  return (['LS horizontal','LS vertical','RS horizontal','RS vertical'][+code.slice(1,-1)]||'Axis '+code.slice(1,-1))+' '+code.slice(-1);
}
// Moves through an open panel with the arrow keys or a gamepad.
function steer(root,code,tabs,tab,close){
  const focusables=[...root.querySelectorAll('button:not(:disabled),input')],current=document.activeElement,i=focusables.indexOf(current);
  if(code==='Escape'){close();return}
  if(code==='ArrowUp'||code==='ArrowDown'){
    focusables[(i+(code==='ArrowUp'?-1:1)+focusables.length)%focusables.length].focus();return;
  }
  if(code==='ArrowLeft'||code==='ArrowRight'){
    const d=code==='ArrowLeft'?-1:1;
    if(current?.type==='range'){current.stepUp(d);current.oninput();current.onchange?.()}
    else tabs[(tab+d+tabs.length)%tabs.length].click();
  }
  if(code==='Enter'||code==='Space')current?.click();
}
const padKeys={b0:'Enter',b1:'Escape',b9:'Escape',b4:'ArrowLeft',b5:'ArrowRight',b12:'ArrowUp',b13:'ArrowDown',b14:'ArrowLeft',b15:'ArrowRight','a1-':'ArrowUp','a1+':'ArrowDown'};
// The control for one of the game's main settings. The menu makes the change.
function prefControl(app,menu,id,title,changed){
  const p=app.prefs;
  if(id==='sfx'||id==='music'){
    const box=document.createElement('div'),input=document.createElement('input'),out=document.createElement('output');
    Object.assign(input,{type:'range',min:0,max:100,step:1});input.setAttribute('aria-label',title);
    box.refresh=()=>{input.value=Math.round(100*p[id]);out.textContent=input.value+'%'};
    input.oninput=()=>{p[id]=input.value/100;p.muted=false;out.textContent=input.value+'%';app.audio.apply();changed(box)};
    input.onchange=()=>{app.hud.updatePrefs(p);app.save()};
    box.append(input,out);box.refresh();return box;
  }
  const b=document.createElement('button'),named=menu.values[id];
  b.refresh=()=>{
    const why=menu.blocked(app,id),on=id==='muted'?!p.muted:id==='fullscreen'?!!document.fullscreenElement:!!p[id];
    b.disabled=!!why;
    b.textContent=why||(named?named[p[id]]:id==='imperial'?(p.imperial?'mph':'km/h'):id==='leftPedals'?(p.leftPedals?'Left':'Right'):on?'On':'Off');
    if(!named&&id!=='imperial'&&id!=='leftPedals')b.setAttribute('aria-pressed',on);
  };
  b.onclick=async()=>{await app.menu.act('set-'+id,1);changed()};
  b.refresh();return b;
}
function settingsDialog(app,menu){
  const root=document.createElement('dialog');
  root.id='settingsPanel';root.setAttribute('aria-label','Settings');
  root.innerHTML=`<header><div><small>VYRO &nbsp; / &nbsp; AFTER HOURS</small><h2>Settings</h2></div><button class="panelDone">Done</button></header>
  <nav>${menu.groups.map(([name])=>'<button>'+name+'</button>').join('')}</nav>
  <div class="driverRows"></div><footer><span role="status"></span></footer>`;
  document.body.append(root);
  const tabs=[...root.querySelectorAll('nav button')],rows=root.querySelector('.driverRows'),status=root.querySelector('footer span');
  const rest='Changes save automatically on this device.';
  let tab=0,controls=[],previous=new Set(),release=true;
  const refresh=except=>controls.forEach(c=>c!==except&&c.refresh());
  function close(){root.close();app.clearInput();app.menu.build()}
  function row(title,control,help){
    const box=document.createElement('label'),name=document.createElement('span');
    name.textContent=title;box.append(name,control);rows.append(box);
    box.onpointerenter=()=>{status.textContent=help};
    box.addEventListener('focusin',()=>{status.textContent=help});
  }
  function redraw(){
    tabs.forEach((b,i)=>b.setAttribute('aria-pressed',i===tab));
    rows.replaceChildren();rows.scrollTop=0;controls=[];status.textContent=rest;
    for(const [id,title,help] of menu.groups[tab][1]){
      const control=prefControl(app,menu,id,title,refresh);
      controls.push(control);row(title,control,help);
    }
    if(menu.groups[tab][0]==='View'){
      const open=document.createElement('button');open.textContent='Open';
      open.onclick=()=>{close();app.menu.act('tour')};
      row('Immersion, garage & world',open,'Seasons, refuelling, photo spots and other extras.');
    }
  }
  tabs.forEach((b,i)=>b.onclick=()=>{tab=i;redraw();b.focus()});
  rows.onpointerleave=()=>{status.textContent=rest};
  addEventListener('keydown',e=>{
    if(!root.open)return;
    e.stopImmediatePropagation();
    if(e.code==='Tab')return;
    e.preventDefault();
    if(!e.repeat||e.code.startsWith('Arrow'))steer(root,e.code,tabs,tab,close);
  },true);
  document.addEventListener('fullscreenchange',()=>{if(root.open)refresh()});
  root.oncancel=e=>{e.preventDefault();close()};
  root.querySelector('.panelDone').onclick=close;
  return {
    get open(){return root.open},
    show(){app.clearInput();release=true;redraw();root.showModal();tabs[tab].focus()},
    poll(p){
      const down=new Set();
      p.buttons.forEach((b,i)=>{if(b.value>.6)down.add('b'+i)});
      p.axes.forEach((v,i)=>{if(Math.abs(v)>.7)down.add('a'+i+(v<0?'-':'+'))});
      if(!down.size)release=false;
      const code=[...down].find(k=>!previous.has(k));previous=down;
      if(code&&!release)steer(root,padKeys[code],tabs,tab,close);
    }
  };
}
function driverDialog(app,cfg,save,toggleRadio,menu){
  const root=document.createElement('dialog');
  root.id='driverPanel';root.setAttribute('aria-label','Driver settings');
  root.innerHTML=`<header><div><small>VYRO &nbsp; / &nbsp; AFTER HOURS</small><h2>Driver settings</h2></div><button id="driverDone" class="panelDone">Done</button></header>
  <nav><button>Driving</button><button>Keyboard</button><button>Controller</button><button>Feedback</button></nav>
  <div class="driverRows"></div><footer><span role="status"></span><button id="driverReset">Reset tab</button></footer>`;
  document.body.append(root);
  const tabs=[...root.querySelectorAll('nav button')],rows=root.querySelector('.driverRows'),status=root.querySelector('footer span');
  let tab=0,capture=null,previous=new Set(),release=true;
  const options=[
    [['assist','Handling','menu'],['gearbox','Transmission','menu'],['traffic','Road traffic','menu'],['cinematic','Crash camera','menu'],
     ['traction','Traction control'],['tractionPower','Traction intervention',10,100,5],['abs','Anti-lock brakes'],['limiter','Speed limiter'],['limit','Speed limit (km/h)',30,320,5],['lights','Headlight mode',modes],
     ['radio','Radio'],['cancel','Auto-cancel indicators'],['click','Indicator sound'],['blink','Flashes per minute',60,120,5],
     ['overlay','Driver status display'],['hornVolume','Horn volume',0,100,5]],
    [],[],
    [['vibration','Controller vibration'],['rumble','Vibration strength',0,100,5],
     ['deadzone','Stick dead zone',0,35,1],['response','Stick response curve',60,200,5],
     ['sensitivity','Steering sensitivity',40,150,5],['lookSpeed','Look sensitivity',40,150,5],['invert','Reverse horizontal look']]
  ];
  function cancel(){capture=null;status.textContent='';release=true}
  function close(){cancel();root.close();app.clearInput();app.menu.build()}
  function row(title,control){
    const box=document.createElement('label'),name=document.createElement('span');
    name.textContent=title;box.append(name,control);rows.append(box);
  }
  function button(text,click){
    const b=document.createElement('button');b.textContent=text;b.onclick=click;return b;
  }
  function redraw(){
    cancel();tabs.forEach((b,i)=>b.setAttribute('aria-pressed',i===tab));
    rows.replaceChildren();rows.scrollTop=0;
    if(tab===1||tab===2){
      const device=tab===1?'key':'pad';
      status.textContent='Select a binding to change it. Used inputs swap actions.';
      for(const [id,title] of actions){
        const b=button(label(cfg[device][id],device),()=>{
          if(capture)capture.button.textContent=label(cfg[capture.device][capture.id],capture.device);
          capture={device,id,button:b};release=true;b.textContent='Listening…';
          status.textContent=(device==='pad'?'Press a button or move a stick.':'Press a key.')+' Esc cancels. Delete clears.';
        });
        b.setAttribute('aria-label',title+' binding');row(title,b);
      }
      return;
    }
    status.textContent=tab===3?'Higher curves soften steering near the centre.':'Changes save automatically on this device.';
    for(const [id,title,min,max,step] of options[tab]){
      const store=id==='vibration'?app.prefs:cfg;
      let control;
      if(min==='menu'){
        control=prefControl(app,menu,id,title,()=>control.refresh());
      }else if(typeof min==='number'){
        control=document.createElement('div');
        const input=document.createElement('input'),out=document.createElement('output');
        Object.assign(input,{type:'range',min,max,step,value:cfg[id]});
        input.setAttribute('aria-label',title);
        const update=()=>{cfg[id]=+input.value;out.textContent=input.value+(id==='blink'||id==='limit'?'':'%')};
        input.oninput=()=>{update();save()};update();control.append(input,out);
      }else{
        const display=()=>Array.isArray(min)?min[store[id]]:store[id]?'On':'Off';
        control=button(display(),()=>{
          if(id==='radio')toggleRadio(!cfg.radio);
          else store[id]=Array.isArray(min)?(store[id]+1)%min.length:!store[id];
          control.textContent=display();control.setAttribute('aria-pressed',!!store[id]);
          if(id==='vibration')app.save();
          save();
        });
        control.setAttribute('aria-pressed',!!store[id]);
      }
      row(title,control);
    }
    if(tab===3)row('Wheel centred · pedals released',button('Calibrate',()=>{
      const pad=app.input.pad;
      if(!pad){status.textContent='Connect your wheel and press a button first.';return}
      cfg.rest=Array.from(pad.axes);cfg.wheel=pad.id;save();
      status.textContent='Rest positions saved. Bind steering, pedals and clutch under Controller.';
    }));
    if(tab===3)row('Dual rumble',button('Test vibration',async()=>{
      const motor=app.input.pad?.vibrationActuator;
      if(!motor?.playEffect){status.textContent='Connect a vibration-capable gamepad and press a button.';return}
      try{
        await motor.playEffect('dual-rumble',{duration:350,startDelay:0,strongMagnitude:cfg.rumble/100,weakMagnitude:cfg.rumble/150});
        status.textContent='Test pulse sent.';
      }catch{status.textContent='Vibration unavailable on this gamepad.'}
    }));
  }
  function assign(value){
    const {device,id}=capture;
    bind(cfg[device],id,value);save();redraw();
    const target=rows.querySelectorAll('button')[actions.findIndex(a=>a[0]===id)];
    target.focus();status.textContent='Saved · '+target.textContent;
  }
  const navigate=code=>steer(root,code,tabs,tab,close);
  addEventListener('keydown',e=>{
    if(!root.open)return;
    e.stopImmediatePropagation();
    if(e.code==='Tab'&&!capture)return;
    e.preventDefault();
    if(capture){
      if(e.repeat)return;
      if(e.code==='Escape'){redraw();return}
      if(e.code==='Delete'||e.code==='Backspace'){assign('');return}
      if(capture.device==='key'&&!e.metaKey&&!e.ctrlKey&&!e.altKey)assign(e.code);
    }else if(!e.repeat||e.code.startsWith('Arrow'))navigate(e.code);
  },true);
  root.oncancel=e=>{e.preventDefault();capture?redraw():close()};
  root.querySelector('#driverDone').onclick=close;
  root.querySelector('#driverReset').onclick=()=>{
    if(tab===3){delete cfg.wheel;delete cfg.rest}
    if(tab===1||tab===2){const k=tab===1?'key':'pad';cfg[k]=defaultMap(k)}
    else for(const [id,,kind] of options[tab]){
      if(kind==='menu')continue;
      if(id==='radio')toggleRadio(true);
      else if(id==='vibration'){app.prefs.vibration=true;app.save()}
      else cfg[id]=defaults[id];
    }
    save();redraw();
  };
  tabs.forEach((b,i)=>b.onclick=()=>{tab=i;redraw();b.focus()});
  return {
    get open(){return root.open},
    show(){app.clearInput();redraw();root.showModal();tabs[tab].focus()},
    poll(p){
      const down=new Set();
      p.buttons.forEach((b,i)=>{if(b.value>.6)down.add('b'+i)});
      p.axes.forEach((v,i)=>{
        const code='a'+i+(v<(cfg.wheel===p.id?cfg.rest?.[i]||0:0)?'-':'+');
        if(padValue(p,code,cfg.wheel===p.id?cfg.rest:null)>.7)down.add(code);
      });
      if(!down.size)release=false;
      const code=[...down].find(k=>!previous.has(k));previous=down;
      if(!code||release)return;
      if(capture){if(capture.device==='pad')assign(code);else if(code==='b1')redraw();return}
      navigate(padKeys[code]);
    }
  };
}
