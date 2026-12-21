import {crown} from "./branches.js?v=9";
import {extraWidth,EXTRA} from "./road-width.js";
// Local survey for the east-west road. d is northing from the original
// station datum, l is signed distance across the pass, both in metres.
// Away from the intersection this is a fixed frame, independent of the bends
// on the main road. The existing network packets carry these coordinates.
export const junction=88,edge=4.585;
export const mouths=d=>Math.abs(d-junction)<=8;
export const across=(d,l)=>d<690&&Math.abs(l)>edge+extraWidth(d);
const {hypot,sin,cos,abs,min,max}=Math;
const clamp=x=>max(0,min(1,x));
const smooth=x=>clamp(x)**2*(3-2*clamp(x));
export const roads=[],squares=[];
const cells=new Map();
const key=(a,b)=>a*1000+b;
function index(a,b,road){
  const dx=b[0]-a[0],dy=b[1]-a[1],length=hypot(dx,dy);
  if(length<.001)return;
  const segment={x:a[0],y:a[1],dx:dx/length,dy:dy/length,length,road,start:road.length};
  for(let i=Math.floor((min(a[0],b[0])-12)/24);i<=Math.floor((max(a[0],b[0])+12)/24);i++)
    for(let j=Math.floor((min(a[1],b[1])-12)/24);j<=Math.floor((max(a[1],b[1])+12)/24);j++){
      const k=key(i,j);
      if(!cells.has(k))cells.set(k,[]);
      cells.get(k).push(segment);
    }
}
export function nearest(x,y){
  const candidates=cells.get(key(Math.floor(x/24),Math.floor(y/24)));
  if(!candidates)return;
  let best=Infinity,hit;
  for(const s of candidates){
    const a=x-s.x,b=y-s.y,t=max(0,min(s.length,a*s.dx+b*s.dy));
    const u=a-t*s.dx,v=b-t*s.dy,r=u*u+v*v;
    if(r<best){best=r;hit={u,v,dx:s.dx,dy:s.dy,road:s.road,station:s.start+t,dist:Math.sqrt(r)}}
  }
  return hit;
}
function route(name,side,points){
  // Round corners with a quadratic tangent to both adjoining straights.
  const path=[],road={name,side,path,length:0};
  const add=(x,y)=>{
    const old=path.at(-1),p=[x*side,y+junction];
    if(old){
      const dist=hypot(p[0]-old[0],p[1]-old[1]);
      if(dist<.001)return;
      for(let i=1,n=Math.ceil(dist/2);i<n;i++)path.push([old[0]+(p[0]-old[0])*i/n,old[1]+(p[1]-old[1])*i/n]);
    }
    path.push(p);
  };
  add(...points[0]);
  for(let i=1;i<points.length-1;i++){
    const [x,y]=points[i],[a,b]=points[i-1],[c,d]=points[i+1];
    const l=hypot(a-x,b-y),r=hypot(c-x,d-y),span=min(92,l*.46,r*.46);
    for(let j=0,n=Math.ceil(span);j<=n;j++){
      const t=j/n,u=(1-t)**2*span/l,v=t*t*span/r;
      add(x+(a-x)*u+(c-x)*v,y+(b-y)*u+(d-y)*v);
    }
  }
  add(...points.at(-1));
  for(let i=1;i<path.length;i++){
    const a=path[i-1],b=path[i];
    index(a,b,road);road.length+=hypot(b[0]-a[0],b[1]-a[1]);
  }
  roads.push(road);
}
for(const s of [-1,1]){
  const west=s<0;
  const a=west?726:830,b=west?941:1070,c=west?1176:1320;
  const north=west?196:248;
  const high=west?392:472;
  for(const x of [a,b,c])for(const y of [0,north]){
    squares.push({x:x*s,y:y+junction});
  }
  route(west?"Ponte del Lago":"Galleria Est",s,west?
    [[0,0],[126,0],[278,22],[466,22],[612,0],[a,0]]:
    [[0,0],[553,0],[653,18],[746,0],[a,0]]);
  const main=west?"Via Marina":"Corso Alto",back=west?"Via del Porto":"Via dei Pini";
  for(const [u,v] of [[a,b],[b,c]]){
    route(main,s,[[u,0],[v,0]]);
    route(back,s,[[u,north],[v,north]]);
  }
  for(const x of [a,b,c])route(x===b?"Via Roma":west?"Riva Bella":"Via Verde",s,[[x,0],[x,north]]);
  route(west?"Capo Faro":"Passo del Vento",s,west?
    [[c,0],[1360,0],[1470,34],[1660,78],[1805,168],[1775,321],[1582,383],[1430,252],[1334,north],[c,north]]:
    [[c,0],[1450,0],[1546,22],[1740,43],[1940,102],[2010,285],[1844,400],[1634,354],[1460,north],[c,north]]);
  route(west?"Costa Nord":"Belvedere",s,[[a,north],[a,high-62],[a,high+44],[a+86,high+44],[b,high+44],[c,high+44],[c,north]]);
}

export function lakeExtra(x){
  return EXTRA*smooth((-x-16)/35)*smooth((640+x)/43);
}
export function surfaceDistance(d,l,road=nearest(l,d)){
  if(!road)return Infinity;
  if(abs(l)<16)return max(0,abs(d-junction)-3.5*(1-smooth((abs(l)-edge)/10)));
  return road.dist*edge/(edge+lakeExtra(l));
}
export function crossHit(d,l,r=0){
  const passDepth=abs(l)+r-4.31-extraWidth(d);
  if(passDepth<=0)return;
  const n=nearest(l,d);
  if(!n)return [min(1,passDepth),0,Math.sign(l)];
  const depth=surfaceDistance(d,l,n)*(1+lakeExtra(l)/edge)+r-4.31-lakeExtra(l);
  // Near a corner the closest escape can be back onto the through lane.
  if(passDepth<depth)return [passDepth,0,Math.sign(l)];
  if(depth>0)return [depth,n.v/n.dist,n.u/n.dist];
}
export function resetSide(car,source=car){
  if(!across(source.d,source.l))return;
  const n=nearest(source.l,source.d);
  if(!n)return;
  let yaw=Math.atan2(n.dx,n.dy);
  if(cos(yaw-source.yaw)<0)yaw+=Math.PI;
  const side=source===car?0:(n.u*cos(yaw)-n.v*sin(yaw)>0?-2.5:2.5);
  return {d:source.d-n.v-side*sin(yaw),l:source.l-n.u+side*cos(yaw),yaw,camYaw:yaw};
}
export function crossHint(car){
  const x=car.l,y=car.d;
  if(abs(x)<=edge)return {label:"Lake / Mountain",distance:abs(junction-y)};
  const n=nearest(x,y);
  if(!n)return;
  const vx=sin(car.yaw),vy=cos(car.yaw);
  const distance=vx*n.dx+vy*n.dy>0?n.road.length-n.station:n.station;
  return {label:n.road.name,distance};
}
export function drawNetwork(ctx,project){
  // Continue the native map's land tint beyond the original lake shore.
  for(const side of [-1,1]){
    const shore=side<0?574:448,far=side<0?1940:2270;
    ctx.beginPath();
    for(const [x,y] of [[shore,-50],[far,-50],[far,680],[shore,680]])
      ctx.lineTo(...project(y,side*x));
    ctx.closePath();
    ctx.fillStyle="#171f21e0";ctx.fill();
    ctx.lineWidth=.9;ctx.strokeStyle="#b9d8cd66";ctx.stroke();
  }
  ctx.beginPath();
  for(const {path} of roads){
    ctx.moveTo(...project(path[0][1],path[0][0]));
    for(let i=4;i<path.length;i+=4)ctx.lineTo(...project(path[i][1],path[i][0]));
    ctx.lineTo(...project(path.at(-1)[1],path.at(-1)[0]));
  }
  ctx.lineWidth=5.1;ctx.strokeStyle="#101b20";ctx.stroke();
  ctx.lineWidth=3;ctx.strokeStyle="#e5ebe8";ctx.stroke();
  ctx.lineWidth=1.4;ctx.strokeStyle="#79e2da";ctx.stroke();
}

// Heights and derivatives are shared by the road mesh, suspension, camera,
// contact solver and on-foot view. Only the first few metres follow the
// changing road bank. Farther out each carriageway has its own grade.
export function height(d,x){
  const t=abs(x),z=d-junction;
  if(x<0){
    const descent=43*smooth(t/775);
    return -descent+smooth((t-590)/210)*(1.4*sin(z*.024)+1.5*sin(t*.013)+.009*z+10*smooth((z-210)/220));
  }
  return 18*smooth(t/550)+smooth((t-490)/300)*(2*sin(t*.019)+1.5*cos(z*.027)+z*.023+13*smooth((z-210)/320)+7*sin(t*.009)*smooth((t-1340)/260));
}
let origin,theta,c,s,basePoint,baseHeading;
export function initSurvey(point,heading){
  basePoint=point;baseHeading=heading;
  origin=point(junction);theta=heading(junction);c=cos(theta);s=sin(theta);
}
export function lateralPoint(d,x,e=0,out=origin.clone()){
  const y=d-junction;
  out.set(origin.x+c*x+s*y,origin.y+height(d,x)+e,origin.z+s*x-c*y);
  if(abs(x)<26&&abs(y)<=12){
    const join=smooth((abs(x)-edge)/(26-edge));
    const p=basePoint(d,x,e-.00117*x*x);
    out.set(p.x+(out.x-p.x)*join,p.y+(out.y-p.y)*join,p.z+(out.z-p.z)*join);
  }
  return out;
}
export function projectPoint(d,l,e=0,out){
  return across(d,l)?lateralPoint(d,l,e,out):basePoint(d,l,e-crown(d,l),out);
}
export function roadHeading(d,x){
  return across(d,x)?theta:baseHeading(d);
}
export function grade(d,x){
  if(abs(x)<26)return [lateralPoint(d+.5,x).y-lateralPoint(d-.5,x).y,lateralPoint(d,x+.5).y-lateralPoint(d,x-.5).y];
  return [height(d+.5,x)-height(d-.5,x),height(d,x+.5)-height(d,x-.5)];
}
export function localXZ(x,z){
  return [(x-origin.x)*c+(z-origin.z)*s,junction+(x-origin.x)*s-(z-origin.z)*c];
}
export function crossingContact(car,hull){
  const {d,l,yaw}=car;
  const a=cos(yaw),b=sin(yaw);
  const C=cos(theta),S=sin(theta);
  let best;
  for(const [x,y] of hull){
    const f=a*x-b*y,r=b*x+a*y;
    const hit=crossHit(d+f,l+r);
    if(!hit||hit[0]<=(best?.depth??0))continue;
    const [depth,u,v]=hit;
    best={depth,nx:C*u-S*v,ny:S*u+C*v,x:C*f-S*r,y:S*f+C*r};
  }
  return best;
}
