# DELVE

A pencil plan on squared paper becomes a dungeon miniature, then the camera walks it from the way in to the vault.

- Input: `render_data/sketch.png`, drawn by `sketch.py` from `render_data/layout.py` (28 x 26 squares, 244 of them floor). To build from your own sketch, read it into `layout.py` and run `sketch.py` again, or put your photo in its place.
- 2,292 parts, 1,908 of them stones (the counter counts stones), 36 flames, 7,546 coins. 1 square is 15 mm of model and 5 ft of dungeon.
- The switch: 8.55 s. Paint runs down the route, the ceilings close room by room, the table light dims, the torches catch.
- The dive: 11.2 to 21.3 s. A pressure plate drops and a blade swings (13.3 s), spikes (14.0 s), a portcullis rises on its winch (15.7 s), a bridge over lava, doors (18.8 s), three chests.
- The proof: the vault, with the counters full.

```
python builds/delve/sketch.py
python tools/render_local.py builds/delve --shots "film@2.0,film@14" --extra "--fps 30 --samples 12 --pct 34 --noblur"
python tools/render_local.py builds/delve --sched --extra "--fps 30"
python builds/delve/manifest.py
python builds/delve/score.py
python tools/render_local.py builds/delve --frames 0-719 --extra "--fps 30 --samples 96 --gpu"
python tools/compose.py builds/delve --fps 30
```

Fire is three nested emissive shells cut by noise, not a volume: 11 to 14 s a frame inside instead of 25 to 29. `--camcheck` casts rays from the camera along the walk.
