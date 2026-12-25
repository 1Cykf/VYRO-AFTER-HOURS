#!/usr/bin/env python3
"""Trim the Land Cruiser LC300 VXR's cabin: models/land-cruiser-300-cockpit.bin and .webp.

The pieces come from this repository's history. Leftovers of the old bumper that
hung in front of the car are taken out; the console, doors and rear panel get
open-pored dark walnut, the console's sides brushed metal instead of mirrors, the
pillars and roof a clean light cloth with their dents eased, and the seat backs
plain dark screens."""
import gzip
import importlib.util
import io
import os
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy.sparse import coo_matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
spec = importlib.util.spec_from_file_location("batur_cabin", os.path.join(HERE, "build-batur-cabin.py")); bc = importlib.util.module_from_spec(spec); spec.loader.exec_module(bc)
NAME, SOURCE, VERTEX = "land-cruiser-300", "d43be5a", bc.VERTEX
GLOSS, METAL, CLOTH, PAINT = 92, 93, 94, 18
COLOUR = {"satin": (128, 130, 134), "roof": (186, 180, 168), "screen": (9, 10, 12)}
FINISH = {"satin": METAL, "roof": CLOTH, "screen": GLOSS}


def walnut(w, h):
    """Dark open-pored veneer, the grain running along the width."""
    r = np.random.default_rng(7); y, x = np.mgrid[0:h, 0:w].astype(float); soft = lambda a, sx, sy: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255 - .5
    wave = soft(r.random((5, 9)), 0, 0) * 16 + soft(r.random((3, 4)), 0, 0) * 26; rings = np.sin((y + wave) * .42) * .5 + np.sin((y + wave * 1.4) * .17 + 1) * .7
    fine = np.asarray(Image.fromarray((r.random((h, w)) * 255).astype(np.uint8)).resize((w // 1, h)).filter(ImageFilter.BoxBlur((9, 0))), float) / 255 - .5; tone = .5 + .20 * rings + 1.5 * fine
    im = np.array([44, 31, 23]) + np.clip(tone, 0, 1.2)[..., None] * np.array([48, 32, 21]); pore = np.asarray(Image.fromarray(((r.random((h, w)) > .985) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur((6, 0))), float) / 255; return np.clip(im * (1 - 2.4 * pore)[..., None], 0, 255).astype(np.uint8)


def main():
    git = lambda f: subprocess.check_output(["git", "-C", ROOT, "show", f"{SOURCE}:models/{f}"]); raw = gzip.decompress(git(NAME + "-cockpit.bin")); sheet = bc.Sheet(np.array(Image.open(io.BytesIO(git(NAME + "-cockpit.webp"))).convert("RGB"))); sheet.y = 1892
    o, P, plain = 20, [], sheet.im.copy()
    for _ in range(3):
        nv, ni = struct.unpack("<2I", raw[o:o + 8]); o += 8; v = np.frombuffer(raw[o:o + 16 * nv], VERTEX); o += 16 * nv; P.append(bc.Part(v, np.frombuffer(raw[o:o + 4 * ni], "<u4").reshape(-1, 3).astype(int), plain)); o += 4 * ni
    c = P[0]; tile = {n: sheet.put(np.full((14, 14, 3), t, np.uint8)) for n, t in COLOUR.items()}; wood = sheet.put(walnut(560, 104)); X, y, z = np.abs(c.c[:, 0]), c.c[:, 1], c.c[:, 2]

    def give(s, name): c.v["uv"][s] = np.round(sheet.uv(tile[name], .5, .5) * 8192); c.v["m"][s] = FINISH[name]

    # what was left of the bumper, lamps and grille
    m = c.m; c.keep &= ~((z < -1.25) & ~((m == PAINT) & (y > 1.12))); c.keep &= ~((m == PAINT) & (y < 1.0) & (z < -1.0)); print("   nose pieces removed:", int((~c.keep).sum()))
    # wood
    for ids, u, w in (((753,), (0, 0, -1), (1, 0, 0)), ((139,), (0, 0, -1), (.6, .8, 0)), ((1496,), (0, 0, -1), (-.6, .8, 0)), ((763,), (1, 0, 0), (0, 1, 0))):
        s = c.of(*ids); a, b = c.q[s] @ np.array(u, float), c.q[s] @ np.array(w, float); k = .55 / max(np.ptp(a), np.ptp(b) * 5.4); c.v["uv"][s] = np.round(sheet.uv(wood, .02 + (a - a.min()) * k * 1.7, .04 + (b - b.min()) * k * 1.7 * 5.4 * .32) * 8192); c.v["m"][s] = GLOSS
    # metal, roof cloth, screens
    give(c.both(676, 677, 661, 722), "satin"); give(c.of(1073), "satin"); pale = (m == CLOTH) & (c.base.min(1) > 110) & (c.base.max(1) < 175); give(pale, "roof"); give(c.of(536, 1226), "screen")
    # ease the dents of the pillars and roof: one normal wherever faces nearly line up
    i = np.flatnonzero(pale & c.keep); q = c.q[i]; f = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); area = np.linalg.norm(f, axis=1); f = c.n[i]; node = np.unique(np.round(q.reshape(-1, 3) * 1500).astype(int), axis=0, return_inverse=True)[1].ravel(); n = len(node); M = coo_matrix((np.ones(n), (np.arange(n), node))).tocsr(); pair = (M @ M.T).tocoo(); g = f.copy()
    for _ in range(4):
        near = (g[pair.row // 3] * g[pair.col // 3]).sum(1) > np.cos(np.radians(48)); a, b = pair.row[near] // 3, pair.col[near] // 3; h = np.stack([np.bincount(a, area[b] * g[b, j], len(i)) for j in range(3)], 1); g = h / np.maximum(np.linalg.norm(h, axis=1), 1e-12)[:, None]
    near = (g[pair.row // 3] * g[pair.col // 3]).sum(1) > np.cos(np.radians(50)); a, b = pair.row[near], pair.col[near] // 3; h = np.stack([np.bincount(a, area[b] * g[b, j], n) for j in range(3)], 1); h /= np.maximum(np.linalg.norm(h, axis=1), 1e-12)[:, None]; c.v["n"][i] = np.round(h.reshape(-1, 3, 3) * 127); c.v["o"][i] = np.maximum(c.v["o"][i], 190)

    out = [raw[:20]]
    for p in P:
        v = np.concatenate([p.v[p.keep]] + p.extra).reshape(-1); u, i = np.unique(v.view(np.dtype((np.void, 16))), return_inverse=True); u = u.view(VERTEX); t = i.reshape(-1, 3).astype("<u4"); out += [struct.pack("<2I", len(u), t.size), u.tobytes(), t.tobytes()]; print(len(u), "corners", len(t), "triangles")
    with open(os.path.join(ROOT, "models", NAME + "-cockpit.bin"), "wb") as f: f.write(gzip.compress(b"".join(out), 9, mtime=0))
    Image.fromarray(sheet.im).save(os.path.join(ROOT, "models", NAME + "-cockpit.webp"), quality=92, method=6)


if __name__ == "__main__":
    main()
