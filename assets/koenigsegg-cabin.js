// The Koenigsegg One:1's steering wheel and the parts of its dash the driver looks
// at, after the real car: suede and carbon rim with a flat bottom, round leather pad,
// lit switches, silver-ringed vents, orange piping and the aluminium centre stack.
// Car metres in the cabin; the wheel has its own frame, z towards the driver.
import {Build,round,mix,smooth,toGeometry,toArrays} from "./cabin-build.js?v=1";
const {PI,sin,cos,hypot,min,max,abs,sqrt}=Math;
// Trim numbers of the cabin shader.
const SUEDE=2,PLASTIC=3,MATTE=38,INK=5,ALLOY=6,SILVER=8,CARBON=9,MAP=21,MIRROR=24,ORANGE=28,WHITE=61,GLOSS=63,BRIGHT=64,HIDE=68,POLISHED=79,LIT=82;
const steps=n=>Array.from({length:n+1},(_,i)=>i/n);

// Letters as pen strokes in a box one high.
const PEN={
  K:[.62,[[0,0],[0,1]],[[.6,1],[0,.42]],[[.2,.6],[.62,0]]],
  O:[.7,[[.35,1],[.1,.87],[0,.5],[.1,.13],[.35,0],[.6,.13],[.7,.5],[.6,.87],[.35,1]]],
  E:[.55,[[.55,1],[0,1],[0,0],[.55,0]],[[0,.52],[.48,.52]]],
  N:[.64,[[0,0],[0,1],[.64,0],[.64,1]]],I:[.02,[[.01,0],[.01,1]]],
  G:[.68,[[.64,.82],[.36,1],[.1,.87],[0,.5],[.1,.13],[.36,0],[.66,.14],[.66,.46],[.4,.46]]],
  S:[.56,[[.54,.86],[.3,1],[.04,.84],[.08,.6],[.48,.42],[.54,.18],[.28,0],[0,.14]]],
  n:[.44,[[0,0],[0,.68]],[[0,.46],[.2,.68],[.44,.54],[.44,0]]],
  e:[.48,[[0,.36],[.48,.36],[.42,.6],[.24,.69],[.06,.58],[0,.34],[.08,.08],[.27,0],[.46,.1]]],
  ":":[.06,[[.03,.52],[.03,.62]],[[.03,.04],[.03,.14]]],
  1:[.3,[[0,.78],[.26,1],[.26,0]]]
};
export const width=text=>[...text].reduce((x,c)=>x+PEN[c][0]+.24,-.24);
// `at` lays a point of the flat text on the surface.
function write(b,text,h,at,m,pen=.075){
  let x=0;
  for(const c of text){
    const [w,...strokes]=PEN[c];
    for(const line of strokes)for(let i=1;i<line.length;i++){
      const [p,q]=[line[i-1],line[i]],dx=q[0]-p[0],dy=q[1]-p[1],l=hypot(dx,dy),u=[dx/l*pen,dy/l*pen];
      const corner=(k,s,e)=>at((x+k[0]+u[0]*e*.8-u[1]*s)*h,(k[1]+u[1]*e*.8+u[0]*s)*h);
      const id=[corner(p,-1,-1),corner(q,-1,1),corner(q,1,1),corner(p,1,-1)].map(v=>b.vertex(v,[0,0,1],m));
      b.ix.push(id[0],id[1],id[2],id[0],id[2],id[3]);
    }
    x+=w+.24;
  }
}
const badge=[[-1,.86],[-.5,1],[0,.9],[.5,1],[1,.86],[.98,.2],[.72,-.42],[.36,-.8],[0,-1],[-.36,-.8],[-.72,-.42],[-.98,.2]];
function shield(b,x,y,z,w,h,face,lines){
  const at=k=>badge.map(([u,v])=>[x+u*w*k,y+v*h*k]);
  b.slab(round(at(1),w*.12,3),()=>z+.0012,.002,.0005,lines);
  b.slab(round(at(.9),w*.1,3),()=>z+.0015,.001,.0003,face);
  // The lattice of diamonds, clipped to the shield.
  const half=v=>{for(let i=5;i<11;i++){const [a,b]=[badge[i-1],badge[i]];if(v<=a[1]&&v>=b[1])return mix(b[0],a[0],(v-b[1])/(a[1]-b[1]||1))}return .97};
  for(const s of [-1,1])for(let c=-1.5;c<1.6;c+=.5){
    let run=[];
    for(const t of steps(40)){
      const v=mix(-.86,.78,t),u=s*(c+v*.75);
      if(abs(u)<half(v)*.86)run.push([x+u*w,y+v*h]);
    }
    if(run.length>2)b.strip(run.map(([a,q])=>[a-w*.02,q]),run.map(([a,q])=>[a+w*.02,q]),z+.0017,lines);
  }
}

// The centre line of the rim: round, with a flat bottom. 0 is the top; clockwise.
export function rimAt(a){
  const y=cos(a)*(cos(a)>0?.1435:.166),c=-.137;
  return [.157*sin(a),.5*(y+c+sqrt((y-c)**2+4e-4)),.004];
}
export function wheel(){
  const b=new Build(),deg=PI/180;
  const ring=(a,A,B,k=28)=>{
    const p=rimAt(a),q=rimAt(a+1e-3),l=hypot(q[0]-p[0],q[1]-p[1]),n=[(p[1]-q[1])/l,(q[0]-p[0])/l];
    return Array.from({length:k},(_,i)=>{
      const o=i/k*2*PI,x=Math.sign(cos(o))*abs(cos(o))**.86*A,z=Math.sign(sin(o))*abs(sin(o))**.86*B;
      return [p[0]+n[0]*x,p[1]+n[1]*x,p[2]+z];
    });
  };
  const part=(from,to,m,A,B,n)=>b.loft(steps(n).map(t=>{
    // Each covering tucks in where it meets the next.
    const tuck=.0009*(1-smooth(min(t,1-t)*abs(to-from)*.157*deg/.0022));
    return ring(mix(from,to,t)*deg,A-tuck,B-tuck);
  }),m,{closed:true});
  part(-1.5,1.5,ORANGE,.0172,.0159,4);
  part(124,236,CARBON,.0168,.0155,120);
  for(const s of [-1,1]){
    part(s*1.5,s*40,CARBON,.0168,.0155,40);
    part(s*40,s*124,SUEDE,.0186,.0168,72);
    // Orange thread along the inside of the suede.
    for(let a=43;a<121;a+=2.1){
      const at=(d,o)=>{const r=ring((a+d)*s*deg,.0187,.0169,72);return r[Math.round(o/5)]};
      const id=[at(0,145),at(1.15,145),at(1.15,150),at(0,150)].map(v=>b.vertex(v,[0,0,1],ORANGE));
      b.ix.push(id[0],id[1],id[2],id[0],id[2],id[3]);
    }
  }
  // The name plate on the flat.
  b.slab(round([[-.040,-.1295],[.040,-.1295],[.036,-.1450],[-.036,-.1450]],.003),()=>.0212,.006,.0012,ALLOY);
  const name="KOENIGSEGG",h=.0066;
  write(b,name,h,(x,y)=>[x-width(name)*h/2,y-.1406,.0215],ORANGE,.085);

  // Hub: a carbon ring round a big leather pad.
  const hub=[0,-.008,0];
  b.turn(hub,[[.034,-.046],[.060,-.034],[.0725,-.010],[.0745,.004],[.0735,.0085],[.0708,.0102],[.0690,.0092]],CARBON,{cols:80});
  b.turn(hub,[[.0692,.0094],[.0676,.0040]],INK,{cols:80,occ:.3});
  b.dome([0,-.008,.0185],.0676,.0050,.0100,HIDE);
  b.turn(hub,[[.0676,.0086],[.0676,.002]],HIDE,{cols:80,occ:.5});
  // The seam round the pad.
  for(let i=0;i<72;i++){
    const at=(d,r,z)=>{const a=(i+d)/72*2*PI;return b.vertex([r*cos(a),-.008+r*sin(a),z],[0,0,1],PLASTIC)};
    const id=[at(0,.0565,.0197),at(.62,.0565,.0197),at(.62,.0572,.0195),at(0,.0572,.0195)];
    b.ix.push(id[0],id[1],id[2],id[0],id[2],id[3]);
  }
  shield(b,0,-.007,.0232,.0150,.0190,HIDE,INK);

  for(const s of [-1,1]){
    const flip=list=>list.map(([x,y])=>[s*x,y]),level=x=>mix(.0075,.0110,smooth((abs(x)-.07)/.06));
    b.slab(flip(round([[.045,.028],[.100,.0190],[.149,.0140],[.152,-.010],[.146,-.030],[.098,-.0400],[.045,-.0500]],.007)),level,.020,.0045,CARBON);
    // Four lit switches in a silver frame, leaning with the spoke.
    const tilt=-7*deg*s,mid=[s*.1050,-.0095],turn=([x,y])=>[mid[0]+x*cos(tilt)-y*sin(tilt),mid[1]+x*sin(tilt)+y*cos(tilt)];
    const plate=(x,y,w,h,r)=>round([[x-w,y+h],[x+w,y+h],[x+w,y-h],[x-w,y-h]].map(turn),r,4);
    b.slab(plate(0,0,.0232,.0205,.005),x=>level(x)+.0022,.004,.0014,SILVER);
    b.slab(plate(0,0,.0216,.0189,.004),x=>level(x)+.0025,.001,.0004,LIT);
    for(const i of [-1,1])for(const j of [-1,1]){
      const x=i*.0106,y=j*.0092;
      b.slab(plate(x,y,.0100,.0086,.0022),q=>level(q)+.0046,.003,.0010,GLOSS);
      const mark=(u,v,w,h)=>b.fan([[u-w,v+h],[u+w,v+h],[u+w,v-h],[u-w,v-h]].map(([p,q])=>turn([x+p,y+q])),q=>level(q)+.0050,WHITE);
      const arrow=k=>b.fan([[0,.0026*k],[.0026,-.0018*k],[-.0026,-.0018*k]].map(([p,q])=>turn([x+p,y+q])),q=>level(q)+.0050,WHITE);
      if(s<0){i<0?(mark(0,.0012*j,.0030,.0005),mark(0,-.0012*j,.0018,.0005)):arrow(j)}
      else if(i>0)j>0?(mark(0,0,.0026,.0005),mark(0,0,.0005,.0026)):mark(0,0,.0026,.0005);
      else [-.0022,0,.0022].forEach((u,k)=>mark(u,0,.0005,j>0?.0010+.0008*k:.0024-.0006*k));
    }
    // Tall polished paddles that move with the shift.
    const from=b.f.length;
    b.slab(flip(round([[.078,-.034],[.102,-.040],[.112,.012],[.129,.074],[.127,.093],[.115,.095],[.106,.082],[.092,.022]],.006)),x=>-.026+.10*(abs(x)-.09)**2*10,.0045,.0016,POLISHED);
    for(let i=from+2;i<b.f.length;i+=3)b.f[i]=s<0?1:2;
  }
  return {position:b.p,normal:b.n,uv:b.uv,finish:b.f,index:b.ix};
}

// Old parts that make way: everything that lies wholly inside one of these boxes.
const GONE=[
  [[-.553,.600,-.631],[-.250,.818,-.359]],                                       // fixed hub and spokes
  [[.025,.795,-.729],[.119,.894,-.571]],[[-.119,.795,-.729],[-.025,.894,-.571]], // vents
  [[.582,.749,-.737],[.676,.848,-.579]],[[-.676,.749,-.737],[-.582,.848,-.579]],
  [[-.032,.810,-.606],[.032,.880,-.560]],                                        // clock
  [[-.083,.455,-.548],[.083,.735,-.415]],[[-.064,.727,-.600],[.064,.799,-.519]], // stack and screen
  [[-.036,.395,-.359],[.050,.643,-.273]]                                         // lever
];
const DOORS=[[-.986,.174,-.764],[.515,.174,-.764]];

function pieces(p,ix){
  const seen=new Map(),same=new Int32Array(p.length/3);
  for(let i=0;i<same.length;i++){
    const key=[0,1,2].map(k=>Math.round(p[i*3+k]*5000)).join();
    seen.has(key)||seen.set(key,i);same[i]=seen.get(key);
  }
  const up=Int32Array.from(same.keys()),find=i=>{while(up[i]!==i)i=up[i]=up[up[i]];return i};
  for(let k=0;k<ix.length;k+=3){const a=find(same[ix[k]]);up[find(same[ix[k+1]])]=a;up[find(same[ix[k+2]])]=a}
  const all=new Map();
  for(let k=0;k<ix.length;k+=3){
    const id=find(same[ix[k]]);
    let c=all.get(id);c||all.set(id,c={faces:[],lo:[9,9,9],hi:[-9,-9,-9]});
    c.faces.push(k);
    for(let j=0;j<3;j++)for(let q=0;q<3;q++){const v=p[ix[k+j]*3+q];c.lo[q]=min(c.lo[q],v);c.hi[q]=max(c.hi[q],v)}
  }
  return [...all.values()];
}

export function cabin(src,column){
  const {position:p,normal:n,uv,finish:f,index:ix}=src,b=new Build(),moved=new Map(),dash=[],dial=[],hood=[];
  const take=(i,m)=>{
    const key=i*100+m;
    if(!moved.has(key)){
      moved.set(key,b.p.length/3);
      b.p.push(p[i*3],p[i*3+1],p[i*3+2]);b.n.push(n[i*3],n[i*3+1],n[i*3+2]);b.uv.push(uv[i*2],uv[i*2+1]);b.f.push(m,f[i*3+1],f[i*3+2]);
    }
    return moved.get(key);
  };
  for(const c of pieces(p,ix)){
    if(GONE.some(([lo,hi])=>[0,1,2].every(k=>c.lo[k]>lo[k]&&c.hi[k]<hi[k])))continue;
    const cluster=c.faces.some(k=>f[ix[k]*3]===20),door=DOORS.some(d=>d.every((v,k)=>abs(c.lo[k]-v)<.004));
    for(const k of c.faces){
      const t=[ix[k],ix[k+1],ix[k+2]],m=f[t[0]*3];
      if(cluster&&m===CARBON){hood.push(t);continue}
      if(m===20)dial.push(t);
      if(m===0)dash.push(t.map(i=>[p[i*3],p[i*3+1],p[i*3+2]]));
      const to=m===0||door&&m===CARBON?SUEDE:m;
      b.ix.push(...t.map(i=>take(i,to)));
    }
  }
  // The dash facing the driver at x, y.
  const face=(x,y)=>{
    let best=-1/0;
    for(const [a,e,c] of dash){
      const d=(e[0]-a[0])*(c[1]-a[1])-(e[1]-a[1])*(c[0]-a[0]);
      if(abs(d)<1e-10)continue;
      const u=((x-a[0])*(c[1]-a[1])-(y-a[1])*(c[0]-a[0]))/d,v=((e[0]-a[0])*(y-a[1])-(e[1]-a[1])*(x-a[0]))/d;
      if(u<-1e-6||v<-1e-6||u+v>1+1e-6)continue;
      const z=a[2]*(1-u-v)+e[2]*u+c[2]*v;
      if(z<-.2)best=max(best,z);
    }
    return best>-1?best:null;
  };

  // Hood over the instruments, from the outline of the dials.
  const key=i=>[0,1,2].map(k=>Math.round(p[i*3+k]*1e4)).join(),edges=new Map();
  for(const t of dial)for(const [i,j] of [[0,1],[1,2],[2,0]]){
    const e=[key(t[i]),key(t[j])].sort().join("|");edges.set(e,(edges.get(e)||0)+1);
  }
  // Walk the open edges; the longest way round is the outline.
  const next=new Map(),mid=[-.397,.800];
  for(const [e,k] of edges)if(k===1){
    const [i,j]=e.split("|");
    if(i!==j)for(const [q,w] of [[i,j],[j,i]])next.set(q,[...(next.get(q)||[]),w]);
  }
  let rim=[];
  const been=new Set(),point=q=>q.split(",").map(v=>v/1e4);
  for(const start of next.keys()){
    const way=[];
    for(let q=start;q&&!been.has(q);q=next.get(q).find(w=>!been.has(w))){been.add(q);way.push(point(q))}
    const size=w=>w.length?max(...w.map(v=>v[0]))-min(...w.map(v=>v[0])):0;
    if(size(way)>size(rim))rim=way;
  }
  // Keep the ledges between the dials; the rest of the old hood goes.
  for(const t of hood){
    const [x,y]=[0,1].map(k=>mid[k]+(t.reduce((s,i)=>s+p[i*3+k],0)/3-mid[k])/.97);
    let inside=false;
    rim.forEach((a,i)=>{const c=rim[(i+1)%rim.length];if(a[1]>y!==c[1]>y&&x<(c[0]-a[0])*(y-a[1])/(c[1]-a[1])+a[0])inside=!inside});
    if(inside&&t.every(i=>p[i*3+2]>-.602))b.ix.push(...t.map(i=>take(i,MATTE)));
  }
  const loop=[];
  rim.forEach((q,i)=>{
    const at=k=>rim[(i+k+rim.length)%rim.length],[a,c,d,e]=[at(-1),q,at(1),at(2)];
    for(let j=0;j<4;j++){const t=j/4;loop.push(c.map((v,k)=>.5*(2*v+(d[k]-a[k])*t+(2*a[k]-5*v+4*d[k]-e[k])*t*t+(3*v-a[k]-3*d[k]+e[k])*t*t*t)))}
  });
  const shell=(out,z,down=0)=>loop.map(q=>{
    const x=q[0]-mid[0],y=(q[1]-mid[1])*1.5,l=hypot(x,y),k=smooth((q[1]-.735)/.075);
    return [q[0]+x/l*out*(.45+.55*k),q[1]+y/l*out*(.20+.10*(1-k))-down*k,q[2]+z*(z>0?.30+.70*k:1)];
  });
  b.loft([shell(0,-.002),shell(.002,.014,.001),shell(.004,.028,.003)],INK,{closed:true,occ:j=>.35+.25*j});
  b.loft([shell(.004,.028,.003),shell(.0065,.0320,.0028),shell(.0110,.0335,.0028),shell(.0155,.0315,.0030),shell(.0180,.0260,.0034)],CARBON,{closed:true});
  b.loft([shell(.0180,.0260,.0034),shell(.0200,.0250,.0032),shell(.0240,.015,.003),shell(.029,-.03,.004),shell(.032,-.10,.012),shell(.028,-.19,.030),shell(.016,-.28,.062)],SUEDE,{closed:true});
  const lip=shell(.0186,.0268,.0030),low=lip.reduce((m,q,i)=>q[1]<lip[m][1]?i:m,0),piping=[...lip.slice(low),...lip.slice(0,low+1)];
  b.tube(piping.filter(q=>q[1]>.752),.0014,ORANGE);

  // Vents: a silver ring, a dark throat and five blades.
  const vent=(x,y,z,yaw)=>{
    const c=cos(yaw),s=sin(yaw);
    b.within({o:[x,y,z],r:[c,0,-s],u:[0,1,0],f:[s,0,c]},()=>{
      b.turn([0,0,0],[[.030,-.13],[.040,-.06],[.0430,-.012],[.0432,-.002]],PLASTIC,{cols:56});
      b.turn([0,0,0],[[.0432,-.002],[.0436,.0030],[.0424,.0056],[.0400,.0062],[.0378,.0048],[.0368,.0010]],BRIGHT,{cols:56});
      b.turn([0,0,0],[[.0368,.0010],[.0345,-.018],[.0300,-.046]],INK,{cols:56,occ:.45});
      b.turn([0,0,0],[[.0302,-.045],[.00001,-.045]],INK,{cols:40,occ:.15});
      for(let i=-2;i<=2;i++){
        const h=i*.0132,w=sqrt(.0352**2-h*h);
        b.grid(1,12,(u,v)=>{const a=u*2*PI;return [mix(-w,w,v),h+.0016*sin(a)-.0030*cos(a),-.010+.0085*cos(a)]},GLOSS,1);
      }
      b.grid(1,8,(u,v)=>{const a=u*2*PI;return [.0016*cos(a),mix(-.034,.034,v),-.021+.004*sin(a)]},GLOSS,1);
      b.dome([0,0,.0012],.0062,.0012,.0016,SILVER);
    });
  };
  vent(-.0500,.8440,-.5790,-.10);vent(.0500,.8440,-.5790,-.10);
  vent(-.6290,.7990,-.5790,.10);vent(.6290,.7990,-.5790,-.16);

  // Orange piping round the passenger's side of the dash, and the badge.
  const on=(x,y,up)=>[x,y,(face(x,y)??-.58)+up];
  const line=points=>{
    const path=[];
    for(let i=1;i<points.length;i++)for(let j=i>1?1:0;j<=12;j++)path.push([0,1].map(k=>mix(points[i-1][k],points[i][k],j/12)));
    for(let r=0;r<30;r++)for(let i=1;i<path.length-1;i++)for(let k=0;k<2;k++)path[i][k]=(path[i-1][k]+2*path[i][k]+path[i+1][k])/4;
    b.tube(path.map(([x,y])=>on(x,y,.0008)),.0015,ORANGE);
  };
  line([[.128,.480],[.128,.600],[.132,.735],[.190,.782],[.400,.774],[.720,.742]]);
  const h=.030,start=.290,left=face(start,.698)??-.55,right=face(start+.09,.698)??-.55;
  const flat=(x,y)=>[start+x,.688+y,(face(start,.688+y)??left)+(right-left)*x/.09+.0045];
  write(b,"One:",h,flat,WHITE,.09);
  write(b,"1",h,(x,y)=>flat((width("One:")+.24)*h+x,y),ORANGE,.12);

  // Centre stack: one curved plate of aluminium that narrows towards the console.
  const top=.800,bottom=.462,deep=new Map(),stack=y=>{const k=Math.round(y*2e3);deep.has(k)||deep.set(k,face(0,k/2e3)??-.45);return deep.get(k)};
  const even=y=>[-.012,-.006,0,.006,.012].reduce((s,d)=>s+stack(min(top,max(bottom,y+d))),0)/5;
  const half=y=>mix(.060,.0765,smooth((y-bottom)/(top-bottom)));
  const cap=t=>{const d=min(t,1-t)*(top-bottom);return d<.014?.014-sqrt(max(0,.014**2-(.014-d)**2)):0};
  b.loft(steps(80).map(t=>{
    const y=mix(top,bottom,t),w=half(y)-cap(t),z=even(y);
    return [[-w,-.004],[-w,.0030],[-w+.0008,.0046],[-w+.0026,.0052],...steps(8).map(q=>[mix(-w+.006,w-.006,q),.0054]),[w-.0026,.0052],[w-.0008,.0046],[w,.0030],[w,-.004]].map(([x,d])=>[x,y,z+d]);
  }),ALLOY);
  const plane=(x,y,up)=>{
    const g=(even(y+.02)-even(y-.02))/.04,l=hypot(1,g),n=[0,-g/l,1/l];
    return {o:[x,y+n[1]*up,even(y)+n[2]*up],r:[1,0,0],u:[0,n[2],-n[1]],f:n};
  };
  b.within(plane(0,.7605,.0062),()=>{
    b.slab(round([[-.0625,.0400],[.0625,.0400],[.0625,-.0400],[-.0625,-.0400]],.005),()=>.0020,.006,.0014,GLOSS);
    const id=[[-.0565,-.0345,0,0],[.0565,-.0345,1,0],[.0565,.0345,1,1],[-.0565,.0345,0,1]].map(([x,y,u,v])=>b.vertex([x,y,.0026],[0,0,1],MAP,1,[u,v]));
    b.ix.push(id[0],id[1],id[2],id[0],id[2],id[3]);
  });
  // The round keypad.
  b.within(plane(0,.6500,.0054),()=>{
    b.turn([0,0,0],[[.0520,-.002],[.0520,.0030],[.0508,.0044],[.0488,.0044],[.0478,.0030]],BRIGHT,{cols:72});
    b.turn([0,0,0],[[.0478,.0030],[.0470,.0008],[.0180,.0008]],INK,{cols:72});
    for(let i=0;i<12;i++){
      const a0=(i+.045)/12*2*PI,a1=(i+.955)/12*2*PI,at=(r,t)=>[r*cos(mix(a0,a1,t)),r*sin(mix(a0,a1,t))];
      b.slab(round([...steps(5).map(t=>at(.0462,t)),...steps(5).map(t=>at(.0268,1-t))],.0014,2),()=>.0040,.004,.0010,ALLOY);
      const m=(a0+a1)/2,c=[.0370*cos(m),.0370*sin(m)],spot=(x,y,w,h)=>b.fan([[c[0]+x-w,c[1]+y+h],[c[0]+x+w,c[1]+y+h],[c[0]+x+w,c[1]+y-h],[c[0]+x-w,c[1]+y-h]],()=>.0044,LIT);
      i%3===0?(spot(0,.0014,.0030,.0005),spot(0,-.0014,.0030,.0005)):i%3===1?(spot(0,0,.0028,.0005),spot(0,0,.0005,.0028)):b.fan(steps(16).map(t=>[c[0]+.0024*cos(t*2*PI),c[1]+.0024*sin(t*2*PI)]),()=>.0044,LIT);
    }
    b.turn([0,0,0],[[.0248,.0010],[.0246,.0052],[.0232,.0064],[.0212,.0066]],BRIGHT,{cols:56});
    b.turn([0,0,0],[[.0212,.0066],[.0204,.0056],[.00001,.0056]],GLOSS,{cols:48});
    shield(b,0,0,.0054,.0092,.0112,ALLOY,INK);
  });
  // Start button and two switches.
  b.within(plane(0,.5560,.0054),()=>{
    b.turn([0,0,0],[[.0165,-.001],[.0165,.0030],[.0152,.0042],[.0138,.0034]],BRIGHT,{cols:48});
    b.dome([0,0,.0046],.0136,.0010,.0020,ORANGE);
    for(const s of [-1,1]){
      b.slab(round([[s*.036-.0125,.0085],[s*.036+.0125,.0085],[s*.036+.0125,-.0085],[s*.036-.0125,-.0085]],.0035),()=>.0032,.004,.0012,GLOSS);
      b.fan([[s*.036-.0050,.0006],[s*.036+.0050,.0006],[s*.036+.0050,-.0006],[s*.036-.0050,-.0006]],()=>.0036,LIT);
    }
  });
  // Cup holder where the console levels out.
  b.within({o:[0,.4190,-.3300],r:[1,0,0],u:[0,.05,-.99875],f:[0,.99875,.05]},()=>{
    b.slab(round([[-.0600,.0720],[.0600,.0720],[.0600,-.0540],[-.0600,-.0540]],.020),()=>.0030,.010,.0018,ALLOY);
    b.turn([0,0,0],[[.0450,.0028],[.0446,.0062],[.0425,.0074],[.0400,.0062],[.0392,.0034]],BRIGHT,{cols:64});
    b.turn([0,0,0],[[.0392,.0034],[.0388,.0032],[.00001,.0032]],INK,{cols:48,occ:.25});
  });

  // A case for the rear-view mirror, and its arm.
  b.within({o:[0,.9865,-.4500],r:[1,0,0],u:[0,.98,.199],f:[0,-.199,.98]},()=>{
    const w=.0965,q=.0290;
    b.slab(round([[-w,q],[w,q],[w*.97,-q],[-w*.97,-q]],.014),()=>-.0012,.018,.0060,GLOSS);
    b.bar([[0,.012,-.022,.010,.006],[0,.050,-.040,.008,.005],[0,.085,-.055,.011,.006]],GLOSS);
  });

  // Steering column and its stalk stay still while the wheel turns.
  const {x,y,z,phi}=column,C=cos(phi),S=sin(phi);
  b.within({o:[x,y,z],r:[1,0,0],u:[0,C,S],f:[0,-S,C]},()=>{
    b.turn([0,-.008,0],[[.036,-.036],[.047,-.044],[.050,-.070],[.056,-.170]],SUEDE,{cols:56});
    const stalk=[[-.046,.004,-.062],[-.090,.010,-.060],[-.140,.018,-.054],[-.186,.026,-.046]];
    b.tube(stalk,.0052,BRIGHT,14);
    b.within({o:[-.186,.026,-.046],r:[0,0,1],u:[0,1,0],f:[-1,0,0]},()=>{
      b.turn([0,0,0],[[.0052,-.022],[.0082,-.018],[.0086,.004],[.0070,.010],[.00001,.011]],BRIGHT,{cols:28});
    });
  });
  return {position:b.p,normal:b.n,uv:b.uv,finish:b.f,index:b.ix};
}
export function koenigseggCabin(part,T){
  part.cabin=toGeometry(cabin(toArrays(part.cabin),part),T);
  part.wheel=toGeometry(wheel(),T);
  return part;
}
