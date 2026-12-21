// The route has two roads: Autumn Valley (0) and Sakura Pass (1). A tunnel at the
// end of the torii road joins them.
// `road` is set while the Sakura centreline, with its own bends, is laid out.
export const valley={to:0,bloom:0,road:false};
export const valleyNames=["Autumn Valley","Sakura Pass"];

export function setValley(to){valley.to=valley.bloom=to?1:0}
