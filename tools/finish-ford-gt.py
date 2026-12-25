#!/usr/bin/env python3
"""Finish the Ford GT Heritage Edition's lamps and exhausts.

After photographs of the car. Behind: a ring of deep red glass with a thin light ring inside it,
all of it red; a brake lamp along the edge of the wing; plain reflectors over the mesh; clear
reversing lamps under the plate; open twin-walled exhausts. In front: two white light strips that
turn amber as the indicator, silver frames, and clear blocks that hold the head lamps.
The light model is made from the full one.

  python3 tools/finish-ford-gt.py models/ford-gt-heritage-lite.car models/ford-gt-heritage.car
"""
import importlib.util
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP = 28   # a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, ORANGE, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("ghost", os.path.join(HERE, "finish-ghost.py")); ghost = importlib.util.module_from_spec(spec); spec.loader.exec_module(ghost)


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; k = ghost.pieces(e)
    lo, hi = np.full((k.max() + 1, 3), 9.), np.full((k.max() + 1, 3), -9.)
    for j in range(3): np.minimum.at(lo[:, j], k, e.Q[..., j].min(1)); np.maximum.at(hi[:, j], k, e.Q[..., j].max(1))
    def part(a, b, near=.004):
        """The piece with this extent, and its twin on the other side."""
        out = np.zeros(len(k), bool)
        for A, B in ((a, b), ((-b[0], a[1], a[2]), (-a[0], b[1], b[2]))): out |= ((np.abs(lo - A).max(1) < near) & (np.abs(hi - B).max(1) < near))[k]
        assert (out & (e.c[:, 0] > 0)).any() and (out & (e.c[:, 0] < 0)).any(), a; return out
    n = np.cross(e.Q[:, 1] - e.Q[:, 0], e.Q[:, 2] - e.Q[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12); flat = np.abs(n[:, 2])
    turn = np.linspace(0, 2 * np.pi, many(25, 97))
    def round_(cx, cy, z, way):
        put = lambda r, a, up=0.: np.stack(np.broadcast_arrays(cx + np.asarray(r) * np.cos(a), cy + np.asarray(r) * np.sin(a), z + way[2] * np.asarray(up, float)), -1)
        def band(profile, tag): r, up = np.array(profile).T; new.grid(put(r[:, None], turn, up[:, None]), tag, way)
        def ring(r, up, thick, tag): new.rod(put(r, turn[:-1], up), thick, tag, way, many(5, 10), closed=True)
        return put, band, ring

    # ------------------------------------------------ tail lamps
    e.drop |= part((.655, .542, 2.082), (.847, .734, 2.130)); put, band, ring = round_(.7510, .6380, 2.0820, BACK)
    shade(255); band([(.0955, .000), (.0955, .030), (.0935, .0385), (.0890, .0430)], RED_LENS)                 # deep red glass round the light; the brakes fill it
    band([(.0890, .0430), (.0830, .0450), (.0770, .0430)], STOP)
    shade(255); band([(.0755, .0425), (.0725, .0440), (.0680, .0425), (.0655, .0390)], TAIL)                    # the light itself
    shade(200); band([(.0645, .0370), (.0600, .0250), (.0570, .0080), (.0560, .000)], RED_LENS)                   # and the wall of the tunnel
    shade(255); ring(.0762, .0428, .0009, GLOSS_BLACK); ring(.0650, .0378, .0009, GLOSS_BLACK); ring(.0950, .0350, .0010, CHROME)
    if not lite:
        for a in np.linspace(0, 2 * np.pi, 72, endpoint=False):                                              # fine flutes in the glass
            r = np.array([.0775, .0830, .0888]); new.rod(put(r, np.full(3, a), np.array([.0432, .0452, .0433])), .00035, RED_LENS, BACK, 4)

    # ------------------------------------------------ wing, reflectors, reversing lamps
    middle = e.of(TAIL) & (e.X < .17) & (e.y > .75) & (e.z > 2.2); e.recolour(middle, STOP, 255)
    for a, b in (((.339, .400, 2.219), (.627, .434, 2.301)), ((.342, .402, 2.220), (.624, .434, 2.299))): e.recolour(part(a, b), RED_LENS, 235)
    e.recolour(part((.027, .245, 2.280), (.216, .276, 2.309)), HEADLAMP, 220); e.recolour(part((.088, .436, 2.337), (.155, .439, 2.362)), CREAM, 255)

    # ------------------------------------------------ exhausts
    e.drop |= e.of(METAL) & (np.hypot(e.X - .099, e.y - .627) < .075) & (e.z > 2.19); put, band, ring = round_(.0990, .6270, 2.2300, BACK)
    shade(215); band([(.0630, .030), (.0625, .088), (.0600, .090), (.0585, .088)], METAL); shade(70); band([(.0585, .088), (.0560, -.020)], GLOSS_BLACK)       # outer pipe
    shade(60); band([(.0565, .000), (.0475, .000)], MATTE_BLACK); shade(190); band([(.0480, -.010), (.0478, .066), (.0465, .068), (.0452, .066)], METAL); shade(45); band([(.0452, .066), (.0440, -.024)], MATTE_BLACK)
    shade(25); band([(.0445, -.022), (.001, -.022)], MATTE_BLACK); shade(255)

    # ------------------------------------------------ head lamps
    for a, b in (((.565, .510, -2.112), (.664, .611, -1.792)), ((.752, .524, -2.005), (.883, .676, -1.678))):   # light strips
        s = part(a, b); e.recolour(s, CREAM, 255); e.shade(255)
    for a, b in (((.595, .535, -1.929), (.807, .594, -1.680)), ((.681, .596, -1.782), (.856, .649, -1.636)), ((.671, .593, -1.857), (.720, .595, -1.838)),
                 ((.752, .648, -1.719), (.789, .649, -1.677)), ((.664, .591, -1.860), (.737, .594, -1.680))): e.recolour(part(a, b), METAL, 235)   # silver frames
    left = e.of(HEADLAMP) & e.box(.59, .81, .54, .58, -1.82, -1.69); e.recolour(left & (hi[k][:, 1] - lo[k][:, 1] < .01), METAL, 200)
    for (a, b), cells in ((((.593, .538, -1.924), (.801, .588, -1.854)), 3), (((.681, .600, -1.778), (.851, .645, -1.724)), 2)):                   # the clear blocks
        body = part(a, b); front = body & (flat > .72); e.recolour(body & ~front, METAL, 245); e.recolour(front, HEADLAMP, 255)
        q = e.Q[front & (e.c[:, 0] > 0)].reshape(-1, 3); x0, x1, y0, y1 = q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max()
        def face(x, y):
            """Front of the block at a point: the nearest corner towards the road."""
            d = np.hypot(q[:, 0] - x, (q[:, 1] - y) * .5); return q[d < d.min() + .012, 2].min()
        rods = lambda pts, r, tag: new.rod(np.array([(x, y, face(x, y) - .0012) for x, y in pts]), r, tag, OUT, many(4, 6))
        cy, h = (y0 + y1) / 2, (y1 - y0) / 2
        for i in range(1, cells + 1):
            x = x0 + (x1 - x0) * i / (cells + 1); rods([(x, cy - h * .72), (x, cy), (x, cy + h * .72)], .0011, METAL)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)
