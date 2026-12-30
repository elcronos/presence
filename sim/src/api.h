// PRESENCE simulation C API. The single source of truth for all moving state.
// All floats are little-endian f32 in WASM memory. Pointers stay valid after sim_init.
#pragma once
#include <stdint.h>
#ifdef __EMSCRIPTEN__
#include <emscripten/emscripten.h>
#define API extern "C" EMSCRIPTEN_KEEPALIVE
#else
#define API extern "C"
#endif

enum Button : uint32_t {  // held-state bits in sim_input
    B_FWD = 1,
    B_BACK = 2,
    B_LEFT = 4,
    B_RIGHT = 8,
    B_FAST = 16,
    B_INTERACT = 32,
    B_SIT = 64,
    B_INSPECT = 128,
    B_HANDS = 256,
    B_WATCH = 512
};
// Body meshes in body.bin are bound to these bones, in the order written in bones.json by
// pipeline/export_body.py
static const int MAX_BONES = 80;

struct RenderState {  // interpolated between the last two physics steps
    float eyePos[3];
    float eyeQuat[4];           // camera, from the head bone; looks along local -Z
    float bone[MAX_BONES][16];  // skinning matrices (world * inverse bind)
    float doorS, doorV;         // slide travel m, velocity m/s
    float mugPos[3];
    float mugQuat[4];     // origin = centre of the mug's base
    float watchSeconds;   // simulated local time of day, seconds
    float breath;         // lung volume 0..1
    float cushion[3];     // seat compression (m) under pelvis, left thigh, right thigh
    float cushionPos[9];  // their contact points
    float windDir[2];
    float windSpeed;     // at the tree, m/s
    float gustPhase[4];  // spatial gust field parameters, see wind.h
    float branch[8][8];  // touchable branches: tip displacement xyz, twist, tip velocity xyz, contact flag
    float focusDist;     // accommodation distance m
    float simTime;
    uint32_t mode;           // 0 seated,1 standing up,2 standing/walking,3 sitting down
    uint32_t action;         // 0 none,1 watch,2 door,3 mug,4 leaves,5 hands
    uint32_t eventCount;     // see Event
    uint32_t contextAction;  // what E would do now, same codes as action
    // --- appended by the simulation (offsets of every field: web/sim/layout.json)
    float cineTime;       // seconds into the cinematic, -1 when it is not running
    uint32_t standPhase;  // 1..13 phase of the sit-to-stand cycle
    float footLoad[2];    // left, right share of body weight
    float grip;           // hand force on the door handle, N, signed along +X
};
// Conventions: yawDelta > 0 turns left (about +Y), pitchDelta > 0 looks up. yaw 0 faces the garden (-Z).
// E (B_INTERACT): hold on the door handle or a branch; press to take the mug, press again to put it down on a
// reachable surface or, away from any surface, to let it go. B_SIT toggles; moving while seated also stands
// up.
enum SimParam {
    P_DOOR_MASS = 0,
    P_DOOR_STATIC = 1,
    P_DOOR_ROLLING = 2,
    P_DOOR_VISCOUS = 3,
    P_HAND_FMAX = 4,
    P_MUG_MASS = 5,
    P_MUG_FRICTION = 6,
    P_MUG_RESTITUTION = 7,
    P_BRANCH_DAMPING = 8,
    P_BRANCH_STIFFNESS = 9,
    P_WIND_MEAN = 10,
    P_CLOTH_AIR = 11,
    P_BODY_NOISE = 12,
    P_GRAVITY = 13
};  // 8,9,11,12 are multipliers
struct Event {
    uint32_t type;
    uint32_t material;
    float pos[3];
    float strength;
    float time;
    uint32_t pad;
};
// type: 1 footstep 2 door-roll 3 door-stop 4 door-grab 5 mug-impact 6 leaf-touch 7 sofa 8 cloth 9 breath-in
// 10 breath-out material: 1 timber 2 stone 3 grass 4 ceramic 5 metal 6 fabric

API void sim_init(uint32_t seed);
API void sim_input(
    uint32_t buttons, float yawDelta,
    float pitchDelta);  // look deltas in radians, spread over the steps of the next sim_advance
API void sim_advance(
    double dtSeconds);  // accumulates, runs whole 1/120 s steps, then interpolates; clamps stalls to 0.25 s
API RenderState* sim_state();
API Event* sim_events();  // eventCount events (at most 64) raised by the last sim_advance
API float* sim_curtain(int which, int* nx, int* ny);  // xyz grid
API void sim_param(int id, float value);  // physical parameter overrides, for test 6 and accessibility
API void sim_cinematic(int on);  // plays inputs through the same controller; any user input cancels it
API int sim_snapshot(uint8_t* out, int cap);  // returns the byte size; writes only when cap is large enough
API void sim_restore(const uint8_t* in, int n);  // replay
API float* sim_debug(int* count);  // line list, 6 floats per vertex (xyz rgb); *count = number of vertices
API const float* sim_branches(
    int* count);  // 8 floats per branch: rest base xyz, rest tip xyz, natural frequency Hz, tip mass kg
