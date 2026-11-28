"""Download OpenStreetMap data for the HOMETOWN slab (lower half of Manhattan) from Overpass.

Data (c) OpenStreetMap contributors, ODbL. Output goes to hometown/osm/ (data only, no scripts there).
Run: python fetch_osm.py [layer ...]
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
OUT = HERE / "osm"
OUT.mkdir(exist_ok=True)

# slab frame: u along the avenues (29 deg east of north), v across (to the east-south-east), km
LAT0, LON0 = 40.735, -73.99
ROT = math.radians(29.0)
KX = 111.19 * math.cos(math.radians(LAT0))  # km per degree of longitude
KY = 111.19
U0, U1 = -4.9, 4.1
V0, V1 = -2.9, 3.4
URL = "https://overpass-api.de/api/interpreter"


def uv_to_ll(u: float, v: float) -> tuple[float, float]:
    x = u * math.sin(ROT) + v * math.cos(ROT)
    y = u * math.cos(ROT) - v * math.sin(ROT)
    return LAT0 + y / KY, LON0 + x / KX


def poly(u0: float, u1: float, pad: float = 0.05) -> str:
    c = [uv_to_ll(u0 - pad, V0 - pad), uv_to_ll(u0 - pad, V1 + pad), uv_to_ll(u1 + pad, V1 + pad), uv_to_ll(u1 + pad, V0 - pad)]
    return " ".join(f"{la:.6f} {lo:.6f}" for la, lo in c)


BANDS = [(-4.9, -1.9), (-1.9, 1.1), (1.1, 4.1)]
HW = "^(motorway|trunk|primary|secondary|tertiary|residential|unclassified|living_street|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link|pedestrian)$"


def q_buildings(p: str) -> str:
    return f"""[out:json][timeout:300][maxsize:1073741824];
(way["building"](poly:"{p}");relation["building"](poly:"{p}");
 way["building:part"](poly:"{p}");relation["building:part"](poly:"{p}"););
out tags geom;"""


def q(body: str) -> str:
    return "[out:json][timeout:240][maxsize:536870912];(" + body + ");out tags geom;"


def q_roads(p: str) -> str:
    return q(f'way["highway"~"{HW}"](poly:"{p}");')


def q_coast(p: str) -> str:
    return q(f'way["natural"="coastline"](poly:"{p}");way["natural"="water"](poly:"{p}");'
             f'way["man_made"~"^(pier|breakwater|groyne)$"](poly:"{p}");')


def q_parks(p: str) -> str:
    return q(f'way["leisure"~"^(park|garden|pitch|playground|dog_park)$"](poly:"{p}");'
             f'way["landuse"~"^(grass|cemetery|recreation_ground|village_green)$"](poly:"{p}");'
             f'way["natural"~"^(wood|scrub|grassland)$"](poly:"{p}");')


def q_rail(p: str) -> str:
    return q(f'way["railway"~"^(rail|subway|light_rail)$"]["bridge"](poly:"{p}");way["route"="ferry"](poly:"{p}");')


def q_trees(p: str) -> str:
    return q(f'node["natural"="tree"](poly:"{p}");')


def bbox() -> str:
    c = [uv_to_ll(u, v) for u in (U0 - 0.1, U1 + 0.1) for v in (V0 - 0.1, V1 + 0.1)]
    la = [x[0] for x in c]
    lo = [x[1] for x in c]
    return f"{min(la):.5f},{min(lo):.5f},{max(la):.5f},{max(lo):.5f}"


def q_rels(p: str) -> str:
    # "out tags geom" drops relation members, so multipolygons are fetched again with their member ways
    return f"""[out:json][timeout:240][maxsize:536870912];
(relation["building"]["type"="multipolygon"](poly:"{p}");relation["building:part"]["type"="multipolygon"](poly:"{p}");
 relation["leisure"~"^(park|garden)$"](poly:"{p}"););
out body geom;"""


def q_relw(p: str) -> str:
    # river relations are huge: ask the server to clip member geometry to the slab's bounding box
    return f"""[out:json][timeout:240][maxsize:536870912];
(relation["natural"="water"](poly:"{p}"););
out body geom({bbox()});"""


def fetch(name: str, query: str) -> None:
    dst = OUT / f"{name}.json"
    if dst.exists() and dst.stat().st_size > 1000:
        print(name, "exists", round(dst.stat().st_size / 1e6, 1), "MB")
        return
    for attempt in range(6):
        t0 = time.time()
        try:
            r = requests.post(URL, data={"data": query}, timeout=(30, 600), stream=True,
                              headers={"User-Agent": "citymodel-research/1.0"})
            if r.status_code in (429, 504, 503):
                print(name, "HTTP", r.status_code, "wait", 30 * (attempt + 1), flush=True)
                time.sleep(30 * (attempt + 1))
                continue
            r.raise_for_status()
            part = dst.with_suffix(".part")
            with open(part, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
            d = json.loads(part.read_text(encoding="utf-8"))
            n = len(d.get("elements", []))
            if "remark" in d:
                print(name, "remark:", d["remark"][:200])
                if n == 0:
                    time.sleep(20)
                    continue
            part.replace(dst)
            print(name, "elements", n, round(dst.stat().st_size / 1e6, 1), "MB", round(time.time() - t0), "s", flush=True)
            return
        except (requests.RequestException, json.JSONDecodeError) as e:
            print(name, "retry", attempt + 1, type(e).__name__, str(e)[:120])
            time.sleep(15 * (attempt + 1))
    raise SystemExit(f"failed: {name}")


def main() -> None:
    want = set(sys.argv[1:])
    jobs = []
    for i, (a, b) in enumerate(BANDS):
        jobs.append((f"buildings_{i}", q_buildings(poly(a, b))))
    for i, (a, b) in enumerate(BANDS):
        jobs.append((f"roads_{i}", q_roads(poly(a, b))))
    jobs.append(("coast", q_coast(poly(U0, U1))))
    jobs.append(("parks", q_parks(poly(U0, U1))))
    jobs.append(("rail", q_rail(poly(U0, U1))))
    for i, (a, b) in enumerate(BANDS):
        jobs.append((f"trees_{i}", q_trees(poly(a, b))))
    jobs.append(("relw", q_relw(poly(U0, U1))))
    jobs.append(("rels", q_rels(poly(U0, U1))))
    for name, q in jobs:
        if want and name not in want:
            continue
        fetch(name, q)
        time.sleep(5)
    meta = dict(lat0=LAT0, lon0=LON0, rot_deg=29.0, kx=KX, ky=KY, u=[U0, U1], v=[V0, V1],
                attribution="Map data (c) OpenStreetMap contributors, ODbL")
    (OUT / "frame.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
