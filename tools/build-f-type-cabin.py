#!/usr/bin/env python3
"""Rebuild the Jaguar F-Type R Coupe's cabin: models/jaguar-f-type-r-cockpit.bin and .webp.

The source cabin is a few hundred flat facets with blurred pictures for its keys, vents and knobs. The roof, pillars and
mirrors stay; everything the driver looks at or touches is modelled here after photographs of the car: the driver's cowl
and dials, the centre stack with its navigation screen, the buttress that runs from the dash round the console, the
selector, the seats, the doors and the wheel. The trim is the factory's black with red hide. The leaper is the one on
the car's own tail. The cabin it starts from comes from this repository's history.

  python3 tools/build-f-type-cabin.py
"""
import gzip
import importlib.util
import io
import os
import struct
import subprocess
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from cabin_parts import FONT, box as full_box, disc, extrude, lathe, plate, spline, stitches, surface, tube, turn  # noqa: E402


def load(name, path):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, path)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


bc = load("batur", "build-batur-cabin.py")
NAME, SOURCE, VERTEX = "jaguar-f-type-r", "72a9eef", bc.VERTEX
HIDE, PLASTIC, GLOSS, METAL, CLOTH, DIALS, MAP, MIRROR, WING = 90, 91, 92, 93, 94, 20, 21, 24, 25
COLOUR = {"hide": (36, 36, 38), "red": (122, 17, 17), "suede": (30, 30, 32), "roof": (44, 44, 47), "carpet": (24, 24, 26), "gloss": (11, 11, 13), "plastic": (27, 27, 29), "soft": (42, 42, 45), "alloy": (150, 152, 157),
          "dark": (74, 76, 80), "chrome": (222, 224, 227), "void": (5, 5, 6), "thread": (176, 34, 28), "start": (150, 18, 16), "seam": (12, 12, 13), "copper": (176, 104, 52)}
FINISH = {"hide": HIDE, "red": HIDE, "suede": CLOTH, "roof": CLOTH, "carpet": CLOTH, "gloss": GLOSS, "plastic": PLASTIC, "soft": PLASTIC, "alloy": METAL, "dark": METAL, "chrome": METAL, "void": PLASTIC, "thread": PLASTIC, "start": GLOSS, "seam": PLASTIC, "copper": METAL}
WX, WY, WZ = -.3805, .8223, .0015                                                   # the wheel's hub
LEAN = np.arctan2(.120, .270)                                                       # the centre stack leans back
STACK = lambda x, y, up=0.: np.array([x, y + up * np.sin(LEAN), -.215 + (.925 - y) * .120 / .270 + up * np.cos(LEAN)])
FALL = np.arctan2(.067, .290)                                                       # and the console falls towards the seats
DECK = lambda x, z, up=0.: np.array([x, .652 - (z + .09) * .067 / .290 + up * np.cos(FALL), z + up * np.sin(FALL)])


def box(w, h, d, r, k=None):
    """A rounded box; small ones get fewer facets."""
    return full_box(w, h, d, r, k or (2 if max(w, h, d) < .05 else 3 if max(w, h, d) < .15 else 5))


def font(size):
    for f in FONT:
        try: return ImageFont.truetype(f, int(size))
        except OSError: pass


def picture(w, h, bg, draw, up=3):
    im = Image.new("RGB", (w * up, h * up), bg); draw(ImageDraw.Draw(im), up); return np.asarray(im.resize((w, h), Image.LANCZOS))


def rounded(w, h, r, k=8):
    p = np.array([(sx * (w / 2 - r) + r * np.cos(a), sy * (h / 2 - r) + r * np.sin(a), 0) for sx, sy, a0 in ((1, 1, 0), (-1, 1, .5), (-1, -1, 1), (1, -1, 1.5)) for a in np.pi * (a0 + np.linspace(0, .5, k))]); return np.vstack([p, p[:1]])


def skin(q, away, loop=False):
    """Smooth surface through a grid of points, facing away from `away` (a point per row, or one for all)."""
    q = np.asarray(q, float); du, dv = np.gradient(q, axis=0), np.gradient(q, axis=1)
    if loop: dv[:, 0] = dv[:, -1] = q[:, 1] - q[:, -2]
    n = np.cross(du, dv); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12); w = np.asarray(away, float); w = w[:, None] if w.ndim == 2 else w
    return surface(q, n * (-1 if ((q - w) * n).sum() < 0 else 1))


def sweep(path, wide, high, up, k=28, power=2.8):
    """A padded bar along a path: `up` is roughly its top; `wide` and `high` are half sizes along the way."""
    p = np.asarray(path, float); n = len(p); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); u = np.broadcast_to(np.asarray(up, float), p.shape); u = u - t * (u * t).sum(1, keepdims=True); u /= np.linalg.norm(u, axis=1, keepdims=True); s = np.cross(t, u)
    a = np.linspace(0, 2 * np.pi, k + 1); c, d = np.cos(a), np.sin(a); f = (np.abs(c) ** power + np.abs(d) ** power) ** (-1 / power); W, H = (np.broadcast_to(np.asarray(i, float), (n,))[:, None, None] for i in (wide, high))
    return skin(p[:, None] + s[:, None] * (c * f)[None, :, None] * W + u[:, None] * (d * f)[None, :, None] * H, p, True), s, u


def pad(way, across, high, side, flutes=0, dip=0., n=44, roll=.62, lift=.012):
    """An upholstered cushion swept along `way` (y, z), with bolsters at its sides and, with `flutes`, pleats across it."""
    line = spline(way, 24); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; s /= s[-1]; t = .5 - .5 * np.cos(np.linspace(0, np.pi, n)) if not flutes else np.linspace(0, 1, n)
    c = np.stack([np.interp(t, s, line[:, i]) for i in range(2)], -1); d = np.gradient(c, t, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; up = np.stack([d[:, 1], -d[:, 0]], -1) * side
    a = np.linspace(0, 2 * np.pi, 53); pw = lambda f, e: np.sign(f) * np.abs(f) ** e; x, h = pw(np.cos(a), .42), pw(np.sin(a), .55); end = (1 - np.abs(2 * t - 1) ** 7) ** (1 / 3.2)
    wide = np.interp(t, *np.array(across).T); X = x[None] * wide[:, None] * (.88 + .12 * end)[:, None]; g = np.abs(x)[None]; top = np.clip(h, 0, 1)[None] ** .5
    raised = lift * np.sin(np.pi * np.clip((g - roll) / (1 - roll), 0, 1)) ** .7 - dip * np.clip(1 - (g / roll) ** 2, 0, 1); H = (h[None] * high + raised * top) * end[:, None]
    q = np.stack([X, c[:, :1] + up[:, :1] * H, c[:, 1:] + up[:, 1:] * H], -1); mid = np.c_[np.zeros(n), c]
    at = lambda f, extra=0.: np.stack([f * wide * (.88 + .12 * end), *(c + up * ((high * max(1 - abs(f) ** (1 / .42 * 2), 0) ** .275 + (-dip * max(1 - (f / roll) ** 2, 0) if abs(f) < roll else 0)) * end + extra)[:, None]).T], -1)
    return skin(q, mid, True), at, np.c_[np.zeros(n), up]


def leaper():
    """The leaping cat from the car's tail, flat, facing +z, about 1 long."""
    b = subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{NAME}.car"]); k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3; nv, ni = struct.unpack_from("<2I", b, 28)
    V = np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8); T = np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(int); q = V[T, :3] / k; c = q.mean(1); tag = V[T[:, 0], 6]
    s = (np.abs(c[:, 0]) < .2) & (c[:, 1] > .845) & (c[:, 1] < .96) & (c[:, 2] > 1.9) & np.isin(tag, (4, 5)); q = q[s]; w = np.unique(np.round(q.reshape(-1, 3) * 5000).astype(int), axis=0, return_inverse=True)[1].reshape(-1, 3); g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2); j = connected_components(g, False)[1][w[:, 0]]
    q = q[j == max(np.unique(j), key=lambda i: np.ptp(q[j == i][..., 0]))]; print("   leaper", len(q), q.reshape(-1, 3).min(0).round(3), q.reshape(-1, 3).max(0).round(3))
    lo, hi = q.reshape(-1, 3).min(0), q.reshape(-1, 3).max(0); m = (lo + hi) / 2; p = (q - m) / (hi[0] - lo[0]); L = np.hypot(hi[1] - lo[1], hi[2] - lo[2]) / (hi[1] - lo[1]); p[..., 1] *= L; p[..., 2] = 0; n = np.zeros_like(p); n[..., 2] = 1
    flat = np.abs(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 2]) > 1e-8; return p[flat], n[flat]


def main():
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(NAME + "-cockpit.bin")); old = np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB")); o, P = 20, []
    while o < len(raw):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; P.append(bc.Part(v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int), old)); o += 4 * ni
    im = np.zeros((2048, 2048, 3), np.uint8); im[:1024] = old; sheet = bc.Sheet(im); sheet.y = 1034
    for p in P: live = np.isin(p.m, (DIALS, MAP, MIRROR, WING)); p.v["uv"][~live, :, 1] = np.round(p.v["uv"][~live, :, 1] * .5)
    c, w, panes = P; tile = {n: sheet.put(np.full((14, 14, 3), t, np.uint8)) for n, t in COLOUR.items()}

    def give(s, name): s = s & c.keep; c.v["uv"][s] = np.round(sheet.uv(tile[name], .5, .5) * 8192); c.v["m"][s] = FINISH[name]
    def corners(p, q, n, kind, uv, shade):
        g = np.zeros(q.shape[:2], VERTEX); g["p"] = np.round(q * 12000); g["n"] = np.round(np.clip(n, -1, 1) * 127); g["m"] = kind; g["uv"] = np.round(uv * 8192); g["o"] = shade(q) if callable(shade) else shade; p.extra.append(g)
    def add(p, mesh, name, shade=235): corners(p, mesh[0], mesh[1], FINISH[name], sheet.uv(tile[name], .5, .5), shade)
    def panel(p, mesh, at, kind): corners(p, mesh[0], mesh[1], kind, sheet.uv(at, mesh[2][..., 0], mesh[2][..., 1]) if at else mesh[2], 240)
    def show(p, size, at, pic, kind=GLOSS, **k): m = plate(*size); panel(p, turn(m[:2], at, **k) + (m[2],), sheet.put(pic), kind)
    def screen(p, size, at, kind, **k): q, n, uv = plate(*size); panel(p, turn((q, n), at, **k) + (np.stack([uv[..., 0], 1 - uv[..., 1]], -1),), None, kind)
    def text(p, size, at, t, bg="gloss", ink=(228, 229, 230), scale=.62, **k): px = max(24, int(size[0] * 4200)), max(20, int(size[1] * 4200)); show(p, size, at, picture(*px, COLOUR[bg], lambda d, u: d.text((px[0] * u / 2, px[1] * u / 2), t, fill=ink, font=font(px[1] * u * scale), anchor="mm")), FINISH[bg], **k)
    def sew(path, up, name="thread"): add(c, stitches(path, up, .0032, .0066), name)
    cat = leaper(); X, y, z = np.abs(c.c[:, 0]), c.c[:, 1], c.c[:, 2]

    # ------------------------------------------------ the shell: what goes, and new cloth for what stays
    shell = c.of(32); body = np.isin(c.m, (HIDE, PLASTIC, CLOTH, DIALS, MAP, GLOSS, METAL)) & ~shell
    c.keep &= ~(body & (X < .70) & (y > .27) & (y < .985) & (z > -.66) & (z < .76)); c.keep &= ~c.of(28, 155, 30, 156, 37, 154, 40, 157, 47, 130, 131, 75, 140, 103, 100, 59, 86, 137, 143, 144)
    trim = np.isin(c.m, (HIDE, PLASTIC, CLOTH, GLOSS)); give(shell, "roof"); give(shell & (y < .93) & (z < .66), "carpet"); give(shell & (y < .55), "carpet"); give(shell & (y < .985) & (z > .60), "carpet"); give(trim & ~shell & (z > .70) & (y > .5) & (X < .70), "carpet"); give(c.of(36, 146), "roof"); give(trim & ~shell & (y > 1.04) & (X < .67) & (z < .70), "plastic"); give(c.of(25, 164), "dark")

    # ------------------------------------------------ dash: one smooth roll of hide, further from the driver's knees
    def section(x):
        u = (x / .62) ** 2; back = .045 * np.clip((-.17 - x) / .07, 0, 1); ends = -.03 * np.clip((abs(x) - .60) / .12, 0, 1) ** 2
        g = np.clip((.235 - abs(x - WX)) / .04, 0, 1); g = g * g * (3 - 2 * g); low = lambda a, b: a + (b - a) * g
        return spline([(.930 - .020 * u, -.66 + .11 * u), (.922 - .014 * u, -.50 + .02 * u), (low(.892 - .008 * u, .850), -.36), (low(.860, .800), low(-.262, -.330)), (low(.822, .788), low(-.204 - back + ends, -.262)), (.765, -.170 - back + ends), (.700, -.164 - back + ends), (.650, -.188 - back + ends), (.602, -.250 - back), (.562, -.36), (.552, -.56)], 7)
    xs = np.linspace(-.728, .728, 81); D = np.array([section(x) for x in xs]); q = np.concatenate([np.broadcast_to(xs[:, None, None], D.shape[:2] + (1,)), D], -1); add(c, skin(q, (0, .72, -.45)), "hide", lambda p: np.round(np.clip(130 + (p[..., 1] - .60) * 420, 110, 240)).astype(int))
    def face(x, yy, out=0.): d = section(x)[21:64]; i = np.argsort(d[:, 0]); return np.array([x, yy, np.interp(yy, d[i, 0], d[i, 1]) + out])
    top = lambda x, zz, out=0.: np.array([x, np.interp(zz, *section(x)[:28, ::-1].T) + out, zz])
    for a, b in ((.185, .70), (-.70, -.60)):
        for off in (0, .007): sew([top(x, -.335 + off, .0008) for x in np.linspace(a, b, 40)], (0, .9, .4))
        add(c, tube([top(x, -.3315, -.0004) for x in np.linspace(a, b, 40)], .0014, 6), "seam")
    box_line = [face(x, .632, .0004) for x in np.linspace(.20, .53, 20)] + [face(.53, h, .0004) for h in np.linspace(.632, .745, 9)] + [face(x, .745, .0004) for x in np.linspace(.53, .20, 20)]; add(c, tube(box_line, .0013, 6), "seam")
    add(c, sweep([face(x, .752, .001) for x in np.linspace(.195, .545, 30)], .0045, .0030, (0, 0, 1))[0], "dark")

    # ------------------------------------------------ outer vents: tall, black vanes in an alloy frame
    for s in (-1, 1):
        a, b = face(s * .625, .82), face(s * .625, .72); tilt = np.arctan2(b[2] - a[2], .10); k = dict(x=-tilt, y=-s * .22); at = (a + b) / 2 + [0, 0, .008]; R = lambda x, yy, up: turn((np.array([[[x, yy, up]] * 3]), np.zeros((1, 3, 3))), at, **k)[0][0, 0]
        add(c, turn(box(.096, .142, .020, .008), at, **k), "alloy"); add(c, turn(box(.080, .126, .004, .0018, 3), R(0, 0, .0095), **k), "gloss"); add(c, turn(box(.070, .100, .003, .0012, 2), R(0, .010, .0112), **k), "void")
        for i in range(6): add(c, turn(turn(box(.069, .0030, .013, .0013, 3), (0, 0, 0), -.45), R(0, .052 - i * .0170, .0135), **k), "plastic")
        for i in (-1, 1): add(c, turn(box(.0022, .098, .006, .0010, 2), R(i * .017, .010, .0125), **k), "plastic")
        add(c, turn(box(.013, .011, .010, .0025, 3), R(0, .0095, .0185), **k), "alloy"); add(c, turn(box(.040, .0065, .007, .0025, 3), R(0, -.0535, .0125), **k), "dark")

    # ------------------------------------------------ the driver's cowl, the dials and the display between them
    cx, base = WX, .800; arch = np.linspace(-.12, np.pi + .12, 57)
    ring = lambda wide, tall, zz, drop=0.: np.stack([cx + wide * np.sign(np.cos(arch)) * np.abs(np.cos(arch)) ** .72, base + drop + tall * np.sign(np.sin(arch)) * np.abs(np.sin(arch)) ** .62, np.full(57, zz) + .035 * np.clip(np.sin(arch), 0, 1) - .035], -1)
    rows = [ring(.225, .105, -.56), ring(.222, .128, -.46), ring(.217, .148, -.36), ring(.212, .1590, -.26), ring(.208, .1625, -.195), ring(.2045, .1620, -.186), ring(.1995, .1575, -.183), ring(.1940, .1510, -.189), ring(.1880, .1440, -.23), ring(.1800, .1360, -.315)]
    add(c, skin(rows[:7], (cx, .82, -.40)), "hide"); m = skin(rows[6:], (cx, .82, -.40)); add(c, (m[0], -m[1]), "suede", 150)
    for zz, r in ((.0, 1.), (-.006, 1.)): sew(ring(.2125, .1600, -.236 + zz)[6:-6] + [0, .0006, 0], (0, 1, 0))
    T0 = .13; dial = lambda x, yy, up=0.: np.array([x, yy + up * np.sin(T0), -.290 - (yy - .858) * np.tan(T0) + up * np.cos(T0)]); add(c, turn(box(.372, .150, .010, .004), dial(cx, .858, -.010), -T0), "void", 170); add(c, turn(box(.36, .03, .10, .010), (cx, .7800, -.285), .05), "hide", 170)
    W = 384 * 2.4; r0 = min(158, W * .2); off = max(r0 + 34, W / 2 - 390)
    for side, u0 in ((-1, W - off), (1, off)):
        at = dial(cx + side * .1075, .862); q, n, uv = disc(at, .0560, .0560, T0); uv = np.stack([u0 + (uv[..., 0] - .5) * 2 * r0 * 1.03, 196 + (uv[..., 1] - .5) * 2 * r0 * 1.03], -1) / [W, 384]; panel(c, (q, n, np.clip(np.stack([uv[..., 0], 1 - uv[..., 1]], -1), .002, .998)), None, DIALS)
        add(c, turn(lathe([(.0690, -.006), (.0690, .020), (.0670, .0245), (.0650, .0250), (.0640, .0230), (.0600, .0060), (.0575, .0012)], 72), at, -T0), "gloss"); add(c, turn(lathe([(.0600, .0052), (.0592, .0080), (.0572, .0072), (.0562, .0010)], 72), at, -T0), "chrome"); add(c, turn(lathe([(.0672, .0243), (.0660, .0260), (.0645, .0245)], 72), at, -T0), "dark")
    add(c, turn(box(.082, .106, .008, .004), dial(cx, .858, .002), -T0), "gloss")
    def middle(d, u):
        f = lambda s: font(s * u); d.text((78 * u, 26 * u), "F-TYPE R", fill=(214, 216, 220), font=f(17), anchor="mm"); d.line([(14 * u, 42 * u), (142 * u, 42 * u)], fill=(150, 28, 24), width=2 * u)
        d.rounded_rectangle([56 * u, 60 * u, 100 * u, 142 * u], 14 * u, outline=(190, 192, 196), width=2 * u); d.rounded_rectangle([63 * u, 82 * u, 93 * u, 122 * u], 8 * u, outline=(120, 122, 128), width=2 * u)
        for x, y0, t in ((34, 74, "36"), (122, 74, "36"), (34, 128, "38"), (122, 128, "38")): d.text((x * u, y0 * u), t, fill=(236, 236, 236), font=f(19), anchor="mm")
        d.text((78 * u, 164 * u), "psi", fill=(150, 152, 156), font=f(14), anchor="mm"); d.text((78 * u, 186 * u), "DYNAMIC", fill=(222, 60, 44), font=f(14), anchor="mm")
    show(c, (.0740, .0960), dial(cx, .858, .0064), picture(156, 202, (7, 8, 10), middle), x=-T0)

    # ------------------------------------------------ steering column, stalks, start button
    ax = np.array([0, np.sin(.30), np.cos(.30)]); hub = np.array([WX, WY, WZ]); add(c, turn(lathe([(.044, -.030), (.052, -.040), (.056, -.110), (.062, -.26)], 40), hub, -.30), "plastic")
    for s, t in ((-1, "\u2600"), (1, "\u25CB")):
        a = hub - ax * .062 + [s * .040, .012, 0]; p = spline([a, a + [s * .045, .010, .012], a + [s * .100, .020, .034]], 8); add(c, tube(p, np.interp(np.linspace(0, 1, len(p)), [0, .45, .55, 1], [.0060, .0070, .0110, .0105]), 18, .75), "gloss"); e = p[-1]; d = (p[-1] - p[-3]) / np.linalg.norm(p[-1] - p[-3]); add(c, tube([e - d * .012, e + d * .005], .0112, 18, .78), "alloy")
    at = face(-.205, .735, .008); add(c, turn(lathe([(.0200, -.010), (.0200, .003), (.0180, .0050), (.0160, .0040)], 48), at, .05), "chrome"); add(c, turn(lathe([(.0158, .001), (.0156, .0048), (.0140, .0058), (0, .0058)], 48), at, .05), "start"); q, n, uv = disc((0, 0, .0062), .0130, .0130); panel(c, turn((q, n), at, .05) + (uv,), sheet.put(picture(96, 96, COLOUR["start"], lambda d, u: [d.text((48 * u, h * u), t, fill=(240, 240, 238), font=font(s * u), anchor="mm") for t, h, s in (("ENGINE", 28, 16), ("START", 49, 20), ("STOP", 70, 16))])), GLOSS)

    # ------------------------------------------------ centre stack
    k = dict(x=-LEAN); q = extrude([(-.64, .938), (-.50, .944), (-.36, .944), (-.262, .940), (-.236, .932), (-.2215, .925), (-.0975, .645), (-.12, .30), (-.60, .30)], -.158, .158, 8); add(c, q, "hide", 220)
    add(c, turn(box(.270, .030, .110, .008), (0, .9490, -.300)), "gloss"); add(c, turn(box(.276, .006, .116, .0028, 3), (0, .9655, -.300)), "hide")
    for x in (-.0665, .0665):                                                       # the vents that rise out of the dash
        add(c, turn(box(.120, .020, .003, .0012, 2), (x, .9495, -.2445)), "void")
        for i in range(3): add(c, turn(turn(box(.118, .0022, .010, .0010, 3)), (x, .9435 + i * .0060, -.2420), -.3), "plastic")
        add(c, turn(box(.010, .009, .008, .0022, 3), (x, .9495, -.2385)), "alloy")
    add(c, turn(box(.300, .022, .012, .005), STACK(0, .8995, .003), **k), "alloy"); add(c, turn(box(.300, .150, .012, .007), STACK(0, .8180, .003), **k), "gloss"); add(c, turn(tube(rounded(.2990, .1490, .0085), .0016, 8), STACK(0, .8180, .0092), **k), "dark")
    text(c, (.0360, .0110), STACK(.118, .8995, .0092), "R", "alloy", (176, 26, 22), .95, **k)
    screen(c, (.1960, .1140), STACK(0, .8185, .0096), MAP, **k); add(c, turn(tube(rounded(.1985, .1165, .004), .0010, 6), STACK(0, .8185, .0094), **k), "void")
    for s, names in ((-1, ("HOME", "NAV", "AUDIO", "TEL")), (1, ("MODE", "\u25B2", "\u25BC", "SET"))):
        for i, t in enumerate(names): add(c, turn(box(.0300, .0215, .0040, .0018, 3), STACK(s * .1245, .8615 - i * .0268, .0092), **k), "soft"); text(c, (.0250, .0150), STACK(s * .1245, .8615 - i * .0268, .0114), t, "soft", scale=.40 if len(t) > 1 else .62, **k)
    add(c, turn(box(.300, .068, .010, .005), STACK(0, .7120, .003), **k), "dark")
    temp = lambda t, sub: picture(120, 120, (9, 10, 12), lambda d, u: (d.text((60 * u, 54 * u), t, fill=(238, 240, 242), font=font(38 * u), anchor="mm"), d.text((60 * u, 86 * u), sub, fill=(206, 54, 42), font=font(16 * u), anchor="mm")))
    for x, t, sub in ((-.0960, "21.0", "\u00B0C"), (0, "AUTO", "FAN"), (.0960, "21.0", "\u00B0C")):
        at = STACK(x, .7120, .008); add(c, turn(lathe([(.0310, -.004), (.0310, .0020), (.0295, .0035), (.0278, .0035)], 64), at, **k), "gloss"); add(c, turn(lathe([(.0272, .001), (.0266, .0200), (.0254, .0222), (.0226, .0226), (.0218, .0214)], 64), at, **k), "alloy")
        for a in np.arange(0, 2 * np.pi, np.pi / 15): add(c, turn(turn(box(.0011, .0011, .0150, .0004, 2), (.0270 * np.cos(a), .0270 * np.sin(a), .0110)), at, **k), "dark")
        q, n, uv = disc((0, 0, .0216), .0220, .0220); panel(c, turn((q, n), at, **k) + (uv,), sheet.put(temp(t if len(t) < 5 else t, sub)), GLOSS)
    for i, t in enumerate(("A/C", "\u25B2", "MAX", "REAR", "REC", "SYNC")):           # piano keys
        x = -.1175 + i * .0470; add(c, turn(box(.0445, .0150, .0100, .0035), STACK(x, .6660, .004), **k), "alloy" if i != 1 else "start"); text(c, (.0330, .0090), STACK(x, .6660, .0092), t, "gloss", (235, 236, 238) if i != 1 else (255, 90, 70), .72, **k)

    # ------------------------------------------------ console: alloy tray, selector, keys
    k = dict(x=FALL - np.pi / 2); wall = lambda s: [(s * .150, z0, 0) for z0 in (0, 1)]; add(c, extrude([(-.13, .640), (-.09, .6445), (.10, .6010), (.205, .5770), (.222, .555), (.225, .30), (-.13, .30)], -.146, .146, 8), "hide", 215)
    out = lambda wide, z0, z1, r, up: np.array([DECK(p[0], (z0 + z1) / 2 - p[1], up) for p in rounded(wide, z1 - z0, r, 9)]); m = np.array([out(.236 * f, -.078 * f + .055 * (1 - f), .188 * f + .055 * (1 - f), .036 * f, .004) for f in (1, .6, .2, .01)]); add(c, skin(m, (0, 0, .05)), "alloy"); add(c, tube(out(.236, -.078, .188, .036, .0035), .0030, 10), "chrome")
    m = np.array([out(.176 * f, -.030 * f + .070 * (1 - f), .170 * f + .070 * (1 - f), .022 * f, .0062) for f in (1, .6, .2, .01)]); add(c, skin(m, (0, 0, .07)), "gloss"); add(c, tube(out(.176, -.030, .170, .022, .0058), .0014, 8), "dark")
    b = DECK(0, .028, .006); add(c, turn(box(.056, .078, .010, .010), b, **k), "alloy"); add(c, turn(box(.040, .060, .004, .008), DECK(0, .028, .0118), **k), "void")
    stem = spline([b, b + [0, .042, .008], b + [0, .080, .012], b + [0, .112, .020]], 8); f = np.linspace(0, 1, len(stem)); add(c, sweep(stem, np.interp(f, [0, .35, .55, 1], [.0085, .0100, .0175, .0170]), np.interp(f, [0, .35, .55, .9, 1], [.0090, .0110, .0200, .0215, .0185]), (0, 0, 1), 32)[0], "gloss")
    for s in (-1, 1): add(c, sweep(stem[6:] + [s * .0158, .001, 0], .0032, np.interp(f[6:], [0, .55, .9, 1], [.0060, .0150, .0170, .0140]), (0, 0, 1), 16)[0], "chrome")
    add(c, turn(box(.0330, .0400, .0080, .0038), b + [0, .1130, .0215], x=.20 - np.pi / 2), "chrome"); show(c, (.0215, .0310), b + [0, .1172, .0222], picture(64, 92, (12, 12, 14), lambda d, u: [d.text((32 * u, (14 + i * 21) * u), t, fill=(240, 240, 240) if t != "D" else (232, 60, 44), font=font(18 * u), anchor="mm") for i, t in enumerate("PRND")]), x=.20 - np.pi / 2)
    for x, zz, t in ((-.060, .012, "SPORT"), (-.060, .050, "ESC"), (.060, .012, "EXH"), (.060, .050, "WING"), (-.054, .128, "A-STOP"), (0, .128, "P"), (.054, .128, "HOLD")): add(c, turn(box(.0420, .0240, .0060, .0026), DECK(x, zz, .0075), **k), "soft"); text(c, (.0350, .0150), DECK(x, zz, .0107), t, "soft", scale=.62 if len(t) < 5 else .50, **k)
    for x in (-.088, .088): add(c, turn(lathe([(.0165, -.002), (.0165, .003), (.0145, .0045), (.0130, .0035)], 40), DECK(x, -.052, .003), **k), "chrome"); add(c, turn(lathe([(.0130, .001), (.0128, .0040), (0, .0045)], 40), DECK(x, -.052, .003), **k), "gloss" if x > 0 else "copper")

    # ------------------------------------------------ the buttress: from the dash down the passenger's side and round the console
    path = spline([(.166, .930, -.300), (.171, .912, -.225), (.170, .842, -.135), (.166, .745, -.020), (.160, .655, .095), (.150, .600, .175), (.118, .582, .222), (.060, .580, .236), (0, .580, .238), (-.060, .580, .236), (-.118, .584, .222), (-.147, .602, .165), (-.153, .630, .050), (-.156, .660, -.075), (-.158, .690, -.170)], 9); up = np.zeros_like(path) + [0, .92, .38]
    f = np.linspace(0, 1, len(path)); m, side, over = sweep(path, np.interp(f, [0, .12, .45, 1], [.0150, .0190, .0170, .0130]), np.interp(f, [0, .1, .4, .55, 1], [.0140, .0230, .0190, .0160, .0140]), up, 30); add(c, m, "red")
    for s in (-1, 1): sew((path + side * s * .0085 + over * np.interp(f, [0, .1, .4, .55, 1], [.0140, .0230, .0190, .0160, .0140])[:, None] * .985)[6:-5], (0, .92, .38), "copper" if False else "thread")
    bar = spline([(.1560, .800, -.120), (.1600, .765, -.060), (.1570, .690, .030), (.1500, .630, .100)], 9); add(c, tube(bar, .0065, 14, 1.3), "alloy")
    # ------------------------------------------------ tunnel, cup holders behind a sliding lid, armrest
    add(c, turn(box(.292, .330, .52, .012), (0, .395, .470)), "hide", 200); add(c, turn(box(.232, .006, .135, .0028, 3), (0, .5625, .318)), "gloss"); add(c, turn(box(.240, .014, .014, .004), (0, .5650, .392)), "alloy")
    for x in (-.052, .052): add(c, turn(lathe([(.0420, 0), (.0420, .0030), (.0385, .0038), (.0375, .0010), (.0365, .0008), (0, .0008)], 48), (x, .5655, .318), -np.pi / 2), "dark"); add(c, turn(lathe([(.0365, .0016), (0, .0016)], 48), (x, .5655, .318), -np.pi / 2), "void")
    m, line, nrm = pad([(.5850, .405), (.5880, .52), (.5850, .690)], [(0, .125), (1, .125)], .032, 1, roll=.9, lift=.002); add(c, m, "red"); [sew(line(q)[3:-3], (0, 1, 0)) for q in (-.80, .80)]

    # ------------------------------------------------ seats: red hide, black shells, a crest of pleats across the shoulders
    for x in (WX, -WX):
        soft = lambda p: np.round(np.clip(125 + (p[..., 1] - .33) * 520, 115, 240)).astype(int); go = np.array([x, 0, 0]); put = lambda m, name, s=235: add(c, (m[0] + go, m[1]), name, s)
        for way, across, high, dip, roll in (([(.345, -.010), (.395, .060), (.388, .260), (.372, .520)], [(0, .190), (.3, .222), (1, .228)], .062, .020, .60), ([(.395, .500), (.560, .590), (.760, .655), (.965, .702)], [(0, .222), (.45, .236), (.80, .226), (1, .165)], .052, .022, .60), ([(.880, .688), (1.00, .712), (1.125, .724)], [(0, .150), (.5, .128), (1, .100)], .044, .004, .80)):
            m, line, up = pad(way, across, high, 1, 0, dip, 34, roll, .020); put(m, "red", soft)
            for q in (-.60, .60): put(tube(line(q, .0006)[3:-3], .0021, 7), "seam"); put(stitches(line(q * 1.05, .0012)[3:-3], np.abs(up).mean(0) * [0, 1, -1], .0032, .0066), "hide", 255) if high > .045 else None
        for way, wide, name in (([(.405, .180), (.402, .330), (.395, .450)], .112, 0), ([(.500, .500), (.640, .562), (.790, .612)], .118, 0)):
            s = spline(way, 30); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]; s = np.stack([np.interp(np.linspace(0, l[-1], 57), l, s[:, i]) for i in range(2)], -1); a, b = s[0], s[-1]; d = (b - a) / np.linalg.norm(b - a); up = np.array([d[1], -d[0]]); lift = .0520 if name == 0 and way[0][0] < .45 else .0390
            for i in np.linspace(0, len(s) - 1, 8).round().astype(int): put(tube([(u * wide, *(s[i] + up * (lift - .016 * (1 - u * u)))) for u in np.linspace(-1, 1, 9)], .0016, 5), "seam")
        put(turn(box(.33, .46, .030, .014), (0, .60, .728), -.30), "gloss", 180); put(turn(box(.40, .060, .46, .020), (0, .310, .270)), "plastic", 120); put(turn((cat[0] * [.085, .085, 1], cat[1]), (0, 1.045, .6715), -.10), "dark")
        for s in (-1, 1): put(turn(box(.020, .035, .44, .008), (s * .170, .268, .270)), "dark", 140)
        s = -np.sign(x); put(turn(box(.024, .055, .030, .006), (-s * .238 * -1, .430, .500), .3), "gloss"); put(turn(box(.018, .016, .006, .002, 3), (s * .238, .4550, .5120), .3 - np.pi / 2), "start")

    # ------------------------------------------------ doors
    prof = spline([(.930, .776), (.924, .752), (.900, .735), (.860, .7275), (.800, .7240), (.735, .7220), (.700, .7180), (.640, .7150), (.560, .7180), (.440, .7050), (.340, .6930), (.250, .6720)], 6); zs = np.linspace(-.375, .735, 25)
    for s in (-1, 1):
        high = np.interp(zs, [-.37, 0, .3, .6, .74], [-.034, -.012, -.002, .004, .012]); inn = np.interp(zs, [-.375, -.25, 0, .74], [-.034, -.018, 0, .012]); lift = np.clip((prof[:, 0] - .70) / .2, 0, 1)
        q = np.stack([np.stack([s * (prof[:, 1] + i), prof[:, 0] + h * lift, np.full(len(prof), zz)], -1) for zz, h, i in zip(zs, high, inn)]); add(c, skin(q, (s * 1.5, .6, .2)), "hide", lambda p: np.round(np.clip(120 + (p[..., 1] - .40) * 260, 110, 238)).astype(int))
        on = lambda zz, yy, out=0.: np.array([s * (np.interp(-yy, -prof[:, 0], prof[:, 1]) + np.interp(zz, zs, inn) - out), yy, zz]); turn_in = -s * np.pi / 2; row = lambda yy, a, b, out, n=40: np.array([on(zz, yy(zz) if callable(yy) else yy, out) for zz in np.linspace(a, b, n)])
        sew(row(lambda zz: .893 + np.interp(zz, zs, high), -.33, .70, .0012, 90), (-s, .3, 0)); add(c, tube(row(lambda zz: .889 + np.interp(zz, zs, high), -.34, .71, -.0002, 60), .0013, 6), "seam")
        rise = lambda zz: .795 + .012 * np.clip((zz + .3) / .4, 0, 1)                                                    # alloy blade with the seat keys and the handle
        add(c, sweep(row(rise, -.325, .165, .002, 34), np.interp(np.linspace(0, 1, 34), [0, .80, 1], [.040, .036, .022]), .0055, (-s, 0, 0), 24, 5)[0], "alloy"); add(c, sweep(row(rise, -.305, -.075, .0065, 20), .0310, .0030, (-s, 0, 0), 24, 6)[0], "gloss")
        for i, t in enumerate("M123"): p = on(-.115 - i * .021 if s < 0 else -.178 + i * .021, .826, .0102); text(c, (.0165, .0125), p, t, "soft", y=turn_in)
        for a, b in (((-.270, .800), (-.255, .820)), ((-.262, .782), (-.222, .782)), ((-.205, .782), (-.200, .806))): add(c, tube([on(a[0], a[1], .0110), on((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, .0135), on(b[0], b[1], .0110)], .0052, 12), "chrome")
        for a in (-.165, -.125): add(c, turn(box(.0250, .0190, .0050, .0024), on(a, .786, .0100), 0, turn_in), "soft")
        m = np.array([on(.040 - p[0] * s * -1, .806 + p[1], .0078) for p in rounded(.125, .042, .018, 9)]); add(c, tube(m, .0034, 10), "chrome"); add(c, skin(np.array([m.mean(0) + (m - m.mean(0)) * f for f in (1, .5, .01)]), m.mean(0) + [s, 0, 0]), "void"); add(c, sweep(row(.808, -.010, .092, .0125, 14), np.interp(np.linspace(0, 1, 14), [0, .6, 1], [.0060, .0110, .0080]), .0040, (-s, 0, 0), 18)[0], "chrome")
        arm = spline([(-.215, .735), (-.175, .690), (-.095, .662), (.060, .652), (.260, .650), (.420, .656), (.500, .672)], 9); p = np.array([on(a, b, .0190) for a, b in arm]); f = np.linspace(0, 1, len(p)); m, sd, ov = sweep(p, np.interp(f, [0, .25, .9, 1], [.018, .034, .040, .020]), np.interp(f, [0, .2, .85, 1], [.016, .032, .034, .012]), (-s, .25, 0), 30); add(c, m, "red")
        sew(np.array([on(a, b + .034, .0) for a, b in arm])[8:-6] - [s * .044, 0, 0], (-s * .7, .7, 0)); add(c, turn(box(.170, .022, .016, .006), on(.075, .668, .054), 0, turn_in), "gloss")
        for a in (.020, .062): add(c, turn(turn(box(.026, .008, .014, .003, 4), (0, 0, 0), .25), on(a, .681, .055), 0, turn_in), "alloy")
        add(c, sweep(row(.415, -.290, .470, .010, 24), .050, .012, (-s, 0, 0), 24, 5)[0], "hide", 190); add(c, tube(row(.468, -.290, .470, .018, 30), .0035, 8), "dark")
        at = on(-.215, .560, .004); add(c, turn(lathe([(.0760, -.006), (.0760, .0030), (.0730, .0055), (.0690, .0040)], 64), at, 0, turn_in), "alloy"); q, n, uv = disc((0, 0, .0036), .0690, .0690)
        if s < 0: mesh = sheet.put(picture(180, 180, (32, 32, 34), lambda d, u: ([d.ellipse([(i * 6 + 1.6 + 3 * (j % 2)) * u, (j * 5.2 + 1.4) * u, (i * 6 + 4.6 + 3 * (j % 2)) * u, (j * 5.2 + 4.4) * u], fill=(6, 6, 7)) for i in range(30) for j in range(35)], d.rectangle([62 * u, 82 * u, 118 * u, 98 * u], fill=(20, 20, 22)), d.text((90 * u, 90 * u), "MERIDIAN", fill=(210, 212, 214), font=font(10 * u), anchor="mm"))))
        panel(c, turn((q, n), at, 0, turn_in) + (uv,), mesh, PLASTIC)

    # ------------------------------------------------ floor, mats and pedals
    add(c, turn(box(1.36, .006, 1.50, .002, 2), (0, .247, .10)), "carpet", 150); add(c, turn(box(1.40, .44, .008, .002, 2), (0, .42, -.62), -.35), "carpet", 120)
    for x in (WX, -WX): add(c, turn(box(.40, .010, .56, .004), (x, .254, -.22)), "suede", 190); e = np.array([(x + p[0], .260, -.22 + p[1]) for p in rounded(.392, .552, .03)]); add(c, tube(e, .0032, 7), "red", 200); add(c, turn((cat[0] * [.10, .10, 1], cat[1]), (x, .2600, -.06), -np.pi / 2), "dark")
    for x, ww, hh in ((WX - .030, .075, .062), (WX + .085, .046, .125), (WX - .185, .060, .150)):
        add(c, turn(box(ww, hh, .009, .004), (x, .385, -.395), -.55), "alloy")
        for i in np.linspace(-.36, .36, 5): add(c, turn(turn(box(ww * .78, hh * .075, .004, .0018, 3), (0, i * hh, .0060)), (x, .385, -.395), -.55), "void")
        add(c, tube([(x, .400, -.405), (x, .560, -.500)], .0065, 10), "plastic", 140)

    # ------------------------------------------------ inside mirror
    at = np.array([-.004, 1.106, -.150]); screen(c, (.2380, .0600), at + [0, .0002, .0150], MIRROR, x=.02); add(c, turn(box(.2500, .0720, .0260, .0125), at, .02), "gloss"); add(c, turn(tube(rounded(.2410, .0630, .016), .0024, 8), at + [0, 0, .0140], .02), "plastic"); add(c, tube(spline([at + [0, .01, -.012], at + [0, .040, -.030], at + [0, .075, -.028]], 8), .0085, 14), "plastic")

    # ------------------------------------------------ the wheel
    w.keep[:] = False; R0, r = .1700, .0165; a = np.linspace(0, 2 * np.pi, 161)
    def rim(rad, zz=0., t=a): d = np.c_[np.sin(t), np.cos(t)] * rad; low = -(rad - .0150); d[:, 1] = np.where(d[:, 1] < low * .93, low + (d[:, 1] - low) * 0 + (np.abs(d[:, 0]) / rad) ** 2 * .006, d[:, 1]); return np.c_[d, np.full(len(t), zz)]
    smooth = lambda p: np.vstack([(lambda g: np.r_[g, g[:1]])(sum(np.roll(p[:-1], i, 0) for i in range(-3, 4)) / 7)]); loop = smooth(rim(R0, .010)); thick = r + .0024 * np.exp(-((np.abs(np.angle(np.exp(1j * (a - np.pi)))) - 1.95) / .28) ** 2); add(w, tube(loop, thick, 26), "hide")
    inner = loop + (np.array([0, 0, .010]) - loop) * [1, 1, 0] * (r * .97 / np.linalg.norm(loop[:, :2], axis=1))[:, None]
    for i in range(0, 160, 5):
        g = inner[i:i + 6]; n = -loop[i + 2] * [1, 1, 0]; n /= np.linalg.norm(n); add(w, stitches(g + [0, 0, .003], n, .0030, .0058), "thread")
    for t0 in (.95, 2.25, -.95, -2.25): t = (np.arange(3) - 1) * .012 + t0; j = (t % (2 * np.pi)) / (2 * np.pi) * 160; add(w, tube(np.stack([np.interp(j, np.arange(161), loop[:, i]) for i in range(3)], -1), r + .0011, 24), "seam")
    for s in (-1, 1):
        f = np.linspace(0, 1, 18); line = np.c_[s * (.045 + .112 * f), .004 + .010 * f, .012 - .001 * f]; add(w, sweep(line, .0310 - .004 * np.sin(f * np.pi) + .003 * f ** 3, .0095, (0, 0, 1), 28, 4)[0], "gloss"); add(w, sweep(line - [0, .001, .004], .0345 - .004 * np.sin(f * np.pi) + .003 * f ** 3, .0095, (0, 0, 1), 28, 4)[0], "alloy")
        marks = (("\u25C4", "+", "\u25BA"), ("SRC", "-", "TEL")) if s < 0 else (("RES", "+", "LIM"), ("CAN", "-", "SET"))
        for j, line in enumerate(marks):
            for i, t in enumerate(line): p = (s * .1085 + (i - 1) * .0205, .0205 - j * .0215, .0225); add(w, turn(box(.0190, .0195, .0040, .0020, 3), (p[0], p[1], .0205)), "soft"); text(w, (.0165, .0120), (p[0], p[1], .0227), t, "soft", scale=.72 if len(t) < 2 else .50)
        x = .0300 - .0075 * f; add(w, sweep(np.c_[s * x, -.050 - .098 * f, .010 + 0 * f], .0085 - .001 * f, .0085, (0, 0, 1), 20, 4)[0], "alloy")
        add(c, turn(turn(box(.026, .085, .005, .0024), (s * .118, .058, -.030)), hub, -.30), "alloy"); text(c, (.0160, .0150), turn((np.array([[[s * .118, .078, -.0272]] * 3]), np.zeros((1, 3, 3))), hub, -.30)[0][0, 0], "+" if s > 0 else "-", "dark", (240, 240, 240), .95, x=-.30)
    add(w, turn(box(.040, .090, .008, .003), (0, -.098, .0085)), "gloss"); text(w, (.0200, .0170), (0, -.112, .0128), "R", ink=(208, 40, 32), scale=.95)
    add(w, lathe([(.0480, -.075), (.0560, -.030), (.0680, -.010), (.0715, .010), (.0705, .0200), (.0660, .0260), (.0590, .0290), (.0570, .0285)], 72), "hide"); add(w, lathe([(.0572, .0270), (.0566, .0305), (.0545, .0312), (.0530, .0298)], 72), "chrome"); add(w, lathe([(.0532, .0285), (.0500, .0318), (.0300, .0340), (.0100, .0346), (.0001, .0347)], 72), "suede"); add(w, turn((cat[0] * [.058, .058, 1], cat[1]), (0, .001, .0352)), "chrome")
    b = np.linspace(0, 2 * np.pi, 90); add(w, stitches(np.c_[.0640 * np.cos(b), .0640 * np.sin(b), np.full(90, .0278)], (0, 0, 1), .0030, .0060), "thread")

    out = [raw[:20]]
    for p in P:
        v = np.concatenate([p.v[p.keep]] + list(p.extra)).reshape(-1); v, i = np.unique(v.view(np.dtype((np.void, 16))), return_inverse=True); v = v.view(VERTEX); t = i.reshape(-1, 3).astype("<u4"); out += [struct.pack("<2I", len(v), t.size), v.tobytes(), t.tobytes()]; print("  ", len(v), "corners", len(t), "triangles")
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet.im).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), quality=93, method=6); print("   sheet used to", sheet.y + sheet.row)


if __name__ == "__main__": main()
