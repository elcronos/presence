# The film

A 30 second first-person walk: up from the sofa, a stop at the reading corner, out of the door, over the lawn to the olive tree, and back. Every picture is path-traced offline with Blender Cycles from code in this repository.

## Make it

You need Linux or macOS, Python 3.13, `g++`, `ffmpeg`, 16 GB of memory (24 GB is safer for 4K) and 10 GB of disk.

```sh
film/make.sh setup       # Python packages
film/make.sh scene       # download CC0 assets, build the house and garden
film/make.sh still 12.5  # one finished picture at second 12.5
film/make.sh film        # the whole film, 3840 x 2160, with sound
```

**Apple chip:** `film/mac.sh setup`, `film/make.sh scene`, `film/mac.sh test`, then `film/mac.sh film`. It renders with Metal and has been used on an M1 Max.

**Other graphics cards:** set `GPU=OPTIX`, `CUDA` or `HIP`. This follows Blender's documentation and hasn't been tested here.

### Settings

| Setting | Default | Meaning |
|---|---|---|
| `W`, `H` | 3840, 2160 | Size of the video |
| `KEYW` | 4096 | Width of the key pictures. This decides how long it takes |
| `SPP` | 48 | Samples per pixel of the key pictures |
| `SECONDS_` | 30 | Length |
| `VIEW` | `tour` | The walk: `tour`, or the earlier `garden` and `indoors` |

Tiny test of every step (52 minutes on a 4-core CPU): `W=640 H=360 KEYW=640 SPP=2 film/make.sh film`. Better looking and slower: `W=1280 H=720 KEYW=1280 SPP=16`.

## How it is made

1. **Scene** (`pipeline/env`): `house.py`, `garden.py` and `dress.py` build everything from code and CC0 scans. `photo.py` adds what makes it read as a photograph: wear, clutter, planting, neighbours, weathering, and the olive's bark and leaves.
2. **Movement** (`tools`): sitting and standing come from the physics simulation in `sim`. `gardenroute.py` adds the walk. `povgaze.py` adds steps, sway, glances and blinks. The finished views are in `film/data`.
3. **Key pictures** (`pipeline/env/pov.py`): 92 places along the walk are path-traced with depth, and 29 more show what stands behind the tree and the furniture. Window glass is traced as two pictures, what is seen through it and what it mirrors, and added.
4. **Frames** (`tools/pov.cpp`): each video frame is rebuilt from the nearest key pictures by depth. This step adds motion blur, a breeze in the leaves, the sun and its glare, exposure that adapts, glow, eyelids and grain.
5. **Sound** (`tools/soundmix.py`): recordings, placed by the walk's footfalls. Credits are in [docs/SOUND.md](../docs/SOUND.md).

## Change it

- **The route:** edit `path` in `tools/tourplan.json`, then run `gardenroute.py` and `povgaze.py`.
- **The exposure over time:** edit `ev` in the same file.
- **The garden:** after a change, `film/reuse.sh 9.85` keeps the finished indoor pictures.
- **The evolution video:** `film/story/cut.py` with `film/story/story-final.json`. `tools/layers.py` draws the slider's pictures.
