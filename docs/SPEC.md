# PRESENCE shared specification (authoritative)

## Site and sun
Cottesloe WA, 31.994 S 115.752 E, 15 January, 16:30 AWST. Garden facade faces azimuth 295 deg (WNW).
Sun position comes from the NOAA equations (tools/sun). Do not hand-tune the direction.

## World
Runtime frame: right-handed, metres, **+Y up, -Z = out to the garden, +X = right when looking at the garden**.
Blender: (bx,by,bz) = (x,-z,y). Quaternions are x,y,z,w. Column-major matrices.
SI units. g = 9.81. Physics 120 Hz fixed step.

## Layout (x min..max, z min..max)
- Interior floor y=0: x -5.5..5.5, z 0..7 (77 m2). Ceiling 2.90. Wall thickness 0.25. Facade wall occupies z -0.25..0.
- Opening in facade: x -3.0..3.0, y 0..2.70. Two glass panels, each 3.05 wide x 2.70 high x 0.024 glass, 0.055 alu frame:
  - fixed panel: x 0..3.0, plane z=-0.16
  - sliding panel: closed x -3.05..0.0, plane z=-0.08; opens toward +X by travel s in 0..2.85 m
  - handle: vertical D pull, on sliding panel's left stile, at x=-2.97+s, y 0.90..1.20, interior side z=-0.02 (grip bar centre), bar radius 0.011
  - sill: flush track, 0.012 high, z -0.25..0
- Sofa: 2.6 wide x 1.0 deep, centre (-1.0, 0, 4.3), faces -Z. Seat top y=0.43 uncompressed, seat front edge z=3.85, back rest front face z=4.55.
- Rug under the coffee table. Coffee table: centre (-1.0,0,2.95), 1.3 x 0.7, top y=0.36.
- Mug: rest position (-0.62,0.36,3.12), height 0.095, radius 0.041, handle toward +X.
- Kitchen: tall cabinetry on back wall z 6.4..7, x 1.2..5.5; waterfall island centre (3.3,0,4.6), 2.6 (x) x 0.95 (z) x 0.92 high.
- Garden: x -7..7, z -10.25..-0.25. Limestone terrace z -3.0..-0.25 at y=-0.02. Lawn beyond, uneven +-0.03, mean y=-0.05.
- Olive tree: trunk base (-3.3,-0.05,-5.2); height 5.2, canopy radius about 2.4, lowest reachable branch tip near (-2.2,1.45,-4.1).
- Timber fence at x=+-7 and z=-10.25, height 1.9.

## Player
Adult, 1.78 m tall, 76 kg. Standing eye 1.66 m. Seated pelvis (-1.45,0.47,4.32), seated eye about y=1.17.

## Simulation -> renderer contract (C API in sim/src/api.h)
The simulation holds the only authoritative state. The renderer, shadows, reflections and audio only read it.

## Honesty
Never record a number that a run did not produce. Real-time, accumulated and offline output are labelled as such.

## Binary container (.pbin) used by every baked asset
`u32 magic 0x4e494250 ('PBIN') | u32 jsonLength | json utf8 | pad to 16 | payload`. json = {"meta":{...},"streams":{name:{"type":"f32|u32|u16|u8|i16|f16","n":components,"count":elements,"offset":bytes from payload start}}}. Streams are 16-byte aligned.

## Body asset
web/assets/body.pbin: streams pos(f32x3, runtime frame, bind pose, metres, feet on y=0, facing -Z), nrm(f32x3), tan(f32x4), uv(f32x2), joints(u8x4), weights(u8x4 normalised), idx(u32x1).
meta.parts=[{name,material,firstIndex,indexCount}] with materials skin, nail, shirt, trousers, shoe/foot, watch_metal, watch_dial, watch_glass, watch_hand_h/m/s, hair.
web/assets/bones.json: ordered list [{name,parent(index or -1),head[3],tail[3],bindWorld[16] column-major}], names from the MakeHuman game_engine rig (pelvis, spine_01.., upperarm_l, index_01_l ...). Watch hands are extra bones watch_h, watch_m, watch_s, parented to hand-side forearm lowerarm_l; dial normal and axes recorded in meta.watch.

## Machine etiquette
4 cores and 15 GB are shared by several jobs: at most 2 threads each, no job above 4 GB. Nobody edits another owner's directory. Commit only your own paths (`git add <paths>`; retry on index.lock).
