"""RIG: a parts list becomes a showcase PC that builds itself, powers on, and the camera rides the air through it.

blender -b --factory-startup -P scene.py -- --data DIR --kit DIR --out DIR --frames 0-23
        [--fps 30] [--samples 96] [--pct 100] [--gpu] [--noblur] [--cam film] [--shots "film@2.0,q@11"] [--write-sched] [--camcheck]
Units are metres, real scale. X: rear (-) to front (+), Y: glass side (-) to board side (+), Z up.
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
import geo  # noqa: E402
import parts as PT  # noqa: E402
from b3 import S, arg, log  # noqa: E402

DATA = os.path.abspath(arg("--data", HERE))
OUT = os.path.abspath(arg("--out", os.path.join(HERE, "out")))
FPS = int(arg("--fps", "30"))
DUR = 24.0
NF = int(round(DUR * FPS))
SAMPLES = int(arg("--samples", "96"))
PCT = int(arg("--pct", "100"))
GPU = arg("--gpu", flag=True)
NOBLUR = arg("--noblur", flag=True)
CAMMODE = arg("--cam", "film")
LK = float(arg("--light", "1.0"))
RK = float(arg("--rgb", "1.0"))
FACTS = json.load(open(os.path.join(DATA, "facts.json"), encoding="utf-8"))
rng = np.random.default_rng(21)

# ------------------------------------------------------------------ timeline (seconds)
T = PT.T
T_PWR = T["power"]
V_WAVE = 0.55  # the light wave runs from the power button, m/s
T_SPIN0, T_SPIN1 = T_PWR + 0.15, T_PWR + 1.6
T_FILL0, T_FILL1 = T_PWR + 0.4, T_PWR + 2.6
T_FLOW0, T_FLOW1 = T_PWR + 0.7, T_PWR + 1.9
T_SH0, T_SH1 = 12.2, 13.0
SH_OUT, SH_IN = 0.5, 0.25
T_BT = (18.2, 18.6, 19.72, 20.12)  # bullet time: slow down, hold, speed up
BT_K = 0.045
T_PASS = 19.15  # the camera crosses the rear fan
T_GLASS0, T_GLASS1 = 20.35, 21.3
T_VERDICT = 21.6
BUTTON = PT.BUTTON


def sstep(x, a, b):
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def shutter_at(t):
    return SH_OUT + (SH_IN - SH_OUT) * sstep(t, T_SH0, T_SH1)


def warp_rate(t):
    return 1.0 - (1.0 - BT_K) * sstep(t, T_BT[0], T_BT[1]) * (1.0 - sstep(t, T_BT[2], T_BT[3]))


# world time (fans, air, coolant) and the fan angle, integrated on a fine grid
GSTEP = 1.0 / 1200.0
GRID = np.arange(0.0, DUR + 1.0, GSTEP)
_rate = np.array([warp_rate(t) for t in GRID])
TAU = np.concatenate([[0.0], np.cumsum((_rate[1:] + _rate[:-1]) * 0.5 * GSTEP)])
BLADE_STEP = 2 * math.pi / PT.BLADES
# the blur of one frame always covers exactly one blade step, so a spinning fan is a clean disc
_om = np.array([sstep(t, T_SPIN0, T_SPIN1) * BLADE_STEP * FPS / shutter_at(t) for t in GRID]) * _rate
THETA = -np.concatenate([[0.0], np.cumsum((_om[1:] + _om[:-1]) * 0.5 * GSTEP)])


def tau(t):
    return float(np.interp(t, GRID, TAU))


def theta(t):
    return float(np.interp(t, GRID, THETA))


def rpm_at(t):
    return float(np.interp(t, GRID, _om)) * 60.0 / (2 * math.pi)


# the pass between the blades of the rear fan: the camera moves with the air
R_P = 0.036
PITCH_P, SWEEP_P = PT.blade_geom(R_P)
OM_IN = BLADE_STEP * FPS / SH_IN
V_NAT = OM_IN * R_P * math.tan(PITCH_P)
PHI_CAM = math.pi  # below the hub, between two struts
PHASE_REAR = PHI_CAM - SWEEP_P - BLADE_STEP / 2 - theta(T_PASS)

scene = b3.reset()
b3.setup(scene, FPS, NF, samples=SAMPLES, gpu=GPU, pct=PCT, blur=not NOBLUR, shutter=SH_OUT, view="AgX", look="AgX - Medium High Contrast",
         exposure=float(arg("--exposure", "0.0")), noise=0.012, clamp_indirect=6.0, bounces=(12, 3, 5, 8, 12))
U = b3.Uniforms(scene, NF, FPS)
U.track("Wave", lambda t: (t - T_PWR) * V_WAVE)
U.track("Tau", tau)
U.track("Fill", lambda t: 1.04 * min(max((t - T_FILL0) / (T_FILL1 - T_FILL0), 0.0), 1.0) - 0.004)
U.track("Screen", lambda t: sstep(t, T_VERDICT - 0.1, T_VERDICT + 0.1))

PAL = [(0.0, (0.0, 0.72, 1.0)), (0.3, (0.08, 0.3, 1.0)), (0.55, (0.5, 0.14, 1.0)), (0.8, (1.0, 0.1, 0.55)), (1.0, (0.0, 0.72, 1.0))]


def pal(x):
    x = x % 1.0
    for (a, ca), (b, cb) in zip(PAL[:-1], PAL[1:]):
        if x <= b:
            u = (x - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * u for i in range(3))
    return PAL[-1][1]


def phase_py(rgbv, p, t):
    return rgbv * 0.45 + tau(t) * 0.06 + p[0] * 0.7 + p[2] * 0.35


def wave_on(p, t):
    d = math.dist(p, BUTTON)
    return sstep((t - T_PWR) * V_WAVE - d, 0.0, 0.07)


# ------------------------------------------------------------------ shader helpers
def lp(nt, out):
    n = nt.nodes.get("B3_lp") or b3.node(nt, "ShaderNodeLightPath", name="B3_lp")
    return S(nt, n.outputs[out])


def cam_vis(nt, diff=0.22):
    """1 for camera and mirror rays, less for diffuse bounces: the lights do the lighting."""
    return (lp(nt, "Is Camera Ray") + lp(nt, "Is Glossy Ray") * 0.7).sat() * (1.0 - diff) + diff


def rgb_color(nt, pos, rgbv):
    x, y, z = b3.sep(nt, pos)
    ph = (rgbv * 0.45 + U.get(nt, "Tau") * 0.06 + x * 0.7 + z * 0.35).frac()
    return b3.ramp(nt, ph, PAL)


def rgb_on(nt, pos):
    d = b3.vmath(nt, "DISTANCE", pos, BUTTON)
    return (U.get(nt, "Wave") - d).smooth(0.0, 0.07)


def flash(nt):
    """A short cold spark when a small part lands."""
    f = U.get(nt, "Time").pulse(b3.attr(nt, "land"), 0.02, 0.28) * b3.attr(nt, "fl")
    return b3.vmath(nt, "SCALE", b3.rgb(nt, (0.3, 0.8, 1.0)), scale=f * 0.8)


def rest(nt):
    return b3.attr(nt, "rest", out="Vector")


def M(name, color, rough, metal=0.0, bump=None, **kw):
    """Plain material with the landing spark; bump = (scale, strength, distance, stretch)."""
    m, nt, out = b3.new_mat(name)
    if bump:
        sc, st, dist, stretch = bump
        v = b3.mapping(nt, rest(nt), scale=stretch) if stretch else rest(nt)
        kw["normal"] = b3.bump(nt, b3.noise(nt, v, scale=sc, detail=2.0), strength=st, distance=dist)
    b3.pbr(nt, out, color=color, rough=rough, metal=metal, emit=flash(nt), emit_strength=1.0, **kw)
    return m


IMG_PCB = b3.image(os.path.join(DATA, "pcb_color.png"), "sRGB")
IMG_DAT = b3.image(os.path.join(DATA, "pcb_data.png"), "Non-Color")
IMG_LIST = b3.image(os.path.join(DATA, "screen_list.png"), "sRGB")
IMG_CHECK = b3.image(os.path.join(DATA, "screen_check.png"), "sRGB")


def mat_pcb():
    m, nt, out = b3.new_mat("PCB")
    x, y, z = b3.sep(nt, rest(nt))
    uv = b3.comb(nt, (x - PT.BX0) / PT.BW, (z - PT.BZ0) / PT.BH, 0.0)
    col = b3.tex(nt, IMG_PCB, uv, interp="Cubic")
    r, g, bch = b3.sep(nt, b3.tex(nt, IMG_DAT, uv, interp="Cubic"))
    rough = b3.mixf(nt, g, b3.mixf(nt, bch, 0.52, 0.36), 0.3)
    n = b3.noise(nt, rest(nt), scale=5200.0, detail=1.0)
    nrm = b3.bump(nt, r + n * 0.06, strength=0.55, distance=0.00005)
    b3.pbr(nt, out, color=col, rough=rough, metal=g, normal=nrm, coat=0.3, coat_rough=0.22)
    return m


def mat_rgb():
    """Light diffusers: milky plastic until the wave from the power button reaches them."""
    m, nt, out = b3.new_mat("RGB")
    pos = rest(nt)
    on = rgb_on(nt, pos)
    e = on * b3.attr(nt, "gain") * (2.6 * RK) * cam_vis(nt)
    b3.pbr(nt, out, color=(0.62, 0.64, 0.68), rough=0.3, emit=rgb_color(nt, pos, b3.attr(nt, "rgb")), emit_strength=e, coat=0.4, coat_rough=0.1)
    m.cycles.emission_sampling = "NONE"
    return m


def mat_rgb_static(name, rgbv, gain=1.0):
    m, nt, out = b3.new_mat(name)
    pos = b3.geom(nt, "Position")
    e = rgb_on(nt, pos) * (2.6 * RK * gain) * cam_vis(nt)
    b3.pbr(nt, out, color=(0.62, 0.64, 0.68), rough=0.3, emit=rgb_color(nt, pos, b3.val(nt, rgbv)), emit_strength=e)
    m.cycles.emission_sampling = "NONE"
    return m


def mat_cool():
    """Coolant: appears as the loop fills, bright bands travel with the flow."""
    m, nt, out = b3.new_mat("Coolant")
    al = b3.attr(nt, "along")
    F = U.get(nt, "Fill")
    band = ((al * 24.0 - U.get(nt, "Tau") * 2.0).frac() - 0.5).abs()
    pulse = 1.0 - band.smooth(0.04, 0.36)
    tip = 1.0 - (F - al).smooth(0.0, 0.035)
    col = b3.mixc(nt, pulse * 0.75 + tip, (0.0, 0.5, 0.42), (0.35, 1.0, 0.86))
    e = b3.emission(nt, col, (0.6 + pulse * 1.5 + tip * 4.0) * RK * cam_vis(nt, 0.3))
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = b3.mix_shader(nt, al.lt(F), tr.outputs[0], e)
    nt.links.new(mix.sock, out.inputs["Surface"])
    m.cycles.emission_sampling = "NONE"
    return m


def mat_acry():
    m, nt, out = b3.new_mat("Acrylic")
    g = b3.pbr(nt, None, color=(0.93, 0.97, 1.0), rough=0.02, trans=1.0, ior=1.49)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.9, 0.95, 1.0, 1.0)
    mix = b3.mix_shader(nt, lp(nt, "Is Shadow Ray"), g.outputs[0], tr.outputs[0])
    nt.links.new(mix.sock, out.inputs["Surface"])
    return m


def mat_glass():
    """The side panel: thin glass, clear in the middle and mirror-like at grazing angles."""
    m, nt, out = b3.new_mat("Glass")
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.5
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.84, 0.88, 0.9, 1.0)
    gl = b3.pbr(nt, None, color=(1.0, 1.0, 1.0), metal=1.0, rough=0.015)
    mix = b3.mix_shader(nt, S(nt, fr.outputs[0]), tr.outputs[0], gl.outputs[0])
    nt.links.new(mix.sock, out.inputs["Surface"])
    return m


def mat_mesh():
    """Perforated steel: round holes in staggered rows."""
    m, nt, out = b3.new_mat("Mesh")
    x, y, z = b3.sep(nt, rest(nt))
    nx, ny, nz = b3.sep(nt, b3.geom(nt, "True Normal"))
    ax, az = nx.abs(), nz.abs()
    u = x * az + y * ax
    v = y * az + z * ax
    s = 1.0 / 0.0027
    row = (v * s).floor()
    fu = (u * s + row.mod(2.0) * 0.5).frac() - 0.5
    fv = (v * s).frac() - 0.5
    hole = (fu * fu + fv * fv).sqrt().lt(0.37)
    steel = b3.pbr(nt, None, color=(0.012, 0.012, 0.014), rough=0.4, metal=0.5)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = b3.mix_shader(nt, hole, steel.outputs[0], tr.outputs[0])
    nt.links.new(mix.sock, out.inputs["Surface"])
    return m


def mat_rad():
    """Radiator core: flat tubes with folded fins between them."""
    m, nt, out = b3.new_mat("RadCore")
    x, y, z = b3.sep(nt, rest(nt))
    fin = ((x * 760.0).frac() - 0.5).abs()
    tube = ((y * 95.0).frac() - 0.5).abs().smooth(0.34, 0.42)
    h = b3.mixf(nt, tube, fin, 1.0)
    col = b3.mixc(nt, tube, (0.02, 0.02, 0.022), (0.045, 0.045, 0.05))
    b3.pbr(nt, out, color=col, rough=0.45, metal=0.6, normal=b3.bump(nt, h, strength=0.9, distance=0.0004))
    return m


def mat_blade(name, radius, hub):
    """Frosted fan blades that carry the light of the ring."""
    m, nt, out = b3.new_mat(name)
    x, y, z = b3.sep(nt, b3.texco(nt, "Object"))
    r = (x * x + y * y).sqrt()
    glow = r.smooth(hub * 0.9, radius)
    pos = b3.geom(nt, "Position")
    on = rgb_on(nt, pos)
    hubk = r.lt(hub * 1.01)
    col = b3.mixc(nt, hubk, (0.8, 0.84, 0.9), (0.012, 0.012, 0.014))
    e = on * (0.22 + 1.5 * glow) * (1.0 - hubk) * RK * cam_vis(nt, 0.3)
    b3.pbr(nt, out, color=col, rough=0.42, emit=rgb_color(nt, pos, b3.attr(nt, "rgb")), emit_strength=e, alpha=b3.mixf(nt, hubk, 0.6, 1.0))
    m.cycles.emission_sampling = "NONE"
    return m


def mat_table():
    m, nt, out = b3.new_mat("Desk")
    pos = b3.geom(nt, "Position")
    g = b3.wave(nt, b3.mapping(nt, pos, scale=(2.2, 0.3, 0.3)), scale=1.0, dist=3.0, detail=1.0)
    n = b3.noise(nt, b3.mapping(nt, pos, scale=(1.5, 14.0, 1.5)), scale=1.0, detail=2.0)
    f = g * 0.4 + n * 0.6
    col = b3.ramp(nt, f, [(0.3, (0.04, 0.024, 0.014)), (0.75, (0.027, 0.016, 0.01))])
    b3.pbr(nt, out, color=col, rough=b3.mixf(nt, n, 0.26, 0.34), coat=0.3, coat_rough=0.14)
    return m


def mat_fabric():
    m, nt, out = b3.new_mat("DeskMat")
    n = b3.noise(nt, b3.geom(nt, "Position"), scale=1800.0, detail=2.0)
    b3.pbr(nt, out, color=(0.016, 0.017, 0.02), rough=0.92, normal=b3.bump(nt, n, strength=0.2, distance=0.00008))
    return m


def mat_screen(w, h, zc):
    m, nt, out = b3.new_mat("Screen")
    x, y, z = b3.sep(nt, b3.texco(nt, "Object"))
    uv = b3.comb(nt, x / w + 0.5, (z - zc) / h + 0.5, 0.0)
    col = b3.mixc(nt, U.get(nt, "Screen"), b3.tex(nt, IMG_LIST, uv), b3.tex(nt, IMG_CHECK, uv))
    fl = U.get(nt, "Time").pulse(T_VERDICT - 0.1, 0.1, 0.5)
    e = b3.emission(nt, col, 2.0 + fl * 1.3)
    gl = b3.pbr(nt, None, color=(1.0, 1.0, 1.0), metal=1.0, rough=0.08)
    mix = b3.mix_shader(nt, 0.035, e, gl.outputs[0])
    nt.links.new(mix.sock, out.inputs["Surface"])
    return m


def mat_air():
    m, nt, out = b3.new_mat("Air")
    h = b3.attr(nt, "heat", kind="INSTANCER")
    col = b3.ramp(nt, h, [(0.0, (0.08, 0.5, 1.0)), (0.4, (0.45, 0.4, 1.0)), (0.7, (1.0, 0.2, 0.4)), (1.0, (1.0, 0.3, 0.05))])
    e = b3.emission(nt, col, 5.5 * RK * cam_vis(nt, 0.1))
    nt.links.new(e.sock, out.inputs["Surface"])
    m.cycles.emission_sampling = "NONE"
    return m


M_PANEL = M("Panel", (0.017, 0.0175, 0.02), 0.4, bump=(2600.0, 0.12, 0.00003, None), coat=0.15, coat_rough=0.3)
M_ALU = M("Alu", (0.13, 0.135, 0.145), 0.3, metal=1.0, bump=(1.0, 0.25, 0.00002, (30.0, 4200.0, 4200.0)))
M_BLK = M("BlackPlastic", (0.021, 0.021, 0.024), 0.34)
M_STEEL = M("Steel", (0.62, 0.63, 0.65), 0.22, metal=1.0)
M_GOLD = M("Gold", (1.0, 0.75, 0.3), 0.28, metal=1.0)
M_COPPER = M("Copper", (0.95, 0.5, 0.3), 0.22, metal=1.0)
M_FIN = M("Fin", (0.74, 0.75, 0.78), 0.36, metal=1.0)
M_WHITE = M("WhiteNylon", (0.72, 0.72, 0.69), 0.45)
M_CHIP = M("Chip", (0.028, 0.028, 0.033), 0.5)
M_TAN = M("Ceramic", (0.4, 0.28, 0.16), 0.5)
M_GPCB = M("DarkBoard", (0.012, 0.02, 0.016), 0.42, coat=0.25, coat_rough=0.25)
MATS = [M_PANEL, mat_glass(), mat_pcb(), M_ALU, M_BLK, M_STEEL, M_GOLD, mat_rgb(), M_COPPER, M_FIN, M_WHITE, M_CHIP, M_TAN, mat_mesh(),
        mat_cool(), mat_acry(), mat_rad(), M_GPCB]
assert len(MATS) == len(PT.MAT_NAMES)

# ------------------------------------------------------------------ the swarm
kit, TUBES = PT.build()
A = kit.acc.arrays()
INFO = kit.acc.pinfo
P = kit.acc.nparts
vp = A["vpart"]
order = np.argsort(vp, kind="stable")
bounds = np.searchsorted(vp[order], np.arange(P + 1))
T_land = np.array([i["t"] for i in INFO], np.float32)
D_fly = np.array([i["dur"] for i in INFO], np.float32)
O_fly = np.array([i["off"] for i in INFO], np.float32)
S0 = np.array([i["s0"] for i in INFO], np.float32)
ANG = np.zeros(P, np.float32)
AX = np.tile(np.array([0.0, 0.0, 1.0], np.float32), (P, 1))
FL = np.zeros(P, np.float32)
Cc = np.zeros((P, 3), np.float32)
BTN = None
for i, inf in enumerate(INFO):
    idx = order[bounds[i]:bounds[i + 1]]
    V = A["V"][idx]
    Cc[i] = V.mean(0)
    FL[i] = 1.0 if np.linalg.norm(V.max(0) - V.min(0)) < 0.03 else 0.0
    if inf["spin"]:
        ANG[i] = inf["spin"]
        AX[i] = inf["axis"]
    elif inf["s0"] < 1.0 and inf["sync"] is None:
        ANG[i] = rng.normal(0, 0.9)
        AX[i] = rng.normal(0, 1, 3)
    if inf.get("button"):
        BTN = idx
GROW = 0.15
_groups = {}
for i, inf in enumerate(INFO):
    if inf["sync"] is not None:
        _groups.setdefault(inf["sync"], []).append(i)
for _name, _ids in _groups.items():
    _idx = np.concatenate([order[bounds[i]:bounds[i + 1]] for i in _ids])
    _c = (A["V"][_idx].max(0) + A["V"][_idx].min(0)) / 2
    for i in _ids:
        Cc[i] = _c
S0 = np.where(S0 >= 1.0, GROW, S0).astype(np.float32)
RIG = b3.mesh_from("Rig", A, MATS)
b3.set_attr(RIG.data, "land", T_land[vp])
b3.set_attr(RIG.data, "fl", FL[vp])
b3.set_attr(RIG.data, "rest", A["V"])
SW = b3.Swarm(RIG, vp, Cc, T_land, D_fly, O_fly, AX, ANG, S0=S0, K=3.0)
BTN_REST = A["V"][BTN].copy()
log("swarm parts", P, "verts", len(A["V"]))


def plain(ob, rgbv=None):
    """Attributes the shared materials read, for objects outside the swarm (no landing spark)."""
    me = ob.data
    n = len(me.vertices)
    V = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", V)
    b3.set_attr(me, "land", np.full(n, -10.0, np.float32))
    b3.set_attr(me, "fl", np.zeros(n, np.float32))
    b3.set_attr(me, "rest", V.reshape(n, 3))
    if rgbv is not None:
        b3.set_attr(me, "rgb", np.full(n, rgbv, np.float32))
    return ob


# ------------------------------------------------------------------ actors: rotors, screws, lever, glass
ACT = b3.Actors()
LANDS = []  # landing times of everything outside the swarm (for the part counter)
BLADE_MATS = {}
ROTORS = []
ROTOR_T = {}
for (name, c, axis, tl, off, ph, rr) in PT.fan_list():
    small = rr < 0.05
    hub = 0.016 if small else PT.FAN_HUB
    key = round(rr, 4)
    if key not in BLADE_MATS:
        BLADE_MATS[key] = mat_blade(f"Blade{len(BLADE_MATS)}", rr, hub)
    ob = b3.obj_from_prim("Rotor_" + name, PT.rotor(r=rr, hub=hub, depth=0.012 if small else 0.018), BLADE_MATS[key])
    plain(ob, ph)
    base = Matrix((geo.T(*c) @ PT.AXES[axis]).tolist())
    phase = PHASE_REAR if name == "rear" else float(rng.uniform(0, 6.28))
    cv = Vector(c)

    def rot_fn(t, base=base, tl=tl, off=off, phase=phase, cv=cv):
        return Matrix.Translation(cv) @ b3.fly_matrix(t, tl, 0.45, off, s0=GROW) @ Matrix.Translation(-cv) @ base @ Matrix.Rotation(theta(t) + phase, 4, "Z")

    ACT.add(ob, rot_fn)
    ROTORS.append((name, c, ph, rr))
    ROTOR_T[name] = float(tl)
    LANDS.append(tl)

M_SLOT = b3.simple("ScrewSlot", (0.01, 0.01, 0.012), rough=0.5)


def screw_mesh(name, r, shaft):
    body, slot = PT.screw_prim(r, shaft)
    acc = geo.MeshAcc()
    acc.add(body, mat=0)
    acc.add(slot, mat=1)
    return plain(b3.mesh_from(name, acc.arrays(), [M_STEEL, M_SLOT], link=False)).data


def add_screw(name, me, pos, d, tl, travel=0.028, turns=3.0):
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    Rm = Vector((0, 0, 1)).rotation_difference(Vector(d)).to_matrix().to_4x4()
    pv, dv = Vector(pos), Vector(d)

    def fn(t):
        u = (t - (tl - 0.3)) / 0.3
        if u <= 0.0:
            return Matrix.Scale(0.0, 4)
        e = 1.0 - (1.0 - min(u, 1.0)) ** 2
        return Matrix.Translation(pv - dv * travel * (1.0 - e)) @ Rm @ Matrix.Rotation(-turns * 2 * math.pi * (1.0 - e), 4, "Z")

    ACT.add(ob, fn)
    LANDS.append(tl)


SCREW_ME = screw_mesh("Screw", 0.0036, 0.007)
SCREW_T = []
for k, (pos, d, tl, kind) in enumerate(PT.screws()):
    add_screw(f"Screw{k}", SCREW_ME, pos, d, tl)
    SCREW_T.append(tl)
# socket lever
cu, cv_ = PT.CPU_UV
lev = geo.join(geo.cyl(0.0009, 0.05, 8), geo.xf(geo.cyl(0.0009, 0.008, 8), geo.T(0, 0, 0.05) @ geo.R("y", math.pi / 2)), geo.sphere(0.0016, 10, 6))
LEVER = plain(b3.obj_from_prim("Lever", lev, M_STEEL))
LEV_P = Vector((PT.BX0 + cu + 0.0318, PT.Y_B - 0.005, PT.BZ0 + cv_ - 0.026))
T_LEV_IN = T["comps"] + 0.35


def lever_fn(t):
    a = math.radians(72.0) * (1.0 - sstep(t, T["lever"], T["lever"] + 0.2))
    return Matrix.Translation(LEV_P) @ b3.fly_matrix(t, T_LEV_IN, 0.3, (0.0, -0.12, 0.0), s0=1.0) @ Matrix.Rotation(a, 4, "X")


ACT.add(LEVER, lever_fn)
LANDS.append(T_LEV_IN)
# the glass side
c = PT.CASE
GW, GH = c["x1"] - c["x0"] - 0.004, c["z1"] - c["z0"] - 0.006
gacc = geo.MeshAcc()
gacc.add(geo.cbox((GW, 0.004, GH), 0.0008, c=(0, 0, 0)), mat=0)
for (sx, sz, w, h) in ((0, 1, GW, 0.016), (0, -1, GW, 0.016), (1, 0, 0.016, GH), (-1, 0, 0.016, GH)):
    gacc.add(geo.box((w, 0.0003, h), c=(sx * (GW / 2 - 0.008), 0.00215, sz * (GH / 2 - 0.008))), mat=1)
GLASS = b3.mesh_from("GlassSide", gacc.arrays(), [MATS[PT.GLASS], b3.simple("Frit", (0.008, 0.008, 0.009), rough=0.35)])
G_REST = Vector((0.0, c["y0"] - 0.002, (c["z0"] + c["z1"]) / 2))


def glass_fn(t):
    if t < T_GLASS0:
        return Matrix.Scale(0.0, 4)
    u = min((t - T_GLASS0) / (T_GLASS1 - 0.28 - T_GLASS0), 1.0)
    e = 1.0 - (1.0 - u) ** 3
    push = sstep(t, T_GLASS1 - 0.26, T_GLASS1)
    return Matrix.Translation(G_REST + Vector((0.85 * (1.0 - e), -0.02 * (1.0 - push), 0.0)))


ACT.add(GLASS, glass_fn)
LANDS.append(T_GLASS1)
THUMB_ME = screw_mesh("Thumb", 0.0062, 0.008)
THUMB_T = []
for k, (sx, sz) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
    tl = T_GLASS1 + 0.12 + 0.07 * k
    add_screw(f"Thumb{k}", THUMB_ME, (sx * (GW / 2 - 0.008), c["y0"] - 0.004, (c["z0"] + c["z1"]) / 2 + sz * (GH / 2 - 0.008)), (0, 1, 0), tl, travel=0.03, turns=2.5)
    THUMB_T.append(tl)


# ------------------------------------------------------------------ cables that grow
def mat_sleeve():
    m, nt, out = b3.new_mat("Sleeve")
    n = b3.noise(nt, b3.geom(nt, "Position"), scale=2600.0, detail=1.0)
    b3.pbr(nt, out, color=(0.78, 0.78, 0.76), rough=0.62, sheen=0.3, normal=b3.bump(nt, n, strength=0.5, distance=0.00006))
    return m


M_SLEEVE = mat_sleeve()
M_RIBBON = b3.simple("Ribbon", (0.012, 0.012, 0.014), rough=0.38)


class Cable:
    def __init__(self, spec):
        sm = PT.strand_mesh(spec)
        self.ob = b3.mesh_from("Cable_" + spec["name"], sm["A"], [M_RIBBON if spec.get("ribbon") else M_SLEEVE])
        self.t0, self.dur = spec["t"], spec["dur"]
        self.ns, self.m, self.nr, self.caps = sm["ns"], sm["m"], sm["nr"], sm["caps"]
        self.rest = np.ascontiguousarray(sm["A"]["V"], np.float32).reshape(self.ns, -1, 3)
        self.rings = self.rest[:, :self.m * self.nr].reshape(self.ns, self.m, self.nr, 3)
        self.buf = self.rest.copy()
        self.state = None

    def apply(self, t):
        g = min(max((t - self.t0) / self.dur, 0.0), 1.0)
        g = 1.0 - (1.0 - g) ** 2
        if g == self.state:
            return
        self.state = g
        m, nr = self.m, self.nr
        if g <= 0.0:
            self.buf[:] = self.rings[:, 0].mean(1)[:, None, :]
        elif g >= 1.0:
            self.buf[:] = self.rest
        else:
            s = g * (m - 1)
            k0 = int(s)
            f = s - k0
            tip = self.rings[:, k0] * (1.0 - f) + self.rings[:, min(k0 + 1, m - 1)] * f
            r = self.rings.copy()
            r[:, k0 + 1:] = tip[:, None]
            self.buf[:, :m * nr] = r.reshape(self.ns, m * nr, 3)
            if self.caps:
                self.buf[:, m * nr:m * nr + nr] = self.rings[:, 0]
                self.buf[:, m * nr + nr:] = tip
        self.ob.data.vertices.foreach_set("co", self.buf.ravel())
        self.ob.data.update()


CABLES = [Cable(s) for s in PT.cable_specs()]
for cb in CABLES:
    LANDS += [cb.t0 + cb.dur] * cb.ns
N_PARTS = P + len(LANDS)
assert N_PARTS == FACTS["parts"], (N_PARTS, FACTS["parts"])

# ------------------------------------------------------------------ the desk: monitor, keyboard, mouse, wall
DK = b3.mesh_from("DeskSet", PT.desk(), [mat_table(), mat_fabric(), b3.simple("Wall", (0.04, 0.045, 0.055), rough=0.9),
                                         b3.simple("Mouse", (0.016, 0.016, 0.018), rough=0.3), mat_rgb_static("MouseGlow", 0.8, 0.8)])
mon_A, (SCW, SCH, SCZ, SCY) = PT.monitor()
mx, my, mz, mrot = PT.DESK["monitor"]
M_MON = Matrix.Translation((mx, my, mz)) @ Matrix.Rotation(mrot, 4, "Z")
MON = b3.mesh_from("Monitor", mon_A, [b3.simple("MonitorBody", (0.014, 0.014, 0.016), rough=0.3), M_ALU])
plain(MON)
MON.matrix_world = M_MON
SCR = b3.obj_from_prim("ScreenFace", geo.box((SCW, 0.0004, SCH), c=(0, SCY, SCZ)), mat_screen(SCW, SCH, SCZ))
SCR.matrix_world = M_MON
SCREEN_C = M_MON @ Vector((0, 0, SCZ))
SCREEN_N = (M_MON.to_3x3() @ Vector((0, -1, 0))).normalized()
kb_A, NKEYS, (KW, KD) = PT.keyboard()
kx, ky, kz, krot = PT.DESK["keyboard"]
KB = b3.mesh_from("Keyboard", kb_A, [b3.simple("KbCase", (0.02, 0.02, 0.022), rough=0.4), b3.simple("Keycap", (0.03, 0.031, 0.035), rough=0.5),
                                     mat_rgb_static("KbGlow", 0.25, 0.7)])
KB.matrix_world = Matrix.Translation((kx, ky, kz)) @ Matrix.Rotation(krot, 4, "Z") @ Matrix.Rotation(math.radians(5.0), 4, "X")

# ------------------------------------------------------------------ air: streaks that follow the flow, cold to hot
FRONT_X = PT.FRONT_FANS[0][0]
RX, RY, RZ = PT.REAR_FAN
TF = PT.TOP_FANS
GUIDE_SPECS = [
    # low intake -> behind the graphics card -> past the socket -> rear fan
    dict(pts=[(0.27, 0.0, 0.168), (FRONT_X, 0.0, 0.168), (0.13, 0.022, 0.172), (0.08, 0.033, 0.18), (-0.02, 0.034, 0.185), (-0.1, 0.03, 0.2), (-0.135, 0.008, 0.27),
              (-0.152, -0.03, 0.335), (RX, RY, RZ), (-0.25, RY, RZ + 0.004), (-0.31, RY - 0.005, RZ + 0.015)],
         rad=[0.05, 0.05, 0.026, 0.02, 0.02, 0.022, 0.024, 0.036, 0.05, 0.05, 0.055], heat=[0.0, 0.0, 0.05, 0.1, 0.3, 0.45, 0.6, 0.8, 0.9, 1.0, 1.0], n=250),
    # middle intake -> over the card, along the memory -> rear fan
    dict(pts=[(0.27, 0.0, 0.29), (FRONT_X, 0.0, 0.29), (0.12, 0.004, 0.287), (0.0, 0.004, 0.29), (-0.07, -0.004, 0.3), (-0.125, -0.03, 0.325), (RX, RY, RZ),
              (-0.25, RY, RZ + 0.004), (-0.31, RY - 0.005, RZ + 0.02)],
         rad=[0.05, 0.05, 0.03, 0.022, 0.022, 0.03, 0.05, 0.05, 0.055], heat=[0.0, 0.0, 0.05, 0.25, 0.5, 0.7, 0.85, 1.0, 1.0], n=250),
    # top intake -> up through the radiator (two of the top fans)
    dict(pts=[(0.27, 0.0, 0.412), (FRONT_X, 0.0, 0.412), (0.15, -0.012, 0.404), (TF[2][0], TF[2][1], TF[2][2]), (TF[2][0], TF[2][1], 0.5), (TF[2][0] - 0.015, TF[2][1], 0.56)],
         rad=[0.05, 0.05, 0.03, 0.05, 0.05, 0.06], heat=[0.0, 0.0, 0.1, 0.35, 0.8, 1.0], n=170),
    dict(pts=[(0.27, 0.0, 0.4), (FRONT_X, 0.0, 0.4), (0.13, -0.012, 0.392), (0.05, -0.015, 0.386), (TF[1][0], TF[1][1], TF[1][2]), (TF[1][0], TF[1][1], 0.5),
              (TF[1][0] - 0.015, TF[1][1], 0.56)],
         rad=[0.05, 0.05, 0.028, 0.03, 0.05, 0.05, 0.06], heat=[0.0, 0.0, 0.08, 0.2, 0.4, 0.82, 1.0], n=170),
    # low intake -> glass side -> into the card's fans -> out of its top edge -> top fan / rear fan
    dict(pts=[(0.27, 0.0, 0.18), (FRONT_X, -0.02, 0.18), (0.12, -0.088, 0.178), (PT.GPU_FANS[2][0], -0.09, 0.18), (PT.GPU_FANS[2][0], -0.05, 0.181), (PT.GPU_FANS[2][0], -0.026, 0.2),
              (PT.GPU_FANS[2][0] - 0.012, -0.022, 0.255), (-0.03, -0.02, 0.33), (TF[0][0], TF[0][1], TF[0][2]), (TF[0][0], TF[0][1], 0.5), (TF[0][0] - 0.015, TF[0][1], 0.56)],
         rad=[0.05, 0.05, 0.018, 0.04, 0.044, 0.03, 0.014, 0.03, 0.05, 0.05, 0.06], heat=[0.0, 0.0, 0.03, 0.06, 0.1, 0.55, 0.75, 0.8, 0.88, 0.95, 1.0], n=200),
    dict(pts=[(0.27, 0.0, 0.2), (FRONT_X, -0.03, 0.2), (0.1, -0.092, 0.186), (PT.GPU_FANS[1][0], -0.094, 0.18), (PT.GPU_FANS[1][0], -0.05, 0.181), (PT.GPU_FANS[1][0], -0.026, 0.2),
              (PT.GPU_FANS[1][0] - 0.012, -0.022, 0.256), (-0.125, -0.03, 0.32), (RX, RY, RZ), (-0.25, RY, RZ + 0.004), (-0.31, RY - 0.005, RZ + 0.008)],
         rad=[0.05, 0.05, 0.016, 0.04, 0.044, 0.03, 0.014, 0.03, 0.05, 0.05, 0.055], heat=[0.0, 0.0, 0.03, 0.06, 0.1, 0.55, 0.75, 0.82, 0.9, 1.0, 1.0], n=200),
]


def smooth_path(pts, step=0.002):
    """Rounded polyline resampled at an even step (Catmull-Rom through the points)."""
    Pn = np.asarray(pts, float)
    Q = np.concatenate([[2 * Pn[0] - Pn[1]], Pn, [2 * Pn[-1] - Pn[-2]]])
    out = []
    for i in range(len(Pn) - 1):
        p0, p1, p2, p3 = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
        for u in np.linspace(0, 1, 24, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    out.append(Pn[-1])
    return PT.resample(np.array(out), step), np.array(out)


class Guide:
    def __init__(self, spec):
        self.P, raw = smooth_path(spec["pts"])
        self.tan, self.N, self.B = PT.frames_along(self.P)
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(self.P[1:] - self.P[:-1], axis=1))])
        self.L = float(self.s[-1])
        # key distances of the control points along the smoothed path
        ks = np.linspace(0, self.L, len(spec["pts"]))
        seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.asarray(spec["pts"], float), axis=0), axis=1))])
        ks = seg / seg[-1] * self.L
        self.rad = np.interp(self.s, ks, spec["rad"])
        self.heat = np.interp(self.s, ks, spec["heat"])
        self.n = spec["n"]


GUIDES = [Guide(g) for g in GUIDE_SPECS]
NA = sum(g.n for g in GUIDES)
A_gid = np.concatenate([np.full(g.n, i) for i, g in enumerate(GUIDES)])
A_ph = rng.random(NA)
A_rho = rng.uniform(0.42, 0.98, NA)
A_psi = rng.uniform(0, 2 * math.pi, NA)
A_spd = rng.uniform(0.42, 0.62, NA)  # metres per second of world time
A_len = rng.uniform(0.006, 0.014, NA)
A_w = rng.uniform(0.00035, 0.0007, NA)
AIR = None
if not arg("--noair", flag=True):
    air_proto = b3.obj_from_prim("AirProto", geo.sphere(0.5, 8, 5), mat_air())
    AIR = b3.instancer("Air", np.zeros((NA, 3), np.float32), air_proto,
                       attrs=dict(scl=np.zeros((NA, 3), np.float32), rot=np.zeros((NA, 3), np.float32), heat=np.zeros(NA, np.float32)))
    AIR.visible_shadow = False


def set_inst(ob, name, values):
    a = ob.data.attributes[name]
    v = np.ascontiguousarray(values, np.float32)
    a.data.foreach_set("vector" if v.ndim == 2 else "value", v.ravel())


def air_at(t, cam_p):
    tw = tau(t)
    on = sstep(t, T_FLOW0, T_FLOW1)
    pos = np.zeros((NA, 3))
    tan = np.zeros((NA, 3))
    heat = np.zeros(NA)
    fade = np.zeros(NA)
    for i, g in enumerate(GUIDES):
        k = A_gid == i
        u = np.mod(A_ph[k] + tw * A_spd[k] / g.L, 1.0)
        s = u * g.L
        c = np.stack([np.interp(s, g.s, g.P[:, j]) for j in range(3)], 1)
        tn = np.stack([np.interp(s, g.s, g.tan[:, j]) for j in range(3)], 1)
        nn = np.stack([np.interp(s, g.s, g.N[:, j]) for j in range(3)], 1)
        bb = np.stack([np.interp(s, g.s, g.B[:, j]) for j in range(3)], 1)
        rr = np.interp(s, g.s, g.rad) * A_rho[k]
        pos[k] = c + (np.cos(A_psi[k]) * rr)[:, None] * nn + (np.sin(A_psi[k]) * rr)[:, None] * bb
        tan[k] = tn
        heat[k] = np.interp(s, g.s, g.heat)
        fade[k] = np.clip(u / 0.05, 0, 1) * np.clip((1.0 - u) / 0.08, 0, 1)
    tan /= np.maximum(np.linalg.norm(tan, axis=1)[:, None], 1e-9)
    rot = np.stack([np.zeros(NA), -np.arcsin(np.clip(tan[:, 2], -1, 1)), np.arctan2(tan[:, 1], tan[:, 0])], 1)
    dc = np.linalg.norm(pos - np.asarray(cam_p, float), axis=1)
    k = fade * on * np.clip((dc - 0.03) / 0.07, 0.0, 1.0)  # nothing right in front of the lens
    scl = np.stack([A_len * k, A_w * k, A_w * k], 1)
    return pos, rot, scl, heat


# ------------------------------------------------------------------ lights and world
BG = b3.world_color(scene, (0.035, 0.04, 0.055), 0.3)
KEY = b3.area("Key", (-0.6, -1.35, 1.3), (0.0, 0.0, 0.24), 1.2, 0.9, 110.0, (1.0, 0.95, 0.9))
RIM = b3.area("Rim", (1.0, 0.4, 0.95), (0.0, 0.0, 0.3), 0.8, 1.0, 45.0, (0.72, 0.85, 1.0))
TOPL = b3.area("Top", (0.0, -0.2, 1.5), (0.0, 0.0, 0.2), 1.3, 1.3, 30.0, (1.0, 1.0, 1.0))
FILL = b3.area("Fill", (0.95, -1.05, 0.45), (0.0, 0.0, 0.25), 1.0, 0.8, 40.0, (0.85, 0.9, 1.0))
BACK = b3.area("Backdrop", (0.15, 0.2, 0.03), (0.15, PT.DESK["wall_y"], 0.75), 1.6, 0.3, 30.0, (0.6, 0.72, 1.0))
BACK.visible_glossy = False
FRONT = b3.area("Front", (0.12, -1.15, 0.5), (-0.05, 0.07, 0.3), 0.9, 0.7, 26.0, (1.0, 0.97, 0.94))
STUDIO = [(KEY, 110.0), (RIM, 45.0), (TOPL, 30.0), (FILL, 40.0), (FRONT, 26.0)]
for _l, _e in STUDIO:
    _l.visible_camera = False
KEY.visible_glossy = False
FILL.visible_glossy = False
FRONT.visible_glossy = False
BACK.visible_camera = False
RGBL = []  # (light, position, colour phase value, energy)


def rgb_light(name, p, rgbv, energy, radius=0.03):
    li = b3.point(name, p, energy=0.0, radius=radius)
    li.visible_glossy = False
    RGBL.append((li, tuple(p), rgbv, energy))
    return li


for (name, c_, ph, rr) in ROTORS:
    if name.startswith("gpu"):
        rgb_light("L_" + name, (c_[0], c_[1] - 0.012, c_[2]), ph, 0.08, 0.03)
    else:
        rgb_light("L_" + name, c_, ph, 0.2, 0.04)
for i, z in enumerate((0.3, 0.38)):
    rgb_light(f"L_ram{i}", (PT.BX0 + PT.RAM_U[1] + 0.005, 0.008, z), 0.15 + 0.1 * i, 0.07, 0.02)
rgb_light("L_block", (PT.CPU_X, 0.012, PT.CPU_Z), 0.45, 0.05, 0.02)
for i, x in enumerate((-0.15, 0.0, 0.15)):
    rgb_light(f"L_strip{i}", (x, -0.118, 0.098), 0.9, 0.16, 0.03)
for i, x in enumerate((-0.14, -0.04, 0.06)):
    rgb_light(f"L_trench{i}", (x, 0.018, 0.2), 0.55 + 0.1 * i, 0.08, 0.012)
rgb_light("L_res", (PT.RES["x"], PT.RES["y"], 0.2), 0.5, 0.08, 0.03)
rgb_light("L_chip", (PT.BX0 + 0.19, 0.045, PT.BZ0 + 0.1), 0.4, 0.03, 0.012)
COOLF = []  # dim cold fills inside the case: they come on with the wave
for i, p_ in enumerate(((0.13, 0.03, 0.2), (0.08, -0.05, 0.36), (-0.1, -0.06, 0.3))):
    _f = b3.point(f"L_fill{i}", p_, energy=0.0, color=(0.7, 0.85, 1.0), radius=0.05)
    _f.visible_glossy = False
    COOLF.append((_f, p_))
rgb_light("L_kb", (kx, ky, 0.07), 0.25, 0.05, 0.08)
BTN_L = b3.point("L_button", (BUTTON[0], BUTTON[1], BUTTON[2] + 0.012), energy=0.0, color=(0.3, 0.85, 1.0), radius=0.004)
WASH = b3.area("WallWash", (mx, my + 0.12, 0.34), (mx, PT.DESK["wall_y"], 0.5), 0.5, 0.25, 0.0, (1, 1, 1))
SCL = b3.area("ScreenGlow", tuple(SCREEN_C + SCREEN_N * 0.02), tuple(SCREEN_C + SCREEN_N), SCW * 0.9, SCH * 0.9, 0.0, (0.75, 0.85, 1.0))
for _l in (WASH, SCL):
    _l.visible_camera = False
    _l.visible_glossy = False


def lights_at(t):
    k = (1.0 - 0.74 * sstep(t, T_PWR + 0.1, T_PWR + 1.5)) * LK
    for li, e in STUDIO:
        li.data.energy = e * k
    BACK.data.energy = 30.0 * max(k, 0.5 * LK)
    BG.inputs["Strength"].default_value = 0.3 * (0.35 + 0.65 * k / max(LK, 1e-6)) * LK
    for li, p, rgbv, e in RGBL:
        li.data.energy = e * RK * wave_on(p, t)
        li.data.color = pal(phase_py(rgbv, p, t))
    for j, (li, p) in enumerate(COOLF):
        li.data.energy = (0.16 if j == 0 else 0.07) * RK * wave_on(p, t)
    BTN_L.data.energy = RK * (0.012 * sstep(t, T_PWR, T_PWR + 0.1) + 0.2 * sstep(t, T_PWR - 0.02, T_PWR + 0.04) * (1.0 - sstep(t, T_PWR + 0.06, T_PWR + 0.5)))
    WASH.data.energy = 9.0 * RK * wave_on((mx, my, 0.3), t)
    WASH.data.color = pal(phase_py(0.6, (mx, my, 0.3), t))
    SCL.data.energy = 2.2 + 2.0 * sstep(t, T_VERDICT - 0.1, T_VERDICT + 0.1) * (1.0 - 0.6 * sstep(t, T_VERDICT + 0.1, T_VERDICT + 0.7))


# ------------------------------------------------------------------ camera
CAM = b3.camera(scene, clip=(0.001, 30.0))


def K(t, pos, tgt, lens, fstop, focus=None):
    return dict(t=t, pos=pos, tgt=tgt, lens=lens, fstop=fstop, focus=focus)


S0P = SCREEN_C + SCREEN_N * 0.95
keys = [
    K(0.0, tuple(S0P), tuple(SCREEN_C), 50, 5.6),
    K(0.85, tuple(S0P + SCREEN_N * 0.03), tuple(SCREEN_C), 50, 5.6),
    K(2.2, (-0.05, -1.15, 0.45), (0.0, 0.0, 0.24), 38, 5.6),
    K(3.2, (0.12, -0.86, 0.42), (-0.05, 0.03, 0.27), 38, 5.6),
    K(4.0, (0.1, -0.56, 0.42), (-0.09, 0.06, 0.33), 40, 5.6),
    K(4.75, (0.03, -0.28, 0.44), (PT.CPU_X, 0.068, PT.CPU_Z), 42, 5.6),
    K(5.5, (0.07, -0.31, 0.45), (-0.085, 0.06, 0.345), 42, 5.6),
    K(6.2, (0.16, -0.43, 0.47), (-0.06, 0.04, 0.35), 40, 5.6),
    K(7.0, (0.36, -0.8, 0.5), (0.0, 0.0, 0.3), 38, 5.6),
    K(7.8, (0.42, -0.7, 0.34), (0.05, -0.02, 0.24), 38, 5.6),
    K(8.6, (0.12, -0.85, 0.3), (-0.05, -0.03, 0.2), 38, 5.6),
    K(9.5, (-0.1, -0.6, 0.38), (0.0, 0.02, 0.31), 38, 5.6),
    K(10.25, (0.37, -0.4, 0.6), (0.18, -0.07, 0.46), 38, 5.6),
    K(10.55, (0.38, -0.45, 0.59), (0.16, -0.06, 0.44), 38, 5.6),
    K(11.6, (0.4, -0.95, 0.42), (0.0, 0.0, 0.26), 36, 5.6),
    K(12.4, (0.3, -0.5, 0.28), (0.1, -0.02, 0.2), 32, 6.3),
    K(13.0, (0.19, -0.21, 0.215), (0.1, 0.0, 0.19), 24, 8.0),
    K(13.65, (0.112, -0.05, 0.19), (0.085, 0.04, 0.183), 20, 13.0),
    K(14.1, (0.108, 0.005, 0.186), (0.03, 0.04, 0.18), 18, 16.0),
    K(14.5, (0.082, 0.033, 0.181), (-0.04, 0.034, 0.182), 18, 16.0),
    K(15.2, (0.02, 0.034, 0.18), (-0.1, 0.03, 0.2), 18, 16.0),
    K(15.8, (-0.012, 0.026, 0.195), (-0.09, 0.012, 0.28), 18, 16.0),
    K(16.2, (-0.02, 0.022, 0.236), (-0.11, 0.012, 0.31), 18, 16.0),
    K(16.6, (-0.031, 0.0, 0.272), (-0.13, 0.008, 0.325), 18, 16.0),
    K(17.2, (-0.07, -0.014, 0.293), (-0.17, -0.015, 0.33), 18, 16.0),
    K(17.9, (-0.108, -0.024, 0.308), (RX, RY, RZ - 0.02), 19, 16.0),
    K(18.5, (-0.146, -0.036, 0.32), (RX - 0.1, RY, RZ - R_P), 20, 16.0),
]
# slaved to the air while passing the rotor
_tw = [t for t in np.arange(18.5, 20.2, 0.02) if -0.036 <= (tau(t) - tau(T_PASS)) * V_NAT <= 0.045]
T_WIN = (float(_tw[0]), float(_tw[-1]))
for t in np.arange(T_WIN[0], T_WIN[1] + 1e-6, 0.04):
    zl = (tau(float(t)) - tau(T_PASS)) * V_NAT
    p = (RX - zl, RY, RZ - R_P)
    wy = sstep(float(t), T_WIN[0] + 0.1, T_WIN[1])
    # no explicit focus here: a key with a fixed focus next to a key that focuses on its target
    # makes the interpolated value cross zero for a frame (that was one blank frame at 19.9 s)
    keys.append(K(float(t), p, (p[0] - 0.25, p[1] + 0.012 + 0.1 * wy, p[2] + 0.012 - 0.02 * wy), 20, 16.0))
keys += [
    K(T_WIN[1] + 0.5, (-0.33, -0.15, 0.36), (-0.6, 0.1, 0.3), 24, 8.0),
    K(21.2, (-0.36, -0.68, 0.42), (-0.3, 0.08, 0.27), 30, 5.6),
    K(22.3, (-0.38, -1.3, 0.44), (-0.3, 0.05, 0.26), 30, 5.6),
    K(24.0, (-0.37, -1.2, 0.43), (-0.29, 0.05, 0.26), 30, 5.6),
]
CP = b3.CamPath(keys)
CAMS = {
    "film": CP,
    "q": b3.CamPath([K(0, (0.42, -0.95, 0.45), (0.0, 0.0, 0.25), 40, 8)]),
    "side": b3.CamPath([K(0, (0.0, -1.0, 0.27), (0.0, 0.0, 0.25), 40, 8)]),
    "board": b3.CamPath([K(0, (-0.09, -0.3, 0.34), (-0.09, 0.068, 0.32), 40, 8)]),
    "macro": b3.CamPath([K(0, (-0.06, -0.05, 0.3), (-0.11, 0.068, 0.34), 28, 8)]),
    "rear": b3.CamPath([K(0, (-0.75, -0.45, 0.45), (-0.2, 0.0, 0.26), 40, 8)]),
    "hero": b3.CamPath([K(0, (-0.37, -1.2, 0.43), (-0.29, 0.05, 0.26), 30, 5.6)]),
    "desk": b3.CamPath([K(0, (-0.5, -1.7, 0.75), (-0.35, 0.0, 0.25), 28, 8)]),
    "top": b3.CamPath([K(0, (0.0, -0.25, 1.1), (0.0, 0.0, 0.3), 40, 8)]),
    "trench": b3.CamPath([K(0, (0.06, 0.034, 0.18), (-0.1, 0.03, 0.19), 18, 11)]),
    "gpu": b3.CamPath([K(0, (0.05, -0.4, 0.2), (-0.05, -0.05, 0.18), 40, 8)]),
}


def on_frame(v):
    t = v / FPS
    SW.apply(t)
    press = 0.0016 * sstep(t, T_PWR - 0.1, T_PWR) * (1.0 - sstep(t, T_PWR + 0.05, T_PWR + 0.25))
    if press > 0.0 or BTN_REST is not None and abs(t - T_PWR) < 0.5:
        co = BTN_REST.copy()
        co[:, 2] -= press
        if t >= T_land[vp[BTN[0]]]:
            for j, vi in enumerate(BTN):
                RIG.data.vertices[int(vi)].co = co[j]
            RIG.data.update()
    ACT.apply(t)
    for cb in CABLES:
        cb.apply(t)
    if AIR is not None:
        pos, rot, scl, heat = air_at(t, CAMS[CAMMODE].at(t)[4])
        AIR.data.vertices.foreach_set("co", np.ascontiguousarray(pos, np.float32).ravel())
        set_inst(AIR, "rot", rot)
        set_inst(AIR, "scl", scl)
        set_inst(AIR, "heat", heat)
        AIR.data.update()
    if not NOBLUR and scene.frame_subframe == 0.0:
        scene.render.motion_blur_shutter = shutter_at(t)
    lights_at(t)
    CAMS[CAMMODE].apply(CAM, t)


if arg("--write-sched", flag=True):
    lands = np.sort(np.concatenate([T_land, np.array(LANDS, np.float32)]))
    inside = []
    cam = []
    for f in range(NF):
        M_, lens_, fs_, fd_, pc_, fw_ = CP.at(f / FPS)
        cam.append([round(float(x), 4) for x in pc_])
        inside.append(bool(c["x0"] < pc_[0] < c["x1"] and c["y0"] < pc_[1] < c["y1"] and c["z0"] < pc_[2] < c["z1"]))
    groups = {}
    for i, inf in enumerate(INFO):
        groups.setdefault(inf["group"].rstrip("0123456789"), []).append(float(inf["t"]))
    json.dump(dict(fps=FPS, frames=NF, parts=int(N_PARTS), lands=lands.round(3).tolist(), T=T, power=T_PWR, spin=[T_SPIN0, T_SPIN1], fill=[T_FILL0, T_FILL1],
                   flow=[T_FLOW0, T_FLOW1], bt=list(T_BT), bt_k=BT_K, t_pass=T_PASS, win=list(T_WIN), glass=[T_GLASS0, T_GLASS1], verdict=T_VERDICT,
                   rpm=[round(rpm_at(f / FPS), 1) for f in range(NF)], rate=[round(warp_rate(f / FPS), 4) for f in range(NF)], inside=inside, cam=cam,
                   screws=sorted(SCREW_T), thumbs=THUMB_T, cables=[[cb.t0, cb.dur, cb.ns] for cb in CABLES], rotors=[r[0] for r in ROTORS],
                   group_t={k: [round(min(v), 3), round(max(v), 3), len(v)] for k, v in groups.items()}, v_wave=V_WAVE, facts=FACTS,
                   v_nat=round(V_NAT, 3), shutter=[SH_OUT, SH_IN, T_SH0, T_SH1], rotor_t=ROTOR_T, lever=float(T_LEV_IN)),
              open(os.path.join(DATA, "sched.json"), "w"))
    log("sched written: parts", N_PARTS, "window", T_WIN, "v_nat", round(V_NAT, 3))

if arg("--flycheck", flag=True):
    # parts that fly close to the lens during the build
    worst = {}
    for f in range(int(0.9 * FPS), int(10.3 * FPS)):
        t = f / FPS
        M_, lens_, fs_, fd_, pc_, fw_ = CP.at(t)
        u = np.clip((t - (T_land - D_fly)) / D_fly, 0.0, 1.0)
        fly = (u > 0.0) & (u < 1.0)
        if not fly.any():
            continue
        e = 1.0 - (1.0 - u) ** 3
        pos = Cc + O_fly * (1.0 - e)[:, None]
        rel = pos[fly] - np.array(pc_)
        d = np.linalg.norm(rel, axis=1)
        ahead = (rel @ np.array(fw_)) / np.maximum(d, 1e-9)
        ids = np.nonzero(fly)[0]
        for j in np.nonzero((d < 0.22) & (ahead > 0.5))[0]:
            g = INFO[ids[j]]["group"]
            if g not in worst or d[j] < worst[g][0]:
                worst[g] = (float(d[j]), t)
    for g, (d, t) in sorted(worst.items(), key=lambda kv: kv[1][0]):
        log(f"FLY {g:10s} {d * 100:5.1f} cm from the lens at t={t:5.2f}")
    raise SystemExit(0)

if arg("--camcheck", flag=True):
    def _hc(scn, dg=None):
        on_frame(scn.frame_current + scn.frame_subframe)

    bpy.app.handlers.frame_change_pre.append(_hc)
    dirs = [Vector((x, y, z)).normalized() for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]
    if AIR is not None:
        AIR.hide_viewport = True
    rows = []
    prev = None
    for f in range(int(12.6 * FPS), int(20.6 * FPS)):
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        M_, lens_, fs_, fd_, pc_, fw_ = CP.at(f / FPS)
        o = Vector(pc_)
        best = (9.0, "")
        for d in dirs:
            hit, loc, nrm, idx, ob, mat = scene.ray_cast(dg, o, d, distance=0.08)
            if hit and (loc - o).length < best[0]:
                best = ((loc - o).length, ob.name)
        sp = 0.0 if prev is None else float(np.linalg.norm(np.array(pc_) - prev)) * FPS
        prev = np.array(pc_)
        rows.append((f / FPS, best[0] * 1000, best[1], pc_[0], pc_[1], pc_[2], sp))
    for r in rows[::5]:
        log(f"cam t={r[0]:5.2f} at ({r[3]:6.3f},{r[4]:6.3f},{r[5]:5.3f}) speed {r[6] * 100:5.1f} cm/s nearest {r[1]:5.1f} mm  {r[2]}")
    for r in sorted(rows, key=lambda r: r[1])[:12]:
        log(f"WORST t={r[0]:5.2f} nearest {r[1]:5.1f} mm {r[2]}")
    raise SystemExit(0)

b3.bloom(scene, threshold=1.0, strength=0.35, size=0.5, clamp=40.0)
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
