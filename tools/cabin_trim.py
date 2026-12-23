"""Real materials for cabins that came out of the converter in one flat grey.

Each rule recolours the triangles of one printed colour inside a box of the
cabin and gives them the right finish. Used by fit-wheels.py."""
import os

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HIDE, PLASTIC, GLOSS, METAL, CLOTH = 90, 91, 92, 93, 94
MAP = 21
TILE = 32
ANY = (-9, 9)


def box(x=ANY, y=ANY, z=ANY, wide=False):
    """Triangles whose middle is in the box; `wide` measures x from the car's centre."""
    def test(mid):
        a = np.abs(mid[:, 0]) if wide else mid[:, 0]
        return (a > x[0]) & (a < x[1]) & (mid[:, 1] > y[0]) & (mid[:, 1] < y[1]) & (mid[:, 2] > z[0]) & (mid[:, 2] < z[1])
    return test


def console(P, T):
    """Whole parts that belong to the columns either side of the centre stack."""
    w = np.unique(np.round(P * 4000).astype(int), axis=0, return_inverse=True)[1].reshape(-1)[T]
    g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2)
    k = connected_components(g, False)[1][w[:, 0]]; q = P[T]; n = k.max() + 1; lo, hi = np.full((n, 3), 9.), np.full((n, 3), -9.)
    for a in range(3): np.minimum.at(lo[:, a], k, q[..., a].min(1)); np.maximum.at(hi[:, a], k, q[..., a].max(1))
    ok = (lo[:, 0] > -.235) & (hi[:, 0] < .235) & (lo[:, 1] > .72) & (hi[:, 1] < 1.27) & (hi[:, 2] < .45) & (np.abs(lo + hi)[:, 0] > .28)
    return ok[k]


# (printed colour, how close, where, new colour, new finish[, old finish]); later rules win.
RED, BLACK = (178, 26, 22), (30, 30, 32)
CARS = {
    "amg-g63": {
        "cabin": [
            ((42, 42, 42), 6, box(z=(-1.1, 1)), BLACK, HIDE),
            ((41, 43, 36), 4, box(y=(1.3, 2)), (136, 132, 126), CLOTH),
            ((42, 42, 42), 6, box(y=(1.3, 2), x=(.6, 1), wide=True), (136, 132, 126), CLOTH),
            ((42, 42, 42), 6, box(y=(0, .76)), (40, 40, 43), CLOTH),
            ((55, 26, 8), 14, box(), RED, HIDE),
            ((42, 42, 42), 6, box(x=(.66, .9), y=(.76, 1.185), z=(-.62, .3), wide=True), RED, HIDE),
            ((42, 42, 42), 6, box(x=(-.70, .70), y=(.80, 1.075), z=(-.9, -.48)), RED, HIDE),
            ((32, 32, 32), 6, box(x=(.17, .70), y=(.80, 1.075), z=(-.9, -.48)), RED, HIDE),
            ((42, 42, 42), 6, box(x=(-.17, .17), y=(.86, 1.05), z=(-.12, .5)), RED, HIDE),
            ((32, 32, 32), 6, box(x=(-.72, .5), y=(1.09, 1.35), z=(-.85, -.5)), (17, 17, 19), GLOSS),
            ((126, 126, 126), 9, box(y=(.6, 1.5), z=(-.95, .5)), (205, 207, 210), METAL),
        ],
        "wheel": [((126, 126, 126), 9, box(), (205, 207, 210), METAL), ((42, 42, 42), 8, box(), BLACK, HIDE)],
        "glow": True,
    },
    "trans-am": {
        "cabin": [
            ((1, 1, 1), 5, box(y=(.6, 1.3)), (44, 44, 47), CLOTH),
            ((50, 39, 33), 9, box(), (172, 174, 178), GLOSS),
            ((31, 29, 30), 4, box(y=(.05, .66), z=(-1, .75)), (112, 115, 120), METAL),
            ((62, 60, 60), 5, box(x=(-.2, .2)), (196, 198, 200), METAL),
            ((12, 13, 11), 8, box(y=(.15, 1), z=(-.2, .62)), (46, 46, 50), CLOTH),
            ((125, 117, 118), 9, box(x=(-.72, -.5), y=(.67, .75), z=(-.46, -.42)), (30, 30, 32), PLASTIC),
        ],
        "wheel": [],
        "screen": ((-.17, .17), (.68, .84), (-.36, -.19)),
    },
}
RAY = (255, 46, 30)
TAN = (126, 76, 48)
CARS["land-cruiser-300"] = {
    # Light grey leather becomes saddle tan in the picture itself, so its grain and
    # perforation stay. The flat beige and the painted columns get their own colours.
    "tint": ((178, 200), TAN),
    "cabin": [
        ((186, 160, 124), 16, box(), (150, 143, 133), CLOTH),
        ((186, 160, 124), 16, box(y=(0, 1.12)), (34, 32, 31), CLOTH),
        ((65, 57, 39), 14, box(), (38, 36, 35), PLASTIC, PLASTIC),
        ((190, 190, 190), 12, console, (176, 178, 181), METAL),
    ],
    "wheel": [],
}
# Where the live map goes: the flat face of the car's own centre screen inside a box
# (x, y, z), cut to `clip` (x, y) where the face is larger than the display. None: the car
# has no such screen, and the slab the converter had hung over its dash just goes.
SCREENS = {
    "aston-valour": {"at": ((-.12, .12), (.84, .99), (-.26, -.19))},
    "aston-valiant": {"at": ((-.12, .12), (.86, 1.02), (-.27, -.19))},
    "rolls-royce-ghost": {"at": ((-.15, .22), (.955, 1.06), (-.86, -.70)), "size": (.205, .080), "bezel": .005, "wipe": ((.25, .57), (.94, 1.09), (-.865, -.78))},
    "bentley-continental-gt": {"at": ((-.14, .14), (.73, .95), (-.60, -.46)), "clip": ((-.108, .108), (.750, .884)), "bezel": .004, "level": True},
    "challenger-hellcat": {"at": ((-.11, .11), (.76, .90), (-.52, -.41))},
    "amg-g63": {"at": ((-.56, .15), (1.26, 1.40), (-.67, -.61)), "clip": ((-.150, .112), (1.272, 1.384))},
    "ford-bronco": {"at": ((-.21, .21), (1.19, 1.44), (-.49, -.44)), "clip": ((-.134, .134), (1.200, 1.366))},
    "land-cruiser-300": {"at": ((-.17, .17), (1.26, 1.41), (-.66, -.62)), "clip": ((-.158, .158), (1.284, 1.402))},
    "bentley-batur": {"at": ((-.19, .17), (.82, .96), (-.56, -.47)), "clip": ((-.160, .160), (.832, .944))},
    "apollo-evo": None, "skyline-r33-lm": None, "chevelle-recoil": None, "mazda-rx7-tcp": None, "supra-bomex": None,
}


def colours(v, T, sheet):
    h, w = sheet.shape[:2]; uv = (v["uv"][T] / 8192.).mean(1)
    return sheet[np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)].astype(int)


def swatches(sheet, wanted):
    """Paint a tile of every new colour in an empty corner; return its uv centre."""
    h, w = sheet.shape[:2]; at = {}; y = h - TILE; x = w - TILE * len(wanted)
    assert np.ptp(sheet[y:, x:].reshape(-1, 3).astype(int), 0).max() < 6, "no room for swatches"
    for k, c in enumerate(wanted):
        sheet[y:, x + k * TILE:x + (k + 1) * TILE] = c
        at[c] = np.round(np.array([x + (k + .5) * TILE, y + TILE / 2]) / (w, h) * 8192).astype(np.int16)
    return at


def paint(v, T, P, sheet, rules, at):
    """Give whole triangles a swatch. Corners are split where the trim changes."""
    c = colours(v, T, sheet); mid = P[T].mean(1); m = v["m"][T[:, 0]]; q = v[T]; tally = []
    for want, near, where, new, finish, *was in rules:
        s = (np.abs(c - want).max(1) <= near) & (m >= HIDE) & (m <= CLOTH) & (where(P, T) if where is console else where(mid))
        if was: s &= m == was[0]
        tally.append(int(s.sum()))
        q["uv"][s] = at[new]; q["m"][s] = finish
    u, i = np.unique(q.reshape(-1).view(np.dtype((np.void, v.dtype.itemsize))), return_inverse=True)
    return u.view(v.dtype), i.reshape(-1, 3), tally


def strip(v, T, P, line, uv, radius=.0022):
    """A thin light line along points `line`."""
    line = np.asarray(line); a = np.linspace(0, 2 * np.pi, 7)[:-1]; way = np.gradient(line, axis=0); way /= np.linalg.norm(way, axis=1)[:, None]
    side = np.cross(way, [0, 1, 0]); side /= np.linalg.norm(side, axis=1)[:, None]; up = np.cross(side, way)
    n = side[:, None] * np.cos(a)[None, :, None] + up[:, None] * np.sin(a)[None, :, None]; p = line[:, None] + n * radius
    g = np.zeros(p.shape[0] * 6, v.dtype); g["p"] = np.round(p.reshape(-1, 3) * 12000); g["n"] = np.round(n.reshape(-1, 3) * 127); g["m"] = GLOSS; g["uv"] = uv; g["o"] = 255
    i, k = np.meshgrid(np.arange(len(line) - 1), np.arange(6), indexing="ij"); i, k = i.ravel(), k.ravel(); j = (k + 1) % 6
    t = np.r_[np.c_[i * 6 + k, i * 6 + j, i * 6 + 6 + j], np.c_[i * 6 + k, i * 6 + 6 + j, i * 6 + 6 + k]]
    return np.concatenate([v, g]), np.r_[T, t + len(v)]


def edge(P, T, on, axis, bins, low=True):
    """The lower front edge of the marked trim, sampled along an axis."""
    q = P[T[on]].reshape(-1, 3); out = []
    for a, b in zip(bins, bins[1:]):
        s = q[(q[:, axis] >= a) & (q[:, axis] < b)]
        if len(s): out.append(s[s[:, 1].argmin()])
    return np.array(out)


def screen(v, T, P, where):
    """Light the blank display: lay the live map just in front of its glass."""
    q = P[T]; mid = q.mean(1); s = box(*where)(mid); n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); area = np.linalg.norm(n, axis=1)
    s &= (area > 1e-9) & (np.abs(n[:, 2]) > .7 * area); f = np.where(s)[0]; k = f[area[f].argmax()]; d = n[k] / area[k]; d *= np.sign(d[2])
    same = f[np.abs((n[f] / area[f][:, None]) @ d) > .995]; same = same[np.abs((mid[same] - mid[k]) @ d) < .004]
    r = np.cross([0, 1, 0], d); r /= np.linalg.norm(r); u = np.cross(d, r); p = q[same].reshape(-1, 3); a, b = p @ r, p @ u; e = .008
    top = q[f[(area[f] > .2 * area[k]) & (np.abs((n[f] / area[f][:, None]) @ d) > .995)]] @ d  # the clear cover stands in front
    c = [(a.min() + e, b.min() + e), (a.max() - e, b.min() + e), (a.max() - e, b.max() - e), (a.min() + e, b.max() - e)]
    g = np.zeros(4, v.dtype); g["p"] = np.round(np.array([r * i + u * j + d * (top.max() + .0015) for i, j in c]) * 12000)
    g["n"] = np.round(d * 127); g["m"] = MAP; g["o"] = 255; g["uv"] = np.array([(0, 0), (1, 0), (1, 1), (0, 1)]) * 8192
    print("  screen %.3f x %.3f" % (np.ptp(a), np.ptp(b)))
    return np.concatenate([v, g]), np.r_[T, len(v) + np.array([[0, 1, 2], [0, 2, 3]])]


def seat_map(name, v, T):
    """Move the live map from the converter's tilted slab on to the car's own screen."""
    P = v["p"] / 12000.; m = v["m"][T[:, 0]]; q = P[T]; slab = q[m == MAP].reshape(-1, 3)
    if len(slab):
        lo, hi = slab.min(0) - .025, slab.max(0) + .025
        T = T[~((m == MAP) | (m == 5) & ((q > lo) & (q < hi)).all((1, 2)))]
    spec = SCREENS[name]
    if not spec: return v, T
    if "wipe" in spec:  # white scraps of the printed gauges, behind and under the live ones
        from PIL import Image
        sheet = np.asarray(Image.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", f"{name}-cockpit.webp")).convert("RGB"))
        T = T[~(box(*spec["wipe"])(P[T].mean(1)) & (v["m"][T[:, 0]] == PLASTIC) & (np.max([colours(v, T[:, [i] * 3], sheet).min(1) for i in range(3)] + [colours(v, T, sheet).min(1)], 0) > 120))]
    q = P[T]; mid = q.mean(1); n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); area = np.linalg.norm(n, axis=1)
    s = box(*spec["at"])(mid) & (area > 1e-9) & (np.abs(n[:, 2]) > .6 * area); f = np.where(s)[0]; k = f[area[f].argmax()]
    d = n[k] / area[k]; d *= np.sign(d[2])
    par = f[(np.abs((n[f] / area[f][:, None]) @ d) > .99) & (area[f] > .15 * area[k])]; k = par[(mid[par] @ d).argmax()]  # the glass, not what lies behind it
    if spec.get("level"): d[0] = 0; d /= np.linalg.norm(d)
    r = np.cross([0, 1, 0], d); r /= np.linalg.norm(r); u = np.cross(d, r)
    face = f[(np.abs((n[f] / area[f][:, None]) @ d) > .99) & (np.abs((mid[f] - mid[k]) @ d) < .006)]; p = q[face].reshape(-1, 3)
    lo, hi = np.maximum(p.min(0), [a for a, _ in spec["at"]]), np.minimum(p.max(0), [b for _, b in spec["at"]])
    (x0, x1), (y0, y1) = spec.get("clip", ((lo[0] + .004, hi[0] - .004), (lo[1] + .004, hi[1] - .004)))
    if "size" in spec:
        cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, *spec["size"]; x0, x1, y0, y1 = cx - w / 2 * r[0], cx + w / 2 * r[0], cy - h / 2 * u[1], cy + h / 2 * u[1]
    o = np.array([(x0 + x1) / 2, (y0 + y1) / 2, 0.]); o[2] = mid[k][2] - ((o - mid[k])[:2] @ d[:2]) / d[2]
    w, h = (x1 - x0) / r[0], (y1 - y0) / u[1]
    near = np.abs((p - o) @ d).max() if len(p) else 0; out = o + d * (near + .0012)
    def pane(w, h, lift, m):
        g = np.zeros(4, v.dtype); g["p"] = np.round(np.array([out + d * lift + r * a * w / 2 + u * b * h / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) * 12000)
        g["n"] = np.round(d * 127); g["m"] = m; g["o"] = 255; g["uv"] = np.array([(0, 0), (1, 0), (1, 1), (0, 1)]) * (8192 if m == MAP else 0); return g
    two = np.array([[0, 1, 2], [0, 2, 3]]); e = spec.get("bezel", 0)
    if e: T = np.r_[T, len(v) + two]; v = np.concatenate([v, pane(w + 2 * e, h + 2 * e, 0, 5)])
    print(f"  map {w:.3f} x {h:.3f}, shape {w / h:.2f}, facing {d.round(2)}")
    return np.concatenate([v, pane(w, h, .0008 if e else 0, MAP)]), np.r_[T, len(v) + two]


def tint(sheet, light, colour):
    """Dye the plain light grey tiles; small print and shaded metal keep their colour."""
    from scipy.ndimage import binary_closing, binary_dilation, binary_opening
    f = sheet.astype(float); s = (f.mean(2) > light[0]) & (f.mean(2) < light[1]) & (np.ptp(f, 2) < 9)
    s = binary_opening(binary_closing(np.pad(s, 9, mode="edge"), np.ones((7, 7))), np.ones((15, 15)))[9:-9, 9:-9]
    s = binary_dilation(s, np.ones((3, 3))) & (f.mean(2) > 60)
    f[s] = f[s] / np.mean(light) * colour; return np.clip(f, 0, 255).astype(np.uint8)


def centre(v, T, by):
    """Move a seat, wheel and dash that sit to the left to the middle of the tub.

    The parts between the tub's walls below the driver's eyes go right by `by`; the walls,
    pillars, roof and mirror stay. The bolster on the right is copied to fill the gap
    that opens on the left. Every triangle has corners of its own, so none is stretched
    between a part that moves and one that does not."""
    q = v["p"][T] / 12000.; lo, hi = q.min(1), q.max(1)
    s = (lo[:, 0] > -.362) & (hi[:, 0] < .42) & (hi[:, 1] < .815) & (lo[:, 2] > -1.1) & (hi[:, 2] < .75)
    s &= ~((q[..., 0].mean(1) < -.325) & (lo[:, 2] > -.25))  # the left bolster stays
    old = T[s]; new = v[old].reshape(-1); x = q[s].reshape(-1, 3)[:, 0]
    x = x + by * np.interp(x, [-.355, -.30, .20, .40], [0, 1, 1, 0]); new["p"][:, 0] = np.round(x * 12000)
    pad = s & (lo[:, 0] > -.004) & (hi[:, 0] < .19) & (lo[:, 2] > -.20) & (hi[:, 1] < .80)
    twin = new.reshape(-1, 3)[pad[s]][:, ::-1].reshape(-1).copy(); twin["p"][:, 0] *= -1; twin["n"][:, 0] *= -1
    k = len(v); n = len(new); print("  moved", s.sum(), "copied", pad.sum())
    T = np.r_[T[~s], k + np.arange(n).reshape(-1, 3), k + n + np.arange(len(twin)).reshape(-1, 3)]; v = np.concatenate([v, new, twin])
    used, T = np.unique(T, return_inverse=True); return v[used], T.reshape(-1, 3)


def dress(name, cabin, wheel, wheel_scale, sheet):
    spec = CARS[name]; sheet = np.array(sheet)
    plain = sheet.copy()
    if "tint" in spec: sheet = tint(sheet, *spec["tint"])
    at = swatches(sheet, sorted({r[3] for r in spec["cabin"] + spec["wheel"]} | {RAY})); out = []
    for (v, T), rules, k in ((cabin, spec["cabin"], 1.), (wheel, spec["wheel"], wheel_scale)):
        v, T, tally = paint(v, T, v["p"] / 12000. * k, plain, rules, at); print("  ", tally); out.append([v, T])
    v, T = out[0]; P = v["p"] / 12000.
    if spec.get("glow"):
        metal = (v["m"][T[:, 0]] == METAL) & (np.abs(v["uv"][T[:, 0]] - at[(205, 207, 210)]).max(1) < 9); mid = P[T].mean(1)
        for x0, x1 in ((.20, .70),):
            line = edge(P, T, metal & box((x0, x1), (1.07, 1.2), (-.8, -.5))(mid), 0, np.linspace(x0, x1, 14))
            v, T = strip(v, T, P, line + [0, -.002, .003], at[RAY])
        for s in (-1, 1):
            on = metal & (mid[:, 0] * s > .6) & box(y=(.9, 1.2), z=(-.5, .25))(mid)
            line = edge(P, T[:len(on)], on, 2, np.linspace(-.5, .25, 14)); v, T = strip(v, T, P, line + [-.004 * s, -.002, 0], at[RAY])
        out[0] = [v, T]
    if "screen" in spec: out[0] = list(screen(v, T, P, spec["screen"]))
    return out[0], out[1], sheet
