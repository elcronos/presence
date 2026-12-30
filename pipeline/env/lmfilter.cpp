// World-space lightmap filter. Texels are averaged with neighbours that are close in 3D and face the same
// way, so the result has no seams between UV islands and never mixes unrelated surfaces that happen to share
// an atlas border. in:  int res, int ntri; float tri[ntri][3][8] (pos3, nrm3, uv2 in texels); float
// e[res*res][3] out: float e[res*res][3]; uint8 covered[res*res]
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <algorithm>
#include <thread>
struct T3 {
    float p[3], n[3];
    int px;
};
int main(int c, char** v) {
    FILE* f = fopen(v[1], "rb");
    int h[2];
    if (!f || fread(h, 4, 2, f) != 2)
        return 1;
    const int R = h[0], N = h[1];
    std::vector<float> tr(N * 24), e(R * R * 3);
    if (fread(tr.data(), 4, tr.size(), f) != tr.size() || fread(e.data(), 4, e.size(), f) != e.size())
        return 2;
    fclose(f);
    std::vector<int> owner(R * R, -1);
    std::vector<T3> t;
    for (int pass = 0; pass < 2;
         pass++)  // pass 0: texel centres inside; pass 1: conservative fringe for tiny triangles
        for (int i = 0; i < N; i++) {
            float* q = &tr[i * 24];
            float ax = q[6], ay = q[7], bx = q[14], by = q[15], cx = q[22], cy = q[23],
                  d = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay);
            if (fabsf(d) < 1e-9f)
                continue;
            float pad = pass ? .75f : 0;
            int x0 = std::max(0, (int)floorf(std::min({ax, bx, cx}) - pad)),
                x1 = std::min(R - 1, (int)floorf(std::max({ax, bx, cx}) + pad)),
                y0 = std::max(0, (int)floorf(std::min({ay, by, cy}) - pad)),
                y1 = std::min(R - 1, (int)floorf(std::max({ay, by, cy}) + pad));
            for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++) {
                    if (owner[y * R + x] >= 0)
                        continue;
                    float px = x + .5f, py = y + .5f, u = ((bx - px) * (cy - py) - (cx - px) * (by - py)) / d,
                          w = ((cx - px) * (ay - py) - (ax - px) * (cy - py)) / d, z = 1 - u - w;
                    if (!pass) {
                        if (u < 0 || w < 0 || z < 0)
                            continue;
                    } else {
                        u = std::clamp(u, 0.f, 1.f);
                        w = std::clamp(w, 0.f, 1.f - u);
                        z = 1 - u - w;
                        float qx = u * ax + w * bx + z * cx - px, qy = u * ay + w * by + z * cy - py;
                        if (qx * qx + qy * qy > .75f)
                            continue;
                    }
                    T3 s;
                    float l = 0, sg = 0, E1[3], E2[3];
                    for (int k = 0; k < 3; k++) {
                        s.p[k] = u * q[k] + w * q[8 + k] + z * q[16 + k];
                        E1[k] = q[8 + k] - q[k];
                        E2[k] = q[16 + k] - q[k];
                    }
                    for (int k = 0; k < 3; k++) {
                        int k1 = (k + 1) % 3, k2 = (k + 2) % 3;
                        s.n[k] = E1[k1] * E2[k2] - E1[k2] * E2[k1];
                        sg += s.n[k] * (q[3 + k] + q[11 + k] + q[19 + k]);
                    }
                    if (sg < 0)
                        for (float& k : s.n)
                            k = -k;
                    for (float k : s.n)
                        l += k * k;  // face normal: bevel shading normals tilt across large panels
                    l = 1 / sqrtf(l + 1e-30f);
                    for (float& k : s.n)
                        k *= l;
                    s.px = y * R + x;
                    owner[s.px] = t.size();
                    t.push_back(s);
                }
        }
    const int M = t.size();
    if (getenv("LMDBG"))
        for (int i = 0; i < M; i += 100003)
            printf("%g %g %g\n", t[i].n[0], t[i].n[1], t[i].n[2]);
    std::vector<char> ok(M);
    std::vector<float> a(M * 3), b;
    for (int i = 0; i < M; i++) {
        float s = 0;
        for (int k = 0; k < 3; k++)
            s += a[i * 3 + k] = e[t[i].px * 3 + k];
        ok[i] = s > 0;
    }
    // hash grid
    const float cell = .06f;
    const int H = 1 << 21;
    auto key = [&](int x, int y, int z) {
        return ((unsigned)(x * 73856093) ^ (unsigned)(y * 19349663) ^ (unsigned)(z * 83492791)) & (H - 1);
    };
    std::vector<int> st(H + 1), id(M);
    auto ck = [&](const float* p) {
        return key((int)floorf(p[0] / cell), (int)floorf(p[1] / cell), (int)floorf(p[2] / cell));
    };
    for (auto& s : t)
        st[ck(s.p) + 1]++;
    for (int i = 0; i < H; i++)
        st[i + 1] += st[i];
    {
        auto q = st;
        for (int i = 0; i < M; i++)
            id[q[ck(t[i].p)]++] = i;
    }
    // Irradiance varies over roughly the distance to the nearest other surface, so that distance sets the
    // radius
    std::vector<float> gap(M, .6f);
    {
        const float C2 = .15f;
        std::vector<int> s2(H + 1), i2;
        auto k2 = [&](const float* p) {
            return key((int)floorf(p[0] / C2), (int)floorf(p[1] / C2), (int)floorf(p[2] / C2));
        };
        for (int i = 0; i < M; i += 13)
            s2[k2(t[i].p) + 1]++;
        for (int i = 0; i < H; i++)
            s2[i + 1] += s2[i];
        i2.resize(s2[H]);
        {
            auto q = s2;
            for (int i = 0; i < M; i += 13)
                i2[q[k2(t[i].p)]++] = i;
        }
        std::vector<std::thread> th;
        for (int w = 0; w < 3; w++)
            th.emplace_back([&, w] {
                for (int i = w * 8; i < M; i += 24) {
                    const T3& s = t[i];
                    float best = .36f;
                    int g[3];
                    for (int k = 0; k < 3; k++)
                        g[k] = (int)floorf(s.p[k] / C2);
                    for (int z = -4; z <= 4; z++)
                        for (int y = -4; y <= 4; y++)
                            for (int x = -4; x <= 4; x++) {
                                int h2 = key(g[0] + x, g[1] + y, g[2] + z);
                                for (int j = s2[h2]; j < s2[h2 + 1]; j++) {
                                    const T3& q = t[i2[j]];
                                    float d[3], d2 = 0, pl = 0, nn = 0;
                                    for (int k = 0; k < 3; k++) {
                                        d[k] = q.p[k] - s.p[k];
                                        d2 += d[k] * d[k];
                                        pl += d[k] * s.n[k];
                                        nn += q.n[k] * s.n[k];
                                    }
                                    if (d2 >= best || (nn > .9f && fabsf(pl) < .012f) || pl < -.02f)
                                        continue;
                                    best = d2;
                                }
                            }
                    for (int k = i; k < std::min(M, i + 8); k++)
                        gap[k] = sqrtf(best);
                }
            });
        for (auto& x : th)
            x.join();
    }
    const float sl[3] = {1e9f, .5f, .2f};
    for (int it = 0; it < 3; it++) {
        b.assign(M * 3, 0);
        std::vector<std::thread> th;
        const int NT = c > 3 ? atoi(v[3]) : 3;
        for (int w = 0; w < NT; w++)
            th.emplace_back([&, w] {
                std::vector<float> lum;
                for (int i = w; i < M; i += NT) {
                    const T3& s = t[i];
                    const float r = std::clamp(gap[i] * .55f, it ? .045f : .05f, .30f), r2 = r * r;
                    const int step = std::max(1, (int)(r2 / (.075f * .075f)));
                    int g0[3], g1[3];
                    for (int k = 0; k < 3; k++) {
                        g0[k] = (int)floorf((s.p[k] - r) / cell);
                        g1[k] = (int)floorf((s.p[k] + r) / cell);
                    }
                    float acc[3] = {}, W = 0, cap = 1e9f, low = 0;
                    const float l0 = logf(a[i * 3] + a[i * 3 + 1] + a[i * 3 + 2] + .01f);
                    for (int go = it ? 1 : 0; go < 2; go++) {
                        if (!go)
                            lum.clear();
                        for (int z = g0[2]; z <= g1[2]; z++)
                            for (int y = g0[1]; y <= g1[1]; y++)
                                for (int x = g0[0]; x <= g1[0]; x++) {
                                    int hsh = key(x, y, z);
                                    for (int j = st[hsh]; j < st[hsh + 1]; j++) {
                                        if (step > 1) {
                                            unsigned q = (unsigned)i * 2654435761u ^
                                                         (unsigned)(j + it * 7919) * 2246822519u;
                                            q ^= q >> 15;
                                            q *= 3266489917u;
                                            q ^= q >> 13;
                                            if (q % step)
                                                continue;
                                        }
                                        const T3& q = t[id[j]];
                                        const float* E = &a[id[j] * 3];
                                        if (!ok[id[j]] && !it)
                                            continue;
                                        float dx = q.p[0] - s.p[0], dy = q.p[1] - s.p[1],
                                              dz = q.p[2] - s.p[2], d2 = dx * dx + dy * dy + dz * dz;
                                        if (d2 > r2)
                                            continue;
                                        float nn = q.n[0] * s.n[0] + q.n[1] * s.n[1] + q.n[2] * s.n[2];
                                        if (nn < .7f)
                                            continue;
                                        float pl = fabsf(dx * s.n[0] + dy * s.n[1] + dz * s.n[2]);
                                        if (pl > std::min(.3f * r, .015f))
                                            continue;
                                        float L = E[0] + E[1] + E[2];
                                        if (!go) {
                                            lum.push_back(L);
                                            continue;
                                        }
                                        if (L < low)
                                            continue;
                                        float ww = (1 - d2 / r2) * nn * nn * nn * nn;
                                        if (it) {
                                            float dl = (logf(L + .01f) - l0) / sl[it];
                                            ww *= expf(-dl * dl);
                                        }
                                        float m = L > cap ? cap / L : 1;
                                        for (int k = 0; k < 3; k++)
                                            acc[k] += E[k] * m * ww;
                                        W += ww;
                                    }
                                }
                        if (!go && lum.size() > 5) {
                            auto m = lum.begin() + lum.size() / 2;
                            std::nth_element(lum.begin(), m, lum.end());
                            cap = *m * 4 + .02f;
                            low = *m * .15f;
                        }
                    }  // firefly limit from the local median; texels buried in other geometry are ignored
                    for (int k = 0; k < 3; k++)
                        b[i * 3 + k] = W > 0 ? acc[k] / W : a[i * 3 + k];
                }
            });
        for (auto& x : th)
            x.join();
        a.swap(b);
    }
    std::vector<unsigned char> cov(R * R);
    for (int i = 0; i < M; i++) {
        for (int k = 0; k < 3; k++)
            e[t[i].px * 3 + k] = a[i * 3 + k];
        cov[t[i].px] = (a[i * 3] + a[i * 3 + 1] + a[i * 3 + 2]) > 0;
    }
    f = fopen(v[2], "wb");
    fwrite(e.data(), 4, e.size(), f);
    fwrite(cov.data(), 1, cov.size(), f);
    fclose(f);
    if (c > 4) {
        f = fopen(v[4], "wb");
        for (auto& q : t) {
            fwrite(&q.px, 4, 1, f);
            fwrite(q.p, 4, 3, f);
            fwrite(q.n, 4, 3, f);
        }
        fclose(f);
    }  // texel positions for the panel pass
    printf("lmfilter %d texels of %d\n", M, R * R);
}
