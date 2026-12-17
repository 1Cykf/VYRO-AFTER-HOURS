// Weather button in the top-right icon row (beside sound and pause).
// Values match the Weather setting: 0 Changing, 1 After rain, 2 Rain, 3 Clear.
const svg=d=>'<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+d+'</svg>';
const ICONS={
  3:svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2.2M12 19.8V22M2 12h2.2M19.8 12H22M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6M4.9 19.1l1.6-1.6M17.5 6.5l1.6-1.6"/>'),
  0:svg('<path d="M8 2.5V4M2.5 8H4M4.1 4.1l1.1 1.1M12.4 6.4A4.2 4.2 0 0 0 4.6 9.6"/><path d="M8.5 20h8.8a3.9 3.9 0 0 0 .4-7.8 5.4 5.4 0 0 0-10.4 1.5A3.2 3.2 0 0 0 8.5 20z"/>'),
  1:svg('<path d="M12 3.2s-5.6 6.1-5.6 10.1a5.6 5.6 0 0 0 11.2 0C17.6 9.3 12 3.2 12 3.2z"/><path d="M9.4 14.2a2.7 2.7 0 0 0 2.4 2.5"/>'),
  2:svg('<path d="M7.2 14.6h9.9a3.9 3.9 0 0 0 .4-7.8 5.4 5.4 0 0 0-10.4 1.5 3.2 3.2 0 0 0 .1 6.3z"/><path d="M8.5 17.6l-1.1 2.8M12.3 17.6l-1.1 2.8M16.1 17.6 15 20.4"/>'),
};
const OPTIONS=[["Clear",3],["Changing",0],["After rain",1],["Rain",2]];
const LABEL=Object.fromEntries(OPTIONS.map(([l,v])=>[v,l]));

export function installWeather(app){
  const quick=app.hud.root.querySelector(".quick");
  if(!quick)return;
  const button=document.createElement("button");
  button.type="button";
  button.className="weatherButton";
  button.setAttribute("aria-haspopup","true");
  button.setAttribute("aria-expanded","false");
  quick.insertBefore(button,quick.querySelector("#sound")||null);

  const menu=document.createElement("div");
  menu.className="weatherMenu";
  menu.setAttribute("role","menu");
  menu.hidden=true;
  const items=OPTIONS.map(([label,value])=>{
    const b=document.createElement("button");
    b.type="button";
    b.setAttribute("role","menuitemradio");
    b.innerHTML=ICONS[value]+"<span>"+label+"</span>";
    b.onclick=()=>{
      if(app.prefs.weather!==value){app.prefs.weather=value;app.applyPrefs()}
      close();sync();
    };
    menu.append(b);
    return [b,value];
  });
  document.body.append(menu);

  const current=()=>(app.state.pair&&app.duo?.setup||app.prefs).weather;
  let shown=-1;
  function sync(){
    const w=current();
    if(w!==shown){
      shown=w;
      button.innerHTML=ICONS[w]??ICONS[3];
      const tip="Weather: "+(LABEL[w]??"Clear");
      button.title=tip;button.setAttribute("aria-label",tip);
    }
    for(const [b,value] of items)b.setAttribute("aria-checked",value===w);
  }
  function open(){
    const r=button.getBoundingClientRect();
    menu.style.top=r.bottom+6+"px";
    menu.style.right=Math.max(6,innerWidth-r.right-4)+"px";
    menu.hidden=false;button.setAttribute("aria-expanded","true");
  }
  function close(){menu.hidden=true;button.setAttribute("aria-expanded","false")}

  button.addEventListener("click",e=>{
    e.stopPropagation();button.blur();
    if(app.state.pair){app.hud.toast?.("In a private drive the host sets the weather");return}
    menu.hidden?open():close();
  });
  addEventListener("pointerdown",e=>{if(!menu.hidden&&!menu.contains(e.target)&&!button.contains(e.target))close()},true);
  addEventListener("keydown",e=>{if(e.code==="Escape"&&!menu.hidden){e.stopPropagation();close()}},true);
  setInterval(()=>{
    if(!menu.hidden&&(app.menu.page||app.district||app.hud.root.hidden))close();
    sync();
  },250);
  sync();
}
