#!/usr/bin/env python3
"""Trim the Bentley Mulliner Batur's cabin: models/bentley-batur-cockpit.bin and .webp.

The converter kept every part of the car's cabin but lost what it was made of,
so all of it came out one charcoal. The pieces are taken from this repository's
history and each is given its material, after the launch car: a grey roll along
the dash, black fascia with the engine's sound wave, orange-red hide below,
quilted seats with piping, gold selector, organ stops and wheel marker."""
import gzip
import io
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from cabin_parts import FONT, flying_b, join, lathe, stitches  # noqa: E402
from PIL import ImageFont  # noqa: E402

NAME, SOURCE = "bentley-batur", "d43be5a"
HIDE, PLASTIC, GLOSS, METAL, CLOTH, CHROME = 90, 91, 92, 93, 94, 7
VERTEX = np.dtype([("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
COLOUR = {"dark": (40, 40, 43), "grey": (88, 90, 96), "red": (186, 40, 22), "suede": (36, 36, 39), "carpet": (30, 30, 32), "black": (24, 24, 24), "fascia": (30, 28, 27), "gold": (222, 164, 98),
          "silver": (196, 198, 202), "titan": (92, 92, 96), "orange": (226, 72, 24), "thread": (206, 202, 194)}
FINISH = {"dark": HIDE, "grey": HIDE, "red": HIDE, "suede": CLOTH, "carpet": CLOTH, "black": GLOSS, "fascia": GLOSS, "gold": METAL, "silver": METAL, "titan": METAL, "orange": HIDE, "thread": PLASTIC}


def git(path): return subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{path}"])


def charts(v, t):
    """Number the pieces that share corners, picture and finish, as the modeller cut them."""
    q, u = v["p"][t] / 12000., v["uv"][t] / 8192.
    key = np.c_[np.round(q.reshape(-1, 3) * 4000), np.round(u.reshape(-1, 2) * 4000), np.repeat(v["m"][t[:, 0]], 3)].astype(int)
    w = np.unique(key, axis=0, return_inverse=True)[1].reshape(-1, 3)
    g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2)
    return connected_components(g, False)[1][w[:, 0]]


class Part:
    """One mesh of the file, with every triangle free to take a new material."""
    def __init__(self, v, t, sheet):
        self.v, self.k = v[t].copy(), charts(v, t); self.q = self.v["p"] / 12000.; self.c = self.q.mean(1); self.m = self.v["m"][:, 0]
        n = np.cross(self.q[:, 1] - self.q[:, 0], self.q[:, 2] - self.q[:, 0]); self.n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        s = self.v["n"].astype(float).mean(1); self.n *= np.where((self.n * s).sum(1) < 0, -1, 1)[:, None]
        h, w = sheet.shape[:2]; uv = (self.v["uv"] / 8192.).mean(1); self.base = sheet[np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)].astype(int)
        self.base = np.array([np.median(self.base[self.k == i], 0) for i in range(self.k.max() + 1)])[self.k]      # by whole piece
        self.keep = np.ones(len(t), bool); self.done = np.zeros(len(t), bool); self.extra = []
        self.lo = np.array([self.q[self.k == i].reshape(-1, 3).min(0) for i in range(self.k.max() + 1)]); self.hi = np.array([self.q[self.k == i].reshape(-1, 3).max(0) for i in range(self.k.max() + 1)])

    def of(self, *ids): return np.isin(self.k, ids)

    def both(self, *ids):
        """The pieces and their twins across the car."""
        out = list(ids)
        for i in ids:
            a, b = self.lo[i] * 1, self.hi[i] * 1; a[0], b[0] = -self.hi[i][0], -self.lo[i][0]; d = np.abs(self.lo - a).max(1) + np.abs(self.hi - b).max(1); j = int(d.argmin())
            if d[j] < .05: out.append(j)
            else: print("   no twin for", i, d[j].round(3))
        return np.isin(self.k, out)


class Sheet:
    def __init__(self, im): self.im, self.x, self.y, self.row = im, 4, 1060, 0

    def put(self, pic):
        h, w = pic.shape[:2]
        if self.x + w + 4 > self.im.shape[1]: self.x, self.y, self.row = 4, self.y + self.row + 6, 0
        assert self.y + h < self.im.shape[0], "sheet full"
        self.im[self.y - 2:self.y + h + 2, self.x - 2:self.x + w + 2] = np.pad(pic, ((2, 2), (2, 2), (0, 0)), mode="edge"); at = (self.x, self.y, w, h); self.x += w + 6; self.row = max(self.row, h); return at

    def uv(self, at, s, t):
        x, y, w, h = at; H, W = self.im.shape[:2]
        return np.stack([(x + .5 + np.clip(s, 0, 1) * (w - 1)) / W, (y + .5 + np.clip(t, 0, 1) * (h - 1)) / H], -1)


def grain(h, w, seed, blur=1.1):
    r = np.random.default_rng(seed); return np.asarray(Image.fromarray((r.random((h, w)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur)), float) / 255 - .5


def quilt(w, h, pitch=40):
    """Mulliner's quilt: wavy-sided cells, each with a soft swell, sewn in orange over grey."""
    y, x = np.mgrid[0:h, 0:w].astype(float); a, b = x / pitch + y / pitch / .62, x / pitch - y / pitch / .62; a, b = a + .09 * np.sin(2 * np.pi * b), b + .09 * np.sin(2 * np.pi * a)
    da, db = np.abs(a - np.round(a)), np.abs(b - np.round(b)); lift = np.clip(np.minimum(da, db) / .5, 0, 1) ** .5; fa, fb = a - np.floor(a) - .5, b - np.floor(b) - .5
    im = np.array(COLOUR["dark"]) * (.62 + .85 * lift - .30 * (fa - fb) * (1 - lift * .4) + 1.1 * grain(h, w, 5))[..., None]
    for d, run, c in ((da, b, "orange"), (db, a, "orange")): im[(np.abs(d - .05) < .024) & ((run * 6) % 1 < .66)] = COLOUR[c]
    for d, run in ((da, b), (db, a)): im[(np.abs(d - .125) < .016) & ((run * 6) % 1 < .6)] = (112, 112, 116)
    return np.clip(im, 0, 255).astype(np.uint8)


def fascia(w, h):
    """Black lacquer with bronze flake, the W12's sound wave engraved across it."""
    im = np.array(COLOUR["fascia"]) * (1 + 1.1 * grain(h, w, 9, .7))[..., None]; r = np.random.default_rng(3); im[r.random((h, w)) > .994] = (96, 74, 54)
    p = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(p); x = np.arange(int(w * .05), int(w * .66), 3); f = (x - x[0]) / np.ptp(x)
    a = np.abs(r.normal(0, 1, len(x))) * (.10 + .30 * np.exp(-((f - .18) / .07) ** 2) + .42 * np.exp(-((f - .47) / .06) ** 2) + .26 * np.exp(-((f - .80) / .08) ** 2)) * (1 - f ** 6)
    for X, A in zip(x, a): d.line([(X, h * .66 - A * h * .30 - 1), (X, h * .66 + A * h * .30 + 1)], fill=(214, 214, 214), width=2)
    for path in FONT:
        try: font = ImageFont.truetype(path, int(h * .085)); break
        except OSError: font = None
    for i, ch in enumerate("BATUR"): d.text((w * .705 + i * h * .115, h * .69), ch, fill=(220, 220, 220), font=font, anchor="lm")
    return np.asarray(p)


def main():
    raw = gzip.decompress(git(NAME + "-cockpit.bin")); sheet = Sheet(np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB"))); o, P, plain = 20, [], sheet.im.copy()
    for _ in range(3):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; P.append(Part(v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int), plain)); o += 4 * ni
    cabin, wheel, panes = P; tile = {n: sheet.put(np.full((20, 20, 3), c, np.uint8)) for n, c in COLOUR.items()}

    def give(p, s, name):
        s = s & p.keep; p.v["uv"][s] = np.round(sheet.uv(tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]; p.done |= s; return s

    def picture(p, s, u, w, at, kind):
        a, b = p.q[s] @ np.array(u, float), p.q[s] @ np.array(w, float); p.v["uv"][s] = np.round(sheet.uv(at, (a - a.min()) / np.ptp(a), (b.max() - b) / np.ptp(b)) * 8192); p.v["m"][s] = kind; p.done |= s

    def add(p, mesh, name, kind=None):
        q, n = mesh; g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.clip(n, -1, 1) * 127); g["m"] = kind or FINISH[name]; g["uv"] = np.round(sheet.uv(tile[name], .5, .5) * 8192); g["o"] = 235; p.extra.append(g)

    def seam(p, a, b, r, name, near=None):
        """A cord along the line where two sets of pieces meet."""
        def edges(s):
            i = np.round(p.q[s] * 1500).astype(int); e = np.concatenate([np.stack([i[:, j], i[:, (j + 1) % 3]], 1) for j in range(3)]); x = np.concatenate([np.stack([p.q[s][:, j], p.q[s][:, (j + 1) % 3]], 1) for j in range(3)])
            n = np.concatenate([p.n[s]] * 3); return [tuple(sorted((tuple(m[0]), tuple(m[1])))) for m in e], x, n
        ka, xa, na = edges(a); kb = set(edges(b)[0]); seen, out = set(), []
        for k, x, n in zip(ka, xa, na):
            if k in kb and k not in seen and k[0] != k[1] and (near is None or near(x.mean(0))):
                seen.add(k); t = (x[1] - x[0]) / np.linalg.norm(x[1] - x[0]); u = n - t * (n @ t); u /= max(np.linalg.norm(u), 1e-9); w = np.cross(t, u); f = np.linspace(0, 2 * np.pi, 9)
                rim = np.cos(f)[:, None] * u + np.sin(f)[:, None] * w; g = np.stack([x[0] + rim * r, x[1] + rim * r]); from cabin_parts import surface; out.append(surface(g, np.stack([rim, rim])))
        print("   seam", name, len(out))
        if out: add(p, join(*out), name)

    c, k = cabin, cabin.k; own = c.m >= HIDE; X, y, z = np.abs(c.c[:, 0]), c.c[:, 1], c.c[:, 2]; grey = c.base.max(1); flat = np.ptp(c.base, 1) < 14; count = np.bincount(k)[k]
    inside = own & (z > -1.12) & (X < .84)
    # everything first by what the modeller had printed there, then piece by piece
    give(c, inside & flat & (grey < 45) & (count > 6), "dark"); give(c, inside & flat & (grey >= 90) & (grey < 140) & (count > 3) & ~c.of(420, 468, 298), "silver")
    for ids, name in (((121, 139, 167), None), ((236, 352, 159), "suede"), ((135, 175, 263), "black"), ((213,), None)):
        if name: give(c, (c.both(*ids) if ids[0] in (135, 159) and False else c.of(*ids)), name)
    give(c, inside & (y > 1.03) & (X > .5) & (count > 60) & flat & (grey < 45), "suede"); give(c, c.of(784, 352, 236), "suede")
    # doors: black above, orange-red round the pull, black pocket
    s = c.both(126, 145); pull = c.q[c.of(139)].reshape(-1, 3); b = np.linspace(-.67, .37, 12); edge = [pull[(pull[:, 2] >= u) & (pull[:, 2] < w), 1].min() for u, w in zip(b, b[1:])]
    low = c.q[..., 1].min(1) < np.interp(z, (b[1:] + b[:-1]) / 2, edge) + .012; give(c, s & ~low, "red"); give(c, s & low, "dark"); give(c, c.of(139, 992) | (c.of(1002) & ~low), "red"); give(c, c.of(145), "dark"); give(c, c.both(167), "red"); give(c, c.both(135, 175), "black"); give(c, c.both(151), "silver")
    give(c, c.both(174, 176, 188, 190, 193), "gold")
    # footwells
    give(c, c.of(146, 752, 293, 814) & (y < .66), "carpet"); give(c, c.of(752) & (y >= .66), "suede"); give(c, c.of(317, 459, 427), "silver")
    # dash: grey roll, lacquered fascia, black console top, red sides and lower pads
    d = c.of(218); up, face = c.n[:, 1], c.n[:, 2]; give(c, d, "dark")
    front = d & (face > .55) & (y > .80) & (y < 1.0) & (z < -.45); give(c, front, "fascia"); give(c, d & ~front & (y > .955), "grey"); deck = d & (X < .165) & (y < .80) & (z > -.60); give(c, deck, "black")
    give(c, d & ~front & (y >= .80) & (y <= .955), "fascia"); give(c, d & (y < .80) & (X >= .165) & (z > -.62), "red"); give(c, c.of(232, 749, 751, 484, 144, 946), "red"); give(c, c.of(839, 263, 524, 409), "black"); give(c, c.of(416), "dark")
    side = np.array([(c.lo[i][0] > .10 or c.hi[i][0] < -.085) and max(abs(c.lo[i][0]), abs(c.hi[i][0])) < .312 and c.lo[i][1] > .29 and c.hi[i][1] < .835 and c.hi[i][2] < .26 and c.lo[i][2] < -.05 for i in range(k.max() + 1)])[k]
    give(c, inside & side & ~c.of(546, 762, 657, 416, 772, 449) & (c.base.max(1) < 70), "red")      # the console's flanks, piece by piece
    give(c, inside & (X < .15) & (y > .70) & (y < .81) & (z < -.42) & (face > .3) & (grey > 90) & (count > 6) & ~c.of(639, 546, 762, 657), "black")
    p = front & (c.c[:, 0] > .165); picture(c, p, (1, 0, 0), (0, 1, 0), sheet.put(fascia(1000, 260)), GLOSS); c.keep &= ~c.of(797); c.keep &= ~(inside & (count <= 6) & (c.c[:, 0] > .17) & (X < .72) & (y > .82) & (y < .93) & (z < -.5) & (face > .5) & ~c.of(923))
    # console fittings
    give(c, c.of(222, 548, 653, 588, 725), "silver"); give(c, c.of(552, 714), "titan"); give(c, c.of(631, 574, 583, 722), "gold"); give(c, c.of(546, 762, 657), "silver"); give(c, c.of(638, 637), "red"); give(c, c.of(642, 651), "black")
    at = c.q[c.of(574)].reshape(-1, 3).mean(0); near = own & ((np.abs(c.c - at) < .026).all(1) | (np.abs(c.c - at * [-1, 1, 1]) < .026).all(1)) & (y > at[1] - .010) & (z > at[2] - .016); give(c, near & ~(up > .9), "gold")
    icon = inside & (count <= 6) & (X < .20) & (y > .55) & (y < .87) & (z > -.60) & (z < .1) & ~c.done; c.v["m"][icon] = GLOSS
    # seats
    seat = own & (X > .10) & (X < .70) & (y > .30) & (y < 1.26) & (z > -.42) & (z < .54) & (count > 40); wings = c.both(873, 802); cushion = c.both(772, 872); pad = sheet.put(quilt(500, 640))
    give(c, cushion | c.of(295, 449), "dark")
    for s in (wings,):
        for side in (-1, 1):
            for i in np.unique(k[s & (np.sign(c.c[:, 0]) == side)]):
                w = k == i; picture(c, w, (1, 0, 0), (0, .80, -.60) if s is cushion else (0, 1, .2), pad, HIDE)
    give(c, c.both(827, 840), "suede"); shell = seat & ~wings & ~cushion; seam(c, wings, shell | cushion, .0030, "orange"); seam(c, cushion | c.of(295, 449), shell & ~c.of(295, 449), .0026, "orange")
    for i in np.unique(k[c.both(853)]):
        s = k == i; at, n = c.q[s].reshape(-1, 3).mean(0), c.n[s].mean(0); c.keep &= ~s; n /= np.linalg.norm(n); r = np.cross([0, 1, 0], n); r /= np.linalg.norm(r); R = np.stack([r, np.cross(n, r), n], 1); q, m = flying_b(.105, .0006)[0]; add(c, (q @ R.T + at + n * .0015, m @ R.T), "orange")
    # bright rings round the outer vents, a gold line round the instruments
    for i in (269, 923):
        s = k == i; a = c.q[s].reshape(-1, 3); at, n = (a.min(0) + a.max(0)) / 2, c.n[s].mean(0); n /= np.linalg.norm(n); r = np.cross([0, 1, 0], n); r /= np.linalg.norm(r); R = np.stack([r, np.cross(n, r), n], 1); rad = np.ptp(a[:, 1]) / 2
        q, m = lathe([(rad * .90, .001), (rad * .93, .0055), (rad * 1.0, .0065), (rad * 1.06, .0045), (rad * 1.10, -.001)], 60); add(c, (q @ R.T + at, m @ R.T), "silver")
        for f in np.linspace(0, 2 * np.pi, 72, endpoint=False):      # fine cuts round the ring
            b = np.array([[rad * .935, -.0007, .0060], [rad * 1.05, -.0007, .0060], [rad * 1.05, .0007, .0060], [rad * .935, .0007, .0060]]); C, S = np.cos(f), np.sin(f); b = b @ np.array([[C, S, 0], [-S, C, 0], [0, 0, 1]]); b[:, 2] += .0008; q = np.stack([b[[0, 1, 2]], b[[0, 2, 3]]]); add(c, (q @ R.T + at, np.broadcast_to(n, q.shape)), "titan")
    seam(c, d, c.of(356), .0021, "gold", lambda p: p[0] < -.15)

    w = wheel; give(w, np.ones(len(w.k), bool) & (np.ptp(w.base, 1) < 14) & (w.base.max(1) < 45) & (np.bincount(w.k)[w.k] > 6), "dark")
    for ids, name in (((0, 52, 8, 67), "suede"), ((3, 57, 27, 58, 45, 53, 46, 44), "dark"), ((33,), "red"), ((25, 51), "gold"), ((11, 12, 63, 13, 65), "silver"), ((14, 66), "black"), ((4, 82), "titan")): give(w, w.of(*ids), name)
    give(w, w.of(39), "silver"); give(w, w.of(43, 46), "black"); w.keep &= ~w.of(47, 48)      # the wings were a clipped scrap
    q, m = flying_b(.070, .0012)[0]; add(w, (q + [0, -.0165, .0172], m), "silver"); q, m, uv = flying_b(.070, .0012)[1]; b_at = sheet.put(np.asarray(Image.fromarray((flying_b(.07)[2] * 255).astype(np.uint8)).resize((96, 96), Image.LANCZOS)))
    g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round((q + [0, -.0165, .0172]) * 12000); g["n"] = np.round(m * 127); g["m"] = GLOSS; g["uv"] = np.round(sheet.uv(b_at, uv[..., 0], uv[..., 1]) * 8192); g["o"] = 235; w.extra.append(g)

    out = [raw[:20]]
    for p in P:
        v = np.concatenate([p.v[p.keep]] + [e for e in p.extra]).reshape(-1); u, i = np.unique(v.view(np.dtype((np.void, 16))), return_inverse=True); u = u.view(VERTEX); t = i.reshape(-1, 3).astype("<u4"); out += [struct.pack("<2I", len(u), t.size), u.tobytes(), t.tobytes()]; print(len(u), "corners", len(t), "triangles")
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet.im).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), quality=92, method=6)


if __name__ == "__main__":
    main()
