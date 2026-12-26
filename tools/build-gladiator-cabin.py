#!/usr/bin/env python3
"""Improve the Jeep Gladiator's cabin: models/jeep-gladiator-cockpit.bin and .webp.

The source cabin's gauges were flat pictures with fixed needles, and every button symbol had come out as a blank white square.
Here the rev counter, speedometer and trip display are live, each control has its proper label back, and the steering wheel
gets the Jeep name in its bright ring and a stitched rim.

  python3 tools/build-gladiator-cabin.py
"""
import numpy as np

from cabin_kit import GLOSS, HIDE, METAL, PLASTIC, Cabin, disc, font, picture, tube

COLOUR = {"black": (30, 30, 32), "gloss": (9, 9, 11), "plastic": (30, 30, 32), "soft": (46, 46, 45), "alloy": (166, 168, 172), "chrome": (222, 224, 227), "thread": (150, 150, 152), "void": (5, 5, 6)}
FINISH = {"black": HIDE, "gloss": GLOSS, "plastic": PLASTIC, "soft": PLASTIC, "alloy": METAL, "chrome": METAL, "thread": PLASTIC, "void": PLASTIC}
WHEEL = {(-.119, .008): "^", (-.134, -.006): "<", (-.119, -.006): "OK", (-.104, -.005): ">", (-.122, -.020): "v", (-.086, .008): "CALL", (-.088, -.005): "TALK", (.088, .007): "CC", (.088, -.005): "SET", (.090, -.015): "GAP", (.118, .008): "RES", (.107, -.006): "-", (.119, -.006): "ON", (.131, -.007): "+", (.123, -.020): "CNCL"}
DASH = {(-.627, 1.148): "PULL", (-.6235, 1.220): "LIGHT", (-.6235, 1.202): "AUTO", (-.116, 1.199): "72\u00b0", (.1215, 1.199): "72\u00b0", (.0035, 1.2075): "FAN", (.0035, 1.1925): "AUTO", (-.077, 1.2085): "A/C", (-.0525, 1.2085): "MAX", (.0585, 1.209): "DEF", (.082, 1.208): "REAR", (-.076, 1.189): "SEAT", (-.0495, 1.1885): "UP", (.0555, 1.1885): "UP", (.0825, 1.1895): "SEAT",
        (-.0965, 1.166): "VOL", (-.065, 1.165): "MUTE", (-.037, 1.164): "OFF", (.0435, 1.165): "BACK", (.071, 1.165): "MODE", (.104, 1.1655): "TUNE", (-.0805, 1.0815): "4WD", (-.0515, 1.0155): "AUX", (-.087, 1.002): "USB", (-.052, .988): "12V", (-.004, .992): "ESC", (-.004, 1.0095): "S/S"}


def main():
    K = Cabin("jeep-gladiator", "d367eea", COLOUR, FINISH); c, w = K.c, K.w; lo, hi = c.lo, c.hi
    inside = lambda x0, x1, y0, y1, z0, z1: (lo[:, 0] > x0) & (hi[:, 0] < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1)

    # ------------------------------------------------ the painted gauges go, live ones take their place
    count = np.bincount(c.k); tone = np.array([c.base[i] for i in np.unique(c.k, return_index=True)[1]]); ring = (tone.min(1) > 130) & (tone.max(1) < 170) & (count > 100) & (hi[:, 2] > -.920)
    dead = inside(-.545, -.215, 1.262, 1.385, -.976, -.914) & ~ring & (count != 299); print("   old gauge pieces", int(dead.sum())); c.keep &= ~dead[c.k]; m = c.c; c.keep &= ~((np.minimum(np.hypot(m[:, 0] + .488, m[:, 1] - 1.318), np.hypot(m[:, 0] + .273, m[:, 1] - 1.318)) < .0475) & (m[:, 2] < -.905) & (m[:, 2] > -.985))
    old = w.lo[:, 2] < -.170; print("   needles fixed to the wheel", int(old.sum())); w.keep &= ~old[w.k]
    K.cluster((-.4880, 1.3180, -.9600), (-.2730, 1.3180, -.9600), .0480, .20)

    # ------------------------------------------------ lost symbols: the blank squares turn dark and get their words back
    for part, names, to in ((c, DASH, None), (w, WHEEL, w)):
        first = np.unique(part.k, return_index=True)[1]; b = part.base[first]; kind = part.m[first]; low, high = part.lo, part.hi; mid = (low + high) / 2
        white = (b.min(1) > 200) & (kind != 94) & (high[:, 1] < 1.55) & (np.ptp(np.c_[low[:, 0], high[:, 0]], axis=1) < .06); red = (b[:, 0] > 150) & (b[:, 1] < 60) & (kind != 94); red &= (np.abs(mid[:, 0]) < .1) & (mid[:, 1] > .98) & (mid[:, 2] < -.80) if part is c else True
        s = (white | red)[part.k] & part.keep; part.v["uv"][s] = np.round(K.sheet.uv(K.tile["soft"], .5, .5) * 8192); part.v["m"][s] = PLASTIC; q = part.v["p"].reshape(-1, 3, 3) / 12000.; done = 0
        for (x, y), t in names.items():
            near = np.where(white & (np.hypot(mid[:, 0] - x, mid[:, 1] - y) < .006) & (mid[:, 2] < -.6 if part is c else mid[:, 2] > -.05))[0]
            if not len(near): print("   no place for", t); continue
            i = near[np.argmin(np.hypot(mid[near, 0] - x, mid[near, 1] - y))]; f = q[part.k == i]; n = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]).sum(0); n /= np.linalg.norm(n); n = n if n[2] > 0 else -n
            W, H = max(high[i, 0] - low[i, 0], .0085) * 1.15, max(np.hypot(*(high[i] - low[i])[1:]), .0060) * 1.10; size = min(H * .86, W / max(len(t), 1) * 1.42); px = (int(W * 9000), int(H * 9000)); ink = (232, 234, 237)
            K.show((W, H), mid[i] + n * .0012, picture(*px, COLOUR["soft"], lambda d, u: d.text((px[0] * u / 2, px[1] * u / 2), t, fill=ink, font=font(size * 9000 * u), anchor="mm")), PLASTIC, to, x=-np.arcsin(n[1]), y=np.arctan2(n[0], n[2])); done += 1
        print("   labels", done, "of", len(names))

    # ------------------------------------------------ the wheel: name, bright ring, stitched rim
    on = dict(to=w); a = np.linspace(0, 2 * np.pi, 97); q, n, uv = disc((0, -.0090, .0194), .0368, .0368); K.panel((q, n, uv), K.sheet.put(picture(260, 260, (24, 24, 26), lambda d, u: d.text((130 * u, 127 * u), "Jeep", fill=(224, 226, 230), font=font(94 * u), anchor="mm"))), GLOSS, w)
    K.add(tube(np.c_[.0382 * np.cos(a), -.0090 + .0382 * np.sin(a), np.full(97, .0186)], .0030, 14), "chrome", **on); R = float(w.hi[:, 1].max()) - .0298
    for i in range(0, 96, 3): p = np.c_[R * np.cos(a[i:i + 4]), R * np.sin(a[i:i + 4]), np.full(4, .0060)]; n = -p[1] * [1, 1, 0]; K.sew(p, n / np.linalg.norm(n), to=w)
    K.save()


if __name__ == "__main__": main()
