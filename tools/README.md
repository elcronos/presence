# Tools

`film/make.sh` calls what it needs. This list is for changing things.

**The walk**

| File | What it does |
|---|---|
| `walk.mjs` | Records sitting, standing up and walking from the physics simulation |
| `gardenroute.py` | Adds the route through the garden |
| `povgaze.py` | Turns the route into a person's view: steps, sway, glances, blinks |
| `tourplan.json`, `gardenplan.json`, `walkplan.json` | Route, gaze and exposure of the three walks |

**Pictures and frames**

| File | What it does |
|---|---|
| `povposes.py` | Chooses the moments of the key pictures and writes the camera poses |
| `pov.cpp` | Rebuilds every video frame from the key pictures |
| `covercheck.py` | Checks that every part of every frame is seen by a key picture |
| `preview.py` | One finished picture from the walk |
| `eye.py` | Camera finish for stills. It must match the finish in `pov.cpp` |
| `camera.py` | Halo, vignette and grain for stills |
| `layers.py` | Materials, solid shapes and triangles for the slider |
| `soundmix.py` | The film's sound |

**The critic loop**

| File | What it does |
|---|---|
| `critic_set.py` | Mixes old, new and real pictures under neutral names, and keeps the key elsewhere |
| `panorama_views.py`, `photoref.py` | Cut real reference views from CC0 panoramas |

**The interactive page** (see [docs/INTERACTIVE.md](../docs/INTERACTIVE.md)): `pack.mjs` builds it, `serve.mjs` serves it, and `browser.mjs`, `checkpoints.mjs`, `cine.mjs`, `clips.mjs`, `close.mjs`, `filmtest.mjs`, `play.mjs`, `views.mjs` and `wgsl.mjs` test it in a headless browser.
