"""What every rebuilt cabin needs: opening the original file, laying new pieces and pictures into it, seats, and saving.

Used by the build-*-cabin.py scripts of the WRX, Furai, Grand Commander and Gladiator.
"""
import gzip
import importlib.util
import io
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from cabin_parts import disc, lathe, plate, stitches, surface, tube, turn  # noqa: E402
from car_ends import LETTERS  # noqa: E402


def load(name, path):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


bc, ft = load("batur", "build-batur-cabin.py"), load("ftype", "build-f-type-cabin.py")
box, font, picture, rounded, skin, sweep, pad, VERTEX = ft.box, ft.font, ft.picture, ft.rounded, ft.skin, ft.sweep, ft.pad, bc.VERTEX
HIDE, PLASTIC, GLOSS, METAL, CLOTH, DIALS, MAP, MIRROR, WING = 90, 91, 92, 93, 94, 20, 21, 24, 25
STROKES = {**LETTERS, "Z": [[(0, 1), (1, 1), (0, 0), (1, 0)]], "W": [[(0, 1), (.25, 0), (.5, .72), (.75, 0), (1, 1)]]}


class Cabin:
    def __init__(self, name, source, colour, finish, room=2):
        self.name, self.finish, self.colour = name, finish, colour
        git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{source}:models/{f}"]); raw = gzip.decompress(git(name + "-cockpit.bin")); old = np.array(Image.open(io.BytesIO(git(name + "-cockpit.webp"))).convert("RGB")); o, P = 20, []
        while o < len(raw):
            nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; P.append(bc.Part(v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int), old)); o += 4 * ni
        h = old.shape[0]; im = np.zeros((room * h, old.shape[1], 3), np.uint8); im[:h] = old; self.sheet = bc.Sheet(im); self.sheet.y = h + 10; self.head = raw[:20]; self.P = P; self.c, self.w, self.panes = P
        for p in P: live = np.isin(p.m, (DIALS, MAP, MIRROR, WING)); p.v["uv"][~live, :, 1] = np.round(p.v["uv"][~live, :, 1] / room)
        self.tile = {n: self.sheet.put(np.full((14, 14, 3), t, np.uint8)) for n, t in colour.items()}
        self.X, self.y, self.z = np.abs(self.c.c[:, 0]), self.c.c[:, 1], self.c.c[:, 2]; self.wide = np.maximum(np.abs(self.c.lo[:, 0]), np.abs(self.c.hi[:, 0]))

    def give(self, s, name): p = self.c; s = s & p.keep; p.v["uv"][s] = np.round(self.sheet.uv(self.tile[name], .5, .5) * 8192); p.v["m"][s] = self.finish[name]
    def corners(self, p, q, n, kind, uv, shade):
        g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.clip(n, -1, 1) * 127); g["m"] = kind; g["uv"] = np.round(uv * 8192); g["o"] = shade(q) if callable(shade) else shade; p.extra.append(g)
    def add(self, mesh, name, shade=235, to=None): self.corners(to or self.c, mesh[0], mesh[1], self.finish[name], self.sheet.uv(self.tile[name], .5, .5), shade)
    def panel(self, mesh, at, kind, to=None): self.corners(to or self.c, mesh[0], mesh[1], kind, self.sheet.uv(at, mesh[2][..., 0], mesh[2][..., 1]) if at else mesh[2], 240)
    def show(self, size, at, pic, kind=GLOSS, to=None, **k): m = plate(*size); self.panel(turn(m[:2], at, **k) + (m[2],), self.sheet.put(pic), kind, to)
    def screen(self, size, at, kind, **k): q, n, uv = plate(*size); self.panel(turn((q, n), at, **k) + (np.stack([uv[..., 0], 1 - uv[..., 1]], -1),), None, kind)
    def text(self, size, at, t, bg="gloss", ink=(228, 229, 230), scale=.62, to=None, **k): px = max(24, int(size[0] * 4200)), max(20, int(size[1] * 4200)); self.show(size, at, picture(*px, self.colour[bg], lambda d, u: d.text((px[0] * u / 2, px[1] * u / 2), t, fill=ink, font=font(px[1] * u * scale), anchor="mm")), self.finish[bg], to, **k)
    def patch(self, sel, xs, zs, name, down=.005, rounds=2000):
        """A smooth skin under torn edges, seen from above: chosen triangles give the height, the holes between them are stretched over."""
        whole = self.c.keep.copy(); self.c.keep &= sel; x, z = np.meshgrid(xs, zs); h = self.hit(x.ravel(), z.ravel(), 1, 1)[:, 1].reshape(x.shape); self.c.keep[:] = whole
        gap = np.isnan(h); known = h; h = np.where(gap, np.nanmean(h), h); near = lambda h: (lambda e: (e[:-2, 1:-1] + e[2:, 1:-1] + e[1:-1, :-2] + e[1:-1, 2:]) / 4)(np.pad(h, 1, mode="edge"))
        for _ in range(rounds): h = np.where(gap, near(h), known)
        for _ in range(8): h = near(h)
        h = np.where(gap, h, np.minimum(h, known)); gz, gx = np.gradient(h, zs, xs); n = np.stack([-gx, 0 * h + 1, -gz], -1); print("   patch", int(gap.sum()), "holes of", h.size); self.add(surface(np.stack([x, h - down, z], -1), n / np.linalg.norm(n, axis=-1, keepdims=True)), name)
    def sew(self, path, up, name="thread", to=None): self.add(stitches(path, up, .0032, .0066), name, to=to)
    def face(self, at, r, pic, tilt=0., to=None, **k): q, n, uv = disc((0, 0, 0), r, r, tilt); self.panel(turn((q, n), at, **k) + (uv,), self.sheet.put(pic), GLOSS, to)

    def twin(self, s, dy=0., dz=0.):
        """The mirror image of chosen triangles on the other side of the car, such as a whole seat."""
        g = self.c.v[s & self.c.keep][:, ::-1].copy(); g["p"] = np.round(g["p"] * np.array([-1., 1, 1]) + np.array([0, dy, dz]) * 12000); g["n"] = np.clip(g["n"].astype(int) * [-1, 1, 1], -127, 127); self.c.extra.append(g); print("   mirrored", len(g))

    def move(self, s, out=False, grip=1.):
        """Put cabin triangles on the steering wheel so that they turn with it, or (out) wheel triangles back into the cabin. The game draws the wheel `grip` times its size."""
        a, b = (self.w, self.c) if out else (self.c, self.w); s = s & a.keep; x, y, z, lean = struct.unpack("<4f", self.head[4:20]); e, i = np.cos(lean), np.sin(lean); R = np.array([[1, 0, 0], [0, e, -i], [0, i, e]]); g = a.v[s].copy(); p = g["p"] / 12000; n = g["n"].astype(float); at = np.array([x, y, z])
        p, n = (p * grip @ R.T + at, n @ R.T) if out else ((p - at) @ R / grip, n @ R); g["p"] = np.round(p * 12000); g["n"] = np.round(np.clip(n, -127, 127)); b.extra.append(g); a.keep &= ~s; print("   moved", int(s.sum()), p.min((0, 1)).round(3), p.max((0, 1)).round(3))

    def flat(self, i, eye):
        """Middle, axes (across, up, facing the eye), width and height of a flat piece of the cabin."""
        c = self.c; q = c.v["p"][c.k == i].astype(float) / 12000; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); n = n[np.argmax(np.linalg.norm(n, axis=1))]; n /= np.linalg.norm(n); at = (c.lo[i] + c.hi[i]) / 2; n = n if n @ (eye - at) > 0 else -n
        side = np.array([1., 0, 0]) if abs(n[0]) < .95 else np.array([0, 0, 1.]); ex = side - (side @ n) * n; ex /= np.linalg.norm(ex); ey = np.cross(n, ex); d = q.reshape(-1, 3) - at; return at, np.stack([ex, ey, n], 1), np.ptp(d @ ex), np.ptp(d @ ey)

    def label(self, pieces, where, words, eye, ink=(226, 228, 230), bg="dark", grow=1.):
        """Print words in place of the flat piece (one of `pieces`) nearest to a point."""
        c = self.c; i = pieces[np.argmin(np.linalg.norm((c.lo + c.hi)[pieces] / 2 - where, axis=1))]; at, R, a, b = self.flat(i, eye); c.keep &= c.k != i; a, b = a * grow, max(b, .0044) * grow; q, m, uv = plate(a, b); px = int(a * 10000), int(b * 10000); lines = words.split("\n")
        self.panel((q @ R.T + at + R[:, 2] * .0006, m @ R.T, uv), self.sheet.put(picture(*px, self.colour[bg], lambda d, u: [d.text((px[0] * u / 2, px[1] * u * (j + .5) / len(lines)), s, fill=ink, font=font(min(px[1] * u * .92 / len(lines), px[0] * u * 1.40 / max(len(s), 1))), anchor="mm") for j, s in enumerate(lines)])), self.finish[bg])

    def hit(self, a, b, axis, way):
        """First surface met along an axis: axis 0 looks sideways at (y, z) = (a, b), axis 1 looks along y at (x, z), axis 2 along z at (x, y)."""
        p = self.c; q = p.v["p"][p.keep].astype(float) / 12000; i, j = [n for n in range(3) if n != axis]; A, B, C = q[:, 0], q[:, 1], q[:, 2]; d = (B[:, i] - A[:, i]) * (C[:, j] - A[:, j]) - (C[:, i] - A[:, i]) * (B[:, j] - A[:, j]); d = np.where(np.abs(d) < 1e-12, 1e-12, d); out = []
        for s, t in zip(np.atleast_1d(a), np.atleast_1d(b)):
            u = ((s - A[:, i]) * (C[:, j] - A[:, j]) - (C[:, i] - A[:, i]) * (t - A[:, j])) / d; v = ((B[:, i] - A[:, i]) * (t - A[:, j]) - (s - A[:, i]) * (B[:, j] - A[:, j])) / d; k = (u >= 0) & (v >= 0) & (u + v <= 1)
            h = A[k, axis] + u[k] * (B[k, axis] - A[k, axis]) + v[k] * (C[k, axis] - A[k, axis]); r = np.zeros(3); r[i], r[j] = s, t; r[axis] = (h.max() if way > 0 else h.min()) if len(h) else np.nan; out.append(r)
        return np.array(out)

    def seat(self, x, dy=0., dz=0., word="", ink="thread", middle="suede", edge="hide", slim=1., belts=True):
        """A sports seat: cushion, back and headrest with bolsters, seams, stitching and a word sewn under the headrest."""
        n, m = 34, 53; grid = np.stack([*np.meshgrid(np.arange(m), np.arange(n)), np.zeros((n, m))], -1).astype(float); col = surface(grid, np.zeros_like(grid) + [0, 0, 1.])[0][..., 0].mean(1); col = np.floor(col) + .5; a = np.interp(col, np.arange(m), np.linspace(0, 2 * np.pi, m)); lay = np.abs(np.cos(a)) ** .42; front = np.sin(a) > 0
        go = np.array([x, dy, dz]); soft = lambda p: np.round(np.clip(125 + (p[..., 1] - .28 - dy) * 520, 115, 240)).astype(int); put = lambda m_, name, s=235: self.add((m_[0] * [slim, 1, 1] + go, m_[1]), name, s)
        for j, (way, across, high, dip, roll) in enumerate((([(.290, -.135), (.340, -.065), (.333, .135), (.317, .395)], [(0, .186), (.3, .218), (1, .224)], .062, .022, .60), ([(.340, .375), (.505, .465), (.705, .530), (.900, .577)], [(0, .216), (.45, .232), (.80, .224), (1, .160)], .052, .024, .60), ([(.820, .560), (.945, .587), (1.065, .599)], [(0, .140), (.5, .130), (1, .104)], .044, .004, .80))):
            q, line, up = pad(way, across, high, 1, 0, dip, n, roll, .022)
            if j < 2 and len(col) == len(q[0]):
                for s, name in ((front & (lay < .62), middle), (front & (lay >= .62) & (lay < .90), "hide"), (~front | (lay >= .90), edge)): put((q[0][s], q[1][s]), name, soft)
            else: put(q, "hide", soft)
            for g in (-.62, .62): put(tube(line(g, .0006)[3:-3], .0021, 7), "seam"); put(stitches(line(g * 1.06, .0014)[3:-3], np.abs(up).mean(0) * [0, 1, -1], .0032, .0066), "thread", 255)
            if j == 1 and word:
                rowat = lambda g, i: np.array([np.interp(i, np.arange(n), line(g, .0032)[:, k]) for k in range(3)]); w = .036; x0 = (len(word) * w - .010) / 2
                for h, ch in enumerate(word):
                    for stroke in STROKES[ch]: put(tube(np.array([rowat((x0 - h * w - b * .026) / .225, 21.6 + e * 2.0) for b, e in np.array(stroke, float)]), .0019, 7), ink, 255)
        for s in (-1, 1): put(tube([(s * .045, .890, .588), (s * .045, .960, .600)], .0060, 12), "chrome"); put(turn(box(.020, .035, .44, .008), (s * .170, .222, .145)), "dark", 140)
        put(turn(box(.33, .46, .030, .014), (0, .545, .603), -.30), "plastic", 170); put(turn(box(.40, .060, .46, .020), (0, .262, .145)), "plastic", 120); s = -np.sign(x)
        if belts: put(turn(box(.024, .055, .030, .006), (s * .232, .385, .375), .3), "gloss"); put(turn(box(.018, .016, .006, .002, 3), (s * .232, .4110, .3870), .3 - np.pi / 2), "red")

    def knob(self, at, r, high, words, ring="alloy", **k):
        """A round control: black collar, coloured ring, knurled metal side and a printed face."""
        self.add(turn(lathe([(r * 1.22, -.004), (r * 1.22, .0030), (r * 1.15, .0046), (r, .0040)], 64), at, **k), "gloss"); self.add(turn(lathe([(r * 1.10, .0040), (r * 1.10, .0060), (r * 1.02, .0066)], 64), at, **k), ring)
        self.add(turn(lathe([(r, .002), (r * .97, high - .002), (r * .92, high), (r * .81, high + .0002), (r * .775, high - .0008)], 64), at, **k), "alloy")
        for g in np.arange(0, 2 * np.pi, np.pi / 15): self.add(turn(turn(box(.0010, .0010, high * .7, .0004, 2), (r * .985 * np.cos(g), r * .985 * np.sin(g), high * .52)), at, **k), "dark")
        q, n, uv = disc((0, 0, high - .0006), r * .785, r * .785); self.panel(turn((q, n), at, **k) + (uv,), self.sheet.put(picture(110, 110, (12, 12, 14), lambda d, u: (d.text((55 * u, 58 * u), words, fill=(238, 239, 241), font=font((34 if len(words) < 3 else 24) * u), anchor="mm"), d.line([(55 * u, 8 * u), (55 * u, 26 * u)], fill=(232, 58, 40), width=5 * u)))), GLOSS)

    def cluster(self, left, right, r, tilt, hood=0., a=2.4):
        """Working rev counter (left) and speedometer (right) with the trip display between them, all shown from the live canvas; `hood` adds deep round cowls."""
        W = 384 * a; r0 = min(158, W * .2); off = max(r0 + 34, W / 2 - 390); live = lambda u, v: np.clip(np.stack([u / W, 1 - v / 384], -1), .002, .998); up = np.array([0, np.sin(tilt), np.cos(tilt)]); left, right = np.array(left), np.array(right)
        for c, u0 in ((left, W - off), (right, off)):
            q, n, uv = disc(c, r, r, tilt); self.panel((q, n, live(u0 + (uv[..., 0] - .5) * 2.06 * r0, 196 + (uv[..., 1] - .5) * 2.06 * r0)), None, DIALS)
            if hood: self.add(turn(lathe([(r * .985, .0004), (r * 1.02, .004), (r * 1.08, hood - .006), (r * 1.13, hood + .001), (r * 1.29, hood + .002), (r * 1.34, hood - .006), (r * 1.34, hood * .3)], 80), c, -tilt), "plastic")
            self.add(turn(lathe([(r * 1.045, .0002), (r * 1.040, .0050), (r * 1.005, .0060), (r * .975, .0030), (r * .970, .0006)], 80), c, -tilt), "alloy")
        mid = (left + right) / 2; h = r * 2.0; w = h * 232 / 350; self.add(turn(box(np.abs(right - left)[0] - r * .9, h * 1.10, .006, .002), mid - up * .0050, -tilt), "gloss"); q, n, uv = plate(w, h); q, n = turn((q, n), mid + up * .0004, -tilt); self.panel((q, n, live(W / 2 + (uv[..., 0] - .5) * 232, 10 + uv[..., 1] * 350)), None, DIALS)

    def save(self, trim=False):
        out = [self.head]
        if trim:      # cut the unused foot off a tall print sheet
            H = self.sheet.im.shape[0]; used = min(H, -(-(self.sheet.y + self.sheet.row + 8) // 256) * 256); self.sheet.im = self.sheet.im[:used]
            for p in self.P:
                for g in [p.v] + list(p.extra): live = np.isin(g["m"], (DIALS, MAP, MIRROR, WING)); g["uv"][~live, 1] = np.round(g["uv"][~live, 1] * (H / used))
        for p in self.P:
            v = np.concatenate([p.v[p.keep]] + list(p.extra)).reshape(-1); v, i = np.unique(v.view(np.dtype((np.void, 16))), return_inverse=True); v = v.view(VERTEX); t = i.reshape(-1, 3).astype("<u4"); out += [struct.pack("<2I", len(v), t.size), v.tobytes(), t.tobytes()]; print("  ", len(v), "corners", len(t), "triangles")
        with open(os.path.join(ROOT, "models", self.name + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
        Image.fromarray(self.sheet.im).save(os.path.join(ROOT, "models", self.name + "-cockpit.webp"), quality=93, method=6); print("   sheet used to", self.sheet.y + self.sheet.row, "of", self.sheet.im.shape[0])
