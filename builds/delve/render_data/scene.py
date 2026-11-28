"""DELVE: a hand-drawn dungeon plan becomes a miniature dungeon, then the camera walks through it.

blender -b --factory-startup -P scene.py -- --data DIR --kit DIR --out DIR --frames 0-23
        [--fps 30] [--samples 128] [--pct 100] [--gpu] [--noblur] [--shots "film@2.0,top@8"] [--write-sched]
1 cell = 1.5 m of dungeon = 15 mm of model.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
KIT = _argv[_argv.index("--kit") + 1] if "--kit" in _argv else os.path.join(HERE, "..", "..", "..", "kit")
sys.path.insert(0, os.path.abspath(KIT))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import b3  # noqa: E402
import build  # noqa: E402
import geo  # noqa: E402
import layout as L  # noqa: E402
from b3 import S, arg, log  # noqa: E402

DATA = os.path.abspath(arg("--data", HERE))
OUT = os.path.abspath(arg("--out", os.path.join(HERE, "out")))
FPS = int(arg("--fps", "30"))
DUR = 24.0
NF = int(round(DUR * FPS))
SAMPLES = int(arg("--samples", "128"))
PCT = int(arg("--pct", "100"))
GPU = arg("--gpu", flag=True)
NOBLUR = arg("--noblur", flag=True)
CAMMODE = arg("--cam", "film")
CS = 0.015
OX, OY = 14.0, 13.0

# ------------------------------------------------------------------ timeline (seconds)
T_PAINT0, T_PAINTD = 8.55, 0.9
T_DIM0, T_DIM1 = 9.5, 11.2
T_CLOSE = {"vault": 9.6, "door": 9.75, "lava": 9.9, "gate": 10.1, "hall": 10.25, "trap": 10.5, "entry": 10.75}
T_LAVA0, T_LAVA1 = 4.0, 5.2
T_PLATE = 13.3
BLADE_A, BLADE_P = math.radians(24.0), 1.2
T_GATE0, T_GATE1 = 15.7, 16.5
T_DOOR0, T_DOOR1 = 18.8, 19.7
T_LIDS = [20.3, 20.65, 21.0]
T_CRYSTAL = 21.3


def sstep(x, a, b):
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def C(x, y, z=0.0):
    """Cell coordinates to model metres."""
    return ((x - OX) * CS, (y - OY) * CS, z * CS)


def to_model(V):
    V = np.asarray(V, np.float32).copy()
    V[:, 0] -= OX
    V[:, 1] -= OY
    return V * CS


MC = geo.Sc(CS) @ geo.T(-OX, -OY, 0.0)  # cells -> model for whole primitives

scene = b3.reset()
b3.setup(scene, FPS, NF, samples=SAMPLES, gpu=GPU, pct=PCT, blur=not NOBLUR, view="AgX", look="AgX - Medium High Contrast",
         exposure=float(arg("--exposure", "0.0")), noise=0.012, clamp_indirect=5.0, volume_bounces=0)
U = b3.Uniforms(scene, NF, FPS)
U.track("Dim", lambda t: sstep(t, T_DIM0, T_DIM1))
U.track("Lava", lambda t: sstep(t, T_LAVA0, T_LAVA1))
U.track("Flash", lambda t: 1.0 - sstep(t, 9.5, 10.3))  # the landing flash goes out with the table lights
rng = np.random.default_rng(12)

# ------------------------------------------------------------------ path distance (for the schedule)
PATH = np.array(L.PATH, float)
PSEG = np.linalg.norm(PATH[1:] - PATH[:-1], axis=1)
PCUM = np.concatenate([[0], np.cumsum(PSEG)])
SMAX = float(PCUM[-1])


def s_path(x, y):
    p = np.array([x, y])
    best, bs = 1e9, 0.0
    for k in range(len(PSEG)):
        a, b = PATH[k], PATH[k + 1]
        u = np.clip(((p - a) @ (b - a)) / (PSEG[k] ** 2), 0, 1)
        d = np.linalg.norm(a + (b - a) * u - p)
        if d < best:
            best, bs = d, PCUM[k] + u * PSEG[k]
    return bs


# ------------------------------------------------------------------ static parts (the swarm)
acc = geo.MeshAcc()
counts = dict(base=build.base(acc), floor=build.floor(acc), walls=build.walls(acc), arches=build.arches(acc),
              pillars=build.pillars(acc), lava=build.lava_room(acc), ceiling=build.ceiling(acc))
FLAMES = build.torches(acc) + build.braziers(acc)
build.props(acc)
LIDS = build.vault(acc)
COIN_POS, COIN_ROT, COIN_PILE, MOUNDS = build.coin_piles()
for k, (x, y, R, H) in enumerate(MOUNDS):
    build.add(acc, build.mound(R * 0.97, H * 0.96), M=geo.T(x, y, 0.0), mat=build.GOLD, kind="mound", stage=4, rnd=0.5, pile=k)
A = acc.arrays()
A["V"] = to_model(A["V"])
INFO = acc.pinfo
P = acc.nparts
log("parts", P, "verts", len(A["V"]), counts)

T_land = np.zeros(P, np.float32)
D_fly = np.zeros(P, np.float32)
O_fly = np.zeros((P, 3), np.float32)
ANG = np.zeros(P, np.float32)
S0 = np.full(P, 0.5, np.float32)
REV = np.zeros(P, np.float32)
Cc = np.zeros((P, 3), np.float32)
vp = A["vpart"]
order = np.argsort(vp, kind="stable")
bounds = np.searchsorted(vp[order], np.arange(P + 1))
for i, inf in enumerate(INFO):
    idx = order[bounds[i]:bounds[i + 1]]
    Cc[i] = A["V"][idx].mean(0)
    s = s_path(inf["x"], inf["y"]) / SMAX
    r = rng.random()
    st = inf["stage"]
    kind = inf["kind"]
    if st == -1:
        T_land[i] = 0.75 + s * 0.55 + r * 0.12
    elif st == 0:
        T_land[i] = 1.0 + s * 1.95 + r * 0.25
    elif st == 1:
        T_land[i] = 2.3 + s * 2.6 + inf.get("course", 2) * 0.12 + r * 0.22
    elif st == 2:
        T_land[i] = 5.0 + s * 1.55 + r * 0.3
    elif st == 3:
        T_land[i] = 6.1 + s * 1.5 + r * 0.3
    elif st == 4:
        T_land[i] = 7.5 + r * 0.7 if kind != "mound" else 7.35 + 0.12 * inf.get("pile", 0)
    else:
        room = inf["room"]
        x0, y0, x1, y1 = L.ROOMS[room]
        horiz = (x1 - x0) >= (y1 - y0)
        along = (inf["x"] - x0) / max(x1 - x0, 1e-6) if horiz else (inf["y"] - y0) / max(y1 - y0, 1e-6)
        T_land[i] = T_CLOSE[room] + (1.0 - along) * 0.25 + (0.0 if kind == "beam" else 0.08)
    D_fly[i] = 0.3 + 0.12 * rng.random()
    if st == 5:
        horiz = (L.ROOMS[inf["room"]][2] - L.ROOMS[inf["room"]][0]) >= (L.ROOMS[inf["room"]][3] - L.ROOMS[inf["room"]][1])
        O_fly[i] = (0.0, 6.5 * CS, 0.6 * CS) if horiz else (6.5 * CS, 0.0, 0.6 * CS)
        D_fly[i] = 0.34
        S0[i] = 1.0
    elif kind == "mound":
        O_fly[i] = (0, 0, -0.5 * CS)
        S0[i] = 0.15
        D_fly[i] = 0.5
    elif st == -1:
        O_fly[i] = (rng.normal(0, 1.0) * CS, -5.0 * CS, 1.5 * CS)
        S0[i] = 0.9
    else:
        O_fly[i] = (rng.normal(0, 1.2) * CS, rng.normal(0, 1.2) * CS, (3.5 + 3.0 * rng.random()) * CS)
        ANG[i] = rng.normal(0, 1.3) if kind in ("floor", "wall", "rock", "arch", "bridge", "stair") else rng.normal(0, 0.5)
    REV[i] = T_PAINT0 + s * T_PAINTD
AX = rng.normal(0, 1, (P, 3))
stone_kinds = ("floor", "wall", "arch", "stair", "pillar", "rock", "bridge", "pedestal", "ceil", "base")
stone_T = np.sort(np.array([T_land[i] for i, inf in enumerate(INFO) if inf["kind"] in stone_kinds]))


# ------------------------------------------------------------------ materials
def finish(nt, out, painted, rough, metal=0.0, emit=None, normal=None, **kw):
    """Shared wrapper: grey primer until the paint wave (attribute rev), a warm flash on landing."""
    T = U.get(nt, "Time")
    k = T.smooth(b3.attr(nt, "rev") - 0.05, b3.attr(nt, "rev") + 0.12)
    flash = T.pulse(b3.attr(nt, "land"), 0.02, 0.3) * U.get(nt, "Flash")
    base = b3.mixc(nt, k, (0.2, 0.2, 0.21), painted)
    r = b3.mixf(nt, k, 0.82, rough)
    m = (k * metal) if isinstance(metal, S) else (k * metal if metal else 0.0)
    em = b3.vmath(nt, "SCALE", b3.rgb(nt, (1.0, 0.75, 0.4)), scale=flash * 1.6)
    if emit is not None:
        em = b3.vmath(nt, "ADD", em, b3.vmath(nt, "SCALE", emit, scale=k))
    return b3.pbr(nt, out, color=base, rough=r, metal=m, emit=em, emit_strength=1.0, normal=normal, **kw)


def rest_c(nt):
    """Rest position in cell units (stable while a part is flying)."""
    return b3.mapping(nt, b3.attr(nt, "rest", out="Vector"), scale=(1 / CS, 1 / CS, 1 / CS))


def mat_stone(name, tones, moss=True, warm=0.0):
    m, nt, out = b3.new_mat(name)
    rc = rest_c(nt)
    rnd = b3.attr(nt, "rnd")
    n1 = b3.noise(nt, rc, scale=2.4, detail=5.0, rough=0.6)
    n2 = b3.noise(nt, rc, scale=22.0, detail=3.0)
    col = b3.ramp(nt, rnd, [(0.0, tones[0]), (0.5, tones[1]), (1.0, tones[2])])
    fam = b3.white(nt, b3.comb(nt, rnd * 91.0, rnd * 17.0, 3.0))
    col = b3.mixc(nt, fam.lt(0.28) * 0.45, col, (0.2, 0.13, 0.08), mode="MULTIPLY" if False else "MIX")
    col = b3.mixc(nt, fam.gt(0.74) * 0.4, col, (0.09, 0.12, 0.16))
    col = b3.mixc(nt, n1 * 0.55, col, tuple(c * 0.45 for c in tones[0]))
    col = b3.mixc(nt, n2.smooth(0.6, 0.85) * 0.35, col, tuple(min(c * 1.5, 1.0) for c in tones[2]))
    point = b3.geom(nt, "Pointiness")
    col = b3.mixc(nt, point.smooth(0.52, 0.62) * 0.55, col, tuple(min(c * 1.7, 1.0) for c in tones[2]))
    if moss:
        x, y, z = b3.sep(nt, rc)
        mm = (1.0 - z.smooth(0.05, 1.1)) * b3.noise(nt, rc, scale=1.3, detail=3.0).smooth(0.5, 0.68)
        col = b3.mixc(nt, mm * 0.7, col, (0.05, 0.085, 0.03))
    nrm = b3.bump(nt, n2 * 0.6 + n1 * 0.4, strength=0.45, distance=0.0004)
    finish(nt, out, col, 0.82, normal=nrm)
    return m


def mat_wood():
    m, nt, out = b3.new_mat("Wood")
    rc = rest_c(nt)
    rnd = b3.attr(nt, "rnd")
    g = b3.wave(nt, b3.mapping(nt, rc, scale=(3.0, 3.0, 0.35)), scale=1.0, dist=3.0, detail=2.0)
    n = b3.noise(nt, b3.mapping(nt, rc, scale=(40.0, 40.0, 4.0)), scale=1.0, detail=3.0)
    f = g * 0.3 + n * 0.7
    col = b3.ramp(nt, f, [(0.25, (0.16, 0.092, 0.045)), (0.8, (0.1, 0.055, 0.028))])
    col = b3.mixc(nt, rnd * 0.4, col, (0.3, 0.19, 0.1))
    finish(nt, out, col, 0.62, normal=b3.bump(nt, f, strength=0.4, distance=0.0003))
    return m


def mat_iron():
    m, nt, out = b3.new_mat("Iron")
    rc = rest_c(nt)
    n = b3.noise(nt, rc, scale=14.0, detail=4.0)
    rust = n.smooth(0.55, 0.75)
    col = b3.mixc(nt, rust, (0.035, 0.036, 0.04), (0.16, 0.07, 0.03))
    finish(nt, out, col, b3.mixf(nt, rust, 0.38, 0.8), metal=1.0 - rust * 0.7, normal=b3.bump(nt, n, strength=0.3, distance=0.0002))
    return m


def mat_gold(name="Gold", prim=True):
    m, nt, out = b3.new_mat(name)
    n = b3.noise(nt, b3.geom(nt, "Position"), scale=900.0, detail=2.0)
    col = b3.mixc(nt, n * 0.4, (1.0, 0.72, 0.2), (0.92, 0.55, 0.12))
    nrm = b3.bump(nt, n, strength=0.2, distance=0.00008)
    if prim:
        finish(nt, out, col, 0.24, metal=1.0, normal=nrm)
    else:
        b3.pbr(nt, out, color=col, rough=0.24, metal=1.0, normal=nrm)
    return m


def mat_rock():
    """Basalt for the lava banks and the terrain base: glows where it sits in the lava."""
    m, nt, out = b3.new_mat("Rock")
    rc = rest_c(nt)
    x, y, z = b3.sep(nt, rc)
    n = b3.noise(nt, rc, scale=5.0, detail=5.0, rough=0.65)
    col = b3.mixc(nt, n, (0.03, 0.028, 0.03), (0.1, 0.09, 0.085))
    lx0, ly0, lx1, ly1 = L.LAVA
    inlava = x.gt(lx0 - 0.3) * x.lt(lx1 + 0.3) * y.gt(ly0 - 0.3) * y.lt(ly1 + 0.3)
    hot = (1.0 - z.smooth(-0.5, -0.22)) * inlava * U.get(nt, "Lava")
    em = b3.vmath(nt, "SCALE", b3.rgb(nt, (1.0, 0.25, 0.03)), scale=hot * (0.6 + n * 2.2))
    finish(nt, out, col, 0.85, emit=em, normal=b3.bump(nt, n, strength=0.6, distance=0.0005))
    return m


def mat_coal():
    m, nt, out = b3.new_mat("Coal")
    T = U.get(nt, "Time")
    n = b3.noise(nt, rest_c(nt), scale=9.0, detail=2.0, w=T * 0.6)
    glow = n.smooth(0.35, 0.7)
    dim = U.get(nt, "Dim")
    em = b3.vmath(nt, "SCALE", b3.rgb(nt, (1.0, 0.3, 0.04)), scale=glow * 6.0 * dim)
    finish(nt, out, (0.02, 0.018, 0.017), 0.9, emit=em)
    return m


def mat_bone():
    m, nt, out = b3.new_mat("Bone")
    finish(nt, out, (0.62, 0.57, 0.46), 0.6)
    return m


def mat_lava():
    m, nt, out = b3.new_mat("LavaFlow")
    T = U.get(nt, "Time")
    on = U.get(nt, "Lava")
    pc = b3.mapping(nt, b3.geom(nt, "Position"), scale=(1 / CS, 1 / CS, 1 / CS))
    x, y, z = b3.sep(nt, pc)
    flow = b3.comb(nt, x * 0.55 - T * 0.22, y * 0.9, 0.0)
    n1 = b3.noise(nt, flow, scale=1.6, detail=5.0, rough=0.62, w=T * 0.12, dist=0.6)
    n2 = b3.voronoi(nt, b3.comb(nt, x * 1.4 - T * 0.3, y * 1.4, T * 0.1), scale=1.0, out=0)
    heat = (n1 * 0.75 + (1.0 - n2) * 0.45).smooth(0.38, 0.92)
    col = b3.ramp(nt, heat, [(0.0, (0.02, 0.004, 0.0)), (0.25, (0.5, 0.03, 0.0)), (0.55, (1.0, 0.22, 0.01)), (0.85, (1.0, 0.6, 0.08)), (1.0, (1.0, 0.92, 0.5))])
    e = b3.emission(nt, col, (0.25 + heat * 9.0) * on)
    crust = b3.pbr(nt, None, color=(0.02, 0.015, 0.012), rough=0.6)
    mix = b3.mix_shader(nt, heat.smooth(0.0, 0.25), crust.outputs[0], e)
    nt.links.new(mix.sock, out.inputs["Surface"])
    return m


def mat_flame():
    """Procedural volumetric flame in the object space of the flame proxy (a cylinder 0.34 x 0.34 x 0.72 cells)."""
    m, nt, out = b3.new_mat("Flame")
    T = U.get(nt, "Time")
    ign = b3.attr(nt, "ign", kind="INSTANCER")
    r0 = b3.attr(nt, "rnd", kind="INSTANCER")
    pc = b3.mapping(nt, b3.texco(nt, "Object"), scale=(1 / CS, 1 / CS, 1 / CS))
    x, y, z = b3.sep(nt, pc)
    h = (z / 0.7).sat()
    n = b3.noise(nt, b3.comb(nt, x * 7.0, y * 7.0, z * 4.2 - T * 6.0), scale=1.0, detail=2.0, w=T * 1.4 + r0 * 37.0)
    sway = b3.noise(nt, b3.comb(nt, z * 2.0 - T * 3.0, r0 * 9.0, 0.0), scale=1.0, detail=1.0) - 0.5
    xs = x - sway * 0.09 * h
    r = (xs * xs + y * y).sqrt() + (n - 0.5) * 0.12 * (h + 0.2)
    rad = (h ** 0.38) * (1.0 - h) * 0.3 + 0.012
    dens = (1.0 - r / rad).sat()
    on = T.smooth(ign, ign + 0.4)
    heat = dens * (1.12 - h)
    col = b3.ramp(nt, heat, [(0.0, (0.0, 0.0, 0.0)), (0.1, (0.6, 0.04, 0.0)), (0.32, (1.0, 0.27, 0.02)), (0.62, (1.0, 0.62, 0.14)), (1.0, (1.0, 0.92, 0.62))])
    e = b3.emission(nt, col, dens * on * 5200.0)
    nt.links.new(e.sock, out.inputs["Volume"])
    return m


FLK = float(arg("--flame", "1.0"))


def mat_flame_shell(level):
    """One of three nested teardrop shells: emission cut into rising tongues by animated noise."""
    m, nt, out = b3.new_mat(f"FlameShell{level}")
    T = U.get(nt, "Time")
    ign = b3.attr(nt, "ign", kind="INSTANCER")
    r0 = b3.attr(nt, "rnd", kind="INSTANCER")
    pc = b3.mapping(nt, b3.texco(nt, "Object"), scale=(1 / CS, 1 / CS, 1 / CS))
    x, y, z = b3.sep(nt, pc)
    sc = (1.0, 0.7, 0.42)[level]
    h = (z / (0.7 * (0.75 + 0.25 * sc))).sat()
    n1 = b3.noise(nt, b3.comb(nt, x * 7.0, y * 7.0, z * 2.2 - T * 4.5), scale=1.0, detail=2.0, w=T * 1.1 + r0 * 37.0)
    n2 = b3.noise(nt, b3.comb(nt, x * 16.0, y * 16.0, z * 6.0 - T * 8.0), scale=1.0, detail=1.0, w=T * 2.0 + r0 * 11.0)
    face = 1.0 - node_layer(nt)
    field = n1 * 0.75 + n2 * 0.25 + face * 0.55 - h * (0.95, 0.72, 0.5)[level] - (0.3, 0.26, 0.2)[level]
    a = field.smooth(0.0, 0.22) * (0.42, 0.62, 1.0)[level]
    on = T.smooth(ign, ign + 0.4)
    lo = ((1.0, 0.22, 0.015), (1.0, 0.42, 0.03), (1.0, 0.72, 0.2))[level]
    hi = ((0.75, 0.035, 0.0), (1.0, 0.16, 0.01), (1.0, 0.42, 0.05))[level]
    e = b3.emission(nt, b3.mixc(nt, h, lo, hi), (2.2, 3.6, 6.5)[level] * FLK)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = b3.mix_shader(nt, a * on, tr.outputs[0], e)
    nt.links.new(mix.sock, out.inputs["Surface"])
    return m


def mat_crystal():
    m, nt, out = b3.new_mat("Crystal")
    T = U.get(nt, "Time")
    on = 0.5 + T.smooth(T_CRYSTAL, T_CRYSTAL + 1.2) * 1.3 + ((T * 5.0).sin() * 0.08)
    fres = node_layer(nt)
    col = b3.mixc(nt, fres, (0.01, 0.22, 0.8), (0.25, 0.8, 1.0))
    em = b3.vmath(nt, "SCALE", col, scale=on * 0.75)
    b3.pbr(nt, out, color=(0.1, 0.5, 0.9), rough=0.04, coat=1.0, coat_rough=0.02, emit=em, emit_strength=1.0, ior=1.7, spec=1.0)
    return m


def node_layer(nt):
    n = nt.nodes.new("ShaderNodeLayerWeight")
    n.inputs["Blend"].default_value = 0.35
    return S(nt, n.outputs["Facing"])


def mat_paper():
    m, nt, out = b3.new_mat("Paper")
    img = b3.image(os.path.join(DATA, "sketch.png"), "sRGB")
    x, y, z = b3.sep(nt, b3.texco(nt, "Object"))
    w, h = (L.GW + 8) * CS, (L.GH + 8) * CS
    col = b3.tex(nt, img, b3.comb(nt, x / w + 0.5, y / h + 0.5, 0.0), ext="EXTEND")
    n = b3.noise(nt, b3.texco(nt, "Object"), scale=600.0, detail=3.0)
    b3.pbr(nt, out, color=col, rough=0.78, normal=b3.bump(nt, n, strength=0.08, distance=0.0001))
    return m


def mat_table():
    m, nt, out = b3.new_mat("Table")
    pos = b3.geom(nt, "Position")
    g = b3.wave(nt, b3.mapping(nt, pos, scale=(1.2, 9.0, 1.2)), scale=1.0, dist=2.5, detail=2.0)
    n = b3.noise(nt, b3.mapping(nt, pos, scale=(14.0, 140.0, 14.0)), scale=1.0, detail=4.0)
    f = g * 0.3 + n * 0.7
    col = b3.ramp(nt, f, [(0.25, (0.105, 0.058, 0.03)), (0.8, (0.055, 0.03, 0.016))])
    b3.pbr(nt, out, color=col, rough=0.42, coat=0.25, coat_rough=0.2, normal=b3.bump(nt, f, strength=0.12, distance=0.0002))
    return m


M_STONE = mat_stone("Stone", ((0.085, 0.082, 0.08), (0.15, 0.143, 0.132), (0.225, 0.21, 0.19)))
M_TRAP = mat_stone("TrapStone", ((0.14, 0.05, 0.04), (0.22, 0.08, 0.06), (0.3, 0.13, 0.09)), moss=False)


def mat_steel():
    m, nt, out = b3.new_mat("Steel")
    n = b3.noise(nt, rest_c(nt), scale=30.0, detail=3.0)
    col = b3.mixc(nt, n * 0.5, (0.62, 0.63, 0.66), (0.4, 0.4, 0.43))
    finish(nt, out, col, b3.mixf(nt, n, 0.38, 0.55), metal=0.7, normal=b3.bump(nt, n, strength=0.15, distance=0.0001))
    return m


M_STEEL = mat_steel()
M_WOOD, M_IRON, M_GOLD, M_ROCK, M_COAL, M_BONE = mat_wood(), mat_iron(), mat_gold(), mat_rock(), mat_coal(), mat_bone()
MATS = [M_STONE, M_WOOD, M_IRON, M_GOLD, M_ROCK, M_TRAP, M_COAL, M_BONE]


def with_attrs(ob, land, rev, rnd=None):
    me = ob.data
    n = len(me.vertices)
    V = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", V)
    b3.set_attr(me, "land", np.full(n, land, np.float32))
    b3.set_attr(me, "rev", np.full(n, rev, np.float32))
    b3.set_attr(me, "rnd", np.full(n, 0.5 if rnd is None else rnd, np.float32))
    b3.set_attr(me, "rest", V.reshape(n, 3))
    return ob


DUN = b3.mesh_from("Dungeon", A, MATS)
me = DUN.data
b3.set_attr(me, "land", T_land[vp])
b3.set_attr(me, "rev", REV[vp])
b3.set_attr(me, "rest", A["V"])
SW = b3.Swarm(DUN, vp, Cc, T_land, D_fly, O_fly, AX, ANG, S0=S0, K=3.0)

# ------------------------------------------------------------------ table, paper, props
Z_PAPER = -0.775
PAPER = b3.obj_from_prim("Paper", geo.box(((L.GW + 8) * CS, (L.GH + 8) * CS, 0.0006)), mat_paper())
PAPER.location = (0.0, 0.0, Z_PAPER * CS - 0.0003)
Z_TABLE = Z_PAPER * CS - 0.0008
TABLE = b3.obj_from_prim("TableTop", geo.plane(9.0, 9.0, z=Z_TABLE), mat_table())


def glossy(name, color, rough=0.12, sss=0.0):
    m, nt, out = b3.new_mat(name)
    kw = dict(color=color, rough=rough, coat=1.0, coat_rough=0.05)
    if sss:
        kw.update(sss=sss, sss_radius=(0.004, 0.002, 0.001))
    b3.pbr(nt, out, **kw)
    return m


acc2 = geo.MeshAcc()
zt = Z_PAPER
for (x, y, rr, col_i, rot) in ((3.0, 20.0, 0.85, 0, 0.4), (5.6, 22.6, 0.85, 1, 1.9)):
    d = geo.xf(build.d20(), geo.Sc(rr))
    # rest on a face: the lowest vertex triple sets the height
    Rm = geo.R("z", rot) @ geo.R((1, 0.3, 0), 0.65)
    V = geo.apply(Rm, d["V"])
    acc2.add(d, M=MC @ geo.T(x, y, zt - V[:, 2].min()) @ Rm, mat=col_i)
for (x, y, col_i, rot) in ((1.6, 16.6, 2, 0.3), (4.3, 17.3, 0, 1.1)):
    acc2.add(geo.cbox((0.72, 0.72, 0.72), 0.09), M=MC @ geo.T(x, y, zt + 0.36) @ geo.R("z", rot), mat=col_i)
pen = geo.join(geo.xf(geo.cyl(0.24, 9.0, n=6), geo.R("y", math.pi / 2)), geo.xf(geo.frustum(0.24, 0.05, 0.8, n=6), geo.T(9.0, 0, 0) @ geo.R("y", math.pi / 2)))
acc2.add(pen, M=MC @ geo.T(2.5, 27.2, zt + 0.24) @ geo.R("z", -0.25), mat=3)
acc2.add(geo.cbox((2.3, 1.0, 0.6), 0.1), M=MC @ geo.T(10.2, 21.3, zt + 0.3) @ geo.R("z", 0.5), mat=4)
mug = geo.lathe([(0.0, 0.0), (2.5, 0.0), (2.75, 0.3), (2.8, 6.0), (2.55, 6.0), (2.5, 0.6), (0.0, 0.5)], 40)
acc2.add(mug, M=MC @ geo.T(33.2, -2.4, zt), mat=5)
acc2.add(geo.xf(geo.torus(1.7, 0.36, 24, 10), geo.T(0, 0, 3.0) @ geo.R("x", math.pi / 2)), M=MC @ geo.T(33.2 + 2.9, -2.4, zt), mat=5)
acc2.add(geo.cyl(2.5, 0.05, 40, z0=5.2), M=MC @ geo.T(33.2, -2.4, zt), mat=6)
b3.mesh_from("TableProps", acc2.arrays(), [glossy("DieRed", (0.5, 0.02, 0.03), sss=0.3), glossy("DieTeal", (0.0, 0.3, 0.33), sss=0.3),
                                           glossy("DieIvory", (0.75, 0.72, 0.62), 0.25), b3.simple("PencilY", (0.75, 0.5, 0.04), rough=0.4),
                                           b3.simple("Eraser", (0.7, 0.3, 0.32), rough=0.8), glossy("Mug", (0.82, 0.8, 0.76), 0.2),
                                           b3.simple("Coffee", (0.03, 0.015, 0.008), rough=0.1)])

# ------------------------------------------------------------------ mechanisms (actors)
ACT = b3.Actors()


def fly_then(ob, T, base_M, fn=None, D=0.35, O=(0, 0, 4.5 * CS), s0=0.5):
    """Actor that flies in at T and then follows fn(t) (a matrix in model space applied before base_M)."""

    def f(t):
        M = Matrix(base_M.tolist()) if isinstance(base_M, np.ndarray) else base_M
        if fn is not None:
            M = M @ fn(t)
        return Matrix.Translation(M.translation) @ b3.fly_matrix(t, T, D, O, s0=s0) @ Matrix.Translation(-M.translation) @ M

    ACT.add(ob, f)
    return ob


def actor_mesh(name, parts, mats, land, rev):
    a = geo.MeshAcc()
    for p, mi in parts:
        a.add(geo.xf(p, geo.Sc(CS)), mat=mi)
    ob = b3.mesh_from(name, a.arrays(), mats)
    return with_attrs(ob, land, rev)


def rev_at(x, y):
    return T_PAINT0 + s_path(x, y) / SMAX * T_PAINTD


def Mcell(x, y, z=0.0, rz=0.0):
    return Matrix.Translation(Vector(C(x, y, z))) @ Matrix.Rotation(rz, 4, "Z")


# pressure plate
px0, py0, px1, py1 = L.PLATE
plate = actor_mesh("Plate", [(geo.cbox((px1 - px0, py1 - py0 - 0.06, 0.2), 0.03, c=(0, 0, -0.07)), 0)], [M_TRAP], 6.3, rev_at(10, 5))
fly_then(plate, 6.3, Mcell((px0 + px1) / 2, (py0 + py1) / 2, 0.035), lambda t: Matrix.Translation((0, 0, -0.085 * CS * sstep(t, T_PLATE - 0.05, T_PLATE + 0.08))))
# pendulum blade
pd = build.pendulum()
blade = actor_mesh("Pendulum", [(pd["rod"], 0), (pd["blade"], 1)], [M_IRON, M_STEEL], 6.6, rev_at(L.BLADE_X, 5))


def blade_fn(t):
    th = -BLADE_A if t < T_PLATE else -BLADE_A * math.cos(2 * math.pi * (t - T_PLATE) / BLADE_P)
    return Matrix.Rotation(th, 4, "X")


fly_then(blade, 6.6, Mcell(L.BLADE_X, 5.0, 2.28), blade_fn)
axle = actor_mesh("Axle", [(geo.xf(geo.cyl(0.06, 2.9, 10, z0=-1.45), geo.R("x", math.pi / 2)), 0)], [M_IRON], 6.5, rev_at(L.BLADE_X, 5))
fly_then(axle, 6.5, Mcell(L.BLADE_X, 5.0, 2.28))
# portcullis and winch wheel
gate = actor_mesh("Portcullis", [(build.portcullis(), 0)], [M_IRON], 6.9, rev_at(18, L.PORTCULLIS_Y))
fly_then(gate, 6.9, Mcell(18.0, L.PORTCULLIS_Y, 0.0), lambda t: Matrix.Translation((0, 0, 2.08 * CS * sstep(t, T_GATE0, T_GATE1))))
wheel_p = geo.join(geo.torus(0.42, 0.045, 24, 8), *[geo.xf(geo.cyl(0.03, 0.84, 6, z0=-0.42), geo.R("x", math.pi / 2) @ geo.R("y", a)) for a in (0, math.pi / 3, 2 * math.pi / 3)],
                   geo.cyl(0.08, 0.16, 10, z0=-0.08))
wheel = actor_mesh("Winch", [(geo.xf(wheel_p, geo.R("y", math.pi / 2)), 0)], [M_IRON], 7.0, rev_at(18, 9.6))
fly_then(wheel, 7.0, Mcell(18.86, 9.55, 1.25), lambda t: Matrix.Rotation(-7.0 * sstep(t, T_GATE0, T_GATE1), 4, "X"))
# doors
for side, hx in ((1, 17.0), (-1, 19.0)):
    dl = build.door_leaf(side)
    leaf = actor_mesh(f"Door{side}", [(dl["wood"], 0), (dl["iron"], 1)], [M_WOOD, M_IRON], 7.2, rev_at(18, L.DOOR_Y))
    fly_then(leaf, 7.2, Mcell(hx, L.DOOR_Y, 0.0),
             (lambda sd: (lambda t: Matrix.Rotation(sd * math.radians(104.0) * (sstep(t, T_DOOR0, T_DOOR1) + 0.03 * math.sin(math.pi * sstep(t, T_DOOR1, T_DOOR1 + 0.5))), 4, "Z")))(side))
# chest lids
for k, (x, y, a) in enumerate(LIDS):
    lid = actor_mesh(f"Lid{k}", [(build.chest_lid(), 0), (geo.cbox((0.07, 0.62, 0.05), 0.008, c=(0, -0.3, 0.3)), 1)], [M_WOOD, M_IRON], 7.3 + 0.1 * k, rev_at(x, y))
    fly_then(lid, 7.3 + 0.1 * k, Mcell(x, y, 0.46, a) @ Matrix.Translation((0, 0.3 * CS, 0)),
             (lambda tk: (lambda t: Matrix.Rotation(-math.radians(105.0) * sstep(t, tk, tk + 0.45), 4, "X")))(T_LIDS[k]))
# crystal
crys = b3.obj_from_prim("Crystal", geo.xf(build.crystal(), geo.Sc(CS * 1.45)), mat_crystal())
cpx, cpy = L.PEDESTAL
fly_then(crys, 8.2, Mcell(cpx, cpy, 1.5), lambda t: Matrix.Translation((0, 0, 0.05 * CS * math.sin(t * 2.2))) @ Matrix.Rotation(t * 0.9, 4, "Z"), O=(0, 0, 2.0 * CS))

# ------------------------------------------------------------------ instances: coins, gems, spikes, flames, embers
nC = len(COIN_POS)
coin = b3.obj_from_prim("CoinProto", geo.xf(geo.cyl(0.062, 0.016, 12), geo.Sc(CS)), mat_gold("CoinGold", prim=False))
coin_T = (7.45 + 0.12 * COIN_PILE + rng.random(nC) * 0.5).astype(np.float32)
COINS = b3.instancer("Coins", to_model(COIN_POS), coin, attrs=dict(scl=np.zeros(nC, np.float32), rot=COIN_ROT.astype(np.float32)))
GEMC = [(0.9, 0.03, 0.06), (0.03, 0.7, 0.2), (0.05, 0.25, 0.95), (0.6, 0.1, 0.8)]
nG = 150
gi = rng.choice(nC, nG, replace=False)
gem_pos = COIN_POS[gi] + np.array([0, 0, 0.05])


def mat_gem():
    m, nt, out = b3.new_mat("Gem")
    r = b3.attr(nt, "rnd", kind="INSTANCER")
    col = b3.ramp(nt, r, [(0.0, GEMC[0]), (0.33, GEMC[1]), (0.66, GEMC[2]), (1.0, GEMC[3])], interp="CONSTANT")
    em = b3.vmath(nt, "SCALE", col, scale=0.5)
    b3.pbr(nt, out, color=col, rough=0.05, metal=0.6, emit=em, emit_strength=1.0, coat=1.0)
    return m


gem = b3.obj_from_prim("GemProto", geo.xf(geo.join(geo.frustum(0.06, 0.0, 0.05, 6), geo.xf(geo.frustum(0.06, 0.0, 0.07, 6), geo.R("x", math.pi))), geo.Sc(CS)), mat_gem())
GEMS = b3.instancer("Gems", to_model(gem_pos), gem, attrs=dict(scl=np.zeros(nG, np.float32), rnd=rng.random(nG).astype(np.float32),
                                                                  rot=rng.uniform(0, 3.1, (nG, 3)).astype(np.float32)))
gem_T = coin_T[gi] + 0.1
# spikes in the trap corridor
sp_xy = [(x, y) for x in np.arange(12.35, 13.75, 0.2) for y in (4.14, 4.34, 5.66, 5.86)]
nS = len(sp_xy)
spike = b3.obj_from_prim("SpikeProto", geo.xf(build.spike(), geo.Sc(CS)), M_IRON)
with_attrs(spike, 0.0, 0.0)
sp_T = np.array([14.0 + (x - 12.35) / 1.4 * 0.32 for x, y in sp_xy], np.float32)
SPIKES = b3.instancer("Spikes", to_model(np.array([(x, y, 0.0) for x, y in sp_xy])), spike, attrs=dict(scl=np.zeros((nS, 3), np.float32)))
# flames
nF = len(FLAMES)
fl_pos = np.array([(f[0], f[1], f[2]) for f in FLAMES], np.float32)
fl_scl = np.array([1.65 if f[3] > 1.5 else 1.0 for f in FLAMES], np.float32)
fl_ign = np.array([T_CLOSE.get(f[4], T_CLOSE["entry"]) + 0.12 + 0.3 * rng.random() for f in FLAMES], np.float32)
fl_rnd = rng.random(nF).astype(np.float32)
FL = None
if not arg("--noflame", flag=True):
    prof = [(0.0, 0.0), (0.085, 0.04), (0.125, 0.15), (0.112, 0.29), (0.07, 0.45), (0.028, 0.6), (0.0, 0.7)]
    facc = geo.MeshAcc()
    for lvl, sc_ in enumerate((1.0, 0.7, 0.42)):
        facc.add(geo.xf(geo.lathe(prof, 14), geo.Sc(CS * sc_, CS * sc_, CS * (0.75 + 0.25 * sc_))), mat=lvl)
    flame_ob = b3.mesh_from("FlameProto", facc.arrays(), [mat_flame_shell(0), mat_flame_shell(1), mat_flame_shell(2)])
    FL = b3.instancer("Flames", to_model(fl_pos), flame_ob, attrs=dict(scl=np.stack([fl_scl] * 3, 1), ign=fl_ign, rnd=fl_rnd,
                                                                      rot=np.zeros((nF, 3), np.float32)))
    FL.visible_shadow = False
    FL.visible_diffuse = False
LIGHTS = []
EK = float(arg("--torch", "0.19"))
for k, f in enumerate(FLAMES):
    big = f[3] > 1.5
    li = b3.point(f"Torch{k}", C(f[0], f[1], f[2] + (0.5 if big else 0.25)), energy=0.0, color=(1.0, 0.44, 0.11), radius=0.0016 * f[3])
    LIGHTS.append((li, float(fl_ign[k]), (0.11 if big else 0.045) * EK, rng.uniform(0, 100)))
# lava: surface, glow lights, embers
lx0, ly0, lx1, ly1 = L.LAVA
LAVA = b3.obj_from_prim("Lava", geo.plane((lx1 - lx0) * CS, (ly1 - ly0) * CS, z=0.0, nx=1, ny=1), mat_lava())
LAVA.location = C((lx0 + lx1) / 2, (ly0 + ly1) / 2, -0.45)
LAVA_L = [b3.area(f"LavaGlow{i}", C(x, (ly0 + ly1) / 2, -0.4), C(x, (ly0 + ly1) / 2, 2.0), (lx1 - lx0) * CS / 3.2, (ly1 - ly0) * CS, 0.0, (1.0, 0.3, 0.05))
          for i, x in enumerate((lx0 + 2.0, (lx0 + lx1) / 2, lx1 - 2.0))]
nE = 260
em_xy = np.stack([rng.uniform(lx0 + 0.2, lx1 - 0.2, nE), rng.uniform(ly0 + 0.1, ly1 - 0.1, nE)], 1)
em_ph, em_v, em_w = rng.random(nE), rng.uniform(0.25, 0.6, nE), rng.uniform(0, 6.28, nE)
ember = b3.obj_from_prim("EmberProto", geo.xf(geo.sphere(0.012, 6, 4), geo.Sc(CS)), None)
em_m, em_nt, em_out = b3.new_mat("Ember")
em_nt.links.new(b3.emission(em_nt, (1.0, 0.45, 0.08), 30.0).sock, em_out.inputs["Surface"])
ember.data.materials.append(em_m)
EMB = b3.instancer("Embers", np.zeros((nE, 3), np.float32), ember, attrs=dict(scl=np.zeros(nE, np.float32)))
VAULT_L = b3.point("VaultGlow", C(cpx, cpy, 1.6), energy=0.0, color=(0.3, 0.8, 1.0), radius=0.002)
# faint cool fills under the ceilings: colour contrast against the torches
COOL = []
for _name in ("entry", "trap", "hall", "gate", "lava", "vault"):
    _x0, _y0, _x1, _y1 = L.ROOMS[_name]
    COOL.append((b3.point("Cool_" + _name, C((_x0 + _x1) / 2, (_y0 + _y1) / 2, 1.25), energy=0.0, color=(0.35, 0.55, 1.0), radius=0.012),
                 T_CLOSE[_name], 0.007 * (_x1 - _x0) * (_y1 - _y0) / 36.0))
CHEST_L = [b3.point(f"ChestGlow{k}", C(x, y, 0.75), energy=0.0, color=(1.0, 0.75, 0.3), radius=0.002) for k, (x, y, a) in enumerate(LIDS)]

# ------------------------------------------------------------------ lights and world
BG = b3.world_color(scene, (0.5, 0.45, 0.4), 0.1)
KEY = b3.area("Key", (-0.55, -0.65, 0.85), (0.0, 0.0, 0.0), 0.6, 0.6, 46.0, (1.0, 0.86, 0.68))
FILL = b3.area("Fill", (0.7, -0.3, 0.6), (0.0, 0.05, 0.0), 0.9, 0.9, 12.0, (0.75, 0.85, 1.0))
BACK = b3.area("Back", (0.2, 0.9, 0.5), (0.0, 0.0, 0.02), 0.5, 0.8, 14.0, (1.0, 0.8, 0.6))
for _l in (KEY, FILL, BACK):
    _l.visible_glossy = False
    _l.visible_camera = False
LK = float(arg("--light", "0.42"))


def set_inst(ob, name, values):
    a = ob.data.attributes[name]
    v = np.ascontiguousarray(values, np.float32)
    a.data.foreach_set("vector" if v.ndim == 2 else "value", v.ravel())


def pop(t, T, dur=0.2):
    u = np.clip((t - T) / dur, 0.0, 1.0)
    return (1.0 - (1.0 - u) ** 3) * (1.0 + 0.2 * np.sin(u * math.pi))


def lights_at(t):
    dim = sstep(t, T_DIM0, T_DIM1)
    k = 1.0 - 0.965 * dim
    KEY.data.energy = 46.0 * LK * k
    FILL.data.energy = 12.0 * LK * k
    BACK.data.energy = 14.0 * LK * k
    BG.inputs["Strength"].default_value = 0.1 * LK * (1.0 - 0.9 * dim)
    for li, ign, e0, ph in LIGHTS:
        on = sstep(t, ign, ign + 0.4)
        fl = 0.82 + 0.1 * math.sin(t * 13.1 + ph) + 0.08 * math.sin(t * 29.7 + ph * 1.7)
        li.data.energy = e0 * on * fl
    lv = sstep(t, T_LAVA0, T_LAVA1)
    for i, la in enumerate(LAVA_L):
        la.data.energy = 0.55 * EK * lv * (0.9 + 0.1 * math.sin(t * 3.1 + i * 2.0))
    VAULT_L.data.energy = 0.11 * EK * (0.3 + sstep(t, T_CRYSTAL, T_CRYSTAL + 1.2)) * sstep(t, 8.2, 8.6)
    for li, tc, e0 in COOL:
        li.data.energy = e0 * sstep(t, tc, tc + 0.5)
    for k, li in enumerate(CHEST_L):
        li.data.energy = 0.05 * EK * sstep(t, T_LIDS[k], T_LIDS[k] + 0.5)


# ------------------------------------------------------------------ camera
CAM = b3.camera(scene, clip=(0.0006, 30.0))


def K(t, pos, tgt, lens, fstop, up=(0, 0, 1), focus=None):
    return dict(t=t, pos=C(*pos), tgt=C(*tgt), lens=lens, fstop=fstop, up=up, focus=focus)


keys = [
    K(0.0, (14, 13, 92), (14, 13, 0), 50, 8, up=(0, 1, 0)),
    K(0.9, (14, 12.6, 88), (14, 13, 0), 50, 8, up=(0, 1, 0)),
    K(2.6, (14, -14, 46), (14, 12, 0), 42, 11, up=(0, 0.6, 1)),
    K(4.4, (33, -6, 32), (14, 11, 0.5), 44, 11),
    K(6.2, (38, 18, 24), (16, 14, 1.0), 46, 13),
    K(7.8, (20, 40, 22), (16, 17, 1.0), 46, 13),
    K(9.0, (-8, 30, 24), (10, 12, 0.5), 42, 11),
    K(10.0, (-16, 8, 15), (6, 6, 1.0), 36, 16),
    K(10.8, (-9, 5, 4.6), (2, 5, 1.2), 28, 22),
    K(11.4, (-2.8, 5, 1.5), (4, 5, 1.1), 20, 64),
    K(12.3, (2.2, 5, 1.25), (7, 5, 1.1), 18, 90),
    K(13.1, (7.6, 5, 1.15), (11, 5, 1.0), 18, 90),
    K(13.5, (9.6, 5.0, 1.15), (12.5, 4.9, 1.0), 18, 90),
    K(13.9, (11.6, 4.42, 1.1), (14.5, 4.9, 1.05), 18, 90),
    K(14.5, (14.0, 5.0, 1.15), (17.0, 5.2, 1.1), 18, 90),
    K(15.3, (16.9, 5.4, 1.2), (18.2, 8.0, 1.1), 18, 90),
    K(16.0, (18.0, 8.0, 1.15), (18.0, 10.5, 1.1), 18, 90),
    K(16.7, (18.0, 10.2, 1.15), (18.0, 13.5, 1.0), 18, 90),
    K(17.3, (18.0, 12.3, 1.2), (18.0, 16.0, 0.9), 18, 90),
    K(18.1, (18.0, 14.6, 1.35), (18.0, 18.2, 1.0), 18, 90),
    K(18.9, (18.0, 16.6, 1.25), (18.0, 18.6, 1.05), 18, 90),
    K(19.6, (18.0, 17.6, 1.15), (18.0, 20.5, 1.05), 18, 90),
    K(20.1, (18.0, 18.9, 1.15), (18.0, 22.5, 1.0), 18, 90),
    K(21.4, (18.0, 20.6, 1.3), (18.0, 23.6, 1.2), 20, 64),
    K(24.0, (18.0, 21.7, 1.45), (18.0, 23.6, 1.45), 24, 45),
]
CP = b3.CamPath(keys)
CAMS = {
    "film": CP,
    "top": b3.CamPath([K(0, (14, 13, 92), (14, 13, 0), 50, 11, up=(0, 1, 0))]),
    "sw": b3.CamPath([K(0, (-8, -8, 34), (13, 11, 1), 45, 11)]),
    "torch": b3.CamPath([K(0, (4.2, 5.6, 1.5), (2.2, 7.0, 1.95), 40, 45)]),
    "se": b3.CamPath([K(0, (30, 2, 22), (17, 15, 1), 45, 11)]),
    "vault": b3.CamPath([K(0, (18.0, 20.0, 1.3), (18.0, 23.6, 1.2), 20, 64)]),
    "hall": b3.CamPath([K(0, (14.6, 5.0, 1.2), (18.5, 6.0, 1.1), 18, 90)]),
    "lava": b3.CamPath([K(0, (18.0, 12.4, 1.3), (18.0, 16.0, 0.9), 18, 90)]),
    "trap": b3.CamPath([K(0, (8.4, 5.0, 1.2), (12.0, 5.0, 1.0), 18, 90)]),
}


def on_frame(v):
    t = v / FPS
    SW.apply(t)
    ACT.apply(t)
    set_inst(COINS, "scl", pop(t, coin_T))
    set_inst(GEMS, "scl", pop(t, gem_T))
    sp = np.clip((t - sp_T) / 0.07, 0.0, 1.0)
    set_inst(SPIKES, "scl", np.stack([np.where(sp > 0, 1.0, 0.0), np.where(sp > 0, 1.0, 0.0), sp], 1))
    lv = sstep(t, T_LAVA0, T_LAVA1)
    u = np.mod(em_ph + t * em_v, 1.0)
    E = np.stack([em_xy[:, 0] + 0.25 * np.sin(em_w + t * 2.0 + u * 5.0), em_xy[:, 1] + 0.2 * np.cos(em_w * 1.3 + t * 1.7), -0.42 + u * 2.4], 1)
    EMB.data.vertices.foreach_set("co", to_model(E).ravel())
    set_inst(EMB, "scl", (1.0 - u) ** 1.5 * lv * (u > 0.02))
    if FL is not None:
        w_ = fl_rnd * 40.0
        sx = fl_scl * (1.0 + 0.06 * np.sin(t * 17.0 + w_))
        sz = fl_scl * (1.0 + 0.14 * np.sin(t * 11.3 + w_ * 1.7) + 0.07 * np.sin(t * 23.1 + w_))
        set_inst(FL, "scl", np.stack([sx, sx, sz], 1))
        set_inst(FL, "rot", np.stack([0.12 * np.sin(t * 7.1 + w_), 0.12 * np.sin(t * 5.3 + w_ * 1.3), np.zeros(nF)], 1))
        FL.data.update()
    if not NOBLUR and scene.frame_subframe == 0.0:
        scene.render.motion_blur_shutter = 0.5 - 0.26 * sstep(t, 10.6, 11.4)
    for ob in (COINS, GEMS, SPIKES, EMB):
        ob.data.update()
    LAVA.location = C((lx0 + lx1) / 2, (ly0 + ly1) / 2, -0.66 + 0.21 * lv)
    LAVA.scale = (1, 1, 1) if t > T_LAVA0 - 0.05 else (0, 0, 0)
    lights_at(t)
    CAMS[CAMMODE].apply(CAM, t)


if arg("--write-sched", flag=True):
    cam_xy = []
    for f in range(NF):
        M_, lens_, fs_, fd_, pc_, fw_ = CP.at(f / FPS)
        cam_xy.append([round(float(pc_[0] / CS + OX), 3), round(float(pc_[1] / CS + OY), 3), round(float(pc_[2] / CS), 3)])
    kinds = {}
    for i, inf in enumerate(INFO):
        kd = kinds.setdefault(inf["kind"], [0, 9e9, -9e9])
        kd[0], kd[1], kd[2] = kd[0] + 1, min(kd[1], float(T_land[i])), max(kd[2], float(T_land[i]))
    json.dump(dict(fps=FPS, frames=NF, kinds={k: [v[0], round(v[1], 3), round(v[2], 3)] for k, v in kinds.items()}, stones=stone_T.round(3).tolist(), all=np.sort(T_land).round(3).tolist(), parts=int(P),
                   coins=int(len(COIN_POS)), coin_t=np.sort(coin_T).round(3).tolist()[::20], torches=len(FLAMES),
                   ign=np.sort(fl_ign).round(3).tolist(), close=T_CLOSE, paint=[T_PAINT0, T_PAINTD], plate=T_PLATE,
                   gate=[T_GATE0, T_GATE1], door=[T_DOOR0, T_DOOR1], lids=T_LIDS, crystal=T_CRYSTAL, blade=[T_PLATE, BLADE_P],
                   lava=[T_LAVA0, T_LAVA1], spikes=[float(sp_T.min()), float(sp_T.max())], dim=[T_DIM0, T_DIM1], cam=cam_xy),
              open(os.path.join(DATA, "sched.json"), "w"))
    log("sched written")

if arg("--camcheck", flag=True):
    def _hc(scn, dg=None):
        on_frame(scn.frame_current + scn.frame_subframe)

    bpy.app.handlers.frame_change_pre.append(_hc)
    dirs = [Vector((x, y, z)).normalized() for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]
    rows = []
    for f in range(int(11.2 * FPS), NF):
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        M_, lens_, fs_, fd_, pc_, fw_ = CP.at(f / FPS)
        o = Vector(pc_)
        best = (9.0, "")
        for d in dirs:
            hit, loc, nrm, idx, ob, mat = scene.ray_cast(dg, o, d, distance=0.06)
            if hit and (loc - o).length < best[0]:
                best = ((loc - o).length, ob.name)
        rows.append((f / FPS, best[0] / CS, best[1], pc_[0] / CS + OX, pc_[1] / CS + OY, pc_[2] / CS))
    for r in rows[::6]:
        log(f"cam t={r[0]:5.2f} at ({r[3]:5.2f},{r[4]:5.2f},{r[5]:4.2f}) nearest {r[1]:5.2f} cells  {r[2]}")
    worst = sorted(rows, key=lambda r: r[1])[:10]
    for r in worst:
        log(f"WORST t={r[0]:5.2f} nearest {r[1]:5.2f} cells ({r[1] * 15:.1f} mm) {r[2]}")
    raise SystemExit(0)

b3.bloom(scene, threshold=1.2, strength=0.5, size=0.55, clamp=40.0)
SHOTS = arg("--shots", "")
if SHOTS:
    import time as _time
    os.makedirs(OUT, exist_ok=True)
    cur = {"t": 0.0}

    def _h(scn, dg=None):
        on_frame(cur["t"] * FPS + scn.frame_subframe)

    bpy.app.handlers.frame_change_pre.append(_h)
    for item in SHOTS.split(","):
        cam_name, tt = item.split("@")
        CAMMODE = cam_name
        cur["t"] = float(tt)
        t0 = _time.time()
        scene.frame_set(int(round(float(tt) * FPS)))
        scene.render.filepath = os.path.join(OUT, f"shot_{cam_name}_{float(tt):05.2f}.png")
        bpy.ops.render.render(write_still=True)
        log(f"SHOT {item} {_time.time() - t0:.1f}s")
else:
    frames = b3.frames_from(arg("--frames", "0"))
    log("scene ready, frames", len(frames))
    b3.render_frames(scene, frames, OUT, on_frame)
