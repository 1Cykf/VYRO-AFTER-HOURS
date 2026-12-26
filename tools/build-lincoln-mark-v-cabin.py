#!/usr/bin/env python3
"""Rebuild the driver's side of the Lincoln Continental Mark V's cabin after photographs of the 1977-79 car.

A two-spoke wheel with a drooping padded bar, wood inlay, the Lincoln star and its speed control switches; square silver
dials worked from the live canvas; the Roman-numeral clock; fuel and range windows, warning labels, a labelled radio and
climate panel, lighter walnut; and plain roof lining and pillars in place of torn white and black trim.

  python3 tools/build-lincoln-mark-v-cabin.py
"""
import numpy as np
from PIL import ImageFont

from cabin_kit import CLOTH, GLOSS, HIDE, METAL, PLASTIC, Cabin, box, font, lathe, picture, surface, turn
from cabin_parts import grain, spline, stitches, tube

SOURCE = "6bfcd77"
COLOUR = {"hide": (126, 88, 53), "tan": (141, 103, 61), "brown": (58, 38, 24), "button": (98, 68, 39), "chrome": (205, 207, 211), "gloss": (9, 9, 10), "dark": (17, 16, 16), "thread": (196, 158, 108), "liner": (116, 96, 68), "wood": (112, 62, 30), "silver": (178, 178, 174), "red": (150, 20, 18)}
FINISH = {"hide": HIDE, "tan": HIDE, "brown": HIDE, "button": HIDE, "chrome": METAL, "gloss": GLOSS, "dark": PLASTIC, "thread": PLASTIC, "liner": CLOTH, "wood": GLOSS, "silver": METAL, "red": GLOSS}
SCRIPT = ["/System/Library/Fonts/Supplemental/SnellRoundhand.ttc", "/System/Library/Fonts/Supplemental/Brush Script.ttf"]


def script(size):
    for f in SCRIPT:
        try: return ImageFont.truetype(f, int(size), index=1 if f.endswith("ttc") else 0)
        except OSError: pass
    return font(size)


def loft(X, mid, half, deep, z, k=33, power=3.2):
    """A padded bar along x: its middle line, half height, depth and front height at each place."""
    a = np.linspace(0, 2 * np.pi, k); c, s = np.cos(a), np.sin(a); e = 2 / power; u = np.abs(c) ** e * np.sign(c); v = np.abs(s) ** e * np.sign(s)
    p = np.stack([np.repeat(X[:, None], k, 1), mid[:, None] + half[:, None] * u, z[:, None] - deep[:, None] / 2 + deep[:, None] / 2 * v], -1)
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)); n[:, -1] = n[:, 0] = n[:, 0] + n[:, -1]; m = p - p[:, :-1].mean(1, keepdims=True); n *= np.sign((n * m).sum(-1, keepdims=True)); return surface(p, n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9))


def star(put, at, w, h, r):
    """The Lincoln star: an upright rounded frame crossed by a long four-pointed star."""
    a = np.linspace(0, 2 * np.pi, 49)[:-1]; e = .5; q = np.stack([w / 2 * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** e, h / 2 * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** e, 0 * a], 1) + at
    put(tube(np.r_[q, q[:1]], r, 9, caps=False), "chrome")
    for d in (np.array([0, h / 2, 0]), np.array([0, -h / 2, 0]), np.array([w / 2, 0, 0]), np.array([-w / 2, 0, 0])): put(tube([at, at + d * .5, at + d], [r * 1.5, r * .95, r * .45], 9), "chrome")


def main():
    K = Cabin("lincoln-continental-mark-v", SOURCE, COLOUR, FINISH); c, w = K.c, K.w; lo, hi = c.lo, c.hi; tone = c.base.max(1); count = np.bincount(c.k, minlength=len(lo))
    inside = lambda x0, x1, y0, y1, z0, z1: (lo[:, 0] > x0) & (hi[:, 0] < x1) & (lo[:, 1] > y0) & (hi[:, 1] < y1) & (lo[:, 2] > z0) & (hi[:, 2] < z1)
    def out(name, *b, more=True): m = inside(*b) & more; print("  ", name, int(m.sum())); c.keep &= ~m[c.k]

    # ------------------------------------------------ roof lining, pillars, seat buttons
    trim = c.m == PLASTIC; high = (hi[:, 1] > 1.09)[c.k] & (lo[:, 2] > -.95)[c.k] & (hi[:, 2] < 1.80)[c.k] & ~inside(-.16, .15, 1.13, 1.28, -.47, -.30)[c.k]
    bright = trim & (tone > 150) & (c.c[:, 1] > .85) & (c.c[:, 2] > -.96) & (c.c[:, 2] < 1.8) & (np.abs(c.c[:, 0]) < .87); K.give(bright, "liner"); K.give(trim & high & (tone >= 40) & (tone <= 150), "liner"); K.give(trim & high & (tone < 40), "brown"); print("   lining", int(bright.sum()), int((trim & high).sum()))
    K.give(((count == 42) & inside(-.6, .6, .690, .705, .1, .45))[c.k], "button")
    wide = c.v["p"].astype(float).mean(1) / 12000; K.add(turn(box(.150, .300, .100, .034, 6), (0, .860, 1.255), .3), "hide"); K.add(turn(box(.060, .012, .012, .004), (0, .965, 1.243), .3), "brown")

    # ------------------------------------------------ dash: walnut, silver panel
    out("old veneer", -.80, .80, .79, .96, -.4975, -.4965, more=count == 2); out("old sign", .39, .57, .88, .92, -.497, -.490, more=count == 2); out("old small dials", -.74, -.60, .80, .95, -.4965, -.485, more=count == 2); out("old clock", -.21, -.08, .80, .95, -.4965, -.485, more=count == 2); out("old stalks", -.58, -.22, .80, .88, -.35, -.30)
    out("old radio", -.065, .21, .80, .945, -.499, -.465)
    veneer = lambda a, b, seed: np.clip(grain(a, b, seed) * 255 * 1.55, 0, 255).astype(np.uint8)
    for x0, x1, seed in ((-.79, 0., 5), (0., .79, 6)): K.show((x1 - x0, .158), ((x0 + x1) / 2, .874, -.4970), veneer(1100, 220, seed))
    for z in (.452, .444): K.sew([(-.78, .9992 if z > .45 else .9945, -z), (.78, .9992 if z > .45 else .9945, -z)], (0, .9, .4))
    K.add(turn(box(.176, .060, .006, .002), (.478, .901, -.4945)), "chrome")
    def plaque(d, u): [d.line([(0, y * u), (760 * u, y * u)], fill=(186 + (y * 7) % 13,) * 3) for y in range(0, 230, 2)]; d.text((380 * u, 112 * u), "Continental", fill=(28, 26, 24), font=script(112 * u), anchor="mm")
    K.show((.170, .054), (.478, .901, -.4912), picture(760, 230, (188, 188, 184), plaque), METAL)

    # ------------------------------------------------ fuel, range, clock, warning labels, knobs
    ink, orange = (238, 233, 220), (236, 106, 40)
    def fuel(d, u):
        W, H = 424 * u, 196 * u; f = font(26 * u); d.text((W / 2, H * .90), "UNLEADED FUEL ONLY", fill=ink, font=font(17 * u), anchor="mm"); d.text((W / 2, H * .20), "FUEL", fill=ink, font=f, anchor="mm")
        d.line([(W * .10, H * .52), (W * .90, H * .52)], fill=ink, width=int(2 * u))
        for k in range(9): x = W * (.10 + .10 * k); d.line([(x, H * (.38 if k % 4 == 0 else .44)), (x, H * .52)], fill=ink, width=int((4 if k % 4 == 0 else 2) * u))
        for t, x in (("E", .10), ("½", .50), ("F", .90)): d.text((W * x, H * .68), t, fill=ink, font=f, anchor="mm")
        d.line([(W * .74, H * .30), (W * .74, H * .60)], fill=orange, width=int(7 * u))
    def reach(d, u):
        W, H = 424 * u, 196 * u; d.text((W / 2, H * .82), "MILES TO EMPTY", fill=ink, font=font(24 * u), anchor="mm"); d.rectangle([W * .24, H * .12, W * .76, H * .64], fill=(20, 8, 4), outline=(70, 66, 60), width=int(2 * u)); d.text((W / 2, H * .38), "214", fill=(255, 128, 44), font=font(82 * u), anchor="mm")
    for y, pic in ((.9075, fuel), (.8405, reach)): K.show((.106, .049), (-.674, y, -.4892), picture(424, 196, (12, 12, 13), pic))
    def clock(d, u):
        W, H = 440 * u, 506 * u; m = lambda a, b: (W / 2 + a * W, H / 2 + b * W); d.rectangle([W * .035, H * .03, W * .965, H * .97], outline=(120, 116, 106), width=int(3 * u)); f = font(33 * u)
        for k in range(60): a = np.radians(k * 6); s = max(abs(np.cos(a)), abs(np.sin(a))); p, q = .30 / s, (.27 if k % 5 == 0 else .285) / s; d.line([m(p * np.cos(a), p * np.sin(a)), m(q * np.cos(a), q * np.sin(a))], fill=(30, 30, 32), width=int((4 if k % 5 == 0 else 1.6) * u))
        for k, t in enumerate(("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")): a = np.radians(k * 30 - 90); g = .375 / max(abs(np.cos(a)), abs(np.sin(a))); d.text(m(g * np.cos(a), g * np.sin(a) * 1.08), t, fill=(22, 22, 24), font=f, anchor="mm")
        for a, l, b in ((305, .15, 13), (54, .235, 9)): t = np.radians(a - 90); e = np.array([np.cos(t), np.sin(t)]); n = np.array([-e[1], e[0]]) * b * u / W / 2; d.polygon([m(*(-e * .03)), m(*(e * l * .55 + n)), m(*(e * l)), m(*(e * l * .55 - n))], fill=(22, 40, 104))
        d.ellipse([*m(-.018, -.018), *m(.018, .018)], fill=(22, 40, 104)); d.text(m(0, .135), "Cartier", fill=(26, 26, 28), font=script(44 * u), anchor="mm")
    K.show((.106, .122), (-.146, .874, -.4892), picture(440, 506, (224, 223, 216), clock))
    rows = ("BELTS", "DOOR AJAR", "BRAKE", "WASHER", "TEMP", "ALT")
    def lamps(d, u):
        for i, t in enumerate(rows): y = (i + .5) * 80 * u; d.rectangle([8 * u, y - 34 * u, 180 * u, y + 34 * u], outline=(64, 62, 58), width=int(2 * u)); d.text((94 * u, y), t, fill=(212, 126, 74) if i in (0, 1, 2) else (196, 192, 180), font=font(25 * u), anchor="mm")
    K.add(turn(box(.048, .126, .006, .002), (-.408, .874, -.4945)), "chrome"); K.show((.044, .122), (-.408, .874, -.4912), picture(188, 480, (11, 11, 12), lamps))
    for y, word in ((.912, "LIGHTS"), (.850, "WIPE-WASH")):
        K.add(turn(lathe([(.0165, 0), (.0165, .002), (.0140, .003), (.0125, .003), (.0118, .016), (.0095, .0185), (0, .0190)], 40), (-.7600, y, -.4965)), "chrome"); K.text((.046, .0085), (-.7600, y - .024, -.4958), word, ink=ink, scale=.76)

    # ------------------------------------------------ radio and climate
    K.add(turn(box(.264, .130, .008, .003), (.070, .874, -.4935)), "chrome"); K.add(turn(box(.254, .120, .010, .002), (.070, .874, -.4925)), "gloss")
    def tuner(d, u):
        for k, t in enumerate(("55", "60", "70", "80", "100", "120", "140", "160")): d.text(((60 + k * 83) * u, 44 * u), t, fill=(132, 232, 200), font=font(32 * u), anchor="mm")
        for k, t in enumerate(("88", "92", "96", "100", "104", "108")): d.text(((60 + k * 116) * u, 112 * u), t, fill=(238, 190, 110), font=font(28 * u), anchor="mm")
        d.line([(20 * u, 78 * u), (680 * u, 78 * u)], fill=(120, 126, 122), width=int(2 * u)); d.line([(412 * u, 14 * u), (412 * u, 140 * u)], fill=(240, 72, 34), width=int(7 * u))
    K.show((.140, .030), (.070, .9135, -.4870), picture(700, 150, (7, 13, 13), tuner))
    for x, t in ((-.030, "VOL"), (.170, "TUNE")):
        K.add(turn(lathe([(.0165, 0), (.0165, .003), (.0148, .004), (.0142, .015), (.0118, .0175), (0, .0180)], 48), (x, .911, -.4875)), "chrome"); K.text((.024, .0075), (x, .8885, -.4870), t, ink=ink, scale=.78)
        for g in np.arange(0, 2 * np.pi, np.pi / 12): K.add(turn(box(.0011, .0011, .010, .0004, 2), (x + .0146 * np.cos(g), .911 + .0146 * np.sin(g), -.4785)), "dark")
    for k, t in enumerate(("AM", "1", "2", "3", "FM")): K.add(turn(box(.0235, .0115, .008, .0018, 3), (.014 + k * .028, .8860, -.4850)), "chrome"); K.text((.0170, .0070), (.014 + k * .028, .8860, -.4808), t, bg="silver", ink=(20, 20, 22), scale=.92)
    for k, t in enumerate(("TONE", "TAPE", "SPEAKERS")): x = .004 + k * .066; K.text((.050, .0075), (x, .8705, -.4870), t, ink=ink, scale=.80); K.add(turn(box(.046, .0022, .002, .0008, 2), (x, .8630, -.4865)), "silver"); K.add(turn(box(.0060, .0085, .007, .0015, 3), (x + (.006, -.012, .010)[k], .8630, -.4845)), "chrome")
    K.text((.236, .0110), (.070, .8475, -.4870), "OFF     LO A/C     A/C     VENT     HEAT     MIX     DEF", ink=ink, scale=.66); K.add(turn(box(.226, .0026, .002, .0008, 2), (.070, .8385, -.4865)), "silver"); K.add(turn(box(.0100, .0110, .010, .002, 3), (.018, .8385, -.4835)), "chrome")
    K.text((.236, .0100), (.070, .8265, -.4870), "65    70    75    80    85        FAN   LO   ·   ·   HI", ink=(228, 168, 96), scale=.66); K.add(turn(box(.226, .0022, .002, .0008, 2), (.070, .8185, -.4865)), "silver"); K.add(turn(box(.0060, .0085, .008, .0015, 3), (.004, .8185, -.4840)), "chrome")

    # ------------------------------------------------ column levers
    for path, r in ((spline([(-.368, .806, -.350), (-.300, .826, -.345), (-.236, .856, -.330)], 8), .0060), (spline([(-.448, .806, -.350), (-.510, .822, -.345), (-.560, .842, -.335)], 8), .0050)): K.add(tube(path, r, 14), "chrome")
    knob = turn(lathe([(0, -.020), (.0090, -.019), (.0115, -.012), (.0120, .008), (.0095, .017), (0, .020)], 32), (-.226, .861, -.327), 0, 1.15, 0); K.add(knob, "brown"); K.add(turn(lathe([(0, -.012), (.0070, -.010), (.0072, .010), (0, .013)], 24), (-.566, .8445, -.334), 0, -1.2), "chrome")

    # ------------------------------------------------ steering wheel, in its own plane
    w.keep[:] = False; put = lambda m, n, s=235: K.add(m, n, s, w); R = .1945; a = np.linspace(0, 2 * np.pi, 145); ring = lambda r, z: np.stack([r * np.cos(a), r * np.sin(a), 0 * a + z], 1)
    put(tube(ring(R, 0), .0122, 22, caps=False), "hide"); put(tube(ring(R, .0100), .0046, 12, caps=False), "wood"); put(tube(ring(R - .0052, .0098), .0012, 8, caps=False), "chrome"); put(tube(ring(R + .0052, .0098), .0012, 8, caps=False), "chrome")
    q = ring(R - .0119, -.0020); [put(stitches(q[j:j + 7], -q[j + 3] * [1, 1, 0] / (R - .0119), .0034, .0072), "thread") for j in range(0, 144, 6)]
    X = np.linspace(-.186, .186, 61); g = np.abs(X) / .186; mid = -.004 - .046 * g ** 1.7; half = .0440 - .0240 * g ** 1.15; deep = .040 - .016 * g; z = .0290 - .0230 * g ** 1.5
    put(loft(X, mid, half, deep, z), "hide")
    for scale, r in ((.90, .0016), (.76, .0011)):      # double chrome outline laid on the pad
        i = np.abs(X) < .170; e = lambda s: np.stack([X[i], mid[i] + s * half[i] * scale, z[i] - deep[i] / 2 + deep[i] / 2 * (1 - scale ** 3.2) ** (1 / 3.2) + .0004], 1); top, low = e(1), e(-1); put(tube(np.r_[top, low[::-1], top[:1]], r, 8, caps=False), "chrome")
    i = np.abs(X) < .163; v = np.linspace(-.66, .66, 7); p = np.stack([np.repeat(X[i][:, None], 7, 1), mid[i][:, None] + half[i][:, None] * v, z[i][:, None] - deep[i][:, None] / 2 + deep[i][:, None] / 2 * (1 - np.abs(v) ** 3.2) ** (1 / 3.2) + .0005], -1); n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)); n *= np.sign(n[..., 2:]); q, n = surface(p, n / np.linalg.norm(n, axis=-1, keepdims=True)); uv = np.stack([q[..., 0] / .326 + .5, .5 - q[..., 1] / .10], -1); K.panel((q, n, np.clip(uv, .01, .99)), K.sheet.put(veneer(900, 260, 8)), GLOSS, w)
    front = lambda x: np.interp(x, X, z) + .0008; middle = lambda x: np.interp(x, X, mid); put(turn(box(.0360, .0540, .0040, .0016, 3), (0, -.004, .0296)), "gloss"); star(put, np.array([0, -.004, .0322]), .0205, .0440, .0011)
    for s, words in ((-1, ("OFF", "ON")), (1, ("SET ACCEL", "COAST"))):
        for k, t in enumerate(words):
            x = s * .0915 + (k - .5) * .0400; yaw = s * np.arctan((front(.080) - front(.110)) / .030); put(turn(box(.0375, .0215, .0060, .0022, 4), (x, middle(x), front(x) + .0010), 0, yaw), "gloss"); K.text((.0340, .0125), (x, middle(x), front(x) + .0044), t, ink=ink, scale=.62 if len(t) < 6 else .50, to=w, y=yaw)
    put(turn(lathe([(.034, -.050), (.040, -.030), (.040, -.008), (.030, .002)], 48), (0, -.004, 0)), "brown")
    K.save(trim=True)


if __name__ == "__main__": main()
