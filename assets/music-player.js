// The music player at the bottom centre of the driving screen, drawn like the
// route panel at the top left: a small caption with a hairline that fills with
// gold as the track plays, and the title under it between two chevrons.
const chevron=d=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="square" stroke-linejoin="miter" aria-hidden="true"><path d="'+d+'"/></svg>';

// The track `step` places along, going round at either end.
export const stepTrack=(track,step,count)=>((track+step)%count+count)%count;

export function installPlayer(app,tracks){
  const {root}=app.hud,box=document.createElement("div");
  box.className="musicPlayer";
  box.setAttribute("role","group");box.setAttribute("aria-label","Music");
  box.innerHTML='<div class="musicHead"><span class="musicBars" aria-hidden="true"><i></i><i></i><i></i><i></i></span><span class="musicState">Now playing</span><span class="musicRule"><i></i></span><span class="musicCount"></span></div>'
    +'<button type="button" aria-label="Previous track" title="Previous track">'+chevron("M15.5 4.5 8 12l7.5 7.5")+'</button>'
    +'<b role="status"><span></span></b>'
    +'<button type="button" aria-label="Next track" title="Next track · N">'+chevron("M8.5 4.5 16 12l-7.5 7.5")+'</button>';
  root.append(box);
  const get=s=>box.querySelector(s),title=get("b span"),bar=get(".musicRule i"),state=get(".musicState"),count=get(".musicCount"),[back,next]=box.querySelectorAll("button");
  let shown=-1;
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
    const {prefs,audio}=app,off=prefs.muted||!prefs.music,i=prefs.track;
    if(i!==shown){
      // The new title comes in from the side it was fetched from.
      const from=shown<0?0:stepTrack(i,-shown,tracks.length)===1?1:-1;
      title.textContent=tracks[i]??"";count.textContent=i+1+" / "+tracks.length;shown=i;
      if(from&&!matchMedia("(prefers-reduced-motion: reduce)").matches)title.animate?.([{opacity:0,transform:"translateX("+from*18+"px)"},{opacity:1,transform:"none"}],{duration:240,easing:"cubic-bezier(.23,1,.32,1)"});
    }
    const word=off?"Sound off":"Now playing";
    if(state.textContent!==word)state.textContent=word;
    box.classList.toggle("silent",off);
    const el=audio.music,part=el&&el.duration>0?el.currentTime/el.duration:0;
    bar.style.transform="scaleX("+part.toFixed(4)+")";
  }
  setInterval(()=>{if(!root.hidden&&!document.hidden)sync()},500);
  sync();
  return {box,change,sync};
}
