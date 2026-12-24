#!/usr/bin/env python3
"""Rebuild the lamps of models/bmw-m3-gtr.car, whose source is no longer at hand.

    git show <commit before the repair>:models/bmw-m3-gtr.car > old.car
    python3 tools/repair-m3-gtr.py old.car models/bmw-m3-gtr.car

The first conversion coloured the lamps one coarse corner at a time, which left
jagged shards of chrome, red and black. The openings in the bodywork are exact, so
each lamp is made anew inside its opening: housing, reflectors, bulbs and a cover."""
import importlib.util
import os
import sys
from collections import Counter, defaultdict

import numpy as np
from matplotlib.path import Path
from scipy.interpolate import LinearNDInterpolator, RBFInterpolator
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import Delaunay

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, CHROME, RED_LENS, TAIL, HEADLAMP, CREAM, AMBER, CLEAR, SMOKED, HOLLOW, BLUE = 0, 1, 2, 3, 5, 7, 8, 10, 11, 13, 23, 26, 27, 12


def read(path):
    b = open(path, "rb").read(); parts, h = [], 28
    for _ in range(2):
        n, v = np.frombuffer(b, "<u4", 2, h); h += 8
        g = np.frombuffer(b, "<i2", int(n) * 8, h).reshape(-1, 8).copy(); h += int(n) * 16
        t = np.frombuffer(b, "<u4", int(v), h).reshape(-1, 3).copy(); h += int(v) * 4
        parts.append((g, t))
    return b[:28], (12000. if np.frombuffer(b, "<u4", 1)[0] == 827479123 else 10000.), parts


def write(path, head, parts):
    with open(path, "wb") as f:
        f.write(head)
        for g, t in parts:
            f.write(np.array([len(g), t.size], "<u4").tobytes() + g.astype("<i2").tobytes() + t.astype("<u4").tobytes())


def loop(P, T, lo, hi):
    """The closed edge of an opening in the paint that fits in a box."""
    u, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True); inv = inv.ravel()
    edges = Counter()
    for t in inv[T]:
        for a, b in ((0, 1), (1, 2), (2, 0)): edges[tuple(sorted((t[a], t[b])))] += 1
    adj = defaultdict(list)
    for (a, b), n in edges.items():
        if n == 1 and a != b: adj[a].append(b); adj[b].append(a)
    seen, best = set(), []
    for s in adj:
        if s in seen: continue
        l, c = [s], s; seen.add(s)
        while True:
            nx = [x for x in adj[c] if x not in seen]
            if not nx: break
            c = nx[0]; seen.add(c); l.append(c)
        q = u[l]
        if s in adj[c] and len(l) > len(best) and (q.min(0) > lo).all() and (q.max(0) < hi).all(): best = q
    return np.array(best)


def joined(P, T):
    """A number per triangle: the same for those that hang together."""
    _, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True); f = inv.ravel()[T]; n = f.max() + 1
    m = coo_matrix((np.ones(len(f) * 2), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), (n, n))
    return connected_components(m, directed=False)[1][f[:, 0]]


def pane(P, N, T, tag, lo, hi, width):
    """Give a window a black border of even width instead of a ring of black teeth."""
    _, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True); f = inv.ravel()[T]; c = P[T].mean(1)
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    inside = (c > lo).all(1) & (c < hi).all(1)
    inside &= (np.abs(fn[:, 0]) > .6) == (lo[0] * hi[0] > 0)   # side glass faces sideways, screens do not
    by = defaultdict(list)
    for i in np.where(inside & np.isin(tag, (GLASS, GLOSS_BLACK)))[0]:
        for a, b in ((0, 1), (1, 2), (2, 0)): by[tuple(sorted((f[i, a], f[i, b])))].append(i)
    on = set(np.where(inside & (tag == GLASS))[0].tolist()); todo = list(on)
    while todo:
        i = todo.pop()
        for a, b in ((0, 1), (1, 2), (2, 0)):
            for j in by[tuple(sorted((f[i, a], f[i, b])))]:
                if j not in on and fn[i] @ fn[j] > .94: on.add(j); todo.append(j)
    on = np.array(sorted(on)); edges = Counter(tuple(sorted((f[i, a], f[i, b]))) for i in on for a, b in ((0, 1), (1, 2), (2, 0)))
    at = np.zeros((f.max() + 1, 3)); at[inv.ravel()] = P
    A, B = (at[[e[k] for e, n in edges.items() if n == 1]] for k in (0, 1)); AB = B - A
    def far(q):
        w = np.clip(((q[:, None] - A) * AB).sum(2) / np.maximum((AB ** 2).sum(1), 1e-12), 0, 1)
        return np.linalg.norm(q[:, None] - A - w[..., None] * AB, axis=2).min(1)
    # One smooth curve across the glass; the stored normals differ from facet to facet.
    face = np.cross(P[T[on, 1]] - P[T[on, 0]], P[T[on, 2]] - P[T[on, 0]]); soft = np.zeros((f.max() + 1, 3))
    for k in range(3): np.add.at(soft, f[on, k], face)
    for _ in range(6):
        near = soft.copy(); unit = soft / np.maximum(np.linalg.norm(soft, axis=1, keepdims=True), 1e-12)
        for a, b in ((0, 1), (1, 2), (2, 0)): np.add.at(near, f[on, a], unit[f[on, b]] * .0004); np.add.at(near, f[on, b], unit[f[on, a]] * .0004)
        soft = near
    soft /= np.maximum(np.linalg.norm(soft, axis=1, keepdims=True), 1e-12)
    todo = [np.hstack([P[T[i]], soft[f[i]]]) for i in on]; out = ([], [])
    while todo:
        t = todo.pop(); l = [np.linalg.norm(t[i, :3] - t[(i + 1) % 3, :3]) for i in range(3)]; i = int(np.argmax(l))
        d = far(t[:, :3])
        if l[i] > .03 and d.min() < width + l[i]:
            m = (t[i] + t[(i + 1) % 3]) / 2; todo += [np.array([t[i], m, t[(i + 2) % 3]]), np.array([m, t[(i + 1) % 3], t[(i + 2) % 3]])]; continue
        for part, o in zip(cut6(t, d - width), out): o.extend(part)
    pile = Pile()
    for part, code in zip(out, (GLOSS_BLACK, GLASS)):
        q = np.array(part).reshape(-1, 6); pile.add(q[:, :3], q[:, 3:] / np.maximum(np.linalg.norm(q[:, 3:], axis=1, keepdims=True), 1e-9), code)
    gone = np.zeros(len(T), bool); gone[on] = True; v = P[T[on]].reshape(-1, 3)
    # Loose black scraps that lie in the glass itself.
    n = face.sum(0) / np.linalg.norm(face.sum(0)); a = np.cross([0, 1., 0], n); a /= np.linalg.norm(a); b = np.cross(n, a); flat = np.stack([v @ a, v @ b], -1)
    depth = LinearNDInterpolator(flat, v @ n); c = P[T]
    loose = np.where(inside & (tag == GLOSS_BLACK) & ~gone)[0]; q = c[loose]
    off = np.abs(depth(np.stack([q @ a, q @ b], -1)) - q @ n).max(1); mid = far(q.mean(1)) > width; hit = loose[(np.nan_to_num(off, nan=9.) < .004) & mid]
    gone[hit] = True; print("scraps", len(hit), end=" ")
    print("window", len(on), v.min(0).round(2), v.max(0).round(2))
    return gone, pile


def cut6(t, s):
    if (s <= 0).all(): return [t], []
    if (s >= 0).all(): return [], [t]
    side = ([], [])
    for i in range(3):
        a, b, sa, sb = t[i], t[(i + 1) % 3], s[i], s[(i + 1) % 3]; side[int(sa > 0)].append(a)
        if sa * sb < 0:
            m = a + (b - a) * sa / (sa - sb); side[0].append(m); side[1].append(m)
    return tuple([np.array([p[0], p[i], p[i + 1]]) for i in range(1, len(p) - 1)] for p in side)


def roundel(P, T, tag, lo, hi):
    """The maker's badge: black ring between two chrome lines, blue and white quarters."""
    c = P[T].mean(1); gone = (tag != PAINT) & (c > lo).all(1) & (c < hi).all(1); v = P[T[gone]].reshape(-1, 3)
    mid = (v.min(0) + v.max(0)) / 2; r = (v[:, 0].max() - v[:, 0].min()) / 2
    w = v - mid; _, _, vt = np.linalg.svd(w[np.hypot(w[:, 0], w[:, 1]) < r], full_matrices=False); axis = vt[2] * np.sign(vt[2, 2] * mid[2])
    top = (v @ axis).max() + .0006; o = mid + axis * (top - mid @ axis)
    pile = Pile(); pile.lathe(o, axis, [(r, .006), (r, .0), (r * .94, -.0008), (r * .63, -.0008), (r * .585, -.0008)], [CHROME, CHROME, GLOSS_BLACK, CHROME], 72)
    u = np.array([1., 0, 0]); up = np.cross(axis, u); up /= np.linalg.norm(up); up *= np.sign(up[1]); at = np.linspace(0, 2 * np.pi, 73); o = o + axis * .0008
    ring = o + r * .585 * (np.cos(at)[:, None] * u + np.sin(at)[:, None] * up); view = np.sign(mid[2])
    for i in range(72):
        left = (np.cos(at[i] + .01) * view < 0); pile.add([o, ring[i], ring[i + 1]], np.tile(axis, (3, 1)), BLUE if left == (np.sin(at[i] + .01) > 0) else CREAM)
    return gone, pile


class Skin:
    """A smooth surface through the edge of an opening, seen along a direction."""
    def __init__(self, edge, d, more=None):
        self.d = np.array(d, float) / np.linalg.norm(d); self.y = np.array([0, 1., 0]); self.a = np.cross(self.y, self.d)
        fine = []
        for p, q in zip(edge, np.roll(edge, -1, 0)):
            n = max(1, int(np.ceil(np.linalg.norm(q - p) / .006))); fine += [p + (q - p) * i / n for i in range(n)]
        self.edge = np.array(fine); pts = self.edge if more is None else np.vstack([self.edge, more])
        ab = self.ab(pts); _, k = np.unique(np.round(ab, 3), axis=0, return_index=True)
        self.h = RBFInterpolator(ab[k], pts[k] @ self.d, smoothing=1e-6, kernel="thin_plate_spline")

    def ab(self, p): return np.stack([p @ self.a, p @ self.y], -1)

    def at(self, ab, sink=0.):
        return ab[:, :1] * self.a + ab[:, 1:] * self.y + (self.h(ab)[:, None] - sink) * self.d

    def normal(self, ab, e=.002):
        ga = (self.h(ab + [e, 0]) - self.h(ab - [e, 0])) / (2 * e); gb = (self.h(ab + [0, e]) - self.h(ab - [0, e])) / (2 * e)
        n = self.d - ga[:, None] * self.a - gb[:, None] * self.y
        return n / np.linalg.norm(n, axis=1, keepdims=True)

    def mesh(self, step=.007):
        """Triangles over the opening, in flat coordinates."""
        rim = self.ab(self.edge); lo, hi = rim.min(0), rim.max(0); path = Path(rim)
        g = np.stack(np.meshgrid(np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step)), -1).reshape(-1, 2)
        near = np.min(np.linalg.norm(g[:, None] - rim[None], axis=2), 1)
        pts = np.vstack([rim, g[path.contains_points(g) & (near > step * .5)]])
        t = Delaunay(pts).simplices
        t = t[path.contains_points(pts[t].mean(1))]
        return pts[t]


def cut(tri, value):
    """Split triangles along value(points) = 0; returns those below and those above."""
    low, high = [], []
    for t in tri:
        s = value(t)
        if (s <= 1e-9).all(): low.append(t); continue
        if (s >= -1e-9).all(): high.append(t); continue
        side = ([], [])
        for i in range(3):
            a, b, sa, sb = t[i], t[(i + 1) % 3], s[i], s[(i + 1) % 3]
            side[int(sa > 0)].append(a)
            if sa * sb < 0:
                m = a + (b - a) * sa / (sa - sb); side[0].append(m); side[1].append(m)
        for poly, out in zip(side, (low, high)):
            for i in range(1, len(poly) - 1): out.append(np.array([poly[0], poly[i], poly[i + 1]]))
    return np.array(low).reshape(-1, 3, 2), np.array(high).reshape(-1, 3, 2)


class Pile:
    def __init__(self): self.p, self.n, self.t = [], [], []

    def add(self, q, n, tag):
        q, n = np.asarray(q, float).reshape(-1, 3), np.broadcast_to(np.asarray(n, float), np.shape(q)).reshape(-1, 3)
        self.p.append(q); self.n.append(n); self.t.append(np.full(len(q), tag))

    def skin(self, s, tri, tag, sink=0., flute=0.):
        if not len(tri): return
        ab = tri.reshape(-1, 2); n = s.normal(ab)
        if flute:  # upright ribs moulded into the lens
            n = n + s.a * (np.sin(ab[:, :1] / flute * 2 * np.pi) * .5); n /= np.linalg.norm(n, axis=1, keepdims=True)
        self.add(s.at(ab, sink), n, tag)

    def lathe(self, c, axis, prof, tags, seg=48):
        """Rings of (radius, depth) about an axis that looks out of the car."""
        axis = np.array(axis, float) / np.linalg.norm(axis); u = np.cross([0, 1., 0], axis); u /= np.linalg.norm(u); v = np.cross(axis, u)
        w = np.linspace(0, 2 * np.pi, seg + 1); ring = np.cos(w)[:, None] * u + np.sin(w)[:, None] * v
        for (r0, d0), (r1, d1), tag in zip(prof, prof[1:], tags):
            a, b = c + ring * r0 - axis * d0, c + ring * r1 - axis * d1
            k = np.array([r1 - r0, d1 - d0]); k = k / np.linalg.norm(k); n = ring * -k[1] - axis * k[0]
            if (n @ axis).mean() < -1e-6 or (abs((n @ axis).mean()) < 1e-6 and (n * ring).sum(1).mean() > 0): n = -n
            for i in range(seg):
                self.add([a[i], b[i], b[i + 1], a[i], b[i + 1], a[i + 1]], [n[i], n[i], n[i + 1], n[i], n[i + 1], n[i + 1]], tag)


def walls(pile, s, depth, tag):
    e = s.edge; f = np.roll(e, -1, 0); back = s.d * depth
    q = np.stack([e, f, f - back, e, f - back, e - back], 1); n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); mid = e.mean(0) - back / 2
    n = n * np.sign(((mid - q.mean(1)) * n).sum(1))[:, None]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    pile.add(q, np.repeat(n[:, None], 6, 1), tag)


def outermost(tri, s, step=.011):
    """Points of the outer face of some triangles, looked at along the skin's direction."""
    ab = s.ab(tri.reshape(-1, 3)).reshape(-1, 3, 2); h = tri @ s.d; lo, hi = ab.min((0, 1)), ab.max((0, 1))
    g = np.stack(np.meshgrid(np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step)), -1).reshape(-1, 2); best = np.full(len(g), -9.)
    for q, z in zip(ab, h):
        m = np.column_stack([q[1] - q[0], q[2] - q[0]])
        if abs(np.linalg.det(m)) < 1e-9: continue
        w = np.linalg.solve(m, (g - q[0]).T).T; on = (w >= 0).all(1) & (w.sum(1) <= 1)
        best[on] = np.maximum(best[on], z[0] + w[on] @ (z[1:] - z[0]))
    rim = s.ab(s.edge); near = np.min(np.linalg.norm(g[:, None] - rim[None], axis=2), 1)
    # The skin is seldom more than 15 mm from the plain bridge between the edges: deeper is the inside.
    ok = (best > -9) & (near > .006) & (best - s.h(g) > -.015)
    return g[ok][:, :1] * s.a + g[ok][:, 1:] * s.y + best[ok][:, None] * s.d


def headlamp(P, T, tag):
    c = P[T].mean(1)
    edge = loop(P, T[(tag == PAINT) & (c[:, 2] < -1.4) & (c[:, 0] > .1)], (.25, .45, -2.2), (.80, .70, -1.8))
    gone = (tag != PAINT) & (tag != RED_LENS) & (c[:, 0] > .30) & (c[:, 0] < .77) & (c[:, 1] > .50) & (c[:, 1] < .655) & (c[:, 2] > -2.135) & (c[:, 2] < -1.80)
    s = Skin(edge, (.45, 0, -.89)); tri = s.mesh(); out = Pile()
    out.skin(s, tri, CLEAR)
    walls(out, s, .085, GLOSS_BLACK)
    x = lambda ab: s.at(ab)[:, 0]
    main, corner = cut(tri, lambda ab: x(ab) - .642)
    out.skin(s, main, GLOSS_BLACK, .085)
    out.skin(s, corner, AMBER, .016, flute=.011)                      # the corner indicator
    seam, _ = cut(cut(tri, lambda ab: x(ab) - .636)[1], lambda ab: x(ab) - .643)
    out.skin(s, seam, GLOSS_BLACK, .004)
    for cx, cy, r in ((.437, .583, .066), (.571, .5815, .054)):
        w = np.linspace(0, 2 * np.pi, 40); ab = s.ab(np.stack([cx + r * np.cos(w), cy + r * np.sin(w), np.full(40, -2.)], -1))
        # Along the line of sight x and z both move, so look the depth up by x and y.
        flat = tri.reshape(-1, 2); q = s.at(flat); near = np.hypot(q[:, 0] - cx, q[:, 1] - cy) < r
        z = q[near, 2].max() + .006
        k = r / .066
        prof = [(.066, .0), (.0625, -.003), (.058, .002), (.050, .024), (.038, .038), (.031, .042), (.0305, .030), (.027, .028), (.0265, .031), (.022, .022), (.014, .0165), (.0, .0145)]
        tags = [CHROME, CHROME, CHROME, CHROME, CHROME, GLOSS_BLACK, CHROME, GLOSS_BLACK, HEADLAMP, HEADLAMP, HEADLAMP]
        out.lathe(np.array([cx, cy, z]), (0, 0, -1), [(a * k, b * k) for a, b in prof], tags)
    return gone, out


def taillamp(P, T, tag):
    c = P[T].mean(1)
    edge = loop(P, T[(tag == PAINT) & (c[:, 2] > 1.6) & (c[:, 0] > .15)], (.3, .6, 1.8), (.80, .88, 2.2))
    box = (tag != PAINT) & (c[:, 0] > .355) & (c[:, 0] < .74) & (c[:, 1] > .645) & (c[:, 1] < .85) & (c[:, 2] > 1.90)
    box &= ~((c[:, 0] < .368) & (c[:, 1] > .722))   # a boot pin stands beside the lamp
    # The filler plate beside it overlaps the same box but is a part of its own.
    whole = joined(P, T); box &= whole == np.bincount(whole[box & (tag == TAIL)]).argmax()
    first = Skin(edge, (.5, 0, .87))
    s = Skin(edge, (.5, 0, .87), outermost(P[T[box & np.isin(tag, (RED_LENS, TAIL))]], first)); tri = s.mesh(); out = Pile()
    walls(out, s, .06, GLOSS_BLACK)
    pos = lambda ab: s.at(ab)
    seam = lambda ab: pos(ab)[:, 0] - (.475 + (ab[:, 1] - .649) * .433)  # the gap between boot lid and wing leans outwards
    lid, wing = cut(tri, seam)
    for part, line, white in ((lid, .720, CREAM), (wing, .776, AMBER)):
        red, clear = cut(part, lambda ab: ab[:, 1] - line)
        out.skin(s, red, SMOKED); out.skin(s, clear, CLEAR)
        out.skin(s, red, HOLLOW, .030)
        out.skin(s, clear, CHROME, .026, flute=.016)
        band = lambda t, lo, hi: cut(cut(t, lambda ab: ab[:, 1] - lo)[1], lambda ab: ab[:, 1] - hi)[0]
        out.skin(s, band(part, line - .002, line + .002), GLOSS_BLACK, -.0006)
        # The bulb's own chamber behind the clear part, and two lit rows behind the red.
        rim = s.ab(s.edge); inset = lambda ab: np.minimum(np.min(np.linalg.norm(rim[None] - ab[:, None], axis=2), 1), np.abs(seam(ab)) * .9)
        away = lambda t, by: cut(t, lambda ab: inset(ab) - by)[1]
        out.skin(s, away(band(part, line + .012, 9), .011), white, .018, flute=.009)
        low, top = .660, line - .012
        rows = 2 if line < .75 else 3; gap = .007; tall = (top - low - gap * (rows - 1)) / rows
        for i in range(rows):
            y = low + i * (tall + gap)
            out.skin(s, away(band(part, y, y + tall), .010), TAIL, .016, flute=.013)
    dark, _ = cut(cut(tri, lambda ab: seam(ab) + .002)[1], lambda ab: seam(ab) - .002)
    out.skin(s, dark, GLOSS_BLACK, -.0008)
    return box, out


def main(src, dst):
    head, q, parts = read(src); g, T = parts[0]
    spec = importlib.util.spec_from_file_location("convert_car", os.path.join(HERE, "convert-car.py"))
    cc = importlib.util.module_from_spec(spec); spec.loader.exec_module(cc)
    P = g[:, :3] / q; tag = g[T[:, 0], 6]; gone = np.zeros(len(T), bool); new = []
    for side in (1, -1):
        M = P * [side, 1, 1]
        for lamp in (headlamp, taillamp):
            old, pile = lamp(M, T, tag); gone |= old
            p, n, t = np.concatenate(pile.p), np.concatenate(pile.n), np.concatenate(pile.t)
            new.append((p * [side, 1, 1], n * [side, 1, 1], t)); print(lamp.__name__, side, "removed", int(old.sum()), "made", len(p) // 3)
    N = g[:, 3:6] / 32767.
    jobs = [pane(P, N, T, tag, lo, hi, w) for lo, hi, w in (
        ((-.75, .88, -1.14), (.75, 1.3, -.2), .035), ((-.68, .88, .9), (.68, 1.3, 1.75), .032),
        ((.5, .85, .50), (.8, 1.27, 1.28), .016), ((-.8, .85, .50), (-.5, 1.27, 1.28), .016))]
    # The left quarter window carries a second, broken layer: give it the right one's mirror image.
    clean = jobs[2][1]; back = lambda a: (np.concatenate(a) * [-1, 1, 1]).reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)
    twin = Pile(); twin.p, twin.n, twin.t = [back(clean.p)], [back(clean.n)], [np.concatenate(clean.t)]; jobs[3] = (jobs[3][0], twin)
    jobs += [roundel(P, T, tag, lo, hi) for lo, hi in (((-.05, .84, 2.1), (.05, .93, 2.2)), ((-.05, .655, -2.2), (.05, .71, -2.06)))]
    for old, pile in jobs:
        gone |= old; new.append(tuple(np.concatenate(k) for k in (pile.p, pile.n, pile.t)))
    c = P[T].mean(1); louvre = (tag == GLOSS_BLACK) & (np.abs(c[:, 0]) > .2) & (np.abs(c[:, 0]) < .65) & (c[:, 1] > .685) & (c[:, 2] > -2) & (c[:, 2] < -1.46)
    g = np.vstack([g, g[T[louvre]].reshape(-1, 8)]); g[len(g) - 3 * louvre.sum():, 6] = MATTE_BLACK; T = T.copy(); T[louvre] = np.arange(len(g) - 3 * louvre.sum(), len(g)).reshape(-1, 3)
    # The body pokes through the floor of each filler cup: close them with a black disc.
    for side in (1, -1):
        cups = Pile()
        for z in (1.798, 1.880):
            v = np.unique(P[T[(tag == CHROME) & (np.abs(c - [side * .71, .84, z]) < [.06, .045, .045]).all(1)]].reshape(-1, 3), axis=0)
            far = np.hypot(v[:, 1] - v[:, 1].mean(), v[:, 2] - z); v = v[(far > .020) & (far < .036)]
            if len(v) < 12: print("no cup at", side, z, len(v)); continue
            mid = (v.min(0) + v.max(0)) / 2; axis = np.linalg.svd(v - v.mean(0), full_matrices=False)[2][2]; axis *= np.sign(axis[0] * side)
            r = np.linalg.norm(v - mid, axis=1).min(); print("cup", side, mid.round(3), round(float(r), 4))
            cups.lathe(mid, axis, [(r * 1.02, .0015), (0, .0015)], [GLOSS_BLACK], 40)
        if cups.p: new.append(tuple(np.concatenate(k) for k in (cups.p, cups.n, cups.t)))
    paint = T[tag == PAINT]
    p, n, t, pt = cc.plate(P, paint, {"text": "M3 GTR", "at": (0, .715), "size": (.44, .105)})
    new.append((p[t.ravel()], n[t.ravel()], np.asarray(pt)[t.ravel()]))
    rows = []
    for p, n, t in new:
        r = np.zeros((len(p), 8)); r[:, :3] = p * q; r[:, 3:6] = n * 32767; r[:, 6] = t; r[:, 7] = 232; rows.append(np.round(r))
    add, inv = np.unique(np.concatenate(rows).astype(np.int16), axis=0, return_inverse=True)
    f = inv.ravel().reshape(-1, 3)
    # Triangles face the way their normals point.
    a = add[f][:, :, :3].astype(float); fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); keep = np.linalg.norm(fn, axis=1) > 1
    back = (fn * add[f][:, :, 3:6].astype(float).mean(1)).sum(1) < 0; f[back] = f[back][:, ::-1]; f = f[keep]
    T = T[~gone]; used, T2 = np.unique(T, return_inverse=True)
    parts[0] = (np.vstack([g[used], add]), np.vstack([T2.reshape(-1, 3), f + len(used)]))
    write(dst, head, parts); print(dst, len(parts[0][0]), "vertices", len(parts[0][1]), "triangles")


if __name__ == "__main__":
    main(*sys.argv[1:3])
