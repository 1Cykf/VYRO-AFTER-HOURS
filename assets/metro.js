// The Canal Ward metro: a two-track viaduct beside the highway, with trains that
// run along it and stop at the stations. All sizes are in metres.

// Tracks and heights. Trains on the near track go the same way as the player.
export const NEAR=17,FAR=21,DECK=4.1,RAIL=4.34,WIRE=8.94;
// The line runs through these blocks of 200 m, and ends in a covered hall at each end.
export const FIRST=139,LAST=208;
export const lineStart=FIRST*200,lineEnd=(LAST+1)*200;
const CAR=19.9,CARS=6,HALL=34;
export const trainLength=CAR*CARS;

// A train leaves each station, runs to the next and waits there. Every train does
// the same at once, so the timetable repeats each time they move on by one station.
export const SPACING=1600,FIRST_STATION=700,PERIOD=2048/20;
const TOP=25,PULL=1.05,RUN=SPACING/TOP+TOP/PULL,RAMP=TOP/PULL;
export function travel(time){
  const t=((time%PERIOD)+PERIOD)%PERIOD;
  if(t>=RUN)return SPACING;
  if(t<RAMP)return PULL*t*t/2;
  if(t>RUN-RAMP)return SPACING-PULL*(RUN-t)**2/2;
  return TOP*(t-RAMP/2);
}
export const isStation=id=>((id%8)+8)%8===3&&id>FIRST&&id<LAST;
// Centres of the trains between two points on the line, for each direction.
export function trains(clock,from,to){
  const out=[];
  // Two trains between each pair of stations, half a timetable apart.
  for(const way of [1,-1])for(const late of [0,.5]){
    const shift=FIRST_STATION+way*travel(clock+(late+(way<0?.25:0))*PERIOD);
    const half=trainLength/2;
    const a=Math.max(from,lineStart)-half,b=Math.min(to,lineEnd)+half;
    for(let k=Math.ceil((a-shift)/SPACING);k*SPACING+shift<=b;k++)out.push([way,k*SPACING+shift]);
  }
  return out;
}

export const stations=["Lantern Quay","Canal Street","Old Exchange","Ward Central","Mill Bridge","Glassworks","Lock Garden","North Basin"];

// Everything that stays still. `kit` holds the highway's own drawing helpers.
export function viaduct({quad,box,beam,tower},start,id){
  const concrete=[.41,.405,.38,4],pale=[.5,.49,.46,4],ballast=[.2,.195,.185,4],steel=[.18,.21,.24,4];
  const dark=[.064,.075,.09,4],rail=[.34,.32,.3,4],strip=[.24,.82,1.2,2],lamp=[1.45,1.22,.76,2];
  const yellow=[.92,.66,.06,4],teal=[.02,.27,.25,4],mid=19,end=start+200;
  const long=(outline,col)=>{
    for(let k=1;k<outline.length;k++){
      const [x,y]=outline[k-1],[X,Y]=outline[k];
      quad([x,y,start],[X,Y,start],[X,Y,end],[x,y,end],col);
    }
  };
  // A box girder with sloping webs, thin cantilevered edges and low parapets.
  for(const s of [-1,1]){
    const at=list=>list.map(([x,y])=>[mid+s*x,y]);
    long(at([[0,2.35],[1.55,2.35],[2.25,3.45],[3.7,3.72]]),concrete);
    long(at([[3.7,3.72],[3.74,4.72],[3.58,4.72],[3.52,DECK]]),pale);
    long(at([[3.75,3.78],[3.8,3.78],[3.8,3.86],[3.75,3.86]]),strip);
    long(at([[3.62,5.06],[3.7,5.06],[3.7,5.13],[3.62,5.13],[3.62,5.06]]),steel);
    for(let d=start+2.5;d<end;d+=5)box(mid+s*3.66,4.72,d,.05,.36,.05,steel);
    // Cable trough along the walkway.
    long(at([[3.4,DECK],[3.4,4.3],[3.05,4.3],[3.05,DECK]]),dark);
  }
  quad([mid-3.52,DECK,start],[mid+3.52,DECK,start],[mid+3.52,DECK,end],[mid-3.52,DECK,end],ballast);
  for(const track of [NEAR,FAR])for(const s of [-1,1]){
    const x=track+s*.7175;
    long([[x-.24,DECK],[x-.24,4.2],[x+.24,4.2],[x+.24,DECK]],pale);
    long([[x-.036,4.2],[x-.036,RAIL],[x+.036,RAIL],[x+.036,4.2]],rail);
  }
  const station=isStation(id);
  for(let j=0;j<5;j++){
    const d=start+j*40+18;
    // Eight-sided column on a plinth, with a flared head under the girder.
    const ring=(y,rx,rz)=>Array.from({length:8},(_,k)=>{
      const a=(k+.5)*Math.PI/4;return [mid+rx*Math.cos(a)*1.082,y,d+rz*Math.sin(a)*1.082];
    });
    const rings=[ring(-14,1.05,.95),ring(.2,1.05,.95),ring(1.5,1.55,1.05),ring(2.36,2.3,1.15)];
    for(let r=1;r<4;r++)for(let k=0;k<8;k++){
      const n=(k+1)%8;quad(rings[r-1][k],rings[r-1][n],rings[r][n],rings[r][k],concrete);
    }
    box(mid,-14,d,3.6,1.6,3.4,pale);
    // Overhead line: one mast between the tracks, an arm over each.
    box(mid,DECK,d,.52,.3,.52,pale);
    box(mid,DECK+.3,d,.24,5.9,.24,steel);
    for(const s of [-1,1]){
      const x=mid+s*2;
      beam(mid,9.95,d,x+s*.25,9.75,d,.04,steel);
      beam(mid,8.95,d,x+s*.2,9.7,d,.032,steel);
      beam(x,9.7,d,x,9.3,d,.03,dark);
      beam(x+s*.2,9.7,d,x-s*.32,WIRE+.05,d,.022,steel);
      box(x-s*.7,9.62,d,.2,.1,.1,[.62,.36,.2,4]);
      // The carrying wire sags between masts and holds the contact wire level.
      const sag=t=>9.75-1.75*t*(1-t);
      for(let k=0;k<8;k++){
        const a=k/8,b=(k+1)/8;
        beam(x,sag(a),d+a*40,x,sag(b),d+b*40,.014,dark);
        if(k)beam(x,sag(a),d+a*40,x,WIRE,d+a*40,.008,dark);
      }
      beam(x,WIRE,d,x,WIRE,d+40,.014,dark);
    }
  }
  if(id===FIRST||id===LAST){
    // Covered hall where the line goes on through a building.
    const d=id===FIRST?start+HALL/2:end-HALL/2,away=id===FIRST?start+.4:end-.4,mouth=id===FIRST?start+HALL:end-HALL;
    for(const s of [-1,1])box(mid+s*5.2,-14,d,2.4,25,HALL,concrete);
    box(mid,10.4,d,12.8,1.4,HALL,concrete);
    box(mid,DECK,away,8.4,6.4,.6,dark);
    box(mid,11.1,mouth,12.9,.34,.4,strip);
    tower(mid,11.8,d,16,34,HALL-2,1);
  }
  if(!station)return;
  const d=start+100,half=66,top=RAIL+1.06,row=(id-3)/8-Math.floor(FIRST/8)-1;
  for(const s of [-1,1]){
    // Side platforms stand clear of the trains, and of the highway's shoulder.
    const inner=mid+s*3.52,outer=mid+s*6.35,centre=(inner+outer)/2,w=2.83;
    box(centre,top-.5,d,w,.5,half*2,pale);
    box(inner+s*.2,top,d,.34,.012,half*2,yellow);
    box(inner+s*.03,top,d,.06,.013,half*2,[.75,.75,.72,4]);
    // Open railings, so the trains can be seen from the road.
    box(outer-s*.05,top,d,.1,.2,half*2,teal);
    for(const y of [.42,.64,.86])box(outer-s*.05,top+y,d,.035,.035,half*2,steel);
    box(outer-s*.05,top+1.1,d,.09,.07,half*2,steel);
    for(let k=-half;k<=half;k+=2)box(outer-s*.05,top+.2,d+k,.06,.9,.06,steel);
    for(let k=0;k<7;k++){
      const at=d-60+k*20;
      // Under the platform a bracket carries the edge back to the girder.
      beam(mid+s*2.2,3,at,outer-s*.3,top-.5,at,.16,steel);
      box(outer-s*.3,top,at,.2,3.55,.24,steel);
      beam(outer-s*.3,top+2.5,at,inner+s*.7,top+3.62,at,.07,steel);
      if(k<6){
        box(centre+s*.45,top+3.42,at+10,.16,.07,15,lamp);
        box(outer-s*.55,top+.42,at+6,.5,.07,2.6,[.3,.19,.1,4]);
        for(const e of [-1,1])box(outer-s*.55,top,at+6+e*1.05,.4,.42,.08,dark);
      }
      if(k===1||k===5){
        // Ticket machines and the lit map case beside them.
        box(outer-s*.42,top,at+12,.55,1.9,1.1,teal);
        box(outer-s*.71,top+.85,at+12,.03,.7,.8,strip);
      }
    }
    // Roof leaf, higher over the track, with a pale soffit and a dark edge.
    const low=top+3.5,high=top+3.95,a=inner+s*.12,b=outer+s*.25,p=d-half,q=d+half;
    quad([b,low,p],[a,high,p],[a,high,q],[b,low,q],pale);
    quad([b,low+.2,p],[a,high+.2,p],[a,high+.2,q],[b,low+.2,q],steel);
    quad([a,high,p],[a,high+.2,p],[a,high+.2,q],[a,high,q],teal);
    quad([b,low,p],[b,low+.2,p],[b,low+.2,q],[b,low,q],teal);
    for(const z of [p,q])quad([b,low,z],[a,high,z],[a,high+.2,z],[b,low+.2,z],teal);
    // Name boards along the back wall, readable from the highway and the platform.
    const v=1-(8*256+row*85)/3072,h=85/3072;
    for(const at of [d-40,d,d+40]){
      box(outer+s*.06,top+1.35,at,.1,.86,10,dark);
      for(const side of [-1,1]){
        const x=outer+s*.06+side*.07,dir=-side;
        quad([x,top+1.4,at-dir*4.8],[x,top+1.4,at+dir*4.8],[x,top+2.16,at+dir*4.8],[x,top+2.16,at-dir*4.8],
          [1,1,1,3],[1,v-h,0,v-h,0,v,1,v]);
      }
    }
  }
}

// ---- Trains ----

function trainGeometry(T){
  const pos=[],norm=[],panel=[],look=[],index=[];
  const push=(p,n,st,c)=>{pos.push(...p);norm.push(...n);panel.push(...st);look.push(...c);return pos.length/3-1};
  function face(a,b,c,d,n,col,st=[[0,0],[0,0],[0,0],[0,0]]){
    const i=[a,b,c,d].map((p,k)=>push(p,n,st[k],col));
    index.push(i[0],i[1],i[2],i[0],i[2],i[3]);
  }
  function box(x,y,z,w,h,l,col){
    const [a,b,c,d,p,q]=[x-w/2,x+w/2,y,y+h,z-l/2,z+l/2];
    face([a,c,q],[b,c,q],[b,d,q],[a,d,q],[0,0,1],col);face([b,c,p],[a,c,p],[a,d,p],[b,d,p],[0,0,-1],col);
    face([b,c,q],[b,c,p],[b,d,p],[b,d,q],[1,0,0],col);face([a,c,p],[a,c,q],[a,d,q],[a,d,p],[-1,0,0],col);
    face([a,d,q],[b,d,q],[b,d,p],[a,d,p],[0,1,0],col);face([a,c,p],[b,c,p],[b,c,q],[a,c,q],[0,-1,0],col);
  }
  function rod(a,b,r,col){
    const d=b.map((v,k)=>v-a[k]),l=Math.hypot(...d),u=Math.abs(d[0])>.9*l?[0,1,0]:[1,0,0];
    const e=[d[1]*u[2]-d[2]*u[1],d[2]*u[0]-d[0]*u[2],d[0]*u[1]-d[1]*u[0]],m=Math.hypot(...e);
    const s=e.map(v=>v/m),t=[(d[1]*s[2]-d[2]*s[1])/l,(d[2]*s[0]-d[0]*s[2])/l,(d[0]*s[1]-d[1]*s[0])/l];
    for(let k=0;k<6;k++){
      const dir=i=>s.map((v,j)=>v*Math.cos(i*Math.PI/3)+t[j]*Math.sin(i*Math.PI/3));
      const p=dir(k),q=dir(k+1),add=(o,n)=>o.map((v,j)=>v+n[j]*r);
      const i=[push(add(a,p),p,[0,0],col),push(add(a,q),q,[0,0],col),push(add(b,q),q,[0,0],col),push(add(b,p),p,[0,0],col)];
      index.push(i[0],i[1],i[2],i[0],i[2],i[3]);
    }
  }
  const half=[[1.3,.62],[1.41,.92],[1.45,1.2],[1.455,2],[1.44,2.98],[1.385,3.22],[1.24,3.43],[1,3.58],[.62,3.68],[.25,3.715]];
  const ring=[...half,...half.slice().reverse().map(([x,y])=>[-x,y])];
  const flat=ring.map((_,k)=>{
    const a=ring[Math.max(0,k-1)],b=ring[Math.min(ring.length-1,k+1)],x=b[1]-a[1],y=a[0]-b[0],m=Math.hypot(x,y);
    return [x/m,y/m,0];
  });
  const dark=[.045,.048,.055,5],grey=[.2,.21,.22,5],rubber=[.03,.03,.034,5],copper=[.35,.2,.12,5];
  function shell(z,a,b,seed){
    // Side wall, shoulders and roof between two stations along the car.
    for(let k=1;k<ring.length;k++){
      const i=[[k-1,b],[k-1,a],[k,a],[k,b]].map(([n,at])=>
        push([ring[n][0],ring[n][1],z+at],flat[n],[at,ring[n][1]],[seed,0,0,1]));
      index.push(i[0],i[1],i[2],i[0],i[2],i[3]);
    }
  }
  function nose(z,dir,seed){
    // Rounded shoulders run into a raked, slightly bowed cab face.
    const rows=[],N=6,M=6,cy=2.05;
    for(let r=0;r<=N+M;r++){
      const t=Math.min(1,r/N)*Math.PI/2,q=Math.max(0,r-N)/M;
      rows.push(ring.map(([x,y])=>{
        const f=(1-.1*(1-Math.cos(t)))*(1-q),X=x*f,Y=cy+(y-cy)*f;
        const out=.85*Math.sin(t)+.2*(1-(1-q)**2)-.17*Math.sin(t)*Math.max(0,Y-1.25)**1.35;
        return [X,Y,z+dir*out];
      }));
    }
    const sum=rows.map(r=>r.map(()=>[0,0,0])),tri=[];
    const add=(...v)=>{
      const [a,b,c]=v.map(([r,k])=>rows[r][k]),u=b.map((x,j)=>x-a[j]),w=c.map((x,j)=>x-a[j]);
      const n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]];
      tri.push(v);for(const [r,k] of v)for(let j=0;j<3;j++)sum[r][k][j]+=n[j];
    };
    for(let r=1;r<=N+M;r++)for(let k=1;k<ring.length;k++){
      const a=[r-1,k-1],b=[r,k-1],c=[r,k],d=[r-1,k];
      if(dir<0){add(a,b,c);add(a,c,d)}else{add(a,c,b);add(a,d,c)}
    }
    const base=pos.length/3,tag=dir<0?2:3;
    rows.forEach((row,r)=>row.forEach((p,k)=>{
      let n=sum[r][k];const m=Math.hypot(...n);
      n=m>1e-9?n.map(v=>v/m):[0,0,dir];
      push(p,n,[p[0],p[1]],[seed,0,0,tag]);
    }));
    for(const v of tri)index.push(...v.map(([r,k])=>base+r*ring.length+k));
  }
  for(let c=0;c<CARS;c++){
    const z=(c-(CARS-1)/2)*CAR,front=c===0,rear=c===CARS-1,seed=(c+1)/16;
    const a=front?-8.95:-9.68,b=rear?8.95:9.68;
    shell(z,a,b,seed);
    if(front)nose(z+a,-1,seed);else{
      // Flat inner end, and the bellows to the next car.
      for(let k=1;k<half.length;k++){
        const [x,y]=half[k-1],[X,Y]=half[k];
        face([x,y,z+a],[-x,y,z+a],[-X,Y,z+a],[X,Y,z+a],[0,0,-1],[.2,.21,.22,5]);
      }
      box(0,.98,z-CAR/2,1.7,2.25,.5,rubber);
      for(const s of [-1,1])for(let k=-1;k<2;k++)box(s*.87,.98,z-CAR/2+k*.15,.06,2.25,.07,grey);
      rod([0,.72,z-CAR/2-.6],[0,.72,z-CAR/2+.6],.1,dark);
    }
    if(rear)nose(z+b,1,seed);else for(let k=1;k<half.length;k++){
      const [x,y]=half[k-1],[X,Y]=half[k];
      face([-x,y,z+b],[x,y,z+b],[X,Y,z+b],[-X,Y,z+b],[0,0,1],[.2,.21,.22,5]);
    }
    face([1.3,.62,z+a],[1.3,.62,z+b],[-1.3,.62,z+b],[-1.3,.62,z+a],[0,-1,0],dark);
    // Equipment under the floor.
    for(const [at,l,h,w] of [[-3.3,1.7,.42,2.3],[-1.2,1.5,.36,2.1],[.8,1.9,.45,2.4],[3,1.6,.38,2.2]])box(0,.64-h,z+at,w,h,l,at===.8?grey:dark);
    for(const at of [-6.55,6.55]){
      for(const s of [-1,1]){
        box(s*1.02,.34,z+at,.16,.2,2.9,dark);
        box(s*1.02,.52,z+at,.22,.16,.8,grey);
        for(const axle of [-1.05,1.05]){
          const x=s*.76,y=.43,Z=z+at+axle,R=.43,n=16;
          for(let k=0;k<n;k++){
            const p=k*2*Math.PI/n,q=(k+1)*2*Math.PI/n,P=[Math.cos(p),Math.sin(p)],Q=[Math.cos(q),Math.sin(q)];
            const o=s*.065,u=[x+o,y+P[1]*R,Z+P[0]*R],v=[x+o,y+Q[1]*R,Z+Q[0]*R];
            const i=[push([x+o,y,Z],[s,0,0],[0,0],grey),push(u,[s,0,0],[0,0],grey),push(v,[s,0,0],[0,0],grey)];
            index.push(...i);
            face([x-o,u[1],u[2]],u,v,[x-o,v[1],v[2]],[0,(P[1]+Q[1])/2,(P[0]+Q[0])/2],[.36,.35,.34,5]);
          }
          box(s*1.02,.3,Z,.24,.26,.3,grey);
        }
      }
    }
    // Air conditioning on the roof, with louvred sides, and the pantographs.
    const power=c===1||c===4;
    for(const at of power?[4.2]:[-4.6,4.6]){
      box(0,3.66,z+at,2,.3,3.6,[.42,.43,.44,6]);
      box(0,3.96,z+at,1.7,.05,3.2,grey);
      for(const f of [-.8,.8])box(0,4.01,z+at+f,.95,.03,.95,dark);
    }
    if(power){
      const Z=z-4.4,arm=[.26,.27,.28,5];
      for(const s of [-1,1]){
        box(s*.55,3.68,Z-.7,.16,.2,.16,copper);box(s*.55,3.68,Z+.7,.16,.2,.16,copper);
        rod([s*.55,3.92,Z-.9],[s*.55,3.92,Z+.9],.035,arm);
        rod([s*.35,4.2,Z-1.05],[s*.5,4.5,Z+.05],.022,arm);
        rod([s*.52,4.55,Z-.17],[s*.86,4.44,Z-.17],.02,arm);rod([s*.52,4.55,Z+.17],[s*.86,4.44,Z+.17],.02,arm);
      }
      rod([-.55,3.92,Z+.75],[.55,3.92,Z+.75],.04,arm);
      rod([0,3.95,Z+.75],[0,4.2,Z-1.05],.045,arm);
      rod([-.35,4.2,Z-1.05],[.35,4.2,Z-1.05],.03,arm);
      for(const e of [-.17,.17])box(0,4.555,Z+e,1.05,.045,.05,copper);
    }
    if(front||rear){
      const s=front?-1:1,Z=z+s*9.95;
      box(0,.5,Z-s*.15,.34,.3,.8,dark);box(0,.44,Z+s*.24,.5,.42,.12,grey);
      box(0,.3,z+s*9.45,2.35,.42,.12,dark);
    }
  }
  const g=new T.Geometry();
  for(const [name,v,n] of [["position",pos,3],["normal",norm,3],["panel",panel,2],["look",look,4]])
    g.setAttribute(name,new T.Attribute(new Float32Array(v),n));
  g.setIndex(index);
  return g;
}

function glowGeometry(T){
  const pos=[],corner=[],ink=[],e=trainLength/2-.05;
  for(const [z,col,y] of [[-e,[1,.95,.86,1.5],1.43],[e,[1,.05,.03,.62],1.43]])for(const x of [-.98,.98])
    for(const c of [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]]){pos.push(x,y,z*1.004);corner.push(...c);ink.push(...col)}
  const g=new T.Geometry();
  for(const [name,v,n] of [["position",pos,3],["corner",corner,2],["ink",ink,4]])g.setAttribute(name,new T.Attribute(new Float32Array(v),n));
  return g;
}

export function metro(T,game,signs){
  const {Mesh,Material,DoubleSide}=T,span={value:[0,0]};
  const paint=new Material({side:DoubleSide,uniforms:{...game.u,citySigns:{value:signs},trackSpan:span},
    vertexShader:`
      attribute vec2 panel;
      attribute vec4 look;
      varying vec3 P,N,L,eyeRay;
      varying vec2 st;
      varying vec4 body;
      varying float turned;
      void main(){
        vec4 view=modelViewMatrix*vec4(position,1.);
        turned=modelMatrix[0][0]<0.?-1.:1.;
        P=(modelMatrix*vec4(position,1.)).xyz;N=mat3(modelMatrix)*normal;
        L=position;st=panel;body=look;
        eyeRay=transpose(mat3(viewMatrix))*view.xyz;
        gl_Position=projectionMatrix*view;
      }`,
    fragmentShader:T.light+T.air+`
      uniform sampler2D citySigns;
      uniform float cityNight;
      uniform vec2 trackSpan;
      varying vec3 P,N,L,eyeRay;
      varying vec2 st;
      varying vec4 body;
      varying float turned;
      float plate(vec2 p,vec2 h,float r){vec2 q=abs(p)-h+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;}
      float inside(float d,float w){return 1.-smoothstep(-w,w,d);}
      // Doors and windows repeat along the car. x: glass, y: door leaf, z: gasket and door gaps.
      vec3 openings(vec2 q,float w){
        float bay=mod(q.x+2.4,4.8)-2.4,x=mod(q.x+4.8,4.8)-2.4;
        float door=step(abs(q.x),9.),leaf=abs(x)-.36;
        float dg=plate(vec2(leaf,q.y-2.42),vec2(.235,.5),.09);
        float wide=abs(bay)<1.3&&abs(q.x)<7.?plate(vec2(bay,q.y-2.44),vec2(1.24,.48),.12):9.;
        float small=plate(vec2(abs(q.x)-8.62,q.y-2.44),vec2(.4,.48),.12);
        float pane=min(min(wide,small),door>.5?dg:9.);
        float outline=plate(vec2(x,q.y-2.03),vec2(.72,1.02),.06);
        float gap=max(inside(abs(outline)-.012,w),inside(abs(x)-.012,w)*inside(outline,w));
        return vec3(inside(pane,w),inside(outline,w),max(gap,inside(abs(pane-.028)-.026,w)*step(.0,pane)));
      }
      vec3 livery(float y,vec3 metal,float w){
        vec3 c=mix(metal,vec3(.012,.31,.29),inside(abs(y-1.63)-.12,w));
        c=mix(c,vec3(.95,.47,.05),inside(abs(y-1.46)-.026,w));
        return mix(c,vec3(.012,.31,.29),inside(abs(y-3.17)-.07,w));
      }
      // Look through the glass into the lit saloon: ceiling lamps, seats, the far
      // windows, and people sitting and standing.
      vec3 saloon(vec3 from,vec3 ray,float seed){
        ray=vec3(abs(ray.x)<1.e-4?1.e-4:ray.x,abs(ray.y)<1.e-4?1.e-4:ray.y,ray.z);
        float tx=(sign(ray.x)*1.32-from.x)/ray.x,ty=((ray.y>0.?3.28:1.1)-from.y)/ray.y;
        float t=min(tx,ty);vec3 h=from+ray*t;
        float along=mod(h.z+${(CAR*CARS/2).toFixed(2)},${CAR})-${CAR/2};
        vec3 c;
        if(ty<tx){
          float lampRow=1.-smoothstep(.07,.1,abs(abs(h.x)-.62));
          c=ray.y>0.?mix(vec3(.62,.64,.62),vec3(2.2,2.25,2.1),lampRow):vec3(.17,.18,.19);
        }else{
          vec3 o=openings(vec2(along,h.y),.02);
          c=mix(vec3(.6,.61,.58),vec3(.09,.12,.16)*(1.-cityNight)+vec3(.02,.03,.045),o.x);
          float seat=(1.-o.y)*(1.-smoothstep(1.93,1.97,h.y))*step(1.35,h.y);
          c=mix(c,vec3(.03,.24,.25),seat);
        }
        // Hand rail, then the standing row and the row along the near wall.
        float mid=-from.x/ray.x;vec3 m=from+ray*mid;
        if(mid>0.){
          c=mix(c,vec3(.85),1.-smoothstep(.012,.03,abs(m.y-3.02)));
          float cell=floor(m.z/.62),id=hash21(vec2(cell,seed*97.)),tall=1.1+1.42+.24*hash21(vec2(cell,5.));
          vec2 q=vec2((fract(m.z/.62)-.5)*.62,m.y);
          float who=min(length((q-vec2(0.,tall+.1))*vec2(1.12,1.))-.105,plate(q-vec2(0.,tall-.62),vec2(.21,.58),.16));
          if(id<.42)c=mix(c,mix(vec3(.05,.06,.09),vec3(.34,.24,.2),hash21(vec2(cell,9.)))*(q.y>tall-.02?1.5:1.),1.-smoothstep(-.01,.02,who));
        }
        float side=sign(from.x)*1.02,near=(side-from.x)/ray.x;vec3 n=from+ray*near;
        if(near>0.&&near<t){
          float cell=floor(n.z/.52),id=hash21(vec2(cell,seed*61.));
          float bay=abs(mod(mod(n.z+${(CAR*CARS/2).toFixed(2)},${CAR})-${CAR/2}+2.4,4.8)-2.4);
          vec2 q=vec2((fract(n.z/.52)-.5)*.52,n.y-2.2);
          float who=min(length(q)-.11,plate(q+vec2(0.,.44),vec2(.2,.32),.14));
          if(id<.55&&bay<1.25)c=mix(c,mix(vec3(.04,.045,.06),vec3(.3,.26,.24),hash21(vec2(cell,3.))),1.-smoothstep(-.01,.02,who));
        }
        return c;
      }
      void main(){
        // Nothing shows past the ends of the line or of the track that is drawn.
        if(-P.z<trackSpan.x||-P.z>trackSpan.y)discard;
        float tag=body.a,dist=length(eyeRay);
        vec3 ray=eyeRay/dist,n=normalize(N);
        if(dot(n,ray)>0.)n=-n;
        float w=max(.004,.7*max(length(dFdx(st)),length(dFdy(st))));
        float fine=1.-smoothstep(.03,.12,w);
        vec3 base=body.rgb,emission=vec3(0.);
        float gloss=.05,metal=0.,pane=0.;
        vec3 toward=vec3(ray.x*turned,ray.y,ray.z*turned);
        float lampOn=smoothstep(.42,.92,dusk);
        if(tag<1.5){
          vec3 steel=vec3(.5,.515,.53);
          metal=.42;
          if(st.y>3.3){base=vec3(.36,.375,.39);metal=.2;base*=1.-.13*fine*step(.86,fract(st.x*1.6));}
          else{
            vec3 o=openings(st,w);
            // Pressed ribs along the lower panels catch the light.
            float rib=sin(st.y*78.)*fine*smoothstep(1.4,1.3,st.y)*(1.-o.y);
            n=normalize(n+vec3(0.,rib*.16,0.));
            float brushed=hash21(floor(vec2(st.x*3.,st.y*260.)))-.5;
            base=livery(st.y,steel*(1.+.05*brushed*fine),w);
            base=mix(base,mix(steel*1.07,vec3(.012,.31,.29),inside(abs(st.y-1.63)-.12,w)),o.y*.6);
            base*=1.-.12*inside(abs(st.y-1.02)-.02,w);
            base=mix(base,vec3(.02),o.z*.9);
            pane=o.x;
            if(pane>.001){
              vec3 room=saloon(vec3(L.x,L.y,L.z),toward,body.r);
              emission=room*(.2+.34*lampOn+.62*cityNight);
            }
            // A small lit panel over the doors and running number beside them.
            float x=mod(st.x+4.8,4.8)-2.4;
            emission+=vec3(1.,.42,.06)*inside(plate(vec2(x,st.y-3.11),vec2(.045,.018),.01),w)*.8;
          }
        }else if(tag<3.5){
          bool lead=tag<2.5;
          vec2 q=vec2(abs(st.x),st.y);
          base=livery(st.y,vec3(.52,.535,.55),w);metal=.4;
          base=mix(base,vec3(.012,.31,.29),inside(st.y-1.16,w));
          float mask=inside(plate(st-vec2(0.,2.62),vec2(1.25,.94),.3),w);
          base=mix(base,vec3(.012,.013,.016),mask);metal*=1.-mask;gloss=mix(gloss,.1,mask);
          float screen=inside(plate(st-vec2(0.,2.42),vec2(1.12,.62),.2),w);
          if(screen>.001){
            // Dim cab with a desk, the driver on one side and the saloon door behind.
            vec2 v=st+toward.xy/max(.25,abs(toward.z))*.75;
            vec3 cab=vec3(.035,.04,.05)+vec3(.09,.095,.09)*smoothstep(2.1,3.,v.y);
            cab=mix(cab,vec3(.36,.37,.33),inside(plate(v-vec2(0.,2.35),vec2(.27,.42),.05),w)*(.25+.75*lampOn));
            cab=mix(cab,vec3(.05,.055,.065),inside(v.y-2.02,w));
            float driver=min(length(v-vec2(-.55*(lead?1.:0.)-9.*(lead?0.:1.),2.56))-.12,plate(v-vec2(lead?-.55:9.,2.12),vec2(.24,.32),.14));
            cab=mix(cab,vec3(.02,.03,.06),inside(driver,w));
            emission=cab*screen*(.4+.5*cityNight);pane=screen;
          }
          // Wiper, parked against the pillar.
          vec2 arm=st-vec2(.12,1.86);arm=vec2(dot(arm,vec2(.36,.933)),dot(arm,vec2(.933,-.36)));
          float wiper=inside(max(abs(arm.y)-.011,abs(arm.x-.45)-.45),w);
          base=mix(base,vec3(.01),wiper);pane*=1.-wiper;emission*=1.-wiper;
          // Destination in amber LEDs.
          vec2 sign_=st-vec2(0.,3.27);
          if(abs(sign_.x)<.62&&abs(sign_.y)<.078){
            float u=(lead?-1.:1.)*-sign_.x;
            vec2 uv=vec2(.5+(turned>0.?1.:1.)*(lead?-sign_.x:sign_.x)/1.24,(3072.-(turned>0.==lead?2816.:2944.)-64.+sign_.y/.156*110.)/3072.);
            float ink=texture2D(citySigns,uv).r;
            emission=vec3(1.7,.72,.08)*ink;pane=0.;base=vec3(.008);
          }
          // Lamp units: a dark housing, two projectors, a running light and tail bar.
          vec2 unit=vec2(q.x-.93,q.y-1.43);
          float housing=inside(plate(unit,vec2(.27,.115),.1),w);
          base=mix(base,vec3(.014),housing);metal*=1.-housing;emission*=1.-housing;
          for(float k=-1.;k<2.;k+=2.){
            float r=length(unit-vec2(k*.115,.012));
            float bowl=inside(r-.078,w),core=1.-smoothstep(.0,.062,r);
            base=mix(base,vec3(.42)*(.4+.6*smoothstep(.02,.078,r)),bowl);
            if(lead)emission+=vec3(1.,.96,.88)*bowl*(.55+2.6*core);
            else if(k<0.)emission+=vec3(1.5,.03,.015)*bowl*(.35+1.3*core);
          }
          float bar=inside(plate(unit+vec2(0.,.086),vec2(.2,.011),.01),w);
          emission+=(lead?vec3(1.1,1.08,1.):vec3(1.3,.03,.015))*bar;
        }else if(tag>5.5){
          base*=abs(N.y)>.5?1.:.55+.45*smoothstep(.35,.6,abs(fract(L.y*17.)-.5)*2.);
          metal=.1;
        }
        float sh=dist<130.?mix(surfaceLight(P+(n+sun)*.04,n),1.,smoothstep(55.,125.,dist)):1.;
        vec3 lit=ambientLight(n,P)+keyLight*max(0.,dot(n,sun))*sh;
        lit*=mix(.5,1.,smoothstep(.1,1.1,L.y));
        // At night the city and the platform lamps still pick out the steel.
        lit+=vec3(.12,.125,.14)*cityNight*(.6+.4*n.y);
        vec3 R=reflect(ray,n);
        vec3 sky=air(normalize(vec3(R.x,max(R.y,.012),R.z)),atan(R.x,-R.z)*itau+.5)*(1.-.94*cityNight);
        float skyline=.03+.11*hash21(vec2(floor(atan(R.x,-R.z)*21.),4.));
        sky=mix(mist*mix(.42,.09,cityNight),sky,smoothstep(skyline-.03,skyline+.03,R.y));
        float fres=pow(1.-abs(dot(n,ray)),4.);
        float mirror=mix(metal+gloss+(1.-metal)*.35*fres,.13+.72*fres,pane);
        vec3 colour=mix(base*lit*(1.-metal*.62),vec3(0.),pane);
        colour+=emission*mix(1.,.86-.5*fres,pane)+sky*mirror*mix(vec3(1.),base*1.5+.12,metal*1.6*(1.-pane));
        colour+=keyLight*sh*(1.-cityNight)*pow(sat(dot(R,sun)),mix(26.,340.,pane))*mix(.12+metal*.5,1.1,pane);
        gl_FragColor=vec4(aerial(colour,P),1.);
      }`});
  const glare=new Material({uniforms:{...game.u,trackSpan:span},transparent:true,depthWrite:false,blending:2,side:DoubleSide,
    vertexShader:`
      attribute vec2 corner;
      attribute vec4 ink;
      uniform float cityNight;
      varying vec2 q;
      varying vec4 tint;
      varying float along,facing;
      void main(){
        vec4 view=modelViewMatrix*vec4(position,1.);
        q=corner;tint=ink;along=-(modelMatrix*vec4(position,1.)).z;
        vec3 out_=normalize(mat3(modelViewMatrix)*vec3(0.,0.,sign(position.z)));
        facing=smoothstep(-.05,.35,dot(out_,normalize(-view.xyz)));
        view.xy+=corner*(.42+.0055*length(view.xyz))*(.8+.9*cityNight)*ink.a;
        view.xyz*=1.-.4/max(1.,length(view.xyz));
        gl_Position=projectionMatrix*view;
      }`,
    fragmentShader:`
      varying vec2 q;
      varying vec4 tint;
      varying float along,facing;
      uniform vec2 trackSpan;
      uniform float cityNight;
      void main(){
        if(along<trackSpan.x||along>trackSpan.y)discard;
        float r=length(q),glow=(.32*exp(-r*4.5)+1.4*exp(-r*17.))*(1.-smoothstep(.6,1.,r));
        gl_FragColor=vec4(tint.rgb*glow,facing*(.4+.6*cityNight));
      }`});
  let shape=null,halo=null;
  const pool=[];
  function get(k){
    if(pool[k])return pool[k];
    shape??=trainGeometry(T);halo??=glowGeometry(T);
    const m=new Mesh(shape,paint);m.name="Metro train "+k;
    const g=new Mesh(halo,glare);g.layers.set(4);g.renderOrder=107;g.frustumCulled=false;
    m.add(g);game.scene.add(m);return pool[k]=m;
  }
  return {
    // `from` and `to` bound the part of the line that is drawn around the player.
    update(from,to){
      const a=Math.max(from,lineStart+3),b=Math.min(to,lineEnd-3);
      span.value=[a,b];
      const list=b>a?trains(game.u.clock.value,a,b):[];
      list.forEach(([way,d],k)=>{
        const m=get(k);
        m.visible=true;m.position.set(way>0?NEAR:FAR,RAIL,-d);m.rotation.y=way>0?0:Math.PI;
      });
      for(let k=list.length;k<pool.length;k++)pool[k].visible=false;
    },
    dispose(){
      for(const m of pool)m.removeFromParent();
      pool.length=0;shape?.dispose();halo?.dispose();paint.dispose();glare.dispose();
    }
  };
}
