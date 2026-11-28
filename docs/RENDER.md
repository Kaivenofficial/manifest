# Rendering

Every scene has the same command line, so the two render tools work on any build.

```
blender -b --factory-startup --python-exit-code 1 -P <build>/render_data/scene.py -- \
    --data <build>/render_data --kit kit --out <dir> --frames 0-719 \
    [--fps 30] [--samples 128] [--pct 100] [--gpu] [--noblur] [--shots "film@2.0,film@11"]
```

`--shots` renders stills at seconds instead of frames. `--pct 34 --samples 12 --noblur` is the draft setting used for every look-dev sheet: a few seconds a still on a CPU.

## On this machine

```
python tools/render_local.py starter --manifest
python tools/render_local.py starter --shots "film@0.4,film@6.4,film@9.4"
python tools/render_local.py starter --frames 0-359 --extra "--samples 64 --gpu"
python starter/score.py
python tools/compose.py starter
python tools/film_check.py starter/out/starter.mp4 --sheet starter/checks/film.jpg
```

Frames that exist are skipped, so a stopped render continues. Add `--gpu` only if Blender sees an OptiX or CUDA device.

## On rented GPUs

`tools/modal_render.py` builds an image with Blender 5.2.2, uploads the kit and the build's `render_data`, and renders chunks of frames in parallel on A10G or L4 cards. Frames come back as JPEG at quality 96.

```
pip install modal
MANIFEST_BUILD=builds/rig modal run tools/modal_render.py::probe --frames 300,576 --outdir checks/probe1 --extra "--fps 30 --samples 128"
MANIFEST_BUILD=builds/rig modal run tools/modal_render.py::main --nframes 720 --chunk 12 --extra "--fps 30 --samples 128"
```

Probe first: one frame per act and every frame you are unsure of. A second run of `main` renders only what is missing.

## What the three films cost

All three were rendered this way, 1920x1080, 30 fps, 720 frames each, motion blur on, denoised.

| film | samples | seconds per frame on an A10G | GPU seconds | cost |
|---|---|---|---|---|
| HOMETOWN | 128 | 9 to 13 by day, 17 to 20 at night | 14,717 | $6.73 |
| DELVE | 96 | 6 to 7 over the table, 11 to 14 inside | about 8,000 with probes | about $3.20 |
| RIG | 128 | 7.5 to 12.3 | 13,104 for two full renders and one fix | about $5.20 |

About $15 for 72 seconds of film. RIG was rendered twice: the first render failed the film check (docs/LESSONS.md).

A container with an A10G, 4 cores and 24 GB cost about $0.00046 a second; 2 cores and 12 GB about $0.00038 and was enough for DELVE and RIG (`MANIFEST_CPU=2 MANIFEST_MEM=12288`). HOMETOWN needs the bigger one for its 45,645 building parts.

## Sound

Scores are synthesised from the manifest's events with `kit/synth.py`: no samples, no generated music. `kit/autoscore.py` searches the drive until ffmpeg's ebur128 reads -14 LUFS with a peak of -1 dBFS. The three films measure -14.0, -13.9 and -14.1 LUFS.
