window.probe=async(start,right,opt={})=>{
  const c=app.state,g=app.game,gl=g.r.getContext(),z={throttle:0,brake:0,turn:0,hand:0},px=new Uint8Array(4);
  app.menu.page&&app.menu.act('resume');app.roadChoice.cancel();app.frameHold??=app.frame;
  const names={game:['stream','warmRoad','warmCity','lapRoad','reloadRoad','shadow','reflections','mirror','updateTraffic'],nature:['populate']};
  const acc={},undo=[];
  const wrap=(o,k,label)=>{if(!o||typeof o[k]!=='function')return;const own=Object.hasOwn(o,k),f=o[k];o[k]=function(...a){const t=performance.now();try{return f.apply(this,a)}finally{acc[label]=(acc[label]||0)+performance.now()-t}};undo.push(()=>own?o[k]=f:delete o[k])};
  for(const k of names.game)wrap(g,k,k);
  for(const k of ['nature','soil','ivy','sprigs','understory','riva','bands','villages','tunnels','bridges','crinale','basin','barriers','cascade','loop'])for(const m of ['populate','update','apply'])wrap(g[k],m,k+'.'+m);
  wrap(app,'crossHighway','crossHighway');wrap(app.hud,'update','hud');wrap(g.r,'render','render');
  const row=[],shots=[];const lum=()=>{const s=document.createElement('canvas');s.width=96;s.height=72;const x=s.getContext('2d');x.drawImage(g.r.domElement,0,0,96,72);return x.getImageData(0,0,96,72).data};
  document.dispatchEvent(new Event('noop'));
  c.reset(start);if(opt.l!=null)c.l=c.cruiseLane=opt.l;c.vel=c.speed=opt.speed||35;if(!c.autopilot)c.toggleCruise();c.asked=null;
  app.last=0;let prev=null,crossed=-1;const saved=app.frame;app.lost=true; // the game loop waits while we step it
  const gate=opt.cut;
  for(let k=0;k<(opt.max||1500);k++){
    if(right&&c.asked==null){c.asked=gate}
    c.turnoff=right?gate:null;
    const was=[c.d,opt.v.road,opt.v.city];
    for(const n in acc)delete acc[n];
    const t0=performance.now();c.tick(z,1/120);c.tick(z,1/120);const t1=performance.now();
    const sw=was[1]!==opt.v.road||was[2]!==opt.v.city;
    if(sw)crossed=k;
    g.draw(c,1/60,null,false);const t2=performance.now();
    gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);const t3=performance.now();
    const pic=lum();let diff=0,mean=0;if(prev)for(let i=0;i<pic.length;i+=4){diff+=Math.abs(pic[i]-prev[i])+Math.abs(pic[i+1]-prev[i+1])+Math.abs(pic[i+2]-prev[i+2])}
    for(let i=0;i<pic.length;i+=4)mean+=pic[i]+pic[i+1]+pic[i+2];const n=pic.length/4*3;prev=pic;
    row.push({k,d:+c.d.toFixed(1),tick:+(t1-t0).toFixed(1),draw:+(t2-t1).toFixed(1),gpu:+(t3-t2).toFixed(1),diff:+(diff/n).toFixed(2),mean:+(mean/n).toFixed(1),top:Object.entries(acc).filter(e=>e[1]>1.5).sort((a,b)=>b[1]-a[1]).slice(0,9).map(e=>e[0]+' '+e[1].toFixed(0)).join(', ')});
    if(crossed>=0||opt.near?.(c)){shots.push([k,g.r.domElement.toDataURL('image/jpeg',.8)]);if(crossed<0&&shots.length>3)shots.shift()}
    if(crossed>=0&&k>crossed+(opt.after||14))break;
    await new Promise(r=>setTimeout(r,opt.wait??12));
  }
  undo.forEach(f=>f());app.lost=false;app.last=0;app.clearFrame?.();
  window.shots=shots.map(([k,u])=>[k-crossed,u]);
  const base=row.slice(Math.max(0,crossed-80),crossed-2).map(r=>r.tick+r.draw+r.gpu).sort((a,b)=>a-b);
  return {crossed,median:base[base.length>>1],worstBefore:row.slice(0,crossed-2).sort((a,b)=>b.tick+b.draw+b.gpu-a.tick-a.draw-a.gpu).slice(0,4),around:row.slice(Math.max(0,crossed-3),crossed+(opt.show||8))};
};
