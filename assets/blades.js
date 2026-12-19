// Base height, base depth and change in height/depth along the screen.
// Native cabins already have blades. CKP4 cabins need the moving geometry.
const screens={
  0:[1.39,-1.58,.49,.58],1:[1.47,-1.64,.46,.62],2:[1.27,-.89,.72,.16],
  9:[.776,-1.39,.273,.86],10:[1.46,-.824,.407,.23],11:[1.266,-1.34,.49,.62],
  12:[.845,-.77,.34,.32],13:[.81,-.70,.33,.28],14:[1.14,-.75,.40,.13]
};
export function fitBlades(model,id,Attribute){
  const g=model.cabin;
  if(!screens[id])return model;
  const [y,z,dy,dz]=screens[id],base=g.attributes.position.count;
  const extra={position:[],normal:[],uv:[],finish:[]},indices=[];
  const depth=Math.hypot(dy,dz);
  for(const side of [0,1]){
    const pivot=side?-.032:-.635;
    for(const blade of [0,1]){
      const first=base+extra.position.length/3;
      const width=blade?.009:.006;
      for(const distance of blade?[.22,.716]:[.008,.47])for(const edge of [-width,width]){
        extra.position.push(pivot,y,z);
        extra.normal.push(0,Math.round(127*dz/depth),-Math.round(127*dy/depth));
        extra.uv.push(distance,edge+(blade?.025:0));
        extra.finish.push(96+side+blade*2,.54,0);
      }
      indices.push(first,first+1,first+2,first+1,first+3,first+2);
    }
  }
  for(const [key,more] of Object.entries(extra)){
    const attr=g.attributes[key],old=attr.array;
    const data=new old.constructor(old.length+more.length);
    data.set(old);data.set(more,old.length);
    g.setAttribute(key,new Attribute(data,attr.itemSize,attr.normalized));
  }
  const data=new Uint32Array(g.index.count+indices.length);
  data.set(g.index.array);data.set(indices,g.index.count);g.setIndex(new Attribute(data,1));
  return model;
}
