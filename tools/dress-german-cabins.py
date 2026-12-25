#!/usr/bin/env python3
"""Finish the cabins of the Volkswagen Golf R, the Audi RS e-tron GT, the Audi RS7 and the Mercedes-Maybach S-Class.

The converter had left a sheet of black glass over the Golf's navigation screen, chalk white where the cars have
satin metal, and in the e-tron switch symbols without their transparency and red seams without their red. The RS7 had
one grained leather over everything, its aluminium and its screens' glass included. The
Maybach's printed trim had ragged edges and its map ran over the bend in the screen. The
pieces come from this repository's history; the e-tron's symbols and the Maybach's trim from their own source files.

  CAR_SOURCES=<folder> python3 tools/dress-german-cabins.py [car ...]
"""
import gzip
import io
import json
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, label, map_coordinates, uniform_filter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import cabin_parts  # noqa: E402
import cabin_trim  # noqa: E402
SOURCE = "e114e65"
VERTEX = np.dtype([("p", "<i2", 3), ("n", "i1", 3), ("m", "u1"), ("uv", "<i2", 2), ("o", "u1"), ("r", "u1")])
CARBON, MAP, HIDE, PLASTIC, GLOSS, METAL, CLOTH = 9, 21, 90, 91, 92, 93, 94
SATIN, PIANO, SOFT = (166, 169, 175), (12, 12, 14), (34, 35, 38)
box = cabin_trim.box
BLUE, GLOW_BLUE, RED, GLOW_RED = (34, 96, 200), (60, 150, 255), (178, 18, 22), (255, 46, 30)
# (printed grey, how close, old finishes, where, new colour, new finish) for triangles of one flat colour; later rules win.
CARS = {
    "vw-golf-r": dict(thread=BLUE, glow=GLOW_BLUE, cabin=[
        (52, 5, (GLOSS,), box(), SOFT, PLASTIC), (52, 5, (GLOSS,), box(x=(-.20, .20), y=(.3, .90), z=(-.66, .5)), PIANO, GLOSS),
        (238, 14, (GLOSS, PLASTIC), box(), SATIN, METAL), (238, 14, (GLOSS, PLASTIC), box(x=(.13, .62), y=(.3, 1.35), z=(.02, 1.4), wide=True), BLUE, CLOTH),
        (176, 12, (CLOTH,), box(), BLUE, CLOTH), (108, 6, (HIDE,), box(), (62, 64, 69), HIDE), (92, 6, (PLASTIC,), box(y=(0, 1.02)), (44, 45, 49), CLOTH)],
        wheel=[(238, 14, (GLOSS,), box(), SATIN, METAL)]),
    "audi-rs-etron-gt": dict(thread=RED, glow=GLOW_RED, cabin=[
        (252, 8, (CLOTH,), box(), RED, CLOTH), (236, 12, (METAL,), box(), SATIN, METAL), (28, 5, (GLOSS,), box(x=(-.2, .2), y=(.3, .9)), PIANO, GLOSS), (84, 6, (CLOTH,), box(), (52, 52, 56), CLOTH)],
        wheel=[(236, 12, (METAL,), box(), SATIN, METAL)]),
    "audi-rs7": dict(thread=RED, glow=GLOW_RED, climate=(box(x=(-.13, .16), y=(.64, .755), z=(-.67, -.49)), (700, 300, 768, 368)), cabin=[
        (52, 5, (HIDE,), box(x=(-.18, .72), y=(.785, .897), z=(-.655, -.545)), PIANO, GLOSS), (52, 5, (HIDE,), box(x=(-.13, .16), y=(.64, .755), z=(-.67, -.49)), PIANO, GLOSS), (52, 5, (HIDE,), box(y=(.0, 1.0)), (40, 41, 44), HIDE),
        (152, 9, (HIDE,), box(), SATIN, METAL), (152, 9, (HIDE,), box(x=(.16, .62), y=(.35, 1.4), z=(-.30, 1.5), wide=True), RED, CLOTH), (252, 8, (HIDE,), box(), RED, CLOTH), (252, 8, (HIDE,), box(z=(-1.2, -.42)), (58, 60, 64), HIDE)],
        wheel=[(152, 9, (HIDE,), box(), SATIN, METAL), (252, 8, (HIDE,), box(), SOFT, HIDE), (252, 8, (HIDE,), box(x=(-.10, .10), y=(-.075, .075)), SATIN, METAL)]),
    "mercedes-maybach-s": dict(thread=(150, 122, 82), glow=(255, 186, 112), cabin=[(28, 8, (METAL,), box(), PIANO, GLOSS)], wheel=[]),
}
# Where the Audi's sheet of symbols lies in the atlas: corners, then the symbol pixel at its middle and the step.
SYMBOLS = (((74, 0, 1094, 990), (511.995, 519.002, 1.0118, 1.0122)), ((1094, 0, 1690, 905), (671., 456.5, 1., 1.)), ((618, 1574, 836, 1739), (637.605, 257.123, 3.2526, 3.261)),
           ((971, 1574, 1046, 1643), (270.924, 109.502, 2.8056, 2.837)), ((1188, 1574, 1213, 1606), (334.406, 61.37, 3.6269, 3.6098)))


def symbols(sheet):
    """Print the switch symbols again, this time with their transparency, on the switches' own black."""
    raw = open(os.path.join(os.environ.get("CAR_SOURCES", os.path.expanduser("~/Downloads")), "2022_audi_rs_e-tron_gt.glb"), "rb").read()
    n = struct.unpack_from("<I", raw, 12)[0]; j = json.loads(raw[20:20 + n]); mat = next(m for m in j["materials"] if m["name"] == "ICONS")
    im = j["images"][j["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]; v = j["bufferViews"][im["bufferView"]]; a = 20 + n + 8 + v.get("byteOffset", 0)
    pic = np.asarray(Image.open(io.BytesIO(raw[a:a + v["byteLength"]])).convert("RGBA")).astype(float); alpha = pic[..., 3:] / 255; pic = pic[..., :3] * alpha * .92 + 15 * (1 - alpha)
    for (x0, y0, x1, y1), (cx, cy, sx, sy) in SYMBOLS:
        y, x = np.mgrid[y0:y1, x0:x1].astype(float); at = [(y - (y0 + y1) / 2) * sy + cy, (x - (x0 + x1) / 2) * sx + cx]; k = max(1, int(round(sx)))
        sheet[y0:y1, x0:x1] = np.clip(np.stack([map_coordinates(uniform_filter(pic[..., c], k) * (1.35 if k > 1 else 1), at, order=1, mode="wrap") for c in range(3)], -1), 0, 235)


def source(file, material):
    """The picture one material wears in a car's source file."""
    raw = open(os.path.join(os.environ.get("CAR_SOURCES", os.path.expanduser("~/Downloads")), file), "rb").read(); n = struct.unpack_from("<I", raw, 12)[0]; j = json.loads(raw[20:20 + n]); mat = next(m for m in j["materials"] if m["name"] == material)
    im = j["images"][j["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]; v = j["bufferViews"][im["bufferView"]]; a = 20 + n + 8 + v.get("byteOffset", 0); return np.asarray(Image.open(io.BytesIO(raw[a:a + v["byteLength"]])).convert("RGBA")).astype(float)


WOOD = (470, 34, 1023, 314)


def maybach(v, T, sheet):
    """Print the trim again with clean edges, calm the pinstripes in the wood and end the map where the screen bends."""
    pic = source("2021_mercedes-benz_s-class_maybach.glb", "Mphong14SG1"); alpha = pic[..., 3:] / 255; ink = pic[..., :3]; pale = (ink.min(2) > 190) & (np.ptp(ink, 2) < 14); ink = np.where(pale[..., None], ink * .66, ink)
    solid = alpha[..., 0] > .9; k, count = label(solid); size = np.bincount(k.ravel()); big = solid & (size[k] > 900); near = distance_transform_edt(~big, return_indices=True)[1]; under = ink[near[0], near[1]]
    under[414:502, 816:1012] = (30, 28, 26); under[598:658, 556:880] = under[546:594, 636:794] = under[418:504, 722:820] = (30, 28, 26); small = distance_transform_edt(~(solid & ~big)) < 7; under[small & ~big] = np.where(under[small & ~big].mean(1, keepdims=True) > 175, under[small & ~big], 28); new = ink * alpha + under * (1 - alpha)
   
    for r in (np.s_[598:658, 556:880], np.s_[546:594, 636:794]): new[r] = np.where((np.ptp(new[r], 2) < 14)[..., None], new[r] * .5, new[r])  # the vents' plates in dark chrome
    x0, y0, x1, y1 = WOOD; new[y0:y1, x0:x1] = (27, 19, 15) + (new[y0:y1, x0:x1] - 20).clip(0) * (.30, .25, .20); sheet[:1024, :1024] = np.clip(new, 0, 245)
    v = v.copy(); uv = v["uv"][T] / 8192. * (sheet.shape[1], sheet.shape[0]); w = uv.mean(1); m = v["m"][T[:, 0]]; wood = (w[:, 0] > x0) & (w[:, 0] < x1) & (w[:, 1] > y0) & (w[:, 1] < y1) & np.isin(m, (PLASTIC, GLOSS, METAL)); q = v[T].copy(); q["m"][wood] = GLOSS
    s = m == MAP; end = s & (v["uv"][T][..., 1].max(1) / 8192. < .175); top = s & ~end; low = q["uv"][top][..., 1].min(); q["uv"][top, :, 1] = np.round((q["uv"][top][..., 1].astype(float) - low) / (8192 - low) * 8192); q["m"][end] = GLOSS; q["uv"][end] = np.round(np.array([850., 860.]) / (sheet.shape[1], sheet.shape[0]) * 8192)
    p = q["p"][top].reshape(-1, 3) / 12000.; print("  wood", int(wood.sum()), "map tris", int(top.sum()), "bend", int(end.sum()), "shape %.2f" % (np.ptp(p[:, 0]) / np.hypot(np.ptp(p[:, 1]), np.ptp(p[:, 2]))))
    u, i = np.unique(q.reshape(-1).view(np.dtype((np.void, 16))), return_inverse=True); return u.view(VERTEX).copy(), i.reshape(-1, 3)


def climate(v, T, sheet, where, place):
    """Light the lower display: both sides' temperature, fan and seat heating, printed on its glass."""
    x0, y0, w, h = place; assert np.ptp(sheet[y0:y0 + h, x0:x0 + w].reshape(-1, 3).astype(int), 0).max() < 6; pic = Image.new("RGB", (w, h), (9, 10, 12)); d = ImageDraw.Draw(pic); font = lambda n: ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", n)
    ink, dim, u = (236, 238, 242), (132, 138, 148), h / 368
    for x, text in ((.17, "21.0\u00b0"), (.83, "21.0\u00b0")): d.text((w * x, h * .34), text, ink, font(int(76 * u)), "mm"); d.rectangle((w * x - 70 * u, h * .52, w * x + 70 * u, h * .52 + 5 * u), (60, 64, 72)); d.rectangle((w * x - 70 * u, h * .52, w * x + 14 * u, h * .52 + 5 * u), (214, 40, 36))
    for x, text, c in ((.5, "AUTO", ink), (.36, "A/C", dim), (.64, "SYNC", dim)): d.text((w * x, h * .24), text, c, font(int(30 * u)), "mm")
    for i in range(7): d.rectangle((w * .5 + (i - 3.5) * 24 * u + 4 * u, h * .56 - (12 + 7 * i) * u, w * .5 + (i - 2.5) * 24 * u - 4 * u, h * .56), ink if i < 4 else (58, 62, 70))
    d.line((w * .04, h * .70, w * .96, h * .70), (48, 51, 58), max(1, int(2 * u)))
    for x, text in ((.12, "SEAT"), (.31, "FRONT"), (.5, "MENU"), (.69, "REAR"), (.88, "SEAT")): d.text((w * x, h * .84), text, dim, font(int(25 * u)), "mm")
    sheet[y0:y0 + h, x0:x0 + w] = np.asarray(pic)
    P = v["p"] / 12000.; q = P[T]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); a = np.linalg.norm(n, axis=1); f = np.where(where(q.mean(1)) & (a > 1e-9) & (v["m"][T[:, 0]] == HIDE))[0]; k = f[a[f].argmax()]; n = n[k] / a[k]; n *= np.sign(n[2])
    p = P[T[f[(np.abs(np.cross(q[f, 1] - q[f, 0], q[f, 2] - q[f, 0]) @ n) > .995 * a[f]) & (np.abs((q[f].mean(1) - q[k, 0]) @ n) < .002)]]].reshape(-1, 3)
    r = np.cross([0, 1., 0], n); r /= np.linalg.norm(r); up = np.cross(n, r); x, y = p @ r, p @ up; wide, high = np.ptp(x) * .47, np.ptp(y) * .46; wide, high = min(wide, high * w / h), min(high, wide * h / w); c = r * (x.max() + x.min()) / 2 + up * (y.max() + y.min()) / 2 + n * ((p @ n).max() + .0012); print("  climate %.3f x %.3f" % (2 * wide, 2 * high))
    g = np.zeros(4, VERTEX); g["p"] = np.round((c + np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) @ np.array([r * wide, up * high])) * 12000); g["n"] = np.round(n * 127); g["m"] = GLOSS; g["o"] = 255; H, W = sheet.shape[:2]
    g["uv"] = np.round(np.array([((x0 + 1) / W, (y0 + h - 1) / H), ((x0 + w - 1) / W, (y0 + h - 1) / H), ((x0 + w - 1) / W, (y0 + 1) / H), ((x0 + 1) / W, (y0 + 1) / H)]) * 8192); return np.concatenate([v, g]), np.r_[T, len(v) + np.array([[0, 1, 2], [0, 2, 3]])]


def recolour(v, T, sheet, rules, at, scale=1.):
    h, w = sheet.shape[:2]; uv = v["uv"][T] / 8192. * (w, h); flat = np.ptp(uv, axis=1).max(1) < 5; c = cabin_trim.colours(v, T, sheet); grey = np.ptp(c, 1) < 14; all_white = np.min([cabin_trim.colours(v, T[:, [i] * 3], sheet).min(1) for i in range(3)], 0) > 236; mid = v["p"][T].mean(1) / 12000. * scale; m = v["m"][T[:, 0]]; q = v[T].copy(); tally = []
    for want, near, old, where, new, finish in rules:
        s = (flat | (want > 240) & all_white) & grey & (np.abs(c.mean(1) - want) <= near) & np.isin(m, old) & where(mid); tally.append(int(s.sum())); q["uv"][s] = at[new]; q["m"][s] = finish
    print("  recoloured", tally); u, i = np.unique(q.reshape(-1).view(np.dtype((np.void, 16))), return_inverse=True); return u.view(VERTEX).copy(), i.reshape(-1, 3)


def add(v, T, mesh, uv, finish):
    q, n = mesh; g = np.zeros(q.reshape(-1, 3).shape[0], VERTEX); g["p"] = np.round(q.reshape(-1, 3) * 12000); g["n"] = np.round(np.clip(n.reshape(-1, 3), -1, 1) * 127); g["m"] = finish; g["uv"] = uv; g["o"] = 235
    return np.concatenate([v, g]), np.r_[T, np.arange(len(g)).reshape(-1, 3) + len(v)]


def uncover(v, T):
    """Take the black glass off the live map and lay the map flat over the whole display."""
    P = v["p"] / 12000.; q = P[T]; m = v["m"][T[:, 0]]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); a = np.linalg.norm(n, axis=1); s = m == MAP; d = (n[s] * np.sign(n[s][:, 2:])).sum(0); d /= np.linalg.norm(d)
    p = q[s].reshape(-1, 3); r = np.cross([0, 1, 0], d); r /= np.linalg.norm(r); u = np.cross(d, r); lo, hi = p.min(0) - .004, p.max(0) + .004; mid = q.mean(1)
    lid = (m == GLOSS) & (a > 1e-9) & ((q > lo - [0, 0, .02]) & (q < hi + [0, 0, .02])).all((1, 2)) & (np.abs(n @ d) > .97 * a) & (cabin_trim_dark(v, T)); print("  lid", int(lid.sum()), "area %.3f" % (a[lid].sum() / 2))
    x, y, z = p @ r, p @ u, max((p @ d).max(), (q[lid].reshape(-1, 3) @ d).max(initial=-9)); e = .0035; x0, x1, y0, y1 = x.min() + e, x.max() - e, y.min() + e, y.max() - e
    g = np.zeros(4, VERTEX); g["p"] = np.round(np.array([r * i + u * j + d * (z + .0006) for i, j in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]) * 12000); g["n"] = np.round(d * 127); g["m"] = MAP; g["o"] = 255; g["uv"] = np.array([(0, 0), (1, 0), (1, 1), (0, 1)]) * 8192
    print("  map %.3f x %.3f, shape %.2f" % (x1 - x0, y1 - y0, (x1 - x0) / (y1 - y0))); T = T[~(s | lid)]; return np.concatenate([v, g]), np.r_[T, len(v) + np.array([[0, 1, 2], [0, 2, 3]])]


def cabin_trim_dark(v, T): return cabin_trim.colours(v, T, SHEET).max(1) < 60


def seam(v, T, uv, scale):
    """Stitches round the inside of the wheel's rim, on the driver's side."""
    P = v["p"] / 12000. * scale; q = P[np.unique(T[np.isin(v["m"][T[:, 0]], (HIDE,) if (v["m"] == HIDE).any() else (PLASTIC,))])]; r = np.hypot(q[:, 0], q[:, 1]); t = np.arctan2(q[:, 1], q[:, 0]); path, bins = [], np.linspace(-np.pi, np.pi, 61)
    rows = [(a, r[s].max(), q[s & (r > r[s].max() - .036), 2]) for a in bins[:-1] for s in [np.abs((t - a + np.pi) % (2 * np.pi) - np.pi) < .07] if s.any()]
    top = np.array([k[1] for k in rows]); face = np.array([np.percentile(k[2], 97) for k in rows]); soft = lambda f: np.convolve(np.r_[f[-1:], f, f[:1]], [.25, .5, .25], "valid"); top, face = soft(top), soft(face)
    a = np.array([k[0] for k in rows]); way = np.c_[np.cos(a), np.sin(a), 0 * a]; half = .0150
    path = way * (top - half - .7 * half)[:, None] + np.c_[0 * a, 0 * a, face - .3 * half + .0004]; up = np.array([0, 0, 1.])
    return add(v, T, tuple(x / (scale if i == 0 else 1) for i, x in enumerate(cabin_parts.stitches(cabin_parts.spline(path, 6, True), up))), uv, CLOTH)


def light(v, T, uv, wood=False):
    """A thin line of light under the trim across the passenger's side of the dash and along each door."""
    P = v["p"] / 12000.; mid = P[T].mean(1); trim = v["m"][T[:, 0]] == CARBON; at = v["uv"][T].mean(1) / 8192. * (2048, 1024); trim = (v["m"][T[:, 0]] == GLOSS) & (at > WOOD[:2]).all(1) & (at < WOOD[2:]).all(1) if wood else trim; count = len(T); side = -np.sign(EYE[0])
    x = np.sort(side * np.linspace(.20, .68, 15)); on = trim & (np.abs(mid[:, 0]) < .70) & (mid[:, 2] < -.36)
    runs = [(on, 0, x, [0, -.0012, .0025])] + [(trim & (mid[:, 0] * s > .60) & (mid[:, 2] > -.40), 2, np.linspace(-.36, .18, 13), [-.0025 * s, -.0012, 0]) for s in (-1, 1)]
    for on, axis, bins, off in runs:
        line = cabin_trim.edge(P, T[:count], on[:count], axis, bins)
        if len(line) > 4:
            for c in range(3): line[1:-1, c] = (line[:-2, c] + 2 * line[1:-1, c] + line[2:, c]) / 4
            print("  light", len(line), line[0].round(3), line[-1].round(3)); v, T = cabin_trim.strip(v, T, P, line + off, uv, .0017)
    return v, T


def main(name):
    global SHEET, EYE
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(name + "-cockpit.bin")); SHEET = np.array(Image.open(io.BytesIO(git(name + "-cockpit.webp"))).convert("RGB")); spec = CARS[name]; EYE = struct.unpack("<3f", raw[4:16])
    o, parts = 20, []
    while o < len(raw):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; parts.append([v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int)]); o += 4 * ni
    print(name); sheet = SHEET.copy(); at = cabin_trim.swatches(sheet, sorted({r[4] for r in spec["cabin"] + spec["wheel"]} | {spec["thread"], spec["glow"]}))
    if name.startswith("audi-rs-e"): symbols(sheet)
    if name == "audi-rs7": rings = sheet[0:256, 926:1018].astype(float); sheet[0:256, 926:1018] = 14 + (255 - rings) * .72      # light rings on black
    v, T = parts[0]
    if name.startswith("vw"): v, T = uncover(v, T)
    if "prepare" in spec: v, T = spec["prepare"](v, T, sheet); SHEET = sheet.copy()
    if name.startswith("mercedes"): v, T = maybach(v, T, sheet); SHEET = sheet.copy()
    lit = climate(v, T, sheet, *spec["climate"])[0][-4:] if "climate" in spec else None
    v, T = recolour(v, T, SHEET, spec["cabin"], at)
    if lit is not None: T = np.r_[T, len(v) + np.array([[0, 1, 2], [0, 2, 3]])]; v = np.concatenate([v, lit])
    parts[0] = light(v, T, at[spec["glow"]], name.startswith("mercedes")) if spec.get("line", True) else [v, T]; v, T = recolour(*parts[1], SHEET, spec["wheel"], at); parts[1] = seam(v, T, at[spec["thread"]], 1.)
    out = [raw[:20]]
    for v, T in parts: u, i = np.unique(T, return_inverse=True); v = v[u]; out += [struct.pack("<2I", len(v), T.size), v.tobytes(), i.reshape(-1).astype("<u4").tobytes()]
    with open(os.path.join(ROOT, "models", name + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet).save(os.path.join(ROOT, "models", name + "-cockpit.webp"), lossless=True, method=6)


if __name__ == "__main__":
    for name in sys.argv[1:] or CARS: main(name)
