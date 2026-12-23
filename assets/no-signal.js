// The map while the car has no reception: on the way into the Sakura tunnel and
// inside it. `noSignal` in branches.js decides where that is.
import {noSignal} from "./branches.js?v=12";
const TAU=Math.PI*2,FADE=420;
const calm=typeof matchMedia==="function"?matchMedia("(prefers-reduced-motion:reduce)"):{matches:false};

// A phone mast symbol with a stroke through it.
function mast(c,x,y,s){
  c.save();c.translate(x,y);c.scale(s,s);c.lineCap="round";
  const bars=()=>{for(let i=0;i<4;i++){c.beginPath();c.moveTo(-10.5+i*7,9);c.lineTo(-10.5+i*7,5-i*5);c.stroke()}};
  c.lineWidth=4;c.strokeStyle="rgba(236,241,243,.42)";bars();
  c.beginPath();c.moveTo(-14,-12);c.lineTo(14,12);
  c.lineWidth=7;c.strokeStyle="#0b1016";c.stroke();
  c.lineWidth=2.8;c.strokeStyle="#ff6a4d";c.stroke();
  c.restore();
}
function label(c,x,y,size,tone="#f1f4f5"){
  c.textAlign="center";c.textBaseline="alphabetic";c.fillStyle=tone;
  c.font=`600 ${size}px Bahnschrift,"Segoe UI",Arial,sans-serif`;
  c.fillText("NO SIGNAL",x,y);
}
// Short bursts of static as the picture goes and comes back.
function crackle(c,w,h,amount){
  if(calm.matches||amount<=0)return;
  for(let i=0;i<26;i++){
    c.fillStyle=`rgba(226,236,240,${(Math.random()*.34*amount).toFixed(3)})`;
    c.fillRect(Math.random()*w*.8,Math.random()*h,w*(.08+Math.random()*.4),1+Math.random()*1.6);
  }
}

// Wraps the round map on the HUD.
export function signalMap(draw,canvas){
  const c=canvas.getContext("2d"),k=canvas.width/200,heard=canvas.getAttribute("aria-label");
  let lost=0,last=0,was=false;
  return(car,goal)=>{
    const now=performance.now(),gone=noSignal(car),step=now-last<250?(now-last)/FADE:1;  // no fade after a pause or restart
    last=now;
    lost=Math.max(0,Math.min(1,lost+(gone?step:-step)));
    if(gone!==was){was=gone;canvas.setAttribute("aria-label",gone?"Map, no signal":heard)}
    if(lost<1)draw(car,goal);
    if(!lost)return;
    c.save();c.setTransform(k,0,0,k,0,0);
    if(lost===1)c.clearRect(0,0,200,200);
    c.beginPath();c.arc(100,100,95.2,0,TAU);c.save();c.clip();
    c.fillStyle=`rgba(9,13,18,${.94*lost})`;c.fillRect(0,0,200,200);
    crackle(c,200,200,Math.sin(Math.PI*lost));
    c.globalAlpha=lost*lost;
    mast(c,100,82,1.35);label(c,100,131,17);
    c.restore();
    c.beginPath();c.arc(100,100,95.46,0,TAU);c.lineWidth=1.65;
    c.strokeStyle="rgba(255,255,255,.34)";c.stroke();
    c.restore();
  };
}
// The same message on the dashboard screen, which is 512 by 256.
export function signalScreen(c,car){
  if(!noSignal(car))return false;
  c.save();c.fillStyle="#090d12";c.fillRect(0,0,512,256);
  mast(c,256,96,2.1);label(c,256,182,34);
  c.restore();
  return true;
}
