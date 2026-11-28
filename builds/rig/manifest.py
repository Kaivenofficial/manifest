"""RIG manifest: the build in the common five-act language, exported from the scene's schedule.

python builds/rig/manifest.py -> render_data/manifest.json   (run the scene with --write-sched first)

RIG was filmed before the manifest format existed, so this adapter states its acts and events by hand
and takes every time and every count from sched.json and parts.py.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RD = HERE / "render_data"
sys.path.insert(0, str(HERE.parents[1] / "kit"))
sys.path.insert(0, str(RD))
import manifest as MF  # noqa: E402
import parts as PT  # noqa: E402

S = json.loads((RD / "sched.json").read_text(encoding="utf-8"))
F = S["facts"]
T = S["T"]
kit, _ = PT.build()

# which swarm groups of parts.py belong to which row of the parts list
ROWS = [("case", "CASE", ["case", "tray", "slots", "top", "button", "shroud", "front", "standoff"]),
        ("psu", "PSU", ["psu"]),
        ("board", "BOARD", ["board", "socket", "vrm", "io", "ramslot", "atx", "eps", "pcie", "m2", "chipset", "cmos", "choke", "caps", "header",
                            "sata", "audio", "debug", "fanhdr", "ic", "smd"]),
        ("cpu", "CPU", ["cpu"]), ("cooling", "COOLING", ["block", "rad", "res", "tube0", "tube1", "tube2"]),
        ("memory", "MEMORY", ["ram0", "ram1", "ram2", "ram3"]),
        ("fans", "FANS", ["top0", "top1", "top2", "front0", "front1", "front2"]), ("gpu", "GPU", ["gpu"])]
times = {key: [] for key, _, _ in ROWS}
for inf in kit.acc.pinfo:
    g = inf["group"]
    if g == "rear":  # the rear panel lands with the case, the rear fan with the fans
        times["fans" if inf["t"] > 6.0 else "case"].append(inf["t"])
        continue
    times[next(key for key, _, names in ROWS if g in names)].append(inf["t"])
for name, t in S["rotor_t"].items():
    times["gpu" if name.startswith("gpu") else "fans"].append(t)
times["cpu"].append(S["lever"])
extra = [("screws", "SCREWS", list(S["screws"])), ("cables", "CABLES", [t0 + dur for t0, dur, ns in S["cables"] for _ in range(ns)]),
         ("glass", "GLASS", [S["glass"][1]] + list(S["thumbs"]))]
groups = [dict(key=key, label=label, count=len(times[key]), t0=min(times[key]), t1=max(times[key])) for key, label, _ in ROWS]
groups += [dict(key=key, label=label, count=len(ts), t0=min(ts), t1=max(ts)) for key, label, ts in extra]
groups.sort(key=lambda g: g["t0"])

acts = [dict(key="input", t0=0.0, t1=0.85, what="parts.txt, 8 lines, on the monitor"),
        dict(key="build", t0=T["case"], t1=10.0, what="the case, the board with 521 SMD parts, CPU, loop, memory, fans, card and cables land"),
        dict(key="switch", t0=10.0, t1=12.9, what="the power button: light runs out from it, 10 fans spin up, coolant fills the loop"),
        dict(key="dive", t0=12.9, t1=S["glass"][0], what="the camera rides the air through the case and leaves between two fan blades"),
        dict(key="proof", t0=S["glass"][0], t1=24.0, what="the glass closes and the monitor answers: it fits")]
events = [dict(t=T["case"], what="the case panels fly in"), dict(t=T["psu"], what="the power supply slides in"),
          dict(t=T["board"], what="the motherboard lands"), dict(t=3.48, what=f"{F['smd']} SMD parts rain onto the board"),
          dict(t=T["cpu"], what="the CPU drops into the socket"), dict(t=T["lever"], what="the socket lever closes"),
          dict(t=T["block"], what="the water block"), dict(t=T["ram"], what=f"{F['ram']} memory sticks click in"),
          dict(t=T["rad"], what=f"the {F['rad_mm']} mm radiator comes in from the front"), dict(t=T["fans"], what="the case fans"),
          dict(t=T["res"], what="the reservoir"), dict(t=T["tubes"], what="the tubes of the loop"),
          dict(t=T["gpu"], what=f"the {F['gpu_len_mm']} mm graphics card"), dict(t=T["cables"], what=f"{F['cables']} cables grow from their plugs"),
          dict(t=S["power"], what="the power button is pressed"), dict(t=S["spin"][0], what="the fans spin up"),
          dict(t=S["fill"][0], what="coolant fills the loop"), dict(t=12.9, what="the camera dives in past the reservoir"),
          dict(t=13.45, what="cold air comes in", say="cold air in"), dict(t=14.4, what="the gap behind the card", say="behind the graphics card"),
          dict(t=16.0, what="past the memory", say="memory"), dict(t=17.25, what="past the water block", say="cpu block"),
          dict(t=S["bt"][0], what=f"time slows to x {S['bt_k']}"), dict(t=18.45, what="the rear fan ahead", say="exhaust fan"),
          dict(t=S["t_pass"], what="the camera passes between two blades"), dict(t=19.9, what="outside, behind the case", say="hot air out"),
          dict(t=S["glass"][0], what="the glass panel closes"), dict(t=S["thumbs"][0], what=f"{len(S['thumbs'])} thumbscrews"),
          dict(t=S["verdict"], what="the verdict on the monitor")]
facts = dict(F, light_wave_m_s=S["v_wave"], slow_motion=S["bt_k"], air_speed_m_s=S["v_nat"], fan_rpm=max(S["rpm"]))
m = MF.make("RIG", "a parts list into a PC that builds itself", dict(kind="parts list", detail="parts.txt, 8 lines of text"), "parts", "1:1",
            S["fps"], S["frames"], acts, groups, S["lands"],
            switch=dict(t=S["power"], at="the power button", what=f"light runs out from the button at {S['v_wave']} m/s, the fans spin up, the loop fills"),
            works=[dict(what=f"{F['fans']} fans"), dict(what=f"light that runs out from the button at {S['v_wave']} m/s"),
                   dict(what="coolant filling the loop"), dict(what="air drawn as streaks, cold in and hot out")],
            events=events, facts=facts,
            proof=[f"GPU clearance {F['gpu_clear_mm']} mm", f"PSU headroom {F['headroom_pct']} %", f"{F['fans_in']} in / {F['fans_out']} out"])
m["verdict"] = "IT FITS"
MF.write(RD / "manifest.json", m)
raise SystemExit(1 if MF.report(MF.check(m), "RIG") else 0)
