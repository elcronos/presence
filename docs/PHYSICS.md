# Physics

120 Hz fixed step, SI units, g = 9.81 m/s², deterministic: the same inputs give bit-identical states at 30, 60 and 120 rendered frames per second.

## Method per object
| Object | Model |
|---|---|
| Door | One-dimensional rigid body on its track: breakaway, rolling and viscous friction, sprung rubber stops, stopped by the body |
| Hand on door | Compliant grip between the hand's own motion and the handle, with a force limit |
| Mug | Rigid body with contact points, Coulomb friction, restitution, sleeping |
| Branches | Damped oscillators driven by wind and touch, stiffening near their limit |
| Curtains | Position-based cloth, 40 × 40 points each |
| Person | Balance-driven gait with planted feet, inverse kinematics, joint limits, critically damped posture channels, breathing |
| Wind | One travelling gust field sampled by tree, grass, shrubs, curtains and sound |

## Parameters
| Quantity | Value | Basis |
|---|---|---|
| Door mass | 258 kg | Calculated: 12 mm of glass over 3.05 × 2.70 m at 2500 kg/m³ = 247 kg, plus 11 kg frame |
| Door friction | 45 N breakaway, 22 N rolling, 14 N·s/m | Estimated, tuned |
| Hand force limit | 150 N | Estimated from ordinary one-handed pull |
| Mug | 0.34 kg, friction 0.45, restitution 0.22 | Estimated for stoneware on timber |
| Branches | 1.5 to 1.95 Hz, damping ratio 0.085 to 0.09, 40 to 60 g | Estimated |
| Wind | 2.3 m/s mean | Chosen: gentle breeze |
| Body | 1.66 m standing eye height | Chosen adult proportions |

Nothing here was measured on a physical object.

## Validation
`sim/build/test` runs 273 measurements in 18 groups; results are in `sim/test/results.json`. **270 are within their limit, 3 are not, all in fast walking:** cadence 139.0/min (limit 138), step length 0.777 m (0.80 or more), midstance knee 26.1° (20 or less).

| Required test | Key results |
|---|---|
| 1 Sit and stand | 5 of 5 cycles, 8 of 8 interrupted rises resolve, planted-foot drift under 0.01 mm, rise 2.05 s, peak ground reaction 1.30 body weights |
| 2 Door grip | 5 of 5 grabs, no panel motion before contact, grip drift 4.05 mm (limit 5) |
| 3 Interrupted door | Coasts, stops, rebounds at 0.47 of impact speed |
| 4 Doorway | Passes only where there is clearance, deepest overlap of body and panel 8.7 mm (limit 15) |
| 5 Mug release | Free fall matches gravity until contact, then settles |
| 6 Parameters | Changing mass, friction and damping changes motion accordingly |
| 7 Branch | Touched branch responds, neighbour stays near rest |
| 8 Interruptions | No teleport or momentum reset within limits |
| 9 Frame rate | 0 mm divergence |

### How far to trust this
- The first version passed 104 of its own checks and still planted feet through walls. An independent review found ten faults; groups 10 to 17 now cover them, including arms beside walls (73 mm inside before the fix, under 10 mm after).
- Planted-foot drift is near zero largely by construction, because the foot target is held fixed.
- The fast-walk swing-foot limit was scaled with speed (6.5 m/s), so that pass is weaker than the rest.
- Test 4 accepts either outcome when the gap is marginal.

### Known physical errors
- Rapid random direction changes can jolt the eye by up to 42 m/s².
- A held mug passes through furniture. The door can be worked only from inside. You cannot sit while holding the mug.
