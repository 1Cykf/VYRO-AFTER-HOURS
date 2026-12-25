#!/usr/bin/env python3
"""Finish the Toyota Land Cruiser LC300 VXR.

The size reduction had left the nose, tailgate and bumpers torn and dented. They
are cut away along straight seams and laid again on two smooth surfaces fitted
to the fenders: the barred grille with bent ends, bladed side vents, three
projector lamps over a segmented light bar that turns amber, chrome-framed fog
lamps, a clean tailgate with its plate recess, tail lamps with a light guide
over separate amber and reversing cells, and a bumper with a step, a chrome line
and reflector pockets. The rest of the paint has the dents taken out of its
shading. The light model is made from the full one.

  python3 tools/finish-land-cruiser.py models/land-cruiser-300-lite.car models/land-cruiser-300.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator as Curve
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import (AMBER, BACK, CHROME, CLEAR, CREAM, GLASS, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, PAINT, RED_LENS, TAIL, ellipse, finish)  # noqa: E402
spec = importlib.util.spec_from_file_location("nine", os.path.join(HERE, "finish-9x8.py")); nine = importlib.util.module_from_spec(spec); spec.loader.exec_module(nine)
cut, apollo = nine.cut, nine.apollo
HOLLOW = 27
ease = lambda x, a, b: (lambda u: u * u * (3 - 2 * u))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


class Skin:
    """A bumper surface. A point is (t, y): t runs from the middle of the car, equal to
    x across the face and then on round the corner; `up` lifts it off the surface."""
    def __init__(self, plan, wide, middle, corner, blend, end, way):
        t, x, z = np.array(plan).T; f = np.linspace(t[0], t[-1], 700); X, Z = Curve(t, x)(f), Curve(t, z)(f); g = np.exp(-np.linspace(-2.5, 2.5, 41) ** 2); g /= g.sum()
        soft = lambda v, odd: np.convolve(np.r_[(-v[1:21] if odd else v[1:21])[::-1], v, 2 * v[-1] - v[-21:-1][::-1]], g, "valid")
        self.f, self.X, self.Z = f, soft(X, True), soft(Z, False); w, m, c = (np.array(a).T for a in (wide, middle, corner)); self.W, self.A, self.B = Curve(*w), Curve(*m), Curve(*c); self.blend, self.end, self.way = blend, end, way

    def flat(self, t, y):
        x, z = np.interp(np.abs(t), self.f, self.X), np.interp(np.abs(t), self.f, self.Z); s = ease(np.abs(t), *self.blend)
        z = z + (self.A(y) * (1 - s) + self.B(y) * s) * (1 - ease(np.abs(t), .85, self.end)); return np.stack([np.sign(t + 1e-12) * x * (1 + (self.W(y) - 1) * ease(x, .45, .88)), y, z], -1)

    def __call__(self, t, y, up=0., normal=False):
        t, y = np.broadcast_arrays(np.asarray(t, float), np.asarray(y, float)); e = .003; n = np.cross(self.flat(t + e, y) - self.flat(t - e, y), self.flat(t, y + e) - self.flat(t, y - e)); n *= np.sign(n[..., 2:3]) * self.way
        n /= np.linalg.norm(n, axis=-1, keepdims=True); p = self.flat(t, y) + n * np.broadcast_to(np.asarray(up, float), t.shape)[..., None]; return (p, n) if normal else p


NOSE = Skin([(0, 0, -2.492), (.1, .1, -2.491), (.2, .2, -2.488), (.3, .3, -2.482), (.4, .4, -2.472), (.5, .5, -2.453), (.6, .6, -2.419), (.7, .7, -2.376), (.75, .75, -2.351), (.8, .8, -2.323), (.85, .85, -2.287), (.90, .895, -2.242), (.95, .930, -2.193), (1.0, .948, -2.146), (1.05, .960, -2.098), (1.10, .968, -2.05), (1.2, .974, -1.95), (1.3, .977, -1.85)],
            [(y, w / .968) for y, w in ((.30, .953), (.34, .954), (.44, .953), (.54, .959), (.59, .963), (.64, .968), (.69, .970), (.74, .970), (.79, .967), (.84, .964), (.89, .960), (.94, .954), (.99, .945), (1.04, .934), (1.09, .922), (1.14, .907), (1.2, .88))],
            [(.30, .07), (.34, .040), (.40, .004), (.45, -.010), (.54, -.010), (.62, 0), (.66, .004), (.70, .010), (.76, .016), (.86, .030), (.97, .054), (1.06, .080), (1.14, .106), (1.2, .13)],
            [(.30, .04), (.34, .015), (.42, -.012), (.52, -.010), (.62, 0), (.68, .018), (.74, .036), (.82, .050), (.90, .066), (.94, .077), (1.0, .095), (1.06, .115), (1.14, .150), (1.2, .18)], (.40, .82), 1.10, -1)
BODY = [(.30, .82), (.39, .880), (.44, .904), (.49, .921), (.54, .932), (.59, .937), (.64, .939), (.69, .938), (.79, .932), (.89, .924), (.99, .914), (1.04, .909), (1.09, .904), (1.14, .899), (1.19, .893), (1.24, .881), (1.30, .86)]
REAR = [(0, 0, 2.407), (.1, .1, 2.4075), (.2, .2, 2.4075), (.3, .3, 2.405), (.4, .4, 2.399), (.5, .5, 2.386), (.6, .6, 2.361), (.7, .7, 2.329), (.75, .75, 2.306), (.80, .80, 2.264), (.85, .841, 2.2), (.89, .864, 2.15), (.93, .883, 2.1), (.97, .900, 2.05), (1.01, .914, 2.0), (1.10, .935, 1.9), (1.2, .95, 1.8)]
EDGE = [(.30, -.10), (.42, -.03), (.46, 0), (.50, .016), (.54, .029), (.62, .042), (.70, .035), (.78, .024), (.86, .016), (.94, .008), (1.0, 0), (1.06, -.008), (1.14, -.012), (1.22, -.026), (1.30, -.05)]
GATE = Skin(REAR, [(y, w / .914) for y, w in BODY], [(.60, -.052), (.69, -.046), (.74, -.032), (.79, -.012), (.84, -.003), (.90, 0), (1.25, 0), (1.29, -.004)], EDGE, (.70, .85), 1.01, 1)
STEP = Skin(REAR, [(y, w / .914) for y, w in BODY], [(.30, -.08), (.36, -.02), (.42, .012), (.50, .034), (.58, .048), (.62, .060), (.66, .074), (.72, .074)], EDGE, (.60, .77), 1.01, 1)


def iron(e, rounds=14, soft=11.):
    """Take small dents out of the shading: faces lean towards neighbours that nearly line up, real folds stay."""
    pick = np.flatnonzero(e.of(PAINT) & ~e.drop); T = e.T[pick]; Q = e.Q[pick]; old = e.V[T, 3:6] / 32767.; f = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]); area = np.linalg.norm(f, axis=1); f /= np.maximum(area, 1e-12)[:, None]; f *= np.where((f * old.mean(1)).sum(1) < 0, -1, 1)[:, None]
    _, node = np.unique(np.round(Q.reshape(-1, 3) * 5000).astype(int), axis=0, return_inverse=True); node = node.ravel(); m = len(pick); M = coo_matrix((np.ones(3 * m), (np.repeat(np.arange(m), 3), node))).tocsr(); pair = (M @ M.T).tocoo(); a, b = pair.row, pair.col; g = f.copy()
    for _ in range(rounds):
        d = np.degrees(np.arccos(np.clip((g[a] * g[b]).sum(1), -1, 1))); w = area[b] ** .5 * np.exp(-(d / soft) ** 2) * (a != b) + (a == b) * 1e-6; h = np.stack([np.bincount(a, w * g[b, j], m) for j in range(3)], 1); s = np.linalg.norm(h, axis=1); ok = s > 1e-9; g[ok] = h[ok] / s[ok, None]
    c = np.arange(3 * m); M = coo_matrix((np.ones(3 * m), (c, node))).tocsr(); pair = (M @ M.T).tocoo(); a, b = pair.row, pair.col; near = (g[a // 3] * g[b // 3]).sum(1) > np.cos(np.radians(24)); a, b = a[near], b[near]
    n = np.stack([np.bincount(a, area[b // 3] * g[b // 3, j], 3 * m) for j in range(3)], 1); s = np.linalg.norm(n, axis=1); bad = s < 1e-12; n[bad] = old.reshape(-1, 3)[bad]; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    side = panel(e, (2, 1, 0), np.arange(-2.04, 2.30, .02), np.arange(.50, 1.34, .02), .055, e.c[:, 0] > .3); bonnet = panel(e, (0, 2, 1), np.arange(-.92, .93, .02), np.arange(-2.42, -.90, .02), .045, (e.z < -.9) & (e.y > .9))
    q = Q.reshape(-1, 3); s = np.where(q[:, :1] < 0, -1., 1.) * [1, 0, 0] + [0, 1, 1]; n = settle(q * s, n * s, side, (np.abs(q[:, 0]) > .70) & (q[:, 1] > .60) & (q[:, 1] < 1.30) & (q[:, 2] > -2.0) & (q[:, 2] < 2.25), 14, 26) * s; n = settle(q, n, bonnet, (q[:, 2] < -1.0) & (q[:, 1] > 1.12) & (n[:, 1] > .6), 9, 17)
    post = panel(e, (2, 1, 0), np.arange(1.50, 2.30, .02), np.arange(1.26, 1.82, .02), .06, (e.c[:, 0] > .3) & (e.y > 1.2) & (e.z > 1.4)); n = settle(q * s, n * s, post, (np.abs(q[:, 0]) > .5) & (q[:, 1] > 1.29) & (q[:, 1] < 1.80) & (q[:, 2] > 1.52) & (q[:, 2] < 2.2), 14, 26) * s
    v = e.V[T.ravel()].copy(); v[:, 3:6] = np.round(n * 32767); v, i = np.unique(v, axis=0, return_inverse=True); e.T = e.T.copy(); e.T[pick] = i.reshape(-1, 3) + len(e.V); e.V = np.concatenate([e.V, v]); print("   ironed", m, "faces")


def hull(q, us, vs):
    """Highest third coordinate of these triangles over each grid point; -9 where there is none."""
    H = np.full((len(us), len(vs)), -9.); lo, hi = q.min(1), q.max(1)
    for t, i0, i1, j0, j1 in zip(q, np.searchsorted(us, lo[:, 0]), np.searchsorted(us, hi[:, 0], "right"), np.searchsorted(vs, lo[:, 1]), np.searchsorted(vs, hi[:, 1], "right")):
        if i0 >= i1 or j0 >= j1: continue
        a, b, c = t; det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(det) < 1e-10: continue
        x, y = us[i0:i1, None] - c[0], vs[None, j0:j1] - c[1]; u = ((b[1] - c[1]) * x + (c[0] - b[0]) * y) / det; v = ((c[1] - a[1]) * x + (a[0] - c[0]) * y) / det; w = 1 - u - v
        H[i0:i1, j0:j1] = np.maximum(H[i0:i1, j0:j1], np.where((u > -.01) & (v > -.01) & (w > -.01), u * a[2] + v * b[2] + w * c[2], -9.))
    return H


def panel(e, axes, us, vs, soft, zone):
    """The smooth sheet a big panel was pressed as: outermost paint sampled on a grid and eased over the dents. Returns its normal at any point."""
    i, j, k = axes; q = e.Q[zone & e.of(PAINT) & ~e.drop][..., [i, j, k]]; U, V = np.meshgrid(us, vs, indexing="ij"); W = hull(q, us, vs); seen = W > -8; g = lambda a: gaussian_filter(a, soft / (us[1] - us[0]), mode="nearest")
    a, b = g(np.where(seen, U * 0 + 1., 0.)), g(np.where(seen, W, 0.)); H = b / np.maximum(a, 1e-6)
    for _ in range(3): H = np.where(seen, W, H); near = np.abs(W - g(H)) < .012; H = g(np.where(seen & near, W, g(H)))
    du, dv = np.gradient(H, us, vs); N = np.zeros(U.shape + (3,)); N[..., i], N[..., j], N[..., k] = -du, -dv, 1; N /= np.linalg.norm(N, axis=-1, keepdims=True); f = [RegularGridInterpolator((us, vs), N[..., c], bounds_error=False, fill_value=None) for c in range(3)]
    return lambda p: np.stack([h(p[:, [i, j]]) for h in f], -1)


def settle(p, n, field, inside, tight, loose):
    """Give points on a big panel the panel's own normal, unless they belong to a real fold."""
    m = field(p); m /= np.linalg.norm(m, axis=1, keepdims=True); d = np.degrees(np.arccos(np.clip((m * n).sum(1), -1, 1))); w = (1 - ease(d, tight, loose)) * inside; n = n * (1 - w[:, None]) + m * w[:, None]; return n / np.linalg.norm(n, axis=1, keepdims=True)


def build(e):
    new, lite, of, box, shade = e.new, e.lite, e.of, e.box, e.shade; many = lambda a, b: a if lite else b

    # ------------------------------------------------ cut the torn ends away
    for zone, line in ((lambda: (e.z < -1.9) & (e.y < 1.1), lambda p: p[..., 2] + 2.05), (lambda: (e.z < -1.9) & (e.y < 1.1), lambda p: p[..., 1] - .976), (lambda: (e.z > 1.85) & (e.y < .8), lambda p: p[..., 2] - 2.0), (lambda: (e.z > 1.85) & (e.y < .8), lambda p: p[..., 1] - .690),
                       (lambda: (e.z > 2.1) & (e.X < .8), lambda p: p[..., 1] - 1.272), (lambda: (e.z > 2.1) & (e.X < .8), lambda p: np.abs(p[..., 0]) - .730)): cut(e, e.of(PAINT) & zone(), line)
    x, y, z = e.X, e.y, e.z
    e.drop |= e.of(PAINT) & ((z < -2.05) & (y < .976) | (z > 2.0) & (y < .690) | (z > 2.15) & (x < .730) & (y < 1.272) & (y > .6))
    e.drop |= ~e.of(PAINT, GLASS) & ((z < -2.055) & (y > .2) | (z < -1.88) & (y > .96) & (x > .5) & (y < 1.2) | (z > 2.0) & (y < 1.284))
    iron(e)
    dark = e.of(GLASS) & ((e.z > .22) & (e.X > .5) | (e.z > 1.2)); e.recolour(dark, GLOSS_BLACK, 60)      # privacy glass behind the front doors

    def sheet(skin, low, high, tag, up=0., n=None, m=None, sides=(1, -1), own=False):
        """Lay a patch between two lines of matching (t, y, up) corners."""
        n, m = n or many(3, 9), m or many(3, 9); f = lambda l: np.concatenate([np.linspace(a, b, n, endpoint=False) for a, b in zip(l[:-1], l[1:])] + [l[-1:]]); lo, hi = (f(np.array([tuple(p) + (0.,) * (3 - len(p)) for p in l], float)) for l in (low, high)); v = np.linspace(0, 1, m)[:, None, None]; g = lo + (hi - lo) * v
        p, N = skin(g[..., 0], g[..., 1], g[..., 2] + up, True); new.grid(p, tag, N, sides); W = new.V[-len(sides):]
        for s, w in zip(sides, W if not own else ()): w[:, 3:6] = np.round((N * [s, 1, 1]).reshape(-1, 3) * 32767)

    def bar(skin, line, r, tag, up=0., n=None, flat=1., segs=None, closed=False, sides=(1, -1)):
        l = np.array([tuple(p) + (0.,) * (3 - len(p)) for p in (line + line[:1] if closed else line)], float); n = n or many(3, 8); f = np.concatenate([np.linspace(a, b, n, endpoint=False) for a, b in zip(l[:-1], l[1:])] + ([] if closed else [l[-1:]])); p, N = skin(f[:, 0], f[:, 1], f[:, 2] + up, True); new.rod(p, r, tag, N, segs or many(5, 9), sides, closed, flat)

    def lip(skin, line, deep=.045, closed=False):
        """A panel's edge: a small roll in body colour, then a dark return."""
        bar(skin, line, .0045, PAINT, -.0045, closed=closed); l = line + line[:1] if closed else line; shade(90); sheet(skin, [tuple(p[:2]) + (-.006,) for p in l], [tuple(p[:2]) + (-deep,) for p in l], MATTE_BLACK, m=2); shade(255)

    def blade(skin, line, h, tag, face, back=.014):
        """A bar with a flat face and bevelled edges; corners are (t, y, up, height scale)."""
        l = np.array([tuple(p) + (0., 1.)[len(p) - 2:] for p in line], float); lo = lambda q, u: [(a, b + q * h * s, c + u) for a, b, c, s in l]
        for (q0, u0), (q1, u1) in (((-1, -back), (-1, -.004)), ((-1, -.004), (-.62, 0)), ((-.62, 0), (.55, .003)), ((.55, .003), (1, -.004)), ((1, -.004), (1, -back))): sheet(skin, lo(q0, u0), lo(q1, u1), tag, m=2, n=many(3, 7)); fix(skin, l, q0, u0, q1, u1, h)

    def fix(skin, l, q0, u0, q1, u1, h):
        """Shade that facet by its own slope, not by the bumper behind it."""
        s = np.array([q1 - q0, 0.]) * h; a = np.arctan2(u1 - u0, (q1 - q0) * h)
        for w in new.V[-2:]:
            n = w[:, 3:6] / 32767.; up = np.array([0, 1., 0]) - n * n[:, 1:2]; up /= np.linalg.norm(up, axis=1, keepdims=True); w[:, 3:6] = np.round((n * np.cos(a) - up * np.sin(a)) * 32767)

    def badge(skin, cy, rx, ry, r, up):
        """The three ovals."""
        n = many(18, 56); ring = lambda a, b, dy=0.: [tuple(p) for p in ellipse(0, cy + dy, a, b, n)]
        for a, b, dy, q in ((rx, ry, 0, 1.25), (rx * .60, ry * .27, ry * .60, 1.), (rx * .27, ry * .88, 0, 1.)): p, N = skin(*np.array(ring(a, b, dy)).T, up, True); new.rod(p, r * q, CHROME, N, many(5, 9), (1,), True, .8)

    # ------------------------------------------------ front bumper in body colour
    top = [(0, .655), (.40, .655), (.53, .659), (.640, .672), (.70, .690), (.775, .722)]; foot = [(0, .392), (.40, .392), (.53, .368), (.735, .345), (.935, .337), (1.10, .338)]
    sheet(NOSE, [(0, .606), (.40, .606), (.53, .594)], top[:3], PAINT); sheet(NOSE, foot[:3], [(0, .546), (.40, .546), (.53, .588)], PAINT)
    sheet(NOSE, [(.53, .368), (.53, .45), (.53, .588), (.53, .594), (.53, .659)], [(.735, .345), (.715, .450), (.655, .563), (.652, .570), (.640, .672)], PAINT)
    sheet(NOSE, [(.652, .563), (.70, .564), (.775, .566), (.945, .570)], [(.640, .672), (.70, .690), (.775, .722), (.945, .722)], PAINT); sheet(NOSE, [(.735, .345), (.935, .337)], [(.715, .450), (.935, .455)], PAINT)
    sheet(NOSE, [(.935, .337), (.935, .455), (.945, .570), (.945, .722)], [(1.10, .338), (1.10, .455), (1.10, .570), (1.10, .722)], PAINT); sheet(NOSE, [(.775, .722), (.795, .80), (.812, .978)], [(1.10, .722), (1.10, .80), (1.10, .976)], PAINT)
    outer = [(0, .712), (.45, .716), (.575, .730), (.612, .765), (.625, .85), (.628, .985)]; inner = [(0, .752), (.42, .756), (.50, .780), (.530, .835), (.556, .93), (.572, .985)]
    sheet(NOSE, outer, inner, PAINT, .004); lip(NOSE, outer); lip(NOSE, top); lip(NOSE, [(.775, .722), (.795, .80), (.812, .978)]); bar(NOSE, foot, .006, PAINT, -.006)
    shade(70); sheet(NOSE, [p + (-.004,) for p in foot], [(t, y + .03, -.16) for t, y in foot], MATTE_BLACK, m=2)
    shade(60); sheet(NOSE, [(0, .635), (.45, .635), (.83, .66)], [(0, 1.165), (.45, 1.165), (.83, 1.0)], MATTE_BLACK, -.052, m=many(4, 14)); shade(255)

    # ------------------------------------------------ grille: a gloss frame, four broad bars, a bright line over each
    frame = [(0, .764), (.41, .768), (.492, .792), (.518, .842), (.545, .935), (.568, 1.03), (.566, 1.10), (.53, 1.128), (.42, 1.139), (0, 1.143)]; bar(NOSE, frame, .0135, GLOSS_BLACK, .001, flat=.75)
    end = lambda y: np.interp(y, [.77, .842, .935, 1.03, 1.11], [.462, .503, .530, .551, .550])
    for y, h in ((1.1035, .0225), (1.008, .0185), (.917, .0185), (.832, .0165)):
        b = end(y); a = b - .085; blade(NOSE, [(0, y, .020), (a * .6, y, .020), (a, y, .020), (b, y + .002, -.012, .74)], h, METAL, 0, .034)
        if y < 1.1: blade(NOSE, [(0, y + h + .013, .014), (a * .6, y + h + .013, .014), (a, y + h + .013, .014), (b, y + h * .74 + .013, -.014, .8)], .0052, CHROME, 0, .025)
    shade(150)
    for y in (1.066, 1.053, .972, .958, .882, .869, .796): bar(NOSE, [(0, y), (end(y) + .008, y)], .0024, GLOSS_BLACK, -.022, segs=many(5, 6))
    shade(255); disc = ellipse(0, 1.008, .112, .080, many(20, 64)); e.dish(disc, (0, 1.008), NOSE, -.004, GLOSS_BLACK, OUT, 5, -.026); e.rim(disc, NOSE, .025, .0035, CHROME, OUT); badge(NOSE, 1.008, .092, .064, .0058, .032)

    # ------------------------------------------------ side vents: blades with a fang over the paint, brick mesh behind
    for y, a in ((.937, .600), (.872, .588), (.806, .578), (.748, .572)): blade(NOSE, [(a, y - .004, .006, .10), (a + .045, y, .009, .8), (.70, y + .002, .002), (np.interp(y, [.722, .80, .978], [.775, .795, .812]) - .002, y + .006, -.006)], .0115, GLOSS_BLACK, 0, .030)
    if not lite:
        shade(130)
        for j, y in enumerate(np.arange(.672, .985, .0125)):
            a, b = np.interp(y, [.655, .70, .765, .985], [.0, .56, .612, .628]), np.interp(y, [.655, .659, .672, .69, .722, .80, .978], [.40, .53, .64, .70, .775, .795, .812])
            if y > .712 or y < .708: bar(NOSE, [(a, y), (b, y)], .0014, GLOSS_BLACK, -.030, segs=5)
            for t in np.arange(max(a, .0) + (.014 if j % 2 else .028), b, .028): bar(NOSE, [(t, y), (t, min(y + .0125, .985))], .0012, GLOSS_BLACK, -.030, n=2, segs=4)
        shade(255)
    blade(NOSE, [(0, .684, -.010), (.45, .686, -.010), (.60, .700, -.012, .6)], .0085, GLOSS_BLACK, 0, .02)

    # ------------------------------------------------ lower slot with its bright strip, and the fog lamps
    shade(60); sheet(NOSE, [(0, .55), (.40, .55), (.53, .585)], [(0, .612), (.40, .612), (.53, .60)], MATTE_BLACK, -.035, m=3); shade(255); lip(NOSE, [(0, .606), (.40, .606), (.53, .594)], .035); bar(NOSE, [(0, .588), (.44, .590)], .0032, GLOSS_BLACK, -.018)
    sheet(NOSE, [(0, .546, .001), (.40, .546, .001), (.53, .588, .001)], [(0, .566, .006), (.40, .566, .006), (.53, .592, .002)], CHROME, m=many(2, 4)); bar(NOSE, [(0, .566), (.40, .566), (.53, .592)], .0032, CHROME, .003)
    fog = [(.655, .563), (.945, .570), (.935, .455), (.715, .450)]; shade(60); sheet(NOSE, [(.70, .44), (.95, .44)], [(.64, .58), (.95, .58)], MATTE_BLACK, -.045, m=5); shade(255); lip(NOSE, fog, .045, True)
    sheet(NOSE, [(.722, .457, -.002), (.690, .505, -.002), (.660, .558, -.002)], [(.772, .476, -.026), (.738, .518, -.026), (.690, .556, -.024)], CHROME, m=many(2, 5)); sheet(NOSE, [(.722, .457, -.002), (.932, .461, -.002)], [(.772, .476, -.026), (.925, .480, -.026)], CHROME, m=many(2, 5))
    bar(NOSE, [(.660, .558), (.720, .456), (.930, .460), (.939, .564)], .0040, CHROME, -.001)
    for y in (.500, .520, .540): bar(NOSE, [(.75 - (y - .5) * .6, y), (.936, y)], .0026, GLOSS_BLACK, -.030, segs=many(5, 6))
    c, q = (.868, .521), many(14, 44); o = lambda r: ellipse(*c, r * 1.12, r, q); e.dish(o(.030), c, NOSE, .006, GLOSS_BLACK, OUT, 4, .012); e.rim(o(.029), NOSE, -.011, .0030, CHROME, OUT); shade(170); e.dish(o(.025), c, NOSE, .010, METAL, OUT, 5, .012); shade(255); e.dome(*c, .0165, .015, NOSE, -.022, .010, HEADLAMP, OUT, many(9, 25))

    # ------------------------------------------------ headlamps
    shade(80); sheet(NOSE, [(.555, .955), (.90, .955), (1.24, .99)], [(.555, 1.165), (.90, 1.165), (1.24, 1.16)], GLOSS_BLACK, -.044, n=many(5, 16)); shade(255)
    bar(NOSE, [(.590, .988), (.92, .986), (1.02, .992), (1.12, 1.03)], .006, GLOSS_BLACK, -.010)
    for t in (.668, .752, .836):
        o = lambda f, n=72: ellipse(t, 1.082, .0330 * f, .0215 * f, many(16, n), 4.2); r = lambda f: ellipse(t, 1.082, .0195 * f, .0195 * f, many(14, 52))
        e.wall(o(1.0), NOSE, -.006, -.028, METAL, OUT, .92); e.rim(o(1.02), NOSE, -.006, .0026, CHROME, OUT); shade(140); e.dish(o(.95), (t, 1.082), NOSE, .010, GLOSS_BLACK, OUT, 5, .020); shade(255)
        e.rim(r(.93), NOSE, -.016, .0018, CHROME, OUT); e.dome(t, 1.082, .0162, .0162, NOSE, -.024, .0125, HEADLAMP, OUT, many(11, 37))
        if t < .83: shade(150); bar(NOSE, [(t + .042, 1.066), (t + .042, 1.098)], .0032, METAL, -.018); shade(255)
    blade(NOSE, [(.600, 1.045, -.012), (.75, 1.045, -.012), (.885, 1.047, -.012), (.905, 1.050, -.014, .6)], .0055, CHROME, 0, .02)
    shade(200); sheet(NOSE, [(.597, .994), (.90, .994), (.985, 1.002)], [(.603, 1.034), (.90, 1.034), (.985, 1.034)], METAL, -.020, m=3); sheet(NOSE, [(.900, 1.030), (.992, 1.030)], [(.930, 1.118), (1.000, 1.118)], METAL, -.020, m=3); shade(255)
    g = np.linspace(.602, .978, many(8, 25))
    for a, b in zip(g[:-1], g[1:]): sheet(NOSE, [(a + .0012, 1.000, -.014), (b - .0012, 1.000, -.014)], [(a + .0012, 1.027, -.014), (b - .0012, 1.027, -.014)], CREAM, n=2, m=3)
    g = np.linspace(1.030, 1.112, many(3, 7))
    for a, b in zip(g[:-1], g[1:]): sheet(NOSE, [(np.interp(a, [1.03, 1.112], [.918, .938]), a + .0012, -.014), (.980 + (a - 1.03) * .12, a + .0012, -.014)], [(np.interp(b, [1.03, 1.112], [.918, .938]), b - .0012, -.014), (.980 + (b - 1.03) * .12, b - .0012, -.014)], CREAM, n=3, m=2)
    sheet(NOSE, [(.590, 1.052), (.75, 1.052), (.890, 1.054)], [(.590, 1.130), (.75, 1.136), (.905, 1.140)], CLEAR, -.004, m=many(3, 6))

    # ------------------------------------------------ front plate
    p, n = NOSE(0, .468, 0, True); q = [NOSE(0, y)[2] for y in (.42, .52)]; e.plate(.468, p[2] - .012, (q[1] - q[0]) / .10, .10, .255, .054, "LC 300", OUT, size=(.050, .068, .020))

    # ------------------------------------------------ tailgate
    lamp = [(.475, 1.082), (.395, 1.250), (.405, 1.272)]; hole = [(.335, .862), (.388, 1.046), (.388, 1.082)]; seam = .716; edge = lambda y: float(np.interp(.7225, GATE(np.linspace(.6, .8, 81), y)[:, 0], np.linspace(.6, .8, 81)))
    sheet(GATE, [(0, 1.082), (0, 1.250), (0, 1.272)], [(.2, 1.082), (.2, 1.250), (.2, 1.272)], PAINT); sheet(GATE, [(.2, 1.082), (.2, 1.250), (.2, 1.272)], lamp, PAINT)
    sheet(GATE, hole, [(edge(.862), .862), (edge(1.046), 1.046), (edge(1.082), 1.082)], PAINT); sheet(GATE, [(0, .690), (.335, .690), (edge(.69), .690)], [(0, .862), (.335, .862), (edge(.862), .862)], PAINT, m=many(5, 22)); sheet(GATE, [(0, 1.046), (.388, 1.046)], [(0, 1.082), (.388, 1.082)], PAINT)
    deep = -.034; low, side, high = [(0, .892, deep), (.300, .892, deep)], (.345, 1.040, deep), (0, 1.040, deep)
    sheet(GATE, low, [high, side], PAINT); sheet(GATE, [(0, .862), (.335, .862)], low, PAINT, m=6, own=True); sheet(GATE, [(.335, .862), (.388, 1.046)], [low[1], side], PAINT, m=6, own=True)      # recess: floor, sill, flank
    shade(70); sheet(GATE, [(0, 1.046, -.001), (.388, 1.046, -.001)], [high, side], MATTE_BLACK, m=3); shade(255); bar(GATE, [(0, 1.046), (.386, 1.046)], .0045, GLOSS_BLACK, -.002); bar(GATE, [(0, .862), (.335, .862), (.388, 1.046)], .0040, PAINT, -.0036)
    for x0 in (.105,): bar(GATE, [(x0 - .022, 1.038), (x0 + .022, 1.038)], .0045, CREAM, -.018)
    shade(50); sheet(GATE, [(.70, .690), (.765, .690)], [(.70, 1.09), (.765, 1.09)], MATTE_BLACK, -.016, m=5); sheet(GATE, [(0, .682), (.73, .682)], [(0, .70), (.73, .70)], MATTE_BLACK, -.018, m=2); shade(255)
    bar(GATE, [(edge(y), y) for y in np.linspace(.69, 1.082, 6)], .004, PAINT, -.004)
    at = lambda x, y: GATE(x, y, .003)
    e.write("LAND CRUISER", lambda x, y: at(x, 1.121 + y), .035, .034, .0135, .0058, CHROME, BACK); e.write("VXR", lambda x, y: at(x, .985 + y), .042, .040, .011, .0062, CHROME, BACK, .605); badge(GATE, 1.205, .068, .048, .0056, .004)
    e.plate(.965, GATE(0, .965, deep)[2] + .004, 0., .02, .255, .056, "LC 300", BACK, size=(.050, .068, .020))

    # ------------------------------------------------ tail lamps
    shade(70); sheet(GATE, [(.40, 1.066), (.70, 1.066), (1.03, 1.066)], [(.38, 1.276), (.70, 1.276), (1.03, 1.268)], GLOSS_BLACK, -.036, n=many(5, 14)); shade(255); lip(GATE, [(.475, 1.082), (.395, 1.250), (.405, 1.272)], .036); bar(GATE, [(.475, 1.080), (.716, 1.080)], .004, PAINT, -.003)
    shade(130); sheet(GATE, [(.475, 1.126), (.70, 1.126), (1.02, 1.126)], [(.415, 1.262), (.70, 1.264), (1.02, 1.262)], RED_LENS, -.016, n=many(5, 14)); shade(255)
    bar(GATE, [(.483, 1.086), (.408, 1.250), (.425, 1.266), (.70, 1.268), (1.03, 1.266)], .0045, GLOSS_BLACK, -.008); bar(GATE, [(.462, 1.1255), (.70, 1.1255), (1.03, 1.1255)], .0032, GLOSS_BLACK, -.009)
    for i in range(many(2, 5)):      # the light guide: a band of fine lines round the lamp
        d = i * (.0080 if not lite else .016); bar(GATE, [(1.00, 1.2540 - d * .62), (.72, 1.2560 - d * .62), (.434 + d * 1.1, 1.2540 - d * .62), (.482 + d * .86, 1.1360 + d), (.72, 1.1360 + d), (1.00, 1.1360 + d)], .0026, TAIL, -.013, n=many(4, 12))
    sheet(GATE, [(.545, 1.182), (.695, 1.182)], [(.520, 1.226), (.695, 1.227)], GLOSS_BLACK, -.010); sheet(GATE, [(.755, 1.182), (.90, 1.182), (.965, 1.182)], [(.755, 1.227), (.90, 1.226), (.965, 1.226)], GLOSS_BLACK, -.010)
    shade(140); sheet(GATE, [(.478, 1.087), (.70, 1.087), (1.02, 1.087)], [(.462, 1.121), (.70, 1.121), (1.02, 1.121)], METAL, -.022, m=3); shade(255)
    for a, b, n, tag in ((.505, .600, many(3, 6), RED_LENS), (.612, .702, many(3, 6), HEADLAMP), (.752, .945, many(6, 13), AMBER)):
        g = np.linspace(a, b, n)
        for c0, c1 in zip(g[:-1], g[1:]): v = [(c0 + .0014, -.018), (c0 + .004, -.0125), (c1 - .004, -.0125), (c1 - .0014, -.018)]; sheet(GATE, [(t, 1.0925, u) for t, u in v], [(t, 1.1155, u) for t, u in v], tag, n=2, m=2)
    bar(GATE, [(.7255, 1.080), (.7255, 1.270)], .0045, GLOSS_BLACK, -.010)

    # ------------------------------------------------ rear bumper
    line = [(0, .574), (.548, .574), (.585, .560), (.722, .464), (.955, .464)]; over = [(0, .592), (.560, .592), (.600, .578), (.742, .480), (.946, .480)]; under = [(0, .405), (.548, .405), (.585, .406), (.722, .408), (.955, .385)]
    sheet(STEP, over[:3] + [(.735, .578), (1.01, .578)], [(0, .678), (.560, .678), (.600, .678), (.735, .690), (1.01, .690)], PAINT); sheet(STEP, under, line, PAINT, -.003); sheet(STEP, [(.955, .385), (.955, .464), (.955, .578)], [(1.01, .368), (1.01, .464), (1.01, .578)], PAINT)
    sheet(STEP, line, over, CHROME, .004, m=many(2, 4)); bar(STEP, line, .0036, CHROME, .001); bar(STEP, over + [(.955, .578)], .0036, CHROME, .001)
    shade(60); sheet(STEP, [(.70, .455), (.96, .455)], [(.585, .59), (.96, .59)], MATTE_BLACK, -.045, m=5); shade(255); lip(STEP, [(.600, .578), (.955, .578), (.946, .480), (.742, .480)], .045, True)
    sheet(STEP, [(.640, .550), (.80, .550), (.940, .550)], [(.622, .570), (.80, .570), (.944, .570)], RED_LENS, -.010, m=3); bar(STEP, [(.640, .548), (.942, .548)], .0026, GLOSS_BLACK, -.010)
    for y in (.495, .512, .529): bar(STEP, [(.742 - (y - .48) * 1.3, y), (.948, y)], .0028, GLOSS_BLACK, -.022, segs=many(5, 6))
    bar(STEP, under + [(1.01, .368)], .006, PAINT, -.007); shade(60); sheet(STEP, [p + (-.006,) for p in under], [(t, y + .02, -.22) for t, y in under], MATTE_BLACK, m=2); shade(255)
    t = np.linspace(0, .72, many(6, 25)); a, b = STEP(t, np.full_like(t, .678)), GATE(t, np.full_like(t, .690), -.012); a[:, 1] = .682; b[:, 1] = .686; v = np.linspace(0, 1, 6)[:, None, None]; g = a + (b - a) * v; shade(120); new.grid(g, MATTE_BLACK, np.array([0, 1., 0])); shade(255); bar(STEP, [(0, .678), (.60, .678), (.735, .690)], .0045, PAINT, -.003)
    for f in np.linspace(.22, .82, many(2, 7)): new.rod((a + (b - a) * f + [0, .001, 0])[1 if lite else 0:-1], .0026, GLOSS_BLACK, np.array([0, 1., 0]), many(4, 6))
    if not lite:
        o = ellipse(0, .425, .036, .030, 40, 9.); e.dish(o, (0, .425), STEP, .05, MATTE_BLACK, BACK, 3, -.012); e.rim(o, STEP, .013, .005, GLOSS_BLACK, BACK)      # tow receiver
        for x0, y0, s, w in ((.33, .636, STEP, BACK), (.60, .636, STEP, BACK), (.42, .50, NOSE, OUT), (.86, .765, NOSE, OUT)): o = ellipse(x0, y0, .0085, .0085, 24); e.rim(o, s, .0002, .0008, MATTE_BLACK, w)      # parking sensors
        o = ellipse(.885, .885, .034, .017, 48, 5.); e.rim(o, NOSE, 0., .0009, MATTE_BLACK, OUT)      # washer cover


if __name__ == "__main__":
    for name in names: finish(name, build, ORANGE, (.72, .30, 1.12, -1.0, 1.2))
