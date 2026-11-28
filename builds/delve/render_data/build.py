"""DELVE geometry: every stone, slab, arch, prop and mechanism of the dungeon, built from layout.py.

Everything is modelled in cell units (1 cell = 1.5 m) and collected into MeshAcc objects. Each add() is one
flying part; info carries what the scene needs for the schedule: kind, stage, x, y, z (cells).
Materials: 0 stone, 1 wood, 2 iron, 3 gold, 4 dark rock, 5 trap stone.
"""
import math

import numpy as np

import geo
import layout as L

STONE, WOOD, IRON, GOLD, ROCK, TRAPST = 0, 1, 2, 3, 4, 5
WALL_H = 2.4
COURSE = 0.4
T = 0.5  # wall thickness


def rnd_for(seed):
    return np.random.default_rng(seed)


def add(acc, p, M=None, mat=STONE, kind="stone", stage=0, pos=None, rnd=None, **kw):
    V = p["V"] if M is None else geo.apply(M, p["V"])
    c = V.mean(0) if pos is None else np.asarray(pos, float)
    info = dict(kind=kind, stage=stage, x=float(c[0]), y=float(c[1]), z=float(V[:, 2].min()), top=float(V[:, 2].max()))
    info.update(kw)
    return acc.add(p, M=M, mat=mat, info=info, rnd=float(rnd if rnd is not None else np.random.random()))


# ------------------------------------------------------------------ floor
def floor(acc):
    rng = rnd_for(21)
    cells = L.floor_cells()
    lx0, ly0, lx1, ly1 = L.LAVA
    bx0, by0, bx1, by1 = L.BRIDGE
    sx0, sy0, sx1, sy1 = L.ROOMS["stairs"]
    n = 0
    for (x, y) in sorted(cells):
        if lx0 <= x < lx1 and ly0 <= y < ly1:
            continue
        r = rng.random()
        if r < 0.3:
            rects = [(0, 0, 1, 1)]
        elif r < 0.55:
            rects = [(0, 0, 0.5, 1), (0.5, 0, 1, 1)] if rng.random() < 0.5 else [(0, 0, 1, 0.5), (0, 0.5, 1, 1)]
        elif r < 0.8:
            s = rng.uniform(0.35, 0.65)
            rects = [(0, 0, s, 1), (s, 0, 1, 0.5), (s, 0.5, 1, 1)] if rng.random() < 0.5 else [(0, 0, 1, s), (0, s, 0.5, 1), (0.5, s, 1, 1)]
        else:
            rects = [(0, 0, 0.5, 0.5), (0.5, 0, 1, 0.5), (0, 0.5, 0.5, 1), (0.5, 0.5, 1, 1)]
        for (a, b, c, d) in rects:
            g = 0.022
            w, dp = (c - a) - g, (d - b) - g
            h = 0.16 + rng.uniform(-0.01, 0.012)
            ztop = rng.uniform(-0.012, 0.012)
            p = geo.cbox((w, dp, h), 0.028)
            add(acc, p, M=geo.T(x + (a + c) / 2, y + (b + d) / 2, ztop - h / 2), kind="floor", stage=0, rnd=rng.random())
            n += 1
    return n


def base(acc):
    """Thick terrain slabs under every room (the lava channel is cut out of them). Top at -0.17, bottom at -0.77."""
    rng = rnd_for(20)
    lx0, ly0, lx1, ly1 = L.LAVA
    F, Wc = half_grid()
    occ = F | Wc
    lava = {(i, j) for (i, j) in F if 2 * lx0 <= i < 2 * lx1 and 2 * ly0 <= j < 2 * ly1}
    n = 0
    for cells, z, h in ((occ - lava, -0.47, 0.6), (lava, -0.71, 0.12)):
        left = set(cells)
        for (i, j) in sorted(cells, key=lambda q: (q[1], q[0])):
            if (i, j) not in left:
                continue
            k = i
            while (k, j) in left:
                left.discard((k, j))
                k += 1
            ln = (k - i) * 0.5
            p = geo.cbox((ln - 0.012, 0.5 - 0.012, h), 0.02)
            add(acc, p, M=geo.T(i * 0.5 + ln / 2, j * 0.5 + 0.25, z), mat=ROCK, kind="base", stage=-1, rnd=rng.random())
            n += 1
    return n


# ------------------------------------------------------------------ walls (half-cell grid, no overlaps)
def half_grid():
    """Floor and wall cells on a half-cell grid: F = floor, Wc = the wall band around it (no overlaps)."""
    cells = L.floor_cells()
    F = set()
    for (x, y) in cells:
        for i in (0, 1):
            for j in (0, 1):
                F.add((2 * x + i, 2 * y + j))
    Wc = set()
    for (i, j) in F:
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                q = (i + di, j + dj)
                if q not in F:
                    Wc.add(q)
    # the way in stays open
    Wc = {q for q in Wc if not (q[0] < 0 and 8 <= q[1] < 12)}
    return F, Wc


def wall_runs():
    F, Wc = half_grid()
    runs = []
    left = set(Wc)
    # horizontal runs first
    for (i, j) in sorted(Wc, key=lambda q: (q[1], q[0])):
        if (i, j) not in left or (i - 1, j) in left:
            continue
        k = i
        while (k, j) in left:
            k += 1
        if k - i >= 2:
            for a in range(i, k):
                left.discard((a, j))
            runs.append(("H", i, j, k - i))
    for (i, j) in sorted(left, key=lambda q: (q[0], q[1])):
        if (i, j) not in left or (i, j - 1) in left:
            continue
        k = j
        while (i, k) in left:
            k += 1
        for a in range(j, k):
            left.discard((i, a))
        runs.append(("V", i, j, k - j))
    return runs


def walls(acc):
    rng = rnd_for(22)
    n = 0
    for (d, i, j, ln) in wall_runs():
        Lr = ln * 0.5
        x0, y0 = i * 0.5, j * 0.5
        ncourse = int(round(WALL_H / COURSE))
        for c in range(ncourse):
            nb = max(int(round(Lr / rng.uniform(0.62, 0.9))), 1)
            cuts = np.linspace(0, Lr, nb + 1)
            cuts[1:-1] += rng.uniform(-0.09, 0.09, nb - 1)
            if c % 2 == 1 and nb >= 2:
                cuts[1:-1] += (Lr / nb) * 0.5 * (1 if rng.random() < 0.5 else -1) * 0.6
                cuts = np.sort(np.clip(cuts, 0, Lr))
                cuts[0], cuts[-1] = 0, Lr
            for a, b in zip(cuts[:-1], cuts[1:]):
                if b - a < 0.12:
                    continue
                g = 0.02
                sz = (b - a - g, T - g + rng.uniform(-0.03, 0.0), COURSE - g)
                cx = a + (b - a) / 2
                p = geo.cbox(sz, 0.035)
                if d == "H":
                    M = geo.T(x0 + cx, y0 + T / 2, c * COURSE + COURSE / 2)
                else:
                    M = geo.T(x0 + T / 2, y0 + cx, c * COURSE + COURSE / 2) @ geo.R("z", math.pi / 2)
                add(acc, p, M=M, kind="wall", stage=1, course=c, rnd=rng.random())
                n += 1
    return n


# ------------------------------------------------------------------ arches at the door openings
OPENINGS = [  # (x, y, axis) centre of the opening on the room boundary; axis = direction of travel
    (-0.25, 5.0, "x"), (8.0, 5.0, "x"), (14.0, 5.0, "x"), (18.0, 9.0, "y"), (18.0, 12.0, "y"), (18.0, 18.0, "y"), (18.0, 19.0, "y"),
]


def arches(acc):
    rng = rnd_for(23)
    n = 0
    for (x, y, ax) in OPENINGS:
        R_in, R_out, depth = 1.0, 1.36, 0.56
        spring = 1.05
        nv = 9
        rot = geo.R("z", 0.0) if ax == "y" else geo.R("z", math.pi / 2)
        base = geo.T(x, y, 0) @ rot
        for k in range(nv):
            a0 = math.pi * k / nv
            a1 = math.pi * (k + 1) / nv
            pts = [(R_in * math.cos(a0), R_in * math.sin(a0)), (R_out * math.cos(a0), R_out * math.sin(a0)),
                   (R_out * math.cos(a1), R_out * math.sin(a1)), (R_in * math.cos(a1), R_in * math.sin(a1))]
            pr = geo.prism(np.array(pts)[::-1] if False else np.array(pts), -depth / 2, depth / 2)
            # prism is in XY extruded along Z; stand it up: X stays, Y -> Z, Z -> -Y
            Mx = base @ geo.T(0, 0, spring) @ np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
            add(acc, pr, M=Mx, kind="arch", stage=2, rnd=rng.random(), key=(k == nv // 2))
            n += 1
        for sx in (-1, 1):
            for c in range(3):
                p = geo.cbox((0.36, depth + 0.06, spring / 3 - 0.02), 0.03)
                add(acc, p, M=base @ geo.T(sx * (R_in + 0.18), 0, (c + 0.5) * spring / 3), kind="arch", stage=2, rnd=rng.random())
                n += 1
    return n


# ------------------------------------------------------------------ stairs, pillars
def stairs(acc):
    x0, y0, x1, y1 = L.ROOMS["stairs"]
    nst = 8
    rise, run = 1.6 / nst, (x1 - x0) / nst
    n = 0
    for k in range(nst):
        h = 1.6 - k * rise
        p = geo.cbox((run - 0.015, (y1 - y0) - 0.03, h + 0.16), 0.03)
        add(acc, p, M=geo.T(x0 + (k + 0.5) * run, (y0 + y1) / 2, (h - 0.16) / 2), kind="stair", stage=0, rnd=0.3 + 0.05 * k)
        n += 1
    p = geo.cbox((2.4, (y1 - y0) - 0.03, 1.76), 0.04)
    add(acc, p, M=geo.T(x0 - 1.2, (y0 + y1) / 2, 0.72), kind="stair", stage=0, rnd=0.5)
    return n + 1


def pillars(acc):
    rng = rnd_for(24)
    n = 0
    for (x, y) in L.PILLARS:
        add(acc, geo.cbox((0.95, 0.95, 0.26), 0.04), M=geo.T(x, y, 0.13), kind="pillar", stage=2, rnd=rng.random())
        nd = 5
        hd = (WALL_H - 0.26 - 0.3) / nd
        for k in range(nd):
            p = geo.lathe([(0.33, 0.0), (0.345, 0.03), (0.345, hd - 0.05), (0.33, hd - 0.02)], 20, close=True)
            add(acc, p, M=geo.T(x, y, 0.26 + k * hd) @ geo.R("z", rng.uniform(0, 6.28)), kind="pillar", stage=2, rnd=rng.random())
        add(acc, geo.cbox((0.9, 0.9, 0.3), 0.05), M=geo.T(x, y, WALL_H - 0.15), kind="pillar", stage=2, rnd=rng.random())
        n += nd + 2
    return n


# ------------------------------------------------------------------ lava room
def lava_room(acc):
    rng = rnd_for(25)
    lx0, ly0, lx1, ly1 = L.LAVA
    bx0, by0, bx1, by1 = L.BRIDGE
    n = 0
    # rough rocks along both banks
    for yb, sgn in ((ly0, 1), (ly1, -1)):
        x = lx0
        while x < lx1 - 0.05:
            w = rng.uniform(0.45, 0.95)
            w = min(w, lx1 - x)
            dp = rng.uniform(0.3, 0.5)
            h = 0.62 + rng.uniform(-0.05, 0.06)
            p = geo.cbox((w - 0.02, dp, h), 0.06)
            M = geo.T(x + w / 2, yb + sgn * (dp / 2 - 0.08), -h / 2 + 0.01) @ geo.R("z", rng.uniform(-0.12, 0.12)) @ geo.R("x", rng.uniform(-0.1, 0.1))
            add(acc, p, M=M, mat=ROCK, kind="rock", stage=1, rnd=rng.random())
            x += w
            n += 1
    # islands of cooled rock in the lava
    for k in range(9):
        x = rng.uniform(lx0 + 0.6, lx1 - 0.6)
        if bx0 - 0.5 < x < bx1 + 0.5:
            continue
        y = rng.uniform(ly0 + 0.5, ly1 - 0.5)
        s = rng.uniform(0.25, 0.55)
        p = geo.cbox((s, s * rng.uniform(0.7, 1.3), 0.3), 0.08)
        add(acc, p, M=geo.T(x, y, -0.47) @ geo.R("z", rng.uniform(0, 3.1)) @ geo.R("x", rng.uniform(-0.25, 0.25)), mat=ROCK, kind="rock", stage=1, rnd=rng.random())
        n += 1
    # bridge: two ribs and deck stones
    cxb = (bx0 + bx1) / 2
    span = by1 - by0
    for sx in (-0.82, 0.82):
        for k in range(8):
            a0, a1 = math.pi * k / 8, math.pi * (k + 1) / 8
            Rr = span / 2 + 0.05
            pts = [((Rr - 0.3) * math.cos(a0), (Rr - 0.3) * math.sin(a0) * 0.42), (Rr * math.cos(a0), Rr * math.sin(a0) * 0.42 + 0.0),
                   (Rr * math.cos(a1), Rr * math.sin(a1) * 0.42), ((Rr - 0.3) * math.cos(a1), (Rr - 0.3) * math.sin(a1) * 0.42)]
            pr = geo.prism(np.array(pts), -0.17, 0.17)
            Mx = geo.T(cxb + sx, (by0 + by1) / 2, -0.62) @ geo.R("z", math.pi / 2) @ np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
            add(acc, pr, M=Mx, kind="bridge", stage=2, rnd=rng.random())
            n += 1
    nd = 6
    for k in range(nd):
        yy = by0 + (k + 0.5) * span / nd
        z = -0.02 + 0.1 * math.sin(math.pi * (k + 0.5) / nd)
        p = geo.cbox((bx1 - bx0 - 0.04, span / nd - 0.02, 0.2), 0.035)
        add(acc, p, M=geo.T(cxb, yy, z - 0.1), kind="bridge", stage=2, rnd=rng.random())
        n += 1
    for sx in (-1, 1):
        for yy in (by0 + 0.12, (by0 + by1) / 2, by1 - 0.12):
            p = geo.cbox((0.2, 0.2, 0.75), 0.03)
            add(acc, p, M=geo.T(cxb + sx * ((bx1 - bx0) / 2 - 0.1), yy, 0.37), kind="bridge", stage=2, rnd=rng.random())
            add(acc, geo.sphere(0.13, 12, 8), M=geo.T(cxb + sx * ((bx1 - bx0) / 2 - 0.1), yy, 0.84), mat=IRON, kind="bridge", stage=3, rnd=rng.random())
            n += 2
    return n


def ceiling(acc):
    """Slabs and beams that close each room before the camera goes in."""
    rng = rnd_for(26)
    n = 0
    for name in L.ORDER:
        x0, y0, x1, y1 = L.ROOMS[name]
        if name == "stairs":
            continue
        horiz = (x1 - x0) >= (y1 - y0)
        ln = (x1 - x0) if horiz else (y1 - y0)
        wd = (y1 - y0) if horiz else (x1 - x0)
        nb = max(int(round(ln / 2.0)), 1)
        for k in range(nb + 1):
            u = k / nb
            c = ln * u
            p = geo.cbox((0.42, wd + 2 * T - 0.04, 0.42), 0.04)
            M = geo.T(x0 + c, (y0 + y1) / 2, WALL_H + 0.21) if horiz else geo.T((x0 + x1) / 2, y0 + c, WALL_H + 0.21) @ geo.R("z", math.pi / 2)
            add(acc, p, M=M, mat=WOOD, kind="beam", stage=5, room=name, rnd=rng.random())
            n += 1
        ns = max(int(round(ln / 1.0)), 1)
        for k in range(ns):
            c = (k + 0.5) * ln / ns
            p = geo.cbox((ln / ns - 0.03, wd + 2 * T - 0.02, 0.2), 0.03)
            M = geo.T(x0 + c, (y0 + y1) / 2, WALL_H + 0.52) if horiz else geo.T((x0 + x1) / 2, y0 + c, WALL_H + 0.52) @ geo.R("z", math.pi / 2)
            add(acc, p, M=M, kind="ceil", stage=5, room=name, rnd=rng.random())
            n += 1
    return n


# ------------------------------------------------------------------ torches, braziers, props
DIRS = {"E": (1, 0), "W": (-1, 0), "N": (0, 1), "S": (0, -1)}


def torches(acc):
    """Wall brackets and sticks. Returns flame anchors: (x, y, z, scale, room)."""
    rng = rnd_for(31)
    flames = []
    for (x, y, f) in L.TORCHES:
        dx, dy = DIRS[f]
        ang = math.atan2(dy, dx)
        base = geo.T(x, y, 1.42) @ geo.R("z", ang)
        add(acc, geo.cbox((0.07, 0.2, 0.3), 0.012), M=base @ geo.T(0.035, 0, 0), mat=IRON, kind="torch", stage=3, rnd=rng.random())
        add(acc, geo.torus(0.062, 0.016, 14, 6), M=base @ geo.T(0.15, 0, 0.06) @ geo.R("y", 0.42), mat=IRON, kind="torch", stage=3, rnd=rng.random())
        stick = geo.frustum(0.034, 0.052, 0.56, 10)
        Ms = base @ geo.T(0.06, 0, -0.14) @ geo.R("y", 0.42)
        add(acc, stick, M=Ms, mat=WOOD, kind="torch", stage=3, rnd=rng.random())
        head = geo.lathe([(0.052, 0.0), (0.075, 0.03), (0.07, 0.1), (0.04, 0.13)], 10, close=True)
        add(acc, head, M=Ms @ geo.T(0, 0, 0.54), mat=ROCK, kind="torch", stage=3, rnd=rng.random())
        tip = geo.apply(Ms, np.array([[0.0, 0.0, 0.66]]))[0]
        room = L.room_of(int(math.floor(x + dx * 0.5)), int(math.floor(y + dy * 0.5))) or "entry"
        flames.append((float(tip[0]), float(tip[1]), float(tip[2]), 1.0, room))
    return flames


def braziers(acc):
    rng = rnd_for(32)
    flames = []
    for (x, y) in L.BRAZIERS:
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.3
            P = [(0.3 * math.cos(a), 0.3 * math.sin(a), 0.0), (0.1 * math.cos(a), 0.1 * math.sin(a), 0.72)]
            add(acc, geo.tube(P, 0.028, 6), M=geo.T(x, y, 0), mat=IRON, kind="brazier", stage=3, rnd=rng.random())
        bowl = geo.lathe([(0.02, 0.7), (0.2, 0.72), (0.34, 0.86), (0.37, 0.98), (0.33, 0.98), (0.2, 0.84), (0.02, 0.8)], 20)
        add(acc, bowl, M=geo.T(x, y, 0), mat=IRON, kind="brazier", stage=3, rnd=rng.random())
        for k in range(12):
            a = rng.uniform(0, 6.28)
            r = rng.uniform(0, 0.24)
            add(acc, geo.sphere(rng.uniform(0.045, 0.075), 8, 6), M=geo.T(x + r * math.cos(a), y + r * math.sin(a), 0.93), mat=6, kind="coal", stage=3, rnd=rng.random())
        room = L.room_of(int(math.floor(x)), int(math.floor(y))) or "hall"
        flames.append((x, y, 1.02, 2.3, room))
    return flames


def barrel():
    prof = [(0.0, 0.0), (0.24, 0.0), (0.275, 0.12), (0.3, 0.33), (0.3, 0.47), (0.275, 0.68), (0.24, 0.8), (0.0, 0.8)]
    return geo.lathe(prof, 18)


def props(acc):
    rng = rnd_for(33)
    for (x, y) in L.BARRELS:
        M = geo.T(x, y, 0.0) @ geo.R("z", rng.uniform(0, 6.28))
        add(acc, barrel(), M=M, mat=WOOD, kind="prop", stage=3, rnd=rng.random())
        for z in (0.13, 0.4, 0.67):
            r = 0.282 if z != 0.4 else 0.305
            add(acc, geo.tube_ring(r - 0.004, r + 0.012, 0.045, 18, z0=z - 0.022), M=M, mat=IRON, kind="prop", stage=3, rnd=rng.random())
    for (x, y, a) in L.CRATES:
        M = geo.T(x, y, 0.0) @ geo.R("z", a)
        s = 0.62
        add(acc, geo.cbox((s, s, s), 0.02), M=M @ geo.T(0, 0, s / 2), mat=WOOD, kind="prop", stage=3, rnd=rng.random())
        for sx in (-1, 1):
            for sy in (-1, 1):
                add(acc, geo.cbox((0.07, 0.07, s + 0.03), 0.01), M=M @ geo.T(sx * s / 2, sy * s / 2, s / 2), mat=WOOD, kind="prop", stage=3, rnd=rng.random())
    # chains hanging in the pillar hall
    for (x, y) in ((18.0, 2.2), (16.6, 7.6), (15.2, 3.4), (20.8, 6.4)):
        for k in range(7):
            M = geo.T(x, y, WALL_H - 0.1 - k * 0.15) @ geo.R("z", (k % 2) * math.pi / 2) @ geo.R("x", math.pi / 2)
            add(acc, geo.torus(0.055, 0.014, 10, 5), M=M, mat=IRON, kind="prop", stage=3, rnd=rng.random())
    # bones on the floor of the trap corridor
    for k in range(14):
        x, y = rng.uniform(8.6, 13.4), rng.choice([rng.uniform(4.1, 4.5), rng.uniform(5.5, 5.9)])
        a = rng.uniform(0, 3.14)
        P = [(-0.11 * math.cos(a), -0.11 * math.sin(a), 0.03), (0.11 * math.cos(a), 0.11 * math.sin(a), 0.03)]
        add(acc, geo.tube(P, 0.016, 6), M=geo.T(x, y, 0.01), mat=7, kind="prop", stage=3, rnd=rng.random())
        for e in (-1, 1):
            add(acc, geo.sphere(0.026, 8, 6), M=geo.T(x + e * 0.11 * math.cos(a), y + e * 0.11 * math.sin(a), 0.04), mat=7, kind="prop", stage=3, rnd=rng.random())


# ------------------------------------------------------------------ vault
def chest_body():
    return geo.cbox((0.95, 0.6, 0.46), 0.02, c=(0, 0, 0.23))


def chest_lid():
    """Half-barrel lid; hinge line along X at y = +0.3, z = 0 (local)."""
    pts = [(0.3 * math.cos(a), 0.3 * math.sin(a)) for a in np.linspace(0, math.pi, 9)]
    pr = geo.prism(np.array(pts), -0.475, 0.475)
    # prism in XY -> lid across Y, up Z, length along X
    Mx = np.array([[0, 0, 1, 0], [1, 0, 0, -0.3], [0, 1, 0, 0], [0, 0, 0, 1.0]])
    return geo.xf(pr, Mx)


UP = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])


def vault(acc):
    rng = rnd_for(34)
    px, py = L.PEDESTAL
    tiers = ((1.5, 0.22), (1.15, 0.22), (0.8, 0.5))
    z = 0.0
    for (s, h) in tiers:
        add(acc, geo.cbox((s, s, h), 0.04), M=geo.T(px, py, z + h / 2), kind="pedestal", stage=3, rnd=rng.random())
        z += h
    lids = []
    for (x, y, a) in L.CHESTS:
        M = geo.T(x, y, 0.0) @ geo.R("z", a)
        add(acc, chest_body(), M=M, mat=WOOD, kind="chest", stage=3, rnd=rng.random())
        for sx in (-0.36, 0.0, 0.36):
            add(acc, geo.cbox((0.07, 0.63, 0.48), 0.008), M=M @ geo.T(sx, 0, 0.235), mat=IRON, kind="chest", stage=3, rnd=rng.random())
        add(acc, geo.cbox((0.12, 0.05, 0.14), 0.01), M=M @ geo.T(0, -0.31, 0.36), mat=GOLD, kind="chest", stage=3, rnd=rng.random())
        lids.append((x, y, a))
    # goblets around the piles and a few swords stuck in the gold
    for k in range(9):
        pile = L.COIN_PILES[k % len(L.COIN_PILES)]
        a = rng.uniform(0, 6.28)
        r = pile[2] * rng.uniform(0.75, 1.05)
        x, y = pile[0] + r * math.cos(a), pile[1] + r * math.sin(a)
        if not (14.3 < x < 21.7 and 19.3 < y < 24.7):
            continue
        gob = geo.lathe([(0.0, 0.0), (0.1, 0.0), (0.11, 0.02), (0.025, 0.05), (0.02, 0.17), (0.09, 0.22), (0.115, 0.33), (0.1, 0.33), (0.075, 0.24), (0.0, 0.2)], 14)
        M = geo.T(x, y, 0.02)
        if rng.random() < 0.4:
            M = M @ geo.T(0, 0, 0.1) @ geo.R("x", math.pi / 2 + rng.uniform(-0.2, 0.2)) @ geo.R("z", rng.uniform(0, 6.28))
        add(acc, gob, M=M, mat=GOLD, kind="loot", stage=4, rnd=rng.random())
    for (x, y) in ((17.1, 24.3), (19.2, 24.5), (15.6, 24.4)):
        M = geo.T(x, y, 0.55) @ geo.R("z", rng.uniform(0, 3.14)) @ geo.R("y", rng.uniform(0.25, 0.5))
        blade = geo.prism(np.array([(-0.045, 0.0), (0.045, 0.0), (0.03, 1.0), (0.0, 1.12), (-0.03, 1.0)]), -0.012, 0.012)
        add(acc, geo.xf(blade, UP), M=M, mat=IRON, kind="loot", stage=4, rnd=0.9)
        add(acc, geo.cbox((0.34, 0.05, 0.05), 0.012), M=M, mat=GOLD, kind="loot", stage=4, rnd=rng.random())
        add(acc, geo.cyl(0.022, 0.22, 8, z0=-0.24), M=M, mat=WOOD, kind="loot", stage=4, rnd=rng.random())
        add(acc, geo.sphere(0.04, 10, 6), M=M @ geo.T(0, 0, -0.27), mat=GOLD, kind="loot", stage=4, rnd=rng.random())
    return lids


def coin_piles():
    """Instance data for the coins: positions, euler rotations, pile index. Plus the gold mounds under them."""
    rng = rnd_for(35)
    pos, rot, pid = [], [], []
    mounds = []
    for k, (x, y, R, H) in enumerate(L.COIN_PILES):
        n = int(1500 * (R * R + R * H) / 3.2)
        r = R * np.sqrt(rng.random(n)) * 1.04
        a = rng.uniform(0, 2 * math.pi, n)
        z = H * np.clip(1 - r / R, 0, 1) ** 1.15 + 0.012 + rng.uniform(0, 0.035, n)
        px_, py_ = x + r * np.cos(a), y + r * np.sin(a)
        ok = (px_ > 14.12) & (px_ < 21.88) & (py_ > 19.12) & (py_ < 24.88)
        slope = math.atan2(H, R)
        tilt = np.where(r < R, slope, 0.0)
        pos.append(np.stack([px_, py_, z], 1)[ok])
        rot.append(np.stack([tilt * np.sin(a) + rng.normal(0, 0.3, n), -tilt * np.cos(a) + rng.normal(0, 0.3, n), rng.uniform(0, 6.28, n)], 1)[ok])
        pid.append(np.full(int(ok.sum()), k))
        mounds.append((x, y, R, H))
    n = 900
    px_, py_ = rng.uniform(14.2, 21.8, n), rng.uniform(19.2, 24.8, n)
    pos.append(np.stack([px_, py_, np.full(n, 0.02)], 1))
    rot.append(np.stack([rng.normal(0, 0.08, n), rng.normal(0, 0.08, n), rng.uniform(0, 6.28, n)], 1))
    pid.append(np.full(n, len(L.COIN_PILES)))
    return np.concatenate(pos), np.concatenate(rot), np.concatenate(pid), mounds


def mound(R, H, n=28):
    prof = [(R * 1.0, 0.0)] + [(R * (1 - u), H * u ** 0.87) for u in np.linspace(0.08, 0.97, 9)] + [(0.0, H)]
    return geo.lathe(prof, n)


# ------------------------------------------------------------------ mechanisms (separate objects, local pivots)
def pendulum():
    """Pivot at the origin, hangs along -Z; swings about the X axis (the corridor axis)."""
    rod = geo.cyl(0.03, 1.55, 8, z0=-1.55)
    pts = []
    for a in np.linspace(math.radians(200), math.radians(340), 15):
        pts.append((0.62 * math.cos(a), 0.62 * math.sin(a)))
    for a in np.linspace(math.radians(330), math.radians(210), 13):
        pts.append((0.5 * math.cos(a), 0.5 * math.sin(a) - 0.2))
    blade = geo.prism(np.array(pts), -0.02, 0.02)
    stand = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, -1.45], [0, 0, 0, 1.0]])
    hub = geo.xf(geo.cyl(0.1, 0.16, 12, z0=-0.08), geo.R("y", math.pi / 2))
    return dict(rod=geo.join(rod, hub), blade=geo.xf(blade, stand))


def portcullis():
    """Local origin at the bottom centre; spans x in [-1, 1], rises along Z."""
    bars = []
    for k in range(7):
        x = -0.84 + k * 0.28
        bars.append(geo.xf(geo.cyl(0.04, 2.1, 8, z0=0.1), geo.T(x, 0, 0)))
        bars.append(geo.xf(geo.frustum(0.0, 0.04, 0.1, 8), geo.T(x, 0, 0.0)))
    for z in (0.5, 1.1, 1.7, 2.2):
        bars.append(geo.cbox((1.96, 0.05, 0.09), 0.012, c=(0, 0, z)))
    return geo.join(*bars)


def door_leaf(side):
    """Hinge at the local origin, leaf extends to +x for side = 1 (to -x for -1). 1.0 wide, 2.05 tall."""
    parts_w, parts_i = [], []
    for k in range(5):
        parts_w.append(geo.cbox((0.19, 0.11, 2.05), 0.012, c=(side * (0.1 + k * 0.2), 0, 1.025)))
    for z in (0.35, 1.7):
        parts_i.append(geo.cbox((1.0, 0.14, 0.11), 0.012, c=(side * 0.5, 0, z)))
        for k in range(5):
            parts_i.append(geo.xf(geo.sphere(0.028, 8, 5), geo.T(side * (0.1 + k * 0.2), -0.075, z)))
    parts_i.append(geo.xf(geo.torus(0.09, 0.016, 14, 6), geo.T(side * 0.82, -0.085, 1.05) @ geo.R("x", math.pi / 2)))
    return dict(wood=geo.join(*parts_w), iron=geo.join(*parts_i))


def crystal():
    top = geo.frustum(0.16, 0.0, 0.36, 6, z0=0.0, smooth=False)
    bot = geo.xf(geo.frustum(0.16, 0.0, 0.2, 6, smooth=False), geo.R("x", math.pi))
    return geo.join(top, bot)


def spike():
    return geo.frustum(0.06, 0.0, 0.62, 8)


def d20():
    t = (1 + 5 ** 0.5) / 2
    V = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
                  (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float)
    V /= np.linalg.norm(V[0])
    F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
                  (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    return geo.prim(V[F].reshape(-1, 3), [(np.arange(60).reshape(20, 3), False)])
