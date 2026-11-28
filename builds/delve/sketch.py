"""DELVE: the hand-drawn dungeon plan on grid paper (the input of the film), generated from layout.py.

Run: python sketch.py -> render_data/sketch.png (+ sketch_meta.json)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
RD = HERE / "render_data"
sys.path.insert(0, str(RD))
sys.path.insert(0, str(HERE.parents[1] / "kit"))
import fonts  # noqa: E402
import layout as L  # noqa: E402

PPC = 72  # pixels per cell
MARG = 4  # cells of paper around the grid
PW, PH = (L.GW + 2 * MARG) * PPC, (L.GH + 2 * MARG) * PPC
rng = np.random.default_rng(4)


def px(x, y):
    return ((x + MARG) * PPC, PH - (y + MARG) * PPC)


def wobble(pts, amp=2.2, step=14):
    """Resample a polyline and add hand jitter."""
    out = []
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = max(int(math.hypot(x1 - x0, y1 - y0) / step), 1)
        for k in range(n):
            u = k / n
            out.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
    out.append(pts[-1])
    out = np.array(out)
    j = rng.normal(0, amp, out.shape)
    if len(out) >= 5:
        k = np.ones(5) / 5
        j[:, 0] = np.convolve(j[:, 0], k, mode="same")
        j[:, 1] = np.convolve(j[:, 1], k, mode="same")
        j *= 2.2
    return [tuple(p) for p in (out + j)]


INK = (38, 42, 66, 235)
PENCIL = (70, 70, 78, 150)
RED = (176, 48, 40, 230)


def stroke(d, pts, fill=INK, width=5, amp=2.2):
    d.line(wobble(pts, amp), fill=fill, width=width, joint="curve")


def font(size):
    return fonts.font("hand", size)


def main():
    paper = Image.new("RGBA", (PW, PH), (244, 240, 228, 255))
    d = ImageDraw.Draw(paper)
    # grid
    for i in range(PW // PPC + 1):
        d.line((i * PPC, 0, i * PPC, PH), fill=(150, 185, 215, 150 if i % 5 else 215), width=2 if i % 5 else 3)
    for j in range(PH // PPC + 1):
        d.line((0, j * PPC, PW, j * PPC), fill=(150, 185, 215, 150 if j % 5 else 215), width=2 if j % 5 else 3)
    ink = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ink)
    cells = L.floor_cells()
    # light pencil hatching of the rock around the rooms
    for (x, y, dr) in L.wall_edges():
        ox, oy = {"E": (1, 0), "W": (-1, 0), "N": (0, 1), "S": (0, -1)}[dr]
        cx, cy = x + 0.5 + ox * 0.75, y + 0.5 + oy * 0.75
        for k in range(3):
            a = (cx - 0.22 + k * 0.2, cy - 0.25)
            b = (cx - 0.02 + k * 0.2, cy + 0.25)
            d.line([px(*a), px(*b)], fill=PENCIL, width=3)
    # walls: every boundary edge, drawn twice like a pen going over the line
    for (x, y, dr) in L.wall_edges():
        if dr == "E":
            a, b = (x + 1, y), (x + 1, y + 1)
        elif dr == "W":
            a, b = (x, y), (x, y + 1)
        elif dr == "N":
            a, b = (x, y + 1), (x + 1, y + 1)
        else:
            a, b = (x, y), (x + 1, y)
        stroke(d, [px(*a), px(*b)], width=7, amp=1.6)
        if rng.random() < 0.5:
            stroke(d, [px(*a), px(*b)], fill=(38, 42, 66, 120), width=4, amp=2.6)
    # stairs
    for k in range(7):
        xs = 0.15 + k * 0.27
        stroke(d, [px(xs, 4.1), px(xs, 5.9)], width=4, amp=1.2)
    # pillars, braziers
    for (x, y) in L.PILLARS:
        cx, cy = px(x, y)
        d.ellipse((cx - 26, cy - 26, cx + 26, cy + 26), outline=INK, width=6)
        d.line((cx - 16, cy - 16, cx + 16, cy + 16), fill=INK, width=3)
    for (x, y) in L.BRAZIERS:
        cx, cy = px(x, y)
        d.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), outline=RED, width=5)
    # trap marks
    x0, y0, x1, y1 = L.PLATE
    stroke(d, [px(x0, y0 + 0.2), px(x1, y0 + 0.2), px(x1, y1 - 0.2), px(x0, y1 - 0.2), px(x0, y0 + 0.2)], fill=RED, width=4)
    stroke(d, [px(L.BLADE_X, 3.6), px(L.BLADE_X, 6.4)], fill=RED, width=6)
    for sx, sy in ((L.BLADE_X - 0.25, 3.75), (L.BLADE_X + 0.25, 3.75), (L.BLADE_X - 0.25, 6.25), (L.BLADE_X + 0.25, 6.25)):
        stroke(d, [px(L.BLADE_X, sy), px(sx, sy + (0.25 if sy < 5 else -0.25))], fill=RED, width=4, amp=0.8)
    # portcullis: dotted bar
    for k in range(6):
        cx, cy = px(17.2 + k * 0.33, L.PORTCULLIS_Y)
        d.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=INK)
    # lava: wavy lines
    lx0, ly0, lx1, ly1 = L.LAVA
    for row in np.arange(ly0 + 0.3, ly1, 0.45):
        pts = [px(x, row + 0.12 * math.sin(x * 3.1 + row * 7)) for x in np.arange(lx0 + 0.15, lx1 - 0.1, 0.25)]
        bx0, _, bx1, _ = L.BRIDGE
        seg = []
        for (xx, p) in zip(np.arange(lx0 + 0.15, lx1 - 0.1, 0.25), pts):
            if bx0 - 0.1 < xx < bx1 + 0.1:
                if len(seg) > 1:
                    d.line(seg, fill=RED, width=4, joint="curve")
                seg = []
            else:
                seg.append(p)
        if len(seg) > 1:
            d.line(seg, fill=RED, width=4, joint="curve")
    bx0, by0, bx1, by1 = L.BRIDGE
    stroke(d, [px(bx0, by0 - 0.1), px(bx0, by1 + 0.1)], width=6)
    stroke(d, [px(bx1, by0 - 0.1), px(bx1, by1 + 0.1)], width=6)
    for k in range(5):
        yy = by0 + 0.2 + k * 0.4
        stroke(d, [px(bx0, yy), px(bx1, yy)], fill=(38, 42, 66, 150), width=3, amp=1.0)
    # door
    stroke(d, [px(17.0, L.DOOR_Y), px(17.9, L.DOOR_Y + 0.35)], width=6)
    stroke(d, [px(19.0, L.DOOR_Y), px(18.1, L.DOOR_Y + 0.35)], width=6)
    # treasure
    cx, cy = px(*L.PEDESTAL)
    star = []
    for k in range(11):
        r = 44 if k % 2 == 0 else 18
        a = math.pi / 2 + k * math.pi / 5
        star.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    d.line(star, fill=RED, width=6, joint="curve")
    for (x, y, r, h) in L.COIN_PILES:
        c2x, c2y = px(x, y)
        for k in range(5):
            ox, oy = rng.normal(0, 14, 2)
            d.ellipse((c2x + ox - 9, c2y + oy - 9, c2x + ox + 9, c2y + oy + 9), outline=(150, 110, 20, 230), width=4)
    # dotted route with arrows
    P = L.PATH
    for a, b in zip(P[:-1], P[1:]):
        n = int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.45)
        for k in range(n):
            u0, u1 = k / n, (k + 0.5) / n
            d.line([px(a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0), px(a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)],
                   fill=(60, 90, 160, 170), width=4)
    # labels
    lab = ImageDraw.Draw(ink)
    for txt, (x, y), size, col, ang in (
            ("way in", (-2.6, 6.6), 62, INK, 8), ("entry hall", (2.6, 8.5), 60, INK, -3), ("TRAP!!", (9.3, 6.5), 70, RED, 6),
            ("blade", (10.9, 2.9), 50, RED, -5), ("pillar hall", (15.0, -0.3), 62, INK, 2), ("gate", (19.6, 10.2), 58, INK, -4),
            ("LAVA", (24.6, 14.6), 84, RED, -8), ("(don't fall)", (24.5, 13.2), 44, PENCIL, -6), ("bridge", (19.4, 16.3), 50, INK, 4),
            ("THE VAULT", (14.4, 25.5), 84, INK, 2), ("loot!!", (22.5, 22.2), 64, (150, 110, 20, 240), -7),
            ("1 square = 5 ft", (0.0, -2.4), 50, PENCIL, 0), ("dungeon v3 (final) (really)", (0.0, 27.0), 60, PENCIL, -1)):
        f = font(size)
        w = int(lab.textlength(txt, font=f)) + 20
        tile = Image.new("RGBA", (w, size + 30), (0, 0, 0, 0))
        ImageDraw.Draw(tile).text((10, 5), txt, font=f, fill=col)
        tile = tile.rotate(ang, expand=True, resample=Image.BICUBIC)
        X, Y = px(x, y)
        ink.alpha_composite(tile, (int(X), int(Y - tile.size[1] / 2)))
    ink = ink.filter(ImageFilter.GaussianBlur(0.7))
    paper = Image.alpha_composite(paper, ink)
    # paper tone, coffee ring and smudges
    arr = np.asarray(paper.convert("RGB")).astype(np.float32)
    n = rng.normal(0, 1, (PH // 8, PW // 8)).astype(np.float32)
    n = np.asarray(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((PW, PH), Image.BICUBIC)).astype(np.float32) / 255
    arr *= (0.955 + 0.06 * n)[..., None]
    yy, xx = np.mgrid[0:PH, 0:PW]
    cx, cy = px(25.5, 3.2)
    r = np.hypot(xx - cx, yy - cy)
    ring = np.exp(-((r - 150) / 9.0) ** 2) * 0.22 + np.exp(-((r - 120) / 40.0) ** 2) * 0.03
    arr *= (1 - ring[..., None] * np.array([0.55, 0.75, 1.0]))
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    out.save(RD / "sketch.png")
    out.resize((PW // 3, PH // 3), Image.LANCZOS).save(HERE / "sketch_small.jpg", quality=90)
    (RD / "sketch_meta.json").write_text(json.dumps(dict(ppc=PPC, margin=MARG, size=[PW, PH], cells=len(cells),
                                                         wall_edges=len(L.wall_edges()))), encoding="utf-8")
    print("sketch", PW, PH, "floor cells", len(cells), "wall edges", len(L.wall_edges()))


if __name__ == "__main__":
    main()
