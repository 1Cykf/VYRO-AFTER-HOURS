// Shapes for the cabin parts that are built in code. Metres; z towards the viewer.
const {PI,sin,cos,hypot,min,max,abs}=Math;
export const mix=(a,b,t)=>a+(b-a)*t,smooth=t=>{t=min(1,max(0,t));return t*t*(3-2*t)};

export class Build{
  p=[];n=[];uv=[];f=[];ix=[];
  vertex(p,n,m,occ=1,uv=[p[0],p[1]],role=0){
    const l=hypot(...n)||1;
    this.p.push(...p);this.n.push(n[0]/l,n[1]/l,n[2]/l);this.uv.push(uv[0],uv[1]);this.f.push(m,occ,role);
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
  // A skin over rows of points, smooth across the whole of it.
  loft(rows,m,{closed=false,occ=1,role=0}={}){
    const R=rows.length,C=rows[0].length,first=this.p.length/3,sum=Array.from({length:R*C},()=>[0,0,0]);
    const along=[0],faces=[];
    for(let j=1;j<R;j++)along.push(along[j-1]+hypot(...rows[j][0].map((v,k)=>v-rows[j-1][0][k])));
    for(let j=0;j<R-1;j++)for(let i=0;i<(closed?C:C-1);i++){
      const h=(i+1)%C,q=[j*C+i,j*C+h,(j+1)*C+h,(j+1)*C+i],P=q.map(n=>rows[Math.floor(n/C)][n%C]);
      const u=P[2].map((v,k)=>v-P[0][k]),w=P[3].map((v,k)=>v-P[1][k]);
      const n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]];
      for(const id of q)n.forEach((v,k)=>{sum[id][k]+=v});
      faces.push(q);
    }
    rows.forEach((row,j)=>{
      let across=0;
      row.forEach((p,i)=>{
        if(i)across+=hypot(...p.map((v,k)=>v-row[i-1][k]));
        const n=sum[j*C+i];
        this.vertex(p,hypot(...n)<1e-14?[0,0,1]:n,m,typeof occ==="function"?occ(j,i):occ,[along[j],across],role);
      });
    });
    for(const [a,b,c,d] of faces)this.ix.push(first+a,first+b,first+c,first+a,first+c,first+d);
  }
  // A round cord through the points.
  tube(points,r,m,sides=8){
    const n=points.length;
    this.loft(points.map((p,i)=>{
      const a=points[max(0,i-1)],b=points[min(n-1,i+1)],t=b.map((v,k)=>v-a[k]),l=hypot(...t)||1,f=t.map(v=>v/l);
      const up=abs(f[2])<.9?[0,0,1]:[0,1,0];
      let x=[f[1]*up[2]-f[2]*up[1],f[2]*up[0]-f[0]*up[2],f[0]*up[1]-f[1]*up[0]];
      const k=hypot(...x);x=x.map(v=>v/k);
      const y=[f[1]*x[2]-f[2]*x[1],f[2]*x[0]-f[0]*x[2],f[0]*x[1]-f[1]*x[0]];
      return Array.from({length:sides},(_,j)=>{const o=j/sides*2*PI;return p.map((v,k)=>v+r*(cos(o)*x[k]+sin(o)*y[k]))});
    }),m,{closed:true});
  }
  // Everything `make` adds is placed in the frame: origin o, axes r, u and f.
  within({o,r,u,f},make){
    const from=this.p.length;
    make(this);
    for(let i=from;i<this.p.length;i+=3){
      const [a,b,c]=this.p.slice(i,i+3),[d,e,g]=this.n.slice(i,i+3);
      for(let k=0;k<3;k++){this.p[i+k]=o[k]+r[k]*a+u[k]*b+f[k]*c;this.n[i+k]=r[k]*d+u[k]*e+f[k]*g}
    }
  }
}
// A polygon with its corners rounded off.
export function round(points,r,steps=6){
  const out=[],N=points.length;
  points.forEach((p,i)=>{
    const a=points[(i+N-1)%N],b=points[(i+1)%N];
    const la=hypot(a[0]-p[0],a[1]-p[1]),lb=hypot(b[0]-p[0],b[1]-p[1]),k=min(r,la*.45,lb*.45);
    const s=[mix(p[0],a[0],k/la),mix(p[1],a[1],k/la)],e=[mix(p[0],b[0],k/lb),mix(p[1],b[1],k/lb)];
    for(let j=0;j<=steps;j++){const t=j/steps;out.push([0,1].map(q=>(1-t)*(1-t)*s[q]+2*t*(1-t)*p[q]+t*t*e[q]))}
  });
  return out;
}

export function toGeometry(out,T){
  const made=new T.Geometry();
  for(const [name,size] of [["position",3],["normal",3],["uv",2],["finish",3]])made.setAttribute(name,new T.Attribute(new Float32Array(out[name]),size));
  made.setIndex(new T.Attribute(new Uint32Array(out.index),1));
  return made;
}
export function toArrays(g){
  const a=g.attributes,signed=a.normal.array,k=signed instanceof Int8Array?1/127:1;
  return {position:a.position.array,normal:Array.from(signed,v=>v*k),uv:a.uv.array,finish:a.finish.array,index:g.index.array};
}
