# Architecture and rendering

## Shape of the system
- `sim/` C++17 core, 120 Hz fixed step, one authoritative state for body, door, mug, branches, curtains, cushions, wind and watch. Exposed to the page as one struct (`web/sim/layout.json` lists the offsets). It interpolates between the last two steps for drawing.
- `web/engine/` WebGPU renderer (`renderer.js`, `shaders.js`), spatial audio (`audio.js`), simulation binding (`sim.js`).
- `web/main.js` controls, settings, diagnostics, replay, benchmark. `web/film.js` offline film export with its own MP4 writer.
- `pipeline/env/` house, garden, materials, light baking. `pipeline/body/` person, garments, watch.
- `gs/`, `web/gs/` Gaussian splatting trainer (C++), evaluator and WebGPU layer.

Poses, shadows, reflections, collision and sound events all read the same simulation state.

## Frame
1. Two sun shadow maps (near 5.2 m, whole site 19 m) including swaying leaves, the body, door and sheer curtains.
2. Skinning and pose-dependent shape correction in compute.
3. Deferred geometry pass: scene, turf, body. Velocity for reprojection.
4. Mirror pass: the player drawn again behind the glass plane.
5. Lighting: baked sky and bounce light plus sun evaluated live with percentage-closer soft shadows, contact shadows, ambient occlusion, GGX specular, screen-space reflections over parallax-corrected probes, skin and leaf transmission.
6. Forward pass: distant tree cards, curtains, glass, watch crystal.
7. Temporal anti-aliasing, eye adaptation with partial chromatic adaptation, bloom, AgX tone curve. Cinema mode adds thin-lens blur, motion blur, vignette and grain.

## Lighting split
Cycles bakes sky light (direct and bounced) and the **bounced** part of sunlight. Direct sun is never baked, so moving leaves, the door and the player shade every surface exactly once. The large flat surfaces are sampled on a 2.5 to 5 cm grid with 600 samples per point (`panels.py`); everything else uses a lightmap at 48 samples, filtered in world space (`lmfilter.cpp`). Vegetation stores light per vertex. Consequence: opening the door or moving through the room does not change bounce light.

Sun position comes from the NOAA equations: elevation 35.05°, azimuth 265.1°.

## Techniques considered

| Technique | Outcome |
|---|---|
| Physically based raster with path-traced light | **Chosen.** Static house, fixed sun, moving objects need real geometry |
| 3D Gaussian splatting | Implemented and measured, not used in the shipped page. Strong on matte static detail, weak on floor, metal and glass, cannot move or receive new shadows. Scored 30.6 dB against the engine's 25.6 dB on unseen views, but cannot be relit or touched. See `docs/gs` |
| 2DGS, relightable, dynamic Gaussians, NeRF | Reviewed, not implemented |
| Photogrammetry capture | No capture of a real house was available; scanned CC0 materials and plants are used |
| Real-time ray or path tracing | Not implemented: WebGPU has no hardware ray tracing, and software tracing of this scene would not reach the frame target |
| Screen-space global illumination | Not implemented; baked light is cleaner for a static room |
| Portal rendering | Evaluated on paper, rejected (below) |
| Cascaded or virtual shadow maps | Two fixed maps cover a 14 × 18 m site |

**Portals.** The doorway is a natural boundary, but both sides fit in one scene of 2.7 million triangles plus instanced lawn. Separate worlds would need shadows, reflections and depth shared across the opening, which is where seams appear. One world was kept. What survives of the idea: indoor and outdoor probe volumes and reflection probes, selected by which side of the façade a surface is on.

## Quality modes
Performance, Balanced, Ultra and Cinematic change image scale, lawn density and shadow map size. Physics is identical in all four. Except in Cinematic, image scale also drops automatically when frames run slow. No LOD, occlusion culling or streaming beyond split, compressed downloads.
