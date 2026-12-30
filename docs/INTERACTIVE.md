# The interactive version

The project began as a playable walk through the same house: a physics simulation in C++ compiled to WebAssembly, a custom WebGPU renderer, and lighting path-traced offline. There is no game engine. It is an earlier look of the house than the film, and it scored lower: about 6.5 out of 10 from AI critics.

## Before you run it

Two baked files are larger than GitHub allows, so they aren't in the repository: `web/assets/env.pbin` and `web/assets/light.pbin`. The page doesn't start without them. The steps below make them again. On a 4-core CPU, plan for many hours.

```sh
cd pipeline/env            # with the Python from film/make.sh setup
python fetch_models.py; python textures.py
python house.py; python garden.py; python bake.py prep
python panels.py bake 200; python panels.py bake 500 floor_f
python bake.py lm interior 48; python bake.py lm exterior 40; python bake.py lm lawn 64
python bake.py verts 48; python bake.py refl; python bake.py probes; python bake.py sky; python bake.py distant
g++ -O3 -march=native -pthread -o ../../build/lmfilter lmfilter.cpp
python export.py all
```

These steps were used on the machine where the project was made. They haven't been repeated from a fresh copy.

## Run it

```sh
node tools/pack.mjs        # builds dist/
node tools/serve.mjs       # then open http://localhost:8080 in Chrome, Edge, or Safari 26+
```

`dist/` is a static site: any host that serves plain files over HTTPS will do. WebGPU needs HTTPS or localhost.

| Key | Action | Key | Action |
|---|---|---|---|
| Mouse, WASD, Shift | Look, walk, walk faster | T / H / F | Watch / hands / inspect |
| Space | Sit or stand | C | Eye view or cinema camera |
| E (hold) | Door handle, mug, leaves | P | 60 second cinematic walk, any key takes over |
| Esc | Pause and settings | F1 | Diagnostics |

## Physics

```sh
bash sim/build.sh native   # needs clang++
sim/build/test             # 270 measurements -> sim/test/results.json
```

For the WebAssembly build, install Emscripten and run `bash sim/build.sh wasm`.

## Read more

[Specification](SPEC.md) · [Architecture and rendering](ARCHITECTURE.md) · [Physics](PHYSICS.md) · [Gaussian splatting](gs/README.md) · [History](HISTORY.md)
