# bones.json conventions
Runtime frame (metres, +Y up, facing -Z, character left = -X, feet on y=0). Parents precede children, pelvis is the root (parent -1).
`bindWorld` is column-major, rigid, right-handed. Bone-local axes (columns):
- +Y runs head to tail.
- +X is the flexion axis: a positive local X rotation closes fingers and thumb, flexes the elbow (bind pose already has 45.5 deg of elbow flexion), flexes the hip (knee goes forward), flexes the knee (heel goes back), dorsiflexes the foot and toes, flexes the wrist toward the palm, bends the spine, neck and head forward.
- +Z completes the frame.
Finger roots are at the anatomical MCP heads (17 mm behind the web), thumb_01 is the CMC joint.
watch_h/m/s (children of lowerarm_l): +X = 3 o'clock (toward the hand), +Y = 12 o'clock (ulnar side), +Z = out of the dial.
Clockwise motion is a negative local Z rotation. Bind pose = all hands at 12.
Sole of the bare foot is at y=0.
