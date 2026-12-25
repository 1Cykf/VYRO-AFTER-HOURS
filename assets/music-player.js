// The music player at the bottom centre of the driving screen: the current
// track with a button on either side to change it.
const arrow=d=>'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+d+'"/></svg>';

// The track `step` places along, going round at either end.
export const stepTrack=(track,step,count)=>((track+step)%count+count)%count;

export function installPlayer(app,tracks){
  const {root}=app.hud,box=document.createElement("div");
  box.className="musicPlayer";
  box.setAttribute("role","group");box.setAttribute("aria-label","Music");
  box.innerHTML='<button type="button" aria-label="Previous track" title="Previous track">'+arrow("M15 5l-7 7 7 7")+'</button>'
    +'<span class="musicTitle" role="status"><b></b><i><em></em></i></span>'
    +'<button type="button" aria-label="Next track" title="Next track · N">'+arrow("M9 5l7 7-7 7")+'</button>';
  root.append(box);
  const title=box.querySelector("b"),bar=box.querySelector("em"),[back,next]=box.querySelectorAll("button");
  const change=step=>{
    const {prefs,audio}=app;
    // Choosing a track means wanting to hear it.
    prefs.muted=false;
    if(!prefs.music)prefs.music=.38;
    audio.switchTrack(stepTrack(prefs.track,step,tracks.length));
    app.applyPrefs();sync();
  };
  // Keep the keyboard on the car after a click.
  for(const [b,step] of [[back,-1],[next,1]])b.addEventListener("click",e=>{e.stopPropagation();b.blur();change(step)});
  function sync(){
    const {prefs,audio}=app,name=tracks[prefs.track]??"",off=prefs.muted||!prefs.music;
    if(title.textContent!==name)title.textContent=name;
    box.classList.toggle("silent",off);
    title.title=off?name+" (sound is off)":name;
    const el=audio.music,part=el&&el.duration>0?el.currentTime/el.duration:0;
    bar.style.transform="scaleX("+part.toFixed(4)+")";
  }
  setInterval(()=>{if(!root.hidden&&!document.hidden)sync()},500);
  sync();
  return {box,change,sync};
}
