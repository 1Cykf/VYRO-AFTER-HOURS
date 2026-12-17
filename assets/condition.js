const wheels=["Front left","Front right","Rear left","Rear right"];
const health=loss=>Math.max(0,Math.min(100,Math.round(100*(1-(loss||0)))));

export function readings(car){
  const axle=car.ride?.wheels||[];
  const tyres=wheels.map((_,i)=>{
    const wheel=axle[i];
    return wheel?.burst||(car.ride?.burstMask&(1<<i))?"BURST":
      health(Math.max(car.tyreDamage?.[i]||0,1-(wheel?.pressure??1)));
  });
  const temp=Math.round(Math.max(0,...axle.map(w=>w.rotorC||0)));
  return {tyres,temp,engine:health(car.engineDamage),body:health(car.bodyWear),
    alignment:Math.round(Math.atan(Math.abs(car.alignment||0))*1800/Math.PI)/10,
    brakes:health(Math.max(car.ride?.frontFade||0,car.ride?.rearFade||0))};
}

function wheel(name,i){
  const left=i%2===0,front=i<2,x=left?71:129,y=front?36:120;
  return `<g class="wheel" transform="translate(${x} ${y})">
    <title>${name} tyre</title>
    <path d="M${left?-6:6} 0h${left?-16:16}" stroke="currentColor" stroke-opacity=".65"/>
    <rect x="-5.8" y="-14" width="11.6" height="28" rx="3.6" fill="currentColor" stroke="#0d1a20" stroke-width="1.5"/>
    <path d="M-2 -11v22M2 -11v22" stroke="#14222b" opacity=".3" stroke-dasharray="3 1"/>
    <rect class="disc" x="${left?7:-10}" y="-8" width="3" height="16" rx="1.5"/>
    <text x="${left?-44:44}" y="-3" class="legend">${["FL","FR","RL","RR"][i]}</text>
    <text x="${left?-44:44}" y="11" class="reading"></text>
  </g>`;
}

const diagram=`<svg viewBox="0 0 200 174" role="img" aria-label="Vehicle condition, front facing up">
  <defs>
    <linearGradient id="shellGlass" x2="0" y2="1">
      <stop stop-color="#617584"/><stop offset="1" stop-color="#172632"/>
    </linearGradient>
  </defs>
  <g class="shell">
    <path fill="currentColor" fill-opacity=".13" stroke="currentColor" stroke-width="1.55"
      d="M100 6 Q79 6 74 13 Q69 19 70 35 L73 53 L74 96 Q69 107 70 125 L72 142 Q73 149 100 149 Q127 149 128 142 L130 125 Q131 107 126 96 L127 53 L130 35 Q131 19 126 13 Q121 6 100 6Z"/>
    <path fill="none" stroke="currentColor" stroke-opacity=".8"
      d="M81 15Q100 10 119 15M80 42L84 22M120 42L116 22M77 62L77 96M123 62L123 96M80 141Q100 146 120 141"/>
    <path d="M78 47 Q100 38 122 47 L116 65 Q100 61 84 65Z M84 96Q100 99 116 96L121 113Q100 118 79 113Z" fill="url(#shellGlass)" stroke="currentColor" stroke-width=".8"/>
    <path d="M79 55L84 68V92L78 105Z M121 55L116 68V92L122 105Z M74 56L63 60V56L74 52Z M126 56L137 60V56L126 52Z" fill="currentColor" fill-opacity=".5"/>
    <path d="M76 19l9 -4M124 19l-9 -4" stroke="#f5faff" stroke-width="2.8" stroke-linecap="round"/>
    <path d="M76 138l12 2M124 138l-12 2" stroke="#ff8974" stroke-width="2.4" stroke-linecap="round"/>
    <path d="M46 79H72" stroke="currentColor" opacity=".65"/><circle cx="73" cy="79" r="2" fill="currentColor"/>
    <text x="27" y="74" class="legend">BODY</text><text x="27" y="89" class="reading"></text>
  </g>
  ${wheels.map(wheel).join("")}
  <g class="motor">
    <path class="motorLine" fill="none" stroke="currentColor" opacity=".7"/>
    <g class="block" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round">
      <path fill="#14242a" d="M-10 -5H-5L-3 -8H6V-5H10V5H6L4 8H-6L-9 4H-10Z"/>
      <path fill="none" d="M-13 -4V4M-13 0H-10M-4 -11H4M0 -11V-8M10 0H13M13 -4V4M-4 0H4"/>
    </g>
    <text x="173" y="74" class="legend">ENGINE</text><text x="173" y="89" class="reading"></text>
  </g>
  <text x="100" y="167" class="rotors"></text>
</svg>`;

export function conditionPanel(root){
  const panel=document.createElement("aside");
  panel.className="condition";
  panel.setAttribute("aria-label","Vehicle condition");
  panel.innerHTML=diagram+'<footer role="status"></footer><button type="button" data-do="recover"></button>';
  root.append(panel);
  const find=q=>panel.querySelector(q);
  const parts=[find(".shell"),find(".motor"),...panel.querySelectorAll(".wheel")];
  const rotor=find(".rotors"),repair=find("button"),status=find("footer"),svg=find("svg");
  const tint=value=>value==="BURST"||value<40?"#ff7959":value<95?"#ffc562":"#bfe5da";
  let last="";
  return (car,message,touch)=>{
    const r=readings(car),key=JSON.stringify([car.carId,r,message,touch]);
    if(key===last)return;
    last=key;
    const y=car.carId===4?31:car.carId===3||car.carId===0?128:105;
    find(".block").setAttribute("transform","translate(100 "+y+")");
    find(".motorLine").setAttribute("d","M113 "+y+"H120L142 79H151");
    const values=[r.body,r.engine,...r.tyres].map((v,i)=>{
      parts[i].style.color=tint(v);
      const text=v==="BURST"?v:v+"%";
      parts[i].querySelector(".reading").textContent=text;
      return text;
    });
    rotor.textContent="BRAKES  "+r.brakes+"%   /   "+r.temp+"\u00b0C";
    rotor.style.fill=tint(r.brakes);
    panel.style.setProperty("--disc",tint(r.brakes));
    svg.setAttribute("aria-label",["Body","Engine",...wheels].map((label,i)=>label+" "+values[i]).join(", ")+", "+rotor.textContent);
    status.textContent=message||(r.alignment?"Steering pull "+r.alignment.toFixed(1)+"\u00b0":"");
    status.hidden=!status.textContent;
    repair.hidden=!(car.wrecked||r.engine<100||r.body<100||r.alignment||r.tyres.some(v=>v!==100));
    repair.textContent=touch?"Tap to repair":"R  /  Repair";
  };
}
