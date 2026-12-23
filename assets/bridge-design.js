import {crown} from "./branches.js?v=11";
import {extraWidth} from "./road-width.js";

// Local dimensions in metres. Build each span in one indexed mesh.
const steel=[.066,.092,.115],wire=[.125,.148,.172],
      concrete=[.255,.265,.275],dark=[.065,.079,.092],amber=[.94,.55,.19];
function girder(b,p,q,width,depth,color,finish=0){
  const x=q.x-p.x,y=q.y-p.y,z=q.z-p.z,len=Math.hypot(x,y,z);
  if(len<.0001)return;
  const run=Math.hypot(x,z),u=run?-z/run:1,v=run?x/run:0;
  const ring=o=>[[-1,-1],[1,-1],[1,1],[-1,1]].map(([i,j])=>{
    const a=i*width*.5,c=j*depth*.5/len;
    return {x:o.x+u*a+y*v*c,y:o.y+(z*u-x*v)*c,z:o.z+v*a-y*u*c};
  });
  const A=ring(p),B=ring(q);
  for(let i=0;i<4;i++){
    const j=(i+1)%4;
    b.face(A[i],A[j],B[j],B[i],color,finish);
  }
  b.face(A[3],A[2],A[1],A[0],color,finish);
  b.face(...B,color,finish);
}

// Two inclined towers carry a fan of stays on each side. Sample the
// approach curves so even the innermost cables remain outside the lanes.
export function stayedSpan(b,at,start,end){
  const length=end-start,d=(start+end)/2,H=Math.min(34,length*.285);
  const graphite=[.205,.24,.275],accent=[.46,.136,.055];
  for(const side of [-1,1]){
    const foot=at(d,side,6.05,-1.82),tip=at(d,side,3.58,H);
    girder(b,foot,tip,1.48,1.18,graphite);
    girder(b,at(d,side,6.05,-1.94),at(d,side,5.83,2.25),2.1,1.8,steel);
    girder(b,at(d,side,3.58,H-.22),at(d,side,3.58,H+.48),1.52,1.23,accent);
    for(const direction of [-1,1])for(let j=0;j<7;j++){
      const anchor=d+direction*length*(.105+.059*j);
      const height=H*(.43+.087*j);
      const top=at(d,side,6.05-2.47*(height+1.82)/(H+1.82),height);
      const bottom=at(anchor,side,5.48,.24);
      girder(b,bottom,at(anchor,side,5.48,1.21),.43,.51,steel);
      let prev=bottom;
      for(let k=1;k<=8;k++){
        const t=k/8;
        const p=at(anchor+(d-anchor)*t,side,5.48+(.57-2.47*(height+1.82)/(H+1.82))*t,0);
        p.y=bottom.y+(top.y-bottom.y)*t;
        girder(b,prev,p,.103,.103,wire);
        prev=p;
      }
    }
  }
  const y=H*.52,x=6.05-2.47*(y+1.82)/(H+1.82);
  girder(b,at(d,-1,x,y),at(d,1,x,y),1.09,1.26,graphite);
  girder(b,at(d,-1,x,y-.66),at(d,1,x,y-.66),.32,.074,amber,1);
}

export function bridgeMaterial(T,uniforms){
  return new T.Material({uniforms,side:T.DoubleSide,
    vertexShader:`
      attribute vec3 tone;
      varying vec3 P,N,paint;
      varying float lamp;
      void main(){
        P=position;N=normal;paint=tone;lamp=uv.x;
        gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
      }`,
    fragmentShader:T.light+`
      varying vec3 P,N,paint;
      varying float lamp;
      void main(){
        vec3 n=normalize(N),v=normalize(eyePos-P);
        float lit=max(0.,dot(n,sun))*surfaceLight(P,n);
        vec3 c=paint*(bounce*(.93+.18*n.y)+keyLight*lit);
        c+=.24*keyLight*lit*pow(max(0.,dot(n,normalize(v+sun))),26.);
        c+=vec3(1.,.64,.29)*lamp*(.26+1.8*dusk);
        gl_FragColor=vec4(aerial(c,P),1.);
      }`});
}

export function bridges(T,uniforms,sites,offset){
  const root=new T.Group(),material=bridgeMaterial(T,uniforms);
  function build(a,b,split){
    const mesh=new T.Builder();
    const at=(d,side,x,y)=>{
      const shift=split?offset(d):0;
      const l=side*(x+extraWidth(d))+(side*shift>0?shift:0);
      return T.point(d,l,y-crown(d,l));
    };
    const count=Math.max(1,Math.round((b-a)/116)),span=(b-a)/count;
    for(let i=0;i<count;i++){
      const start=a+i*span,end=start+span;
      stayedSpan(mesh,at,start,end);
      for(const side of [-1,1]){
        const p=at((start+end)/2,side,4.05,-1.39);
        girder(mesh,p,{...p,y:-8},2.45,3.18,concrete);
      }
      girder(mesh,at((start+end)/2,-1,6,-1.4),at((start+end)/2,1,6,-1.4),3.55,1.35,concrete);
    }
    for(let d=a;d<b;d+=4){
      const next=Math.min(d+4,b);
      // Where a fork has left the bridge for good, its deck and rails stop there.
      const parts=split&&Math.abs(offset(d)-offset(next))>6;
      if(!parts)mesh.face(at(d,-1,5.8,-.21),at(d,1,5.8,-.21),at(next,1,5.8,-.21),at(next,-1,5.8,-.21),dark);
      else mesh.face(at(d,-1,5.8,-.21),at(d,-1,-5.8,-.21),at(next,-1,-5.8,-.21),at(next,-1,5.8,-.21),dark);
      for(const side of [-1,1]){
        if(parts&&side*(offset(d)||offset(next))>0)continue;
        const rail=(x,y,w,h,c,finish)=>girder(mesh,at(d,side,x,y),at(next,side,x,y),w,h,c,finish);
        rail(5.15,-.51,1.52,1.25,concrete);
        rail(5.75,-.76,.27,.82,steel);
        rail(4.68,.46,.24,.75,dark);
        rail(4.53,.72,.054,.061,amber,1);
        rail(4.73,1.12,.17,.14,wire);
        girder(mesh,at(d,side,4.73,.6),at(d,side,4.73,1.16),.12,.13,steel);
      }
    }
    return T.chunk(a,{span:material},[{name:'span',packet:mesh.packet()}]);
  }
  const spans=sites.map(([a,b])=>({a,b,variants:[]}));
  return {root,update(d,view,behind){
    const mode=uniforms.openCuts.value?1:0;
    for(const {a,b,variants} of spans){
      const visible=d>=a-(view?.ahead??760)-30&&d<=b+(behind?view?.back??260:260);
      if(visible&&!variants[mode]){
        variants[mode]=build(a,b,mode);
        root.add(variants[mode]);
        variants[mode].updateMatrixWorld(true);
      }
      variants.forEach((group,i)=>group.visible=visible&&i===mode);
    }
  }};
}
