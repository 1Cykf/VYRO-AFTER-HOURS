import test from 'node:test';
import assert from 'node:assert/strict';
import {splitCap,levelCap} from '../assets/wheel-caps.js';

const wheel=()=>({
  attributes:{
    position:{array:new Float32Array([.1,.01,0,.1,0,.01,.1,-.01,0, .1,.2,0,.1,0,.2,.1,-.2,0])},
    finish:{array:new Uint8Array([5,0,5,0,5,0,5,0,5,0,5,0])}
  },
  index:{array:new Uint32Array([0,1,2,3,4,5])}
});

test('only the Rolls-Royce badge is taken off the wheel',()=>{
  const split=splitCap({variant:36,lite:false,wheel:wheel()});
  assert.deepEqual([...split.cap],[0,1,2]);
  assert.deepEqual([...split.wheel],[3,4,5]);
  assert.equal(splitCap({variant:3,lite:false,wheel:wheel()}),null);
  assert.equal(splitCap({variant:36,lite:true,wheel:wheel()}),null);
});

test('the badge cancels the spin of its wheel on both sides',()=>{
  for(const side of [-1,1]){
    const cap={rotation:{x:0},layers:{mask:0}};
    const rim={rotation:{x:-2.4},scale:{x:side},material:{},layers:{mask:5},userData:{cap}};
    levelCap(rim);
    assert.equal(rim.rotation.x+side*cap.rotation.x,0);
  }
});
