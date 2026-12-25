// Batched lakefront architecture. X follows the street and Z goes into the lot.
const stone=[.48,.4,.305],iron=[.042,.041,.038],timber=[.146,.081,.049];
export function frontage(builder,origin,angle){
  const c=Math.cos(angle),s=Math.sin(angle);
  const at=(x,y,z)=>({x:origin.x+c*x+s*z,y:origin.y+y,z:origin.z+s*x-c*z});
  const box=(x,y,z,w,h,d,color,kind=0)=>builder.box(at(x,y,z),w,h,d,angle,color,kind,0);
  box.point=at;
  box.surface=(corners,color,kind=0)=>builder.face(...corners.map(p=>at(...p)),color,kind);
  box.wall=(corners,id,color,kind=2,left=0,bottom=0,right=1,top=1)=>{
    // Keep the sampler a couple of texels inside each quadrant at full size.
    const first=builder.pos.length/3;
    for(let i=0;i<4;i++){
      const u=(id%2+.004+.992*(i===1||i===2?right:left))*.5;
      const v=(1-Math.floor(id/2)+.004+.992*(i<2?bottom:top))*.5;
      builder.vertex(at(...corners[i]),kind+u,v,color);
    }
    builder.quad(first,first+1,first+2,first+3);
  };
  return box;
}

// Slice the photograph at the actual openings. Each pane sits behind the
// plaster with four solid reveals, so the view changes as a car passes.
function elevation(box,trim,origin,axis,span,h,extra,style,tint,front){
  const [x,z]=origin,[u,v]=axis;
  const at=(s,y,out=0)=>[x+span*s*u+out*v,y,z+span*s*v-out*u];
  const face=(l,b,r,t,y0,y1,depth=0,kind=2)=>{
    box.wall([at(l,y0,depth),at(r,y0,depth),at(r,y1,depth),at(l,y1,depth)],
      style,tint,kind,l,b,r,t);
  };
  const reveal=[.268,.192,.135];
  function row(centers,half,b,t,y0,y1,shop){
    let left=0;
    const depth=shop?-.32:-.17;
    for(const c of centers){
      const l=c-half,r=c+half;
      face(left,b,l,t,y0,y1);
      const pane=[at(l,y0,depth),at(r,y0,depth),at(r,y1,depth),at(l,y1,depth)];
      const wall=[at(l,y0),at(r,y0),at(r,y1),at(l,y1)];
      box.wall(pane,style,tint,11,l,b,r,t);
      for(let i=0;i<4;i++){
        const j=(i+1)%4;
        box.surface([wall[i],wall[j],pane[j],pane[i]],i===0?stone:reveal);
      }
      if(!shop){
        // Hinged shutters stand proud of the wall. Map the original slats
        // onto both panels so the colour still matches the surrounding trim.
        for(const side of [-1,1]){
          const hinge=c+side*(half+.009),end=hinge+side*.032;
          const offset=.108+.083*Math.abs(Math.sin(c*78+y0));
          const A=side<0?end:hinge,B=side<0?hinge:end;
          const da=side<0?offset:.026,db=side<0?.026:offset;
          trim.wall([at(A,y0,da),at(B,y0,db),at(B,y1,db),at(A,y1,da)],style,tint,2,A,b,B,t);
          trim.surface([at(end,y0),at(end,y0,offset),at(end,y1,offset),at(end,y1)],timber);
        }
        const sillY=y0-.092,L=l-.021,R=r+.021;
        trim.surface([at(L,sillY,.22),at(R,sillY,.22),at(R,y0,.22),at(L,y0,.22)],stone);
        trim.surface([at(L,y0,.22),at(R,y0,.22),at(R,y0),at(L,y0)],stone);
      }
      left=r;
    }
    face(left,b,1,t,y0,y1);
  }
  const windows=style===0?[.157,.393,.627,.859]:[.15,.39,.627,.864];
  const shops=style===0?[.183,.50,.819]:[.151,.389,.628,.864];
  const top=style===0?.228:style===1?.211:.239;
  face(0,0,1,.025,0,h*.025);
  row(shops,style===0?.119:.088,.025,top,h*.025,h*top,true);
  face(0,top,1,.437,h*top,h*.437);
  row(windows,.043,.437,.618,h*.437,h*.618,false);
  face(0,.618,1,.742,h*.618,h*.742);
  row(windows,.043,.742,.89,h*.742,h*.89,false);
  for(let i=0;i<extra;i++){
    const base=h*(.89+i*.285);
    face(0,.605,1,.742,base,base+h*.137);
    row(windows,.043,.742,.89,base+h*.137,base+h*.285,false);
  }
  face(0,.89,1,1,h*(.89+extra*.285),h*(1+extra*.285));
  if(front){
    trim(0,h*.348,-.083,span+.09,.136,.218,stone);
    trim(0,h*.353,-.125,span+.12,.042,.291,[.682,.59,.464]);
    for(const c of shops){
      const x=(c-.5)*span;
      trim(x,.156,-.08,span*(style===0?.254:.19),.16,.48,stone);
      if(style!==0)trim(x,h*.124,-.285,.048,h*.21,.064,timber);
    }
  }
}

export function terrace(box,id,width,levels,detail=box){
  const style=id%4,w=width/2,d=9,baseH=9.6+(id%3)*.55;
  const extra=levels>4?2:levels===4?1:0,h=baseH*(1+extra*.285);
  const rise=1.65+style*.16,r=w+.46;
  const tint=[[.93,.95,.92],[.91,.95,.98],[1,.95,.92],[.94,.91,.89]][Math.floor(id/4)%4];
  box(0,-.92,d/2,width+.07,1.96,d+.07,stone);
  elevation(box,detail,[-w,0],[1,0],width,baseH,extra,style,tint,true);
  for(const side of [-1,1]){
    elevation(box,detail,[side*w,side>0?0:d],[0,side],d,baseH,extra,(style+1)%4,tint,false);
    detail(side*(w-.15),h*.5,-.035,.28,h,.119,stone);
    detail(side*(w+.03),h-.21,d*.5,.138,.18,d+.48,stone);
  }
  box.wall([[w,0,d],[-w,0,d],[-w,h,d],[w,h,d]],style,tint);
  box(0,h,d/2,width+.82,.23,d+.82,timber);
  const A=[-r,h,-.43],B=[r,h,-.43],C=[r,h,d+.43],D=[-r,h,d+.43];
  const L=[-w*.61,h+rise,d/2],R=[w*.61,h+rise,d/2];
  const tile=[.32+style*.024,.116,.061];
  box.surface([A,B,R,L],tile,4);
  box.surface([C,D,L,R],tile,4);
  box.surface([B,C,R,R],tile,4);
  box.surface([D,A,L,L],tile,4);
  box(-w*.43,h+rise,5,.71,2.25,.75,stone);
  box(-w*.43,h+rise+1.14,5,.92,.2,.96,timber);
  if(levels>3)box(w*.58,h+rise-.11,4,.48,1.85,.51,stone);
  detail(0,h-.13,-.45,width+.83,.13,.14,iron);
  for(const side of [-1,1])detail(side*(w-.09),h/2,-.078,.106,h,.11,timber);
  if(style===0){
    for(const x of [-.316,0,.316]){
      const a=width*x-width*.136,b=width*x+width*.136;
      detail.surface([[a,baseH*.326,0],[b,baseH*.326,0],[b,baseH*.25,-1.48],[a,baseH*.25,-1.48]],stone,6);
      detail((a+b)/2,baseH*.25-.09,-1.48,b-a,.19,.06,stone,6);
    }
  }else if(style===1||style===3){
    const y=baseH*.396;
    for(const side of [-1,1]){
      const x=side*w*.48,len=width*.426;
      detail(x,y,-.44,len,.15,1.02,stone);
      detail(x,y+.91,-.88,len,.06,.06,iron);
      detail(x,y+.21,-.88,len,.045,.045,iron);
      for(let k=0;k<=12;k++){
        const u=x+len*(k/12-.5);
        detail.surface([[u-.022,y+.08,-.88],[u+.022,y+.08,-.88],[u+.022,y+.92,-.88],[u-.022,y+.92,-.88]],iron);
      }
      for(const end of [-1,1])detail(x+end*len*.5,y+.91,-.44,.052,.06,.88,iron);
    }
  }else{
    for(let i=0;i<4;i++)detail((i-1.5)*width*.24,baseH*.411,-.14,width*.16,.1,.32,stone);
  }
}

// One batched mesh per street. The lens position also drives the road lighting.
export function streetLight(box,lights){
  const steel=[.287,.315,.339],housing=[.113,.139,.159];
  box(0,.035,0,.45,.094,.45,[.38,.36,.319]);
  box(0,.092,0,.34,.038,.34,housing);
  for(const x of [-.132,.132])for(const z of [-.132,.132])box(x,.128,z,.036,.042,.036,steel);
  function ring(y,z,r,angle=0){
    return Array.from({length:12},(_,i)=>{
      const t=i*Math.PI/6,v=r*Math.sin(t);
      return [r*Math.cos(t),y+v*Math.sin(angle),z+v*Math.cos(angle)];
    });
  }
  let base=ring(.1,0,.124);
  function extend(top,color=steel){
    for(let i=0;i<base.length;i++){
      const j=(i+1)%base.length;
      box.surface([base[i],base[j],top[j],top[i]],color,10);
    }
    base=top;
  }
  extend(ring(.55,0,.117),housing);
  extend(ring(.64,0,.088),housing);
  extend(ring(5.88,0,.059));
  for(let i=1;i<=6;i++){
    const a=i*Math.PI/12;
    extend(ring(5.88+.96*Math.sin(a),.96*(Math.cos(a)-1),.059-.004*i,a));
  }
  extend(ring(6.84,-1.86,.035,Math.PI/2));
  extend(ring(6.84,-1.87,.061,Math.PI/2),housing);
  extend(ring(6.84,-2.03,.061,Math.PI/2),housing);
  // Slim cast-aluminium head. Rounded perimeter, bevel and recessed diffuser.
  const shell=(y,w,d)=>Array.from({length:16},(_,i)=>{
    const t=i*Math.PI/8;
    const curve=x=>Math.sign(x)*Math.pow(Math.abs(x),.65);
    return [w*curve(Math.cos(t)),y,-2.4+d*curve(Math.sin(t))];
  });
  base=shell(6.758,.195,.453);
  extend(shell(6.794,.223,.487),housing);
  extend(shell(6.844,.219,.48),steel);
  extend(shell(6.919,.135,.335),housing);
  extend(shell(6.931,0,0),housing);
  base=shell(6.758,.195,.453);
  extend(shell(6.755,.156,.392),iron);
  box(0,6.754,-2.4,.26,.025,.64,[.71,.75,.76],3);
  box(0,6.756,-2.4,.28,.038,.023,housing);
  lights?.push(box.point(0,6.74,-2.4));
}

// Keep a fixed-size light budget. Fade distant pools out before dropping them.
export function streetLighting(uniforms){
  const lights=[],lanterns=new Set(),slots=new Float32Array(8*3),distances=new Float32Array(8);
  uniforms.streetCenters={value:slots};
  uniforms.streetCount={value:0};
  return {lights,lanterns,update(p){
    let count=0;
    const pass=!!(uniforms.springDrive?.value>.5);
    if(pass||uniforms.dusk?.value>.42){
      for(const light of (pass?lanterns:lights)){
        const r=(p.x-light.x)**2+(p.z-light.z)**2;
        if(r>72*72)continue;
        let i=count;
        while(i>0&&r<distances[i-1])i--;
        if(i>=8)continue;
        if(i<count){
          distances.copyWithin(i+1,i,count);
          slots.copyWithin(3*i+3,3*i,3*count);
        }
        distances[i]=r;
        slots[3*i]=light.x;slots[3*i+1]=light.y;slots[3*i+2]=light.z;
        count=Math.min(8,count+1);
      }
    }
    uniforms.streetCount.value=count;
  }};
}

// Open cast iron end frames and slightly reclined, individually spaced oak boards.
export function bench(box){
  const metal=[.084,.093,.087];
  for(const x of [-.717,.717]){
    for(const z of [-.184,.184]){
      box(x,.017,z,.124,.056,.134,metal);
      box(x,.212,z,.056,.407,.062,metal);
      box(x,.547,z,.042,.263,.046,metal);
    }
    box(x,.398,0,.075,.066,.507,metal);
    box(x,.676,.012,.068,.045,.457,metal);
    box(x,.717,.25,.056,.524,.047,metal);
  }
  box(0,.34,.145,1.45,.054,.047,metal);
  for(let i=0;i<5;i++){
    const oak=i%2?[.52,.238,.079]:[.628,.32,.121];
    box(0,.452,-.204+i*.102,1.84,.042,.091,oak,7);
    if(i<4)box(0,.548+i*.114,.207+i*.009,1.84,.098,.04,oak,7);
  }
}

export function verge(box,seed){
  // Rounded glazed earthenware with a rolled lip and a recessed bed of soil.
  const size=.87+.05*(seed%4),clay=[[.56,.209,.089],[.294,.409,.366],[.69,.512,.316]][seed%3];
  const point=(i,r,y)=>[r*size*Math.cos(i*Math.PI/12),y*size,r*size*Math.sin(i*Math.PI/12)];
  const profile=[[.201,-.065],[.201,.06],[.308,.176],[.37,.318],[.365,.402],
    [.333,.48],[.367,.497],[.367,.536],[.31,.548],[.302,.483]];
  for(let i=0;i<24;i++){
    for(let j=0;j<profile.length-1;j++){
      const lo=profile[j],hi=profile[j+1];
      const color=clay.map(v=>v*[.43,.78,1,1,.94,.67,1.04,1.13,.55][j]);
      box.surface([point(i,...lo),point(i+1,...lo),point(i+1,...hi),point(i,...hi)],color,8);
    }
    box.surface([point(i,.303,.483),point(i+1,.303,.483),[0,.483*size,0],[0,.483*size,0]],[.075,.042,.025]);
  }
  // Three intersecting flower sprays share one cutout atlas.
  for(let j=0;j<3;j++){
    const angle=seed*.72+j*Math.PI/3;
    const pos=(x,y)=>[size*x*Math.cos(angle),size*y,size*x*Math.sin(angle)];
    const w=.518-j*.021,h=1.185+j*.021;
    box.wall([pos(-w,.347),pos(w,.347),pos(w,h),pos(-w,h)],seed%4,[1,1,1],9);
  }
}

// Carry metres along and across the sidewalk so the masonry follows each bend.
export function paving(batch,side,start,end,width,A,B){
  const i=batch.pos.length/3;
  batch.vertex(A(0),5,start,[0,width,0]);
  batch.vertex(B(0),5,end,[0,width,0]);
  batch.vertex(B(width),5,end,[width,width,0]);
  batch.vertex(A(width),5,start,[width,width,0]);
  batch.quad(i,i+1,i+2,i+3,side>0);
}

export function architectureMaterial(T,uniforms){
  return new T.Material({uniforms,side:T.DoubleSide,
    vertexShader:`
      attribute vec3 tone;
      varying vec3 P,N,pigment;
      varying vec2 detail;
      void main(){
        P=position;N=normal;pigment=tone;detail=uv;
        gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
      }`,
    fragmentShader:T.light+`
      uniform sampler2D riviera,blooms;
      uniform samplerCube windowProbe;
      // Reproject the car's existing reflection capture onto the opposite frontage.
      // Never sample the capture while rendering its own faces.
      vec3 shopGlass(vec3 behind,vec3 normal,vec3 world){
        if(passId>1.5)return behind;
        vec3 eye=normalize(eyePos-world);
        vec3 ray=reflect(-eye,normal);
        float incidence=abs(dot(eye,normal));
        float edge=pow(1.-incidence,4.);
        vec3 origin=playerPos+vec3(0.,1.224,0.);
        float travel=min(43.,18./max(.22,incidence));
        vec3 projected=normalize(world-origin+ray*travel);
        vec3 direction=mix(projected,ray,smoothstep(.18,.63,ray.y));
        vec3 street=textureLod(windowProbe,direction,.64+edge*.53).rgb;
        float reflectance=.25+.52*edge;
        vec3 glass=mix(behind,street*vec3(.89,.967,1.04),reflectance);
        return glass+keyLight*.48*pow(max(dot(ray,sun),0.),128.);
      }
      varying vec3 P,N,pigment;
      varying vec2 detail;
      void main(){

        vec3 n=normalize(N);
        vec3 paint=pigment,emission=vec3(0.);
        float kind=detail.x;
        if(kind>=18. && kind<20.){
          vec2 panel=vec2(fract(kind)*2.,detail.y*2.-1.);
          vec2 local=panel*2.-1.;
          vec3 eye=normalize(eyePos-P);
          if(kind<19.){
            // Diffuse paper around a central source, darkened at the wooden rim.
            float radial=exp(-1.72*dot(local,local));
            float fiber=hash21(floor(panel*vec2(119.,199.)));
            float border=smoothstep(.76,1.,max(abs(local.x),abs(local.y)));
            emission=mix(vec3(.47,.188,.058),vec3(1.51,.93,.47),radial);
            emission*= (.93+fiber*.12)*(1.-.55*border)*(.79+.21*abs(dot(n,eye)));
            paint*=.12;
          }else{
            // Window-local coordinates stay fixed to the building as the camera moves.
            vec3 tangent=normalize(vec3(-n.z,0.,n.x));
            vec2 offset=vec2(dot(eye,tangent),eye.y)/max(.28,abs(dot(eye,n)));
            vec2 interior=panel-offset*.18;
            float seed=pigment.r;
            float shade=smoothstep(.02,.26,panel.y)*(1.-smoothstep(.76,1.,panel.y));
            float folding=.94+.06*cos(interior.x*64.+seed*6.);
            float curtain=1.-smoothstep(.14,.18,abs(interior.x-.36-seed*.34));
            float lamp=exp(-6.*dot(interior-vec2(.5,.68),interior-vec2(.5,.68)));
            vec3 glow=mix(vec3(.43,.171,.047),vec3(.88,.514,.211),seed);
            glow*=mix(.052,.87,smoothstep(.21,.56,seed))*(.29+.37*shade+.54*lamp);
            glow*=mix(folding,.52,curtain*.69);

            paint=vec3(.044,.034,.028);
            emission=shopGlass(glow+vec3(.018,.023,.03),n,P);
          }
        }else if(kind==16. || kind==17.){
          vec2 uv=vec2(dot(P.xz,normalize(vec2(n.z,-n.x)+.00001)),P.y);
          if(kind==17.)uv=uv.yx;
          float plank=uv.x*6.;
          float seed=hash21(vec2(floor(plank),floor(uv.y*.2)));
          float grain=sin(uv.x*286.+2.3*sin(uv.y*2.+seed*5.)+sin(uv.x*73.));
          float joint=1.-smoothstep(.013,.053,abs(fract(plank)-.5));
          paint*=.72+.37*seed+.08*grain*(1.-smoothstep(.006,.04,fwidth(uv.x)));
          paint*=1.-.48*joint*(1.-smoothstep(.15,.6,fwidth(plank)));
        }else if(kind==15.){
          float seam=sin(P.y*117.);
          float rib=1.+.085*seam*(1.-smoothstep(.012,.05,fwidth(P.y)));
          emission=pigment*rib*(.64+.62*abs(dot(normalize(eyePos-P),n)));
          paint*=.16;
        }else if(kind==14.){
          vec2 uv=vec2(P.x+P.z,P.y);
          paint*=.91+.12*hash21(floor(uv*74.))+.04*sin(uv.y*4.+sin(uv.x*3.));
        }else if(kind==12.){
          vec2 axis=normalize(n.xz+vec2(.0001));
          vec2 uv=vec2(dot(P.xz,vec2(-axis.y,axis.x)),P.y)*vec2(4.6,7.);
          float relief=1.-smoothstep(.13,.6,fwidth(uv.x));
          float arc=6.283*uv.x;
          float lip=smoothstep(.76,.98,fract(uv.y));
          vec3 tangent=vec3(-axis.y,0.,axis.x);
          n=normalize(n+relief*(.32*sin(arc)*tangent+.09*lip*vec3(0.,1.,0.)));
          paint*=.83+relief*(.22*cos(arc)-.27*lip+.085*hash21(floor(uv)));
        }else if(kind==13.){
          vec3 ray=reflect(normalize(P-eyePos),n);
          float sky=smoothstep(-.12,.58,ray.y);
          float curtain=hash21(floor(P.xz*.52));
          paint*=.44;
          emission=mix(vec3(.041,.058,.062),vec3(.31,.38,.43),sky)*(1.-dusk) +vec3(.16,.102,.053)*curtain
            +vec3(.78,.396,.123)*max(dusk,.23+.74*step(.45,curtain))*(.18+.74*hash21(floor(P.xz/5.)));
          emission=shopGlass(emission*.72,n,P);
        }else if(kind>=11.){
          vec3 glass=texture2D(riviera,detail-vec2(11.,0.)).rgb;
          vec3 viewDir=normalize(eyePos-P);
          vec3 ray=reflect(-viewDir,n);
          float grazing=pow(1.-abs(dot(n,viewDir)),4.);
          float sky=smoothstep(-.12,.32,ray.y+.06*sin(ray.x*17.));
          vec3 reflection=mix(vec3(.085,.105,.12),vec3(.38,.49,.61),sky);
          paint*=glass*glass*.81;
          emission=reflection*(.08+.44*grazing)*(.95-.64*dusk);
          emission+=vec3(1.,.64,.31)*dusk*smoothstep(.27,.63,glass.r-glass.b)*glass.r;
        }else if(kind==10.){
          float shine=pow(max(0.,dot(reflect(-sun,n),normalize(eyePos-P))),24.);
          emission=keyLight*.34*shine+bounce*.085*(1.-abs(dot(n,normalize(eyePos-P))));
        }else if(kind>=9.){
          vec4 leaf=texture2D(blooms,detail-vec2(9.,0.));
          if(leaf.a<.42)discard;
          paint=leaf.rgb*leaf.rgb;
          n=vec3(0.,1.,0.);
        }else if(kind==7.){
          float across=abs(n.y)>.5?dot(P.xz,vec2(.773,.635)):P.y;
          float fiber=sin(301.*across+.73*sin(21.*across+P.x));
          paint*=1.+.105*fiber*(1.-smoothstep(.003,.023,fwidth(across)));
        }else if(kind==8.){
          paint*=.935+.065*hash21(floor(vec2(P.x+P.z,P.y)*124.));
          emission=keyLight*.22*pow(max(0.,dot(reflect(-sun,n),normalize(eyePos-P))),32.);
        }else if(kind>=2. && kind<3.){
          vec3 albedo=texture2D(riviera,detail-vec2(2.,0.)).rgb;
          paint*=albedo*albedo;
          float local=fract(detail.y*2.);
          paint*=.66+.34*smoothstep(0.,.15,min(local,1.-local));
          float windowLight=smoothstep(.28,.62,albedo.r-albedo.b)*smoothstep(.55,.9,albedo.r);
          emission=windowLight*dusk*vec3(.83,.41,.12);
        }else if(kind==3.){
          emission=vec3(1.,.82,.57)*3.2*smoothstep(.42,.82,dusk);
        }else if(kind==4.){
          vec2 roof=vec2(dot(P.xz,normalize(vec2(n.z,-n.x))),P.y)*vec2(5.,7.);
          paint*=.79+.14*sin(6.283*roof.x)+.2*fract(roof.y);
        }else if(kind==5.){
          // Two-by-one fired bricks set at 45 degrees to the street.
          float x=pigment.x,along=detail.y;
          vec2 p=vec2(along,x);
          vec2 grid=vec2(along+x,along-x)*(.707107/.14);
          vec2 cell=floor(grid);
          float course=mod(cell.x+cell.y,4.);
          vec2 axis=course<2.?vec2(1.,0.):vec2(0.,1.);
          vec2 origin=cell-axis*mod(course,2.);
          vec2 edge=(1.+axis)*.5-abs(grid-origin-(1.+axis)*.5);
          float filterSize=max(.001,max(fwidth(grid.x),fwidth(grid.y)));
          float blend=smoothstep(.24,1.1,filterSize);
          float joint=1.-smoothstep(.0,.045+filterSize*.52,min(edge.x,edge.y));
          float tint=hash21(origin);
          vec3 brick=mix(vec3(.305,.103,.064),vec3(.605,.304,.179),tint);
          brick=mix(brick,vec3(.374,.205,.153),step(.84,tint)*.65);
          paint=mix(brick,vec3(.20,.135,.107),joint);
          paint=mix(paint,vec3(.425,.202,.125),blend);
          // A single row of pale granite kerbstones follows the gutter.
          float kerb=1.-smoothstep(.26,.26+max(.002,fwidth(x)),x);
          float seam=abs(fract(along/1.2+.5)-.5);
          float split=1.-smoothstep(.0,.014+fwidth(along),seam);
          vec3 granite=vec3(.56,.541,.505)*(.87+.13*hash21(vec2(floor(along/1.2),3.)));
          paint=mix(paint,granite*(1.-.37*split*(1.-blend)),kerb);
          paint*=.97+.06*hash21(floor(p*82.))*(1.-blend);
          paint*=.68+.32*smoothstep(0.,1.35,pigment.y-x);
        }else if(kind==6.){
          vec2 axis=vec2(n.z,-n.x);
          float band=dot(P.xz,axis/max(length(axis),.001))*2.4;
          float stripe=mix(step(.5,fract(band)),.5,smoothstep(.18,.52,fwidth(band)));
          paint=mix(vec3(.42,.255,.132),vec3(.84,.74,.57),stripe);
        }
        float direct=max(dot(n,sun),0.);
        if(direct>0.)direct*=surfaceLight(P,n);
        vec3 light=bounce*(1.04+.18*n.y)+keyLight*direct;
        if(kind==5.){
          light+=streetPool(P);
          if(springDrive>.5){
            float x=pigment.x;
            vec2 cell=vec2(detail.y/.94,x/.47);
            cell.x+=.5*mod(floor(cell.y),2.);
            vec2 edge=abs(fract(cell)-.5);
            float blur=max(fwidth(detail.y)/.94,fwidth(x)/.47);
            float joint=smoothstep(.477-.22*blur,.5,max(edge.x,edge.y))*(1.-smoothstep(.16,.48,blur));
            float tone=hash21(floor(cell));
            float grit=hash21(floor(P.xz*80.))-.5;
            float weather=sin(detail.y*1.2+x)*sin(x*2.12+detail.y*.57);
            paint=vec3(.285,.284,.27)*(.91+.16*tone+.075*weather+.12*grit);
            paint*=1.-.36*joint;
            paint*=1.-.52*smoothstep(2.88,4.46,x);
            if(x<.33)paint*=.73;
            if(x>.33&&x<.46){
              float grate=step(.55,fract(detail.y*18.));
              paint=vec3(.055,.057,.058)*(.55+mix(grate,.5,smoothstep(.2,.75,fwidth(detail.y)*18.)));
            }
            vec3 view=normalize(eyePos-P);
            for(int i=0;i<8;i++){
              if(i>=streetCount)break;
              vec3 delta=streetCenters[i]-P;
              float dist=dot(delta.xz,delta.xz);
              float gloss=pow(max(0.,dot(reflect(-normalize(delta),n),view)),30.);
              emission+=vec3(1.,.49,.185)*(.195+.68*gloss)/(1.+.69*dist);
            }
          }
        }
        if(springDrive>.5 && (kind==12.||kind==13.||(kind>=19.&&kind<20.)||kind==7.||kind==16.||kind==17.)){
          vec3 view=normalize(eyePos-P);
          float edge=pow(1.-abs(dot(view,n)),3.);
          float gloss=kind>=19.?.63:kind==13.?1.:kind==12.?.48:.22;
          vec3 ray=reflect(-view,n);
          float sky=smoothstep(.02,.55,ray.y);
          if(kind!=13.&&kind<19.)emission+=gloss*(.12+.65*edge)*mix(vec3(.105,.079,.069),vec3(.54,.63,.78),sky);
          emission+=gloss*keyLight*pow(max(0.,dot(ray,sun)),48.)*.64;
          for(int i=0;i<8;i++){
            if(i>=streetCount)break;
            vec3 delta=streetCenters[i]-P;
            float shine=pow(max(0.,dot(ray,normalize(delta))),(kind==13.||kind>=19.)?105.:32.);
            emission+=vec3(1.,.57,.224)*gloss*shine/(1.+.045*dot(delta,delta));
          }
        }
        gl_FragColor=vec4(aerial(paint*light+emission,P),1.);
      }`});
}

// Cedar street furniture. Both lamp scales use the same framed paper panels.
function andon(box,tall){
  const wood=[.126,.059,.031],metal=[.062,.071,.073],granite=[.32,.31,.289];
  const y=tall?3.65:.81,w=tall?.56:.37,h=tall?.84:.49;
  box(0,.12,0,w,.26,w,granite,14);
  box(0,y*.5,0,.18,y,.18,wood,16);
  box(0,.37,0,.25,.34,.25,metal);
  for(const sign of [-1,1]){
    box(0,y+sign*h/2,0,w+.082,.076,w+.082,wood);
    for(const z of [-1,1])box(sign*w*.47,y,z*w*.47,.048,h,.048,wood);
  }
  const radius=w*.5-.026,half=h*.5-.022;
  for(const sign of [-1,1]){
    const a=sign*radius,b=y-half,t=y+half;
    box.wall([[-a,b,a],[a,b,a],[a,t,a],[-a,t,a]],0,wood,18);
    box.wall([[a,b,a],[a,b,-a],[a,t,-a],[a,t,a]],0,wood,18);
    box(0,y+sign*(half+.074),0,w+.028,.029,w+.028,[.34,.199,.082]);
  }
  if(tall){
    for(const level of [.63,y-half-.39,y-half-.17])
      box(0,level,0,.208,.054,.208,metal);
    box(0,y-half-.13,0,w*.68,.082,w*.68,wood);
  }
  for(const f of [-.28,.28])box(0,y+h*f,0,w,.027,w,wood);
  for(const side of [-1,1]){
    box(side*w*.48,y,0,.024,h,.024,wood);
    box(0,y,side*w*.48,.024,h,.024,wood);
  }
  const r=w*.84,top=y+h*.5+.084;
  box(0,top,0,r*2,.076,r*2,metal);
  const roof=[[-r,-r],[r,-r],[r,r],[-r,r]];
  for(let j=0;j<4;j++){
    const [a,b]=roof[j],[c,d]=roof[(j+1)%4];
    box.surface([[a,top,b],[c,top,d],[c*.16,top+r*.63,d*.16],[a*.16,top+r*.63,b*.16]],metal,12);
  }
  box(0,top+r*.65,0,.15,.09,.15,metal);
  box(0,top+r*.65+.073,0,.078,.079,.078,[.258,.146,.063]);
  return box.point(0,y,0);
}

// A bamboo-framed nodate parasol beside the tea-house seat.
function parasol(box,id){
  const bamboo=[.324,.182,.074],ink=[.065,.038,.027];
  const silk=id%3?[.59,.053,.038]:[.68,.373,.185];
  box(0,.105,0,.43,.21,.43,iron);
  box(0,1.42,0,.068,2.78,.068,bamboo);
  const at=(i,r,h)=>[Math.cos(i*Math.PI/12)*r,h,Math.sin(i*Math.PI/12)*r];
  for(let i=0;i<24;i++){
    const panel=(r,h,R,H,color)=>box.surface([at(i,r,h),at(i+1,r,h),at(i+1,R,H),at(i,R,H)],color);
    panel(.06,2.79,.91,2.49,silk);
    panel(.91,2.49,1.26,2.285,silk);
    panel(1.26,2.285,1.29,2.267,ink);
    box.surface([at(i-.036,.045,2.76),at(i+.036,.045,2.76),at(i+.036,1.27,2.258),at(i-.036,1.27,2.258)],bamboo);
    if(i%2===0)box.surface([at(i-.055,.03,2.05),at(i+.055,.03,2.05),at(i+.055,.815,2.49),at(i-.055,.815,2.49)],bamboo);
  }
  box(0,2.804,0,.14,.146,.14,ink);
}

function teaBench(box,id){
  const cedar=[.31,.137,.057],frame=[.092,.047,.028];
  for(const x of [-.92,.92]){
    for(const z of [-.22,.22])box(x,.225,z,.115,.45,.115,frame,7);
    box(x,.365,0,.155,.098,.67,frame);
  }
  box(0,.23,0,1.95,.096,.088,cedar,7);
  for(let j=-2;j<=2;j++)box(0,.461,j*.131,2.37,.091,.123,cedar,7);
  const fabric=id%4?[.435,.037,.026]:[.047,.102,.158];
  for(const x of [-.56,.56])box(x,.528,0,1.065,.055,.61,fabric);
  box(0,.396,-.323,2.18,.21,.025,fabric);
}

// Street-facing machiya. The main silhouette stays in the distant batch.
function machiya(box,id,width,trim){
  const style=(id*7+Math.floor(id/3))%5;
  const gable=style===1||style===4, warehouse=style===1;
  const w=width/2,h=5.76+(id%4)*.32+(style===2?2.65:0);
  const plaster=[[.73,.66,.53],[.54,.51,.45],[.84,.79,.67],[.41,.34,.27]][id%4];
  const cedar=style===3?[.32,.164,.071]:[.17,.085,.043],dark=[.068,.039,.028];
  const tile=style===4?[.182,.197,.21]:[.105,.122,.139];
  const zinc=[.155,.161,.164],siding=style===3||style===4;
  const wall=siding?cedar:plaster,finish=siding?16:14;
  box(0,-1,4.5,width+.12,2.54,9.12,[.29,.276,.25]);
  box(0,h/2,4.5,width,h,9,wall,finish);
  box(0,1.66,0,width,2.84,.15,cedar,16);
  const floors=h>8?[1.74,4.48,h-1.45]:[1.74,h-1.45];
  const r=w+.68,peak=h+(gable?w*.47:1.93+(id%3)*.29);
  if(gable){
    for(const z of [0,9]){
      box.surface([[-w,h,z],[w,h,z],[0,peak-.08,z],[0,peak-.08,z]],wall,finish);
      box(0,h+.12,z,width,.19,.18,dark);
      box(0,h+(peak-h)*.45,z,.16,(peak-h)*.9,.19,cedar);
    }
    box(0,peak,4.5,.32,.31,11.65,tile);
    for(const side of [-1,1]){
      box.surface([[0,peak,-1.15],[side*r,h,-1.15],[side*r,h,10.15],[0,peak,10.15]],tile,12);
      box.surface([[0,peak,-1.16],[side*r,h,-1.16],[side*r,h-.22,-1.16],[0,peak-.22,-1.16]],dark);
      for(let j=1;j<=4;j++) {
        const t=j/5;
        box(side*w*t,h+(peak-h)*(1-t)*.43,0,.103,(peak-h)*(1-t)*.86,.13,cedar);
      }
    }
  }
  for(const side of [-1,1]){
    const z=4.5+side*5.65;
    if(!gable){
    box.surface([[-r,h,z],[r,h,z],[w-.65,peak,4.5],[-w+.65,peak,4.5]],tile,12);
    box.surface([[side*r,h,-1.15],[side*r,h,10.15],[side*(w-.65),peak,4.5],[side*(w-.65),peak,4.5]],tile,12);
    box(0,h-.08,z,2*r,.2,.18,dark);
    }
    box(side*r,h-.08,4.5,.18,.2,11.3,dark);
    box(side*w,h*.5,4.5,.16,h,.19,cedar);
    // Gutters, downpipes, lower weatherboards and narrow alley windows.
    trim(side*(w-.22),h*.5,-.245,.092,h,.093,zinc);
    trim(side*(w-.22),h-.29,-.65,.106,.105,1.1,zinc);
    for(let y=.4;y<h;y+=1.65)trim(side*(w-.22),y,-.245,.151,.048,.13,iron);
    box(side*w,1.52,4.5,.105,2.65,9,cedar,17);
    for(const y of floors){
      if(warehouse||style===3){
        for(const z of [1.75,6.65]){
          box(side*(w+.085),y,z,.116,1.17,1.56,dark);
          box(side*(w+.16),y,z,.069,.99,1.37,iron,13);
          box(side*(w+.23),y+.66,z,.67,.115,1.95,tile);
          for(let j=-3;j<=3;j++)trim(side*(w+.205),y,z+j*.176,.075,1.05,.044,cedar);
        }
        continue;
      }
      box(side*(w+.18),y+.86,4.5,.86,.105,7.53,tile);
      box(side*(w+.18),y-.83,4.5,.44,.125,7.43,cedar);
      for(let m=0;m<9;m++)trim(side*(w+.21),y+.72,1.15+m*.83,.57,.14,.114,timber);
      box(side*w,y,4.5,.08,1.5,6.9,dark);
      for(let j=0;j<4;j++){
        const z=1.96+j*1.69;
        box(side*(w+.055),y,z,.04,1.32,1.51,[.135,.139,.125],13);
        for(let k=-2;k<=2;k++)trim(side*(w+.11),y,z+k*.29,.095,1.36,.046,cedar,7);
        for(const v of [-.52,.32])trim(side*(w+.127),y+v,z,.081,.046,1.56,cedar);
        box(side*(w+.1),y,z-.833,.2,1.65,.14,dark);
        if((id+j)%3===0)trim(side*(w+.19),y,z+.34,.1,1.4,.71,timber,7);
      }
    }
    for(const y of [.54,3.1,h-.32])box(side*w,y,4.5,.18,.17,9.2,dark);
  }
  if(id%3!==1){
    box(0,h-2.49,-.47,width+.28,.18,1.27,dark);
    box(0,h-1.71,-1.036,width+.21,.09,.12,timber);
    for(let j=-w;j<w;j+=.235)trim(j,h-2.08,-1.036,.048,.74,.069,cedar);
  }
  if(!gable)box(0,peak,4.5,2*w-.96,.26,.3,tile);
  box(0,h-.15,4.5,2*r,.14,11.3,dark);
  box.surface([[-w-.5,2.94,-1.43],[w+.5,2.94,-1.43],[w+.5,3.46,.03],[-w-.5,3.46,.03]],tile,12);
  box(0,2.89,-1.4,width+1,.14,.16,dark);
  // Projecting framed light boxes with geometric shop crests.
  const accent=[[1.36,.23,.09],[1.42,.78,.28],[.28,.78,.81],[1.32,.41,.24]][id%4];
  if(!warehouse&&style!==3){
  const signX=(id%2?1:-1)*(w-.59);
  for(const y of [3.91,5.47])box(signX,y,-.96,.105,.09,1.99,dark);
  box(signX,4.68,-1.53,.28,1.66,.76,dark);
  box(signX,4.68,-1.53,.303,1.51,.64,accent,15);
  // Symmetric kanji remain readable on either side of the projecting sign.
  const glyphs={
    山:[[0,0,.036,.36],[-.16,-.04,.038,.28],[.16,-.04,.038,.28],[0,-.155,.35,.035]],
    川:[[-.14,0,.04,.36],[0,.02,.034,.28],[.14,0,.04,.36]],
    田:[[0,0,.034,.34],[-.153,0,.036,.35],[.153,0,.036,.35],[0,.154,.33,.035],[0,0,.33,.035],[0,-.154,.33,.035]],
    井:[[-.087,0,.038,.37],[.087,0,.038,.37],[0,.077,.38,.038],[0,-.077,.38,.038]],
    中:[[0,0,.036,.4],[-.158,.03,.035,.22],[.158,.03,.035,.22],[0,.13,.33,.035],[0,-.07,.33,.035]]
  };
  const name=['山田','中川','井上','田中','山川','中山'][id%6];
  glyphs.上=[[0,.01,.038,.35],[.085,.055,.18,.036],[0,-.16,.38,.036]];
  for(let j=0;j<2;j++)for(const [z,y,w,h] of glyphs[name[j]])
    trim(signX,4.99-j*.62+y,-1.53+z,.324,h,w,dark);
  }
  for(let j=-1;j<=1;j++){
    trim(j*width*.31,2.815,-.94,.34,.08,.26,dark);
    trim(j*width*.31,2.767,-.94,.216,.028,.152,[1.08,.56,.218],15);
  }
  // Deep shop threshold, timber columns and stone footings.
  box(0,.079,-.66,width,.154,1.42,[.39,.364,.32]);
  for(const x of [-w+.2,w-.2]){
    box(x,1.55,-1.14,.155,2.68,.155,cedar,7);
    box(x,.235,-1.14,.256,.294,.256,stone);
    trim(x,2.67,-.68,.163,.167,1.13,dark);
  }
  if(id%3===0){
    const x=-w+.94;
    trim(x,.62,-.48,.94,.76,.49,[.56,.545,.49]);
    for(let j=0;j<10;j++)trim(x,.35+j*.057,-.733,.78,.026,.033,zinc);
    trim(x,.998,-.47,1.05,.062,.57,zinc);
  }
  const bays=id%2?4:5, span=width/bays;
  for(let i=0;i<bays;i++){
    const x=-w+(i+.5)*span;
    box(x-span/2,h*.5,-.115,.17,h,.2,dark);
    const door=i===id%bays;
    for(const y of floors){
      const height=y<2?(door?2.48:1.83):1.68;
      const left=x-span/2+.096,right=x+span/2-.096,low=y-height/2,high=y+height/2;
      const seed=((id*31+i*17+Math.floor(y*11))%23)/23;
      box.wall([[left,low,-.088],[right,low,-.088],[right,high,-.088],[left,high,-.088]],0,[seed,.12,.14],19);
      for(const edge of [left,right])box(edge,y,-.164,.071,height,.168,timber,7);
      trim(x,y,-.194,.071,height,.096,dark);
      if(y<2&&!door){
        trim(x,low+.12,-.22,span-.17,.23,.21,cedar,17);
        trim(x,low+.248,-.267,span-.13,.046,.33,timber);
      }
      for(const sign of [-1,1])box(x,y+sign*height/2,-.18,span-.08,.105,.16,cedar);
      const divisions=door?10:style===1?4:style===3?6:8;
      for(let j=1;j<divisions;j++)if(j!==divisions/2)
        trim(x+(j/divisions-.5)*(span-.18),y,-.17,.036,height,.06,cedar);
      trim(x,y+.32,-.188,span-.16,.05,.058,dark);
    }
    if(door){
      box(x,.12,-.49,span,.24,.92,stone);
      const cloth=[[.035,.075,.133],[.31,.067,.051],[.17,.245,.18]][id%3];
      for(let j=-1;j<=1;j++)trim(x+j*span*.29,2.36,-.49,span*.276,.76,.036,cloth);
    }
  }
  box(w,h*.5,-.115,.17,h,.2,dark);
  for(let x=-w;x<w;x+=.52)trim(x,h-.27,-.49,.095,.14,1.11,cedar);
}

export function buildTerraces(T,uniforms,sites,japan=false,lighting=streetLighting(uniforms)){
  const localLights=[];
  const root=new T.Group(),plots=[],blocks=[],material=architectureMaterial(T,uniforms);
  for(const [a,b] of sites){
    const builder=new T.Builder(),details=new Map();
    for(const side of [-1,1]){
      let id=Math.floor(a/7)+(side>0?5:0);
      // Follow the road grade and camber instead of floating horizontal slabs.
      const slab=(d,l)=>T.point(d,side*l,.19+.032*(l-4.6));
      for(let d=a+2;d<b-2;d+=2){
        const end=Math.min(b-2,d+2);
        paving(builder,side,d-a,end-a,5.28,x=>slab(d,4.72+x),x=>slab(end,4.72+x));
      }
      for(let start=a+10;start<b-20;id++){
        const width=10+id%5,d=start+width*.5;
        start+=width+5;
        if(id%6===0 || Math.abs(d-8000)<13)continue;
        const angle=T.heading(d)+side*Math.PI/2;
        const section=a+Math.floor((d-a)/70)*70;
        if(!details.has(section))details.set(section,new T.Builder());
        const at=(l,batch=details.get(section))=>frontage(batch,slab(d,l),angle);
        if(japan)machiya(at(9,builder),id,width,at(9));
        else terrace(at(9,builder),id,width,2+id%3,at(9));
        plots.push({d,l:side*9,width,depth:9});
        if(japan){
          const furniture=(offset,l,batch=builder)=>frontage(batch,slab(d+offset,l),T.heading(d+offset)+side*Math.PI/2);
          const light=andon(furniture(-3.52-.27*(id%4),5.71),true);
          localLights.push(light);
          lighting.lanterns.add(light);
          if(id%3!==1)andon(furniture(3.68,7.21),false);
          if(id%4===0)parasol(furniture(-1.47,6.42),id);
          if(id%2===0)teaBench(at(6.31,builder),id);
          if(id%3===1){
            verge(furniture(2.28,6.1,details.get(section)),id);
            continue;
          }
          // Raised timber planting trough with bands at the ends.
          const trough=furniture(2.42,5.8);
          trough(0,.235,0,1.58,.45,.55,timber,7);
          trough(0,.475,0,1.62,.063,.6,iron);
          for(const x of [-.68,.68])trough(x,.24,0,.055,.49,.566,iron);
          const plants=furniture(2.42,5.8,details.get(section));
          for(let j=-1;j<=1;j++){
            const x=j*.498;
            for(const sign of [-1,1]){
              const leaf=(u,y)=>[x+u,y,u*sign*.58];
              plants.wall([leaf(-.39,.48),leaf(.39,.48),leaf(.39,1.11),leaf(-.39,1.11)],id%4,[1,1,1],9);
            }
          }
        }else{
          if(id%2)streetLight(at(5.87),lighting.lights);
          else bench(at(6.75));
          if(id%3!==0)verge(frontage(details.get(section),slab(d+4,5.68),T.heading(d+4)+side*Math.PI/2),id);
        }
      }
    }
    const group=T.chunk(a,{terraces:material},[{name:'terraces',packet:builder.packet()}]);
    const trims=[];
    for(const [start,batch] of details){
      const trim=T.chunk(start,{terraces:material},[{name:'terraces',packet:batch.packet()}]);
      group.add(trim);trims.push({start,trim});
    }
    root.add(group);blocks.push({a,b,group,trims});
  }
  return {root,plots,lighting,update(d){
    for(const block of blocks){
      const {a,b,group,trims}=block;
      const pass=!japan&&uniforms.springDrive?.value>.5;
      if(pass&&d>a-810&&d<b+380&&!block.town){
        block.town=buildTerraces(T,uniforms,[[a,b]],true,lighting);
        root.add(block.town.root);
      }
      if(block.town){
        if(!pass||d<a-980||d>b+540){block.town.dispose();block.town=null}
        else block.town.update(d);
      }
      if(pass){group.visible=false;continue}
      group.visible=d>=a-Math.min(660,uniforms.sight.value)-100&&d<=b+320;
      if(group.visible)for(const {start,trim} of trims)trim.visible=d>start-105&&d<start+175;
    }
  },dispose(){
    for(const light of localLights)lighting.lanterns.delete(light);
    root.traverse(o=>o.geometry?.dispose());material.dispose();root.removeFromParent();
  }};
}
