// Quick weather switch shown at the top of the driving screen.
// Values match the Weather setting: 0 Changing, 1 After rain, 2 Rain, 3 Clear.
const OPTIONS=[["Clear",3],["Changing",0],["After rain",1],["Rain",2]];

export function installWeather(app){
  const bar=document.createElement("div");
  bar.className="weatherBar";
  bar.setAttribute("role","group");
  bar.setAttribute("aria-label","Weather");
  bar.hidden=true;
  const buttons=OPTIONS.map(([label,value])=>{
    const b=document.createElement("button");
    b.type="button";
    b.textContent=label;
    b.onclick=()=>{
      b.blur();
      if(app.state.pair){app.hud.toast?.("In a private drive the host sets the weather");return}
      if(app.prefs.weather===value)return;
      app.prefs.weather=value;
      app.applyPrefs();
      sync();
    };
    bar.append(b);
    return [b,value];
  });
  document.body.append(bar);

  function sync(){
    const current=(app.state.pair&&app.duo?.setup||app.prefs).weather;
    for(const [b,value] of buttons){
      const on=value===current;
      b.classList.toggle("on",on);
      b.setAttribute("aria-pressed",on);
      b.disabled=!!app.state.pair;
    }
  }
  setInterval(()=>{
    bar.hidden=!app.ready||!!app.menu.page||!!app.district||!!app.hideHud||app.hud.root.hidden||app.hud.root.classList.contains("walking");
    if(!bar.hidden)sync();
  },250);
  sync();
}
