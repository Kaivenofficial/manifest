"""RIG HUD: the parts list ticking off, the part counter, live readouts after power-on, captions on the way
through the case and the verdict. Every number comes from sched.json and facts.json (written by the scene)."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "kit"))
import fonts  # noqa: E402
RD = HERE / "render_data"
S = json.loads((RD / "sched.json").read_text(encoding="utf-8"))
F = S["facts"]
LANDS = np.array(S["lands"])
RPM = S["rpm"]
RATE = S["rate"]
T = S["T"]
T_PWR = S["power"]
T_VER = S["verdict"]
CYAN, GREEN, MAG, WHITE = (64, 214, 232), (86, 232, 150), (236, 96, 200), (255, 255, 255)
# the rows of parts.txt and the seconds when each one is being built
ROWS = [("CASE", T["case"], T["front"] + 0.45), ("BOARD", T["board"] - 0.4, T["comps"] + 1.0), ("CPU", T["cpu"] - 0.7, T["lever"] + 0.2),
        ("COOLING", T["block"] - 0.3, T["tubes"] + 0.5), ("MEMORY", T["ram"] - 0.4, T["ram"] + 0.6), ("GPU", T["gpu"] - 0.4, T["gpu"] + 0.9),
        ("PSU", T["psu"] - 0.5, T["psu"] + 0.1), ("FANS", T["fans"] - 0.4, T["fans"] + 0.7)]
CAPS = [(13.45, 14.25, "COLD AIR IN"), (14.4, 15.75, "BEHIND THE GRAPHICS CARD"), (16.0, 17.1, "MEMORY"), (17.25, 18.2, "CPU BLOCK"),
        (18.45, 19.75, "EXHAUST FAN"), (19.9, 20.7, "HOT AIR OUT")]


def font(size, weight="SemiBold"):
    return fonts.font("ui", size, weight)


F_NUM, F_LAB, F_ROW, F_SMALL, F_CAP, F_BIG, F_VAL = font(54), font(17), font(21), font(15, "Regular"), font(34), font(76, "Bold"), font(46)


def sstep(x, a, b):
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def tick(d, x, y, s, col, w=3):
    d.line([(x, y + s * 0.5), (x + s * 0.36, y + s * 0.86), (x + s, y + s * 0.1)], fill=col, width=w, joint="curve")


def spaced(d, xy, text, f, fill, gap=2.0):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + gap
    return x


def spaced_w(d, text, f, gap=2.0):
    return sum(d.textlength(ch, font=f) + gap for ch in text) - gap


def draw(im, v, fps):
    t = v / fps
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    Wd, Hd = im.size
    a_all = sstep(t, 0.75, 1.15) * (1.0 - sstep(t, T_VER - 0.45, T_VER - 0.05))
    if a_all > 0:
        A = int(255 * a_all)
        x0, y0 = 58, 50
        live = sstep(t, T_PWR + 0.15, T_PWR + 0.6)
        ph = 448 + int(104 * live)
        d.rounded_rectangle((x0 - 20, y0 - 16, x0 + 292, y0 + ph), 16, fill=(8, 10, 14, int(128 * a_all)))
        spaced(d, (x0, y0), "PARTS LIST", F_LAB, WHITE + (int(215 * a_all),), 1.5)
        y = y0 + 34
        for name, a, b in ROWS:
            done = t >= b
            active = a <= t < b
            if done:
                tick(d, x0 + 1, y + 3, 15, GREEN + (A,))
                col = WHITE + (int(235 * a_all),)
            elif active:
                pul = 0.6 + 0.4 * np.sin(t * 14.0)
                d.rectangle((x0 + 2, y + 5, x0 + 14, y + 17), fill=CYAN + (int(255 * a_all * pul),))
                col = CYAN + (A,)
            else:
                d.rectangle((x0 + 2, y + 5, x0 + 14, y + 17), outline=WHITE + (int(90 * a_all),), width=2)
                col = WHITE + (int(110 * a_all),)
            d.text((x0 + 30, y - 1), name, font=F_ROW, fill=col)
            if active:
                u = (t - a) / (b - a)
                d.rectangle((x0 + 150, y + 10, x0 + 262, y + 12), fill=WHITE + (int(50 * a_all),))
                d.rectangle((x0 + 150, y + 10, x0 + 150 + int(112 * u), y + 12), fill=CYAN + (A,))
            y += 31
        y += 14
        d.line((x0, y, x0 + 262, y), fill=WHITE + (int(46 * a_all),), width=1)
        y += 14
        spaced(d, (x0, y), "PARTS", F_LAB, WHITE + (int(215 * a_all),), 1.5)
        n = int(np.searchsorted(LANDS, t, side="right"))
        num = f"{n:,}"
        col = tuple(int(255 + (c - 255) * live) for c in CYAN)
        d.text((x0 - 2, y + 22), num, font=F_NUM, fill=col + (A,))
        wn = d.textlength(num, font=F_NUM)
        d.text((x0 + wn + 12, y + 57), f"/ {S['parts']:,}", font=F_LAB, fill=WHITE + (int(150 * a_all),))
        if live > 0:
            AL = int(255 * a_all * live)
            y += 106
            fi = min(v, len(RPM) - 1)
            rows = [("FANS", f"{int(round(RPM[fi] / 10.0) * 10)} rpm"),
                    ("LOOP", f"{int(round(100 * min(max((t - S['fill'][0]) / (S['fill'][1] - S['fill'][0]), 0.0), 1.0)))} %"),
                    ("TIME", f"x {RATE[fi]:.3f}" if RATE[fi] < 0.1 else f"x {RATE[fi]:.2f}")]
            for k, (lab, val) in enumerate(rows):
                slow = lab == "TIME" and RATE[fi] < 0.99
                d.text((x0, y + 4), lab, font=F_LAB, fill=WHITE + (int(150 * a_all * live),))
                d.text((x0 + 100, y), val, font=F_ROW, fill=(MAG if slow else WHITE) + (AL,))
                y += 32
    # captions on the way through the case
    for a, b, txt in CAPS:
        ac = sstep(t, a, a + 0.25) * (1.0 - sstep(t, b - 0.3, b))
        if ac > 0:
            tw = spaced_w(d, txt, F_CAP, 5.0)
            x, y = (Wd - tw) / 2, Hd - 132
            spaced(d, (x + 2, y + 3), txt, F_CAP, (0, 0, 0, int(170 * ac)), 5.0)
            spaced(d, (x, y), txt, F_CAP, WHITE + (int(245 * ac),), 5.0)
            fi = min(v, len(RATE) - 1)
            if RATE[fi] < 0.5:
                sub = f"TIME x {RATE[fi]:.3f}" if RATE[fi] < 0.1 else f"TIME x {RATE[fi]:.2f}"
                sw = spaced_w(d, sub, F_LAB, 3.0)
                spaced(d, ((Wd - sw) / 2, y + 50), sub, F_LAB, MAG + (int(240 * ac),), 3.0)
    # the verdict
    av = sstep(t, T_VER + 0.05, T_VER + 0.4)
    if av > 0:
        y = Hd - 262
        d.rounded_rectangle((Wd / 2 - 560, y - 24, Wd / 2 + 560, y + 176), 20, fill=(8, 10, 14, int(150 * av)))
        d.text((Wd / 2 - 520, y + 20), "IT FITS", font=F_BIG, fill=GREEN + (int(255 * av),))
        cols = [(f"{F['gpu_clear_mm']} mm", "GPU CLEARANCE"), (f"{F['headroom_pct']} %", "PSU HEADROOM"), (f"{F['fans_in']} in / {F['fans_out']} out", "AIRFLOW")]
        x = Wd / 2 - 170
        for k, (val, lab) in enumerate(cols):
            ak = sstep(t, T_VER + 0.3 + 0.25 * k, T_VER + 0.55 + 0.25 * k)
            if ak > 0:
                tick(d, x, y + 36, 22, GREEN + (int(255 * ak),), 4)
                d.text((x + 34, y + 18), val, font=F_VAL, fill=WHITE + (int(255 * ak),))
                spaced(d, (x + 36, y + 80), lab, F_LAB, WHITE + (int(170 * ak),), 1.5)
            x += 232 if k == 0 else 228
        note = f"card {F['gpu_len_mm']} mm · {F['draw_w']} W of {F['psu_w']} W · front to back and up"
        d.text((Wd / 2 - 136, y + 124), note, font=F_SMALL, fill=WHITE + (int(150 * av),))
    d.text((58, Hd - 46), "MID TOWER · ATX · CUSTOM LOOP", font=F_SMALL, fill=WHITE + (170,))
    right = f"ONE PARTS LIST · {S['parts']:,} PARTS"
    wr = d.textlength(right, font=F_SMALL)
    d.text((Wd - 58 - wr, Hd - 46), right, font=F_SMALL, fill=WHITE + (170,))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
