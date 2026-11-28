# Prompts

Every prompt from the article, in order. Swap what is in [brackets].

## Start a build

```
/manifest build [Manhattan, from the Battery to 66th Street] from [a pin on W 62nd St]. Map data: OpenStreetMap.
```

```
/manifest build [a dungeon miniature I can walk through] from [this sketch]. If I attach nothing, draw the sketch first, a pencil plan on squared paper, and show it to me.
```

```
/manifest build [a water-cooled PC] from [this parts list]. No brand names, no logos.
```

## The plan

```
Before any geometry, write plan.json and show it to me:
1. What the counter counts, and how many there will be.
2. The five acts with their seconds: input, build, switch, dive, proof. [24] seconds in all.
3. The groups of parts and the window each one lands in.
4. Where the switch starts and what runs after it.
5. What the camera follows on the dive.
6. Which numbers the last frames show, and how each one is computed.
Then stop and wait for my yes.
```

## Read the input into numbers

```
Read the input into numbers before you model anything.
A map: fetch the box layer by layer (buildings and their parts, roads, water, parks, trees). Count what came back and tell me the share of buildings with a measured height.
A sketch: find the grid. Every square is floor or it is not. List the rooms, the doors, the labels and the route from the way in to the last room.
A list: one line per part. Give every line its real size in millimetres and its power in watts. Tell me what does not fit before you build it.
```

## The parts

```
Model every part in Python with numpy, in real units. No downloaded models.
Every add() is one part that will fly in: give it its group, its landing second inside that group's window, and the side it flies in from.
Parts that never move again go into one mesh. Whatever turns, swings, opens or flows after the switch stays its own object.
```

## The build

```
Fly the parts in on the plan's clock.
- big parts start at 15% of their size and are full size after the first quarter of the flight
- nothing flies in from the camera's side: list every part that passes within 22 cm of the lens and move it
- each part gets a short spark when it lands, and the spark fades with the lights
Write the manifest, run the check, and do not render a frame until it passes.
```

## The switch

```
The switch is one moment at one point: [the power button]. A wave runs out from it at [0.55 m/s], so the light reaches each part by its distance.
Then everything that can work, works: [10 fans spin up, coolant fills the loop, the air shows as streaks, cold in and hot out].
Dim the room when it happens.
```

## The dive

```
Take the camera inside along [the path the air takes]. It follows something that moves, and something new starts every 3 seconds at most: [a caption for each part it passes].
Cast rays from the camera at every frame of the dive, print the nearest surface, and keep it at zero frames inside anything.
Use a camera path that cannot overshoot its keys.
```

## The proof

```
End on numbers the model computed: [GPU clearance, PSU headroom, fans in and out].
Compute them in the parts file, write them into the manifest as facts and draw the last frames from there. A number that is not in facts does not go on screen.
```

## The score

```
Score it from the manifest: a sound for every landing, pitched by its group; a sweep that rises into the switch; the hum of what runs after it; wind on the dive; three notes on the proof. No samples, no generated music. Master to -14 LUFS and measure it.
```

## Check the film

```
/manifest check [rig]. Grade the mp4 itself: the frame count, duplicate frames, jumps at the seams between render chunks and inside them, the share of pixels darker than 16, the share blown out, the loudness. For every jump, pull the frames around it and tell me what appears.
```

## The smallest build

```
/manifest build [a Ferris wheel] from [one line: ferris wheel, 12 cabins, 9 m radius]. Start from the starter. 12 seconds.
```
