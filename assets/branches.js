// Start and end stations are on the existing viaducts. Signed offsets
// point into the open valley, measured along the road's local right axis.
export const cuts=[
  [718,960,-18],[2902,3056,-12],[5902,6074,13],
  [8942,9240,-22],[11310,11504,-15],[14110,14450,-25],
  [17838,18072,18],[19718,19874,12],[20612,20970,-26],
  [22526,22698,13],[23598,23762,-12]
];
export const branchAt=d=>cuts.find(([a,b])=>d>=a&&d<=b);
export const offset=(d,cut=branchAt(d))=>{
  if(!cut||d<=cut[0]||d>=cut[1])return 0;
  return cut[2]*Math.sin(Math.PI*(d-cut[0])/(cut[1]-cut[0]))**2;
};
const edge=4.585;
const divider=10;
export function localLane(d,l){
  const shift=offset(d);
  return Math.abs(l-shift)<Math.abs(l)?l-shift:l;
}

// Choose the near face of the median or the outer parapet for the
// simulation's existing contact solver. Negative limits are inner faces.
export function boundary(d,l){
  const cut=branchAt(d);
  if(!cut)return;
  const side=Math.sign(cut[2]),q=l*side,width=Math.abs(offset(d,cut));
  if(q<0)return;
  const outside=x=>4.31+Math.abs(offset(x,cut));
  if(width>=divider){
    if(q<width*.5)return {sign:side,limit:()=>4.31};
    if(q<width)return {sign:-side,limit:x=>4.31-Math.abs(offset(x,cut))};
  }
  return {sign:side,limit:outside};
}

export function drawCuts(ctx,d,project){
  for(const cut of cuts){
    if(cut[0]>d+540||cut[1]<d-220)continue;
    ctx.beginPath();
    for(let s=cut[0];s<=cut[1];s+=2)ctx.lineTo(...project(s,offset(s,cut)));
    ctx.lineWidth=4.2;ctx.strokeStyle="#15232b";ctx.stroke();
    ctx.lineWidth=2.45;ctx.strokeStyle="#79e2da";ctx.stroke();
  }
}
export function forkHint(car){
  const cut=cuts.find(([a,b])=>car.d>=a-200&&car.d<b);
  if(!cut)return null;
  const [a,b,side]=cut;
  const dir=side<0?"Left":"Right";
  if(car.d<a)return {label:dir+" fork",distance:a-car.d};
  const bypass=Math.abs(localLane(car.d,car.l))<Math.abs(car.l);
  const middle=(a+b)/2;
  const split=a+(b-a)*Math.asin(Math.sqrt(divider/Math.abs(side)))/Math.PI;
  if(car.d<split&&!bypass)return {label:dir+" fork",distance:split-car.d};
  return {label:car.d>middle&&car.d>b-60?"Merge":bypass?"Bypass":"Main road",distance:b-car.d};
}

// Mask existing metalwork only at the ramps. Project vertices back to
// station and offset, including the bridge meshes' local origin.
export function markGate(mesh,start,end,T){
  const {point,heading,Attribute}=T;
  const g=mesh.geometry,xyz=g.attributes.position;
  const bridge=!!g.attributes.packedNormal;
  const mask=bridge?new Float32Array(xyz.count*3):new Uint8Array(xyz.count);
  g.setAttribute(bridge?"widen":"gate",new Attribute(mask,bridge?3:1));
  if(!cuts.some(([a,b])=>start<=b&&end>=a))return;
  const center=point(start),origin=mesh.position;
  for(let i=0;i<xyz.count;i++){
    const x=xyz.getX(i)+origin.x,z=xyz.getZ(i)+origin.z,y=xyz.getY(i)+origin.y;
    let d=start+(center.z-z);
    for(let j=0;j<3;j++){
      const p=point(d),h=heading(d);
      d+=(x-p.x)*Math.sin(h)-(z-p.z)*Math.cos(h);
    }
    const cut=branchAt(d);
    if(!cut)continue;
    const p=point(d),h=heading(d);
    const l=(x-p.x)*Math.cos(h)+(z-p.z)*Math.sin(h);
    const side=l*Math.sign(cut[2]),height=y-point(d,l).y;
    if(!bridge){
      if(side>3.95&&height>-.4)mask[i]=1;
      continue;
    }
    // Flare the existing walkway and its cable anchors with the ramp.
    // Keep the piers and overhead trusses fixed to their original survey.
    const factor=Math.max(0,Math.min(1,(side-2.7)/1.6,(height+2)/1.85,(28-height)/24));
    const shift=offset(d,cut)*factor;
    mask[3*i]=Math.cos(h)*shift;
    mask[3*i+1]=point(d,l+shift).y-point(d,l).y-.00117*shift*(2*l+shift);
    mask[3*i+2]=Math.sin(h)*shift;
  }
}

export function buildCuts(game,T){
  const {point,heading,Builder,chunk}=T;
  const spans=cuts.map(cut=>{
    const [a,b,peak]=cut,side=Math.sign(peak);
    const road=new Builder(),hard=new Builder();
    const at=(d,l,y=0)=>point(d,l,y-.00117*l*l);
    const width=d=>Math.abs(offset(d,cut));
    const sep=d=>width(d)>=divider;
    const steel=[.39,.405,.415],concrete=[.32,.315,.306];
    function rail(d,base,s){
      const p=(t,x,y)=>at(t,base(t)+s*x,y);
      const section=[[0,-.72],[0,.12],[.33,.12],[.33,-.72]];
      const beam=[[.18,.35],[.12,.42],[.17,.49],[.12,.56],[.18,.63],[.23,.63]];
      for(const profile of [section,beam]){
        for(let i=1;i<profile.length;i++){
          const v=profile[i-1],w=profile[i];
          hard.face(p(d,...v),p(d,...w),p(d+2,...w),p(d+2,...v),
            profile===beam?steel:concrete,profile===beam?.84:.15);
        }
      }
      if(d%4===0){
        hard.box(p(d,.24,.42),.11,.8,.12,heading(d),steel,.66);
        if(d%12===0)hard.box(p(d,.15,.76),.14,.1,.08,heading(d),[.92,.41,.064],.78);
      }
    }
    for(let d=a;d<=b;d+=2){
      const w=width(d),inner=Math.max(edge,w-edge),outer=w+edge;
      for(let j=0;j<=6;j++){
        const l=side*(inner+(outer-inner)*j/6);
        const k=road.vertex(at(d,l),l-side*w,d,[0,0,0]);
        if(j&&d>a)road.quad(k-8,k-7,k,k-1,side<0);
      }
      if(d===b)break;
      rail(d,t=>side*(width(t)+4.45),side);
      if(sep(d)&&sep(d+2)){
        rail(d,()=>side*4.45,side);
        rail(d,t=>side*(width(t)-4.45),-side);
      }
      if(sep(d)!==sep(d+2)){
        const t=sep(d)?d:d+2,l=offset(t,cut)*.5;
        hard.box(at(t,l,.47),.92,.94,.42,heading(t),[.88,.49,.055],.6);
        for(const y of [.26,.64])hard.box(at(t,l,y),.94,.15,.44,heading(t),[.078,.083,.088],.4);
      }
      if(d%24===0&&w>9){
        const h=Math.max(4,point(d).y+2);
        hard.box(at(d,side*w,-h/2-.2),2.2,h,3,heading(d),concrete,.12);
        hard.box(at(d,side*w,-.87),8.9,1.34,2.8,heading(d),concrete,.12);
      }
    }
    const works=hard.packet();
    works.far=works.index.length;
    const group=chunk(a,game.materials,[{name:"road",packet:road.packet()},{name:"hard",packet:works}]);
    const metal=group.getObjectByName("hard");
    metal.geometry.setAttribute("gate",new T.Attribute(new Uint8Array(metal.geometry.attributes.position.count),1));
    group.name="Free Roam / "+a;group.visible=false;
    game.scene.add(group);group.updateMatrixWorld(true);
    return {a,b,group};
  });
  return car=>{
    const enabled=car.run?.mode===1;
    game.u.openCuts.value=Number(enabled);
    for(const {a,b,group} of spans)group.visible=enabled&&car.d>a-900&&car.d<b+540;
  };
}
