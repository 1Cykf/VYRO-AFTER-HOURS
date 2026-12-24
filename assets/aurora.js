import {EXTRA} from "./road-width.js";
import {auroraTube} from "./tubes.js";
// Aurora Pass: a wet road through a canyon of black basalt, past open lava and
// steam vents, under the northern lights. It is always night here. Like the Bay
// Expressway it lies in a space of its own, but it bends, climbs and leans.
export const kind="aurora",title="Aurora Pass",length=auroraTube.end;
export const districts=["Basalt Gate","Ember Valley","Steam Fields","Black Columns","Fire Lakes","Polar Rim"];
const {abs,min,max,floor,sin,cos,hypot,exp,sign,PI,imul}=Math;
const clamp=(x,a=0,b=1)=>min(b,max(a,x)),ease=t=>{t=clamp(t);return t*t*(3-2*t)},mix=(a,b,t)=>a+(b-a)*t;
const hash=(a,b=0)=>{let t=imul(a^0x51b7,0x68e31da4)^imul(b+0x3c6e,0x1b56c4e9);t=imul(t^t>>>15,0x2c1b3c6d);return ((t^t>>>13)>>>0)/4294967296};
function noise(x,y=0){
  const a=floor(x),b=floor(y),u=ease(x-a),v=ease(y-b);
  return mix(mix(hash(a,b),hash(a+1,b),u),mix(hash(a,b+1),hash(a+1,b+1),u),v);
}
const random=seed=>()=>((seed=imul(seed,1664525)+1013904223|0)>>>0)/4294967296;

// The survey, one row per metre: position, heading, bend, climb and lean.
const LEAD=460,count=length+2*LEAD+1;
const rows=Object.fromEntries(["x","y","z","yaw","curve","slope","lean"].map(k=>[k,new Float64Array(count)]));
{
  const rand=random(90210),{x,y,z,yaw,curve,slope,lean}=rows;
  // Long bends with eased ends, none tighter than 240 m, and straights between them.
  let at=190,heading=0;
  while(at<length-520){
    let aim;
    do aim=(rand()*2-1)*.85;while(abs(aim-heading)<.36);
    const turn=aim-heading,R=240+rand()*rand()*520,span=abs(turn)*R/.7,k=sign(turn)/R;
    if(at+span>length-260)break;
    for(let i=0;i<span;i++)curve[floor(at)+LEAD+i]=k*ease(min(i,span-i)/(.3*span));
    at+=span+40+rand()*170;heading=aim;
  }
  for(let i=0;i<count;i++){
    const d=i-LEAD,open=ease(d/800)*ease((length-d)/800);
    y[i]=open*(9*sin(d/410)+14*sin(d/1130+1)+3.4*sin(d/190+.4));
    if(!i)continue;
    yaw[i]=yaw[i-1]+(curve[i]+curve[i-1])/2;
    const h=(yaw[i]+yaw[i-1])/2;
    x[i]=x[i-1]+sin(h);z[i]=z[i-1]-cos(h);
  }
  // Station 0 is the origin, as on the highway.
  const x0=x[LEAD],z0=z[LEAD];
  for(let i=0;i<count;i++){
    x[i]-=x0;z[i]-=z0;
    slope[i]=(y[min(count-1,i+1)]-y[max(0,i-1)])/2;
    lean[i]=clamp((yaw[min(count-1,i+15)]-yaw[max(0,i-15)])*-.114,-.065,.065);
  }
}
const read=row=>d=>{const e=clamp(d+LEAD,0,count-1.001),i=floor(e);return row[i]+(row[i+1]-row[i])*(e-i)};
export const heading=read(rows.yaw),curve=read(rows.curve),height=read(rows.y),slope=read(rows.slope),lean=read(rows.lean);
const east=read(rows.x),south=read(rows.z);
export function place(d,l=0,y=0,out={}){
  const h=heading(d);
  out.x=east(d)+l*cos(h);out.y=height(d)+y+l*lean(d);out.z=south(d)+l*sin(h);
  return out;
}
export const point=(d,l=0,y=0,out)=>out?out.set(...Object.values(place(d,l,y))):place(d,l,y);

// Asphalt reaches 6 m from the centre, gravel a little further, and boulders or a
// steel rail stand along the edge. Both narrow to the tunnels at either end.
const EDGE=7.55,{mouth,exit}=auroraTube;
export const extra=d=>EXTRA*(1-ease((d-length-60)/(exit-length-80)));
export function width(d){
  if(d<length)return mix(5.9,EDGE,ease((d-mouth-6)/60));
  return mix(EDGE,4.5,ease((d-length-60)/(exit-length-80)));
}
export const verge=d=>min(5.9,width(d)-.68);
export const time=()=>({day:0,night:0,hour:1});

// How the canyon opens and closes: where its walls stand and how high they rise.
const area=d=>clamp(floor(6*d/length),0,5);
const HOT=[.5,1.15,.55,.4,1.5,.7],VENTS=[2,2,6,1,3,2],TALL=[1,.8,.55,1.6,.7,.95];
function wall(d,s){
  const shut=max(1-ease((d-mouth)/170),ease((d-exit+190)/170));
  const open=noise(d/230,s*31+7),far=noise(d/520,s*17+90);
  const foot=mix(27+50*open*open+34*far*far,15,shut)+(5.5*(noise(d/14,s*3+70)-.5)+2.6*(hash(floor(d/7.3),s*5+1)-.5))*(1-shut);
  const zone=d/length*6-.5,i=floor(zone),tall=mix(TALL[clamp(i,0,5)],TALL[clamp(i+1,0,5)],ease(clamp(zone-i)));
  return {foot,rise:mix((11+25*noise(d/170,s*13+40)+13*noise(d/61,s*5))*tall,34,shut),slack:5+8*noise(d/44,s*9+3)};
}
// Lava lies in basins on the canyon floor. They belong to 80 m cells, so that the
// ground, the lava and its light always agree.
const CELL=80,cells=new Map();
function lava(cell){
  let list=cells.get(cell);
  if(list)return list;
  if(cells.size>400)cells.clear();
  list=[];
  const rand=random(imul(cell+977,48271)),middle=(cell+.5)*CELL;
  if(middle>mouth+90&&middle<exit-90)for(const s of [-1,1]){
    let n=HOT[area(middle)]*(rand()<.5?.55:1.5);
    for(;rand()<n;n--){
      const d=cell*CELL+8+rand()*(CELL-16),{foot}=wall(d,s),r=3+rand()*4.6;
      const a=mix(12.5+r,max(13+r,foot-r*.55),rand()**.7);
      list.push({d,l:s*a,along:r*(1.1+rand()*.9),across:r*.72,tilt:(rand()-.5)*.9,seed:rand()});
    }
  }
  cells.set(cell,list);
  return list;
}
const reach=(p,d,l)=>{
  const u=d-p.d,v=l-p.l,c=cos(p.tilt),n=sin(p.tilt);
  return hypot((u*c+v*n)/p.along,(v*c-u*n)/p.across);
};
function near(d,use){const c=floor(d/CELL);for(let i=c-1;i<=c+1;i++)for(const p of lava(i))use(p)}
// Height of the canyon floor over the plane of the road.
function floorAt(d,l){
  const a=abs(l),rough=ease((a-8)/7);
  let y=-.07-.75*ease((a-7.6)/6)+rough*(1.5*(noise(d/11,l/11)-.45)+.75*(noise(d/3.7,l/3.7)-.5)+.018*(a-14));
  near(d,p=>{
    const q=reach(p,d,l);
    if(q<1.6)y+=q<1?-.9*(1-q*q*q):.2*sin(PI*(q-1)/.6)*rough;
  });
  return y;
}
const tilt=(d,l)=>lean(d)*clamp(l,-14,14);
const COLUMN=2.3;
function profile(d,s){
  const {foot,rise,slack}=wall(d,s),edge=width(d)-.05,list=[];
  const put=(a,y,cliff)=>list.push([a,y+tilt(d,s*a),cliff]);
  for(const a of [edge,edge+.75,edge+1.9,edge+3.6])put(a,floorAt(d,s*a),0);
  const from=edge+3.6;
  for(let i=1;i<=7;i++){const a=mix(from,foot,i/7);put(a,floorAt(d,s*a),0)}
  // Scree, two tiers of columns with a ledge between them, and the moor on top.
  const base=floorAt(d,s*foot),column=floor(d/COLUMN),bit=hash(column,s*3+9),scree=min(slack*.62,rise*.3);
  put(foot+slack*.45,base+scree*.42+noise(d/2.6,s*4)*.9,.25);
  put(foot+slack,base+scree+noise(d/3.1,s*4+50)*1.1,.6);
  const step=rise*(.42+.2*noise(d/57,s*21)),shelf=1.2+4.4*noise(d/36,s*8),rag=(bit-.5)*3.4+(hash(floor(d/9.1),s*11)-.5)*4;
  put(foot+slack+.35,base+scree+(step-scree)*.5,1);
  put(foot+slack+.6,base+max(scree+1,step+rag*.6),1);
  put(foot+slack+shelf,base+max(scree+1.2,step+rag*.6+.4),.35);
  put(foot+slack+shelf+.3,base+mix(step,rise,.5),1);
  put(foot+slack+shelf+.6,base+rise+rag,1);
  const top=foot+slack+shelf+.6,moor=n=>base+rise+(noise(d/38,s*(top+n)/38)-.4)*n*.24+rag*.4*exp(-n/6);
  for(const n of [3,11,28,58,105])put(top+n,moor(n),n<5?.3:.05);
  return list;
}
export function ground(d,l){
  const s=l<0?-1:1,a=abs(l),y=height(d);
  if(a<=width(d))return y+l*lean(d);
  const list=profile(d,s);
  for(let i=1;i<list.length;i++){
    const [p,h]=list[i-1],[q,k]=list[i];
    if(a<=q)return y+mix(h,k,clamp((a-p)/max(.01,q-p)));
  }
  return y+list[list.length-1][1];
}

// The northern lights: curtains hung over the road, folded by slow waves. Each step
// climbs through them, green where the light begins and violet where it fades out.
export const skyCode=`
uniform float auroraView;
vec3 auroraSky(vec3 d){
  float up=d.y,t=clock*.0122718463;
  vec3 c=mix(vec3(.022,.044,.074),vec3(.006,.011,.031),smoothstep(0.,.55,up));
  c+=vec3(.012,.05,.038)*exp(-abs(up)*7.);
  float turnU=atan(d.x,-d.z)*itau+.5;
  if(up<0.)return c*.5;
  vec2 grid=vec2(turnU*1350.,up*215.),cell=floor(grid),at=fract(grid)-.5;
  float star=step(.9945,hash21(cell+3.))*exp(-dot(at,at)*24.)*(.35+.65*hash21(cell+9.));
  c+=vec3(.7,.78,.92)*star*smoothstep(.06,.4,up);
  c+=vec3(.022,.026,.045)*smoothstep(.35,.9,textureLod(fields,vec2(turnU*3.,up*.9),1.).r)*smoothstep(.1,.6,up);
  vec3 glow=vec3(0.);
  float jitter=hash21(gl_FragCoord.xy+fract(clock)*61.);
  vec2 ray=d.xz/(up+.045);
  for(int i=0;i<32;i++){
    float k=(float(i)+jitter)/32.,h=1.+1.25*k*k+.12*k;
    vec2 p=ray*h*.62;
    float z=-p.y;
    // Two curtains, one on either side of the road ahead.
    float bend=.5*sin(z*.9+t*3.)+.23*sin(z*2.13-t*5.+1.7)+.09*sin(z*4.9+t*9.);
    float veil=textureLod(fields,vec2(z*.061+t*.17,.37),1.).r;
    float a=p.x+.98+bend*(.55+.75*veil),b=p.x-1.12-bend*.72+.3*sin(z*.6+2.);
    float wide=.034+.05*k;
    float line=exp(-a*a/(wide*wide))*(.45+.9*veil)+.92*exp(-b*b/(wide*wide*1.3))*(1.25-.8*veil);
    line+=.10*exp(-a*a*3.2)+.08*exp(-b*b*3.);
    // Fine rays stand in the curtain and wander along it.
    float rays=textureLod(fields,vec2(z*.83+t*.6,.13+k*.012),0.).g*.75+textureLod(fields,vec2(z*2.7-t*.9,.71),0.).r*.45;
    line*=.28+1.35*smoothstep(.25,.85,rays);
    float fade=smoothstep(0.,.09,k)*exp(-k*2.7);
    vec3 tint=mix(vec3(.10,1.,.42),vec3(.62,.2,.86),smoothstep(.16,.74,k));
    glow+=tint*line*fade*smoothstep(-.6,.3,z+1.2)/(1.+.035*dot(p,p));
  }
  c+=glow*.55*smoothstep(.015,.2,up);
  c=mix(c,vec3(.05,.066,.088),rainCloud*.82);
  // Tablelands along the horizon.
  float ridge=.045+.03*textureLod(fields,vec2(turnU*3.,.2),2.).r+.018*textureLod(fields,vec2(turnU*11.,.6),1.).g;
  return mix(c,vec3(.017,.025,.036)+vec3(.0,.012,.01)*exp(-up*30.),1.-smoothstep(ridge-.0025,ridge+.0025,up));
}
`;

const POST=-1,BAND=-2,CAT=-3,STEEL=-4,POLE=-5,GRASS=-6;
export function build(T,game,shown=true){
  const {Geometry,Attribute,Material,Mesh,Group,DoubleSide}=T,size=80,AHEAD=13,blocks=new Map();
  const uniforms=game.u;
  const rockMat=new Material({side:DoubleSide,uniforms,
    vertexShader:`attribute vec4 rock;attribute vec2 seat;varying vec3 P,rel;varying vec4 kind;varying vec2 st;
      void main(){P=position;rel=position-cameraPosition;kind=rock;st=seat;
        gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*rel,1.);}`,
    fragmentShader:T.light+`
      uniform sampler2D slate,chip;uniform float lampsOn,brakePower,damp;
      varying vec3 P,rel;varying vec4 kind;varying vec2 st;
      void main(){
        float dist=length(rel),cliff=kind.x,heat=kind.y;
        vec3 ray=rel/max(.001,dist),N=normalize(cross(dFdx(rel),dFdy(rel)));
        if(dot(N,ray)>0.)N=-N;
        vec3 base,self=vec3(0.);float gloss=.05;
        if(cliff<-.5){
          float tag=floor(.5-cliff);
          base=tag<1.5?vec3(.62,.63,.61):tag<2.5?vec3(.03):tag<3.5?vec3(.5):tag<4.5?vec3(.34,.37,.39):tag<5.5?vec3(.8,.42,.06):mix(vec3(.13,.15,.045),vec3(.29,.25,.09),kind.z);
          if(tag>2.5&&tag<3.5)self=vec3(1.,.86,.6)*lampsOn*1.7*(1.-smoothstep(60.,190.,dist))*step(.2,dot(ray,playerDir));
          if(tag>3.5&&tag<4.5)gloss=.4;
        }else{
          float far=smoothstep(30.,170.,dist);
          vec2 flat_=P.xz*.21,up=vec2(st.x*.23,st.y*.17);
          vec3 a=texture2D(slate,mix(flat_,up,step(.5,cliff))).rgb;
          vec3 b=texture2D(chip,mix(P.xz*.83,vec2(st.x,st.y)*.6,step(.5,cliff))).rgb;
          float grit=mix(b.r*.6+a.g*.5,.55,far*.6),patch_=texture2D(fields,P.xz*.013).g;
          base=mix(vec3(.05,.054,.062),vec3(.215,.212,.214),smoothstep(.2,.8,grit));
          N=normalize(N+(vec3(a.r,b.g,a.b)-.5)*(1.25-.8*far));
          float stand=smoothstep(.45,.95,cliff);
          if(stand>0.){
            // Basalt cools into columns: turn the light across each one, with a dark joint
            // between them and level breaks up its face.
            float wide=1.9+.55*sin(floor(st.x*.05)*4.1),q=st.x/wide,id=floor(q),f=q-id;
            float blur=clamp(fwidth(q)*1.4,0.,1.);
            vec3 side=normalize(vec3(-N.z,0.,N.x)+1.e-4);
            float facet=f<.34?-.85:f<.68?.05:.8;
            N=normalize(mix(N,vec3(N.x,N.y*.25,N.z)+side*facet,stand*(1.-blur)));
            float joint=smoothstep(.0,.07+blur,min(f,1.-f)),level=fract(st.y*.21+hash21(vec2(id,3.))*3.);
            base*=mix(1.,(.24+.76*joint)*(.55+.45*smoothstep(0.,.05+.3*blur,level))*(.62+.62*hash21(vec2(id,7.))),stand*(1.-.6*blur));
            gloss=.12*stand;
          }else{
            float moss=smoothstep(.6,.8,patch_+.5*(grit-.5))*smoothstep(.55,.9,N.y)*(1.-smoothstep(.02,.3,heat));
            base=mix(base,vec3(.115,.125,.036)*(.6+.9*grit),moss*.8);
            base=mix(base,vec3(.15,.148,.146)*(.55+.8*b.r),kind.z);
            gloss=.05+.13*damp;
          }
        }
        float key=max(0.,dot(N,sun));
        vec3 light=ambientLight(N,P)*(.7+.3*smoothstep(-4.,9.,st.y))+keyLight*key;
        // Lava light comes from below, and breathes.
        float pulse=.86+.1*sin(clock*1.7+P.x*.11)+.07*sin(clock*4.3+P.z*.23);
        light+=vec3(1.,.31,.065)*heat*pulse*(1.+2.2*max(0.,.6-N.y*.6))*4.4;
        vec3 v=P-playerPos;float along=dot(v,playerDir),off=length(v-playerDir*along);
        float beam=smoothstep(1.5,9.,along)*exp(-off*off/(7.+along*along*.05))*(1.-smoothstep(25.,88.,along));
        light+=vec3(1.,.95,.83)*beam*lampsOn*1.05;
        light+=vec3(1.,.05,.02)*(.12+brakePower*.5)*exp(-dot(v+playerDir*3.6,v+playerDir*3.6)*.12);
        vec3 c=base*light+self+gloss*(1.-smoothstep(40.,240.,dist))*keyLight*pow(max(0.,dot(reflect(ray,N),sun)),9.)*2.;
        gl_FragColor=vec4(aerial(c,P),1.);
      }`});
  const lavaMat=new Material({side:DoubleSide,uniforms,
    vertexShader:`attribute vec4 pool;varying vec3 P;varying vec4 at;
      void main(){P=position;at=pool;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);}`,
    fragmentShader:T.light+`varying vec3 P;varying vec4 at;
      void main(){
        float t=clock*.00390625,r=length(at.xy);
        vec2 q=P.xz*.115;
        vec4 slow=textureLod(fields,q*.5+vec2(t*.5,-t),0.),small=texture2D(fields,q*1.9+slow.xy*.22+vec2(-t,t));
        float n=slow.g*.55+small.r*.45;
        if(r+.42*(small.g-.5)>1.)discard;
        // Skin of dark crust, torn along bright seams that move with the flow.
        float seam=1.-abs(2.*fract(n*3.1+t*2.)-1.),crack=pow(seam,5.),molten=smoothstep(.46,.72,n+.25*(1.-r));
        float heat=max(crack*.95,molten*.88)*(1.-.45*smoothstep(.62,1.,r));
        vec3 c=vec3(.035,.012,.009)+vec3(.55,.05,.008)*smoothstep(.02,.4,heat)+vec3(1.15,.42,.05)*smoothstep(.25,.8,heat)+vec3(.95,.72,.28)*smoothstep(.72,1.,heat);
        c*=1.35+.25*sin(clock*1.3+at.z*40.);
        gl_FragColor=vec4(mix(aerial(c,P),c,.6),1.);
      }`});
  // Steam is a stack of soft puffs that rise, spread and drift, lit by the lava below.
  const steamMat=new Material({side:DoubleSide,uniforms,transparent:true,depthWrite:false,
    vertexShader:`attribute vec4 puff;attribute vec2 warm;uniform float clock;varying vec2 q;varying vec4 look;varying vec3 P;
      void main(){
        float life=fract(clock*.0625+puff.z),turn=puff.z*37.+life*1.1;
        vec3 p=position+vec3(1.8*sin(puff.z*19.)+life*4.6,life*(6.+8.*warm.y),life*(1.6+2.*cos(puff.z*23.)));
        float grow=mix(1.5,6.4,sqrt(life))*warm.y;
        q=puff.xy;
        vec4 eye=vec4(mat3(viewMatrix)*(p-cameraPosition),1.);
        float c=cos(turn),s=sin(turn);
        eye.xy+=mat2(c,s,-s,c)*puff.xy*grow;
        look=vec4(smoothstep(0.,.12,life)*(1.-life)*smoothstep(2.5,13.,-eye.z)*(1.-smoothstep(420.,760.,-eye.z)),warm.x*exp(-life*3.1),puff.z,life);
        P=p;gl_Position=projectionMatrix*eye;
      }`,
    fragmentShader:T.light+`uniform float lampsOn;varying vec2 q;varying vec4 look;varying vec3 P;
      void main(){
        float r=dot(q,q);if(r>1.||look.x<.004)discard;
        vec2 at=q*.17+vec2(look.z*7.3,look.z*3.1-look.w*.16);
        float n=texture2D(fields,at).g*.62+texture2D(fields,at*2.7+.3).r*.38;
        float a=look.x*(1.-r)*(1.-r)*smoothstep(.3,.72,n+.16*(1.-r));
        vec3 c=bounce*1.25+keyLight*(.3+.25*n)+vec3(1.25,.42,.1)*look.y*(.7+.7*n);
        vec3 v=P-playerPos;float along=dot(v,playerDir),off=length(v-playerDir*along);
        c+=vec3(.5,.48,.43)*lampsOn*smoothstep(2.,12.,along)*exp(-off*off/(5.+along*along*.05))*(1.-smoothstep(20.,70.,along));
        gl_FragColor=vec4(aerial(c,P),min(.62,a*.74));
      }`});
  const floats=(a,n)=>new Attribute(new Float32Array(a),n);
  const mesh=(material,index,fields)=>{
    const g=new Geometry();
    for(const [name,[values,n]] of Object.entries(fields))g.setAttribute(name,floats(values,n));
    if(index)g.setIndex(index);
    return new Mesh(g,material);
  };
  const glow=(d,l)=>{let h=0;near(d,p=>{const q=max(0,reach(p,d,l)-.85)*p.across;h+=.55*exp(-q*.42)+.2*exp(-q*.1)});return min(.95,h)};

  function lay(id){
    const start=id*size,end=start+size,rand=random(imul(id+4441,69621)),group=new Group();
    const pos=[],rock=[],seat=[],index=[];
    const vertex=(p,tag,d,y)=>{pos.push(p.x,p.y,p.z);rock.push(...tag);seat.push(d,y);return pos.length/3-1};
    const open=d=>d>=mouth&&d<=exit;
    // Asphalt, in the game's own material, with its lines and wet patches.
    const lane=new T.Builder(),cols=[-4.585,-3.96,-2,0,2,3.96,4.585];
    let last=null;
    const from=max(start,mouth),to=min(end,exit);
    if(to>from)for(let d=from;;d=min(to,d+4)){
      const first=lane.pos.length/3,pad=extra(d);
      for(const [j,c] of cols.entries()){
        // Keep the verge plain asphalt: the stone gutter of the other roads starts past 4.03.
        const l=c+sign(c)*pad*min(1,abs(c)/3.96),u=sign(c)*min(4.02,abs(c));
        lane.vertex(place(d,l,-.00117*l*l),u,d,[0,0,-40-(l-u)]);
        if(last!=null&&j)lane.quad(last+j-1,last+j,first+j,first+j-1);
      }
      last=first;
      if(d>=to)break;
    }
    if(last!=null)group.add(T.chunk(0,game.materials,[{name:"road",packet:lane.packet()}]));

    // Canyon floor, scree, columns and moor.
    for(const s of [-1,1]){
      let before=null;
      if(to>from)for(let d=from;;d=min(to,d+2)){
        const list=profile(d,s),row=[];
        // Tuck the gravel under the edge of the asphalt.
        row.push(vertex(place(d,s*(5.7+extra(d)-EXTRA),-.12),[0,0,1,0],d,0));
        for(const [i,[a,y,cliff]] of list.entries()){
          const p=place(d,s*a);p.y=height(d)+y;
          row.push(vertex(p,[cliff,cliff>.05&&i>18?0:glow(d,s*a),i<2?1:0,0],d,y));
        }
        if(before)for(let i=1;i<row.length;i++)index.push(before[i-1],before[i],row[i],before[i-1],row[i],row[i-1]);
        before=row;
        if(d>=to)break;
      }
    }
    // The hills that the tunnels run into, and the rock face round each portal.
    for(const [gate,way] of [[mouth,-1],[exit,1]]){
      if(way<0?gate>=start&&gate<end||false:gate>=start&&gate<end){
        const cap=(b,l)=>{
          const y=9.75+ease(b/60)*26+(noise(b/9+gate,l/9)-.3)*7*ease((b+abs(l)*.35-3)/14)+ease((abs(l)-13)/16)*(16+8*noise(l/COLUMN,gate));
          const p=place(gate+way*b,l);p.y=height(gate)+y;return [p,y];
        };
        const xs=[];
        for(let l=-150;l<=150;l+=abs(l)<46?2:8)xs.push(l);
        let before=null;
        for(const b of [.45,2,5,9,15,24,36,55,80,120,190]){
          const row=xs.map(l=>{const [p,y]=cap(b,l);return vertex(p,[b<1?.7:.25,0,0,0],l+500,y)});
          if(before)for(let i=1;i<row.length;i++)index.push(before[i-1],before[i],row[i],before[i-1],row[i],row[i-1]);
          before=row;
        }
        const face=xs.map(l=>{
          const [top,y]=cap(.45,l),foot=place(gate+way*.45,l,-3);
          return [l,vertex(foot,[1,.1,0,0],l+500,-3),vertex({x:mix(foot.x,top.x,.5),y:(foot.y+top.y)/2,z:mix(foot.z,top.z,.5)},[1,0,0,0],l+500,(y-3)/2),vertex(top,[1,0,0,0],l+500,y)];
        });
        for(let i=1;i<face.length;i++){
          const [l,a,b,c]=face[i-1],[m,p,q,r]=face[i];
          if(min(abs(l),abs(m))<12)continue;
          index.push(a,p,q,a,q,b,b,q,r,b,r,c);
        }
      }
    }
    // Loose boulders: a row along the edge of the gravel, and more over the floor.
    function boulder(d,l,r,y,squash=.72){
      const p=place(d,l);p.y=height(d)+y;
      const turn=rand()*6.28,heat=glow(d,l),first=pos.length/3,ring=6;
      const at=(u,v,k)=>{const j=r*(.72+.5*rand());return vertex({x:p.x+cos(u)*k*j,y:p.y+v*r*squash*(.8+.4*rand()),z:p.z+sin(u)*k*j},[.1,heat,0,0],d+u,y+v*r)};
      for(const [v,k] of [[-.55,.85],[.25,1],[.8,.62]])for(let i=0;i<ring;i++)at(turn+i*PI/3+v*.7,v,k);
      const top=at(0,1.05,.1);
      for(let j=0;j<2;j++)for(let i=0;i<ring;i++){
        const a=first+j*ring+i,b=first+j*ring+(i+1)%ring;index.push(a,b,b+ring,a,b+ring,a+ring);
      }
      for(let i=0;i<ring;i++)index.push(first+2*ring+i,first+2*ring+(i+1)%ring,top);
    }
    function box(d,l,y,w,h,t,tag){
      const v=[];
      for(const j of [0,1])for(const [a,b] of [[-1,-1],[1,-1],[1,1],[-1,1]])v.push(vertex(place(d+b*t/2,l+a*w/2,y+j*h),[tag,0,0,0],d,y+j*h));
      for(const [a,b,c,e] of [[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7],[4,5,6,7]])index.push(v[a],v[b],v[c],v[a],v[c],v[e]);
    }
    const railed=(d,s)=>curve(d)*s<-.0019;
    for(const s of [-1,1]){
      for(let d=start+rand()*2;d<end;d+=1+rand()*1.9){
        if(!open(d-3)||!open(d+3)||railed(d,s))continue;
        const r=.22+.85*rand()**2.4;
        boulder(d,s*(width(d)+r*.75+rand()*.35),r,floorAt(d,s*(width(d)+.5))+r*.2);
      }
      for(let i=0;i<34;i++){
        const d=start+rand()*size;
        if(!open(d-4)||!open(d+4))continue;
        const {foot}=wall(d,s),a=mix(11,foot+3,rand()**.6),l=s*a;
        let clear=true;near(d,p=>{if(reach(p,d,l)<1.05)clear=false});
        if(clear){const r=.35+1.9*rand()**3+(a>foot-4?.7*rand():0);boulder(d,l,r,floorAt(d,l)+tilt(d,l)+r*.12)}
      }
      // Coarse grass holds on beside the gravel.
      for(let i=0;i<26;i++){
        const d=start+rand()*size,l=s*(width(d)+1.1+rand()*5.5);
        if(!open(d-4)||!open(d+4)||noise(d/17,s*3)<.45)continue;
        const y=floorAt(d,l)+tilt(d,l),tone=rand(),p=place(d,l);p.y=height(d)+y-.05;
        for(let k=0;k<7;k++){
          const u=rand()*6.28,h=.22+.34*rand(),o=.16*rand(),w=.035;
          const x=p.x+cos(u)*o,z=p.z+sin(u)*o,tag=[GRASS,0,tone,0];
          index.push(vertex({x:x-sin(u)*w,y:p.y,z:z+cos(u)*w},tag,d,y),vertex({x:x+sin(u)*w,y:p.y,z:z-cos(u)*w},tag,d,y),
            vertex({x:x+cos(u)*h*.55,y:p.y+h,z:z+sin(u)*h*.55},tag,d,y));
        }
      }
      for(let d=Math.ceil(start/25)*25;d<end;d+=25){
        if(!open(d-2)||!open(d+2))continue;
        const l=s*(width(d)-.62);
        box(d,l,-.1,.13,1.1,.05,POST);box(d,l,.74,.136,.19,.056,BAND);box(d,l,.79,.05,.09,.064,CAT);
        if(d%50===0)box(d,s*(width(d)+.5),0,.055,2.1,.055,POLE);
      }
      for(let d=start;d<end;d+=4){
        if(!open(d-1)||!open(d+5)||!railed(d,s)&&!railed(d+4,s))continue;
        const l=t=>s*(width(t)+.08);
        const strip=[[0,.42],[.07,.5],[0,.58],[.07,.66],[0,.74]];
        for(let i=1;i<strip.length;i++){
          const v=[[d,strip[i-1]],[d,strip[i]],[d+4,strip[i]],[d+4,strip[i-1]]].map(([t,[a,y]])=>vertex(place(t,l(t)+s*a,y),[STEEL,0,0,0],t,y));
          index.push(v[0],v[1],v[2],v[0],v[2],v[3]);
        }
        box(d,l(d)+s*.16,-.4,.09,1.14,.12,STEEL);
      }
    }
    if(index.length){
      const m=mesh(rockMat,index,{position:[pos,3],rock:[rock,4],seat:[seat,2]});
      m.name="Aurora Pass / basalt";group.add(m);
    }
    // Lava, and the steam over it and from the vents.
    const pools=lava(id),hot=[],where=[],fan=[],puffs=[],puff=[],warm=[];
    function vent(d,l,y,n,heat,big){
      const p=place(d,l);p.y=height(d)+y;
      for(let k=0;k<n;k++){
        const seed=rand(),x=p.x+(rand()-.5)*3*big,z=p.z+(rand()-.5)*3*big;
        for(const [a,b] of [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]]){puffs.push(x,p.y,z);puff.push(a,b,(k+seed*.6)/n,0);warm.push(heat,big)}
      }
    }
    for(const p of pools){
      const level=floorAt(p.d,p.l)+tilt(p.d,p.l)+.84,first=hot.length/3,ring=28,c=cos(p.tilt),n=sin(p.tilt);
      const add=(u,v)=>{const q=place(p.d+u*p.along*c-v*p.across*n,p.l+u*p.along*n+v*p.across*c);hot.push(q.x,height(p.d)+level,q.z);where.push(u,v,p.seed,0)};
      add(0,0);
      for(let i=0;i<ring;i++)add(1.12*cos(i*2*PI/ring),1.12*sin(i*2*PI/ring));
      for(let i=0;i<ring;i++)fan.push(first,first+1+i,first+1+(i+1)%ring);
      vent(p.d,p.l,level,8,1,.75+p.along*.09);
    }
    if(start>mouth+20&&end<exit-20)for(let i=VENTS[area(start)];i>0;i--)if(rand()<.7){
      const d=start+rand()*size,s=rand()<.5?-1:1,{foot}=wall(d,s),l=s*mix(14,foot+2,rand());
      vent(d,l,floorAt(d,l)+tilt(d,l),6,0,.55+.6*rand());
    }
    if(fan.length){const m=mesh(lavaMat,fan,{position:[hot,3],pool:[where,4]});m.name="Aurora Pass / lava";group.add(m)}
    if(puffs.length){
      const m=mesh(steamMat,null,{position:[puffs,3],puff:[puff,4],warm:[warm,2]});
      m.name="Aurora Pass / steam";m.renderOrder=30;m.frustumCulled=false;group.add(m);
    }
    group.name="Aurora Pass "+id;group.visible=shown;
    game.scene.add(group);group.updateMatrixWorld(true);blocks.set(id,group);
    return group;
  }
  const release=group=>{group.removeFromParent();group.traverse(m=>m.geometry?.dispose())};
  const first=floor((mouth-1)/size),final=floor(exit/size);
  const wanted=i=>[...Array(AHEAD+3)].map((_,k)=>k<AHEAD+1?i+k:i+AHEAD-k).filter(k=>k>=first&&k<=final);
  return {
    kind,
    // The light of the sky itself: cold and dim, with green from the curtains.
    light(d){
      const u=game.u,wave=.88+.12*sin(u.clock.value*.31),cloud=u.rainCloud.value;
      u.auroraView.value=1;
      u.sun.value.set(.27,.79,-.55);
      u.keyLight.value.set(.12,.47,.32).multiplyScalar(wave*(1-.75*cloud));
      u.bounce.value.set(.17,.225,.275);
      u.mist.value.set(.05,.083,.107);
      u.forest.value=.22;
      // The road lies wet from the steam, short of any rain that falls.
      u.damp.value=max(u.damp.value,.74);
      u.streetCount.value=0;
    },
    warm(d){for(const k of wanted(floor(d/size)))if(!blocks.has(k))return lay(k)},
    show(){shown=true;for(const m of blocks.values())m.visible=true},
    update(d){
      const i=floor(d/size);
      for(const [k,m] of blocks)if(k<i-3||k>i+AHEAD+1){release(m);blocks.delete(k)}
      // After a jump the whole view is laid at once; on the move, one block a frame.
      const missing=wanted(i).filter(k=>!blocks.has(k)),jump=missing.length>4;
      for(const k of missing){lay(k);if(!jump&&k>i+1)break}
    },
    dispose(){
      game.u.auroraView.value=0;
      for(const m of blocks.values())release(m);
      blocks.clear();rockMat.dispose();lavaMat.dispose();steamMat.dispose();
    }
  };
}

// The round map: dark rock, with the lava beside the road.
export function map(ctx,d,scale,centre,turn){
  ctx.fillStyle="#10181f";ctx.fillRect(-150,-260,300,400);
  ctx.save();ctx.rotate(-turn);ctx.scale(scale,scale);ctx.translate(-centre.x,-centre.z);
  for(let c=floor((d-220)/CELL);c<=floor((d+560)/CELL);c++)for(const p of lava(c)){
    const q=place(p.d,p.l);
    ctx.beginPath();ctx.arc(q.x,q.z,p.along*1.5,0,2*PI);ctx.fillStyle="#ff6a1f38";ctx.fill();
    ctx.beginPath();ctx.arc(q.x,q.z,p.along*.8,0,2*PI);ctx.fillStyle="#ff8a35cc";ctx.fill();
  }
  ctx.restore();
}
