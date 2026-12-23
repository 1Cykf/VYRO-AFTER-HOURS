import test from 'node:test';
import assert from 'node:assert/strict';
import {carPicker} from '../assets/car-picker.js';

function fixture(){
  const waiting=new Map(),selected=[];
  const app={
    state:{carId:3},
    game:{data:{3:{}},model(id){
      return new Promise(resolve=>waiting.set(id,()=>{this.data[id]={};resolve()}));
    }},
    async select(id){selected.push(id);this.state.carId=id}
  };
  const menu={page:'garage',app,root:{querySelector:()=>null},build(){}};
  return {picker:carPicker(menu),menu,waiting,selected};
}
test('a late model cannot replace a newer selection',async()=>{
  const {picker,waiting,selected}=fixture();
  const slow=picker.pick(2),fast=picker.pick(9);
  waiting.get(9)();await fast;
  waiting.get(2)();await slow;
  assert.deepEqual(selected,[9]);
});
test('leaving or reselecting the active car cancels a pending selection',async()=>{
  for(const leave of [false,true]){
    const {picker,waiting,selected}=fixture();
    const slow=picker.pick(2);
    if(leave)picker.cancel();else await picker.pick(3);
    waiting.get(2)();await slow;
    assert.deepEqual(selected,[]);
  }
});
test('warm cars skip the fetch and only garage previews limit extra passes',async()=>{
  const {picker,menu,waiting,selected}=fixture();
  menu.app.game.data[4]={};
  await picker.pick(4);
  assert.equal(waiting.size,0);assert.deepEqual(selected,[4]);
  assert.equal(picker.refine(performance.now(),1),false);
  assert.equal(picker.refine(Infinity,3),false);
  menu.page='pause';assert.equal(picker.refine(0,5),true);
});
