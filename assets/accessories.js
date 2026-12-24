// Reuse the player's shader on hinged sections, sharing the original vertex buffers.
export function accessories(T){
  const {Geometry,Mesh,Attribute,Material,DoubleSide,texture,Color}=T;
  let last,closed,panels=[],plate,glow,turns,caption;
  function quad(kind,w,h){
    const g=new Geometry();
    g.setAttribute('position',new Attribute(new Float32Array([-w,-h,0,w,-h,0,w,h,0,-w,h,0]),3));
    g.setIndex([0,1,2,0,2,3]);
    const mat=new Material({side:DoubleSide,transparent:kind!==0,depthWrite:kind===0,
      uniforms:{tint:{value:new Color()},amount:{value:1},decal:{value:null}},
      vertexShader:'varying vec2 st;void main(){st=sign(position.xy);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader:`varying vec2 st;uniform vec3 tint;uniform float amount;uniform sampler2D decal;
      void main(){${kind===0?'gl_FragColor=texture2D(decal,st*.5+.5);':
      'float f=max(0.,1.-dot(st,st));gl_FragColor=vec4(tint,amount*'+(kind===1?'f':'f*f*f')+');'}}`});
    const m=new Mesh(g,mat);last.add(m);return m;
  }
  function detach(){
    if(!last)return;
    if(closed)last.shell.geometry=closed;
    for(const p of panels){p.removeFromParent();p.geometry.dispose()}
    panels=[];closed=null;
    for(const m of [plate,glow,...turns]){
      m.removeFromParent();m.geometry.dispose();m.material.uniforms.decal.value?.dispose();m.material.dispose();
    }
  }
  function split(car){
    const g=car.shell.geometry,a=g.attributes.position;
    if(!g.index||!a)return;
    const idx=g.index.array,sets=[[],[],[],[]];
    for(let j=0;j<idx.length;j+=3){
      const mean=fn=>(fn.call(a,idx[j])+fn.call(a,idx[j+1])+fn.call(a,idx[j+2]))/3;
      const x=mean(a.getX),y=mean(a.getY),z=mean(a.getZ),side=Math.abs(x);
      const high=[0,1,2,10,11,25,26,32].includes(car.data.id),belt=high?1.13:.77;
      const mirror=side>.91&&y>belt-.055&&y<belt+.31&&z>-.98&&z<-.32;
      const door=x<-.67&&y>(high?.51:.31)&&y<belt+.33&&z>-.68&&z<.43;
      sets[mirror?x<0?2:3:door?1:0].push(idx[j],idx[j+1],idx[j+2]);
    }
    closed=g;
    for(const indices of sets){
      const part=new Geometry();
      for(const [k,v] of Object.entries(g.attributes))part.setAttribute(k,v);
      part.setIndex(indices);
      const mesh=new Mesh(part,car.shell.material);panels.push(mesh);
      if(panels.length>1)car.add(mesh);
    }
  }
  function pivot(m,x,z,a,y){
    m.rotation.y=a;m.position.set(x-x*Math.cos(a)-z*Math.sin(a),y,z-z*Math.cos(a)+x*Math.sin(a));
  }
  return function update(car,f){
    const c=f.car;
    if(last!==car){
      detach();last=car;caption=null;
      plate=quad(0,.26,.069);glow=quad(1,1.79,3.29);
      glow.rotation.x=-Math.PI/2;glow.position.y=.042;
      // Amber bloom around the flashing lamp: front left, rear left, front right, rear right.
      turns=[0,1,2,3].map(()=>{
        const m=quad(2,.23,.15);
        m.material.uniforms.tint.value.setRGB(1,.42,.02);m.material.uniforms.amount.value=.5;return m;
      });
      const body=car.data.body;body.computeBoundingBox();
      const rear=body.boundingBox.max.z;
      plate.position.set(0,car.data.id===9?.55:.65,rear+.012);
    }
    const {signalFront,signalRear,signalMode}=car.params,height=car.shell.position.y;
    turns.forEach((m,n)=>{
      const left=n<2,lens=(n%2?signalRear:signalFront).value;
      m.visible=(left?signalFront:signalRear).value.w>.5;
      if(!m.visible)return;
      m.position.set(lens.x*(left?-1.04:1.04),lens.y+height,lens.z+(n%2?.11:-.11));
      if(n%2&&(signalMode?.value.y===3||signalMode?.value.y===5))m.material.uniforms.tint.value.setRGB(1,.06,.03);
    });
    car.tourHeight=c.height*.001;
    const y=car.shell.position.y=(car.stanceY||0)+car.tourHeight;
    for(const rim of car.rims)rim.userData.tourCamber=c.camber*Math.PI/180;
    if((f.door>.01||f.fold>.01)&&!closed)split(car);
    if(closed){
      const active=f.door>.01||f.fold>.01;
      car.shell.geometry=active?panels[0].geometry:closed;
      for(const part of panels)part.visible=active;
      pivot(panels[1],-.85,-.68,-f.door*1.05,y);
      pivot(panels[2],-.86,-.65,-f.door*1.05+f.fold*1.2,y);
      pivot(panels[3],.86,-.65,-f.fold*1.2,y);
    }
    plate.visible=!!c.plate;
    if(plate.visible&&caption!==c.plate){
      const a=document.createElement('canvas');a.width=512;a.height=128;
      const ctx=a.getContext('2d');
      ctx.fillStyle='#e5e7db';ctx.fillRect(0,0,512,128);
      ctx.fillStyle='#133c92';ctx.fillRect(0,0,34,128);
      ctx.fillStyle='#151719';ctx.font='bold 94px monospace';ctx.textAlign='center';
      ctx.fillText(c.plate,270,99,448);
      const map=plate.material.uniforms.decal;map.value?.dispose();map.value=texture(a,'Registration');caption=c.plate;
    }
    glow.visible=c.brightness>0;
    if(glow.visible){glow.material.uniforms.tint.value.set(c.glow);glow.material.uniforms.amount.value=c.brightness/100}
    car.params.tourLamp.value.set(c.lamp);
    car.params.wrapInk.value.set(c.ink);
    car.params.wrapLayout.value.set(c.width/100,c.offset/100,Math.tan(c.slant*Math.PI/180),c.opacity/100);
    car.params.tourStyle.value.set(c.tint/100,c.vinyl,0,0);
  };
}
