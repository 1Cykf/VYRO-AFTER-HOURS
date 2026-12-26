#!/usr/bin/env python3
"""Finish the Jaguar E-Type's cabin like a Series 1 4.2's.

The converter had left torn seats in one flat grey that covered the doors, the carpet and the roof lining too. This makes
new bucket seats with pleats and piping, and gives each surface its own material after photographs of the car: biscuit
leather, brown carpet, a black dash panel with bright rings round the instruments and alloy spokes in the wooden wheel.
A navigation screen takes the radio's place in the console, as Jaguar's own unit for its classics does.
The cabin it starts from comes from this repository's history.

  python3 tools/dress-e-type-cabin.py
"""
import gzip
import importlib.util
import io
import os
import struct
import subprocess

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("dress", os.path.join(HERE, "dress-german-cabins.py")); dress = importlib.util.module_from_spec(spec); spec.loader.exec_module(dress)
parts, trim, VERTEX, HIDE, PLASTIC, GLOSS, METAL, CLOTH, MAP = dress.cabin_parts, dress.cabin_trim, dress.VERTEX, dress.HIDE, dress.PLASTIC, dress.GLOSS, dress.METAL, dress.CLOTH, dress.MAP
SOURCE, NAME = "72a9eef", "jaguar-e-type"
BISCUIT, PIPING, CARPET, LINING, BLACK, ALLOY, BRIGHT, PIANO = (160, 104, 62), (104, 62, 36), (70, 44, 29), (150, 136, 116), (23, 23, 25), (178, 180, 184), (214, 216, 220), (11, 11, 13)
FACE = lambda y: -.053 - (y - .424) * .2105                                        # the console's front, which leans back
PANEL = lambda y: -.0890 - (y - .660) * .3340                                      # the panel with the small instruments


def pad(way, across, high, flutes, side, dip=0., n=46):
    """An upholstered cushion: a rounded box swept along `way` (y, z), with pleats down the middle and a soft roll at each side."""
    line = parts.spline(way, 24); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; s /= s[-1]
    t = .5 - .5 * np.cos(np.linspace(0, np.pi, n)); c = np.stack([np.interp(t, s, line[:, i]) for i in range(2)], -1); d = np.gradient(c, t, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; up = np.stack([d[:, 1], -d[:, 0]], -1) * side
    u = np.r_[1, .985, .95, .90, .84, .77, .70, np.linspace(.64, -.64, flutes * 8 + 1), -.70, -.77, -.84, -.90, -.95, -.985, -1]; a = np.r_[np.arccos(np.sign(u) * np.abs(u) ** (1 / .42)), np.linspace(np.pi, 2 * np.pi, 22)[1:]]   # fine across the pleats
    pw = lambda f, e: np.sign(f) * np.abs(f) ** e; end = (1 - np.abs(2 * t - 1) ** 5) ** (1 / 3.2); x = pw(np.cos(a), .42); h = pw(np.sin(a), .55)
    wide = np.interp(t, *np.array(across).T); X = x[None] * wide[:, None] * (.86 + .14 * end)[:, None]; lane = np.clip(np.abs(X) / (.64 * wide[:, None]), 0, 1); top = np.clip(h, 0, 1)[None] ** .5
    cell = X / (1.28 * wide[:, None] / flutes); pleat = np.abs(np.sin(np.pi * (cell + (flutes % 2) / 2))) ** .55
    raised = np.where(lane < 1, .0095 * (pleat - 1) - dip * (1 - lane ** 2), .0105 * np.sin(np.pi * np.clip((np.abs(X) / wide[:, None] - .64) / .36, 0, 1)) ** .7)
    H = (h[None] * high + raised * top) * end[:, None]; p = np.stack([X, c[:, :1] + up[:, :1] * H, c[:, 1:] + up[:, 1:] * H], -1)
    g = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)); g[:, 0] = g[:, -1] = g[:, 0] + g[:, -1]; g /= np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-12); mid = np.concatenate([np.zeros((n, 1)), c], 1)[:, None]
    g *= np.where(((p - mid) * g).sum(-1, keepdims=True).mean() < 0, -1, 1)
    seams = []
    for q in (-1, 1):                                                              # piping between pleats and roll, and round the edge
        for f, lift in ((.64, .0012), (1.0, 0)):
            u = q * f * wide * (.86 + .14 * end); hh = (high * (1 - f ** 5) ** .24 if f < 1 else .0) * end + lift; seams.append(np.stack([u, c[:, 0] + up[:, 0] * hh, c[:, 1] + up[:, 1] * hh], -1)[3:-3])
    return parts.surface(p, g), seams


def seat(x):
    out, piping = [], []
    for way, across, high, flutes, side, dip in ((((.352, .135), (.372, .30), (.352, .48), (.338, .610)), ((0, .205), (.5, .222), (1, .200)), .068, 8, 1, .012),
                                                (((.370, .600), (.520, .648), (.680, .700), (.838, .744)), ((0, .204), (.45, .222), (.8, .196), (1, .150)), .050, 8, 1, .010)):
        m, s = pad(way, across, high, flutes, side, dip); out.append(m); piping += s
    move = np.array([x, 0, 0]); base = parts.turn(parts.box(.36, .045, .40, .010), (0, .300, .37)); return (np.concatenate([m[0] for m in out]) + move, np.concatenate([m[1] for m in out])), [s + move for s in piping], (base[0] + move, base[1])


def main():
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(NAME + "-cockpit.bin")); sheet = np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB")); old = sheet.copy(); o, pieces = 20, []
    while o < len(raw):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; pieces.append([v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int)]); o += 4 * ni
    at = trim.swatches(sheet, [BISCUIT, PIPING, CARPET, LINING, BLACK, ALLOY, BRIGHT, PIANO])

    def look(v, T):
        P = v["p"] / 12000.; w = np.unique(np.round(P * 3000).astype(int), axis=0, return_inverse=True)[1].reshape(-1)[T]; g = coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (w.max() + 1,) * 2)
        k = connected_components(g, False)[1][w[:, 0]]; q = P[T]; n = k.max() + 1; lo, hi = np.full((n, 3), 9.), np.full((n, 3), -9.)
        for a in range(3): np.minimum.at(lo[:, a], k, q[..., a].min(1)); np.maximum.at(hi[:, a], k, q[..., a].max(1))
        return q.mean(1), v["m"][T[:, 0]], trim.colours(v, T, old).mean(1), lo[k], hi[k]
    def tint(v, T, rules):
        q = v[T]; tally = []
        for sel, colour, finish in rules: q["uv"][sel] = at[colour]; q["m"][sel] = finish; tally.append(int(sel.sum()))
        print("  recoloured", tally); u, i = np.unique(q.reshape(-1).view(np.dtype((np.void, 16))), return_inverse=True); return u.view(VERTEX).copy(), i.reshape(-1, 3)
    def put(mesh, colour, finish, shade=235):
        nonlocal v, T; n = len(v); v, T = dress.add(v, T, mesh, at[colour], finish); v["o"][n:] = shade if np.isscalar(shade) else shade(v["p"][n:] / 12000.)

    # ------------------------------------------------ out: the torn seats and the radio
    v, T = pieces[0]; mid, m, c, lo, hi = look(v, T); within = lambda a, b: ((lo > a) & (hi < b)).all(1)
    out = within((.075, .27, .10), (.57, .86, .785)) | within((-.57, .27, .10), (-.075, .86, .785)) | within((-.09, .550, -.112), (.09, .6085, -.050)) | within((-.05, .600, -.112), (.05, .640, -.070)); print("  taken out", int(out.sum())); T = T[~out]

    # ------------------------------------------------ materials
    mid, m, c, lo, hi = look(v, T); y, z, X = mid[:, 1], mid[:, 2], np.abs(mid[:, 0]); small = (hi - lo).max(1) < .16; print_ = (c > 60) & (c < 175)
    v, T = tint(v, T, [
        ((m == HIDE) & print_, BISCUIT, HIDE), ((m == PLASTIC) & print_ & (y < 1.0), CARPET, CLOTH), ((m == PLASTIC) & print_ & (y >= 1.0), LINING, CLOTH), ((m == GLOSS) & print_ & (y > 1.09), LINING, CLOTH),
        ((m == HIDE) & print_ & (y < .47) & (z < .78) & (X > .13), CARPET, CLOTH),
        ((m == METAL) & (c > 170) & (y > .65) & (y < .80) & (X < .18) & (z < -.08) & ~small, BLACK, HIDE), ((m == METAL) & (c > 170) & (y < .62) & (X < .14) & (z > -.10) & ~small, BISCUIT, HIDE),
        ((m == PLASTIC) & (c < 40) & small & (X > .58) & (y > .47) & (y < .61), BRIGHT, METAL), ((m == PLASTIC) & (c < 40) & (lo[:, 0] * hi[:, 0] > 0) & (X > .60) & ((hi - lo)[:, 1] < .012) & ((hi - lo)[:, 2] > .4), BRIGHT, METAL),
        ((m == PLASTIC) & (c < 40) & (lo[:, 0] > -.06) & (hi[:, 0] < -.015) & (lo[:, 2] > .09) & (hi[:, 2] < .33) & (y > .36) & (y < .46), BRIGHT, METAL),
        (np.isin(m, (PLASTIC, GLOSS)) & (c < 40) & ((hi - lo)[:, 0] < .017) & (y > .60) & (y < .615) & (lo[:, 2] > 1.05), BRIGHT, METAL)])

    # ------------------------------------------------ seats and armrest
    for x in (.3285, -.3285):
        cover, piping, base = seat(x); soft = lambda p: np.round(np.clip(120 + (p[:, 1] - .28) * 620, 120, 245)).astype(int)
        put(cover, BISCUIT, HIDE, soft); put(base, BLACK, PLASTIC, 90)
        for s in piping: put(parts.tube(s, .0024, 7), PIPING, HIDE, 220)
    put(parts.turn(parts.box(.128, .048, .285, .017, 7), (0, .4360, .545)), BISCUIT, HIDE, 225)
    for e in (-.0655, .0655): put(parts.tube([(e, .4400, .425), (e, .4400, .665)], .0020, 7), PIPING, HIDE, 220)

    # ------------------------------------------------ behind the seats and under the torn gaiter
    for q in (-1, 1): put(parts.turn(parts.box(.012, .50, .46, .003, 2), (q * .652, .520, .640)), BISCUIT, HIDE, 190)
    put(parts.turn(parts.box(1.30, .012, .86, .003, 2), (0, .2750, .430)), CARPET, CLOTH, 170)
    mid, m, c, lo, hi = look(v, T); q = v["p"][np.unique(T[within((-.058, .445, -.078), (.064, .580, .085)) & (hi - lo > .09).all(1)])] / 12000.; rings = []
    for y0 in np.linspace(q[:, 1].min() + .004, q[:, 1].max() - .006, 10):
        near = q[np.abs(q[:, 1] - y0) < .012]; a, b = near.min(0), near.max(0); t = np.linspace(0, 2 * np.pi, 33); rings.append(np.stack([(a[0] + b[0]) / 2 + (b[0] - a[0]) * .44 * np.cos(t), np.full(33, y0), (a[2] + b[2]) / 2 + (b[2] - a[2]) * .44 * np.sin(t)], -1))
    g = np.array(rings); n = g - g.mean(1, keepdims=True); n[..., 1] = .02; n /= np.linalg.norm(n, axis=-1, keepdims=True); put(parts.surface(g, n), BLACK, HIDE, 170)

    # ------------------------------------------------ bright rings round the instruments
    turn = np.linspace(0, 2 * np.pi, 61)
    for x, h, r, zf, tilt, thick in [(x, .759, .0475, -.0655, .13, .0028) for x in (.258, .402)] + [(x, .7540, .0252, PANEL(.7540) + .0050, .33, .0018) for x in (-.1215, -.0610, .0600, .1200)]:
        put(parts.tube(np.stack([x + r * np.cos(turn), h + r * np.sin(turn), zf - tilt * r * np.sin(turn)], -1), thick, 9), BRIGHT, METAL, 245)

    # ------------------------------------------------ navigation in the console
    cy, w, h = .5840, .1680, .1120; lean = -np.arctan(.2105); unit = lambda mesh, up: parts.turn(mesh, (0, cy + .2060 * up, FACE(cy) + .9786 * up), x=lean)
    put(unit(parts.box(w + .020, h + .020, .018, .0055, 6), .0050), PIANO, GLOSS, 235);
    e = np.array([(sx * (w / 2 + .0088 - .006) + .006 * np.cos(a), sy * (h / 2 + .0088 - .006) + .006 * np.sin(a), 0) for sx, sy, a0 in ((1, 1, 0), (-1, 1, np.pi / 2), (-1, -1, np.pi), (1, -1, 1.5 * np.pi)) for a in np.linspace(a0, a0 + np.pi / 2, 7)]); put(unit(parts.tube(np.r_[e, e[:1]], .0012, 7), .0138), BRIGHT, METAL, 245)
    q, n, _ = parts.plate(w, h); q, n = unit((q, n), .0146); at_corner = np.array([[(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]], float); k = len(v); put((q, n), PIANO, MAP, 255); v["uv"][k:] = at_corner.reshape(-1, 2) * 8192; pieces[0] = [v, T]

    # ------------------------------------------------ wheel: alloy spokes
    v, T = pieces[1]; mid, m, c, lo, hi = look(v, T); r = np.hypot(mid[:, 0], mid[:, 1]); pieces[1] = list(tint(v, T, [((m == PLASTIC) & ((hi - lo)[:, 0] > .3) & (r > .036), ALLOY, METAL)]))

    out = [raw[:20]]
    for v, T in pieces: u, i = np.unique(T, return_inverse=True); v = v[u]; print("  piece", len(v), len(T)); out += [struct.pack("<2I", len(v), T.size), v.tobytes(), i.reshape(-1).astype("<u4").tobytes()]
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), lossless=True, method=6)


if __name__ == "__main__": main()
