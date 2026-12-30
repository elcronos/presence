// Small deterministic vector maths. Quaternions are x,y,z,w.
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>
struct V3 {
    float x = 0, y = 0, z = 0;
};
static inline V3 v3(float x, float y, float z) {
    V3 r;
    r.x = x;
    r.y = y;
    r.z = z;
    return r;
}
static inline V3 v3(const float* p) {
    return v3(p[0], p[1], p[2]);
}
static inline V3 operator+(V3 a, V3 b) {
    return v3(a.x + b.x, a.y + b.y, a.z + b.z);
}
static inline V3 operator-(V3 a, V3 b) {
    return v3(a.x - b.x, a.y - b.y, a.z - b.z);
}
static inline V3 operator-(V3 a) {
    return v3(-a.x, -a.y, -a.z);
}
static inline V3 operator*(V3 a, float s) {
    return v3(a.x * s, a.y * s, a.z * s);
}
static inline V3& operator+=(V3& a, V3 b) {
    a = a + b;
    return a;
}
static inline V3& operator-=(V3& a, V3 b) {
    a = a - b;
    return a;
}
static inline float dot(V3 a, V3 b) {
    return a.x * b.x + a.y * b.y + a.z * b.z;
}
static inline V3 cross(V3 a, V3 b) {
    return v3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x);
}
static inline float len(V3 a) {
    return sqrtf(dot(a, a));
}
static inline V3 nrm(V3 a) {
    float l = len(a);
    return l > 1e-9f ? a * (1 / l) : v3(0, 1, 0);
}
static inline V3 mix(V3 a, V3 b, float t) {
    return a + (b - a) * t;
}
static inline float mixf(float a, float b, float t) {
    return a + (b - a) * t;
}
static inline float clampf(float x, float a, float b) {
    return x < a ? a : (x > b ? b : x);
}
static inline float sstep(float a, float b, float x) {
    float t = clampf((x - a) / (b - a), 0, 1);
    return t * t * (3 - 2 * t);
}
static inline float maxf(float a, float b) {
    return a > b ? a : b;
}
static inline float minf(float a, float b) {
    return a < b ? a : b;
}
static const float PI = 3.14159265358979f, DEG = PI / 180;
static inline float wrapPi(float a) {
    while (a > PI)
        a -= 2 * PI;
    while (a < -PI)
        a += 2 * PI;
    return a;
}
struct Q {
    float x = 0, y = 0, z = 0, w = 1;
};
static inline Q q4(float x, float y, float z, float w) {
    Q q;
    q.x = x;
    q.y = y;
    q.z = z;
    q.w = w;
    return q;
}
static inline Q operator*(Q a, Q b) {
    return q4(a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
              a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z);
}
static inline Q conj(Q a) {
    return q4(-a.x, -a.y, -a.z, a.w);
}
static inline Q nrm(Q a) {
    float l = 1 / sqrtf(a.x * a.x + a.y * a.y + a.z * a.z + a.w * a.w);
    return q4(a.x * l, a.y * l, a.z * l, a.w * l);
}
static inline V3 rot(Q q, V3 v) {
    V3 u = v3(q.x, q.y, q.z);
    V3 t = cross(u, v) * 2;
    return v + t * q.w + cross(u, t);
}
static inline V3 irot(Q q, V3 v) {
    return rot(conj(q), v);
}
static inline Q axang(V3 a, float t) {
    float s = sinf(t * .5f);
    return q4(a.x * s, a.y * s, a.z * s, cosf(t * .5f));
}
static inline Q rx(float t) {
    return axang(v3(1, 0, 0), t);
}
static inline Q ry(float t) {
    return axang(v3(0, 1, 0), t);
}
static inline Q rz(float t) {
    return axang(v3(0, 0, 1), t);
}
static inline V3 qlog(Q q) {
    if (q.w < 0)
        q = q4(-q.x, -q.y, -q.z, -q.w);
    V3 v = v3(q.x, q.y, q.z);
    float s = len(v);
    if (s < 1e-8f)
        return v * 2;
    return v * (2 * atan2f(s, q.w) / s);
}
static inline Q qexp(V3 r) {
    float a = len(r);
    if (a < 1e-8f)
        return nrm(q4(r.x * .5f, r.y * .5f, r.z * .5f, 1));
    return axang(r * (1 / a), a);
}
static inline Q slerp(Q a, Q b, float t) {
    return nrm(a * qexp(qlog(conj(a) * b) * t));
}
static inline Q nlerp(Q a, Q b, float t) {
    float s = (a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w) < 0 ? -1.f : 1.f;
    return nrm(q4(a.x + (b.x * s - a.x) * t, a.y + (b.y * s - a.y) * t, a.z + (b.z * s - a.z) * t,
                  a.w + (b.w * s - a.w) * t));
}
// rotation whose columns are the orthonormal right-handed frame X,Y,Z
static inline Q fromCols(V3 X, V3 Y, V3 Z) {
    float m00 = X.x, m11 = Y.y, m22 = Z.z, t = m00 + m11 + m22;
    Q q;
    if (t > 0) {
        float s = sqrtf(t + 1) * 2;
        q = q4((Y.z - Z.y) / s, (Z.x - X.z) / s, (X.y - Y.x) / s, .25f * s);
    } else if (m00 > m11 && m00 > m22) {
        float s = sqrtf(1 + m00 - m11 - m22) * 2;
        q = q4(.25f * s, (Y.x + X.y) / s, (Z.x + X.z) / s, (Y.z - Z.y) / s);
    } else if (m11 > m22) {
        float s = sqrtf(1 + m11 - m00 - m22) * 2;
        q = q4((Y.x + X.y) / s, .25f * s, (Z.y + Y.z) / s, (Z.x - X.z) / s);
    } else {
        float s = sqrtf(1 + m22 - m00 - m11) * 2;
        q = q4((Z.x + X.z) / s, (Z.y + Y.z) / s, .25f * s, (X.y - Y.x) / s);
    }
    return nrm(q);
}
// frame from primary direction a and secondary b (b is orthogonalised)
static inline Q frame2(V3 a, V3 b) {
    a = nrm(a);
    b = nrm(b - a * dot(a, b));
    return fromCols(a, b, cross(a, b));
}
struct Xf {
    Q q;
    V3 p;
};
static inline V3 apply(const Xf& t, V3 v) {
    return rot(t.q, v) + t.p;
}
static inline V3 closestSeg(V3 a, V3 b, V3 p) {
    V3 d = b - a;
    float t = clampf(dot(p - a, d) / maxf(dot(d, d), 1e-12f), 0, 1);
    return a + d * t;
}
static inline float segDist(V3 a, V3 b, V3 c, V3 d) {  // segment-segment distance
    V3 u = b - a, v = d - c, w = a - c;
    float A = dot(u, u), B = dot(u, v), C = dot(v, v), D = dot(u, w), E = dot(v, w), den = A * C - B * B;
    float s = den > 1e-12f ? clampf((B * E - C * D) / den, 0, 1) : 0;
    float t = C > 1e-12f ? clampf((B * s + E) / C, 0, 1) : 0;
    s = A > 1e-12f ? clampf((B * t - D) / A, 0, 1) : 0;
    return len(w + u * s - v * t);
}
static inline void segNear(V3 a, V3 b, V3 c, V3 d, float* so, float* to) {
    V3 u = b - a, v = d - c, w = a - c;
    float A = dot(u, u), B = dot(u, v), C = dot(v, v), D = dot(u, w), E = dot(v, w), den = A * C - B * B;
    float s = den > 1e-12f ? clampf((B * E - C * D) / den, 0, 1) : 0;
    float t = C > 1e-12f ? clampf((B * s + E) / C, 0, 1) : 0;
    s = A > 1e-12f ? clampf((B * t - D) / A, 0, 1) : 0;
    *so = s;
    *to = t;
}
// ---------- retargetable smoothers: position, velocity and acceleration stay continuous ----------
struct S3 {
    float g = 0, x = 0, v = 0;
    void set(float a) {
        g = x = a;
        v = 0;
    }
    void go(float goal, float w, float dt) {
        g += (goal - g) *
             (1 - expf(-2.5f * w * dt));  // first-order prefilter then exact critically damped spring
        float d = x - g, e = expf(-w * dt), t = (v + w * d) * dt;
        x = g + (d + t) * e;
        v = (v - w * t) * e;
    }
};
// minimum-jerk offset that decays to zero after T seconds, re-planned every step
struct Chan {
    V3 d, v, a;
    float T = 0;
    void step(float dt) {
        if (T <= dt * 1.01f) {
            d = v = a = V3();
            T = 0;
            return;
        }
        float T2 = T * T, T3 = T2 * T;
        V3 c3 = (d * -20 - v * (12 * T) - a * (3 * T2)) * (.5f / T3),
           c4 = (d * 30 + v * (16 * T) + a * (3 * T2)) * (.5f / (T3 * T)),
           c5 = (d * -12 - v * (6 * T) - a * T2) * (.5f / (T3 * T2));
        float t = dt, t2 = t * t, t3 = t2 * t;
        V3 nd = d + v * t + a * (.5f * t2) + c3 * t3 + c4 * (t3 * t) + c5 * (t3 * t2),
           nv = v + a * t + c3 * (3 * t2) + c4 * (4 * t3) + c5 * (5 * t3 * t),
           na = a + c3 * (6 * t) + c4 * (12 * t2) + c5 * (20 * t3);
        d = nd;
        v = nv;
        a = na;
        T -= dt;
    }
};
struct Rng {
    uint32_t s = 1;
    uint32_t u() {
        s ^= s << 13;
        s ^= s >> 17;
        s ^= s << 5;
        return s;
    }
    float f() { return (u() >> 8) * (1.f / 16777216.f); }
    float n() { return f() + f() + f() + f() + f() + f() - 3.f; }
};  // ~N(0,.707)
