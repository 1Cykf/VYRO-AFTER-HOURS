// Each gateway is a single mesh, built in the local frame of the road.
export const stations=["Sakura Pass","Cedar Hollow","Hana Village","Cloud Valley","Snowcrest","Dawn Coast","Cape Akari"];

export function sakuraScene(T,scene,uniforms,point,heading,clear){
  const {Mesh,Geometry,Attribute,Material,DoubleSide}=T;
  const gates=[];
  function mesh(pos,ink,material){
    const geometry=new Geometry();
    geometry.setAttribute("position",new Attribute(new Float32Array(pos),3));
    geometry.setAttribute("ink",new Attribute(new Float32Array(ink),3));
    const m=new Mesh(geometry,material);
    m.layers.set(7);
    scene.add(m);
    return m;
  }
  const lacquer=new Material({side:DoubleSide,uniforms,
    vertexShader:`
      attribute vec3 ink; varying vec3 P,paint;
      void main(){
        P=position; paint=ink;
        gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
      }`,
    fragmentShader:T.light+`
      varying vec3 P,paint;
      void main(){
        vec3 n=normalize(cross(dFdx(P),dFdy(P)));
        vec3 colour=paint*(bounce*.89+keyLight*(.16+.78*max(0.,dot(n,sun))));
        if(paint.r>1.)colour=vec3(1.,.57,.26)*(.88+.07*sin(P.y*81.));
        gl_FragColor=vec4(aerial(colour,P),1.);
      }`});

  function gateway(d){
    const p=[],rgb=[],root=point(d,0),a=heading(d),cs=Math.cos(a),sn=Math.sin(a);
    const red=[.79,.154,.065],black=[.078,.067,.078],gold=[.93,.61,.22],paper=[1.1,.5,.23];
    function face(q,c){
      for(const i of [0,1,2,0,2,3]){
        const [x,y,z]=q[i];
        p.push(root.x+cs*x-sn*z,root.y+y,root.z+sn*x+cs*z);
        rgb.push(...c);
      }
    }
    function beam(x,y,z,w,h,b,c,rise=0){
      const v=(i,j,k)=>[x+i*w/2,y+j*h/2+i*rise/2,z+k*b/2];
      for(const s of [-1,1]){
        face([v(-1,-1,s),v(1,-1,s),v(1,1,s),v(-1,1,s)],c);
        face([v(-1,s,-1),v(1,s,-1),v(1,s,1),v(-1,s,1)],c);
        face([v(s,-1,-1),v(s,1,-1),v(s,1,1),v(s,-1,1)],c);
      }
    }
    function post(x,z,y,h,r,c,top=r){
      const v=(i,t)=>[x+Math.cos(i*Math.PI/6)*(t?top:r),y+h*t,z+Math.sin(i*Math.PI/6)*(t?top:r)];
      for(let i=0;i<12;i++)face([v(i,0),v(i+1,0),v(i+1,1),v(i,1)],c);
    }
    const width=Math.abs(point(d,4.585).distanceTo(root))+.66;
    for(const side of [-1,1]){
      const x=side*width;
      post(x,0,-3,10.9,.315,red,.24);
      post(x,0,-3,4.1,.36,black);
      post(x,0,1.1,.065,.37,gold);
      post(x,0,7.42,.24,.42,black);
      for(const offset of [1.18,2.13]){
        const u=x-side*offset;
        post(u,0,6.06,.49,.022,black);
        post(u,0,5.98,.1,.137,black);
        post(u,0,5.83,.15,.235,paper,.137);
        post(u,0,5.48,.35,.235,paper);
        post(u,0,5.33,.15,.137,paper,.235);
        post(u,0,5.255,.075,.14,black);
        post(u,0,5.04,.215,.055,red,.017);
      }
    }
    beam(0,6.7,0,width*2+2.1,.34,.33,red);
    beam(0,7.04,0,.59,1.17,.38,gold);
    beam(0,7.04,.21,.51,1.09,.07,black);
    for(let i=-1;i<=1;i++)beam(0,7.04+i*.28,.255,.16,.16,.03,gold);
    const span=width+2.08;
    for(let i=-10;i<10;i++){
      const arc=j=>.51*(j/10)**4;
      const x=span*(i+.5)/10,y=7.8+(arc(i)+arc(i+1))/2,rise=arc(i+1)-arc(i);
      beam(x,y,0,span/10+.002,.39,.71,red,rise);
      beam(x,y+.29,0,span/10+.002,.2,1.03,black,rise);
    }
    const m=mesh(p,rgb,lacquer);
    m.name="Sakura Pass / torii";
    gates.push({d,m});
  }

  // A small, world-anchored volume keeps petals stable when the car turns.
  const pos=[],seeds=[];
  for(let i=1;i<=620;i++){
    const u=i*.754877666%1,v=i*.569840291%1,w=i*.438579%1;
    for(const [x,y] of [[0,-1],[-.74,.18],[0,1],[0,-1],[0,1],[.74,.18]]){
      pos.push(x,y,0);seeds.push(u,v,w);
    }
  }
  const petals=mesh(pos,seeds,new Material({uniforms,side:DoubleSide,depthWrite:false,transparent:true,
    vertexShader:`
      attribute vec3 ink; uniform float clock,under,rainCloud;
      uniform vec3 playerPos; varying float fade,tone;
      void main(){
        float t=clock*(.67+ink.z*.53);
        vec2 loc=ink.xy*48.+vec2(1.2*t+.48*sin(t+ink.x*42.),.57*t);
        vec2 delta=mod(loc-playerPos.xz+24.,48.)-24.;
        float y=mod(ink.z*10.-t*.89,10.);
        vec3 p=playerPos+vec3(delta.x,y-1.,delta.y);
        float dist=length(p-cameraPosition);
        fade=smoothstep(1.,4.,dist)*(1.-smoothstep(14.,22.,dist))*
             smoothstep(0.,2.,y)*(1.-smoothstep(8.,10.,y))*(1.-under)*(1.-rainCloud);
        float a=t*2.6+ink.x*65.;
        vec2 q=mat2(cos(a),sin(a),-sin(a),cos(a))*vec2(position.x*sin(t*3.+ink.y*28.),position.y);
        vec4 eye=viewMatrix*vec4(p,1.);
        eye.xy+=q*(.021+.018*ink.y);
        tone=ink.x;
        gl_Position=projectionMatrix*eye;
      }`,
    fragmentShader:`varying float fade,tone;uniform float dusk;
      void main(){gl_FragColor=vec4(mix(vec3(1.,.57,.72),vec3(1.,.96,.96),tone)*(1.-.22*dusk),fade);}`}));
  petals.frustumCulled=false;
  petals.name="Sakura Pass / drifting blossom";
  return function update(d,enabled){
    if(enabled&&!gates.length){
      for(let start=0;start<24000;start+=4000){
        for(const offset of [34,188,860,1750,2640,3480]){
          const at=start+offset;
          if(clear(at))gateway(at);
        }
      }
    }
    petals.visible=enabled;
    for(const {d:at,m} of gates)m.visible=enabled&&Math.abs(at-d)<620;
  };
}
