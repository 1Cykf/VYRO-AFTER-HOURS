// Stations still correspond to the original scenery. Move the centreline
// sideways on open stretches, easing back to zero before fixed structures.
export function driftSurvey([x,z,heading,bend,bank],origin,length,fixed,sakura=false){
  const rows=[x,z,heading,bend,bank].map(row=>row.slice());
  const [east,south,yaw,turn,crossfall]=rows;
  const scale=new Float64Array(x.length).fill(1);
  const {sin,cos,atan2,hypot,min,max,PI}=Math;
  const ease=t=>t>=1?1:t*t*t*(10+t*(6*t-15));
  const phase=sakura
    ? d=>2*PI*d/245+.51*sin(d/106)+.85*cos(d/237)
    : d=>2*PI*d/185+4.5+.54*sin(d/64)+.95*sin(d/145);
  function curve(start,end){
    if(end-start<155)return;
    const a=start+origin,b=end+origin;
    // Change the spacing and throw of the turns along the pass.
    let peak=0;
    for(let i=a;i<=b;i++)peak=max(peak,Math.abs(bend[i]));
    const amplitude=min(1,1.18-peak*10);
    const dx=[],dz=[];
    for(let i=a;i<=b;i++){
      const d=i-origin;
      const envelope=ease(min(i-a,b-i,86)/86);
      const width=sakura?3.8+.8*sin(d/133):6.8+.8*cos(d/104)+.64*sin(d/73);
      const offset=amplitude*envelope*width*sin(phase(d));
      dx.push(offset*cos(heading[i]));
      dz.push(offset*sin(heading[i]));
    }
    // Smooth the offset vector across the original spline knots. Keep
    // the native centreline untouched at the ends of each section.
    for(let i=a+1;i<b;i++){
      let u=0,v=0;
      for(let j=-23;j<=23;j++){
        const k=i-a+j,w=(24-Math.abs(j))/576;
        u+=(dx[k]||0)*w;
        v+=(dz[k]||0)*w;
      }
      const fade=ease(min(i-a,b-i,36)/36);
      east[i]+=u*fade;south[i]+=v*fade;
    }
    for(let i=a+1;i<b;i++){
      const u=east[i+1]-east[i-1],v=south[i+1]-south[i-1];
      yaw[i]=atan2(u,-v);
      // Speed is measured in metres per second, independent of the
      // extra distance introduced between the original map stations.
      scale[i]=hypot(u,v)/hypot(x[i+1]-x[i-1],z[i+1]-z[i-1]);
    }
    for(let i=a+1;i<b;i++){
      turn[i]=(yaw[i+1]-yaw[i-1])*.5;
      crossfall[i]=max(-.065,min(.065,(yaw[i+15]-yaw[i-15])*-.114));
    }
  }
  let start=108;
  for(const [lo,hi] of [...fixed,[length-140,length]].sort((a,b)=>a[0]-b[0])){
    curve(start,lo);
    start=max(start,hi);
  }
  return {rows,scale};
}
