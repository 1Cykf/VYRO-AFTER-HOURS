// Keep the tyre silhouette even on distant traffic. All four hubs and all
// instances of the same vehicle can share one low-resolution wheel.
const cache=new WeakMap();
export function distantWheel(data,Geometry,Attribute){
  if(cache.has(data.wheel))return cache.get(data.wheel);
  const g=new Geometry(),p=[],n=[],f=[],idx=[];
  const r=data.radius,h=r*.35;
  function ring(x,radius,nx,material){
    for(let i=0;i<10;i++){
      const y=Math.cos(i*Math.PI/5),z=Math.sin(i*Math.PI/5);
      p.push(x,radius*y,radius*z);
      n.push(nx,nx?0:y,nx?0:z);f.push(material,195);
    }
  }
  function strip(a,b){
    for(let i=0;i<10;i++){
      const j=(i+1)%10;
      idx.push(a+i,b+i,b+j,a+i,b+j,a+j);
    }
  }
  ring(-h,r,0,6);ring(h,r,0,6);strip(0,10);
  for(const side of [-1,1]){
    const a=p.length/3;
    ring(h*side,r,side,6);ring(h*side,r*.59,side,6);strip(a,a+10);
    ring(h*side,r*.59,side,15);
    for(let i=1;i<9;i++)idx.push(a+20,a+20+i,a+21+i);
  }
  for(const [name,values,size] of [['position',p,3],['normal',n,3],['finish',f,2]]){
    g.setAttribute(name,new Attribute(new Float32Array(values),size));
  }
  g.setIndex(idx);cache.set(data.wheel,g);return g;
}
