"""DELVE HUD: counters from the schedule, and the sketch as a minimap with the camera dot once we are inside."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "kit"))
import fonts  # noqa: E402
RD = HERE / "render_data"
sys.path.insert(0, str(RD))
import layout as L  # noqa: E402

S = json.loads((RD / "sched.json").read_text(encoding="utf-8"))
SM = json.loads((RD / "sketch_meta.json").read_text(encoding="utf-8"))
STONES = np.array(S["stones"])
IGN = np.array(S["ign"])
COIN_T = np.array(S["coin_t"])
CAM = S["cam"]
MW = 300
_sk = Image.open(RD / "sketch.png").convert("RGB")
MH = int(MW * _sk.size[1] / _sk.size[0])
MINI = _sk.resize((MW, MH), Image.LANCZOS)
PPC, MARG = SM["ppc"], SM["margin"]
PW, PH = SM["size"]
NAMES = {"stairs": "the way in", "entry": "entry hall", "trap": "TRAP!!", "hall": "pillar hall", "gate": "the gate",
         "lava": "LAVA (don't fall)", "door": "the door", "vault": "THE VAULT"}


def font(size, weight="SemiBold"):
    return fonts.font("ui", size, weight)


F_NUM, F_LAB, F_ROW, F_SMALL = font(54), font(17), font(22), font(15, "Regular")
F_INK = fonts.font("hand", 54)


def sstep(x, a, b):
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def room_at(f):
    x, y, z = CAM[min(f, len(CAM) - 1)]
    return L.room_of(int(np.floor(x)), int(np.floor(y)))


def draw(im, v, fps):
    t = v / fps
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    a_all = sstep(t, 0.7, 1.1)
    if a_all > 0:
        x0, y0 = 58, 50
        A = int(255 * a_all)
        n = int(np.searchsorted(STONES, t, side="right"))
        num = f"{n:,}"
        wn = d.textlength(num, font=F_NUM)
        tail = f"/ {len(STONES):,}"
        w = max(wn + 14 + d.textlength(tail, font=F_LAB), 250)
        d.rounded_rectangle((x0 - 20, y0 - 16, x0 + w + 22, y0 + 172), 16, fill=(10, 12, 16, int(118 * a_all)))
        d.text((x0, y0), "STONES", font=F_LAB, fill=(255, 255, 255, int(215 * a_all)))
        warm = sstep(t, S["dim"][0], S["dim"][1])
        col = tuple(int(255 + (c - 255) * warm) for c in (255, 190, 110))
        d.text((x0 - 2, y0 + 22), num, font=F_NUM, fill=col + (A,))
        d.text((x0 + wn + 12, y0 + 57), tail, font=F_LAB, fill=(255, 255, 255, int(150 * a_all)))
        lit = int(np.searchsorted(IGN, t - 0.2, side="right"))
        d.text((x0, y0 + 98), "TORCHES", font=F_LAB, fill=(255, 255, 255, int(150 * a_all)))
        d.text((x0 + 100, y0 + 93), f"{lit} / {len(IGN)}", font=F_ROW, fill=(255, 255, 255, A))
        gold = min(int(np.searchsorted(COIN_T, t, side="right")) * 20, S["coins"])
        d.text((x0, y0 + 132), "GOLD", font=F_LAB, fill=(255, 255, 255, int(150 * a_all)))
        d.text((x0 + 100, y0 + 127), f"{gold:,} coins", font=F_ROW, fill=(255, 255, 255, A))
    # minimap: the drawing itself, with the camera on it
    a_map = sstep(t, 10.9, 11.5)
    if a_map > 0:
        mx, my = im.size[0] - MW - 52, 46
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((mx - 6, my - 2, mx + MW + 6, my + MH + 14), 10, fill=(0, 0, 0, int(120 * a_map)))
        ov = Image.alpha_composite(ov, sh.filter(ImageFilter.GaussianBlur(8)))
        mini = MINI.copy().convert("RGBA")
        md = ImageDraw.Draw(mini)
        f = min(v, len(CAM) - 1)
        pts = []
        for g in range(max(0, f - 75), f + 1, 3):
            cx, cy, cz = CAM[g]
            pts.append(((cx + MARG) * PPC / PW * MW, (PH - (cy + MARG) * PPC) / PH * MH))
        if len(pts) > 1:
            md.line(pts, fill=(210, 40, 30, 200), width=3)
        px, py = pts[-1] if pts else (0, 0)
        md.ellipse((px - 7, py - 7, px + 7, py + 7), fill=(225, 45, 35, 255), outline=(255, 255, 255, 255), width=2)
        mini.putalpha(int(238 * a_map))
        ov.alpha_composite(mini, (mx, my))
        d = ImageDraw.Draw(ov)
        d.rounded_rectangle((mx, my, mx + MW, my + MH), 4, outline=(255, 255, 255, int(120 * a_map)), width=2)
        # room caption in the handwriting of the sketch
        r = room_at(v)
        if r:
            g = v
            while g > 0 and room_at(g - 1) == r:
                g -= 1
            dt = (v - g) / fps
            a_c = sstep(dt, 0.0, 0.25) * (1.0 - sstep(dt, 1.3, 1.8)) if r != "vault" else sstep(dt, 0.0, 0.25)
            if a_c > 0:
                txt = NAMES[r]
                tw = d.textlength(txt, font=F_INK)
                x, y = (im.size[0] - tw) / 2, im.size[1] - 150
                d.text((x + 2, y + 3), txt, font=F_INK, fill=(0, 0, 0, int(170 * a_c)))
                d.text((x, y), txt, font=F_INK, fill=(255, 244, 222, int(250 * a_c)))
    d.text((58, im.size[1] - 46), "1 SQUARE = 5 FT", font=F_SMALL, fill=(255, 255, 255, 170))
    right = f"ONE SKETCH · {S['parts']:,} PARTS"
    wr = d.textlength(right, font=F_SMALL)
    d.text((im.size[0] - 58 - wr, im.size[1] - 46), right, font=F_SMALL, fill=(255, 255, 255, 170))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
