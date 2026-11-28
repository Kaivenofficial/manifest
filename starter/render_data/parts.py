"""WHEEL parts: the smallest complete MANIFEST build. One line of input (plan.json) becomes a Ferris wheel
at 1:100. Plain numpy, no Blender: every add() is one flying part with its group and its landing second.

Model units are metres. The wheel stands in the XZ plane, the axle runs along Y, the camera sits at -Y.
Two meshes: "static" (deck, legs) and "wheel" (hub, spokes, rims, bulbs; modelled around the hub so the
whole object can turn). The cabins are separate so they can hang upright while the wheel turns.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", "kit"))  # for a plain "python parts.py"; the scene puts its own kit first
import geo  # noqa: E402

PLAN = json.load(open(os.path.join(HERE, "plan.json"), encoding="utf-8"))
SPEC = PLAN["spec"]
SC = 1.0 / SPEC["scale"]
R = SPEC["radius_m"] * SC  # wheel radius in model metres
NS, NC, NB = SPEC["spokes"], SPEC["cabins"], SPEC["bulbs_per_spoke"]
DECK_Z = 0.006
HZ = R + 0.036  # hub height above the table: the lowest cabin clears the deck by 6 mm
WY = 0.02  # half the distance between the two rims
FOOT_X, FOOT_Y = 0.08, 0.04
GROUPS = {g["key"]: g for g in PLAN["groups"]}
RNG = np.random.default_rng(7)

WHITE, STEEL, DARK, RED, GOLD, DECK, CREAM = ((0.82, 0.83, 0.85), (0.5, 0.52, 0.55), (0.05, 0.055, 0.06), (0.6, 0.07, 0.05),
                                              (0.83, 0.6, 0.22), (0.5, 0.52, 0.56), (0.85, 0.8, 0.66))
CABIN_COLS = [(0.62, 0.07, 0.05), (0.04, 0.38, 0.42), (0.85, 0.58, 0.08), (0.07, 0.18, 0.5)]
WARM = (1.0, 0.74, 0.4)


def when(group, u):
    """Landing second of a part: u in 0..1 runs through the group's window from the plan."""
    g = GROUPS[group]
    return g["t0"] + 0.06 + min(max(u, 0.0), 1.0) * (g["t1"] - g["t0"] - 0.12)


def y_cyl(r, length, n=16):
    """Cylinder along Y, centred on the origin."""
    return geo.xf(geo.cyl(r, length, n, z0=-length / 2), geo.R("x", -math.pi / 2))


class Kit:
    def __init__(self):
        self.acc = geo.MeshAcc()

    def add(self, p, group, u, col, off=(0.0, 0.03, 0.12), M=None, dur=0.4, spin=1.0, metal=0.0, glow=0.0, along=0.0, spoke=0.0, s0=0.3):
        t = when(group, u)
        V = p["V"] if M is None else geo.apply(M, p["V"])
        info = dict(group=group, t=float(t), off=[float(v) for v in off], dur=float(dur), spin=float(spin), s0=float(s0),
                    c=[float(v) for v in V.mean(0)])
        return self.acc.add(p, M=M, info=info, land=float(t), col=np.asarray(col, np.float32), metal=float(metal), glow=float(glow),
                            along=float(along), spoke=float(spoke), rnd=float(RNG.random()))


def rim_point(a, r=None, y=0.0):
    r = R if r is None else r
    return np.array([r * math.cos(a), y, r * math.sin(a)])


def base(k):
    k.add(geo.rbox(0.31, 0.17, DECK_Z, 0.014, ch=0.001), "base", 0.0, DECK, off=(0.0, 0.0, -0.02), dur=0.5, spin=0.0, s0=0.15)
    n = 0
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.add(geo.cbox((0.034, 0.03, 0.004), 0.0008, c=(sx * FOOT_X, sy * FOOT_Y, DECK_Z + 0.002)), "base", 0.15 + 0.04 * n, DARK, metal=0.6)
            n += 1
    for j in range(3):
        k.add(geo.cbox((0.06, 0.012, 0.002 * (3 - j)), 0.0004, c=(-0.085, -0.091 - 0.012 * j, 0.001 * (3 - j))), "base", 0.3 + 0.05 * j, DECK)
    posts = []
    for sy in (-1, 1):
        for i in range(12):
            x = -0.143 + 0.026 * i
            if sy < 0 and -0.12 < x < -0.05:
                continue  # the gate above the steps
            posts.append((x, sy * 0.078))
    for i in range(1, 5):
        for sx in (-1, 1):
            posts.append((sx * 0.148, -0.078 + 0.0312 * i))
    for j, (x, y) in enumerate(posts):
        k.add(geo.cyl(0.0011, 0.013, 8, z0=DECK_Z), "base", 0.4 + 0.45 * j / len(posts), WHITE, M=geo.T(x, y, 0.0), off=(0.0, 0.0, 0.07), dur=0.3)
    rails = [((-0.143, 0.078), (0.143, 0.078)), ((-0.04, -0.078), (0.143, -0.078)), ((-0.148, -0.078), (-0.148, 0.078)), ((0.148, -0.078), (0.148, 0.078))]
    for j, (a, b) in enumerate(rails):
        k.add(geo.tube([(a[0], a[1], DECK_Z + 0.0125), (b[0], b[1], DECK_Z + 0.0125)], 0.0008, 6), "base", 0.86 + 0.03 * j, WHITE, off=(0.0, 0.0, 0.06), spin=0.0)
    k.add(geo.cbox((0.024, 0.022, 0.028), 0.001, c=(0.118, -0.05, DECK_Z + 0.014)), "base", 0.93, RED)
    k.add(geo.xf(geo.frustum(0.021, 0.004, 0.011, 4, z0=DECK_Z + 0.028), geo.R("z", math.pi / 4)), "base", 0.97, CREAM)
    k.add(geo.cbox((0.036, 0.024, 0.02), 0.0015, c=(0.118, 0.052, DECK_Z + 0.01)), "base", 1.0, STEEL, metal=0.7)  # the drive, clear of the cabins


def legs(k):
    hub = np.array([0.0, 0.0, HZ])
    n = 0
    for sy in (-1, 1):
        y = sy * FOOT_Y
        for sx in (-1, 1):
            foot = np.array([sx * FOOT_X, y, DECK_Z + 0.004])
            top = np.array([sx * 0.006, y, HZ])
            k.add(geo.tube([foot, top], 0.0036, 10), "legs", 0.1 * n, WHITE, off=(sx * 0.1, 0.0, 0.06), dur=0.5, spin=0.4, metal=0.3)
            n += 1
        a = np.array([-FOOT_X * 0.5, y, DECK_Z + 0.004 + (HZ - DECK_Z) * 0.5])
        k.add(geo.tube([a, a * [-1, 1, 1]], 0.0016, 8), "legs", 0.45 + 0.05 * (sy > 0), WHITE, spin=0.0, metal=0.3)
        k.add(geo.cbox((0.022, 0.012, 0.016), 0.0012, c=(0.0, y, HZ)), "legs", 0.8 + 0.05 * (sy > 0), RED)
    for sx in (-1, 1):
        # one low tie per side: anything higher would cross the ring the cabins sweep
        f = 0.08
        p = np.array([sx * FOOT_X * (1 - f) + sx * 0.006 * f, 0.0, DECK_Z + 0.004 + (HZ - DECK_Z - 0.004) * f])
        k.add(geo.tube([p + [0, -FOOT_Y, 0], p + [0, FOOT_Y, 0]], 0.0014, 8), "legs", 0.62 + 0.06 * (sx > 0), WHITE, spin=0.0, metal=0.3)
    k.add(geo.xf(y_cyl(0.0055, 2 * FOOT_Y + 0.02), geo.T(*hub)), "legs", 1.0, STEEL, off=(0.0, 0.2, 0.0), dur=0.5, spin=0.0, metal=0.9, s0=1.0)


def wheel(k):
    """Everything here is modelled around the hub (the origin), so the object can rotate about Y."""
    k.add(y_cyl(0.012, 2 * WY + 0.008, 24), "wheel", 0.0, RED, off=(0.0, -0.2, 0.0), dur=0.5, spin=0.0, s0=0.2)
    for sy in (-1, 1):
        k.add(geo.xf(y_cyl(0.017, 0.002, 28), geo.T(0.0, sy * (WY + 0.005), 0.0)), "wheel", 0.04, GOLD, off=(0.0, sy * 0.15, 0.0), spin=0.0, metal=1.0)
    for i in range(NS):
        a = 2 * math.pi * i / NS
        a2 = 2 * math.pi * (i + 1) / NS
        u = i / NS
        out = (math.cos(a) * 0.08, 0.02, math.sin(a) * 0.08 + 0.05)
        for sy in (-1, 1):
            y = sy * WY
            k.add(geo.tube([rim_point(a, 0.012, y), rim_point(a, R, y)], 0.0009, 6), "wheel", 0.08 + 0.5 * u, WHITE, off=out, dur=0.35, metal=0.3)
            k.add(geo.tube([rim_point(a, R, y), rim_point(a2, R, y)], 0.0017, 8), "wheel", 0.3 + 0.5 * u, WHITE, off=out, dur=0.35, metal=0.3)
            k.add(geo.tube([rim_point(a, 0.55 * R, y), rim_point(a2, 0.55 * R, y)], 0.0008, 6), "wheel", 0.2 + 0.5 * u, WHITE, off=out, dur=0.35, metal=0.3)
        k.add(geo.tube([rim_point(a, R, -WY), rim_point(a, R, WY)], 0.0011, 6), "wheel", 0.42 + 0.56 * u, STEEL, off=out, dur=0.3, metal=0.8)


def bulbs(k, static):
    ball = geo.sphere(0.0017, 8, 6)
    for i in range(NS):
        a = 2 * math.pi * i / NS
        for j in range(NB):
            f = 0.22 + 0.76 * j / (NB - 1)
            for sy in (-1, 1):
                p = rim_point(a, f * R, sy * (WY + 0.0022))
                k.add(ball, "bulbs", 0.9 * (0.55 * f + 0.45 * i / NS), WARM, M=geo.T(*p), off=(0.0, sy * 0.05, 0.06), dur=0.25, spin=0.0, glow=1.0,
                      along=f, spoke=i / NS, s0=0.2)
    lamp = geo.sphere(0.0028, 10, 6)
    for j, (x, y) in enumerate([(-0.143, -0.078), (0.143, -0.078), (-0.143, 0.078), (0.143, 0.078), (0.0, 0.078), (-0.04, -0.078)]):
        static.add(geo.cyl(0.001, 0.03, 8, z0=DECK_Z), "bulbs", 0.9 + 0.012 * j, DARK, M=geo.T(x, y, 0.0), off=(0.0, 0.0, 0.08), dur=0.3, spin=0.0)
        static.add(lamp, "bulbs", 0.93 + 0.012 * j, WARM, M=geo.T(x, y, DECK_Z + 0.032), off=(0.0, 0.0, 0.08), dur=0.3, spin=0.0, glow=1.0, along=1.0,
                   spoke=j / 6)


def cabin(col):
    """One cabin, hanging below its pivot (the origin)."""
    acc = geo.MeshAcc()
    for sy in (-1, 1):
        acc.add(geo.tube([(0, sy * 0.0078, 0.0), (0, sy * 0.0078, -0.0085)], 0.0006, 6), part=0, col=np.asarray(DARK, np.float32), metal=0.6)
    acc.add(geo.rbox(0.019, 0.0175, 0.0026, 0.004, ch=0.0006, z0=-0.011), part=0, col=np.asarray(CREAM, np.float32), metal=0.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            acc.add(geo.tube([(sx * 0.0072, sy * 0.0066, -0.011), (sx * 0.0072, sy * 0.0066, -0.0165)], 0.0005, 6), part=0,
                    col=np.asarray(DARK, np.float32), metal=0.6)
    acc.add(geo.rbox(0.018, 0.0165, 0.0075, 0.004, ch=0.0008, z0=-0.024), part=0, col=np.asarray(col, np.float32), metal=0.0)
    return acc.arrays()


def cabins():
    out = []
    for i in range(NC):
        a = 2 * math.pi * i / NC
        out.append(dict(angle=a, t=when("cabins", i / (NC - 1)), A=cabin(CABIN_COLS[i % len(CABIN_COLS)]), off=(0.0, -0.04, 0.1)))
    return out


def facts(n_parts):
    return dict(parts=int(n_parts), cabins=NC, spokes=NS, bulbs=2 * NS * NB + 6, radius_m=SPEC["radius_m"], turn_s=SPEC["turn_s"],
                height_m=round((HZ + R) / SC, 1))


def build():
    static, wh = Kit(), Kit()
    base(static)
    legs(static)
    wheel(wh)
    bulbs(wh, static)
    cb = cabins()
    n = static.acc.nparts + wh.acc.nparts + len(cb)
    return dict(static=static.acc, wheel=wh.acc, cabins=cb, facts=facts(n))


if __name__ == "__main__":
    b = build()
    print(b["facts"], "static", b["static"].nparts, "wheel", b["wheel"].nparts, "cabins", len(b["cabins"]))
