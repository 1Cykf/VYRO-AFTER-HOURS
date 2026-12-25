// The garage screen: car details and Restore original at the top left, colours and customisation on
// the right, and every car in a strip along the bottom.
import {carClasses,classCars,classOf} from './car-classes.js?v=2';
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

// cars: every [{id,name}] in strip order; carClass picks which ones show. options: finished option rows, Colour first.
export function garageMarkup({maker,car,stats,paints,paint,cars,carClass='all',current,options,reset='',check}){
  const shown=classCars(cars.map(c=>c.id),carClass);
  const tab=(key,label,count)=>`<button data-action="class-${key}" aria-pressed="${key===carClass}">${esc(label)}<small>${count}</small></button>`;
  const swatches=paints.map(([name,color],i)=>
    `<button data-action="paint-${i}" aria-label="${name}" aria-pressed="${i===paint}" title="${name}" class="swatch ${i===paint?'on':''}" style="--color:${color}"></button>`).join('');
  return {
    info:`<div class="stack"><div class="garageMaker">${esc(maker)} · ${esc(car.year)}${classOf(current)?` · ${esc(classOf(current)[1])}`:''}</div><div class="subhead">${esc(car.name)}</div><div class="detail">${esc(car.type)}</div>${stats}<div class="garageReset">${reset}</div></div>`,
    side:`<section class="garageSide" aria-label="Customise">${options[0]}<div class="swatches">${swatches}</div>${options.slice(1).join('')}</section>`,
    tabs:`<div class="garageTabs" role="group" aria-label="Car categories">${tab('all','All',cars.length)}${carClasses.map(([key,label,ids])=>tab(key,label,ids.length)).join('')}</div>`,
    strip:`<nav class="garageStrip" data-class="${carClass}" aria-label="Cars">${cars.filter(c=>shown.includes(c.id)).map(({id,name})=>
      `<button class="row carCard" data-action="car-${id}"${id===current?' aria-current="true"':''}><img src="./plates/garage/${id}.webp?v=17" width="360" height="180" alt="" loading="lazy" decoding="sync" draggable="false"><span>${esc(name)}</span><span class="end">${id===current?check:''}</span></button>`).join('')}</nav>`,
  };
}

// Where up and down lead: between the strip and the options, or along the options.
// Items hold every car first, then the options. Returns -1 for any other key.
export function garageStep(index,code,carCount,total,current){
  const step={ArrowUp:-1,KeyW:-1,ArrowDown:1,KeyS:1}[code];
  if(!step)return -1;
  if(index<carCount)return step>0?carCount:total-1;
  const next=index+step;
  return next<carCount||next>=total?current:next;
}

function bindStripDrag(s){
  if(!s||s.dataset?.dragBound||typeof s.addEventListener!=='function')return;
  s.dataset.dragBound='1';
  let down=false,moved=false,startX=0,startScroll=0,pid=0,suppress=false,lastX=0,lastT=0,vel=0,raf=0;
  const stop=()=>{if(raf){cancelAnimationFrame(raf);raf=0}};
  s.addEventListener('pointerdown',e=>{
    if(e.pointerType==='touch'||e.button!==0)return;
    stop();
    down=true;moved=false;startX=lastX=e.clientX;lastT=performance.now();vel=0;startScroll=s.scrollLeft;pid=e.pointerId;
  });
  s.addEventListener('pointermove',e=>{
    if(!down)return;
    const now=performance.now(),dx=e.clientX-startX,dt=Math.max(1,now-lastT);
    if(!moved&&Math.abs(dx)>6){moved=true;s.classList.add('dragging');s.setPointerCapture?.(pid)}
    if(moved){
      s.scrollLeft=startScroll-dx;
      const inst=(lastX-e.clientX)/dt;
      vel=vel*0.55+inst*0.45;
    }
    lastX=e.clientX;lastT=now;
  });
  const end=()=>{
    if(!down)return;
    down=false;
    if(moved){
      s.classList.remove('dragging');
      try{s.releasePointerCapture?.(pid)}catch{}
      suppress=true;
      setTimeout(()=>{suppress=false},0);
      if(performance.now()-lastT<90&&Math.abs(vel)>0.12){
        let prev=performance.now();
        const glide=now=>{
          const dt=Math.min(32,now-prev);prev=now;
          const before=s.scrollLeft;
          s.scrollLeft+=vel*dt;
          vel*=Math.pow(0.92,dt/16);
          if(Math.abs(vel)<0.03||s.scrollLeft===before){raf=0;return}
          raf=requestAnimationFrame(glide);
        };
        raf=requestAnimationFrame(glide);
      }
    }
  };
  s.addEventListener('pointerup',end);
  s.addEventListener('pointercancel',end);
  s.addEventListener('click',e=>{if(suppress){e.preventDefault();e.stopPropagation()}},true);
  s.addEventListener('wheel',e=>{
    stop();
    if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){s.scrollLeft+=e.deltaY;e.preventDefault()}
  },{passive:false});
}

// The menu redraws after each change; keep both lists where the player left them.
export function keepScroll(root){
  const strip=root.querySelector('.garageStrip'),side=root.querySelector('.garageSide');
  const x=strip?.scrollLeft,shownClass=strip?.dataset.class,tabsX=root.querySelector('.garageTabs')?.scrollLeft,y=side?.scrollTop;
  return ()=>{
    const s=root.querySelector('.garageStrip'),d=root.querySelector('.garageSide');
    if(!s)return;
    const tabs=root.querySelector('.garageTabs'),tab=tabs?.querySelector('[aria-pressed=true]');
    if(tab){
      // Keep the row still unless the chosen category is out of view.
      const left=tab.offsetLeft-12,right=tab.offsetLeft+tab.offsetWidth+12-tabs.clientWidth;
      tabs.scrollLeft=Math.max(right,Math.min(left,tabsX||0));
    }
    // A new category starts at the car in use, or at its first car.
    if(x===undefined||shownClass!==s.dataset.class){
      const on=s.querySelector('[aria-current]');
      if(on)s.scrollLeft=on.offsetLeft-(s.clientWidth-on.offsetWidth)/2;
    }else s.scrollLeft=x;
    bindStripDrag(s);
    if(d&&y)d.scrollTop=y;
  };
}
