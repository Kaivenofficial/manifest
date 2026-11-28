"""DELVE manifest: the build in the common five-act language, exported from the scene's schedule.

python builds/delve/manifest.py -> render_data/manifest.json   (run the scene with --write-sched first)

DELVE was filmed before the manifest format existed, so this adapter states its acts and events by hand
and takes every time and every count from sched.json and layout.py. The counter counts stones.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RD = HERE / "render_data"
sys.path.insert(0, str(HERE.parents[1] / "kit"))
sys.path.insert(0, str(RD))
import layout as L  # noqa: E402
import manifest as MF  # noqa: E402

S = json.loads((RD / "sched.json").read_text(encoding="utf-8"))
SM = json.loads((RD / "sketch_meta.json").read_text(encoding="utf-8"))
K = S["kinds"]
STONE = [("base", "BASE"), ("floor", "FLOORS"), ("wall", "WALLS"), ("rock", "LAVA BED"), ("arch", "ARCHES"), ("pillar", "PILLARS"),
         ("bridge", "BRIDGE"), ("pedestal", "PEDESTALS"), ("ceil", "CEILINGS")]
groups = [dict(key=k, label=lab, count=K[k][0], t0=K[k][1], t1=K[k][2]) for k, lab in STONE]
NAMES = {"stairs": "the way in", "entry": "entry hall", "trap": "TRAP!!", "hall": "pillar hall", "gate": "the gate",
         "lava": "LAVA (don't fall)", "door": "the door", "vault": "THE VAULT"}
T_DIVE = 11.2
T_END = S["frames"] / S["fps"]

# the seconds at which the camera enters each room, from its path on the plan
rooms, prev = [], None
for f, (x, y, z) in enumerate(S["cam"]):
    r = L.room_of(int(np.floor(x)), int(np.floor(y)))
    if f / S["fps"] >= T_DIVE and r and r != prev and r not in [n for n, _ in rooms]:
        rooms.append((r, f / S["fps"]))
    prev = r or prev

acts = [dict(key="input", t0=0.0, t1=0.87, what="a pencil plan on squared paper, seen from above"),
        dict(key="build", t0=0.87, t1=8.5, what="1,863 stones land along the route, then torches, props and gold"),
        dict(key="switch", t0=8.5, t1=T_DIVE, what="paint runs down the route, the ceilings close, the table light dims, 36 flames catch"),
        dict(key="dive", t0=T_DIVE, t1=S["crystal"], what="the camera walks the plan: trap, gate, lava bridge, doors, vault"),
        dict(key="proof", t0=S["crystal"], t1=T_END, what="the vault: the crystal lights over the gold, the counters stand full")]
events = [dict(t=K["base"][1], what="the first stones land on the drawing"), dict(t=K["floor"][1], what="floor slabs"),
          dict(t=K["wall"][1], what="walls rise course by course"), dict(t=S["lava"][0], what="the lava channel starts to glow"),
          dict(t=K["arch"][1], what="arches"), dict(t=K["bridge"][1], what="the bridge over the lava"),
          dict(t=K["torch"][1], what="torches, barrels and crates"), dict(t=K["mound"][1], what="gold mounds rise in the vault"),
          dict(t=S["coin_t"][0], what=f"{S['coins']:,} coins pour in"), dict(t=S["paint"][0], what="the paint wave starts"),
          dict(t=S["dim"][0], what="the table light dims"), dict(t=min(S["close"].values()), what="the ceilings close, room by room"),
          dict(t=S["ign"][0], what="the first torch catches"), dict(t=S["plate"], what="the pressure plate drops, the blade swings"),
          dict(t=S["spikes"][0], what="spikes come up"), dict(t=S["gate"][0], what="the portcullis rises on its winch"),
          dict(t=S["door"][0], what="the doors open"), dict(t=S["lids"][0], what="the first chest opens"),
          dict(t=S["lids"][-1], what="the last chest opens"), dict(t=S["crystal"], what="the crystal lights")]
events += [dict(t=t, what=f"the camera enters: {NAMES[r]}", say=NAMES[r]) for r, t in rooms]
facts = dict(stones=len(S["stones"]), parts_total=S["parts"], torches=S["torches"], coins=S["coins"], plan_squares=SM["cells"],
             wall_edges=SM["wall_edges"], grid_w=L.GW, grid_h=L.GH, square_mm=15, square_ft=5, rooms=len(S["close"]))
m = MF.make("DELVE", "a pencil plan into a dungeon you walk through",
            dict(kind="sketch", detail=f"a pencil plan on squared paper: {SM['cells']} floor squares on a {L.GW} x {L.GH} grid"), "stones",
            "1 square = 15 mm", S["fps"], S["frames"], acts, groups, S["stones"],
            switch=dict(t=S["paint"][0], at="the way in", what="paint runs down the route, the ceilings close, the table light dims, the torches catch"),
            works=[dict(what="a pressure plate with a swinging blade"), dict(what="floor spikes"), dict(what="a portcullis on a winch"),
                   dict(what="lava under a bridge"), dict(what="double doors"), dict(what=f"{len(S['lids'])} chests that open"),
                   dict(what=f"{S['torches']} flames"), dict(what="a crystal")],
            events=events, facts=facts,
            proof=[f"{len(S['stones']):,} stones", f"{S['torches']} torches", f"{S['coins']:,} coins"])
m["verdict"] = "THE VAULT"
MF.write(RD / "manifest.json", m)
raise SystemExit(1 if MF.report(MF.check(m), "DELVE") else 0)
