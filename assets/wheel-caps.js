// Rolls-Royce centre caps are weighted, so the badge stays upright while the
// wheel turns around it. The letters are a loose piece of the wheel mesh.
const ROLLS=36;

export function splitCap(data){
  if(data.variant!==ROLLS||data.lite||data.cap!==undefined)return data.cap??null;
  const g=data.wheel,p=g.attributes.position.array,tag=g.attributes.finish.array,all=g.index.array;
  const badge=i=>tag[i*2]===5&&p[i*3]>.09&&Math.hypot(p[i*3+1],p[i*3+2])<.04;
  const wheel=[],cap=[];
  for(let k=0;k<all.length;k+=3){
    const face=[all[k],all[k+1],all[k+2]];
    (face.every(badge)?cap:wheel).push(...face);
  }
  return data.cap=cap.length?{wheel:new Uint32Array(wheel),cap:new Uint32Array(cap)}:null;
}

export function fitCaps(car,{Mesh,Geometry,Attribute}){
  const {data}=car,split=splitCap(data);
  if(!split)return;
  if(!data.capGeometry){
    const g=data.capGeometry=new Geometry();
    for(const name of ['position','normal','finish'])g.setAttribute(name,data.wheel.attributes[name]);
    g.setIndex(new Attribute(split.cap,1));
    g.boundingSphere=data.wheel.boundingSphere;
    data.wheel.setIndex(new Attribute(split.wheel,1));
  }
  for(const rim of car.rims){
    const cap=new Mesh(data.capGeometry,rim.material);
    cap.name='Upright centre cap';
    rim.userData.cap=cap;
    rim.add(cap);
  }
}

// Left wheels are turned half round, so their spin reads the other way.
export function levelCap(rim){
  const {cap}=rim.userData;
  if(!cap)return;
  cap.rotation.x=-rim.rotation.x*Math.sign(rim.scale.x);
  cap.material=rim.material;
  cap.layers.mask=rim.layers.mask;
}
