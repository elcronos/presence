# Gaussian splatting in Project Presence

Status: a working CPU trainer, multi-view generator and WebGPU layer. Measured first on a stand-in doorway, then on **the real house**. There was no GPU, so **no real-GPU frame rate was measured**.

## The real doorway: splats against the engine

120 training and 18 unseen cameras around the sliding door, 512×384, path-traced in Cycles, glass hidden, no wind, no person. The engine was rendered at the same 18 cameras (`gs/eval/engine.mjs`) in linear light, without exposure or tone curve.

| Pixels compared | Splats | Engine |
|---|---|---|
| The property (nearer than 13.5 m), mean PSNR of 18 views | **30.55 dB** | 25.64 dB |
| Whole frame, mean PSNR / SSIM | **29.87 dB / 0.924** | 20.64 dB / 0.787 |

- **Splats copy still pictures better.** They are trained on this path tracer's own output; the engine never sees it.
- **The engine's light is right on average.** Its mean colour error over the property is under 0.02 on a 0 to 1 scale in 16 of 18 views. What remains is aliasing at this small size after 10 frames, leaf-shadow noise and small shifts of thin detail.
- **Splats lose on the things you touch.** They blur the floor's sheen, plank joints and the door frame, and the engine wins the two views dominated by those (012 and 017, by 2.6 and 4.0 dB).
- **Whole-frame engine scores are pulled down by backdrop trees**, which were thinner in the engine. They have since been rebuilt.
- **Not an exact match of scenes:** the reference has an earlier position of two sofa cushions and earlier tree bark.
- **Cost:** 498,971 splats, 12.3 MB, 34 minutes of training on two threads.

Decision: the engine stays the main path, because a splat scene cannot move, take new shadows or reflect. Images: `env_*.jpg` (splats) and `engine_*.jpg`; each shows reference, result, and error ×4. The comparison also exposed real engine faults: a lawn 2 to 4 times too bright, grey shrubs, vanishing fine foliage and thin backdrop trees.

## Recommendation

Use splats only for the static, matte, fine-structured background seen through the opening: fence, distant planting, lawn beyond reach. Keep everything else as ordinary geometry.

| Use splats for | Do not use splats for |
|---|---|
| Fence, far hedge and planting, far lawn, distant context | Wood floor, glass, aluminium frame, sill, mug, watch: moving highlights and reflections are lost |
| Static clutter never closer than about 1.5 m | The olive tree and its shadows: leaves move, splats and their baked shadows do not |
| | The body, door, sofa and anything touched, moved, or inspected closely |

- **Baked light.** Splat colour is final radiance: sun, sky, shadow and bounce included. Never light it again, add ambient, or apply the shadow map as if it were albedo; that is double lighting. Exclude it from the lighting pass and composite its linear HDR directly.
- **Moving leaf shadows.** A capture with the tree in it freezes the tree's shadows into the ground. Any surface that receives leaf shadows (terrace, near lawn, interior floor) should be a mesh. If a splatted surface must receive a new shadow, darken only its direct-sun share, using a separately baked sun-visibility or direct/indirect ratio. The PlayCanvas route is a screen-space multiplier from a lit proxy mesh, whose accuracy depends on that proxy's silhouette [9]. Neither is implemented here.
- **Collisions.** Splats have no surface. Physics must use the simulation's own geometry, never the splats.
- **Reflections.** Splats will not appear in ray-traced or probe reflections unless baked into probes, as GBake does [10]. Glass and floor reflections of the garden need a mesh or probe version anyway, which weakens the case for splats in this house.
- **Is it worth it?** The source is a Blender scene that already has meshes and materials, so splats are an optional way to buy offline lighting for distant detail, not a foundation. If the mesh garden meets its frame budget, leave the layer off.

## Measured results (stand-in scene)

Data: 117 training and 18 held-out views, 512x384, Cycles CPU, 32 spp training and 128 spp held-out, both OpenImageDenoise-denoised, so "ground truth" is a denoised render. Three of 120 requested cameras were rejected for being too close to geometry. Generation took 3378 s.
Metric: PSNR/SSIM on display images `sRGB(1 - exp(-1.2 x))`, over black sky. Black sky is easy and flatters views that contain it.

| Held-out cameras (3 each) | PSNR, float model | PSNR, compressed | SSIM, compressed |
|---|---|---|---|
| Seated | 33.61 | 33.15 | 0.9744 |
| Standing | 32.19 | 31.90 | 0.9611 |
| Lateral | 30.41 | 30.20 | 0.9638 |
| Close-up | 27.66 | 27.27 | 0.9022 |
| Unusual angle | 29.56 | 29.47 | 0.9287 |
| Through doorway | 31.21 | 31.00 | 0.9595 |
| **Mean of 18** | **30.77** | **30.50** | **0.9483** |

Training views score 35.51 dB with the compressed model, so about 5 dB is lost in generalising to new viewpoints. Individual held-out views range from 22.77 to 38.09 dB.

Error by surface, same views and compressed model (`gs/eval/regions.py`). This table is the evidence behind the recommendation:

| Surface | PSNR |
|---|---|
| Plaster walls and ceiling | 41.71 |
| Fence | 39.90 |
| Limestone terrace | 33.26 |
| Grass and soil | 31.28 |
| Glossy wood floor | 25.76 |
| Metal frame and sill | 24.49 |
| Plant and pot | 24.47 |

| Cost | Value |
|---|---|
| Training | 8000 iterations, 1679 s, 2 threads; held-out PSNR was already 30.77 at 6000 |
| Splats | 400 000 trained (the cap), 398 833 exported |
| Peak trainer memory | 1625 MB |
| File | 9.87 MB, 24.7 bytes/splat (60.6 MB as raw floats). A 16 384-entry SH codebook gives 10.46 MB and 30.59 dB |
| CPU rasteriser | 70 to 100 ms per 512x384 view, 2 threads |

**Depth supervision ablation** (one seed, 3000 iterations each): held-out PSNR is 29.57 dB with the depth loss and 29.54 dB without, which is no meaningful difference. Per-view median depth error, averaged over views, falls from 1.22 % to 0.80 %. Both runs start from depth-unprojected points, so this measures the loss term only. It is worth keeping for occlusion, not for image quality.

### Gradient check
Analytic against central differences, double precision, through the complete loss (`gradcheck.txt`):

| Parameter | Relative L2 error |
|---|---|
| Position | 1.8e-8 |
| Log-scale | 5.9e-8 |
| Quaternion | 3.5e-8 |
| Opacity | 1.3e-7 |
| SH degree 0 / 1 / 2 | 8.6e-8 / 8.2e-8 / 9.1e-8 |

### WebGPU against the CPU rasteriser
Chromium with SwiftShader, same compressed splats, 18 held-out cameras (`web_vs_cpu.json`):
- PSNR between the two: mean 75.8 dB, minimum 68.3, maximum 79.9. The largest single-channel display difference is 0.086, at isolated pixels.
- Every sort was ascending and a full permutation. A separate synthetic test of 1 000 000 splats (730 025 visible) also sorted correctly.
- Occlusion, using an ordinary wall at 0.3, 2 and 3 m: all tested pixels behind the wall were hidden and all tested pixels in front were kept. Pixels within 10 % of the wall's depth were not tested.
- Merged hardware depth matches expected depth to 7e-8 relative.
- SwiftShader took 1.3 to 22 s per frame. That says nothing about a GPU.

## What the images show

Each `standin_*.jpg` is ground truth, splats, then absolute error x4.

- **Lost and false highlights: the main failure.** The broad sun sheen on the floor disappears (`closeup_009`, `standing_005`). In its place are fixed white smears that belong to other viewpoints (`unusual_013`, `lateral_007`). Degree-2 SH cannot hold a sharp moving reflection.
- **Close-up blur.** Leaf edges are ragged and leaf faces mottled (`closeup_010`). Grass keeps its layout but loses thin blades and shadow contrast (`closeup_011`). Plank joints turn soft and broken.
- **Floaters and haze.** A faint brown dome hangs in the sky in `unusual_012`, probably a splat near the camera. A soft diagonal streak crosses the floor in `unusual_013`. A pale smudge sits on the shaded floor in `doorway_016`.
- **Smeared metal.** The sill looks like brushed scratches in nearly every view.
- **Holes.** At most 0.7 % of pixels in any view. At the far left of `doorway_017` the exterior is ragged where few training cameras looked.
- **Good.** Plaster, the shadow boundary on the floor, fence and terrace are hard to tell from Cycles at this resolution. `doorway_015`, looking outside, reaches 38.1 dB.

## What is implemented

- `gs/data/gen.py`: `--blend FILE` or `--scene MODULE`, plus a camera list. Writes linear RGB, alpha, planar depth and normals, resumably. The `.blend` route was tested on a saved copy of the stand-in. `check.py` verifies calibration by reprojecting depth between views; `cams.py env` makes a first camera list in SPEC coordinates, not yet tried on the real scene.
- `gs/train/core.hpp`: anisotropic Gaussians with degree-2 SH, exact ellipsoid/frustum culling, perspective-Jacobian EWA projection, 0.1 px² Mip filter, 16x16 tiles, front-to-back compositing and hand-written gradients.
- `gs/train/splat.cpp`: normal-aligned initialisation from depth, Adam, L1 + D-SSIM on a log tone curve, depth and alpha losses, clone/split with a splat cap, pruning, checkpoints, export. Opacity reset exists (`--reset N`) but was off for these results.
- `web/gs/splat.js`: compute decode and projection, 6-pass 4-bit GPU radix sort, premultiplied quads, depth test, expected depth. One million splats per layer at most.

Culling mattered: without the ellipsoid/frustum test, splats beside the camera were smeared over the whole screen and training failed.

### Browser use

```js
import { SplatLayer } from './gs/splat.js';
const layer = new SplatLayer(device, { colorFormat: 'rgba16float', depthFormat: 'depth32float', reverseZ: true });
await layer.load('gs/samples/standin.pbin');
// after opaque geometry; depthView is read only
layer.encode(encoder, { view, proj, viewport: [w, h], colorView, depthView });
layer.encodeDepthMerge(encoder, { depthView });   // optional: put splat depth in the depth buffer
layer.expectedDepthView;                          // r32float metres, 0 where coverage < 0.5
```

Draw order: opaque geometry, splats, then transparent glass. Encode a layer once per queue submission, because its camera uniforms are written through the queue.

### Reproduce

```sh
PY=.venv/bin/python; B=build/gs
$PY gs/data/cams.py standin $B/standin_cams.json 120
$PY gs/data/gen.py --scene standin --cams $B/standin_cams.json --out $B/standin --spp 32 --test-spp 128
make -C gs/train && $B/bin/gradcheck
$B/bin/splat train --data $B/standin --out $B/main --iters 8000 --init 180000 --max 400000
$B/bin/splat export --model $B/main/model.gs --out $B/main/standin.pbin --decoded $B/main/dec.gs
$B/bin/splat render --model $B/main/dec.gs --data $B/standin --out $B/main/preddec
$PY gs/eval/evaluate.py --data $B/standin --pred $B/main/preddec --out docs/gs --prefix standin
node web/gs/test/run.mjs --pbin $B/main/standin.pbin --cams $B/standin/cams.json --ref $B/main/preddec --out $B/main/web
# real scene: gen.py --blend build/env.blend with a list from `cams.py env`
```

## Not implemented

- Relighting, dynamic splats, shadows onto splats, ray tracing, LOD or streaming.
- 2DGS primitives and the Mip-Splatting 3D smoothing filter, which targets close-up artefacts.
- Exact per-pixel sorting. Splats are sorted by centre, so popping is possible.
- Per-pixel depth inside a splat. Each splat has one depth, so large splats at grazing angles give poor depth (median error 3.5 % in `closeup_009` and 4.1 % in `unusual_012`, against 0.2 to 1.5 % elsewhere) and can cut hard against meshes.
- Deterministic order for equal depth keys. It changed isolated pixels by up to 0.015 in linear radiance between two identical frames.

## Research notes

- **3DGS** [1]: SfM initialisation, L1 + 0.2 D-SSIM, densification above a 0.0002 positional gradient, periodic opacity reset. The authors report artefacts in poorly observed regions, elongated or splotchy Gaussians, and popping. We replace SfM with exact depth.
- **2DGS** [2]: flat discs with ray-splat intersection, giving consistent depth and normals. On DTU it trades PSNR (34.52 against 35.76 for 3DGS) for geometry. It is the natural next step if splat depth has to drive SSAO or shadows.
- **Geometry-aware** [3]: DN-Splatter adds depth and normal supervision; its VR Room ablation goes from 26.6 to 27.1 dB with depth.
- **Mip-Splatting** [4]: a 3D filter tied to training sampling rate for zoom-in, and a screen-space filter for zoom-out. We use only the second.
- **Relightable** [5]: per-Gaussian normals, BRDF and incident light, with ray-traced visibility. Static objects only, and slow in large scenes. The dynamic GI work [6] relights Gaussians and meshes together at about 43 fps for 1.57 M Gaussians on an RTX 3090, but needs well-formed geometry and excludes transmissive materials.
- **Compression**: SPZ packs positions in 24 bits and SH in at most 8 bits per coefficient, roughly 10x smaller than PLY [7]. SOG uses 16-bit positions and an SH palette, about 15 to 20x smaller [8]. Ours uses 256-splat chunks and an SH palette in the project's `.pbin`; it has no entropy coding.
- **Hybrid compositing**: Visionary draws meshes first, then depth-tests splats without writing depth [11]; we do the same. ComGS estimates light at an insertion point precisely because splat scenes have light and shadow baked in [12].
- **Browser cost**: WebSplatter reports 31.5 ms for 1.03 M splats on a MacBook Air M4 and 20.9 ms for 0.34 M on an MX350 [13]. Those are its figures on its scenes, but they suggest a full-screen splat layer is not free on integrated GPUs.

### Sources
1. Kerbl et al., 3D Gaussian Splatting: https://ar5iv.labs.arxiv.org/html/2308.04079
2. Huang et al., 2D Gaussian Splatting: https://arxiv.org/html/2403.17888v1
3. DN-Splatter: https://arxiv.org/html/2403.17822v3
4. Mip-Splatting: https://ar5iv.labs.arxiv.org/html/2311.16493
5. Relightable 3D Gaussian: https://ar5iv.labs.arxiv.org/html/2311.16043
6. Real-time Global Illumination for Dynamic 3D Gaussian Scenes: https://arxiv.org/html/2503.17897v1
7. SPZ: https://raw.githubusercontent.com/nianticlabs/spz/main/README.md
8. SOG: https://developer.playcanvas.com/user-manual/gaussian-splatting/formats/sog/
9. PlayCanvas splat relighting: https://developer.playcanvas.com/user-manual/gaussian-splatting/building/relighting/
10. GBake: https://arxiv.org/html/2507.02257v1
11. Visionary: https://arxiv.org/pdf/2512.08478v1
12. ComGS: https://arxiv.org/html/2510.07729v1
13. WebSplatter: https://arxiv.org/html/2602.03207v1

Papers were read as extracted web text rather than in full PDF.
