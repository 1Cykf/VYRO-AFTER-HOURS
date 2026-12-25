#!/usr/bin/env python3
"""Rebuild the McLaren Elva's lamps, rear panel, pipes and badges, which were ragged scraps of colour.

After photographs of the car: the whole tail is a satin black panel with wide six-sided holes; slim smoked
lamps lie in it with fine lines of light, two bronze pipes stand out of it, and "McLaren" and "Elva" sit
between them in silver. In front the lamps are clear, with small round lenses, and a white strip below each
turns amber to signal. The light model takes its surfaces from the full one.

  python3 tools/finish-mclaren-elva.py models/mclaren-elva-lite.car models/mclaren-elva.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, TRIM_GREY, TRIM_BLACK = 28, 18, 19   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import BACK, CREAM, CHROME, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("gt", os.path.join(HERE, "finish-mclaren-gt.py")); gt = importlib.util.module_from_spec(spec); spec.loader.exec_module(gt); viper = gt.viper
# The maker's lettering, two thousand units wide, and the strokes of the model's name.
POINTS = """
-1000,-134 -998,-138 -914,-138 -830,-2 -823,-63 -814,9 -811,-66 -805,-137 -798,17 -787,18 -731,-137 -731,19 -728,-136 -727,17 -724,-54 -713,-56 -671,-85 -654,-5 -648,-62
-643,-61 -638,8 -635,-68 -632,-134 -618,18 -603,21 -556,20 -555,-133 -530,-71 -529,-52 -528,-91 -522,-33 -520,-109 -509,-18 -505,-123 -492,-9 -487,-130 -472,-6 -467,-133
-452,-3 -449,-67 -447,-77 -447,-58 -440,-90 -440,-46 -428,-40 -426,-97 -416,-40 -317,-39 -316,-2 -314,-133 -314,-96 -313,-36 -313,-6 -312,-99 -311,-130 -285,22 -284,-132
-208,23 -206,-87 -204,-93 -199,-95 -142,-131 -141,-96 -139,-129 -121,-97 -121,-85 -118,-75 -116,-113 -111,-66 -106,-32 -104,-124 -104,2 -100,-58 -92,-129 -85,-56 -74,-131
-62,-54 -44,-87 -43,-79 -41,-95 -35,-74 -33,-97 -28,-133 18,-33 19,-97 24,-54 25,-73 27,-95 31,-75 31,-51 31,-38 33,-88 34,-80 34,-45 44,2 46,-133 62,1 73,-130 80,-2
90,-126 95,-9 104,-116 108,-22 111,-104 114,-90 114,-38 115,-56 138,-128 138,-22 141,-131 142,-12 148,-5 155,-2 165,-1 216,-132 218,-130 219,-129 219,-45 226,-38 272,-36
272,-2 289,-75 290,-42 291,-94 294,-27 297,-109 303,-16 308,-120 316,-5 326,-128 331,0 344,-131 356,2 362,-132 370,-80 371,-89 371,-53 371,-41 375,-76 379,-58 382,-96
382,-34 434,2 437,-58 437,-34 445,-56 446,-38 449,-46 467,-79 476,2 493,-78 496,-2 506,-74 509,-7 512,-99 513,-131 517,-67 518,-13 524,-58 525,-23 527,-47 527,-34
548,-131 550,-2 600,31 627,-133 629,-50 629,38 630,44 631,47 632,-44 638,-41 658,45 660,56 661,-42 662,59 664,66 671,-45 674,-2 680,-49 687,-56 691,-66 692,-132 692,-75
696,50 702,70 706,79 707,-4 711,86 727,-7 733,52 745,82 747,-12 753,95 763,-24 765,52 771,-133 771,-42 773,-62 789,92 797,48 802,108 807,-76 808,-76 813,121 819,-60
822,37 829,-57 829,-43 833,97 837,-59 837,-27 838,22 842,-1 849,-37 852,116 859,-37 867,-37 867,95 868,133 874,-7 889,89 896,-4 896,27 900,76 901,119 904,48 905,61 916,-1
931,113 933,35 934,138 945,61 949,89 964,42 964,136 982,129 988,70 994,121 998,90 1000,107
"""
FACES = """
83,71,69 94,71,83 83,90,94 94,90,96 90,98,96 93,98,90 93,100,98 93,102,100 93,105,102 93,106,105 93,104,106 93,92,104 92,93,89 89,88,92 91,104,92 85,88,89 104,91,103
88,85,86 91,101,103 85,80,86 101,91,99 80,85,76 91,97,99 80,76,78 97,91,95 74,78,76 87,95,91 78,74,77 87,84,95 74,72,77 82,95,84 77,72,68 84,81,82 66,77,68 81,79,82
66,65,77 79,75,82 64,77,65 75,79,77 73,75,77 64,67,77 70,73,77 67,70,77 0,1,2 2,3,0 3,2,4 3,4,6 3,6,5 6,8,5 6,13,8 8,13,9 9,13,11 6,14,13 6,7,14 7,10,14 12,14,10 14,12,15
15,12,16 18,15,16 18,17,15 19,17,18 17,19,20 19,21,20 21,23,20 25,24,23 21,25,23 25,21,26 26,21,22 116,114,115 117,114,116 117,109,114 109,117,107 117,108,107 111,110,108
108,117,113 108,113,111 113,112,111 113,117,118 118,119,113 119,120,113 166,162,165 163,162,166 163,166,170 171,163,170 163,171,178 178,171,174 178,174,177 179,178,177
187,178,179 180,187,179 180,189,187 192,189,180 192,180,181 181,194,192 197,194,181 198,197,181 198,181,183 183,196,198 196,183,182 202,207,205 207,208,205 214,208,207
214,211,208 220,211,214 213,211,220 223,213,220 213,223,212 226,212,223 212,226,227 224,212,227 212,224,206 206,224,221 206,221,218 206,218,209 206,209,200 199,200,209
200,199,195 199,191,195 195,191,190 185,190,191 190,185,184 173,184,185 184,173,172 168,172,173 167,172,168 168,164,167 175,176,169 186,175,185 175,186,176 185,191,186
193,186,191 186,193,188 191,199,193 201,193,199 199,209,201 215,201,209 201,215,204 215,209,218 219,204,215 225,215,218 215,225,219 225,218,221 231,219,225 221,229,225
231,225,229 229,235,231 224,229,221 236,235,229 233,236,229 229,224,233 233,238,236 233,240,238 233,239,240 239,233,237 224,232,233 232,237,233 232,224,227 237,232,234
227,226,232 232,230,234 232,226,230 228,234,230 230,226,223 230,222,228 230,223,222 217,228,222 222,223,220 222,216,217 216,222,220 210,217,216 216,220,214 210,216,214
210,214,207 207,203,210 53,50,54 49,54,50 50,45,49 37,49,45 37,45,42 35,37,42 35,42,33 31,33,42 40,31,42 31,40,29 40,27,29 27,40,39 27,39,28 41,28,39 41,30,28 32,30,41
32,41,34 41,43,34 43,36,34 36,43,38 38,43,44 44,46,38 46,48,38 48,46,47 47,51,48 52,48,51 61,63,62 62,60,61 56,61,60 56,60,59 59,58,56 55,56,57 57,56,58 155,154,140
155,140,133 140,135,133 133,135,131 135,129,131 135,127,129 127,135,134 134,125,127 134,123,125 134,121,123 134,122,121 134,136,122 137,122,136 138,136,134 122,137,124
136,138,139 137,126,124 138,143,139 128,126,137 143,138,148 148,145,143 137,130,128 148,147,145 137,132,130 150,147,148 132,137,141 152,147,150 132,141,142 147,152,156
142,141,144 158,147,156 158,160,147 144,149,142 161,147,160 149,144,146 161,146,147 151,149,146 161,159,146 153,151,146 159,157,146 157,153,146
"""
ELVA = (((.96, .92), (.80, 1.0), (.55, .92), (.42, .74), (.52, .58), (.74, .54), (.44, .50), (.18, .32), (.12, .12), (.30, .0), (.60, .04), (.90, .20)),
        ((.90, .20), (1.22, .48), (1.46, .80), (1.44, .98), (1.32, .92), (1.20, .56), (1.16, .20), (1.26, .02), (1.44, .10), (1.62, .42), (1.70, .46), (1.70, .20), (1.78, .02), (1.96, .16), (2.10, .44), (2.24, .42)),
        ((2.82, .40), (2.62, .46), (2.42, .32), (2.36, .12), (2.48, .0), (2.68, .12), (2.84, .44), (2.78, .16), (2.88, .0), (3.10, .12)))


def lettering(e, at, cx, cy, wide, s, tag, tone):
    """The lettering as a thin raised piece."""
    p = np.array([a.split(",") for a in POINTS.split()], float) * wide / 2000; f = np.array([a.split(",") for a in FACES.split()], int)
    q = at(cx + s * p[:, 0], cy + p[:, 1])[f]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); back = n[:, 2] * s < 0; q[back] = q[back][:, ::-1]; n[back] *= -1
    e.shade(tone); e.solid((q, np.repeat((n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12))[:, None], 3, 1)), (0, 0, 0), np.eye(3), tag); e.shade(255)


def lenses(e, box, eyes):
    """Small round lenses in metal cups inside a dark headlamp."""
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b; kept = lambda key, make: gt.FIT.setdefault(key, None if lite else make())
    a = np.linspace(0, 2 * np.pi, many(8, 28), endpoint=False); face = viper.seen(e, box & e.of(HEADLAMP, GLOSS_BLACK), -1); e.recolour(box & e.of(HEADLAMP), GLOSS_BLACK, 235)
    for x, y, r0 in eyes:
        def out(): h = face(x + r0 * np.cos(a), y + r0 * np.sin(a))[:, 2]; return float(h[np.abs(h) < 8].min())
        d = kept(x, out); flat = lambda X, Y, up=0.: np.stack(np.broadcast_arrays(np.asarray(X, float), np.asarray(Y, float), d - np.asarray(up)), -1)
        shade(200); e.dome(x, y, r0 * .78, r0 * .78, flat, .0, r0 * .45, HEADLAMP, OUT); shade(235)
        c = np.append(a, a[0]); new.grid(np.stack([flat(x + s * r0 * np.cos(c), y + s * r0 * np.sin(c), h) for s, h in ((1.12, .001), (1.05, .0035), (.80, .0004))]), METAL, OUT)


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b
    corners = lambda sel: e.Q[sel].reshape(-1, 3); kept = lambda key, make: gt.FIT.setdefault(key, None if lite else make())

    mclaren = lambda *a: lettering(e, *a)

    def elva(at, cx, cy, tall, r, tag, tone):
        shade(tone)
        for line in ELVA:
            l = viper.soft(line, many(12, 60), 3); new.rod(at(cx + (l[:, 0] - 1.6) * tall, cy + (l[:, 1] - .5) * tall), r, tag, BACK, many(3, 6), (1,), flat=.6)
        shade(255)

    # ------------------------------------------------ the black panel and its holes
    area = e.box(-1, .87, .555, .825, 1.85, 2.32); web = area & e.of(TRIM_BLACK); hole = area & e.of(MATTE_BLACK); tree = cKDTree(np.c_[e.X[web | hole], e.y[web | hole]])
    def panel():                                                                          # two fits, for the outer corners turn away fast
        near, far = gt.skin(corners(web & (e.X < .66)), 1, 4), gt.skin(corners(web & (e.X > .50)), 1, 4)
        def put(x, y, up=0.): a, b = near(x, y, up), far(x, y, up); w = np.clip((np.abs(a[..., :1]) - .52) / .12, 0, 1); return a * (1 - w) + b * w
        return put
    at = kept("panel", panel); e.recolour(web | hole, MATTE_BLACK, 26); e.recolour(e.of(TRIM_BLACK) & e.box(-1, .87, .50, .556, 1.85, 2.32), GLOSS_BLACK, 200)
    e.recolour(e.of(GLOSS_BLACK) & e.box(-1, .115, .635, .75, 2.2, 2.30), MATTE_BLACK, 26)
    lens = lambda x: np.stack([np.interp(x, LENS[:, 0], LENS[:, i]) for i in (1, 2)])
    PX, PY, PR = .2245, .6830, .0440
    if not lite:
        body = viper.seen(e, e.of(0) & e.box(-1, .95, .50, .90, 1.70, 2.35), 1)
        def fits(x, y):
            x = np.abs(x); lo, hi = lens(x)
            return (tree.query(np.c_[x, y])[0] < .011) & (np.hypot(x - PX, y - PY) > PR + .004) & ~((x < .30) & (y > .783)) & ~((x > .79) & (y < .735)) & ~((np.abs(paint := body.z(np.stack([x, y], -1))) < 8) & (paint > at(x, y)[..., 2] - .02)) & ~((x > .385) & (x < .842) & (y > lo - .008) & (y < hi + .008)) & (y > .562)
        wide = 1.75; shade(75); viper.comb(new, lambda x, y: at(x * wide, y, .0048), lambda x, y: fits(x * wide, y), 0., .87 / wide, .556, .825, .0205, .0019, METAL, BACK, 4)

    # ------------------------------------------------ tail lamps
    lamp = e.box(.38, .86, .725, .775, 1.80, 2.23) & e.of(TAIL, 9); spread = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12; q = np.einsum("kc,fcd->fkd", spread, e.Q[lamp]).reshape(-1, 3)
    b = np.arange(.42, .826, .02); k = kept("lamp", lambda: np.polyfit(b, [q[np.abs(np.abs(q[:, 0]) - i) < .012, 2].max() for i in b], 4)); e.drop |= lamp
    on = lambda x, y, up=0.: np.stack(np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.polyval(k, np.abs(x)) + np.asarray(up)), -1)
    u = np.linspace(.392, .8345, many(14, 70)); lo, hi = lens(u); shade(150); new.grid(on(u[:, None], lo[:, None] - .003 + (hi - lo + .006)[:, None] * np.linspace(0, 1, 5), np.array([-.012, -.006, -.005, -.006, -.012])), GLOSS_BLACK, BACK)
    v = np.array([0, .12, .35, .65, .88, 1]); up = np.array([-.006, -.0008, .0014, .0014, -.0008, -.006])
    for x0, x1, a0, a1, tag, tone in ((.418, .8180, .57, .84, TAIL, 205), (.430, .6180, .14, .43, STOP, 235), (.6205, .8080, .14, .43, CREAM, 70)):
        u = np.linspace(x0, x1, max(4, int(many(14, 70) * (x1 - x0) / .44))); lo, hi = lens(u); y = lo[:, None] + (hi - lo)[:, None] * (a0 + (a1 - a0) * v); end = np.where((u == u[0]) | (u == u[-1]), -.003, 0)[:, None]; shade(tone); new.grid(on(u[:, None], y, up + end), tag, BACK)
    high = e.box(-1, .125, .862, .892, 1.75, 1.80); e.recolour(high & e.of(TAIL, 9, GLOSS_BLACK), STOP, 235); e.recolour(e.of(TAIL, 9) & (e.z > 0) & ((e.y < .55) | (e.X > .86)), RED_LENS, 215)

    # ------------------------------------------------ pipes and badges
    r = np.linspace(0, 2 * np.pi, many(17, 65)); e.drop |= (np.hypot(e.X - PX, e.y - PY) < .049) & (e.z > 1.90) & e.of(METAL); z = float(kept("pipe", lambda: at(PX, PY)[2]))
    tube = lambda rz, tag, tone: (shade(tone), new.grid(np.stack([np.stack([PX + a * np.cos(r), PY + a * np.sin(r), np.full(len(r), z + d)], -1) for a, d in rz]), tag, BACK))
    tube([(PR + .010, .0030), (PR + .009, .0065), (PR, .0075)], GLOSS_BLACK, 200); tube([(PR, .0040), (PR, .0420), (PR - .0010, .0450)], METAL, 150); tube([(PR - .0010, .0450), (PR - .0045, .0450), (PR - .0055, .0420)], METAL, 215)
    tube([(PR - .0055, .0420), (PR - .0070, .010), (PR - .0080, -.045)], METAL, 60); tube([(PR - .0080, -.045), (.001, -.045)], MATTE_BLACK, 15)
    mclaren(lambda x, y: at(x, y, .0088), 0., .7300, .185, 1, METAL, 255); elva(lambda x, y: at(x, y, .0088), 0., .6570, .034, .0014, METAL, 255)
    ink = e.box(-1, .15, .37, .51, 2.0, 2.40) & e.of(MATTE_BLACK, GLOSS_BLACK); plate = e.box(-1, .16, .36, .52, 2.0, 2.40) & e.of(CREAM)
    if plate.any(): board = kept("board", lambda: gt.skin(corners(plate), 1, 1)); e.recolour(ink & (np.abs(e.z - board(e.X, e.y)[..., 2]) < .004), CREAM, 255); elva(lambda x, y: board(x, y, .0016), 0., .4350, .062, .0026, GLOSS_BLACK, 255)

    e.recolour(e.of(METAL, CHROME) & e.box(-1, .64, .20, .53, 1.40, 2.15), METAL, 40)     # what shows through under the plate

    # ------------------------------------------------ headlamps and the strips below them
    lenses(e, e.box(.58, .84, .55, .67, -1.95, -1.58), ((.7900, .6230, .0150), (.7445, .6170, .0150), (.7060, .6125, .0105), (.6780, .6055, .0100), (.6500, .5985, .0088), (.6225, .5895, .0075)))
    e.recolour(e.box(.57, .81, .385, .465, -2.12, -1.75) & e.of(HEADLAMP), CREAM, 255)

    # ------------------------------------------------ radiator meshes and the nose badge
    net = e.box(.41, .76, .175, .315, -1.96, -1.66) & e.of(TRIM_GREY, TRIM_BLACK); near = cKDTree(np.c_[e.X[net], e.y[net]])
    if not lite: mesh = gt.skin(corners(net), -1, 2); shade(110); viper.comb(new, lambda x, y: mesh(x, y, .004), lambda x, y: near.query(np.c_[np.abs(x), y])[0] < .006, .41, .76, .18, .31, .0140, .0009, METAL, OUT, 3)
    e.recolour((e.z < -1.6) & e.of(TRIM_GREY, TRIM_BLACK) & (e.y < .34), MATTE_BLACK, 30); e.recolour(net | (e.box(.41, .76, .175, .315, -1.96, -1.66) & e.of(MATTE_BLACK)), MATTE_BLACK, 30)
    e.recolour(e.box(.38, .78, .13, .315, -2.0, -1.60) & e.of(CHROME, METAL), MATTE_BLACK, 40)
    badge = e.box(-1, .057, .496, .510, -2.24, -2.19) & e.of(GLOSS_BLACK, MATTE_BLACK); nose = kept("nose", lambda: gt.skin(corners(badge), -1, 2)); mclaren(lambda x, y: nose(x, y, .0012), 0., .5022, .092, -1, METAL, 255)


LENS = np.array([(.392, .7490, .7520), (.41, .7455, .7555), (.45, .7415, .7590), (.50, .7380, .7630), (.55, .7355, .7665), (.60, .7340, .7690), (.65, .7330, .7705), (.70, .7335, .7700), (.75, .7345, .7680), (.78, .7360, .7655), (.80, .7385, .7625), (.82, .7430, .7575), (.8345, .7490, .7520)])


if __name__ == "__main__":
    for name in sorted(names, key=lambda n: "-lite" in n): finish(name, build, 99)
