// Add the rear assembly after mesh simplification. The narrow light pipes,
// grille fins and exhaust lips must survive even in the mirror model.
export function rearAssembly(block,lite){
  const count=block.readUInt32LE(0),size=block.readUInt32LE(4);
  const positions=[],indices=[];
  const quantize=x=>Math.round(x*12000);
  function face(tag,...points){
    const [a,b,c]=points;
    const u=b.map((v,j)=>v-a[j]),v=c.map((x,j)=>x-a[j]);
    const n=u.map((_,j)=>u[(j+1)%3]*v[(j+2)%3]-u[(j+2)%3]*v[(j+1)%3]);
    const length=Math.hypot(...n);
    if(length<1e-9)throw Error("Degenerate rear panel");
    const normal=n.map(x=>Math.round(32767*x/length));
    const start=count+positions.length/8;
    for(const p of points)positions.push(...p.map(quantize),...normal,tag,227);
    indices.push(start,start+1,start+2);
    if(points.length===4)indices.push(start,start+2,start+3);
  }

  // Recessed black backing with a beveled upper sill and horizontal fins.
  function panel(x,y,z,w,h,tag){
    face(tag,[x,y,z],[x+w,y,z],[x+w,y+h,z],[x,y+h,z]);
  }
  panel(-.8,.495,2.181,1.6,.303,3);
  face(2,[-.8,.798,2.181],[.8,.798,2.181],[.76,.812,2.145],[-.76,.812,2.145]);
  for(let i=0;i<9;i++){
    const y=.526+i*.03;
    const w=y>.635?.38:.79;
    face(2,[-w,y,2.183],[w,y,2.183],[w,y+.009,2.198],[-w,y+.009,2.198]);
    face(3,[-w,y+.009,2.198],[w,y+.009,2.198],[w,y+.014,2.183],[-w,y+.014,2.183]);
  }
  for(const s of [-1,1]){
    const at=(x,y,lift=0)=>[s*x,y,2.208-.65*Math.max(0,x-.77)+lift];
    const quad=(tag,...p)=>face(tag,...(s<0?p.reverse():p));
    // Faceted lamp housings follow the rear quarters rather than spanning
    // the bend with a chord that would disappear beneath the fender.
    for(const [x0,x1,lo,hi] of [[.33,.77,.682,.638],[.77,.904,.638,.66]]){
      const a=at(x0,lo),b=at(x1,hi),c=at(x1,.796),d=at(x0,.796);
      quad(2,a,b,c,d);
      quad(3,d,c,at(x1,.808,-.066),at(x0,.808,-.066));
      quad(3,at(x0,lo,-.069),at(x1,hi,-.069),b,a);
      for(const x of [x0,x1])if(x!==.77){
        const y=x===x0?lo:hi;
        quad(3,at(x,y),at(x,y,-.08),at(x,.796,-.08),at(x,.796));
      }
    }
    function strip(x,y,X,Y,width){
      const k=width/(2*Math.hypot(X-x,Y-y)),dx=(y-Y)*k,dy=(X-x)*k;
      quad(8,at(x-dx,y-dy,.006),at(X-dx,Y-dy,.006),
        at(X+dx,Y+dy,.006),at(x+dx,y+dy,.006));
    }
    strip(.39,.735,.675,.735,.024);
    strip(.665,.735,.762,.775,.021);
    strip(.665,.735,.762,.675,.021);
    strip(.762,.775,.872,.775,.021);
    strip(.762,.675,.872,.675,.021);

    // Twin metal exhaust surrounds with dark recessed bores.
    const sides=lite?8:12;
    const rim=(i,r,z)=>[s*.115+r*Math.cos(i*2*Math.PI/sides),.688+r*Math.sin(i*2*Math.PI/sides),z];
    for(let i=0;i<sides;i++){
      const j=i+1;
      face(4,rim(i,.075,2.18),rim(j,.075,2.18),rim(j,.073,2.288),rim(i,.073,2.288));
      face(5,rim(i,.073,2.288),rim(j,.073,2.288),rim(j,.064,2.29),rim(i,.064,2.29));
      face(3,rim(i,.064,2.29),rim(j,.064,2.29),rim(j,.06,2.21),rim(i,.06,2.21));
      face(3,[s*.115,.688,2.21],rim(i,.06,2.21),rim(j,.06,2.21));
    }
  }
  const header=Buffer.alloc(8),split=8+count*16;
  header.writeUInt32LE(count+positions.length/8);
  header.writeUInt32LE(size+indices.length,4);
  return Buffer.concat([header,block.subarray(8,split),Buffer.from(Int16Array.from(positions).buffer),
    block.subarray(split),Buffer.from(Uint32Array.from(indices).buffer)]);
}
