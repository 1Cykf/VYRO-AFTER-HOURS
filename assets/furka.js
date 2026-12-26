// Furka Pass, Switzerland: main road 19 from Gletsch, under the Rhône Glacier, by six
// hairpins to the Hotel Belvédère, over the summit at 2429 m and down to Realp. Like
// Aurora Pass it lies in a space of its own. furka-land.js holds its survey and ground.
import {EXTRA} from "./road-width.js";
import {furkaTube} from "./tubes.js";
import {length,clamp,ease,mix,noise,random,hairpins,belvedere,summit,heading,curve,height,slope,lean,flare,east,south,
  place,extra,width,nearest,terrain,hash,wild,level,ground,land,lake,glacier,terrace,prepare,survey} from "./furka-land.js?v=1";
export {length,heading,curve,height,slope,lean,extra,width,place,ground};
export const kind="furka",title="Furka Pass";
export const districts=["Gletsch","Gletsch Hairpins","Hotel Belvédère","Furka Summit","Tiefenbach","Realp"];
const {abs,min,max,floor,ceil,sin,cos,hypot,sign,PI,imul}=Math;
const {mouth,exit}=furkaTube;
export const point=(d,l,y,out)=>place(d,l,y,out);
export const verge=d=>min(5.9+flare(d),width(d)-.68);
// The hour follows the player's own lighting, or the clock of their day and night.
export const time=tour=>tour?.cycle?{day:tour.day??1,night:0,hour:12}:null;

// Thin mountain air: a deep blue sky, fair-weather cloud, and ranges beyond the ridges.
export const skyCode=`
uniform float furkaView;
float furkaCloud(vec2 p){
  float a=textureLod(fields,p*.043,0.).g,b=textureLod(fields,p*.117+.37,0.).r,c=textureLod(fields,p*.31+.71,0.).b;
  return a*.62+b*.3+c*.16;
}
vec3 furkaSky(vec3 d){
  float up=max(0.,d.y),s=max(0.,dot(d,sun)),s8=pow(s,8.);
  vec3 c=mix(vec3(.60,.76,.93),vec3(.085,.255,.60),1.-exp(-up*3.1));
  c=mix(c,vec3(.80,.88,.96),exp(-up*13.)*.62);
  vec3 late=mix(vec3(.98,.60,.38),vec3(.20,.24,.46),1.-exp(-up*4.6));
  c=mix(c,late,dusk);
  vec3 glow=mix(vec3(1.,.95,.84),vec3(1.,.56,.25),dusk);
  c+=glow*(.10*s8+.34*pow(s,90.))*(1.-rainCloud);
  float reach=1./(up+.075);
  vec2 p=d.xz*reach*1.5+vec2(clock*.0117,clock*.0039);
  float n=furkaCloud(p),q=furkaCloud(p+normalize(sun.xz+.001)*.42);
  float body=smoothstep(.585,.74,n)*smoothstep(.015,.11,up)*(1.-.55*smoothstep(.45,.95,up));
  float lit=clamp(.80+(n-q)*2.6,.35,1.12);
  vec3 cloud=mix(mix(vec3(.60,.67,.77),vec3(1.,.995,.98),lit),mix(vec3(.42,.36,.46),vec3(1.,.66,.45),lit),dusk);
  c=mix(c,cloud,body*.93);
  // Snow ranges far away, seen where the valley opens.
  float turnU=atan(d.x,-d.z)*itau+.5,angle=d.y;
  for(int i=0;i<2;i++){
    float k=float(i),r=textureLod(fields,vec2(turnU*(3.+2.*k)+k*.31,.2+k*.33),1.).r,t=textureLod(fields,vec2(turnU*(17.+6.*k),.6),0.).g;
    float line=.052-.022*k+(.085-.03*k)*(r-.42)+.022*(t-.5);
    float face=textureLod(fields,vec2(turnU*24.+k,angle*7.),0.).g;
    vec3 stone=mix(vec3(.34,.42,.53),vec3(.80,.86,.93),smoothstep(.42,.62,face+3.*(angle-line)+.12));
    stone=mix(stone,mix(vec3(.66,.79,.92),vec3(.93,.62,.47),dusk),.56-.2*k);
    c=mix(c,stone,1.-smoothstep(line-.0022,line+.0022,angle));
  }
  float drift=textureLod(fields,vec2(turnU*3.+clock/2048.,up*.7),1.2).r;
  c=mix(c,mist*(.86+.3*drift),rainCloud*.97);
  return mix(c,mist*.8,1.-smoothstep(-.09,-.02,d.y));
}
`;

// Finishes of everything built beside the road.
const PLAIN=0,MASONRY=1,STEEL=2,GRANITE=3,ZINC=4,GLASS=5,GRASS=6,CAT=7,PLASTER=8,RED=9;
const grey=[.47,.465,.45],pale=[.62,.61,.58],steel=[.52,.55,.57];
// Tiles are set off a little, so that no edge of one runs along the first straight.
const WEST=-73,NORTH=-41,TILE=160,STEP=4,REACH=2,BLOCK=80,AHEAD=6;

export function build(T,game,shown=true){
  const {Geometry,Attribute,Material,Mesh,Group,Texture,DoubleSide}=T,uniforms=game.u;
  const root=new Group();root.name="Furka Pass";root.visible=shown;game.scene.add(root);
  // Near ground is laid in fine tiles inside this rectangle, west north east south; the
  // coarse map of all the mountains shows everywhere else.
  const inner={value:[0,0,0,0]};
  const air=`
    vec3 alpine(vec3 c,vec3 p){
      vec3 ray=p-cameraPosition;float dist=length(ray);
      float haze=1.-exp(-dist*(.000105+.0034*rainCloud+.00004*dusk));
      return mix(c,mix(fogTint(ray/max(.001,dist)),vec3(.60,.74,.92)*(bounce.b*1.7),.55*(1.-rainCloud)*(1.-dusk)),haze);
    }`;
  const landVertex=far=>`attribute vec4 cover;varying vec3 P,N;varying vec4 kind;
    void main(){P=position;N=normal;kind=cover;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);}`;
  const landFragment=far=>T.light+air+`
    uniform sampler2D slate,chip;uniform float damp,lampsOn,brakePower;uniform float inner[4];
    varying vec3 P,N;varying vec4 kind;
    void main(){
      ${far?"if(P.x>inner[0]+9.&&P.x<inner[2]-9.&&P.z>inner[1]+9.&&P.z<inner[3]-9.)discard;":""}
      vec3 n=normalize(N),ray=P-cameraPosition;float dist=length(ray);ray/=max(.001,dist);
      float ice=kind.x,bare=kind.y,water=kind.z,gravel=kind.w;
      float close=1.-smoothstep(25.,150.,dist),mid=1.-smoothstep(150.,900.,dist);
      // Three scales of the same maps, so that nothing repeats in sight.
      vec4 f0=texture2D(fields,P.xz*.0019),f1=texture2D(fields,P.xz*.013+.3),f2=texture2D(fields,P.xz*.087);
      vec3 s1=texture2D(slate,P.xz*.052).rgb;
      vec2 wall=abs(N.x)>abs(N.z)?P.zy:P.xy;
      vec3 s2=texture2D(slate,mix(P.xz*.23,wall*.17,smoothstep(.75,.55,n.y))).rgb;
      vec3 grit=texture2D(chip,P.xz*.55).rgb;
      float wide=f0.r*.6+f1.g*.4,small=f1.r*.45+f2.g*.35+s1.g*.2;
      float grain=mix(.5,s2.g,.35+.65*mid);
      n=normalize(n+vec3(s1.r-.5,0.,s1.b-.5)*.55*mid+vec3(s2.r-.5,0.,s2.b-.5)*.7*close);
      float steep=1.-N.y/max(.001,length(N));
      // Alpine grass, greener in the hollows and straw-coloured on the high ground.
      float high=smoothstep(250.,560.,P.y+90.*(wide-.5));
      vec3 grass=mix(vec3(.128,.185,.056),vec3(.225,.232,.088),smoothstep(.34,.66,wide*.6+small*.4));
      grass=mix(grass,vec3(.27,.232,.122),high*.62+.2*smoothstep(.55,.75,f2.r));
      grass*=.66+.62*mix(.5,grit.g*.55+f2.b*.45,.4+.6*close);
      vec3 rock=mix(vec3(.235,.232,.226),vec3(.50,.492,.472),smoothstep(.22,.78,grain*.6+small*.5));
      rock*=.80+.36*s1.r;
      float bed=texture2D(slate,vec2(P.y*.021+.35*f1.r,.37)).g;
      rock*=mix(vec3(.86,.87,.90),vec3(1.12,1.07,.98),smoothstep(.35,.65,f0.b*.55+bed*.45));
      rock=mix(rock,vec3(.225,.225,.15),.34*smoothstep(.50,.66,f1.b*.7+f2.g*.3)*(1.-bare));
      // Smooth slabs that the glacier has only just left.
      rock=mix(rock,vec3(.53,.52,.50)*(.68+.5*grain),bare*.72);
      float stony=smoothstep(.235,.40,steep+.30*(small-.5)+.16*high+.10*(s1.g-.5));
      stony=max(stony,smoothstep(.62,.72,f2.g*.55+f1.b*.5)*.85);
      stony=max(stony,bare);
      vec3 base=mix(grass,rock,stony);
      vec3 path=mix(vec3(.33,.32,.30),vec3(.45,.44,.42),grit.b);
      base=mix(base,path,smoothstep(.25,.6,gravel+.35*(grit.g-.5)));
      // Old snow lies in the hollows, and more of it the higher the ground.
      float cold=.03+P.y*.00108+1.05*(f1.b-.5)+.62*(f0.g-.5)+.32*(f2.r-.5)-steep*1.05-.12*gravel;
      cold-=.45*smoothstep(-.1,.7,dot(normalize(N),normalize(vec3(sun.x,.0,sun.z)+.0001)))*steep;
      float snow=smoothstep(.465,.52,cold)*(1.-gravel)*(1.-.75*bare);
      vec3 white=vec3(.86,.89,.93)*(.92+.12*f2.g);
      base=mix(base,white,snow);
      if(ice>.01){
        // The glacier: dirty at its edges, blue in the crevasses that cross it.
        float cross_=P.z*.031+.9*(f1.r-.5)+1.5*(f0.b-.5)+.00006*P.x*P.x;
        float line=abs(fract(cross_)-.5)*2.,crack=smoothstep(.84,.97,line+.22*(f2.g-.5));
        float along_=abs(fract(P.x*.021+.6*(f1.g-.5))-.5)*2.;
        vec3 cap=mix(vec3(.52,.61,.68),vec3(.78,.83,.86),smoothstep(.3,.7,f1.g*.5+s1.g*.5));
        cap=mix(cap,vec3(.52,.53,.53),.55*smoothstep(.80,.97,along_)+.32*smoothstep(.55,.8,f1.b));
        cap=mix(cap,vec3(.22,.46,.60),crack*.8);
        base=mix(base,cap,smoothstep(.15,.6,ice+.4*(f2.g-.5)));
      }
      float wetness=smoothstep(.45,.75,water+.3*(f2.r-.5));
      if(wetness>0.){
        float foam=texture2D(fields,vec2(P.x*.11,P.z*.021-clock*.0234375)).g*.6+texture2D(fields,vec2(P.x*.31,P.z*.07-clock*.0625)).r*.4;
        vec3 stream=mix(vec3(.24,.29,.28),vec3(.66,.69,.69),smoothstep(.36,.78,foam+steep*.9));
        base=mix(base,stream,wetness);
      }
      base*=1.-.36*damp*(1.-snow)*(1.-ice);
      float sunlit=max(0.,dot(n,sun)),shade=surfaceLight(P,normalize(N));
      // Clouds draw their shadows over the slopes.
      float veil=smoothstep(.50,.66,texture2D(fields,P.xz*.00061+vec2(clock*.0009765625,clock*.00048828125)).g);
      shade*=1.-.52*veil*(1.-dusk);
      vec3 light=ambientLight(n,P)*(.82+.18*N.y)+keyLight*sunlit*shade;
      vec3 v=P-playerPos;float along=dot(v,playerDir),off=length(v-playerDir*along);
      light+=vec3(1.,.95,.83)*lampsOn*.5*smoothstep(1.5,9.,along)*exp(-off*off/(7.+along*along*.05))*(1.-smoothstep(25.,88.,along));
      light+=vec3(1.,.05,.02)*(.05+brakePower*.35)*exp(-dot(v+playerDir*3.6,v+playerDir*3.6)*.12);
      vec3 c=base*light;
      c+=keyLight*shade*(.10*ice+.05*bare+.16*wetness)*pow(max(0.,dot(reflect(ray,n),sun)),18.);
      gl_FragColor=vec4(alpine(c,P),1.);
    }`;
  const landUniforms={...uniforms,inner};
  const nearMat=new Material({side:DoubleSide,uniforms:landUniforms,vertexShader:landVertex(false),fragmentShader:landFragment(false)});
  const farMat=new Material({side:DoubleSide,uniforms:landUniforms,vertexShader:landVertex(true),fragmentShader:landFragment(true)});
  // The whole road as a thin ribbon, for the legs that are too far away to be built.
  const ribbonMat=new Material({side:DoubleSide,uniforms:landUniforms,
    vertexShader:`attribute vec2 lane;varying vec3 P;varying vec2 at;
      void main(){P=position;at=lane;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);}`,
    fragmentShader:T.light+air+`uniform float inner[4];uniform float damp;varying vec3 P;varying vec2 at;
      void main(){
        if(P.x>inner[0]&&P.x<inner[2]&&P.z>inner[1]&&P.z<inner[3])discard;
        float x=abs(at.x);
        vec3 c=mix(vec3(.30,.31,.325),vec3(.50,.49,.47),smoothstep(6.,6.6,x));
        c=mix(c,vec3(.185,.20,.09),smoothstep(7.8,9.4,x));
        c*=1.-.3*damp;
        gl_FragColor=vec4(alpine(c*(bounce+keyLight*max(0.,sun.y)),P),1.);
      }`});
  const waterMat=new Material({side:DoubleSide,uniforms,
    vertexShader:`varying vec3 P;void main(){P=position;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);}`,
    fragmentShader:T.light+air+`varying vec3 P;
      void main(){
        // Meltwater, milky with ground rock.
        vec3 ray=normalize(P-cameraPosition);
        vec2 w=texture2D(fields,P.xz*.06+clock*.0078125).rg+texture2D(fields,P.zx*.17-clock*.01171875).gb-1.;
        vec3 n=normalize(vec3(w.x*.10,1.,w.y*.10)),r=reflect(ray,n);
        float fres=.05+.75*pow(1.-max(0.,-dot(ray,n)),4.);
        vec3 sky=mix(vec3(.55,.70,.86),vec3(.2,.38,.62),clamp(r.y*1.6,0.,1.))*bounce.b*1.35;
        vec3 c=mix(vec3(.23,.30,.295)*(bounce+keyLight*max(0.,sun.y)*.8),sky,fres);
        c+=keyLight*pow(max(0.,dot(r,sun)),220.)*2.;
        gl_FragColor=vec4(alpine(c,P),1.);
      }`});
  const worksMat=new Material({side:DoubleSide,uniforms,
    vertexShader:`attribute vec4 ink;attribute vec2 seat;varying vec3 P;varying vec4 paint;varying vec2 st;
      void main(){P=position;paint=ink;st=seat;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);}`,
    fragmentShader:T.light+air+`uniform sampler2D slate,chip;uniform float damp,lampsOn,brakePower;varying vec3 P;varying vec4 paint;varying vec2 st;
      float cut(float x,float w){float a=fwidth(x);return 1.-smoothstep(w,w+a+.001,abs(x));}
      void main(){
        vec3 rel=P-cameraPosition;float dist=length(rel);vec3 ray=rel/max(.001,dist);
        vec3 n=normalize(cross(dFdx(rel),dFdy(rel)));if(dot(n,ray)>0.)n=-n;
        float tag=floor(paint.w+.5),near_=1.-smoothstep(30.,130.,dist),gloss=0.;
        vec3 c=paint.rgb,self=vec3(0.);
        vec4 grit=texture2D(chip,(st+P.xy*.13)*.7),rough=texture2D(slate,st*.19+.3);
        if(tag==1.){
          // Rough blocks in uneven courses, with pale mortar.
          float row=floor(st.y/.42),shift=hash21(vec2(row,3.)),len=.62+.5*hash21(vec2(row,8.));
          vec2 q=vec2(st.x/len+shift,st.y/.42),id=vec2(floor(q.x),row),f=fract(q)-.5;
          float blur=clamp(max(fwidth(q.x),fwidth(q.y))*1.1,0.,1.);
          float edge=max(smoothstep(.40,.47+blur*.2,abs(f.x)),smoothstep(.36,.46+blur*.2,abs(f.y)));
          c*=mix(.62+.72*hash21(id+5.),1.,blur*.8)*(.74+.5*rough.g);
          c=mix(c,vec3(.56,.54,.50),edge*.45*(1.-blur*.7));
          n=normalize(n+(vec3(rough.r,grit.g,rough.b)-.5)*.6*near_);
        }else if(tag==2.){gloss=.5;c*=.8+.3*grit.r;}
        else if(tag==3.){c*=.55+.9*(grit.b*.5+rough.g*.5);n=normalize(n+(vec3(grit.r,rough.g,grit.b)-.5)*.5*near_);}
        else if(tag==4.){
          // Standing seams on a tin roof.
          c*=.9+.2*rough.r-.22*cut(fract(st.x/.55)-.5,.04)*near_-.12*cut(fract(st.y/1.7)-.5,.02)*near_;gloss=.28;
        }else if(tag==5.){
          vec3 r=reflect(ray,n);
          c=mix(vec3(.035,.045,.05),mix(vec3(.58,.70,.84),vec3(.16,.34,.60),clamp(r.y*1.5,0.,1.))*bounce.b*1.8,.18+.6*pow(1.-abs(dot(ray,n)),3.));
          c=mix(c,vec3(.9,.6,.28),dusk*.55);
          float bars=max(cut(fract(st.x)-.5,.035),cut(fract(st.y)-.5,.03));c=mix(c,vec3(.55,.53,.48),bars*near_);
          gl_FragColor=vec4(alpine(c,P),1.);return;
        }else if(tag==6.)c*=.75+.5*st.y;
        else if(tag==7.)self=c*lampsOn*1.5*(1.-smoothstep(60.,190.,dist))*step(.2,dot(ray,playerDir));
        else if(tag==8.)c*=.82+.3*rough.g;
        else if(tag==9.)c*=.78+.3*rough.g-.2*cut(fract(st.x/.16)-.5,.05)*near_;
        c*=1.-.25*damp;
        float shade=surfaceLight(P,n);
        vec3 light=ambientLight(n,P)+keyLight*max(0.,dot(n,sun))*shade;
        if(tag==6.)light=ambientLight(vec3(0.,1.,0.),P)+keyLight*.62*shade;
        vec3 v=P-playerPos;float along=dot(v,playerDir),off=length(v-playerDir*along);
        light+=vec3(1.,.95,.83)*lampsOn*.6*smoothstep(1.5,9.,along)*exp(-off*off/(7.+along*along*.05))*(1.-smoothstep(25.,88.,along));
        light+=vec3(1.,.05,.02)*(.05+brakePower*.4)*exp(-dot(v+playerDir*3.6,v+playerDir*3.6)*.12);
        vec3 o=c*light+self+gloss*keyLight*shade*pow(max(0.,dot(reflect(ray,n),sun)),14.);
        gl_FragColor=vec4(alpine(o,P),1.);
      }`});
  const mesh=(material,index,fields)=>{
    const g=new Geometry();
    for(const [name,[values,n]] of Object.entries(fields))g.setAttribute(name,new Attribute(values instanceof Float32Array?values:new Float32Array(values),n));
    if(index)g.setIndex(index);
    return new Mesh(g,material);
  };

  // --- The ground ---
  // Station-lined strips meet the road; the grid sinks out of sight beneath them.
  const sunk=(seat)=>{
    if(seat.r>32)return 0;
    if(seat.d<mouth||seat.d>exit)return 0;
    return 2.4*(1-ease((abs(seat.l)-width(seat.d)-6)/4.6));
  };
  // The hole in the grid at a tunnel's mouth, which its portal and cap fill.
  const portals=[[mouth,-1],[exit,1]].map(([gate,way])=>{const h=heading(gate);return {gate,way,x:east(gate),z:south(gate),s:sin(h),c:cos(h)}});
  const atPortal=(x,z)=>portals.some(p=>{const u=x-p.x,v=z-p.z,b=p.way*(u*p.s-v*p.c);return b>-2&&b<7.5&&abs(u*p.c+v*p.s)<13});
  function tile(i,j){
    const n=TILE/STEP+1,m=n+2,y=new Float32Array(m*m),low=new Float32Array(m*m),x0=WEST+i*TILE,z0=NORTH+j*TILE;
    for(let b=0;b<m;b++)for(let a=0;a<m;a++){
      const x=x0+(a-1)*STEP,z=z0+(b-1)*STEP,seat=nearest(x,z),k=b*m+a;
      y[k]=terrain(x,z,seat);low[k]=sunk(seat);
    }
    const pos=new Float32Array(n*n*3),norm=new Float32Array(n*n*3),cover=new Float32Array(n*n*4),index=[];
    for(let b=0;b<n;b++)for(let a=0;a<n;a++){
      const x=x0+a*STEP,z=z0+b*STEP,k=(b+1)*m+a+1,q=b*n+a;
      const u=(y[k-1]-y[k+1])/(2*STEP),v=(y[k-m]-y[k+m])/(2*STEP),r=1/hypot(u,1,v);
      pos.set([x,y[k]-low[k],z],q*3);norm.set([u*r,r,v*r],q*3);cover.set(coverAt(x,z),q*4);
      if(a&&b){
        const quad=[q-n-1,q-n,q,q-1];
        if(portals.some(p=>hypot(x-p.x,z-p.z)<40)&&[[x-STEP,z-STEP],[x,z-STEP],[x,z],[x-STEP,z]].some(c=>atPortal(...c)))continue;
        index.push(quad[0],quad[2],quad[1],quad[0],quad[3],quad[2]);
      }
    }
    const t=mesh(nearMat,index,{position:[pos,3],normal:[norm,3],cover:[cover,4]});
    t.name="Furka Pass / ground";t.visible=false;
    return t;
  }
  function coverAt(x,z,gravel=0){
    const u=x-terrace.x,v=z-terrace.z,along=-(u*terrace.ux+v*terrace.uz),side=abs(u*terrace.uz-v*terrace.ux);
    if(along>-14&&along<78&&side<40)gravel=max(gravel,ease((along+14)/6)*ease((78-along)/12)*ease((40-side)/6));
    return [level(land.ice,x,z),level(land.rock,x,z),level(land.wet,x,z),gravel];
  }
  // All the mountains at 25 m, dropped a little under the road.
  let far=null;
  function mountains(){
    const {wide,deep,west,north,cell}=land,y=land.y,pos=new Float32Array(wide*deep*3),norm=new Float32Array(wide*deep*3),cover=new Float32Array(wide*deep*4),index=new Uint32Array((wide-1)*(deep-1)*6);
    let q=0;
    for(let j=0;j<deep;j++)for(let i=0;i<wide;i++){
      const k=j*wide+i,x=west+i*cell,z=north+j*cell;
      const u=(y[j*wide+max(0,i-1)]-y[j*wide+min(wide-1,i+1)])/(2*cell),v=(y[max(0,j-1)*wide+i]-y[min(deep-1,j+1)*wide+i])/(2*cell),r=1/hypot(u,1,v);
      pos[3*k]=x;pos[3*k+1]=y[k]-6*(1-ease((land.far[k]-16)/26));pos[3*k+2]=z;
      norm[3*k]=u*r;norm[3*k+1]=r;norm[3*k+2]=v*r;
      cover[4*k]=land.ice[k];cover[4*k+1]=land.rock[k];cover[4*k+2]=land.wet[k];
      if(i&&j){index.set([k-wide-1,k,k-wide,k-wide-1,k-1,k],q);q+=6}
    }
    const m=mesh(farMat,null,{position:[pos,3],normal:[norm,3],cover:[cover,4]});
    m.geometry.setIndex(new Attribute(index,1));m.name="Furka Pass / mountains";m.frustumCulled=false;
    // Out of the shadow pass: only the near ground casts or needs one.
    m.layers.set(7);
    const p=[],lane=[],fan=[];
    let row=null;
    for(let d=mouth+4;d<=exit-4;d+=9){
      const w=width(d),here=p.length/3;
      for(const [l,drop] of [[-w-6.5,2.4],[-w-1.4,.3],[-w,.22],[w,.22],[w+1.4,.3],[w+6.5,2.4]]){
        const o=place(d,l);
        if(drop>2)o.y=clamp(level(land.y,o.x,o.z)-1,o.y-3,o.y+3);
        p.push(o.x,o.y-(drop>2?0:drop),o.z);lane.push(sign(l)*(abs(l)-w+7),0);
      }
      if(row!==null)for(let i=0;i<5;i++)fan.push(row+i,row+i+1,here+i+1,row+i,here+i+1,here+i);
      row=here;
    }
    const ribbon=mesh(ribbonMat,fan,{position:[p,3],lane:[lane,2]});
    ribbon.name="Furka Pass / road far off";ribbon.frustumCulled=false;ribbon.layers.set(7);
    const wet=[],hoop=[],N=40;
    wet.push(lake.x,lake.y,lake.z);
    for(let i=0;i<N;i++)wet.push(lake.x+lake.rx*1.25*cos(i*2*PI/N),lake.y,lake.z+lake.rz*1.25*sin(i*2*PI/N));
    for(let i=0;i<N;i++)hoop.push(0,1+i,1+(i+1)%N);
    const pool=mesh(waterMat,hoop,{position:[wet,3]});pool.name="Furka Pass / glacier lake";pool.layers.set(7);
    far=new Group();far.add(m,ribbon,pool);root.add(far);far.updateMatrixWorld(true);
  }

  // --- Things that stand on it ---
  // A bag of faces. Corners are {x,y,z}; `st` are metres over the face.
  function bag(){
    const pos=[],ink=[],seat=[];
    const face=(a,b,c,d,colour,tag=PLAIN,st=[[0,0],[1,0],[1,1],[0,1]])=>{
      const v=[a,b,c,d];
      for(const i of [0,1,2,0,2,3]){pos.push(v[i].x,v[i].y,v[i].z);ink.push(colour[0],colour[1],colour[2],tag);seat.push(st[i][0],st[i][1])}
    };
    // A box in a frame `at(u,v,y)`, from corner to corner.
    const box=(at,u0,u1,v0,v1,y0,y1,colour,tag=PLAIN,off=0)=>{
      const p=(u,v,y)=>at(u,v,y),U=u1-u0,V=v1-v0,Y=y1-y0,s=(w,h,o=0)=>[[off+o,y0],[off+o+w,y0],[off+o+w,y0+h],[off+o,y0+h]];
      face(p(u0,v0,y0),p(u1,v0,y0),p(u1,v0,y1),p(u0,v0,y1),colour,tag,s(U,Y));
      face(p(u1,v1,y0),p(u0,v1,y0),p(u0,v1,y1),p(u1,v1,y1),colour,tag,s(U,Y));
      face(p(u0,v1,y0),p(u0,v0,y0),p(u0,v0,y1),p(u0,v1,y1),colour,tag,s(V,Y,3));
      face(p(u1,v0,y0),p(u1,v1,y0),p(u1,v1,y1),p(u1,v0,y1),colour,tag,s(V,Y,3));
      face(p(u0,v0,y1),p(u1,v0,y1),p(u1,v1,y1),p(u0,v1,y1),colour,tag,[[off,0],[off+U,0],[off+U,V],[off,V]]);
    };
    const done=name=>{const m=mesh(worksMat,null,{position:[pos,3],ink:[ink,4],seat:[seat,2]});m.name=name;return m};
    return {pos,face,box,done};
  }
  const frame=(o,h)=>(u,v,y)=>({x:o.x+u*sin(h)+v*cos(h),y:o.y+y,z:o.z-u*cos(h)+v*sin(h)});

  // Every sign comes off one sheet, painted once.
  const plates={},sheet=document.createElement("canvas");
  let signMat=null;
  function paint(){
    if(signMat)return;
    sheet.width=2048;sheet.height=2048;
    const c=sheet.getContext("2d"),font=(w,s)=>c.font=`${w} ${s}px "Helvetica Neue",Arial,sans-serif`;
    c.textBaseline="middle";
    const cell=(name,x,y,w,h,draw)=>{plates[name]=[x/2048,1-(y+h)/2048,(x+w)/2048,1-y/2048];c.save();c.beginPath();c.rect(x,y,w,h);c.clip();c.translate(x,y);draw(w,h);c.restore()};
    // Swiss main roads: white on blue, with a white rim. Motorways alone are green.
    const blue="#0b4ea2",board=(w,h,colour=blue)=>{c.fillStyle="#f4f6f5";c.fillRect(0,0,w,h);c.fillStyle=colour;c.beginPath();c.roundRect?.(9,9,w-18,h-18,16);c.fill();c.fillStyle="#fff"};
    const list=(rows,route)=>(w,h)=>{
      board(w,h);
      rows.forEach(([a,b],i)=>{const y=(route?122:0)+(h-(route?122:0))*(i+.5)/rows.length;font(600,72);c.textAlign="left";c.fillText(a,44,y);c.textAlign="right";c.fillText(b,w-44,y)});
      if(route){c.fillStyle="#fff";c.fillRect(44,34,116,76);c.fillStyle=blue;c.fillRect(50,40,104,64);c.fillStyle="#fff";c.textAlign="center";font(700,56);c.fillText(route,102,74)}
    };
    cell("start",0,0,760,440,list([["Furkapass","8 km"],["Realp","14 km"],["Andermatt","24 km"]],"19"));
    cell("down",780,0,760,330,list([["Realp","6 km"],["Andermatt","16 km"]],"19"));
    cell("finish",0,460,760,330,list([["Andermatt","9 km"],["Autumn Valley","Tunnel"]],"19"));
    const name=(text,small)=>(w,h)=>{board(w,h);c.textAlign="center";font(600,small?92:112);c.fillText(text,w/2,small?h*.36:h/2+4);if(small){font(500,70);c.fillText(small,w/2,h*.74)}};
    cell("gletsch",780,350,560,200,name("Gletsch"));
    cell("summit",780,570,700,270,name("Furkapass","2429 m"));
    cell("belvedere",0,810,760,260,name("Belvédère","Rhonegletscher"));
    cell("tiefenbach",780,860,620,200,name("Tiefenbach"));
    cell("realp",0,1090,560,200,name("Realp"));
    // A warning triangle with a hairpin bend, and the arrows on the bend itself.
    for(const way of [-1,1])cell("bend"+way,1560,way<0?0:300,300,280,(w,h)=>{
      c.clearRect(0,0,w,h);c.lineJoin="round";
      c.beginPath();c.moveTo(w/2,26);c.lineTo(w-24,h-26);c.lineTo(24,h-26);c.closePath();c.fillStyle="#fff";c.strokeStyle="#c8102e";c.lineWidth=34;c.stroke();c.fill();
      c.translate(w/2,h*.64);c.scale(way,1);c.strokeStyle="#111";c.lineWidth=17;c.lineCap="butt";
      c.beginPath();c.moveTo(-26,54);c.lineTo(-26,-14);c.arc(0,-14,26,PI,0);c.lineTo(26,20);c.stroke();
      c.fillStyle="#111";c.beginPath();c.moveTo(4,16);c.lineTo(48,16);c.lineTo(26,50);c.fill();
    });
    for(const way of [-1,1])cell("arrow"+way,1560,way<0?600:800,400,180,(w,h)=>{
      c.fillStyle="#fff";c.fillRect(0,0,w,h);c.fillStyle="#141414";c.translate(w/2,h/2);c.scale(way,1);
      for(const o of [-130,0,130]){c.beginPath();c.moveTo(o-46,-78);c.lineTo(o-2,-78);c.lineTo(o+50,0);c.lineTo(o-2,78);c.lineTo(o-46,78);c.lineTo(o+6,0);c.fill()}
    });
    cell("hotel",0,1310,1024,220,(w,h)=>{c.clearRect(0,0,w,h);c.fillStyle="#d8301f";c.textAlign="center";c.font='700 200px Georgia,"Times New Roman",serif';c.save();c.translate(w/2,h/2+8);c.scale(1.18,1);c.fillText("H O T E L",0,0);c.restore()});
    cell("restaurant",0,1550,2048,210,(w,h)=>{c.fillStyle="#1d3b27";c.fillRect(0,0,w,h);c.fillStyle="#d8b53a";c.textAlign="center";c.font='700 92px Georgia,"Times New Roman",serif';c.fillText("GLETSCHER - RESTAURANT",w/2,60);c.fillText("—   BELVÉDÈRE   —",w/2,156)});
    cell("clock",1420,1090,200,200,(w,h)=>{c.clearRect(0,0,w,h);c.fillStyle="#d52b1e";c.fillRect(0,0,w,h);c.fillStyle="#fff";c.fillRect(82,40,36,120);c.fillRect(40,82,120,36)});
    const map=new Texture(sheet);map.anisotropy=8;
    signMat=new Material({side:DoubleSide,uniforms:{...uniforms,board:{value:map}},
      vertexShader:`varying vec3 P;varying vec2 at;void main(){P=position;at=uv;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);}`,
      fragmentShader:T.light+air+`uniform sampler2D board;uniform float lampsOn;varying vec3 P;varying vec2 at;
        void main(){vec4 t=texture2D(board,at);if(t.a<.5)discard;
          float facing=lampsOn*exp(-distance(P,playerPos)*.012)*max(0.,dot(normalize(P-playerPos),playerDir));
          gl_FragColor=vec4(alpine(t.rgb*t.rgb*(bounce*1.15+keyLight*.42+.55*facing),P),1.);}`});
  }
  function plate(name,corners){
    // Corners run anticlockwise from the lower left, as read.
    const [a,b,c,d]=plates[name],pos=[],uv=[],q=[[a,b],[c,b],[c,d],[a,d]];
    for(const i of [0,1,2,0,2,3]){pos.push(corners[i].x,corners[i].y,corners[i].z);uv.push(...q[i])}
    const m=mesh(signMat,null,{position:[pos,3],uv:[uv,2]});m.name="Furka Pass / sign";return m;
  }
  // A board on two posts beside the road, facing traffic that travels `way`.
  function post(group,b,name,d,l,w,h,foot,way=1,posts=2){
    const o=place(d,l),turn=heading(d)+(way<0?PI:0);
    o.y=max(ground(d,l),height(d)-.4);
    const at=frame(o,turn);
    group.add(plate(name,[at(0,-w/2,foot),at(0,w/2,foot),at(0,w/2,foot+h),at(0,-w/2,foot+h)]));
    for(const v of posts===2?[-w*.36,w*.36]:[0])b.box(at,.03,.11,v-.045,v+.045,-1.2,foot+h*.96,steel,STEEL);
    b.box(at,.012,.03,-w/2,w/2,foot,foot+h,[.4,.42,.43],STEEL);
  }

  // The hotel stands inside the last hairpin, its rounded restaurant towards the bend.
  function hotel(){
    paint();
    const group=new Group(),b=bag(),{x,z,y,ux,uz}=terrace;
    // u runs towards the bend, v to its left, y up.
    const at=(u,v,h)=>({x:x+ux*u-uz*v,y:y+h,z:z+uz*u+ux*v});
    const stone=[.50,.465,.40],trim=[.66,.64,.58],roof=[.60,.63,.66],green=[.05,.16,.085],red=[.36,.055,.04],cream=[.80,.78,.71];
    const BACK=-52,FRONT=-9,HALF=7.6,FLOOR=3.25,TOP=4*FLOOR+.8;
    b.box(at,BACK,FRONT,-HALF,HALF,-3,TOP,stone,MASONRY);
    for(const h of [.8+FLOOR,TOP])b.box(at,BACK-.18,FRONT+.18,-HALF-.18,HALF+.18,h-.16,h+.1,trim,PLASTER);
    // Corner stones.
    for(const u of [BACK,FRONT])for(const v of [-HALF,HALF])for(let i=0;i<15;i++){const s=i%2?.62:.95;b.box(at,u-(u===BACK?.05:s),u+(u===BACK?s:.05),v-(v<0?.05:s),v+(v<0?s:.05),i*.92-.4,i*.92+.44,trim,GRANITE)}
    const windowAt=(p,q,w,h,shut)=>{
      // `p(a,out,y)` runs along a wall; shutters stand open or are closed.
      b.box((u,v,e)=>p(u,v,e),q-w/2-.14,q+w/2+.14,-.02,.07,h-.16,h+1.86,trim,PLASTER);
      const f=[p(q-w/2,.09,h),p(q+w/2,.09,h),p(q+w/2,.09,h+1.7),p(q-w/2,.09,h+1.7)];
      if(shut)b.box(p,q-w/2,q+w/2,.07,.12,h,h+1.7,green,RED);
      else{b.face(...f,[1,1,1],GLASS,[[.0,0],[1,0],[1,1.5],[0,1.5]]);for(const s of [-1,1])b.box(p,q+s*(w/2+.36)-.3,q+s*(w/2+.36)+.3,.03,.1,h-.02,h+1.72,green,RED)}
    };
    const sideWall=s=>(a,out,h)=>at(a,s*(HALF+out),h),gable=u=>(a,out,h)=>at(u+(u===FRONT?out:-out),a,h);
    for(const s of [-1,1])for(let f=0;f<4;f++)for(let i=0;i<13;i++){
      const u=BACK+2.6+i*3.15;
      if(f===0&&i%5===2){b.box(sideWall(s),u-.75,u+.75,0,.1,-.1,2.5,red,RED);continue}
      windowAt(sideWall(s),u,1.05,1.5+f*FLOOR,(i*7+f*5+s)%6===0);
    }
    for(let f=0;f<4;f++)for(const v of [-4.6,0,4.6]){windowAt(gable(BACK),v,1.05,1.5+f*FLOOR,f===3);if(f>1)windowAt(gable(FRONT),v,1.05,1.5+f*FLOOR+(f===3?.25:0),false)}
    // Mansard roof in tin, with dormers.
    const eave=.75,knee=3.6,inset=1.5,ridge=5.4;
    const ring=(o,h)=>[at(BACK-o,-HALF-o,h),at(FRONT+o,-HALF-o,h),at(FRONT+o,HALF+o,h),at(BACK-o,HALF+o,h)];
    const r0=ring(eave,TOP),r1=ring(-inset,TOP+knee),L=FRONT-BACK;
    for(let i=0;i<4;i++){const j=(i+1)%4,w=i%2?2*HALF:L;b.face(r0[i],r0[j],r1[j],r1[i],roof,ZINC,[[0,0],[w,0],[w-1.5,4],[1.5,4]])}
    b.face(...ring(eave,TOP-.02),[.3,.3,.3]);
    const p0=at(BACK+HALF,0,TOP+ridge),p1=at(FRONT-HALF,0,TOP+ridge);
    b.face(r1[0],r1[1],p1,p0,roof,ZINC,[[0,0],[L,0],[L-6,6],[6,6]]);b.face(r1[2],r1[3],p0,p1,roof,ZINC,[[0,0],[L,0],[L-6,6],[6,6]]);
    b.face(r1[1],r1[2],p1,p1,roof,ZINC,[[0,0],[12,0],[6,6],[6,6]]);b.face(r1[3],r1[0],p0,p0,roof,ZINC,[[0,0],[12,0],[6,6],[6,6]]);
    const dormer=(p,q)=>{
      b.box(p,q-.85,q+.85,-1.7,.1,TOP+.55,TOP+2.35,roof,ZINC);
      b.face(p(q-.55,.12,TOP+.8),p(q+.55,.12,TOP+.8),p(q+.55,.12,TOP+2.1),p(q-.55,.12,TOP+2.1),[1,1,1],GLASS,[[0,0],[1,0],[1,1],[0,1]]);
      const a=TOP+2.35,h=TOP+3.05;
      b.face(p(q-1.05,.3,a),p(q,.3,h),p(q,-2.3,h),p(q-1.05,-2.3,a),roof,ZINC);b.face(p(q+1.05,.3,a),p(q,.3,h),p(q,-2.3,h),p(q+1.05,-2.3,a),roof,ZINC);
      b.face(p(q-1.05,.3,a),p(q+1.05,.3,a),p(q,.3,h),p(q,.3,h),roof,ZINC);
    };
    for(const s of [-1,1])for(let i=0;i<8;i++)dormer(sideWall(s),BACK+4+i*5);
    for(const u of [FRONT,BACK])for(const v of u===FRONT?[-3.8,0,3.8]:[0])dormer(gable(u),v);
    for(const u of [BACK+12,FRONT-13])b.box(at,u-.6,u+.6,-.9,.9,TOP+4,TOP+7,[.44,.40,.36],MASONRY);
    b.box(at,FRONT-7.66,FRONT-7.58,-.04,.04,TOP+5,TOP+9.6,pale,STEEL);
    // The restaurant: two rounded floors, red boards below glass.
    const R=HALF+.5,N=22,arc=(k,r)=>{const a=-PI/2+PI*k/N;return [FRONT+.6+r*cos(a)*1.06,r*sin(a)]},step=PI*R/N;
    const band=(h0,h1,r0_,r1_,colour,tag,scale=1)=>{for(let k=0;k<N;k++){const [a,c]=arc(k,r0_),[d,e]=arc(k+1,r0_),[f,g]=arc(k+1,r1_),[i,j]=arc(k,r1_);b.face(at(a,c,h0),at(d,e,h0),at(f,g,h1),at(i,j,h1),colour,tag,[[k*step*scale,h0*scale],[(k+1)*step*scale,h0*scale],[(k+1)*step*scale,h1*scale],[k*step*scale,h1*scale]])}};
    band(-3,.7,R,R,stone,MASONRY);band(.7,1.5,R,R,red,RED);
    for(let k=0;k<N;k++){
      const [a,c]=arc(k+.07,R-.02),[d,e]=arc(k+.93,R-.02);
      for(const [h0,h1,shut] of [[1.5,3.05,k%5===3],[4.55,6.1,k%4===1]])b.face(at(a,c,h0),at(d,e,h0),at(d,e,h1),at(a,c,h1),shut?cream:[1,1,1],shut?PLASTER:GLASS,[[.5,0],[1.5,0],[1.5,1],[.5,1]]);
      const [f,g]=arc(k,R),[i,j]=arc(k,R+.09),[m,o]=arc(k+.07,R+.09);
      b.face(at(i,j,.7),at(m,o,.7),at(m,o,6.2),at(i,j,6.2),red,PLASTER);
    }
    band(3.05,4.55,R+.02,R+.02,red,RED);band(3.6,3.74,R+.3,R+.3,trim,PLASTER);band(3.74,3.74,R,R+.3,trim,PLASTER);
    band(6.1,6.3,R+.02,R+.02,red,RED);
    band(7.35,7.35,0,R+.2,[.30,.29,.28],PLASTER);
    b.box(at,FRONT,FRONT+.7,-R,R,-2,7.35,stone,MASONRY);
    for(let k=0;k<=N;k++){const [a,c]=arc(k,R-.1);b.box((u,v,h)=>at(a+u,c+v,h),-.03,.03,-.03,.03,7.35,8.3,[.2,.2,.2],STEEL)}
    band(8.24,8.32,R-.1,R-.1,[.2,.2,.2],STEEL);band(7.8,7.85,R-.1,R-.1,[.2,.2,.2],STEEL);
    group.add(b.done("Hotel Belvédère"));
    // Its green name board follows the curve; the red letters stand on the gable.
    const [a0,b0,a1,b1]=plates.restaurant,pos=[],uv=[];
    for(let k=0;k<N;k++){
      const [a,c]=arc(k,R+.12),[d,e]=arc(k+1,R+.12),s=t=>mix(a1,a0,t/N);
      for(const [p,u,h,w] of [[a,c,6.25,k],[d,e,6.25,k+1],[d,e,7.36,k+1],[a,c,6.25,k],[d,e,7.36,k+1],[a,c,7.36,k]]){const o=at(p,u,h);pos.push(o.x,o.y,o.z);uv.push(s(w),h<7?b0:b1)}
    }
    const banner=mesh(signMat,null,{position:[pos,3],uv:[uv,2]});banner.name="Hotel Belvédère / board";group.add(banner);
    group.add(plate("hotel",[at(FRONT+.22,4.9,9.75),at(FRONT+.22,-4.9,9.75),at(FRONT+.22,-4.9,11.35),at(FRONT+.22,4.9,11.35)]));
    return group;
  }
  // A plain stone or timber house of the valley.
  function house(b,d,l,L,W,floors,colour,tag,turn=0){
    const o=place(d,l),h=heading(d)+turn;o.y=ground(d,l)-.2;
    const at=frame(o,h),H=floors*2.8+.6,roof=[.33,.32,.31],pitch=W*.36;
    b.box(at,-L/2,L/2,-W/2,W/2,-4,H,colour,tag);
    const e=.7,q=(u,v,y)=>at(u,v,y);
    for(const s of [-1,1])b.face(q(-L/2-e,s*(W/2+e),H-.3),q(L/2+e,s*(W/2+e),H-.3),q(L/2+e,0,H+pitch),q(-L/2-e,0,H+pitch),roof,GRANITE,[[0,0],[L,0],[L,W/2],[0,W/2]]);
    for(const u of [-L/2,L/2])b.face(q(u,-W/2,H),q(u,W/2,H),q(u,0,H+pitch-.3),q(u,0,H+pitch-.3),colour,tag,[[0,H],[W,H],[W/2,H+pitch],[W/2,H+pitch]]);
    for(let f=0;f<floors;f++)for(const s of [-1,1])for(let u=-L/2+1.6;u<L/2-1;u+=2.7){
      b.box((a,v,y)=>q(a,s*v,y),u-.62,u+.62,W/2,W/2+.05,1.1+f*2.8,2.6+f*2.8,[.66,.64,.58],PLASTER);
      b.face(q(u-.45,s*(W/2+.07),1.22+f*2.8),q(u+.45,s*(W/2+.07),1.22+f*2.8),q(u+.45,s*(W/2+.07),2.48+f*2.8),q(u-.45,s*(W/2+.07),2.48+f*2.8),[1,1,1],GLASS,[[0,0],[1,0],[1,1],[0,1]]);
      for(const k of [-1,1])b.box((a,v,y)=>q(a,s*v,y),u+k*.8-.17,u+k*.8+.17,W/2,W/2+.06,1.2+f*2.8,2.5+f*2.8,[.30,.06,.045],RED);
    }
  }
  // What stands once along the road: [from station, to station, builder].
  const sites=[
    [belvedere-60,belvedere+60,hotel],
    [470,560,()=>{const g=new Group(),b=bag();
      house(b,560,-46,34,12,3,[.56,.53,.47],MASONRY,.2);house(b,630,-34,13,9,2,[.60,.57,.50],PLASTER,-.3);house(b,470,38,12,8,1,[.50,.47,.42],MASONRY,.5);
      g.add(b.done("Gletsch"));return g}],
    [summit+20,summit+90,()=>{const g=new Group(),b=bag();house(b,summit+70,-34,15,9,2,[.52,.49,.44],MASONRY,.1);g.add(b.done("Furka summit"));return g}],
    [10930,11030,()=>{const g=new Group(),b=bag();house(b,11000,-32,20,11,3,[.52,.48,.43],MASONRY,.05);house(b,10950,-30,10,7,1,[.24,.15,.09],PLASTER,.3);g.add(b.done("Tiefenbach"));return g}],
    [13350,13560,()=>{const g=new Group(),b=bag();
      for(const [d,l,L,W,f,c,t,r] of [[13360,-30,12,9,2,[.62,.60,.55],PLASTER,.1],[13410,-44,11,8,2,[.25,.16,.10],PLASTER,-.2],[13455,-28,14,9,3,[.66,.63,.56],PLASTER,.05],[13500,-46,10,8,2,[.27,.17,.10],PLASTER,.4],[13470,34,12,8,2,[.60,.58,.53],PLASTER,-.1],[13545,-31,11,8,2,[.52,.49,.44],MASONRY,.2]])house(b,d,l,L,W,f,c,t,r);
      g.add(b.done("Realp"));return g}]
  ];
  const boards=[["start",60,1,4.4,2.55,1.9,1],["gletsch",400,1,2.6,.93,1.8,1],["belvedere",belvedere-165,1,3.3,1.13,1.9,1],["summit",summit+45,1,3.2,1.23,1.9,1],["summit",summit+45,-1,3.2,1.23,1.9,-1],
    ["down",summit+330,1,4.2,1.82,1.9,1],["tiefenbach",10880,1,2.9,.94,1.8,1],["realp",13280,1,2.6,.93,1.8,1],["finish",14300,1,4.2,1.82,1.9,1]];
  for(const [d,way] of hairpins){
    boards.push(["bend"+way,d-150,1,1.05,.98,1.6,1,1],["bend"+(-way),d+150,-1,1.05,.98,1.6,-1,1]);
    for(const o of [-26,-9,9,26])boards.push(["arrow"+(o<0?way:way),d+o,-way,1.7,.76,.95,o<=0?1:-1,2]);
  }

  // --- The road, 80 m at a time ---
  // What edges the road here: kerb stones uphill, a wall or a rail where it falls away.
  const falls=(d,s)=>{const p=place(d,s*(width(d)+13));return wild(p.x,p.z)-height(d)};
  const edges=new Map();
  function edgeOf(cell,s){
    const k=cell*2+(s>0);
    if(edges.has(k))return edges.get(k);
    const d=cell*16+8,drop=falls(d,s),bend=hairpins.some(([at,way])=>abs(d-at)<92&&s===-way);
    const value=d<mouth+14||d>exit-14?"none":bend?"wall":drop<-5?(noise(cell/9,s*7)>.52?"wall":"rail"):drop<-1.4?"stones":"kerb";
    edges.set(k,value);
    return value;
  }
  const cols=[-4.585,-3.96,-2,0,2,3.96,4.585];
  const rings=[-.12,.35,1.2,2.6,4.8,7.4,10,13];
  function block(id){
    const start=id*BLOCK,end=start+BLOCK,from=max(start,mouth),to=min(end,exit),group=new Group(),rand=random(imul(id+7717,69621));
    group.name="Furka Pass "+id;
    if(to<=from)return group;
    // Asphalt, in the game's own material. Its verge is kept plain past the white line.
    const lane=new T.Builder();
    let last=null;
    for(let d=from;;d=min(to,d+2)){
      const first=lane.pos.length/3,pad=extra(d);
      for(const [j,c] of cols.entries()){
        const l=c+sign(c)*pad*min(1,abs(c)/3.96),u=sign(c)*min(4.02,abs(c));
        lane.vertex(place(d,l,-.00117*l*l),u,d,[0,0,-40-(l-u)]);
        if(last!=null&&j)lane.quad(last+j-1,last+j,first+j,first+j-1);
      }
      last=first;
      if(d>=to)break;
    }
    group.add(T.chunk(0,game.materials,[{name:"road",packet:lane.packet()}]));
    // The ground beside it, in rows square to the road.
    const pos=[],norm=[],cover=[],index=[];
    const lay=(p,n,c)=>{pos.push(p.x,p.y,p.z);norm.push(...n);cover.push(...c);return pos.length/3-1};
    const normal=(x,z)=>{const e=1.6,u=terrain(x-e,z)-terrain(x+e,z),v=terrain(x,z-e)-terrain(x,z+e),r=1/hypot(u,2*e,v);return [u*r,2*e*r,v*r]};
    for(const s of [-1,1]){
      let before=null;
      for(let d=from;;d=min(to,d+4)){
        const w=width(d),row=[];
        for(const [i,o] of rings.entries()){
          const a=i?w+o:5.7+extra(d)-EXTRA,p=place(d,s*a),seat={d,l:s*a,r:a};
          p.y=i?terrain(p.x,p.z,seat)+(o<9?.35*(noise(p.x/2.7,p.z/2.7)-.5)*ease((o-.4)/3):0)-(i===rings.length-1?1.7:0):p.y-.12;
          const m=i<2?[0,1,0]:normal(p.x,p.z);
          row.push(lay(p,m,coverAt(p.x,p.z,(i<3?1:i===3?.42:0))));
        }
        if(before)for(let i=1;i<row.length;i++)index.push(before[i-1],before[i],row[i],before[i-1],row[i],row[i-1]);
        before=row;
        if(d>=to)break;
      }
    }
    // The hill over a tunnel's mouth, and the rock on both sides of the portal.
    for(const {gate,way} of portals){
      if(!(gate>=start&&gate<end||gate===end&&gate===exit&&to===exit))continue;
      const xs=[];for(let l=-26;l<=26;l+=2)xs.push(l);
      // It starts under the lintel, and on either side meets the ground outside.
      const capAt=(b,l)=>{
        const p=place(gate+way*b,l),inside=terrain(p.x,p.z,{d:gate+way*max(b,.5),l,r:abs(l)});
        if(b<1)p.y=abs(l)<=13?height(gate)+9.7:terrain(p.x,p.z,{d:gate-way*.01,l,r:abs(l)});
        else p.y=max(inside,height(gate)+9.9)+(b<14?.14:-1);
        return p;
      };
      let before=null;
      for(const b of [.2,1.4,3,6,10,13,16,19]){
        const row=xs.map(l=>{const p=capAt(b,l);return lay(p,normal(p.x,p.z),coverAt(p.x,p.z))});
        if(before)for(let i=1;i<row.length;i++)index.push(before[i-1],before[i],row[i],before[i-1],row[i],row[i-1]);
        before=row;
      }
      const h=heading(gate),out=[-way*sin(h),.15,way*cos(h)];
      for(let i=1;i<xs.length;i++){
        const near=min(abs(xs[i-1]),abs(xs[i]));if(near<12||near>17)continue;
        const q=[xs[i-1],xs[i]].flatMap(l=>{const foot=place(gate+way*.2,l,-4);return [lay(foot,out,[0,1,0,0]),lay(capAt(.2,l),out,[0,1,0,0])]});
        index.push(q[0],q[2],q[3],q[0],q[3],q[1]);
      }
    }
    const strip=mesh(nearMat,index,{position:[pos,3],normal:[norm,3],cover:[cover,4]});
    strip.name="Furka Pass / verge";group.add(strip);

    // Walls, rails and stones along the edge; loose rock and grass behind them.
    const b=bag(),small=bag();
    for(const s of [-1,1])for(let d=start;d<end;d+=4){
      const what=edgeOf(floor(d/16),s),next=d+4;
      if(what==="none"||d<mouth+6||next>exit-6)continue;
      const line=(t,o,y)=>place(t,s*(width(t)+o),y);
      const run=(o0,y0,o1,y1,colour,tag)=>b.face(line(d,o0,y0),line(next,o0,y0),line(next,o1,y1),line(d,o1,y1),colour,tag,[[d,y0+o0],[next,y0+o0],[next,y1+o1],[d,y1+o1]]);
      if(what==="wall"){
        run(.02,-.6,.05,.78,grey,MASONRY);run(.53,.78,.62,-2.2,grey,MASONRY);
        run(-.03,.78,-.03,.92,pale,GRANITE);run(-.03,.92,.6,.92,pale,GRANITE);run(.6,.92,.6,.78,pale,GRANITE);
        for(const t of [d,next])if(edgeOf(floor((t+(t===d?-1:1))/16),s)!=="wall"){const e=[line(t,0,-.6),line(t,.6,-.6),line(t,.6,.92),line(t,0,.92)];b.face(...e,pale,GRANITE,[[0,0],[.6,0],[.6,1.5],[0,1.5]])}
      }else if(what==="rail"){
        for(const [o0,y0,o1,y1] of [[0,.42,.07,.5],[.07,.5,0,.58],[0,.58,.07,.66],[.07,.66,0,.74]])run(o0,y0,o1,y1,steel,STEEL);
        const h=heading(d);b.box(frame(place(d,s*(width(d)+.17)),h),-.05,.05,-.06,.06,-.7,.72,steel,STEEL);
      }else{
        // Square granite stones, as on the old road, or a low broken kerb uphill.
        const stones=what==="stones",gap=stones?4:2;
        for(let t=d;t<next;t+=gap){
          const g=(stones?.30:.30+.32*rand())/2,h=stones?.68:.12+.24*rand()**2,q=frame(place(t+(stones?0:rand()*.8),s*(width(t)+.26+(stones?0:.25*rand()))),heading(t)+(stones?0:rand()*.8-.4));
          b.box(q,-g*(stones?1:1.5),g*(stones?1:1.5),-g,g,-.5,h,stones?pale:grey,GRANITE,t);
        }
      }
    }
    // Close the hollow kerbs of a tunnel where they end at its mouth.
    for(const {gate,way} of portals)if(gate>=from&&gate<=to)for(const s of [-1,1]){
      const at=(l,y)=>place(gate+way*.06,s*l,y),low=width(gate)-.1;
      b.face(at(low,-1),at(7.1,-1),at(7.1,.95),at(low,.95),pale,GRANITE,[[0,0],[2,0],[2,2],[0,2]]);
    }
    for(const s of [-1,1]){
      // Reflector posts, and tall poles that show the edge under snow.
      for(let d=ceil(start/40)*40;d<end;d+=40){
        if(d<mouth+8||d>exit-8)continue;
        const q=frame(place(d,s*(width(d)+.85)),heading(d));
        small.box(q,-.03,.03,-.03,.03,-.9,2.5,[.60,.33,.10],PLASTER);small.box(q,-.034,.034,-.034,.034,2.05,2.32,[.06,.06,.06]);
        const p=frame(place(d+20,s*(width(d+20)-.45)),heading(d+20));
        small.box(p,-.05,.05,-.06,.06,-.3,.98,[.82,.82,.79],PLASTER);small.box(p,-.053,.053,-.063,.063,.66,.84,[.03,.03,.03]);
        small.box(p,-.058,.058,-.026,.026,.70,.80,s>0?[1,.62,.12]:[.9,.9,.9],CAT);
      }
      for(let i=0;i<30;i++){
        const d=start+rand()*BLOCK,o=1.4+20*rand()**1.7,l=s*(width(d)+o);
        if(d<mouth+8||d>exit-8)continue;
        const p=place(d,l),n=nearest(p.x,p.z);
        if(abs(n.l)<width(n.d)+1.1||n.d<mouth+4||n.d>exit-4)continue;
        const r=.16+(o>5?1.5:.5)*rand()**3.2,y=terrain(p.x,p.z);
        if(abs(terrain(p.x+1.5,p.z)-y)+abs(terrain(p.x,p.z+1.5)-y)>1.5)continue;
        const turn=rand()*6.28,k=m=>.70+.55*hash(m+i*13,floor(d));
        const at=(m,q,h)=>({x:p.x+cos(turn+m*PI/3)*r*q*k(m%6+(h*20|0)),y:y-.12*r+r*h*k(m%6+(h*50|0)),z:p.z+sin(turn+m*PI/3)*r*q*k(m%6+(h*20|0))}),tone=.32+.13*rand();
        const tint=[tone,tone*.985,tone*.95],tiers=[[1,-.6],[1.08,.12],[.86,.52],[.42,.76]];
        for(let q=0;q<3;q++)for(let m=0;m<6;m++)small.face(at(m,...tiers[q]),at(m+1,...tiers[q]),at(m+1,...tiers[q+1]),at(m,...tiers[q+1]),tint,GRANITE);
        for(const m of [0,2,4])small.face(at(m,.42,.76),at(m+1,.42,.76),at(m+2,.42,.76),{x:p.x,y:y+r*.74,z:p.z},tint,GRANITE);
      }
      for(let i=0;i<260;i++){
        const d=start+rand()*BLOCK,o=1.2+11*rand()**1.6,l=s*(width(d)+o);
        if(d<mouth+8||d>exit-8||noise(d/9,l/6)<.4)continue;
        const p=place(d,l),n=nearest(p.x,p.z);
        if(abs(n.l)<width(n.d)+1||level(land.rock,p.x,p.z)>.4||hypot(p.x-terrace.x,p.z-terrace.z)<70&&coverAt(p.x,p.z)[3]>.1)continue;
        const y=terrain(p.x,p.z)-.05,dry=rand(),flower=rand()<.09,tone=[mix(.13,.31,dry),mix(.20,.28,dry),mix(.05,.11,dry)];
        for(let k=0;k<4;k++){
          const u=rand()*6.28,h=.16+.3*rand(),q=.2*rand(),w=.05,x=p.x+cos(u)*q,z=p.z+sin(u)*q,tip={x:x+cos(u)*h*.5,y:y+h,z:z+sin(u)*h*.5};
          small.face({x:x-sin(u)*w,y,z:z+cos(u)*w},{x:x+sin(u)*w,y,z:z-cos(u)*w},tip,tip,tone,GRASS);
          if(flower&&k<2)small.box((a,b_,c)=>({x:tip.x+a,y:tip.y+c,z:tip.z+b_}),-.03,.03,-.03,.03,-.02,.03,[[.85,.66,.08],[.82,.82,.84],[.36,.2,.62]][floor(dry*3)]);
        }
      }
    }
    paint();
    for(const [name,d,side,w,h,foot,way,posts] of boards)if(d>=start&&d<end){
      const s=side*(way<0&&name==="summit"?1:1);
      post(group,b,name,d,s*(width(d)+(name.startsWith("arrow")?1.5:1.1+w/2)),w,h,foot,way,posts);
    }
    if(b.pos.length)group.add(b.done("Furka Pass / edge"));
    if(small.pos.length){const m=small.done("Furka Pass / stones and grass");m.userData.small=true;group.add(m);group.userData.small=m}
    for(const [a,,make] of sites)if(a>=start&&a<end)group.add(make());
    return group;
  }

  // --- Streaming ---
  const tiles=new Map(),blocks=new Map(),first=floor((mouth-1)/BLOCK),final=floor((exit-1)/BLOCK),name=(i,j)=>i+","+j;
  const add=(map,k,m)=>{m.updateMatrixWorld(true);root.add(m);map.set(k,m);return m};
  const release=m=>{m.removeFromParent();m.traverse(c=>c.geometry?.dispose())};
  let view=null,steps=null,centre=null,readyFor=null;
  // Which blocks have road inside a rectangle of ground, or lie just ahead or behind.
  const inRect=[];
  for(let k=first;k<=final;k++){const d=clamp((k+.5)*BLOCK,mouth,exit);inRect[k-first]=[east(d),south(d)]}
  function plan(d){
    const i=floor((east(d)-WEST)/TILE),j=floor((south(d)-NORTH)/TILE),rect=[WEST+(i-REACH)*TILE,NORTH+(j-REACH)*TILE,WEST+(i+REACH+1)*TILE,NORTH+(j+REACH+1)*TILE],id=floor(d/BLOCK);
    const ground_=[],road=[];
    for(let r=0;r<=REACH;r++)for(let a=-r;a<=r;a++)for(let b=-r;b<=r;b++)if(max(abs(a),abs(b))===r)ground_.push([i+a,j+b]);
    for(let k=first;k<=final;k++){const [x,z]=inRect[k-first];if(k>=id-2&&k<=id+AHEAD||x>rect[0]-60&&x<rect[2]+60&&z>rect[1]-60&&z<rect[3]+60)road.push(k)}
    road.sort((a,b)=>abs(a-id-1)-abs(b-id-1));
    return {rect,ground:ground_,road,id,key:name(i,j)};
  }
  const missing=p=>p.road.find(k=>!blocks.has(k)&&k>=p.id-1&&k<=p.id+2)??p.ground.find(([i,j])=>!tiles.has(name(i,j)))??p.road.find(k=>!blocks.has(k));
  const make=(p,job)=>Array.isArray(job)?add(tiles,name(...job),tile(...job)):add(blocks,job,block(job));
  function settle(p){
    inner.value=p.rect;
    const keep=new Set(p.ground.map(([i,j])=>name(i,j)));
    for(const [k,m] of tiles){m.visible=keep.has(k);if(!keep.has(k)){const [i,j]=k.split(",").map(Number),[a,b]=p.key.split(",").map(Number);if(max(abs(i-a),abs(j-b))>REACH+1){release(m);tiles.delete(k)}}}
    const road=new Set(p.road);
    for(const [k,m] of blocks)if(!road.has(k)){release(m);blocks.delete(k)}
    readyFor=p.key;
  }
  let queue=null,rest=0;
  function send(piece){
    const {r,mainTarget,camera}=game;
    if(!r?.render||!mainTarget)return;
    const before=r.getRenderTarget(),culled=[];
    piece.traverse(m=>{if(m.isMesh){culled.push([m,m.frustumCulled]);m.frustumCulled=false}});
    r.setRenderTarget(mainTarget);
    try{r.render(piece,camera)}finally{r.setRenderTarget(before);for(const [m,was] of culled)m.frustumCulled=was}
  }
  function start(){
    if(far)return true;
    steps??=prepare();
    if(!steps.next().done)return false;
    mountains();
    return true;
  }
  return {
    kind,
    // Bright, clear air. The sun stands in the south-west, high by day.
    light(d){
      const u=uniforms,low=u.dusk.value,cloud=u.rainCloud.value,el=mix(.80,.13,low),az=mix(-.62,-1.05,low);
      u.furkaView.value=1;u.auroraView.value=0;
      u.sun.value.set(sin(az)*cos(el),sin(el),cos(az)*cos(el));
      const k=u.keyLight.value,b=u.bounce.value,m=u.mist.value;
      k.set(k.x*mix(1.5,1.2,low),k.y*mix(1.66,1.16,low),k.z*mix(1.92,1.12,low));
      b.set(b.x*mix(.95,.95,low),b.y*mix(1.06,1,low),b.z*mix(1.22,1.1,low));
      m.set(mix(m.x,mix(.60,.78,low),.8*(1-cloud)),mix(m.y,mix(.72,.60,low),.8*(1-cloud)),mix(m.z,mix(.87,.58,low),.8*(1-cloud)));
      u.forest.value=0;u.streetCount.value=0;
    },
    // Makes ready before the car arrives, a little in each frame. The first call that
    // has everything standing returns it all, so that its shaders can be compiled.
    warm(d){
      if(!start())return null;
      view=plan(d);
      const job=missing(view);
      if(job!==undefined){make(view,job);return null}
      if(readyFor!==view.key){settle(view);queue=[...far.children,...tiles.values(),...blocks.values()];rest=40;return root}
      // Then hand it to the graphics card, a piece at a time once the shaders are in.
      if(rest>0)rest--;else if(queue?.length)send(queue.pop());
      return null;
    },
    show(){shown=true;root.visible=true},
    update(d){
      if(!far){survey();steps=null;mountains()}
      const p=plan(d);
      // After a jump the whole view is laid at once; on the move, one piece a frame.
      const jump=centre===null||abs(d-centre)>220;centre=d;
      if(jump||!readyFor)for(let job;(job=missing(p))!==undefined;)make(p,job);
      const job=missing(p);
      if(job!==undefined)make(p,job);else if(readyFor!==p.key)settle(p);else{
        for(const k of blocks.keys())if(!p.road.includes(k)&&(k<p.id-3)){release(blocks.get(k));blocks.delete(k)}
      }
      const x=east(d),z=south(d);
      for(const [k,m] of blocks)if(m.userData.small){const [a,b]=inRect[k-first];m.userData.small.visible=hypot(a-x,b-z)<210}
    },
    dispose(){
      uniforms.furkaView.value=0;
      for(const map of [tiles,blocks]){for(const m of map.values())release(m);map.clear()}
      if(far)release(far);far=null;
      root.removeFromParent();
      for(const m of [nearMat,farMat,ribbonMat,waterMat,worksMat])m.dispose();
      if(signMat){signMat.uniforms.board.value.dispose?.();signMat.dispose()}
    },
    root
  };
}

// The round map: green slopes, the glacier, its lake and the hotel.
export function map(ctx,d,scale,centre,turn){
  ctx.fillStyle="#1b2a22";ctx.fillRect(-150,-260,300,400);
  if(!land.ready)return;
  ctx.save();ctx.rotate(-turn);ctx.scale(scale,scale);ctx.translate(-centre.x,-centre.z);
  const snout=lake.z-60;
  ctx.beginPath();
  for(let z=snout;z>snout-1500;z-=60)ctx.lineTo(glacier.x(z)-glacier.half(z),z);
  for(let z=snout-1500;z<=snout;z+=60)ctx.lineTo(glacier.x(z)+glacier.half(z),z);
  ctx.closePath();ctx.fillStyle="#b9d8e4aa";ctx.fill();
  ctx.beginPath();ctx.ellipse?.(lake.x,lake.z,lake.rx,lake.rz,0,0,2*PI);ctx.fillStyle="#6fa3a8";ctx.fill();
  ctx.beginPath();ctx.arc(terrace.x-terrace.ux*30,terrace.z-terrace.uz*30,14,0,2*PI);ctx.fillStyle="#d9593d";ctx.fill();
  ctx.restore();
}
