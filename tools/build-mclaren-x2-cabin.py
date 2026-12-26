#!/usr/bin/env python3
"""Improve the McLaren X2's cabin: models/mclaren-x2-cockpit.bin and .webp.

A Formula One steering wheel built in the round (carbon face, shift lights, named buttons, three rotary switches, stitched
suede grips, paddles) in place of a flat blurred picture, two proper switch panels, and mirrors in the car's own orange.

  python3 tools/build-mclaren-x2-cabin.py
"""
import numpy as np

from cabin_kit import CLOTH, GLOSS, METAL, PLASTIC, Cabin, box, disc, font, lathe, picture, plate, stitches, surface, sweep, turn
from cabin_parts import spline

SOURCE = "6bfcd77"
COLOUR = {"carbon": (20, 21, 23), "gloss": (9, 9, 11), "dark": (15, 15, 17), "suede": (30, 30, 32), "thread": (216, 84, 10), "orange": (216, 84, 10), "papaya": (226, 92, 10), "alloy": (120, 123, 127), "steel": (74, 76, 80),
          "green": (16, 112, 44), "red": (160, 18, 16), "blue": (22, 66, 168), "yellow": (190, 140, 14), "white": (176, 178, 182), "purple": (92, 34, 130), "lamp1": (10, 74, 28), "lamp2": (96, 12, 10), "lamp3": (14, 34, 104)}
FINISH = {k: GLOSS if k in ("gloss", "carbon", "papaya", "lamp1", "lamp2", "lamp3") else METAL if k in ("alloy", "steel") else CLOTH if k in ("suede", "thread") else PLASTIC for k in COLOUR}
WHITE = (226, 228, 231)


def main():
    K = Cabin("mclaren-x2", SOURCE, COLOUR, FINISH); c, w = K.c, K.w; many = np.bincount(c.k); mid = (c.lo + c.hi) / 2
    def cap(at, r, name, words, ink=WHITE, high=.0065, to=None, place=lambda m: m):
        """A push button: dark collar, coloured cap and its name on top."""
        put = lambda m, n: K.add(place(turn(m, at)), n, 240, to); put(lathe([(r * 1.28, -.001), (r * 1.28, .0022), (r * 1.20, .0032), (r * 1.04, .0032), (r * 1.02, .001)], 40), "gloss"); put(lathe([(r, .0005), (r, high - .0014), (r * .92, high - .0003), (r * .86, high)], 40), name)
        q, n, uv = disc((0, 0, high), r * .87, r * .87); size = 44 if len(words) < 2 else 34 if len(words) == 2 else 27 if len(words) == 3 else 22 if len(words) == 4 else 18
        K.panel(place(turn((q, n), at)) + (uv,), K.sheet.put(picture(84, 84, COLOUR[name], lambda d, u: d.text((42 * u, 43 * u), words, fill=ink, font=font(size * 1.12 * u), anchor="mm"))), PLASTIC, to)

    # ------------------------------------------------ steering wheel
    w.keep[:] = False; half = [(0, .078), (.050, .078), (.094, .071), (.111, .052), (.106, .016), (.109, -.028), (.099, -.060), (.062, -.080), (0, -.085)]
    rim = spline([(x, y, 0) for x, y in half + [(-x, y) for x, y in half[-2:0:-1]]], 9, closed=True)[:, :2]; rim = np.vstack([rim, rim[:1]]) if np.linalg.norm(rim[0] - rim[-1]) > 1e-6 else rim
    d = np.gradient(rim, axis=0); d[0] = d[-1] = rim[1] - rim[-2]; out = np.stack([d[:, 1], -d[:, 0]], 1); out /= np.linalg.norm(out, axis=1)[:, None]; out *= np.sign((out * rim).sum()); FRONT = .020
    a = np.linspace(0, np.pi / 2, 7); rows = [(0, -.016, 0)] + [(.0060 * (1 - np.cos(t)), FRONT - .0060 + .0060 * np.sin(t), t) for t in a]
    q = np.array([np.c_[rim - out * i, np.full(len(rim), z)] for i, z, _ in rows]); n = np.array([np.c_[out * np.cos(t), np.full(len(rim), np.sin(t))] for *_, t in rows]); K.add(surface(q, n), "carbon", 235, w)
    q = np.array([np.c_[rim * s, np.full(len(rim), -.016)] for s in (1, 0)]); K.add(surface(q, np.zeros_like(q) + [0, 0, -1.]), "carbon", 150, w)
    knobs = ((0, -.018, .0165, "STRAT", "orange"), (-.047, -.047, .0125, "TYRE", "yellow"), (.047, -.047, .0125, "DIFF", "blue")); W, H = 1320, 990; SX, SY = .220, .165
    def face(d, u):
        P = lambda x, y: ((x / SX + .5) * W * u, (.5 - (y + .0035) / SY) * H * u); s = 8 * u
        for i in range(0, int(W * u / s) + 1):      # twill weave
            for j in range(0, int(H * u / s) + 1):
                if (i + j) % 4 < 2: d.rectangle([i * s, j * s, (i + 1) * s, (j + 1) * s], fill=(28, 29, 32))
        text = lambda x, y, t, z, ink=WHITE: d.text(P(x, y), t, fill=ink, font=font(z * u * .75), anchor="mm"); line = lambda *p, ink=(216, 84, 10), k=5: d.line([P(*e) for e in p], fill=ink, width=int(k * u), joint="curve")
        d.rounded_rectangle([*P(-.062, .0725), *P(.062, .0595)], 40 * u, fill=(6, 6, 8)); text(0, .0465, "McLaren", 92); x, y = P(.0265, .0520); d.polygon([(x, y), (x + 50 * u, y - 20 * u), (x + 36 * u, y + 2 * u), (x + 14 * u, y + 10 * u)], fill=(216, 84, 10))
        for k in (-1, 1): line((k * .034, .037), (k * .040, .010), (k * .026, -.004)); line((k * .070, -.030), (k * .068, -.052), (k * .050, -.069))
        for x, y, r, t, ink in knobs:
            text(x, y + r + .0135, t, 40 if r < .015 else 48); m = 12 if r > .015 else 8
            for k in range(m): g = np.pi / 2 - (k - (m - 1) / 2) * 2 * np.pi / (m + 3); text(x + (r + .0062) * np.cos(g), y + (r + .0062) * np.sin(g), str(k + 1), 30, (170, 172, 176))
        text(0, -.071, "X2", 88, (216, 84, 10))
    g = np.linspace(0, 1, 5)[:, None, None]; q = np.concatenate([g * (rim - out * .0060)[None], np.full((5, len(rim), 1), FRONT)], -1); m = surface(q, np.zeros_like(q) + [0, 0, 1.]); m = m if np.cross(m[0][-1, 1] - m[0][-1, 0], m[0][-1, 2] - m[0][-1, 0])[2] > 0 else (m[0][:, ::-1], m[1][:, ::-1])
    K.panel(m + (np.stack([m[0][..., 0] / SX + .5, .5 - (m[0][..., 1] + .0035) / SY], -1),), K.sheet.put(picture(W, H, COLOUR["carbon"], face, 2)), GLOSS, w)
    for k in range(15): K.add(turn(lathe([(.0031, -.001), (.0031, .0010), (.0020, .0022), (0, .0025)], 20), ((k - 7) * .0078, .0660, FRONT)), "lamp%d" % (k // 5 + 1), 255, w)
    for x, y, t, name in ((-.0890, .0520, "N", "green"), (-.0640, .0370, "DRS", "blue"), (-.0880, .0250, "BOOST", "orange"), (-.0590, .0110, "PIT", "yellow"), (-.0860, -.0040, "-", "white"), (-.0860, -.0330, "MARK", "purple"),
                          (.0890, .0520, "TALK", "white"), (.0640, .0370, "OT", "red"), (.0880, .0250, "DRINK", "blue"), (.0590, .0110, "OK", "green"), (.0860, -.0040, "+", "white"), (.0860, -.0330, "BAL", "yellow")): cap((x, y, FRONT), .0082, name, t, (24, 24, 26) if name in ("white", "yellow") else WHITE, to=w)
    for x, y, r, t, ring in knobs:
        at = (x, y, FRONT); put = lambda m, n, s=235: K.add(turn(m, at), n, s, w); put(lathe([(r * 1.02, -.001), (r * 1.02, .0030), (r * .98, .0036), (r * .90, .0036)], 56), ring); put(lathe([(r * .90, .001), (r * .86, .0125), (r * .80, .0140), (r * .30, .0144), (0, .0144)], 56), "dark")
        for g in np.arange(0, 2 * np.pi, np.pi / 12): put(turn(box(.0016, .0016, .0090, .0005, 2), (r * .885 * np.cos(g), r * .885 * np.sin(g), .0072)), "gloss")
        put(turn(box(r * .13, r * .66, .0012, .0004, 2), (0, r * .42, .0146)), "white", 255)
    for s in (-1, 1):      # grips, stitching, paddles
        way = spline([(s * x, y, z) for x, y, z in ((.094, .060, .002), (.118, .069, .003), (.1375, .056, .006), (.1440, .020, .009), (.1435, -.020, .008), (.1355, -.050, .005), (.116, -.063, .001), (.093, -.055, -.002))], 9); t = np.linspace(-1, 1, len(way)); thick = .0148 - .0030 * np.abs(t) ** 3 + .0010 * np.cos(t * 9)
        mesh, side, up = sweep(way, thick, thick * .98, (0, 0, 1)); K.add(mesh, "suede", 235, w); inner = side * -np.sign((side * way * [1, 0, 0]).sum(1))[:, None]; line = way + (inner * .72 + up * .72) * thick[:, None]; K.add(stitches(line[5:-5], np.abs(up).mean(0) * [0, 0, 1], .0032, .0060), "thread", 255, w)
        K.add(turn(box(.050, .066, .0040, .0018), (s * .112, .012, -.036), 0, s * .10), "carbon", 230, w); K.add(turn(box(.040, .014, .020, .003), (s * .080, .012, -.026)), "dark", 170, w); K.text((.018, .012), (s * .122, .030, -.0326), "+" if s > 0 else "-", "carbon", to=w, y=s * .10)
    K.add(turn(lathe([(.030, -.016), (.030, -.030), (.026, -.032), (.026, -.050), (.031, -.052), (.031, -.062), (.020, -.066), (.018, -.150)], 48), (0, .002, 0)), "steel", 190, w); K.add(turn(lathe([(.0315, -.053), (.0325, -.055), (.0325, -.059), (.0315, -.061)], 48), (0, .002, 0)), "orange", 235, w)

    # ------------------------------------------------ switch panels beside the driver's knees
    gone = (many == 120) | (many == 2) & (np.abs(mid[:, 0]) > .15) & (np.abs(mid[:, 0]) < .21) & (mid[:, 1] > .61) & (mid[:, 1] < .632) & (mid[:, 2] < -.42) & (mid[:, 2] > -.56); gone &= (np.abs(mid[:, 0]) < .25) & (mid[:, 1] > .6); gone |= (many == 1200) & (mid[:, 1] > .60) & (mid[:, 1] < .68) & (np.abs(mid[:, 0]) > .15) & (np.abs(mid[:, 0]) < .25); print("   old knobs and labels", int(gone.sum())); c.keep &= ~gone[c.k]
    for s, names in ((-1, (("BOOST", "orange"), ("MAP", "blue"), ("DIFF", "yellow"))), (1, (("IGN", "red"), ("START", "green"), ("PIT", "white")))):
        at, yaw = np.array([s * .168, .598, -.478]), -s * 1.26; place = lambda m, at=at, yaw=yaw: turn(m, at, -.45, yaw); toggles = ("PUMP", "FAN", "ERS") if s < 0 else ("RAIN", "DATA", "FIRE")
        def plan(d, u, names=names, toggles=toggles):
            d.rounded_rectangle([8 * u, 8 * u, 702 * u, 352 * u], 26 * u, outline=(96, 98, 102), width=3 * u); d.line([(40 * u, 182 * u), (670 * u, 182 * u)], fill=(216, 84, 10), width=3 * u)
            for k in range(3): x = (150 + k * 205) * u; d.text((x, 154 * u), toggles[k], fill=WHITE, font=font(34 * u), anchor="mm"); d.text((x, 324 * u), names[k][0], fill=WHITE, font=font(34 * u), anchor="mm")
        K.add(place(box(.150, .080, .0150, .0050)), "gloss", 225); q, n, uv = plate(.142, .072); K.panel(place(turn((q, n), (0, 0, .0080))) + (uv,), K.sheet.put(picture(710, 360, COLOUR["carbon"], plan)), GLOSS)
        for k, (t, name) in enumerate(names):
            x = (150 + k * 205 - 355) / 5000; cap((x, -.0125, .0080), .0088, name, "", place=place); put = lambda m, n: K.add(place(m), n)
            put(turn(lathe([(.0068, 0), (.0068, .0030), (.0050, .0040), (.0044, .0040)], 6), (x, .0190, .0080)), "steel"); put(turn(turn(lathe([(.0018, 0), (.0022, .012), (.0032, .018), (.0026, .0205), (0, .0210)], 24), x=.42 if k != 1 else -.42), (x, .0190, .0100)), "alloy")
            for e in (-1, 1): put(turn(box(.0022, .018, .012, .0008, 2), (x + e * .0125, .0190, .0130)), "dark")
        for x in (-.066, .066):
            for y in (-.031, .031): K.add(place(turn(lathe([(.0024, 0), (.0022, .0012), (0, .0014)], 12), (x, y, .0080))), "steel")

    # ------------------------------------------------ mirrors in the car's colour, softer belts
    K.give(np.isin(c.k, np.where((many == 1200) & (np.abs(mid[:, 0]) > .30) & (mid[:, 1] > .68))[0]), "papaya")
    K.save()


if __name__ == "__main__": main()
