import {cityTube} from "./tubes.js";
import {metro,viaduct,stations} from "./metro.js?v=2";
// Distances in metres along the centre of the deck, matching the driving survey.
export const mile=1609.344, length=52*mile;
export const districts=["Harbour East","Glass Mile","Canal Ward","Central Heights","Port Azure","Skyline Bay"];
export const district=d=>Math.max(0,Math.min(5,Math.floor(6*d/length)));
export const merges=[3,9,15,22,28,33,39,46,50].map(x=>x*mile);
// Two lanes each way with a hard shoulder, in metres from the centre line. At a
// merge the outer lanes close and the shoulder stays.
export const LANE=4.5,SHOULDER=2.2,FULL=2*LANE+SHOULDER,NARROW=LANE+SHOULDER;
// The road narrows to the width of the tunnels at either end.
const ease=t=>{t=Math.max(0,Math.min(1,t));return t*t*(3-2*t)};
export function width(d){
  if(d<0)return 5.9+(FULL-5.9)*ease((d-cityTube.mouth)/160);
  if(d>length)return FULL-(FULL-4.5)*ease((d-length-20)/(cityTube.exit-length-30));
  for(const start of merges){
    const u=Math.min(d-start,start+1420-d);
    if(u>=0){
      return FULL-(FULL-NARROW)*ease(u/490);
    }
  }
  return FULL;
}

// Reserve the inside through lane for passing. Both outside lanes move
// progressively inwards before each taper, and back out when it opens.
function lane(t,station){
  if(!t.outer)return LANE/2;
  const space=Math.max(0,Math.min(LANE,width(station)-NARROW));
  return t.flow*(LANE/2+space);
}
// Flash, then sound the horn at a player who holds up the lane, and warn with
// hazard lights when stopping short.
function highwayManners(car,cars){
  const dt=Math.min(.25,Math.max(0,car.time-(car.mannersTime??car.time)));
  car.mannersTime=car.time;
  for(const t of cars){
    t.flashT=Math.max(0,(t.flashT||0)-dt);
    t.flashCool=(t.flashCool||0)-dt;t.honkCool=(t.honkCool||0)-dt;
    t.hazard=!!t.wrecked;
    if(t.wrecked){t.signal=0;continue}
    let gap=Infinity,pace=0,player=false,still=false;
    const see=(d,l,speed,own,stopped)=>{
      const ahead=d-t.d;
      if(ahead>0&&ahead<gap&&ahead<110&&Math.abs(l-t.l)<2.4){gap=ahead;pace=speed;player=own;still=stopped}
    };
    see(car.d,car.l,Math.max(0,car.vel),true,car.vel<2.2);
    for(const o of cars)if(o!==t)see(o.d,o.l,o.speed,false,o.wrecked||o.speed<2.2);
    const closing=t.speed-pace;
    if(player&&gap<16+t.speed*1.1&&t.desired>pace+4){
      t.held=(t.held||0)+dt;
      if(t.held>.8&&t.flashCool<=0){t.flashT=1.3;t.flashCool=6}
      if(t.held>2.4&&gap<34&&t.honkCool<=0){t.honk=true;t.honkCool=7}
    }else t.held=0;
    // A hard stop on a fast road: warn the traffic behind.
    if(closing>9&&gap<closing*2.6||t.speed<4&&gap<30)t.hazard=true;
    if(t.hazard)t.signal=0;
  }
}
export function highwayTraffic(car,spawn){
  const cars=car.traffic,rand=car.trafficRandom;
  for(let j=cars.length-1;j>=0;j--){
    const t=cars[j],gap=t.d-car.d;
    if(!t.active || gap< -145 || gap>1020){
      t.active=false;cars.splice(j,1);
    }
  }
  for(const flow of [1,-1]){
    let front=car.d,back=Infinity,outer=false;
    for(const t of cars)if(t.flow===flow){
      if(t.d>front){front=t.d;outer=t.outer}
      back=Math.min(back,t.d);
    }
    function add(d,edge){
      const t=spawn(rand,d,1);
      t.flow=flow;t.outer=edge;
      const rush=rand()<.29;
      t.desired=t.speed=t.targetSpeed=flow<0?35+rand()*9:
        rush?35+rand()*7:(edge?21:26)+rand()*5;
      t.changeAfter=car.time+2+rand()*4;
      t.signal=0;t.laneIntent=null;t.signalUntil=0;
      t.l=t.targetLane=lane(t,d);
      cars.push(t);
    }
    while(front<Math.min(length,car.d+690) && cars.length<52){
      front+=flow<0?42+rand()*28:19+rand()*13;
      outer=flow<0||!outer;
      add(front,outer);
    }
    // Keep vehicles coming from behind at a standstill, including at the start.
    if(back>car.d-40 && car.d>-28 && car.vel<(flow<0?34:23) && cars.length<52)
      add(car.d-82,flow<0||rand()<.5);
  }
  // Reserve the destination before another driver can pick the same gap.
  for(const t of cars){
    if(t.flow<0 || t.wrecked || t.speed<12 || car.time<t.changeAfter ||
       width(t.d)<FULL-.01 || width(t.d+260)<FULL-.01 || Math.abs(t.l-lane(t,t.d))>.4)continue;
    const destination=t.laneIntent==null?LANE*(t.outer?.5:1.5):lane({...t,outer:t.laneIntent},t.d);
    const clear=(gap,speed)=>gap>0?gap>16+Math.max(0,t.speed-speed)*3:
      -gap>17+Math.max(0,speed-t.speed)*3;
    if(Math.abs(car.l-destination)<3 && !clear(car.d-t.d,car.vel))continue;
    const toPlayer=car.d-t.d;
    let blocked=toPlayer>0&&toPlayer<75&&Math.abs(car.l-t.l)<2.4&&car.vel<t.desired-3,room=true;
    for(const other of cars){
      if(other===t || other.flow<0)continue;
      const gap=other.d-t.d;
      if(other.outer===t.outer && gap>0 && gap<65 && other.speed<t.desired-3)blocked=true;
      if((other.outer!==t.outer || Math.abs(other.l-destination)<2.7) &&
         !clear(gap,other.speed)){room=false;break}
    }
    if(t.laneIntent!=null){
      if(!room){t.laneIntent=null;t.signal=0;t.changeAfter=car.time+2+rand()*2}
      else if(car.time>=t.signalUntil){
        t.outer=t.laneIntent;t.laneIntent=null;
        t.changeAfter=car.time+5+rand()*4;
        t.signalUntil=car.time+1.7;
      }
    }else if(room && (blocked || rand()<.004)){
      t.laneIntent=!t.outer;
      t.signal=Math.sign(destination-t.l);
      t.signalUntil=car.time+.75+rand()*.55;
    }
  }
  highwayManners(car,cars);
  for(const t of cars){
    if(t.signal && t.laneIntent==null && car.time>t.signalUntil){
      t.signal=0;t.signalUntil=0;
    }
    t.targetLane=lane(t,t.d+t.speed*1.5);
    t.targetSpeed=t.desired;
    // Let a stopped driver rejoin the road without being hit from behind.
    const toPlayer=car.d-t.d;
    if(toPlayer>0 && toPlayer<120 && Math.abs(car.l-t.l)<2.65){
      const gap=Math.max(0,toPlayer-10),pace=Math.max(0,car.vel);
      t.targetSpeed=Math.min(t.targetSpeed,Math.sqrt(pace*pace+12*gap),pace+.64*gap);
    }
    for(const ahead of cars){
      const gap=ahead.d-t.d;
      if(ahead===t || gap<=0 || gap>105 || ahead.flow!==t.flow)continue;
      const merging=width(t.d+140)<FULL-.01 || width(t.d)<FULL-.01;
      if(t.outer!==ahead.outer&&!merging&&Math.abs(t.l-ahead.l)>2.85)continue;
      t.targetSpeed=Math.min(t.targetSpeed,Math.max(0,ahead.speed+.53*(gap-9-t.speed*.66)));
    }
  }
}

export function expresswayTime(tour,time){
  const cycle=tour?.cityCycle??1;
  if(!cycle)return null;
  const hour=(tour?.hour??16)+24*(time-(tour?.origin||0))/[1,360,1200,3600][cycle];
  const elevation=Math.sin((hour-6)*Math.PI/12);
  return {day:Math.max(0,Math.min(1,.46+elevation*1.7)),
    night:Math.max(0,Math.min(1,-elevation*4.5)),hour};
}

function signs(Texture){
  const c=document.createElement("canvas");
  c.width=1024;c.height=3072;
  const ctx=c.getContext("2d");
  [...districts,"MERGE INWARD","FINISH"].forEach((text,k)=>{
    const y=k*256;
    ctx.fillStyle=k===6?"#ed9525":"#045450";ctx.fillRect(0,y,1024,256);
    ctx.strokeStyle="#edf6e9";ctx.lineWidth=6;ctx.strokeRect(10,y+10,1004,236);
    ctx.fillStyle=k===6?"#111820":"#faf8ed";ctx.textAlign="center";
    ctx.font="bold 41px Arial";ctx.fillText(k===6?"OUTER LANES END    /    400 m":"E 52     •     BAY EXPRESSWAY",512,y+66);
    ctx.font="bold 85px Arial";ctx.fillText(text,512,y+162);
    ctx.font="bold 68px Arial";ctx.fillText(k===6?"↘                   ↙":"↓                   ↓",512,y+225);
  });
  // Metro station names, then where the trains go, in the letters of an LED board.
  ctx.textBaseline="middle";ctx.textAlign="center";
  stations.forEach((text,k)=>{
    const y=2048+k*85;
    ctx.fillStyle="#063f3c";ctx.fillRect(0,y,1024,85);
    ctx.fillStyle="#ed9525";ctx.fillRect(0,y+77,1024,8);
    ctx.fillStyle="#faf8ed";ctx.font="bold 54px Arial";ctx.fillText(text,512,y+40);
  });
  ctx.fillStyle="#000";ctx.fillRect(0,2816,1024,256);
  ctx.fillStyle="#fff";ctx.font="bold 104px Arial";
  ctx.fillText("SKYLINE BAY",512,2816+66);ctx.fillText("HARBOUR EAST",512,2944+66);
  const tex=new Texture(c);tex.needsUpdate=true;tex.anisotropy=4;return tex;
}

export function expressway(T,game,shown=true){
  const {Geometry,Attribute,Material,Mesh,Texture,DoubleSide}=T;
  const atlas=signs(Texture);
  const mat=new Material({side:DoubleSide,uniforms:{...game.u,citySigns:{value:atlas}},
    vertexShader:`
      attribute vec4 finishData;
      attribute vec2 panel;
      varying vec3 relativePoint;
      varying vec3 P;
      varying vec4 paint;
      varying vec2 st;
      void main(){
        P=position;relativePoint=position-cameraPosition; paint=finishData;st=panel;
        gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*(P-cameraPosition),1.);
      }`,
    fragmentShader:T.light+T.air+T.roadRainRings+`
      uniform sampler2D citySigns,chip,slate,mirrorMap,weather;
      uniform mat4 mirrorVP;
      uniform float damp,rain,lampsOn,brakePower,cityNight;
      uniform vec4 cars[6];
      uniform vec3 axes[6];
      uniform float trafficBeams[6];
      varying vec3 relativePoint;
      varying vec3 P;
      varying vec4 paint;
      varying vec2 st;
      float stripe(float v,float w){
        float a=min(.25,fwidth(v)*.6)+.001;
        return 1.-smoothstep(w-a,w+a,abs(v));
      }
      // Intersect the ray to a virtual light below the pavement. Stretch
      // the highlight along the viewing direction on rough, wet patches.
      float tailReturn(vec2 offset,vec2 axis,vec2 sight,float span,float drop){
        vec2 q=offset+axis*2.12-sight*drop;
        vec2 across=vec2(-sight.y,sight.x);
        vec2 lamp=vec2(-axis.y,axis.x)*.74;
        vec2 lateral=vec2(dot(q,across),dot(q,sight));
        vec2 halfPair=vec2(dot(lamp,across),dot(lamp,sight));
        vec2 scale=vec2(3.9,1./span);
        vec2 a=(lateral-halfPair)*scale,b=(lateral+halfPair)*scale;
        return exp(-dot(a,a))+exp(-dot(b,b));
      }
      void main(){
        vec3 N=normalize(cross(dFdx(relativePoint),dFdy(relativePoint))),base=paint.rgb,emission=vec3(0.);
        vec3 ray=normalize(relativePoint);
        float tag=paint.a,x=P.x,d=-P.z;
        float daylight=max(0.,dot(N,sun));
        float dist=length(relativePoint);
        float sh=1.;
        // Lift the wide, flat deck clear of its own shadow under the low sun.
        float lift=tag<.5?.17:.035;
        if(dist<130.)sh=mix(surfaceLight(P+(N+sun)*lift,N),1.,smoothstep(55.,125.,dist));
        vec3 lit=ambientLight(N,P)+keyLight*daylight*sh;
        float lampOn=smoothstep(.42,.92,dusk);
        float station=mod(d+10.,40.)-20.;
        float poolDistance=abs(station);
        vec3 warm=mix(vec3(1.,.856,.659),vec3(1.,.775,.53),cityNight);
        if(tag>8.5){
          // Quay materials use metres across the ground, not facade UVs.
          vec2 q=abs(N.y)>.5?P.xz:vec2(d,P.y);
          float grain=texture2D(slate,q*.17).r;
          float mottling=texture2D(fields,q*.065).g;
          base*=.52+.52*grain+.34*mottling;
          if(tag<9.5){
            vec2 tile=q*vec2(.8,.5);
            tile.x+=.5*mod(floor(tile.y),2.);
            vec2 joint=abs(fract(tile+.5)-.5);
            base*=.78+.22*smoothstep(.006,.024+min(.35,fwidth(tile.x)),min(joint.x,joint.y));
            base*=.86+.23*hash21(floor(tile));
          }
        }else if(tag>5.5){
          if(tag<6.5){
            float spec=pow(sat(dot(reflect(ray,N),normalize(vec3(-sign(x)*.48,.72,station*.11)))),16.);
            lit+=warm*lampOn*exp(-poolDistance*.102)*(.64+spec)*(1.+1.1*cityNight);
            base*=.65+.35*texture2D(chip,P.zy*.7).r;
            base*=.66+.34*smoothstep(.43,.8,P.y);
            emission+=mist*.095*pow(1.-abs(dot(ray,N)),3.);
          }else if(tag<7.5){
            emission=base*lampOn*(1.4+cityNight*2.9);
          }else{
            emission=base*(.17+lampsOn*2.3)*(1.-smoothstep(55.,230.,dist));
          }
        }else
        if(tag<.5){
          if(passId>.5&&passId<1.5)discard;
          float edge=st.x,ax=abs(x),lane=abs(mod(x,${LANE})-${LANE/2});
          mat2 turn=mat2(.829,.559,-.559,.829);
          // Two turned samples hide the repeat of the aggregate texture.
          float blend=smoothstep(.42,.58,texture2D(fields,P.xz*.037).g);
          vec4 chips=mix(texture2D(chip,turn*P.xz*.63),texture2D(chip,P.zx*.47+.37),blend);
          float fine=chips.r;
          vec4 stone=texture2D(slate,P.xz*.138);
          float grit=mix(texture2D(chip,P.zx*turn*1.31).b,texture2D(chip,turn*turn*P.xz*.91).b,.5);
          grit=mix(grit,.5,smoothstep(7.,26.,dist)*.85);
          float poolRadius=pow(abs(ax-edge+3.4)*.11,2.)+station*station*.009;
          float lampPool=exp(-poolRadius)*lampOn;
          lit+=warm*lampPool*(.59+cityNight*2.35);
          float scuff=texture2D(slate,vec2(x*.34,d*.019)).r;
          float worn=smoothstep(.12,.83,scuff);
          float grain=texture2D(chip,P.xz*.042).g;
          float tracks=smoothstep(.13,.45,abs(lane-.79+.12*(worn-.5)));
          float dash=1.-smoothstep(1.85,2.,abs(mod(d,12.)-6.));
          float line=max(stripe(x,.09),stripe(ax-${LANE},.09)*smoothstep(7.4,10.9,edge))*dash;
          float joint=stripe(mod(d,100.)-50.,.035);
          float paving=texture2D(chip,vec2(x*.026,d*.008)).b;
          // The same asphalt mix as the mountain roads, seen in the same light.
          vec4 rock=texture2D(chip,P.xz*.359);
          vec4 coarse=texture2D(chip,P.xz*vec2(.129,.166)+.418);
          vec4 top=texture2D(weather,P.xz*vec2(.087,.071));
          vec4 shape=texture2D(fields,P.xz*vec2(.044,.018));
          float near=1.-smoothstep(35.,95.,dist);
          float speck=(rock.b-.5)*.8+(coarse.b-.5)*.58;
          float large=(top.r-.5)*.55+(shape.z-.5)*.45;
          float gritMask=smoothstep(.26,.76,rock.r*.62+coarse.g*.38);
          float resurface=smoothstep(.51,.57,shape.z*.7+top.r*.3);
          float wheel=(1.-smoothstep(.09,.48,abs(abs(abs(mod(x,${LANE})-${LANE/2})+.18*(shape.x-.5))-.71)+.13*large));
          float fw=max(.002,fwidth(x));
          float tarSeam=(1.-smoothstep(.009,.024+fw,abs(abs(mod(x,${LANE})-${LANE/2})-${LANE/2-.11}-.057*large-.018*speck)))*near*(1.-smoothstep(.035,.33,fw));
          tarSeam*=smoothstep(.37,.57,top.g);
          base=vec3(.237,.246,.263)+large*.104+speck*.185+(gritMask-.5)*.054*near;
          base*=1.-.085*resurface-.33*tarSeam-.155*wheel-.28*joint;
          base-=top.a*.086;
          lit+=keyLight*((.32+.41*daylight)*sh*sh-daylight*sh);
          float detail=(1.-smoothstep(9.,48.,dist))*(1.-.54*damp);
          base*=1.-.2*cityNight;
          float border=edge-ax;
          // The edge line runs inside the shoulder, and meets the tunnel's own line at each end.
          float rim=d<0.||d>float(${length})?edge-mix(.62,${SHOULDER},smoothstep(5.9,8.,edge)):edge-${SHOULDER};
          float edgeLine=stripe(ax-rim,.11);
          float hatch=step(4.85,ax)*step(ax,rim-.04)*step(edge,11.05)*stripe(mod(d-ax*2.,5.)-2.5,.36);
          base=mix(base,vec3(.8,.81,.764)*(.74+grit*.35),max(line,hatch*.76));
          base=mix(base,x<0.?vec3(.98,.58,.073):vec3(.92),edgeLine);
          float flecks=1.-smoothstep(.18,.42,fine*.6+grit*.4);
          base*=1.-.23*detail*flecks*max(line,edgeLine);
          base*=1.-.3*cityNight*max(line,max(edgeLine,hatch*.76));
          if(abs(d-${length})<1.2)base=mix(vec3(.04),vec3(.94),mod(floor(x/.6)+floor(d/.6),2.));
          base*=smoothstep(-.68,1.27,border);
          // Drainage follows the road crown. Tyres clear the film first after rain.
          float shoulder=1.-smoothstep(.45,1.9,border);
          float film=damp*(1.-(1.-rain)*(.31*(1.-tracks)+.08));
          vec2 metres=vec2(x,d);
          vec4 runoff=texture2D(weather,metres*vec2(.087,.071));
          vec4 basin=texture2D(fields,metres*vec2(.044,.018));
          float depth=.83*runoff.g+.44*basin.y+.09*(fine-.5)+.14*shoulder+.064*rain;
          float pool=smoothstep(.59,.81,depth)*film;
          float enamel=max(max(line,hatch*.76),edgeLine);
          base*=1.-(.36*film+.23*pool)*(1.-.77*enamel);
          float studs=stripe(abs(mod(x,${LANE})-${LANE/2})-${LANE/2-.04},.036)*stripe(mod(d,12.)-3.4,.076)*(1.-smoothstep(40.,98.,dist));
          emission+=studs*vec3(.95,.92,.76)*(.3+.7*max(lampsOn,lampOn))*step(ax,edge-.65);
          vec2 v=P.xz-playerPos.xz;
          float contact=dot(v,playerDir.xz),side=dot(v,vec2(playerDir.z,-playerDir.x));
          base*=.32+.68*smoothstep(.63,1.43,length(vec2(side*.84,contact*.39)));
          float rearGlow=exp(-abs(contact+2.7)*.95-abs(abs(side)-.78)*2.9);
          emission+=vec3(.52,.024,.006)*rearGlow*(.06+.36*damp)*brakePower;
          if(dist<55.){
            for(int i=0;i<6;i++){
              vec2 off=(P.xz-cars[i].xz)*vec2(.86,.39);
              base*=.36+.64*smoothstep(.52,1.38,length(off));
            }
          }
          float beam=smoothstep(0.,4.,contact)*(1.-smoothstep(22.,84.,contact))*(1.-smoothstep(1.,3.+.28*max(0.,contact),abs(side)));
          lit+=vec3(.94,.95,1.)*beam*lampsOn*(1.+.35*cityNight);
          // Polished wheel paths catch more light than the coarse aggregate.
          float polish=(1.-tracks)*.48+.32*worn+.2*grain;
          vec2 drops=vec2(0.);
          if(rain>.01 && pool>.015 && dist<24. && passId<.5){
            drops=(rings(metres*1.91,clock*2.37)+.69*rings(metres*2.74-.318,clock*3.13))
                  *rain*pool*(1.-smoothstep(6.,24.,dist));
            emission+=vec3(.17,.20,.24)*abs(drops.x+drops.y)*(.26+.74*daylight);
          }
          vec2 bump=(chips.gb-.5)*.73+(stone.rb-.5)*.27;
          vec2 slope=bump*mix(.13,.014,pool)+drops*.066;
          vec3 asphaltN=normalize(mix(N,vec3(0.,1.,0.),pool)+vec3(slope.x,0.,slope.y));
          vec3 reflectedRay=reflect(ray,asphaltN);
          float glint=pow(sat(dot(reflectedRay,sun)),18.+62.*damp)*smoothstep(.015,.24,sun.y);
          emission+=sh*keyLight*glint*(.047+.14*damp)*(.51+.85*polish+.32*grit);
          vec3 lampRay=normalize(vec3(sign(x)*(edge-3.4)-x,8.46,station));
          float streak=pow(sat(dot(reflectedRay,lampRay)),13.+24.*damp);
          emission+=warm*lampOn*streak*(.048+.23*damp)*(1.+1.3*cityNight)*(.32+polish)*exp(-abs(station)*.14);
          float fres=pow(1.-abs(ray.y),3.16);
          float sunSpot=sat(dot(asphaltN,normalize(sun-ray)));
          emission+=sh*keyLight*smoothstep(.0,.19,sun.y)*(.115*pow(sunSpot,53.)
            +.31*film*pow(sunSpot,248.)+1.43*pool*pow(sunSpot,1024.));
          emission+=mist*fres*(.024+.057*polish);
          if(damp>.005 && passId<.5){
            vec4 clip=mirrorVP*vec4(P,1.);
            vec2 uv=clip.xy/max(.001,clip.w)*.5+.5;
            // Compute the filter width before adding ripples so highlights stay stable in motion.
            vec2 texels=uv*vec2(textureSize(mirrorMap,0));
            vec2 dx=dFdx(texels),dy=dFdy(texels);
            float footprint=.5*log2(max(1.,max(dot(dx,dx),dot(dy,dy))));
            float lod=min(3.,footprint)+.26+1.83*(1.-pool)*(1.-.32*polish)+.23*rain;
            uv+=(bump*mix(.045,.004,pool)+drops*.022+(runoff.rb-.5)*.003)
                *vec2(.62,1.23)*(1.-.67*smoothstep(7.,95.,dist));
            vec2 bounds=min(uv,1.-uv);
            float valid=smoothstep(.0,.035,min(bounds.x,bounds.y));
            vec3 reflected=textureLod(mirrorMap,clamp(uv,.003,.997),lod).rgb;
            // Rough asphalt spreads reflected lights vertically, with tighter highlights on standing water.
            if(cityNight>.001){
              vec2 blur=vec2(0.,(.004+.009*(1.-pool))*(1.-.55*fres));
              vec3 spread=textureLod(mirrorMap,clamp(uv-blur,.003,.997),lod+.65).rgb
                         +textureLod(mirrorMap,clamp(uv+blur,.003,.997),lod+.65).rgb;
              reflected=mix(reflected,.5*spread,cityNight*(.62-.45*pool));
            }
            float reflectivity=film*(.082+.11*cityNight+.37*fres+.045*polish)+pool*(.26+.34*fres);
            reflectivity=min(.78,reflectivity)*valid*(1.-.68*enamel)*(1.-smoothstep(88.,215.,dist));
            base*=1.-reflectivity;
            emission+=reflected*reflectivity*(1.+.75*cityNight);
          }
          emission+=warm*lampPool*.023;
          emission+=warm*damp*lampOn*.046*exp(-abs(ax-edge+3.4)*.86)*(.46+scuff)*(.38+.62*lampPool);
          // Asphalt polished by tyres still draws out the lights at night when it is dry.
          float sheen=max(film,.3*cityNight*(.45+.55*polish));
          if(sheen>.005 && passId<.5 && dist<70.){
            float height=max(.35,cameraPosition.y-P.y);
            vec2 sight=relativePoint.xz/max(.01,length(relativePoint.xz));
            float span=(.9+.083*dist)*(1.38-.71*pool);
            float drop=-.69*length(relativePoint.xz)/height;
            vec2 patchXZ=P.xz+bump*.21+drops*.12;
            float glow=tailReturn(patchXZ-playerPos.xz,playerDir.xz,sight,span,drop)
                       *(.23*max(lampOn,lampsOn)+brakePower);
            for(int i=0;i<6;i++){
              vec2 delta=patchXZ-cars[i].xz;
              if(dot(delta,delta)>2025.)continue;
              glow+=tailReturn(delta,axes[i].xz,sight,span,drop)
                   *(.27*max(lampOn,trafficBeams[i])+cars[i].w);
            }
            float breakup=(.27+.73*pool)*(.15+.88*scuff+.35*fine);
            float fade=sheen*(1.-smoothstep(42.,70.,dist))*(1.-.57*enamel);
            emission+=vec3(1.,.032,.009)*glow*breakup*fade;
            if(lampOn>.01){
              // Find the lamp on the reflected ray, which can be several poles ahead.
              float ratio=height/(height+8.46);
              vec2 atLight=cameraPosition.xz+relativePoint.xz/ratio;
              vec2 offset=vec2(abs(atLight.x)-(edge-3.4),mod(atLight.y+30.,40.)-20.)*ratio;
              offset+=bump*.13+drops*.16;
              float spread=mix(.39,.19,pool)+.006*dist;
              vec2 spot=offset/vec2(spread,span*1.38);
              emission+=warm*lampOn*fade*breakup*(.66+2.1*cityNight)*exp(-dot(spot,spot));
            }
          }
        }else if(tag<1.5){
          // Each elevation has a local grid of whole bays and storeys. The
          // fractional material code selects curtain wall, stone, apartments or sheds.
          float kind=floor((tag-1.)*10.+.5);
          bool office=kind<.5,warehouse=kind>2.5;
          vec2 cell=floor(st),local=fract(st),a=abs(local-.5);
          float seed=floor(base.r*1000.+.5)+floor(base.g*127.+.5);
          float room=hash21(cell+vec2(seed,3.));
          float tenant=hash21(vec2(floor(cell.x/4.),cell.y+seed));
          float floorLight=hash21(vec2(cell.y,seed));
          vec2 aa=clamp(fwidth(st)*.62,.001,.48);
          float fade=1.-smoothstep(.11,.55,max(aa.x,aa.y));
          vec2 opening=office?vec2(.485,.382):warehouse?vec2(.44,.19):kind<1.5?vec2(.34,.309):vec2(.411,.363);
          if(warehouse)a.y=abs(local.y-.68);
          vec2 frame=1.-smoothstep(opening-aa,opening+aa,a);
          float mask=frame.x*frame.y;
          vec2 margin=opening-a;
          float reveal=smoothstep(.0,.054,min(margin.x,margin.y));
          float pane=mask*mix(1.,reveal,fade);
          float upright=1.-smoothstep(.009,.009+aa.x,abs(local.x-(office?.5:.64)));
          float transom=1.-smoothstep(.008,.008+aa.y,abs(local.y-.758));
          pane*=1.-.87*max(upright,transom)*fade;
          // Directional sky reflection and parallax behind the glazing.
          vec3 R=reflect(ray,N);
          vec2 tilt=(vec2(room,hash21(cell+vec2(9.,seed)))-.5)*(office?.034:.018)*(1.-smoothstep(260.,620.,dist));
          vec2 bow=(local-.5)*(office?.016:.008);
          R=normalize(R+vec3(N.z*(tilt.x+bow.x),tilt.y+bow.y,-N.x*(tilt.x+bow.x)));
          vec3 sky=air(R,atan(R.x,-R.z)*itau+.5);
          float grazing=1.-abs(dot(N,ray));
          float u=dot(R,vec3(N.z,0.,-N.x));
          vec2 view=vec2(u,ray.y)/max(.23,abs(dot(ray,N)));
          vec2 interior=local+view*vec2(.59,.47);
          float sideWall=step(.49,abs(interior.x-.5));
          float ceiling=step(.91,interior.y);
          float shadeHeight=step(.54,tenant)*(.09+.5*room);
          float blind=step(1.-shadeHeight,local.y);
          float slat=.73+.27*smoothstep(.2,.36,fract(local.y*27.));
          float litRoom=smoothstep(.56-.07*cityNight,.76-.07*cityNight,.37*room+.38*tenant+.25*floorLight+.095*dusk);
          vec3 bulbs=mix(vec3(1.,.55,.24),vec3(.87,.92,1.),step(.67,tenant));
          bulbs=mix(bulbs,mix(vec3(1.,.77,.47),bulbs,step(.3,room)),cityNight);
          float lamp=step(.83,interior.y)*step(interior.y,.91)*step(abs(interior.x-.5),.29);
          vec3 inside=bulbs*(.026+.025*room+litRoom*(.14+.87*dusk+(.55+1.1*room*room)*cityNight))*(1.-sideWall*.46-.28*ceiling+lamp*1.6);
          inside=mix(inside,vec3(.29,.271,.216)*slat*(.42+litRoom),blind*fade);
          float block=floor(u*16.+seed);
          float skyline=.016+.17*hash21(vec2(block,seed));
          float skyMask=smoothstep(skyline-.023,skyline+.023,R.y);
          vec3 neighbour=mix(vec3(.08,.111,.145),vec3(.32,.32,.3),hash21(vec2(block,7.)));
          neighbour*=.51+.34*smoothstep(.13,.19,fract(R.y*42.));
          neighbour*=1.-.89*cityNight;sky*=1.-.95*cityNight;
          vec3 reflection=mix(neighbour,sky,skyMask)*mix(vec3(.53,.77,.91),vec3(.94,.91,.84),floorLight*.35);
          vec3 glass=mix(inside,reflection,(office?.6:.3)+.38*pow(grazing,3.));
          glass+=keyLight*sh*(1.-cityNight)*smoothstep(0.,.12,sun.y)*(1.3*pow(sat(dot(R,sun)),420.)+.16*pow(sat(dot(R,sun)),24.));
          float trim=step(.44,a.y);
          float joint=max(stripe(a.y-.497,.005),stripe(a.x-.497,.005));
          base*=1.-fade*(.18*joint+.11*trim);
          if(office)base*=.56+.44*trim;
          if(warehouse)base*=.82+.18*smoothstep(.12,.26,fract(st.x*21.));
          base*=.86+.14*smoothstep(.03,.28,local.y);
          float streaks=texture2D(slate,vec2(st.x*.31+seed*.013,P.y*.011)).r;
          float plaster=texture2D(chip,vec2(st.x*.9,P.y*.21)).g;
          base*=.76+.3*streaks+.14*(plaster-.5);
          base*=1.-.3*fade*(1.-mask)*(1.-smoothstep(.0,.16,opening.y+.02-abs(local.y-.5)))*step(local.y,.5);
          base*=mix(1.,.14,mask);
          float ao=.56+.44*smoothstep(-12.,28.,P.y);
          lit+=(1.-cityNight)*(vec3(.05,.065,.09)*smoothstep(0.,60.,P.y)+vec3(.075,.066,.05)*(1.-smoothstep(-8.,22.,P.y)));
          base*=ao;
          emission+=pane*glass*ao*(.91+.09*room);
          float band=1.-smoothstep(.015,.028+aa.y,abs(local.y-.09));
          if(office)emission+=band*vec3(.08,.096,.115)*(.51+.42*floorLight);
          if(cityNight>.0){
            float strip=(1.-smoothstep(.015,.04+aa.y,abs(local.y-.73)))*fade;
            emission+=bulbs*strip*litRoom*cityNight*pane*.55;
          }
        }else if(tag<2.5){
          emission=base*(.095+1.1*lampOn);base*=.25;
        }else if(tag<3.5){
          base=texture2D(citySigns,st).rgb; base*=base;
          emission=base*(.21+.31*lampOn);
        }else if(tag<4.5){
          vec2 wall=vec2(d,P.y);
          if(abs(x)<14. && P.y<4.)lit+=warm*lampOn*(.69+1.15*cityNight)*exp(-poolDistance*.095);
          // Floodlights at the foot of the bridge towers, and along the stays.
          if(tag>4.2)lit+=vec3(.5,.72,1.)*cityNight*(.62+2.1*exp(-max(0.,P.y)*.045));
          base*=.54+.53*texture2D(chip,wall*.37+P.xy*.14).r+.29*texture2D(slate,wall*.076).r;
          if(abs(x)<12. && P.y<.92){
            base*=.64+.36*smoothstep(.05,.7,P.y);
            base*=1.-.42*stripe(mod(d,5.)-2.5,.019);
            base*=1.-.44*stripe(P.y-.27,.013);
          }
        }
        gl_FragColor=vec4(aerial(base*lit+emission,P),1.);
      }`});

  const blocks=new Map(),size=200,line=metro(T,game,atlas);
  const steel=[.18,.21,.24,4],concrete=[.41,.405,.38,4],dark=[.064,.075,.09,4];
  const led=[1.45,1.22,.76,2],red=[1.2,.04,.02,2],ice=[.24,.82,1.2,2];
  const galvanized=[.355,.389,.405,6],bulb=[1,.88,.66,7],pylon=[.44,.44,.43,4.3],amber=[1,.41,.054,8],reflector=[.97,.94,.83,8];
  const parapet=[[0,-.25],[0,.1],[.17,.38],[.23,.89],[.52,.89],[.52,-.19]];
  const guardRail=[[0,-.22],[0,.14],[.07,.2],[.47,.2],[.47,.16],[.13,.16],[.13,.45],
    [.03,.47],[0,.54],[.092,.64],[0,.74],[.03,.81],[.14,.84]];
  const glow=new Material({uniforms:game.u,transparent:true,depthWrite:false,blending:2,
    vertexShader:`
      uniform float cityNight;
      attribute vec2 corner;
      varying vec2 uvLamp;
      varying float distanceLamp;
      void main(){
        vec3 p=mat3(viewMatrix)*(position-cameraPosition);
        distanceLamp=length(p);uvLamp=corner;
        p.xy+=corner*(1.15+.004*distanceLamp)*(1.+1.7*cityNight);
        gl_Position=projectionMatrix*vec4(p,1.);
      }`,
    fragmentShader:`
      varying vec2 uvLamp;
      varying float distanceLamp;
      uniform float dusk,cityNight;
      void main(){
        float r=length(uvLamp);
        float intensity=(.43*exp(-r*4.3)+1.9*exp(-r*(16.+16.*cityNight)))*(1.-smoothstep(.55,1.,r));
        float on=smoothstep(.44,.98,dusk)*(.28+.72*cityNight);
        gl_FragColor=vec4(mix(vec3(1.,.905,.727),vec3(1.,.74,.44),cityNight)*intensity,on*(1.-smoothstep(190.,510.,distanceLamp)));
      }`});
  function lampHalos(bulbs){
    const g=new Geometry(),p=[],q=[];
    for(const [x,y,d] of bulbs){
      for(const corner of [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]]){
        p.push(x,y,-d);q.push(...corner);
      }
    }
    g.setAttribute("position",new Attribute(new Float32Array(p),3));
    g.setAttribute("corner",new Attribute(new Float32Array(q),2));
    const m=new Mesh(g,glow);m.layers.set(4);m.renderOrder=106;
    return m;
  }
  function release(m){
    m.removeFromParent();
    m.traverse(child=>child.geometry.dispose());
  }
  function light(d,sky){
    const u=game.u,night=sky?.night??0;
    if(sky){
      // The low sun of the mountain roads, crossing slowly over the road ahead.
      const phase=(sky.hour-6)*Math.PI/12;
      const elevation=Math.max(-.26,.4*Math.sin(phase)+.04);
      const azimuth=.24*Math.cos(phase)-.03;
      u.sun.value.set(Math.sin(azimuth)*Math.cos(elevation),Math.sin(elevation),-Math.cos(azimuth)*Math.cos(elevation));
    }
    u.forest.value=.5*(1-u.rainCloud.value)*(1-night);
    // Warm air over the city, as in the valley.
    if(sky)u.mist.value.lerp({x:.87,y:.77,z:.635},.62*sky.day*(1-u.rainCloud.value));
    if(night>0){
      u.mist.value.lerp({x:.13,y:.102,z:.117},night);
      u.keyLight.value.multiplyScalar(1-.91*night);
      u.bounce.value.lerp({x:.15,y:.168,z:.24},night);
    }
    let count=0;
    if(u.dusk.value>.42){
      const nearest=Math.round((d-10)/40)*40+10;
      for(let i=-1;i<=2;i++){
        const station=nearest+40*i;
        for(const side of [-1,1])u.streetCenters.value.set([side*(width(station)-3.4),6.7,-station],3*count++);
      }
    }
    u.streetCount.value=count;
  }
  function build(id){
    const bulbs=[],trees=[];
    const start=id*size,zone=district(start+100);
    // Beyond the portals the road is inside a tunnel, with the city around it.
    const covered=start<cityTube.mouth||start>=cityTube.exit;
    let seed=Math.imul(id+31523,128971);
    const random=()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
    const pos=[],data=[],uv=[],indices=[];
    function quad(a,b,c,d,color,coords=[0,0,0,0,0,0,0,0]){
      const j=pos.length/3;
      for(const p of [a,b,c,d]){pos.push(p[0],p[1],-p[2]);data.push(...color)}
      uv.push(...coords);indices.push(j,j+1,j+2,j,j+2,j+3);
    }
    function box(x,y,d,w,h,l,col){
      const a=x-w/2,b=x+w/2,p=d-l/2,q=d+l/2,z=y+h;
      const A=[a,y,p],B=[b,y,p],C=[b,y,q],D=[a,y,q],E=[a,z,p],F=[b,z,p],G=[b,z,q],H=[a,z,q];
      quad(A,B,F,E,col);quad(B,C,G,F,col);quad(C,D,H,G,col);quad(D,A,E,H,col);
      quad(E,F,G,H,col[3]===1?steel:col);quad(D,C,B,A,col);
    }
    // A plain distant building: four walls of windows and a roof.
    function tower(x,y,d,w,h,l,kind){
      const a=x-w/2,b=x+w/2,p=d-l/2,q=d+l/2,z=y+h,ring=[[a,p],[b,p],[b,q],[a,q]];
      const tone=[[.13,.16,.18],[.4,.38,.35],[.42,.36,.3]][kind],rows=Math.round(h/[3.85,3.55,3.12][kind]);
      ring.forEach(([ax,ad],k)=>{
        const [bx,bd]=ring[(k+1)%4],bays=Math.round(Math.hypot(ax-bx,ad-bd)/[1.65,2.6,3.28][kind]),f=k*29;
        quad([ax,y,ad],[bx,y,bd],[bx,z,bd],[ax,z,ad],[tone[0]+Math.abs(d)%97*.0004,tone[1],tone[2],1+kind*.1],[f,0,f+bays,0,f+bays,rows,f,rows]);
      });
      quad([a,z,p],[b,z,p],[b,z,q],[a,z,q],steel);
      if(h>52)box(x,z,d,w*.7,.5,l*.7,kind?led:ice);
    }
    function beam(x,y,d,X,Y,D,w,col){
      const a=[x,y,d],b=[X,Y,D],dx=X-x,dy=Y-y,dz=D-d;
      const m=Math.hypot(dx,dz)||1,l=Math.hypot(dx,dy,dz);
      const u=[dz/m,0,-dx/m],v=[-dx*dy/m/l,m/l,-dz*dy/m/l];
      const p=(o,s,t)=>o.map((k,j)=>k+w*(s*u[j]+t*v[j]));
      for(const k of [-1,1]){
        quad(p(a,k,-1),p(a,k,1),p(b,k,1),p(b,k,-1),col);
        quad(p(a,-1,k),p(a,1,k),p(b,1,k),p(b,-1,k),col);
      }
    }
    function gantry(d,k){
      const w=width(d)+.54;
      for(const s of [-1,1])box(w*s,-.6,d,.33,9.4,.35,steel);
      for(const y of [6.5,8.3])box(0,y,d,w*2,.21,.3,steel);
      for(let x=-w;x<w-1.5;x+=1.7)beam(x,6.6,d,x+1.7,8.4,d,.06,steel);
      box(0,6.08,d-.4,10.6,2.72,.28,dark);
      const v=1-k/12;
      quad([-5.22,6.14,d-.56],[5.22,6.14,d-.56],[5.22,8.74,d-.56],[-5.22,8.74,d-.56],[1,1,1,3],
        [0,v-1/12,1,v-1/12,1,v,0,v]);
      for(const x of [-4,0,4])box(x,8.73,d-.77,1.35,.085,.18,led);
    }
    if(!covered)for(let d=start;d<start+size;d+=5){
      const a=width(d),b=width(d+5);
      // Sample the same crown as the wheel contact surface.
      for(let j=-5;j<5;j++){
        const p=(i,x,k)=>[i*x/5,-.00117*(i*x/5)**2,k];
        quad(p(j,a,d),p(j+1,a,d),p(j+1,b,d+5),p(j,b,d+5),[0,0,0,0],[a,0,a,0,b,0,b,0]);
      }
      for(const s of [-1,1]){
        const x=a*s,z=b*s;
        // Bridge parapet on the water side, corrugated W-beam elsewhere.
        // Both follow the collision boundary, including the merge taper.
        const waterfront=(zone===0&&s<0)||((zone===2||zone===5)&&s>0);
        const section=waterfront?parapet:guardRail;
        for(let k=1;k<section.length;k++){
          const [off,h]=section[k-1],[next,H]=section[k];
          const material=waterfront||k<=3?concrete:galvanized;
          quad([x+off*s,h,d],[z+off*s,h,d+5],[z+next*s,H,d+5],[x+next*s,H,d],material);
        }
        for(const fraction of [0,.5]){
          const px=x+(z-x)*fraction,pd=d+5*fraction;
          if(!waterfront)box(px+.21*s,.16,pd,.13,.85,.15,steel);
          else box(px+.23*s,.82,pd,.085,.3,.095,steel);
        }
        beam(x+.22*s,1.06,d,z+.22*s,1.06,d+5,.054,galvanized);
        if(d%15===0){
          box(x+.07*s,.77,d,.13,.178,.075,dark);
          box(x+.06*s,.8,d-.04,.104,.086,.025,s<0?amber:reflector);
        }
        if((d-10)%40===0){
          const pole=x+.46*s;
          box(pole,-.15,d,.48,1.18,.5,concrete);
          box(pole,1,d,.25,.65,.25,steel);
          box(pole,1.65,d,.146,5.88,.146,galvanized);
          // Bent outreach arm, cast aluminium housing and a recessed diffuser.
          beam(pole,7.5,d,pole-.18*s,8.04,d,.072,galvanized);
          beam(pole-.18*s,8.04,d,pole-.63*s,8.42,d,.068,galvanized);
          beam(pole-.63*s,8.42,d,pole-3.5*s,8.64,d,.058,galvanized);
          const lamp=x-3.4*s;
          box(lamp,8.53,d,1.04,.135,.44,steel);
          box(lamp,8.665,d,.66,.048,.32,dark);
          box(lamp,8.459,d,.925,.075,.369,bulb);
          bulbs.push([lamp,8.46,d]);
        }
      }
    }
    if(id>=0 && start<length-400 && id%4===0 && !merges.some(d=>Math.abs(d-start-54)<160))gantry(start+54,zone);
    for(const d of merges)if(d>=start && d<start+size)gantry(d,6);
    if(length>=start&&length<start+size)gantry(length,7);
    // Overpasses stay clear of the metro line.
    const span=zone!==2 && (id%9+9)%9===2 && !merges.some(d=>Math.abs(d-start-98)<24);
    if(span && !covered && zone!==4 && !(id%6===0)){
      box(0,7.7,start+98,110,1.3,18,concrete);
      for(const side of [-1,1]){
        box(side*14,-14,start+98,2.5,22,15,concrete);
        box(0,9,start+98+8.7*side,110,.74,.36,steel);
        box(0,8,start+98+9*side,36,.09,.1,led);
      }
    }
    for(const s of [-1,1]){
      const bay=(zone===0&&s<0)||(zone===2&&s>0)||(zone===5&&s>0);
      const shore=zone===0?96:zone===2?136:154;
      if(bay){
        // The lake surface is at -14 m. Carry the quay down through it
        // and meet the facade bases at -13 m across every streamed block.
        const paving=[.36,.334,.29,9],grass=[.103,.183,.067,10];
        const quay=(x,y,d,w,h,l,col)=>box(s*(shore+x),y,d,w,h,l,col);
        quay(130,-14,start+100,260,1,size,[.18,.172,.16,9]);
        quay(5,-13,start+100,10,.12,size,paving);
        quay(.38,-13,start+100,.76,.53,size,[.31,.29,.245,9]);
        quay(.38,-12.47,start+100,.9,.13,size,concrete);
        quay(13.8,-13,start+100,7.6,.035,size,[.068,.074,.078,10]);
        for(let j=0;j<10;j++){
          const at=start+j*20+10;
          const seed=.5+.49*Math.sin(at*2.17);
          quay(7,-12.88,at,5,.24,15,concrete);
          quay(7,-12.64,at,4.55,.09,14.55,grass);
          trees.push([s*(shore+7),at-2+seed*4,8+seed*5,j%4===0?4:j%3,seed,.84]);
          quay(13.8,-12.965,at,.16,.012,5,concrete);
          quay(2,-12.88,at+8,.15,4.4,.15,dark);
          quay(2,-8.48,at+8,.54,.36,.54,led);
        }
      }else box(s*195,-18,start+100,365,5,200,steel);
      if(zone===2 && s>0){
        // An elevated metro line runs beside the canal.
        viaduct({quad,box,beam,tower},start,id);
      }
      // Trees on the embankment and in the gaps between parcels.
      if(!bay&&zone!==4){
        for(let j=0;j<14;j++){
          const h=18.5+4*Math.sin(j*13.1+id*7.6+s);
          if(span&&Math.abs(j-7)<2)continue;
          // Mixed stands of maple, oak, birch and fir, as on the mountain roads.
          const pick=random();
          trees.push([s*(20+2.2*Math.sin(j*2.3+id)),start+9+j*14+3*(random()-.5),h,
            pick<.34?1:pick<.6?0:pick<.85?2:pick<.95?3:4,random(),.82+.24*random()]);
        }
      }
      // Keep a clear street between parcels. Detail the nearest elevations
      // in geometry, sharing the same facade shader with distant blocks.
      for(let row=0;row<3;row++){
        const count=[5,4,3][row],lot=size/count;
        for(let j=0;j<count;j++){
          const d=start+(j+.5)*lot;
          if(!row&&span&&Math.abs(d-start-98)<22)continue;
          const near=!row&&!bay;
          const x=s*((bay?shore+34:39)+[0,64,147][row]+random()*(row?26:23));
          const w=20+random()*(row?19:10),l=(.59+random()*.24)*lot;
          const choice=random();
          const type=zone===4&&row<2?3:
            (zone===1||zone===3)?(choice<.82?0:1):
            choice<.44?2:choice<.78?1:0;
          const level=[3.85,3.55,3.12,5.1][type];
          const scale=[.68,1.04,.54,1.4,.4,1.1][zone];
          const floors=type===3?3+Math.floor(random()*3):
            6+Math.floor((4+random()**2*38)*scale*(row?1.1:.51));
          const palette=[
            [[.076,.127,.16],[.114,.15,.146],[.172,.155,.139]],
            [[.46,.438,.401],[.35,.33,.298],[.273,.188,.138]],
            [[.52,.499,.455],[.32,.251,.199],[.53,.427,.314]],
            [[.22,.283,.316],[.374,.326,.26],[.246,.12,.085]]
          ][type];
          const tone=palette[Math.floor(random()*palette.length)];
          const glass=[tone[0]+random()*.045,tone[1],tone[2],1+type*.1];
          const trim=[...tone,4];
          const podium=near?(type===3?1:3):0;
          const base=-13+level*podium;
          if(near){
            // A wider base supports the tower. Stone piers flank the recessed lobby.
            box(x,-13,d,w+3,podium*level,l+3,concrete);
            box(x,base-.47,d,w+3.7,.47,l+3.7,steel);
            const edge=x-s*(w/2+1.56);
            box(edge,base-4.3,d,.19,3.67,l+1,dark);
            for(let k=-3;k<=3;k++)box(edge-s*.21,base-4.3,d+k*l/7,.44,3.87,.48,trim);
            box(edge-s*.82,base-1.08,d,2.3,.21,l*.44,steel);
          }
          const shape=random();
          const rounded=type===0&&shape<.31;
          const steps=type===3?1:rounded?2:floors>17?3:floors>10?2:1;
          let y=base,remaining=floors-podium;
          for(let tier=0;tier<steps;tier++){
            const n=tier===steps-1?remaining:Math.floor(remaining*(tier?.62:.64));
            remaining-=n;
            const h=level*n,tw=w*(1-.16*tier),tl=l*(1-.16*tier);
            const cx=x+s*tier*w*.038;
            const cut=type===0?Math.min(tw,tl)*(shape<.44?.23:.078):0;
            const a=cx-tw/2,b=cx+tw/2,p=d-tl/2,q=d+tl/2;
            const ring=rounded?Array.from({length:20},(_,i)=>{
              const angle=i*Math.PI/10,dx=Math.cos(angle),dz=Math.sin(angle);
              return [cx+tw*.5*Math.sign(dx)*Math.pow(Math.abs(dx),.68),d+tl*.5*Math.sign(dz)*Math.pow(Math.abs(dz),.68)];
            }):cut?[[a+cut,p],[b-cut,p],[b,p+cut],[b,q-cut],[b-cut,q],[a+cut,q],[a,q-cut],[a,p+cut]]:
              [[a,p],[b,p],[b,q],[a,q]];
            for(let k=0;k<ring.length;k++){
              const [ax,ad]=ring[k],[bx,bd]=ring[(k+1)%ring.length];
              const bays=Math.max(1,Math.round(Math.hypot(ax-bx,ad-bd)/[1.65,2.6,3.28,4.55][type]));
              const phase=k*29;
              quad([ax,y,ad],[bx,y,bd],[bx,y+h,bd],[ax,y+h,ad],glass,
                [phase,0,phase+bays,0,phase+bays,n,phase,n]);
              quad([ax,y+h,ad],[bx,y+h,bd],[cx,y+h,d],[cx,y+h,d],steel);
              if(!near||rounded)continue;
              const facing=(s<0?ax+bx>2*cx:ax+bx<2*cx)||ad+bd<2*d;
              if(!facing)continue;
              if(type===0||type===1){
                const pitch=type===0?5:3;
                for(let m=0;m<bays;m+=pitch){
                  const f=m/bays;
                  box(ax+(bx-ax)*f,y,ad+(bd-ad)*f,.38,h,.38,type?trim:steel);
                }
              }
              if(type===2&&ax===bx){
                // Cantilevered slabs, rail caps and privacy screens.
                const side=ax>cx?1:-1;
                for(let floor=0;floor<n;floor++){
                  const fy=y+floor*level;
                  box(ax+side*.74,fy,d,1.61,.2,tl-.2,concrete);
                  box(ax+side*1.49,fy+.19,d,.12,.79,tl-.2,steel);
                  box(ax+side*1.5,fy+1,d,.13,.06,tl-.2,dark);
                }
                for(let m=0;m<=bays;m+=2)
                  box(ax+side*.75,y,p+m*tl/bays,1.55,h,.18,trim);
              }
              if(type===3&&ax===bx){
                for(let m=0;m<=bays;m++)
                  box(ax,y,p+m*tl/bays,.43,h,.24,steel);
              }
            }
            y+=h;
            if(!cut)box(cx,y-.21,d,tw+.42,.26,tl+.42,trim);
            if(near&&type===0&&!rounded){
              for(let floor=4;floor<n;floor+=5)
                box(cx,y-floor*level,d,tw+.23,.25,tl-cut*2,steel);
            }
          }
          box(x,y,d,w*.4,2.1+random()*2.1,l*.38,steel);
          if(near){
            for(const end of [-1,1]){
              box(x,y,d+end*l*.26,w*.39,1.18,2.1,concrete);
              for(let k=0;k<4;k++)box(x+(k-1.5)*2,y+1.18,d+end*l*.26,1.52,.16,1.52,dark);
            }
          }
          if(row&&floors>15&&shape<.62){
            const f=1-.16*(steps-1);
            box(x+s*(steps-1)*w*.038,y-1.1,d,w*f+.5,.42,l*f+.5,shape<.2?ice:led);
          }
          if(floors>20&&random()<.44){
            box(x,y,d,.18,10,.18,steel);box(x,y+10,d,.31,.33,.31,red);
          }
        }
      }
      if(!bay && !covered && zone!==4 && !span && id%3!==0){
        // Acoustic screens with clear upper panels and close-set steel uprights.
        for(let q=0;q<36;q++){
          const d=start+q*5+10,x=(width(d)+1.13)*s;
          box(x,-1,d,.13,4.4,.16,steel);
          box(x,1.28,d+2.5,.082,.46,5,[.21,.29,.32,4]);
          box(x,3.33,d+2.5,.09,.077,5,steel);
          for(const h of [2.09,2.18,2.27])box(x,h,d+2.5,.049,.032,5,concrete);
        }
      }
      if(zone===4){
        const d=start+45,x=s*21;
        for(const dx of [-3,3])box(x+dx,-14,d,1.3,47,1.5,[.74,.19,.047,4]);
        box(x,24,d,21,1.75,2.6,[.87,.24,.03,4]);
        for(const dx of [-10,10])beam(x,33,d,x+dx,25,d,.14,steel);
        for(let k=0;k<12;k++)box(s*17,-13,start+k*16,7,9,14,[.15+.37*random(),.13,.12+.27*random(),4]);
      }
      if((zone===0||zone===2||zone===5)&&id%6===0&&!covered&&width(start+110)>FULL-.1){
        const x=s*13.9,d=start+110;
        box(x,-2,d,2.8,2,198,pylon);
        box(x,-14,d,2.4,78,3.2,pylon);
        box(x,64,d,2.5,.3,3.3,red);
        beam(x,60,d,0,42,d,.86,pylon);
        box(x,11,d,2.65,.28,3.33,ice);
        for(let k=1;k<=10;k++)for(const dir of [-1,1])
          beam(x,38+k*2,d,s*12.55,.1,d+dir*k*9,.078,pylon);
      }
    }
    // Continue the waterfront past the detailed blocks with simple distant
    // silhouettes. Anchor lots to world stations so streaming never shifts them.
    if(zone===0||zone===2||zone===5){
      const side=zone===0?-1:1,edge=zone===0?96:zone===2?136:154;
      for(const dir of [-1,1]){
        const far=start+dir*800;
        if(district(far+100)!==zone)continue;
        box(side*(edge+130),-14,far+100,260,1,size,steel);
        for(let lot=0;lot<5;lot++){
          const station=far+20+40*lot;
          const h=22+48*(.5+.5*Math.sin(station*.081));
          tower(side*(edge+80+32*Math.cos(station*.17)),-13,station,32,h,35,lot%3);
        }
      }
    }
    const g=new Geometry();
    for(const [name,values,n] of [["position",pos,3],["panel",uv,2],["finishData",data,4]])
      g.setAttribute(name,new Attribute(new Float32Array(values),n));
    g.setIndex(indices);
    const mesh=new Mesh(g,mat);mesh.name="Bay Expressway "+id;
    mesh.add(lampHalos(bulbs));
    mesh.userData.trees=trees;
    mesh.visible=shown;game.scene.add(mesh);blocks.set(id,mesh);
    return mesh;
  }
  // Plant the forest's own trees beside the highway. Each has a near model, a lighter
  // one further off and a sprite in the distance, blended by the shared shader.
  let grove=null,groveAt=NaN,groveBlocks="";
  function plant(d){
    const nature=game.nature;
    if(!nature?.sets)return;
    if(!grove){
      const Instanced=nature.sets[0].constructor,Buffer=nature.sets[0].instanceMatrix.constructor;
      grove=[0,1,2,3,4,18,19,20,21,22,17].map(index=>{
        const source=nature.sets[index],size=index===17?420:64;
        const m=new Instanced(source.geometry,source.material,size);
        m.instanceColor=new Buffer(new Float32Array(size*3),3);
        m.count=0;m.frustumCulled=false;m.layers.mask=source.layers.mask;m.renderOrder=source.renderOrder;
        m.name="Expressway trees "+source.name;m.userData.source=index;
        source.geometry.boundingBox||source.geometry.computeBoundingBox();
        game.scene.add(m);return m;
      });
    }
    const ids=[...blocks.keys()].join();
    if(Math.abs(d-groveAt)<5&&ids===groveBlocks)return;
    groveAt=d;groveBlocks=ids;
    const view=nature.view,uniforms=nature.mat.uniforms;
    uniforms.woodAnchor.value.set(0,-d);uniforms.woodScale.value=view.density;
    uniforms.woodRange.value.set(view.limbs,view.crown*.59,view.crown,view.forest);
    uniforms.woodRear.value=148;
    for(const m of grove)m.count=0;
    const put=(m,row,tint)=>{
      if(m.count>=m.instanceMatrix.count)return;
      m.instanceMatrix.array.set(row,m.count*16);
      m.instanceColor.array.set(tint,m.count*3);m.count++;
    };
    for(const block of blocks.values())for(const [x,station,h,species,seed,shade] of block.userData.trees){
      const along=station-d,range=Math.hypot(x,along);
      if(along<-150)continue;
      const box=nature.sets[species].geometry.boundingBox;
      const sy=h/box.max.y,sx=sy*(species>2?1:1.08),turn=seed*6.283,c=Math.cos(turn)*sx,n=Math.sin(turn)*sx;
      const phase=(seed*7.31%1-.5)*7,ground=-12.6,tint=[shade,shade*(.95+.08*seed),shade*.96];
      const near=range<view.limbs+9;
      const model=kind=>[c,0,n,phase,0,sy,0,kind,-n,0,c,0,x,ground,-station,1];
      if(near)put(grove[species],model(2),tint);
      if(range<view.crown+13)put(grove[5+species],model(near?1:0),tint);
      const wide=(box.max.x-box.min.x)*sx*1.06;
      put(grove[10],[wide,0,0,phase,0,h,0,species*4+Math.floor(seed*4)%4,0,0,wide*.05,0,x,ground,-station,station],tint);
    }
    for(const m of grove){
      m.visible=m.count>0;
      m.instanceMatrix.needsUpdate=m.instanceColor.needsUpdate=true;
    }
  }
  return {
    light,
    // Build what is missing around `d` a block at a time, while it is out of sight.
    warm(d){
      const i=Math.floor(d/size);
      for(let k=i-1;k<=i+2;k++)if(!blocks.has(k))return build(k);
    },
    show(){shown=true;for(const m of blocks.values())m.visible=true},
    update(d){
      const i=Math.floor(d/size);
      for(const [k,m] of blocks)if(k<i-1||k>i+2){release(m);blocks.delete(k)}
      for(let k=i-1;k<=i+2;k++)if(!blocks.has(k))build(k);
      plant(d);
      line.update((i-1)*size,(i+3)*size);
    },
    dispose(){
      // The tree models belong to the forest. Free only the copies' placement.
      for(const m of grove??[]){m.removeFromParent();m.dispose()}
      grove=null;
      for(const m of blocks.values())release(m);
      line.dispose();glow.dispose();
      mat.dispose();atlas.dispose();blocks.clear();
    }
  };
}

// Move to the passing lane before accelerating through a moving pack.
// Do not turn back into slow traffic at each short gap.
export function highwayPilot(car){
  let target=car.car.speed*(car.tuneSpeed||1)/3.6*.98;
  const v=Math.max(0,car.vel);
  for(const t of car.traffic){
    if(!t.active || t.d<=car.d)continue;
    const gap=t.d-car.d;
    const approach=Math.min(12,gap/Math.max(4,v-t.speed));
    const future=t.d+t.speed*approach;
    const merging=t.flow<0 && (width(future)<FULL-.63 || width(future+150)<FULL-.63 || width(t.d)<FULL-.63);
    if(Math.abs(t.l-car.l)>2.95 && !merging)continue;
    const pace=Math.max(0,t.speed);
    const space=Math.max(0,gap-16-.28*v);
    target=Math.min(target,Math.sqrt(pace*pace+15*space),pace+.54*(gap-15-.35*v));
  }
  car.cruiseTarget=target;
  // Keep left to pass, then to the right for the two-way road beyond the end.
  car.cruiseLane=car.run?.highway&&car.d>length-250?LANE/2:-LANE/2;
  const turn=Math.max(-.48,Math.min(.48,((car.cruiseLane-car.l)*.28-car.lat*.14)/(1+v*v/4500)));
  const off=target-v;
  return {turn,hand:0,throttle:Math.max(0,Math.min(1,.45+.55*off)),brake:Math.max(0,Math.min(1,-off*.32))};
}

export function cityMap(ctx,d,scale){
  ctx.save();
  ctx.fillStyle="#142631";
  ctx.fillRect(-120,-240,240,340);
  const area=district(d);
  for(const side of [-1,1]){
    if((side<0&&area===0)||(side>0&&(area===2||area===5))){
      ctx.fillStyle="#215c66";ctx.fillRect(13*side,-240,110*side,340);
    }else{
      ctx.fillStyle="#33444a";
      for(let x=0;x<4;x++)for(let y=-9;y<=3;y++)
        ctx.fillRect(side*(11+24*x),y*28+d*scale%28,20*side,24);
    }
  }
  ctx.restore();
}
