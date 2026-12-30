# Development history

1. **Research and specification.** Compared raster, splats and neural approaches; fixed one coordinate frame, sun and layout in `SPEC.md`.
2. **Splat experiment.** Trainer, exporter and WebGPU layer built from scratch; measured on a stand-in doorway.
3. **Physics core.** Door, mug, branches, cloth, body, nine validation tests.
4. **First house.** Problems found by looking: white leaves (temporal history not reset), black rug and art (faces reversed), lap sinking into the sofa (seat 19 cm too high), orange cast (no chromatic adaptation).
5. **First playable page.**
6. **Visual critique 1, about 4/10.** Mottled walls, ornate stools, bare façade, lawn, ink-like palm lines. Led to new joinery, stools, planter, eave, limestone, throw, fused tree limbs, new palm.
7. **Mottled walls.** More samples alone was the wrong fix. Large flat surfaces now get few points with many samples each; a guided filter replaced one that preserved single dark samples.
8. **Physics critique.** Ten faults; see `PHYSICS.md`. Door mass corrected from 95 to 258 kg.
9. **Testing blind spot.** The page test passed while the headless browser had already lost its graphics device. The test now checks for that. What appears on the visible canvas still has to be checked on a real graphics card.
10. **Splats on the real doorway.** Splats win on unseen still views (30.6 against 25.6 dB, property only) but cannot move or be relit, so the engine stays. The comparison found real engine errors: the lawn was two to four times too bright.
11. **Visual critique 2, about 5/10, and an automated blind test: 24 of 24 told apart.** Led to a rebaked scene with grouped planting, denser trees beyond the fence, rounded curtain folds, sharper reflections of the garden, and arms that draw in beside walls.
12. **Twigs detached from their leaves.** Blender reuses freed vertex slots, so wind attributes were scrambled over the wood. They are now matched by position.
13. **Bark looked painted.** The texture was squeezed up to 2.9 times round the trunk, because the repeat count came from the flared base. Repeats now come from each limb's median radius, with the same scale along it. Bark also ignored its own relief in shade; the baked light is now modulated by it.
14. **Hands were mirror images.** The two resting hands now differ in reach, turn and finger spread, and a thumb shows. This first put the right hand 7% inside the trousers; the physics tests caught it.
15. **Wrong room in the glass.** The fixed pane sits just outside the line that chose between the indoor and garden reflection, so from indoors it mirrored the garden's panorama as a brown box. Each face now mirrors the side it is seen from.
16. **Thin legs without shadows.** Floor light was sampled every 3.5 cm and smoothed. A second pass every 1.2 cm, only within 20 cm of anything standing on the floor, keeps the soft streaks. They are faint because the room is lit from one wide window.
17. **Bare ground between blades.** Each lawn tile gained 3,300 short infill blades, drawn only at close range, over darker thatch.
18. **Visual critique 3, about 5.5/10.** Named faults now fixed: a thumb that never reached the door handle, fingers that did not close on the twig, a red band in backlit skin, glare on the roof edge (powder coat had been given the gloss of polished metal) and swirling bark (the source photograph was wrong for an olive; replaced by a fissured one).

19. **Room redressed** (`pipeline/env/sofa.py`, `dress.py`): tailored sofa, everyday objects, planting beds. Offline path-traced stills of it scored 7.4 and 7.8 with a fresh AI reviewer, against 5.6 and 5.2 for the old live frames, so the live drawing was the bigger limit.
20. **Splats in the live room.** 112 path-traced views of the room (`gs/data/roomcams.py`; 104 for training, 8 held back) became 700,000 splats: 40 to 45 dB on the seven unseen interior views, 34 dB on the garden one. In the engine (`capture` in `shaders.js`) every still interior pixel is multiplied by blurred splats / blurred engine, so splats set broad light and colour while the engine keeps fine detail and everything that moves. Moving sunlight, the mug's place, feet and the pressed seat fade out of it, and moving bodies shade it.
21. **Upholstery light.** The per-vertex bake of the sofa was noisy and 1.3 to 1.5 times too dark (3 to 6 times on the throw). `export.py fromsplats()` now reads that light back from the splats.

22. **From page to film.** The owner asked for a rendered 4K video in place of the phone page. `film/make.sh` builds the scene, key pictures, frames and sound; the interactive page stays as it was.
23. **Critic loop.** Each round one new AI reviewer scores the old and new pictures of ten views together, blind, with real photographs mixed in. Scores and faults are in `EVALUATION.md`.
24. **Glass in two passes.** Tracing what is seen through a window and what it mirrors as separate pictures ended the smeared reflections.
25. **What hurt.** Stamped grass tufts, dirt drawn from noise, big leaves near the lens and props in a row all lowered scores. Scans, mended objects and furniture that belongs together raised them.
26. **Olive on a scanned trunk (round 17), tried and dropped.** `photo.olivescan()` (run with `OLIVE=scan`) stands a scanned old tree (Poly Haven `island_tree_01`, CC0) in the garden with its leaves narrowed to an olive's. It looked better to me; five blind AI judges disagreed. They liked the trunk, but the scan's boughs are separate poles laid against the limbs, and even after joining them with collars the view up into the crown scored 3.0 against 6.8 for the grown olive. The grown olive is back, without its cable-like shoots (`photo.whips()`) and with fewer yellow leaves. Lesson: blind judges before long renders, not my own eye.

## Lessons for whoever continues
- Draw tags matter: curved furniture (`V_soft`) is atlas -3, and the renderer must pass that on or the splats skip it.
- After any change to the room's looks, retrain the splats, or they will paint the old look over the new.

- Look at rendered images after every change; numbers passed while pictures were wrong.
- Any interior geometry change needs `prep`, then the interior lightmap. The rebuild is deterministic, so compare positions before discarding baked light.
- Texture-only changes to the tree do not need a new bake if vertex order and positions are unchanged; assert that before patching.
- Keep the thin parts of tree limbs out of the voxel weld.

## Next steps
- Measure on a real GPU, then tune quality modes.
- Fast walking: three measurements still miss.
- Changing time of day (not started): needs several light bakes to blend.
