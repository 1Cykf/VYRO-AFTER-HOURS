#!/usr/bin/env python3
"""Detail the nose and tail of the 1965 Pontiac GTO, after fix-gto-lamps.py.

Tail: fine chrome ribs over black run the full width, with the red lamps
behind their outer ends; PONTIAC and GTO lettering; clear reversing lamps.
Nose: silver-lined grilles with horizontal bars and a GTO badge, ribbed
sealed-beam headlamps, and ribbed amber lamps in the bumper.

  python3 tools/finish-gto.py models/pontiac-gto.car models/pontiac-gto-lite.car
"""
import struct
import sys

import numpy as np

GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, RED_LENS, TAIL, HEADLAMP, CREAM, AMBER, CLEAR, ORANGE = 2, 3, 4, 5, 7, 8, 10, 11, 13, 23, 24

# The rear panel seen from above, middle to right-hand corner: x at the foot
# and head of the panel, then z at the foot and head.
PANEL = np.array([(0, 0, 2.577, 2.561), (.032, .032, 2.574, 2.558), (.381, .381, 2.550, 2.534), (.614, .614, 2.531, 2.517),
                  (.717, .717, 2.523, 2.509), (.763, .763, 2.521, 2.507), (.783, .783, 2.525, 2.511), (.797, .797, 2.534, 2.522),
                  (.841, .842, 2.586, 2.570), (.855, .855, 2.595, 2.580), (.868, .867, 2.592, 2.574), (.878, .877, 2.580, 2.564),
                  (.889, .888, 2.557, 2.542), (.898, .895, 2.460, 2.458)])
FOOT, HEAD = .6655, .7185

def arc(cx, cy, rx, ry, a, b, n=15):
    w = np.radians(np.linspace(a, b, n)); return [(cx + rx * np.cos(q), cy + ry * np.sin(q)) for q in w]


LETTERS = {'P': [[(0, 0), (0, 1), (.62, 1), *arc(.62, .735, .33, .265, 90, -90, 9), (0, .47)]],
           'O': [arc(.5, .5, .5, .5, 0, 360, 25)],
           'N': [[(0, 0), (0, 1)], [(0, 1), (1, 0)], [(1, 0), (1, 1)]], 'T': [[(0, 1), (1, 1)], [(.5, 1), (.5, 0)]], 'I': [[(.5, 0), (.5, 1)]],
           'A': [[(0, 0), (.5, 1)], [(.5, 1), (1, 0)], [(.2, .36), (.8, .36)]],
           'C': [arc(.5, .5, .5, .5, 42, 318, 21)],
           'G': [[*arc(.5, .5, .5, .5, 42, 352, 23), (1, .47)], [(1, .47), (.58, .47)]],
           '6': [arc(.5, .3, .46, .3, 0, 360, 21), arc(.62, .3, .58, .7, 180, 88, 11)],
           '5': [[(.9, 1), (.14, 1)], [(.14, 1), (.08, .55)], arc(.46, .33, .48, .33, 140, -140, 19)]}

class Parts:
    def __init__(self, k):
        self.k, self.V, self.T, self.n, self.shade = k, [], [], 0, 255

    def grid(self, G, tag, out, sides=(1, -1)):
        """Rows of points as a smooth surface that faces `out`."""
        nu, nv = G.shape[:2]
        i = np.arange(nu * nv).reshape(nu, nv)
        a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
        T = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]); P = G.reshape(-1, 3)
        f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        out = np.broadcast_to(out, G.shape).reshape(-1, 3)
        if (f * out[T].mean(1)).sum() < 0: T, f = T[:, ::-1], -f
        N = np.zeros_like(P)
        for j in range(3): np.add.at(N, T[:, j], f)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        for s in sides:
            m = np.array([s, 1, 1]); v = np.zeros((len(P), 8), np.int64)
            v[:, :3], v[:, 3:6], v[:, 6], v[:, 7] = np.round(P * m * self.k), np.round(N * m * 32767), tag, self.shade
            self.V.append(v); self.T.append((T if s > 0 else T[:, ::-1]) + self.n); self.n += len(P)

    def rod(self, path, r, tag, out, segs=8, sides=(1, -1), closed=False, flat=1.):
        p = np.asarray(path, float)
        t = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        v = out - t * (t * out).sum(1, keepdims=True); v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        u = np.cross(t, v); a = np.linspace(0, 2 * np.pi, segs + 1)
        off = np.cos(a)[None, :, None] * u[:, None] + flat * np.sin(a)[None, :, None] * v[:, None]
        G = p[:, None] + r * off
        if closed: G, off = np.concatenate([G, G[:1]]), np.concatenate([off, off[:1]])
        self.grid(G, tag, off, sides)

    def write(self, text, at, size, gap, r, tag, out, right=1, lite=False):
        """Letters as raised bars. at(x, y) places a point; `right` is the
        way x runs for someone reading them."""
        w, h = size
        x = -(len(text) * (w + gap) - gap) / 2
        for ch in text:
            for line in LETTERS.get(ch, []):
                P = np.array([at(right * (x + a * w), (b - .5) * h) for a, b in line])
                ends = [(P[i] - P[j]) / np.linalg.norm(P[i] - P[j]) * r * .8 for i, j in ((0, 1), (-1, -2))]
                P[0] += ends[0]; P[-1] += ends[1]
                if lite and len(P) > 9: P = P[np.unique(np.linspace(0, len(P) - 1, 9).astype(int))]
                self.rod(P, r, tag, np.asarray(out, float), 5 if lite else 8, (1,), flat=.8)
            x += w + gap


def fix(path):
    lite = "-lite" in path
    b = open(path, "rb").read()
    k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28)
    V = np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8).copy()
    T = np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64)
    rest = b[36 + nv * 16 + ni * 4:]
    P, tag = V[:, :3] / k, V[T[:, 0], 6]
    if (tag == ORANGE).any():
        print(path, "already finished"); return
    Q = P[T]; lo, hi = Q.min(1), Q.max(1); X = np.abs(Q[:, :, 0]).max(1); x0 = np.abs(Q[:, :, 0]).min(1)

    # What the new parts replace.
    ribs = (tag == CHROME) & (lo[:, 1] > .6705) & (hi[:, 1] < .7145) & (hi[:, 1] - lo[:, 1] < .024) & (lo[:, 2] > 2.455) & (X < .905)
    lens = (tag == TAIL) & (lo[:, 1] > .44)
    front = hi[:, 2] < -2.3
    beam = front & np.isin(tag, (HEADLAMP, CLEAR)) | front & (tag == CHROME) & (x0 > .716) & (X < .8515) & (hi[:, 2] < -2.41) & (lo[:, 2] > -2.4865) & (
        (lo[:, 1] > .5065) & (hi[:, 1] < .6402) | (lo[:, 1] > .6665) & (hi[:, 1] < .8))
    amber = front & (tag == AMBER)
    drop = ribs | lens | beam | amber
    # The bonnet scoop's openings are dark, not mirrors.
    scoop = (tag == CHROME) & (X < .145) & (lo[:, 1] > .89) & (hi[:, 1] < .917) & (lo[:, 2] > -1.99) & (hi[:, 2] < -1.91)
    V[T[scoop].ravel(), 6] = MATTE_BLACK
    new = Parts(k)

    # ------------------------------------------------------------- tail
    seg = np.r_[0, np.cumsum(np.hypot(np.diff(PANEL[:, 0]), np.diff(PANEL[:, 2])))]
    def panel(s, y, lift=0.):
        """Point on the rear panel, s metres from the middle, and its outward direction."""
        s, y = np.broadcast_arrays(np.asarray(s, float), np.asarray(y, float))
        c = [np.interp(s, seg, PANEL[:, j]) for j in range(4)]; v = (y - FOOT) / (HEAD - FOOT)
        e = .004
        tx, tz = (np.interp(s + e, seg, PANEL[:, j]) - np.interp(s - e, seg, PANEL[:, j]) for j in (0, 2))
        n = np.stack([-tz, np.hypot(tx, tz) * .27, tx], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        p = np.stack([c[0] * (1 - v) + c[1] * v, y, c[2] * (1 - v) + c[3] * v], -1)
        return p + n * np.asarray(lift)[..., None], n
    at_x = lambda x: np.interp(x, PANEL[:, 0], seg)
    inner, lit, end = at_x(.622), at_x(.632), seg[-1] - .002
    # Stations: every bend of the panel and a point each side of it.
    bends = seg[(seg > 0)]
    def run(a, b, extra=0):
        s = np.r_[a, b, bends, bends - .003, bends + .003, np.linspace(a, b, 2 + extra)]
        return np.unique(np.round(s[(s >= a) & (s <= b)], 5))
    def strip(a, b, y0, y1, lift, t):
        g, n = panel(run(a, b)[:, None], np.linspace(y0, y1, 2)[None], lift); new.grid(g, t, n)
    strip(0, inner, FOOT, HEAD, .0022, MATTE_BLACK)
    strip(inner, end, FOOT, HEAD, .0014, RED_LENS)          # deep red glass
    # Lamp glass: shallow upright flutes, side by side, that carry the light.
    pitch, wide = (.022, .0111) if lite else (.0105, .00535)
    for s in np.arange(lit + pitch / 2, end - .003, pitch):
        t = np.linspace(-1, 1, 3)
        g, n = panel(s + wide * t[:, None], np.linspace(FOOT + .002, HEAD - .002, 2)[None], (.0022 + .0016 * (1 - t ** 2))[:, None])
        new.grid(g, TAIL, n)
    # Chrome ribs across the whole car.
    count = 5 if lite else 8
    for i in range(count):
        y = FOOT + (HEAD - FOOT) * (i + .5) / count
        h = (HEAD - FOOT) / count * .25
        prof = np.array([(-1., .002), (-.92, .0085), (-.45, .0108), (.45, .0108), (.92, .0085), (1., .002)])
        if lite: prof = prof[[0, 1, 4, 5]]
        s = np.r_[-run(0, end)[:0:-1], run(0, end)]
        g, n = panel(np.abs(s)[:, None], y + h * prof[None, :, 0], prof[None, :, 1])
        m = np.where(s < 0, -1, 1)[:, None, None] * [1, 0, 0] + np.array([0, 1, 1])
        new.grid(g * m, CHROME, n * m, (1,))
    # Upright bars that part the lamps from the panel and close their ends.
    for s in (inner, end):
        g, n = panel(np.array([s - .0026, s - .0022, s + .0022, s + .0026])[:, None], np.array([[FOOT, HEAD]]), np.array([.001, .0122, .0122, .001])[:, None])
        new.grid(g, CHROME, n)
    # Lettering stands on the ribs.
    y = (FOOT + HEAD) / 2 + .001
    def on_panel(x, dy):
        p, _ = panel(at_x(abs(x)), y + dy, .0135); return p * [np.sign(x) or 1, 1, 1]
    new.write("PONTIAC", on_panel, (.027, .026), .030, .0021, CREAM, (0, .27, 1), lite=lite)
    # GTO on the right of the boot lid, laid on the paint.
    paint = np.where((tag == 0) & (lo[:, 2] > 2.2) & (X < .8))[0]
    def hit(x, y):
        A, B, C = (Q[paint][:, j] for j in range(3)); d = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1])
        d = np.where(np.abs(d) < 1e-12, np.inf, d)
        u = ((B[:, 1] - C[:, 1]) * (x - C[:, 0]) + (C[:, 0] - B[:, 0]) * (y - C[:, 1])) / d
        w = ((C[:, 1] - A[:, 1]) * (x - C[:, 0]) + (A[:, 0] - C[:, 0]) * (y - C[:, 1])) / d
        ok = np.isfinite(d) & (u > -1e-4) & (w > -1e-4) & (u + w < 1.0001)
        return (u * A[:, 2] + w * B[:, 2] + (1 - u - w) * C[:, 2])[ok].max()
    new.write("GTO", lambda x, dy: np.array([.50 + x, .800 + dy, hit(.50 + x, .800 + dy) + .004]), (.034, .021), .012, .0023, CHROME, (0, .2, 1), lite=lite)
    # Reversing lamps in the bumper: ribbed clear glass in place of red discs.
    c, ey, n = np.array([.701, .4785, 2.5235]), np.array([0, .885, .466]), np.array([0, -.466, .885])
    a = np.linspace(0, 2 * np.pi, 13 if lite else 33)
    ring = lambda r, up: c + r * (np.cos(a)[:, None] * [1, 0, 0] + np.sin(a)[:, None] * ey) + n * up
    new.grid(np.stack([ring(.0265 * q, .003 + .006 * (1 - q * q)) for q in (1, .75, .45, .02)]), HEADLAMP, n)
    for q in (() if lite else (.92, .72, .52, .32)): new.rod(ring(.0265 * q, .0034 + .006 * (1 - q * q))[:-1], .0008, METAL, n, 5, closed=True)
    new.rod(ring(.0275, .003)[:-1], .0028, CHROME, n, 5 if lite else 8, closed=True)
    # Number plate.
    if not lite: new.write("GTO 65", lambda x, dy: np.array([x, .462 + dy, 2.5595 - (.462 + dy - .391) * .0]), (.026, .060), .013, .0030, MATTE_BLACK, (0, 0, 1))

    # ------------------------------------------------------------- nose
    out = np.array([0, 0, -1.])
    face = lambda x, y, back=0.: np.stack(np.broadcast_arrays(x, y, -(2.564 + (np.asarray(y) - .583) * .32) + (np.asarray(x) - .069) * .204 + back), -1)
    # Opening of each grille as a rounded box, and the silver lining that
    # slopes in from it to the bars.
    def box(x0, x1, y0, y1, r, m):
        q = []
        for cx, cy, s in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            w = np.radians(s + np.linspace(0, 90, m)); q.append(np.stack([cx + r * np.cos(w), cy + r * np.sin(w)], 1))
        q = np.concatenate(q); return np.concatenate([q, q[:1]])
    m = 3 if lite else 6
    A, B = box(.0655, .6865, .5640, .6985, .018, m), box(.100, .674, .604, .676, .010, m)
    rows = [(A, .004), (A * .94 + B * .06, .0060), (A * .06 + B * .94, .043), (B, .047)]
    new.shade = 120
    new.grid(np.stack([face(q[:, 0], q[:, 1], d) for q, d in rows]), METAL, out)
    new.shade = 255
    new.rod(face(B[:-1, 0], B[:-1, 1], .045), .0024, CHROME, out, 5 if lite else 8, closed=True)
    xs = np.array([.098, .674])
    new.grid(face(xs[:, None], np.array([[.602, .678]]), .062), MATTE_BLACK, out)
    bars = 6 if lite else 11
    for i in range(bars):
        y = .604 + .072 * (i + .5) / bars; h = .072 / bars * .30
        new.grid(face(xs[:, None], y + h * np.array([[-1, -.9, .1, .9, 1]]), np.array([[.060, .049, .046, .049, .060]])), MATTE_BLACK, out)
        new.grid(face(xs[:, None], y + h * np.array([[.15, .75]]), np.array([[.0452, .0472]])), GLOSS_BLACK, out)
    for x in (() if lite else (.215, .330, .445, .560)):
        new.grid(face(np.array([x - .0014, x + .0014])[:, None], np.array([[.604, .676]]), .0535), GLOSS_BLACK, out)
    new.write("GTO", lambda x, dy: face(-(.545 - x), .6385 + dy, 0.) * [1, 1, 0] + [0, 0, face(.545 - x, .6385 + dy, .040)[2]], (.036, .032), .020, .0030, CREAM, out, right=-1, lite=lite)

    # Sealed beams: ribbed reflector, shielded bulb, clear front.
    R, rib = .0655, .0062
    for cx, cy, cz in ((.7836, .5732, -2.4540), (.7848, .7334, -2.4886)):
        put = lambda x, y, up: np.stack(np.broadcast_arrays(cx + x, cy + y, cz - up), -1)
        sink = lambda x, y: -.005 - .036 * np.clip(1 - (x * x + y * y) / R ** 2, 0, 1)
        wave = lambda x: np.abs(np.sin(np.pi * x / rib))
        def column(x, t, lift, trim=1., n=17):
            h = np.sqrt(np.clip(R * R - x * x, 0, None)) * trim
            g = h[:, None] * np.linspace(-1, 1, 7 if lite else n)[None]
            new.grid(put(x[:, None], g, sink(x[:, None], g) + (lift(x) if callable(lift) else lift + 0 * x)[:, None]), t, out)
        column(np.linspace(-R, R, 15 if lite else 121), CHROME, lambda x: (0 if lite else .0008) * wave(x))
        for i in range(-11, 11, 2 if lite else 1):
            x = (i + .5) * rib; e = abs(x) / R
            if e > .93: continue
            w = (.0012 - .0005 * e) * (1.7 if lite else 1)
            column(x + np.linspace(-w, w, 3), HEADLAMP, .0014, .93, 11)
        a = np.linspace(0, 2 * np.pi, 13 if lite else 41)
        dome = lambda r, up, tall, steps: np.stack([put(r * np.sin(q) * np.cos(a), r * np.sin(q) * np.sin(a), up + tall * np.cos(q)) for q in np.linspace(np.pi / 2, .02, steps)])
        new.grid(dome(.012, -.024, .010, 3 if lite else 6), CHROME, out)
        new.rod(put(R * np.cos(a), R * np.sin(a), 0.)[:-1], .0036, CHROME, out, 6 if lite else 9, closed=True)
        if lite: continue
        q = np.linspace(1, .02, 7)
        new.grid(np.stack([put(.064 * r * np.cos(a), .064 * r * np.sin(a), .001 + .011 * (1 - r * r)) for r in q]), CLEAR, out)

    # Bumper lamps: ribbed amber glass in a bright rim.
    lamp = lambda x, y, up: np.stack(np.broadcast_arrays(x, y, -2.456 + (np.asarray(x) - .555) * .1636 - up), -1)
    e = box(.5555, .6645, .3875, .4255, .010, m); mid = np.array([.61, .4065])
    new.grid(np.stack([lamp(*(mid + (e - mid) * q).T, u) for q, u in ((1, 0), (.96, .004), (.80, .0066), (.4, .0080), (.02, .0082))]), AMBER, out)
    for x in np.linspace(.572, .648, 5 if lite else 11):
        new.grid(lamp(x + np.array([-.0009, .0009])[:, None], np.linspace(.3925, .4205, 5)[None], np.array([[.0052, .0080, .0088, .0080, .0052]])), ORANGE, out)
    new.rod(lamp(e[:-1, 0], e[:-1, 1], .001), .0026, CHROME, out, 5 if lite else 8, closed=True)

    # New vertices go first: the game finds the calipers at the end of the list.
    V = np.concatenate([*new.V, V]).astype("<i2")
    T = np.concatenate([*new.T, T[~drop] + new.n]).astype("<u4")
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(V), T.size) + V.tobytes() + T.tobytes() + rest)
    print(path, f"{ribs.sum()} ribs, {lens.sum()} lens, {beam.sum()} headlamp and {amber.sum()} amber faces replaced; now {len(T)} triangles, {len(V)} vertices")


for name in sys.argv[1:]:
    fix(name)
