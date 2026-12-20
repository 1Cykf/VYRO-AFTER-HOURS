// City props share a vertex-colour shader and one draw call per moving actor.
export const stops=[[-34,48,'Fuel'],[34,48,'Garage'],[34,-48,'Dealer'],[-34,-48,'Parking']];
export function phase(t){return t%24<10?'go':t%24<13?'amber':'stop'}
export function trafficStep(a,t,dt,player){
  const dist=a.sign*a.z;
  const gap=dist;
  const ahead=(a.z-player.z)*a.sign;
  const blocked=Math.abs(a.x-player.x)<2.6&&ahead>0&&ahead<13;
  const hold=phase(t)!=='go'&&gap>=14&&gap<40;
  const speed=blocked?0:hold?Math.min(a.speed,Math.max(0,(gap-14)*1.6)):a.speed;
  a.z-=a.sign*speed*dt;
  if(a.z*a.sign< -380)a.z=380*a.sign;
}
export function city(app,scene,T,materials,geometries){
  const {Geometry,Attribute,Material,Mesh,DoubleSide}=T;
  const mat=new Material({side:DoubleSide,
    vertexShader:'attribute vec3 rgb;varying vec3 c;void main(){c=rgb;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'varying vec3 c;void main(){gl_FragColor=vec4(c,1.);}'});
  materials.push(mat);
  function group(build){
    const pos=[],rgb=[];
    function box(x,y,z,w,h,d,col){
      const color=[col>>16,(col>>8)&255,col&255],size=[w,h,d];
      for(let k=0;k<3;k++)for(const sign of [-1,1]){
        for(const [a,b] of [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]]){
          const p=[x,y,z];p[k]+=size[k]*sign/2;
          p[(k+1)%3]+=a*size[(k+1)%3]/2;p[(k+2)%3]+=b*size[(k+2)%3]/2;
          pos.push(...p);rgb.push(...color.map(v=>v/255*(k===1?1:k===0?.72:.9)));
        }
      }
    }
    build(box);
    const g=new Geometry();geometries.push(g);
    g.setAttribute('position',new Attribute(new Float32Array(pos),3));g.setAttribute('rgb',new Attribute(new Float32Array(rgb),3));
    const mesh=new Mesh(g,mat);scene.add(mesh);return mesh;
  }
  const dark=0x172036,glass=0x385779,white=0xe4ebef;
  const signs=[];
  for(const [x,z,name] of stops){
    const canvas=document.createElement('canvas');canvas.width=512;canvas.height=112;
    const pen=canvas.getContext('2d');
    pen.fillStyle='#101a2b';pen.fillRect(0,0,512,112);
    pen.fillStyle=name==='Fuel'?'#47ffcb':'#faf6e8';pen.fillRect(0,104,512,8);
    pen.textAlign='center';pen.font='bold 62px system-ui';pen.fillText(name.toUpperCase(),256,73);
    const tex=app.tour.texture(canvas);
    const m=new Material({side:DoubleSide,uniforms:{label:{value:tex}},
      vertexShader:'varying vec2 st;void main(){st=.5+.5*sign(position.xy);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader:'uniform sampler2D label;varying vec2 st;void main(){gl_FragColor=texture2D(label,st);}'});
    const g=new Geometry();g.setIndex([0,1,2,0,2,3]);
    g.setAttribute('position',new Attribute(new Float32Array([-4,-.875,0,4,-.875,0,4,.875,0,-4,.875,0]),3));
    const sign=new Mesh(g,m);sign.position.set(x,5.4,z);scene.add(sign);
    materials.push(m);geometries.push(g);signs.push({sign,tex});
  }
  group(box=>{
    for(const [x,z,name] of stops){
      const sign=Math.sign(x),c={Garage:0xfa9443,Fuel:0x39e9bc,Dealer:0x83bdff,Parking:0xfdfdfd}[name];
      for(let j=-3;j<=3;j++)box(x,.018,z+j*3,6,.022,.095,white);
      if(name==='Parking')continue;
      box(x+sign*4,4.4,z,15,.4,21,c);
      for(const i of [-1,1]){
        box(x+sign*6,2.1,z+i*8,.34,4.2,.34,white);
        if(name==='Fuel'){
          box(x+sign*4,1,z+i*4,.94,2,.74,c);box(x+sign*4,1.44,z+i*4,1,.54,.8,dark);
        }
      }
      if(name!=='Fuel'){
        box(x+sign*10,2.1,z,4,4.2,20,glass);
        for(let i=-2;i<=2;i++)box(x+sign*7.9,2,z+i*4,.24,4,.22,c);
      }
    }
    for(const i of [-1,1]){
      box(9*i,2.2,11*i,.16,4.4,.16,dark);box(9*i,4.4,11*i,.8,2,.52,dark);
      for(let j=-4;j<=4;j++)box(1.8*j,.02,9*i,.86,.025,2,white);
    }
  });
  const lights=['go','amber','stop'].map((_,j)=>group(box=>{
    for(const i of [-1,1])box(9*i,3.8+j*.6,11*i,.44,.44,.61,[0x32ff80,0xffbd24,0xff3539][j]);
  }));
  const people=Array.from({length:5},(_,i)=>group(box=>{
    box(0,1.06,0,.44,.72,.3,[0xffbc45,0x98cdec,0x85dcad,0xd97459,white][i]);
    box(0,1.59,0,.29,.32,.29,0xc68d64);
    for(const side of [-1,1]){
      box(side*.13,.37,side*.095,.16,.74,.16,dark);
      box(side*.27,1.07,0,.1,.57,.17,0xc68d64);
    }
  }));
  const cars=[0,1,2,1].map((kind,i)=>{
    const sign=i<2?1:-1,d=[9,4.8,6][kind],h=[3,2.12,2.8][kind],c=[0xe65636,0x97b6b9,0xf5b941][kind];
    const mesh=group(box=>{
      box(0,h/2+.28,0,2.15,h-.42,d,c);
      box(0,h*.7,-d/2,1.93,h*.34,.08,glass);
      for(const side of [-1,1]){
        for(let j=0;j<(kind?1:7);j++)box(side*1.08,h*.7,-d/2+1+j*1.16,.06,h*.32,1.02,glass);
        for(const end of [-1,1])box(side*.98,.4,end*(d/2-1),.36,.8,.79,dark);
        box(side*.78,.69,-d/2,.43,.26,.1,white);box(side*.78,.76,d/2,.32,.33,.1,0xff3021);
      }
      if(kind===2)box(0,1.79,.86,2.28,2.41,4.4,white);
    });
    mesh.rotation.y=sign===1?0:Math.PI;
    return {mesh,sign,x:sign*(i%2?2:6),z:sign*(85+i*54),speed:kind===1?16:11};
  });
  const hint=document.createElement('aside');hint.id='cityHint';document.body.append(hint);
  const near=p=>stops.find(([x,z])=>Math.hypot(x-p.x,z-p.z)<10)?.[2];
  return {
    close(){hint.remove();for(const {tex} of signs)tex.dispose()},
    service(p){
      if(Math.abs(p.v)>.6)return;
      switch(near(p)){
        case 'Fuel':app.state.tour.litres=65;app.tour.save();break;
        case 'Garage':app.tour.show(1);break;
        case 'Dealer':if(!app.state.pair){
          const ids=[0,1,2,3,4,5,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37];
          app.select(ids[(ids.indexOf(app.state.carId)+1)%ids.length]);
        }break;
      }
    },
    tick(p,t,dt,hidden){
      for(const {sign} of signs)sign.lookAt(p.x,sign.position.y,p.z);
      lights.forEach((light,j)=>light.visible=phase(t)===['go','amber','stop'][j]);
      const walk=Math.max(0,Math.min(1,(t%24-13)/10));
      people.forEach((person,i)=>{
        const x=i<2?((Math.floor(t/24)%2?1-walk:walk)*22-11):12+i*2;
        person.position.set(x,1+Math.sin(t*9+i)*.035-1,i<2?9*(i?1:-1):Math.sin(t*.23+i)*67);
      });
      for(const a of cars){
        trafficStep(a,t,dt,p);a.mesh.position.set(a.x,0,a.z);
        a.mesh.visible=Math.abs(a.z-p.z)<190;
      }
      hint.hidden=hidden;
      const name=near(p);
      const msg=name?name+(name==='Parking'?' · 6 bays':name==='Fuel'?' · F6 refuel · '+app.state.tour.litres.toFixed(1)+' L':name==='Dealer'?' · F6 next vehicle':' · F6 tune'):'F · Fuel      G · Garage      P · Parking      D · Dealer';
      if(hint.textContent!==msg)hint.textContent=msg;
    }
  };
}
