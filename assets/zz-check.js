// temporary look-around helper, removed after the check
window.lampcam=async(id,yaw,sx,sy,fov=16)=>{for(let i=0;i<100&&!window.app?.ready;i++)await new Promise(r=>setTimeout(r,200));app.hideHud=true;app.hud.root.hidden=true;Object.assign(window,{yaw,sx,sy,zf:fov});window.br??=0;window.lp??=0;if(app.game.car?.data.id!==id||!window.cur)await app.select(id);window.cur=id;
 Object.defineProperty(app.game.look,'angle',{get:()=>window.yaw,set(){},configurable:true});const P=app.game.car.params;for(const[k,v]of[['brake','br'],['lamps','lp']])try{Object.defineProperty(P[k],'value',{get:()=>window[v],set(){},configurable:true})}catch{}
 for(const k of['signalFront','signalRear']){const v=P[k].value;Object.defineProperty(v,'w',{get:()=>window.hz?1:0,set(){},configurable:true})}
 const c=app.game.camera;if(!c.hooked){c.hooked=1;const o=c.updateProjectionMatrix.bind(c);c.updateProjectionMatrix=()=>{const f=c.fov;if(window.zf)c.fov=window.zf;o();c.fov=f;if(window.zf){c.projectionMatrix.elements[8]=window.sx;c.projectionMatrix.elements[9]=window.sy;c.projectionMatrixInverse.copy(c.projectionMatrix).invert()}}}
 app.invalidate();await new Promise(r=>setTimeout(r,1800));return app.game.car.data.id};
window.go=async(yaw,o={})=>{Object.assign(window,{yaw},o);app.invalidate();await new Promise(r=>setTimeout(r,900));return 1};
