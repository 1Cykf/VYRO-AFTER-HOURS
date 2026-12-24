import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {bend,grip,visor} from "../assets/racer.js";

const length=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));

test("the racer's elbows hang down and outwards, and the arms keep their length",()=>{
  for(const side of [-1,1]){
    const shoulder=[side*.18,0,0],wrist=[side*.17,-.05,-.40],elbow=bend(shoulder,wrist,side);
    assert.ok(Math.abs(length(shoulder,elbow)-.285)<1e-6);
    assert.ok(Math.abs(length(elbow,wrist)-.265)<1e-6);
    assert.ok(elbow[1]<shoulder[1]&&elbow[1]<wrist[1]);
    assert.ok(side*elbow[0]>side*wrist[0]);
  }
});
test("arms reach a wheel that is too far away without breaking",()=>{
  const elbow=bend([.18,0,0],[.18,0,-.9],1);
  assert.ok(elbow.every(Number.isFinite));
  assert.ok(length([.18,0,0],elbow)<.55);
});
test("the hands follow small turns of the wheel and let it slide through at full lock",()=>{
  assert.equal(grip(.4),.4);
  assert.equal(grip(-.4),-.4);
  assert.ok(grip(4.4)<1.11&&grip(4.4)>1);
  assert.equal(grip(-4.4),-grip(4.4));
  assert.ok(grip(.76)>=grip(.75));
});
test("the visor looks ahead",()=>{
  assert.ok(visor([0,0,-1])>0);
  assert.ok(visor([0,0,1])<0);
  assert.ok(visor([0,1,0])<0);
});
test("the car has no door to open and no mirrors to fold",()=>{
  for(const file of ["driver","immersion","tour","accessories","on-foot"]){
    const source=readFileSync(new URL(`../assets/${file}.js`,import.meta.url),"utf8");
    assert.doesNotMatch(source,/open=(walking|true)|f\.(open|door)\b|'door'|Backslash|fold|BracketRight/,file);
  }
});
