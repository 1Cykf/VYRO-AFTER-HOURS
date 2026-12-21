// The middle of the GT3 RS steering wheel: airbag pad, crest, button spokes,
// rotary switches and the split lower spoke. The scan keeps its rim, its yellow
// marker and its shift paddles. Metres; x right, y up, z towards the driver.
const {PI,sin,cos,hypot,min,max,abs}=Math;
const mix=(a,b,t)=>a+(b-a)*t,smooth=t=>{t=min(1,max(0,t));return t*t*(3-2*t)};
// Trim numbers of the cabin shader.
const PLASTIC=3,GLOSS=63,INK=5,SILVER=8,BRIGHT=64,HIDE=68,GOLD=58,RED=28,WHITE=61;
const HUB=[0,-.0225];

class Build{
  p=[];n=[];uv=[];f=[];ix=[];
  vertex(p,n,m,occ=1){
    const l=hypot(...n)||1;
    this.p.push(...p);this.n.push(n[0]/l,n[1]/l,n[2]/l);this.uv.push(p[0]*8,p[1]*8);this.f.push(m,occ,0);
    return this.p.length/3-1;
  }
  grid(rows,cols,at,m,occ){
    // Normals come from the surface itself, so round parts stay round.
    const e=1e-3,first=this.p.length/3;
    for(let j=0;j<=rows;j++)for(let i=0;i<=cols;i++){
      const u=i/cols,v=j/rows,p=at(u,v),a=at(u-e,v),b=at(u+e,v),c=at(u,max(0,v-e)),d=at(u,min(1,v+e));
      const U=b.map((x,k)=>x-a[k]),V=d.map((x,k)=>x-c[k]);
      let n=[U[1]*V[2]-U[2]*V[1],U[2]*V[0]-U[0]*V[2],U[0]*V[1]-U[1]*V[0]];
      if(hypot(...n)<1e-14)n=[0,0,1];
      this.vertex(p,n,m,typeof occ==="function"?occ(u,v):occ);
    }
    const w=cols+1;
    for(let j=0;j<rows;j++)for(let i=0;i<cols;i++){const a=first+j*w+i;this.ix.push(a,a+1,a+w,a+1,a+w+1,a+w)}
  }
  // profile: [radius, height] pairs turned about an axis through c.
  turn(c,profile,m,{cols=48,tilt=0,occ=1,wave=0}={}){
    const n=profile.length-1;
    for(let k=0;k<n;k++)this.grid(1,cols,(u,v)=>{
      const [r0,h0]=profile[k],[r1,h1]=profile[k+1],a=u*2*PI;
      const r=mix(r0,r1,v)*(1+(wave?wave*cos(a*24):0)),h=mix(h0,h1,v);
      return [c[0]+r*cos(a),c[1]+r*sin(a),c[2]+h+r*cos(a)*tilt];
    },m,occ);
  }
  dome(c,R,crown,edge,m){
    // A shallow crown that rolls over to a soft edge.
    this.grid(26,72,(u,v)=>{
      const a=u*2*PI,q=min(1,v/.72),t=max(0,(v-.72)/.28)*PI/2;
      const r=v<.72?q*(R-edge):R-edge+edge*sin(t);
      const z=v<.72?crown*(1-q*q):-edge*(1-cos(t));
      return [c[0]+r*cos(a),c[1]+r*sin(a),c[2]+z];
    },m,(u,v)=>1-.35*smooth((v-.8)/.2));
  }
  // A flat outline with a rounded edge. z is a height for each point.
  slab(outline,z,depth,edge,m,occ=1){
    const N=outline.length,cx=outline.reduce((s,p)=>s+p[0],0)/N,cy=outline.reduce((s,p)=>s+p[1],0)/N;
    const inward=outline.map((p,i)=>{
      const a=outline[(i+N-1)%N],b=outline[(i+1)%N],l=hypot(b[0]-a[0],b[1]-a[1])||1;
      let n=[(b[1]-a[1])/l,-(b[0]-a[0])/l];
      if(n[0]*(p[0]-cx)+n[1]*(p[1]-cy)<0)n=n.map(v=>-v);
      return n;
    });
    const rows=5,first=this.p.length/3;
    for(let j=0;j<=rows+1;j++)outline.forEach((p,i)=>{
      const t=min(j,rows)/rows*PI/2,k=edge*(1-sin(t)),[nx,ny]=inward[i],x=p[0]-nx*k,y=p[1]-ny*k;
      this.vertex([x,y,z(x,y)-edge*(1-cos(t))-(j>rows?depth:0)],j>rows?[nx,ny,0]:[nx*sin(t),ny*sin(t),cos(t)],m,j>rows?occ*.55:occ);
    });
    for(let j=0;j<=rows;j++)for(let i=0;i<N;i++){
      const a=first+j*N+i,b=first+j*N+(i+1)%N;this.ix.push(a,b,a+N,b,b+N,a+N);
    }
    this.fan(outline.map((p,i)=>[p[0]-inward[i][0]*edge,p[1]-inward[i][1]*edge]),z,m,occ);
  }
  fan(outline,z,m,occ=1){
    const N=outline.length,cx=outline.reduce((s,p)=>s+p[0],0)/N,cy=outline.reduce((s,p)=>s+p[1],0)/N;
    const c=this.vertex([cx,cy,z(cx,cy)],[0,0,1],m,occ),a=outline.map(([x,y])=>this.vertex([x,y,z(x,y)],[0,0,1],m,occ));
    for(let i=0;i<N;i++)this.ix.push(c,a[i],a[(i+1)%N]);
  }
  // A strip between two edges, each a list of points of equal length.
  strip(a,b,z,m,occ=1){
    const n=[0,0,1],A=a.map(([x,y])=>this.vertex([x,y,z],n,m,occ)),B=b.map(([x,y])=>this.vertex([x,y,z],n,m,occ));
    for(let i=0;i<A.length-1;i++)this.ix.push(A[i],A[i+1],B[i],A[i+1],B[i+1],B[i]);
  }
  // A rounded bar along points [x,y,z,half width,half depth].
  bar(points,m){
    const n=points.length-1;
    const at=v=>{const t=v*n,i=min(n-1,Math.floor(t)),s=smooth(t-i);return points[i].map((q,k)=>mix(q,points[i+1][k],k<3?t-i:s))};
    this.grid(n*8,28,(u,v)=>{
      const q=at(v),o=u*2*PI,c=cos(o),s=sin(o),X=Math.sign(c)*abs(c)**.62,Z=Math.sign(s)*abs(s)**.62;
      return [q[0]+X*q[3],q[1],q[2]+Z*q[4]];
    },m,1);
  }
}
// A polygon with its corners rounded off.
function round(points,r,steps=6){
  const out=[],N=points.length;
  points.forEach((p,i)=>{
    const a=points[(i+N-1)%N],b=points[(i+1)%N];
    const la=hypot(a[0]-p[0],a[1]-p[1]),lb=hypot(b[0]-p[0],b[1]-p[1]),k=min(r,la*.45,lb*.45);
    const s=[mix(p[0],a[0],k/la),mix(p[1],a[1],k/la)],e=[mix(p[0],b[0],k/lb),mix(p[1],b[1],k/lb)];
    for(let j=0;j<=steps;j++){const t=j/steps;out.push([0,1].map(q=>(1-t)*(1-t)*s[q]+2*t*(1-t)*p[q]+t*t*e[q]))}
  });
  return out;
}

// Half the width of the shield, from 0 at its top to 1 at its point.
export const shield=t=>t<.36?1-.05*sin(PI*t/.36):t>=1?0:Math.pow(1-((t-.36)/.64)**2.1,.8);
function crest(b,x,y,z,W,H){
  const steps=n=>Array.from({length:n+1},(_,i)=>i/n);
  const shape=(k,w0,w1,m,dz,t0=0,t1=1,n=30)=>{
    // Between two fractions of the width, from t0 to t1 of the height.
    const rows=steps(n).map(q=>mix(t0,t1,q)),Y=t=>y+(.5-t)*H*k;
    b.strip(rows.map(t=>[x+w0(shield(t))*W*k,Y(t)]),rows.map(t=>[x+w1(shield(t))*W*k,Y(t)]),z+dz,m);
  };
  const all=[s=>-s,s=>s];
  shape(1.09,...all,GOLD,0);shape(1.025,...all,INK,.00012);shape(.985,...all,GOLD,.00024);
  // The name bar, then red and black bands across from the antlers.
  shape(.985,...all,INK,.0003,.155,.17,1);
  for(let i=0;i<7;i++)shape(.985,()=>-.78+i*.235,()=>-.78+i*.235+.14,INK,.0003,.05,.12,1);
  const bands=(side,t0,t1)=>{for(let i=0;i<6;i++){
    const a=mix(t0,t1,i/6),c=mix(t0,t1,(i+1)/6);
    shape(.985,s=>side*min(.04,s),s=>side*s*.985,i%2?INK:RED,.0003,a,c,6);
  }};
  bands(1,.18,.5);bands(-1,.52,.93);
  shape(.985,s=>-min(.03,s),s=>min(.03,s),INK,.00036,.17,.97);
  shape(.985,s=>-s,s=>s,INK,.00036,.5,.52,2);
  // Three antlers in each gold quarter.
  const antler=(cx,cy,w)=>{
    const row=steps(10).map(q=>[q*2-1,q]),X=q=>x+(cx+q*w)*W,Y=t=>y+(.5-t)*H*.985;
    b.strip(row.map(([q])=>[X(q),Y(cy+.035*q*q)]),row.map(([q])=>[X(q),Y(cy+.024+.035*q*q-.016*abs(q))]),z+.0003,INK);
  };
  for(let i=0;i<3;i++){antler(-.55,.215+i*.09,.34-i*.03);antler(.42-i*.05,.565+i*.09,.3-i*.06)}
  // The small shield with the horse of Stuttgart.
  const k=.40;
  shape(k*1.16,...all,INK,.00042);shape(k,...all,GOLD,.0005);
  const horse=[[-.10,-.62],[-.02,-.30],[-.16,-.06],[-.42,.02],[-.20,.12],[-.06,.34],[.02,.60],[.16,.70],[.42,.56],[.36,.44],[.22,.46],[.26,.22],[.52,.24],[.28,.04],[.22,-.18],[.34,-.42],[.24,-.66],[.12,-.36],[.02,-.62]];
  b.fan(horse.map(([u,v])=>[x+u*W*k*.95,y+v*H*k*.42+.0002]),()=>z+.0006,INK);
}

function middle(b){
  const [hx,hy]=HUB;
  // Carrier behind the pad.
  b.turn([hx,hy,0],[[.030,-.052],[.058,-.040],[.0715,-.012],[.0735,.004],[.0725,.0085],[.0700,.0105],[.0655,.0105]],PLASTIC,{cols:72,occ:.8});
  b.turn([hx,hy,0],[[.0672,.0105],[.0668,.0135],[.0655,.0143],[.0644,.0130]],SILVER,{cols:72});
  b.turn([hx,hy,0],[[.0650,.0120],[.0632,.006]],INK,{cols:72,occ:.35});
  b.dome([hx,hy,.0268],.0632,.0062,.0125,HIDE);
  b.turn([hx,hy,0],[[.0632,.0143],[.0632,.004]],HIDE,{cols:72,occ:.45});
  crest(b,hx,hy+.0005,.0331,.0132,.0345);

  for(const s of [-1,1]){
    const flip=list=>list.map(([x,y])=>[s*x,y]);
    // The spoke meets the rim a little nearer to the driver than the hub.
    const z=x=>mix(.0075,.0215,smooth((abs(x)-.055)/.085));
    b.slab(flip(round([[.050,.034],[.098,.027],[.145,.0215],[.149,-.002],[.145,-.0235],[.105,-.036],[.058,-.050]],.008)),x=>z(x),.022,.0045,PLASTIC);
    const panel=[[.0715,.0195],[.104,.0165],[.1325,.0138],[.1350,-.002],[.1320,-.0168],[.104,-.0215],[.0765,-.0265],[.0745,-.003]];
    const grow=k=>panel.map(([x,y])=>[mix(.1075,x,k),mix(-.0035,y,k)]);
    b.slab(flip(round(grow(1.09),.0065)),x=>z(x)+.0022,.003,.0016,SILVER);
    b.slab(flip(round(grow(.985),.0055)),x=>z(x)+.0028,.002,.0008,GLOSS);
    // A roller between two rockers, and a key at either end.
    const key=(x,y,w,h,m,up=.0022)=>b.slab(flip(round([[x-w,y+h],[x+w,y+h],[x+w,y-h],[x-w,y-h]],min(w,h)*.7,4)),q=>z(q)+.0028+up,.003,.0009,m);
    key(.108,.0085,.0125,.0040,PLASTIC);key(.108,-.0145,.0125,.0040,PLASTIC);
    key(.0865,-.0030,.0058,.0088,PLASTIC);key(.1265,-.0020,.0048,.0080,PLASTIC);
    b.grid(14,20,(u,v)=>{
      const a=v*PI,r=.0056+.0002*cos(u*PI*20);
      return [s*(.108+(u-.5)*.019),-.003+r*cos(a),z(.108)+.0026+r*.72*sin(a)];
    },BRIGHT,1);
    const mark=(x,y,w,h)=>b.fan(flip([[x-w,y+h],[x+w,y+h],[x+w,y-h],[x-w,y-h]]),q=>z(q)+.0053,WHITE);
    mark(.0865,.0012,.0018,.00028);mark(.0865,-.0072,.0018,.00028);if(s>0)mark(.0865,.0012,.00028,.0018);
    mark(.1265,.0018,.0016,.00028);mark(.1265,-.0058,.0016,.00028);
    mark(.104,.0085,.0016,.00028);mark(.112,.0085,.00028,.0014);mark(.104,-.0145,.0016,.00028);mark(.112,-.0145,.0014,.00028);

    // Rotary switches on a bracket that follows the pad.
    const ring=(r,a)=>[s*(r*cos(a)),hy+r*sin(a)],arc=[];
    for(let i=0;i<=14;i++)arc.push(ring(.0668,mix(-.36,-1.13,i/14)));
    for(let i=0;i<=14;i++)arc.push(ring(.1010,mix(-1.07,-.40,i/14)));
    b.slab(round(arc,.003,2),()=>.0035,.012,.003,PLASTIC,.85);
    for(const [x,y,turn] of [[.0885,-.0660,.75],[.0590,-.0955,-.35]]){
      const c=[s*x,y,.0035];
      b.turn(c,[[.0148,-.004],[.0150,.0022],[.0143,.0034],[.0134,.0036]],SILVER,{cols:48});
      b.turn(c,[[.0132,.002],[.0128,.0118]],INK,{cols:144,wave:.022});
      b.turn(c,[[.0128,.0118],[.0119,.0130],[.0106,.0132]],BRIGHT,{cols:48});
      b.turn(c,[[.0106,.0132],[.0098,.0126],[.00001,.0126]],GLOSS,{cols:48});
      const d=[sin(turn*s),cos(turn*s)],q=[d[1],-d[0]],P=(a,w)=>[c[0]+d[0]*a+q[0]*w,c[1]+d[1]*a+q[1]*w];
      b.fan([P(.0096,-.0007),P(.0096,.0007),P(.0030,.0007),P(.0030,-.0007)],()=>c[2]+.0129,WHITE);
    }
    // Lower spoke: two slim arms with daylight between them.
    b.bar([[s*.0215,-.080,-.002,.0085,.008],[s*.0215,-.100,.004,.0078,.0068],[s*.0225,-.125,.011,.0072,.0062],[s*.0250,-.148,.0155,.0080,.0062],[s*.0285,-.166,.0165,.0105,.0066]],SILVER);
  }
  b.slab(round([[-.036,-.1535],[-.015,-.1505],[.015,-.1505],[.036,-.1535],[.039,-.168],[-.039,-.168]],.004),()=>.0200,.010,.0028,SILVER);
}

// src and the result: {position,normal,uv,finish,index} as plain arrays.
export function rebuild(src){
  const {position:p,normal:n,uv,finish:f,index:ix}=src,b=new Build(),moved=new Map();
  const take=i=>{
    if(!moved.has(i)){
      moved.set(i,b.p.length/3);
      b.p.push(p[i*3],p[i*3+1],p[i*3+2]);b.n.push(n[i*3],n[i*3+1],n[i*3+2]);b.uv.push(uv[i*2],uv[i*2+1]);b.f.push(f[i*3],f[i*3+1],f[i*3+2]);
    }
    return moved.get(i);
  };
  for(let k=0;k<ix.length;k+=3){
    const i=ix[k],m=f[i*3],paddle=m===9||m===28&&abs(p[i*3])>.05;
    if(m===67||m===81||paddle)b.ix.push(take(i),take(ix[k+1]),take(ix[k+2]));
  }
  middle(b);
  return {position:b.p,normal:b.n,uv:b.uv,finish:b.f,index:b.ix};
}
export function porscheWheel(part,T){
  const g=part.wheel,a=g.attributes,signed=a.normal.array,k=signed instanceof Int8Array?1/127:1;
  const out=rebuild({position:a.position.array,normal:Array.from(signed,v=>v*k),uv:a.uv.array,finish:a.finish.array,index:g.index.array});
  const made=new T.Geometry();
  for(const [name,size] of [["position",3],["normal",3],["uv",2],["finish",3]])made.setAttribute(name,new T.Attribute(new Float32Array(out[name]),size));
  made.setIndex(new T.Attribute(new Uint32Array(out.index),1));
  part.wheel=made;
  return part;
}
