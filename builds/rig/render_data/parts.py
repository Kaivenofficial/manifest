"""RIG geometry: a showcase PC built from a parts list. Units are metres, real scale.

Standard tower layout seen from the glass side: X runs from the rear (-) to the front (+),
Y from the glass side (-) to the motherboard side (+), Z up. The desk top is z = 0.
Static pieces go into one MeshAcc: every add() is one flying part with its own landing time,
start offset and spin. Things that keep moving (rotors, screws, lever, glass, cables) are
returned as specs and become actors in the scene.
"""
import math

import numpy as np

import geo

(PANEL, GLASS, PCB, ALU, BLK, STEEL, GOLD, RGB, COPPER, FIN, WHITE, CHIP, TAN, MESH, COOL, ACRY, RAD, GPCB) = range(18)
MAT_NAMES = ["PANEL", "GLASS", "PCB", "ALU", "BLK", "STEEL", "GOLD", "RGB", "COPPER", "FIN", "WHITE", "CHIP", "TAN", "MESH",
             "COOL", "ACRY", "RAD", "GPCB"]
RNG = np.random.default_rng(42)

# ------------------------------------------------------------------ fixed positions
CASE = dict(x0=-0.225, x1=0.225, y0=-0.11, y1=0.11, z0=0.016, z1=0.484)
Y_B = 0.0684  # component face of the motherboard
BX0, BZ0 = -0.211, 0.113  # rear bottom corner of the board
BW, BH = 0.244, 0.305
SHROUD_Z = 0.106
CPU_UV = (0.103, 0.238)
RAM_U = [0.147, 0.1565, 0.166, 0.1755]
RAM_V = 0.228
EPS_U = (0.048, 0.071)
GPU = dict(x0=-0.215, x1=0.095, z0=0.112, z1=0.247, y0=-0.058, y1=0.0)
GPU_FANS = [(-0.158, -0.058, 0.1795), (-0.057, -0.058, 0.1795), (0.044, -0.058, 0.1795)]
RES = dict(x=0.156, y=-0.045, r=0.026, z0=0.136, z1=0.283)
RES_P1 = (0.144, -0.057)
RES_P2 = (0.170, -0.045)
RAD_BOX = dict(x0=-0.2, x1=0.193, y0=-0.075, y1=0.045, z0=0.447, z1=0.474)
RAD_PA = (0.1845, -0.012)  # tube 2 goes in
RAD_PB = (0.1845, -0.045)  # tube 3 comes out
TOP_FANS = [(-0.126, -0.015, 0.4345), (-0.006, -0.015, 0.4345), (0.114, -0.015, 0.4345)]
FRONT_FANS = [(0.2075, 0.0, 0.168), (0.2075, 0.0, 0.29), (0.2075, 0.0, 0.412)]
REAR_FAN = (-0.1925, -0.039, 0.361)
PSU = dict(x0=-0.215, x1=-0.055, y0=-0.055, y1=0.095, z0=0.02, z1=0.102)
BUTTON = (0.2, -0.085, 0.484)
FAN_D = 0.025
FAN_R = 0.052
FAN_HUB = 0.019
BLADES = 9
SPEC = dict(cpu_w=170, gpu_w=450, rest_w=110, psu_w=1000)

# landing times of the build, seconds
T = dict(case=1.0, psu=1.95, shroud=2.15, top=2.4, front=2.55, standoff=2.5, board=3.0, comps=3.15, cpu=4.8, lever=4.85,
         block=5.15, ram=5.65, rad=6.55, fans=6.7, res=7.4, tubes=7.6, gpu=8.0, cables=9.0, power=10.3)

CPU_X, CPU_Z = BX0 + CPU_UV[0], BZ0 + CPU_UV[1]
BLOCK_TIP = 0.0424  # height of the fitting tips above the board
FIT_IN = (CPU_X, CPU_Z + 0.016)
FIT_OUT = (CPU_X, CPU_Z - 0.016)
HOLES = [(0.0065, 0.0125), (0.1235, 0.0125), (0.2375, 0.0125), (0.0065, 0.145), (0.1235, 0.145), (0.2375, 0.145),
         (0.0065, 0.2985), (0.1235, 0.2985), (0.2375, 0.2985)]
SCREW_HOLES = [0, 1, 2, 3, 4, 5, 8]  # the other two sit under the I/O shroud and the top heat sink


# ------------------------------------------------------------------ helpers
class Kit:
    def __init__(self):
        self.acc = geo.MeshAcc()
        self.order = 0

    def add(self, p, M=None, mat=BLK, t=1.0, off=(0.0, 0.0, 0.3), dur=0.4, spin=0.0, axis=None, group="case", rgb=0.0,
            gain=1.0, along=None, sync=None, s0=0.6, **kw):
        V = p["V"] if M is None else geo.apply(M, p["V"])
        self.order += 1
        info = dict(t=float(t), off=[float(v) for v in off], dur=float(dur), spin=float(spin), axis=axis, group=group,
                    order=self.order, sync=sync, s0=float(s0), mat=int(mat), c=[float(v) for v in V.mean(0)])
        info.update(kw)
        n = len(V)
        al = np.zeros(n, np.float32) if along is None else np.broadcast_to(np.asarray(along, np.float32), (n,)).copy()
        return self.acc.add(p, M=M, mat=mat, info=info, rnd=float(RNG.random()), rgb=float(rgb), gain=float(gain), along=al)


def on_board(u, v, h=0.0):
    """Board frame (u toward the front, v up, w out of the board) -> world."""
    M = np.eye(4)
    M[:3, 0] = (1, 0, 0)
    M[:3, 1] = (0, 0, 1)
    M[:3, 2] = (0, -1, 0)
    M[:3, 3] = (BX0 + u, Y_B - h, BZ0 + v)
    return M


def bx(su, sv, h, ch=0.0006):
    """Component box in the board frame, sitting on the board."""
    return geo.cbox((su, sv, h), ch, c=(0, 0, h / 2))


def _orient(V, F, want):
    p = V[F]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    flip = (n * want(p.mean(1))).sum(1) < 0
    F = F.copy()
    F[flip] = F[flip][:, ::-1]
    return F


def plate_hole(w, h, r, t, n=48):
    """Plate w x h in the local XY plane with a round hole of radius r; z runs from 0 to t."""
    ang = set(np.round(np.arange(n) * 2 * math.pi / n, 9))
    for sx in (1, -1):
        for sy in (1, -1):
            ang.add(round(math.atan2(sy * h, sx * w) % (2 * math.pi), 9))
    a = np.array(sorted(ang))
    m = len(a)
    c, s = np.cos(a), np.sin(a)
    k = np.minimum(w / 2 / np.maximum(np.abs(c), 1e-9), h / 2 / np.maximum(np.abs(s), 1e-9))
    inn = np.stack([r * c, r * s], 1)
    out = np.stack([k * c, k * s], 1)
    V = np.concatenate([np.c_[inn, np.zeros(m)], np.c_[inn, np.full(m, t)], np.c_[out, np.full(m, t)], np.c_[out, np.zeros(m)]]).astype(np.float32)
    i = np.arange(m)
    j = (i + 1) % m
    bore = _orient(V, np.stack([i, j, j + m, i + m], 1), lambda cc: -np.c_[cc[:, :2], np.zeros(len(cc))])
    top = _orient(V, np.stack([i + m, j + m, j + 2 * m, i + 2 * m], 1), lambda cc: np.tile([0, 0, 1.0], (len(cc), 1)))
    rim = _orient(V, np.stack([i + 2 * m, j + 2 * m, j + 3 * m, i + 3 * m], 1), lambda cc: np.c_[cc[:, :2], np.zeros(len(cc))])
    bot = _orient(V, np.stack([i + 3 * m, j + 3 * m, j, i], 1), lambda cc: np.tile([0, 0, -1.0], (len(cc), 1)))
    return geo.prim(V, [(bore, True), (np.concatenate([top, rim, bot]), False)])


def rects_minus(a0, a1, b0, b1, holes):
    """Rectangle minus rectangular holes -> list of (a0, a1, b0, b1) strips."""
    As = sorted({a0, a1, *[min(max(h[0], a0), a1) for h in holes], *[min(max(h[1], a0), a1) for h in holes]})
    Bs = sorted({b0, b1, *[min(max(h[2], b0), b1) for h in holes], *[min(max(h[3], b0), b1) for h in holes]})
    out = []
    for j in range(len(Bs) - 1):
        run = None
        for i in range(len(As) - 1):
            ca, cb = (As[i] + As[i + 1]) / 2, (Bs[j] + Bs[j + 1]) / 2
            solid = not any(h[0] < ca < h[1] and h[2] < cb < h[3] for h in holes)
            if solid:
                run = [As[i], As[i + 1]] if run is None else [run[0], As[i + 1]]
            if (not solid or i == len(As) - 2) and run is not None:
                out.append((run[0], run[1], Bs[j], Bs[j + 1]))
                run = None
    return out


def fillet(points, r=0.02, n=8):
    """Polyline with rounded corners."""
    P = [np.asarray(p, float) for p in points]
    out = [P[0]]
    for a, b, c in zip(P[:-2], P[1:-1], P[2:]):
        d1, d2 = (a - b), (c - b)
        l1, l2 = np.linalg.norm(d1), np.linalg.norm(d2)
        rr = min(r, l1 * 0.45, l2 * 0.45)
        p1, p2 = b + d1 / l1 * rr, b + d2 / l2 * rr
        for i in range(n + 1):
            u = i / n
            out.append((1 - u) ** 2 * p1 + 2 * u * (1 - u) * b + u ** 2 * p2)
    out.append(P[-1])
    return np.array(out)


def resample(P, step):
    """Even spacing along a polyline."""
    P = np.asarray(P, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(P[1:] - P[:-1], axis=1))])
    n = max(int(round(s[-1] / step)), 2)
    q = np.linspace(0, s[-1], n + 1)
    return np.stack([np.interp(q, s, P[:, k]) for k in range(3)], 1)


def frames_along(P):
    """Parallel transport frames: tangent, normal, binormal per point."""
    P = np.asarray(P, float)
    tan = np.empty_like(P)
    tan[1:-1] = P[2:] - P[:-2]
    tan[0] = P[1] - P[0]
    tan[-1] = P[-1] - P[-2]
    tan /= np.maximum(np.linalg.norm(tan, axis=1)[:, None], 1e-12)
    up = np.array([0.0, 0.0, 1.0]) if abs(tan[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    nrm = np.cross(tan[0], up)
    nrm /= np.linalg.norm(nrm)
    N, B = [], []
    for k in range(len(P)):
        nrm = nrm - tan[k] * (nrm @ tan[k])
        nrm /= max(np.linalg.norm(nrm), 1e-12)
        N.append(nrm.copy())
        B.append(np.cross(tan[k], nrm))
    return tan, np.array(N), np.array(B)


# local +Z of a part mapped onto a world direction
AXES = {"+z": np.eye(4), "-x": geo.R("y", -math.pi / 2), "+y": geo.R("x", -math.pi / 2)}


# ------------------------------------------------------------------ case
def case(k):
    c = CASE
    L, Wd, H = c["x1"] - c["x0"], c["y1"] - c["y0"], c["z1"] - c["z0"]
    t0 = T["case"]
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        k.add(geo.cyl(0.013, 0.014, 20), M=geo.T(sx * 0.19, sy * 0.082, 0.0), mat=BLK, t=t0 + 0.03 * i, off=(0, 0, 0.22), dur=0.3)
    k.add(geo.cbox((L, Wd, 0.004), 0.001, c=(0, 0, c["z0"])), mat=PANEL, t=t0 + 0.2, off=(0, 0, 0.3), dur=0.4, s0=1.0)
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        k.add(geo.cbox((0.012, 0.012, H), 0.0015, c=(sx * (L / 2 - 0.006), sy * (Wd / 2 - 0.006), (c["z0"] + c["z1"]) / 2)),
              mat=PANEL, t=t0 + 0.32 + 0.05 * i, off=(sx * 0.2, sy * 0.2, 0.12), dur=0.4, spin=0.5 * sx, axis=(0, 0, 1), s0=1.0)
    # motherboard tray, the steel side behind it, cable grommets
    k.add(geo.box((L - 0.024, 0.003, c["z1"] - SHROUD_Z - 0.004), c=(0, 0.0775, (c["z1"] + SHROUD_Z) / 2)), mat=PANEL, t=t0 + 0.5,
          off=(0, 0.35, 0), dur=0.45, group="tray", s0=1.0)
    k.add(geo.cbox((L - 0.024, 0.004, H - 0.008), 0.001, c=(0, c["y1"] - 0.002, (c["z0"] + c["z1"]) / 2)), mat=PANEL, t=t0 + 0.6,
          off=(0, 0.42, 0), dur=0.45, s0=1.0)
    for i, z in enumerate((0.348, 0.3, 0.2)):
        k.add(geo.rbox(0.018, 0.052, 0.0016, 0.008, n=5), M=geo.T(0.06, 0.076, z) @ geo.R("x", math.pi / 2), mat=BLK, t=t0 + 0.75 + 0.04 * i,
              off=(0, -0.12, 0), dur=0.3, group="tray")
    # rear wall with openings for the fan, the I/O shield, the slots and the power supply
    fy, fz = REAR_FAN[1], REAR_FAN[2]
    holes = [(fy - 0.059, fy + 0.059, fz - 0.059, fz + 0.059), (0.0235, 0.068, 0.28, 0.43), (-0.055, 0.06, 0.113, 0.257), (-0.052, 0.092, 0.022, 0.1)]
    wall = [geo.box((0.004, b - a, d - e), c=(c["x0"] + 0.002, (a + b) / 2, (e + d) / 2)) for a, b, e, d in rects_minus(-0.098, 0.098, 0.02, 0.48, holes)]
    tr = t0 + 0.7
    k.add(geo.join(*wall), mat=PANEL, t=tr, off=(-0.35, 0, 0), dur=0.45, group="rear", s0=1.0)
    k.add(plate_hole(0.118, 0.118, 0.056, 0.004), M=geo.T(c["x0"] + 0.004, fy, fz) @ AXES["-x"], mat=PANEL, t=tr + 0.05, off=(-0.35, 0, 0), dur=0.45, group="rear", s0=1.0)
    k.add(geo.box((0.001, 0.0445, 0.15), c=(c["x0"] + 0.0025, 0.04575, 0.355)), mat=STEEL, t=tr + 0.1, off=(-0.3, 0, 0), dur=0.4, group="rear")
    ports = [(0.036, 0.415, 0.013, 0.006), (0.055, 0.415, 0.013, 0.006), (0.036, 0.4, 0.013, 0.006), (0.055, 0.4, 0.013, 0.006), (0.0455, 0.382, 0.017, 0.007),
             (0.0455, 0.366, 0.017, 0.006), (0.036, 0.35, 0.013, 0.006), (0.055, 0.35, 0.013, 0.006), (0.0455, 0.332, 0.016, 0.014), (0.036, 0.312, 0.007, 0.007),
             (0.0455, 0.312, 0.007, 0.007), (0.055, 0.312, 0.007, 0.007)]
    k.add(geo.join(*[geo.box((0.0016, sy, sz), c=(c["x0"] + 0.0018, y, z)) for y, z, sy, sz in ports]), mat=BLK, t=tr + 0.14, off=(-0.3, 0, 0), dur=0.4, group="rear")
    for a in (0.036, 0.055):
        k.add(geo.cyl(0.003, 0.009, 12), M=geo.T(c["x0"] - 0.007, a, 0.296) @ geo.R("y", math.pi / 2), mat=GOLD, t=tr + 0.2, off=(-0.25, 0, 0), dur=0.35, group="rear")
    for i in range(7):
        k.add(geo.cbox((0.0012, 0.113, 0.0185), 0.0004, c=(c["x0"] + 0.002, 0.0025, 0.1235 + i * 0.0203)), mat=STEEL, t=tr + 0.12 + 0.03 * i,
              off=(-0.25, 0, 0), dur=0.3, group="slots")
    # top frame with the mesh over the radiator, the power button and two ports
    top = [geo.box((b - a, d - e, 0.004), c=((a + b) / 2, (e + d) / 2, c["z1"] - 0.002)) for a, b, e, d in
           rects_minus(c["x0"] + 0.002, c["x1"] - 0.002, c["y0"] + 0.002, c["y1"] - 0.002, [(-0.2, 0.19, -0.08, 0.05)])]
    k.add(geo.join(*top), mat=PANEL, t=T["top"], off=(0, 0, 0.3), dur=0.45, group="top", s0=1.0)
    k.add(geo.box((0.394, 0.133, 0.0008), c=(-0.005, -0.015, c["z1"] - 0.0016)), mat=MESH, t=T["top"] + 0.1, off=(0, 0, 0.32), dur=0.45, group="top", s0=1.0)
    bxp, byp, bzp = BUTTON
    k.add(geo.cyl(0.0068, 0.0035, 24), M=geo.T(bxp, byp, bzp - 0.0005), mat=RGB, t=T["top"] + 0.28, off=(0, 0, 0.12), dur=0.3, group="button", rgb=0.0, gain=1.6, button=True)
    k.add(geo.tube_ring(0.0072, 0.0098, 0.003, 24), M=geo.T(bxp, byp, bzp), mat=ALU, t=T["top"] + 0.3, off=(0, 0, 0.12), dur=0.3, group="button")
    for i in range(2):
        k.add(geo.cbox((0.014, 0.0065, 0.002), 0.0005, c=(bxp - 0.03 - 0.022 * i, byp - 0.008, bzp + 0.0002)), mat=BLK, t=T["top"] + 0.32 + 0.03 * i, off=(0, 0, 0.1), dur=0.3, group="button")
    # power supply basement cover with a light strip
    k.add(geo.box((L - 0.024, Wd - 0.024, 0.003), c=(0, 0, SHROUD_Z - 0.0015)), mat=PANEL, t=T["shroud"], off=(0, -0.35, 0), dur=0.45, group="shroud", s0=1.0)
    k.add(geo.box((L - 0.024, 0.003, SHROUD_Z - c["z0"] - 0.005), c=(0, c["y0"] + 0.0135, (SHROUD_Z + c["z0"]) / 2 - 0.0005)), mat=PANEL, t=T["shroud"] + 0.08,
          off=(0, -0.3, 0), dur=0.45, group="shroud", s0=1.0)
    k.add(geo.cbox((L - 0.06, 0.0024, 0.0035), 0.0006, c=(0, c["y0"] + 0.0112, SHROUD_Z - 0.008)), mat=RGB, t=T["shroud"] + 0.2, off=(0, -0.25, 0), dur=0.4, group="shroud", rgb=0.9)
    # front plate with three round fan openings
    fp = []
    for (fx, fy_, fz_) in FRONT_FANS:
        fp.append(geo.xf(plate_hole(0.122, 0.196, 0.0565, 0.004), geo.T(c["x1"], 0.0, fz_) @ AXES["-x"]))
    fp.append(geo.box((0.004, 0.196, 0.087), c=(c["x1"] - 0.002, 0, 0.0635)))
    fp.append(geo.box((0.004, 0.196, 0.007), c=(c["x1"] - 0.002, 0, 0.4765)))
    k.add(geo.join(*fp), mat=PANEL, t=T["front"], off=(0.35, 0, 0), dur=0.45, group="front", s0=1.0)
    for i, (u, v) in enumerate(HOLES):
        k.add(geo.cyl(0.003, 0.006, 6), M=geo.T(BX0 + u, 0.076, BZ0 + v) @ geo.R("x", math.pi / 2), mat=GOLD, t=T["standoff"] + 0.035 * i, off=(0, -0.14, 0), dur=0.3,
              spin=9.0, axis=(0, 1, 0), group="standoff")


def psu(k):
    p = PSU
    cx, cy, cz = (p["x0"] + p["x1"]) / 2, (p["y0"] + p["y1"]) / 2, (p["z0"] + p["z1"]) / 2
    kw = dict(t=T["psu"], off=(-0.45, 0, 0), dur=0.55, group="psu", s0=1.0, sync="psu")
    k.add(geo.cbox((p["x1"] - p["x0"], p["y1"] - p["y0"], p["z1"] - p["z0"]), 0.003, c=(cx, cy, cz)), mat=BLK, **kw)
    k.add(geo.box((0.0006, 0.085, 0.066), c=(p["x0"] - 0.0003, -0.003, cz)), mat=MESH, **kw)
    k.add(geo.cbox((0.004, 0.03, 0.024), 0.001, c=(p["x0"] - 0.001, 0.066, cz + 0.012)), mat=CHIP, **kw)
    k.add(geo.cbox((0.005, 0.014, 0.02), 0.001, c=(p["x0"] - 0.001, 0.066, cz - 0.02)), mat=RGB, rgb=0.05, gain=0.5, **kw)


# ------------------------------------------------------------------ motherboard
OCC = []


def _occ(u, v, su, sv, pad=0.0012):
    OCC.append((u - su / 2 - pad, v - sv / 2 - pad, u + su / 2 + pad, v + sv / 2 + pad))


def _free(u0, v0, u1, v1):
    if u0 < 0.004 or v0 < 0.004 or u1 > BW - 0.004 or v1 > BH - 0.004:
        return False
    return not any(u0 < o[2] and u1 > o[0] and v0 < o[3] and v1 > o[1] for o in OCC)


def motherboard(k):
    tb = T["board"]
    tc = T["comps"]
    cu, cv = CPU_UV
    k.add(geo.cbox((BW, 0.0016, BH), 0.0004, c=(BX0 + BW / 2, Y_B + 0.0008, BZ0 + BH / 2)), mat=PCB, t=tb, off=(0.02, -0.34, 0.03), dur=0.6, group="board", s0=1.0, hero=True)

    def comp(p, u, v, mat, h0=0.0, size=None, dt=None, group="board", **kw):
        d = math.hypot(u - cu, v - cv)
        tt = tc + 0.12 + 0.75 * d / 0.3 + 0.08 * RNG.random() if dt is None else tc + dt
        kw.setdefault("off", (RNG.normal(0, 0.012), -0.11 - 0.05 * RNG.random(), RNG.normal(0, 0.012)))
        kw.setdefault("dur", 0.3)
        k.add(p, M=on_board(u, v, h0), mat=mat, t=tt, group=group, **kw)
        if size is not None:
            _occ(u, v, size[0], size[1])
        return tt

    # socket: base, steel frame
    comp(bx(0.05, 0.05, 0.003), cu, cv, BLK, size=(0.058, 0.058), dt=0.1)
    for du, dv, su, sv in ((0, 0.0255, 0.056, 0.005), (0, -0.0255, 0.056, 0.005), (-0.0255, 0, 0.005, 0.046), (0.0255, 0, 0.005, 0.046)):
        comp(bx(su, sv, 0.0046, 0.0008), cu + du, cv + dv, STEEL, dt=0.18, group="socket")
    # voltage regulator heat sinks: fins as separate plates
    for i in range(19):
        comp(bx(0.02, 0.0022, 0.028, 0.0004), 0.048, 0.193 + i * 0.005, ALU, h0=0.004, dt=0.3 + 0.012 * i, group="vrm")
    comp(bx(0.021, 0.096, 0.004), 0.048, 0.238, ALU, size=(0.021, 0.096), dt=0.28, group="vrm")
    comp(bx(0.0024, 0.09, 0.0016, 0.0004), 0.0372, 0.238, RGB, h0=0.032, dt=0.6, group="vrm", rgb=0.62)
    for i in range(12):
        comp(bx(0.0022, 0.021, 0.026, 0.0004), 0.0875 + i * 0.0046, 0.292, ALU, h0=0.004, dt=0.34 + 0.012 * i, group="vrm")
    comp(bx(0.056, 0.022, 0.004), 0.1125, 0.292, ALU, size=(0.056, 0.022), dt=0.32, group="vrm")
    # I/O shroud with a light line
    comp(geo.cbox((0.036, 0.125, 0.04), 0.006, c=(0, 0, 0.02)), 0.018, 0.2425, BLK, size=(0.036, 0.125), dt=0.4, group="io")
    comp(bx(0.003, 0.105, 0.0016, 0.0004), 0.03, 0.2425, RGB, h0=0.0395, dt=0.62, group="io", rgb=0.75)
    # memory slots with latches
    for i, u in enumerate(RAM_U):
        comp(bx(0.0065, 0.142, 0.0055), u, RAM_V, CHIP if i % 2 else BLK, size=(0.0065, 0.154), dt=0.42 + 0.04 * i, group="ramslot")
        for dv in (-0.073, 0.073):
            comp(bx(0.0065, 0.006, 0.0095, 0.001), u, RAM_V + dv, WHITE, dt=0.5 + 0.04 * i, group="ramslot")
    # power connectors
    comp(bx(0.0095, 0.053, 0.0125), 0.232, 0.235, WHITE, size=(0.0095, 0.053), dt=0.55, group="atx")
    for u in EPS_U:
        comp(bx(0.021, 0.011, 0.0125), u, 0.2985, BLK, size=(0.021, 0.011), dt=0.5, group="eps")
    # expansion slots, M.2 covers, chipset sink, battery
    for i, v in enumerate((0.135, 0.095, 0.055)):
        comp(bx(0.089, 0.0075, 0.011), 0.0565, v, STEEL if i == 0 else BLK, size=(0.089, 0.0075), dt=0.6 + 0.05 * i, group="pcie")
        comp(bx(0.006, 0.0075, 0.013, 0.001), 0.105, v, WHITE, size=(0.006, 0.0075), dt=0.66 + 0.05 * i, group="pcie")
    for (u, v) in ((0.07, 0.115), (0.06, 0.075)):
        comp(geo.cbox((0.08, 0.023, 0.0045), 0.0012, c=(0, 0, 0.00225)), u, v, ALU, size=(0.08, 0.023), dt=0.72, group="m2")
        comp(bx(0.07, 0.0016, 0.001, 0.0003), u, v + 0.008, RGB, h0=0.0045, dt=0.8, group="m2", rgb=0.5)
    comp(geo.cbox((0.055, 0.055, 0.009), 0.004, c=(0, 0, 0.0045)), 0.19, 0.1, ALU, size=(0.055, 0.055), dt=0.7, group="chipset")
    for i in range(4):
        comp(bx(0.04, 0.0014, 0.001, 0.0003), 0.19, 0.0835 + i * 0.011, RGB, h0=0.009, dt=0.82 + 0.02 * i, group="chipset", rgb=0.3 + 0.1 * i)
    comp(geo.cyl(0.0102, 0.0032, 24), 0.125, 0.168, STEEL, size=(0.021, 0.021), dt=0.75, group="cmos")
    # capacitors and chokes around the socket
    for i in range(9):
        comp(bx(0.0078, 0.0078, 0.0056, 0.0008), 0.0655, 0.199 + i * 0.0098, ALU, size=(0.0078, 0.0078), dt=0.5 + 0.015 * i, group="choke")
    for i in range(6):
        comp(bx(0.0078, 0.0078, 0.0056, 0.0008), 0.08 + i * 0.0098, 0.2745, ALU, size=(0.0078, 0.0078), dt=0.52 + 0.015 * i, group="choke")
    for i in range(7):
        comp(geo.cyl(0.0032, 0.0085, 14), 0.139, 0.2 + i * 0.0105, CHIP, size=(0.0064, 0.0064), dt=0.56 + 0.015 * i, group="caps")
    for i in range(7):
        comp(geo.cyl(0.0032, 0.0085, 14), 0.073 + i * 0.01, 0.2015, CHIP, size=(0.0064, 0.0064), dt=0.58 + 0.015 * i, group="caps")
    # headers, SATA, audio, debug display, buttons, fan headers
    for i in range(6):
        comp(bx(0.022, 0.0048, 0.008), 0.03 + i * 0.03, 0.006, BLK, size=(0.022, 0.0048), group="header")
    for i in range(4):
        comp(bx(0.0065, 0.014, 0.0075), 0.2385, 0.063 + i * 0.017, BLK, size=(0.0065, 0.014), group="sata")
    for i in range(5):
        comp(geo.cyl(0.003, 0.0085, 12), 0.012, 0.025 + i * 0.011, GOLD, size=(0.006, 0.006), group="audio")
    comp(bx(0.0009, 0.075, 0.0004, 0.0001), 0.021, 0.045, RGB, size=(0.0009, 0.075), group="audio", rgb=0.12, gain=0.7)
    comp(bx(0.012, 0.009, 0.006), 0.214, 0.286, CHIP, size=(0.012, 0.009), group="debug")
    comp(bx(0.0095, 0.0065, 0.0004, 0.0001), 0.214, 0.286, RGB, h0=0.006, group="debug", rgb=0.95, gain=0.8)
    for i in range(2):
        comp(bx(0.006, 0.006, 0.004), 0.196 - i * 0.01, 0.2955, STEEL if i else WHITE, size=(0.006, 0.006), group="debug")
    for (u, v) in ((0.226, 0.3005), (0.2375, 0.19), (0.2375, 0.04), (0.12, 0.0215), (0.02, 0.165)):
        comp(bx(0.0105, 0.003, 0.0062, 0.0004), u, v, WHITE, size=(0.0105, 0.003), group="fanhdr")
    for (u, v) in HOLES:
        _occ(u, v, 0.008, 0.008)
    # integrated circuits
    n_ic = 0
    for _ in range(600):
        if n_ic >= 30:
            break
        su, sv, hh = [(0.005, 0.004, 0.0015), (0.007, 0.007, 0.0012), (0.004, 0.004, 0.0009), (0.009, 0.006, 0.0018), (0.0035, 0.005, 0.0011)][int(RNG.integers(5))]
        u, v = RNG.uniform(0.01, BW - 0.01), RNG.uniform(0.01, BH - 0.01)
        if not _free(u - su / 2 - 0.001, v - sv / 2 - 0.001, u + su / 2 + 0.001, v + sv / 2 + 0.001):
            continue
        comp(bx(su, sv, hh, 0.0002), u, v, CHIP, size=(su, sv), group="ic")
        n_ic += 1
    # rows of tiny surface mount parts
    n_smd = 0
    for _ in range(6000):
        if n_smd >= 520:
            break
        kind = int(RNG.choice(4, p=[0.42, 0.28, 0.2, 0.1]))
        a, b, hh, mat = [(0.0016, 0.0008, 0.0007, TAN), (0.0016, 0.0008, 0.00045, CHIP), (0.002, 0.00125, 0.001, TAN), (0.003, 0.0026, 0.0012, CHIP)][kind]
        m = int(RNG.integers(3, 10)) if kind < 3 else int(RNG.integers(1, 4))
        pitch = b * 1.9 if kind < 3 else b * 1.5
        horiz = RNG.random() < 0.5
        u, v = RNG.uniform(0.008, BW - 0.008), RNG.uniform(0.008, BH - 0.008)
        ext = (m - 1) * pitch + b
        su, sv = (ext, a) if horiz else (a, ext)
        if not _free(u - su / 2 - 0.0006, v - sv / 2 - 0.0006, u + su / 2 + 0.0006, v + sv / 2 + 0.0006):
            continue
        _occ(u, v, su, sv, pad=0.0006)
        d = math.hypot(u - cu, v - cv)
        tt = tc + 0.2 + 0.8 * d / 0.3
        for j in range(m):
            o = (j - (m - 1) / 2) * pitch
            pu, pv = (u + o, v) if horiz else (u, v + o)
            p = geo.box((b, a, hh) if horiz else (a, b, hh), c=(0, 0, hh / 2))
            k.add(p, M=on_board(pu, pv, 0.0), mat=mat, t=tt + 0.012 * j, off=(RNG.normal(0, 0.006), -0.07 - 0.04 * RNG.random(), RNG.normal(0, 0.006)), dur=0.24, group="smd")
            n_smd += 1


def cpu_and_block(k):
    cu, cv = CPU_UV
    t = T["cpu"]
    for p, h0, mat in ((bx(0.042, 0.042, 0.0012, 0.0003), 0.003, GPCB), (geo.cbox((0.036, 0.036, 0.0032), 0.0012, c=(0, 0, 0.0016)), 0.0042, FIN),
                       (bx(0.04, 0.03, 0.0012, 0.0004), 0.0042, FIN)):
        k.add(p, M=on_board(cu, cv, h0), mat=mat, t=t, off=(0.03, -0.16, 0.02), dur=1.0, group="cpu", sync="cpu", s0=1.0, hero=True)
    tb = T["block"]
    h = 0.0074

    def part(p, du, dv, h0, mat, dt, sync=None, **kw):
        kw.setdefault("off", (0.06, -0.1, 0.06))
        kw.setdefault("dur", 0.42)
        k.add(p, M=on_board(cu + du, cv + dv, h0), mat=mat, t=tb + dt, group="block", sync=sync, s0=1.0, **kw)

    part(geo.cbox((0.06, 0.06, 0.004), 0.0015, c=(0, 0, 0.002)), 0, 0, h, STEEL, 0.0)
    part(geo.cyl(0.03, 0.013, 48), 0, 0, h + 0.004, BLK, 0.1)
    part(geo.tube_ring(0.0282, 0.0312, 0.004, 48), 0, 0, h + 0.015, RGB, 0.16, rgb=0.45)
    part(geo.cyl(0.0232, 0.0045, 40), 0, 0, h + 0.0172, COOL, 0.2, sync="blocktop", along=0.42)
    part(geo.cyl(0.028, 0.006, 48), 0, 0, h + 0.017, ACRY, 0.2, sync="blocktop")
    for dv in (0.016, -0.016):
        part(geo.cyl(0.0085, 0.012, 20), 0, dv, h + 0.023, ALU, 0.28)
        part(geo.tube_ring(0.0085, 0.0098, 0.004, 20), 0, dv, h + 0.031, STEEL, 0.3)
    for i, (su, sv) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        part(geo.cyl(0.0022, 0.012, 10), su * 0.024, sv * 0.024, h, STEEL, 0.05)
        part(geo.cyl(0.0048, 0.007, 12, smooth=False), su * 0.024, sv * 0.024, h + 0.005, STEEL, 0.32 + 0.04 * i, spin=14.0, axis=(0, 1, 0), off=(0, -0.05, 0), dur=0.34)


def memory(k):
    for i, u in enumerate(RAM_U):
        x, z = BX0 + u, BZ0 + RAM_V
        y0 = Y_B - 0.0055
        kw = dict(t=T["ram"] + i * 0.2, off=(0.0, -0.12, 0.0), dur=0.5, group=f"ram{i}", sync=f"ram{i}", s0=1.0)
        k.add(geo.box((0.0012, 0.031, 0.133), c=(x, y0 - 0.0155, z)), mat=GPCB, **kw)
        for sx in (-1, 1):
            k.add(geo.cbox((0.0022, 0.036, 0.135), 0.0006, c=(x + sx * 0.0018, y0 - 0.019, z)), mat=ALU, **kw)
        k.add(geo.cbox((0.0062, 0.0075, 0.133), 0.0016, c=(x, y0 - 0.0395, z)), mat=RGB, rgb=0.1 + 0.08 * i, gain=1.0, **kw)


# ------------------------------------------------------------------ fans
def rotor(r=FAN_R, blades=BLADES, hub=FAN_HUB, depth=0.018):
    """Fan rotor around +Z, centred at the origin: hub plus swept, twisted blades.
    It blows toward +Z when it turns clockwise seen from +Z (negative angle)."""
    parts = [geo.cyl(hub, depth, 32, z0=-depth / 2)]
    for b in range(blades):
        a0 = 2 * math.pi * b / blades
        n = 8
        V, F = [], []
        for i in range(n):
            u = i / (n - 1)
            rr = hub * 0.92 + (r - hub * 0.92) * u
            sweep = a0 + 0.55 * u ** 1.3
            chord = (0.012 + 0.016 * math.sin(math.pi * (0.15 + 0.75 * u))) * r / 0.052
            pitch = math.radians(38 - 16 * u)
            cth = chord / max(rr, 1e-4)
            for e, sgn in ((-0.5, -1), (0.5, 1)):
                ang = sweep + e * cth * math.cos(pitch)
                V.append((rr * math.cos(ang), rr * math.sin(ang), sgn * 0.5 * chord * math.sin(pitch)))
        for i in range(n - 1):
            F.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
        parts.append(geo.prim(np.array(V), [(np.array(F), True)]))
    return geo.join(*parts)


def blade_geom(rr, r=FAN_R, hub=FAN_HUB):
    """Pitch angle (rad) and the sweep angle (rad) of the blade mid line at radius rr."""
    u = (rr - hub * 0.92) / (r - hub * 0.92)
    return math.radians(38 - 16 * u), 0.55 * u ** 1.3


def fan_frame(k, c, axis, t, group, off, rgb=0.2):
    """120 mm frame: two flanges with a round bore, the barrel, a light ring, the hub cap and four struts."""
    M = geo.T(*c) @ AXES[axis]
    d = FAN_D
    kw = dict(t=t, off=off, dur=0.45, group=group, sync=group, s0=1.0)
    k.add(plate_hole(0.12, 0.12, 0.0565, 0.0035), M=M @ geo.T(0, 0, -d / 2), mat=BLK, **kw)
    k.add(plate_hole(0.12, 0.12, 0.0565, 0.0035), M=M @ geo.T(0, 0, d / 2 - 0.0035), mat=BLK, **kw)
    k.add(geo.tube_ring(0.0565, 0.0583, d - 0.007, 48, z0=-d / 2 + 0.0035), M=M, mat=BLK, **kw)
    k.add(geo.tube_ring(0.0538, 0.0565, d * 0.5, 48, z0=-d * 0.25), M=M, mat=RGB, rgb=rgb, gain=1.0, **kw)
    k.add(geo.cyl(0.0185, 0.004, 28, z0=d / 2 - 0.004), M=M, mat=BLK, **kw)
    for a in range(4):
        a0, a1 = a * math.pi / 2 + 0.5, a * math.pi / 2 + 0.9
        P = [(0.0175 * math.cos(a0), 0.0175 * math.sin(a0), d / 2 - 0.002), (0.0565 * math.cos(a1), 0.0565 * math.sin(a1), d / 2 - 0.002)]
        k.add(geo.tube(P, 0.0016, 6), M=M, mat=BLK, **kw)


def fan_list():
    """All ten rotors: (name, centre, axis, landing time, start offset, colour phase, radius)."""
    out = []
    for i, c in enumerate(TOP_FANS):
        out.append((f"top{i}", c, "+z", T["fans"] + 0.12 * i, (0.0, -0.22, -0.08), 0.2 + 0.1 * i, FAN_R))
    out.append(("rear", REAR_FAN, "-x", T["fans"] + 0.36, (0.1, -0.2, 0.0), 0.55, FAN_R))
    for i, c in enumerate(FRONT_FANS):
        out.append((f"front{i}", c, "-x", T["fans"] + 0.46 + 0.1 * i, (-0.08, -0.22, 0.0), 0.7 + 0.08 * i, FAN_R))
    for i, c in enumerate(GPU_FANS):
        out.append((f"gpu{i}", (c[0], c[1] + 0.009, c[2]), "+y", T["gpu"] + 0.86 + 0.04 * i, (0.0, -0.26, 0.0), 0.3 + 0.12 * i, 0.0455))
    return out


def cooling(k):
    r = RAD_BOX
    cy, cz = (r["y0"] + r["y1"]) / 2, (r["z0"] + r["z1"]) / 2
    wy, wz = r["y1"] - r["y0"], r["z1"] - r["z0"]
    c0, c1 = r["x0"] + 0.014, r["x1"] - 0.019
    kw = dict(t=T["rad"], off=(0.5, 0.0, 0.0), dur=0.6, group="rad", sync="rad", s0=1.0)
    k.add(geo.box((c1 - c0, wy - 0.006, wz - 0.002), c=((c0 + c1) / 2, cy, cz)), mat=RAD, hero=True, **kw)
    k.add(geo.cbox((0.014, wy, wz), 0.003, c=(r["x0"] + 0.007, cy, cz)), mat=BLK, **kw)
    k.add(geo.cbox((0.019, wy, wz), 0.003, c=(r["x1"] - 0.0095, cy, cz)), mat=BLK, **kw)
    for sy in (-1, 1):
        k.add(geo.box((c1 - c0, 0.003, wz), c=((c0 + c1) / 2, cy + sy * (wy / 2 - 0.0015), cz)), mat=BLK, **kw)
    for (px, py) in (RAD_PA, RAD_PB):
        k.add(geo.cyl(0.0085, 0.012, 20), M=geo.T(px, py, r["z0"] - 0.012), mat=ALU, **kw)
        k.add(geo.tube_ring(0.0085, 0.0098, 0.004, 20), M=geo.T(px, py, r["z0"] - 0.012), mat=STEEL, **kw)
    for (name, c, axis, tt, off, ph, rr) in fan_list():
        if not name.startswith("gpu"):
            fan_frame(k, c, axis, tt, name, off, rgb=ph)
    # reservoir on the pump
    q = RES
    t = T["res"]
    kw = dict(off=(0.0, -0.18, 0.05), dur=0.5, group="res", s0=1.0)
    k.add(geo.cbox((0.058, 0.058, 0.03), 0.004, c=(q["x"], q["y"], SHROUD_Z + 0.015)), mat=BLK, t=t, **kw)
    k.add(geo.tube_ring(q["r"] - 0.001, q["r"] + 0.0028, 0.0045, 48, z0=q["z0"]), M=geo.T(q["x"], q["y"], 0), mat=RGB, t=t + 0.08, rgb=0.5, **kw)
    zz = np.linspace(q["z0"] + 0.002, q["z1"] - 0.016, 12)
    col = geo.lathe([(0.0, zz[0])] + [(q["r"] - 0.0032, z) for z in zz] + [(0.0, zz[-1])], 36)
    al = np.repeat(np.concatenate([[0.0], np.linspace(0.0, 0.07, len(zz)), [0.07]]), 36)
    k.add(col, M=geo.T(q["x"], q["y"], 0), mat=COOL, t=t + 0.14, sync="restube", along=al, **kw)
    k.add(geo.tube_ring(q["r"] - 0.0025, q["r"], q["z1"] - q["z0"], 48, z0=q["z0"]), M=geo.T(q["x"], q["y"], 0), mat=ACRY, t=t + 0.14, sync="restube", **kw)
    k.add(geo.cyl(q["r"] + 0.002, 0.01, 48, z0=q["z1"] - 0.002), M=geo.T(q["x"], q["y"], 0), mat=BLK, t=t + 0.24, **kw)
    for (px, py) in (RES_P1, RES_P2):
        k.add(geo.cyl(0.0085, 0.012, 20), M=geo.T(px, py, q["z1"] + 0.008), mat=ALU, t=t + 0.3, **kw)
        k.add(geo.tube_ring(0.0085, 0.0098, 0.004, 20), M=geo.T(px, py, q["z1"] + 0.016), mat=STEEL, t=t + 0.32, **kw)


def tube_paths():
    q = RES
    ztop = q["z1"] + 0.014
    yb = Y_B - BLOCK_TIP + 0.006
    zr = RAD_BOX["z0"] - 0.006
    t1 = fillet([(RES_P1[0], RES_P1[1], ztop), (RES_P1[0], RES_P1[1], FIT_IN[1]), (FIT_IN[0], RES_P1[1], FIT_IN[1]), (FIT_IN[0], yb, FIT_IN[1])], 0.018)
    t2 = fillet([(FIT_OUT[0], yb, FIT_OUT[1]), (FIT_OUT[0], RAD_PA[1], FIT_OUT[1]), (RAD_PA[0], RAD_PA[1], FIT_OUT[1]), (RAD_PA[0], RAD_PA[1], zr)], 0.018)
    t3 = fillet([(RAD_PB[0], RAD_PB[1], zr), (RAD_PB[0], RAD_PB[1], 0.34), (RES_P2[0], RES_P2[1], 0.34), (RES_P2[0], RES_P2[1], ztop)], 0.012)
    return [resample(t, 0.004) for t in (t1, t2, t3)]


LOOP = [(0.08, 0.4), (0.44, 0.84), (0.9, 1.0)]  # the share of the loop coordinate taken by each tube


def tubes(k):
    """Clear tubes with the coolant inside; 'along' is the loop coordinate used by the fill animation."""
    paths = tube_paths()
    for i, P in enumerate(paths):
        seg = np.concatenate([[0], np.cumsum(np.linalg.norm(P[1:] - P[:-1], axis=1))])
        nring = 12
        a0, a1 = LOOP[i]
        al = np.repeat(a0 + (a1 - a0) * seg / seg[-1], nring)
        kw = dict(t=T["tubes"] + 0.22 * i, off=(0.0, -0.16, 0.0), dur=0.5, group=f"tube{i}", sync=f"tube{i}", s0=1.0)
        k.add(geo.tube(P, 0.0052, nring, caps=False), mat=COOL, along=al, **kw)
        k.add(geo.tube(P, 0.007, 16, caps=False), mat=ACRY, **kw)
    return paths


# ------------------------------------------------------------------ graphics card (layers fly together along Y)
def gpu(k):
    g = GPU
    L, Hh = g["x1"] - g["x0"] - 0.006, g["z1"] - g["z0"]
    cx, cz = (g["x0"] + 0.006 + g["x1"]) / 2, (g["z0"] + g["z1"]) / 2
    t0 = T["gpu"]

    def part(p, M=None, mat=BLK, layer=0, dt=0.0, **kw):
        kw.setdefault("off", (0.0, -0.14 - 0.022 * layer, 0.0))
        kw.setdefault("dur", 0.5)
        k.add(p, M=M, mat=mat, t=t0 + layer * 0.15 + dt, group="gpu", layer=layer, s0=1.0, **kw)

    k.add(geo.cbox((0.3, 0.02, 0.0045), 0.001, c=(-0.062, -0.004, 0.1092)), mat=PANEL, t=t0 - 0.12, off=(0, -0.15, 0), dur=0.4, group="gpu", s0=1.0)
    part(geo.cbox((0.002, 0.058, Hh + 0.006), 0.0005, c=(g["x0"] + 0.004, -0.029, cz)), mat=STEEL, layer=0)
    part(geo.cbox((L, 0.002, Hh - 0.004), 0.0006, c=(cx, -0.001, cz)), mat=ALU, layer=0)
    part(geo.cbox((0.23, 0.0008, 0.0035), 0.0003, c=(cx, 0.0003, g["z0"] + 0.1)), mat=RGB, layer=0, dt=0.06, rgb=0.55, gain=1.0)
    part(geo.cbox((0.06, 0.0008, 0.0035), 0.0003, c=(cx - 0.05, 0.0003, g["z0"] + 0.03)), mat=RGB, layer=0, dt=0.08, rgb=0.7, gain=1.0)
    part(geo.box((L - 0.008, 0.0016, Hh - 0.017), c=(cx, -0.0058, cz - 0.004)), mat=GPCB, layer=1)
    nf = 60
    for i in range(nf):
        x = g["x0"] + 0.016 + i * (L - 0.02) / (nf - 1)
        part(geo.box((0.0007, 0.031, Hh - 0.02), c=(x, -0.0235, cz)), mat=FIN, layer=2, dt=0.3 * i / nf)
    for j in range(4):
        y = -0.033 + j * 0.0065
        xa, xb = -0.17 + 0.012 * j, 0.04 - 0.012 * j
        P = fillet([(xa, y, g["z1"] - 0.034), (xa, y, g["z1"] - 0.0025), (xb, y, g["z1"] - 0.0025), (xb, y, g["z1"] - 0.034)], 0.007)
        part(geo.tube(P, 0.003, 10), mat=COPPER, layer=3, dt=0.03 * j)
    # shroud: face with three openings, rails, end caps and two slanted accents
    face = [geo.xf(plate_hole(0.1013, Hh - 0.002, 0.0478, 0.003), geo.T(fx, -0.058, fz) @ AXES["+y"]) for fx, fy, fz in GPU_FANS]
    part(geo.join(*face), mat=BLK, layer=4)
    for z in (g["z0"] + 0.004, g["z1"] - 0.004):
        part(geo.cbox((L, 0.02, 0.008), 0.002, c=(cx, -0.048, z)), mat=BLK, layer=4)
    for x in (g["x0"] + 0.008, g["x1"] - 0.002):
        part(geo.cbox((0.004, 0.02, Hh - 0.016), 0.001, c=(x, -0.048, cz)), mat=BLK, layer=4)
    for x in ((GPU_FANS[0][0] + GPU_FANS[1][0]) / 2, (GPU_FANS[1][0] + GPU_FANS[2][0]) / 2):
        part(geo.cbox((0.0035, 0.0012, Hh - 0.004), 0.0004), M=geo.T(x, -0.0588, cz) @ geo.R("y", 0.22), mat=ALU, layer=5)
    for i, (fx, fy, fz) in enumerate(GPU_FANS):
        part(geo.tube_ring(0.0462, 0.0478, 0.007, 48), M=geo.T(fx, -0.058, fz) @ AXES["+y"], mat=RGB, layer=5, dt=0.03 * i, rgb=0.3 + 0.12 * i, gain=1.0)
        part(geo.cyl(0.0125, 0.004, 24), M=geo.T(fx, -0.0375, fz) @ AXES["+y"], mat=BLK, layer=4)
    part(geo.cbox((0.19, 0.004, 0.003), 0.001, c=(cx, -0.047, g["z1"] + 0.0006)), mat=RGB, layer=5, dt=0.1, rgb=0.65, gain=1.0)
    part(geo.cbox((0.022, 0.012, 0.01), 0.001, c=(0.06, -0.03, g["z1"] + 0.004)), mat=CHIP, layer=4, dt=0.05)
    part(geo.cbox((0.0016, 0.054, Hh - 0.008), 0.0004, c=(g["x1"] - 0.0008, -0.029, cz)), mat=ALU, layer=4, dt=0.02)
    part(geo.cbox((0.0006, 0.003, Hh - 0.05), 0.0002, c=(g["x1"] + 0.0002, -0.02, cz)), mat=RGB, layer=5, dt=0.12, rgb=0.85, gain=1.0)


# ------------------------------------------------------------------ cables, screws
def cable_specs():
    """Cables that grow at the end of the build: name, centre path, strand offsets (normal, binormal), radius, start, duration."""
    g = GPU
    t0 = T["cables"]
    out = []

    def grid(rows, cols, pitch):
        return [((r - (rows - 1) / 2) * pitch, (c - (cols - 1) / 2) * pitch) for r in range(rows) for c in range(cols)]

    ax, az = BX0 + 0.232, BZ0 + 0.235
    out.append(dict(name="atx", path=fillet([(0.06, 0.0752, 0.348), (0.06, 0.03, 0.348), (ax, 0.03, az), (ax, Y_B - 0.012, az)], 0.016), strands=grid(2, 6, 0.0042),
                    r=0.0017, t=t0, dur=0.55))
    for i, u in enumerate(EPS_U):
        ex, ez = BX0 + u, BZ0 + 0.2985
        out.append(dict(name=f"eps{i}", path=fillet([(ex, 0.0752, 0.4265), (ex, 0.051, 0.4265), (ex, 0.051, ez), (ex, Y_B - 0.012, ez)], 0.007), strands=grid(2, 2, 0.0042),
                        r=0.0017, t=t0 + 0.12 + 0.08 * i, dur=0.4))
    out.append(dict(name="gpu", path=fillet([(0.06, 0.0752, 0.3), (0.06, -0.03, 0.3), (0.06, -0.03, g["z1"] + 0.0085)], 0.018), strands=grid(2, 6, 0.0042),
                    r=0.0017, t=t0 + 0.3, dur=0.55))
    rz = BZ0 + 0.135
    out.append(dict(name="riser", path=fillet([(-0.175, Y_B - 0.011, rz), (-0.175, 0.03, rz), (-0.175, 0.03, 0.125), (-0.175, 0.006, 0.1125)], 0.012),
                    ribbon=(0.03, 0.0012), strands=[(0.0, 0.0)], r=0.0, t=t0 + 0.2, dur=0.45))
    hx = BX0 + 0.18
    out.append(dict(name="panel", path=fillet([(hx, 0.05, SHROUD_Z), (hx, 0.05, BZ0 + 0.006), (hx, Y_B - 0.0075, BZ0 + 0.006)], 0.004),
                    strands=grid(1, 4, 0.0022), r=0.0009, t=t0 + 0.5, dur=0.3))
    for i, c in enumerate(TOP_FANS):
        out.append(dict(name=f"fan{i}", path=fillet([(c[0] + 0.05, 0.043, c[2] - 0.006), (c[0] + 0.05, 0.062, c[2] - 0.006), (c[0] + 0.05, 0.0752, c[2] - 0.006)], 0.005),
                        strands=[(0.0, 0.0)], r=0.0011, t=t0 + 0.6 + 0.07 * i, dur=0.25))
    return out


def ribbon(P, width, thick):
    """Flat band along a polyline: wide along the frame normal, thin along the binormal."""
    tan, N, B = frames_along(P)
    rings = []
    for k in range(len(P)):
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            rings.append(P[k] + a * width / 2 * N[k] + b * thick / 2 * B[k])
    V = np.array(rings)
    m = len(P)
    i = np.arange(4)
    j = (i + 1) % 4
    F = np.concatenate([np.stack([k * 4 + i, k * 4 + j, (k + 1) * 4 + j, (k + 1) * 4 + i], 1) for k in range(m - 1)])
    caps = np.array([[3, 2, 1, 0], [(m - 1) * 4 + 0, (m - 1) * 4 + 1, (m - 1) * 4 + 2, (m - 1) * 4 + 3]])
    return geo.prim(V, [(F, False), (caps, False)])


def strand_mesh(spec, step=0.003):
    """One mesh for a whole cable. Returns the arrays and the layout needed to grow it:
    ns strands, m rings per strand, nr verts per ring, caps (two extra rings per strand at the end of its block)."""
    P = resample(spec["path"], step)
    tan, N, B = frames_along(P)
    acc = geo.MeshAcc()
    if spec.get("ribbon"):
        acc.add(ribbon(P, *spec["ribbon"]))
        return dict(A=acc.arrays(), ns=1, m=len(P), nr=4, caps=False)
    nr = 8
    for (dn, db) in spec["strands"]:
        acc.add(geo.tube(P + dn * N + db * B, spec["r"], nr, caps=True))
    return dict(A=acc.arrays(), ns=len(spec["strands"]), m=len(P), nr=nr, caps=True)


def screw_prim(r=0.0036, shaft=0.007):
    """Pan head screw: the seat of the head is at the origin, the shaft goes along +Z (the driving direction)."""
    head = geo.lathe([(0.0, -0.0024), (r * 0.6, -0.0024), (r, -0.0012), (r, 0.0), (0.0, 0.0)], 16)
    body = geo.cyl(r * 0.45, shaft, 8, z0=0.0)
    s1 = geo.box((r * 1.5, r * 0.28, 0.0009), c=(0, 0, -0.0023))
    s2 = geo.box((r * 0.28, r * 1.5, 0.0009), c=(0, 0, -0.0023))
    return geo.join(head, body), geo.join(s1, s2)


def screws():
    """(position of the seated head, driving direction, landing time, kind)."""
    out = []
    for n, i in enumerate(SCREW_HOLES):
        u, v = HOLES[i]
        out.append(((BX0 + u, Y_B, BZ0 + v), (0, 1, 0), T["board"] + 0.3 + 0.05 * n, "board"))
    n = 0
    for c in TOP_FANS:
        for sx in (-1, 1):
            for sy in (-1, 1):
                out.append(((c[0] + sx * 0.0525, c[1] + sy * 0.0525, c[2] - FAN_D / 2), (0, 0, 1), T["fans"] + 0.42 + 0.03 * n, "fan"))
                n += 1
    for sy in (-1, 1):
        for sz in (-1, 1):
            out.append(((CASE["x0"], REAR_FAN[1] + sy * 0.0525, REAR_FAN[2] + sz * 0.0525), (1, 0, 0), T["fans"] + 0.5 + 0.03 * n, "fan"))
            n += 1
    for c in FRONT_FANS:
        for sy in (-1, 1):
            for sz in (-1, 1):
                out.append(((CASE["x1"], c[1] + sy * 0.0525, c[2] + sz * 0.0525), (-1, 0, 0), T["fans"] + 0.5 + 0.03 * n, "fan"))
                n += 1
    p = PSU
    for j, (y, z) in enumerate(((p["y0"] + 0.006, p["z0"] + 0.006), (p["y1"] - 0.006, p["z0"] + 0.006), (p["y0"] + 0.006, p["z1"] - 0.006), (p["y1"] - 0.006, p["z1"] - 0.006))):
        out.append(((CASE["x0"], y, z), (1, 0, 0), T["psu"] + 0.3 + 0.05 * j, "psu"))
    return out


def facts():
    """Numbers shown on screen: all of them come from this model."""
    gap = (RES["x"] - RES["r"]) - GPU["x1"]
    draw = SPEC["cpu_w"] + SPEC["gpu_w"] + SPEC["rest_w"]
    return dict(gpu_len_mm=round((GPU["x1"] - GPU["x0"]) * 1000), gpu_clear_mm=round(gap * 1000), draw_w=draw, psu_w=SPEC["psu_w"],
                headroom_pct=round(100 * (SPEC["psu_w"] - draw) / SPEC["psu_w"]), fans_in=len(FRONT_FANS), fans_out=len(TOP_FANS) + 1,
                fans=len(fan_list()), rad_mm=360, ram=len(RAM_U))


def build():
    OCC.clear()
    k = Kit()
    case(k)
    psu(k)
    motherboard(k)
    cpu_and_block(k)
    memory(k)
    cooling(k)
    paths = tubes(k)
    gpu(k)
    return k, paths


# ------------------------------------------------------------------ the desk set (static)
KEY_ROWS = [[1.0] * 16, [1.0] * 13 + [2.0, 1.0], [1.5] + [1.0] * 12 + [1.5, 1.0], [1.75] + [1.0] * 11 + [2.25, 1.0],
            [2.25] + [1.0] * 10 + [1.75, 1.0, 1.0], [1.25, 1.25, 1.25, 6.25, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]]


def keyboard():
    """Keyboard in its own frame: origin at the centre of the case bottom, +Y away from the user. Materials: 0 case, 1 caps, 2 glow."""
    acc = geo.MeshAcc()
    U = 0.01905
    W, D = 16 * U + 0.012, 6 * U + 0.012
    acc.add(geo.rbox(W, D, 0.014, 0.008, ch=0.002, n=6), mat=0)
    acc.add(geo.box((W - 0.01, D - 0.01, 0.0006), c=(0, 0, 0.0143)), mat=2)
    n = 0
    for r, row in enumerate(KEY_ROWS):
        x = -8 * U
        y = (2.5 - r) * U
        for w in row:
            cw = w * U
            acc.add(geo.cbox((cw - 0.0016, U - 0.0016, 0.0085), 0.0022, c=(x + cw / 2, y, 0.0146 + 0.00425 + 0.002)), mat=1)
            x += cw
            n += 1
    return acc.arrays(), n, (W, D)


def monitor():
    """27 inch monitor in its own frame: origin on the desk under the middle of the screen, the screen faces -Y.
    Materials: 0 dark body, 1 stand metal. Returns the body arrays and the screen rectangle (w, h, z centre, y)."""
    acc = geo.MeshAcc()
    w, h, zc = 0.598, 0.336, 0.3
    acc.add(geo.cbox((w + 0.016, 0.012, h + 0.016), 0.003, c=(0, 0.006, zc)), mat=0)
    acc.add(geo.cbox((0.2, 0.03, 0.16), 0.01, c=(0, 0.025, zc - 0.02)), mat=0)
    acc.add(geo.cbox((0.055, 0.022, zc - 0.03), 0.004, c=(0, 0.05, (zc - 0.03) / 2 + 0.008)), mat=1)
    acc.add(geo.rbox(0.25, 0.19, 0.008, 0.03, ch=0.0015, n=8), M=geo.T(0, 0.035, 0.0), mat=1)
    return acc.arrays(), (w, h, zc, -0.0002)


DESK = dict(monitor=(-0.7, 0.14, 0.0, math.radians(9.0)), keyboard=(-0.69, -0.3, 0.0031, math.radians(4.0)), mouse=(-0.42, -0.31),
            mat=(-0.68, -0.29, 0.8, 0.4), wall_y=0.56)


def desk():
    """Desk top, mat, mouse and the wall. Materials: 0 desk, 1 mat, 2 wall, 3 mouse, 4 mouse light."""
    acc = geo.MeshAcc()
    acc.add(geo.cbox((2.4, 1.2, 0.03), 0.002, c=(-0.3, -0.04, -0.015)), mat=0)
    mx, my, mw, md = DESK["mat"]
    acc.add(geo.rbox(mw, md, 0.003, 0.012, ch=0.0008, n=8), M=geo.T(mx, my, 0.0), mat=1)
    acc.add(geo.box((6.0, 0.02, 3.0), c=(-0.3, DESK["wall_y"] + 0.01, 1.2)), mat=2)
    sx, sy = DESK["mouse"]
    body = geo.xf(geo.sphere(1.0, 28, 16), geo.T(sx, sy, 0.0031 + 0.012) @ geo.R("z", 0.15) @ geo.Sc(0.031, 0.058, 0.03))
    Vb = body["V"].copy()
    Vb[:, 2] = np.maximum(Vb[:, 2], 0.0033)
    acc.add(dict(V=Vb, faces=body["faces"]), mat=3)
    acc.add(geo.xf(geo.torus(1.0, 0.03, 40, 6), geo.T(sx, sy, 0.0048) @ geo.R("z", 0.15) @ geo.Sc(0.029, 0.055, 0.03)), mat=4)
    return acc.arrays()
