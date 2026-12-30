// Coherent advected wind. Pure function of position and the 4 floats published as RenderState.gustPhase.
// phase[0],phase[1] : advected offset (m) of the gust pattern in x and z, wrapped to [0,64)
// phase[2]          : mean speed (m/s) of the moment
// phase[3]          : turbulence time (s), wrapped to [0,64)
// All spatial wave numbers are integers times 2*pi/64 so the wraps are seamless. Port line by line to WGSL.
#pragma once
#include <math.h>
#define WIND_K 0.0981747704f  // 2*pi/64
static const float WIND_DX = 0.94f,
                   WIND_DZ = 0.341f;  // blows from the SW: the Fremantle Doctor, facade azimuth 295
static inline float gustAt(float x, float z, const float ph[4]) {  // 0.35 .. 1.9 multiplier
    float X = (x - ph[0]) * WIND_K, Z = (z - ph[1]) * WIND_K, T = ph[3] * WIND_K;
    float g = 0.45f * sinf(3 * X + Z + 0.7f) + 0.30f * sinf(5 * X - 3 * Z + 2.0f * T + 2.1f) +
              0.22f * sinf(9 * X + 4 * Z - 3.0f * T + 4.0f) + 0.13f * sinf(14 * X - 11 * Z + 7.0f * T + 1.1f);
    float m = 1.0f + 0.62f * g + 0.18f * g * g;
    return m < 0.35f ? 0.35f : m;
}
static inline void windAt(float x, float y, float z, const float ph[4], float out[3]) {
    float hh = (y + 0.3f) / 3.5f;
    hh = hh < 0.05f ? 0.05f : (hh > 1.6f ? 1.6f : hh);
    float prof = 0.45f + 0.55f * sqrtf(hh);
    float s = ph[2] * gustAt(x, z, ph) * prof;
    float X = (x - ph[0]) * WIND_K, Z = (z - ph[1]) * WIND_K, T = ph[3] * WIND_K;
    float cx = 0.22f * sinf(11 * X + 7 * Z + 5 * T) +
               0.12f * sinf(19 * X - 13 * Z - 9 * T + 1.7f);  // lateral turbulence
    float cy = 0.12f * sinf(13 * X - 9 * Z + 8 * T + 0.6f) + 0.07f * sinf(23 * X + 17 * Z - 12 * T);
    out[0] = s * (WIND_DX - WIND_DZ * cx);
    out[1] = s * cy;
    out[2] = s * (WIND_DZ + WIND_DX * cx);
}
// Indoor air: only what comes through the opening, spreading and decaying into the room
static inline float indoorFactor(float x, float z, float doorS) {
    if (z <= -0.15f)
        return 1.0f;
    float o = doorS / 2.85f;
    float d = z + 0.15f;
    float c = (-3.0f + doorS * 0.5f);
    float dx = (x - c) / (0.6f + doorS * 0.5f + 0.35f * d);
    return 0.62f * sqrtf(o) * expf(-d * 0.55f) / (1.0f + dx * dx);
}
