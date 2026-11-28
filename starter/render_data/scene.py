"""WHEEL: the smallest complete MANIFEST build. One line on a card becomes a Ferris wheel of 538 parts,
dusk falls, the bulbs light from the hub out, the wheel turns and the camera rides a cabin over the top.
Copy this folder to start a build of your own: the five acts, the swarm, the switch, the dive and the
manifest are all here in about 300 lines.

blender -b --factory-startup --python-exit-code 1 -P scene.py -- --data DIR --kit DIR --out DIR --frames 0-359
        [--fps 30] [--samples 64] [--pct 100] [--gpu] [--noblur] [--shots "film@0.4,film@3"] [--write-manifest]
Model units are metres at 1:100. The wheel stands in the XZ plane, the camera sits at -Y.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
KIT = _argv[_argv.index("--kit") + 1] if "--kit" in _argv else os.path.join(HERE, "..", "..", "kit")
sys.path.insert(0, os.path.abspath(KIT))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import b3  # noqa: E402
import geo  # noqa: E402
import manifest as MF  # noqa: E402
import parts as PT  # noqa: E402
from b3 import arg, log  # noqa: E402

DATA = os.path.abspath(arg("--data", HERE))
OUT = os.path.abspath(arg("--out", os.path.join(HERE, "out")))
PLAN = PT.PLAN
FPS = int(arg("--fps", str(PLAN["film"]["fps"])))
DUR = PLAN["film"]["frames"] / PLAN["film"]["fps"]
NF = int(round(DUR * FPS))
ACTS = {a["key"]: a for a in PLAN["acts"]}
rng = np.random.default_rng(11)

# ------------------------------------------------------------------ the clock: every moment of the film in one place
T_IN1 = ACTS["input"]["t1"]
T_SW = ACTS["switch"]["t0"] + 0.25  # the switch: the first bulb lights
T_SPIN = 1.2  # seconds the wheel takes to reach its speed
T_DIVE0, T_DIVE1 = ACTS["dive"]["t0"], ACTS["dive"]["t1"]
T_PROOF = ACTS["proof"]["t0"]
OMEGA = 2 * math.pi / PT.SPEC["turn_s"]
HUB = Vector((0.0, 0.0, PT.HZ))
R = PT.R
RIDE = 0  # the cabin the camera rides


def sstep(x, a, b):
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def theta(t):
    """Wheel angle: the integral of a smooth spin-up, so the bulbs, the cabins and the camera agree on it."""
    u = min(max((t - T_SW) / T_SPIN, 0.0), 1.0)
    return OMEGA * (T_SPIN * (u ** 3 - 0.5 * u ** 4) + max(t - T_SW - T_SPIN, 0.0))


def pivot(k, t):
    a = 2 * math.pi * k / PT.NC + theta(t)
    return HUB + Vector((R * math.cos(a), 0.0, R * math.sin(a)))


def swing(t):
    """The cabins lag behind when the wheel starts, then settle."""
    return 0.0 if t < T_SW else 0.22 * math.exp(-(t - T_SW) * 0.9) * math.sin((t - T_SW) * 5.0)


T_TOP = next(f / 600 for f in range(int(T_DIVE0 * 600), int(DUR * 600)) if 2 * math.pi * RIDE / PT.NC + theta(f / 600) >= math.pi / 2)

# ------------------------------------------------------------------ scene
scene = b3.reset()
b3.setup(scene, FPS, NF, samples=int(arg("--samples", "64")), gpu=arg("--gpu", flag=True), pct=int(arg("--pct", "100")),
         blur=not arg("--noblur", flag=True), view="AgX", look="AgX - Medium High Contrast", exposure=0.0)
U = b3.Uniforms(scene, NF, FPS)
U.track("Switch", lambda t: sstep(t, T_SW, T_SW + 1.0))
U.track("Flash", lambda t: 1.0 - sstep(t, T_SW - 0.5, T_SW - 0.1))  # the landing flash goes out with the daylight


def mat_parts():
    """One material for every part: colour, metal and light all come from per-vertex attributes."""
    m, nt, out = b3.new_mat("Part")
    T = U.get(nt, "Time")
    flash = T.pulse(b3.attr(nt, "land"), 0.02, 0.3) * U.get(nt, "Flash")
    wave = (U.get(nt, "Switch") * 1.35 - b3.attr(nt, "along") * 0.35).smooth(0.0, 0.12)  # the hub lights first, the rim last
    twinkle = 0.8 + 0.2 * (T * 5.0 + b3.attr(nt, "spoke") * 37.7).sin()
    lit = b3.attr(nt, "glow") * wave * twinkle
    b3.pbr(nt, out, color=b3.attr(nt, "col", out="Vector"), rough=0.42, metal=b3.attr(nt, "metal"), emit=b3.rgb(nt, PT.WARM),
           emit_strength=lit * 2.6 + flash * 1.2)  # above about 3.5 an emitter turns white in AgX
    return m


def mat_table():
    m, nt, out = b3.new_mat("Table")
    n = b3.noise(nt, b3.mapping(nt, b3.geom(nt), scale=(1.2, 9.0, 1.0)), scale=5.0, detail=3.0)  # coarse grain: fine grain gives moire
    b3.pbr(nt, out, color=b3.ramp(nt, n, [(0.3, (0.2, 0.125, 0.07)), (0.7, (0.33, 0.215, 0.125))]), rough=0.5)
    return m


MAT = mat_parts()
B = PT.build()
FACTS = B["facts"]


def make_swarm(name, acc):
    A = acc.arrays()
    ob = b3.mesh_from(name, A, [MAT])
    info = acc.pinfo
    n = len(info)
    T = np.array([i["t"] for i in info], np.float32)
    sw = b3.Swarm(ob, A["vpart"], np.array([i["c"] for i in info], np.float32), T, np.array([i["dur"] for i in info], np.float32),
                  np.array([i["off"] for i in info], np.float32), rng.normal(0, 1, (n, 3)),
                  np.array([i["spin"] for i in info], np.float32) * rng.normal(0, 1.2, n), S0=np.array([i["s0"] for i in info], np.float32))
    return ob, sw, info


STATIC, SW_S, INFO_S = make_swarm("Static", B["static"])
WHEEL, SW_W, INFO_W = make_swarm("Wheel", B["wheel"])
ACT = b3.Actors()
for k, cb in enumerate(B["cabins"]):
    ob = b3.mesh_from(f"Cabin{k}", cb["A"], [MAT])

    def fn(t, k=k, tl=cb["t"], off=cb["off"]):
        return Matrix.Translation(pivot(k, t)) @ b3.fly_matrix(t, tl, 0.45, off, ang=1.5, s0=0.15) @ Matrix.Rotation(swing(t), 4, "Y")

    ACT.add(ob, fn)

b3.obj_from_prim("Table", geo.plane(3.0, 3.0, z=0.0), mat_table())
CARD = (0.0, -0.215)
b3.obj_from_prim("Card", geo.xf(geo.rbox(0.128, 0.036, 0.0006, 0.003), geo.T(CARD[0], CARD[1], 0.0)), b3.simple("Paper", (0.82, 0.81, 0.76), rough=0.7))
INK = b3.simple("Ink", (0.02, 0.02, 0.03), rough=0.6)
for body, size, dy in ((PLAN["input"]["detail"], 0.006, -0.0035), ("ONE LINE IN", 0.0028, 0.0095)):
    cu = bpy.data.curves.new("CardText", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
    cu.offset = size * 0.022  # a slightly heavier stroke, so the line reads on a phone
    cu.materials.append(INK)
    tx = bpy.data.objects.new("CardText", cu)
    scene.collection.objects.link(tx)
    tx.location = (CARD[0], CARD[1] + dy, 0.0008)

# ------------------------------------------------------------------ light: day, then dusk at the switch
BG = b3.world_color(scene, (0.62, 0.7, 0.85), 0.4)
KEY = b3.area("Key", (-0.55, -0.75, 0.95), (0.0, 0.0, 0.1), 0.7, 0.7, 25.0, (1.0, 0.97, 0.92))
RIM = b3.area("Rim", (0.6, 0.75, 0.5), (0.0, 0.0, 0.12), 0.5, 0.5, 18.0, (0.8, 0.88, 1.0))
GLOW = b3.point("HubGlow", (0.0, -0.14, PT.HZ + 0.02), 0.0, PT.WARM, 0.03)  # far enough in front that the hub itself does not blow out
for L in (KEY, RIM, GLOW):
    L.visible_glossy = False  # soft boxes and helper lights must not show up as shapes in gloss
DAY, DUSK = np.array((0.62, 0.7, 0.85)), np.array((0.07, 0.1, 0.24))


def lights_at(t):
    d = sstep(t, T_SW - 0.5, T_SW + 0.5)
    BG.inputs["Color"].default_value = (*(DAY + (DUSK - DAY) * d), 1.0)
    BG.inputs["Strength"].default_value = 0.4 + 0.15 * d
    KEY.data.energy = 25.0 * (1.0 - 0.6 * d)
    RIM.data.energy = 18.0 * (1.0 - 0.3 * d)
    GLOW.data.energy = 3.0 * sstep(t, T_SW, T_SW + 1.0)


# ------------------------------------------------------------------ camera: card, pull back, orbit, hero, ride, proof
def K(t, pos, tgt, lens=35.0, fstop=8.0):
    return dict(t=t, pos=pos, tgt=tgt, lens=lens, fstop=fstop)


AIM = (-0.02, 0.0, 0.108)  # a little left of the wheel, so it stands clear of the HUD panel
keys = [K(0.0, (CARD[0], CARD[1] - 0.012, 0.185), (CARD[0], CARD[1], 0.0), 50, 11), K(T_IN1 - 0.1, (CARD[0], CARD[1] - 0.014, 0.19), (CARD[0], CARD[1], 0.0), 50, 11),
        K(2.1, (-0.18, -0.5, 0.2), (-0.02, -0.02, 0.08), 35, 11), K(4.0, (0.13, -0.5, 0.17), AIM, 35, 11),
        K(T_SW - 0.2, (0.0, -0.47, 0.14), AIM, 35, 11), K(T_DIVE0 - 0.5, (-0.03, -0.44, 0.14), AIM, 35, 11)]
for t in np.arange(T_DIVE0 + 0.7, T_DIVE1 - 0.45, 0.1):
    a = 2 * math.pi * RIDE / PT.NC + theta(float(t))
    pv = pivot(RIDE, float(t))
    cam = HUB + Vector(((R + 0.02) * math.cos(a - 0.3), -0.07, (R + 0.02) * math.sin(a - 0.3)))  # just behind the cabin, outside the rim
    tgt = pv + Vector((0.0, 0.0, -0.014)) + (HUB - pv) * 0.28
    keys.append(K(float(t), tuple(cam), tuple(tgt), 21, 22))  # a model this small needs f/22 to stay sharp
keys += [K(T_PROOF + 0.35, (-0.02, -0.47, 0.15), AIM, 35, 11), K(DUR, (-0.02, -0.45, 0.146), AIM, 35, 11)]
CP = b3.CamPath(keys)
CAM = b3.camera(scene, clip=(0.002, 50.0))


def on_frame(v):
    t = v / FPS
    SW_S.apply(t)
    SW_W.apply(t)
    WHEEL.matrix_world = Matrix.Translation(HUB) @ Matrix.Rotation(-theta(t), 4, "Y")
    ACT.apply(t)
    lights_at(t)
    CP.apply(CAM, t)


# ------------------------------------------------------------------ the manifest: written by the scene, read by the HUD, the score and the checks
if arg("--write-manifest", flag=True):
    rows = [(i["group"], i["t"]) for i in INFO_S + INFO_W] + [("cabins", cb["t"]) for cb in B["cabins"]]
    groups = []
    for g in PLAN["groups"]:
        ts = [t for key, t in rows if key == g["key"]]
        groups.append(dict(key=g["key"], label=g["label"], count=len(ts), t0=min(ts), t1=max(ts)))
    events = [dict(t=g["t0"], what=f"the {g['label'].lower()} starts to land") for g in groups]
    events += [dict(t=T_SW - 0.5, what="dusk falls"), dict(t=T_SW, what="the bulbs light from the hub out"),
               dict(t=T_SW + 0.3, what="the wheel starts to turn"),
               dict(t=T_DIVE0 + 0.7, what="the camera joins a cabin", say=f"riding cabin {RIDE + 1} of {PT.NC}"),
               dict(t=T_TOP, what="the cabin goes over the top", say=f"over the top · {FACTS['height_m']} m"),
               dict(t=T_PROOF, what="the wheel from the front")]
    acts = [dict(a) for a in PLAN["acts"]]
    m = MF.make(PLAN["name"], PLAN["title"], PLAN["input"], PLAN["unit"], PLAN["scale"], FPS, NF, acts, groups, [t for _, t in rows],
                switch=dict(t=T_SW, at="the hub", what="dusk falls, the bulbs light from the hub out, the wheel turns"),
                works=[dict(what=f"the wheel, one turn in {PT.SPEC['turn_s']:g} s"), dict(what=f"{PT.NC} cabins that hang upright and swing"),
                       dict(what=f"{FACTS['bulbs']} bulbs that twinkle")],
                events=events, facts=FACTS,
                proof=[f"{FACTS['parts']} parts", f"{FACTS['cabins']} cabins", f"{FACTS['height_m']} m tall", f"one turn in {FACTS['turn_s']:g} s"])
    MF.write(os.path.join(DATA, "manifest.json"), m)
    log("manifest written:", m["parts"], "parts,", len(events), "events, over the top at", round(T_TOP, 2))
    if not arg("--frames") and not arg("--shots"):
        raise SystemExit(0)

b3.bloom(scene, threshold=1.0, strength=0.4, size=0.5, clamp=40.0)
SHOTS = arg("--shots", "")
if SHOTS:
    import time as _time
    os.makedirs(OUT, exist_ok=True)
    cur = {"t": 0.0}

    def _h(scn, dg=None):
        on_frame(cur["t"] * FPS + scn.frame_subframe)

    bpy.app.handlers.frame_change_pre.append(_h)
    for item in SHOTS.split(","):
        name, tt = item.split("@")
        cur["t"] = float(tt)
        t0 = _time.time()
        scene.frame_set(int(round(float(tt) * FPS)))
        scene.render.filepath = os.path.join(OUT, f"shot_{name}_{float(tt):05.2f}.png")
        bpy.ops.render.render(write_still=True)
        log(f"SHOT {item} {_time.time() - t0:.1f}s")
else:
    frames = b3.frames_from(arg("--frames", "0"))
    log("scene ready, frames", len(frames))
    b3.render_frames(scene, frames, OUT, on_frame)
