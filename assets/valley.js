// The route has two roads: Autumn Valley (0) and Sakura Pass (1). A tunnel at the
// end of the torii road joins them.
// `road` is set while the Sakura centreline, with its own bends, is laid out.
// `city` is "bay" on the Bay Expressway "aurora" on Aurora Pass and "furka" on the Furka Pass, whose stations
// have nothing to do with these.
export const valley={to:0,bloom:0,road:false,city:false};
export const valleyNames=["Autumn Valley","Sakura Pass"];

export function setValley(to){valley.to=valley.bloom=to?1:0}
