import {gates,torii,highwayExit,auroraExit,furkaExit,nearestOpen,offset,laneCenter,crown,branchAt,beside,toriiYaw} from "./branches.js?v=14";
import {valley} from "./valley.js";
import {extraWidth} from "./road-width.js";
import {structures,live,boreCode,boreSize,lapEnd,lapStart,lapMouth,tubeShade,cityTube,auroraTube,furkaTube} from "./tubes.js";
import {place} from "./aurora.js?v=1";
import {place as alpine} from "./furka-land.js?v=1";
// Pairs of tunnels join places that are far apart: the torii road to Sakura Pass,
// the end of the road back to its start, the exits to the Bay Expressway, Aurora Pass and the Furka Pass, and the ends
// of those to the start of the valley road. The car changes place at a
// joint deep inside. Each tunnel of a pair is built with the far half of its
// partner attached, so what the driver sees is the same on both sides of the joint.
export function loopRoad(T,game,length){
  const {point,Mesh,Geometry,Attribute,Material,Texture,DoubleSide}=T;
  const hue=[1.32,1.21,1.02];
  const V=(x,y,z)=>({x,y,z});
  const add=(a,b,k=1)=>V(a.x+b.x*k,a.y+b.y*k,a.z+b.z*k),dot=(a,b)=>a.x*b.x+a.y*b.y+a.z*b.z;
  const unit=a=>{const k=1/Math.hypot(a.x,a.y,a.z);return V(a.x*k,a.y*k,a.z*k)};
  const cross=(a,b)=>V(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);
  const plain=(d,l,y=0)=>{const p=point(d,l,y);return V(p.x,p.y,p.z)};
  // The same cambered surface as the torii viaduct.
  const side=(d,l)=>plain(d,l,-crown(d,l));
  // The highway is straight, and lies in a space of its own.
  const city=(d,l)=>V(l,-.00117*l*l,-d);

  const north=(d,l)=>place(d,l,-.00117*l*l);
  const alps=(d,l)=>alpine(d,l,-.00117*l*l);

  // Cross-sections of the road from station `from` to `to`, `s` metres along.
  // `road` is one of the forks, or the highway.
  function survey(from,to,road){
    const forked=gates.includes(road);
    const rings=[],n=Math.ceil(Math.abs(to-from)/2),step=(to-from)/n;
    const mid=d=>forked?side(d,offset(d,road)):(road??plain)(d,0);
    for(let i=0;i<=n;i++){
      const d=from+i*step,p=mid(d),f=unit(add(mid(d+.5),mid(d-.5),-1));
      const w=forked?torii.slope:0,k=Math.hypot(1,w);
      const at=x=>forked?side(d-x*w/k,offset(d,road)+x/k):(road??plain)(d,x);
      let r=add(at(1),at(-1),-1);
      r=unit(add(r,f,-dot(r,f)));
      const last=rings[i-1];
      const s=last?last.s+Math.sign(step)*Math.hypot(p.x-last.p.x,p.y-last.p.y,p.z-last.p.z):0;
      rings.push({s,p,f,r,u:cross(r,f)});
    }
    return step<0?rings.reverse():rings;
  }
  // Carry rings that belong to the frame `a` over to the frame `b`.
  function carry(rings,a,b){
    const turn=v=>{
      const x=dot(v,a.r),y=dot(v,a.u),z=dot(v,a.f);
      return add(add(add(V(0,0,0),b.r,x),b.u,y),b.f,z);
    };
    return rings.map(({s,p,f,r,u})=>({s,p:add(b.p,turn(add(p,a.p,-1))),f:turn(f),r:turn(r),u:turn(u)}));
  }

  const oval=[];
  for(let i=0;i<=18;i++){
    const a=Math.PI*i/18;
    oval.push([6.9*Math.cos(a),3.1+3.85*Math.sin(a),-Math.cos(a)/6.9,-Math.sin(a)/3.85]);
  }
  // Daylight at the end of a tunnel. Deep inside, every way out is a bright mouth
  // and no more, so both sides of a joint look alike; it clears as the car nears it.
  const glow=game.u.glowLow={value:[0,0,0]},sky=game.u.glowTop={value:[0,0,0]},CLEAR=26,FULL=58;
  const haze=(at,far)=>{const t=Math.max(0,Math.min(1,(far-CLEAR)/(FULL-CLEAR)));return at?t*t*(3-2*t):0};
  const curtain=()=>new Material({side:DoubleSide,transparent:true,depthWrite:false,uniforms:{glowLow:glow,glowTop:sky,haze:{value:0}},
    vertexShader:"attribute float high;varying float y;void main(){y=high;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(position-cameraPosition),1.);}",
    fragmentShader:"uniform vec3 glowLow,glowTop;uniform float haze;varying float y;void main(){gl_FragColor=vec4(mix(glowLow,glowTop,smoothstep(-.5,4.5,y)),haze);}"});
  let lit=false;
  // The colour follows the sky outside, gently when that changes at a joint.
  function daylight(inside){
    const read=v=>v?.isColor?[v.r,v.g,v.b]:v?.isVector3?[v.x,v.y,v.z]:v,mist=read(game.u.mist.value),bounce=read(game.u.bounce.value);
    const k=inside&&lit?.03:1;lit=true;
    for(let i=0;i<3;i++){
      glow.value[i]+=(bounce[i]*[.3,.29,.27][i]-glow.value[i])*k;
      sky.value[i]+=(mist[i]*.55-sky.value[i])*k;
    }
  }
  const joints={};
  const lining=new Material({side:DoubleSide,uniforms:game.u,
    vertexShader:`attribute vec4 local;attribute vec3 facing;
      varying vec3 P,N;varying vec4 at;varying vec3 face;
      void main(){P=position;N=normal;at=local;face=facing;
        gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);}`,
    fragmentShader:T.light+`uniform sampler2D chip;uniform float brakePower,odometer;uniform vec3 glowLow,glowTop;
      varying vec3 P,N;varying vec4 at;varying vec3 face;
      float line(float x,float w){float a=fwidth(x);return 1.-smoothstep(w,w+a+.002,abs(x));}
      void main(){
        float kind=floor(at.w+.5),s=at.z,x=abs(at.x),y=at.y,day=face.z;
        vec3 lamp=vec3(1.,.92,.78),c;
        if(kind==2.)c=lamp*2.3;
        else if(kind==3.){
          // Daylight at the far end, where the tunnel leads out of sight.
          c=mix(glowLow,glowTop,smoothstep(-.5,4.5,y));
        }else if(kind==1.){
          vec4 grit=texture2D(chip,vec2(P.x+P.z,P.y)*.31);
          vec3 n=normalize(N);if(dot(n,cameraPosition-P)<0.)n=-n;
          c=vec3(.47,.44,.39)*(.86+.28*grit.b);
          c*=1.-.25*max(line(mod(y+20.,1.2)-.6,.012),0.);
          c=aerial(c*(ambientLight(n,P)+keyLight*max(0.,dot(n,sun))*.8*staticShadow(P+n*.05))+vec3(.09,.085,.075)*under,P);
        }else{
          vec2 uv=vec2(s,x>6.5?y:at.x+9.);
          vec4 grit=texture2D(chip,uv*.27),large=texture2D(chip,uv*.041+.37);
          c=vec3(.4,.395,.375);
          if(y<.97&&x<6.6){
            c=vec3(.5,.49,.46)*(1.-.45*line(mod(s,4.)-2.,.01));
            if(y>.9)c*=.84;
          }else if(y<3.12){
            vec2 cell=vec2(mod(s,.6)-.3,mod(y-.97,.3)-.15);
            float near=1.-smoothstep(12.,42.,length(P-cameraPosition));
            c=vec3(.74,.72,.65)*(1.-.3*near*max(line(abs(cell.x)-.3,.006),line(abs(cell.y)-.15,.006)));
            c=mix(c,vec3(.06,.36,.37),max(line(y-2.62,.075),line(y-2.36,.028)));
          }else{
            c*=1.-.34*line(mod(s,4.)-2.,.014);
            c*=1.-.16*line(mod(s+8.,16.)-8.,.34);
          }
          c*=.8+.24*grit.b+.26*large.r;
          c*=mix(.72,1.,smoothstep(0.,.35,abs(y-.97)));
          float lit=0.,first=floor(s*.125)*8.+4.;
          for(int i=0;i<6;i++){
            vec3 v=vec3((i<3?-2.42:2.42)-at.x,6.15-y,first+float(i%3-1)*8.-s);
            float r2=dot(v,v);
            lit+=(.16+.84*max(0.,dot(face.xy,v.xy)/sqrt(r2)))/(2.2+r2);
          }
          c*=lamp*(.1+6.2*lit)+bounce*day*1.15;
          vec3 behind=playerPos-playerDir*2.6-P;
          c+=c*vec3(3.,.12,.06)*(.25+brakePower)/(1.+.35*dot(behind,behind));
        }
        gl_FragColor=vec4(c,1.);
      }`});

  // `rings` run into the hill in the direction of travel. The real mouth is at the
  // first ring (`mouth` -1) or the last (1); the other end is only ever seen from afar.
  function build(name,rings,mouth,own,{pad=0,foot=-14,sakura=null,inCity=false}){
    // The far half belongs to the partner's side of the hill and is kept apart.
    const parts=[0,1].map(()=>({pos:[],norm:[],local:[],facing:[],road:new T.Builder()})),n=rings.length-1;
    const partOf=s=>parts[s*own>.01?0:1];
    const at=(g,x,y,z=0)=>add(add(add(g.p,g.r,x),g.u,y),g.f,z);
    const day=s=>Math.exp(-Math.max(0,Math.min(s-rings[0].s,rings[n].s-s))/7);
    function quad(q,normal,loc,face,kind){
      const {pos,norm,local,facing}=partOf((loc[0][2]+loc[2][2])/2);
      for(const i of [0,1,2,0,2,3]){
        const p=q[i];
        pos.push(p.x,p.y,p.z);norm.push(normal.x,normal.y,normal.z);
        local.push(loc[i][0],loc[i][1],loc[i][2],kind);
        facing.push(face[0],face[1],face[2]??day(loc[i][2]));
      }
    }
    const kerb=4.5+pad;
    const section=[[kerb,-.3,-1,0],[kerb,.95,-1,0],null,[kerb,.95,0,1],[6.95,.95,0,1],null,[6.9,.9,-1,0],...oval,[-6.9,.9,1,0],
      null,[-6.95,.95,0,1],[-kerb,.95,0,1],null,[-kerb,.95,1,0],[-kerb,-.3,1,0]];
    for(let i=0;i<n;i++){
      const a=rings[i],b=rings[i+1];
      for(let j=1;j<section.length;j++){
        const p=section[j-1],q=section[j];
        if(!p||!q)continue;
        const nx=p[2]+q[2],ny=p[3]+q[3],k=Math.hypot(nx,ny);
        const face=[nx/k,ny/k];
        quad([at(a,p[0],p[1]),at(a,q[0],q[1]),at(b,q[0],q[1]),at(b,p[0],p[1])],add(add(V(0,0,0),a.r,face[0]),a.u,face[1]),
          [[p[0],p[1],a.s],[q[0],q[1],a.s],[q[0],q[1],b.s],[p[0],p[1],b.s]],face,0);
      }
    }
    // Two rows of lamps, one pair every eight metres.
    const where=s=>{
      let i=0;
      while(i<n-1&&rings[i+1].s<s)i++;
      return [rings[i],s-rings[i].s];
    };
    function box(g,z,x,y,w,h,l,kind){
      const v=(i,j,k)=>at(g,x+i*w/2,y+j*h/2,z+k*l/2),m=(i,j,k)=>[x+i*w/2,y+j*h/2,g.s+z+k*l/2];
      const F=[[[-1,-1,-1],[1,-1,-1],[1,-1,1],[-1,-1,1],0,-1,0],[[-1,1,-1],[1,1,-1],[1,1,1],[-1,1,1],0,1,0],
        [[-1,-1,-1],[-1,1,-1],[-1,1,1],[-1,-1,1],-1,0,0],[[1,-1,-1],[1,1,-1],[1,1,1],[1,-1,1],1,0,0],
        [[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],0,0,-1],[[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1],0,0,1]];
      for(const [a,b,c,d,nx,ny,nz] of F)
        quad([a,b,c,d].map(q=>v(...q)),add(add(add(V(0,0,0),g.r,nx),g.u,ny),g.f,nz),[a,b,c,d].map(q=>m(...q)),[nx,ny],kind);
    }
    for(let s=Math.ceil((rings[0].s+1-4)/8)*8+4;s<rings[n].s-1;s+=8){
      const [g,z]=where(s);
      for(const x of [-2.42,2.42]){box(g,z,x,6.3,.26,.07,1.92,2);box(g,z,x,6.42,.42,.18,2.2,0)}
    }
    // The portal, in stone, and a shell over the stretch that stands in the open.
    const front=mouth<0?rings[0]:rings[n],out=mouth;
    const wall=(p,z=0)=>quad(p.map(([x,y])=>at(front,x,y,z)),add(V(0,0,0),front.f,out),p.map(([x,y])=>[x,y,front.s]),[0,0],1);
    for(let i=1;i<oval.length;i++){
      const [x,y]=oval[i-1],[u,v]=oval[i];
      wall([[x,y],[u,v],[u,9.4],[x,9.4]]);
      const p=[[x,y],[u,v]];
      quad([at(front,x,y),at(front,u,v),at(front,u,v,out*.7),at(front,x,y,out*.7)],add(V(0,0,0),front.u,-1),[...p,...p.slice().reverse()].map(q=>[...q,front.s]),[0,0],1);
      const [e,f]=[x*1.09,3.1+(y-3.1)*1.15],[g,h]=[u*1.09,3.1+(v-3.1)*1.15];
      wall([[x,y],[u,v],[g,h],[e,f]],out*.7);
      quad([at(front,e,f),at(front,g,h),at(front,g,h,out*.7),at(front,e,f,out*.7)],add(V(0,0,0),front.u,1),[[e,f],[g,h],[g,h],[e,f]].map(q=>[...q,front.s]),[0,0],1);
    }
    for(const s of [-1,1]){
      wall([[s*6.9,foot],[s*12.5,foot],[s*12.5,9.4],[s*6.9,9.4]]);
      box(front,out*.3,s*9.3,2.4,1.1,14,.9,1);
      box(front,out*.35,s*7.2,1.4,.62,3.4,.7,1);
    }
    box(front,out*.2,0,9.55,25.6,.6,1.3,1);
    box(front,out*.5,0,7.65,1.1,1.5,1,1);
    for(let i=0;i<n;i++){
      const a=rings[i],b=rings[i+1];
      if(own<0?b.s>.1:a.s<-.1)continue;
      for(const [p,q,nx,ny] of [[[-8.6,foot],[-8.6,8.9],-1,0],[[-8.6,8.9],[8.6,8.9],0,1],[[8.6,8.9],[8.6,foot],1,0]])
        quad([at(a,...p),at(a,...q),at(b,...q),at(b,...p)],add(add(V(0,0,0),a.r,nx),a.u,ny),[[...p,a.s],[...q,a.s],[...q,b.s],[...p,b.s]],[0,0],1);
    }
    const back=mouth<0?rings[n]:rings[0];
    quad([[-9,-2],[9,-2],[9,9],[-9,9]].map(([x,y])=>at(back,x,y,-mouth*.3)),add(V(0,0,0),back.f,mouth),
      [[-9,-2],[9,-2],[9,9],[-9,9]].map(q=>[...q,back.s]),[0,0],3);

    // The road surface carries on under the lamps, in the game's own asphalt. Its
    // stations are kept clear of the real ones; see `strip` in openBores(). It also
    // reaches out under the road outside, which may meet the portal at an angle.
    const cols=[-4.585,-3.96,-2,0,2,3.96,4.585];
    const lie=l=>l+Math.sign(l)*pad*Math.min(1,Math.abs(l)/3.96);
    const ends=[rings[0].s,rings[n].s],lip={...front,s:front.s+out*4,p:add(add(front.p,front.f,out*4),front.u,-.02)};
    const lane=out<0?[lip,...rings]:[...rings,lip];
    for(const part of parts){
      let row;
      for(const r of lane){
        const mine=r.s*own>=-.01;
        if(part===parts[0]?!mine:r.s*own>.01){row=null;continue}
        const near=Math.min(r.s-ends[0],ends[1]-r.s),t=Math.max(0,Math.min(1,(near+7)/16)),k=t*t*(3-2*t);
        const first=part.road.pos.length/3;
        for(const [j,l] of cols.entries()){
          part.road.vertex(at(r,lie(l),0),l,r.s-2000,hue.map(c=>c*k));
          if(row!=null&&j)part.road.quad(row+j-1,row+j,first+j,first+j-1);
        }
        row=first;
      }
    }
    const group=new T.Group(),float=(a,k)=>new Attribute(new Float32Array(a),k);
    const halves=parts.map(({pos,norm,local,facing,road})=>{
      const g=new Geometry();
      g.setAttribute("position",float(pos,3));g.setAttribute("normal",float(norm,3));
      g.setAttribute("local",float(local,4));g.setAttribute("facing",float(facing,3));
      const half=T.chunk(0,game.materials,[{name:"road",packet:road.packet()}]);
      half.add(new Mesh(g,lining));
      group.add(half);
      return half;
    });
    const film=curtain(),veil=new Geometry(),spots=[],high=[];
    const hoop=[[-6.9,-.8],[6.9,-.8],...oval.map(([x,y])=>[x,y])];
    for(let i=2;i<hoop.length;i++)for(const [x,y] of [hoop[0],hoop[i-1],hoop[i]]){
      const p=at(front,x,y,out*.3);spots.push(p.x,p.y,p.z);high.push(y);
    }
    veil.setAttribute("position",float(spots,3));veil.setAttribute("high",float(high,1));
    const mesh=new Mesh(veil,film);mesh.renderOrder=40;mesh.frustumCulled=false;
    halves[0].add(mesh);
    group.name="Tunnel / "+name;
    group.visible=false;
    game.scene.add(group);
    group.updateMatrixWorld(true);

    const boxes=[],span=Math.ceil(n/(boreSize-1));
    for(let i=0;i<n;i+=span){
      const a=rings[i],c=rings[Math.min(n,i+span)],lo=a.s===rings[0].s?.6:-.6,hi=c.s===rings[n].s?.6:-.6;
      const f=unit(V(c.p.x-a.p.x,0,c.p.z-a.p.z)),flat=Math.hypot(c.p.x-a.p.x,c.p.z-a.p.z);
      const m=(lo-hi)/2;
      boxes.push({x:(a.p.x+c.p.x)/2+f.x*m,y:(a.p.y+c.p.y)/2,z:(a.p.z+c.p.z)/2+f.z*m,u:f.x,v:f.z,
        half:(flat-lo-hi)/2,rise:(c.p.y-a.p.y)/flat,end:a===front||c===front});
    }
    const c=rings[n>>1].p,r=rings.reduce((r,q)=>Math.max(r,Math.hypot(q.p.x-c.x,q.p.z-c.z)),0)+30;
    if(!inCity)structures.push({sakura,boxes,x:c.x,z:c.z,r});
    // The far half shows through the mouth, never over the roof or round the side.
    const look=eye=>{
      const v=add(V(eye.x,eye.y,eye.z),front.p,-1);
      halves[1].visible=dot(v,front.f)*out<0||Math.abs(dot(v,front.r))<13&&dot(v,front.u)<8.6;
      const within=inTunnel&&dot(v,front.f)*out<0,k=haze(within,Math.hypot(v.x,v.y,v.z));
      film.uniforms.haze.value=k;mesh.visible=k>0;
      return k;
    };
    return {group,boxes,face:front,at,look};
  }
  // `a` leads up to the joint and `b` away from it; each tunnel gets both.
  function pair(names,a,b,first,second){
    const ja=a[a.length-1],jb=b[0];
    joints[names[0]]=[ja,jb];
    return [build(names[0],[...a,...carry(b,jb,ja).slice(1)],-1,-1,first),
      names[1]&&build(names[1],[...carry(a,ja,jb),...b.slice(1)],1,1,second)];
  }
  const [under,out]=pair(["torii","sakura"],survey(torii.leave,torii.portal,gates[0]),survey(torii.arrive,torii.mouth),
    {pad:gates[0].pad,foot:-46,sakura:false},{pad:gates[0].pad,sakura:true});
  const [entry,exit]=pair(["lighthouse","start"],survey(length+lapEnd,length),survey(lapStart,lapMouth),{},{});
  const [ramp,arrival]=pair(["highway exit","highway start"],survey(highwayExit.leave,highwayExit.portal,highwayExit),
    survey(cityTube.arrive,cityTube.mouth,city),
    {pad:highwayExit.pad,foot:-46,sakura:false},{pad:highwayExit.pad,inCity:true});
  const [last]=pair(["highway end"],survey(cityTube.leave,cityTube.exit,city),survey(lapStart,lapMouth),{inCity:true});
  const [climb,dawn]=pair(["aurora exit","aurora start"],survey(auroraExit.leave,auroraExit.portal,auroraExit),
    survey(auroraTube.arrive,auroraTube.mouth,north),
    {pad:auroraExit.pad,foot:-46,sakura:false},{pad:auroraExit.pad,inCity:true});
  const [dusk]=pair(["aurora end"],survey(auroraTube.leave,auroraTube.exit,north),survey(lapStart,lapMouth),{inCity:true});
  const [rise,gletsch]=pair(["furka exit","furka start"],survey(furkaExit.leave,furkaExit.portal,furkaExit),
    survey(furkaTube.arrive,furkaTube.mouth,alps),
    {pad:furkaExit.pad,foot:-46,sakura:false},{pad:furkaExit.pad,inCity:true});
  const [realp]=pair(["furka end"],survey(furkaTube.leave,furkaTube.exit,alps),survey(lapStart,lapMouth),{inCity:true});

  function board(entry,text,colour){
    const c=document.createElement("canvas"),x=c.getContext("2d");
    c.width=1024;c.height=160;
    x.fillStyle=colour;x.fillRect(0,0,1024,160);
    x.strokeStyle="#eef2f2";x.lineWidth=8;x.strokeRect(10,10,1004,140);
    x.fillStyle="#eef2f2";x.textAlign="center";x.textBaseline="middle";
    x.font="600 78px system-ui,sans-serif";x.fillText(text,512,84);
    const map=new Texture(c);map.anisotropy=8;
    const g=new Geometry(),pos=[],uv=[];
    for(const [u,v] of [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]){
      const p=entry.at(entry.face,(u-.5)*7.4,8.1+v*1.16,-1.1);
      pos.push(p.x,p.y,p.z);uv.push(u,v);
    }
    entry.group.add(plate(g,pos,uv,map));
  }
  function plate(g,pos,uv,map){
    g.setAttribute("position",new Attribute(new Float32Array(pos),3));
    g.setAttribute("uv",new Attribute(new Float32Array(uv),2));
    const m=new Mesh(g,new Material({side:DoubleSide,uniforms:{...game.u,board:{value:map}},
      vertexShader:`varying vec3 P;varying vec2 at;
        void main(){P=position;at=uv;gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);}`,
      fragmentShader:T.light+`uniform sampler2D board;varying vec3 P;varying vec2 at;
        void main(){vec3 c=texture2D(board,at).rgb;gl_FragColor=vec4(aerial(c*c*(bounce+keyLight*.4+.3*dusk+.12),P),1.);}`}));
    m.layers.set(7);
    return m;
  }
  board(entry,"↻  Lago di Sera  ·  Start","#17456b");
  board(ramp,"E 52  ·  Bay Expressway","#045450");
  board(last,"Autumn Valley  ·  Lago di Sera","#17456b");
  board(climb,"Aurora Pass  ·  Northern Lights","#1b2559");
  board(dusk,"Autumn Valley  ·  Lago di Sera","#17456b");
  board(rise,"19  ·  Furka Pass  ·  2429 m","#0b4ea2");
  board(realp,"Autumn Valley  ·  Lago di Sera","#0b4ea2");

  // Signs lead up to each exit: two beside the road and one over the ramp.
  function exitSigns(cut,route,name,colour){
  const signs=new T.Group();
  signs.name=name+" exit / signs";signs.visible=false;
  game.scene.add(signs);
  function sign(at,w,h,low,legs,draw){
    const c=document.createElement("canvas"),x=c.getContext("2d"),pos=[],uv=[];
    c.width=1024;c.height=512;
    x.fillStyle=colour;x.fillRect(0,0,1024,512);
    x.strokeStyle="#edf6e9";x.lineWidth=12;x.strokeRect(20,20,984,472);
    x.fillStyle="#faf8ed";x.textAlign="center";x.textBaseline="middle";
    draw(x);
    // The bottom row of pixels is bare metal, for the posts.
    x.fillStyle="#747e83";x.fillRect(0,500,1024,12);
    const map=new Texture(c);map.anisotropy=8;
    const face=(q,t)=>{for(const i of [0,1,2,0,2,3]){const p=at(...q[i]);pos.push(p.x,p.y,p.z);uv.push(...t[i])}};
    const metal=[[.4,.006],[.6,.006],[.6,.01],[.4,.01]];
    face([[-w/2,low,0],[w/2,low,0],[w/2,low+h,0],[-w/2,low+h,0]],[[0,.026],[1,.026],[1,1],[0,1]]);
    face([[w/2,low,.07],[-w/2,low,.07],[-w/2,low+h,.07],[w/2,low+h,.07]],metal);
    for(const [l,foot] of legs)for(const [a,b,c1,c2] of [[-.08,.08,.08,.08],[.08,-.08,.24,.24],[-.08,-.08,.24,.08],[.08,.08,.08,.24]])
      face([[l+a,foot,c1],[l+b,foot,c2],[l+b,low+h,c2],[l+a,low+h,c1]],metal);
    signs.add(plate(new Geometry(),pos,uv,map));
  }
  const arrow=(x,cx,cy,r)=>{
    x.save();x.translate(cx,cy);x.rotate(Math.PI/4);x.beginPath();
    for(const [u,v] of [[-.16,1],[-.16,-.2],[-.55,-.2],[0,-1],[.55,-.2],[.16,-.2],[.16,1]])x.lineTo(u*r,v*r);
    x.fill();x.restore();
  };
  const [turn]=cut;
  for(const [d,far] of [[turn-300,"300 m"],[turn-8,""]]){
    const yaw=T.heading(d)+.1,c=Math.cos(yaw),s=Math.sin(yaw),p=point(d,(far?9:7.7)+extraWidth(d),0),root=V(p.x,p.y,p.z);
    sign((x,y,z)=>V(root.x+c*x+s*z,root.y+y,root.z+s*x-c*z),far?4.6:3.9,far?2.3:1.95,2.1,[[-1.4,-3],[1.4,-3]],x=>{
      x.font="600 78px system-ui,sans-serif";x.fillText(route,190,110);
      x.font="700 98px system-ui,sans-serif";x.fillText(name,512,245);
      x.font="600 92px system-ui,sans-serif";x.fillText(far||"EXIT",430,390);arrow(x,720,385,74);
    });
  }
  {
    const d=cut.islands[0][0]+5,yaw=toriiYaw(T,d),c=Math.cos(yaw),s=Math.sin(yaw);
    sign((x,y,z)=>{const p=beside(T,d,x);return V(p.x+s*z,p.y+y,p.z-c*z)},8.4,2.7,5.7,[[-6.3,-.6],[6.3,-.6]],x=>{
      x.font="600 78px system-ui,sans-serif";x.fillText(route,512,100);
      x.font="700 106px system-ui,sans-serif";x.fillText(name,512,235);
      x.font="700 110px system-ui,sans-serif";x.fillText("↑         ↑",512,390);
    });
  }
  signs.updateMatrixWorld(true);
  return signs;
  }
  const exits=[[highwayExit,ramp,exitSigns(highwayExit,"E 52","Bay Expressway","#045450")],
    [auroraExit,climb,exitSigns(auroraExit,"R 66","Aurora Pass","#1b2559")],
    [furkaExit,rise,exitSigns(furkaExit,"19","Furka Pass","#0b4ea2")]];
  live.length=length;live.mouth=torii.mouth;
  // Metres past the portal of the side road that a car is on.
  live.inside=(d,l)=>{const cut=branchAt(d);return cut&&laneCenter(d,l)?d-cut.portal:-1/0};
  const bore=openBores(game);
  // The rigid move that takes the place after a joint back to the one before it, as
  // a column-major 4x4: everything seen there looks the same from here.
  const frame=({r,u,f,p})=>[r,u,f,p];
  function joint(kind,way){
    const pairOf=joints[kind==="torii"?"torii":kind==="lap"?"lighthouse":way===2?kind+" end":kind+" exit"];
    if(!pairOf)return null;
    const [a,b]=(way<0?pairOf.slice().reverse():pairOf).map(frame);
    const m=[];
    for(const e of ["x","y","z"])m.push([...["x","y","z"].map(k=>a[0][e]*b[0][k]+a[1][e]*b[1][k]+a[2][e]*b[2][k])]);
    const move=["x","y","z"].map((e,i)=>a[3][e]-m[i][0]*b[3].x-m[i][1]*b[3].y-m[i][2]*b[3].z);
    return [0,1,2].flatMap(k=>[m[0][k],m[1][k],m[2][k],0]).concat(move,1);
  }
  let inTunnel=false;
  return {
    joint,
    // True while the way out is still a bright mouth that hides what lies beyond.
    hidden:false,
    // Runs once the camera has its place for this frame, or a swap shows a gap.
    look(){
      let most=0;
      for(const t of [entry,exit,under,out,ramp,arrival,last,climb,dawn,dusk,rise,gletsch,realp])if(t.group.visible)most=Math.max(most,t.look(game.camera.position));
      this.hidden=most>=1;
    },
    update(car){
      inTunnel=tubeShade(car.d,car.l)>.6;
      daylight(inTunnel);
      const open=loops(car),free=!!car.run?.gates,d=car.d,on=valley.city,[fork]=gates;
      arrival.group.visible=on==="bay"&&d<900;
      last.group.visible=on==="bay"&&d>cityTube.end-1300;
      dawn.group.visible=on==="aurora"&&d<900;
      dusk.group.visible=on==="aurora"&&d>auroraTube.end-1300;
      gletsch.group.visible=on==="furka"&&d<900;
      realp.group.visible=on==="furka"&&d>furkaTube.end-1300;
      let leaving=null;
      for(const [cut,tunnel,signs] of exits){
        const seen=!on&&d>cut[0]-900&&d<cut[1]+620&&nearestOpen(car);
        tunnel.group.visible=signs.visible=seen;
        if(seen)leaving=tunnel;
      }
      live.open=open;live.free=free;live.l=car.l;
      entry.group.visible=open&&d>length-1300;
      exit.group.visible=open&&d<640;
      under.group.visible=free&&!valley.road&&d>fork[0]-900&&d<fork[1]+620;
      out.group.visible=free&&valley.road&&d<torii.mouth+900;
      const near=entry.group.visible?entry:exit.group.visible&&d<330?exit:under.group.visible?under:out.group.visible?out:leaving;
      bore(near?.boxes);
      if(tubeShade(d,car.l)>0)game.u.tunnelHue.value.set(.98,.9,.76);
    }
  };
}
// Cuts the active tunnel out of everything it passes through. Solid ground is cut
// per pixel. Road, rails and signs are dropped by the vertex, which costs nothing.
function openBores(game){
  const {u,materials,nature}=game;
  u.boreAt={value:new Float32Array(boreSize*4)};u.boreAlong={value:new Float32Array(boreSize*4)};
  u.boreCount={value:0};u.boreGone={value:NaN};
  const list=[materials.hill,materials.bankDepth,nature.rock,nature.crag,game.crinale.root.material];
  game.stella.root.traverse(m=>{
    if(m.material?.fragmentShader?.includes("discard")&&/varying vec3 P\b/.test(m.material.fragmentShader)&&!list.includes(m.material))list.push(m.material);
  });
  const uniforms=m=>{for(const k of ["boreAt","boreAlong","boreCount","boreGone"])m.uniforms[k]=u[k]};
  for(const m of list){
    if(!m)continue;
    uniforms(m);
    m.fragmentShader=m.fragmentShader.replace(/void main\(\)\s*\{/,()=>boreCode+"void main(){if(boreCount>0&&bored(P,8.3))discard;");
    m.needsUpdate=true;
  }
  for(const m of [materials.road,materials.hard,materials.sign,materials.stream]){
    uniforms(m);
    const strip=m===materials.road?"uv.y>-1700.&&":"";
    m.vertexShader=m.vertexShader.replace(/void main\(\)\s*\{/,()=>boreCode+"uniform float boreGone;\nvoid main(){")
      .replace(/\}\s*$/,()=>`if(boreCount>0&&${strip}bored(position,8.3))gl_Position=vec4(boreGone);\n}`);
    if(strip){
      // Lamps light the tunnel floor evenly, whatever the weather or the valley outside.
      const at=m.fragmentShader.lastIndexOf("void main()");
      m.fragmentShader=m.fragmentShader.slice(0,at)+m.fragmentShader.slice(at)
        .replace("{","{float spring=coord.y<-1700.?0.:springDrive;").replace(/\bspringDrive\b(?!;)/g,"spring")
        .replace("vec4(aerial(c,P),1.);\n}","vec4(coord.y<-1700.?c:aerial(c,P),1.);\n}");
    }
    m.needsUpdate=true;
  }
  // Loose stones, bank plants, fallen leaves and branch tips, one instance at a time.
  const small=new Set();
  game.scene.traverse(m=>{
    if(m.isInstancedMesh&&/^(Under the canopy|Pietra|Argine|Edera)|windward shoots|slope and scree|bank habitats|growth on stone/.test(m.name+"|"+(m.parent?.name??""))
      &&m.material.vertexShader?.includes("instanceMatrix"))small.add(m.material);
  });
  for(const m of small){
    uniforms(m);
    m.vertexShader=m.vertexShader.replace(/void main\(\)\s*\{/,()=>boreCode+"uniform float boreGone;\nvoid main(){")
      .replace(/\}\s*$/,()=>"if(boreCount>0&&bored(instanceMatrix[3].xyz,12.))gl_Position=vec4(boreGone);\n}");
    m.needsUpdate=true;
  }
  let last;
  return boxes=>{
    if(boxes===last)return;
    last=boxes;
    u.boreCount.value=boxes?boxes.length:0;
    boxes?.forEach((b,i)=>{
      u.boreAt.value.set([b.x,b.y,b.z,0],i*4);
      u.boreAlong.value.set([b.u,b.v,b.half,b.rise],i*4);
    });
  };
}
// Solo and private drives go round and round.
export const loops=car=>(car.mode==="drive"||car.mode==="pair")&&!!car.run?.gates;
