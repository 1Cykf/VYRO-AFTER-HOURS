import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {installPerfGuard} from '../assets/perf-guard.js';
import {carPicker} from '../assets/car-picker.js';

function runGame(checks){
  const body=readFileSync('assets/index-CobbB2bV.js','utf8');
  assert.match(body,/oL\(\);\s*$/);
  const script=`
    import assert from "node:assert/strict";
    const document={createElement:()=>({relList:{supports:()=>true}}),getElementById:()=>({})};
    const window={},location=new URL("http://localhost/");
    ${body.slice(0,body.lastIndexOf('oL();'))}
    await (async()=>{${checks}})();`;
  const result=spawnSync(process.execPath,['--input-type=module'],{cwd:'assets',input:script,encoding:'utf8'});
  assert.equal(result.status,0,result.stderr.slice(-1000));
}

test('Low quality keeps full desktop surface maps, 4-tap shadow budget, and avoids Cp double scaling',()=>{
  runGame(`
    const desktopSw=new Sw(false,1,8192);
    assert.equal(desktopSw.small,false);
    desktopSw.select(0);
    assert.equal(desktopSw.small,false);
    const mobileSw=new Sw(true,1,4096);
    assert.equal(mobileSw.small,true);
    mobileSw.select(3);
    assert.equal(mobileSw.small,false);

    const low=$1[1];
    assert.equal(low.label,'Low');
    assert.ok(low.scale>=0.8);
    assert.ok(low.shadow>=1536);
    assert.ok(Ih(low,0.65,true).atlas>=1536);
    assert.ok(Math.abs(Cp(1920,1080,2,0.8,low.pixels)-Math.sqrt(low.pixels/(1920*1080)))<1e-6);
  `);
});

test('Low can adapt on a small desktop viewport without reducing fixed quality',()=>{
  runGame(`
    const low=$1[1], plan=Yb(low,1116,949,1,60);
    const slow={seconds:1,steady:22,lag:22,fast:0};
    const scale=Zb(plan.initial,plan,slow,60);
    assert.ok(scale<plan.initial && scale>=plan.floor && plan.floor>=.7);
    assert.equal(Tp(1,scale,false,true).scale,scale);
    assert.equal(Tp(1,scale,false,false).scale,low.scale);
    assert.equal(Tp(1,scale,true,true).scale,low.scale);
  `);
});

test('Low at 1600x900 retains nearby detail and reduces reflection and scenery costs under load',()=>{
  runGame(`
    const low=$1[1], plan=Yb(low,1600,900,1,60);
    const drive=Tp(1,plan.floor,false,true), fixed=Tp(1,plan.floor,false,false);
    assert.ok(1600*drive.scale>=784 && 1600*drive.scale<960);
    assert.ok(drive.view.probe<fixed.view.probe && drive.view.forest<fixed.view.forest);
    assert.ok(drive.view.ahead>=450 && drive.view.crown>drive.view.limbs);
    assert.equal(Tp(1,plan.floor,true,true).view,low);
  `);
});

test('Ultra preserves fixed resolution and avoids an adaptive resolution spike on downgrade',()=>{
  runGame(`
    assert.equal(Tp(5,1,false,false).scale,$1[5].scale);
    const app={prefs:{dynamic:true,quality:5},effectiveRate:()=>60,
      game:{canvas:{clientWidth:1116,clientHeight:949},setFidelity(){}}};
    globalThis.devicePixelRatio=1;
    rL.prototype.quality.call(app);
    const prior=app.autoScale=app.plan.floor;
    app.prefs.quality=4;
    rL.prototype.quality.call(app);
    assert.equal(app.autoScale,prior);
    assert.equal(app.plan.profile,4);
  `);
});

test('100 FPS frame limit option and Display migration work cleanly across saved preferences',()=>{
  runGame(`
    assert.equal(fl[0],100);
    assert.deepEqual(h5.frameLimit,['100 FPS','60 FPS','30 FPS','Display']);
    const fakeState=(flPref,displayHz)=>rL.prototype.effectiveRate.call({prefs:{frameLimit:flPref},displayHz});
    assert.equal(fakeState(0,120),100);
    assert.equal(fakeState(0,60),60);
    assert.equal(fakeState(1,144),60);
    assert.equal(fakeState(2,144),30);
    assert.equal(fakeState(3,144),144);
    assert.equal(fakeState(3,0),100);
    const plan100=Yb($1[2],1920,1080,1,100);
    assert.ok(plan100.floor>=0.68);
    assert.ok(Yb($1[0],1920,1080,1,100).initial>=0.80);
  `);
});

test('Pp bundle cache supports pruning and smooth reload of sliced entries',()=>{
  runGame(`
    let fetches=0;
    const sampleBytes=new Uint8Array([10,20,30,40,50,60]);
    const manifest={files:{'models/a.bin':[0,0,3],'models/b.bin':[0,3,3]},groups:[['./pack.bin',6,2]]};
    const origDecomp=globalThis.DecompressionStream;
    const origResp=globalThis.Response;
    // Direct test on Pp with stubbed fetch and pass-through DecompressionStream
    globalThis.DecompressionStream=class{constructor(){return new TransformStream()}};
    const fetcher=Pp(manifest,async()=>{fetches++;return new origResp(sampleBytes,{status:200})});
    const r1=await fetcher('./models/a.bin');
    assert.deepEqual(new Uint8Array(await r1.arrayBuffer()),new Uint8Array([10,20,30]));
    assert.equal(fetcher.size(),1);
    assert.equal(fetcher.prune(),1);
    assert.equal(fetcher.size(),0);
    const r2=await fetcher('./models/b.bin');
    assert.deepEqual(new Uint8Array(await r2.arrayBuffer()),new Uint8Array([40,50,60]));
    assert.equal(fetches,2);
    fetcher.prune();
    globalThis.DecompressionStream=origDecomp;
  `);
});

test('carPicker triggers background cache cleanup after car swap and reloads evicted models',async()=>{
  const origNav=Object.getOwnPropertyDescriptor(globalThis,'navigator');
  let swept=0,fetches=0;
  const app={
    state:{carId:3},
    game:{data:{3:{}},async model(id){fetches++;this.data[id]={id}}},
    async select(id){this.state.carId=id},
    scheduleCacheSweep(){swept++}
  };
  const menu={page:'garage',app,root:{querySelector:()=>null},build(){}};
  const picker=carPicker(menu);
  await picker.pick(4);
  assert.equal(app.state.carId,4);
  assert.equal(swept,1);
  // Simulate background eviction of non-active car 4 after switching away
  await picker.pick(5);
  delete app.game.data[4];
  await picker.pick(4);
  assert.equal(app.state.carId,4);
  assert.ok(app.game.data[4]);
  assert.equal(fetches,3);
  if(origNav)Object.defineProperty(globalThis,'navigator',origNav);
});

test('perfGuard steps Auto down to Medium (not Low), uses effectiveRate, and ignores loading spikes',()=>{
  const origRAF=globalThis.requestAnimationFrame;
  const origDoc=globalThis.document;
  let rafCb=null;
  globalThis.requestAnimationFrame=cb=>{rafCb=cb;return 1};
  globalThis.document={hidden:false};
  const toasts=[];
  const app={
    ready:true,lost:false,saving:false,still:false,district:null,
    menu:{page:''},
    state:{started:true,parked:false},
    prefs:{quality:0,dynamic:true},
    plan:{rate:60,floor:0.65},
    autoScale:0.65,
    effectiveRate:()=>100,
    applyPrefs(){},
    hud:{toast:(m)=>toasts.push(m)}
  };
  installPerfGuard(app);
  assert.ok(typeof rafCb==='function');
  // Seed initial timestamp after COOLDOWN (9000ms)
  let t=performance.now()+10000;
  rafCb(t);
  // Inject transient 250ms stall (should reset window cleanly without forcing downgrade)
  t+=250;rafCb(t);
  assert.equal(app.prefs.quality,0);
  // 55 FPS (18ms) with 100 FPS target should NOT downgrade below Auto unnecessarily
  for(let i=0;i<210;i++){t+=18;rafCb(t)}
  assert.equal(app.prefs.quality,0);
  // Sustained overload (<45 FPS, 26ms frames for >3.6s) steps Auto down to Medium (not Low)
  for(let i=0;i<150;i++){t+=26;rafCb(t)}
  assert.equal(app.prefs.quality,2);
  assert.equal(toasts[0],'Graphics set to Medium for smoother driving');
  globalThis.requestAnimationFrame=origRAF;
  globalThis.document=origDoc;
});

test('Auto recovers from repeated long frames and skips unfocused windows',t=>{
  let frame,focused=false,updates=0;
  const previous={document:globalThis.document,requestAnimationFrame:globalThis.requestAnimationFrame};
  t.after(()=>Object.assign(globalThis,previous));
  globalThis.requestAnimationFrame=fn=>{frame=fn};
  globalThis.document={hidden:false,hasFocus:()=>focused};
  const app={ready:true,menu:{},state:{started:true},prefs:{dynamic:true,quality:0},
    plan:{floor:.6},autoScale:1,game:{view:{}},quality(){updates++;this.game.view.lightweight=true}};
  installPerfGuard(app);
  let now=performance.now()+12000;
  const stall=()=>frame(now+=220);
  for(let i=0;i<20;i++)stall();
  assert.equal(updates,0);
  focused=true;
  stall();
  assert.equal(app.autoScale,1);
  for(let i=0;i<32;i++)stall();
  assert.equal(app.autoScale,.6);
  assert.equal(updates,1);
  assert.equal(app.prefs.quality,0);
});
