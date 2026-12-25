// Garage categories. Every car sits in exactly one, in the order of the tabs.
export const carClasses=[
  ['hyper','Hypercars',[5,34,38,42,44,47,48,49,56,61,62,63,77,84,87,94,96]],
  ['sports','Sports',[3,9,18,19,21,23,28,30,33,39,40,45,54,58,59,60,64,66,68,76,78,79,80,86,88,92,93,95]],
  ['race','Race',[4,20,24,31,37,41,53]],
  ['muscle','Muscle',[15,16,22,29,35,50,51,52,97]],
  ['sedan','Sedans',[36,67,69,70,99]],
  ['suv','SUVs & Trucks',[0,1,2,10,11,25,26,32,71,72,73,74,82,83,91,98,100]],
  ['classic','Classics',[12,13,14,46,55,57,75,90]],
  ['concept','Concepts',[17,27,43,65,81,85,89]],
];
const keys=['all',...carClasses.map(([key])=>key)];

export const classOf=id=>carClasses.find(([,,ids])=>ids.includes(id));
export const nextClass=(key,step)=>keys[(Math.max(0,keys.indexOf(key))+step+keys.length)%keys.length];

// The cars of one category, in the order given. No category means every car.
export function classCars(order,key){
  const ids=carClasses.find(([k])=>k===key)?.[2];
  return ids?order.filter(id=>ids.includes(id)):order;
}

// Show a category and return the card to highlight: the car in use, else the first.
export function showClass(menu,order,key){
  menu.carClass=keys.includes(key)?key:'all';
  return Math.max(0,classCars(order,menu.carClass).indexOf(menu.app.state.carId));
}

// Open the garage on the last category, unless the car in use is not in it.
export function openClass(menu,order){
  const kept=classCars(order,menu.carClass).includes(menu.app.state.carId);
  return showClass(menu,order,kept?menu.carClass:'all');
}
