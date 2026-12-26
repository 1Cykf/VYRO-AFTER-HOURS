// Draws scenery once before it is needed. A graphics card only finishes a shader and
// takes in a model when it first draws them, which froze the picture for up to 0.4 s
// at the first waterfall, town or cable car. Here each one is drawn into a single
// pixel, behind the loading screen or inside a tunnel.

// The cabin waits for its own shadow map, which is made with the first view from inside.
const drawable=m=>(m.isMesh||m.isPoints||m.isLine)&&m.geometry&&m.material&&m.material.uniforms?.cabinShadow?.value!==null;

function drawOne(game,mesh){
  const {r,camera}=game,{visible,frustumCulled,count,matrixWorldAutoUpdate:auto}=mesh;
  mesh.visible=true;mesh.frustumCulled=false;mesh.matrixWorldAutoUpdate=false;
  // An empty set of copies would skip the draw.
  if(mesh.isInstancedMesh&&!count)mesh.count=1;
  try{r.render(mesh,camera)}
  finally{mesh.visible=visible;mesh.frustumCulled=frustumCulled;mesh.matrixWorldAutoUpdate=auto;if(mesh.isInstancedMesh)mesh.count=count}
}

export function drawOnce(game,meshes){
  const {r,mainTarget:target,camera}=game;
  if(!r?.render||!target)return;
  const before=r.getRenderTarget(),mask=camera.layers.mask,box=target.scissor.clone(),test=target.scissorTest;
  target.scissor.set(0,0,1,1);target.scissorTest=true;camera.layers.enableAll();
  r.setRenderTarget(target);
  try{for(const m of meshes)drawOne(game,m)}
  finally{target.scissor.copy(box);target.scissorTest=test;camera.layers.mask=mask;r.setRenderTarget(before)}
}

export function parts(root){
  const seen=new Set,list=[];
  root.traverse(m=>{
    if(!drawable(m))return;
    const key=m.geometry.id+":"+[m.material].flat().map(k=>k.id);
    if(!seen.has(key)){seen.add(key);list.push(m)}
  });
  return list;
}

export async function warmScenery(game){
  const list=parts(game.scene),gl=game.r?.getContext?.();
  while(list.length&&!gl?.isContextLost?.()){
    try{drawOnce(game,list.splice(0,12))}catch(e){console.warn("Scenery warm-up",e)}
    gl?.flush?.();
    await new Promise(done=>setTimeout(done,0));
  }
}
