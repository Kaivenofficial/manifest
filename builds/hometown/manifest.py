"""HOMETOWN manifest: the build in the common five-act language, exported from the scene's schedule.

python builds/hometown/manifest.py -> render_data/manifest.json   (run the scene with --write-sched first)

HOMETOWN was filmed before the manifest format existed, so this adapter states its acts and events by
hand and takes every time and every count from sched.json and meta_a.json. The counter counts buildings.
Map data (c) OpenStreetMap contributors, ODbL.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RD = HERE / "render_data"
sys.path.insert(0, str(HERE.parents[1] / "kit"))
import manifest as MF  # noqa: E402

S = json.loads((RD / "sched.json").read_text(encoding="utf-8"))
META = json.loads((RD / "meta_a.json").read_text(encoding="utf-8"))
TALL_M = 150
tall = sorted(t for t, h in S["tall"])
tall_left = list(tall)
low = []
for t in S["land"]:  # the landings of the towers are a subset of all the landings
    if tall_left and abs(t - tall_left[0]) < 1e-6:
        tall_left.pop(0)
    else:
        low.append(t)
assert not tall_left and len(low) + len(tall) == S["buildings"]
groups = [dict(key="low", label=f"UNDER {TALL_M} M", count=len(low), t0=min(low), t1=max(low)),
          dict(key="towers", label=f"OVER {TALL_M} M", count=len(tall), t0=min(tall), t1=max(tall))]
B0, B1 = S["tb"]
W0 = S["tw"][0]
F0, F1 = S["fly"][0], S["fly"][1]
T_END = S["frames"] / S["fps"]
km = round(META["streets_km"])
acts = [dict(key="input", t0=0.0, t1=1.1, what="a phone with the map and one pin, on a cutting mat"),
        dict(key="build", t0=S["burn"][0], t1=B1, what=f"{km} km of streets burn in from the pin, the rivers fill with resin, {S['buildings']:,} buildings land"),
        dict(key="switch", t0=B1, t1=15.15, what="a wave from the pin: wood turns into a living miniature, dusk falls, the windows light up"),
        dict(key="dive", t0=15.15, t1=F1, what="in over the harbor, then up Broadway between the towers"),
        dict(key="proof", t0=F1, t1=T_END, what="the camera climbs to the Midtown skyline, a beam of light stands over the pin")]
events = [dict(t=S["burn"][0], what="the laser starts burning the streets from the pin"), dict(t=S["resin"][0], what="resin fills the rivers"),
          dict(t=min(S["land"]), what="the first buildings land"), dict(t=min(tall), what=f"the first tower over {TALL_M} m is set down"),
          dict(t=B1 - 2.1, what="the trees pour in"), dict(t=S["last"], what=f"the tallest tower, {META['tallest']:g} m, lands last"),
          dict(t=S["night"][0], what="dusk begins"), dict(t=W0, what="the wave leaves the pin"),
          dict(t=15.15, what="the camera drops in over the harbor"), dict(t=F0, what="the flight up Broadway starts"),
          dict(t=F1, what="the camera climbs to the skyline")]
facts = dict(buildings=S["buildings"], building_parts=META["parts"], heights_measured_pct=round(100 * META["heights_measured"], 1),
             streets_km=km, trees=META["trees"], trees_mapped=META["trees_osm"], towers_over_150_m=len(tall), tallest_m=META["tallest"],
             scale=META["scale"], slab_km=[2 * META["hx"] / 1000, 2 * META["hy"] / 1000], flight_m=S["fly"][3] - S["fly"][2])
m = MF.make("HOMETOWN", "a pin on a map into a city you fly through",
            dict(kind="pin on a map", detail="one pin and a box: Manhattan from the Battery to 66th Street, read from OpenStreetMap"),
            "buildings", f"1:{META['scale']:,}", S["fps"], S["frames"], acts, groups, S["land"],
            switch=dict(t=W0, at="the pin", what="wood turns into a living miniature, dusk falls, the windows light up"),
            works=[dict(what="cars on the streets"), dict(what="lit windows"), dict(what="a beam of light over the pin")],
            events=events, facts=facts,
            proof=[f"{S['buildings']:,} buildings", f"{km} km of streets", f"{META['trees']:,} trees"],
            credit="Map data © OpenStreetMap contributors")
m["verdict"] = "NEW YORK"
MF.write(RD / "manifest.json", m)
raise SystemExit(1 if MF.report(MF.check(m), "HOMETOWN") else 0)
