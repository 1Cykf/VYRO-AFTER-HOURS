// Layout and navigation for the pause menu.
const GROUPS=[
  ['Drive',['standings','roam','drift','race','trial','bookmark','route','splits','duo-regroup']],
  ['Car & world',['garage','walkToggle','changeValley','lobby','photo']],
  ['Game',['settings','driver','controls']],
];

// Takes the menu's flat list of rows and sorts them into titled groups.
// Resume and the restart beside it stay apart, in the corner. Anything not named
// above (leave, end) lands last, in "Game".
export function groupRows(html){
  const rows=new Map();
  for(const [row,action] of html.matchAll(/<button class="row" data-action="([^"]+)"[\s\S]*?<\/button>/g))
    if(!rows.has(action))rows.set(action,row);
  const main=['resume','restart','resetDistrict'].filter(a=>rows.has(a)).map(a=>{const row=rows.get(a);rows.delete(a);return row});
  const groups=GROUPS.map(([title,actions])=>[title,actions.filter(a=>rows.has(a)).map(a=>{
    const row=rows.get(a);rows.delete(a);return row;
  })]);
  groups.at(-1)[1].push(...rows.values());
  return '<div class="pauseMain">'+main.join('')+'</div><nav class="pauseNav">'+groups.filter(([,r])=>r.length).map(([title,r])=>
    `<section aria-label="${title.replace('&','&amp;')}"><h2>${title.replace('&','&amp;')}</h2><div class="tiles">${r.join('')}</div></section>`).join('')+'</nav>';
}

const STEP={ArrowUp:[0,-1],ArrowDown:[0,1],KeyS:[0,1],ArrowLeft:[-1,0],KeyA:[-1,0],ArrowRight:[1,0],KeyD:[1,0]};

// Index of the tile a direction key leads to, or -1 when the key is not a direction.
// Boxes are {left,right,top,bottom}; up and down wrap, left and right stop at the edge.
export function nextTile(boxes,index,code){
  const step=STEP[code],from=boxes[index];
  if(!step||!from)return -1;
  const x=b=>(b.left+b.right)/2,y=b=>(b.top+b.bottom)/2;
  const sameRow=(a,b)=>Math.abs(y(a)-y(b))<4;
  if(step[0]){
    let best=index,gap=Infinity;
    boxes.forEach((b,i)=>{const d=(x(b)-x(from))*step[0];if(d>4&&d<gap&&sameRow(b,from)){gap=d;best=i}});
    return best;
  }
  const ahead=boxes.filter(b=>(y(b)-y(from))*step[1]>4);
  const pool=ahead.length?ahead:boxes;
  const edge=pool.reduce((a,b)=>(y(b)-y(a))*step[1]<0?b:a);
  let best=index,gap=Infinity;
  boxes.forEach((b,i)=>{const d=Math.abs(b.left-from.left);if(sameRow(b,edge)&&d<gap){gap=d;best=i}});
  return best;
}
