// Static colliders (metres) for the SPEC layout, plus the sliding door and the touchable branches.
#pragma once
#include "pmath.h"
#include "terrain.h"
struct Box {
    V3 lo, hi;
};
static const Box BOXES[] = {
    {{-7.3f, -1, -0.25f}, {-3.0f, 2.90f, 0}},    // facade left (extended to the side fence)
    {{3.0f, -1, -0.25f}, {7.3f, 2.90f, 0}},      // facade right
    {{-3.0f, 2.70f, -0.25f}, {3.0f, 2.95f, 0}},  // lintel
    {{-5.75f, -1, 0}, {-5.5f, 2.90f, 7.25f}},
    {{5.5f, -1, 0}, {5.75f, 2.90f, 7.25f}},
    {{-5.75f, -1, 7.0f}, {5.75f, 2.90f, 7.25f}},   // walls
    {{0, 0, -0.1875f}, {3.0f, 2.70f, -0.1325f}},   // fixed glass panel in its frame
    {{-2.30f, 0, 3.85f}, {0.30f, 0.43f, 4.80f}},   // sofa seat
    {{-2.30f, 0, 4.55f}, {0.30f, 0.82f, 4.80f}},   // sofa back rest
    {{-1.65f, 0, 2.60f}, {-0.35f, 0.36f, 3.30f}},  // coffee table
    {{2.0f, 0, 4.125f}, {4.6f, 0.92f, 5.075f}},    // island
    {{1.2f, 0, 6.4f}, {5.5f, 2.90f, 7.0f}},        // tall cabinetry
    {{-7.1f, -1, -10.35f}, {-7.0f, 1.90f, -0.25f}},
    {{7.0f, -1, -10.35f}, {7.1f, 1.90f, -0.25f}},
    {{-7.1f, -1, -10.35f}, {7.1f, 1.90f, -10.25f}},  // fence
    {{-2.75f, 0.24f, 6.56f}, {0.45f, 0.66f, 7.0f}},  // wall cabinet
    {{-5.5f, 0, 1.55f}, {-5.02f, 0.40f, 6.0f}},      // travertine bench
    {{-4.06f, 0, 2.22f}, {-3.38f, 0.84f, 2.88f}},    // lounge chair
    {{-5.20f, 0, 0.68f}, {-4.66f, 1.30f, 1.22f}},    // planter
    {{2.35f, 0, 3.80f}, {2.69f, 0.67f, 4.14f}},
    {{3.10f, 0, 3.85f}, {3.44f, 0.67f, 4.19f}},
    {{3.89f, 0, 3.76f}, {4.23f, 0.67f, 4.10f}},  // stools
    {{4.72f, 0, 0.36f}, {5.24f, 0.42f, 0.88f}},
    {{3.15f, -0.05f, -0.89f}, {3.69f, 0.42f, -0.35f}},  // indoor tree, terrace pot
};
static const int NBOX = sizeof(BOXES) / sizeof(BOXES[0]);
enum { BOX_SEAT = 7, BOX_BACK = 8, BOX_TABLE = 9, BOX_ISLAND = 10 };
static const V3 TRUNK = {-3.3f, -0.05f, -5.2f};
static const float TRUNK_R = 0.17f;
static const float DOOR_SMAX = 2.85f, HANDLE_X0 = -2.97f, HANDLE_Z = -0.02f, HANDLE_R = 0.011f,
                   HANDLE_Y = 1.05f;
static inline Box doorBox(float s) {
    Box b = {{-3.05f + s, 0.012f, -0.1075f}, {s, 2.70f, -0.0525f}};
    return b;
}
static const int NBRANCH = 8;
struct BranchDef {
    V3 base, tip;
    float hz, zeta, mass;
};
static const BranchDef BRANCHES[NBRANCH] =
    {  // the tree must carry twigs whose rest tips are here (SPEC: lowest tip near -2.2,1.45,-4.1)
        {{-2.95f, 2.05f, -4.75f}, {-2.20f, 1.45f, -4.10f}, 1.55f, .085f, .060f},
        {{-3.10f, 2.15f, -4.60f}, {-2.62f, 1.66f, -3.72f}, 1.75f, .09f, .050f},
        {{-2.75f, 2.20f, -4.95f}, {-1.85f, 1.72f, -4.50f}, 1.60f, .08f, .055f},
        {{-3.35f, 2.20f, -4.55f}, {-3.10f, 1.70f, -3.60f}, 1.85f, .09f, .045f},
        {{-2.70f, 2.10f, -5.25f}, {-1.75f, 1.60f, -5.05f}, 1.50f, .085f, .060f},
        {{-2.95f, 2.35f, -4.70f}, {-2.40f, 1.98f, -3.88f}, 1.95f, .09f, .040f},
        {{-3.65f, 2.15f, -4.65f}, {-3.68f, 1.74f, -3.62f}, 1.70f, .085f, .050f},
        {{-2.75f, 2.25f, -5.55f}, {-1.95f, 1.88f, -5.80f}, 1.80f, .09f, .045f}};
// 2D push-out of a vertical disc; returns true and accumulates the push when touching
static inline bool pushDisc(V3& p, float r, const Box& b, V3* n) {
    float cx = clampf(p.x, b.lo.x, b.hi.x), cz = clampf(p.z, b.lo.z, b.hi.z), dx = p.x - cx, dz = p.z - cz,
          d2 = dx * dx + dz * dz;
    if (d2 >= r * r)
        return false;
    V3 q = p;
    if (d2 > 1e-10f) {
        float d = sqrtf(d2);
        q.x = cx + dx / d * r;
        q.z = cz + dz / d * r;
        *n = v3(dx / d, 0, dz / d);
    } else {
        float a = p.x - b.lo.x, c = b.hi.x - p.x, e = p.z - b.lo.z, f = b.hi.z - p.z,
              m = minf(minf(a, c), minf(e, f));
        if (m == a) {
            q.x = b.lo.x - r;
            *n = v3(-1, 0, 0);
        } else if (m == c) {
            q.x = b.hi.x + r;
            *n = v3(1, 0, 0);
        } else if (m == e) {
            q.z = b.lo.z - r;
            *n = v3(0, 0, -1);
        } else {
            q.z = b.hi.z + r;
            *n = v3(0, 0, 1);
        }
    }
    p = q;
    return true;
}
