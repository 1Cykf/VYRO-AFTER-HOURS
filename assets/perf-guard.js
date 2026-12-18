// Keeps driving smooth on GPUs that cannot hold the chosen Quality setting.
//
// Adaptive resolution already lowers the render scale, but only down to a
// floor. Heavier profiles (High, X-High, Ultra) also add reflections, shadows
// and scenery that do not shrink with resolution, so on a large Retina screen
// the GPU can stay overloaded: frames stutter, and the browser may reset the
// graphics context, which shows as glitches or black frames.
//
// When adaptive resolution is on and the game is still slow at the resolution
// floor, this steps the Quality setting down one level and says so.

const LABELS=["Auto","Low","Medium","High","X-High","Ultra"];
const NEXT={5:4,4:3,3:2,2:1,0:2};    // Auto steps down gracefully to Medium first
const WINDOW=3600,COOLDOWN=9000;

export function installPerfGuard(app){
  let frames=[],total=0,last=0,quietUntil=performance.now()+COOLDOWN;
  function frame(now){
    requestAnimationFrame(frame);
    const dt=last?now-last:0;last=now;
    const s=app.state;
    const driving=app.ready&&!app.lost&&!app.saving&&!document.hidden&&!app.menu.page&&!app.district&&!app.still&&s.started&&!s.parked;
    if(!driving||dt<=0||dt>160){frames.length=0;total=0;return}
    frames.push(dt);
    total+=dt;
    if(total<WINDOW)return;
    total=0;
    if(now<quietUntil||!app.prefs.dynamic){frames.length=0;return}
    const sorted=[...frames].sort((a,b)=>a-b);
    const median=sorted[sorted.length>>1];
    const target=1000/(app.effectiveRate?.()||app.plan?.rate||60);
    const slow=frames.filter(f=>f>Math.max(target*2.1,36)).length/frames.length;
    frames.length=0;
    const struggling=median>Math.max(target*1.35,22)||slow>.18;
    const atFloor=!app.plan||app.autoScale<=app.plan.floor+.02;
    const next=NEXT[app.prefs.quality];
    if(!struggling||!atFloor||next==null)return;
    app.prefs.quality=next;
    app.applyPrefs();
    app.hud.toast?.("Graphics set to "+LABELS[next]+" for smoother driving");
    quietUntil=now+COOLDOWN;
  }
  requestAnimationFrame(frame);
}
