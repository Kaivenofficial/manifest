"""DELVE score, synthesised from the film's own schedule (no samples, no generated music).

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
DUR = 24.0
m = Mix(DUR, seed=3)
rng = m.rng

# ---- paper and table
m.noise(0.05, 0.5, 1800, 7000, 0.3, -0.2, 0.15, 0.3)
m.tone(0.55, 300, 0.03, 0.45, 0.3, ((1, 1.0), (2.4, 0.4)))

# ---- every part lands: stone clacks (all of them)
land = np.array(S["all"])
land = land[land < 9.5]
n = len(land)
u = (land - land.min()) / (land.max() - land.min())
f = rng.uniform(650, 2100, n) * (1.0 - 0.25 * (land < 1.5))
m.grains(land, rng.uniform(0.1, 0.24, n), np.clip(rng.normal(0, 0.45, n), -1, 1), f, rng.uniform(0.003, 0.009, n), f * rng.uniform(0.42, 0.6, n), 0.6)
# small grit after each clack for the heavier pieces
big = rng.random(n) < 0.22
m.grains(land[big] + 0.004, rng.uniform(0.05, 0.11, big.sum()), np.clip(rng.normal(0, 0.45, big.sum()), -1, 1), rng.uniform(220, 420, big.sum()),
         rng.uniform(0.012, 0.03, big.sum()), rng.uniform(900, 1400, big.sum()), 0.3)

# ---- lava wakes up
l0, l1 = S["lava"]
w = band_noise(5.8, 60, 520, m.seed())
k = np.arange(len(w)) / SR
w *= sstep(k, 0.0, 1.2) * (1 - sstep(k, 4.6, 5.8)) * (0.7 + 0.3 * np.sin(2 * np.pi * 2.3 * k + np.sin(2 * np.pi * 0.6 * k) * 2)) * 0.16
m.put(w, l0, 0.2)
for i in range(9):
    m.tone(l0 + rng.uniform(0.2, 5.0), rng.uniform(240, 520), 0.04, 0.16, rng.uniform(-0.2, 0.6), glide=-0.4)

# ---- coins pour in
ct = np.array(S["coin_t"])
ct = np.repeat(ct, 3) + rng.uniform(0, 0.12, len(ct) * 3)
m.grains(ct, rng.uniform(0.03, 0.07, len(ct)), np.clip(rng.normal(0.2, 0.4, len(ct)), -1, 1), rng.uniform(5200, 9500, len(ct)),
         rng.uniform(0.012, 0.035, len(ct)), rng.uniform(7000, 12000, len(ct)), 0.5)

# ---- the paint wave
p0, pd = S["paint"]
sh = band_noise(pd + 0.5, 1200, 8000, m.seed()) * env(int((pd + 0.5) * SR), 0.5, 0.4) * 0.28
m.put_pan(sh, p0 - 0.1, np.linspace(-0.8, 0.8, len(sh)))
m.tone(p0, 220, 0.5, 0.05, 0.0, ((1, 1.0), (1.5, 0.5)), glide=0.9)

# ---- ceilings slide shut, torches catch
for room, tc in S["close"].items():
    m.noise(tc - 0.02, 0.5, 250, 1800, 0.2, rng.uniform(-0.5, 0.5), 0.08, 0.3)
    m.tone(tc + 0.33, 82, 0.11, 0.13, 0.0, ((1, 1.0), (2.0, 0.6), (3.1, 0.4)))
    m.tone(tc + 0.33, 240, 0.05, 0.22, 0.0, ((1, 1.0), (2.3, 0.4)))
for ti in S["ign"]:
    m.noise(ti, 0.42, 250, 2200, 0.3, rng.uniform(-0.7, 0.7), 0.03, 0.35)
    m.noise(ti, 0.15, 1500, 6000, 0.14, rng.uniform(-0.7, 0.7), 0.01, 0.12)

# ---- inside: drone, torch crackle, steps
t_in = 11.2
L = int((DUR - t_in + 0.5) * SR)
k = np.arange(L) / SR
dr = (np.sin(2 * np.pi * 55 * k) * 0.5 + np.sin(2 * np.pi * 82.4 * k + 1) * 0.35 + np.sin(2 * np.pi * 110 * k + 2) * 0.3 + np.sin(2 * np.pi * 164.8 * k) * 0.2)
dr *= sstep(k, 0, 1.5) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.23 * k)) * 0.022
m.put(dr, t_in)
air = band_noise(L / SR, 300, 2400, m.seed())[:L] * sstep(k, 0, 1.5) * 0.06
m.put(air, t_in)
nc = 520
tcr = t_in + rng.random(nc) * (DUR - t_in)
m.grains(tcr, rng.uniform(0.03, 0.1, nc), rng.uniform(-0.8, 0.8, nc), rng.uniform(1800, 5200, nc), rng.uniform(0.001, 0.004, nc), None, 0.4)
for i, ts in enumerate(np.arange(11.75, 21.3, 0.46)):
    if 17.4 < ts < 19.0:
        m.tone(ts, 190, 0.035, 0.3, 0.1 * (-1) ** i, ((1, 1.0), (2.6, 0.5)))  # on the bridge
    else:
        m.tone(ts, 135, 0.04, 0.3, 0.12 * (-1) ** i, ((1, 1.0), (2.2, 0.5), (4.1, 0.25)))
    m.noise(ts, 0.07, 900, 3500, 0.16, 0.12 * (-1) ** i, 0.004, 0.06)

# ---- the trap: plate, blade, spikes
tp = S["plate"]
m.tone(tp, 310, 0.02, 0.9, 0.0, ((1, 1.0), (2.7, 0.5)))
m.tone(tp + 0.06, 150, 0.06, 0.6, 0.0, ((1, 1.0), (2.0, 0.5)))
P = S["blade"][1]
for j in range(4):
    tc = tp + P / 4 + j * P / 2  # the blade crosses the middle
    d = 0.34
    wn = band_noise(d, 250, 3200, m.seed()) * np.sin(np.pi * np.arange(int(d * SR)) / int(d * SR)) ** 2 * (1.1 if j < 2 else 0.6)
    m.put_pan(wn, tc - d / 2, np.linspace(-0.9, 0.9, len(wn)) * (1 if j % 2 == 0 else -1))
    m.tone(tc, 1900, 0.09, 0.14, 0.0, ((1, 1.0), (2.76, 0.4)))
s0, s1 = S["spikes"]
ns = 32
ts = np.linspace(s0, s1, ns) + 0.01
m.grains(ts, np.full(ns, 0.3), np.tile([-0.7, -0.5, 0.5, 0.7], 8), np.linspace(2600, 4200, ns), np.full(ns, 0.02), np.linspace(5200, 8400, ns), 0.5)

# ---- the gate: chain, grind, clang
g0, g1 = S["gate"]
nch = int((g1 - g0) * 26)
tch = np.linspace(g0, g1, nch) + rng.uniform(-0.006, 0.006, nch)
m.grains(tch, rng.uniform(0.16, 0.26, nch), np.full(nch, 0.35), rng.uniform(2200, 3600, nch), rng.uniform(0.006, 0.014, nch), rng.uniform(4800, 7000, nch), 0.6)
m.noise(g0, g1 - g0 + 0.1, 120, 700, 0.3, 0.0, 0.1, 0.15)
m.tone(g1, 620, 0.25, 0.5, 0.0, ((1, 1.0), (2.41, 0.5), (3.9, 0.3)))
m.tone(g1, 110, 0.1, 0.3, 0.0, ((1, 1.0), (2.0, 0.5)))

# ---- the lava room from inside
w = band_noise(2.8, 55, 600, m.seed())
k2 = np.arange(len(w)) / SR
w *= sstep(k2, 0, 0.6) * (1 - sstep(k2, 2.0, 2.8)) * (0.7 + 0.3 * np.sin(2 * np.pi * 2.9 * k2)) * 0.26
m.put(w, 17.0)
ne = 160
m.grains(17.1 + rng.random(ne) * 2.3, rng.uniform(0.04, 0.12, ne), rng.uniform(-0.9, 0.9, ne), rng.uniform(3000, 7500, ne), rng.uniform(0.001, 0.003, ne), None, 0.3)
for i in range(7):
    m.tone(17.2 + rng.uniform(0, 2.0), rng.uniform(240, 480), 0.045, 0.22, rng.uniform(-0.6, 0.6), glide=-0.45)

# ---- the doors
d0, d1 = S["door"]
Ld = int((d1 - d0) * SR)
kd = np.arange(Ld) / SR
fr = 170 + 55 * np.sin(2 * np.pi * 1.3 * kd) + 30 * kd
ph = 2 * np.pi * np.cumsum(fr) / SR
creak = (np.sign(np.sin(ph)) * 0.35 + np.sin(ph * 2.01) * 0.4 + np.sin(ph * 3.02) * 0.25) * env(Ld, 0.08, 0.25) * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * kd) ** 2) * 0.2
m.put(creak, d0, -0.2)
m.put(np.roll(creak, 2000) * 0.8, d0 + 0.03, 0.25)
m.tone(d1, 95, 0.13, 0.4, 0.0, ((1, 1.0), (2.0, 0.6), (3.0, 0.3)))
m.tone(d1, 260, 0.05, 0.4, 0.0)

# ---- the vault: lids, gold, the crystal
for j, tl in enumerate(S["lids"]):
    pan = (-0.5, 0.5, -0.3)[j]
    m.tone(tl, 320, 0.05, 0.4, pan, ((1, 1.0), (2.5, 0.5)), glide=0.5)
    nj = 70
    m.grains(tl + 0.15 + rng.random(nj) * 0.5, rng.uniform(0.04, 0.09, nj), np.clip(rng.normal(pan, 0.2, nj), -1, 1), rng.uniform(5200, 9800, nj),
             rng.uniform(0.015, 0.04, nj), rng.uniform(7500, 12500, nj), 0.5)
tc = S["crystal"]
m.pad(tc - 0.6, DUR + 0.4, [146.83, 220.0, 293.66, 369.99, 440.0, 554.37, 659.25, 739.99], 0.075, attack=1.3, release=0.9)  # D major 9
scale = [587.33, 739.99, 880.0, 987.77, 1108.73, 1318.51, 1479.98, 1760.0]
for i in range(26):
    tt = tc + rng.random() ** 0.8 * (DUR - tc - 0.3)
    m.tone(tt, scale[rng.integers(len(scale))] * rng.choice([1, 2]), rng.uniform(0.15, 0.35), rng.uniform(0.07, 0.16), rng.uniform(-0.6, 0.6), ((1, 1.0), (2.76, 0.25)))
m.tone(tc, 293.66, 1.0, 0.18, 0.0, ((1, 1.0), (2, 0.4), (3, 0.2)))

m.reverb(decay=0.22, wet=0.1, length=0.9)
rms = m.write(AU / "score.wav", drive=0.8)
print("score.wav", DUR, "s  rms dBFS", round(20 * math.log10(rms), 1), "landings", len(land), "torches", len(S["ign"]))
