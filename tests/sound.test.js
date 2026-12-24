import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync,existsSync} from "node:fs";

const code=readFileSync("assets/index-CobbB2bV.js","utf8");

test("every music track in the menu has its file",()=>{
  const names=JSON.parse(code.match(/\bKr=(\["The End of the World"[^\]]*\])/)[1]);
  assert.ok(names.length>=3);
  for(const name of names)assert.ok(existsSync(`sound/${name}.mp3`),name);
});

test("sound runs at full quality even through a headset in call mode",()=>{
  const body=code.match(/let e;(try\{\s*e=new t\(\{latencyHint:"interactive"\}\);[\s\S]*?\}catch\{return\})/)[1];
  const open=Function("t",`let e;${body};return e`);
  for(const [device,want] of [[16000,48000],[8000,48000],[44100,44100],[48000,48000]]){
    const made=[];
    class Context{
      constructor(o){this.sampleRate=o.sampleRate||device;made.push(this)}
      close(){this.closed=true;return Promise.resolve()}
    }
    const chosen=open(Context);
    assert.equal(chosen.sampleRate,want);
    assert.ok(made.every(c=>c===chosen||c.closed),"no context is left open");
  }
});
