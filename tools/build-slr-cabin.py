#!/usr/bin/env python3
"""Improve the Mercedes-Benz SLR McLaren's cabin: models/mercedes-slr-cockpit.bin and .webp.

After photographs of the C199: seats, tunnel and dash pads in red leather, a satin aluminium console with printed controls,
larger rev counter and speedometer in bright rings, and marked buttons on the steering wheel. The passenger's side of the
source was torn open wherever the driver could not see it, so it is made again as the mirror image of the driver's side.

  python3 tools/build-slr-cabin.py
"""
import numpy as np

from cabin_kit import DIALS, GLOSS, HIDE, MAP, METAL, MIRROR, PLASTIC, VERTEX, WING, Cabin, box, disc, font, lathe, picture, surface, turn

SOURCE = "6bfcd77"
COLOUR = {"red": (112, 14, 17), "alloy": (112, 115, 120), "chrome": (205, 208, 212), "button": (24, 24, 26), "gloss": (9, 9, 11), "dark": (16, 16, 18), "void": (6, 6, 7), "thread": (142, 142, 146)}
FINISH = {"red": HIDE, "alloy": METAL, "chrome": METAL, "button": PLASTIC, "gloss": GLOSS, "dark": PLASTIC, "void": PLASTIC, "thread": PLASTIC}


def main():
    K = Cabin("mercedes-slr", SOURCE, COLOUR, FINISH); c, w = K.c, K.w; lo, hi = c.lo, c.hi; tone = c.base.min(1)
    def paint(p, s, name): p.v["uv"][s] = np.round(K.sheet.uv(K.tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]
    def within(x0, x1, y0, y1, z0, z1): return ((lo[:, 0] > x0) & (hi[:, 0] < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1))[c.k]

    # ------------------------------------------------ leather and metal
    hide = (c.m == HIDE) & (tone < 20); seat = hide & within(-.61, -.125, .38, 1.15, .155, .90); tunnel = hide & within(-.13, .13, .44, 1.04, .20, 1.29) & ~within(-.060, .026, .545, .660, .245, .410) & ~within(.036, .135, .44, .70, .28, .75); pads = hide & (within(.155, .705, .74, .88, -.10, .06) | within(-.705, -.41, .74, .88, -.10, .06)); print("   red: seat", int(seat.sum()), "tunnel", int(tunnel.sum()), "pads", int(pads.sum()))
    paint(c, seat | tunnel | pads, "red"); metal = (c.m == METAL) & (tone > 150); paint(c, metal, "chrome"); desk = metal & within(-.14, .14, .54, .88, -.05, .60); size = np.bincount(c.k)[c.k]; letters = desk & within(-.095, .095, .676, .699, .160, .185); paint(c, desk & ~letters, "alloy"); print("   satin", int((desk & ~letters).sum()), "letters", int(letters.sum()))

    # ------------------------------------------------ the passenger's side, from the driver's
    p = c.v["p"].astype(float).mean(1) / 12000; X, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; live = np.isin(c.m, (DIALS, MAP, MIRROR, WING))
    zone = (((X > .135) & (z > .30)) | ((X > .113) & (z > .15) & (y < .56)) | ((X > .135) & (z > .15) & (y < .62)) | ((X > .68) & (z > -.12))) & (X < .80) & ~live; take, gone = zone & (p[:, 0] < 0) & c.keep, zone & (p[:, 0] > 0); print("   passenger side:", int(gone.sum()), "torn triangles out,", int(take.sum()), "in")
    m = c.v[take].reshape(-1, 3)[:, ::-1].copy(); m["p"][..., 0] *= -1; m["n"][..., 0] *= -1; c.extra.append(m); c.keep &= ~gone

    # ------------------------------------------------ gaps in the dash and tunnel closed from behind
    fill = lambda x0, x1, y0, y1, z0, z1, name="void": K.add(turn(box(x1 - x0, y1 - y0, z1 - z0, .002), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), name, 150)
    for y0, y1, front in ((.825, .862, -.050), (.790, .828, -.004), (.740, .793, .022), (.600, .745, .006)): fill(.120, .245, y0, y1, front - .05, front)
    fill(-.575, -.140, .690, .800, -.080, -.022); fill(-.420, -.240, .600, .700, -.050, .004); fill(-.59, .59, .835, .855, -.560, -.100, "dark"); fill(-.120, .120, .780, .850, -.080, -.036); fill(.046, .128, .470, .516, .285, .720); fill(.126, .140, .440, .748, -.30, .160, "dark")

    x, v = np.meshgrid(np.linspace(.160, .232, 4), np.linspace(.752, .858, 14)); depth = np.interp(v, [.755, .780, .805, .830, .855], [.0505, .0435, .0275, .0025, -.0360]) - .0016 - (x - .17) * .10; n = np.stack([0 * v, -np.gradient(depth, axis=0) / np.gradient(v, axis=0), 0 * v + 1], -1); K.add(surface(np.stack([x, v, depth], -1), n / np.linalg.norm(n, axis=-1, keepdims=True)), "red")

    # ------------------------------------------------ rev counter and speedometer
    old = np.zeros(len(lo), bool)
    for x in (-.430, -.294): old |= (lo[:, 0] > x - .051) & (hi[:, 0] < x + .051) & (lo[:, 1] > .805) & (hi[:, 1] < .900) & (lo[:, 2] > -.024) & (hi[:, 2] < .021)
    print("   old gauge pieces", int(old.sum())); c.keep &= ~old[c.k]; W, r0, off, r, tilt = 921.6, 158, 192, .0485, .345
    for x, u0 in ((-.4300, W - off), (-.2940, off)):
        at = np.array([x, .8550, .0050]); q, n, uv = disc(at, r, r, tilt); K.panel((q, n, np.clip(np.stack([(u0 + (uv[..., 0] - .5) * 2.06 * r0) / W, 1 - (196 + (uv[..., 1] - .5) * 2.06 * r0) / 384], -1), .002, .998)), None, DIALS)
        K.add(turn(lathe([(r * 1.050, -.004), (r * 1.050, .0040), (r * 1.020, .0056), (r * .985, .0044), (r * .965, .0006)], 88), at, -tilt), "chrome")

    # ------------------------------------------------ console: controls with their markings
    def spot(x, y0):
        """Place and lean of the console's face at a height."""
        a, b = (np.nanmedian(K.hit([x - .004, x, x + .004], [v] * 3, 2, 1)[:, 2]) for v in (y0 - .010, y0 + .010)); return np.array([x, y0, (a + b) / 2]), -np.arctan((a - b) / .020)
    K.add(turn(box(.0840, .0520, .0060, .0028), (0, .6090, .2215), -.336), "alloy")
    for x, t in ((-.0270, "RADIO"), (0, "CD"), (.0270, "NAVI")): K.add(turn(box(.0235, .0125, .0030, .0012), (x, .6240, .2222), -.336), "button"); K.show((.0200, .0085), (x, .6246, .2240), picture(180, 77, COLOUR["button"], lambda d, u, t=t: d.text((90 * u, 38 * u), t, fill=(226, 228, 232), font=font(44 * u), anchor="mm")), PLASTIC, x=-.336)
    for x, h, deep, lean, r1, t in ((-.0880, .7655, .1270, -.555, .0168, "AUTO"), (.0880, .7655, .1270, -.555, .0168, "AUTO"), (-.0705, .6135, .2140, -.336, .0158, "22\u00b0"), (.0705, .6135, .2140, -.336, .0158, "22\u00b0")): K.knob((x, h, deep), r1, .0150, t, "chrome", x=lean)
    mark = lambda size_, at, lean, draw, ground="alloy": K.show(size_, at, picture(int(size_[0] * 9000), int(size_[1] * 9000), COLOUR[ground], draw), FINISH[ground], x=lean); word = lambda t, wide, high, ink, s=.8: lambda d, u: d.text((wide * 4500 * u, high * 4500 * u), t, fill=ink, font=font(high * 9000 * s * u), anchor="mm")
    at, lean = spot(0, .8475); mark((.013, .010), at + [0, .0012, .0012], lean, lambda d, u: d.polygon([(58 * u, 14 * u), (24 * u, 74 * u), (93 * u, 74 * u)], outline=(196, 24, 22), width=int(9 * u)))
    for x, t in ((-.0210, "ESP"), (.0210, "LOCK")): at, lean = spot(x, .8475); mark((.013, .0050), at + [0, .0012, .0012], lean, word(t, .013, .0050, (18, 18, 20)))
    for i, t in enumerate("PRND"): mark((.010, .0110), (-.0700, .5665 + .0045 * i / 3 + .0010, .2950 + .0200 * i), -np.pi / 2, word(t, .010, .0110, (226, 228, 232) if t != "P" else (214, 34, 28)), "button")

    # ------------------------------------------------ steering wheel: marked buttons, stitching
    wl, wh = w.lo, w.hi; keys = ((np.abs((wl + wh)[:, 0] / 2) > .095) & (wl[:, 1] > -.05) & (wh[:, 1] < .03) & (wh[:, 2] < .0035) & (wl[:, 2] > -.026) & (np.bincount(w.k) > 150))[w.k]; paint(w, keys, "button"); print("   wheel keys", int(keys.sum())); q = w.v["p"][keys].astype(float) / 12000; q = q[q[:, 0, 0] < 0].reshape(-1, 3)
    up, dn = q[(q[:, 1] > -.006) & (q[:, 2] > .001)], q[(q[:, 1] < -.026) & (q[:, 2] > .001)]; print("   keys at", up.mean(0).round(4), dn.mean(0).round(4)); ink = (228, 230, 233)
    for side in (-1, 1):
        for g, words, gap in ((up, ("<", ">") if side < 0 else ("\u2212", "+"), .0068), (dn, ("MENU",) if side < 0 else ("TEL",), 0)):
            m0 = (g.max(0) + g.min(0)) / 2
            for j, t in enumerate(words): wide = .0070 if len(words) > 1 else .0150; K.show((wide, .0070), (m0[0] if side < 0 else -m0[0], 0, 0) + np.array([(j * 2 - 1) * gap if len(words) > 1 else 0, m0[1], .0040]), picture(int(wide * 9000), 63, COLOUR["button"], lambda d, u, t=t, wide=wide: d.text((wide * 4500 * u, 31 * u), t, fill=ink, font=font((52 if len(t) < 2 else 40) * u), anchor="mm")), PLASTIC, w)
    K.save()


if __name__ == "__main__": main()
