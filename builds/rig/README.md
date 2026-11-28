# RIG

A parts list becomes a water-cooled PC that builds itself, powers on, and lets the camera ride the air through it.

- Input: `parts.txt`, 8 lines of text, shown on a monitor in the first frame.
- 1,033 parts at real scale: 938 in one swarm mesh (521 of them SMD parts on the board), 10 rotors, 39 screws, 4 thumbscrews, 40 cable strands, the socket lever and the glass.
- The switch: the power button at 10.3 s. Light runs out from it at 0.55 m/s, 10 fans spin up, coolant fills the loop.
- The dive: 12.9 to 20.35 s, along the path of the air. At 19.15 s, with time at x 0.045, the camera passes between two blades of the rear fan, 5.5 mm from the nearest one.
- The proof, all from `parts.facts()`: the card is 310 mm long and clears the reservoir by 35 mm, the build draws 730 W of 1,000 W (27% headroom), 3 fans blow in and 4 blow out.

```
python builds/rig/prep_tex.py                                   # board texture, monitor screens, facts.json
python tools/render_local.py builds/rig --shots "film@2.0,hero@11" --extra "--fps 30 --samples 12 --pct 34 --noblur"
python tools/render_local.py builds/rig --sched --extra "--fps 30"
python builds/rig/manifest.py                                   # render_data/manifest.json and its checks
python builds/rig/score.py                                      # audio/score.wav
python tools/render_local.py builds/rig --frames 0-719 --extra "--fps 30 --samples 128 --gpu"
python tools/compose.py builds/rig --fps 30
```

Scene flags worth knowing: `--camcheck` (nearest surface to the camera for every frame of the dive), `--flycheck` (parts that pass within 22 cm of the lens), `--cam hero|desk|top|trench|gpu` for still cameras, `--noair`.

No brand names and no logos anywhere in the model.
