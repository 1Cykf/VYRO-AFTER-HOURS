// Share the renderer's model cache and in-flight requests. Never construct a
// second vehicle or start the crash worker just to preview a menu option.
import {classCars} from './car-classes.js?v=3';
export const carOrder=[3,4,5,9,0,1,2,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100];

export function carPicker(menu){
  const app=menu.app;
  let epoch=0,request=0,hover,background,pending,settle=0;
  const marker=()=>pending?.removeAttribute('aria-busy');
  function cancel(){
    epoch++;request++;
    clearTimeout(hover);clearTimeout(background);
    marker();pending=null;settle=0;
  }
  function open(page){
    cancel();
    if(page!=='garage')return;
    const net=globalThis.navigator?.connection;
    if(net?.saveData||['slow-2g','2g','3g'].includes(net?.effectiveType))return;
    // Only speculate on the next two reasonably sized models. Trucks with
    // large meshes wait for a concrete hover, focus or selection.
    const current=carOrder.indexOf(app.state.carId);
    const order=carOrder.slice(current+1).concat(carOrder.slice(0,current));
    const queue=order.filter(id=>id!==2&&!app.game.data[id]).slice(0,2);
    const session=epoch;
    async function warm(){
      if(epoch!==session||!queue.length||menu.page!=='garage')return;
      if(!pending&&!globalThis.document?.hidden){
        const id=queue.shift();
        try{await app.game.model(id)}catch{/* Retry on demand. */}
      }
      if(epoch===session&&queue.length)background=setTimeout(warm,220);
    }
    background=setTimeout(warm,110);
  }
  function focus(action){
    clearTimeout(hover);
    if(menu.page!=='garage'||!action?.startsWith('car-'))return;
    const id=Number(action.slice(4));
    if(!carOrder.includes(id)||app.game.data[id]||globalThis.navigator?.connection?.saveData)return;
    hover=setTimeout(()=>app.game.model(id).catch(()=>{}),75);
  }
  async function pick(id){
    const ticket=++request;
    clearTimeout(hover);marker();pending=null;
    if(id===app.state.carId||!carOrder.includes(id))return;
    pending=menu.root.querySelector('[data-action="car-'+id+'"]');
    pending?.setAttribute('aria-busy','true');
    try{
      if(!app.game.data[id])await app.game.model(id);
      if(ticket!==request||menu.page!=='garage')return;
      await app.select(id);
      if(ticket!==request)return;
      menu.index=Math.max(0,classCars(carOrder,menu.carClass).indexOf(id));
      menu.build();
      settle=performance.now()+300;
      app.scheduleCacheSweep?.(10000);
    }catch(err){
      if(ticket===request){
        app.hud.toast?.('Could not load car. Select it again to retry.');
        console.warn(err);
      }
    }finally{
      if(ticket===request){marker();pending=null}
    }
  }
  function refine(time,sample){
    return menu.page!=='garage'||(!pending&&time>=settle&&sample<3);
  }
  return {open,cancel,focus,pick,refine};
}
