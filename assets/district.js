import {beamCode,beamLevel} from "./traffic-signals.js?v=10";
import {wrapShader} from "./vinyl.js";
import {city,stops} from './city.js?v=59';
export const modes = ["Road", "Free Roam", "Drift", "Open street grid", "Open skid pad"];
const {sin,cos,abs,hypot,exp}=Math;
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const block=v=>Math.abs(v-96*Math.round(v/96));

// Streets run every 96 m. The central four blocks form an open skid pad.
export function blocked(x,z){
  return Math.max(abs(x),abs(z))>396 ||
    (Math.max(abs(x),abs(z))>96 && block(x)>11 && block(z)>11);
}
export function spawn(seat=0){
  return {x:seat?3:-3,z:64,yaw:0,v:0,side:0,steer:0,spin:0,score:0,chain:0,grace:0};
}
export function drive(p,input,dt,drift){
  p.steer+=(input.turn-p.steer)*(1-exp(-9*dt));
  const braking=input.brake && p.v>0;
  p.v=clamp(p.v+dt*(input.throttle*(p.v<0?19:10)-input.brake*(braking?18:6)
    -p.v*(.08+.0026*abs(p.v)+(input.hand?.48:0))),-12,58);
  const rate=p.steer*clamp(p.v*.095,-1,1)*(input.hand?2.05:drift?1.55:1.18);
  // Rotate momentum into the new body frame before applying lateral grip.
  const angle=rate*dt,forward=p.v;
  p.yaw+=angle;
  p.v=forward*cos(angle)+p.side*sin(angle);
  p.side=(p.side*cos(angle)-forward*sin(angle))*exp(-dt*(input.hand?1.25:drift?2.8:8));
  const dx=(sin(p.yaw)*p.v+cos(p.yaw)*p.side)*dt;
  const dz=(-cos(p.yaw)*p.v+sin(p.yaw)*p.side)*dt;
  if(blocked(p.x+dx,p.z+dz)){
    p.v*=-.18;p.side=0;p.chain=p.grace=0;
  }else{p.x+=dx;p.z+=dz}
  p.spin-=p.v*dt/.35;
  p.slip=Math.atan2(abs(p.side),abs(p.v));
  if(drift && p.v>6 && p.slip>.21){
    p.grace=1.1;p.chain+=dt;
    p.score+=dt*p.slip*p.v*9*Math.min(5,1+p.chain/3);
  }else if((p.grace-=dt)<=0)p.chain=0;
}
export function readFrame(raw,now,last){
  let a;
  try{a=JSON.parse(raw)}catch{return}
  if(!Array.isArray(a)||(a.length!==11&&a.length!==12)||!a.every(Number.isFinite))return;
  const [stamp,id,r,g,b,x,z,yaw,v,steer,score]=a;
  const code=a[11]??0;
  if(!Number.isInteger(code)||code<0||code>7)return;
  if(stamp<=last||abs(now-stamp)>8000||!Number.isInteger(id)||id<0||id>5||
    [r,g,b].some(c=>c<0||c>1.001)||abs(x)>397||abs(z)>397||abs(yaw)>1e6||
    abs(v)>60||abs(steer)>1||score<0||score>1e10)return;
  return {stamp,id,r,g,b,x,z,yaw,v,steer,score,beamCode:code};
}

const vertexShader=`
varying vec3 P,N,localPoint;
varying float M;
attribute vec2 finish;
void main(){
  localPoint=position;P=(modelMatrix*vec4(position,1.)).xyz;
  N=mat3(modelMatrix)*normal;
  M=finish.x;
  gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
}`;
const fragmentShader=`
varying vec3 P,N,localPoint;
varying float M;
${wrapShader}
uniform float vinyl,tint;
uniform vec3 lamp,paint;
uniform vec4 hubs;
uniform sampler2D riviera;
uniform float kind,brake,grid,beam,streetWet;
float hash(vec2 p){return fract(sin(dot(p,vec2(41.3,73.4)))*4375.3);}
vec3 sky(vec3 d){
  float h=max(0.,d.y);
  vec3 c=mix(vec3(1.,.58,.39),vec3(.35,.32,.56),smoothstep(0.,.29,h));
  c=mix(c,vec3(.055,.102,.22),smoothstep(.24,.74,h));
  float s=distance(d,normalize(vec3(.24,.205,-1.)));
  return c+vec3(1.,.73,.39)*(.26*exp(-6.*s)+1.-smoothstep(.054,.056,s));
}
float stripe(float d,float w){float aa=max(.001,fwidth(d));return 1.-smoothstep(w-aa,w+aa,abs(d));}
void main(){
  vec3 v=normalize(P-cameraPosition),n=normalize(N),c;
  if(kind==3.){
    gl_FragColor=vec4(sky(v),1.);return;
  }
  if(kind==0.){
    vec2 q=abs(mod(P.xz+48.,96.)-48.);
    float edge=max(abs(P.x),abs(P.z));
    float road=min(q.x,q.y);
    float grain=(hash(floor(P.xz*35.))-.5)*(1.-smoothstep(4.,27.,length(P-cameraPosition)));
    float patchTone=hash(floor(P.xz/vec2(5.,12.)));
    float tracks=1.-smoothstep(.12,.46,abs(abs(road-2.)-.74));
    c=vec3(.178,.18,.196)+grain*.086+(patchTone-.5)*.012-.024*tracks;
    if(edge>96. && road>10.)c=vec3(.32,.30,.34);
    float line=stripe(road-8.,.11);
    float dash=stripe(road,.085)*step(1.9,mod(max(q.x,q.y),6.))*step(10.,max(q.x,q.y));
    if(edge<87. && grid<.5){
      float r=length(P.xz);
      line=stripe(r-63.,.16)+stripe(r-27.,.16);
      dash=stripe(length(vec2(abs(P.x)-32.,P.z))-31.,.15);
      c*=1.-.23*stripe(r-44.,1.8);
    }
    if(grid>.5 && abs(P.x)<8.){
      line+=stripe(abs(P.x)-4.,.084)*step(2.,mod(P.z,6.));
      dash=stripe(P.x,.11);
    }
    if(streetWet>0. && (road<9. || edge<87.)){
      float water=streetWet*clamp(.72+.32*patchTone-.21*tracks+grain*.25,0.,1.);
      float sheen=.08+.38*pow(1.-abs(v.y),4.);
      c=mix(c*(1.-.36*water),sky(reflect(v,vec3(0.,1.,0.))),water*sheen);
    }
    c+=.52*line+vec3(.88,.52,.12)*dash;
    if(edge>397.)c=vec3(.11,.19,.26)+sky(reflect(v,vec3(0.,1.,0.)))*.26;
    vec2 d=vec2(distance(P.xz,hubs.xy),distance(P.xz,hubs.zw));
    c*=.32+.68*smoothstep(.55,2.65,min(d.x,d.y));
  }else if(kind==1.){
    float along=dot(P.xz,vec2(n.z,-n.x));
    vec2 unit=vec2(along/2.8,P.y/3.55);
    vec2 frame=fract(unit);
    float occupied=step(.59,hash(floor(unit)));
    vec3 trim=mix(vec3(.19,.85,.77),vec3(1.,.47,.24),step(.5,hash(floor((P.xz+384.)/96.))));
    vec3 pane=mix(vec3(.052,.115,.17)+.27*sky(reflect(v,n)),vec3(.98,.71,.43),occupied*.86);
    c=mix(vec3(.27,.32,.39),pane,step(.08,frame.x)*step(.22,frame.y));
    if(frame.y<.052 && mod(floor(unit.y),4.)==0.)c=trim;
    if(P.y<4.3){
      float bay=along/12.;
      float shop=mod(floor(bay),4.);
      vec2 uv=.5*(vec2(mod(shop,2.),floor(shop*.5))+vec2(.006+.988*fract(bay),.004+.336*P.y/4.3));
      c=texture2D(riviera,uv).rgb*vec3(.82,.74,.69)+trim*.044;
    }
    if(abs(n.y)>.5)c=vec3(.16,.22,.27);
  }else{
    float f=pow(1.-abs(dot(n,v)),3.);
    vec3 env=sky(reflect(v,n));
    vec3 base=M<.5?paint:M==4.||M==5.||M==17.?vec3(.56):M==15.?vec3(.24):vec3(.073,.075,.094);
    c=base*(.53+.36*n.y+.26*max(0.,dot(n,normalize(vec3(1.,1.,-.5)))))+env*(.12+.57*f);
    if(M==0.)c=vinylPaint(c,localPoint,vinyl);
    if(M==1.)c=env*.51*(1.-.85*tint);
    if(M==6.)c=base*(.81+.32*n.y);
    if(M==8.||M==9.)c=vec3(.74+.26*brake,.045,.02);
    if(M==10.)c=lamp*(.24+beam*1.48);
    if(M==13.||M==16.)c=vec3(.94,.46,.09);
  }
  gl_FragColor=vec4(mix(c,min(sky(v),vec3(1.,.65,.52)),smoothstep(38.,490.,distance(P,cameraPosition))*.96),1.);
}`;

export function createDistrict(app,mode,T){
  const {Scene,Camera,Group,Mesh,Geometry,Attribute,Material,Vector4,Color,paint,DoubleSide}=T;
  const game=app.game,state=app.state,pair=state.pair,drift=mode===2;
  let p=spawn(pair?.seat),peer,last=0,remote,loading,local,closed=false;
  const scene=new Scene(),camera=new Camera(59,1,.08,2400);
  const hubs=new Vector4(0,0,999,999);
  const materials=[],geometries=[];
  function material(kind,color=new Color()){
    const mat=new Material({vertexShader,fragmentShader,side:DoubleSide,
      uniforms:{streetWet:{value:0},beam:{value:0},riviera:game.u.riviera,kind:{value:kind},grid:{value:drift?0:1},paint:{value:color},hubs:{value:hubs},brake:{value:0},
        wrapInk:{value:new Color()},wrapLayout:{value:new Vector4()},vinyl:{value:0},tint:{value:0},lamp:{value:new Color(1,1,1)}}});
    materials.push(mat);return mat;
  }
  // Batch all facades into one mesh. Keep the horizon behind the district.
  function batch(kind,build){
    const pos=[],norm=[];
    function quad(x,y,z,a,b,n){
      for(const [i,j] of [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]){
        pos.push(x+i*a[0]+j*b[0],y+i*a[1]+j*b[1],z+i*a[2]+j*b[2]);norm.push(...n);
      }
    }
    build(quad);
    const g=new Geometry();
    g.setAttribute("position",new Attribute(new Float32Array(pos),3));
    g.setAttribute("normal",new Attribute(new Float32Array(norm),3));
    g.setAttribute("finish",new Attribute(new Uint8Array(pos.length/3*2),2));
    geometries.push(g);
    const mesh=new Mesh(g,material(kind));scene.add(mesh);return mesh;
  }
  const ground=batch(0,q=>q(-1200,0,-1200,[2400,0,0],[0,0,2400],[0,1,0]));
  function walls(q,x,z,w,h){
    for(const s of [-1,1]){
      q(x-w,-1,z+s*w,[2*w,0,0],[0,h,0],[0,0,s]);
      q(x+s*w,-1,z-w,[0,0,2*w],[0,h,0],[s,0,0]);
    }
  }
  batch(1,q=>{
    function deck(x,z,w,d,base,h){
      for(const s of [-1,1]){
        q(x-w,base,z+s*d,[2*w,0,0],[0,h,0],[0,0,s]);
        q(x+s*w,base,z-d,[0,0,2*d],[0,h,0],[s,0,0]);
      }
      q(x-w,base+h,z-d,[2*w,0,0],[0,0,2*d],[0,1,0]);
    }
    for(let x=-336;x<=336;x+=96)for(let z=-336;z<=336;z+=96){
      if(abs(x)+abs(z)===96)continue;
      const row=(z+336)/96,col=(x+336)/96;
      const id=(row*13+col*29+row*col*3)%17;
      const side=id%2?1:-1;
      deck(x,z,36.9,36.9,0,4.3);
      deck(x,z,35,35,4.3,2.8);
      const h=3.55*(4+id);
      deck(x+side*14,z,17,29,7.1,h);
      deck(x+side*14,z+5,14,20,7.1+h,7.1);
      deck(x+side*14,z+9,9,10,14.2+h,3.55);
      for(const end of [-1,1]){
        const y=3.55*(3+(id+end*2+8)%7);
        deck(x-side*19,z+end*16,12,14,7.1,y);
        deck(x-side*19,z+end*16,8,10,7.1+y,3.55);
      }
    }
    walls(q,0,0,397,1.48);
  });
  const sky=batch(3,q=>{
    walls(q,0,0,900,902);
    q(-900,900,-900,[1800,0,0],[0,0,1800],[0,1,0]);
  });
  function car(data,color){
    const root=new Group(),mat=material(2,color),wheels=[];
    root.add(new Mesh(data.body,mat));
    for(const z of [data.front,data.rear])for(const s of [-1,1]){
      const wheel=new Mesh(data.wheel,mat),r=z<0?data.frontRadius:data.radius;
      wheel.position.set(s*data.offset,r,z);
      wheel.scale.set(s,r/data.radius,s*r/data.radius);
      root.add(wheel);wheels.push(wheel);
    }
    scene.add(root);
    let lastPaint;
    return {root,id:data.id,place(a,style){
      if(style){
        const u=mat.uniforms,code=app.prefs.paints[data.id];
        if(code!==lastPaint){u.paint.value.copy(paint(code));lastPaint=code}
        u.wrapInk.value.set(style.ink);u.vinyl.value=style.vinyl;
        u.wrapLayout.value.set(style.width/100,style.offset/100,Math.tan(style.slant*Math.PI/180),style.opacity/100);
        u.tint.value=style.tint/100;u.lamp.value.set(style.lamp);
        root.children[0].position.y=style.height*.001;
      }
      root.position.set(a.x,.014,a.z);root.rotation.y=-a.yaw;
      mat.uniforms.brake.value=a.brake||0;
      mat.uniforms.beam.value=beamLevel(a.beamCode??0,.35);
      wheels.forEach((w,i)=>w.rotation.set(a.spin,i<2?-a.steer*.47:0,Math.sign(w.position.x)*(style?.camber||0)*Math.PI/180,"YZX"));
    }};
  }
  // Reuse a fixed ring of ground triangles for the two rear tyre tracks.
  const rubber=new Geometry(),tracks=new Attribute(new Float32Array(36*640),3);
  rubber.setAttribute("position",tracks);
  const ink=new Material({
    vertexShader:"void main(){gl_Position=projectionMatrix*viewMatrix*vec4(position,1.);}",
    fragmentShader:"void main(){gl_FragColor=vec4(.032,.029,.042,.48);}",
    transparent:true,depthWrite:false,side:DoubleSide
  });
  const marks=new Mesh(rubber,ink);
  marks.frustumCulled=false;
  scene.add(marks);materials.push(ink);geometries.push(rubber);
  let cursor=0,previous;
  function trace(){
    if(!(p.slip>.21&&abs(p.v)>5)){previous=null;return}
    if(previous&&hypot(p.x-previous.x,p.z-previous.z)<.18)return;
    const data=game.data[state.carId];
    const points=[];
    for(const side of [-1,1])for(const edge of [-.11,.11]){
      const x=side*data.offset+edge;
      points.push([p.x+x*cos(p.yaw)-data.rear*sin(p.yaw),.012,
        p.z+x*sin(p.yaw)+data.rear*cos(p.yaw)]);
    }
    if(previous){
      for(const i of [0,2]){
        for(const pt of [previous.points[i],previous.points[i+1],points[i],
          points[i],previous.points[i+1],points[i+1]]){
          tracks.setXYZ(cursor++,...pt);
        }
      }
      cursor%=tracks.count;tracks.needsUpdate=true;
    }
    previous={x:p.x,z:p.z,points};
  }
  const hud=document.createElement("div");
  hud.className="districtHud";document.body.append(hud);
  const pause=document.createElement("button");
  pause.className="districtPause";pause.textContent="II";pause.setAttribute("aria-label","Pause");
  pause.onclick=()=>app.menu.show("pause");
  document.body.append(pause);
  const map=document.createElement("canvas");map.width=map.height=184;map.className="districtMap";document.body.append(map);
  const ctx=map.getContext("2d");
  function drawMap(){
    ctx.fillStyle="#101722";ctx.fillRect(0,0,184,184);
    ctx.fillStyle="#47505f";
    for(let i=0;i<9;i++){
      ctx.fillRect(6+i*21,6,4,172);ctx.fillRect(6,6+i*21,172,4);
    }
    ctx.fillRect(71,71,42,42);
    if(!drift){
      ctx.fillStyle='#82ffda';ctx.font='bold 10px system-ui';
      for(const [x,z,name] of stops)ctx.fillText(name[0],88+x*.34,95+z*.31);
    }
    for(const a of [peer,p])if(a){
      ctx.save();ctx.translate(92+a.x*21/96,92+a.z*21/96);ctx.rotate(a.yaw);
      ctx.fillStyle=a===p?"#fcba6d":"#75efff";
      ctx.beginPath();ctx.moveTo(0,-6);ctx.lineTo(4,4);ctx.lineTo(-4,4);ctx.fill();ctx.restore();
    }
  }
  if(pair){
    pair.frame=(_,prefs,stamp,paused)=>{
      const id=state.carId,c=paint(prefs.paints[id]);
      return JSON.stringify([stamp,id,c.r,c.g,c.b,p.x,p.z,p.yaw,paused?0:p.v,p.steer,Math.floor(p.score),paused?0:beamCode(state)]);
    };
    pair.receive=(raw,now)=>{
      const a=readFrame(raw,now,last);if(!a)return false;
      last=a.stamp;pair.target=a;
      if(!peer||hypot(a.x-peer.x,a.z-peer.z)>25)peer={...a,spin:0};
      if(!remote&&!loading){
        loading=true;
        game.model(a.id).then(data=>{if(!closed)remote=car(data,new Color(a.r,a.g,a.b))})
          .catch(()=>{loading=false});
      }
      return true;
    };
  }
  const town=drift?null:city(app,scene,T,materials,geometries);
  return {mode,service(){town?.service(p)},reset(){previous=null;p={...spawn(pair?.seat),score:p.score}},
    close(){town?.close();closed=true;pause.remove();hud.remove();map.remove();for(const o of [...materials,...geometries])o.dispose()},
    tick(input,elapsed){
      const weather=app.prefs.weather;
      ground.material.uniforms.streetWet.value=weather===2?1:weather===1?.56:weather===3?0:(game.u.damp?.value??0);
      const paused=!!app.menu.page||app.duo.locked;
      pause.hidden=!!app.menu.page;hud.hidden=map.hidden=!!app.menu.page||!!app.hideHud;
      const dt=clamp(elapsed,0,.08);
      if(!paused){
        const f=state.tour;
        if(f?.fuel){
          f.litres=Math.max(0,f.litres-dt*(.00032+abs(p.v)*(.000065+.00022*input.throttle)));
          if(!f.litres)input={...input,throttle:0,brake:p.v>0?input.brake:0};
        }
        for(let t=dt;t>0;t-=1/120)drive(p,input,Math.min(t,1/120),drift);
        trace();
        p.brake=Number(!!(input.brake||input.hand));
        state.time+=dt;state.vel=p.v;state.sideVel=p.side;state.throttle=input.throttle;
        state.gear=p.v<0?-1:Math.min(6,1+Math.floor(p.v/14));
        state.rpm=1050+Math.min(6200,abs(p.v)*108+input.throttle*1350);
        app.audio.update(state);
      }
      if(peer){
        const a=pair.target,k=1-exp(-dt*14);
        for(const key of ["x","z","yaw","steer","v"])peer[key]+=(a[key]-peer[key])*k;
        peer.beamCode=app.duo.link.clock-last>450?a.beamCode&3:a.beamCode;
        peer.spin-=peer.v*dt/.35;remote?.place(peer);
      }
      if(local?.id!==state.carId){
        if(local)scene.remove(local.root);
        local=car(game.data[state.carId],paint(app.prefs.paints[state.carId]));
      }
      p.beamCode=beamCode(state);
      local.place(p,state.tour?.car);
      town?.tick(p,state.time,paused?0:dt,hud.hidden);
      hubs.set(p.x,p.z,peer?.x??999,peer?.z??999);
      const angle=p.yaw+Math.atan2(p.side,Math.max(6,p.v))*.48+(input.back?Math.PI:0)+input.look*1.4;
      const dist=[6.6,8,5.6,9,7][game.camIndex]||7;
      let d=dist;
      while(d>1&&blocked(p.x-sin(angle)*d,p.z+cos(angle)*d))d-=.45;
      camera.position.set(p.x-sin(angle)*d,3.05+(dist-d)*.66,p.z+cos(angle)*d);
      camera.lookAt(p.x+sin(angle)*3,1,p.z-cos(angle)*3);
      camera.aspect=game.canvas.width/game.canvas.height;camera.updateProjectionMatrix();
      sky.position.set(p.x,0,p.z);
      game.r.setRenderTarget(null);game.r.render(scene,camera);
      const points=drift?"   /   "+Math.floor(p.score)+" pts   ×"+Math.min(5,1+p.chain/3).toFixed(1):"";
      const other=pair?(app.duo.locked?"   /   "+document.getElementById("duoCount").textContent:
        !peer||app.duo.link.clock-last>2600?"   /   Connecting…":"   /   P"+(2-pair.seat)+"  "+(drift?pair.target.score+" pts":Math.round(hypot(p.x-peer.x,p.z-peer.z))+" m")):"";
      hud.textContent=modes[mode+2]+"    /    "+Math.round(abs(p.v)*(app.prefs.imperial?2.237:3.6))+(app.prefs.imperial?" mph":" km/h")+points+other;
      drawMap();
    }};
}
