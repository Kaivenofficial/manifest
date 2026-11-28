# The method

Three builds that have nothing in common, a city, a dungeon and a PC, came out as the same film. This is what they share.

## One list

Before anything is modelled, the thing is written down: every part, the group it belongs to, the second it lands. That list is the manifest. Everything else reads it.

- The counter on screen is the number of landings up to this second.
- The checklist ticks a group when its last part has landed.
- The score plays a grain for every landing.
- The checks grade the film from the list alone, before a frame exists.

If the picture, the counter and the sound each kept their own idea of the film, they would drift. With one list they cannot.

## One clock

`kit/b3.py` has no keyframes on objects. Every moving thing is a function of the second:

- a `Swarm` moves the vertices of one mesh, so 33,974 buildings are one object;
- an `Actors` entry returns a matrix for a second, so a fan, a door or a cabin is one line;
- `Uniforms` hands the second to the materials, so a landing spark, a wave of light and a camera move agree;
- a time warp for slow motion is one function that fans, particles and coolant all read.

Because nothing depends on the previous frame, any frame can be rendered alone, on any machine, in any order. That is what makes probes quick and lets several cards share one film.

## Five acts

| act | HOMETOWN | DELVE | RIG |
|---|---|---|---|
| input | 0 to 1.1 s: a phone with a pin | 0 to 0.87 s: a pencil plan | 0 to 0.85 s: parts.txt on a monitor |
| build | to 12.7 s: streets burn in, rivers fill, 33,974 buildings land | to 8.5 s: 1,863 stones, torches, props, gold | to 10.0 s: case, board, loop, card, cables |
| switch | 13.55 s: a wave from the pin, dusk, windows | 8.55 s: paint, ceilings close, 36 flames | 10.3 s: the power button, light at 0.55 m/s, 10 fans |
| dive | to 21.7 s: over the harbor and up Broadway | to 21.3 s: trap, gate, lava bridge, doors | to 20.35 s: with the air, out between two fan blades |
| proof | 33,974 buildings, 890 km of streets, 60,594 trees | 1,908 stones, 36 torches, 7,546 coins | 35 mm, 27%, 3 in and 4 out |

**The input is the first frame.** The viewer sees what went in before anything happens to it. In all three the build then lands on or next to that same object, in the same shot.

**The build is counted.** A counter that climbs to an odd, exact number is the reason people watch to the end and the reason they believe it.

**The switch is one point.** The pin, the way in, the power button. The light leaves that point as a wave and reaches each part by its distance. Before it, the build is a model. After it, it works.

**The dive follows something that moves.** Traffic up an avenue, the route the sketch drew, the air through the case. A camera that only orbits shows a model; a camera that follows a flow shows a machine.

**The proof is computed.** The last frames print numbers the model produced: a clearance, a headroom, a count. The check refuses a proof line whose number is not in the manifest's facts.

## Why it does not look like a turntable

Other build films stop when the last part lands. Here the last part is the middle of the film:

- HOMETOWN: 3,600 cars drive its streets and the windows light as the wave passes.
- DELVE: a plate drops under the camera and a blade swings across, a portcullis rises on its winch, lava glows under the bridge, doors and chests open.
- RIG: ten fans spin up, coolant fills the loop, and the camera leaves through a spinning fan without touching a blade.

## Measure, then look

Two checks, both on files, neither on taste:

- `tools/manifest_check.py` before rendering: is the film's plan sound?
- `tools/film_check.py` after: did the render do what the plan said?

RIG's first render looked fine in single frames and failed three numbers. It was rendered again. The story is in LESSONS.md.
