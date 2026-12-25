#!/usr/bin/env python3
"""Finish the Lamborghini Urus SE's cabin with the tools that dressed the German cars'.

The converter had put one leather over everything, metal included, left the white paper behind the Lamborghini script,
and nothing on the lower of the two screens. The pieces come from this repository's history.

  python3 tools/dress-urus-cabin.py
"""
import importlib.util
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("dress", os.path.join(HERE, "dress-german-cabins.py")); dress = importlib.util.module_from_spec(spec); spec.loader.exec_module(dress)
box, HIDE, PLASTIC, GLOSS, METAL, CLOTH, CARBON, MAP, SATIN, PIANO = dress.box, dress.HIDE, dress.PLASTIC, dress.GLOSS, dress.METAL, dress.CLOTH, dress.CARBON, dress.MAP, dress.SATIN, dress.PIANO
ORANGE, GLOW, TAN = (216, 92, 22), (255, 122, 40), (112, 56, 30)
SCRIPT = (1214, 4, 1528, 46)


def prepare(v, T, sheet):
    """Take the paper from behind the badges, write the script again, calm the speaker mesh, and let the map fill its screen."""
    part = sheet[0:276, 1013:1532]; part[(part.min(2) > 236) | (np.ptp(part.astype(int), 2) < 8) & (part.min(2) > 205) & (np.mgrid[0:276, 0:519][1] > 290) & (np.mgrid[0:276, 0:519][0] > 105)] = (24, 24, 26)
    x0, y0, x1, y1 = SCRIPT; k = 4; pic = Image.new("RGB", ((x1 - x0) * k, (y1 - y0) * k), (24, 24, 26)); font = ImageFont.truetype("/System/Library/Fonts/Supplemental/SnellRoundhand.ttc", 40 * k, index=1)
    a, b, c, d = font.getbbox("Lamborghini"); word = Image.new("L", (c - a, d - b), 0); ImageDraw.Draw(word).text((-a, -b), "Lamborghini", 255, font); word = word.resize((pic.width - 10 * k, pic.height - 4 * k), Image.LANCZOS); pic.paste((222, 224, 228), (5 * k, 2 * k), word)
    sheet[y0:y1, x0:x1] = np.asarray(pic.transpose(Image.FLIP_TOP_BOTTOM).resize((x1 - x0, y1 - y0), Image.LANCZOS))
    sheet[0:136, 1531:1665] = np.round(sheet[0:136, 1531:1665] * .24)
    v = v.copy(); i = np.unique(T[v["m"][T[:, 0]] == MAP]); p = v["p"][i].astype(float); c = (p.min(0) + p.max(0)) / 2; v["p"][i] = np.round(c + (p - c) * 1.05 + np.array([0, .28, .96]) * .0008 * 12000)
    return v, T


dress.CARS["lamborghini-urus-se"] = dict(thread=ORANGE, glow=GLOW, prepare=prepare, line=False, climate=(box(x=(-.13, .13), y=(.72, .90), z=(-.62, -.40)), (700, 500, 768, 368)), cabin=[
    (126, 14, (HIDE,), box(), SATIN, METAL), (4, 9, (HIDE,), box(), PIANO, GLOSS),
    (2, 4, (GLOSS,), box(x=(-.76, .76), y=(1.02, 1.21), z=(-.70, -.32)), PIANO, CARBON), (2, 4, (GLOSS,), box(x=(.70, .87), y=(1.0, 1.32), z=(-.72, 1.25), wide=True), PIANO, CARBON),
    (50, 5, (CLOTH,), box(x=(.18, .60), wide=True), TAN, CLOTH)], wheel=[(126, 14, (HIDE,), box(), SATIN, METAL)])

if __name__ == "__main__": dress.main("lamborghini-urus-se")
