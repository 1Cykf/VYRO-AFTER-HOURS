import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {garageMarkup,garageStep} from '../assets/garage-menu.js';
import {carOrder} from '../assets/car-picker.js';

test('every selectable car has a preview image',()=>{
  for(const id of carOrder)assert.ok(existsSync(new URL(`../plates/garage/${id}.webp`,import.meta.url)),`car ${id}`);
});
test('the strip lists each car once and marks the current one',()=>{
  const m=garageMarkup({maker:'A & B',car:{name:'X',year:'2024',type:'V8'},stats:'',paints:[['Red','#f00']],paint:0,
    cars:carOrder.map(id=>({id,name:'Car '+id})),current:9,options:['<i>colour</i>','<i>wheels</i>'],check:'✓'});
  assert.equal(m.strip.match(/data-action="car-/g).length,carOrder.length);
  assert.match(m.strip,/data-action="car-9" aria-current="true"/);
  assert.equal(m.strip.match(/aria-current/g).length,1);
  assert.ok(m.info.includes('A &amp; B'));
  assert.ok(m.side.indexOf('colour')<m.side.indexOf('paint-0')&&m.side.indexOf('paint-0')<m.side.indexOf('wheels'));
});
test('up and down travel between the strip and the options',()=>{
  assert.equal(garageStep(3,'ArrowDown',34,44,5),34);
  assert.equal(garageStep(3,'ArrowUp',34,44,5),43);
  assert.equal(garageStep(34,'ArrowDown',34,44,5),35);
  assert.equal(garageStep(34,'ArrowUp',34,44,5),5);
  assert.equal(garageStep(43,'KeyS',34,44,5),5);
  assert.equal(garageStep(3,'ArrowLeft',34,44,5),-1);
});
