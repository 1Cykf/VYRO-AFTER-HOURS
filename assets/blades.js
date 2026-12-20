// Base height, base depth and change in height/depth along the screen.
// Native cabins already have blades. CKP4 cabins need the moving geometry.
const screens={
  0:[1.39,-1.58,.49,.58],1:[1.47,-1.64,.46,.62],2:[1.27,-.89,.72,.16],
  9:[.776,-1.39,.273,.86],10:[1.46,-.824,.407,.23],11:[1.266,-1.34,.49,.62],
  12:[0.889,-0.753,0.282,0.205],13:[.83,-.712,.30,.19],14:[1.185,-.765,.36,.13],
  15:[0.962,-1.037,0.346,0.399],16:[0.68,-0.89,0.442,0.38],17:[0.79,-0.741,0.2,0.39],18:[0.666,-0.771,0.47,0.65],
  19:[0.79,-0.907,0.39,0.541],20:[0.84,-1.046,0.362,0.685],21:[0.942,-1.08,0.317,0.636],22:[0.938,-0.91,0.31,0.542],
  23:[0.781,-0.726,0.26,0.513],24:[0.544,-1.197,0.472,0.65],25:[1.355,-0.826,0.4,0.247],26:[1.366,-0.805,0.409,0.376],
  27:[0.744,-1.215,0.309,0.72],28:[0.767,-0.873,0.461,0.457],29:[0.729,-0.874,0.368,0.619],30:[0.957,-0.632,0.258,0.556],
  31:[0.67,-1.177,0.22,0.415],32:[1.307,-1.094,0.461,0.598],33:[0.987,-0.636,0.259,0.575],34:[0.708,-1.15,0.255,0.65],
  35:[0.932,-1.008,0.337,0.428],36:[1.029,-1.183,0.319,0.612],37:[.878,-.645,.206,.385]
};
// Narrow screens: left and right pivot as [across, height], then blade scale.
const narrow={13:[[-.56,.820],[-.02,.832],.82],14:[[-.53,1.120],[.04,1.180],.72]};
export function fitBlades(model,id,Attribute){
  const g=model.cabin;
  if(!screens[id])return model;
  const [y,z,dy,dz]=screens[id],base=g.attributes.position.count;
  const extra={position:[],normal:[],uv:[],finish:[]},indices=[];
  const depth=Math.hypot(dy,dz),fit=narrow[id];
  for(const side of [0,1]){
    const [pivot,foot]=fit?fit[side]:[side?-.032:-.635,y],scale=fit?fit[2]:1;
    for(const blade of [0,1]){
      const first=base+extra.position.length/3;
      const width=blade?.009:.006;
      for(const distance of blade?[.22,.716]:[.008,.47])for(const edge of [-width,width]){
        extra.position.push(pivot,foot,z);
        extra.normal.push(0,Math.round(127*dz/depth),-Math.round(127*dy/depth));
        extra.uv.push(distance*scale,edge+(blade?.025:0));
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
