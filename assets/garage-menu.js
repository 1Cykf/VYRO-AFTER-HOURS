// The garage screen: car details at the top left, colours and customisation on
// the right, and every car in a strip along the bottom.
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

// cars: [{id,name}] in strip order. options: finished option rows, Colour first.
export function garageMarkup({maker,car,stats,paints,paint,cars,current,options,check}){
  const swatches=paints.map(([name,color],i)=>
    `<button data-action="paint-${i}" aria-label="${name}" aria-pressed="${i===paint}" title="${name}" class="swatch ${i===paint?'on':''}" style="--color:${color}"></button>`).join('');
  return {
    info:`<div class="stack"><div class="garageMaker">${esc(maker)} · ${esc(car.year)}</div><div class="subhead">${esc(car.name)}</div><div class="detail">${esc(car.type)}</div>${stats}</div>`,
    side:`<section class="garageSide" aria-label="Customise">${options[0]}<div class="swatches">${swatches}</div>${options.slice(1).join('')}</section>`,
    strip:`<nav class="garageStrip" aria-label="Cars">${cars.map(({id,name})=>
      `<button class="row carCard" data-action="car-${id}"${id===current?' aria-current="true"':''}><img src="./plates/garage/${id}.webp?v=6" width="360" height="180" alt="" loading="lazy" decoding="sync" draggable="false"><span>${esc(name)}</span><span class="end">${id===current?check:''}</span></button>`).join('')}</nav>`,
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

// The menu redraws after each change; keep both lists where the player left them.
export function keepScroll(root){
  const strip=root.querySelector('.garageStrip'),side=root.querySelector('.garageSide');
  const x=strip?.scrollLeft,y=side?.scrollTop;
  return ()=>{
    const s=root.querySelector('.garageStrip'),d=root.querySelector('.garageSide');
    if(!s)return;
    if(x===undefined){
      const on=s.querySelector('[aria-current]');
      if(on)s.scrollLeft=on.offsetLeft-(s.clientWidth-on.offsetWidth)/2;
    }else s.scrollLeft=x;
    if(d&&y)d.scrollTop=y;
  };
}
