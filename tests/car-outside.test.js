import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const bundle=readFileSync('assets/index-CobbB2bV.js','utf8');

test('a car without a loaded cabin hides the last one with a plain false',()=>{
  const at=bundle.indexOf('showCabin(t,camera,seated){'),body=bundle.slice(at,bundle.indexOf('// The racer of the other player',at));
  const showCabin=Function('seatOf','OPEN_CARS','SEATS',`return {${body}}.showCabin`)(()=>({}),new Set(),{});
  const root={visible:true},car={data:{id:44},visible:true,params:{cabinClear:{value:1}}};
  showCabin.call({car,cockpit:{root,own:()=>false}},{},null,false);
  assert.equal(root.visible,false);
  assert.equal(car.params.cabinClear.value,0);
});

test('photo mode has left no camera blur behind',()=>{
  assert.doesNotMatch(bundle,/uniform vec4 aperture|irisCell|Photo mode/);
});

test('the Zonda has lit lamps on both sides of its tail and no amber panels',()=>{
  for(const name of ['pagani-zonda-revolucion','pagani-zonda-revolucion-lite']){
    const b=readFileSync(`models/${name}.car`),k=b.readUInt32LE(0)===827479124?1e4:12e3,n=b.readUInt32LE(28);
    let left=0,right=0,amber=0;
    for(let i=0,o=36;i<n;i++,o+=16){
      const x=b.readInt16LE(o)/k,y=b.readInt16LE(o+2)/k,z=b.readInt16LE(o+4)/k,tag=b.readInt16LE(o+12);
      if(z<2||y<.55||Math.abs(x)<.55)continue;
      if(tag===8)x<0?left++:right++;
      if(tag===13&&Math.abs(x)<.85)amber++;
    }
    assert.ok(left>10&&right>10&&Math.min(left,right)/Math.max(left,right)>.6,name+' '+left+' '+right);
    assert.ok(amber<40,name+' amber '+amber);
  }
});

test('the indicators of the race cars sit on their real lamps, front and rear',async()=>{
  const {signalUniforms}=await import('../assets/traffic-signals.js');
  class Vec{constructor(x,y,z,w){Object.assign(this,{x,y,z,w})}}
  // The area the shader lights on one side, in square centimetres.
  const lit=(name,lens,whole)=>{
    const b=readFileSync(`models/${name}.car`),k=b.readUInt32LE(0)===827479124?1e4:12e3,n=b.readUInt32LE(28),m=b.readUInt32LE(32);
    let area=0;
    for(let i=0,o=36+n*16;i<m;i+=3,o+=12){
      const at=[0,4,8].map(j=>36+16*b.readUInt32LE(o+j)),tag=b.readInt16LE(at[0]+12);
      if([0,2,3,6,14,19].includes(tag))continue;
      const p=at.map(a=>[0,2,4].map(j=>b.readInt16LE(a+j)/k)),c=[0,1,2].map(j=>(p[0][j]+p[1][j]+p[2][j])/3);
      if(c[0]<0||Math.abs(c[2])<1.38)continue;
      const q=[c[0]-lens.x,c[1]-lens.y,c[2]-lens.z].map(Math.abs);
      const strip=Math.max(q[0]/(tag===13?.145:.091),q[1]/.031,q[2]/.19),lamp=tag>=8&&tag<=13?Math.max(q[0]/.2,q[1]/.1,q[2]/.3):9;
      const lens8=(whole===4?tag===11||tag===13:tag>=8&&tag<=13)?Math.max(q[0]/.1,q[1]/.16,q[2]/.16):9;
      if((whole>1?lens8:Math.min(strip,lamp))>.9)continue;
      const u=p[1].map((v,j)=>v-p[0][j]),v=p[2].map((w,j)=>w-p[0][j]);
      area+=Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])*5e3;
    }
    return area;
  };
  for(const [id,name] of [[43,'bugatti-bolide'],[44,'pagani-zonda-revolucion'],[37,'ferrari-599xx'],[46,'aston-db5'],[55,'cadillac-eldorado-68'],[56,'ferrari-daytona-sp3'],[57,'cadillac-biarritz-59'],[58,'nissan-gtr-pandem'],[59,'lamborghini-diablo-gt'],[60,'mclaren-gt'],[61,'mclaren-elva'],[62,'mclaren-speedtail'],[63,'mclaren-senna'],[64,'mclaren-765lt'],[65,'vw-id-r'],[66,'vw-golf-r'],[67,'audi-rs-etron-gt'],[68,'audi-r8-green-hell'],[69,'audi-rs7'],[70,'mercedes-maybach-s'],[71,'gmc-yukon'],[72,'gmc-sierra-at4x'],[73,'gmc-hummer-ev'],[74,'lamborghini-urus-se'],[75,'jaguar-e-type'],[76,'jaguar-f-type-r'],[77,'jaguar-xj220'],[78,'lexus-lfa'],[79,'subaru-brz'],[80,'subaru-wrx-sti'],[81,'mazda-furai'],[82,'jeep-grand-commander'],[83,'jeep-gladiator'],[84,'rimac-nevera-r'],[85,'mercedes-silver-lightning'],[86,'mercedes-slr'],[87,'mclaren-f1-lm'],[88,'mclaren-720s'],[89,'mclaren-x2'],[90,'lincoln-continental-mark-v'],[91,'lincoln-navigator'],[92,'ferrari-roma'],[93,'honda-civic-type-r'],[94,'byd-yangwang-u9'],[95,'mitsubishi-eclipse-95'],[96,'lykan-hypersport'],[97,'shelby-gt350'],[98,'gmc-canyon-at4x'],[99,'cadillac-ct5v-blackwing'],[100,'mercedes-gls'],[51,'mustang-gt']]){
    const {signalFront,signalRear,signalMode}=signalUniforms(id,Vec);
    // The McLaren X2 is a single-seater with one rain light and no lamps at the front.
    if(id!==89)assert.ok(lit(name,signalFront.value,signalMode.value.x)>15,name+' front');
    // The GT-R flashes only the bowl in the middle of its ringed lamp, and the lamps of the Senna and the 720S are hairlines.
    // The Sierra flashes only the three cells inside its bracket of light.
    // The Urus flashes only the clear tip outside its red Y.
    // The Daytona's lamps are a strip barely a centimetre high under its tail, and those of the McLaren GT, Elva, Speedtail, Senna, 765LT, Golf R and R8 are threads thinner still.
    assert.ok(lit(name,signalRear.value,signalMode.value.y)>(id>=60&&id<=64||id===66||id===68?12:id===56||id===74?20:signalMode.value.y===4||[63,72,88,89].includes(id)?40:80),name+' rear');
  }
});
