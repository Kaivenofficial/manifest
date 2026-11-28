---
name: manifest
description: Turn one input (an address or a pin on a map, a photo of a sketch, a parts list, one line of text) into a 3D build written in Blender Python that assembles itself part by part on top of that input, switches on, and lets the camera inside, as a short film with a counter, a HUD and a score that all read one manifest. Use when the user asks to build a city, a dungeon, a PC, a machine or any other thing "from" an input with MANIFEST, to film something building itself, or to check or fix an existing MANIFEST build.
---

# MANIFEST

One input in. Every part listed, landed, switched on. Then the camera goes inside.

A manifest is the list of everything on board: what it is, where it goes, when it arrives. This skill writes that list first and builds the film from it. The picture, the counter, the captions and the sound all read the same file, so they cannot disagree, and the film can be graded before a single frame is rendered.

Two commands:

- `/manifest build <what> from <input>`: the input becomes a build folder with a plan, the parts as code, a scene, a manifest, a HUD, a score and a film.
- `/manifest check <build>`: grade the manifest (before rendering) and the finished mp4 (after), and fix what fails.

Four builds ship as working code. Read the closest one before starting a new one.

| build | folder | input | the counter | what runs after the switch | checks |
|---|---|---|---|---|---|
| WHEEL, a Ferris wheel | `starter` | one line of text | 538 parts | the wheel, 12 cabins, 294 bulbs | 16 of 16 |
| HOMETOWN, Manhattan at 1:5,000 | `builds/hometown` | a pin and a box on OpenStreetMap | 33,974 buildings | cars, lit windows, a beam over the pin | 13 of 14 |
| DELVE, a dungeon miniature | `builds/delve` | a pencil plan on squared paper | 1,908 stones | a blade trap, spikes, a portcullis, lava, doors, chests | 14 of 14 |
| RIG, a water-cooled PC | `builds/rig` | parts.txt, 8 lines | 1,033 parts | 10 fans, a light wave, coolant, airflow | 14 of 14 |

`starter` is the template: 451 lines, renders on a CPU, and every idea below is in it. The three big builds are what it grows into.

## Setup

Blender 5.x on the PATH or in `BLENDER` (the films used 5.2.2). Python 3 with `pip install -r requirements.txt` (numpy, Pillow, numba, imageio-ffmpeg). A graphics card is only needed for final frames: `tools/render_local.py` renders on this machine, and `tools/modal_render.py` can spread the same frames over several GPUs with Modal (docs/RENDER.md).

First run, a minute or two on a CPU:

```
python tools/render_local.py starter --manifest
python tools/manifest_check.py starter
python tools/render_local.py starter --shots "film@0.4,film@3.6,film@7.0,film@9.4,film@11.6" --extra "--samples 12 --pct 34 --noblur"
```

## The five acts

Every build is the same film. The seconds change, the order never does.

1. **INPUT.** The input itself fills the first frame, for at most 1.5 seconds: the phone with the pin, the sketch, the list on the monitor.
2. **BUILD.** The parts fly in and land on or beside the input. A counter counts every one. Nothing is revealed that did not land.
3. **SWITCH.** One moment, at one point, and a wave runs out from it: the light changes and the thing starts to work.
4. **DIVE.** The camera goes inside and follows something that moves: traffic, a corridor with its traps, the air through a case.
5. **PROOF.** The last frames carry numbers that the model computed. None is typed in.

What sets a MANIFEST build apart is act 3 to 5: after the last part lands, it works.

## Build

Work in this order. Stop after step 2 and after step 12 and wait for the user.

1. **Get the input.** Refuse to start from nothing. If the user has no input, write one, show it, and use it as the first frame: the sketch of DELVE and the list of RIG were made this way. A real one always beats it.
2. **Write `render_data/plan.json` and show it.** The name, the input, the unit the counter counts, the scale, the film length, the five acts with their seconds, the groups of parts with their landing windows, where the switch starts, what will run after it, what the camera will follow, which numbers the proof will show. This is the cheapest moment to change anything. `starter/render_data/plan.json` is the pattern.
3. **Read the input into numbers.** A map: fetch the box layer by layer (`builds/hometown/fetch_osm.py`). A sketch: the grid, the walls, the doors, the labels, into a layout file (`builds/delve/render_data/layout.py`). A list: real dimensions and watts for every line (`SPEC` in `builds/rig/render_data/parts.py`). Say what does not add up.
4. **Copy the closest build** into a new folder. `starter` unless one of the three fits.
5. **Model the parts in `parts.py`** with `kit/geo.py`: plain numpy, real units, no downloaded models. Every `add()` is one flying part with its group, its landing second, the offset it flies in from, and the vertex attributes its material will read. Landing seconds come from the plan's windows.
6. **Build the scene in `scene.py`** with `kit/b3.py`:
   - parts that never move again go into one `Swarm` mesh: 33,974 buildings or 521 SMD parts cost one object;
   - whatever turns, swings or opens after the switch is an `Actors` entry: a function from the second to a matrix;
   - time reaches materials through `Uniforms` (an f-curve on a node), so a landing spark, a wave of light and a camera move are all functions of the same second;
   - the camera is a `CamPath` of keys. It is a monotone cubic, so it cannot swing past a key into geometry.
7. **Write the manifest and check it before rendering anything**: `python tools/render_local.py <build> --manifest`, then `python tools/manifest_check.py <build>`. Fix the plan or the scene until it passes. `python tools/manifest_card.py <build> --out card.png` draws the film's shape.
8. **Look at one still per act**: `--shots "film@<t>,..."` at low samples, then `python tools/sheet.py`. Fix light and camera here. Measure the dark and the blown share, do not judge them.
9. **Clear the camera's way.** Cast rays from the camera along its whole dive (`--camcheck` in the big builds) and list the parts that fly within 22 cm of the lens during the build (`--flycheck` in RIG).
10. **HUD and score from the manifest.** `kit/hud.py` draws the group checklist, the counter, the captions and the proof. `kit/autoscore.py` writes a score from the same events and drives it to -14 LUFS. Start from both, then add what this build does.
11. **Render probes, then the film.** One frame per act and every risky moment first. Then all frames, in chunks. A render that stops picks up where it left off.
12. **Compose and check the film itself**: `python tools/compose.py <build>`, then `python tools/film_check.py <build>/out/<name>.mp4 --sheet sheet.jpg`. Show the user the film, both check reports and the sheet.

## Check

`tools/manifest_check.py` grades the plan; `docs/MANIFEST.md` has every rule and where it came from. In short:

- the five acts are there, in order, with no hole between them, and the input holds the opening for at most 1.5 s;
- something starts within 0.6 s after the input;
- one count everywhere: the manifest's parts, its landings and the sum of its groups are the same number, and that number is the counter;
- at least 95% of the parts land in the build act, and the counter never stalls for more than 1.0 s;
- nothing-new stretches are at most 3.0 s long, through the whole film;
- the switch sits in its act, at least 90% of the build is there before it, and something runs after it;
- every number in the proof is a fact of the model.

`tools/film_check.py` grades the mp4: the frame count, duplicate frames, jumps at chunk seams and inside chunks, the dark share (luma under 16), the blown share (every channel over 250) and the loudness. A jump inside a chunk is almost always a part that appeared at full size or a light that flashed: pull the frames around it and look.

HOMETOWN fails one manifest check and ships that way: its flight runs 5.45 s with nothing new. It was filmed before the check existed.

## Rules with numbers

Every one of these is a mistake that reached a render. `docs/LESSONS.md` has the stories.

- **A big part grows in.** A part that appears at full size reads as a pop. Start it at 15% and reach full size in the first quarter of the flight. Assemblies grow around their common centre.
- **Nothing flies at the lens.** A part that comes from the camera's side covers the frame. Keep fly-in offsets short (15 to 25 cm at real scale) and sideways.
- **The landing flash goes out with the lights.** A spark of 1.6 on a ceiling slab in an already dark room was a white bar for 10 frames.
- **Emission stays between 2 and 3.** Above about 3.5 it turns white in AgX. Lit parts do not light the scene themselves (`emission_sampling = "NONE"`); point lights do, with `visible_glossy = False` so they do not show up as blobs in glass.
- **Soft boxes are hidden from glossy rays** too, or resin and glass show white rectangles.
- **A fan is a clean disc when the blur is exactly one blade step.** Angular speed = blade step x frames per second / shutter. RIG: 9 blades, 400 rpm at a shutter of 0.5, 800 rpm at 0.25.
- **Inside something that moves, move with it.** RIG's camera crosses a spinning fan because it travels at the speed the air has between the blades: omega x r x tan(pitch) = 1.70 m/s. The gap to the blades stays 5.5 mm.
- **One function for slow motion.** Fans, particles and coolant all read the same warped time, or they drift apart.
- **Focus keys are all of one kind.** A key with an explicit focus next to a key that focuses on its target interpolates through zero: one blank frame.
- **Two surfaces never share a height.** A riverbed and the top of the slab at the same z rendered differently on CPU and GPU. Separate them by 0.15 mm.
- **Coarse grain on tables.** Fine wood grain shimmers when the camera moves.
- **Windows at night:** brightness 1.7 to 3.6 and 27 to 40% of them lit, or a city turns into white noise.
- **Fire without volumes.** Three nested emissive shells cut by noise rendered in 11 to 14 s a frame where volumetric fire took 25 to 29 s.
- **Small models need high f-stops.** At 1:100 a ride shot needs f/22 to keep the subject sharp.
- **Every number on screen comes from the model.** The proof check enforces it.
- **No brand names and no logos** in a build. Parts are described by what they are.
- **Map data carries its credit** on screen for the whole film: Map data (c) OpenStreetMap contributors.

## The kit

- `kit/geo.py`: primitives in numpy (boxes with chamfers, lathes, tubes along paths, gears, prisms) and `MeshAcc`, which collects parts and their vertex attributes.
- `kit/b3.py`: Cycles setup, `Uniforms`, the shader helpers (`S`, `pbr`, `noise`, `ramp`), `mesh_from`, `Swarm`, `Actors`, `fly_matrix`, `CamPath`, lights, `instancer`, `bloom`, `render_frames`.
- `kit/manifest.py`: `make`, `write`, `load`, `check`, `stats`, `counter`. Plain Python.
- `kit/hud.py`: `ManifestHUD`. `kit/autoscore.py`: `score`. `kit/synth.py`: the synthesiser under every score. `kit/fonts.py`: font lookup on any system.
- `kit/selftest.py`: renders every primitive, a swarm and a camera path in three small frames.

## Tools

- `tools/render_local.py`: `--manifest`, `--shots`, `--frames` on this machine; skips frames that exist.
- `tools/modal_render.py`: the same frames on several GPUs at once, with Modal.
- `tools/manifest_check.py`, `tools/manifest_card.py`: grade and draw a manifest.
- `tools/compose.py`: HUD over the frames, score under them, one mp4. `--sheet` for a contact sheet.
- `tools/film_check.py`: grade the mp4. `tools/sheet.py`: a contact sheet of stills.
