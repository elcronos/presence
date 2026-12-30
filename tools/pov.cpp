// Builds the first-person clip from the layers made by pipeline/env/pov.py. The still room is redrawn for
// every frame from path-traced key frames lifted to surfaces by their depth; the sun's direct light is added
// where the visitor does not block it, the visitor goes on top, then the view transform. pov dir keyW fovKey
// W fov lut.rgb firstFrame lastFrame step < poses.txt > rgb24.   poses: first line nKeys nFrames sub, then
// keys (t eye3 R9), then frames (ev, sub x (eye3 R9))
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <string>
#include <thread>
#ifdef __F16C__
#include <immintrin.h>
#endif
#include <mutex>
#include <condition_variable>
#include <algorithm>
#include <cstring>
using namespace std;
typedef vector<float> F;
typedef _Float16 h16;
struct Pose {
    float e[3], R[9];
};
struct Key {
    vector<uint8_t> e, be, bw;
    F b0, b1;
    float t;
    Pose p;
    vector<h16> c, s;
    F z;
    vector<uint8_t> q, w;
};
static vector<Key> key, back_;
static int kW, kH, W, H, S;
static float kf, f;
static vector<uint16_t> lut;
static string dir;
struct Fr {
    float t, ev, lid;
    vector<Pose> p;
};
static vector<Fr> fr;
struct Buf {
    F z, u, v;
    vector<uint8_t> q;
    const int* need = nullptr;
    void reset(size_t n) {
        z.assign(n, 1e9f);
        u.resize(n);
        v.resize(n);
        q.assign(n, 0);
    }
};
static thread_local float wt = 0;
static bool windy = false;
static const float SUN[3] = {-.40777f, .57424f, -.70991f},
                   SUN_E[3] = {22.f, 18.6f,
                               14.6f};  // direction and strength, the same as in pipeline/env/look.py
// One breeze for everything that can move. It arrives from the sea side, travels across the garden, and each
// kind of plant answers by its own stiffness. c: 7 is the plant indoors: leaves like the others, but no wind
// reaches it. 1 olive leaves, 2 olive wood, 3 shrubs, 4 trees beyond the fence, 5 curtains. 6, the lawn,
// stays still: mown grass hardly moves, and a flutter made it ripple like cloth. P: metres, y up.
static void breeze(int c, const float* P, float t, float* d) {
    float a = P[0] * .86f + P[2] * .5f,
          g = .5f + .28f * sinf(.62f * t - a * .42f + 1.1f) + .22f * sinf(1.07f * t - a * .61f + 3.7f);
    g = max(0.f, g);  // gusts pass at about 1.6 m/s
    auto sw = [&](float w, float k, float p) {
        return sinf(w * t - a * k + p) + .5f * sinf(w * 1.63f * t - P[1] * 1.3f * k - P[2] * k + p * 2.1f);
    };
    float amp = 0, fl = 0;
    switch (c) {
        case 1:
        case 2: {
            float h = max(0.f, P[1] - 1.2f) / 3.f;
            amp = .020f * h * h;
            fl = c == 1 ? .0052f : 0;
            break;
        }
        case 3:
            amp = .016f * clamp(P[1] / 1.2f, 0.f, 1.f);
            fl = .0030f;
            break;
        case 4:
            amp = .050f * clamp((P[1] - 1.f) / 5, 0.f, 1.f);
            fl = .012f;
            break;
        case 5: {
            float h = clamp((2.6f - P[1]) / 2.6f, 0.f, 1.f);
            amp = .017f * h * h;
            break;
        }
        default:
            d[0] = d[1] = d[2] = 0;
            return;
    }
    float s = sw(c == 4   ? 1.3f
                 : c == 5 ? .95f
                          : 2.05f,
                 c == 4 ? .35f : .55f, 0),
          q = sw(c == 5 ? 1.2f : 2.6f, .8f, 1.9f);
    d[0] = amp * g * (.55f + .45f * s);
    d[1] = -amp * g * .18f * s;
    d[2] = amp * g * (c == 5 ? .9f * s : .38f * q);
    if (fl > 0) {
        float u = P[0] * (c == 4 ? 3.f : 21.f), v = P[1] * (c == 4 ? 3.f : 19.f),
              w = P[2] * (c == 4 ? 3.f : 20.f), k = fl * (.25f + .95f * g);
        d[0] += k * sinf(6.1f * t + u + 1.7f * sinf(v * .7f));
        d[1] += k * .9f * sinf(7.3f * t + v + 1.3f * sinf(w * .6f));
        d[2] += k * .7f * sinf(5.2f * t + w + u * .5f);
    }
}
// marks every cell between four key pixels: 0 one surface, 1 a shallow step, 2 an outline. A surface seen at
// a shallow angle also steps, but its neighbours step with it: that is no outline, and leaving it out makes
// pinholes
static const int BL = 32;  // the key picture is handled in blocks of 32 cells, so whole blocks outside the
                           // view or behind finished parts are passed over
static void blocks(Key& k) {
    int bw = (kW - 1 + BL - 1) / BL, bh = (kH - 1 + BL - 1) / BL;
    k.b0.assign(bw * bh, 1e9f);
    k.b1.assign(bw * bh, 0.f);
    k.be.assign(bw * bh, 0);
    k.bw.assign(bw * bh, 0);
    for (int v = 0; v < bh; v++)
        for (int u = 0; u < bw; u++) {
            size_t j = (size_t)v * bw + u;
            for (int y = v * BL; y <= min(v * BL + BL, kH - 1); y++)
                for (int x = u * BL; x <= min(u * BL + BL, kW - 1); x++) {
                    size_t i = (size_t)y * kW + x;
                    k.b0[j] = min(k.b0[j], k.z[i]);
                    k.b1[j] = max(k.b1[j], k.z[i]);
                    k.be[j] |= k.e[i];
                    if (!k.w.empty())
                        k.bw[j] |= k.w[i] != 0;
                }
        }
}
static int leaf(int c) {
    return c == 1 || c == 3 || c == 4 || c == 7;
}  // foliage: a gap between two leaves is never a fold to be stretched over
static void steps(Key& k) {
    k.e.assign((size_t)kW * kH, 0);
    vector<thread> th;
    for (int w = 0; w < 4; w++)
        th.emplace_back([&, w] {
            for (int y = w; y + 1 < kH; y += 4)
                for (int x = 0; x + 1 < kW; x++) {
                    size_t i = (size_t)y * kW + x;
                    float z0 = k.z[i], z1 = k.z[i + 1], z2 = k.z[i + kW], z3 = k.z[i + kW + 1],
                          lo = min(min(z0, z1), min(z2, z3)), hi = max(max(z0, z1), max(z2, z3));
                    bool st = hi > lo * 1.025f;
                    if (st && hi < lo * 1.25f && x > 0 && y > 0 && x + 2 < kW && y + 2 < kH) {
                        auto sm = [&](size_t q, size_t d_) {
                            float a = 1 / k.z[q - d_], b = 1 / k.z[q], c = 1 / k.z[q + d_],
                                  e = 1 / k.z[q + 2 * d_], j = c - b;
                            if (fabsf(j) <= .025f * b)
                                return true;
                            return ((b - a) * j > 0 && fabsf(b - a) > .25f * fabsf(j)) ||
                                   ((e - c) * j > 0 && fabsf(e - c) > .25f * fabsf(j));
                        };
                        st = !(sm(i, 1) && sm(i + kW, 1) && sm(i, kW) && sm(i + 1, kW));
                    }
                    int l_ = k.w.empty() ? 0
                                         : max(leaf(k.w[i]) | leaf(k.w[i + 1]),
                                               leaf(k.w[i + kW]) | leaf(k.w[i + kW + 1]));
                    if (l_ && hi > lo * 1.005f)
                        st = true;
                    k.e[i] = st ? (l_ ? 3 : hi > lo * 1.12f ? 2 : 1) : 0;
                }
        });
    for (auto& t : th)
        t.join();
}
static void draw(const Key& k, const Pose& o, float jx, float jy, Buf& b, int mode) {
    const bool stretched =
        mode;  // 0 surfaces, 1 the gaps at outlines, 2 only the shallow gaps such as between folds of cloth
    const float *K = k.p.R, *T = o.R;
    float M[9];
    for (int i = 0; i < 3; i++)
        for (int j = 0; j < 3; j++)
            M[i * 3 + j] =
                T[i] * K[j] + T[3 + i] * K[3 + j] + T[6 + i] * K[6 + j];  // key camera to new camera
    float d[3], D[3];
    for (int i = 0; i < 3; i++)
        d[i] = k.p.e[i] - o.e[i];
    for (int i = 0; i < 3; i++)
        D[i] = T[i] * d[0] + T[3 + i] * d[1] + T[6 + i] * d[2];
    auto pt = [&](int x, int y, float* r) {
        float cy = -(y + .5f - kH * .5f) / kf, z = k.z[(size_t)y * kW + x], cx = (x + .5f - kW * .5f) / kf;
        float X = (M[0] * cx + M[1] * cy - M[2]) * z + D[0], Y = (M[3] * cx + M[4] * cy - M[5]) * z + D[1],
              Z_ = ((M[6] * cx + M[7] * cy - M[8]) * z + D[2]);
        if (windy && !k.w.empty()) {
            int c = k.w[(size_t)y * kW + x];
            if (c) {
                float P[3], d_[3];
                for (int i = 0; i < 3; i++)
                    P[i] = k.p.e[i] + (K[i * 3] * cx + K[i * 3 + 1] * cy - K[i * 3 + 2]) * z;
                breeze(c, P, wt, d_);
                X += T[0] * d_[0] + T[3] * d_[1] + T[6] * d_[2];
                Y += T[1] * d_[0] + T[4] * d_[1] + T[7] * d_[2];
                Z_ += T[2] * d_[0] + T[5] * d_[1] + T[8] * d_[2];
            }
        }
        float Z = -Z_;
        r[2] = Z;
        if (Z < .05f) {
            r[0] = r[1] = 0;
            return;
        }
        r[0] = X / Z * f + W * .5f - .5f - jx;
        r[1] = -Y / Z * f + H * .5f - .5f - jy;
    };
    F A(kW * 3), B(kW * 3);
    const int tw = (W + 7) / 8, nb = (kW - 1 + BL - 1) / BL;
    vector<char> on(nb + 1, 0);
    auto row = [&](int y, F& r) {
        for (int u = 0; u < nb; u++)
            if (on[u])
                for (int x = u * BL; x <= min(u * BL + BL, kW - 1); x++)
                    pt(x, y, &r[x * 3]);
    };
    auto need = [&](int x0, int y0, int x1, int y1) {
        if (!b.need)
            return true;
        const int* n = b.need;
        int s = tw + 1;
        x0 /= 8;
        y0 /= 8;
        x1 = x1 / 8 + 1;
        y1 = y1 / 8 + 1;
        return n[y1 * s + x1] - n[y0 * s + x1] - n[y1 * s + x0] + n[y0 * s + x0] > 0;
    };
    auto strip = [&](int v) {
        bool any = false;
        for (int u = 0; u < nb; u++) {
            size_t j = (size_t)v * nb + u;
            on[u] = 0;
            if (stretched && !k.be[j])
                continue;
            float x0 = 1e9f, x1 = -1e9f, y0 = 1e9f, y1 = -1e9f, zn = 1e9f;
            bool near = false;
            for (int c = 0; c < 8; c++) {
                float cx = ((c & 1 ? min(u * BL + BL, kW - 1) : u * BL) + .5f - kW * .5f) / kf,
                      cy = -((c & 2 ? min(v * BL + BL, kH - 1) : v * BL) + .5f - kH * .5f) / kf,
                      z = c & 4 ? k.b1[j] : k.b0[j], X = (M[0] * cx + M[1] * cy - M[2]) * z + D[0],
                      Y = (M[3] * cx + M[4] * cy - M[5]) * z + D[1],
                      Z = -((M[6] * cx + M[7] * cy - M[8]) * z + D[2]);
                if (Z < .6f) {
                    near = true;
                    break;
                }
                zn = min(zn, Z);
                X = X / Z * f + W * .5f;
                Y = -Y / Z * f + H * .5f;
                x0 = min(x0, X);
                x1 = max(x1, X);
                y0 = min(y0, Y);
                y1 = max(y1, Y);
            }
            if (!near) {
                float m = 2 + (k.bw[j] && windy ? .4f * f / zn * (1 + max(W, H) * .5f / f) : 0);
                x0 -= m;
                x1 += m;
                y0 -= m;
                y1 += m;
                if (x1 < 0 || y1 < 0 || x0 > W - 1 || y0 > H - 1 ||
                    !need(max(0.f, x0), max(0.f, y0), min((float)W - 1, x1), min((float)H - 1, y1)))
                    continue;
            }
            on[u] = 1;
            any = true;
        }
        return any;
    };
    bool any = false;
    for (int y = 0; y + 1 < kH; y++) {
        if (y % BL == 0) {
            any = strip(y / BL);
            if (any && !stretched)
                row(y, A);
        }
        if (!any)
            continue;
        if (!stretched)
            row(y + 1, B);
        for (int u_ = 0; u_ < nb; u_++)
            if (on[u_])
                for (int x = u_ * BL; x < min(u_ * BL + BL, kW - 1); x++) {
                    size_t i = (size_t)y * kW + x;
                    const bool leafy = !stretched && k.e[i] == 3;
                    if (((bool)k.e[i] != stretched && !leafy) || (mode == 2 && k.e[i] > 1))
                        continue;
                    float V[12];
                    const float* p[4] = {&A[x * 3], &A[x * 3 + 3], &B[x * 3], &B[x * 3 + 3]};
                    if (stretched)
                        for (int j = 0; j < 4; j++) {
                            pt(x + (j & 1), y + (j >> 1), V + j * 3);
                            p[j] = V + j * 3;
                        }
                    if (leafy) {  // the rim of a leaf: every pixel of it is a small square at its own depth,
                                  // so leaves keep their width and nothing is stretched between them
                        for (int j = 0; j < 4; j++) {
                            size_t q = i + (j & 1) + (j >> 1) * (size_t)kW;
                            if (!leaf(k.w[q]) || p[j][2] < .05f)
                                continue;
                            float hs = .62f * f / kf * k.z[q] / p[j][2];
                            int x0 = max(0, (int)ceilf(p[j][0] - hs)),
                                x1 = min(W - 1, (int)floorf(p[j][0] + hs)),
                                y0 = max(0, (int)ceilf(p[j][1] - hs)),
                                y1 = min(H - 1, (int)floorf(p[j][1] + hs));
                            for (int Y = y0; Y <= y1; Y++)
                                for (int X = x0; X <= x1; X++) {
                                    size_t o_ = (size_t)Y * W + X;
                                    if (p[j][2] >= b.z[o_])
                                        continue;
                                    b.z[o_] = p[j][2];
                                    b.u[o_] = x + (j & 1) + (X - p[j][0]) * .62f / hs;
                                    b.v[o_] = y + (j >> 1) + (Y - p[j][1]) * .62f / hs;
                                    b.q[o_] = k.q[q];
                                }
                        }
                        continue;
                    }
                    if (p[0][2] < .05f || p[1][2] < .05f || p[2][2] < .05f || p[3][2] < .05f)
                        continue;
                    float mx = max(max(p[0][0], p[1][0]), max(p[2][0], p[3][0])),
                          mn = min(min(p[0][0], p[1][0]), min(p[2][0], p[3][0])),
                          my = max(max(p[0][1], p[1][1]), max(p[2][1], p[3][1])),
                          ny = min(min(p[0][1], p[1][1]), min(p[2][1], p[3][1]));
                    if (mx < 0 || my < 0 || mn > W - 1 || ny > H - 1)
                        continue;
                    if (b.need && !need(max(0, (int)mn), max(0, (int)ny), min(W - 1, (int)mx + 1),
                                        min(H - 1, (int)my + 1)))
                        continue;
                    float z0 = k.z[i], z1 = k.z[i + 1], z2 = k.z[i + kW], z3 = k.z[i + kW + 1],
                          hi = max(max(z0, z1), max(z2, z3));
                    static const int Q[2][3] = {{0, 1, 2}, {1, 3, 2}};
                    int far = z0 == hi ? 0 : z1 == hi ? 1 : z2 == hi ? 2 : 3;
                    for (auto& t : Q) {
                        const float *a = p[t[0]], *e = p[t[1]], *c = p[t[2]];
                        float ar = (e[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (e[1] - a[1]);
                        if (ar <= 1e-6f)
                            continue;
                        int x0 = max(0, (int)ceilf(min(a[0], min(e[0], c[0])))),
                            x1 = min(W - 1, (int)floorf(max(a[0], max(e[0], c[0])))),
                            y0 = max(0, (int)ceilf(min(a[1], min(e[1], c[1])))),
                            y1 = min(H - 1, (int)floorf(max(a[1], max(e[1], c[1]))));
                        for (int Y = y0; Y <= y1; Y++)
                            for (int X = x0; X <= x1; X++) {
                                float w0 = ((e[0] - X) * (c[1] - Y) - (c[0] - X) * (e[1] - Y)) / ar,
                                      w1 = ((c[0] - X) * (a[1] - Y) - (a[0] - X) * (c[1] - Y)) / ar,
                                      w2 = 1 - w0 - w1;
                                const float E = -1e-4f;
                                if (w0 < E || w1 < E || w2 < E)
                                    continue;
                                float Z = 1 / (w0 / a[2] + w1 / e[2] + w2 / c[2]);
                                size_t o_ = (size_t)Y * W + X;
                                if (Z >= b.z[o_])
                                    continue;
                                const float ux[4] = {0, 1, 0, 1}, uy[4] = {0, 0, 1, 1};
                                float U = x + (w0 * ux[t[0]] / a[2] + w1 * ux[t[1]] / e[2] +
                                               w2 * ux[t[2]] / c[2]) *
                                                  Z,
                                      V = y + (w0 * uy[t[0]] / a[2] + w1 * uy[t[1]] / e[2] +
                                               w2 * uy[t[2]] / c[2]) *
                                                  Z;
                                if (stretched) {
                                    U = x + ux[far];
                                    V = y + uy[far];
                                }
                                b.z[o_] = Z;
                                b.u[o_] = U;
                                b.v[o_] = V;
                                b.q[o_] = stretched ? 1
                                                    : min(min(k.q[i], k.q[i + 1]),
                                                          min(k.q[i + kW], k.q[i + kW + 1]));
                            }
                    }
                }
        if (!stretched)
            swap(A, B);
    }
}
static inline void cub(float t, float* w) {
    w[0] = ((-.5f * t + 1) * t - .5f) * t;
    w[1] = (1.5f * t - 2.5f) * t * t + 1;
    w[2] = ((-1.5f * t + 2) * t + .5f) * t;
    w[3] = (.5f * t - .5f) * t * t;
}
static void sample(const vector<h16>& src, float u, float v, float* o) {
    if (src.empty()) {
        o[0] = o[1] = o[2] = 0;
        return;
    }
    int x = (int)floorf(u), y = (int)floorf(v);
    float a[4], b[4];
    cub(u - x, a);
    cub(v - y, b);
#ifdef __F16C__
    if (x >= 1 && y >= 1 && x + 2 < kW - 1 &&
        y + 2 <
            kH) {  // the same sum four numbers at a time; the fourth is the next pixel's red and is dropped
        __m128 r = _mm_setzero_ps(), mn = _mm_set1_ps(1e9f), mx = r;
        const __m128 top = _mm_set1_ps(24.f);
        const h16* p = &src[((size_t)(y - 1) * kW + x - 1) * 3];
        for (int j = 0; j < 4; j++, p += (size_t)kW * 3) {
            __m128 l = _mm_setzero_ps();
            for (int i = 0; i < 4; i++) {
                __m128 q = _mm_min_ps(_mm_cvtph_ps(_mm_loadl_epi64((const __m128i*)(p + i * 3))), top);
                l = _mm_add_ps(l, _mm_mul_ps(q, _mm_set1_ps(a[i])));
                if ((i == 1 || i == 2) && (j == 1 || j == 2)) {
                    mn = _mm_min_ps(mn, q);
                    mx = _mm_max_ps(mx, q);
                }
            }
            r = _mm_add_ps(r, _mm_mul_ps(l, _mm_set1_ps(b[j])));
        }
        alignas(16) float t[4];
        _mm_store_ps(t, _mm_min_ps(_mm_max_ps(r, mn), mx));
        o[0] = t[0];
        o[1] = t[1];
        o[2] = t[2];
        return;
    }
#endif
    float r[3] = {0, 0, 0}, mn[3] = {1e9, 1e9, 1e9}, mx[3] = {0, 0, 0};
    for (int j = 0; j < 4; j++)
        for (int i = 0; i < 4; i++) {
            int X = clamp(x + i - 1, 0, kW - 1), Y = clamp(y + j - 1, 0, kH - 1);
            const h16* p = &src[((size_t)Y * kW + X) * 3];
            float w = a[i] * b[j];
            bool in = (i == 1 || i == 2) && (j == 1 || j == 2);
            for (int c = 0; c < 3; c++) {
                float q = min((float)p[c], 24.f);
                r[c] += q * w;
                if (in) {
                    mn[c] = min(mn[c], q);
                    mx[c] = max(mx[c], q);
                }
            }
        }
    for (int c = 0; c < 3; c++)
        o[c] = clamp(r[c], mn[c], mx[c]);
}
static int width(const char* k, int i, int n) {
    char b[600];
    snprintf(b, 600, "%s/%s%04d.f16", dir.c_str(), k, i);
    FILE* q = fopen(b, "rb");
    if (!q)
        return 0;
    fseek(q, 0, SEEK_END);
    double px = ftell(q) / 2. / n;
    fclose(q);
    return (int)lround(sqrt(px * 16 / 9));
}
static bool load(const char* k, int i, int n, int lW, F& o) {
    int lH = lW * 9 / 16;
    if (!lW)
        return false;
    char b[600];
    snprintf(b, 600, "%s/%s%04d.f16", dir.c_str(), k, i);
    FILE* q = fopen(b, "rb");
    if (!q)
        return false;
    vector<h16> t((size_t)lW * lH * n);
    size_t g = fread(t.data(), 2, t.size(), q);
    fclose(q);
    o.resize(t.size());
    for (size_t j = 0; j < t.size(); j++) {
        float v = t[j];
        o[j] = isfinite(v) ? v : 1;
    }
    return g == t.size();
}
static void tone(const float* c, float ev, float* o) {
    float p[3];
    for (int i = 0; i < 3; i++)
        p[i] = clamp((log2f(max(c[i] * ev, 1e-6f)) + 12) / 20 * 64, 0.f, 63.999f);
    int a[3];
    float t[3];
    for (int i = 0; i < 3; i++) {
        a[i] = (int)p[i];
        t[i] = p[i] - a[i];
    }
    o[0] = o[1] = o[2] = 0;
    for (int m = 0; m < 8; m++) {
        float w = 1;
        int q[3];
        for (int i = 0; i < 3; i++) {
            int s = m >> i & 1;
            w *= s ? t[i] : 1 - t[i];
            q[i] = a[i] + s;
        }
        const uint16_t* l = &lut[((size_t)(q[2] * 65 + q[1]) * 65 + q[0]) * 3];
        for (int i = 0; i < 3; i++)
            o[i] += l[i] * w;
    }
}
static void frame(int n, vector<uint8_t>& out) {
    Fr g = fr[n];
    wt = g.t;
    int S = ::S;
    {  // slow frames need fewer moments for their motion blur
        const Pose &a = g.p.front(), &b = g.p.back();
        float d = 0;
        for (int i = 0; i < 3; i++)
            d = max(d, (float)hypot(a.R[i * 3 + 2] - b.R[i * 3 + 2], (a.e[i] - b.e[i]) * .5f));
        d *= f;
        int st = 1;
        while (S / (st * 2) >= 6 && d / (S / (st * 2)) < 3.4f * W / 3840 + .6f)
            st *= 2;
        if (st > 1) {
            vector<Pose> q;
            for (int i = st / 2; i < S; i += st)
                q.push_back(g.p[i]);
            g.p = q;
            S = q.size();
        }
    }
    int K = key.size(), a = 0;
    while (a < K - 2 && key[a + 1].t <= g.t)
        a++;
    float m = clamp((g.t - key[a].t) / (key[a + 1].t - key[a].t), 0.f, 1.f);
    m = m * m * (3 - 2 * m);
    float pw[2] = {1 - m + 1e-3f, m + 1e-3f};
    size_t N = (size_t)W * H;
    F acc(N * 3, 0.f), sun(N * 3, 0.f);
    static const float J[6][2] = {{-.08f, -.42f}, {.42f, -.25f}, {-.25f, -.08f},
                                  {.25f, .08f},   {-.42f, .25f}, {.08f, .42f}};
    long miss = 0, hol = 0, str = 0, slit = 0;
    struct Fill {
        size_t q;
        float z, c[3], s[3];
    };
    vector<Fill> fill_;
    Buf b[2], h;
    F mid(N, 1e9f);
    double hits[2] = {0, 0};
    for (int s = 0; s < S; s++) {
        const Pose& o = g.p[s];
        float jx = J[s % 6][0], jy = J[s % 6][1];
        for (int i = 0; i < 2; i++) {
            b[i].reset(N);
            draw(key[a + i], o, jx, jy, b[i], false);
        }
        // a fold of cloth has pinholes where its depth steps a little: what the other key sees far behind
        // them (sky beside a curtain) must not shine through
        for (int i = 0; i < 2; i++) {
            h.need = nullptr;
            h.reset(N);
            draw(key[a + i], o, jx, jy, h, 2);
            for (size_t q = 0; q < N; q++)
                if (h.z[q] < 1e8f)
                    for (int j = 0; j < 2; j++)
                        if (b[j].z[q] < 1e8f && b[j].z[q] > h.z[q] * 1.25f && b[1 - j].z[q] > h.z[q] * 1.25f)
                            b[j].z[q] = 1e9f;
        }
        if (s == S / 2)
            for (size_t q = 0; q < N; q++)
                mid[q] = min(b[0].z[q], b[1].z[q]);
        vector<uint8_t> done(N, 0);
        size_t left = 0;
        for (size_t q = 0; q < N; q++) {
            float zm = min(b[0].z[q], b[1].z[q]);
            if (zm > 1e8f) {
                left++;
                continue;
            }
            float r[3] = {0, 0, 0}, rs[3] = {0, 0, 0}, ws = 0, p[3];
            for (int i = 0; i < 2; i++)
                if (b[i].z[q] < zm * 1.012f) {
                    float w = pw[i] * (b[i].q[q] > 1 ? 1.f : .004f);
                    if (w < .002f && ws > .1f)
                        continue;
                    sample(key[a + i].c, b[i].u[q], b[i].v[q], p);
                    for (int c = 0; c < 3; c++)
                        r[c] += p[c] * w;
                    {
                        sample(key[a + i].s, b[i].u[q], b[i].v[q], p);
                        for (int c = 0; c < 3; c++)
                            rs[c] += p[c] * w;
                    }
                    ws += w;
                }
            for (int c = 0; c < 3; c++) {
                acc[q * 3 + c] += r[c] / ws;
                sun[q * 3 + c] += rs[c] / ws;
            }
            done[q] = 1;
        }
        hol += left;
        int ord[8] = {a - 1, a + 2, a - 2, a + 3, a - 3, a + 4, -1 - a, -2 - a};
        F fz(left ? N : 0, 1e9f), fc(left ? N * 3 : 0, 0.f),
            fs(left ? N * 3 : 0,
               0.f);  // what neither neighbour saw: of at least three other keys the nearest surface counts,
                      // or ground far behind a curtain sparkles through
        vector<int> need;
        if (left) {
            const int tw = (W + 7) / 8, th = (H + 7) / 8, s_ = tw + 1;
            need.assign((size_t)s_ * (th + 1), 0);
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++)
                    if (!done[(size_t)y * W + x])
                        need[(size_t)(y / 8 + 1) * s_ + x / 8 + 1] = 1;
            for (int y = 1; y <= th; y++)
                for (int x = 1; x <= tw; x++)
                    need[y * s_ + x] +=
                        need[y * s_ + x - 1] + need[(y - 1) * s_ + x] - need[(y - 1) * s_ + x - 1];
            h.need = need.data();
        }
        if (left)
            for (int i = a; i < a + 2; i++) {
                h.reset(N);
                draw(key[i], o, jx, jy, h, 2);
                for (size_t q = 0; q < N; q++)
                    if (!done[q] && h.z[q] < 1e8f && h.z[q] < fz[q]) {
                        if (fz[q] > 1e8f)
                            left--;
                        fz[q] = h.z[q];
                        sample(key[i].c, h.u[q], h.v[q], &fc[q * 3]);
                        sample(key[i].s, h.u[q], h.v[q], &fs[q * 3]);
                    }
            }
        // a leaf that the breeze moves uncovers a hairline of what no key saw. In so narrow a gap the thing
        // behind goes on: take it from the nearest farther neighbour, or bright sky draws a white line along
        // bark and leaves
        auto slits = [&] {
            const int R = max(3, W / 200);
            F zz(N);
            for (size_t q = 0; q < N; q++)
                zz[q] = done[q] ? min(b[0].z[q], b[1].z[q]) : fz[q];
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++) {
                    size_t q = (size_t)y * W + x;
                    if (done[q] || fz[q] < 1e8f)
                        continue;
                    static const int dx[8] = {1, 1, 0, -1, -1, -1, 0, 1}, dy[8] = {0, 1, 1, 1, 0, -1, -1, -1};
                    size_t at[8];
                    int ds[8];
                    float lo = 1e9f;
                    for (int c = 0; c < 8; c++) {
                        ds[c] = 0;
                        for (int r = 1; r <= R; r++) {
                            int X = x + dx[c] * r, Y = y + dy[c] * r;
                            if (X < 0 || Y < 0 || X >= W || Y >= H)
                                break;
                            size_t o_ = (size_t)Y * W + X;
                            if (zz[o_] < 1e8f) {
                                ds[c] = c & 1 ? r * 3 : r * 2;
                                at[c] = o_;
                                lo = min(lo, zz[o_]);
                                break;
                            }
                        }
                    }
                    bool narrow = false;
                    for (int c = 0; c < 4; c++)
                        narrow |= ds[c] && ds[c + 4] && ds[c] + ds[c + 4] <= R * 2 + 2;
                    if (!narrow)
                        continue;
                    int best = -1;
                    for (int far = 1; far >= 0 && best < 0; far--)
                        for (int c = 0; c < 8; c++)
                            if (ds[c] && (!far || zz[at[c]] > lo * 1.03f) && (best < 0 || ds[c] < ds[best]))
                                best = c;
                    size_t o_ = at[best];
                    float r[3] = {0, 0, 0}, rs[3] = {0, 0, 0};
                    if (!done[o_])
                        for (int c = 0; c < 3; c++) {
                            r[c] = fc[o_ * 3 + c];
                            rs[c] = fs[o_ * 3 + c];
                        }
                    else {
                        int i = b[0].z[o_] <= b[1].z[o_] * 1.012f &&
                                        (pw[0] >= pw[1] || b[1].z[o_] > b[0].z[o_] * 1.012f)
                                    ? 0
                                    : 1;
                        if (b[i].z[o_] > 1e8f)
                            i = 1 - i;
                        sample(key[a + i].c, b[i].u[o_], b[i].v[o_], r);
                        sample(key[a + i].s, b[i].u[o_], b[i].v[o_], rs);
                    }
                    left--;
                    slit++;
                    fill_.push_back({q, zz[o_], {r[0], r[1], r[2]}, {rs[0], rs[1], rs[2]}});
                }
            for (auto& g_ : fill_) {
                fz[g_.q] = g_.z;
                for (int c = 0; c < 3; c++) {
                    fc[g_.q * 3 + c] = g_.c[c];
                    fs[g_.q * 3 + c] = g_.s[c];
                }
            }
            fill_.clear();
        };
        for (int t = 0, u = 0; t < 8 && (left > N / 20000 || (u && u < 3 && t < 6)); t++) {
            int i = ord[t];
            bool st = t >= 6;
            if (t == 6 && left)
                slits();
            if (t == 6 && !back_.empty()) {
                int bi = 0;
                for (int z = 1; z < (int)back_.size(); z++)
                    if (fabsf(back_[z].t - g.t) < fabsf(back_[bi].t - g.t))
                        bi = z;
                h.reset(N);
                draw(back_[bi], o, jx, jy, h, 0);
                for (size_t q = 0; q < N; q++)
                    if (!done[q] && h.z[q] < 1e8f && fz[q] > 1e8f) {
                        left--;
                        fz[q] = h.z[q];
                        sample(back_[bi].c, h.u[q], h.v[q], &fc[q * 3]);
                    }
                if (left <= N / 20000)
                    break;
            }
            if (st)
                i = a + t - 6;
            if (i < 0 || i >= K)
                continue;
            u++;
            h.reset(N);
            draw(key[i], o, jx, jy, h, st);
            for (size_t q = 0; q < N; q++)
                if (!done[q] && h.z[q] < 1e8f && h.z[q] < fz[q] * (fz[q] < 1e8f ? .97f : 1.f) &&
                    !(st && fz[q] < 1e8f)) {
                    if (fz[q] > 1e8f) {
                        left--;
                        str += st;
                    }
                    fz[q] = h.z[q];
                    sample(key[i].c, h.u[q], h.v[q], &fc[q * 3]);
                    sample(key[i].s, h.u[q], h.v[q], &fs[q * 3]);
                }
        }
        if (!fz.empty())
            for (size_t q = 0; q < N; q++)
                if (!done[q] && fz[q] < 1e8f) {
                    for (int c = 0; c < 3; c++) {
                        acc[q * 3 + c] += fc[q * 3 + c];
                        sun[q * 3 + c] += fs[q * 3 + c];
                    }
                    done[q] = 1;
                }
        {
            float c[3];
            for (int i = 0; i < 3; i++)
                c[i] = o.R[i] * SUN[0] + o.R[3 + i] * SUN[1] + o.R[6 + i] * SUN[2];
            if (c[2] < -.2f) {
                float X = -c[0] / c[2] * f + W * .5f - .5f, Y = c[1] / c[2] * f + H * .5f - .5f,
                      r = f * .00466f / -c[2];
                int n_ = 0;
                for (int y = (int)floorf(Y - r); y <= (int)ceilf(Y + r); y++)
                    for (int x = (int)floorf(X - r); x <= (int)ceilf(X + r); x++) {
                        if (hypotf(x - X, y - Y) > r)
                            continue;
                        n_++;
                        if (x < 0 || y < 0 || x >= W || y >= H)
                            continue;
                        size_t q = (size_t)y * W + x;
                        float z = done[q] ? min(min(b[0].z[q], b[1].z[q]), fz.empty() ? 1e9f : fz[q]) : 0;
                        if (z > 300 && z < 1e8f) {
                            hits[0] += 1;
                            for (int i = 0; i < 3; i++)
                                acc[q * 3 + i] += SUN_E[i] * 60;
                        }
                    }
                hits[1] += max(n_, 1);
            }
        }
        for (int y = 0; y < H; y++)
            for (int x = 0; x < W; x++) {
                size_t q = (size_t)y * W + x;
                if (done[q])
                    continue;
                miss++;
                for (int r = 1; r < W / 20 && !done[q]; r += 1 + r / 40)
                    for (int c = 0; c < 8; c++) {
                        static const int dx[8] = {1, -1, 0, 0, 1, -1, 1, -1},
                                         dy[8] = {0, 0, 1, -1, 1, 1, -1, -1};
                        int X = x + dx[c] * r, Y = y + dy[c] * r;
                        if (X < 0 || Y < 0 || X >= W || Y >= H)
                            continue;
                        size_t z = (size_t)Y * W + X;
                        if (done[z] == 1) {
                            for (int i = 0; i < 3; i++) {
                                acc[q * 3 + i] += acc[z * 3 + i] / (s + 1);
                                sun[q * 3 + i] += sun[z * 3 + i] / (s + 1);
                            }
                            done[q] = 2;
                            break;
                        }
                    }
            }
    }
    {  // a fast turn leaves gaps between the moments: smear each pixel along its own motion by one gap, in
       // linear light, so the copies join into one streak
        const Pose &A = g.p.front(), &M = g.p[S / 2], &B = g.p.back();
        auto at = [&](const Pose& P, const float* w, float* o) {
            float d[3], c[3];
            for (int i = 0; i < 3; i++)
                d[i] = w[i] - P.e[i];
            for (int i = 0; i < 3; i++)
                c[i] = P.R[i] * d[0] + P.R[3 + i] * d[1] + P.R[6 + i] * d[2];
            float Z = max(-c[2], .05f);
            o[0] = c[0] / Z * f;
            o[1] = -c[1] / Z * f;
        };
        auto gap = [&](float x, float y, float z, float* v) {
            float cx = (x + .5f - W * .5f) / f, cy = -(y + .5f - H * .5f) / f, w[3], p[2], q[2];
            for (int i = 0; i < 3; i++)
                w[i] = M.e[i] + (M.R[i * 3] * cx + M.R[i * 3 + 1] * cy - M.R[i * 3 + 2]) * z;
            at(A, w, p);
            at(B, w, q);
            v[0] = (q[0] - p[0]) / (S - 1);
            v[1] = (q[1] - p[1]) / (S - 1);
        };
        float c0[2];
        gap(W * .5f, H * .5f, 3.f, c0);
        if (hypot(c0[0], c0[1]) > 1.5f) {
            for (F* I : {&acc, &sun}) {
                if (I == &sun && key[a].s.empty())
                    continue;
                F o(N * 3);
                for (int y = 0; y < H; y++)
                    for (int x = 0; x < W; x++) {
                        size_t q = (size_t)y * W + x;
                        float z = mid[q] < 1e8f ? mid[q] : 3.f, v[2];
                        gap(x, y, z, v);
                        int T = min(64, max(1, (int)ceilf(hypot(v[0], v[1]))));
                        float r[3] = {0, 0, 0};
                        for (int t = 0; t < T; t++) {
                            float k = (t + .5f) / T - .5f, X = clamp(x + v[0] * k, 0.f, W - 1.001f),
                                  Y = clamp(y + v[1] * k, 0.f, H - 1.001f);
                            int i = (int)X, j = (int)Y;
                            float u = X - i, w = Y - j;
                            const float* e = &(*I)[((size_t)j * W + i) * 3];
                            for (int c = 0; c < 3; c++)
                                r[c] += (e[c] * (1 - u) + e[c + 3] * u) * (1 - w) +
                                        (e[c + W * 3] * (1 - u) + e[c + W * 3 + 3] * u) * w;
                        }
                        for (int c = 0; c < 3; c++)
                            o[q * 3 + c] = r[c] / T;
                    }
                I->swap(o);
            }
        }
    }
    if (hits[0] > 0) {  // the sun itself is in the picture: what gets past the leaves scatters in the lens
                        // and veils everything near it, falling with the square of the angle
        const Pose& o = g.p[S / 2];
        float c[3], v = .9f * hits[0] / hits[1] * S;
        for (int i = 0; i < 3; i++)
            c[i] = o.R[i] * SUN[0] + o.R[3 + i] * SUN[1] + o.R[6 + i] * SUN[2];
        for (int y = 0; y < H; y++)
            for (int x = 0; x < W; x++) {
                float a = (x + .5f - W * .5f) / f, b_ = -(y + .5f - H * .5f) / f,
                      l = 1 / sqrtf(a * a + b_ * b_ + 1), t = (a * c[0] + b_ * c[1] - c[2]) * l,
                      th = acosf(clamp(t, -1.f, 1.f)) * 57.2958f,
                      q = v * (1 / (th * th + .1225f) + .012f / (1 + th * th / 324));
                for (int i = 0; i < 3; i++)
                    acc[((size_t)y * W + x) * 3 + i] += SUN_E[i] * q;
            }
    }
    F sh, bo;
    int sW = width("s", n, 3), bW = width("b", n, 4);
    bool hs = load("s", n, 3, sW, sh), hb = load("b", n, 4, bW, bo);
    for (float& v : sh)
        v = clamp(v, 0.f, 1.f);
    auto up = [&](const F& l, int ch, int lW, float x, float y, float* o) {
        const int lH = lW * 9 / 16;
        x = (x + .5f) * lW / W - .5f;
        y = (y + .5f) * lH / H - .5f;
        int X = (int)floorf(x), Y = (int)floorf(y);
        float wx[4], wy[4];
        auto bs = [](float t, float* w) {
            float u = 1 - t;
            w[0] = u * u * u / 6;
            w[1] = (3 * t * t * t - 6 * t * t + 4) / 6;
            w[2] = (3 * u * u * u - 6 * u * u + 4) / 6;
            w[3] = t * t * t / 6;
        };
        if (lW < W) {
            bs(x - X, wx);
            bs(y - Y, wy);
        } else {
            wx[0] = wx[2] = wx[3] = wy[0] = wy[2] = wy[3] = 0;
            wx[1] = wy[1] = 1;
            X = (int)roundf(x);
            Y = (int)roundf(y);
        }
        for (int c = 0; c < ch; c++)
            o[c] = 0;
        for (int j = 0; j < 4; j++)
            for (int i = 0; i < 4; i++) {
                float w = wx[i] * wy[j];
                if (w == 0)
                    continue;
                const float* p =
                    &l[((size_t)clamp(Y + j - 1, 0, lH - 1) * lW + clamp(X + i - 1, 0, lW - 1)) * ch];
                for (int c = 0; c < ch; c++)
                    o[c] += p[c] * w;
            }
    };
    uint32_t r = n * 747796405u + 1;
    auto rnd = [&] {
        r ^= r << 13;
        r ^= r >> 17;
        r ^= r << 5;
        return r / 4294967296.f;
    };
    // the picture as light, then the eye (same steps as tools/eye.py): veiling glare, local adaptation with
    // edges kept, softer far edge
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
            size_t q = (size_t)y * W + x;
            float c[3], k[4];
            for (int i = 0; i < 3; i++)
                c[i] = acc[q * 3 + i] / S;
            k[1] = 1;
            if (hs)
                up(sh, 3, sW, x, y, k);
            for (int i = 0; i < 3; i++)
                c[i] += sun[q * 3 + i] / S * k[1];
            if (hb) {
                up(bo, 4, bW, x, y, k);
                float al = clamp(k[3], 0.f, 1.f);
                for (int i = 0; i < 3; i++)
                    c[i] = c[i] * (1 - al) + k[i];
            }
            for (int i = 0; i < 3; i++)
                acc[q * 3 + i] = max(0.f, c[i] * g.ev);
        }
    F().swap(sun);
    {
        struct Pl {
            int w, h;
            F v;
        };
        auto down = [&](int s, auto fn) {
            Pl o{W / s, H / s, F((size_t)(W / s) * (H / s))};
            for (int y = 0; y < o.h; y++)
                for (int x = 0; x < o.w; x++) {
                    float a = 0;
                    for (int j = 0; j < s; j++)
                        for (int i = 0; i < s; i++)
                            a += fn(((size_t)(y * s + j) * W + x * s + i));
                    o.v[(size_t)y * o.w + x] = a / (s * s);
                }
            return o;
        };
        auto blur = [](const Pl& a, float r) {
            int n = (int)(3 * r) + 1;
            F k(2 * n + 1);
            float t = 0;
            for (int i = -n; i <= n; i++)
                t += k[i + n] = expf(-.5f * i * i / (r * r));
            for (float& v : k)
                v /= t;
            Pl b = a, c = a;
            for (int y = 0; y < a.h; y++)
                for (int x = 0; x < a.w; x++) {
                    float q = 0;
                    for (int i = -n; i <= n; i++)
                        q += k[i + n] * a.v[(size_t)y * a.w + clamp(x + i, 0, a.w - 1)];
                    b.v[(size_t)y * a.w + x] = q;
                }
            for (int y = 0; y < a.h; y++)
                for (int i = -n; i <= n; i++) {
                    const float* s = &b.v[(size_t)clamp(y + i, 0, a.h - 1) * a.w];
                    float* d = &c.v[(size_t)y * a.w];
                    if (i == -n)
                        fill(d, d + a.w, 0.f);
                    for (int x = 0; x < a.w; x++)
                        d[x] += k[i + n] * s[x];
                }
            return c;
        };
        auto at = [&](const Pl& a, int x, int y) {
            float X = clamp((x + .5f) * a.w / W - .5f, 0.f, a.w - 1.001f),
                  Y = clamp((y + .5f) * a.h / H - .5f, 0.f, a.h - 1.001f);
            int i = (int)X, j = (int)Y;
            X -= i;
            Y -= j;
            const float* p = &a.v[(size_t)j * a.w + i];
            return (p[0] * (1 - X) + p[1] * X) * (1 - Y) + (p[a.w] * (1 - X) + p[a.w + 1] * X) * Y;
        };
        {
            int z = max(1, W / 240);
            Pl o[3];
            for (int c = 0; c < 3; c++) {
                Pl a = down(z, [&](size_t q) { return min(acc[q * 3 + c], 60.f); }),
                   b1 = blur(a, max(.7f, a.w * .003f)), b2 = blur(a, a.w * .018f), b3 = blur(a, a.w * .05f);
                for (size_t i = 0; i < a.v.size(); i++)
                    a.v[i] = .55f * b1.v[i] + .10f * b2.v[i] + .35f * b3.v[i];
                o[c] = move(a);
            }
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++)
                    for (int c = 0; c < 3; c++) {
                        float& v = acc[((size_t)y * W + x) * 3 + c];
                        v = v * .978f + at(o[c], x, y) * .022f;
                    }
        }
        float wk = 0, wday = 0;
        {  // the eye settles part of the way to the warmth of the light around it
            double m[3] = {0, 0, 0};
            size_t n_ = 0;
            for (int y = 0; y < H; y += 4)
                for (int x = 0; x < W; x += 4) {
                    const float* c = &acc[((size_t)y * W + x) * 3];
                    for (int i = 0; i < 3; i++)
                        m[i] += logf(clamp(c[i], 2e-3f, 4.f));
                    n_++;
                }
            for (double& v : m)
                v /= n_;
            wday = (float)clamp((log2(g.ev) + 1.25) / .5, 0., 1.);
            wk = (float)((m[2] - m[0]) / 2 * .30) * wday;
        }
        {
            auto lg = [&](size_t q) {
                const float* c = &acc[q * 3];
                return log2f(max(.2126f * c[0] + .7152f * c[1] + .0722f * c[2], 1e-4f));
            };
            int z = max(1, W / 480);
            Pl y = down(z, [&](size_t q) { return clamp(lg(q), -9.f, 5.f); }), yy = y;
            for (float& v : yy.v)
                v *= v;
            float r = y.w * .045f;
            Pl m = blur(y, r), v = blur(yy, r), A = m, B = m;
            for (size_t i = 0; i < m.v.size(); i++) {
                float d = max(0.f, v.v[i] - m.v[i] * m.v[i]), a = d / (d + .35f);
                A.v[i] = a;
                B.v[i] = m.v[i] * (1 - a);
            }
            A = blur(A, r);
            B = blur(B, r);
            for (int Y = 0; Y < H; Y++)
                for (int x = 0; x < W; x++) {
                    size_t q = (size_t)Y * W + x;
                    float b = at(A, x, Y) * clamp(lg(q), -9.f, 5.f) + at(B, x, Y), ov = b + 3.4f,
                          gn = exp2f(clamp(-.08f * ov - .24f * max(ov - 1.1f, 0.f), -1.6f, .35f) +
                                     .20f * clamp(-ov - 1.2f, 0.f, 3.f)),
                          li = clamp((ov - .6f) / 2.2f, 0.f, 1.f);
                    li = li * li * (3 - 2 * li);
                    float ww = wk * (1 - li) + .20f * li * wday, *p = &acc[q * 3];
                    float wm = .06f * (1 - wday) + wday * (.012f + .048f * li), wr = expf(wm), wl = expf(-wm),
                          wn = 1 / (.2126f * wr + .7152f + .0722f * wl);
                    p[0] *= gn * expf(ww) * wr * wn;
                    p[1] *= gn * wn;
                    p[2] *= gn * expf(-ww) * wl * wn;
                    float sh = 1 - clamp((ov - 1.6f) / 1.6f, 0.f, 1.f);
                    p[0] += .7f * sh * clamp((p[2] / max(p[1], 1e-6f) - .85f) / .2f, 0.f, 1.f) *
                            max(min(p[1], p[2]) - p[0], 0.f);
                    p[2] -= (.78f + .17f * sh) * max(p[2] - max(p[0], p[1]), 0.f);
                }
        }
        {
            Pl o[3];
            int z = max(1, W / 960);
            for (int c = 0; c < 3; c++)
                o[c] = blur(down(z, [&](size_t q) { return acc[q * 3 + c]; }), .7f);
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++) {
                    float X = (x + .5f) / W * 2 - 1, Y = ((y + .5f) / H * 2 - 1) * H / W,
                          t = clamp((hypotf(X, Y) - .62f) / .5f, 0.f, 1.f) * .6f;
                    if (t <= 0)
                        continue;
                    for (int c = 0; c < 3; c++) {
                        float& v = acc[((size_t)y * W + x) * 3 + c];
                        v += (at(o[c], x, y) - v) * t;
                    }
                }
        }
    }
    const float ev1 = 1;
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
            size_t q = (size_t)y * W + x;
            float c[3], t[3];
            for (int i = 0; i < 3; i++)
                c[i] = acc[q * 3 + i];
            float vx = (x + .5f) / W * 2 - 1, vy = ((y + .5f) / H * 2 - 1) * H / W,
                  vg = 1 - .10f * (vx * vx + vy * vy);
            for (int i = 0; i < 3; i++)
                c[i] *= vg;
            if (g.lid > 0) {  // eyelids: the upper one does most of the travel, both are far out of focus,
                              // and a little red light comes through
                float Y = (y + .5f) / H, sf = .10f + .10f * g.lid,
                      u = -sf + g.lid * (1.02f + 2 * sf - .20f) + .10f * g.lid * (1 - vx * vx),
                      l = 1 + sf - g.lid * (.20f + sf) - .03f * (1 - vx * vx) * g.lid;
                auto ss = [](float q) {
                    q = clamp(q, 0.f, 1.f);
                    return q * q * (3 - 2 * q);
                };
                float o_ = ss((Y - u) / sf * .5f + .5f) * ss((l - Y) / sf * .5f + .5f);
                if (g.lid > .97f)
                    o_ *= (1 - g.lid) / .03f;
                static const float gl[3] = {.0075f, .0022f, .0013f};
                for (int i = 0; i < 3; i++)
                    c[i] = c[i] * o_ + gl[i] * (1 - o_);
            }
            tone(c, ev1, t);
            for (int i = 0; i < 3; i++)
                acc[q * 3 + i] = clamp(t[i] / 65535.f, 0.f, 1.f);
        }
    {  // the finish of a phone or compact camera, as in tools/eye.py: true blacks, brighter middle, light
       // edge sharpening
        static const float cv[66] = {
            0.0000f, 0.0089f, 0.0190f, 0.0300f, 0.0420f, 0.0553f, 0.0700f, 0.0857f, 0.1020f, 0.1187f,
            0.1359f, 0.1540f, 0.1727f, 0.1919f, 0.2113f, 0.2307f, 0.2500f, 0.2693f, 0.2889f, 0.3086f,
            0.3286f, 0.3487f, 0.3688f, 0.3890f, 0.4092f, 0.4294f, 0.4494f, 0.4693f, 0.4890f, 0.5085f,
            0.5277f, 0.5465f, 0.5650f, 0.5833f, 0.6018f, 0.6202f, 0.6387f, 0.6570f, 0.6753f, 0.6933f,
            0.7111f, 0.7286f, 0.7457f, 0.7624f, 0.7787f, 0.7944f, 0.8096f, 0.8241f, 0.8380f, 0.8513f,
            0.8641f, 0.8766f, 0.8886f, 0.9002f, 0.9114f, 0.9221f, 0.9324f, 0.9423f, 0.9517f, 0.9608f,
            0.9694f, 0.9777f, 0.9856f, 0.9930f, 1.0000f, 1.0000f};
        F Yl(N), Bl(N), Tm(N);
        for (size_t q = 0; q < N; q++) {
            for (int i = 0; i < 3; i++) {
                float v = acc[q * 3 + i] * 64;
                int k = min((int)v, 63);
                acc[q * 3 + i] = cv[k] + (cv[k + 1] - cv[k]) * (v - k);
            }
            Yl[q] = .2126f * acc[q * 3] + .7152f * acc[q * 3 + 1] + .0722f * acc[q * 3 + 2];
        }
        float r = max(.55f, 1.1f * W / 1600);
        int n = (int)(3 * r) + 1;
        F k(2 * n + 1);
        float z = 0;
        for (int i = -n; i <= n; i++)
            z += k[i + n] = expf(-.5f * i * i / (r * r));
        for (float& v : k)
            v /= z;
        for (int y = 0; y < H; y++)
            for (int x = 0; x < W; x++) {
                float a = 0;
                for (int i = -n; i <= n; i++)
                    a += k[i + n] * Yl[(size_t)y * W + clamp(x + i, 0, W - 1)];
                Tm[(size_t)y * W + x] = a;
            }
        for (int y = 0; y < H; y++)
            for (int i = -n; i <= n; i++) {
                const float* u = &Tm[(size_t)clamp(y + i, 0, H - 1) * W];
                float* d = &Bl[(size_t)y * W];
                for (int x = 0; x < W; x++)
                    d[x] += k[i + n] * u[x];
            }
        for (size_t q = 0; q < N; q++) {
            float y = Yl[q], d = clamp(y - Bl[q], -.10f, .10f) * .45f, t[3];
            for (int i = 0; i < 3; i++)
                t[i] = y + (acc[q * 3 + i] - y) * 1.05f + d;
            float l = clamp((t[0] + t[1] + t[2]) / 3, 0.f, 1.f),
                  gr = (rnd() + rnd() + rnd() + rnd() - 2) * 1.75f * (1.f + 1.3f * (1 - fabsf(2 * l - 1)));
            for (int i = 0; i < 3; i++)
                out[q * 3 + i] = (uint8_t)clamp(t[i] * 255.f + gr + .5f, 0.f, 255.f);
        }
    }
    fprintf(stderr, "frame %d t %.2f keys %d holes %.3f%% slits %.3f%% stretched %.3f%% guessed %.4f%%%s%s\n",
            n, g.t, a, 100. * hol / N / S, 100. * slit / N / S, 100. * str / N / S, 100. * miss / N / S,
            hs ? " shade" : "", hb ? " body" : "");
}
int main(int c, char** v) {
    dir = v[1];
    kW = atoi(v[2]);
    kH = kW * 9 / 16;
    kf = kW * .5f / tanf(atof(v[3]) * M_PI / 360);
    W = atoi(v[4]);
    H = W * 9 / 16;
    f = W * .5f / tanf(atof(v[5]) * M_PI / 360);
    FILE* q = fopen(v[6], "rb");
    lut.resize(65 * 65 * 65 * 3);
    if (!q || fread(lut.data(), 2, lut.size(), q) != lut.size())
        return 1;
    fclose(q);
    int f0 = atoi(v[7]), f1 = atoi(v[8]), st = atoi(v[9]);
    int K, N;
    if (scanf("%d %d %d", &K, &N, &S) != 3)
        return 1;
    auto rp = [](Pose& p) {
        for (float& x : p.e)
            if (scanf("%f", &x) != 1)
                exit(1);
        for (float& x : p.R)
            if (scanf("%f", &x) != 1)
                exit(1);
    };
    key.resize(K);
    size_t n = (size_t)kW * kH;
    // BACK=dir: key pictures of what stands behind the olive, the curtains and the furniture, with their own
    // poses in dir/poses.txt (made by povposes.py)
    int KB = 0;
    FILE* bf = nullptr;
    const char* bd = getenv("BACK");
    if (bd) {
        bf = fopen((string(bd) + "/poses.txt").c_str(), "r");
        if (!bf || fscanf(bf, "%d", &KB) != 1)
            return 6;
        back_.resize(KB);
    }
    for (int i = 0; i < K + KB; i++) {
        Key& k = i < K ? key[i] : back_[i - K];
        if (i < K) {
            if (scanf("%f", &k.t) != 1)
                return 1;
            rp(k.p);
        } else {
            float v[13];
            for (float& x : v)
                if (fscanf(bf, "%f", &x) != 1)
                    return 6;
            k.t = v[0];
            for (int j = 0; j < 3; j++)
                k.p.e[j] = v[1 + j];
            for (int j = 0; j < 9; j++)
                k.p.R[j] = v[4 + j];
        }
        k.c.resize(n * 3);
        k.z.resize(n);
        string b = i < K ? dir + "/k" + to_string(i) : string(bd) + "/k" + to_string(i - K);
        q = fopen((b + ".rgb").c_str(), "rb");
        if (!q || fread(k.c.data(), 2, n * 3, q) != n * 3)
            return 2;
        fclose(q);
        q = fopen((b + ".z").c_str(), "rb");
        if (!q || fread(k.z.data(), 4, n, q) != n)
            return 3;
        fclose(q);
        q = fopen((b + ".w").c_str(), "rb");
        if (q) {
            k.w.resize(n);
            if (fread(k.w.data(), 1, n, q) != n)
                return 5;
            fclose(q);
            windy = getenv("CALM") == nullptr;
        }
        q = fopen((b + ".sun").c_str(), "rb");
        if (q) {
            k.s.assign(n * 3, 0);
            if (fread(k.s.data(), 2, n * 3, q) != n * 3)
                return 4;
            fclose(q);
        }
        for (float& z : k.z)
            z = min(z, 400.f);
        {  // where the visitor is pressed into the cushions the room was traced from inside them and is
           // black: grow the fabric over it, a little darker
            struct Lv {
                int w, h;
                F v;
            };
            vector<Lv> P(1);
            P[0] = {kW, kH, F(n * 4, 0.f)};
            size_t bad = 0;
            for (size_t j = 0; j < n; j++) {
                const h16* c = &k.c[j * 3];
                bool b = c[0] < 2e-4f && c[1] < 2e-4f && c[2] < 2e-4f;
                bad += b;
                if (!b) {
                    for (int c_ = 0; c_ < 3; c_++)
                        P[0].v[j * 4 + c_] = min((float)c[c_], 2.f);
                    P[0].v[j * 4 + 3] = 1;
                }
            }
            if (bad) {
                while (P.back().w > 4 && P.back().h > 4) {
                    Lv& u = P.back();
                    Lv d{(u.w + 1) / 2, (u.h + 1) / 2, {}};
                    d.v.assign((size_t)d.w * d.h * 4, 0.f);
                    for (int y = 0; y < u.h; y++)
                        for (int x = 0; x < u.w; x++)
                            for (int c_ = 0; c_ < 4; c_++)
                                d.v[((size_t)(y / 2) * d.w + x / 2) * 4 + c_] +=
                                    u.v[((size_t)y * u.w + x) * 4 + c_];
                    for (size_t j = 3; j < d.v.size(); j += 4)
                        if (d.v[j] > 1) {
                            for (int c_ = 1; c_ < 4; c_++)
                                d.v[j - c_] /= d.v[j];
                            d.v[j] = 1;
                        }
                    P.push_back(move(d));
                }
                for (int l = (int)P.size() - 2; l >= 0; l--) {
                    Lv &u = P[l], &d = P[l + 1];
                    for (int y = 0; y < u.h; y++)
                        for (int x = 0; x < u.w; x++) {
                            float* o = &u.v[((size_t)y * u.w + x) * 4];
                            if (o[3] >= 1)
                                continue;
                            float fx = (x - .5f) / 2, fy = (y - .5f) / 2;
                            int X = (int)floorf(fx), Y = (int)floorf(fy);
                            fx -= X;
                            fy -= Y;
                            float t[4] = {0, 0, 0, 0};
                            for (int j = 0; j < 2; j++)
                                for (int i = 0; i < 2; i++) {
                                    const float* e = &d.v[((size_t)clamp(Y + j, 0, d.h - 1) * d.w +
                                                           clamp(X + i, 0, d.w - 1)) *
                                                          4];
                                    float w = (i ? fx : 1 - fx) * (j ? fy : 1 - fy);
                                    for (int c_ = 0; c_ < 4; c_++)
                                        t[c_] += e[c_] * w;
                                }
                            if (t[3] > 0)
                                for (int c_ = 0; c_ < 3; c_++)
                                    o[c_] += t[c_] / t[3] * (1 - o[3]);
                            o[3] = 1;
                        }
                }
                for (size_t j = 0; j < n; j++) {
                    h16* c = &k.c[j * 3];
                    if (c[0] < 2e-4f && c[1] < 2e-4f && c[2] < 2e-4f)
                        for (int c_ = 0; c_ < 3; c_++)
                            c[c_] = P[0].v[j * 4 + c_] * .75f;
                }
            }
        }
        steps(k);
        blocks(k);
        k.q.assign(n, 2);
        int R = max(1, kW / 1600);
        for (int y = 0; y < kH; y++)
            for (int x = 0; x < kW; x++) {
                size_t o = (size_t)y * kW + x;
                float z = k.z[o];
                bool bad = false;
                for (int j = -R; j <= R && !bad; j++)
                    for (int p = -R; p <= R; p++)
                        if (k.z[(size_t)clamp(y + j, 0, kH - 1) * kW + clamp(x + p, 0, kW - 1)] * 1.025f <
                            z) {
                            bad = true;
                            break;
                        }
                if (bad)
                    k.q[o] = 1;
            }
        {  // a pixel on an outline is part near thing, part background: give it the clean colour of its own
           // surface just inside the outline
            vector<uint8_t> e(n, 0);
            vector<h16> c0 = k.c;
            int R2 = max(1, kW / 1900);
            auto row = [&](auto fn) {
                vector<thread> th;
                for (int w = 0; w < 4; w++)
                    th.emplace_back([&, w] {
                        for (int y = w; y < kH; y += 4)
                            fn(y);
                    });
                for (auto& t : th)
                    t.join();
            };
            row([&](int y) {
                for (int x = 0; x < kW; x++) {
                    size_t o = (size_t)y * kW + x;
                    float z = k.z[o];
                    bool b = false;
                    for (int j = -R2; j <= R2 && !b; j++)
                        for (int p = -R2; p <= R2; p++) {
                            float q = k.z[(size_t)clamp(y + j, 0, kH - 1) * kW + clamp(x + p, 0, kW - 1)];
                            if ((q * 1.04f < z || z * 1.04f < q) && min(q, z) < 7.f) {
                                b = true;
                                break;
                            }
                        }
                    e[o] = b;
                }
            });
            row([&](int y) {
                for (int x = 0; x < kW; x++) {
                    size_t o = (size_t)y * kW + x;
                    if (!e[o])
                        continue;
                    float z = k.z[o], r[3] = {0, 0, 0}, W_ = 0;
                    int R3 = R2 * 3;
                    for (int j = -R3; j <= R3; j++)
                        for (int p = -R3; p <= R3; p++) {
                            size_t i = (size_t)clamp(y + j, 0, kH - 1) * kW + clamp(x + p, 0, kW - 1);
                            if (e[i] || fabsf(k.z[i] - z) > .03f * z)
                                continue;
                            float w = 1.f / (j * j + p * p);
                            w *= w;
                            for (int q = 0; q < 3; q++)
                                r[q] += c0[i * 3 + q] * w;
                            W_ += w;
                        }
                    if (W_ > 0)
                        for (int q = 0; q < 3; q++)
                            k.c[o * 3 + q] = r[q] / W_;
                }
            });
        }
    }
    fr.resize(N);
    for (auto& g : fr) {
        if (scanf("%f %f %f", &g.t, &g.ev, &g.lid) != 3)
            return 1;
        g.p.resize(S);
        for (auto& p : g.p)
            rp(p);
    }
    // four workers each take the next frame as soon as they are free (frames differ a lot in cost); the main
    // thread writes them in order, at most eight ahead
    const int T = 4, AHEAD = 8;
    vector<int> fs;
    for (int i = f0; i < min(f1, N); i += st)
        fs.push_back(i);
    int M = fs.size(), next = 0, done = 0;
    vector<vector<uint8_t>> o(M);
    vector<char> ok(M, 0);
    mutex mx;
    condition_variable cv;
    vector<thread> th;
    for (int w = 0; w < T; w++)
        th.emplace_back([&] {
            for (;;) {
                int j;
                {
                    unique_lock<mutex> l(mx);
                    cv.wait(l, [&] { return next >= M || next < done + AHEAD; });
                    if (next >= M)
                        return;
                    j = next++;
                }
                vector<uint8_t> b((size_t)W * H * 3);
                frame(fs[j], b);
                {
                    lock_guard<mutex> l(mx);
                    o[j] = move(b);
                    ok[j] = 1;
                }
                cv.notify_all();
            }
        });
    for (int j = 0; j < M; j++) {
        {
            unique_lock<mutex> l(mx);
            cv.wait(l, [&] { return ok[j]; });
        }
        fwrite(o[j].data(), 1, o[j].size(), stdout);
        {
            lock_guard<mutex> l(mx);
            vector<uint8_t>().swap(o[j]);
            done = j + 1;
        }
        cv.notify_all();
    }
    for (auto& t : th)
        t.join();
}
