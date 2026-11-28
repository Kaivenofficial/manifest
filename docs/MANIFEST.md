# The manifest

`render_data/manifest.json` says what a build is: its acts, its parts, its moments and its numbers. The scene writes it, and the HUD, the score and the checks read it. `render_data/plan.json` is the same thing before the build exists: a promise to hold the build to.

## Fields

| field | what it holds |
|---|---|
| `name`, `title` | `"RIG"`, `"a parts list into a PC that builds itself"` |
| `input` | `kind` (the HUD prints `ONE <KIND>`) and `detail` (one sentence) |
| `unit` | what the counter counts: `buildings`, `stones`, `parts` |
| `scale` | `"1:5,000"`, `"1 square = 15 mm"`, `"1:1"` |
| `film` | `fps`, `frames`, `seconds` |
| `acts` | exactly five, in order: `input`, `build`, `switch`, `dive`, `proof`, each with `t0`, `t1` and `what` |
| `groups` | rows of the checklist: `key`, `label`, `count`, and the first and last landing second `t0`, `t1` |
| `parts` | how many parts the counter reaches |
| `lands` | one landing second per counted part, sorted. The counter at second t is the number of entries up to t |
| `switch` | `t`, `at` (the point the wave starts from) and `what` |
| `works` | what runs after the switch, one `what` each |
| `events` | every moment a viewer can notice: `t`, `what`, and optionally `say` (a caption the default HUD shows) |
| `facts` | every number the model computed |
| `proof` | the lines of the last act. Every number in them must be in `facts` |
| `credit` | optional, shown for the whole film (map data needs it) |
| `verdict` | optional, the big word of the proof (`IT FITS`) |

A plan holds `name`, `title`, `input`, `unit`, `scale`, `film`, `acts`, the groups with planned windows (and a `count` where you know it), and whatever the parts need to know (`spec` in the starter).

## Writing one

```python
import manifest as MF
m = MF.make(name, title, input, unit, scale, fps, frames, acts, groups, lands,
            switch=dict(t=10.3, at="the power button", what="..."),
            works=[dict(what="10 fans")], events=[dict(t=4.8, what="the CPU drops into the socket")],
            facts=facts, proof=["GPU clearance 35 mm"])
MF.write("render_data/manifest.json", m)
```

`starter/render_data/scene.py` does this under `--write-manifest`. The three big builds were filmed before the format existed, so each has a `manifest.py` that exports it from the scene's own schedule.

## The checks

`python tools/manifest_check.py <build>` prints the measured numbers and one line per check. The thresholds are `RULES` in `kit/manifest.py`.

| check | threshold | why |
|---|---|---|
| five acts in order, covering the film, no hole between them | gap up to 0.6 s | a film that skips the switch or the dive is a turntable |
| the input holds the opening, then gives way | at most 1.5 s | the input is the hook, and a hook that sits still is a title card |
| something starts right after the input | within 0.6 s | the first second decides whether the viewer stays |
| one count everywhere | parts = landings = sum of groups | a counter that ends on a different number than the footer is the first thing a viewer checks |
| the parts land in the build act | at least 95% | parts that keep arriving after the switch blur the one moment the film is built around |
| the counter never stalls in the build | no pause over 1.0 s | a frozen counter reads as a broken video |
| something new all the way through | no stretch over 3.0 s | the films that hold attention change something every 2 to 3 seconds |
| the switch is inside its act | | |
| the build is there before the switch | at least 90% landed | switching on half a build wastes the reveal |
| something runs after the switch | at least one entry in `works` | this is the difference between a build and a model |
| every number in the proof is a fact of the model | exact match | a HUD once showed 38 Hz for a wing that beat 13 times a second: 38 was the stroke angle |
| with a plan: the acts sit where it put them | within 0.25 s | |
| with a plan: every group lands in its window | within 0.15 s | the windows are what the music and the camera were planned around |

## The four manifests

| build | parts | busiest second | longest pause in the build | longest stretch with nothing new before the proof | checks |
|---|---|---|---|---|---|
| HOMETOWN | 33,974 buildings | 9,836 | 0.84 s | 5.45 s | 13 of 14 |
| DELVE | 1,908 stones | 546 | 0.60 s | 1.57 s | 14 of 14 |
| RIG | 1,033 parts | 685 | 0.71 s | 2.20 s | 14 of 14 |
| WHEEL | 538 parts | 304 | 0.12 s | 1.55 s | 16 of 16 |

![The shape of the three films](img/shape.png)

HOMETOWN's failure is real. From 16.25 s the camera flies up Broadway for 5.45 seconds and nothing new starts. DELVE and RIG put a trap, a gate or a caption into every stretch of their dives.
