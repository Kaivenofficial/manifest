# MANIFEST

One input in. Every part listed, landed, switched on. Then the camera goes inside.

![Claude Code x MANIFEST: a city, a dungeon and a PC from one skill](docs/img/banner.jpg)

MANIFEST is a free Claude Code skill. Give it one input, an address, a sketch, a parts list or a single line of text, and it builds the thing in Blender from code: no downloaded models. The parts fly in and land on top of the input while a counter counts every one. Then one switch turns it on, the camera dives inside and follows something that moves, and the last frames show numbers the model computed.

Three films were made on its engine, 24 seconds each:

| | input | the build | what runs after the switch |
|---|---|---|---|
| HOMETOWN | a pin on W 62nd St | Manhattan at 1:5,000, 33,974 buildings | 3,600 cars, lit windows, a flight up Broadway |
| DELVE | a pencil plan on squared paper | a dungeon of 1,908 stones | a blade trap, a portcullis, lava, doors, a vault |
| RIG | parts.txt, 8 lines | a water-cooled PC of 1,033 parts | 10 fans, coolant, a camera that leaves through a spinning fan |

![The same five acts in all three films](docs/img/acts.jpg)

## Install

```
npx skills add Kaivenofficial/manifest -g -a claude-code
```

Then, once:

```
cd ~/.claude/skills/manifest && pip install -r requirements.txt
```

You also need Blender 5.x (free). A GPU helps and is not required: the starter renders its stills on a CPU in seconds.

## Use

```
/manifest build [a Ferris wheel] from [one line: ferris wheel, 12 cabins, 9 m radius]
```

```
/manifest build [my city] from [this address]
```

```
/manifest check [rig]
```

Claude writes a plan first and waits for your yes: the five acts with their seconds, the groups of parts and when each lands, where the switch starts, what the camera follows. Then it models the parts, writes the manifest, checks it, and only then renders. Every prompt is in [docs/PROMPTS.md](docs/PROMPTS.md).

## The idea

A manifest is the list of everything on board. The skill writes that list before it models anything: every part, the group it belongs to, the second it lands. The picture, the counter, the captions and the sound all read that one file.

That makes two things possible:

- **The film is checked before it is rendered.** `python tools/manifest_check.py <build>` grades the plan: does the counter ever stall, is there a stretch with nothing new, is every number on the last frame a fact of the model.
- **Nothing drifts.** The counter is the number of landings so far. The score plays a grain for every landing. A caption appears at the second its event is listed.

![Three builds, one shape](docs/img/shape.png)

HOMETOWN fails one check and ships that way: its flight has 5.45 seconds with nothing new in them. The method is in [docs/METHOD.md](docs/METHOD.md), the format and every rule in [docs/MANIFEST.md](docs/MANIFEST.md).

## Try it in two minutes

```
python tools/render_local.py starter --manifest
python tools/manifest_check.py starter
python tools/render_local.py starter --shots "film@0.4,film@3.6,film@7.0,film@9.4,film@11.6" --extra "--samples 12 --pct 34 --noblur"
python tools/sheet.py starter/checks/shots starter/checks/shots.jpg 5 480
```

![WHEEL, the starter: 538 parts from one line](docs/img/starter.jpg)

`starter` is a complete build in 451 lines: a card with one line of text, 538 parts, dusk, 294 bulbs lighting from the hub out, and a ride over the top. Copy it to start your own.

## What ships

- `kit/`: the engine. Geometry in numpy, the part swarm, time-driven materials, a camera path that cannot overshoot, the manifest, a HUD and a score that read it.
- `tools/`: render locally or on rented GPUs, check a manifest, draw its shape, compose the film, check the film.
- `starter/`: WHEEL, the template.
- `builds/hometown`, `builds/delve`, `builds/rig`: the three films as code, each with its own README.
- `docs/`: the method, the manifest format, the prompts, the lessons with their numbers, the render notes and what the three films cost (about $15 of rented GPU for 72 seconds).

## Honest notes

- The sketch of DELVE and the parts list of RIG were written by Claude before it built from them. Your own sketch or list goes in the same place.
- HOMETOWN ships without map data. Its scripts fetch it from OpenStreetMap, and the credit stays on screen.
- No brand names and no logos are modelled anywhere.
- The films were rendered with Blender 5.2.2 on Windows and on Linux GPU containers. Fonts fall back to what your system has (`kit/fonts.py`).

MIT license. Map data in HOMETOWN (c) OpenStreetMap contributors, ODbL.
