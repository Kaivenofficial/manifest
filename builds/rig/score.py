"""RIG score, synthesised from the film's own schedule (no samples, no generated music).

python -I -X utf8 score.py -> audio/score.wav
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "kit"))
from synth import SR, Mix, band_noise, env, sstep  # noqa: E402

RD = HERE / "render_data"
AU = HERE / "audio"
AU.mkdir(exist_ok=True)
S = json.loads((RD / "sched.json").read_text(encoding="utf-8"))
T = S["T"]
DUR = 24.0
FPS = S["fps"]
m = Mix(DUR, seed=5)
rng = m.rng
PWR = S["power"]
VER = S["verdict"]


def curve(values, t0, t1):
    """Per-frame values -> audio-rate curve between two times."""
    tA = t0 + np.arange(int((t1 - t0) * SR)) / SR
    return np.interp(tA, np.arange(len(values)) / FPS, np.asarray(values, float))


# ---- the list on the screen: a few keys and Enter
kt = np.cumsum(rng.uniform(0.045, 0.085, 9)) + 0.04
m.grains(kt, rng.uniform(0.5, 0.75, 9), np.full(9, -0.45), rng.uniform(1900, 2600, 9), rng.uniform(0.003, 0.005, 9), rng.uniform(4200, 5200, 9), 0.4)
m.tone(0.78, 260, 0.035, 0.8, -0.45, ((1, 1.0), (2.3, 0.6), (4.2, 0.3)))
m.grains(np.array([0.78]), np.array([0.9]), np.array([-0.45]), np.array([1500.0]), np.array([0.006]), np.array([3600.0]), 0.5)

# ---- every part lands
lands = np.array(S["lands"])
a = lands[lands < 3.2]
n = len(a)
m.grains(a, rng.uniform(0.3, 0.5, n), rng.uniform(-0.2, 0.5, n), rng.uniform(380, 1100, n), rng.uniform(0.012, 0.03, n), rng.uniform(1300, 2400, n), 0.45)
b = lands[(lands >= 3.2) & (lands < 4.3)]
n = len(b)
m.grains(b, rng.uniform(0.13, 0.27, n), np.clip(rng.normal(0.1, 0.4, n), -1, 1), rng.uniform(3200, 7600, n), rng.uniform(0.0012, 0.0035, n), rng.uniform(7000, 12000, n), 0.4)
c = lands[(lands >= 4.3) & (lands < 10.2)]
n = len(c)
m.grains(c, rng.uniform(0.3, 0.55, n), np.clip(rng.normal(0.1, 0.35, n), -1, 1), rng.uniform(900, 2800, n), rng.uniform(0.004, 0.012, n), rng.uniform(3000, 6000, n), 0.45)
# the heavy pieces
for tt, f, amp in ((T["case"] + 0.2, 95, 0.7), (T["psu"], 70, 0.8), (T["shroud"], 110, 0.5), (T["top"], 120, 0.5), (T["front"], 105, 0.55), (T["board"], 150, 0.75),
                   (T["rad"], 115, 0.6), (T["gpu"] + 0.6, 85, 0.7), (T["res"], 140, 0.4)):
    m.tone(tt, f * 1.25, 0.06, amp * 0.5, 0.1, ((1, 1.0), (2.0, 0.6), (3.1, 0.45), (5.2, 0.25)))
    m.noise(tt - 0.01, 0.1, 300, 2600, amp * 0.6, 0.1, 0.004, 0.08)
m.noise(T["psu"] - 0.5, 0.5, 250, 1500, 0.2, -0.3, 0.3, 0.05)  # the supply slides in
m.tone(T["board"], 880, 0.12, 0.12, 0.1, ((1, 1.0), (2.76, 0.4)))

# ---- screws: a short zip that ends in a tick
for ts in S["screws"] + S["thumbs"]:
    L = int(0.26 * SR)
    k = np.arange(L) / SR
    z = np.sin(2 * np.pi * np.cumsum(900 + 2600 * k / 0.26) / SR) * (np.sin(2 * np.pi * 55 * k) > 0) * env(L, 0.02, 0.03) * 0.11
    m.put(z, ts - 0.26, rng.uniform(-0.2, 0.5))
m.grains(np.array(S["screws"] + S["thumbs"]), 0.3, 0.2, 3400.0, 0.004, 6000.0, 0.4)

# ---- the processor, its lever, the memory, the tubes
m.tone(T["cpu"], 520, 0.05, 0.5, 0.0, ((1, 1.0), (2.4, 0.5), (4.1, 0.25)))
m.tone(T["cpu"], 130, 0.05, 0.4, 0.0)
m.grains(np.array([T["lever"] + 0.2]), np.array([0.7]), np.array([0.0]), np.array([1500.0]), np.array([0.01]), np.array([3900.0]), 0.6)
m.tone(T["lever"] + 0.2, 240, 0.04, 0.45, 0.0, ((1, 1.0), (2.2, 0.5)))
for i in range(4):
    tr = T["ram"] + 0.2 * i
    m.grains(np.array([tr - 0.02, tr + 0.035]), np.array([0.6, 0.75]), np.array([-0.1, 0.25]), np.array([2400.0, 3100.0]), np.array([0.006, 0.006]), np.array([5200.0, 6400.0]), 0.5)
    m.tone(tr + 0.035, 300, 0.03, 0.3, 0.1)
for i in range(3):
    m.tone(T["tubes"] + 0.22 * i, 2300 + 380 * i, 0.16, 0.14, 0.4, ((1, 1.0), (2.76, 0.3)))

# ---- cables grow
for (t0, dur, ns) in S["cables"]:
    L = int((dur + 0.08) * SR)
    k = np.arange(L) / SR
    w = band_noise(dur + 0.08, 700, 3800, m.seed())[:L] * np.sin(np.pi * np.clip(k / (dur + 0.08), 0, 1)) ** 1.5 * (0.05 + 0.012 * ns)
    m.put(w, t0, rng.uniform(-0.3, 0.4))
    m.grains(np.array([t0 + dur]), np.array([0.4]), np.array([0.1]), np.array([1900.0]), np.array([0.006]), np.array([4200.0]), 0.5)

# ---- power: the button, the sweep, the light wave
m.grains(np.array([PWR - 0.03, PWR + 0.07]), np.array([0.9, 0.6]), np.array([0.3, 0.3]), np.array([1300.0, 1700.0]), np.array([0.008, 0.006]), np.array([3300.0, 4100.0]), 0.5)
m.tone(PWR, 70, 0.3, 0.42, 0.0, ((1, 1.0), (2, 0.6), (3, 0.4), (4, 0.2)), glide=0.9)
L = int(1.7 * SR)
k = np.arange(L) / SR
sw = np.sin(2 * np.pi * np.cumsum(180 * (1 + 3.2 * (k / 1.7) ** 2)) / SR) * sstep(k, 0, 0.5) * (1 - sstep(k, 1.2, 1.7)) * 0.13
m.put(sw, PWR + 0.05, 0.1)
sh = band_noise(1.9, 2500, 9000, m.seed())
ks = np.arange(len(sh)) / SR
m.put_pan(sh * sstep(ks, 0, 0.7) * (1 - sstep(ks, 1.1, 1.9)) * 0.2, PWR + 0.1, np.linspace(0.6, -0.6, len(sh)))

# ---- fans: wind that follows the speed, and a hum at the blade frequency
t0f = S["spin"][0]
rpm = curve(S["rpm"], t0f, DUR + 0.5)
u = np.clip(rpm / 800.0, 0, 1)
for lo, hi, g, pw in ((160, 520, 0.12, 0.8), (520, 2400, 0.24, 1.3), (2400, 7000, 0.075, 1.8)):
    w = band_noise(DUR + 0.5 - t0f, lo, hi, m.seed())[:len(u)]
    m.put(w * u[:len(w)] ** pw * g, t0f, 0.1)
ph = 2 * np.pi * np.cumsum(rpm / 60.0 * 9) / SR
hum = (np.sin(ph) + 0.5 * np.sin(2 * ph + 0.4) + 0.25 * np.sin(3 * ph + 1.1)) * np.clip(rpm / 300.0, 0, 1) * 0.05
m.put(hum, t0f, 0.0)
m.put(np.sin(ph * 2.006 + 0.7) * np.clip(rpm / 300.0, 0, 1) * 0.03, t0f, 0.5)

# ---- coolant fills the loop
f0, f1 = S["fill"]
nb = 80
tb = f0 + rng.random(nb) ** 0.8 * (f1 - f0 + 0.4)
for tt in tb:
    m.tone(float(tt), rng.uniform(320, 900), rng.uniform(0.015, 0.035), rng.uniform(0.1, 0.2), rng.uniform(0.2, 0.7), glide=rng.uniform(0.3, 0.8))
g = band_noise(f1 - f0 + 0.5, 180, 900, m.seed())
kg = np.arange(len(g)) / SR
m.put(g * sstep(kg, 0, 0.5) * (1 - sstep(kg, f1 - f0 - 0.2, f1 - f0 + 0.5)) * 0.12, f0, 0.45)

# ---- the flight: wind from the camera's own speed
cam = np.array(S["cam"])
spd = np.concatenate([[0.0], np.linalg.norm(np.diff(cam, axis=0), axis=1) * FPS])
ins = np.array(S["inside"], float)
wind = curve(np.clip(spd / 0.5, 0, 1) * (0.35 + 0.65 * ins), 12.0, 21.0)
w = band_noise(9.0, 260, 1500, m.seed())[:len(wind)]
m.put(w * wind[:len(w)] * 0.42, 12.0, 0.0)
w2 = band_noise(9.0, 1500, 5200, m.seed())[:len(wind)]
m.put(w2 * wind[:len(w2)] ** 1.5 * 0.2, 12.0, 0.0)
# passing the light bars behind the card
for tt in np.arange(14.45, 15.7, 0.21):
    m.tone(float(tt), 660, 0.05, 0.07, rng.uniform(-0.6, 0.6), ((1, 1.0), (1.5, 0.5)))

# ---- time slows down for the pass between the blades
b0, b1, b2, b3 = S["bt"]
L = int(0.6 * SR)
k = np.arange(L) / SR
dn = np.sin(2 * np.pi * np.cumsum(240 * np.exp(-k * 3.2)) / SR) * env(L, 0.02, 0.25) * 0.3
m.put(dn, b0, 0.0)
m.tone(b1 - 0.05, 55, 0.4, 0.45, 0.0, ((1, 1.0), (2, 0.5), (3, 0.3)))
L = int((b2 - b1 + 0.3) * SR)
k = np.arange(L) / SR
dr = (np.sin(2 * np.pi * 55 * k) * 0.6 + np.sin(2 * np.pi * 82.5 * k + 1) * 0.3 + np.sin(2 * np.pi * 110.3 * k) * 0.2) * sstep(k, 0, 0.3) * (1 - sstep(k, b2 - b1 - 0.1, b2 - b1 + 0.3)) * 0.06
m.put(dr, b1, 0.0)
tp = S["t_pass"]
d = 1.0
bl = band_noise(d, 160, 1400, m.seed()) * np.sin(np.pi * np.arange(int(d * SR)) / int(d * SR)) ** 2 * 0.55
m.put_pan(bl, tp - d / 2, np.linspace(-0.9, 0.9, len(bl)))
L = int(0.55 * SR)
k = np.arange(L) / SR
up = np.sin(2 * np.pi * np.cumsum(60 * np.exp(k * 3.0)) / SR) * env(L, 0.2, 0.05) * 0.22
m.put(up, b2 - 0.05, 0.0)
wo = band_noise(0.7, 400, 4000, m.seed())
kw = np.arange(len(wo)) / SR
m.put(wo * sstep(kw, 0, 0.45) * (1 - sstep(kw, 0.45, 0.7)) * 0.3, b2 - 0.1, 0.0)

# ---- the glass side
g0, g1 = S["glass"]
gl = band_noise(g1 - g0, 1800, 6500, m.seed())
kg = np.arange(len(gl)) / SR
m.put_pan(gl * sstep(kg, 0, 0.3) * (1 - sstep(kg, g1 - g0 - 0.35, g1 - g0 - 0.05)) * 0.09, g0, np.linspace(0.8, 0.1, len(gl)))
m.tone(g1, 110, 0.08, 0.45, 0.15, ((1, 1.0), (2.0, 0.6), (3.0, 0.4)))
m.tone(g1, 1250, 0.06, 0.12, 0.15, ((1, 1.0), (2.76, 0.4)))

# ---- pads: one under the running machine, one for the verdict
m.pad(PWR + 0.2, b0 + 0.6, [110.0, 146.83, 174.61, 220.0, 261.63, 329.63, 440.0], 0.055, attack=1.4, release=0.9)  # D minor 9
m.pad(b3 - 0.2, VER + 0.4, [110.0, 174.61, 220.0, 261.63, 349.23], 0.045, attack=0.8, release=0.8)
m.pad(VER - 0.1, DUR + 0.4, [110.0, 146.83, 220.0, 293.66, 369.99, 440.0, 659.25, 739.99], 0.085, attack=0.6, release=0.9)  # D major add 9
for i, f in enumerate((587.33, 880.0, 1174.66, 1479.98)):
    m.tone(VER + 0.06 * i, f, 0.5, 0.2, -0.3 + 0.2 * i, ((1, 1.0), (2.0, 0.25), (3.0, 0.1)))
for i, f in enumerate((880.0, 987.77, 1174.66)):
    m.tone(VER + 0.3 + 0.25 * i, f, 0.14, 0.22, 0.0, ((1, 1.0), (2.76, 0.3)))
    m.grains(np.array([VER + 0.3 + 0.25 * i]), np.array([0.3]), np.array([0.0]), np.array([2600.0]), np.array([0.004]), np.array([5200.0]), 0.4)

m.reverb(decay=0.2, wet=0.09, length=0.8)
rms = m.write(AU / "score.wav", drive=float(sys.argv[1]) if len(sys.argv) > 1 else 1.17)
print("score.wav", DUR, "s  rms dBFS", round(20 * math.log10(rms), 1), "landings", len(lands))
