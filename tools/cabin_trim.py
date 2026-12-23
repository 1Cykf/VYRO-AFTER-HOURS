"""Real materials for cabins that came out of the converter in one flat grey.

Each rule recolours the triangles of one printed colour inside a box of the
cabin and gives them the right finish. Used by fit-wheels.py."""
import numpy as np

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


# (printed colour, how close, where, new colour, new finish); later rules win.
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
    for want, near, where, new, finish in rules:
        s = (np.abs(c - want).max(1) <= near) & (m >= HIDE) & (m <= CLOTH) & where(mid); tally.append(int(s.sum()))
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


def dress(name, cabin, wheel, wheel_scale, sheet):
    spec = CARS[name]; sheet = np.array(sheet)
    at = swatches(sheet, sorted({r[3] for r in spec["cabin"] + spec["wheel"]} | {RAY})); out = []
    for (v, T), rules, k in ((cabin, spec["cabin"], 1.), (wheel, spec["wheel"], wheel_scale)):
        v, T, tally = paint(v, T, v["p"] / 12000. * k, sheet, rules, at); print("  ", tally); out.append([v, T])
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
