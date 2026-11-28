"""RIG textures made from the model itself: the motherboard (solder mask, traces, pads, silkscreen),
the two monitor screens (the parts list and the build check) and facts.json with every number shown on screen.

python -I -X utf8 prep_tex.py -> render_data/pcb_color.png, pcb_data.png, screen_list.png, screen_check.png, facts.json
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
RD = HERE / "render_data"
sys.path.insert(0, str(HERE.parents[1] / "kit"))
sys.path.insert(0, str(RD))
import fonts  # noqa: E402
import parts  # noqa: E402

MONO, MONOB, SANS, SANSB = "mono", "mono_bold", "sans", "sans_bold"  # font kinds, resolved by kit/fonts.py
rng = np.random.default_rng(5)

# ------------------------------------------------------------------ the model and its numbers
kit, tube_paths = parts.build()
cables = parts.cable_specs()
strands = sum(len(c["strands"]) for c in cables)
facts = parts.facts()
facts.update(swarm=int(kit.acc.nparts), rotors=len(parts.fan_list()), screws=len(parts.screws()), thumbscrews=4, strands=int(strands),
             cables=len(cables), smd=sum(1 for i in kit.acc.pinfo if i["group"] == "smd"))
facts["parts"] = facts["swarm"] + facts["rotors"] + facts["screws"] + facts["thumbscrews"] + facts["strands"] + 2  # + lever and glass
(RD / "facts.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
print("facts", facts)

# ------------------------------------------------------------------ motherboard
S = 16  # pixels per millimetre
BWm, BHm = parts.BW * 1000, parts.BH * 1000
W, H = int(round(BWm * S)), int(round(BHm * S))
trace = Image.new("L", (W, H), 0)
gold = Image.new("L", (W, H), 0)
silk = Image.new("L", (W, H), 0)
hole = Image.new("L", (W, H), 0)
dt, dg, ds, dh = ImageDraw.Draw(trace), ImageDraw.Draw(gold), ImageDraw.Draw(silk), ImageDraw.Draw(hole)
OS = 2  # occupancy pixels per millimetre
occ = np.zeros((int(BHm * OS) + 1, int(BWm * OS) + 1), bool)


def P(u, v, s=S):
    """Board millimetres (u from the rear edge, v from the bottom edge) -> pixels."""
    return (u * s, (BHm - v) * s)


def offset_line(pts, o):
    pts = np.asarray(pts, float)
    d = pts[1:] - pts[:-1]
    d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    out = [pts[0] + o * n[0]]
    for i in range(1, len(pts) - 1):
        m = (n[i - 1] + n[i]) / (1.0 + n[i - 1] @ n[i])
        out.append(pts[i] + o * m)
    out.append(pts[-1] + o * n[-1])
    return np.array(out)


def bundle(pts, n, pitch=0.36, width=0.16, via=True):
    """n parallel traces along a polyline (millimetres); refused when the corridor is taken."""
    half = (n - 1) * pitch / 2 + 0.45
    m = Image.new("L", (occ.shape[1], occ.shape[0]), 0)
    ImageDraw.Draw(m).line([P(u, v, OS) for u, v in pts], fill=255, width=max(int(round(2 * half * OS)), 1), joint="curve")
    mm = np.asarray(m) > 0
    if (mm & occ).any():
        return False
    occ[mm] = True
    for k in range(n):
        q = offset_line(pts, (k - (n - 1) / 2) * pitch)
        dt.line([P(u, v) for u, v in q], fill=255, width=max(int(round(width * S)), 2), joint="curve")
        if via:
            for (u, v) in (q[0], q[-1]):
                x, y = P(u, v)
                r = 0.3 * S
                dg.ellipse([x - r, y - r, x + r, y + r], fill=255)
                dh.ellipse([x - r * 0.42, y - r * 0.42, x + r * 0.42, y + r * 0.42], fill=255)
    return True


DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]
made = 0
for tries, scale, pn in ((5200, 1.0, [0.2, 0.18, 0.15, 0.15, 0.12, 0.1, 0.06, 0.04]), (16000, 0.36, [0.3, 0.25, 0.2, 0.13, 0.08, 0.04, 0.0, 0.0]),
                         (16000, 0.16, [0.5, 0.3, 0.15, 0.05, 0.0, 0.0, 0.0, 0.0])):
    for _ in range(tries):
        n = int(rng.choice([1, 2, 3, 4, 6, 8, 12, 16], p=pn))
        u, v = rng.uniform(4, BWm - 4), rng.uniform(4, BHm - 4)
        d0 = DIRS[int(rng.integers(4))]
        turn = 1 if rng.random() < 0.5 else -1
        d1 = (d0[0] - turn * d0[1], d0[1] + turn * d0[0])  # 45 degrees
        d2 = (-turn * d0[1], turn * d0[0]) if rng.random() < 0.45 else d0
        l0, l1, l2 = rng.uniform(3, 34) * scale, rng.uniform(1.5, 9) * max(scale, 0.4), rng.uniform(3, 40) * scale
        pts = [(u, v)]
        pts.append((pts[-1][0] + d0[0] * l0, pts[-1][1] + d0[1] * l0))
        pts.append((pts[-1][0] + d1[0] * l1 * 0.7071, pts[-1][1] + d1[1] * l1 * 0.7071))
        pts.append((pts[-1][0] + d2[0] * l2, pts[-1][1] + d2[1] * l2))
        if any(not (2.5 < a_ < BWm - 2.5 and 2.5 < b_ < BHm - 2.5) for a_, b_ in pts):
            continue
        made += bundle(pts, n)
# serpentine memory traces between the socket and the slots
cu, cv = parts.CPU_UV[0] * 1000, parts.CPU_UV[1] * 1000
print("bundles", made, "occupancy", round(float(occ.mean()), 3))

# pads of the surface mount rows and the outlines of the big parts
for (u0, v0, u1, v1) in parts.OCC:
    u0, v0, u1, v1 = u0 * 1000, v0 * 1000, u1 * 1000, v1 * 1000
    w, h = u1 - u0, v1 - v0
    if min(w, h) < 3.2 and max(w, h) > 2.0:
        if w >= h:
            dg.rectangle([*P(u0 + 0.5, v1 - 0.45), *P(u1 - 0.5, v1 - 0.75)], fill=255)
            dg.rectangle([*P(u0 + 0.5, v0 + 0.75), *P(u1 - 0.5, v0 + 0.45)], fill=255)
        else:
            dg.rectangle([*P(u0 + 0.45, v1 - 0.5), *P(u0 + 0.75, v0 + 0.5)], fill=255)
            dg.rectangle([*P(u1 - 0.75, v1 - 0.5), *P(u1 - 0.45, v0 + 0.5)], fill=255)
    elif min(w, h) >= 5.0:
        x0, y0 = P(u0 - 0.2, v1 + 0.2)
        x1, y1 = P(u1 + 0.2, v0 - 0.2)
        ds.rectangle([x0, y0, x1, y1], outline=255, width=3)
        ds.line([x0, y0 + 14, x0 + 14, y0], fill=255, width=3)
    elif min(w, h) >= 3.2:
        x0, y0 = P(u0, v1)
        x1, y1 = P(u1, v0)
        for (a, b, sa, sb) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            ds.line([a, b, a + sa * 9, b], fill=255, width=2)
            ds.line([a, b, a, b + sb * 9], fill=255, width=2)
# mounting holes
for (u, v) in parts.HOLES:
    x, y = P(u * 1000, v * 1000)
    r = 4.0 * S
    dg.ellipse([x - r, y - r, x + r, y + r], fill=255)
    dh.ellipse([x - 1.7 * S, y - 1.7 * S, x + 1.7 * S, y + 1.7 * S], fill=255)
    for a in range(8):
        vx, vy = x + 2.9 * S * math.cos(a * math.pi / 4), y + 2.9 * S * math.sin(a * math.pi / 4)
        dh.ellipse([vx - 4, vy - 4, vx + 4, vy + 4], fill=255)


def label(text, u, v, size=1.6, angle=0, font=MONOB, anchor="lm"):
    """Silkscreen text; size is the cap height in millimetres."""
    f = fonts.font(font, int(size * S * 1.45))
    box = f.getbbox(text)
    tw, th = box[2] - box[0] + 8, box[3] - box[1] + 8
    im = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(im).text((4 - box[0], 4 - box[1]), text, fill=255, font=f)
    if angle:
        im = im.rotate(angle, expand=True, resample=Image.BICUBIC)
    x, y = P(u, v)
    if anchor == "lm":
        x0, y0 = int(x), int(y - im.size[1] / 2)
    else:
        x0, y0 = int(x - im.size[0] / 2), int(y - im.size[1] / 2)
    reg = (x0, y0, x0 + im.size[0], y0 + im.size[1])
    if reg[0] < 0 or reg[1] < 0 or reg[2] > W or reg[3] > H:
        return
    silk.paste(ImageChops.lighter(silk.crop(reg), im), reg)


ru = [u * 1000 for u in parts.RAM_U]
rv = parts.RAM_V * 1000
for i, name in enumerate(("DDR5_A1", "DDR5_A2", "DDR5_B1", "DDR5_B2")):
    label(name, ru[i] + 4.3, rv - 60, 1.3, angle=90, anchor="mm")
label("ATX_PWR", 219.5, 196, 1.5, angle=90, anchor="mm")
label("EPS_12V", 40, 290.5, 1.3)
label("CPU_FAN", 150, 303.2, 1.2, anchor="mm")
label("PCIE_X16_1", 14, 142.3, 1.4)
label("PCIE_X16_2", 14, 102.3, 1.4)
label("PCIE_X4_3", 14, 62.3, 1.4)
label("M2_1", 113, 121, 1.3)
label("M2_2", 103, 81, 1.3)
label("SATA6G_1-4", 222, 54, 1.2, anchor="mm")
label("F_PANEL", 168, 12.5, 1.3, anchor="mm")
label("USB_E12", 60, 12.5, 1.2, anchor="mm")
label("BAT1", 125, 181.5, 1.3, anchor="mm")
label("CLR_CMOS", 150, 168, 1.1)
label("CHA_FAN2", 222, 190, 1.1, anchor="mm")
label("AIO_PUMP", 226, 296.5, 1.0, anchor="mm")
label("RIG-ATX", 150, 140, 4.6, font=SANSB)
label("REV 1.0", 150.5, 133.5, 1.5)
label("BUILT FROM A PARTS LIST", 150.5, 130.2, 1.0)
label("LGA", cu, cv - 30.5, 1.3, anchor="mm")
kinds = "CRULQD"
for i, (u0, v0, u1, v1) in enumerate(parts.OCC[40:]):
    if rng.random() < 0.34:
        label(f"{kinds[int(rng.integers(len(kinds)))]}{int(rng.integers(100, 999))}", u0 * 1000, v1 * 1000 + 0.85, 0.8, font=MONO)

blur = lambda im, r=0.7: im.filter(ImageFilter.GaussianBlur(r))  # noqa: E731
tr, go, si, ho = [np.asarray(blur(x), np.float32) / 255.0 for x in (trace, gold, silk, hole)]
go = go * (1.0 - ho)
tr = tr * (1.0 - go) * (1.0 - ho)
col = np.empty((H, W, 3), np.float32)
col[:] = (20, 22, 27)
col += tr[..., None] * np.array([20, 23, 30], np.float32)
col = col * (1 - go[..., None]) + go[..., None] * np.array([196, 152, 74], np.float32)
col = col * (1 - ho[..., None]) + ho[..., None] * np.array([4, 4, 5], np.float32)
col = col * (1 - si[..., None]) + si[..., None] * np.array([206, 209, 204], np.float32)
Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)).save(RD / "pcb_color.png", optimize=True)
data = np.stack([np.clip(tr * 0.5 + go * 0.85 + si * 0.3 - ho * 0.5 + 0.1, 0, 1), go, np.clip(tr + si * 0.5, 0, 1)], 2)
Image.fromarray((data * 255).astype(np.uint8)).save(RD / "pcb_data.png", optimize=True)
print("pcb", W, H)

# ------------------------------------------------------------------ monitor screens
SW, SH = 2048, 1152
BG, PANEL, TXT, DIM, CYAN, GREEN, MAG = (24, 29, 40), (36, 43, 58), (232, 237, 244), (132, 144, 164), (72, 220, 238), (96, 236, 160), (240, 104, 206)


def chrome(title):
    im = Image.new("RGB", (SW, SH), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, SW, 74], fill=PANEL)
    for i, c in enumerate(((236, 96, 86), (240, 190, 70), (96, 200, 100))):
        d.ellipse([34 + i * 44, 24, 60 + i * 44, 50], fill=c)
    d.text((SW // 2, 37), title, fill=DIM, font=fonts.font(SANS, 34), anchor="mm")
    return im, d


im, d = chrome("parts.txt")
f = fonts.font(MONO, 62)
fb = fonts.font(MONOB, 62)
rows = [("case", "mid tower, glass side"), ("board", "ATX"), ("cpu", f"16 cores, {parts.SPEC['cpu_w']} W"), ("cooling", f"custom loop, {facts['rad_mm']} mm radiator"),
        ("memory", f"{facts['ram']} x 32 GB DDR5"), ("gpu", f"{facts['gpu_len_mm']} mm, 3 fans, {parts.SPEC['gpu_w']} W"), ("psu", f"{facts['psu_w']} W"),
        ("fans", f"{facts['fans_in'] + facts['fans_out']} x 120 mm")]
y = 130
d.text((150, y), "# my next build", fill=DIM, font=f)
d.text((60, y), " 1", fill=(84, 96, 116), font=f)
y += 96
for i, (k, v) in enumerate(rows):
    d.text((60, y), f"{i + 2:2d}", fill=(84, 96, 116), font=f)
    d.text((150, y), k, fill=CYAN, font=fb)
    d.text((560, y), v, fill=TXT, font=f)
    y += 92
y += 30
d.text((60, y), f"{len(rows) + 3:2d}", fill=(84, 96, 116), font=f)
d.text((150, y), "> build it", fill=MAG, font=fb)
d.rectangle([520, y + 6, 552, y + 66], fill=TXT)
im.save(RD / "screen_list.png", optimize=True)


def tick(d, x, y, s, col):
    d.line([(x, y + s * 0.5), (x + s * 0.36, y + s * 0.86), (x + s, y + s * 0.08)], fill=col, width=int(s * 0.17), joint="curve")


im, d = chrome("build check")
big, mid, sm = fonts.font(SANSB, 132), fonts.font(SANSB, 84), fonts.font(SANS, 52)
d.text((110, 118), "IT FITS", fill=GREEN, font=big)
d.text((640, 190), f"{facts['parts']:,}".replace(",", " ") + " parts placed", fill=DIM, font=sm)
rows = [("GPU CLEARANCE", f"{facts['gpu_clear_mm']} mm", f"card {facts['gpu_len_mm']} mm, reservoir ahead"),
        ("PSU HEADROOM", f"{facts['headroom_pct']} %", f"{facts['draw_w']} W of {facts['psu_w']} W"),
        ("AIRFLOW", f"{facts['fans_in']} in / {facts['fans_out']} out", "front to back and up")]
y = 330
for name, val, note in rows:
    d.rounded_rectangle([90, y, SW - 90, y + 232], radius=26, fill=PANEL)
    tick(d, 130, y + 70, 92, GREEN)
    d.text((270, y + 30), name, fill=DIM, font=sm)
    d.text((270, y + 96), val, fill=TXT, font=mid)
    d.text((SW - 130, y + 142), note, fill=DIM, font=sm, anchor="rm")
    y += 262
im.save(RD / "screen_check.png", optimize=True)
print("screens ok")
