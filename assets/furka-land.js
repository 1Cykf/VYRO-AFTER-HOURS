// The Furka Pass, surveyed: the line of the road, and the mountains it is cut into.
// The road climbs from Gletsch by six stacked hairpins to the Hotel Belvédère, runs
// on over the summit, and comes down past Tiefenbach to Realp. Hairpins lie side by
// side, so the ground is one height map in world metres and not strips along the road.
import {EXTRA} from "./road-width.js";
import {furkaTube} from "./tubes.js";
export const length=furkaTube.end;
const {abs,min,max,floor,round,sin,cos,hypot,exp,sign,PI,imul}=Math;
export const clamp=(x,a=0,b=1)=>min(b,max(a,x)),ease=t=>{t=clamp(t);return t*t*(3-2*t)},mix=(a,b,t)=>a+(b-a)*t;
export const hash=(a,b=0)=>{let t=imul(a^0x51b7,0x68e31da4)^imul(b+0x3c6e,0x1b56c4e9);t=imul(t^t>>>15,0x2c1b3c6d);return ((t^t>>>13)>>>0)/4294967296};
export function noise(x,y=0){
  const a=floor(x),b=floor(y),u=ease(x-a),v=ease(y-b);
  return mix(mix(hash(a,b),hash(a+1,b),u),mix(hash(a,b+1),hash(a+1,b+1),u),v);
}
export const random=seed=>()=>((seed=imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
const {mouth,exit}=furkaTube;

// The survey, one row per metre: position, heading, bend, climb, lean and widening.
const LEAD=460,count=length+2*LEAD+1;
const rows=Object.fromEntries(["x","y","z","yaw","curve","slope","lean","flare"].map(k=>[k,new Float64Array(count)]));
// Middles of the hairpins, in stations, with the way each one turns.
export const hairpins=[];
export let belvedere=0,summit=0;
{
  const {x,y,z,yaw,curve,slope,lean,flare}=rows,grade=new Float64Array(count);
  let at=0;
  const run=(n,g)=>{for(let i=0;i<n&&at<count;i++)grade[at++]=g};
  // Every bend eases in and out over three tenths of its length.
  const bend=(deg,R,g)=>{
    const turn=deg*PI/180,n=round(abs(turn)*R/.7),k=turn/(.7*n);
    for(let i=0;i<n&&at<count;i++){curve[at]=k*ease(min(i,n-i)/(.3*n));grade[at++]=g}
  };
  const hairpin=(way,g)=>{const from=at-LEAD;bend(176*way,34,g);hairpins.push([(from+at-LEAD)/2,way])};
  // Gletsch, on the valley floor below the glacier.
  run(LEAD+190,0);bend(48,240,.035);run(120,.042);bend(-30,260,.045);run(150,.045);bend(70,220,.05);
  for(let i=0;i<6;i++){
    const way=i%2?1:-1,g=.076;
    run(150,g);bend(-7*way,300,g);run(80,g);bend(7*way,300,g);run(150,g);
    hairpin(way,.034);
  }
  belvedere=hairpins[5][0];
  // Along the mountain to the summit.
  for(const [n,deg,R] of [[210,-30,200],[200,36,220],[180,-34,190],[220,30,240],[200,-20,300],[200,18,260]]){run(n,.066);bend(deg,R,.066)}
  run(280,.066);summit=at-LEAD+120;run(240,0);
  for(const [n,deg,R] of [[60,30,220],[250,-26,220],[260,24,240],[240,-28,240],[200,14,260]]){run(n,-.057);bend(deg,R,-.057)}
  run(200,-.057);hairpin(1,-.03);run(190,-.06);bend(-9,300,-.06);run(90,-.06);bend(9,300,-.06);run(190,-.06);hairpin(-1,-.03);
  for(let i=0;at<LEAD+length-640;i++){run(150+30*(i%3),-.056);bend([24,-38,30,-20,34,-32][i%6],[230,250,220,280,240,260][i%6],-.056)}
  run(count,0);
  // Grades change over some two hundred metres.
  const smooth=(row,h)=>{
    const from=row.slice();let sum=0;
    for(let i=-h;i<=h;i++)sum+=from[clamp(i,0,count-1)];
    for(let i=0;i<count;i++){row[i]=sum/(2*h+1);sum+=from[min(count-1,i+h+1)]-from[max(0,i-h)]}
  };
  for(let i=LEAD+length-560;i<count;i++)grade[i]=0;
  smooth(grade,60);smooth(grade,50);
  for(let i=0;i<LEAD+60;i++)grade[i]=0;
  for(let i=LEAD+length-60;i<count;i++)grade[i]=0;
  for(let i=1;i<count;i++){
    yaw[i]=yaw[i-1]+(curve[i]+curve[i-1])/2;
    const h=(yaw[i]+yaw[i-1])/2;
    x[i]=x[i-1]+sin(h);z[i]=z[i-1]-cos(h);y[i]=y[i-1]+(grade[i]+grade[i-1])/2;
  }
  const x0=x[LEAD],z0=z[LEAD],y0=y[LEAD];
  for(let i=0;i<count;i++){x[i]-=x0;z[i]-=z0;y[i]-=y0}
  for(let i=0;i<count;i++){
    slope[i]=(y[min(count-1,i+1)]-y[max(0,i-1)])/2;
    lean[i]=clamp((yaw[min(count-1,i+15)]-yaw[max(0,i-15)])*-.114,-.06,.06);
    flare[i]=1.2*ease((abs(curve[i])-1/110)/(1/42-1/110));
  }
  smooth(flare,18);
}
const read=row=>d=>{const e=clamp(d+LEAD,0,count-1.001),i=floor(e);return row[i]+(row[i+1]-row[i])*(e-i)};
export const heading=read(rows.yaw),curve=read(rows.curve),height=read(rows.y),slope=read(rows.slope),lean=read(rows.lean),flare=read(rows.flare);
export const east=read(rows.x),south=read(rows.z);
export function place(d,l=0,y=0,out={}){
  const h=heading(d);
  out.x=east(d)+l*cos(h);out.y=height(d)+y+l*lean(d);out.z=south(d)+l*sin(h);
  return out;
}

// Asphalt reaches 6 m from the centre and more in the hairpins. A stone wall, a rail
// or kerb stones stand along the edge. Both narrow to the tunnels at either end.
const EDGE=7.1;
export const extra=d=>EXTRA*(1-ease((d-length-60)/(exit-length-80)))+flare(d);
export function width(d){
  if(d<length)return mix(5.9,EDGE,ease((d-mouth-6)/60))+flare(d);
  return mix(EDGE,4.5,ease((d-length-60)/(exit-length-80)));
}

// The nearest station to a point, among those within some 40 m of it.
const HASH=40,near=new Map(),key=(i,j)=>i*8192+j;
for(let d=-LEAD;d<=length+LEAD;d+=4){
  const k=key(floor(east(d)/HASH),floor(south(d)/HASH));
  let list=near.get(k);if(!list)near.set(k,list=[]);
  list.push(d);
}
const hit={d:0,l:0,r:Infinity};
export function nearest(x,z){
  const a=floor(x/HASH),b=floor(z/HASH);
  let best=1600,at=null;
  for(let i=a-1;i<=a+1;i++)for(let j=b-1;j<=b+1;j++){
    const list=near.get(key(i,j));
    if(list)for(const d of list){const n=d+LEAD,u=rows.x[n]-x,v=rows.z[n]-z,q=u*u+v*v;if(q<best){best=q;at=d}}
  }
  if(at===null){hit.r=Infinity;return hit}
  for(let n=0;n<3;n++){
    const h=heading(at),u=x-east(at),v=z-south(at);
    at=clamp(at+(u*sin(h)-v*cos(h))/max(.4,1-curve(at)*(u*cos(h)+v*sin(h))),-LEAD,length+LEAD);
  }
  const h=heading(at),u=x-east(at),v=z-south(at);
  hit.d=at;hit.l=u*cos(h)+v*sin(h);hit.r=hypot(u,v);
  return hit;
}

// The mountains, on a grid of 25 m: a sheet stretched over the road, rising to a
// ridge in the north, falling to the river in the south, and rising again beyond it.
const CELL=25,BORDER=1500;
export const land={ready:false,cell:CELL,west:0,north:0,wide:0,deep:0,y:null,far:null,ice:null,rock:null,wet:null};
export const glacier={x:z=>210+90*sin(z/620)+60*sin(z/271+1),half:z=>150+110*ease((-1700-z)/900)+52*(noise(z/190,3)-.5)};
export let lake=null,river=[];
// Sharp crests: folded noise, each octave weighted by the one before and turned a little.
const ridge=(x,z,fine=5)=>{
  let s=0,a=.62,w=1;
  for(let i=0;i<fine;i++){
    const n=1-abs(2*noise(x+i*17.3,z-i*9.1)-1),v=n*n*w;
    s+=a*v;w=clamp(v*2.1);a*=.52;[x,z]=[x*1.62+z*1.18,z*1.62-x*1.18];
  }
  return s;
};
// Gullies and spurs that run down a slope facing north or south.
const spur=(x,s)=>{const u=x+70*noise(s/210,x/900);return .62*abs(2*noise(u/190,s/900)-1)+.38*abs(2*noise(u/74+9,s/420)-1)};

// Works in short steps, so that it can be spread over many frames.
export function* prepare(){
  if(land.ready)return;
  let west=1e9,eastmost=-1e9,north=1e9,southmost=-1e9;
  for(let d=mouth;d<=exit;d+=5){west=min(west,east(d));eastmost=max(eastmost,east(d));north=min(north,south(d));southmost=max(southmost,south(d))}
  west=floor((west-BORDER)/CELL)*CELL;north=floor((north-BORDER)/CELL)*CELL;
  const wide=floor((eastmost+BORDER-west)/CELL)+1,deep=floor((southmost+BORDER-north)/CELL)+1,size=wide*deep;
  Object.assign(land,{west,north,wide,deep});
  const Y=new Float32Array(size),pin=new Uint8Array(size),index=new Int32Array(size).fill(-1);
  // Pin the sheet to the road.
  const sum=new Float32Array(size),weight=new Float32Array(size);
  for(let d=mouth-60;d<=exit+60;d+=3){
    const u=(east(d)-west)/CELL,v=(south(d)-north)/CELL,i=floor(u),j=floor(v);
    for(const [a,b] of [[0,0],[1,0],[0,1],[1,1]]){
      const w=(a?u-i:1-u+i)*(b?v-j:1-v+j),k=(j+b)*wide+i+a;
      sum[k]+=w*height(d);weight[k]+=w;index[k]=round(d);
    }
  }
  yield;
  // Fill the rest from coarser and coarser copies, then let the sheet settle.
  const levels=[{w:wide,h:deep,s:sum,n:weight}];
  while(levels[levels.length-1].w>2||levels[levels.length-1].h>2){
    const {w,h,s,n}=levels[levels.length-1],W=(w+1)>>1,H=(h+1)>>1,S=new Float32Array(W*H),C=new Float32Array(W*H);
    for(let j=0;j<h;j++)for(let i=0;i<w;i++){const k=j*w+i,q=(j>>1)*W+(i>>1);if(n[k]){const g=min(1,n[k]);S[q]+=s[k]/n[k]*g;C[q]+=g}}
    levels.push({w:W,h:H,s:S,n:C});
  }
  let above=null;
  for(let q=levels.length-1;q>=0;q--){
    const {w,h,s,n}=levels[q],out=new Float32Array(w*h);
    for(let j=0;j<h;j++)for(let i=0;i<w;i++){
      const k=j*w+i;
      if(!above){out[k]=n[k]?s[k]/n[k]:0;continue}
      const u=clamp(i/2-.25,0,above.w-1),v=clamp(j/2-.25,0,above.h-1),a=floor(u),b=floor(v),c=min(above.w-1,a+1),e=min(above.h-1,b+1);
      const up=mix(mix(above.out[b*above.w+a],above.out[b*above.w+c],u-a),mix(above.out[e*above.w+a],above.out[e*above.w+c],u-a),v-b);
      const t=min(1,n[k]);out[k]=n[k]?mix(up,s[k]/n[k],t):up;
    }
    above={w,h,out};
  }
  Y.set(above.out);yield;
  for(let k=0;k<size;k++)if(weight[k]>.35){pin[k]=1;Y[k]=sum[k]/weight[k]}
  yield;
  for(let n=0;n<40;n++){
    for(let j=1;j<deep-1;j++)for(let i=1+(j+n&1);i<wide-1;i+=2){const k=j*wide+i;if(!pin[k])Y[k]=(Y[k-1]+Y[k+1]+Y[k-wide]+Y[k+wide])/4}
    if(n%4===3)yield;
  }
  // Distance to the road, by handing the nearest station on from cell to cell.
  const far=new Float32Array(size).fill(1e6);
  const gap=(k,i,j)=>{const d=index[k];return d<0?1e6:hypot(west+i*CELL-east(d),north+j*CELL-south(d))};
  for(let j=0;j<deep;j++)for(let i=0;i<wide;i++)far[j*wide+i]=gap(j*wide+i,i,j);
  const take=(k,i,j,from)=>{if(index[from]<0)return;const g=hypot(west+i*CELL-east(index[from]),north+j*CELL-south(index[from]));if(g<far[k]){far[k]=g;index[k]=index[from]}};
  for(let pass=0;pass<2;pass++){
    for(let j=1;j<deep;j++)for(let i=1;i<wide-1;i++){const k=j*wide+i;for(const q of [k-1,k-wide,k-wide-1,k-wide+1])take(k,i,j,q);if(i===wide-2&&j%20===0)yield}
    for(let j=deep-2;j>=0;j--)for(let i=wide-2;i>0;i--){const k=j*wide+i;for(const q of [k+1,k+wide,k+wide+1,k+wide-1])take(k,i,j,q);if(i===1&&j%20===0)yield}
    yield;
  }
  // How far north and south the road goes at each x, and where the river runs.
  const top=new Float32Array(wide).fill(1e9),foot=new Float32Array(wide).fill(-1e9);
  for(let d=mouth;d<=exit;d+=5){
    const i=round((east(d)-west)/CELL),v=south(d);
    top[i]=min(top[i],v);foot[i]=max(foot[i],v);
  }
  for(const row of [top,foot]){
    const seen=[];for(let i=0;i<wide;i++)if(abs(row[i])<1e8)seen.push(i);
    for(let i=0;i<wide;i++)if(abs(row[i])>=1e8){const q=seen.reduce((a,b)=>abs(b-i)<abs(a-i)?b:a);row[i]=row[q]}
    const reach=row===top?min:max,wideRow=row.map((v,i)=>{
      // Stacked hairpins need open ground around them, so there the ridges stand back.
      const x=west+i*CELL,n=hairpins.some(([d])=>abs(east(d)-x)<560)?22:6;
      for(let k=-n;k<=n;k++)v=reach(v,row[clamp(i+k,0,wide-1)]);return v;
    });
    for(let i=0;i<wide;i++){let s=0,n=0;for(let k=-13;k<=13;k++){const w=14-abs(k);s+=w*wideRow[clamp(i+k,0,wide-1)];n+=w}row[i]=s/n}
  }
  const knots=[[500,7],[1330,9],[summit,13],[hairpins[6][0],78],[hairpins[7][0]+300,42],[length-900,16],[length,9]].map(([d,h])=>[east(d),height(d)-h]).sort((a,b)=>a[0]-b[0]);
  const floorAt=x=>{
    if(x<=knots[0][0])return knots[0][1];
    for(let i=1;i<knots.length;i++)if(x<=knots[i][0])return mix(knots[i-1][1],knots[i][1],ease((x-knots[i-1][0])/(knots[i][0]-knots[i-1][0])));
    return knots[knots.length-1][1];
  };
  yield;
  // The glacier ends in a lake a little below the hotel; bare slabs drop from there.
  const b={x:east(belvedere),z:south(belvedere),y:height(belvedere)};
  lake={x:glacier.x(b.z-170),z:b.z-170,y:b.y-6,rx:125,rz:74};
  const Z=Float32Array.from(Y),ice=new Float32Array(size),rock=new Float32Array(size),wet=new Float32Array(size);
  river=[];
  for(let j=0;j<deep;j++){
    const z=north+j*CELL;
    for(let i=0;i<wide;i++){
      const x=west+i*CELL,k=j*wide+i,r=far[k],clear=ease((r-18)/70),base=Y[k];
      const up=top[i]-z,down=z-foot[i],bed=floorAt(x);
      let h=base;
      if(up>0){
        const p=ease(up/420),crag=ridge(x/980,z/980);
        h+=clear*(up*.56*exp(-up/1700)+p*(crag-.36)*480+ease(up/260)*(1-.5*p)*70*(spur(x,up)-.4));
      }
      if(down>0){
        const gate=exp(-(((x-east(mouth))/520)**2))+exp(-(((x-east(exit))/520)**2)),fall=max(0,base-bed),bank=down*.52,valley=mix(fall/.52+105,-40,min(1,gate*1.3)),over=max(0,down-valley);
        const drop=fall*(1-exp(-bank/max(12,fall)*1.25));
        h-=clear*drop;
        const p=ease(over/480),crag=ridge(x/930+40,z/930);
        h+=clear*(over*.6*exp(-over/1700)+p*(crag-.36)*470+ease(over/260)*(1-.5*p)*80*(spur(x+500,over)-.4)-ease(down/60)*ease((fall-20)/60)*ease(1-over/200)*26*spur(x,down));
        const stream=abs(down-valley+38+26*sin(x/170)+12*sin(x/61));
        if(fall>5&&gate<.2&&stream<34){wet[k]=max(wet[k],1-stream/34)}
      }
      // The west side of the basin at Gletsch, towards the Grimsel.
      const w=-420-x-90*noise(z/300);
      if(w>0)h+=w*.52*exp(-w/1300)+ease(w/500)*(ridge(x/900+7,z/900)-.36)*430;
      // Hills over the tunnels.
      for(const [gate,way] of [[mouth,-1],[exit,1]]){
        const a=heading(gate),u=x-east(gate),v=z-south(gate),along=way*(u*sin(a)-v*cos(a)),side=u*cos(a)+v*sin(a);
        if(along>-60)h=max(h,height(gate)+(12+.5*max(0,along)*exp(-max(0,along)/900))*exp(-((side/(230+.3*max(0,along)))**2))*ease((along+60)/60)-(along<12?40*exp(-side*side/900):0));
      }
      // Ribs and couloirs, too small for the ranges above.
      if(r>60)h+=ease((r-60)/240)*(up>0||down>0||w>0?52:0)*(ridge(x/230+3,z/230,3)-.42);
      // Ice, the lake, and the polished granite under them.
      const gx=glacier.x(z),half=glacier.half(z),o=abs(x-gx),snout=lake.z-60;
      if(z<snout+60){
        const s=snout-z,m=ease((half+110-o)/130)*ease((s+60)/60);
        const top_=lake.y+3+max(0,s)*.17+34*ease(s/260)+9*(1-(o/half)**2)+7*(noise(x/60,z/34)-.5);
        h=mix(h,top_,m);ice[k]=ease((half-o)/40)*ease((s-4)/40);
        rock[k]=max(rock[k],ease((half+190-o)/90)*(1-ice[k])*ease((s+60)/60));
      }
      const q=hypot((x-lake.x)/lake.rx,(z-lake.z)/lake.rz);
      if(q<1.75){h=mix(h,lake.y-3*ease((1-q)/.4)+5*ease((q-1)/.5),ease((1.75-q)/.55));rock[k]=max(rock[k],ease((1.75-q)/.5))}
      const t=(z-lake.z-lake.rz)/560;
      if(t>-.05&&t<1){
        const s=ease((175+60*t-abs(x-gx-20))/90)*ease((1-t)/.18),slab=mix(lake.y+4,floorAt(gx)+16,ease(clamp(t*1.06)))+13*(noise(x/42,z/66)-.5);
        h=mix(h,slab,s*clear);rock[k]=max(rock[k],s);
        wet[k]=max(wet[k],s*ease(1-abs(x-gx-20-26*sin(z/71))/30));
      }
      Z[k]=h;
    }
    if(j%2)yield;
  }
  Object.assign(land,{y:Z,far,ice,rock,wet});
  land.ready=true;
}
export function survey(){if(!land.ready)for(const _ of prepare());}
// Smooth reading of a grid: a cubic spline for height, straight lines for the rest.
function spline(x,z){
  const u=clamp((x-land.west)/CELL,1,land.wide-3.001),v=clamp((z-land.north)/CELL,1,land.deep-3.001),i=floor(u),j=floor(v),a=u-i,b=v-j;
  const A=1-a,B=1-b,p0=A*A*A/6,p1=(3*a*a*a-6*a*a+4)/6,p3=a*a*a/6,p2=1-p0-p1-p3,q0=B*B*B/6,q1=(3*b*b*b-6*b*b+4)/6,q3=b*b*b/6,q2=1-q0-q1-q3;
  const y=land.y,w=land.wide,row=k=>p0*y[k]+p1*y[k+1]+p2*y[k+2]+p3*y[k+3],k=(j-1)*w+i-1;
  return q0*row(k)+q1*row(k+w)+q2*row(k+2*w)+q3*row(k+3*w);
}
export function level(row,x,z){
  const u=clamp((x-land.west)/CELL,0,land.wide-1.001),v=clamp((z-land.north)/CELL,0,land.deep-1.001),i=floor(u),j=floor(v),k=j*land.wide+i;
  return mix(mix(row[k],row[k+1],u-i),mix(row[k+land.wide],row[k+land.wide+1],u-i),v-j);
}

// Where the hotel stands: a paved level inside its bend.
export const terrace=(()=>{
  const way=hairpins[5][1],h=heading(belvedere),R=34,inner=way*(width(belvedere)+3);
  // `ux,uz` points out of the building towards the bend.
  return {x:east(belvedere)+cos(h)*inner,z:south(belvedere)+sin(h)*inner,ux:-cos(h)*way,uz:-sin(h)*way,y:height(belvedere)-.05,R};
})();
// The mountain itself, without the road: spline, boulder fields and hollows.
export function wild(x,z,far=level(land.far,x,z)){
  const ice=level(land.ice,x,z),rough=ease((far-12)/40)*(1-.75*ice);
  let y=spline(x,z);
  if(rough>0)y+=rough*(5.5*(noise(x/37,z/37)-.5)+2.1*(noise(x/13,z/13)-.5)+.8*(noise(x/5.1,z/5.1)-.5));
  const u=x-terrace.x,v=z-terrace.z,along=-(u*terrace.ux+v*terrace.uz),side=abs(u*terrace.uz-v*terrace.ux);
  if(along>-30&&along<90&&side<44)y=mix(y,terrace.y,ease((along+30)/20)*ease((90-along)/34)*ease((44-side)/18));
  return y;
}
const RISE=10.1;
// Height of the ground. `seat` gives the road beside a point when it is known.
export function terrain(x,z,seat=nearest(x,z)){
  const {d,l,r}=seat;
  if(r>38)return wild(x,z);
  const a=abs(l),w=width(d);
  // Over a tunnel the hill closes, a little higher than its crown.
  const past=d<mouth?mouth-d:d>exit?d-exit:0;
  if(past>0)return max(wild(x,z,max(20,r)),height(d)+RISE+min(9,past*.35)+.9*noise(x/7,z/7));
  const open=min(d-mouth,exit-d),bed=height(d)+lean(d)*clamp(l,-w,w)-.06-.07*max(0,a-w);
  let y=mix(bed,wild(x,z,r),ease((a-w-.7)/17));
  if(open<40)y=max(y,bed+(RISE+1)*exp(-open/13)*ease((a-w-1.6)/9));
  return y;
}
export function ground(d,l){
  if(abs(l)<=width(d))return height(d)+l*lean(d);
  survey();
  const h=heading(d),x=east(d)+l*cos(h),z=south(d)+l*sin(h);
  return terrain(x,z,abs(l)<20?{d,l,r:abs(l)}:nearest(x,z));
}
