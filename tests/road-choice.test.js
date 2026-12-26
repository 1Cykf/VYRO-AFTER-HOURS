import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {spawnSync} from "node:child_process";

// Drive the bundled simulator on autopilot up to a junction and answer the question.
function drive(cars,from,right,want){
  const body=readFileSync("assets/index-CobbB2bV.js","utf8");
  const script=`
    import assert from "node:assert/strict";
    const document={createElement:()=>({relList:{supports:()=>true}}),getElementById:()=>({})};
    const window={},location=new URL("http://localhost/");
    ${body.slice(0,body.lastIndexOf("oL();"))}
    const {createChoice}=await import("./road-choice.js?v=1");
    for(const id of ${JSON.stringify(cars)}){
      setValley(0);setExpressway(false);
      let hit=0,crossed=null,asked=0,slow=1,real=0,open=0,widest=0;
      const car=new PR((n,h)=>{if(n==="impact")hit=Math.max(hit,h.deltaV||0);if(n==="torii"||n==="highway")crossed??=n});
      car.carId=id;car.reset(${from});car.run={gates:true,highway:true};car.wetness=0;car.toggleCruise();
      const choice=createChoice(car),frame=1/60;
      for(;real<150&&!crossed&&car.d<${from}+1500;real+=frame){
        const what=choice.step(frame);
        if(what==="ask"){asked++;assert.equal(choice.side,false,"straight on is picked first");if(${right})choice.pick(true)}
        if(choice.open){open+=frame;slow=Math.min(slow,car.slowmo)}
        for(let k=0;k<2;k++)car.tick(CR,Wr*car.slowmo);
      }
      const name=ei[id].name;
      if(process.env.SHOW)console.error(name,{asked,slow,open,crossed,hit,d:car.d,l:car.l,real,pilot:car.autopilot});
      assert.equal(asked,1,name+" asks once");
      assert.ok(slow<.25,name+" slows time");assert.ok(open>3&&open<6,name+" is quick");
      assert.equal(crossed,${JSON.stringify(want)},name);
      assert.ok(hit<2,name+" hits something: "+hit);assert.ok(car.autopilot,name+" keeps its autopilot");
    }`;
  const result=spawnSync(process.execPath,["--input-type=module"],{cwd:"assets",input:script,encoding:"utf8"});
  if(process.env.SHOW)console.log(result.stderr);
  assert.equal(result.status,0,result.stderr.slice(-1200));
}
const cars=[5,3,2,12,54];
for(const [name,from,want] of [["Sakura Pass",60,"torii"],["the Bay Expressway",1900,"highway"],["the Furka Pass",10300,"highway"]]){
  test("autopilot turns off to "+name+" when asked to",{concurrency:true},()=>drive(cars,from,true,want));
  test("autopilot passes "+name+" when left alone",{concurrency:true},()=>drive(cars,from,false,null));
}
