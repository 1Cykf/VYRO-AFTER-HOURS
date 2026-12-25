#!/usr/bin/env python3
"""Rebuild the Ferrari Daytona SP3's lamps, which were wide panels that glowed all the time.

After photographs of the car: at the back a strip of black glass under the tail that lights as one thin
red line, with the brake lamps and indicators dark in it until they are used; at the front blackened
lamps under a painted lid, and one slim white strip along the foot of the black lip. Ferrari does not say
which part flashes: the outer cells behind and the front strip are an assumption. The nose has a real
honeycomb, the horses and the pipes are metal, and the plate is the black one of the show car.
The light model is made from the full one.

  python3 tools/finish-daytona.py models/ferrari-daytona-sp3-lite.car models/ferrari-daytona-sp3.car
"""
import importlib.util
import os
import sys

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, median_filter
from scipy.spatial import Delaunay

names, sys.argv = sys.argv[1:], sys.argv[:1]
STOP, TRIM_GREY = 28, 18   # STOP: a red lens that only the brakes light
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from car_ends import AMBER, BACK, CHROME, CREAM, GLOSS_BLACK, HEADLAMP, MATTE_BLACK, METAL, OUT, RED_LENS, TAIL, finish  # noqa: E402

spec = importlib.util.spec_from_file_location("viper", os.path.join(HERE, "finish-viper.py")); viper = importlib.util.module_from_spec(spec); spec.loader.exec_module(viper)

HORSE = """
16,499 29,492 39,481 50,471 64,467 78,462 90,453 104,447 119,447 134,446 134,443 120,436 113,429 125,421 139,414 152,407 166,403 170,395 156,394 141,396 126,400 112,402
120,390 132,381 143,371 156,365 171,363 168,356 153,357 139,361 137,353 148,343 153,333 138,337 125,345 111,345 117,334 130,328 141,319 152,309 161,297 150,297 136,302
122,308 113,300 123,290 135,283 144,270 153,258 154,251 142,259 128,264 115,270 107,262 117,253 127,242 139,234 143,222 131,226 117,224 109,211 119,204 133,200 134,192
120,195 110,188 123,185 125,176 111,172 97,176 84,175 91,166 104,160 118,154 128,144 117,142 103,148 88,149 89,141 99,134 99,120 91,116 76,118 63,124 52,121 48,106 49,91
54,77 61,64 68,51 75,38 83,25 92,14 103,3 116,-5 128,-14 139,-23 151,-33 162,-43 172,-54 182,-65 189,-78 197,-91 203,-104 209,-118 217,-130 231,-129 245,-124 258,-116
270,-108 280,-97 289,-84 295,-71 298,-56 300,-41 300,-26 300,-11 297,3 294,18 291,33 287,47 285,62 284,77 284,92 286,107 290,121 297,134 306,146 317,155 316,147 309,134
304,120 299,106 300,91 314,93 325,103 336,114 343,127 352,131 348,119 340,106 332,94 324,82 318,68 319,53 328,44 340,51 350,59 349,45 341,32 339,17 339,2 340,-13 342,-27
345,-42 347,-57 346,-72 341,-85 337,-100 330,-113 320,-124 308,-133 296,-142 283,-148 278,-160 283,-174 283,-189 276,-192 273,-178 264,-166 257,-163 259,-176 262,-191
260,-206 256,-220 251,-234 242,-246 232,-256 223,-268 223,-261 231,-248 236,-234 242,-221 244,-206 239,-193 231,-198 223,-198 224,-183 223,-168 212,-167 207,-181 202,-195
195,-209 188,-221 178,-233 168,-244 157,-254 145,-263 133,-271 120,-279 111,-290 106,-304 107,-319 109,-334 115,-348 122,-360 117,-374 106,-383 92,-389 80,-398 70,-409
59,-419 48,-429 38,-440 30,-452 21,-464 10,-473 11,-488 -1,-495 -16,-498 -31,-499 -45,-495 -48,-486 -33,-484 -31,-472 -24,-460 -13,-452 -5,-439 6,-428 18,-420 32,-413
45,-416 57,-407 68,-396 69,-383 67,-376 76,-364 75,-349 69,-335 61,-323 53,-310 48,-296 44,-281 39,-267 37,-253 37,-238 37,-223 43,-215 45,-230 53,-231 56,-217 50,-205
46,-193 50,-178 59,-166 65,-153 69,-138 66,-126 56,-137 51,-151 44,-164 37,-177 30,-190 27,-205 23,-219 22,-234 22,-249 23,-264 28,-278 32,-292 38,-306 38,-320 32,-333
17,-332 2,-330 -12,-326 -26,-324 -41,-321 -56,-318 -71,-317 -86,-317 -100,-318 -115,-320 -130,-317 -143,-324 -156,-331 -170,-333 -184,-327 -197,-320 -195,-310 -180,-308
-167,-302 -154,-296 -139,-295 -124,-294 -109,-293 -94,-295 -79,-297 -70,-307 -55,-309 -40,-310 -25,-308 -16,-298 -2,-295 10,-286 9,-271 3,-258 -6,-246 -11,-232 -19,-219
-25,-206 -31,-192 -34,-177 -36,-162 -37,-148 -38,-133 -26,-131 -13,-139 -1,-148 9,-158 21,-163 20,-150 10,-138 -3,-131 -15,-122 -26,-113 -38,-103 -49,-94 -61,-85 -73,-76
-83,-65 -94,-55 -105,-44 -115,-33 -123,-21 -131,-8 -139,4 -151,14 -165,19 -178,26 -188,37 -200,46 -202,59 -206,70 -219,77 -233,80 -247,77 -262,76 -265,63 -263,48 -260,33
-258,18 -257,4 -250,-9 -248,-24 -242,-37 -230,-46 -220,-56 -218,-71 -219,-86 -227,-97 -234,-89 -243,-81 -253,-76 -260,-63 -267,-49 -274,-36 -278,-22 -282,-7 -285,7
-279,17 -273,30 -275,45 -286,53 -294,64 -295,79 -295,94 -288,106 -276,113 -270,124 -255,125 -240,124 -226,121 -212,116 -198,110 -195,120 -206,130 -217,141 -221,153
-208,152 -210,164 -222,160 -235,164 -247,172 -259,164 -266,151 -276,140 -286,129 -295,117 -303,105 -311,92 -313,77 -316,64 -311,50 -317,37 -330,29 -345,25 -350,33 -343,42
-347,56 -341,69 -335,83 -330,96 -325,110 -317,123 -310,136 -303,149 -293,154 -282,157 -275,169 -276,183 -276,194 -268,207 -260,219 -248,222 -239,212 -231,222 -218,218
-206,208 -195,199 -182,191 -171,181 -158,174 -146,169 -135,179 -122,186 -109,194 -96,200 -85,211 -76,223 -67,234 -57,245 -45,255 -36,267 -30,280 -22,293 -17,307 -12,320
-5,332 -13,343 -27,343 -41,346 -56,349 -70,351 -85,353 -100,350 -114,349 -113,355 -105,362 -118,364 -133,364 -137,374 -124,377 -123,390 -127,401 -116,409 -101,411 -87,416
-73,421 -60,428 -46,435 -34,443 -27,454 -37,462 -44,472 -31,479 -17,474 -3,469 10,471 14,484
"""   # outline of the prancing horse on the car's own shield, in thousandths of its height


def plane(q, way):
    """z = a x + b y + c through the outer face of some points."""
    m = np.c_[q[:, :2], np.ones(len(q))]; w = np.ones(len(q))
    for _ in range(10): k = np.linalg.lstsq(m * w[:, None], q[:, 2] * w, rcond=None)[0]; o = (q[:, 2] - m @ k) * way; w = np.where(o < -.0015, .05, 1.)
    return k


def horse(e, cx, cy, tall, z, way, tag, tone, deep=.003):
    """The prancing horse as a flat raised piece, z(x, y) being what it stands on."""
    o = np.array([p.split(",") for p in HORSE.split()], float) / 1000; o = o[::4] if e.lite else o
    t = Delaunay(o).simplices; t = t[inside(o[t].mean(1), o)]; right = np.sign(way[2])
    put = lambda q, up: np.stack([cx + right * q[:, 0] * tall, cy + q[:, 1] * tall, z(cx + right * q[:, 0] * tall, cy + q[:, 1] * tall) + right * up], -1)
    q = put(o, deep)[t]; f = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); back = f[:, 2] * right < 0; q[back] = q[back][:, ::-1]; f[back] *= -1
    e.shade(tone); e.solid((q, np.repeat((f / np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-12))[:, None], 3, 1)), (0, 0, 0), np.eye(3), tag)
    l = np.vstack([o, o[:1]]); d = np.roll(l, -1, 0) - np.roll(l, 1, 0); side = np.c_[d[:, 1], -d[:, 0], np.zeros(len(l))] * [right, 1, 1]
    area = np.sum(o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1]); e.shade(int(tone * .6)); e.new.grid(np.stack([put(l, deep), put(l, -.002)]), tag, np.broadcast_to(side * np.sign(area), (2, len(l), 3)), (1,)); e.shade(255)


def inside(p, line):
    a, b = line, np.roll(line, -1, 0); hit = np.zeros(len(p), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 != y1: hit ^= ((y0 > p[:, 1]) != (y1 > p[:, 1])) & (p[:, 0] < (x1 - x0) * (p[:, 1] - y0) / (y1 - y0) + x0)
    return hit


def comb(new, put, inside, x0, x1, y0, y1, pitch, r, tag, way, sides=4):
    """Honeycomb wires wherever inside(x, y) holds, right across the car."""
    a = np.linspace(0, 2 * np.pi, 6, endpoint=False) + np.pi / 6
    for row, y in enumerate(np.arange(y0, y1 + pitch, pitch * .866)):
        for x in np.arange(x0 + (row % 2) * pitch / 2, x1 + pitch, pitch):
            l = np.c_[x + pitch / np.sqrt(3) * np.cos(a), y + pitch / np.sqrt(3) * np.sin(a)]
            if inside(l[:, 0], l[:, 1]).all(): new.rod(put(l[:, 0], l[:, 1]), r, tag, way, sides, (1,), closed=True)


def build(e):
    new, lite, shade = e.new, e.lite, e.shade; many = lambda a, b: a if lite else b

    def bed(put, corners):
        """A flat bed just clear of everything inside the corners, facing the way they do."""
        c = np.array(corners, float); u, v = np.meshgrid(np.linspace(0, 1, 13), np.linspace(0, 1, 7)); A, B, C, D = c
        q = (A * ((1 - u) * (1 - v))[..., None] + B * (u * (1 - v))[..., None] + C * (u * v)[..., None] + D * ((1 - u) * v)[..., None]).reshape(-1, 2); z = put(q[:, 0], q[:, 1]); way = np.sign(put(q[:1, 0], q[:1, 1], 1.)[0, 2] - z[0, 2])
        m = np.c_[q - q.mean(0), np.ones(len(q))]; w = np.ones(len(q))
        for _ in range(8): k = np.linalg.lstsq(m * w[:, None], z[:, 2] * w, rcond=None)[0]; o = (z[:, 2] - m @ k) * way; w = 1 / (1 + (o / .003) ** 2)
        lift = np.percentile((z[:, 2] - m @ k) * way, 97); o = q.mean(0)
        def on(x, y, up=0.): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return np.stack([x, y, (x - o[0]) * k[0] + (y - o[1]) * k[1] + k[2] + way * (lift + np.asarray(up))], -1)
        return on

    def clear(put, line, up, reach=4):
        """A path that rides over the steps under it."""
        p = put(*line.T); way = np.sign(put(*line[:1].T, 1.)[0, 2] - p[0, 2]); z = p[:, 2] * way; z = np.max([np.roll(np.pad(z, reach, mode="edge"), j)[reach:-reach] for j in range(-reach, reach + 1)], 0)
        for _ in range(reach * 3): z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4
        p[:, 2] = (z + up) * way; return p

    def block(put, corners, tag, way, frame=.0022, up=.0016, high=.0035, ribs=0, edge=GLOSS_BLACK, light=255):
        """A lens with a bevelled face in a dark frame, with fine ribs across it."""
        put = bed(put, corners); c = np.array(corners, float); m = c.mean(0); wide = m + (c - m) * (1 + frame * 2 / np.maximum(np.ptp(c, 0), 1e-6))
        shade(120); viper.pad(new, put, wide, edge, way, .0004, .0010, 4, .06); shade(light); viper.pad(new, put, c, tag, way, up, high, 5, .16)
        if not lite:
            for u in np.linspace(.08, .92, ribs) if ribs else (): a, b = c[0] + (c[1] - c[0]) * u, c[3] + (c[2] - c[3]) * u; l = a + (b - a) * np.linspace(.12, .88, 4)[:, None]; new.rod(put(l[:, 0], l[:, 1], up + high + .0001), .0005, edge if tag != STOP else RED_LENS, way, 4)

    # ------------------------------------------------ tail lamps
    strip = e.box(-1, .93, .780, .838, 1.90, 2.30) & e.of(TAIL, GLOSS_BLACK); put = viper.seen(e, strip, 1)
    e.recolour(e.box(-1, .95, .750, .838, 1.65, 2.30) & e.of(TAIL), GLOSS_BLACK, 200)
    e.recolour(e.of(TAIL) & (e.z > 1.9) & (e.y < .45), RED_LENS, 190)                       # reflectors
    e.recolour(e.of(TAIL) & (e.z < 1.9) & (e.y > .84), STOP, 220)                                        # the high brake lamp on the engine lid
    shade(255)
    l = np.c_[np.linspace(0, .502, many(4, 14)), np.full(many(4, 14), .8215)]; new.rod(clear(put, l, .0012, many(1, 2)), .0024, TAIL, BACK, many(4, 8))
    l = viper.soft([(.534, .8205), (.62, .8190), (.70, .8165), (.78, .8125), (.84, .8070), (.876, .8005)], many(9, 44)); new.rod(clear(put, l, .0012, many(1, 3)), .0024, TAIL, BACK, many(4, 8))
    hi = lambda x: np.interp(x, [.53, .60, .70, .80, .86, .90], [.8105, .8085, .8040, .7980, .7920, .7850]); lo = lambda x: np.interp(x, [.53, .60, .70, .80, .86, .90], [.8010, .7985, .7935, .7880, .7830, .7795])
    for tag, cuts, light in ((STOP, np.linspace(.538, .702, 6), 255), (CREAM, np.linspace(.712, .872, 6), 55)):
        for a, b in zip(cuts[:-1] + .0016, cuts[1:] - .0016): block(put, [(a, hi(a)), (b, hi(b)), (b, lo(b)), (a, lo(a))], tag, BACK, frame=.0008, high=.0028, light=light)

    # ------------------------------------------------ headlamps
    lamp = e.box(.70, .93, .52, .60, -1.95, -1.55); face = viper.seen(e, lamp & e.of(HEADLAMP, GLOSS_BLACK, MATTE_BLACK), -1)
    e.recolour(lamp & e.of(HEADLAMP) & (e.X > .77), GLOSS_BLACK, 170); e.recolour(lamp & e.of(HEADLAMP), HEADLAMP, 60)
    for a, b in ((.866, .890), (.837, .861), (.808, .832)):
        block(face, [(a, .5605), (b, .5615), (b, .5440), (a, .5430)], HEADLAMP, OUT, frame=.0016, high=.0030, edge=METAL, light=60)

    # ------------------------------------------------ the strip along the lip
    band = e.box(.50, .92, .39, .49, -2.30, -1.75) & e.of(HEADLAMP); foot = viper.seen(e, band, -1); e.recolour(band, GLOSS_BLACK, 215)
    l = viper.soft([(.549, .4120), (.60, .4140), (.70, .4215), (.75, .4285), (.80, .4375), (.84, .4490), (.879, .4650)], many(12, 60))
    thin = np.interp(l[:, 0], [.549, .60, .879], [.0022, .0042, .0046])
    def lay(s, up):                                                                       # follow the panel by a smooth curve: its edge is ragged
        z = foot(l[:, 0], l[:, 1] + s * .4 * thin)[:, 2]; ok = z < -1.7; fit = np.polyfit(l[ok, 0] - .7, z[ok], 5); off = z[ok] - np.polyval(fit, l[ok, 0] - .7)
        return np.c_[l[:, 0], l[:, 1] + s * thin, np.polyval(fit, l[:, 0] - .7) - max(0, -np.percentile(off, 4)) - up]
    rows = [lay(s, u) for s, u in ((1, .0014), (.7, .0032), (-.7, .0032), (-1, .0014))]
    shade(255); new.grid(np.stack(rows), CREAM, OUT)

    # ------------------------------------------------ honeycomb in the nose
    edge = np.array([(0, .388), (.54, .386), (.565, .375), (.622, .237), (.600, .207), (.45, .182), (0, .177)])
    def within(x, y, line=edge):
        x, y = np.abs(np.asarray(x)), np.asarray(y); a, b = line, np.roll(line, -1, 0); hit = np.zeros(x.shape, bool)
        for (x0, y0), (x1, y1) in zip(a, b):
            if y0 != y1: hit ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
        return hit
    mesh = e.of(MATTE_BLACK, TRIM_GREY, 14) & (e.z < -1.6) & within(e.X, e.y); nose = (e.X < .036) & (e.y > .255) & (e.y < .35)
    if not lite:
        gx, gy = np.linspace(-.64, .64, 97), np.linspace(.168, .396, 25); X, Y = np.meshgrid(gx, gy, indexing="ij")   # the old mesh is full of holes: lay a smooth skin over it
        Z = viper.seen(e, mesh & ~nose, -1).z(np.stack([X, Y], -1)); ok = (Z < -1.6) & within(X, Y); near = distance_transform_edt(~ok, return_distances=False, return_indices=True)
        Z = gaussian_filter(median_filter(Z[tuple(near)], 7, mode="nearest"), 1.6, mode="nearest"); skin = RegularGridInterpolator((gx, gy), Z, bounds_error=False, fill_value=None)
        net = lambda x, y, up=0.: np.stack(np.broadcast_arrays(x, y, skin(np.stack([np.asarray(x, float), np.asarray(y, float)], -1)) - up), -1)
        wide = edge * 1.; wide[:, 0] *= 1.02; wide[:, 1] = .28 + (wide[:, 1] - .28) * 1.05
        fits = lambda x, y: within(x, y, wide) & ~((np.abs(x) < .033) & (y > .263) & (y < .345))
        shade(215); comb(new, lambda x, y: net(x, y, .015), fits, -.62, .62, .175, .39, .0200, .0011, METAL, OUT, 4)
    e.recolour(mesh & ~nose, MATTE_BLACK, 70)
    old = (e.of(GLOSS_BLACK) | e.of(TRIM_GREY)) & nose & (e.z < -2.18); q = e.Q[old & e.of(GLOSS_BLACK)].reshape(-1, 3); e.drop |= old
    k = plane(q, -1); horse(e, 0., .306, .072, lambda x, y: k[0] * x + k[1] * y + k[2], OUT, METAL, 200)

    e.recolour(e.of(TRIM_GREY) & (e.box(-1, .27, .49, .61, 1.9, 2.4) | e.box(.82, .93, .16, .47, -2.3, -1.2) | e.box(-1, .66, .15, .392, -2.4, -1.5)), MATTE_BLACK, 90)   # speckles in the dark vents

    # ------------------------------------------------ horse, pipes and plate behind
    old = e.of(GLOSS_BLACK) & e.box(-1, .036, .690, .792, 2.225, 2.31); k2 = plane(e.Q[old].reshape(-1, 3), 1); e.drop |= old
    horse(e, 0., .742, .092, lambda x, y: k2[0] * x + k2[1] * y + k2[2], BACK, CHROME, 255)
    e.recolour(e.of(GLOSS_BLACK) & e.box(.028, .228, .505, .622, 2.24, 2.36), METAL, 130)
    s = e.box(-1, .155, .31, .47, 1.9, 2.5) & e.of(CREAM)
    q = e.Q[s].reshape(-1, 3); m = np.linalg.lstsq(np.c_[q[:, 1] - .39, np.ones(len(q))], q[:, 2], rcond=None)[0]
    e.drop |= e.box(-1, .152, .314, .468, q[:, 2].min() - .004, q[:, 2].max() + .006) & ~e.of(14)
    shade(255); e.plate(.39, m[1], m[0], 0., .150, .074, "DAYTONA SP3", BACK, tag=GLOSS_BLACK, ink=CREAM, frame=METAL, size=(.0155, .026, .0068)); shade(255)


if __name__ == "__main__":
    for name in names: finish(name, build, 99)
