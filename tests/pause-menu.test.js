import test from 'node:test';
import assert from 'node:assert/strict';
import {groupRows,nextTile} from '../assets/pause-menu.js';
const row=a=>`<button class="row" data-action="${a}"><span>${a}</span></button>`;
const order=h=>[...h.matchAll(/data-action="([^"]+)"/g)].map(m=>m[1]);

test('every pause action is kept exactly once, with resume first',()=>{
  const all=['resume','walkToggle','garage','route','settings','restart','exitPair','somethingNew'];
  const out=order(groupRows('<nav>'+all.map(row).join('')+'</nav>'));
  assert.equal(out[0],'resume');
  assert.deepEqual([...out].sort(),[...all].sort());
});
test('the route map comes first and has no heading',()=>{
  const out=groupRows(['garage','route','settings'].map(row).join(''));
  assert.equal(order(out)[0],'route');
  assert.ok(out.indexOf('data-action="route"')<out.indexOf('<h2>'));
});
test('empty groups have no heading',()=>{
  const out=groupRows(row('resume')+row('driver'));
  assert.ok(!out.includes('<h2></h2>'));assert.ok(out.includes('<h2>Game</h2>'));
});
test('direction keys move around the tile grid',()=>{
  const box=(l,t,w=100)=>({left:l,right:l+w,top:t,bottom:t+40});
  const b=[box(0,0,208),box(0,60),box(108,60),box(0,104),box(108,104)];
  assert.equal(nextTile(b,0,'ArrowDown'),1);
  assert.equal(nextTile(b,1,'ArrowRight'),2);
  assert.equal(nextTile(b,2,'ArrowRight'),2);
  assert.equal(nextTile(b,2,'ArrowDown'),4);
  assert.equal(nextTile(b,4,'ArrowLeft'),3);
  assert.equal(nextTile(b,4,'ArrowDown'),0);
  assert.equal(nextTile(b,0,'ArrowUp'),3);
  assert.equal(nextTile(b,1,'Enter'),-1);
});
