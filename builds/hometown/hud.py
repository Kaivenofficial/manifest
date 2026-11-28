"""HOMETOWN HUD: counters read from the schedule and the data, plus the OpenStreetMap credit."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "kit"))
import fonts  # noqa: E402
RD = HERE / "render_data"
meta = json.loads((RD / "meta_a.json").read_text(encoding="utf-8"))
sched = json.loads((RD / "sched.json").read_text(encoding="utf-8"))
LAND = np.array(sched["land"])
NB = int(sched["buildings"])
BURN0, BURN = sched["burn"]
TB0, TB1 = sched["tb"]
TW0, TWD = sched["tw"]


def font(size, weight="SemiBold"):
    return fonts.font("ui", size, weight)


F_NUM = font(54)
F_LAB = font(17)
F_ROW = font(22)
F_SMALL = font(15, "Regular")


def sstep(x, a, b):
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def draw(im, v, fps):
    t = v / fps
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    a_all = sstep(t, 1.0, 1.5)
    if a_all > 0:
        x0, y0 = 58, 50
        n = int(np.searchsorted(LAND, t, side="right"))
        night = sstep(t, TW0, TW0 + TWD)
        acc = (255, 214, 150)
        col = tuple(int(255 + (acc[i] - 255) * night) for i in range(3))
        A = int(255 * a_all)
        num = f"{n:,}"
        wn = d.textlength(num, font=F_NUM)
        tail = f"/ {NB:,}"
        w = max(wn + 14 + d.textlength(tail, font=F_LAB), 250)
        d.rounded_rectangle((x0 - 20, y0 - 16, x0 + w + 22, y0 + 172), 16, fill=(10, 12, 16, int(118 * a_all)))
        d.text((x0, y0), "BUILDINGS", font=F_LAB, fill=(255, 255, 255, int(215 * a_all)))
        d.text((x0 - 2, y0 + 22), num, font=F_NUM, fill=col + (A,))
        d.text((x0 + wn + 12, y0 + 57), tail, font=F_LAB, fill=(255, 255, 255, int(150 * a_all)))
        km = meta["streets_km"] * sstep(t, BURN0, BURN0 + BURN)
        d.text((x0, y0 + 98), "STREETS", font=F_LAB, fill=(255, 255, 255, int(150 * a_all)))
        d.text((x0 + 100, y0 + 93), f"{km:,.0f} km", font=F_ROW, fill=(255, 255, 255, A))
        tr = int(meta["trees"] * sstep(t, TB1 - 2.1, TB1))
        d.text((x0, y0 + 132), "TREES", font=F_LAB, fill=(255, 255, 255, int(150 * a_all)))
        d.text((x0 + 100, y0 + 127), f"{tr:,}", font=F_ROW, fill=(255, 255, 255, A))
    credit = "MAP DATA © OPENSTREETMAP CONTRIBUTORS"
    d.text((58, im.size[1] - 46), credit, font=F_SMALL, fill=(255, 255, 255, 170))
    right = "NEW YORK · 1 : 5,000"
    wr = d.textlength(right, font=F_SMALL)
    d.text((im.size[0] - 58 - wr, im.size[1] - 46), right, font=F_SMALL, fill=(255, 255, 255, int(170 * a_all)))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
