import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {garageMarkup,garageStep} from '../assets/garage-menu.js';
import {carOrder} from '../assets/car-picker.js';
import {carClasses,classCars,nextClass,openClass,showClass} from '../assets/car-classes.js';

test('every selectable car has a preview image',()=>{
  for(const id of carOrder)assert.ok(existsSync(new URL(`../plates/garage/${id}.webp`,import.meta.url)),`car ${id}`);
});
test('the strip lists each car once and marks the current one',()=>{
  const m=garageMarkup({maker:'A & B',car:{name:'X',year:'2024',type:'V8'},paints:[['Red','#f00']],paint:0,
    cars:carOrder.map(id=>({id,name:'Car '+id})),current:9,options:['<i>colour</i>','<i>wheels</i>'],stats:'<i>power</i>',reset:'<i>restore</i>',check:'✓'});
  assert.equal(m.strip.match(/data-action="car-/g).length,carOrder.length);
  assert.match(m.strip,/data-action="car-9" aria-current="true"/);
  assert.equal(m.strip.match(/aria-current/g).length,1);
  assert.ok(m.info.includes('A &amp; B'));
  assert.ok(m.info.indexOf('power')<m.info.indexOf('restore')&&!m.side.includes('restore'));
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
test('every car sits in exactly one category',()=>{
  assert.deepEqual(carClasses.flatMap(([,,ids])=>ids).sort((a,b)=>a-b),[...carOrder].sort((a,b)=>a-b));
});
test('a category shows only its own cars, under a pressed tab',()=>{
  const m=garageMarkup({maker:'GMC',car:{name:'X',year:'2024',type:'V8'},stats:'',paints:[],paint:0,carClass:'suv',
    cars:carOrder.map(id=>({id,name:'Car '+id})),current:73,options:['',''],check:'✓'});
  assert.deepEqual([...m.strip.matchAll(/data-action="car-(\d+)/g)].map(x=>+x[1]).sort((a,b)=>a-b),[0,1,2,10,11,25,26,32,71,72,73,74,82,83,91,98,100]);
  assert.match(m.tabs,/data-action="class-suv" aria-pressed="true"/);
  assert.equal(m.tabs.match(/aria-pressed="true"/g).length,1);
  assert.ok(m.info.includes('SUVs &amp; Trucks'));
});
test('tabs wrap round, and the garage never opens on a category without the current car',()=>{
  assert.equal(nextClass('all',-1),'concept');
  assert.equal(nextClass('concept',1),'all');
  assert.equal(nextClass(undefined,1),'hyper');
  const menu={app:{state:{carId:73}}};
  assert.equal(showClass(menu,carOrder,'suv'),classCars(carOrder,'suv').indexOf(73));
  assert.equal(showClass(menu,carOrder,'sedan'),0);
  assert.equal(openClass(menu,carOrder),carOrder.indexOf(73));
  assert.equal(menu.carClass,'all');
});
