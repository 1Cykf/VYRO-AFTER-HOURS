// The racer in the driver's seat, seen from outside the car. Built in metres in
// the frame of the car body: x right, y up and -z ahead.
const {PI,sin,cos,abs,hypot,sign,min,max,pow}=Math;
const clamp=(x,a,b)=>min(b,max(a,x)),mix=(a,b,t)=>a+(b-a)*t;
// What each surface is. The fragment shader paints seams, belts and the visor.
export const PART={helmet:0,suit:1,sleeve:2,glove:3,boot:4,collar:5,leg:6};
const UPPER=.285,FORE=.265;

// Shoulder to wrist with the elbow down and out. Arms stretch a little for
// the few cars whose wheel sits further off than a real arm would reach.
export function bend(s,w,side){
  const d=[0,1,2].map(i=>w[i]-s[i]),reach=hypot(...d),k=max(1,reach/((UPPER+FORE)*.985));
  const a=UPPER*k,b=FORE*k,n=d.map(v=>v/reach);
  const along=clamp((a*a-b*b+reach*reach)/(2*reach),0,a),out=Math.sqrt(max(0,a*a-along*along));
  const pole=[side*.62,-1,.12],dot=pole[0]*n[0]+pole[1]*n[1]+pole[2]*n[2];
  const q=pole.map((v,i)=>v-dot*n[i]),l=hypot(...q);
  return s.map((v,i)=>v+n[i]*along+q[i]/l*out);
}
// The hands follow the rim, then hold still and let it slide through.
export const grip=turn=>abs(turn)<.75?turn:sign(turn)*(.75+.35*(1-Math.exp((.75-abs(turn))/.35)));

class Sculpt{
  pos=[];q=[];part=[];index=[];
  add(p,q,part){this.pos.push(...p);this.q.push(...q);this.part.push(part);return this.part.length-1}
  // A closed surface over a grid of around x along points.
  skin(rows,around,at,part){
    const first=this.part.length;
    for(let j=0;j<=rows;j++)for(let i=0;i<=around;i++){
      const [p,q]=at(j/rows,i/around*2*PI);this.add(p,q,part);
    }
    const w=around+1;
    for(let j=0;j<rows;j++)for(let i=0;i<around;i++){
      const a=first+j*w+i;this.index.push(a,a+w,a+1,a+1,a+w,a+w+1);
    }
  }
  // Rings [x,y,z,half width,half depth] swept through space with rounded ends.
  limb(rings,part,{around=20,square=2,cap=true}={}){
    const n=rings.length-1,steps=n*5;
    const ring=t=>{
      const u=t*n,i=min(n-1,Math.floor(u)),f=u-i,s=f*f*(3-2*f);
      return rings[i].map((v,k)=>k<3?mix(v,rings[i+1][k],f):mix(v,rings[i+1][k],s));
    };
    const a=ring(0),b=ring(1),dir=[0,1,2].map(i=>b[i]-a[i]),l=hypot(...dir)||1;
    this.skin(steps+8,around,(t,o)=>{
      const k=t*(steps+8),end=cap?(k<4?1-k/4:k>steps+4?(k-steps-4)/4:0):0;
      const r=ring(clamp((k-4)/steps,0,1)),shrink=Math.sqrt(max(0,1-end*end));
      const bulge=end*(k<4?-1:1)*min(r[3],r[4])*.8;
      const near=ring(clamp((k-4)/steps-.03,0,1)),far=ring(clamp((k-4)/steps+.03,0,1));
      const T=[0,1,2].map(i=>far[i]-near[i]),m=hypot(...T)||1,t3=T.map(v=>v/m);
      // Depth stays in the plane of the sweep, width stays sideways.
      let X=[1,0,0];const xd=t3[0];X=X.map((v,i)=>v-xd*t3[i]);const xl=hypot(...X)||1;X=X.map(v=>v/xl);
      const Z=[X[1]*t3[2]-X[2]*t3[1],X[2]*t3[0]-X[0]*t3[2],X[0]*t3[1]-X[1]*t3[0]];
      const c=sign(cos(o))*pow(abs(cos(o)),2/square),s=sign(sin(o))*pow(abs(sin(o)),2/square);
      const x=c*r[3]*shrink,z=s*r[4]*shrink;
      return [[0,1,2].map(i=>r[i]+X[i]*x+Z[i]*z+t3[i]*bulge),[c*shrink,clamp((k-4)/steps,0,1),s*shrink]];
    },part);
  }
  ball(c,r,part,q=null){
    this.skin(12,16,(t,o)=>{
      const a=t*PI,n=[sin(a)*cos(o),cos(a),sin(a)*sin(o)];
      return [n.map((v,i)=>c[i]+v*r[i]),q||n];
    },part);
  }
  geometry(T){
    const g=new T.Geometry();
    g.setAttribute("position",new T.Attribute(new Float32Array(this.pos),3));
    g.setAttribute("spot",new T.Attribute(new Float32Array(this.q),3));
    g.setAttribute("part",new T.Attribute(new Float32Array(this.part),1));
    g.setIndex(new T.Attribute(new Uint32Array(this.index),1));
    g.computeVertexNormals();
    return g;
  }
}

// A full-face helmet: longer than wide, with a chin bar and a level base.
export function helmet(s){
  s.skin(44,56,(t,o)=>{
    const a=t*PI,n=[sin(a)*sin(o),cos(a),-sin(a)*cos(o)],front=max(0,-n[2]);
    let x=n[0]*.126,y=n[1]*(n[1]>0?.142:.158),z=n[2]*(n[2]<0?.150:.158);
    const jaw=clamp(-n[1]*1.7,0,1)*clamp((front-.25)*2,0,1);
    x*=1-.13*jaw;z-=.021*jaw;
    // The shell draws in behind the neck.
    z-=.03*clamp(-n[1]-.35,0,1)*max(0,n[2]);
    // Visor stands just proud of the shell.
    if(visor(n)>0){const k=1.025;x*=k;z*=k}
    y=max(y,-.128+.02*n[2]);
    return [[x,y,z],n];
  },PART.helmet);
  // A small lip on the crown smooths the air behind.
  s.limb([[-.062,.098,.098,.009,.007],[0,.112,.128,.013,.008],[.062,.098,.098,.009,.007]],PART.collar,{around:10});
}
export function visor(n){
  const across=Math.atan2(n[0],-n[2]);
  if(abs(across)>1.28)return -1;
  const top=.40-.10*across*across,low=-.17+.17*pow(abs(across)/1.28,3);
  return min(top-n[1],n[1]-low);
}
function body(s){
  // Hips to collar, leaning with the seat. The origin is the shoulder line.
  s.limb([[0,-.50,-.115,.165,.115],[0,-.40,-.105,.168,.118],[0,-.27,-.065,.160,.113],
    [0,-.13,-.025,.182,.122],[0,-.03,0,.186,.106],[0,.035,.004,.115,.078],[0,.075,-.002,.066,.064]],
  PART.suit,{around:40,square:2.5});
  for(const side of [-1,1])s.ball([side*.176,-.028,.002],[.068,.066,.070],PART.sleeve,[side,.02,0]);
  // Neck, balaclava and the head restraint resting on the shoulders.
  s.limb([[0,.03,.002,.060,.062],[0,.13,-.012,.058,.062]],PART.collar,{cap:false});
  s.limb([[-.112,.018,-.075,.022,.013],[-.094,.052,.02,.021,.015],[-.045,.088,.088,.014,.026],
    [.045,.088,.088,.014,.026],[.094,.052,.02,.021,.015],[.112,.018,-.075,.022,.013]],PART.collar,{around:12});
}
function legs(s){
  for(const side of [-1,1]){
    s.limb([[side*.092,-.48,-.12,.085,.085],[side*.125,-.36,-.34,.076,.074],[side*.135,-.30,-.52,.062,.062]],PART.leg);
    s.limb([[side*.135,-.30,-.52,.060,.060],[side*.12,-.46,-.68,.054,.054],[side*.105,-.62,-.82,.040,.042]],PART.leg);
    s.limb([[side*.105,-.65,-.80,.042,.05],[side*.10,-.62,-.93,.040,.032]],PART.boot);
  }
}
// One bone along +y, one metre long. The mesh is scaled to length.
function bone(s,a,b,cuff){
  s.skin(14,20,(t,o)=>{
    const swell=sin(PI*clamp(t*1.25,0,1))*.006,r=mix(a,b,t)+swell+(cuff&&t>.84?.004:0);
    return [[cos(o)*r,t,sin(o)*r],[cos(o),t,sin(o)]];
  },PART.sleeve);
}
// A fist round the rim. y runs along the rim, z towards the racer, x outwards.
function hand(s,side){
  s.limb([[side*.012,-.040,.020,.030,.021],[side*.014,.002,.024,.034,.024],[side*.011,.040,.021,.030,.020]],PART.glove,{around:16,square:2.4});
  for(let f=0;f<4;f++){
    const y=-.034+f*.0225,r=.0265,bones=[];
    for(let j=0;j<=5;j++){const a=.5+j*.72;bones.push([side*cos(a)*r*1.05,y,sin(a+PI*0)*-r+.004,.0108,.0108])}
    s.limb(bones,PART.glove,{around:8});
  }
  s.limb([[side*.004,.020,.030,.013,.012],[-side*.020,.036,.018,.012,.011],[-side*.026,.044,-.004,.010,.010]],PART.glove,{around:10});
  s.limb([[side*.016,-.016,.030,.033,.026],[side*.026,-.030,.074,.034,.030]],PART.glove,{around:16});
}

const VERTEX=`
  attribute vec3 spot;attribute float part;
  varying vec3 at,world,face;varying float kind;
  void main(){
    at=spot;kind=part;
    vec4 p=modelMatrix*vec4(position,1.);
    world=p.xyz;face=mat3(modelMatrix)*normal;
    gl_Position=projectionMatrix*viewMatrix*p;
  }`;
const FRAGMENT=`
  uniform samplerCube probe;
  uniform vec3 accent,tunnelHue;
  uniform float open,bone,tag;
  varying vec3 at,world,face;varying float kind;
  float band(float x,float w){float a=fwidth(x)+.0001;return 1.-smoothstep(w-a,w+a,abs(x));}
  float visor(vec3 n){
    float across=atan(n.x,-n.z);
    float reach=abs(across)/1.28;
    return min(1.28-abs(across),min(.40-.10*across*across-n.y,n.y+.17-.17*reach*reach*reach));
  }
  void main(){
    vec3 V=normalize(cameraPosition-world),N=normalize(face);
    if(dot(N,V)<0.)N=-N;
    int m=int(kind+.5);
    vec3 cloth=vec3(.030,.034,.042),white=vec3(.62,.63,.63);
    vec3 trim=mix(accent,vec3(.55,.045,.03),step(dot(accent,vec3(.33)),.045));
    vec3 base=cloth;float coat=.03,gloss=0.;
    if(m==0){
      vec3 n=normalize(at);
      float v=visor(n),px=fwidth(v)+.0001;
      base=white;
      float sweep=n.y-.62+.55*n.z;
      base=mix(base,trim,band(sweep,.17));
      base=mix(base,vec3(.02),band(abs(sweep)-.20,.018));
      base=mix(base,cloth,smoothstep(-.52,-.56,n.y));
      base=mix(base,vec3(.012),band(n.x,.15)*band(n.y+.40,.035)*step(n.z,0.));
      float seal=smoothstep(-.045-px,-.045+px,v);
      base=mix(base,vec3(.014),seal);
      gloss=1.;coat=.055;
      float shield=smoothstep(-px,px,v);
      base=mix(base,vec3(.010,.012,.017)+.09*trim*band(n.y-.345+.09*n.x*n.x,.04),shield);
      coat=mix(coat,.17,shield);
    }else if(m==1){
      // Shoulder yoke, belts, buckle and zip.
      float front=step(at.z,0.);
      base=mix(base,white,smoothstep(.70,.72,at.y+.10*abs(at.x)));
      base=mix(base,trim,band(at.y+.10*abs(at.x)-.69,.018));
      float belt=max(band(abs(at.x)-.40-.10*at.y,.105)*step(.18,at.y),band(at.y-.17-.05*abs(at.x),.035));
      float weave=.9+.1*sin(at.y*420.);
      base=mix(base,trim*.8*weave,belt*front);
      base=mix(base,vec3(.012),band(at.x,.012)*front*(1.-belt));
      float buckle=length(vec2(at.x*1.5,(at.y-.18)*4.2));
      base=mix(base,vec3(.16),front*(1.-smoothstep(.27,.30,buckle)));
    }else if(m==2){
      base=mix(base,white,smoothstep(.10,.11,at.y)*(1.-smoothstep(.19,.2,at.y))*step(.5,bone)*step(bone,1.5));
      base=mix(base,trim,band(at.x*sign(bone),.17)*.0+band(at.y-.86,.035)*step(1.5,bone));
      base*=.94+.06*sin(at.y*46.+2.*at.x);
    }else if(m==3){
      base=mix(vec3(.022),trim,band(at.x,.22)*.55*step(at.z,.2));
    }else if(m==4)base=vec3(.02);
    else if(m==6)base=mix(base,trim,band(abs(at.x)-.93,.05)*.8);
    else base=vec3(.014,.015,.017);
    float nl=max(0.,dot(N,sun)),shade=surfaceLight(world,N);
    // The roof keeps most of the sky off anyone under it.
    float shelter=mix(1.05,1.15,open)*mix(.72,1.,sat(N.y*.5+.62));
    vec3 light=ambientLight(N,world)*shelter+keyLight*nl*shade*mix(.8,1.,open);
    vec3 R=reflect(-V,N);
    float f=pow(1.-sat(dot(N,V)),5.);
    vec3 color=base*light;
    vec3 sky=textureCube(probe,R,mix(4.,.7,gloss)).rgb;
    color+=sky*(coat+(.5*gloss+.04)*f)*mix(.12,1.,gloss);
    vec3 H=normalize(V+sun);
    color+=keyLight*shade*gloss*pow(sat(dot(N,H)),420.)*1.4;
    color+=tunnelHue*under*base*(.30+.35*sat(N.y*.6+.4));
    gl_FragColor=vec4(aerial(color,world),tag);
  }`;

// tag: how the finished picture follows this surface from frame to frame.
export function createRacer(T,uniforms,tag=.04){
  const root=new T.Group();root.name="Racer";
  const V3=root.position.constructor,Q=root.quaternion.constructor;
  const own={accent:{value:null},open:{value:0},tag:{value:tag}};
  const make=(build,which=0)=>{
    const s=new Sculpt();build(s);
    const mesh=new T.Mesh(s.geometry(T),new T.Material({side:T.DoubleSide,vertexShader:VERTEX,
      fragmentShader:T.light+FRAGMENT,uniforms:{...uniforms,...own,bone:{value:which}}}));
    mesh.frustumCulled=false;mesh.layers.set(2);mesh.renderOrder=-13;root.add(mesh);
    return mesh;
  };
  const head=make(helmet),trunk=make(s=>{body(s);legs(s)});
  const arms=[-1,1].map(side=>({side,
    upper:make(s=>bone(s,.060,.048),1),fore:make(s=>bone(s,.047,.034,true),2),
    elbow:make(s=>s.ball([0,0,0],[.049,.049,.049],PART.sleeve)),hand:make(s=>hand(s,side))}));
  const UP=new V3(0,1,0),dir=new V3(),spin=new Q(),tilt=new Q(),X=new V3(1,0,0),Z=new V3(0,0,1),p=new V3();
  const stretch=(mesh,a,b)=>{
    dir.set(b[0]-a[0],b[1]-a[1],b[2]-a[2]);const l=dir.length();
    mesh.position.set(...a);mesh.scale.set(1,l,1);mesh.quaternion.setFromUnitVectors(UP,dir.divideScalar(l));
  };
  // seat: {eye,wheel,phi,radius,open}. turn: how far the wheel has turned.
  function pose(seat,turn,turns,state,paint){
    own.accent.value=paint;own.open.value=seat.open?1:0;
    const {eye,wheel}=seat,g=9.81;
    const sway=clamp((state.ay||0)/g,-1.4,1.4),surge=clamp((state.ax||0)/g,-1.2,1.2);
    // The camera can sit further back than a racer would. Keep the wheel in reach.
    const z=min(eye[2],wheel[2]+.56);
    head.position.set(eye[0]-sway*.018,eye[1]-.012,z+.075+surge*.010);
    head.rotation.set(-surge*.05,clamp(-turn*.16,-.30,.30),sway*.07,"YXZ");
    const sh=[eye[0]-sway*.006,eye[1]-.222,z+.125];
    trunk.position.set(...sh);
    // The wheel of a roadster is part of its body and stays put.
    const hold=turns?grip(turn):0;
    tilt.setFromAxisAngle(X,seat.phi);
    for(const a of arms){
      const angle=(a.side>0?.16:PI-.16)+hold;
      p.set(cos(angle)*seat.radius,sin(angle)*seat.radius,0).applyQuaternion(tilt);
      a.hand.position.set(wheel[0]+p.x,wheel[1]+p.y,wheel[2]+p.z);
      spin.setFromAxisAngle(Z,angle-(a.side>0?0:PI));
      a.hand.quaternion.copy(tilt).multiply(spin);
      p.set(a.side*.027,-.032,.080).applyQuaternion(a.hand.quaternion).add(a.hand.position);
      const wrist=[p.x,p.y,p.z],s=[sh[0]+a.side*.180,sh[1]-.032,sh[2]];
      const e=bend(s,wrist,a.side);
      stretch(a.upper,s,e);stretch(a.fore,e,wrist);a.elbow.position.set(...e);
    }
  }
  return {root,pose};
}
