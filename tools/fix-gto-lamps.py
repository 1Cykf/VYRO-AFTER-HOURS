#!/usr/bin/env python3
"""Give the 1965 GTO real headlamps in place of its four flat grey discs.

Each lamp gets a chrome reflector, a bulb and a domed clear lens. The bumper
lamps become amber, and the stray plates between and around the lamps go dark.

  python3 tools/fix-gto-lamps.py models/pontiac-gto.car models/pontiac-gto-lite.car
"""
import struct
import sys

import numpy as np

PAINT, MATTE_BLACK, CHROME, HEADLAMP, AMBER, CLEAR = 0, 3, 5, 10, 13, 23
# centre of each lens (x, y, z) on the right-hand side
LAMPS = ((.7836, .5732, -2.4540), (.7848, .7334, -2.4886))
RADIUS = .0665


def dish(centre, rings, n):
    """Surface of revolution about z: rings of (radius, forward)."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r, f = np.array(rings).T
    P = np.stack([centre[0] + np.outer(r, np.cos(a)), centre[1] + np.outer(r, np.sin(a)), np.repeat(centre[2] - f[:, None], n, 1)], 2)
    slope = np.gradient(f, r)
    N = np.stack([np.outer(-slope, np.cos(a)), np.outer(-slope, np.sin(a)), np.full(P.shape[:2], -1.)], 2)
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    i = np.arange(len(r) - 1)[:, None] * n
    j = np.arange(n)
    k = (j + 1) % n
    T = np.concatenate([np.stack([i + j, i + n + j, i + k], 2).reshape(-1, 3), np.stack([i + k, i + n + j, i + n + k], 2).reshape(-1, 3)])
    return P.reshape(-1, 3), N.reshape(-1, 3), T


def lamp(centre, lite):
    n = 16 if lite else 40
    q = np.array([1., .92, .78, .58, .36, .18, .02]) if not lite else np.array([1., .7, .35, .02])
    yield (*dish(centre, [(RADIUS * k, -.004 - .036 * (1 - k * k)) for k in q], n), CHROME, 215)
    b = np.sqrt(np.linspace(1, .001, 4 if lite else 8))
    yield (*dish(centre, [(.0135 * k, -.034 + .016 * np.sqrt(max(0, 1 - k * k))) for k in b], n), HEADLAMP, 250)
    if not lite:
        yield (*dish(centre, [(RADIUS * k, .002 + .013 * (1 - k * k)) for k in q], n), CLEAR, 255)


def fix(path):
    b = open(path, "rb").read()
    k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3
    nv, ni = struct.unpack_from("<2I", b, 28)
    V = np.frombuffer(b, "<i2", nv * 8, 36).reshape(nv, 8).copy()
    T = np.frombuffer(b, "<u4", ni, 36 + nv * 16).reshape(-1, 3).astype(np.int64)
    rest = b[36 + nv * 16 + ni * 4:]
    P = V[:, :3] / k
    if (V[:, 6] == AMBER).any():
        print(path, "already fixed")
        return
    c, tag = P[T].mean(1), V[T[:, 0], 6]
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]
    disc = (tag == HEADLAMP) & (z < -2.4) & (y > .48)
    V[np.unique(T[(tag == HEADLAMP) & (z < -2.4) & (y < .48)]), 6] = AMBER
    # Own copies, so retagging a plate never bleeds into its neighbours.
    f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    area = np.linalg.norm(f, axis=1) / 2
    facing = np.abs(f[:, 2]) / np.maximum(2 * area, 1e-12)
    plate = (tag == CHROME) & (z < -2.4) & (x > .69) & (x < .88) & (y > .6) & (y < .705) & (area > 1.5e-4) & (facing > .8)
    lid = (tag == CHROME) & (x < .02) & (y > .815) & (y < .862) & (z > 2.48) & (area > 5e-4)
    new, tris, count = [], [], 0
    for mask, to in ((plate, MATTE_BLACK), (lid, PAINT)):
        v = V[T[mask].reshape(-1)].copy()
        v[:, 6] = to
        new.append(v)
        tris.append(np.arange(len(v)).reshape(-1, 3) + count)
        count += len(v)
    for centre in LAMPS:
        for p, n, t, m, shade in lamp(centre, "-lite" in path):
            for side in (1, -1):
                s = np.array([side, 1, 1])
                v = np.zeros((len(p), 8), np.int64)
                v[:, :3], v[:, 3:6], v[:, 6], v[:, 7] = np.round(p * s * k), np.round(n * s * 32767), m, shade
                new.append(v)
                tris.append((t if side > 0 else t[:, ::-1]) + count)
                count += len(v)
    # New vertices go first: the game finds the calipers at the end of the list.
    V = np.r_[np.concatenate(new), V].astype("<i2")
    T = np.r_[np.concatenate(tris), T[~(disc | plate | lid)] + count].astype("<u4")
    with open(path, "wb") as h:
        h.write(b[:28] + struct.pack("<2I", len(V), T.size) + V.tobytes() + T.tobytes() + rest)
    print(path, f"{disc.sum()} flat faces replaced, {plate.sum()} plates darkened, {lid.sum()} lid faces painted")


for name in sys.argv[1:]:
    fix(name)
