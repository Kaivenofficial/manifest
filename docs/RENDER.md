# Rendering

Every scene has the same command line, so the render tools work on any build.

```
blender -b --factory-startup --python-exit-code 1 -P <build>/render_data/scene.py -- \
    --data <build>/render_data --kit kit --out <dir> --frames 0-719 \
    [--fps 30] [--samples 128] [--pct 100] [--gpu] [--noblur] [--shots "film@2.0,film@11"]
```

`--shots` renders stills at seconds instead of frames. `--pct 34 --samples 12 --noblur` is the draft setting used for every look-dev sheet: a few seconds a still on a CPU.

## On your own graphics card

```
python tools/render_local.py starter --manifest
python tools/render_local.py starter --shots "film@0.4,film@6.4,film@9.4"
python tools/render_local.py starter --frames 0-359 --extra "--samples 96 --gpu"
python starter/score.py
python tools/compose.py starter
python tools/film_check.py starter/out/starter.mp4 --sheet starter/checks/film.jpg
```

Frames that exist are skipped, so a stopped render continues. Add `--gpu` when Blender sees an OptiX or CUDA device; without it the frames render on the CPU.

Probe first: one frame per act and every frame you are unsure of. Then the whole film.

## How long the films take

1920x1080, 30 fps, motion blur on, denoised, on one 24 GB card (A10G).

| film | frames | samples | seconds per frame | the whole film |
|---|---|---|---|---|
| WHEEL, the starter | 360 | 96 | 2.6 to 4.9 | about 20 minutes |
| DELVE | 720 | 96 | 6 to 7 over the table, 11 to 14 inside | about 2 hours |
| RIG | 720 | 128 | 7.5 to 12.3 | about 1 hour 45 minutes |
| HOMETOWN | 720 | 128 | 9 to 13 by day, 17 to 20 at night | about 4 hours |

RIG was rendered twice: the first render failed the film check (docs/LESSONS.md).

WHEEL, DELVE and RIG were rendered with 12 GB of system memory, HOMETOWN with 24 GB for its 45,645 building parts.

## On several GPUs at once

Optional. Every frame is independent, so a film can be split over as many cards as you have. `tools/modal_render.py` does it with Modal: it builds an image with Blender 5.2.2, uploads the kit and the build's `render_data`, renders chunks of frames in parallel and returns them as JPEG at quality 96.

```
pip install modal
MANIFEST_BUILD=builds/rig modal run tools/modal_render.py::probe --frames 300,576 --outdir checks/probe1 --extra "--fps 30 --samples 128"
MANIFEST_BUILD=builds/rig modal run tools/modal_render.py::main --nframes 720 --chunk 12 --extra "--fps 30 --samples 128"
```

A second run of `main` renders only what is missing. `MANIFEST_CPU` and `MANIFEST_MEM` size the machine next to the card.

## Sound

Scores are synthesised from the manifest's events with `kit/synth.py`: no samples, no generated music. `kit/autoscore.py` searches the drive until ffmpeg's ebur128 reads -14 LUFS with a peak of -1 dBFS. The three films measure -14.0, -13.9 and -14.1 LUFS.
