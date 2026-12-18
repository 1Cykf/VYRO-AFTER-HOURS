// Closed, concentric tyre profiles avoid the spikes produced by decimating
// disconnected rim and tread meshes. The wheel rotates around local X.
export function trafficWheel(radius,scale,spokes){
  const vertices=[],indices=[],segments=36;
  const half=Math.min(.158,radius*.385),rim=radius*(radius>.39?.61:.745);
  const point=(x,r,a)=>[x,r*Math.cos(a),r*Math.sin(a)];
  function face(tag,a,b,c,d){
    const start=vertices.length/8;
    const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]);
    const n=u.map((_,i)=>u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3]);
    const mag=Math.hypot(...n);
    for(const p of [a,b,c,d])vertices.push(...p.map(x=>Math.round(x*scale)),...n.map(x=>Math.round(32767*x/mag)),tag,tag===3?140:222);
    indices.push(start,start+1,start+2,start,start+2,start+3);
  }
  const profile=[[-half*.92,rim],[-half,.88*radius],[-half*.88,.978*radius],[-half*.68,radius],
    [half*.68,radius],[half*.88,.978*radius],[half,.9*radius],[half*.97,rim],
    [half*.98,rim*.935,4],[half*.62,rim*.92,3],[half*.61,.025,17],[half*.98,.025,4],
    [half*.98,.001,4],[-half*.92,.001,3],[-half*.92,rim,3]];
  for(let j=0;j<segments;j++){
    const a=j*2*Math.PI/segments,b=(j+1)*2*Math.PI/segments;
    for(let i=1;i<profile.length;i++){
      const [x,r]=profile[i-1],[y,s,t=6]=profile[i];
      face(t,point(x,r,a),point(x,r,b),point(y,s,b),point(y,s,a));
    }
  }
  for(let j=0;j<spokes;j++){
    const a=j*2*Math.PI/spokes;
    const p=point(half,.036,a-.22),q=point(half,.036,a+.22);
    const r=point(half*.96,rim*.96,a+.13),s=point(half*.96,rim*.96,a-.012);
    face(4,p,s,r,q);
    const inset=v=>[v[0]-.03,v[1],v[2]];
    face(3,p,inset(p),inset(s),s);
    face(3,q,r,inset(r),inset(q));
  }
  const header=Buffer.alloc(8);
  header.writeUInt32LE(vertices.length/8);header.writeUInt32LE(indices.length,4);
  return Buffer.concat([header,Buffer.from(Int16Array.from(vertices).buffer),Buffer.from(Uint32Array.from(indices).buffer)]);
}
