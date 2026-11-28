# WHEEL, the starter

The smallest complete build. One line of text, `ferris wheel, 12 cabins, 9 m radius`, becomes a Ferris wheel of 538 parts at 1:100. Dusk falls, 294 bulbs light from the hub out, the wheel turns once in 12 seconds and the camera rides one cabin over the top at 21.6 m.

Copy this folder to start your own build. Everything the big builds do is here in its simplest form.

| file | what it is |
|---|---|
| `render_data/plan.json` | the promise: the five acts with their seconds, the groups and their landing windows, the spec |
| `render_data/parts.py` | the parts in numpy. Every `add()` is one flying part with its group and its landing second |
| `render_data/scene.py` | the scene: one clock, two swarms, 12 cabins as actors, the switch, the camera, the manifest |
| `render_data/manifest.json` | written by the scene with `--write-manifest`; the HUD, the score and the checks read it |
| `hud.py` | the default HUD from `kit/hud.py`, unchanged |
| `score.py` | the default score from `kit/autoscore.py`, unchanged |

```
python tools/render_local.py starter --manifest
python tools/manifest_check.py starter
python tools/manifest_card.py starter --out starter/checks/card.png
python tools/render_local.py starter --shots "film@0.4,film@3.6,film@7.0,film@9.4,film@11.6" --extra "--samples 12 --pct 34 --noblur"
python tools/sheet.py starter/checks/shots starter/checks/shots.jpg 5 480
python starter/score.py
python tools/render_local.py starter --frames 0-359 --extra "--samples 64"
python tools/compose.py starter
python tools/film_check.py starter/out/starter.mp4 --sheet starter/checks/film.jpg
```

What to look at when you change it:

- `theta(t)` in the scene is the only place the wheel's motion is defined. The bulbs, the cabins and the camera all call it, so they cannot disagree.
- The cabins hang upright because each one is an actor whose matrix is rebuilt from the second. The wheel itself is one swarm object that rotates.
- The low cross ties sit where they do because anything higher would cross the ring the cabins sweep. Check clearances with numbers before you render.
- The landing spark is multiplied by `Flash`, which goes out before dusk. Without it, a late part flashes white in the dark.
- The ride uses f/22. At 1:100 anything wider leaves the cabin sharp and the wheel a blur.
