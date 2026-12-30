// Ground height (m) as a pure function of runtime x,z. No tables: port line by line to WGSL / Python.
// 0 indoors, 0.012 on the sill, -0.02 on the limestone terrace, lawn mean -0.05 with +-0.03 relief.
#pragma once
#include <math.h>
static inline float lawnHeight(float x, float z) {
    float a = 0.0115f * sinf(0.83f * x + 0.47f * z + 1.3f) + 0.0085f * sinf(-0.61f * x + 1.21f * z + 0.4f) +
              0.0055f * sinf(2.17f * x + 1.33f * z + 2.1f) + 0.0030f * sinf(-3.1f * x + 3.7f * z + 5.2f);
    float t = (-3.0f - z) / 0.35f;
    t = t < 0 ? 0 : (t > 1 ? 1 : t);
    t = t * t * (3 - 2 * t);  // relief fades in from the terrace edge
    return -0.05f + a * t;
}
static inline float terrainHeight(float x, float z) {
    if (z >= 0.0f)
        return 0.0f;
    if (z > -0.25f)
        return (x > -3.0f && x < 3.0f) ? 0.012f : 0.0f;
    if (z > -3.0f)
        return -0.02f;
    return lawnHeight(x, z);
}
static inline int terrainMaterial(float x, float z) {
    return z >= 0 ? 1 : (z > -0.25f ? 5 : (z > -3.0f ? 2 : 3));
}  // codes of Event.material
