<!-- The original brief, word for word. The short version is 1-brief.md. -->

# PROJECT PRESENCE
## An experiment in indistinguishable reality
# 1. MISSION
Create an interactive, first-person, photorealistic experience that is visually indistinguishable from footage captured by a real person walking through a luxury contemporary home.
The ultimate benchmark is simple.
Someone watching a recording of this experience should initially believe they are watching real footage. The moment they discover that they can take control of the person, look around freely and interact with the environment should be genuinely surprising.
Push the boundaries of what is currently possible with computer graphics, neural rendering, physically based simulation and browser technology.
Combine the visual fidelity of high-end architectural photography, the cinematography of a feature film and the physical presence of a first-person simulation.
The project has two equally important goals.
1. A paused frame should be indistinguishable from a photograph.
2. Every subsequent movement should obey the same physical principles as the real world.
A beautiful frame cannot compensate for a sliding foot, a weightless door, unrealistic shadows or an object that snaps into a hand.
Keep the environment deliberately small so that extraordinary computational and development effort can be concentrated on every visible detail.
Prioritise quality over scope.
You have complete technical freedom to develop custom rendering engines, physics engines, mathematical functions, shaders, simulation algorithms, neural representations and supporting tools.
You may implement everything from scratch in C++, Rust, WebAssembly, WebGPU or any combination of technologies that produces the best results.
I am particularly interested in exploring 3D Gaussian Splatting (3DGS), hybrid neural rendering, portal-based rendering and custom lightweight graphics engines.
You have permission to spend several hours researching, implementing, experimenting, rendering, evaluating and improving this experience autonomously.
Do not stop after producing a functional prototype.
# 2. THE EXPERIENCE
Imagine the following.
You are sitting comfortably on a luxurious linen sofa inside a contemporary Australian home.
It is a warm summer afternoon.
Sunlight filters through the branches of a mature olive tree outside, projecting intricate moving shadows across the wooden floor.
A gentle breeze moves the sheer curtains.
You hear distant birds, leaves rustling and the subtle sound of your own breathing.
You look down.
Your hands are resting naturally on your thighs. You are wearing a light linen shirt, casual trousers and a mechanical wristwatch.
You move your fingers slightly.
You raise your wrist to check the time.
You look towards the garden, lean forwards, place your hands on your knees and stand up.
Your body naturally adjusts its balance.
You walk across the room towards the floor-to-ceiling sliding glass doors.
You reach out, grab the handle and slide the door open.
The sound of the garden becomes clearer.
You step outside.
Your eyes gradually adjust to the brightness of the afternoon sunlight.
You walk onto the grass, approach the olive tree and gently touch its leaves.
You look up through the branches towards the blue sky.
Then you turn around and look back at the house.
There are no loading screens, camera cuts, visible transitions or interruptions.
Everything happens continuously inside an interactive three-dimensional environment.
The user can take control at any moment, interrupt any interaction, change direction and freely explore the environment.
This is the experience you are building.
# 3. ARTISTIC DIRECTION
Location: Coastal Western Australia.
Imagine a contemporary luxury residence inspired by properties in Cottesloe, City Beach and Dalkeith.
Imagine a professionally photographed A$4–6 million architectural home.
The aesthetic should be warm, sophisticated, minimalist, naturally luxurious and believable.
Draw inspiration from premium architectural photography, luxury Australian real estate campaigns, contemporary Mediterranean architecture and cinematic interior photography.
Research real photographic references before establishing the final artistic direction.
Avoid generic video game aesthetics, excessive visual effects, sterile architectural visualisations and the overly perfect appearance common in AI-generated interiors.
Environmental conditions:
- Location: Coastal Western Australia
- Season: Summer
- Time: Approximately 4:30 pm
- Temperature: Approximately 27°C
- Weather: Clear and warm
- Wind: Gentle coastal breeze
- Lighting: Warm directional afternoon sunlight
- Atmosphere: Peaceful, comfortable and intimate
Choose a realistic geographical location, date and building orientation that produce the intended sunlight.
Maintain physically consistent solar direction, shadows and illumination.
# 4. ENVIRONMENT DESIGN
## 4.1 Interior
Create a single exceptionally detailed open-plan living room connected to a designer kitchen and backyard.
Keep the interior approximately 60–90 square metres.
Include:
- Floor-to-ceiling sliding glass doors
- Warm natural oak flooring
- Large-format travertine stone
- Soft white plaster walls
- A contemporary cream linen sofa
- Naturally deformed cushions
- A casually placed throw blanket
- A sculptural wooden coffee table
- Architectural magazines
- A ceramic coffee mug
- A minimalist designer kitchen
- A natural stone waterfall island
- Brushed metal kitchen fixtures
- Premium wooden cabinetry
- Indoor plants with individually detailed leaves
- Sheer curtains responding to airflow
- Carefully positioned contemporary artwork
- Discreet architectural lighting
- High-quality furniture with realistic construction details
Introduce small imperfections that communicate human occupation.
Examples include:
- Slightly uneven cushions
- Subtle fingerprints on glass
- Water marks on the coffee table
- Minor scratches on timber
- Dust accumulated near corners
- Slight variations in wall roughness
- Fabric compression where the player is seated
- Imperfectly aligned magazines
- Small variations between wooden floorboards
- Construction joints
- Realistic door tracks
- Imperfectly aligned natural materials
Every object should withstand close visual inspection.
## 4.2 Exterior
Create a private landscaped backyard approximately 10 × 14 metres in size.
Include:
- A mature, visually striking olive tree
- Individually detailed branches and leaves
- Realistic grass with irregular density
- Slightly uneven terrain
- Limestone paving
- Australian native plants
- Ornamental grasses
- Small stones and fallen leaves
- Contemporary outdoor furniture
- A weathered timber boundary fence
- A small shaded outdoor seating area
- A physically accurate blue sky
- Distant vegetation beyond the property boundary
The garden should feel professionally landscaped while maintaining natural biological variation.
The olive tree should become one of the most visually impressive elements in the entire experience.
Dedicate significant effort to its geometry, bark, branching structure, leaf translucency, wind response and shadow projection.
Avoid repetitive vegetation assets and obvious procedural distribution patterns.
# 5. RENDERING RESEARCH
Before implementing the final engine, investigate the most promising available approaches for achieving interactive photorealism within a browser.
Research recent academic papers, open-source implementations, rendering techniques and available datasets.
Investigate:
- 3D Gaussian Splatting (3DGS)
- 2D Gaussian Splatting (2DGS)
- Relightable Gaussian Splatting
- Geometry-aware Gaussian Splatting
- Dynamic Gaussian Splatting
- Neural radiance fields
- Multi-view reconstruction
- Photogrammetry
- Physically based rasterisation
- Path tracing
- Real-time ray tracing where supported
- Hybrid neural and conventional rendering
- Image-based rendering
- Depth-aware reprojection
- Neural texture representations
- Progressive scene streaming
- Portal-based rendering
Do not assume that Gaussian Splatting is automatically the best solution.
Conduct practical experiments.
Build comparative prototypes and evaluate them using:
- Photographic realism
- Spatial consistency
- Temporal consistency
- Performance
- Memory consumption
- Physical interaction capabilities
- Browser compatibility
- Implementation feasibility
Select the architecture that provides the strongest overall result.
You may combine multiple techniques within the same environment.
# 6. HYBRID 3D GAUSSIAN SPLATTING
Investigate and prototype a hybrid architecture capable of combining the photographic fidelity of Gaussian representations with the flexibility of traditional three-dimensional geometry.
## 6.1 Comparative prototype
Before completing the environment, create a representative scene containing:
- Part of the living room
- A sunlit wooden floor
- The sliding glass door
- A section of the garden
- A moving human hand
- Dynamic shadows
Build two comparable implementations.
Implementation A:
Conventional high-quality physically based geometry, materials, lighting and reflections.
Implementation B:
A genuine 3D Gaussian Splatting representation combined with conventional dynamic geometry, physically based lighting and depth-aware compositing.
Compare both implementations using identical camera positions, output resolutions and lighting conditions.
Where possible, create an offline path-traced reference render as ground truth.
Evaluate visual quality from seated and standing viewpoints, lateral camera movement, close inspection, unfamiliar viewing angles and movement through the doorway.
Document the strengths and weaknesses of each approach.
## 6.2 Static environment
Explore Gaussian Splatting for:
- Architectural surfaces
- Detailed interior decorations
- Complex furniture
- Natural materials
- Static vegetation
- Distant surroundings
- Fine environmental details
Investigate the use of:
- Real-world multi-view captures
- Appropriately licensed photogrammetry datasets
- Existing high-quality Gaussian scenes
- Synthetic multi-view imagery
- Physically based offline rendering
- Multi-view consistent generative imagery
- Geometry-constrained reconstruction
For synthetic training data, generate calibrated views of a spatially consistent scene.
Reserve unseen camera positions for evaluation.
Develop a pipeline for creating, optimising, compressing and rendering Gaussian representations where appropriate.
Reject representations that exhibit:
- Floating artefacts
- Cloudy geometry
- Missing surfaces
- Stretched Gaussians
- Excessive transparency
- Unstable reflections
- Incorrect depth ordering
- Visible reconstruction holes
- View-dependent inconsistencies
- Significant degradation during movement
If Gaussian training is unavailable, investigate appropriately licensed pretrained scenes for a technical demonstration.
Clearly document which techniques were implemented and which remain experimental.
A point cloud, textured plane or prerecorded video does not qualify as a working 3D Gaussian Splatting implementation.
## 6.3 Dynamic geometry
Use conventional or alternative physically grounded rendering techniques for:
- The human body
- Hands and fingers
- Clothing
- Sliding glass doors
- Curtains
- Moving vegetation
- Interactive objects
- Dynamic shadows
- Reflections
- Volumetric effects
All representations must exist within a coherent world coordinate system.
They must share consistent camera projections, depth, occlusion, exposure, colour management, lighting direction, shadow behaviour and physical scale.
Use registered collision geometry for Gaussian representations.
Validate that the visible surfaces align precisely with the physical surfaces used for interaction.
A visually convincing reconstruction is unacceptable if the player's hand passes through it or stops before reaching it.
Avoid double-lighting surfaces whose illumination is already embedded in their Gaussian representation.
# 7. CUSTOM RENDERING ENGINE
Develop a custom rendering pipeline optimised for interactive photorealism.
You are explicitly authorised to implement an entire rendering engine from scratch in C++.
A preferred architecture is:
- C++ simulation and engine core
- WebAssembly for browser execution
- WebGPU for GPU rendering
- WGSL for custom shaders
- Metal or an appropriate graphics abstraction for native Apple Silicon
- JavaScript or TypeScript for browser integration
Rust or another architecture is acceptable if practical experiments demonstrate meaningful advantages.
You may implement your own mathematical functions, rendering algorithms, physics solvers, geometry processing, acceleration structures and GPU compute shaders.
You do not need to use an existing game engine or traditional 3D authoring software.
Procedurally generated geometry and direct code-driven asset generation are encouraged where they improve the result.
You may use specialist libraries, research implementations and appropriately licensed assets where they materially improve the outcome.
Avoid dependencies on Unity or Unreal Engine.
Investigate and implement appropriate combinations of:
- Physically based rendering
- Energy-conserving BRDF models
- GPU-driven rendering
- Forward or deferred rendering
- High dynamic range buffers
- Precomputed global illumination
- Irradiance volumes
- Light probes
- Reflection probes
- Screen-space reflections
- Planar reflections
- Ray-traced reflections where practical
- Dynamic contact shadows
- Cascaded or virtual shadow maps
- Screen-space global illumination
- Ambient occlusion
- Physically based atmospheric scattering
- Volumetric lighting
- Subsurface scattering
- Temporal anti-aliasing
- Temporal reconstruction
- Adaptive resolution
- Physically accurate transparency
- Depth-aware compositing
- GPU-based visibility determination
- Progressive asset streaming
Implement techniques based on their measured contribution to realism.
# 8. PORTAL-BASED RENDERING
Investigate a portal-based architecture that allows the interior and exterior environments to be independently rendered and optimised.
The sliding glass doors provide a natural spatial boundary.
Explore an architecture where:
- The interior uses a high-fidelity environment representation
- The garden uses a separately optimised representation
- Visible exterior regions are rendered through architectural openings
- Resources are dynamically allocated based on visibility
- Nearby scene representations overlap sufficiently to allow continuous movement
- Indoor and outdoor illumination remain consistent
- Reflections accurately represent the surrounding environment
The portal system should support:
- Correct perspective
- Six-degree-of-freedom movement
- Accurate parallax
- Depth-correct occlusion
- Seamless transitions
- Consistent exposure
- Cross-boundary shadows where required
- Transparent glass rendering
- Dynamic resolution allocation
- Progressive preloading
Preserve one continuous physics world across the portal.
Test walking backwards, looking sideways through the doorway, stopping directly across the boundary and interacting with the door while it is partially open.
The player must never become aware that separate rendering systems may be operating.
If a unified scene representation produces superior visual quality, use it.
# 9. LIGHTING AND GLOBAL ILLUMINATION
Lighting is one of the highest priorities of this project.
Create a physically convincing relationship between sunlight, skylight, architectural materials and interior illumination.
Reproduce:
- Warm sunlight entering through the glass doors
- Blue skylight filling shaded areas
- Sunlight bouncing off wooden flooring
- Warm indirect illumination on white walls
- Colour bleeding between nearby surfaces
- Soft shadows beneath furniture
- Contact shadows around individual objects
- Moving leaf shadows projected onto the floor
- Light transmission through curtains
- Subsurface scattering through vegetation
- Micro-reflections on polished surfaces
- Fresnel reflections on glass
- Soft penumbra variations
- Light scattering through human skin
- Subtle atmospheric effects
- Realistic indoor-to-outdoor luminance differences
Use physically meaningful lighting values wherever possible.
Investigate offline path-traced lighting solutions to establish high-quality ground truth against which the real-time renderer can be evaluated.
A hand moving through a sunbeam should simultaneously receive light, block light and project a corresponding shadow.
The interior should maintain realistic contrast while preserving the brightness and visual intensity of the exterior.
Avoid excessive ambient illumination that removes depth from the scene.
# 10. MATERIAL REALISM
Every material should exhibit physically convincing behaviour under changing viewing and lighting conditions.
Develop or source high-resolution, appropriately licensed material data.
Include:
- Albedo maps
- Normal maps
- Roughness maps
- Displacement maps
- Ambient occlusion maps
- Specular response
- Anisotropy
- Transmission
- Subsurface scattering
- Microgeometry
- Procedural surface variation
Pay particular attention to:
TIMBER
Grain variation, scratches, anisotropic reflections and softened edges.
LINEN
Visible fibres, natural folds, compression and light scattering.
TRAVERTINE
Pores, mineral variation and irregular surface structure.
GLASS
Fresnel reflections, transmission, physical thickness and subtle imperfections.
METAL
Brushed microstructure and directionally varying reflections.
SKIN
Pores, veins, fine hair, translucency and natural colour variation.
GRASS
Individual blades, variable orientation and translucency.
LEAVES
Veins, thickness, imperfections and backlighting.
PLASTER
Fine surface irregularities and subtle roughness variation.
CERAMIC
Glaze reflections and minor manufacturing imperfections.
Avoid perfectly sharp edges.
Introduce physically plausible bevels and construction details throughout the architecture and furniture.
Conduct close-up visual inspections at distances of 20–50 centimetres wherever the player can reasonably approach a surface.
# 11. PHYSICS ENGINE AND PHYSICAL ACCURACY
Physical accuracy is a mandatory acceptance criterion.
Many visually impressive interactive simulations fail because movement, gravity, collisions, inertia and human biomechanics are visibly incorrect.
Dedicate a substantial portion of the development effort to solving this problem.
You may develop a custom C++ physics engine or use established physics libraries in combination with custom solvers and mathematical functions.
Choose the approach based on accuracy, stability, performance and controllability.
## 11.1 Physical world
Establish a consistent metric simulation.
- Distance in metres
- Mass in kilograms
- Time in seconds
- Gravity approximately 9.81 m/s²
- Physically plausible dimensions
- Realistic mass distributions
- Correct centres of mass
- Appropriate moments of inertia
- Material-dependent friction
- Physically plausible restitution
- Appropriate damping
- Anatomically plausible joint limits
Document the physical properties assigned to important objects.
Distinguish measured properties from estimated or artistically tuned parameters.
## 11.2 Simulation architecture
Implement a fixed-timestep physics simulation independent of rendering frame rate.
Investigate 60 Hz or 120 Hz simulation frequencies.
Use appropriate combinations of:
- Rigid-body dynamics
- Constraint solvers
- Continuous collision detection
- Swept collision testing
- Substepping
- Inverse kinematics
- Forward kinematics
- Position-based dynamics
- Extended position-based dynamics
- Spring-damper systems
- Articulated body dynamics
- Contact constraints
- Friction constraints
- Collision manifolds
- Spatial acceleration structures
- Pose interpolation
Select techniques appropriate to each physical problem.
Ensure stability during low frame rates, temporary browser stalls and resumed execution.
Every moving object must have one authoritative physical state.
Rendering, collision detection, animation, shadows, reflections and audio must derive from that state.
## 11.3 Conservation and stability
Evaluate:
- Conservation of momentum where applicable
- Energy introduced or removed by constraints
- Gravitational acceleration
- Frictional behaviour
- Resting contact stability
- Angular velocity
- Collision response
- Numerical stability
- Constraint errors
- Frame-rate independence
Objects should retain appropriate momentum when released.
Objects should settle naturally.
Avoid unexplained acceleration, perpetual oscillation, jittering, tunnelling, floating, sinking, teleportation and artificial snapping.
## 11.4 Physical debugging
Develop a diagnostic mode capable of visualising:
- Collision geometry
- Contact points
- Contact normals
- Velocity vectors
- Centres of mass
- Joint constraints
- Skeletons
- Applied forces
- Friction states
- Constraint errors
- Foot placement
- Camera trajectory
Provide slow motion, frame stepping and repeatable input replay.
Record timestamped inputs, simulation states and random seeds.
Use these tools to identify physical inaccuracies throughout development.
# 12. FULLY EMBODIED HUMAN SIMULATION
The player should feel physically present inside the environment.
Implement a continuous, anatomically coherent adult human body with a first-person viewpoint positioned according to the character's actual head and eyes.
The player should be able to look down and see their own body.
Include:
- A light linen shirt
- Neutral-coloured trousers
- A premium mechanical wristwatch
- Comfortable casual footwear or anatomically detailed bare feet
Use a properly rigged human skeleton with realistic joint limits, inverse kinematics, procedural movement and physically grounded animation.
Investigate motion capture data and biomechanical references where available.
Maintain consistent body proportions and physical scale.
## 12.1 Breathing simulation
Breathing should be continuously simulated, including while the player is stationary.
Implement:
- Natural respiratory cycles
- Subtle chest expansion
- Small shoulder movements
- Millimetre-scale head displacement
- Slight changes in camera orientation
- Natural variation between breaths
- Occasional deeper breaths
- Gradual changes in breathing following movement
- Interaction between respiration and seated posture
- Clothing responding to chest expansion
- Subtle spatial breathing audio
At rest, begin with a plausible breathing rate of approximately 12–16 breaths per minute and tune perceptually.
Use a continuous physiological state model with natural variability.
Avoid mechanically repeating sinusoidal animation loops.
Do not simulate breathing by changing the camera field of view.
Breathing should be something the player subconsciously feels before consciously noticing it.
## 12.2 Hands and fingers
The hands represent one of the most important visual challenges in this project.
Allocate dedicated development and evaluation effort to them.
Implement:
- Anatomically correct hand geometry
- Accurate finger proportions
- Individual finger articulation
- Realistic joint movement
- Natural resting curvature
- Skin pores
- Fine hairs
- Subtle veins
- Fingernails
- Knuckle wrinkles
- Palm creases
- Physically plausible skin scattering
- Contact deformation where practical
- Natural muscle tension
- Small involuntary finger movements
The hands should respond naturally to gravity, posture and physical interactions.
When seated, they should rest comfortably against the thighs.
When walking, they should swing naturally according to body movement.
When interacting with objects, fingers should wrap correctly around their surfaces.
Avoid intersections with furniture, clothing, handheld objects and the player's own body.
The player should be able to raise their hands and inspect them at close range.
## 12.3 Clothing simulation
Clothing should respond to:
- Gravity
- Body movement
- Breathing
- Elbow bending
- Sitting
- Standing
- Walking
- Contact with furniture
- Environmental airflow
Use cloth simulation, skeletal deformation, corrective blend shapes or a hybrid approach.
Pay particular attention to sleeves visible in the first-person perspective.
## 12.4 Body shadows and reflections
Include physically coherent:
- Full-body shadows
- Hand shadows
- Contact shadows
- Reflections in glass
- Reflections in metallic objects
- Reflections in polished stone
- Reflections visible through partially transparent surfaces
The reflected body and projected shadow should correspond to the actual player pose.
# 13. HUMAN BIOMECHANICS
## 13.1 Initial seated position
Begin the experience sitting comfortably on the sofa.
The player should be able to:
- Look around
- Look down at their body
- Move their hands
- Check their wristwatch
- Adjust their posture
- Lean slightly forwards
- Stand up
The pelvis must be supported by the sofa.
The feet must make appropriate contact with the floor.
The sofa cushions should visibly respond to the person's weight.
## 13.2 Standing transition
Implement a biomechanically accurate standing movement.
The transition should include:
1. A small preparatory posture adjustment.
2. Repositioning the feet.
3. Shifting the centre of mass forwards.
4. Moving the hands towards the knees.
5. Leaning the upper body forwards.
6. Applying pressure through the feet.
7. Transferring support away from the sofa.
8. Releasing the compressed sofa cushions.
9. Extending the knees and hips.
10. Raising the torso.
11. Stabilising the head.
12. Performing a subtle balance correction.
13. Returning to relaxed standing posture.
The camera should follow the movement of the character's head while accounting for natural human gaze stabilisation.
The player should retain the ability to look around throughout the transition.
Implement the reverse process when sitting down.
Study real references of people standing from sofas.
Inspect the resulting movement from both first-person and external side-camera perspectives.
## 13.3 Walking
Implement physically believable human locomotion.
Include:
- Natural acceleration
- Deceleration
- Weight transfer
- Alternating foot placement
- Foot inverse kinematics
- Heel-to-toe movement
- Subtle torso rotation
- Shoulder movement
- Arm swing
- Head stabilisation
- Surface-dependent movement
- Realistic gait variation
- Small balance adjustments
- Uneven terrain adaptation
- Appropriate clearance over the doorway sill
Prevent foot sliding, floating and unnatural changes of direction.
Anchor the load-bearing part of each foot during the planted phase while allowing natural heel-to-toe rolling.
Avoid exaggerated video game head bobbing.
The camera should communicate the sensation of walking while remaining comfortable to control.
# 14. PHYSICAL INTERACTIONS
Implement a small number of exceptionally polished interactions.
## 14.1 Checking the wristwatch
- Raise the wrist naturally
- Rotate the shoulder, elbow and forearm
- Orient the watch towards the eyes
- Adjust visual focus subtly
- Display the actual simulated time
- Lower the arm naturally
The watch should feature detailed geometry, reflective glass and moving hands.
The sleeve should deform naturally.
## 14.2 Opening the sliding glass door
- Approach the door
- Reach towards the handle
- Align the hand
- Wrap the fingers around the handle
- Apply force
- Move the arm and torso coherently
- Slide the door along its track
- Release the handle
- Return the hand to its resting position
Implement the physical properties of a sliding glass panel.
Include:
- Mass
- Inertia
- Breakaway resistance
- Rolling friction
- Damping
- Mechanical end stops
- Restricted movement along the track
The player must be able to stop halfway, reverse direction, release the handle and walk away.
The door should respond physically to these actions.
Prevent arm stretching beyond anatomical limits.
Synchronise the movement with sound, reflections, shadows, collision geometry and changes in environmental audio.
## 14.3 Picking up a coffee mug
- Reach towards the mug
- Position the fingers around its handle
- Lift it naturally
- Allow close inspection
- Simulate inertia
- Return it to the table
- Release it without visible intersection
Assign the mug a plausible mass, centre of mass, stable base and hollow handle.
Transfer the hand's appropriate linear and angular velocity to the mug when released.
Allow the mug to be dropped during the interaction.
Validate its free-flight trajectory, collision response, friction and resting behaviour.
## 14.4 Touching vegetation
- Reach towards a low branch
- Brush the leaves
- Simulate localised branch deformation
- Propagate movement through attached leaves
- Allow the branch to return naturally
- Produce synchronised rustling sounds
Use appropriate spring, damping and bending behaviour.
Avoid moving the entire tree when a single leaf is touched.
## 14.5 Additional interactions
If quality and implementation time permit:
- Run fingers along the kitchen countertop
- Move a curtain aside
- Sit on outdoor furniture
- Open a kitchen drawer
- Adjust a cushion
- Pick up a fallen leaf
Every interaction must maintain consistent physical contact and body positioning.
# 15. HUMAN VISION AND OPTICAL SIMULATION
Implement two distinct viewing modes.
## Mode A — Human Vision
Designed to simulate the sensation of physically occupying the environment.
Include:
- Natural perspective
- Realistic standing and seated eye height
- Independent head and torso orientation
- Gradual exposure adaptation
- Subtle accommodation when examining nearby objects
- Natural motion stabilisation
- Restrained peripheral effects
- Comfortable field of view
- Physiologically plausible movement
- Optional subtle blinking
Avoid exaggerated optical effects.
## Mode B — Cinematic Camera
Designed to emulate premium live-action cinematography.
Investigate the characteristics of high-end full-frame cinema cameras and lenses.
Include:
- Physically plausible focal lengths
- Adjustable aperture
- Cinematic shutter behaviour
- Realistic motion blur
- Highlight roll-off
- High dynamic range colour processing
- Subtle lens distortion
- Extremely restrained chromatic aberration
- Fine sensor noise
- Natural optical flare
- Physically plausible depth of field
- Filmic colour grading
- Smooth camera inertia
Aim for the visual character of a professionally filmed architectural short.
Avoid excessive bloom, artificial sharpening, aggressive lens effects and exaggerated depth of field.
The underlying environment must remain convincing with cinematic post-processing disabled.
# 16. ENVIRONMENTAL SIMULATION
Create an environment that feels alive even when the player remains completely stationary.
Implement:
- A coherent, spatially varying wind field
- Branches responding to wind
- Individual leaf movement
- Grass moving in subtle waves
- Curtains responding to atmospheric conditions
- Moving shadows corresponding to vegetation movement
- Occasional falling leaves
- Subtle airborne dust visible in direct sunlight
- Distant birds
- Slowly changing environmental conditions
- Minor movements in loose clothing
- Natural variations in environmental sound
Movement should follow consistent physical causes.
A gust of wind should propagate through the tree, surrounding vegetation and nearby curtains with believable timing.
Different materials should respond according to their physical properties.
Opening the glass door should influence indoor airflow.
Avoid independently looping animations that make the environment feel artificial.
# 17. SPATIAL AUDIO
Implement a high-quality environmental soundscape using spatial audio and appropriate acoustic processing.
Include:
- Gentle wind through trees
- Australian suburban bird sounds
- Distant environmental ambience
- Subtle breathing
- Clothing movement
- Sofa compression
- Footsteps on timber
- Footsteps on stone
- Footsteps on grass
- Sliding glass door mechanisms
- Contact with ceramic objects
- Movement of leaves
- Subtle room reverberation
Trigger footsteps using actual foot contact events.
Synchronise impact audio with collision events.
Simulate changes in acoustics as the player moves between environments.
Opening the glass door should progressively alter the frequency response, intensity and spatial characteristics of outdoor sounds.
Use headphones as the reference listening experience.
Do not include background music in the default interactive mode.
# 18. INTERACTIVE CONTROLS
The experience should be immediately understandable.
Keep the interface minimal and unobtrusive.
Desktop controls:
- Mouse: Look around
- WASD: Walk
- Shift: Walk faster
- E: Contextual interaction
- Space: Sit or stand
- F: Inspect object
- H: Inspect hands
- T: Check wristwatch
- C: Switch camera mode
- P: Automatic cinematic walkthrough
- F1: Toggle interface and diagnostics
- Escape: Pause or release cursor
Mobile controls where feasible:
- Touch-based camera movement
- Virtual movement joystick
- Context-sensitive interaction buttons
- Gyroscope-assisted viewing
- Adaptive rendering quality
- Landscape fullscreen mode
Hide interface elements during inactivity.
Include accessibility settings for camera movement, breathing intensity, motion blur, blinking and field of view.
# 19. DYNAMIC RELIGHTING — STRETCH GOAL
Once the baseline experience achieves exceptional visual fidelity, investigate dynamic relighting.
Allow the player to change the time of day continuously.
Explore:
- Relightable Gaussian Splatting
- Intrinsic scene decomposition
- Multiple illumination states
- Precomputed radiance transfer
- Dynamic global illumination
- Interpolated light probes
- Physically based sun movement
- Dynamic sky models
- Time-dependent reflection probes
- Hybrid static and dynamic lighting
Support the following lighting conditions where technically feasible:
- 7:00 am — Soft morning sunlight
- 12:00 pm — Bright midday conditions
- 4:30 pm — Warm afternoon lighting
- 6:30 pm — Late-afternoon golden light
- Sunset — Deep warm sunlight and long shadows
- Blue hour — Cool atmospheric lighting
- Night — Warm architectural interior lighting
Calculate solar positions using an appropriate geographical location and date.
Changing the time should affect the entire scene coherently, including shadows, indirect lighting, vegetation, reflections, sky colour, exposure, wristwatch time and interior illumination.
Do not compromise the primary afternoon experience to implement this feature.
# 20. CINEMATIC DEMONSTRATION
Produce a continuous cinematic walkthrough approximately 60 seconds long.
The sequence must run inside the actual interactive environment.
Storyboard:
0–5 seconds
Begin seated, breathing quietly, looking towards the sunlit garden.
5–10 seconds
Slowly look down at the hands resting on the thighs. Move the fingers slightly.
10–15 seconds
Raise the wrist and check the mechanical watch.
15–20 seconds
Look towards the garden, lean forwards and stand up naturally.
20–27 seconds
Walk across the wooden floor through moving patches of sunlight.
27–34 seconds
Reach towards the glass door and slide it open.
34–40 seconds
Step outside as exposure and environmental audio adapt.
40–47 seconds
Walk across the grass towards the olive tree.
47–52 seconds
Reach towards a branch and touch its leaves.
52–56 seconds
Look up through the foliage towards the blue sky.
56–60 seconds
Turn around and reveal the house from the garden.
The demonstration must feature:
- Continuous camera movement
- No scene cuts
- No hidden teleportation
- No prerecorded video backgrounds substituting for explorable geometry
- No artificial transitions concealing rendering problems
- No visible diagnostic interface
- Natural human pacing
The user should be able to interrupt the cinematic sequence at any moment and immediately take control from the current physical position, pose, grip and momentum.
Export a high-quality 4K recording of the sequence.
Also provide an unedited real-time recording demonstrating actual interactive performance.
# 21. PERFORMANCE ENGINEERING
Target the following specifications:
- Interactive desktop resolution: 1920 × 1080 or higher
- Interactive performance: 30–60 FPS
- Cinematic export: 3840 × 2160
- Primary graphics API: WebGPU
- Native platform: Apple Silicon
- Browser compatibility: Chrome, Edge and Safari where supported
- Mobile: Adaptive quality where feasible
- Movement: Full six degrees of freedom
- Loading: Progressive streaming
- Camera transitions: Continuous
Investigate:
- GPU-driven rendering
- Gaussian compression
- Hierarchical level of detail
- Frustum culling
- Occlusion culling
- Mesh optimisation
- Texture compression
- Virtual texturing
- Asset streaming
- GPU-based sorting
- Tile-based rendering
- Dynamic resolution scaling
- Temporal reconstruction
- Shader optimisation
- Memory management
- Asynchronous asset decoding
- WebAssembly SIMD
- Worker-based processing
Provide at least four quality modes:
- Performance
- Balanced
- Ultra
- Cinematic
Cinematic mode may operate below real-time frame rates to produce maximum-quality recordings.
Preserve physical behaviour across rendering quality presets.
Clearly distinguish real-time performance from offline or accumulated rendering.
Benchmark on available hardware and report measured results, including frame-time distributions, memory consumption and loading times.
# 22. AUTONOMOUS MULTI-AGENT DEVELOPMENT
Use specialised agents working in parallel wherever this improves quality or development speed.
Organise responsibilities across:
1. Technical director
2. Neural rendering researcher
3. Custom graphics engine engineer
4. Gaussian Splatting specialist
5. Lighting and colour science specialist
6. Architectural artist
7. Material specialist
8. Vegetation specialist
9. Human anatomy and character artist
10. Biomechanics and animation specialist
11. Physics simulation engineer
12. Independent physics validation engineer
13. Cinematographer
14. Spatial audio engineer
15. Performance engineer
16. Independent visual critic
17. QA and regression testing engineer
Use independent reviewers who have not participated in the implementation of the components they are evaluating.
Encourage criticism and experimentation.
Maintain a shared technical specification and consistent world coordinate system, material conventions, physical units and lighting model.
Resolve integration issues continuously.
# 23. MANDATORY PHYSICS VALIDATION
Physical correctness is an independent release requirement.
A high visual evaluation score cannot compensate for a significant physics failure.
Run the following tests at normal speed, quarter speed and frame by frame.
Inspect both first-person and external diagnostic camera views.
Treat numerical tolerances as initial engineering targets and justify changes against physical scale and reference footage.
TEST 1 — Sitting and standing
Repeat the complete sitting and standing transition.
Measure foot displacement during planted phases.
Target less than 1 cm of unintended planted-foot drift, excluding intentional pivots and rolling.
Verify weight transfer, cushion compression, support contacts and continuous camera movement.
TEST 2 — Door interaction
Grab the handle from different positions and angles.
Track the locked hand position relative to the handle.
Target less than 5 mm of unintended grip drift.
Verify that the hand reaches the handle before the panel moves.
Check for finger penetration, arm stretching and incorrect joint rotation.
TEST 3 — Interrupted door movement
Reverse the direction of the door halfway through opening it.
Release it and walk away.
Verify realistic inertia, friction, damping and end stops.
Check consistency between geometry, shadows, collisions, reflections and sound.
TEST 4 — Doorway collision
Attempt to walk through the closed door.
Repeat with partially open and fully open configurations.
Approach diagonally, backwards and sideways.
The player must only pass through openings that provide sufficient physical clearance.
TEST 5 — Mug release
Release the mug above the table while moving sideways.
Validate its trajectory against initial velocity and gravity until first contact.
Inspect rotation, collision response, friction and settling behaviour.
Check for unexplained energy gain, sinking or persistent jitter.
TEST 6 — Physical parameter sensitivity
Change individual physical parameters and verify that the resulting movement changes accordingly.
Increase the sliding door mass while maintaining the same applied force.
Adjust branch damping and observe oscillation decay.
Verify that the rendered behaviour genuinely responds to the physical simulation.
TEST 7 — Vegetation interaction
Touch a branch and release it.
Check local deformation, propagation through attached leaves and natural decay towards the wind-driven state.
Compare against a nearby untouched branch.
TEST 8 — Interrupted animation
Take control during standing, grasping, walking and crossing the doorway.
Verify that no physical state resets, unwanted teleportation, momentum loss or duplicated body parts occur.
TEST 9 — Frame-rate independence
Replay identical timestamped inputs at 30, 60 and 120 rendered FPS using the same physics timestep.
Compare trajectories, contact timing and final positions.
Investigate any meaningful divergence.
Clearly distinguish simulated rendering cadences from measured device performance.
For every test, record:
- Inputs
- Expected physical behaviour
- Observed behaviour
- Maximum relevant error
- Pass or failure status
- Supporting replay or diagnostic evidence
A visible failure in any essential physical interaction prevents the project from being described as physically complete.
# 24. AUTONOMOUS VISUAL EVALUATION
This is one of the most important requirements of the entire project.
Do not evaluate progress exclusively by reading code, inspecting geometry counts or confirming that the application runs.
You must repeatedly render and visually inspect the actual experience.
## 24.1 Photographic ground truth
Before implementation, collect a curated visual reference set containing real photographs and footage of:
- Luxury Australian homes
- Contemporary living rooms
- Afternoon architectural lighting
- Open-plan interiors
- Olive trees
- Residential gardens
- Natural human hands
- First-person walking footage
- Sitting and standing movements
- Human interaction with everyday objects
Use references to evaluate composition, physical plausibility, material response, lighting and movement.
## 24.2 Fixed evaluation positions
Create automated camera checkpoints covering at least:
1. Initial seated viewpoint
2. Looking down at the hands
3. Inspecting the wristwatch
4. Looking across the living room
5. Inspecting sofa fabric
6. Looking towards the kitchen
7. Inspecting the stone countertop
8. Looking through the glass doors
9. Holding the partially open door
10. Standing directly across the doorway boundary
11. Looking back into the house
12. Inspecting the grass
13. Inspecting the tree trunk
14. Looking through the foliage
15. Inspecting a hand touching a branch
16. Viewing the entire house from the garden
Introduce additional random viewpoints to identify weaknesses outside the intended cinematic route.
## 24.3 Iteration loop
For every significant iteration:
1. Build and execute the application.
2. Capture high-resolution screenshots from all evaluation positions.
3. Record a continuous interactive walkthrough.
4. Record slow-motion physical interactions.
5. Inspect screenshots and video frames visually.
6. Compare the results against real photographic references.
7. Ask independent visual critics to identify signs of computer generation.
8. Ask independent physics critics to identify implausible movement.
9. Identify the five most significant remaining sources of artificiality.
10. Rank proposed improvements by expected visual impact.
11. Implement targeted improvements.
12. Render the same views again.
13. Compare the new results with previous iterations.
14. Run regression tests.
15. Retain improvements and revert regressions.
16. Repeat.
Explicitly inspect temporal consistency.
A scene that appears photographic in a still image but breaks down during movement has failed a central requirement.
## 24.4 Visual evaluation rubric
Lighting and global illumination: 18%
Materials and surface realism: 14%
Geometry and environmental detail: 10%
Human anatomy and hands: 12%
Human movement and biomechanics: 10%
Vegetation and environmental life: 8%
Camera and optical realism: 8%
Temporal and spatial consistency: 8%
Physical interaction quality: 5%
Overall photographic believability: 7%
Total: 100%
Target a visual quality score of at least 9.5/10.
Treat this as an aspirational evaluation target.
Scores must be supported by visual evidence, documented weaknesses and reproducible comparisons.
Keep the mandatory physics acceptance criteria independent of the weighted visual score.
Do not inflate scores simply to satisfy completion criteria.
# 25. THE PHOTOGRAPHIC TURING TEST
Attempt to determine whether an observer can distinguish the simulation from reality.
Where possible, prepare a blind evaluation containing a random mixture of:
- Real architectural photographs
- Real first-person footage
- Rendered screenshots
- Rendered walkthrough sequences
- Close-up material comparisons
- Human hand interactions
Use independent evaluators.
Ask them:
- Which images are computer-generated?
- Which images are real?
- How confident are you?
- What visual evidence informed your decision?
- At what point during the video did you suspect it was rendered?
- Which details most strongly revealed the simulation?
- Which movements appeared physically incorrect?
Use their findings to guide subsequent iterations.
Pay particular attention to:
- Uniform surface roughness
- Excessively clean environments
- Incorrect shadow contact
- Unnatural hand movement
- Perfectly straight edges
- Repeated textures
- Incorrect reflections
- Artificial camera movement
- Floating objects
- Weightless interactions
- Incorrect inertia
- Sliding feet
- Vegetation repetition
- Incorrect exposure adaptation
- Missing secondary motion
- Inconsistent lighting
- Gaussian reconstruction artefacts
- Temporal instability
Document actual evaluation results.
Distinguish automated visual criticism from independent human evaluation.
Do not claim that human observers were fooled unless a genuine human evaluation was conducted.
# 26. DEVELOPMENT MILESTONES
Implement the project progressively while maintaining a working application throughout development.
MILESTONE 1 — Research and feasibility
- Research contemporary rendering techniques.
- Establish visual references.
- Evaluate available hardware and software.
- Investigate available assets and reconstruction pipelines.
- Compare potential rendering architectures.
MILESTONE 2 — Gaussian Splatting experiment
- Implement a representative doorway scene.
- Compare conventional rendering against genuine 3DGS.
- Evaluate hybrid compositing.
- Test portal-based rendering.
- Select the preferred architecture using measured results.
MILESTONE 3 — Physical prototype
- Establish consistent physical units.
- Implement the simulation timestep.
- Implement basic collision geometry.
- Prototype body movement.
- Prototype door interaction.
- Prototype mug handling.
- Develop physical diagnostics and replay tests.
MILESTONE 4 — Photorealistic interior
- Build the living room.
- Establish architectural composition.
- Develop materials.
- Implement lighting.
- Produce a high-quality reference render.
- Iterate until the interior is convincing.
MILESTONE 5 — Exterior environment
- Build the garden.
- Develop the olive tree.
- Implement vegetation.
- Implement sky and atmospheric lighting.
- Establish convincing natural materials.
MILESTONE 6 — Hybrid rendering integration
- Integrate the selected Gaussian representations.
- Implement conventional geometry compositing.
- Establish consistent depth and lighting.
- Implement seamless indoor-to-outdoor transitions.
- Verify unrestricted movement.
MILESTONE 7 — Human embodiment
- Implement the articulated human body.
- Develop photorealistic hands.
- Implement breathing.
- Implement clothing.
- Develop sitting and standing transitions.
- Implement walking and balance.
MILESTONE 8 — Physical interactions
- Implement wristwatch inspection.
- Implement sliding door interaction.
- Implement object manipulation.
- Implement vegetation interaction.
- Resolve collision and contact errors.
- Repeat all physical validation tests.
MILESTONE 9 — Cinematic realism
- Refine camera behaviour.
- Implement exposure adaptation.
- Implement environmental audio.
- Improve environmental movement.
- Develop the cinematic walkthrough.
MILESTONE 10 — Performance engineering
- Optimise GPU performance.
- Optimise scene streaming.
- Reduce memory consumption.
- Implement quality presets.
- Benchmark interactive performance.
- Test browser compatibility.
MILESTONE 11 — Autonomous quality refinement
- Perform repeated visual evaluation.
- Conduct independent criticism.
- Compare against photographic references.
- Validate physical accuracy.
- Resolve the most perceptible remaining weaknesses.
- Repeat until improvements become negligible or a genuine technical limitation is reached.
MILESTONE 12 — Final demonstration
- Produce the playable browser experience.
- Export the cinematic video.
- Record actual interactive gameplay.
- Capture final screenshots.
- Produce technical documentation.
- Document evaluation results and limitations.
Do not stop between milestones to request routine approval.
Continue autonomously, making informed engineering and artistic decisions.
# 27. CONSTRAINTS AND INTEGRITY
The following requirements are mandatory:
- The environment must be genuinely interactive and three-dimensional.
- The player must be able to deviate from the cinematic path.
- The user must have continuous control over viewing direction.
- The experience must support genuine spatial movement and parallax.
- The environment must remain coherent when viewed from unexpected angles.
- All required interactions must operate within the actual playable experience.
- Physics and visual representations must remain spatially consistent.
- Screenshots must originate from the implemented application.
- Cinematic recordings must accurately represent the implemented scene.
- Offline-enhanced results must be distinguished from real-time results.
- Existing assets and research implementations must be appropriately licensed and credited.
- Do not substitute generated concept images for actual implementation.
- Do not conceal rendering failures through selective framing.
- Do not fabricate performance measurements.
- Do not fabricate physical accuracy measurements.
- Do not fabricate visual evaluation results.
- Do not claim that a rendering technique was implemented unless it genuinely was.
- Do not settle for a generic architectural WebGL demonstration.
If computational resources, asset availability or platform limitations prevent a particular approach, investigate alternatives and continue making progress.
Document genuine limitations and the engineering decisions taken to address them.
# 28. FINAL DELIVERABLES
Provide the following.
INTERACTIVE EXPERIENCE
- Fully playable browser-based application
- Complete first-person controls
- Human embodiment
- Physical interactions
- Automatic cinematic walkthrough
- Multiple quality settings
- Fullscreen presentation mode
- Mobile support where feasible
SOURCE CODE
- Complete source code
- Custom rendering engine
- Physics simulation systems
- Custom mathematical functions and solvers
- GPU shaders
- Asset-processing pipeline
- Gaussian Splatting pipeline where implemented
- Animation and biomechanics systems
- Physical validation tests
- Diagnostic and replay tools
- Build scripts
- Local execution instructions
- Browser deployment instructions
- Native Apple Silicon build where implemented
- Dependency and asset licensing information
VISUAL MATERIAL
- A 45–60 second cinematic 4K video
- An unedited interactive gameplay recording
- At least 16 high-resolution screenshots
- Close-up material demonstrations
- Human animation demonstrations
- Slow-motion physical interaction demonstrations
- Gaussian Splatting comparison
- Before-and-after iteration comparisons
- A rendering breakdown showing the contribution of individual techniques
TECHNICAL DOCUMENTATION
- Architecture overview
- Research findings
- Rendering techniques considered
- Rendering techniques implemented
- Physics architecture
- Physical assumptions and parameter choices
- Rejected approaches and reasons
- Performance benchmarks
- Memory consumption
- Physical validation results
- Visual evaluation results
- Known limitations
- Recommended future improvements
- Detailed development history so another AI agent can continue the project
# 29. FINAL INSTRUCTIONS
Treat this as an ambitious computer graphics, computational physics and engineering research project.
You have substantial creative and technical freedom.
You may develop custom algorithms, implement an entire C++ renderer, write your own physics functions, combine recent research techniques, create new rendering pipelines, generate procedural assets, reconstruct environments, train neural representations and discard approaches that fail to meet the required quality.
Use the available computational resources intelligently.
Spend meaningful time on experimentation and visual refinement.
Do not optimise for completing the task as quickly as possible.
Optimise for producing the most visually convincing and physically accurate experience achievable with the available resources.
If the environment is too large to achieve the desired quality, reduce its size while preserving the complete experience.
If the human interactions are unconvincing, improve their animation, anatomy and physical grounding.
If a rendering technique introduces visible artefacts, replace it or develop a better hybrid solution.
If movement looks artificial, investigate the underlying biomechanics, physical constraints, forces, inertia and timing.
If the scene looks impressive but recognisably computer-generated, identify exactly why and continue improving it.
During every iteration, ask yourself:
What is the first visual detail that reveals this is computer-generated?
What is the first movement that reveals this is a simulation?
What physical behaviour would a real person immediately recognise as incorrect?
Fix those details.
Then ask the same questions again.
Continue until further meaningful progress is prevented by demonstrated technical limitations, available resources or achievement of the desired photographic and physical quality.
THE FINAL TEST
Pause halfway through opening the glass door.
Look down at your hand.
Release the handle.
Watch the door respond to its remaining momentum.
Turn around.
Walk back across the room.
Sit down on the sofa.
Look towards the garden again.
The hand, the door, the shadows, the reflections, the furniture, the clothing and the human body must all agree on what just happened.
The ultimate goal is to create something that makes the viewer say:
"Wait… I thought this was a video. You're telling me I can actually walk around inside it?"
Begin by researching the most promising technical approaches, establishing photographic references, evaluating 3D Gaussian Splatting and designing the rendering and physics architecture.
Then proceed autonomously through implementation, testing, visual evaluation, physical validation and iterative refinement until the complete experience is delivered.
