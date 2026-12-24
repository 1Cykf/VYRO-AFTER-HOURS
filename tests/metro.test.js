import test from "node:test";
import assert from "node:assert/strict";
import {travel,trains,PERIOD,SPACING,trainLength,isStation,stations,FIRST,LAST,lineStart,lineEnd} from "../assets/metro.js";

test("metro trains pull away and stop smoothly, and the timetable repeats",()=>{
  const step=.02;let last=0;
  for(let t=0;t<PERIOD-step;t+=step){
    const speed=(travel(t+step)-travel(t))/step;
    assert.ok(speed>=-1e-6&&speed<25.01&&Math.abs(speed-last)/step<1.2,`jerky at ${t}`);last=speed;
  }
  assert.equal(travel(0),0);assert.ok(Math.abs(travel(PERIOD-1e-6)-SPACING)<1e-3);
  assert.equal(2048%PERIOD<1e-9||PERIOD-2048%PERIOD<1e-9,true);
});

test("metro trains keep apart, run both ways and wait at every station",()=>{
  for(let t=0;t<PERIOD;t+=.5)for(const way of [1,-1]){
    const row=trains(t,lineStart,lineEnd).filter(x=>x[0]===way).map(x=>x[1]).sort((a,b)=>a-b);
    assert.ok(row.length>12);
    for(let k=1;k<row.length;k++)assert.ok(row[k]-row[k-1]>trainLength+200);
  }
  const stops=[];for(let id=FIRST;id<=LAST;id++)if(isStation(id))stops.push(id*200+100);
  assert.equal(stops.length,stations.length);
  const waiting=trains(0,lineStart,lineEnd).filter(x=>x[0]===1).map(x=>x[1]);
  for(const d of stops)assert.ok(waiting.some(x=>Math.abs(x-d)<1e-6));
});
