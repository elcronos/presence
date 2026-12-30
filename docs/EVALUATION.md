# Evaluation

Everything here is **automated criticism by independent AI reviewers** who saw only images and had not worked on the project. **No human evaluation has been done**, so no claim is made that any person was fooled. All images come from the interactive engine, rendered off screen on a machine without a graphics card.

## Scores by round (out of 10)

| Category | Weight | Round 1 | Round 2 | Round 3 |
|---|---|---|---|---|
| Lighting and global illumination | 18% | 4 | 6 | 6 |
| Materials and surfaces | 14% | 4 | 5.5 | 5.5 |
| Geometry and detail | 10% | 4 | 5 | 5 |
| Human anatomy and hands | 12% | 4 | 5 | 5 |
| Vegetation | 8% | 4 | 5.5 | 6 |
| Camera and optics | 8% | 4 | 5 | 5 |
| Overall believability | 7% | 4 | 5 | 5.5 |
| Movement, temporal stability, interaction | 23% | not scored | not scored | not scored |

The target was 9.5. It has not been reached. Movement cannot be judged from stills, so those rows stay empty until recordings are reviewed.

## Blind test, round 2
Twelve photographs (crops of CC0 Poly Haven panoramas) and twelve engine frames, shuffled, same size and compression. One AI reviewer identified **all 24 correctly**; its confidence on engine frames was 87% to 98%, lowest for the olive canopy and the wristwatch. It noted that recognising the same house in several frames helped it. Answers and key: `blind_round2.json`.

Ranked giveaways: cloth that does not behave like cloth; repeated, evenly spaced shrubs; weak contact between objects and ground; surfaces that are too clean; stretched or soft textures close up.

## Against a path tracer
Same cameras, same scene, linear light: see `gs/README.md`. Average colour error on the property is under 0.02 (0 to 1 scale) in 16 of 18 views; mean PSNR 25.6 dB. This is the most objective check here, and found faults no critic named precisely: a lawn 2 to 4 times too bright, and foliage vanishing with distance.

## What each round changed
| Finding | Action |
|---|---|
| R1 mottled walls | New light sampling for large flat surfaces |
| R1 ornate stools, bare façade, sack-like cushions | Remodelled |
| Path tracer: pale lawn, grey shrubs, thin backdrop | Blade self-shadowing, correct leaf undersides, coverage-preserving foliage, tree clusters |
| R2 broken twig and floating sprigs | Real cause: twigs carried the wrong wind data across the whole tree. Fixed |
| R2 zigzag curtain | Fold shape had the wrong sign. Fixed |
| R2 cloned shrubs, broken ceiling lights, floating pot soil, flat close leaves, blurred glass reflection, no close-focus blur | Remodelled or corrected |
| R3 thumb off the handle, open hand at the branch | Thumb given its own reach; fingers close on the twig |
| R3 swirling bark, roof-edge glare, red skin band | New bark source, satin metal, weaker scattering |

## Rounds 4 to 6 (2026-12-26, splats in the live room)
Three separate AI reviewers, none shown the source, scored the same ten live viewpoints (960 x 540) with the same instructions.

| Round | Mean | Range | Changes scored |
|---|---|---|---|
| 4 | 6.3 | 5.0 to 7.2 | Splats, new sofa light, new hands and clothes |
| 5 | 6.2 | 5.0 to 7.1 | Softer highlights, clean ceiling, tanner skin, looser curtain, patchier lawn |
| 6 | 6.5 | 5.2 to 7.2 | Texture kept in sunlight, warmer white balance, darker garden, skin relief; frames drawn at the Cinematic quality (1.5 times the resolution) |

Round 5 shows no gain: the changes between them did not matter to the score. Round 6 is a small gain, close to the difference two reviewers would show on the same pictures, and part of it comes from the higher drawing resolution. No human has scored these. Offline stills of the same room scored 7.4 and 7.8.

## Rounds 7 to 9 (2026-12-26, offline video frames and stills)
Frames of the offline first-person clip, or path-traced stills from the same camera poses, scored by a new AI reviewer each time with one fixed instruction. Not comparable with rounds 4 to 6, which used other views.

| Round | Material | Mean | Range |
|---|---|---|---|
| 7 | Ten frames of the delivered 4K clip | 5.9 | 4.3 to 6.8 |
| 8 | Stills, new trees, oak colour and grain | 6.3 | 5.8 to 6.8 |
| 9 | Stills, new stone, walls, lived-in objects, rougher garden, eye model | 6.2 | 5.7 to 6.8 |

Blind pairs, clip frames of round 7 against stills of round 9, sides shuffled: one AI reviewer preferred the new look in 9 of 9. That reviewer noted the nine choices are not independent, because the two versions look different as sets. The old side was also video frames and the new side direct stills, which favours the new side a little.
After round 9: curtains with unequal folds, dark floor joints, crowned boards, worn finish, cast and glazed surfaces on small objects, partial colour adaptation. Not scored yet.

## Round 10 and a check of the scale (offline stills, 2026-12-27)
New curtains, floor joints, props, colour and olive: mean 6.32 (5.8 to 6.7) from a fresh AI reviewer. Faults: blue-violet floor shadows, tone-mapped look, coarse table grain, sparse border, clean props spaced like a catalogue.

To check the reviewer's scale, four of our stills were mixed, unlabelled, with three real room photographs (Mip-NeRF 360 set). Real photographs: 9.6, 9.7, 9.6. Ours: 6.8, 7.0, 6.4, 6.0. A second AI reviewer told all seven apart correctly. No person took part. The set was meant to hold ten pictures; three were missing because of a failed download.

## Round 11 (offline stills, 2026-12-27)
Scanned worn floor, everyday clutter, wall marks, open sink, scanned bark, fuller border, camera-like finish. Ten stills mixed, unlabelled, with four real room photographs; new AI reviewer. Ours: mean 6.9 (5.6 to 7.9). Real: 9.8, 9.7, 9.8, 9.9. All fourteen told apart correctly, confidence on ours 82 to 97%. No person took part.

| View | Score |
|---|---|
| Kitchen wall and sink | 7.9 |
| Kitchen run | 7.7 |
| Room and island | 7.4 |
| Corner | 7.3 |
| Seated, garden left | 7.0 |
| Up into the olive | 6.8 |
| House front | 6.6 |
| Garden from inside | 6.5 |
| Lawn and olive | 6.2 |
| House from garden | 5.6 |

Ranked faults: vegetation (bark runs unbroken through forks, clean identical leaves, separate sprigs over black gaps); walls, stone and pot without staining; props in a row; sun patches flat white; curtain, towel, veneer and window reflections up close.

## Round 12 (offline stills, 2026-12-27)
Leaves with veins and curl, weathered walls, outdoor exposure, looser curtains, oven detail. Same method, new AI reviewer, four real photographs mixed in. Ours: mean 7.2 (6.3 to 7.9): kitchen wall 7.9, lawn and olive 7.8, kitchen run 7.6, up into the olive 7.4, seated garden left 7.3, corner 7.2, room and island 7.0, garden from inside 7.0, house front 6.6, house from garden 6.3. Real: 9.8, 9.8, 9.7, 9.8. All told apart correctly. The kitchen wall picture was the same file as in round 11.
Ranked faults: vegetation from repeated parts; surfaces too uniform; smeared reflections in glass; garden and room exposed together too neatly; stiff cloth and props in rows.

## Round 13 (offline stills, 2026-12-27): the scale corrected
First a critic compared twelve real photographs with six of ours and listed what makes the real ones real (`prompts/4-why-real.md`). Eight of the real ones were cut from Poly Haven HDR panoramas and given our own finish; they still read as real, so the faults lie mostly in the scene. The scene was changed accordingly.

A new AI reviewer with a stricter prompt then scored ten new stills 5.2 on average (3.5 to 6.5) and four real photographs 9.7. That can't be compared with round 12's 7.2, so another AI reviewer scored rounds 12 and 13 together, blind, with two real photographs: **round 12: 5.4, round 13: 5.9, real: 9.8**. It preferred round 13 in 9 of 10 pairs (one near tie went to round 12). Scores from different reviewers differ by up to two points; the 7.2 was generous. From here on, one reviewer always scores old and new together. No person took part.

Ranked faults: flat repeated leaves; sunlit surfaces bleached; architecture too clean; stone and timber that look procedural; wavy reflections; staged objects; lawn; soft detail with sharpened edges.

## Round 14 (offline stills, 2026-12-27)
Scanned limestone worktop and paving, scanned outside wall, photographed olive leaves, pergola steelwork, stamped grass tufts removed. One new AI reviewer scored rounds 13 and 14 together, blind, with two real photographs: **round 13: 6.15, round 14: 6.55 (5.7 to 7.7), real: 9.8 and 9.8**. All told apart correctly. Round 14 was preferred in 8 of 10 pairs, one tie (corner), one loss (up into the olive: yellow marks on the nearest leaves). No person took part.

| View | Round 13 | Round 14 |
|---|---|---|
| Kitchen run | 7.2 | 7.7 |
| Kitchen wall and sink | 6.8 | 7.5 |
| Lawn and olive | 6.4 | 7.2 |
| Room and island | 6.2 | 6.7 |
| Corner | 6.5 | 6.5 |
| House from garden | 5.5 | 6.4 |
| House front and pergola | 5.5 | 6.0 |
| Seated, garden left | 5.8 | 6.0 |
| Up into the olive | 6.0 | 5.8 |
| Garden from inside | 5.6 | 5.7 |

Ranked faults: garden and room not lit like one exposure; repeated flat leaves; dirt that looks painted on; objects that are wrong (pot, boots, oven bar, tap, pergola beam); dead reflections; trunk and its foot; even lawn and paving; props in a row; denoised shade; towel and curtain.

## Round 15 (offline stills, 2026-12-27)
One light balance for garden and room, painted-on dirt removed, oven bar, tap, pot, pergola and labels mended, a chair corner instead of a row of props. One new AI reviewer, rounds 14 and 15 together, blind, two real photographs: **round 14: 6.42, round 15: 6.76 (5.9 to 7.6), real: 9.9 and 9.9**. All told apart correctly. Round 15 was preferred in 7 of 10 pairs; the other three were near ties. No person took part.

## Round 16 (offline stills, 2026-12-27)
Reading lamp, box, boots by the door, wet worktop, fuller neighbouring crowns, stronger double-glazing reflection. Another AI reviewer, same method: **round 15: 6.31, round 16: 6.37 (5.2 to 7.3), real: 9.8 and 9.9**. All told apart correctly. Round 16 was preferred in 7 of 10 pairs, every difference 0.1 to 0.2, which is close to chance: small fixes had stopped helping. No person took part.

Ranked faults: the olive's trunk and bark; flat, evenly spread leaves; balance of reflection and room in the glass; soft two-tone shadows on the inside wall; pergola, paving and walls too clean; lawn like a carpet; staged rooms; stiff cloth; exposure and colour of shade; new-looking props.

## Round 17 (offline stills, 2026-12-27): a change that failed
The olive was replaced by a scanned tree. One new AI reviewer scored rounds 16 and 17 together, blind (eight views, two real photographs): **round 16: 7.05, round 17: 6.70, real: 9.9 and 9.9**. Two further AI judges compared only the four tree views, in opposite orders: both preferred the scanned tree in three of four, and both rejected its joints when seen from below (3.0 and 3.5 against 6.0). After mending, two more judges compared two views: the grown olive won both, 7.0 and 7.2 against 6.0 and 6.3 on the lawn, 6.8 and 6.8 against 3.0 and 3.0 from below. The grown olive was kept. No person took part.

Ranked faults of the version kept: limbs joined without collars; limbs like tubes; one bark pattern at every size; glass; rooms too orderly; rug edge; planting spread evenly; empty sky; over-clean pergola and paving; stiff curtain.

Full-size collars on the olive's limbs (branch `round18`) were judged by two more AI judges on small previews: mixed on the lawn and in the high view (0.3 to 0.5 either way), 1.5 worse from below in both. Not used.

Colour finish: two AI judges compared six stored pictures, current finish against 10% warmer, in opposite orders. Warmer won all four garden views for both; indoors the neutral one won three of four judgements. The finish now warms the garden and the sunlit parts only, holds back shade blue a little more and compresses highlights more. Two further AI judges then compared that combined version with the old finish, in opposite orders: a tie overall (old 41 and new 39.5 for one, old 39.5 and new 41 for the other, sums over six pictures). The lawn view was better for both, the garden seating and house front split them. It is therefore not a demonstrated improvement. Both named the same remaining fault: blue shadows against cream or orange light, which reads as a grade.

After that the warmth was cut to 6% and neutral surfaces in open shade keep less of the sky's blue. Two more AI judges, same six pictures, opposite orders: this finish won three of the four judgements that were not ties (house front twice, garden seating once), lost one (garden seating, sky a little grey) and tied the other eight. A small gain at best; it is the finish in use. Blue-violet tree shadows on the oak floor remain and have to be solved in the scene, not in the finish.

Thin high cloud (`photo.cirrus`), two AI judges, three stored pictures in opposite orders: preferred in two of six judgements, slightly behind in one (streaks too soft), three ties. Fine fibres were added afterwards; that version has not been judged. The first cloudy pictures were made with a small script, since removed, which added only the difference between a clear and a cloudy sky where sky shows; new renders have the cloud in the scene.
Haze: half the veiling glare and 0.3 stops less exposure, two AI judges, four pictures in opposite orders. Both preferred it in all three views through the window (by 0.5 to 1.0) and both preferred the old exposure on the lawn (by 0.5). So the glare is halved everywhere and the exposure lowered only where the visitor looks out from the room. Left over, from both: sunlit paving and low sky sit close together near white.

## All versions of the reading corner, scored together (2026-12-28)
Two fresh AI critics scored eight versions of one view with three real photos mixed in, in different random orders. Averages: 3.1, 3.85, 4.9, 5.8, 6.35, 6.85, 6.6, 7.3; real photos 9.65. Data and caveats: film/story/scores.json. One version (round 16) went down. Not fully blind: one critic recognised the photos' dataset, the other had seen background notes about the project.
Both critics' worst remaining faults in the newest version: pot with a flat pale disc and no soil; books too neat, with one leaning on nothing at each row's end; dark smudge on the wall above the table; walls too clean; print without glass; garden too evenly exposed; lamp without seams or cable.

## Round 18 (2026-12-28)
One fresh critic, six views old and new plus two real photos: 5.7 to 5.9 (real 9.75). House front 5.0 to 6.7 (open door instead of a large reflecting pane), living room and island 6.3 to 6.9, olive and fence 5.7 to 6.0; reading corner 7.4 to 7.1, looking up 4.4 to 4.1, pergola 5.4 to 4.7. Painted cirrus and silvered timber were judged worse than before, so clouds are off (CLOUD=1 brings them back) and the timber is warmer. Bark now breaks into plates across the grain. Not yet scored.

Second set, all nine versions including the newest, two more fresh critics (11:00 UTC): 2.5, 2.7, 3.85, 4.7, 5.4, 5.9, 6.05, 6.7, 7.25; real photos 9.7. The story video uses this set because it is the only one that holds every version. All four critics called every version a render; the newest was taken for one with 72 and 85 percent confidence.
