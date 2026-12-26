#!/usr/bin/env python3
"""Finish the Lincoln Continental Mark V's lamps and tyres.

After photographs of the 1977-79 car: the head lamp doors are open, as they are whenever the lamps are lit, with two sealed
beams a side in a black recess; clear ribbed corner lamps; tall red tail lamps crossed by chrome bars; dark red reflectors in
chrome frames; and one thin clean white band on each tyre. The light model is made from the full one.

  python3 tools/finish-lincoln-mark-v.py models/lincoln-continental-mark-v-lite.car models/lincoln-continental-mark-v.car
"""
import os
import sys

import numpy as np

names, sys.argv = sys.argv[1:], sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLASS, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, OUT, PAINT, RED_LENS, TAIL, finish  # noqa: E402
from cabin_parts import lathe  # noqa: E402

TAN, WHITEWALL, TYRE = 20, 11, 6


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; t = np.linspace(0, 2 * np.pi, many(15, 57))
    # ------------------------------------------------ head lamps behind open doors
    front = e.box(.398, .7685, .530, .7255, -2.60, -2.40); door = e.of(PAINT) & e.box(.398, .768, .530, .726, -2.60, -2.525); inside = front & ~e.of(PAINT) | (e.of(PAINT) & e.box(.404, .763, .535, .721, -2.60, -2.40)); print("   doors", int(door.sum()), "old lamps", int(inside.sum())); e.drop |= door | inside
    shade(60); X0, X1, Y0, Y1 = .399, .7675, .5315, .7245; front = lambda y: np.interp(y, [.5315, .625, .7245], [-2.556, -2.577, -2.545]); y = np.linspace(Y0, Y1, 9); x = np.linspace(X0, X1, 9); g = np.linspace(0, 1, 2)[:, None]
    new.grid(np.stack(np.broadcast_arrays(x[None], y[:, None], np.array([[-2.432]])), -1), MATTE_BLACK, OUT); shade(95)
    for Y, up in ((Y0, 1), (Y1, -1)): new.grid(np.stack(np.broadcast_arrays(x[None], np.array([[Y]]), front(Y) * (1 - g) + -2.432 * g), -1), MATTE_BLACK, (0, up, 0))
    for X, side in ((X0, 1), (X1, -1)): new.grid(np.stack(np.broadcast_arrays(np.array([[X]]), y[None], front(y)[None] * (1 - g) + -2.432 * g), -1), MATTE_BLACK, (side, 0, 0))
    shade(255)
    for X, r in ((.5080, .0640), (.6680, .0640)):
        g = np.linspace(.004, 1, many(3, 12))[:, None]; new.grid(np.stack([X + r * g * np.cos(t), .6270 + r * g * np.sin(t), -2.5150 - .0160 * (1 - g ** 2) + 0 * t], -1), HEADLAMP, OUT)
        if not lite:      # moulded ribs of the sealed beam, and its three locating pads
            for k in np.linspace(-.80, .80, 9): h = np.sqrt(1 - k * k) * .94; v = np.linspace(-h, h, 14); new.rod(np.stack([X + r * k + 0 * v, .6270 + r * v, -2.5152 - .0160 * (1 - k * k - v * v)], -1), .0009, CREAM, OUT, 5)
        for k, tag, w in ((1.03, CHROME, .0042), (1.115, CHROME, .0022)): new.rod(np.stack([X + r * k * np.cos(t[:-1]), .6270 + r * k * np.sin(t[:-1]), np.full(len(t) - 1, -2.5165)], -1), w, tag, OUT, many(5, 10), closed=True)
    shade(150); new.grid(np.stack(np.broadcast_arrays(np.linspace(.405, .762, 5)[None], np.linspace(.538, .718, 5)[:, None], np.array([[-2.5080]])), -1), GLOSS_BLACK, OUT); shade(255)
    for X in (.4300, .5880, .7460):      # chrome adjusting screws
        for Y in (.5530, .7030): new.rod([(X, Y, -2.5075), (X, Y, -2.5120)], .0045, CHROME, OUT, many(5, 10))
    new.rod(np.stack([[.4040, .7630, .7630, .4040], [.5365, .5365, .7195, .7195], [-2.5540, -2.5540, -2.5440, -2.5440]], -1), .0028, CHROME, OUT, 6, closed=True)
    # ------------------------------------------------ corner lamps: clear glass, amber inside
    s = e.of(GLASS) & e.box(.82, .93, .53, .75, -2.72, -2.58); print("   corner glass", int(s.sum())); e.drop |= s
    s = e.of(CREAM) & e.box(.80, .98, .26, .40, -2.22, -2.00); print("   side amber", int(s.sum())); e.recolour(s, AMBER, 230)
    # ------------------------------------------------ tail lamps, chrome bars, reflectors
    s = e.of(GLASS) & e.box(.80, .93, .55, .81, 2.60, 2.80); print("   tail glass", int(s.sum())); e.recolour(s, TAIL, 235)
    z = lambda x, y: np.interp(x, [.828, .840, .855, .870, .885, .900, .912], [2.670, 2.692, 2.717, 2.716, 2.697, 2.664, 2.642]) + (.760 - y) * .335 + (.760 - y) * np.clip(x - .855, 0, .1) * 2.4
    x = np.linspace(.830, .911, many(5, 15)); shade(235)
    for y in (.664, .708, .752): new.rod(np.stack([x, 0 * x + y, z(x, y) + .003], -1), .0038, CHROME, BACK, many(5, 9))
    s = e.of(CREAM) & e.box(.46, .76, .585, .650, 2.60, 2.78); print("   reflectors", int(s.sum())); e.recolour(s, RED_LENS, 235)
    # ------------------------------------------------ one clean white band on each tyre
    for side in (-1, 1):
        q, n = lathe([(.2400, .1300), (.2400, .1350), (.2415, .1362), (.2580, .1362), (.2600, .1346), (.2600, .1290)] if not lite else [(.2400, .1300), (.2410, .1385), (.2590, .1385), (.2600, .1290)], many(28, 96)); turn = lambda p: np.stack([side * p[..., 2], p[..., 1], -side * p[..., 0]], -1); BAND.append((turn(q), turn(n)))


BAND = []


def tyres(path):
    """Put the white bands on the wheel, in place of the torn ones."""
    import struct
    b = open(path, "rb").read(); k = 1e4 if struct.unpack_from("<I", b)[0] == 827479124 else 12e3; nv, ni = struct.unpack_from("<2I", b, 28); o = 36 + nv * 16 + ni * 4; head, rest = b[:o], b[o:]; nv, ni = struct.unpack_from("<2I", rest); W = np.frombuffer(rest, "<i2", nv * 8, 8).reshape(-1, 8).copy(); T = np.frombuffer(rest, "<u4", ni, 8 + nv * 16)
    # The source's wheel was left steered: stand it square to its axle, or it wobbles as it rolls.
    p, R = W[:, :3] / k, np.hypot(W[:, 1], W[:, 2]) / k; fit = []
    for side in (-1, 1): y = (W[:, 6] == TYRE) & (np.abs(R - .27) < .035) & (W[:, 3] * side > 20000); fit.append(np.linalg.lstsq(np.c_[p[y][:, 1:], np.ones(y.sum()), (R[y] - .27), (R[y] - .27) ** 2], p[y][:, 0], rcond=None)[0][:2]); print("   lean", side, int(y.sum()), fit[-1].round(3))
    lean = np.mean(fit, 0); axle = np.array([1., -lean[0], -lean[1]]); axle /= np.linalg.norm(axle); axle *= np.sign(axle[0]); v = np.cross(axle, [1., 0, 0]); K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); M = np.eye(3) + K + K @ K / (1 + axle[0]); print("   wheel stood up by", round(float(np.degrees(np.arccos(axle[0]))), 1), "degrees")
    W[:, :3] = np.round(p @ M.T * k); W[:, 3:6] = np.round(np.clip(W[:, 3:6] / 32767 @ M.T, -1, 1) * 32767)
    out = np.concatenate([q for q, _ in BAND]), np.concatenate([n for _, n in BAND]); v = np.zeros((len(out[0]) * 3, 8), np.int64); v[:, :3] = np.round(out[0].reshape(-1, 3) * k); v[:, 3:6] = np.round(np.clip(out[1].reshape(-1, 3), -1, 1) * 32767); v[:, 6] = WHITEWALL; v[:, 7] = 215; u, i = np.unique(v, axis=0, return_inverse=True); BAND.clear()
    W, T = np.concatenate([W, u.astype("<i2")]), np.concatenate([T, (i.ravel() + nv).astype("<u4")]); open(path, "wb").write(head + struct.pack("<2I", len(W), len(T)) + W.astype("<i2").tobytes() + T.tobytes()); print("   wheel now", len(T) // 3)


if __name__ == "__main__":
    for path in sorted(names, key=lambda n: "-lite" not in n):
        if finish(path, build, 99): tyres(path)
