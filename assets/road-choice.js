// On autopilot the player still picks the road. Ahead of each side road time slows
// down, both roads are offered with one already picked, and 3-2-1 later the choice
// is locked and the autopilot takes it.
import {gates,offset,nearestOpen,forksOpen,torii} from "./branches.js?v=13";
import {valley} from "./valley.js";

const COUNT=3,BEAT=1.05,LOCKED=1.3,SLOW=.16;
const RAMP=38;  // m/s the bend on to a side road can be taken at
const {max,min,abs,hypot,atan,sin}=Math;

const slopeAt=(d,cut)=>(offset(d+.5,cut)-offset(d-.5,cut));
// The side road the autopilot is to take, or null once it is on it or past it.
export function turnoff(car){
  const cut=car.turnoff;
  if(!cut)return null;
  if(!car.autopilot||valley.road||valley.city||car.d>cut[1]||car.d<cut[0]-1600)return car.turnoff=null;
  return {start:cut[0],offset:d=>offset(d,cut),slip:d=>sin(atan(slopeAt(d,cut))),
    // How much tighter than the main road it bends as it leaves.
    bend:d=>{
      const x=d-cut[0];
      return x<0||x>torii.ease?0:torii.slope/torii.ease/hypot(1,slopeAt(d,cut))**3;
    }};
}
const braking=v=>max(0,v*v-RAMP*RAMP)/13;
// The side road to ask about now: near enough to matter, with room left to brake.
export function upcoming(car){
  if(!car.autopilot||car.mode!=="drive"||car.pair||car.wrecked||car.finished||car.parked)return null;
  if(valley.road||valley.city||!car.run?.gates)return null;
  const cut=gates.find(([a])=>car.d<a);
  if(!cut||car.asked===cut||!nearestOpen(car)&&cut[0]-car.d<900)return null;
  const probe={d:cut[0]+1,run:car.run},left=cut[0]-car.d,need=braking(car.vel)+30;
  if(!forksOpen(probe))return null;
  return left>need&&left<need+car.vel*1.3+45?cut:null;
}
// Start, step and settle one choice. `elapsed` is in real seconds.
export function createChoice(car){
  let cut=null,side=false,clock=0,locked=false;
  const api={
    get open(){return !!cut},get locked(){return locked},get side(){return side},get cut(){return cut},
    get count(){return locked?0:max(1,COUNT-Math.floor(clock/BEAT))},
    get left(){return locked?0:1-min(1,clock/(COUNT*BEAT))},
    pick(right){if(!cut||locked||side===right)return false;side=right;return true},
    lock(){
      if(!cut||locked)return false;
      locked=true;clock=0;car.turnoff=side?cut:null;car.nextPlan=0;
      return true;
    },
    cancel(){cut=null;locked=false;car.slowmo=1},
    // Returns "ask", "tick", "lock" or "done" when something has just happened.
    step(elapsed){
      if(!cut){
        // Forget the last question once the car is well past it, or back before it.
        if(car.asked&&(car.d>car.asked[1]||car.d<car.asked[0]-1700))car.asked=null;
        car.slowmo=min(1,(car.slowmo||1)+elapsed*2);
        const next=upcoming(car);
        if(!next)return null;
        cut=car.asked=next;side=false;clock=0;locked=false;
        return "ask";
      }
      if(!car.autopilot||car.wrecked||car.mode!=="drive"){api.cancel();return "done"}
      const before=api.count;clock+=elapsed;
      const goal=locked?1:SLOW;
      car.slowmo=(car.slowmo||1)+(goal-(car.slowmo||1))*(1-Math.exp(-elapsed*(locked?3.2:7)));
      if(locked){if(clock>LOCKED){api.cancel();return "done"}return null}
      if(clock>=COUNT*BEAT){api.lock();return "lock"}
      return api.count!==before?"tick":null;
    }
  };
  return api;
}

const arrow=right=>`<svg viewBox="0 0 48 48" aria-hidden="true"><path d="${right
  ?"M15 42V29c0-7 5-11 12-11h11M29 8l10 10-10 10":"M24 42V8M13 19 24 8l11 11"}"/></svg>`;

export function installRoadChoice(app){
  const car=app.state,choice=createChoice(car);
  const root=document.createElement("section");
  root.id="roadChoice";root.hidden=true;root.setAttribute("role","dialog");root.setAttribute("aria-label","Choose your road");
  root.innerHTML=`<p class="rcTitle" aria-live="polite"></p>
    <div class="rcRow"><button type="button" class="rcRoad" data-road="0">${arrow(false)}<span><b></b><small>Straight on</small></span></button>
    <div class="rcCount" role="timer"><svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="28"/><circle class="rcLeft" cx="32" cy="32" r="28" pathLength="1"/></svg><strong></strong></div>
    <button type="button" class="rcRoad" data-road="1">${arrow(true)}<span><b></b><small>Turn right</small></span></button></div>
    <p class="rcHint"><kbd>←</kbd><kbd>→</kbd> Choose <kbd>Enter</kbd> Lock in now</p>`;
  document.body.append(root);
  const title=root.querySelector(".rcTitle"),count=root.querySelector("strong"),ring=root.querySelector(".rcLeft");
  const cards=[...root.querySelectorAll(".rcRoad")];
  let last=0,signalled=false,stick=0,held=new Set();
  function show(){
    root.hidden=!choice.open||!!app.menu.page;
    if(!choice.open)return;
    root.classList.toggle("locked",choice.locked);
    cards[0].querySelector("b").textContent="Autumn Valley";
    cards[1].querySelector("b").textContent=choice.cut.name;
    cards.forEach((c,i)=>{c.setAttribute("aria-pressed",String(!!i===choice.side));c.disabled=choice.locked});
    const text=choice.locked?"Choice locked":"Junction ahead · choose your road";
    if(title.textContent!==text)title.textContent=text;
    count.textContent=choice.locked?"✓":choice.count;
  }
  function pick(right){if(choice.pick(right)){app.audio.cue("tap");show()}}
  function lock(){if(choice.lock())settled()}
  function settled(){
    app.audio.cue("confirm");show();
    if(choice.side&&car.signal!==1){app.driver?.fire("rightSignal");signalled=true}
  }
  cards.forEach((c,i)=>{
    c.addEventListener("pointerdown",e=>e.stopPropagation());
    c.addEventListener("click",()=>{if(!!i===choice.side)lock();else pick(!!i);c.blur()});
  });
  // While the question is up, left and right answer it instead of steering.
  addEventListener("keydown",e=>{
    if(!choice.open||app.menu.page||e.metaKey||e.ctrlKey||e.altKey)return;
    const way={ArrowLeft:0,KeyA:0,ArrowRight:1,KeyD:1}[e.code],enter=e.code==="Enter"||e.code==="Space";
    if(way===undefined&&!enter)return;
    e.preventDefault();e.stopImmediatePropagation();held.add(e.code);
    if(e.repeat)return;
    if(enter)lock();else pick(!!way);
  },true);
  // A key still held when the question closes must not turn the wheel.
  addEventListener("keyup",e=>held.delete(e.code),true);
  const pad=app.driver?.pad;
  if(pad)app.driver.pad=(p,input)=>{
    if(!choice.open||app.menu.page||app.driver.dialog.open)return pad(p,input);
    const down=k=>(p.buttons[k]?.value||0)>.55,x=p.axes[0]||0;
    const way=down(14)||x<-.5?-1:down(15)||x>.5?1:0,ok=down(0);
    if(way&&way!==stick)pick(way>0);
    if(ok&&!input.pressed.b0)lock();
    stick=way;input.pressed.b0=ok;
    for(const k of [14,15])input.pressed["b"+k]=down(k);
  };
  function frame(now){
    requestAnimationFrame(frame);
    const elapsed=min(.1,(now-last)/1000);last=now;
    if(document.hidden||app.menu.page){if(!root.hidden)root.hidden=true;return}
    const was=choice.open,what=choice.step(elapsed);
    if(what==="ask"||what==="tick")app.audio.cue("tap");
    if(what==="lock")settled();
    if(what==="done"||was!==choice.open||what||choice.open&&root.hidden)show();
    if(choice.open){ring.style.strokeDashoffset=String(1-choice.left);app.invalidate()}
    // Cancel our own indicator once the car is on the side road.
    if(signalled&&!car.turnoff){signalled=false;if(car.signal===1)app.driver.fire("rightSignal")}
  }
  requestAnimationFrame(frame);
  return choice;
}
