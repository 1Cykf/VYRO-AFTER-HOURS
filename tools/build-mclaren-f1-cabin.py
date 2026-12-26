#!/usr/bin/env python3
"""Improve the McLaren F1 LM's cabin: models/mclaren-f1-lm-cockpit.bin and .webp.

After photographs of the F1 LM: papaya leather on the middle seat, grey suede round the vents and at the foot of the
steering wheel, cross stitching inside the rim, the rev counter in the middle with the speedometer on its right and three
small gauges on its left, printed warning lamps, trip displays and switches, and real screws where the source had pale squares.

  python3 tools/build-mclaren-f1-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, DIALS, GLOSS, HIDE, METAL, PLASTIC, Cabin, box, disc, font, lathe, picture, plate, turn

SOURCE = "6bfcd77"
COLOUR = {"papaya": (150, 84, 8), "suede": (66, 66, 69), "foot": (112, 112, 114), "thread": (150, 134, 84), "alloy": (112, 115, 120), "bolt": (46, 47, 50), "button": (24, 24, 26), "gloss": (9, 9, 11), "dark": (16, 16, 18), "void": (6, 6, 7), "red": (140, 14, 12), "lcd": (52, 60, 30)}
FINISH = {"papaya": HIDE, "suede": CLOTH, "foot": CLOTH, "thread": PLASTIC, "alloy": METAL, "bolt": METAL, "button": PLASTIC, "gloss": GLOSS, "dark": PLASTIC, "void": PLASTIC, "red": PLASTIC, "lcd": GLOSS}
EYE = np.array([0, .829, .114])


def main():
    K = Cabin("mclaren-f1-lm", SOURCE, COLOUR, FINISH); c, w = K.c, K.w; lo, hi = c.lo, c.hi; count = np.bincount(c.k); tone = c.base
    def paint(p, s, name): p.v["uv"][s] = np.round(K.sheet.uv(K.tile[name], .5, .5) * 8192); p.v["m"][s] = FINISH[name]
    near = lambda p, t, far=14: (np.abs(p.base - t) < far).all(1); piece = lambda i: c.k == i

    # ------------------------------------------------ leather, suede, the shade band
    seat = near(c, (254, 198, 39)); paint(c, seat, "papaya"); band = near(c, (175, 133, 42), 6) & (c.m == 92); paint(c, band, "dark"); buckle = near(c, (255, 1, 0)) & (np.abs(c.c[:, 0]) < .12) & (c.c[:, 1] < .36); paint(c, buckle, "red"); print("   seat", int(seat.sum()), "band", int(band.sum()), "buckle", int(buckle.sum()))
    pods = np.isin(c.k, np.where((count > 100) & (np.abs((lo + hi)[:, 0] / 2) > .20) & (np.abs((lo + hi)[:, 0] / 2) < .42) & (lo[:, 1] > .57) & (hi[:, 1] < .73) & (hi[:, 2] < -.60))[0]) & (c.m == HIDE) & (tone.max(1) < 50) & (tone.min(1) > 44); paint(c, pods, "suede"); print("   suede", int(pods.sum()))

    # ------------------------------------------------ small flat squares: screws and labels
    lay = lambda mesh, at, R: (mesh[0] @ R.T + at, mesh[1] @ R.T); screw = lathe([(1.0, 0), (1.0, .35), (.80, .60), (.46, .62), (.42, .30)], 20)
    small = np.where((count == 2) & (np.bincount(c.k, c.m) / np.maximum(count, 1) == HIDE))[0]; gone, n = [], 0
    for i in small:
        t = tone[piece(i)][0]; size = np.sort(hi[i] - lo[i])[::-1]
        if np.ptp(t) < 5 and 149 < t[0] < 162 and size[0] < .030 and lo[i][2] > -.95 and size[0] < 1.7 * size[1]: at, R, a, b = K.flat(i, EYE); r = max(a, b) * .44; c.keep &= ~piece(i); K.add(lay((screw[0] * [r, r, r], screw[1]), at, R), "bolt"); gone.append(i); n += 1
    print("   screws", n); small = np.setdiff1d(small, gone)
    label = lambda where, words, ink=(226, 228, 230): K.label(small, np.array(where), words, EYE, ink)
    for x, t, ink in ((-.092, "OIL", 0), (-.081, "BATT", 0), (-.069, "DOOR", 0), (-.0575, "BEAM", 1), (.0575, "IND", 1), (.069, "FUEL", 0), (.081, "BRAKE", 0), (.092, "BELT", 0)): label((x, .700, -.787), t, ((230, 74, 60), (92, 200, 120))[ink])
    for at, t in (((.056, .6175, -.782), "SHIFT"), ((.057, .600, -.781), "ABS"), ((-.2395, .6255, -.638), "PANEL"), ((-.2325, .6465, -.6375), "REAR FOG"), ((.232, .639, -.6365), "HAZARD"), ((.439, .5195, -.6835), "TEMP"), ((.479, .520, -.669), "AIR FLOW"), ((.4925, .531, -.6685), "OFF"), ((.5015, .531, -.665), "ON"), ((.512, .518, -.656), "A/C"), ((.5305, .518, -.6515), "HRW"), ((.547, .518, -.6455), "HFS"), ((.550, .5415, -.6515), "LOCK"), ((.471, .5415, -.678), "FAN")): label(at, t)

    # ------------------------------------------------ gauges: rev counter in the middle, speedometer right, three small ones left
    old = np.isin(c.k, np.where((np.bincount(c.k, c.m == DIALS) > 0) | ((lo[:, 2] > -.806) & (hi[:, 2] < -.784) & (tone_of(c) < 37) & (count < 50) & (count > 5) & (lo[:, 0] > -.16) & (hi[:, 0] < .15) & (lo[:, 1] > .61) & (hi[:, 1] < .676) & (np.bincount(c.k, c.m) / np.maximum(count, 1) == HIDE)))[0]); print("   old dials and needles", int(old.sum())); c.keep &= ~old
    W, r0, off, tilt = 921.6, 158, 192, .08
    for x, h, z, r, u0 in ((0, .6610, -.7900, .0560, W - off), (.1160, .6430, -.7880, .0480, off)):
        at = np.array([x, h, z]); q, m, uv = disc(at, r, r, tilt); K.panel((q, m, np.clip(np.stack([(u0 + (uv[..., 0] - .5) * 2.06 * r0) / W, 1 - (196 + (uv[..., 1] - .5) * 2.06 * r0) / 384], -1), .002, .998)), None, DIALS); K.add(turn(lathe([(r * 1.045, -.004), (r * 1.045, .0034), (r * 1.015, .0044), (r * .975, .0030), (r * .965, .0004)], 88), at, -tilt), "bolt")
    def three(d, u):
        """Fuel, oil and water gauges on one face."""
        for x, y, r, name, marks, a in ((200, 104, 88, "FUEL", ("E", "\u00bd", "F"), .62), (108, 268, 88, "OIL \u00b0C", ("50", "100", "150"), .48), (292, 268, 88, "WATER \u00b0C", ("40", "85", "130"), .46)):
            at = lambda f, k: (x + r * k * -np.cos(np.pi * (f * 1.30 - .15)), y - r * k * np.sin(np.pi * (f * 1.30 - .15))); d.ellipse([(x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u], fill=(15, 15, 17), outline=(74, 76, 80), width=int(2.4 * u))
            for i in range(13): p, q = at(i / 12, .90), at(i / 12, .74 if i % 6 == 0 else .82); d.line([p[0] * u, p[1] * u, q[0] * u, q[1] * u], fill=(228, 230, 232), width=int((3.4 if i % 6 == 0 else 1.8) * u))
            for i, t in enumerate(marks): p = at(i / 2, .53); d.text((p[0] * u, p[1] * u), t, fill=(228, 230, 232), font=font(17 * u), anchor="mm")
            d.text((x * u, (y + r * .62) * u), name, fill=(170, 173, 178), font=font(14 * u), anchor="mm"); p, q = at(a, .80), at(a, -.14); d.line([p[0] * u, p[1] * u, q[0] * u, q[1] * u], fill=(255, 138, 31), width=int(4.6 * u)); d.ellipse([(x - 9) * u, (y - 9) * u, (x + 9) * u, (y + 9) * u], fill=(44, 45, 48))
    at = np.array([-.1160, .6430, -.7880]); q, m, uv = disc(at, .0480, .0480, tilt); K.panel((q, m, uv), K.sheet.put(picture(400, 400, (9, 9, 11), three)[::2, ::2]), GLOSS); K.add(turn(lathe([(.0502, -.004), (.0502, .0034), (.0487, .0044), (.0468, .0030), (.0463, .0004)], 88), at, -tilt), "bolt")
    for x, t in ((-.1290, "02481.0"), (.1290, "TRIP 126.4")): K.text((.0630, .0185), (x, .5750, -.7905), t, "lcd", (196, 214, 120), .62)

    # ------------------------------------------------ air vents closed behind, chassis plate on the console
    for s in (-1, 1): q, m, uv = disc((s * .349, .676, -.690), .0470, .0470, 0.); K.add((q, m), "void", 120)
    for i in np.where((count == 6) & (np.abs((lo + hi) / 2 - [.2885, .361, -.651]).max(1) < .004))[0]: at, R, a, b = K.flat(i, EYE); q, m, uv = plate(a * .97, b * .94); K.panel(lay((q, m), at + R[:, 2] * .0009, R) + (uv,), K.sheet.put(picture(400, 200, (150, 152, 156), lambda d, u: (d.rectangle([8 * u, 8 * u, 392 * u, 192 * u], outline=(40, 40, 42), width=3 * u), d.text((200 * u, 58 * u), "McLaren F1 LM", fill=(18, 18, 20), font=font(44 * u), anchor="mm"), d.text((200 * u, 112 * u), "6.1 LITRE  V12  680 PS", fill=(18, 18, 20), font=font(24 * u), anchor="mm"), d.text((200 * u, 152 * u), "WOKING  ENGLAND", fill=(18, 18, 20), font=font(24 * u), anchor="mm")))[::2, ::2]), METAL)

    # ------------------------------------------------ steering wheel: suede foot, cross stitching, dark screws
    wl, wh, many = w.lo, w.hi, np.bincount(w.k); rim = np.argmax(np.where(wh[:, 0] - wl[:, 0] > .35, many, 0)); mid = w.v["p"].astype(float).mean(1) / 12000; turn_ = np.arctan2(mid[:, 1], mid[:, 0]); foot = (w.k == rim) & (np.abs(turn_ + np.pi / 2) < .60); paint(w, foot, "foot")
    strip = np.isin(w.k, np.where((many > 20) & (many < 90) & (wl[:, 2] > -.0065) & (wh[:, 2] < .0065) & (wh[:, 0] - wl[:, 0] > .09))[0]); w.keep &= ~strip; heads = near(w, (151, 151, 151), 5); paint(w, heads, "button"); print("   wheel: foot", int(foot.sum()), "old stitching", int(strip.sum()), "screws", int(heads.sum()))
    for a, b in ((22, 158), (200, 250), (290, 340)):
        for f in (.62, .98):   # two rows, crossed by the threads between them
            g = np.radians(np.linspace(a, b, 60)); r = .1615 - .0212 * np.cos(f); path = np.stack([r * np.cos(g), r * np.sin(g), np.full(60, .0212 * np.sin(f))], -1)
            for j in range(0, 58, 6): e = g[j + 3]; K.sew(path[j:j + 7], np.array([-np.cos(e) * np.cos(f), -np.sin(e) * np.cos(f), np.sin(f)]), to=w)
    K.save()


def tone_of(p): n = np.maximum(np.bincount(p.k), 1); return np.bincount(p.k, p.base.max(1)) / n


if __name__ == "__main__": main()
