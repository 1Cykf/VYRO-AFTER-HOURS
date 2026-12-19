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
  const lights=[],slots=new Float32Array(8*3),distances=new Float32Array(8);
  uniforms.streetCenters={value:slots};
  uniforms.streetCount={value:0};
  return {lights,update(p,freeRoam){
    let count=0;
    if(uniforms.dusk.value>.42){
      for(const light of lights){
        if(light.sideRoad&&!freeRoam)continue;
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
      varying vec3 P,N,pigment;
      varying vec2 detail;
      void main(){

        vec3 n=normalize(N);
        vec3 paint=pigment,emission=vec3(0.);
        float kind=detail.x;
        if(kind>=11.){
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
        if(kind==5.)light+=streetPool(P);
        gl_FragColor=vec4(aerial(paint*light+emission,P),1.);
      }`});
}

export function buildTerraces(T,uniforms,sites){
  const lighting=streetLighting(uniforms);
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
        terrace(at(9,builder),id,width,2+id%3,at(9));
        plots.push({d,l:side*9,width,depth:9});
        if(id%2)streetLight(at(5.87),lighting.lights);
        else bench(at(6.75));
        if(id%3!==0)verge(frontage(details.get(section),slab(d+4,5.68),T.heading(d+4)+side*Math.PI/2),id);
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
    for(const {a,b,group,trims} of blocks){
      group.visible=d>=a-Math.min(660,uniforms.sight.value)-100&&d<=b+320;
      if(group.visible)for(const {start,trim} of trims)trim.visible=d>start-105&&d<start+175;
    }
  },dispose(){
    root.traverse(o=>o.geometry?.dispose());material.dispose();root.removeFromParent();
  }};
}
