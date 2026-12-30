<h1 align="center">Presence</h1>

<p align="center"><b>A walk through a house that doesn't exist.</b><br>
Built from code by Claude, judged by blind AI critics, corrected by a person.</p>

![The reading corner: a leather chair, a plant and bookshelves in afternoon light](docs/images/reading-corner.jpg)

<p align="center"><i>This is a 3D rendering. It was not filmed, and it is not AI-generated video.</i></p>

Presence is a 30 second, first-person 4K film of a home on the coast of Western Australia: up from the sofa, out of the door, over the lawn to an olive tree, and back. The house, the garden and the camera work are code. Every picture is path-traced offline with Blender Cycles. No image or video generator is used.

This repository holds everything needed to make the film again: the code, the prompts, the critics' scores, and the things that failed.

| | |
|---|---|
| ![Looking up into the olive, the sun between the leaves](docs/images/walk.gif) | ![The house seen from the garden](docs/images/house.jpg) |

## The idea

A GAN trains one network to make fakes and another to catch them. This project borrows that loop, with agents in place of networks and words in place of gradients:

```mermaid
flowchart LR
    A[Claude changes<br>the scene] --> B[Render the<br>same views]
    B --> C[Mix with real photos,<br>shuffle, hide the names]
    C --> D[A new AI critic scores each<br>and says what looks fake]
    D --> A
    P[A person watches<br>the video] --> A
```

The critic never sees the code and isn't told which pictures are real. It has to say *where* a picture looks fake and *why*. Those reasons become the next round's work.

![One view in versions 1, 4, 6 and 9, scored 2.5, 4.7, 5.9 and 7.3](docs/images/versions.jpg)

| Version | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | Real photos |
|---|---|---|---|---|---|---|---|---|---|---|
| **Score out of 10** | 2.5 | 2.7 | 3.9 | 4.7 | 5.4 | 5.9 | 6.1 | 6.7 | 7.3 | **9.7** |

These are averages of two AI critics who saw all nine versions of this view together, in random order, with real photos mixed in. Scores from different critics can't be compared with each other. No version has fooled a critic, and no study with people has been done. Every round, including the ones that made it worse, is in [docs/EVALUATION.md](docs/EVALUATION.md).

Critics who only see stills miss things. A person watching the video found a lawn that rippled like cloth, leaves that drifted indoors, and a glass door that should have shown whoever was filming.

## Quick start

You need Linux or macOS, Python 3.13, `g++` and `ffmpeg`, 16 GB of memory and 10 GB of disk.

```sh
git clone https://github.com/elcronos/presence.git
cd presence

film/make.sh setup        # Python packages, into .venv
film/make.sh scene        # download CC0 assets, build the house and garden (about 20 minutes)
film/make.sh still 8.7    # one finished picture: the reading corner -> film/out/still_8.7.jpg
film/make.sh film         # the whole film in 4K, with sound -> film/out/film.mp4
```

On a Mac with an Apple chip, use `film/mac.sh setup` and `film/mac.sh film` to render on the graphics cores.

| What | Where it was timed | Time |
|---|---|---|
| One finished picture, 1600 px wide | 4-core CPU | 10 to 15 minutes |
| A tiny test of the whole film, 640 x 360 | 4-core CPU | 52 minutes |
| The whole film in 4K | MacBook Pro, M1 Max, 64 GB | about 8 hours |
| The whole film in 4K | 4-core CPU, lower settings | about 18 hours |

The film can be stopped and started again. Finished pictures are kept. To check that everything works before a long render, make the tiny test first: `W=640 H=360 KEYW=640 SPP=2 film/make.sh film`.

## Use the prompts

Everything here was made by prompting a coding agent. The prompts are in **[prompts/](prompts/)**, in the order they are used:

1. [The brief](prompts/1-brief.md): what to make ([the original, in full](prompts/1-brief-full.md)).
2. [Directions](prompts/2-directions.md): the corrections a person gave along the way.
3. [The blind critic](prompts/3-critic.md): how to get an honest score.
4. [Why do real photos look real?](prompts/4-why-real.md): learning from the pictures that score above 9.
5. [The evolution video](prompts/5-evolution-video.md): how to show the process.

The critic loop works for anything you can put beside a real example. [prompts/README.md](prompts/README.md) explains how to run it on your own project.

## How it works

![The same view as final render, materials, solid shapes and triangles](docs/images/layers.jpg)

1. **Scene.** [pipeline/env](pipeline/env) builds the house, garden, furniture and olive tree from Python and CC0 scans.
2. **Movement.** Sitting and standing come from a physics simulation. The walk, glances and blinks are added on top.
3. **Key pictures.** 92 moments along the walk are path-traced, with depth.
4. **Frames.** [tools/pov.cpp](tools/pov.cpp) rebuilds all 720 video frames from the key pictures, and adds a breeze, motion blur, sun glare, exposure that adapts, blinks and grain.
5. **Sound.** Recorded footsteps, birds and wind, placed by the walk's footfalls.

More detail: [film/README.md](film/README.md).

## What is in here

| Folder | Contents |
|---|---|
| [film/](film) | Scripts that make the film and the evolution video, with their data |
| [prompts/](prompts) | Every prompt, ready to paste |
| [pipeline/](pipeline) | Code that builds the house and garden (`env`) and the person (`body`) |
| [tools/](tools) | Camera path, frame builder, colour finish, sound, critic sets |
| [docs/](docs) | Scores by round, history, architecture, physics |
| [web/](web), [sim/](sim), [gs/](gs) | Where it began: a playable WebGPU version, its physics engine in C++, and a Gaussian splatting trainer. See [docs/INTERACTIVE.md](docs/INTERACTIVE.md) |

## Known faults

It still reads as a render if you look closely: leaves too alike, limbs too smooth, walls too clean, rooms a little too orderly. If you can see something else that gives it away, please [open an issue](https://github.com/elcronos/presence/issues). That is the most useful contribution there is.

## Licence and credits

The code and prompts are under the [MIT licence](LICENSE). Models, textures and scans are CC0, mostly from [Poly Haven](https://polyhaven.com). Some sound recordings are CC BY and need attribution if you reuse them. The full list is in [CREDITS.md](CREDITS.md).
