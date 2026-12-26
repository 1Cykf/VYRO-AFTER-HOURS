"""Shared by finish-bentley.py and finish-hellcat.py: what a car's nose and tail are made of.

Everything here is fitted to the bodywork it goes on: `opening` traces a hole in
the paint, `skin` follows the panel round it, and the lamps, meshes and trims are
laid between the two."""
import importlib.util
import os
import struct

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

spec = importlib.util.spec_from_file_location("supra", os.path.join(os.path.dirname(os.path.abspath(__file__)), "finish-supra.py"))
su = importlib.util.module_from_spec(spec); spec.loader.exec_module(su)
gto, coarse = su.gto, su.coarse
PAINT, GLASS, GLOSS_BLACK, MATTE_BLACK, METAL, CHROME, RED_LENS, TAIL, BRAKE, HEADLAMP, CREAM, AMBER, CLEAR, ORANGE = 0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 13, 23, 24
OUT, BACK = np.array([0, 0, -1.]), np.array([0, 0, 1.])
LETTERS = {**gto.LETTERS, **su.LETTERS,
           '.': [[(.42, .02), (.58, .02)]], 'S': [[(1, .82), (.8, 1), (.2, 1), (0, .82), (0, .66), (.2, .52), (.8, .48), (1, .34), (1, .18), (.8, 0), (.2, 0), (0, .18)]],
           'L': [[(0, 1), (0, 0), (1, 0)]], '-': [[(.2, .45), (.8, .45)]], ' ': [], 'V': [[(0, 1), (.5, 0), (1, 1)]], 'W': [[(0, 1), (.25, 0), (.5, .75), (.75, 0), (1, 1)]], '9': [[(.95, .55), (.75, .45), (.25, .45), (0, .6), (0, .85), (.25, 1), (.75, 1), (1, .85), (1, .2), (.75, 0), (.2, 0), (.05, .1)]], 'Y': [[(0, 1), (.5, .5), (1, 1)], [(.5, .5), (.5, 0)]],
           'R': [[(0, 0), (0, 1), (.7, 1), (1, .82), (1, .64), (.7, .48), (0, .48)], [(.5, .48), (1, 0)]], 'O': [[(.2, 0), (0, .2), (0, .8), (.2, 1), (.8, 1), (1, .8), (1, .2), (.8, 0), (.2, 0)]],
           'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]], 'E': [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .52), (.8, .52)]], 'T': [[(0, 1), (1, 1)], [(.5, 1), (.5, 0)]],
           'C': [[(1, .82), (.8, 1), (.2, 1), (0, .8), (0, .2), (.2, 0), (.8, 0), (1, .18)]], 'A': [[(0, 0), (.5, 1), (1, 0)], [(.2, .38), (.8, .38)]], 'N': [[(0, 0), (0, 1), (1, 0), (1, 1)]],
           'G': [[(1, .82), (.8, 1), (.2, 1), (0, .8), (0, .2), (.2, 0), (.8, 0), (1, .2), (1, .48), (.6, .48)]], 'D': [[(0, 0), (0, 1), (.65, 1), (1, .72), (1, .28), (.65, 0), (0, 0)]],
           'P': [[(0, 0), (0, 1), (.75, 1), (1, .85), (1, .62), (.75, .47), (0, .47)]], 'F': [[(0, 0), (0, 1), (1, 1)], [(0, .52), (.75, .52)]], 'K': [[(0, 0), (0, 1)], [(1, 1), (0, .42)], [(.32, .6), (1, 0)]],
           '0': [[(.2, 0), (0, .2), (0, .8), (.2, 1), (.8, 1), (1, .8), (1, .2), (.8, 0), (.2, 0)]], '1': [[(.2, .78), (.55, 1), (.55, 0)]], '2': [[(0, .8), (.2, 1), (.8, 1), (1, .8), (1, .6), (0, 0), (1, 0)]],
           '7': [[(0, 1), (1, 1), (.35, 0)]], '3': [[(0, .85), (.2, 1), (.8, 1), (1, .82), (1, .66), (.75, .52), (1, .36), (1, .18), (.8, 0), (.2, 0), (0, .15)], [(.4, .52), (.75, .52)]]}


def smooth(line, n):
    """Even points round a closed outline (no repeat at the end)."""
    p = np.vstack([line, line[:1]]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.linspace(0, s[-1], n, endpoint=False)
    return np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]


def tidy(line, order):
    """Take the facets out of a traced outline, keeping its shape."""
    c = (line.max(0) + line.min(0)) / 2; d = line - c; w = d.max(0); u = d / w; a = np.arctan2(u[:, 1], u[:, 0]); r = np.hypot(*u.T)
    m = lambda t: np.stack([f(i * t) for i in range(order + 1) for f in ((np.cos, np.sin) if i else (np.cos,))], -1)
    k, *_ = np.linalg.lstsq(m(a), r, rcond=None); t = np.linspace(0, 2 * np.pi, len(line), endpoint=False); R = m(t) @ k
    return c + np.c_[R * np.cos(t), R * np.sin(t)] * w


def ellipse(cx, cy, rx, ry, n=96, power=2.):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); c, s = np.cos(a), np.sin(a); f = (np.abs(c) ** power + np.abs(s) ** power) ** (-1 / power)
    return np.c_[cx + rx * f * c, cy + ry * f * s]


class Ends:
    def __init__(self, V, T, k, lite):
        self.V, self.T, self.k, self.lite = V, T, k, lite
        self.P, self.tag = V[:, :3] / k, V[T[:, 0], 6].copy(); self.Q = self.P[T]; self.c = self.Q.mean(1); self.X = np.abs(self.c[:, 0])
        self.y, self.z = self.c[:, 1], self.c[:, 2]; self.drop = np.zeros(len(T), bool); self.new = gto.Parts(k)

    def of(self, *t): return np.isin(self.tag, t)
    def box(self, x0, x1, y0, y1, z0, z1): return (self.X > x0) & (self.X < x1) & (self.y > y0) & (self.y < y1) & (self.z > z0) & (self.z < z1)
    def like(self, *bounds, near=.010):
        """Whole parts of the original mesh by their extent (x0, x1, y0, y1, z0, z1), given for the car's right side; both sides are found."""
        if not hasattr(self, "part"):
            t = np.unique(np.c_[np.round(self.P[self.T.ravel()] * self.k), np.repeat(self.tag, 3)].astype(int), axis=0, return_inverse=True)[1].reshape(-1, 3); n = t.max() + 1
            L = connected_components(coo_matrix((np.ones(2 * len(t)), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (n, n)), directed=False)[1]; self.part = L[t[:, 0]]; self.span = np.full((L.max() + 1, 3, 2), 9.); self.span[..., 1] = -9
            for a in range(3): np.minimum.at(self.span[:, a, 0], self.part, self.Q[:, :, a].min(1)); np.maximum.at(self.span[:, a, 1], self.part, self.Q[:, :, a].max(1))
        s = self.span; m = s.copy(); m[:, 0] = -s[:, 0, ::-1]; near = near * (2 if self.lite else 1); hit = np.zeros(len(s), bool)
        for b in bounds: b = np.reshape(b, (3, 2)); g = (np.abs(s - b).max((1, 2)) < near) | (np.abs(m - b).max((1, 2)) < near); hit |= g; print("   part", b.ravel().tolist(), int(g.sum()))
        out = np.zeros(len(self.T), bool); out[:len(self.part)] = hit[self.part]; return out
    def shade(self, s): self.new.shade = s
    def recolour(self, sel, t, s=255):
        """Give triangles their own corners in a new finish, so neighbours keep theirs."""
        i = self.T[sel]; v = self.V[i.ravel()].copy(); v[:, 6], v[:, 7] = t, s
        self.T = self.T.copy(); self.T[sel] = len(self.V) + np.arange(i.size).reshape(-1, 3); self.V = np.concatenate([self.V, v]); self.tag[sel] = t

    def cut(self, sel, n, d):
        """Split chosen triangles along the plane n.p = d, so that a finish can change exactly on that line."""
        n = np.asarray(n, float); h = self.Q[sel] @ n - d; h[np.abs(h) < 1e-5] = 0; cross = (h.min(1) < 0) & (h.max(1) > 0); i = np.where(sel)[0][cross]; h = h[cross]; new, v, at = [], [], len(self.V)
        for t, e in zip(self.T[i], h):
            ring = []
            for a in range(3):
                b = (a + 1) % 3; ring.append((t[a], e[a]))
                if e[a] * e[b] < 0:
                    lo, hi = (a, b) if t[a] < t[b] else (b, a); f = e[lo] / (e[lo] - e[hi]); w = np.round(self.V[t[lo]] + f * (self.V[t[hi]].astype(float) - self.V[t[lo]])); w[6] = self.V[t[0], 6]; ring.append((at + len(v), 0)); v.append(w)
            for way in (1, -1):
                q = [j for j, g in ring if g * way >= 0]; new += [(q[0], q[m], q[m + 1]) for m in range(1, len(q) - 1)]
        keep = np.ones(len(self.T), bool); keep[i] = False
        if v: self.V = np.concatenate([self.V, np.array(v).astype(self.V.dtype)])
        tag = self.tag; drop = self.drop; self.T = np.concatenate([self.T[keep], np.array(new, np.int64).reshape(-1, 3)]); self.P = self.V[:, :3] / self.k; self.tag = self.V[self.T[:, 0], 6].copy(); self.drop = np.r_[drop[keep], np.zeros(len(new), bool)]
        self.Q = self.P[self.T]; self.c = self.Q.mean(1); self.X = np.abs(self.c[:, 0]); self.y, self.z = self.c[:, 1], self.c[:, 2]

    # ---------------------------------------------------- the bodywork
    def openings(self, near):
        """near: triangles to look at. Returns a test for points (x, y) with no paint over them."""
        q = self.Q[near & self.of(PAINT) & ~self.drop]; a, b, d = (np.c_[np.abs(q[:, j, 0]), q[:, j, 1]] for j in range(3))
        det = (b[:, 1] - d[:, 1]) * (a[:, 0] - d[:, 0]) + (d[:, 0] - b[:, 0]) * (a[:, 1] - d[:, 1]); ok = np.abs(det) > 1e-9; a, b, d, det = a[ok], b[ok], d[ok], det[ok]
        def free(x, y):
            x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); shape = x.shape; out = []
            for X, Y in zip(np.array_split(x.ravel(), max(1, x.size // 400)), np.array_split(y.ravel(), max(1, x.size // 400))):
                X, Y = np.abs(X)[:, None], Y[:, None]
                u = ((b[:, 1] - d[:, 1]) * (X - d[:, 0]) + (d[:, 0] - b[:, 0]) * (Y - d[:, 1])) / det
                v = ((d[:, 1] - a[:, 1]) * (X - d[:, 0]) + (a[:, 0] - d[:, 0]) * (Y - d[:, 1])) / det
                out.append(~((u > -.01) & (v > -.01) & (u + v < 1.01)).any(1))
            return np.concatenate(out).reshape(shape)
        return free

    def opening(self, near, cx, cy, reach=.5, n=120):
        """Outline of the hole in the paint round (cx, cy)."""
        free = self.openings(near); a = np.linspace(0, 2 * np.pi, n, endpoint=False); r = np.arange(.004, reach, .0015)
        ok = free(cx + r * np.cos(a)[:, None], cy + r * np.sin(a)[:, None]); first = np.where(ok.all(1), len(r) - 1, np.argmin(ok, 1)); R = r[first]
        R = np.median(np.stack([np.roll(R, j) for j in range(-2, 3)]), 0); return np.c_[cx + R * np.cos(a), cy + R * np.sin(a)]

    def skin(self, near, x0, x1, y0, y1, n=3):
        """Smooth z(x, y) through the paint in a window (outermost layer)."""
        v = np.unique(self.T[near & self.of(PAINT) & ~self.drop]); p = self.V[v, :3] / self.k; p[:, 0] = np.abs(p[:, 0]); p = p[(p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; m = lambda x, y: np.stack([((x - cx) * 5) ** i * ((y - cy) * 5) ** j for i in range(n + 1) for j in range(n + 1 - i)], -1)
        w = np.ones(len(p)); s = np.sign(np.median(p[:, 2]))
        for _ in range(12):   # lean towards the outside, away from inner flanges
            c, *_ = np.linalg.lstsq(m(p[:, 0], p[:, 1]) * w[:, None], p[:, 2] * w, rcond=None); e = (p[:, 2] - m(p[:, 0], p[:, 1]) @ c) * s; w = np.where(e < -.006, .05, 1.)
        self.fit = (len(p), float(np.abs(e[w > .5]).mean()))
        return lambda x, y: m(*np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))) @ c

    # ---------------------------------------------------- pieces
    def at(self, skin, way): return lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, skin(x, y) + way[2] * np.asarray(up)), -1)

    def dish(self, line, centre, at, deep, tag, way, rings=9, start=0., power=2.):
        """Recess (or, with a negative depth, a dome) inside an outline."""
        q = np.linspace(1, .001, 3 if self.lite else rings)[:, None]; l = np.vstack([line, line[:1]]); c = np.asarray(centre)
        self.new.grid(at(c[0] + (l[:, 0] - c[0]) * q, c[1] + (l[:, 1] - c[1]) * q, -start - deep * (1 - q ** power)), tag, way)

    def rim(self, line, at, up, r, tag, way, flat=1.): self.new.rod(at(line[:, 0], line[:, 1], up), r, tag, way, 5 if self.lite else 10, closed=True, flat=flat)

    def wall(self, line, at, up0, up1, tag, way, shrink=1.):
        l = np.vstack([line, line[:1]]); c = line.mean(0); m = c + (l - c) * shrink; self.new.grid(np.stack([at(l[:, 0], l[:, 1], up0), at(m[:, 0], m[:, 1], up1)]), tag, way)

    def dome(self, x, y, rx, ry, at, up, high, tag, way, seg=None, sides=(1, -1)):
        a = np.linspace(0, 2 * np.pi, (7 if self.lite else 17) if seg is None else seg); h = np.linspace(np.pi / 2, .001, 2 if self.lite else 5)[:, None]
        self.new.grid(at(x + rx * np.sin(h) * np.cos(a), y + ry * np.sin(h) * np.sin(a), up + high * np.cos(h)), tag, way, sides)

    def diamonds(self, at, x, y, pitch, bar, way, inside, tag=METAL, shade=150, lean=1.):
        """Crossed-wire grille: bars on both slants, the second set lying over the first."""
        _, mesh = su.lamp_tools(self.new, self.lite, OUT, BACK); s = np.hypot(1, lean); p = lambda u, v: ((u - v) / s, (u + v) * lean / s)
        lo, hi = (x[0] * s + y[0] * s / lean) / 2, (x[1] * s + y[1] * s / lean) / 2; a, b = (y[0] * s / lean - x[1] * s) / 2, (y[1] * s / lean - x[0] * s) / 2
        mesh(lambda u, v, up=0.: at(*p(np.asarray(u), np.asarray(v)), up), (lo, hi), (a, b), pitch, bar, way,
             lambda u, v: (lambda X, Y: (X > x[0]) & (X < x[1]) & (Y > y[0]) & (Y < y[1]) & inside(X, Y))(*p(np.asarray(u), np.asarray(v))), tag, shade)

    def write(self, text, at, w, h, gap, r, tag, way, x0=0.):
        x = -(len(text) * (w + gap) - gap) / 2
        for ch in text:
            for line in LETTERS[ch]:
                p = np.array([at(x0 + np.sign(way[2]) * (x + a * w), (b - .5) * h) for a, b in line])
                self.new.rod(p, r, tag, way, 5 if self.lite else 8, (1,), flat=.7)
            x += w + gap

    def plate(self, cy, z0, tilt, bend, w, h, text, way, tag=CREAM, ink=MATTE_BLACK, frame=GLOSS_BLACK, size=(.034, .062, .012)):
        """A number plate in a thin frame, with raised characters."""
        s = way[2]; put = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), cy + np.asarray(y, float), z0 + tilt * np.asarray(y) - s * bend * np.asarray(x) ** 2 + s * np.asarray(up)), -1)
        x = np.linspace(-w, w, 9)[:, None]; self.new.grid(put(x, np.array([[-h, h]]), .003), tag, way, (1,)); self.shade(110); self.new.grid(put(x * 1.02, np.array([[-h, h]]) * 1.06, -.001), MATTE_BLACK, way, (1,)); self.shade(255)
        e = ellipse(0, 0, w, h, 72, 14.); self.new.rod(put(e[:, 0], e[:, 1], .003), .0034, frame, way, 5 if self.lite else 8, (1,), closed=True)
        self.write(text, lambda x, y: put(x, y, .0036), *size, .0042, ink, way)
        for q in (-1, 1): self.dome(q * w * .92, 0, .004, .004, put, .003, .002, CHROME, way, sides=(1,))

    def hit(self, x, y, sel, far):
        """Outermost surface of chosen triangles, looking along the car at (x, y); far: from behind."""
        q = self.Q[sel]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); ok = np.abs(d) > 1e-9; A, B, C, d = A[ok], B[ok], C[ok], d[ok]; out = []
        for s, t in zip(np.ravel(x), np.ravel(y)):
            u = ((s - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (t - A[:, 1])) / d; v = ((B[:, 0] - A[:, 0]) * (t - A[:, 1]) - (s - A[:, 0]) * (B[:, 1] - A[:, 1])) / d; k = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            z = A[k, 2] + u[k] * (B[k, 2] - A[k, 2]) + v[k] * (C[k, 2] - A[k, 2]); out.append((z.max() if far else z.min()) if k.any() else np.nan)
        return np.array(out).reshape(np.shape(x))

    def ribbon(self, line, half, tag, sel, way, up=.0025, step=.008, across=3, sides=(1, -1)):
        """A strip of light along a path (x, y), lying on chosen triangles. Holes under it are bridged."""
        p = np.asarray(line, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.linspace(0, d[-1], max(2, int(d[-1] / (step * (3 if self.lite else 1))) + 1)); p = np.c_[np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])]
        g = np.gradient(p, axis=0); g /= np.linalg.norm(g, axis=1)[:, None]; n = np.stack([-g[:, 1], g[:, 0]], 1); w = np.interp(t / d[-1], np.linspace(0, 1, np.size(half)), np.atleast_1d(half)); a = np.linspace(-1, 1, 2 if self.lite else across)[:, None]
        x, y = p[:, 0] + n[:, 0] * w * a, p[:, 1] + n[:, 1] * w * a; z = self.hit(x, y, sel, way[2] > 0); i = np.arange(z.size).reshape(z.shape); bad = np.isnan(z)
        if bad.all(): raise SystemExit("ribbon misses the lamp")
        for r in range(len(z)):
            if bad[r].all(): z[r] = z[np.argmin(bad.sum(1))]
            z[r] = np.interp(t, t[~np.isnan(z[r])], z[r][~np.isnan(z[r])])
        if len(t) > 4: e = np.pad(z, ((0, 0), (2, 2)), mode="edge"); m = np.median(np.stack([e[:, j:j + len(t)] for j in range(5)]), 0); z = np.where(np.abs(z - m) > .004, m, z)
        self.new.grid(np.stack([x, y, z + way[2] * up], -1), tag, way, sides)

    def lens(self, x, y, w, h, tag, sel, way, up=.004, high=.004, power=.55, tilt=None, ring=CHROME):
        """A small glowing lens with rounded corners in a bright ring."""
        a = np.linspace(0, 2 * np.pi, 17 if self.lite else 49); c, s = (np.sign(f) * np.abs(f) ** power for f in (np.cos(a), np.sin(a))); g = np.linspace(.004, 1, 2 if self.lite else 7)[:, None]
        q = np.array([[-.7, 0], [.7, 0], [0, 0], [0, .7], [0, -.7]]); z = self.hit(x + q[:, 0] * w, y + q[:, 1] * h, sel, way[2] > 0); z = np.where(np.isnan(z), np.nanmedian(z), z); mx = (z[1] - z[0]) / (1.4 * w) if tilt is None else tilt; z0 = (z * way[2]).max() * way[2]
        X, Y = w * g * c, h * g * s; self.new.grid(np.stack([x + X, y + Y, z0 + mx * X + way[2] * (up + high * (1 - g ** 2))], -1), tag, way); old = self.new.shade; self.shade(170); self.new.rod(np.stack([x + (w + .001) * c[:-1], y + (h + .001) * s[:-1], z0 + mx * w * c[:-1] + way[2] * up], -1), .0013, ring, way, 5 if self.lite else 8, closed=True); self.shade(old)

    def solid(self, mesh, at, R, tag):
        """Put a finished triangle mesh (points, normals) on the car."""
        q, n = mesh; q = q @ np.asarray(R).T + np.asarray(at); n = n @ np.asarray(R).T; v = np.zeros((q.shape[0] * 3, 8), np.int64)
        v[:, :3] = np.round(q.reshape(-1, 3) * self.k); v[:, 3:6] = np.round(n.reshape(-1, 3) * 32767); v[:, 6] = tag; v[:, 7] = self.new.shade
        u, i = np.unique(v, axis=0, return_inverse=True); self.new.V.append(u); self.new.T.append(i.reshape(-1, 3) + self.new.n); self.new.n += len(u)

    def result(self):
        keep = self.T[~self.drop]; V = self.V
        if self.lite: V, keep = coarse(V, keep, self.k)
        used, keep = np.unique(keep, return_inverse=True); keep = keep.reshape(-1, 3); W, U = np.concatenate(self.new.V), np.concatenate(self.new.T)
        return np.concatenate([W, V[used]]), np.concatenate([U, keep + len(W)]), dict(new=len(U), drop=int(self.drop.sum()))


def upright(W, k, by=None):
    """Stand a wheel square on its axle: many sources keep the parked car's camber, which wobbles once the wheel turns.
    A light model is stood up by its full one (by), whose tyre is round enough to measure."""
    from scipy.optimize import minimize
    p = W[:, :3] / k; m = W if by is None else by; q = m[m[:, 6] == 6, :3] / k; q = q[np.hypot(q[:, 1], q[:, 2]) > .8 * np.hypot(q[:, 1], q[:, 2]).max()]
    def frame(v): a = np.array([1, v[0], v[1]], float); a /= np.linalg.norm(a); u = np.cross(a, [0, 0, 1.]); u /= np.linalg.norm(u); return np.stack([a, u, np.cross(a, u)])
    def uneven(v):
        o = (q - [0, v[2], v[3]]) @ frame(v).T; r = np.hypot(o[:, 1], o[:, 2]); b = ((np.arctan2(o[:, 2], o[:, 1]) + np.pi) / 2 / np.pi * 24).astype(int) % 24; e = 0
        for a in (r, o[:, 0], -o[:, 0]): m = np.full(24, -9.); np.maximum.at(m, b, a); e += m.std()
        return e
    v = min((minimize(uneven, s, method="Nelder-Mead", options=dict(initial_simplex=np.array(s) + np.vstack([np.zeros(4), np.diag([.02, .02, .002, .002])]), xatol=1e-6, fatol=1e-7, maxiter=3000)) for s in ([0, 0, 0, 0], [.03, 0, 0, 0], [-.03, 0, 0, 0])), key=lambda r: r.fun)
    F = frame(v.x); G = frame([0, 0]); R = G.T @ F; print("   wheel leant", np.degrees(np.arccos(F[0, 0])).round(2), "degrees, off centre", v.x[2:].round(4), "unevenness", round(uneven([0, 0, 0, 0]), 5), "->", round(v.fun, 5))
    W = W.copy(); W[:, :3] = np.round((p - [0, v.x[2], v.x[3]]) @ R.T * k); W[:, 3:6] = np.round(np.clip(W[:, 3:6] @ R.T, -32767, 32767)); return W


def finish(path, build, done, inside=None):
    """Rebuild a model file; the light one is made from the full one."""
    lite = "-lite" in path; b = open(path, "rb").read(); f = open(path.replace("-lite", ""), "rb").read()
    k = 1e4 if struct.unpack_from("<I", f)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28); rest = b[36 + nv * 16 + ni * 4:]; nv, ni = struct.unpack_from("<2I", f, 28)
    V = np.frombuffer(f, "<i2", nv * 8, 36).reshape(nv, 8).copy(); T = np.frombuffer(f, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64)
    if (V[:, 6] == done).any(): print(path, "already finished"); return
    if lite and inside:
        tag = V[T[:, 0], 6]; c = V[T, :3].mean(1) / k; (x, y0, y1, z0, z1) = inside
        T = T[~((np.abs(c[:, 0]) < x) & (c[:, 1] > y0) & (c[:, 1] < y1) & (c[:, 2] > z0) & (c[:, 2] < z1) & ~np.isin(tag, (PAINT, GLASS)))]
    e = Ends(V, T, k, lite); o = 36 + nv * 16 + ni * 4; e.whole = np.frombuffer(f, '<i2', struct.unpack_from('<I', f, o)[0] * 8, o + 8).reshape(-1, 8); build(e); V, T, note = e.result()
    if getattr(e, "wheel", None):                                    # pieces that belong to the wheel, so they turn with it
        nv, ni = struct.unpack_from("<2I", rest); W = np.frombuffer(rest, "<i2", nv * 8, 8).reshape(-1, 8); I = np.frombuffer(rest, "<u4", ni, 8 + nv * 16); w, i = e.wheel
        rest = struct.pack("<2I", nv + len(w), ni + i.size) + W.tobytes() + w.astype("<i2").tobytes() + I.tobytes() + (i + nv).astype("<u4").tobytes() + rest[8 + nv * 16 + ni * 4:]
    if getattr(e, "turn", None):                                     # a last change to the wheel itself
        nv = struct.unpack_from("<I", rest)[0]; W = e.turn(np.frombuffer(rest, "<i2", nv * 8, 8).reshape(-1, 8).copy()); rest = rest[:8] + W.astype("<i2").tobytes() + rest[8 + nv * 16:]
    with open(path, "wb") as h: h.write(b[:28] + struct.pack("<2I", len(V), T.size) + V.astype("<i2").tobytes() + T.astype("<u4").tobytes() + rest)
    print(path, note, f"now {len(T)} triangles, {len(V)} vertices"); return True
