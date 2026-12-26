import {gates} from "./branches.js?v=14";

// Each roadside section is a single draw. Discard sections behind the driver.
export function landscape(T,scene,uniforms,point,clear){
  const material=new T.Material({side:T.DoubleSide,uniforms,
    vertexShader:`attribute vec3 ink; varying vec3 P,paint;
      void main(){P=position;paint=ink;gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);}`,
    fragmentShader:T.light+`
      varying vec3 P,paint;
      void main(){
        vec3 n=normalize(cross(dFdx(P),dFdy(P)));
        vec3 col=paint*(bounce*.83+keyLight*(.11+.82*max(0.,dot(n,sun))));
        if(paint.r<1. && paint.g>.26 && paint.b<.46){
          float row=floor(P.y*2.15);
          vec2 brick=vec2((P.x+P.z)*.91+.5*mod(row,2.),P.y*2.15);
          vec2 joints=abs(fract(brick)-.5);
          float shade=fract(sin(dot(floor(brick),vec2(19.83,71.3)))*43758.);
          col*=.82+.24*shade-.22*smoothstep(.455,.495,max(joints.x,joints.y));
        }
        if(paint.r>1.){
          // Local paper coordinates keep the bamboo hoops aligned on slopes.
          float h=paint.g;
          float rings=18.*h;
          float aa=1.-smoothstep(.18,.65,fwidth(rings));
          float hoop=1.-smoothstep(.025,.11,abs(fract(rings+.5)-.5));
          float seam=pow(max(0.,cos(paint.b*25.13274)),14.);
          float core=max(0.,1.-pow(abs(h-.52)*1.95,2.));
          vec3 paper=mix(vec3(.48,.15,.045),vec3(1.42,.835,.385),core);
          col=paper*(.88+.12*abs(dot(n,normalize(cameraPosition-P))))
             *(1.-.32*aa*hoop-.13*seam*(1.-smoothstep(.12,.5,fwidth(paint.b)*4.)));
        }
        gl_FragColor=vec4(aerial(col,P),1.);
      }`});
  const sections=new Map();
  function build(k,japan){
    const pos=[],ink=[];
    const timber=[.19,.095,.051],tile=[.065,.10,.13],red=[.54,.079,.035];
    for(let d=k*144+9;d<(k+1)*144;d+=18){
      if(!clear(d)||gates.some(([a,b])=>d>a-25&&d<b+25))continue;
      const side=-1;
      const base=point(d,side*6.55),mid=point(d,0);
      const len=Math.hypot(base.x-mid.x,base.z-mid.z);
      const c=(base.x-mid.x)/len,s=(base.z-mid.z)/len;
      const ends=japan?null:[-9,9].map(delta=>{
        const p=point(d+delta,-6.55),q=point(d+delta,0);
        const len=Math.hypot(p.x-q.x,p.z-q.z);
        return {p,c:(p.x-q.x)/len,s:(p.z-q.z)/len};
      });
      function face(a,b,f,h,color){
        for(const [x,y,z,u] of [a,b,f,a,f,h]){
          if(japan)pos.push(base.x+c*x-s*z,base.y+y,base.z+s*x+c*z);
          else {
            const a=ends[0],b=ends[1],t=(z+9)/18;
            pos.push((a.p.x+a.c*x)*(1-t)+(b.p.x+b.c*x)*t,
              a.p.y*(1-t)+b.p.y*t+y,(a.p.z+a.s*x)*(1-t)+(b.p.z+b.s*x)*t);
          }
          if(color)ink.push(...color);else ink.push(2,(y-2.31)/.76,u);
        }
      }
      function block(x,y,z,w,h,b,col,taper=1){
        const ring=(Y,r)=>[[-1,-1],[1,-1],[1,1],[-1,1]].map(([i,j])=>[x+i*w*r/2,Y,z+j*b*r/2]);
        const a=ring(y,1),v=ring(y+h,taper);
        for(let i=0;i<4;i++){let j=(i+1)%4;face(a[i],a[j],v[j],v[i],col)}
        face(...v,col);face(...a,col);
      }
      if(japan){
        // A single hanging chochin on a stained cedar bracket.
        const iron=[.046,.038,.033],bronze=[.31,.17,.068];
        block(0,-4,0,.5,4.38,.5,tile,.74);
        block(0,.38,0,.42,.1,.42,tile);
        block(0,.48,0,.18,3.06,.18,timber,.81);
        block(0,.48,0,.2,.28,.2,iron);
        block(-.4,3.33,0,1.34,.13,.14,timber);
        block(0,3.51,0,.21,.09,.21,iron,.65);
        block(-.86,3.14,0,.025,.21,.025,iron);
        block(-.86,3.3,0,.086,.18,.166,iron);
        const ring=(y,r)=>Array.from({length:13},(_,i)=>{
          const angle=i*Math.PI/6;
          return [-.86+r*Math.cos(angle),y,r*Math.sin(angle),i/12];
        });
        let last=ring(2.235,.13);
        function band(y,r,finish){
          const next=ring(y,r);
          for(let i=0;i<12;i++)face(last[i],last[i+1],next[i+1],next[i],finish);
          last=next;
        }
        band(2.235,0,iron);
        band(2.245,.15,iron);
        band(2.29,.15,iron);
        band(2.31,.145,bronze);
        for(const [y,r] of [[2.36,.211],[2.46,.259],[2.69,.277],[2.92,.259],[3.02,.211],[3.07,.145]])band(y,r,null);
        band(3.09,.15,bronze);
        band(3.14,.15,iron);
        band(3.16,0,iron);
      }else{
        // Sandstone aqueduct, with radial voussoirs and projecting cornices.
        if((k%5+5)%5<3){
          const stone=[.58,.39,.226],x=10,y=6;
          block(x,-65,0,3.6,65+y,2.6,stone,.87);
          block(x,y-.5,0,3.6,.5,3.4,[.76,.56,.36]);
          for(const dir of [-1,1]){
            for(let i=0;i<10;i++){
              const ring=(a,r)=>[x-1.5,y+r*Math.sin(a),dir*(9-r*Math.cos(a))];
              const a=i*Math.PI/20,b=(i+1)*Math.PI/20;
              const l=ring(a,7.7),r=ring(b,7.7),u=ring(a,8.57),v=ring(b,8.57);
              const top=p=>[p[0],y+9,p[2]],back=p=>[x+1.5,p[1],p[2]];
              face(l,r,v,u,i%2?[.75,.55,.35]:[.69,.48,.32]);
              face(l,r,back(r),back(l),stone);
              face(u,v,top(v),top(u),stone);
              face(back(l),back(r),back(top(r)),back(top(l)),stone);
            }
          }
          block(x,y+9,0,3.62,.47,18,[.78,.6,.42]);
          block(x,y+9.47,0,3,.83,18,stone);
        }
      }
    }
    if(!pos.length)return null;
    const g=new T.Geometry();
    g.setAttribute("position",new T.Attribute(new Float32Array(pos),3));
    g.setAttribute("ink",new T.Attribute(new Float32Array(ink),3));
    const mesh=new T.Mesh(g,material);mesh.layers.set(7);scene.add(mesh);return mesh;
  }
  return (d,japan,city,end)=>{
    const center=Math.floor(d/144);
    for(const [k,v] of sections)if(city||v.japan!==japan||Math.abs(k-center)>3){
      if(v.mesh){scene.remove(v.mesh);v.mesh.geometry.dispose()}
      sections.delete(k);
    }
    if(!city)for(let k=center-3;k<=center+3;k++)if(k>=0&&(k+1)*144<end&&!sections.has(k))
      sections.set(k,{japan,mesh:build(k,japan)});
  };
}
// Sakura lake scenery shares the shore camera so it appears in the water as well.
export function sakuraLake(T,uniforms){
  const b=new T.Builder();
  const point=(x,y,z)=>({x,y,z});
  const timber=[.16,.095,.052],iron=[.045,.055,.065],red=[.64,.097,.032];
  function mound(x,y,z,w,h,d,tone,seed){
    const ring=(j,a,r)=>point(x+w*r*Math.cos(a),y+h*j,z+d*r*Math.sin(a));
    let last;
    for(const [level,size] of [[-.42,.85],[.12,1],[.72,.69],[1,.08]]){
      const row=Array.from({length:10},(_,i)=>ring(level+.09*Math.sin(i*4+seed),i*.62831853,size*(1+.14*Math.sin(seed+i*7))));
      if(last)for(let i=0;i<10;i++)b.face(last[i],row[i],row[(i+1)%10],last[(i+1)%10],tone,0);
      last=row;
    }
  }
  function islet(x,z,r){
    mound(x,-1,z,r,9,r*.67,[.28,.31,.29],x);
    for(let i=0;i<25;i++){
      const a=i*2.4,q=r*Math.sqrt(i/25),u=x+q*Math.cos(a),v=z+q*.64*Math.sin(a);
      const h=8+4*Math.sin(i*7),y=5-4*i/25;
      mound(u,0,v,r*.24,y+2,r*.18,[.243,.25,.216],i);
      b.box(point(u,y+h*.4,v),.73,h,.73,0,timber,0);
      for(let j=0;j<3;j++)mound(u+Math.sin(a+j)*2,y+h*.58+j*2.1,v+Math.cos(a+j)*2,6-j,2.9,5-j*.8,[.037+i%3*.016,.143+i%4*.018,.094],i+j);
    }
  }
  islet(-403,-3330,72);
  islet(-318,-750,38);
  islet(-84,-3220,42);
  const x=-57,z=-3150;
  for(const side of [-1,1]){
    b.box(point(x+side*8,8,z),1.52,20,1.52,0,red,0);
    b.box(point(x+side*8,1,z),1.67,4,1.67,0,iron,0);
    for(const dz of [-3,3]){
      b.box(point(x+side*8,3,z+dz),.94,8,.94,0,red,0);
      b.box(point(x+side*8,6,z),.84,.83,8,0,red,0);
    }
  }
  b.box(point(x,13,z),24,1,1,0,red,0);
  b.box(point(x,15,z),2.1,3.4,.68,0,iron,0);
  b.box(point(x,17.5,z),27,1.2,1.92,0,red,0);
  b.box(point(x,18.5,z),29,.88,2.57,0,iron,0);
  for(const [u,v] of [[-268,-2870],[-685,-2680],[-496,-1790]]){
    b.box(point(u,.48,v),14,1.48,3.8,0,[.065,.161,.21],0);
    b.box(point(u,1.31,v),14.2,.29,4,0,[.72,.73,.64],0);
    b.box(point(u+2,2.23,v),4,2,3,0,[.76,.74,.65],0);
    b.box(point(u+2,2.78,v),4.1,.72,3.1,0,iron,0);
    b.box(point(u+2,3.31,v),4.6,.26,3.5,0,timber,0);
    b.box(point(u,4,v),.13,6,.13,0,iron,0);
  }
  const material=new T.Material({uniforms,side:T.DoubleSide,vertexShader:`
    attribute vec3 tone;varying vec3 P,N,ink;
    void main(){P=position;N=normal;ink=tone;gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);}`,
    fragmentShader:T.light+`
    varying vec3 P,N,ink;
    void main(){
      if(P.y<.01)discard;
      vec3 shade=ink*(bounce+keyLight*(.12+.81*max(0.,dot(normalize(N),sun))));
      vec3 delta=P-eyePos;
      float distanceToEye=length(delta);
      float haze=1.-exp(-distanceToEye*(.000206+.00135*rainCloud));
      gl_FragColor=vec4(mix(shade,fogTint(delta/distanceToEye),haze),1.);
    }`});
  const group=T.chunk(0,{isles:material},[{name:'isles',packet:b.packet()}]);
  group.children[0].layers.set(6);
  return group;
}
