# Lessons

Each rule in SKILL.md is here with the frame that taught it.

## The film

**The first RIG render was thrown away.** 720 frames, 6,295 GPU seconds. `tools/film_check.py` said why:

- 30.4% of all pixels were darker than 16. The black case sat on a dark desk in front of a dark wall.
- Three jumps inside chunks, at frames 73, 145 and 182: the motherboard, the water block and the radiator each appeared at full size in a single frame.
- After the camera left through the fan there was almost a full second of near black.

The second render fixed all three: every part now grows from 15% during the first quarter of its flight, blacks went from 0.011 to between 0.017 and 0.028, a front light was added, and the camera turns toward the monitor on the way out. Dark share: 12.0%.

**A white bar over the entrance.** DELVE closes its ceilings while the table light dims. Every part gets a spark when it lands, an emission of 1.6 for 0.3 s. On a slab landing in a room that is already dark, that spark was a white bar across the frame for 10 frames. The check flagged frame 331 with a jump 2.04 times its neighbours. The spark now fades with the table light, and frames 285 to 343 were rendered again.

**One blank frame.** RIG frame 597 came back as a blur. The camera keys inside the fan carried an explicit focus distance; the next key said "focus on the target", which is stored as -1. The interpolation between them passed through zero. Focus keys are now all of one kind.

**Parts across the lens.** RIG's memory, the radiator and the big rings of the fans first flew in from the camera's side and covered the frame for a few frames each. `--flycheck` lists every part that passes within 22 cm of the lens, with the second. Offsets became short and sideways, and the radiator now enters from the front of the case.

## Light

- **RGB that turned white.** RIG's light bars started at an emission of 7.5 and 40% of one frame was blown. 3.6 was still white. 2.6 kept its colour. In AgX, everything above about 3.5 loses its hue.
- **Blobs in the glass.** The coloured point lights that carry the RGB onto the parts were visible in the glass panel and on the desk. `visible_glossy = False` on every helper light.
- **White rectangles in the river.** HOMETOWN's soft boxes reflected in the resin. Same fix.
- **A city of white noise.** With every window lit and bright, night Manhattan was static. 27 to 40% of the windows, at 1.7 to 3.6.
- **The river that showed its bed.** The riverbed and the top of the slab were at the same height. On the CPU it rendered right, on the GPU the slab came through. They are 0.15 mm apart now.

## Motion

- **A fan as a clean disc.** If the blades move exactly one blade step during the exposure, every pixel of the disc sees the same mix of blade and gap. Angular speed = blade step x fps / shutter: 40 degrees x 30 / 0.5 = 2,400 degrees a second, 400 rpm. Any other speed strobes.
- **Through the fan.** To pass between blades the camera moves along the axis at omega x r x tan(pitch): the speed of a point that stays in the middle of the channel between two blades. At r = 36 mm that is 1.70 m/s of fan time. Slowed to x 0.045 the pass takes a second on screen and the nearest blade stays 5.5 mm away, measured by ray casts.
- **One clock for slow motion.** The fans, the air streaks and the coolant read one warped time tau(t), so they slow down and speed up together and nothing drifts.
- **A camera that went through buildings.** A Catmull-Rom spline overshoots its keys. In HOMETOWN that put the camera inside towers. `CamPath` is a monotone cubic: it never goes past a key. Worst gap after the fix: 2.4 mm at 1:5,000, zero frames inside a building.

## Render time

- **Fire.** Volumetric flames took 25 to 29 s a frame inside DELVE. Three nested emissive shells cut by animated noise look the same at this size: 11 to 14 s.
- **Desk grain.** Fine wood grain under a moving camera gave moire. Coarse grain, no bump.
- **Air streaks near the lens.** A streak 3 cm from the camera is a blob of bokeh the size of the frame. They fade out below 10 cm and are gone at 3.

## Data

- **Overpass says 504** to one big query. Fetch buildings, roads, water and trees as separate layers.
- **Heights.** 94.5% of Manhattan's buildings in the box carry a measured height. The rest are estimated, and the scene keeps the share.
- **The credit stays on screen** for the whole film: Map data (c) OpenStreetMap contributors.

## Machines

- **Blender 5.2 with no display:** the compositor must run on the CPU (`scene.render.compositor_device = "CPU"`), or the bloom pass kills the process.
- **Windows:** a file named `aux.py` cannot exist. Writes vanish, reads hang. The same goes for `con`, `nul`, `prn`, `com1`, `lpt1`.
