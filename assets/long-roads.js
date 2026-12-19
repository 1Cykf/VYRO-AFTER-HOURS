import {junction as J,edge,roads,squares,nearest,initSurvey,lateralPoint as point,localXZ,height} from "./crossroads.js";

const {abs,min,max,hypot,sin,cos,atan2,PI}=Math;
const smooth=t=>{t=max(0,min(1,t));return t*t*(3-2*t)};

// The pass has a separate near depth pass for the hillside. Cut the same
// opening in each material, including depth, to avoid an invisible wall.
function bore(game,T){
  const origin=T.point(J),h=T.heading(J);
  const tunnel=`
  vec2 tunnelDelta=P.xz-vec2(${origin.x.toFixed(5)},${origin.z.toFixed(5)});
  vec2 crossAxis=vec2(${cos(h).toFixed(6)},${sin(h).toFixed(6)});
  float acrossRoad=dot(tunnelDelta,crossAxis);
  float alongPass=abs(dot(tunnelDelta,vec2(crossAxis.y,-crossAxis.x)));
  if(openCuts>.5&&acrossRoad>3.9&&acrossRoad<555.
    &&alongPass<5.25+3.4*(1.-smoothstep(5.,16.,acrossRoad))
    &&P.y<${(origin.y+7).toFixed(4)}+18.*smoothstep(0.,550.,acrossRoad))discard;
  `;
  for(const m of [game.materials.hill,game.materials.bankDepth,game.nature.rock,game.nature.crag,game.crinale.root.material]){
    m.uniforms.openCuts=game.u.openCuts;
    m.fragmentShader="uniform float openCuts;\n"+m.fragmentShader.replace(/void main\(\)\s*\{/,"void main(){"+tunnel);
    m.needsUpdate=true;
  }
}

export function buildWorld(game,T){
  initSurvey(T.point,T.heading);
  bore(game,T);
  const groups=[],kit=game.villages.kit;
  const h=T.heading(J),{Builder,Attribute}=T;
  const stone=[.43,.418,.39],steel=[.41,.44,.45],amber=[.94,.5,.08],cream=[.8,.755,.65];
  let seed=79263;
  function random(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
  function box(b,p,w,y,d,angle,color,finish=.14){b.box(p,w,y,d,angle,color,finish)}
  function emit(x,y,builders,reach=520){
    const packets=[];
    for(const [name,b] of Object.entries(builders)){
      const packet=b.packet();if(!packet)continue;
      packet.far=packet.index.length;
      packets.push({name,packet});
    }
    const group=T.chunk(J,game.materials,packets);
    const metal=group.getObjectByName("hard");
    if(metal)metal.geometry.setAttribute("gate",new Attribute(new Uint8Array(metal.geometry.attributes.position.count),1));
    group.name="Free Roam / "+Math.round(x)+" / "+Math.round(y);
    group.visible=false;game.scene.add(group);group.updateMatrixWorld(true);
    groups.push({x,y,group,reach});
  }
  function tunnel(b,A,B,along){
    const profile=[[-5.35,-.36],[-5.35,3.35],[-5,4.38],[-4.1,5.32],[-2.8,6],[-1.4,6.33],[0,6.43],[1.4,6.33],[2.8,6],[4.1,5.32],[5,4.38],[5.35,3.35],[5.35,-.36]];
    for(let j=1;j<profile.length;j++){
      const u=profile[j-1],v=profile[j];
      b.face(A(...u),A(...v),B(...v),B(...u),j===1||j===12?[.48,.46,.42]:[.235,.235,.226],.09);
    }
    for(const s of [-1,1]){
      b.face(A(s*5.32,.9),B(s*5.32,.9),B(s*5.32,1.09),A(s*5.32,1.09),amber,.3);
      b.face(A(s*4.58,.14),A(s*5.36,.14),B(s*5.36,.14),B(s*4.58,.14),stone,.2);
      if(along%8===0){
        box(b,A(s*3.61,5.39),.22,.12,1.92,h+PI/2,[1.65,1.48,1.23],.9);
        box(b,A(s*5.22,.72),.16,.34,.2,h,cream,.6);
      }
    }
  }
  function rail(b,A,B,side,angle,along,urban){
    const section=urban?[[0,-.35],[0,.15],[2.78,.15],[2.78,-.62]]:
      [[0,-.62],[0,.13],[.42,.13],[.42,-.62]];
    const at=(fn,[x,y])=>fn(side*(4.5+x),y);
    const beam=[[.16,.36],[.09,.42],[.17,.5],[.09,.58],[.16,.65],[.24,.65]];
    for(const profile of urban?[section]:[section,beam])for(let j=1;j<profile.length;j++){
      const u=profile[j-1],v=profile[j];
      b.face(at(A,u),at(B,u),at(B,v),at(A,v),profile===beam?steel:stone,profile===beam?.84:.12);
    }
    if(!urban&&along%2===0){
      box(b,A(side*4.74,.41),.105,.81,.12,angle,steel,.65);
      if(along%6===0)box(b,A(side*4.66,.74),.13,.094,.08,angle,amber,.71);
    }
  }
  for(const route of roads){
    const path=route.path;
    const meters=route.length;
    let prev,along=0;
    function sample(i,t,dir){
      const [x,y]=path[i],[a,b]=path[i+1];
      const len=hypot(a-x,b-y),u=(a-x)/len,v=(b-y)/len;
      const X=x+t*u,Y=y+t*v;
      const bw=abs(X)<20?edge+(8-edge)*(1-smooth((abs(X)-edge)/14)):edge;
      const angle=dir===0?atan2(u,v):atan2(path[i+dir+1][0]-path[i+dir-1][0],path[i+dir+1][1]-path[i+dir-1][1]);
      return {x:X,y:Y,angle,at:(w,e=0)=>point(Y-sin(angle)*w*bw/edge,X+cos(angle)*w*bw/edge,e)};
    }
    let road=new Builder(),hard=new Builder(),station=0;
    for(let i=0;i+1<path.length;i++){
      const [x,y]=path[i],[a,b]=path[i+1],len=hypot(a-x,b-y);
      const t0=max(0,edge-station),t1=min(len,meters-edge-station);
      station+=len;
      if(t1<=t0)continue;
      const first=sample(i,t0,0),last=sample(i,t1,t1===len&&i+2<path.length?1:0);
      const A=prev||first,B=last;
      prev=B;
      const ax=abs(A.x),inTube=A.x>15&&A.x<526;
      const urban=ax>(route.side<0?690:790)&&ax<(route.side<0?1212:1350)&&A.y<J+(route.side<0?224:284);
      const base=road.pos.length/3;
      for(const row of [A,B]){
        const d=station-len+(row===A?t0:t1);
        const tone=inTube?[.68,.536,.35]:[0,-(1-smooth((min(d,meters-d)-edge)/6)),0];
        for(const w of [-edge,-3.96,-2.36,0,2.36,3.96,edge])
          road.vertex(row.at(w),w,d+124,tone);
      }
      for(let k=base;k<base+6;k++)road.quad(k,k+1,k+8,k+7);
      const angle=h+A.angle;
      if(inTube)tunnel(hard,A.at,B.at,along);
      else for(const side of [-1,1])rail(hard,A.at,B.at,side,angle,along,urban);
      if(A.x< -10&&A.x> -597){
        hard.face(A.at(-4.6,-.26),A.at(4.6,-.26),B.at(4.6,-.26),B.at(-4.6,-.26),stone,.12);
        if(along%15===0){
          const y=A.at(0).y+2;
          box(hard,A.at(0,-y*.5-.1),2.1,y,3.2,angle,stone);
          box(hard,A.at(0,-1),9.1,1.46,2.9,angle,stone);
        }
      }
      along++;
      if(along%58===0||station>=meters-edge){
        emit(A.x,A.y,{road,hard},780);road=new Builder();hard=new Builder();
      }
    }
  }

  for(const q of squares){
    const road=new Builder(),hard=new Builder();
    const {x,y}=q;
    for(let i=0;i<=6;i++)for(let j=0;j<=6;j++){
      const u=(i-3)*edge/3,v=(j-3)*edge/3;
      const k=road.vertex(point(y+u,x+v),v,y+u,[0,-1,0]);
      if(i&&j)road.quad(k-8,k-7,k,k-1);
    }
    // A kerb closes only those sides with no connecting street.
    for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]]){
      if((nearest(x+dx*10,y+dy*10)?.dist??20)<1)continue;
      box(hard,point(y+dy*4.59,x+dx*4.59,.06),9.18,.19,.42,h+atan2(dx,dy),stone);
    }
    emit(x,y,{road,hard});
  }
  // Cut limestone portal, ring of voussoirs and parapet over the entrance.
  for(const [x,face] of [[15,-1],[526,1]]){
    const hard=new Builder();
    for(let i=0;i<20;i++){
      const arch=(j,r,depth)=>point(J+r*cos(j*PI/20),x+depth,3.15+r*.603*sin(j*PI/20));
      hard.face(arch(i,5.35,face),arch(i,6.36,face),arch(i+1,6.36,face),arch(i+1,5.35,face),i%2?stone:cream,.24);
      hard.face(arch(i,6.36,face),arch(i,6.36,-face*6),arch(i+1,6.36,-face*6),arch(i+1,6.36,face),stone,.2);
      hard.face(arch(i,5.35,face),arch(i,5.35,-face*4),arch(i+1,5.35,-face*4),arch(i+1,5.35,face),stone,.15);
    }
    for(const s of [-1,1]){
      box(hard,point(J+s*5.87,x-face*2,1.35),6,3.62,1.06,h,stone);
      box(hard,point(J+s*5.87,x-face*2,3.18),6.3,.32,1.32,h,cream);
    }
    emit(x,J,{hard});
  }
  // Reuse decoded village meshes, atlas, baked occlusion and both LODs.
  const models=new Map(),props=[];
  const facade=new T.Material({uniforms:game.villages.material.uniforms,
    vertexShader:game.villages.material.vertexShader.replace("N=normal;","N=normalize(mat3(modelMatrix)*normal);"),
    fragmentShader:game.villages.material.fragmentShader});
  function geometry(name){
    if(models.has(name))return models.get(name);
    const model=kit.get(name);
    if(!model)return;
    const {points,normal,count,uv,data,shelter,indices}=model;
    const g=new T.Geometry(),xyz=new Float32Array(count*3),norm=new Int8Array(count*3);
    for(let i=0;i<count*3;i+=3){
      xyz[i]=points[i];xyz[i+1]=points[i+2];xyz[i+2]=-points[i+1];
      norm[i]=normal[i];norm[i+1]=normal[i+2];norm[i+2]=-normal[i+1];
    }
    g.setAttribute("position",new Attribute(xyz,3));
    g.setAttribute("normal",new Attribute(norm,3,true));
    g.setAttribute("uv",new Attribute(uv,2));
    g.setAttribute("info",new Attribute(data,4));
    g.setAttribute("uvShelter",new Attribute(shelter||new Uint16Array(count*2),2));
    g.setIndex(new Attribute(indices,1));g.computeBoundingSphere();
    models.set(name,g);return g;
  }
  function place(name,x,y,angle,e=0,scale=1,reach=245){
    const near=geometry(name),far=geometry(name+".far")||near;
    const mesh=new T.Mesh(near,facade);
    mesh.position.copy(point(y,x,e));mesh.rotation.y=-h-angle;
    mesh.scale.setScalar(scale);mesh.updateMatrix();mesh.matrixAutoUpdate=false;
    mesh.visible=false;game.scene.add(mesh);
    props.push({mesh,x,y,near,far,reach});
  }
  const names=Object.keys(T.widths);
  for(const route of roads){
    const path=route.path;
    const [x,y]=path[0],[a,b]=path.at(-1);
    const horizontal=abs(y-b)<.1;
    if(route.length>320||route.length<150)continue;
    const angle=atan2(a-x,b-y),u=sin(angle),v=cos(angle);
    for(const side of [-1,1]){
      const rot=angle+side*PI/2;
      let prev;
      for(let k=12;k<route.length-20;){
        const id=names[Math.floor(random()*names.length)],w=T.widths[id];
        const offset=k+w*.5;
        k+=w+random()*3;
        if(id===prev||random()<(horizontal?.12:.35))continue;
        prev=id;
        const px=x+offset*u,py=y+offset*v;
        place(id,px+side*v*8.8,py-side*u*8.8,rot,.09);
        if(random()<.72)place(random()<.48?"cafe":"planter",px+side*v*6.22,py-side*u*6.22,rot,.15,1,82);
      }
      for(let k=9;k<route.length-6;k+=26){
        place("lanterna",x+k*u+side*v*5.11,y+k*v-side*u*5.11,rot,.15,1,134);
      }
    }
  }
  place("Torre",-1196,J+220,PI,0,1,490);
  place("Cappella",1348,J+278,PI/2,0,1,490);
  for(let i=25;i<595;i+=33){
    const p=roads[0].path[Math.min(roads[0].path.length-2,Math.round(i*.5))];
    const q=roads[0].path[roads[0].path.indexOf(p)+1];
    const a=atan2(q[0]-p[0],q[1]-p[1]);
    place("lamp",p[0]+cos(a)*4.93,p[1]-sin(a)*4.93,a+PI/2,0,1,240);
  }
  // Land beyond the bridge and the mountain. The verge follows the same
  // vertical survey as the wheels, with a gradual fall to the lake shore.
  function relief(x,y){
    const t=abs(x),west=x<0;
    const gap=nearest(x,y)?.dist??26;
    const land=smooth(min((t-(west?540:425))/95,((west?1980:2310)-t)/142,(y+92)/104,(828-y)/162));
    const ripple=sin(x*.031+y*.044)+.48*cos(y*.12-x*.025)+.24*sin(x*.18+y*.16);
    let rise=(.9+1.1*ripple)*smooth((gap-10)/12);
    if(!west)rise+=smooth((gap-11)/15)*(2+11*smooth((t-1380)/206)+4*sin(x*.013+y*.018))+
      (1-smooth((t-460)/120))*(27+ripple*2)*smooth((gap-9)/8);
    const floor=point(y,x).y;
    return -(floor+5)*(1-land)+land*(rise-.105);
  }
  const leaves=new T.Material({uniforms:game.u,side:T.DoubleSide,
    vertexShader:`varying vec2 uv0;varying vec3 P;void main(){P=position;uv0=uv;gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);}`,
    fragmentShader:T.light+`
    varying vec3 P;varying vec2 uv0;uniform sampler2D treeline;
    void main(){
      vec4 t=texture2D(treeline,uv0,-.3);
      if(t.a<.52)discard;
      vec3 tree=autumnLeaf(t.rgb,grovePhase(P.xz))*(bounce*.89+keyLight*(.12+.41*staticShadow(P)));
      gl_FragColor=vec4(aerial(tree,P),1.);
    }`});
  for(const side of [-1,1])for(let x=side<0?520:416;x<(side<0?1980:2300);x+=108){
    for(let y=-108;y<820;y+=108){
      const hill=new Builder(),grove=new Builder();
      const size=27;
      for(let j=0;j<=size;j++)for(let k=0;k<=size;k++){
        const a=side*(x+4*k),b=y+4*j;
        const id=hill.vertex(point(b,a,relief(a,b)),a,b,[0,0,0]);
        if(k&&j)hill.quad(id-size-2,id-size-1,id,id-1,side<0);
      }
      emit(side*(x+54),y+54,{hill},751);
      for(let i=0;i<(side<0?34:77);i++){
        const a=side*(x+108*random()),b=y+108*random(),e=relief(a,b);
        const gap=nearest(a,b)?.dist??26;
        if(gap<9||e< -2.2||point(b,a,e).y<2||abs(a)<538)continue;
        if(gap<19&&random()<.19){place("cypress",a,b,0,e,.74+random()*.56,135);continue}
        const id=Math.floor(random()*(side<0?10:6)),u=(id%4+.008)*.25,v=(4-Math.floor(id/4)+.008)*.2;
        const height=6+random()*11;
        for(const angle of [.51,2.08]){
          const dx=cos(angle)*height*.36,dz=sin(angle)*height*.36;
          const root=point(b,a,e-.62),start=grove.pos.length/3;
          for(const [sgn,k] of [[-1,0],[1,0],[1,1],[-1,1]]){
            const p=root.clone();p.x+=sgn*dx;p.z+=sgn*dz;p.y+=k*height;
            grove.vertex(p,u+(sgn+1)*.123,v+k*.197);
          }
          grove.quad(start,start+1,start+2,start+3);
        }
      }
      if(!grove.pos.length)continue;
      const data=grove.packet(),g=new T.Geometry();
      g.setAttribute("position",new Attribute(data.position,3));
      g.setAttribute("uv",new Attribute(data.uv,2));g.setIndex(new Attribute(data.index,1));
      const group=new T.Mesh(g,leaves);group.visible=false;group.layers.set(7);
      game.scene.add(group);groups.push({group,x:side*(x+54),y:y+54,reach:555});
    }
  }
  return car=>{
    const enabled=car.run?.mode===1&&car.d<1100;
    const p=T.point(car.d,car.l);
    const [px,py]=abs(car.l)>edge&&car.d<690?[car.l,car.d]:localXZ(p.x,p.z);
    for(const {x,y,group,reach} of groups)group.visible=enabled&&(x-px)**2+(y-py)**2<reach**2;
    for(const {mesh,x,y,near,far,reach} of props){
      const d=(x-px)**2+(y-py)**2;
      mesh.visible=enabled&&d<reach**2;
      mesh.geometry=d<65**2?near:far;
    }
  };
}
