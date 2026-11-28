# HOMETOWN

A pin on a map becomes the city around it at 1:5,000, then the camera flies up its main street at night.

The film: Manhattan from the Battery to 66th Street, a slab of 6.3 x 9.0 km. 33,974 buildings (94.5% with a measured height) in 45,645 parts, 890 km of streets, 60,594 trees, 3,600 cars. Map data (c) OpenStreetMap contributors, ODbL. The credit is on screen for the whole film and must stay there.

No map data ships with the skill. The pipeline fetches it:

```
pip install requests scipy opencv-python scikit-image
python builds/hometown/fetch_osm.py                  # OpenStreetMap layers into osm/
python builds/hometown/prep_a.py                     # outlines, heights, streets, water, ground textures
blender -b --factory-startup --python-exit-code 1 -P builds/hometown/prep_b.py    # the city mesh, city.npz
python builds/hometown/prep_c.py                     # the flight line and the roof heights along it
python builds/hometown/prep_phone.py                 # the map on the phone
python tools/render_local.py builds/hometown --sched --extra "--fps 30"
python builds/hometown/manifest.py
python builds/hometown/score.py
python tools/render_local.py builds/hometown --frames 0-719 --extra "--fps 30 --samples 128 --gpu"
python tools/compose.py builds/hometown --fps 30
```

For another city, change the centre, the rotation and the pin at the top of `fetch_osm.py` and `prep_a.py`, and the main street the flight follows in `prep_a.py`. Pick a place whose buildings carry heights in OpenStreetMap, and print the share.

- The switch: 13.55 s, a wave from the pin. Wood becomes a living miniature, dusk falls, the windows light.
- The dive: over the harbor, then 1,420 m up Broadway in 5.45 s. `--camcheck` reports the nearest building for every frame: worst 2.4 mm at model scale, zero frames inside one.
- It fails one manifest check: those 5.45 s have nothing new in them. A caption for each cross street would fix it.

`render_data/sched.json` and `meta_a.json` are the schedule and the counts of the filmed version, so `manifest.py`, the manifest check and the card work without fetching anything.
