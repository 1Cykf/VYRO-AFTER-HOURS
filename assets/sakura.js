import {valley} from "./valley.js";
import {gates as roads,offset,beside,toriiYaw,torii} from "./branches.js?v=10";
// Each gateway is a single mesh, built in the local frame of the road.
export const stations=["Sakura Pass","Cedar Hollow","Hana Village","Cloud Valley","Snowcrest","Dawn Coast","Cape Akari"];

export function sakuraScene(T,scene,uniforms,point,heading,clear){
  const {Mesh,Geometry,Attribute,Material,Texture,DoubleSide}=T;
  const gates=[],entries=[];
  function mesh(pos,ink,material){
    const geometry=new Geometry();
    geometry.setAttribute("position",new Attribute(new Float32Array(pos),3));
    geometry.setAttribute("ink",new Attribute(new Float32Array(ink),3));
    const m=new Mesh(geometry,material);
    m.layers.set(7);
    scene.add(m);
    return m;
  }
  const lacquer=new Material({side:DoubleSide,uniforms,
    vertexShader:`
      attribute vec3 ink; varying vec3 P,paint;
      void main(){
        P=position; paint=ink;
        gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
      }`,
    fragmentShader:T.light+`
      varying vec3 P,paint;
      void main(){
        vec3 n=normalize(cross(dFdx(P),dFdy(P)));
        vec3 colour=paint*(bounce*.89+keyLight*(.16+.78*max(0.,dot(n,sun))));
        if(paint.r>1.)colour=vec3(1.,.57,.26)*(.88+.07*sin(P.y*81.));
        gl_FragColor=vec4(aerial(colour,P),1.);
      }`});

  // With `side`, the gate straddles a road running beside the main one.
  function gateway(d,side){
    const p=[],rgb=[],root=side?sidePoint(d,side):point(d,0);
    const a=side?toriiYaw(T,d):heading(d),cs=Math.cos(a),sn=Math.sin(a);
    const red=[.79,.154,.065],black=[.078,.067,.078],gold=[.93,.61,.22],paper=[1.1,.5,.23];
    function face(q,c){
      for(const i of [0,1,2,0,2,3]){
        const [x,y,z]=q[i];
        p.push(root.x+cs*x-sn*z,root.y+y,root.z+sn*x+cs*z);
        rgb.push(...c);
      }
    }
    function beam(x,y,z,w,h,b,c,rise=0){
      const v=(i,j,k)=>[x+i*w/2,y+j*h/2+i*rise/2,z+k*b/2];
      for(const s of [-1,1]){
        face([v(-1,-1,s),v(1,-1,s),v(1,1,s),v(-1,1,s)],c);
        face([v(-1,s,-1),v(1,s,-1),v(1,s,1),v(-1,s,1)],c);
        face([v(s,-1,-1),v(s,1,-1),v(s,1,1),v(s,-1,1)],c);
      }
    }
    function post(x,z,y,h,r,c,top=r){
      const v=(i,t)=>[x+Math.cos(i*Math.PI/6)*(t?top:r),y+h*t,z+Math.sin(i*Math.PI/6)*(t?top:r)];
      for(let i=0;i<12;i++)face([v(i,0),v(i+1,0),v(i+1,1),v(i,1)],c);
    }
    const width=side?6.75:Math.abs(point(d,4.585).distanceTo(root))+.66;
    for(const side of [-1,1]){
      const x=side*width;
      post(x,0,-3,10.9,.315,red,.24);
      post(x,0,-3,4.1,.36,black);
      post(x,0,1.1,.065,.37,gold);
      post(x,0,7.42,.24,.42,black);
      for(const offset of [1.18,2.13]){
        const u=x-side*offset;
        post(u,0,6.06,.49,.022,black);
        post(u,0,5.98,.1,.137,black);
        post(u,0,5.83,.15,.235,paper,.137);
        post(u,0,5.48,.35,.235,paper);
        post(u,0,5.33,.15,.137,paper,.235);
        post(u,0,5.255,.075,.14,black);
        post(u,0,5.04,.215,.055,red,.017);
      }
    }
    beam(0,6.7,0,width*2+2.1,.34,.33,red);
    beam(0,7.04,0,.59,1.17,.38,gold);
    beam(0,7.04,.21,.51,1.09,.07,black);
    for(let i=-1;i<=1;i++)beam(0,7.04+i*.28,.255,.16,.16,.03,gold);
    const span=width+2.08;
    for(let i=-10;i<10;i++){
      const arc=j=>.51*(j/10)**4;
      const x=span*(i+.5)/10,y=7.8+(arc(i)+arc(i+1))/2,rise=arc(i+1)-arc(i);
      beam(x,y,0,span/10+.002,.39,.71,red,rise);
      beam(x,y+.29,0,span/10+.002,.2,1.03,black,rise);
    }
    const m=mesh(p,rgb,lacquer);
    m.name="Sakura Pass / torii";
    if(!side)gates.push({d,m});
    return m;
  }

  // The centreline of a gate road, on the same deck that branches.js builds.
  const sidePoint=(d,cut,x=0,y=0)=>beside(T,d,x,y);

  const petalled=new Material({side:DoubleSide,uniforms,
    vertexShader:`
      attribute vec3 ink; varying vec3 P,paint;
      void main(){
        P=position; paint=ink;
        gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
      }`,
    // Light the crown as one soft volume; its petals are far too small to shade singly.
    fragmentShader:T.light+`
      varying vec3 P,paint;
      void main(){
        float through=pow(max(0.,dot(normalize(P-cameraPosition),sun)),3.);
        gl_FragColor=vec4(aerial(paint*(bounce*1.06+keyLight*(.46+.4*through)),P),1.);
      }`});
  let seed=71;
  const random=()=>(seed=seed*16807%2147483647)/2147483647;
  const span=(a,b)=>a+(b-a)*random();
  function cherry(root,size,wood,rose){
    const bark=[.105,.07,.066];
    function limb(a,b,r0,r1){
      for(let i=0;i<6;i++){
        const at=(q,r,k)=>[q[0]+r*Math.cos(k*Math.PI/3),q[1],q[2]+r*Math.sin(k*Math.PI/3)];
        const v=[at(a,r0,i),at(a,r0,i+1),at(b,r1,i+1),at(b,r1,i)];
        for(const j of [0,1,2,0,2,3]){wood.pos.push(...v[j]);wood.ink.push(...bark)}
      }
    }
    const base=[root.x,root.y-.5,root.z],lean=span(0,6.283);
    const fork=[base[0]+.4*size*Math.cos(lean),base[1]+2.5*size,base[2]+.4*size*Math.sin(lean)];
    limb(base,fork,.21*size,.14*size);
    // A layered, spreading crown replaces the old row of round pom-poms.
    for(let i=0;i<8;i++){
      const a=lean+i*.785+span(-.17,.17),reach=span(1.4,2.5)*size;
      const tip=[fork[0]+reach*Math.cos(a),fork[1]+span(.85,1.7)*size,fork[2]+reach*Math.sin(a)];
      limb(fork,tip,.095*size,.025*size);
      for(let cluster=0;cluster<3;cluster++){
        const lift=(cluster-1)*.43*size;
        const center=[tip[0]+span(-.38,.38)*size,tip[1]+lift,tip[2]+span(-.38,.38)*size];
        const r=span(.62,.9)*size;
        for(let k=0;k<100;k++){
          const u=span(-1,1),t=span(0,6.283),q=r*Math.cbrt(span(.2,1)),h=Math.sqrt(1-u*u);
          const c=[center[0]+q*h*Math.cos(t),center[1]+q*u*.55,center[2]+q*h*Math.sin(t)];
          const e=span(0,6.283),f=span(-.9,.9),w=span(.045,.105)*size;
          const x=[w*Math.cos(e),0,w*Math.sin(e)],y=[-w*Math.sin(e)*Math.sin(f),w*Math.cos(f),w*Math.cos(e)*Math.sin(f)];
          const pale=span(0,1),shade=.62+.38*(u*.5+.5);
          const tone=[shade*(.88+.17*pale),shade*(.31+.61*pale),shade*(.48+.49*pale)];
          for(const [m,n] of [[-1,-.4],[.2,-1],[1,.3],[-1,-.4],[1,.3],[-.2,1]]){
            rose.pos.push(c[0]+m*x[0]+n*y[0],c[1]+n*y[1],c[2]+m*x[2]+n*y[2]);
            rose.ink.push(...tone);
          }
        }
      }
    }
  }

  // One board per destination. Only the valley on the far side is shown.
  const boards=[["秋の谷","AUTUMN VALLEY","#c4531c"],["桜峠","SAKURA PASS","#d5547f"]].map(([kanji,latin,seal])=>{
    const c=document.createElement("canvas"),x=c.getContext("2d");
    c.width=512;c.height=256;
    x.fillStyle="#f3ecdd";x.fillRect(0,0,512,256);
    x.strokeStyle="#1d1718";x.lineWidth=14;x.strokeRect(7,7,498,242);
    x.fillStyle=seal;x.fillRect(22,22,14,212);
    x.textAlign="center";x.textBaseline="middle";x.fillStyle="#1d1718";
    x.font="700 112px 'Hiragino Mincho ProN','Yu Mincho','Noto Serif JP',serif";x.fillText(kanji,268,98);
    x.font="600 44px system-ui,sans-serif";x.fillText(latin,268,202);
    const map=new Texture(c);
    map.anisotropy=8;
    return new Material({side:DoubleSide,uniforms:{...uniforms,board:{value:map}},
      vertexShader:`
        attribute vec3 ink; varying vec3 P,paint;
        void main(){
          P=position; paint=ink;
          gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
        }`,
      fragmentShader:T.light+`
        uniform sampler2D board; varying vec3 P,paint;
        void main(){
          vec3 c=texture2D(board,paint.xy).rgb;
          gl_FragColor=vec4(aerial(c*c*(bounce*.9+keyLight*.5+.16+.5*dusk),P),1.);
        }`});
  });

  function entrance(cut){
    const [a,b]=cut,from=cut.islands[0][0],to=torii.portal-7;
    const parts=[],wood={pos:[],ink:[]},rose={pos:[],ink:[]},plates={pos:[],ink:[]};
    // A tunnel of gates over the walled stretch.
    const count=Math.round((to-from-8)/11);
    for(let i=0;i<=count;i++)parts.push(gateway(from+4+(to-from-8)*i/count,cut));
    // Cherry trees on the ground at either mouth, then along the outer rail.
    for(const [d,l] of [[a-40,12],[a-27,14.5],[a-15,12.5]]){
      const p=T.point(d,l);
      p.y=T.ground(d,l);
      if(Math.abs(p.y-T.point(d,0).y)<9)cherry(p,span(1.1,1.35),wood,rose);
    }
    const planter=(d,x)=>{
      const q=sidePoint(d,cut,x,-.1);
      cherry(q,span(.82,1),wood,rose);
      for(let i=0;i<8;i++){
        const at=(k,y,r)=>[q.x+r*Math.cos(k*Math.PI/4),q.y+y,q.z+r*Math.sin(k*Math.PI/4)];
        const faces=[[at(i,-.9,.65),at(i+1,-.9,.65),at(i+1,.5,.95),at(i,.5,.95)],
          [at(i,.42,.9),at(i+1,.42,.9),[q.x,q.y+.45,q.z],[q.x,q.y+.45,q.z]]];
        faces.forEach((v,n)=>{for(const j of [0,1,2,0,2,3]){wood.pos.push(...v[j]);wood.ink.push(...(n?[.09,.065,.05]:[.36,.35,.33]))}});
      }
    };
    for(let d=a+52;d<torii.portal-14;d+=18)planter(d,7.35);
    // Name boards facing both directions, beside the road and over the first gates.
    const plate=(root,yaw,w,h,y)=>{
      const c=Math.cos(yaw),s=Math.sin(yaw);
      const at=(u,v)=>[root.x+c*w*(u-.5),root.y+y+h*(v-.5),root.z+s*w*(u-.5)];
      for(const [u,v] of [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]){plates.pos.push(...at(u,v));plates.ink.push(u,v,0)}
    };
    for(const [d,back] of [[from+4,0]]){
      const yaw=toriiYaw(T,d)+back;
      const root=sidePoint(d,cut);
      root.x+=Math.sin(yaw)*-.46;root.z+=Math.cos(yaw)*.46;
      plate(root,yaw,3.3,1.65,6.95);
    }
    const d=a-20,root=T.point(d,7.9),yaw=heading(d)+.12;
    plate(root,yaw,3.4,1.7,3);
    for(const x of [-1.35,1.35]){
      const q=[root.x+Math.cos(yaw)*x+Math.sin(yaw)*.09,root.y,root.z+Math.sin(yaw)*x-Math.cos(yaw)*.09];
      for(let i=0;i<6;i++){
        const at=(k,y)=>[q[0]+.075*Math.cos(k*Math.PI/3),q[1]+y,q[2]+.075*Math.sin(k*Math.PI/3)];
        const v=[at(i,-3),at(i+1,-3),at(i+1,4.05),at(i,4.05)];
        for(const j of [0,1,2,0,2,3]){wood.pos.push(...v[j]);wood.ink.push(.62,.105,.05)}
      }
    }
    parts.push(mesh(wood.pos,wood.ink,lacquer),mesh(rose.pos,rose.ink,petalled));
    const names=boards.map(material=>mesh(plates.pos,plates.ink,material));
    entries.push({cut,parts,names});
  }

  const drift={value:0};
  // A small, world-anchored volume keeps petals stable when the car turns.
  const pos=[],seeds=[];
  for(let i=1;i<=620;i++){
    const u=i*.754877666%1,v=i*.569840291%1,w=i*.438579%1;
    for(const [x,y] of [[0,-1],[-.74,.18],[0,1],[0,-1],[0,1],[.74,.18]]){
      pos.push(x,y,0);seeds.push(u,v,w);
    }
  }
  const petals=mesh(pos,seeds,new Material({uniforms:{...uniforms,drift},side:DoubleSide,depthWrite:false,transparent:true,
    vertexShader:`
      attribute vec3 ink; uniform float clock,under,rainCloud,drift;
      uniform vec3 playerPos; varying float fade,tone;
      void main(){
        float t=clock*(.67+ink.z*.53);
        vec2 loc=ink.xy*48.+vec2(1.2*t+.48*sin(t+ink.x*42.),.57*t);
        vec2 delta=mod(loc-playerPos.xz+24.,48.)-24.;
        float y=mod(ink.z*10.-t*.89,10.);
        vec3 p=playerPos+vec3(delta.x,y-1.,delta.y);
        float dist=length(p-cameraPosition);
        fade=smoothstep(1.,4.,dist)*(1.-smoothstep(14.,22.,dist))*
             smoothstep(0.,2.,y)*(1.-smoothstep(8.,10.,y))*(1.-under)*(1.-rainCloud)*drift;
        float a=t*2.6+ink.x*65.;
        vec2 q=mat2(cos(a),sin(a),-sin(a),cos(a))*vec2(position.x*sin(t*3.+ink.y*28.),position.y);
        vec4 eye=viewMatrix*vec4(p,1.);
        eye.xy+=q*(.021+.018*ink.y);
        tone=ink.x;
        gl_Position=projectionMatrix*eye;
      }`,
    fragmentShader:`varying float fade,tone;uniform float dusk;
      void main(){gl_FragColor=vec4(mix(vec3(1.,.57,.72),vec3(1.,.96,.96),tone)*(1.-.22*dusk),fade);}`}));
  petals.frustumCulled=false;
  petals.name="Sakura Pass / drifting blossom";
  for(let start=0;start<24000;start+=4000){
    for(const at of [34,188,860,1750,2640,3480])
      // The first stretch, up to the torii road, is always in autumn.
      if(start+at>roads[0][1]+200&&clear(start+at))gateway(start+at);
  }
  // The first gate on Sakura Pass itself stands just outside the tunnel.
  gateway(torii.mouth+46);
  for(const cut of roads)entrance(cut);
  return function update(d,open){
    const japan=valley.bloom>.5;
    let near=0;
    for(const {cut:[a,b],parts,names} of entries){
      const visible=open&&!valley.road&&d>a-720&&d<b+620;
      for(const m of parts)m.visible=visible;
      names.forEach((m,i)=>{m.visible=visible&&i!==valley.to});
      if(visible)near=Math.max(near,1-Math.max(a-d-30,d-b,0)/110);
    }
    drift.value=Math.max(valley.bloom,near*.7);
    petals.visible=drift.value>.01;
    for(const {d:at,m} of gates)m.visible=japan&&Math.abs(at-d)<620;
  };
}
