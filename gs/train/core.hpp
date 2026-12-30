// Differentiable 3D Gaussian rasteriser. Templated on the scalar so gradients can be checked in double.
// Every formula here is mirrored by web/gs/splat.js; change both together.
#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <numeric>
#include <thread>
#include <vector>
namespace gs {
constexpr int NP = 38;  // xyz | log-scale 3 | quat wxyz 4 | opacity logit | SH 9 coefs x rgb
enum { P_POS = 0, P_SCL = 3, P_ROT = 6, P_OP = 10, P_SH = 11 };
constexpr int TS = 16;                    // tile size
constexpr double ZNEAR = 0.05, AA = 0.1;  // near cull (m); screen-space Mip filter variance (px^2)
constexpr double CUT = 9.0;  // squared Mahalanobis cutoff (3 sigma), kernel shifted to reach 0 there
constexpr double DETEPS = 1e-4, BETA = 20.0;  // determinant guard (px^4); softplus sharpness of the colour
constexpr double SHC[5] = {0.28209479177387814, 0.4886025119029199, 1.0925484305920792, 0.31539156525252005,
                           0.5462742152960396};

inline int g_threads = 2;
template <class F>
void parallel(size_t n, size_t grain, F f) {  // f(begin,end,thread)
    std::atomic<size_t> next{0};
    auto run = [&](int t) {
        for (size_t b; (b = next.fetch_add(grain)) < n;)
            f(b, std::min(n, b + grain), t);
    };
    if (g_threads < 2 || n <= grain) {
        run(0);
        return;
    }
    std::vector<std::thread> th;
    for (int t = 1; t < g_threads; t++)
        th.emplace_back(run, t);
    run(0);
    for (auto& t : th)
        t.join();
}
struct Camera {
    int w, h;
    double fx, fy, cx, cy, R[9], t[3], c[3];
};  // OpenCV: x right, y down, z forward

template <class T>
struct Proj {
    T u, v, qa, qb, qc, op, c[3], z;
    int x0, x1, y0, y1;
    uint32_t id;
};  // m = qa dx^2 + 2 qb dx dy + qc dy^2
template <class T>
struct Grad2 {
    T u, v, qa, qb, qc, op, c[3], z, pad[6];
};

template <class T>
inline T softplus(T x) {
    T a = T(BETA) * x;
    return a > T(30) ? x : std::log1p(std::exp(a)) / T(BETA);
}
inline double softplusInv(double y) {
    double a = BETA * std::max(y, 1e-5);
    return a > 30 ? y : std::log(std::expm1(a)) / BETA;
}

template <class T>
inline void shBasis(const T* d, T* Y) {
    T x = d[0], y = d[1], z = d[2];
    Y[0] = T(SHC[0]);
    Y[1] = T(-SHC[1]) * y;
    Y[2] = T(SHC[1]) * z;
    Y[3] = T(-SHC[1]) * x;
    Y[4] = T(SHC[2]) * x * y;
    Y[5] = T(-SHC[2]) * y * z;
    Y[6] = T(SHC[3]) * (3 * z * z - 1);
    Y[7] = T(-SHC[2]) * x * z;
    Y[8] = T(SHC[4]) * (x * x - y * y);
}
template <class T>
inline void quatMat(const T* q, T* R, T& len) {
    len = std::sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
    T w = q[0] / len, x = q[1] / len, y = q[2] / len, z = q[3] / len;
    R[0] = 1 - 2 * (y * y + z * z);
    R[1] = 2 * (x * y - w * z);
    R[2] = 2 * (x * z + w * y);
    R[3] = 2 * (x * y + w * z);
    R[4] = 1 - 2 * (x * x + z * z);
    R[5] = 2 * (y * z - w * x);
    R[6] = 2 * (x * z - w * y);
    R[7] = 2 * (y * z + w * x);
    R[8] = 1 - 2 * (x * x + y * y);
}

template <class T>
struct Geo {
    T tc[3]{}, M[6]{}, A[9]{}, B[6]{}, S0[3]{}, S1[3]{}, det0{}, det1{}, f{}, sig{}, d[3]{}, dist{}, Y[9]{},
        raw[3]{}, qlen{}, Rq[9]{};
};

template <class T>
bool project(const T* p, const Camera& K, Geo<T>& g, Proj<T>& o, int shN) {
    for (int i = 0; i < 3; i++)
        g.tc[i] = T(K.R[3 * i]) * p[0] + T(K.R[3 * i + 1]) * p[1] + T(K.R[3 * i + 2]) * p[2] + T(K.t[i]);
    T x = g.tc[0], y = g.tc[1], z = g.tc[2];
    if (!(z > T(ZNEAR)))
        return false;
    T iz = 1 / z, fx = T(K.fx), fy = T(K.fy);
    o.u = fx * x * iz + T(K.cx);
    o.v = fy * y * iz + T(K.cy);
    o.z = z;
    for (int k = 0; k < 3; k++) {
        g.M[k] = fx * iz * (T(K.R[k]) - x * iz * T(K.R[6 + k]));
        g.M[3 + k] = fy * iz * (T(K.R[3 + k]) - y * iz * T(K.R[6 + k]));
    }
    quatMat(p + P_ROT, g.Rq, g.qlen);
    T s[3] = {std::exp(p[3]), std::exp(p[4]), std::exp(p[5])};
    for (int i = 0; i < 3; i++)
        for (int k = 0; k < 3; k++)
            g.A[3 * i + k] = g.Rq[3 * i + k] * s[k];
    for (int i = 0; i < 2; i++)
        for (int k = 0; k < 3; k++)
            g.B[3 * i + k] = g.M[3 * i] * g.A[k] + g.M[3 * i + 1] * g.A[3 + k] + g.M[3 * i + 2] * g.A[6 + k];
    // Exact ellipsoid/frustum test on the 3-sigma ellipsoid. Without it the affine (Jacobian) approximation
    // smears splats that are beside or behind the view over the whole screen, because x/z grows without bound
    // near the eye plane.
    {
        T C[9];
        for (int i = 0; i < 3; i++)
            for (int k = 0; k < 3; k++)
                C[3 * i + k] =
                    T(K.R[3 * i]) * g.A[k] + T(K.R[3 * i + 1]) * g.A[3 + k] + T(K.R[3 * i + 2]) * g.A[6 + k];
        auto out = [&](int r, T sg, T tn) {
            T v = sg * g.tc[r] + tn * z, q = 0;
            for (int k = 0; k < 3; k++) {
                T e = sg * C[3 * r + k] + tn * C[6 + k];
                q += e * e;
            }
            return v < 0 && v * v > 9 * q;
        };
        T sz = C[6] * C[6] + C[7] * C[7] + C[8] * C[8];
        if (9 * sz > z * z)
            return false;  // eye plane inside the ellipsoid
        if (out(0, 1, T(K.cx) / fx) || out(0, -1, (K.w - T(K.cx)) / fx) || out(1, 1, T(K.cy) / fy) ||
            out(1, -1, (K.h - T(K.cy)) / fy))
            return false;
    }
    auto dot = [&](int a, int b) {
        return g.B[3 * a] * g.B[3 * b] + g.B[3 * a + 1] * g.B[3 * b + 1] + g.B[3 * a + 2] * g.B[3 * b + 2];
    };
    g.S0[0] = dot(0, 0);
    g.S0[1] = dot(0, 1);
    g.S0[2] = dot(1, 1);
    g.S1[0] = g.S0[0] + T(AA);
    g.S1[1] = g.S0[1];
    g.S1[2] = g.S0[2] + T(AA);
    g.det0 = std::max(T(0), g.S0[0] * g.S0[2] - g.S0[1] * g.S0[1]) + T(DETEPS);
    g.det1 = g.S1[0] * g.S1[2] - g.S1[1] * g.S1[1] + T(DETEPS);
    T i1 = 1 / g.det1;
    o.qa = g.S1[2] * i1;
    o.qb = -g.S1[1] * i1;
    o.qc = g.S1[0] * i1;
    T rx = 3 * std::sqrt(g.S1[0]), ry = 3 * std::sqrt(g.S1[2]);
    if (!(o.u + rx > 0 && o.u - rx < K.w && o.v + ry > 0 && o.v - ry < K.h))
        return false;
    o.x0 = std::max(0, (int)std::floor(o.u - rx));
    o.x1 = std::min(K.w - 1, (int)std::ceil(o.u + rx));
    o.y0 = std::max(0, (int)std::floor(o.v - ry));
    o.y1 = std::min(K.h - 1, (int)std::ceil(o.v + ry));
    g.f = std::sqrt(g.det0 / g.det1);
    g.sig = 1 / (1 + std::exp(-p[P_OP]));
    o.op = g.sig * g.f;
    T d[3] = {p[0] - T(K.c[0]), p[1] - T(K.c[1]), p[2] - T(K.c[2])};
    g.dist = std::sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
    for (int k = 0; k < 3; k++)
        g.d[k] = d[k] / g.dist;
    shBasis(g.d, g.Y);
    for (int c = 0; c < 3; c++) {
        T r = 0;
        for (int k = 0; k < shN; k++)
            r += g.Y[k] * p[P_SH + 3 * k + c];
        g.raw[c] = r;
        o.c[c] = softplus(r);
    }
    return true;
}

// chain rule from 2D splat gradients to the 38 parameters
template <class T>
void backproject(const T* p, const Camera& K, const Geo<T>& g, const Proj<T>& o, const Grad2<T>& G, int shN,
                 T* out) {
    for (int i = 0; i < NP; i++)
        out[i] = 0;
    // dL/dSigma. DETEPS makes Q = adj/(det+eps) differ from an exact inverse, so differentiate adj/det1
    // directly.
    T ga = G.qa, gb = G.qb / 2, gc = G.qc, i1 = 1 / g.det1,
      tr = -(ga * g.S1[2] - 2 * gb * g.S1[1] + gc * g.S1[0]) * i1 * i1;
    T S00 = gc * i1 + tr * g.S1[2], S11 = ga * i1 + tr * g.S1[0], S01 = -gb * i1 - tr * g.S1[1];
    T k = G.op * g.sig * g.f / 2, h0 = g.S0[0] * g.S0[2] - g.S0[1] * g.S0[1] > 0 ? k / g.det0 : T(0),
      h1 = k / g.det1;
    S00 += h0 * g.S0[2] - h1 * g.S1[2];
    S11 += h0 * g.S0[0] - h1 * g.S1[0];
    S01 += -h0 * g.S0[1] + h1 * g.S1[1];
    T dB[6], dA[9], dM[6];
    for (int j = 0; j < 3; j++) {
        dB[j] = 2 * (S00 * g.B[j] + S01 * g.B[3 + j]);
        dB[3 + j] = 2 * (S01 * g.B[j] + S11 * g.B[3 + j]);
    }
    for (int i = 0; i < 3; i++)
        for (int j = 0; j < 3; j++)
            dA[3 * i + j] = g.M[i] * dB[j] + g.M[3 + i] * dB[3 + j];
    for (int i = 0; i < 2; i++)
        for (int j = 0; j < 3; j++)
            dM[3 * i + j] =
                dB[3 * i] * g.A[3 * j] + dB[3 * i + 1] * g.A[3 * j + 1] + dB[3 * i + 2] * g.A[3 * j + 2];
    for (int j = 0; j < 3; j++)
        out[P_SCL + j] = dA[j] * g.A[j] + dA[3 + j] * g.A[3 + j] + dA[6 + j] * g.A[6 + j];
    T x = g.tc[0], y = g.tc[1], z = g.tc[2], iz = 1 / z, fx = T(K.fx) * iz, fy = T(K.fy) * iz, xz = x * iz,
      yz = y * iz;
    T m0r0 = 0, m0r2 = 0, m1r1 = 0, m1r2 = 0;
    for (int j = 0; j < 3; j++) {
        m0r0 += dM[j] * T(K.R[j]);
        m0r2 += dM[j] * T(K.R[6 + j]);
        m1r1 += dM[3 + j] * T(K.R[3 + j]);
        m1r2 += dM[3 + j] * T(K.R[6 + j]);
    }
    T gx = G.u * fx - m0r2 * fx * iz, gy = G.v * fy - m1r2 * fy * iz;
    T gz = -G.u * fx * xz - G.v * fy * yz + G.z +
           iz * (fx * (-m0r0 + 2 * xz * m0r2) + fy * (-m1r1 + 2 * yz * m1r2));
    for (int j = 0; j < 3; j++)
        out[j] = T(K.R[j]) * gx + T(K.R[3 + j]) * gy + T(K.R[6 + j]) * gz;
    // rotation
    T dR[9], s;
    for (int j = 0; j < 3; j++) {
        s = std::exp(p[P_SCL + j]);
        for (int i = 0; i < 3; i++)
            dR[3 * i + j] = dA[3 * i + j] * s;
    }
    T w = p[6] / g.qlen, qx = p[7] / g.qlen, qy = p[8] / g.qlen, qz = p[9] / g.qlen, dq[4];
    dq[0] = 2 * (-qz * dR[1] + qy * dR[2] + qz * dR[3] - qx * dR[5] - qy * dR[6] + qx * dR[7]);
    dq[1] = 2 * (qy * dR[1] + qz * dR[2] + qy * dR[3] - 2 * qx * dR[4] - w * dR[5] + qz * dR[6] + w * dR[7] -
                 2 * qx * dR[8]);
    dq[2] = 2 * (-2 * qy * dR[0] + qx * dR[1] + w * dR[2] + qx * dR[3] + qz * dR[5] - w * dR[6] + qz * dR[7] -
                 2 * qy * dR[8]);
    dq[3] = 2 * (-2 * qz * dR[0] - w * dR[1] + qx * dR[2] + w * dR[3] - 2 * qz * dR[4] + qy * dR[5] +
                 qx * dR[6] + qy * dR[7]);
    T dd = dq[0] * w + dq[1] * qx + dq[2] * qy + dq[3] * qz, n[4] = {w, qx, qy, qz};
    for (int j = 0; j < 4; j++)
        out[P_ROT + j] = (dq[j] - dd * n[j]) / g.qlen;
    out[P_OP] = G.op * g.f * g.sig * (1 - g.sig);
    // colour, including the dependence of the view direction on position
    T e[9];
    for (int q = 0; q < 9; q++)
        e[q] = 0;
    for (int ch = 0; ch < 3; ch++) {
        T ex = T(BETA) * g.raw[ch], gr = G.c[ch] * (ex > 30 ? T(1) : 1 / (1 + std::exp(-ex)));
        for (int q = 0; q < shN; q++) {
            out[P_SH + 3 * q + ch] = gr * g.Y[q];
            e[q] += gr * p[P_SH + 3 * q + ch];
        }
    }
    T X = g.d[0], Yy = g.d[1], Z = g.d[2], c1 = T(SHC[1]), c2 = T(SHC[2]);
    T v[3] = {-c1 * e[3] + c2 * Yy * e[4] - c2 * Z * e[7] + 2 * T(SHC[4]) * X * e[8],
              -c1 * e[1] + c2 * X * e[4] - c2 * Z * e[5] - 2 * T(SHC[4]) * Yy * e[8],
              c1 * e[2] - c2 * Yy * e[5] + 6 * T(SHC[3]) * Z * e[6] - c2 * X * e[7]};
    T vd = v[0] * X + v[1] * Yy + v[2] * Z;
    for (int j = 0; j < 3; j++)
        out[j] += (v[j] - vd * g.d[j]) / g.dist;
}

inline double expn(double x) {
    return std::exp(x);
}
inline float expn(float x) {  // x in [-4.5,0]; relative error about 1e-5
    x *= 1 / 16.f;
    float r = 1 + x * (1 + x * (0.5f + x * (1 / 6.f + x * (1 / 24.f + x * (1 / 120.f)))));
    r *= r;
    r *= r;
    r *= r;
    return r * r;
}

template <class T>
struct Image {
    int w = 0, h = 0;
    std::vector<T> d;  // planar: r g b alpha depth(sum w z)
    void size(int W, int H) {
        w = W;
        h = H;
        d.assign((size_t)W * H * 5, 0);
    }
    T* pl(int c) { return d.data() + (size_t)w * h * c; }
    const T* pl(int c) const { return d.data() + (size_t)w * h * c; }
};

inline void sortByDepth(std::vector<uint32_t>& idx,
                        std::vector<uint32_t>& key) {  // LSD radix on positive float bits
    size_t n = idx.size();
    std::vector<uint32_t> k2(n), i2(n);
    for (int s = 0; s < 33; s += 11) {
        size_t c[2049] = {};
        for (uint32_t k : key)
            c[((k >> s) & 2047) + 1]++;
        for (int i = 0; i < 2048; i++)
            c[i + 1] += c[i];
        for (size_t i = 0; i < n; i++) {
            size_t q = c[(key[i] >> s) & 2047]++;
            k2[q] = key[i];
            i2[q] = idx[i];
        }
        key.swap(k2);
        idx.swap(i2);
    }
}

template <class T>
struct Raster {
    Camera K;
    int shN = 9;
    bool earlyOut = true;
    std::vector<Proj<T>> pr;
    std::vector<uint32_t> tileStart, tileItems;
    int tw = 0, th = 0;
    std::vector<std::vector<Grad2<T>>> acc;  // per thread, compact over visible splats
    struct Rec {
        uint32_t s;
        int y0, y1;
    };

    void prepare(const T* P, size_t n, const Camera& cam) {
        K = cam;
        std::vector<std::vector<Proj<T>>> loc(g_threads);
        parallel(n, 8192, [&](size_t b, size_t e, int t) {
            Geo<T> g;
            Proj<T> o;
            for (size_t i = b; i < e; i++)
                if (project(P + i * NP, K, g, o, shN)) {
                    o.id = (uint32_t)i;
                    loc[t].push_back(o);
                }
        });
        std::vector<Proj<T>> all;
        for (auto& l : loc)
            all.insert(all.end(), l.begin(), l.end());
        std::vector<uint32_t> idx(all.size()), key(all.size());
        std::vector<uint32_t> ord(all.size());
        std::iota(ord.begin(), ord.end(), 0u);
        for (size_t i = 0; i < all.size(); i++) {
            idx[i] = (uint32_t)i;
            float z = (float)all[i].z;
            std::memcpy(&key[i], &z, 4);
        }
        sortByDepth(idx, key);
        pr.resize(all.size());
        for (size_t i = 0; i < all.size(); i++)
            pr[i] = all[idx[i]];
        tw = (K.w + TS - 1) / TS;
        th = (K.h + TS - 1) / TS;
        tileStart.assign(tw * th + 1, 0);
        for (auto& o : pr)
            for (int y = o.y0 / TS; y <= o.y1 / TS; y++)
                for (int x = o.x0 / TS; x <= o.x1 / TS; x++)
                    tileStart[y * tw + x + 1]++;
        for (int i = 0; i < tw * th; i++)
            tileStart[i + 1] += tileStart[i];
        tileItems.resize(tileStart.back());
        auto cur = tileStart;
        for (size_t i = 0; i < pr.size(); i++) {
            auto& o = pr[i];
            for (int y = o.y0 / TS; y <= o.y1 / TS; y++)
                for (int x = o.x0 / TS; x <= o.x1 / TS; x++)
                    tileItems[cur[y * tw + x]++] = (uint32_t)i;
        }
    }
    static inline void rowAlpha(const Proj<T>& o, T dx0, T dy, T* __restrict a) {
        const T e0 = T(std::exp(-CUT / 2)), k = o.op / (1 - e0), qa = o.qa, b2 = 2 * o.qb * dy,
                c = o.qc * dy * dy;
#pragma GCC ivdep
        for (int x = 0; x < TS; x++) {
            T dx = dx0 + x, m = (qa * dx + b2) * dx + c;
            m = m < T(CUT) ? m : T(CUT);
            a[x] = k * (expn(-m / 2) - e0);
            a[x] = a[x] > 0 ? a[x] : T(0);
        }
    }
    // Forward over all tiles; if lossGrad is given, `loss` is called once between forward and backward
    // passes.
    void forward(Image<T>& im) {
        im.size(K.w, K.h);
        parallel(tw * th, 4, [&](size_t b, size_t e, int) {
            std::vector<T> buf;
            std::vector<Rec> rec;
            for (size_t t = b; t < e; t++)
                tile(t, im, nullptr, buf, rec, nullptr);
        });
    }
    void backward(const Image<T>& gim) {
        acc.resize(g_threads);
        for (auto& a : acc)
            a.assign(pr.size(), Grad2<T>{});
        Image<T> dummy;
        parallel(tw * th, 4, [&](size_t b, size_t e, int t) {
            std::vector<T> buf;
            std::vector<Rec> rec;
            for (size_t i = b; i < e; i++)
                tile(i, dummy, &gim, buf, rec, acc[t].data());
        });
        parallel(pr.size(), 16384, [&](size_t b, size_t e, int) {
            for (size_t t = 1; t < acc.size(); t++)
                for (size_t i = b; i < e; i++) {
                    T* d = (T*)&acc[0][i];
                    const T* s = (const T*)&acc[t][i];
                    for (int k = 0; k < 10; k++)
                        d[k] += s[k];
                }
        });
    }

    void tile(size_t t, Image<T>& im, const Image<T>* gim, std::vector<T>& buf, std::vector<Rec>& rec,
              Grad2<T>* G) {
        int X0 = int(t % tw) * TS, Y0 = int(t / tw) * TS, nx = std::min(TS, K.w - X0),
            ny = std::min(TS, K.h - Y0);
        alignas(64) T Tr[TS * TS], C[5][TS * TS];
        for (int i = 0; i < TS * TS; i++)
            Tr[i] = 1;
        std::memset(C, 0, sizeof C);
        rec.clear();
        buf.clear();
        size_t used = 0;
        const bool bw = gim != nullptr;
        int cnt = 0;
        for (uint32_t q = tileStart[t]; q < tileStart[t + 1]; q++) {
            const Proj<T>& o = pr[tileItems[q]];
            int y0 = std::max(o.y0, Y0) - Y0, y1 = std::min(o.y1, Y0 + ny - 1) - Y0;
            if (y0 > y1)
                continue;
            if (bw) {
                rec.push_back({tileItems[q], y0, y1});
                size_t need = used + size_t(y1 - y0 + 1) * 2 * TS;
                if (buf.size() < need)
                    buf.resize(std::max(need, buf.size() * 2));
            }
            T dx0 = T(X0) + T(0.5) - o.u;
            for (int y = y0; y <= y1; y++) {
                alignas(64) T a[TS];
                rowAlpha(o, dx0, T(Y0 + y) + T(0.5) - o.v, a);
                T* tr = Tr + y * TS;
                if (bw) {
                    std::memcpy(&buf[used], a, sizeof a);
                    std::memcpy(&buf[used + TS], tr, sizeof a);
                    used += 2 * TS;
#pragma GCC ivdep
                    for (int x = 0; x < TS; x++)
                        tr[x] *= 1 - a[x];
                } else {
                    T *r = C[0] + y * TS, *g = C[1] + y * TS, *b = C[2] + y * TS, *d = C[4] + y * TS;
#pragma GCC ivdep
                    for (int x = 0; x < TS; x++) {
                        T w = a[x] * tr[x];
                        r[x] += w * o.c[0];
                        g[x] += w * o.c[1];
                        b[x] += w * o.c[2];
                        d[x] += w * o.z;
                        tr[x] -= w;
                    }
                }
            }
            if (earlyOut && (++cnt & 15) == 0) {
                T m = 0;
                for (int y = 0; y < ny; y++)
                    for (int x = 0; x < nx; x++)
                        m = std::max(m, Tr[y * TS + x]);
                if (m < T(5e-4))
                    break;
            }
        }
        if (!bw) {
            for (int y = 0; y < ny; y++)
                for (int x = 0; x < nx; x++) {
                    size_t p = size_t(Y0 + y) * K.w + X0 + x;
                    for (int c = 0; c < 3; c++)
                        im.pl(c)[p] = C[c][y * TS + x];
                    im.pl(3)[p] = 1 - Tr[y * TS + x];
                    im.pl(4)[p] = C[4][y * TS + x];
                }
            return;
        }
        alignas(64) T g[5][TS * TS], S[TS * TS];
        std::memset(g, 0, sizeof g);
        std::memset(S, 0, sizeof S);  // S: gradient-weighted colour composited behind the current splat
        for (int c = 0; c < 5; c++)
            for (int y = 0; y < ny; y++)
                std::memcpy(g[c] + y * TS, gim->pl(c) + size_t(Y0 + y) * K.w + X0, nx * sizeof(T));
        const T e0 = T(std::exp(-CUT / 2)), ke = e0 / (1 - e0);
        for (size_t r = rec.size(); r-- > 0;) {
            const Proj<T>& o = pr[rec[r].s];
            Grad2<T>& A = G[rec[r].s];
            T dx0 = T(X0) + T(0.5) - o.u, iop = 1 / std::max(o.op, T(1e-12));
            T su = 0, sv = 0, sa = 0, sb = 0, sc = 0, so = 0, s0 = 0, s1 = 0, s2 = 0, sz = 0;
            for (int y = rec[r].y1; y >= rec[r].y0; y--) {
                used -= 2 * TS;
                const T *a = &buf[used], *tr = &buf[used + TS], *g0 = g[0] + y * TS, *g1 = g[1] + y * TS,
                        *g2 = g[2] + y * TS, *g3 = g[3] + y * TS, *g4 = g[4] + y * TS;
                T* q = S + y * TS;
                T dy = T(Y0 + y) + T(0.5) - o.v, m0 = 0, m1 = 0, m2 = 0;
#pragma omp simd reduction(+ : so, s0, s1, s2, sz, m0, m1, m2)
                for (int x = 0; x < TS; x++) {
                    T dx = dx0 + x, w = a[x] * tr[x],
                      gc = g0[x] * o.c[0] + g1[x] * o.c[1] + g2[x] * o.c[2] + g3[x] + g4[x] * o.z,
                      da = tr[x] * (gc - q[x]), ww = a[x] * iop;
                    q[x] = a[x] * gc + (1 - a[x]) * q[x];
                    so += da * ww;
                    s0 += w * g0[x];
                    s1 += w * g1[x];
                    s2 += w * g2[x];
                    sz += w * g4[x];
                    T dm = a[x] > 0 ? T(-0.5) * da * (a[x] + ke * o.op) : T(0);
                    m0 += dm;
                    m1 += dm * dx;
                    m2 += dm * dx * dx;
                }
                su -= 2 * (o.qa * m1 + o.qb * dy * m0);
                sv -= 2 * (o.qb * m1 + o.qc * dy * m0);
                sa += m2;
                sb += 2 * dy * m1;
                sc += dy * dy * m0;
            }
            A.u += su;
            A.v += sv;
            A.qa += sa;
            A.qb += sb;
            A.qc += sc;
            A.op += so;
            A.c[0] += s0;
            A.c[1] += s1;
            A.c[2] += s2;
            A.z += sz;
        }
    }
};

// ---- loss: 0.8 L1 + 0.2 (1-SSIM) on a log tone curve, plus depth and alpha L1 ----
constexpr double MU = 16.0;
template <class T>
inline T tone(T x) {
    return std::log1p(T(MU) * x) / T(std::log1p(MU));
}
struct LossCfg {
    double l1 = 0.8, ssim = 0.2, depth = 0.1, alpha = 0.1;
};
template <class T>
struct Target {
    int w, h;
    std::vector<T> tone3, alpha, z;
};  // z=0 where depth is not supervised

template <class T>
struct Loss {
    std::vector<T> k = [] {
        std::vector<T> k(11);
        double s = 0;
        for (int i = 0; i < 11; i++)
            s += std::exp(-(i - 5) * (i - 5) / 4.5);
        for (int i = 0; i < 11; i++)
            k[i] = T(std::exp(-(i - 5) * (i - 5) / 4.5) / s);
        return k;
    }();
    void blur(const T* in, T* out, T* tmp, int w, int h) {  // zero padded, therefore self-adjoint
        for (int y = 0; y < h; y++) {
            const T* i = in + (size_t)y * w;
            T* o = tmp + (size_t)y * w;
            std::fill(o, o + w, T(0));
            for (int j = -5; j <= 5; j++) {
                int a = std::max(0, -j), b = std::min(w, w - j);
                T kk = k[j + 5];
                for (int x = a; x < b; x++)
                    o[x] += kk * i[x + j];
            }
        }
        for (int y = 0; y < h; y++) {
            T* o = out + (size_t)y * w;
            std::fill(o, o + w, T(0));
            for (int j = -5; j <= 5; j++)
                if (y + j >= 0 && y + j < h) {
                    const T* i = tmp + (size_t)(y + j) * w;
                    T kk = k[j + 5];
                    for (int x = 0; x < w; x++)
                        o[x] += kk * i[x];
                }
        }
    }
    double eval(const Image<T>& im, const Target<T>& tg, const LossCfg& c, Image<T>* g,
                double* parts = nullptr) {
        const size_t n = (size_t)im.w * im.h;
        const int w = im.w, h = im.h;
        double L[3] = {}, S[3] = {};
        if (g)
            g->size(w, h);
        parallel(3, 1, [&](size_t b, size_t, int) {
            int ch = (int)b;
            const T *raw = im.pl(ch), *y = tg.tone3.data() + n * ch;
            std::vector<T> buf(n * 11);
            T *x = &buf[0], *m1 = &buf[n], *m2 = &buf[2 * n], *e1 = &buf[3 * n], *e2 = &buf[4 * n],
              *e12 = &buf[5 * n], *tmp = &buf[6 * n], *p = &buf[7 * n], *d1 = &buf[8 * n], *d2 = &buf[9 * n],
              *d3 = &buf[10 * n];
            for (size_t i = 0; i < n; i++)
                x[i] = tone(raw[i]);
            blur(x, m1, tmp, w, h);
            blur(y, m2, tmp, w, h);
            for (size_t i = 0; i < n; i++)
                p[i] = x[i] * x[i];
            blur(p, e1, tmp, w, h);
            for (size_t i = 0; i < n; i++)
                p[i] = y[i] * y[i];
            blur(p, e2, tmp, w, h);
            for (size_t i = 0; i < n; i++)
                p[i] = x[i] * y[i];
            blur(p, e12, tmp, w, h);
            const T C1 = T(1e-4), C2 = T(9e-4), ks = T(-c.ssim / (3.0 * n));
            double l = 0, s = 0;
            for (size_t i = 0; i < n; i++) {
                T A1 = 2 * m1[i] * m2[i] + C1, A2 = 2 * (e12[i] - m1[i] * m2[i]) + C2,
                  B1 = m1[i] * m1[i] + m2[i] * m2[i] + C1,
                  B2 = e1[i] - m1[i] * m1[i] + e2[i] - m2[i] * m2[i] + C2, D = 1 / (B1 * B2), Q = A1 * A2 * D;
                s += Q;
                l += std::abs(x[i] - y[i]);
                d3[i] = ks * 2 * A1 * D;
                d2[i] = -ks * Q / B2;
                d1[i] = ks * (2 * m2[i] * (A2 - A1) * D - 2 * m1[i] * Q / B1 + 2 * m1[i] * Q / B2);
            }
            L[ch] = l;
            S[ch] = s;
            if (!g)
                return;
            blur(d1, m1, tmp, w, h);
            blur(d2, e1, tmp, w, h);
            blur(d3, e12, tmp, w, h);
            T* o = g->pl(ch);
            const T kl = T(c.l1 / (3.0 * n)), kt = T(MU / std::log1p(MU));
            for (size_t i = 0; i < n; i++)
                o[i] = (m1[i] + 2 * x[i] * e1[i] + y[i] * e12[i] + (x[i] > y[i] ? kl : -kl)) * kt /
                       (1 + T(MU) * raw[i]);
        });
        double la = 0, ld = 0;
        const T *A = im.pl(3), *D = im.pl(4);
        T ka = T(c.alpha / n), kd = T(c.depth / n);
        for (size_t i = 0; i < n; i++) {
            T e = A[i] - tg.alpha[i];
            la += std::abs(e);
            T ga = e > 0 ? ka : -ka, gd = 0;
            if (tg.z[i] > 0) {
                T iz = 1 / tg.z[i], r = D[i] * iz - A[i];
                ld += std::abs(r);
                T s = r > 0 ? kd : -kd;
                gd = s * iz;
                ga -= s;
            }
            if (g) {
                g->pl(3)[i] = ga;
                g->pl(4)[i] = gd;
            }
        }
        double l1 = (L[0] + L[1] + L[2]) / (3 * n), ss = (S[0] + S[1] + S[2]) / (3 * n);
        if (parts) {
            parts[0] = l1;
            parts[1] = ss;
            parts[2] = ld / n;
            parts[3] = la / n;
        }
        return c.l1 * l1 + c.ssim * (1 - ss) + c.depth * ld / n + c.alpha * la / n;
    }
};
}  // namespace gs
