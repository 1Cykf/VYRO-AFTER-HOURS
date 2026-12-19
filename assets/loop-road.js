// A tunnel past the lighthouse brings the car back out at the start, so either
// road can be driven round and round. Both mouths are the same structure.
export function loopRoad(T,game,length){
  const {point,heading,Builder,chunk,Mesh,Geometry,Attribute,Material,Texture,DoubleSide}=T;
  const stone=[.47,.44,.39],dark=[.052,.05,.048],trim=[.33,.31,.28];
  const arch=[[-6.9,-1],[-6.9,3.1],[-6.2,4.75],[-4.6,6],[-2.4,6.7],[0,6.95],[2.4,6.7],[4.6,6],[6.2,4.75],[6.9,3.1],[6.9,-1]];
  // `way` is the direction, along the road, that leads into the tunnel.
  function mouth(start,way){
    const b=new Builder(),at=(d,x,y)=>point(d,x,y);
    const front=start,inner=d=>start+way*d;
    const face=(p,q,r,s,c)=>way>0?b.face(p,q,r,s,c,.15):b.face(q,p,s,r,c,.15);
    // Facing wall: one strip of masonry above each piece of the arch, then the wings.
    for(let i=1;i<arch.length;i++){
      const [x,y]=arch[i-1],[u,v]=arch[i];
      if(x===u)continue;
      face(at(front,x,y),at(front,u,v),at(front,u,9.4),at(front,x,9.4),stone);
    }
    for(const s of [-1,1]){
      const a=s*6.9,e=s*12.5;
      face(at(front,Math.min(a,e),-14),at(front,Math.max(a,e),-14),at(front,Math.max(a,e),9.4),at(front,Math.min(a,e),9.4),stone);
    }
    const yaw=heading(start);
    b.box(at(inner(-.15),0,9.55),25.4,.55,1.1,yaw,trim,.15);
    b.box(at(inner(-.1),0,7.5),1.1,1.25,.6,yaw,trim,.15);
    for(const s of [-1,1]){
      b.box(at(inner(-.2),s*7.35,2),.9,6.2,.7,yaw,trim,.15);
      b.box(at(inner(-.2),s*7.35,5.35),1.2,.5,1,yaw,trim,.15);
    }
    // Lining and outer shell, closed at the far end where the light gives out.
    for(let k=0;k<60;k+=6){
      const c=inner(k),n=inner(k+6),shade=Math.max(0,1-k/30),tone=dark.map(v=>v*(.12+shade));
      for(let i=1;i<arch.length;i++){
        const [x,y]=arch[i-1],[u,v]=arch[i];
        b.face(at(c,x,y),at(c,u,v),at(n,u,v),at(n,x,y),tone,.15);
        b.face(at(n,x,y),at(n,u,v),at(c,u,v),at(c,x,y),tone,.15);
      }
      for(const s of [-1,1]){
        const x=s*8.6;
        b.face(at(c,x,-14),at(n,x,-14),at(n,x,8.6),at(c,x,8.6),stone,.15);
        b.face(at(n,x,-14),at(c,x,-14),at(c,x,8.6),at(n,x,8.6),stone,.15);
      }
      b.face(at(c,-8.6,8.6),at(n,-8.6,8.6),at(n,8.6,8.6),at(c,8.6,8.6),trim,.15);
      b.face(at(n,-8.6,8.6),at(c,-8.6,8.6),at(c,8.6,8.6),at(n,8.6,8.6),trim,.15);
    }
    const end=inner(60);
    face(at(end,-8.6,-2),at(end,8.6,-2),at(end,8.6,8.6),at(end,-8.6,8.6),[0,0,0]);
    const packet=b.packet();
    packet.far=packet.index.length;
    const group=chunk(start,game.materials,[{name:"hard",packet}]);
    const hard=group.getObjectByName("hard");
    hard.geometry.setAttribute("gate",new Attribute(new Uint8Array(hard.geometry.attributes.position.count),1));
    group.name="Loop tunnel / "+start;
    group.visible=false;
    game.scene.add(group);
    group.updateMatrixWorld(true);
    return group;
  }
  function board(){
    const c=document.createElement("canvas"),x=c.getContext("2d");
    c.width=1024;c.height=160;
    x.fillStyle="#17456b";x.fillRect(0,0,1024,160);
    x.strokeStyle="#eef2f2";x.lineWidth=8;x.strokeRect(10,10,1004,140);
    x.fillStyle="#eef2f2";x.textAlign="center";x.textBaseline="middle";
    x.font="600 78px system-ui,sans-serif";x.fillText("↻  Lago di Sera  ·  Start",512,84);
    const map=new Texture(c);map.anisotropy=8;
    const d=length+1.4,g=new Geometry(),pos=[],uv=[];
    for(const [u,v] of [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]){
      const p=point(d,(u-.5)*7.4,8.15+v*1.16);
      pos.push(p.x,p.y,p.z);uv.push(u,v);
    }
    g.setAttribute("position",new Attribute(new Float32Array(pos),3));
    g.setAttribute("uv",new Attribute(new Float32Array(uv),2));
    const m=new Mesh(g,new Material({side:DoubleSide,uniforms:{...game.u,board:{value:map}},
      vertexShader:`varying vec3 P;varying vec2 at;
        void main(){P=position;at=uv;gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);}`,
      fragmentShader:T.light+`uniform sampler2D board;varying vec3 P;varying vec2 at;
        void main(){vec3 c=texture2D(board,at).rgb;gl_FragColor=vec4(aerial(c*c*(bounce+keyLight*.4+.3*dusk+.12),P),1.);}`}));
    m.layers.set(7);
    game.scene.add(m);
    return m;
  }
  const entry=[mouth(length+2,1),board()],exit=[mouth(-15,-1)];
  // The tunnel's darkness also covers the jump from one end to the other.
  const curtain=document.createElement("div");
  curtain.style.cssText="position:fixed;inset:0;background:#040506;opacity:0;pointer-events:none";
  game.r.domElement.after(curtain);
  let since=1e9,last=0,shown=0;
  return {
    lap(){since=0},
    update(car,now){
      const open=loops(car);
      for(const m of entry)m.visible=open&&car.d>length-1300;
      for(const m of exit)m.visible=open&&car.d<420;
      since+=Math.min(.1,(now-last)/1000);last=now;
      const dark=open?Math.max(smooth((car.d-length+24)/20),1-smooth((since-.12)/.75)):0;
      if(dark!==shown)curtain.style.opacity=shown=dark;
    }
  };
}
const smooth=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x)};
// Events still end at the lighthouse.
export const loops=car=>car.mode==="drive"&&(car.run?.mode===1||!!car.run?.gates);
