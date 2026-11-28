"""Render a build on several GPUs at once with Modal (Blender 5.2.2 Cycles, OptiX). Optional: tools/render_local.py
does the same on your own graphics card.

The build is picked with MANIFEST_BUILD (a folder under the skill root). Frames come back as JPEG quality 96
into <build>/frames/fNNNN.jpg; a second run renders only the frames that are still missing.

MANIFEST_BUILD=builds/rig modal run tools/modal_render.py::probe --frames 300,600 --extra "--fps 30 --samples 128"
MANIFEST_BUILD=builds/rig modal run tools/modal_render.py::main --nframes 720 --chunk 12 --extra "--fps 30 --samples 128"

MANIFEST_CPU and MANIFEST_MEM size the container (default 4 cores, 24576 MB).
"""
import os
import subprocess
import time
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / os.environ.get("MANIFEST_BUILD", "starter")
PROJ = BUILD.name
DATA = BUILD / "render_data"
KIT = ROOT / "kit"
BL_URL = "https://download.blender.org/release/Blender5.2/blender-5.2.2-linux-x64.tar.xz"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("wget", "xz-utils", "libx11-6", "libxi6", "libxxf86vm1", "libxfixes3", "libxrender1",
                 "libxkbcommon0", "libsm6", "libice6", "libgl1", "libegl1", "libglu1-mesa", "libxext6",
                 "libxrandr2", "libxinerama1", "libxcursor1", "libdbus-1-3", "libfontconfig1", "libfreetype6",
                 "libgomp1")
    .run_commands(f"wget -q {BL_URL} -O /tmp/b.tar.xz && mkdir -p /opt/blender && "
                  "tar -xf /tmp/b.tar.xz -C /opt/blender --strip-components=1 && rm /tmp/b.tar.xz")
    .pip_install("pillow==11.3.0", "numpy")
    .add_local_dir(str(KIT), "/kit", ignore=["__pycache__"])
    .add_local_dir(str(DATA), "/data", ignore=["__pycache__", "out", "*.jpg"])
)
app = modal.App(f"manifest-{PROJ}", image=image)


@app.function(gpu=["A10G", "L4"], cpu=float(os.environ.get("MANIFEST_CPU", "4")), memory=int(os.environ.get("MANIFEST_MEM", "24576")), timeout=3000, max_containers=10)
def render(frames: str, extra: str = "", jpeg: bool = True) -> list:
    import io
    import tempfile
    from PIL import Image

    out = tempfile.mkdtemp(prefix="out_")
    cmd = ["/opt/blender/blender", "-b", "--factory-startup", "--python-exit-code", "1", "-P", "/data/scene.py",
           "--", "--data", "/data", "--kit", "/kit", "--out", out, "--frames", frames, "--gpu"] + extra.split()
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    log = (p.stdout or "")[-6000:] + "\n--stderr--\n" + (p.stderr or "")[-3000:]
    res = []
    for f in sorted(Path(out).glob("f*.png")):
        idx = int(f.stem[1:])
        if jpeg:
            b = io.BytesIO()
            Image.open(f).convert("RGB").save(b, "JPEG", quality=96, subsampling=0)
            res.append((idx, "jpg", b.getvalue()))
        else:
            res.append((idx, "png", f.read_bytes()))
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    return [dict(rc=p.returncode, secs=round(time.time() - t0, 1), log=log, gpu=gpu)] + res


def _save(items, dest):
    head, rest = items[0], items[1:]
    dest.mkdir(parents=True, exist_ok=True)
    for idx, ext, data in rest:
        (dest / f"f{idx:04d}.{ext}").write_bytes(data)
    return head, [r[0] for r in rest]


@app.local_entrypoint()
def probe(frames: str = "300", extra: str = "", outdir: str = "checks/probe", png: bool = False):
    items = render.remote(frames, extra, jpeg=not png)
    head, got = _save(items, BUILD / outdir)
    print("rc", head["rc"], "secs", head["secs"], "gpu", head["gpu"], "frames", got)
    lines = [ln for ln in head["log"].splitlines() if ln.startswith(("FRAME", "DONE", "GPU", "loaded", "buildings", "scene"))]
    print("\n".join(lines[-40:]))
    if head["rc"] != 0 or not got:
        print(head["log"][-5000:])


@app.local_entrypoint()
def main(nframes: int = 720, chunk: int = 12, first: int = 0, last: int = -1, extra: str = "", outdir: str = "frames", only: str = ""):
    last = nframes - 1 if last < 0 else last
    dest = BUILD / outdir
    dest.mkdir(parents=True, exist_ok=True)
    if only:
        todo = [int(x) for x in only.split(",")]
    else:
        todo = [f for f in range(first, last + 1) if not (dest / f"f{f:04d}.jpg").exists()]
    chunks, cur = [], []
    for f in todo:
        if cur and (f != cur[-1] + 1 or len(cur) >= chunk):
            chunks.append(cur)
            cur = []
        cur.append(f)
    if cur:
        chunks.append(cur)
    specs = [",".join(str(x) for x in c) for c in chunks]
    print(len(todo), "frames in", len(specs), "chunks", flush=True)
    t0 = time.time()
    done = 0
    gsec = 0.0
    for items in render.map(specs, kwargs={"extra": extra}, order_outputs=False, return_exceptions=True):
        if isinstance(items, Exception):
            print("ERR", repr(items)[:300], flush=True)
            continue
        head, got = _save(items, dest)
        done += len(got)
        gsec += head["secs"]
        tail = [ln for ln in head["log"].splitlines() if ln.startswith("FRAME")][-1:]
        print(f"chunk rc={head['rc']} {head['secs']}s {head['gpu']} got {len(got)} total {done}/{len(todo)} "
              f"t={time.time() - t0:.0f}s gpu_s={gsec:.0f} {tail}", flush=True)
        if head["rc"] != 0 or not got:
            print(head["log"][-2500:], flush=True)
    print("container seconds", round(gsec), flush=True)


@app.function(cpu=2, memory=4096, timeout=600)
def ping() -> str:
    p = subprocess.run(["/opt/blender/blender", "-b", "--factory-startup", "--version"], capture_output=True, text=True)
    return (p.stdout or "")[:400] + (p.stderr or "")[-400:]


@app.local_entrypoint()
def build():
    print(ping.remote())
