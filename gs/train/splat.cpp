// splat train  --data DIR --out DIR [--iters 7000 --init 120000 --max 250000 --threads 2 --minutes M ...]
// splat render --model F.gs --data DIR --out DIR [--split test]     -> <name>.f32  (H*W*5: linear rgb, alpha,
// sum w z) splat export --model F.gs --out F.pbin [--codebook 4096 --decoded F2.gs]
#include "io.hpp"
#include <chrono>
#include <random>
#include <unordered_set>
#include <sys/resource.h>
#include <sys/stat.h>
using namespace gs;
static std::map<std::string, std::string> opt;
static double num(const char* k, double d) {
    auto i = opt.find(k);
    return i == opt.end() ? d : atof(i->second.c_str());
}
static std::string str(const char* k, const char* d = "") {
    auto i = opt.find(k);
    return i == opt.end() ? d : i->second;
}
static double now() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
static double rssMB() {
    rusage r;
    getrusage(RUSAGE_SELF, &r);
    return r.ru_maxrss / 1024.;
}
static double disp(double x) {
    x = 1 - std::exp(-1.2 * std::max(0., x));
    return x < .0031308 ? 12.92 * x : 1.055 * std::pow(x, 1 / 2.4) - .055;
}

struct Data {
    View v;
    Target<float> t;
    std::vector<float> raw;
};  // raw kept only until initialisation
static Data loadView(const std::string& dir, const View& v) {
    Data d;
    d.v = v;
    std::string s = slurp(dir + "/" + v.name + ".f32");
    size_t n = (size_t)v.K.w * v.K.h;
    d.raw.resize(n * 8);
    memcpy(d.raw.data(), s.data(), std::min(s.size(), n * 32));
    auto& t = d.t;
    t.w = v.K.w;
    t.h = v.K.h;
    t.tone3.resize(3 * n);
    t.alpha.resize(n);
    t.z.resize(n);
    for (size_t i = 0; i < n; i++) {
        for (int c = 0; c < 3; c++)
            t.tone3[c * n + i] = tone(std::max(0.f, d.raw[i * 8 + c]));
        t.alpha[i] = d.raw[i * 8 + 3];
        float z = d.raw[i * 8 + 4];
        int x = i % t.w, y = i / t.w;
        bool ok = z > 0 && t.alpha[i] > .99f;
        // the depth pass is a single centre sample: do not supervise across discontinuities
        auto chk = [&](int X, int Y) {
            if (X < 0 || Y < 0 || X >= t.w || Y >= t.h)
                return;
            float q = d.raw[((size_t)Y * t.w + X) * 8 + 4];
            if (std::abs(q - z) > .08f * z)
                ok = false;
        };
        chk(x - 1, y);
        chk(x + 1, y);
        chk(x, y - 1);
        chk(x, y + 1);
        t.z[i] = ok ? z : 0;
    }
    return d;
}

// depth-unprojected, normal-aligned discs; finest observation of each location wins
static Cloud initCloud(std::vector<Data>& D, size_t target, std::mt19937& rng) {
    struct Cand {
        float h;
        uint32_t v, p;
    };
    std::vector<Cand> cand;
    for (uint32_t v = 0; v < D.size(); v++) {
        auto& t = D[v].t;
        size_t n = (size_t)t.w * t.h;
        for (uint32_t p = 0; p < n; p++) {
            if (rng() & 3)
                continue;
            const float* r = &D[v].raw[p * 8];
            if (r[4] <= 0 || r[3] < .5f)
                continue;
            int x = p % t.w, y = p / t.w;
            if (x < 2 || y < 2 || x >= t.w - 2 || y >= t.h - 2)
                continue;
            float g = 0;
            for (int c = 0; c < 3; c++) {
                const float* q = &t.tone3[c * n + p];
                g = std::max(g, std::max(std::abs(q[2] - q[-2]), std::abs(q[2 * t.w] - q[-2 * (long)t.w])));
            }
            bool edge = t.z[p] == 0;
            float k = edge ? 1.f : std::clamp(.06f / (g + 1e-4f), 1.f, 3.5f);
            cand.push_back({r[4] / (float)D[v].v.K.fx * k, v, p});
        }
    }
    std::sort(cand.begin(), cand.end(), [](auto& a, auto& b) { return a.h < b.h; });
    auto run = [&](float s, std::vector<std::pair<uint32_t, float>>& out) {
        out.clear();
        std::unordered_set<uint64_t> occ;
        occ.reserve(target * 6);
        for (uint32_t i = 0; i < cand.size() && out.size() <= target * 1.3; i++) {
            auto& c = cand[i];
            float h = std::max(c.h * s, .002f);
            int lv = std::clamp((int)std::lround(std::log2(h / .002f) * 2), 0, 23);
            h = .002f * std::exp2(lv / 2.f);
            const Camera& K = D[c.v].v.K;
            float z = D[c.v].raw[c.p * 8 + 4];
            double e[3] = {(c.p % K.w + .5 - K.cx) / K.fx * z, (c.p / K.w + .5 - K.cy) / K.fy * z, z}, w[3];
            for (int j = 0; j < 3; j++)
                w[j] = K.c[j] + K.R[j] * e[0] + K.R[3 + j] * e[1] + K.R[6 + j] * e[2];
            auto key = [&](int l) {
                float H = .002f * std::exp2(l / 2.f);
                uint64_t k = l;
                for (int j = 0; j < 3; j++)
                    k = k * 1000003u + (uint64_t)(int64_t)std::floor(w[j] / H + 1e4);
                return k * 0x9E3779B97F4A7C15ull;
            };
            if (occ.count(key(lv)))
                continue;
            for (int l = lv; l < 24; l++)
                occ.insert(key(l));
            out.push_back({i, h});
        }
    };
    std::vector<std::pair<uint32_t, float>> pts;
    float lo = .5f, hi = 40.f;
    for (int it = 0; it < 9; it++) {
        float m = std::sqrt(lo * hi);
        run(m, pts);
        if (pts.size() > target)
            lo = m;
        else
            hi = m;
    }
    run(hi, pts);
    Cloud P(pts.size() * NP, 0.f);
    for (size_t i = 0; i < pts.size(); i++) {
        auto& c = cand[pts[i].first];
        const Camera& K = D[c.v].v.K;
        const float* r = &D[c.v].raw[c.p * 8];
        float* p = &P[i * NP];
        double z = r[4], e[3] = {(c.p % K.w + .5 - K.cx) / K.fx * z, (c.p / K.w + .5 - K.cy) / K.fy * z, z};
        for (int j = 0; j < 3; j++)
            p[j] = float(K.c[j] + K.R[j] * e[0] + K.R[3 + j] * e[1] + K.R[6 + j] * e[2]);
        float h = pts[i].second;
        p[3] = p[4] = std::log(.6f * h);
        p[5] = std::log(std::max(.0005f, .12f * h));
        float nx = r[5], ny = r[6], nz = r[7], l = std::sqrt(nx * nx + ny * ny + nz * nz);
        if (l < .1f) {
            nx = 0;
            ny = 0;
            nz = 1;
            p[5] = p[3];
            l = 1;
        }
        nx /= l;
        ny /= l;
        nz /= l;
        float q[4] = {1 + nz, -ny, nx, 0};
        if (nz < -.9999f) {
            q[0] = 0;
            q[1] = 1;
            q[2] = 0;
        }
        l = std::sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2]);
        for (int j = 0; j < 4; j++)
            p[6 + j] = q[j] / l;
        p[10] = 1.0f;
        for (int k = 0; k < 3; k++)
            p[11 + k] = float(softplusInv(r[k]) / SHC[0]);
    }
    return P;
}

static void metrics(const Image<float>& im, const Target<float>& t, double& psnr) {
    size_t n = (size_t)im.w * im.h;
    double e = 0;
    for (size_t i = 0; i < 3 * n; i++) {
        double g = std::expm1(t.tone3[i] * std::log1p(MU)) / MU, d = disp(im.d[i]) - disp(g);
        e += d * d;
    }
    psnr = -10 * std::log10(e / (3 * n));
}

static int train() {
    std::string dir = str("data"), out = str("out");
    mkdir(out.c_str(), 0755);
    std::mt19937 rng((unsigned)num("seed", 1));
    double T0 = now();
    std::vector<Data> D, V;
    for (auto& v : loadCams(dir + "/cams.json")) {
        Data d = loadView(dir, v);
        if (v.split == "train")
            D.push_back(std::move(d));
        else {
            d.raw.clear();
            d.raw.shrink_to_fit();
            V.push_back(std::move(d));
        }
    }
    const int iters = (int)num("iters", 7000);
    const size_t maxN = (size_t)num("max", 250000);
    const double lrPos0 = num("lr-pos", 3e-4), lrPos1 = lrPos0 * .01, thr = num("grad", 0.0002),
                 budget = num("minutes", 1e9) * 60;
    const int dFrom = 400, dTo = (int)(iters * num("densify-until", .6)), dEvery = 100,
              shEvery = (int)num("sh-every", 700), resetAt = (int)num("reset", 0),
              save = (int)num("save", 1000);
    Cloud P =
        str("resume").empty() ? initCloud(D, (size_t)num("init", 120000), rng) : loadCloud(str("resume"));
    size_t N = P.size() / NP;
    for (auto& d : D) {
        d.raw.clear();
        d.raw.shrink_to_fit();
    }
    printf(
        "%zu train, %zu test views, init %zu splats in %.1fs, loss = .8 L1 + .2 DSSIM (log tone) + depth + "
        "alpha\n",
        D.size(), V.size(), N, now() - T0);
    fflush(stdout);
    saveCloud(out + "/init.gs", P);
    std::vector<float> m(P.size(), 0), v(P.size(), 0), gacc(N, 0);
    std::vector<uint32_t> cnt(N, 0);
    Raster<float> R;
    Loss<float> L;
    LossCfg cfg;
    Image<float> im, g;
    double T1 = now(), tw[4] = {}, avg[4] = {};
    int na = 0;
    std::vector<int> perm;
    FILE* csv = fopen((out + "/log.csv").c_str(), "w");
    fprintf(csv, "iter,seconds,splats,l1,ssim,depth,alpha,heldout_psnr\n");
    std::vector<float> lr(NP);
    int it = 1;
    auto evalAll = [&] {
        double s = 0;
        for (auto& d : V) {
            R.prepare(P.data(), N, d.v.K);
            R.forward(im);
            double p;
            metrics(im, d.t, p);
            s += p;
        }
        return V.empty() ? 0. : s / V.size();
    };
    for (; it <= iters; it++) {
        double frac = std::min(1., it / (double)iters);
        if (perm.empty()) {
            perm.resize(D.size());
            std::iota(perm.begin(), perm.end(), 0);
            std::shuffle(perm.begin(), perm.end(), rng);
        }
        Data& d = D[perm.back()];
        perm.pop_back();
        int deg = std::min(2, it / shEvery);
        R.shN = (deg + 1) * (deg + 1);
        cfg.depth = num("depth", .2) * std::pow(.1, frac);
        double a = now();
        R.prepare(P.data(), N, d.v.K);
        double b = now();
        R.forward(im);
        double c = now();
        double parts[4];
        L.eval(im, d.t, cfg, &g, parts);
        double e = now();
        R.backward(g);
        double f = now();
        tw[0] += b - a;
        tw[1] += c - b;
        tw[2] += e - c;
        tw[3] += f - e;
        for (int k = 0; k < 4; k++)
            avg[k] += parts[k];
        na++;
        for (int k = 0; k < NP; k++)
            lr[k] = float(k < 3    ? lrPos0 * std::pow(lrPos1 / lrPos0, frac)
                          : k < 6  ? .005
                          : k < 10 ? .001
                          : k < 11 ? .03
                                   : (k < 14 ? .004 : .0003) * (frac > .5 ? std::pow(.1, 2 * frac - 1) : 1));
        const float b1 = .9f, b2 = .999f, c1 = 1 / (1 - std::pow(b1, (float)it)),
                    c2 = 1 / (1 - std::pow(b2, (float)it));
        // sparse-aware Adam: visible splats get their gradient, the others decay their moments
        std::vector<int32_t> vis(N, -1);
        for (size_t i = 0; i < R.pr.size(); i++)
            vis[R.pr[i].id] = (int)i;
        const Camera& K = d.v.K;
        parallel(N, 4096, [&](size_t B, size_t E, int) {
            Geo<float> ge;
            Proj<float> o;
            for (size_t i = B; i < E; i++) {
                float gr[NP], *p = &P[i * NP], *mm = &m[i * NP], *vv = &v[i * NP];
                if (vis[i] >= 0) {
                    project(p, K, ge, o, R.shN);
                    auto& G = R.acc[0][vis[i]];
                    backproject(p, K, ge, o, G, R.shN, gr);
                    float nn = 0;
                    for (int k = 0; k < NP; k++)
                        nn += gr[k];
                    if (!std::isfinite(nn))
                        memset(gr, 0, sizeof gr);
                    gacc[i] += std::sqrt(G.u * G.u + G.v * G.v) * K.w * .5f;
                    cnt[i]++;
                } else
                    memset(gr, 0, sizeof gr);
                for (int k = 0; k < NP; k++) {
                    mm[k] = b1 * mm[k] + (1 - b1) * gr[k];
                    vv[k] = b2 * vv[k] + (1 - b2) * gr[k] * gr[k];
                    p[k] -= lr[k] * mm[k] * c1 / (std::sqrt(vv[k] * c2) + 1e-15f);
                }
                for (int k = 3; k < 6; k++)
                    p[k] = std::clamp(p[k], -8.5f, 0.f);
                p[10] = std::clamp(p[10], -8.f, 7.f);
            }
        });
        if (it >= dFrom && it <= dTo && it % dEvery == 0) {  // densify and prune
            std::vector<uint32_t> want;
            std::vector<float> sc(N);
            for (size_t i = 0; i < N; i++) {
                sc[i] = cnt[i] ? gacc[i] / cnt[i] : 0;
                if (sc[i] > thr)
                    want.push_back((uint32_t)i);
            }
            size_t alive = 0;
            std::vector<char> kill(N, 0);
            for (size_t i = 0; i < N; i++) {
                const float* p = &P[i * NP];
                float mx = std::max({p[3], p[4], p[5]});
                kill[i] = p[10] < -4.6f || mx > std::log(.8f);
                alive += !kill[i];
            }
            size_t room = maxN > alive ? maxN - alive : 0;
            if (want.size() > room) {
                std::nth_element(want.begin(), want.begin() + room, want.end(),
                                 [&](uint32_t a, uint32_t b) { return sc[a] > sc[b]; });
                want.resize(room);
            }
            size_t nc = 0, ns = 0;
            std::normal_distribution<float> G01;
            Cloud add;
            for (uint32_t i : want) {
                if (kill[i])
                    continue;
                float* p = &P[i * NP];
                float mx = std::exp(std::max({p[3], p[4], p[5]}));
                float q[NP];
                memcpy(q, p, sizeof q);
                if (mx > .012f) {
                    float Rq[9], l;
                    quatMat(p + 6, Rq, l);
                    float c0[3] = {p[0], p[1], p[2]};
                    for (float* t : {p, q}) {
                        float s[3];
                        for (int k = 0; k < 3; k++)
                            s[k] = std::exp(q[3 + k]) * std::clamp(G01(rng), -2.f, 2.f);
                        for (int j = 0; j < 3; j++)
                            t[j] = c0[j] + Rq[3 * j] * s[0] + Rq[3 * j + 1] * s[1] + Rq[3 * j + 2] * s[2];
                    }
                    for (float* t : {p, q})
                        for (int k = 3; k < 6; k++)
                            t[k] -= std::log(1.6f);
                    memset(&m[i * NP], 0, NP * 4);
                    memset(&v[i * NP], 0, NP * 4);
                    ns++;
                } else
                    nc++;  // split : clone
                add.insert(add.end(), q, q + NP);
            }
            size_t w = 0;
            for (size_t i = 0; i < N; i++)
                if (!kill[i]) {
                    if (w != i) {
                        memcpy(&P[w * NP], &P[i * NP], NP * 4);
                        memcpy(&m[w * NP], &m[i * NP], NP * 4);
                        memcpy(&v[w * NP], &v[i * NP], NP * 4);
                    }
                    w++;
                }
            size_t killed = N - w;
            P.resize(w * NP);
            m.resize(w * NP);
            v.resize(w * NP);
            P.insert(P.end(), add.begin(), add.end());
            N = P.size() / NP;
            m.resize(N * NP, 0);
            v.resize(N * NP, 0);
            gacc.assign(N, 0);
            cnt.assign(N, 0);
            if (it % 500 == 0)
                printf("  densify @%d: clone %zu split %zu prune %zu -> %zu\n", it, nc, ns, killed, N);
        }
        if (resetAt && it % resetAt == 0 && it < dTo)
            for (size_t i = 0; i < N; i++) {
                P[i * NP + 10] = std::min(P[i * NP + 10], -2.2f);
                m[i * NP + 10] = v[i * NP + 10] = 0;
            }
        bool stop = now() - T1 > budget;
        if (it % 100 == 0 || it == 1 || stop) {
            double s = now() - T1, ho = it % 1000 == 0 || it == 1 || stop ? evalAll() : 0;
            printf(
                "it %5d %6.0fs N %zu L1 %.4f SSIM %.4f depth %.4f alpha %.4f | ms prep %.0f fwd %.0f loss "
                "%.0f bwd %.0f",
                it, s, N, avg[0] / na, avg[1] / na, avg[2] / na, avg[3] / na, 1e3 * tw[0] / na,
                1e3 * tw[1] / na, 1e3 * tw[2] / na, 1e3 * tw[3] / na);
            if (ho)
                printf(" | HELD-OUT PSNR %.2f", ho);
            puts("");
            fflush(stdout);
            fprintf(csv, "%d,%.1f,%zu,%.5f,%.5f,%.5f,%.5f,%.3f\n", it, s, N, avg[0] / na, avg[1] / na,
                    avg[2] / na, avg[3] / na, ho);
            fflush(csv);
            memset(avg, 0, sizeof avg);
            memset(tw, 0, sizeof tw);
            na = 0;
        }
        if (it % save == 0 || stop)
            saveCloud(out + "/model.gs", P);
        if (stop)
            break;
    }
    saveCloud(out + "/model.gs", P);
    it = std::min(it, iters);
    double sec = now() - T1;
    FILE* j = fopen((out + "/train.json").c_str(), "w");
    fprintf(j, "{\"iterations\":%d,\"seconds\":%.1f,\"splats\":%zu,\"threads\":%d,\"peak_rss_mb\":%.0f}\n",
            it, sec, N, g_threads, rssMB());
    fclose(j);
    printf("done: %d iterations, %.0f s, %zu splats, peak RSS %.0f MB\n", it, sec, N, rssMB());
    return 0;
}

static int render() {
    Cloud P = loadCloud(str("model"));
    std::string out = str("out"), sp = str("split", "test");
    mkdir(out.c_str(), 0755);
    Raster<float> R;
    Image<float> im;
    double t = 0;
    int n = 0;
    for (auto& v : loadCams(str("data") + "/cams.json")) {
        if (sp != "all" && v.split != sp)
            continue;
        double a = now();
        R.prepare(P.data(), P.size() / NP, v.K);
        R.forward(im);
        t += now() - a;
        n++;
        size_t px = (size_t)im.w * im.h;
        std::vector<float> o(px * 5);
        for (size_t i = 0; i < px; i++)
            for (int c = 0; c < 5; c++)
                o[i * 5 + c] = im.d[c * px + i];
        FILE* f = fopen((out + "/" + v.name + ".f32").c_str(), "wb");
        fwrite(o.data(), 4, o.size(), f);
        fclose(f);
    }
    printf("%d views, %zu splats, %.1f ms/view on %d threads\n", n, P.size() / NP, 1e3 * t / n, g_threads);
    return 0;
}

static uint16_t f16(float f) {
    _Float16 h = (_Float16)f;
    uint16_t u;
    memcpy(&u, &h, 2);
    return u;
}
static float f32(uint16_t u) {
    _Float16 h;
    memcpy(&h, &u, 2);
    return (float)h;
}
static int exportPbin() {
    Cloud P = loadCloud(str("model"));
    size_t N = P.size() / NP;
    const int SD = 24;
    int KC = (int)num("codebook", 4096);
    {
        size_t w = 0;
        for (size_t i = 0; i < N; i++)
            if (P[i * NP + 10] > -5.3f) {
                if (w != i)
                    memcpy(&P[w * NP], &P[i * NP], NP * 4);
                w++;
            }
        N = w;
        P.resize(N * NP);
    }  // drop opacity < 0.5 %
    float lo[3] = {1e9, 1e9, 1e9}, hi[3] = {-1e9, -1e9, -1e9};
    for (size_t i = 0; i < N; i++)
        for (int j = 0; j < 3; j++) {
            lo[j] = std::min(lo[j], P[i * NP + j]);
            hi[j] = std::max(hi[j], P[i * NP + j]);
        }
    std::vector<std::pair<uint64_t, uint32_t>> ord(N);
    for (size_t i = 0; i < N; i++) {
        uint64_t k = 0;
        for (int j = 0; j < 3; j++) {
            uint64_t q = (uint64_t)((P[i * NP + j] - lo[j]) / (hi[j] - lo[j] + 1e-9f) * 2097151.f);
            for (int b = 0; b < 21; b++)
                k |= ((q >> b) & 1) << (3 * b + j);
        }
        ord[i] = {k, (uint32_t)i};
    }
    std::sort(ord.begin(), ord.end());
    Cloud Q(P.size());
    for (size_t i = 0; i < N; i++)
        memcpy(&Q[i * NP], &P[ord[i].second * NP], NP * 4);
    // SH codebook: k-means over the 24 view-dependent coefficients
    KC = (int)std::min<size_t>(KC, N);
    std::vector<float> cb((size_t)KC * SD);
    std::vector<uint16_t> lab(N);
    std::mt19937 rng(5);
    for (int k = 0; k < KC; k++)
        memcpy(&cb[(size_t)k * SD], &Q[(rng() % N) * NP + 14], SD * 4);
    auto assign = [&](size_t step) {
        double err = 0;
        std::vector<double> ee(g_threads, 0.);
        parallel((N + step - 1) / step, 512, [&](size_t b, size_t e, int t) {
            for (size_t s = b; s < e; s++) {
                size_t i = s * step;
                const float* x = &Q[i * NP + 14];
                float best = 1e30f;
                int bk = 0;
                for (int k = 0; k < KC; k++) {
                    const float* c = &cb[(size_t)k * SD];
                    float d = 0;
                    for (int j = 0; j < SD; j++) {
                        float q = x[j] - c[j];
                        d += q * q;
                    }
                    if (d < best) {
                        best = d;
                        bk = k;
                    }
                }
                lab[i] = (uint16_t)bk;
                ee[t] += best;
            }
        });
        for (double x : ee)
            err += x;
        return std::sqrt(err / ((N + step - 1) / step) / SD);
    };
    double rms = 0;
    size_t step = std::max<size_t>(1, N / 80000);
    for (int it = 0; it < 8; it++) {
        assign(step);
        std::vector<double> s((size_t)KC * SD, 0.);
        std::vector<int> c(KC, 0);
        for (size_t i = 0; i < N; i += step) {
            c[lab[i]]++;
            for (int j = 0; j < SD; j++)
                s[(size_t)lab[i] * SD + j] += Q[i * NP + 14 + j];
        }
        for (int k = 0; k < KC; k++)
            if (c[k])
                for (int j = 0; j < SD; j++)
                    cb[(size_t)k * SD + j] = float(s[(size_t)k * SD + j] / c[k]);
            else
                memcpy(&cb[(size_t)k * SD], &Q[(rng() % N) * NP + 14], SD * 4);
    }
    rms = assign(1);
    std::vector<uint16_t> cb16(cb.size());
    for (size_t i = 0; i < cb.size(); i++)
        cb16[i] = f16(cb[i]);
    // chunks of 256: posMin3 scaleMin | posExt3 scaleExt | dcMin3 0 | dcExt3 0
    size_t C = (N + 255) / 256;
    std::vector<float> ch(C * 16, 0.f);
    std::vector<uint32_t> sp(N * 6);
    Cloud Dq(Q.size());
    for (size_t c = 0; c < C; c++) {
        size_t b = c * 256, e = std::min(N, b + 256);
        float mn[7], mx[7];
        for (int k = 0; k < 7; k++)
            mn[k] = 1e30f, mx[k] = -1e30f;
        for (size_t i = b; i < e; i++) {
            const float* p = &Q[i * NP];
            for (int j = 0; j < 3; j++) {
                mn[j] = std::min(mn[j], p[j]);
                mx[j] = std::max(mx[j], p[j]);
                mn[3] = std::min(mn[3], p[3 + j]);
                mx[3] = std::max(mx[3], p[3 + j]);
                mn[4 + j] = std::min(mn[4 + j], p[11 + j]);
                mx[4 + j] = std::max(mx[4 + j], p[11 + j]);
            }
        }
        float* h = &ch[c * 16];
        for (int j = 0; j < 4; j++) {
            h[j] = mn[j];
            h[4 + j] = std::max(mx[j] - mn[j], 1e-9f);
        }
        for (int j = 0; j < 3; j++) {
            h[8 + j] = mn[4 + j];
            h[12 + j] = std::max(mx[4 + j] - mn[4 + j], 1e-9f);
        }
        for (size_t i = b; i < e; i++) {
            const float* p = &Q[i * NP];
            float* o = &Dq[i * NP];
            auto q = [&](float x, float m, float s, int n) {
                return (uint32_t)std::clamp(std::lround((x - m) / s * n), 0l, (long)n);
            };
            uint32_t P3[3], C3[3], S3[3];
            for (int j = 0; j < 3; j++) {
                P3[j] = q(p[j], h[j], h[4 + j], 65535);
                o[j] = h[j] + P3[j] / 65535.f * h[4 + j];
                C3[j] = q(p[11 + j], h[8 + j], h[12 + j], 65535);
                o[11 + j] = h[8 + j] + C3[j] / 65535.f * h[12 + j];
                S3[j] = q(p[3 + j], h[3], h[7], 1023);
                o[3 + j] = h[3] + S3[j] / 1023.f * h[7];
            }
            float l = std::sqrt(p[6] * p[6] + p[7] * p[7] + p[8] * p[8] + p[9] * p[9]), n[4];
            int big = 0;
            for (int j = 0; j < 4; j++) {
                n[j] = p[6 + j] / l;
                if (std::abs(n[j]) > std::abs(n[big]))
                    big = j;
            }
            uint32_t qw = big;
            float sg = n[big] < 0 ? -1.f : 1.f, ss = 0;
            int sh = 2;
            for (int j = 0; j < 4; j++)
                if (j != big) {
                    uint32_t u = q(n[j] * sg, -.70710678f, 1.41421356f, 1023);
                    qw |= u << sh;
                    sh += 10;
                    float r = u / 1023.f * 1.41421356f - .70710678f;
                    o[6 + j] = r;
                    ss += r * r;
                }
            o[6 + big] = std::sqrt(std::max(0.f, 1 - ss));
            float op = 1 / (1 + std::exp(-p[10]));
            uint32_t ou = std::clamp<uint32_t>(std::lround(op * 65535), 1u, 65534u);
            float od = ou / 65535.f;
            o[10] = std::log(od / (1 - od));
            for (int j = 0; j < SD; j++)
                o[14 + j] = f32(cb16[(size_t)lab[i] * SD + j]);
            uint32_t* w = &sp[i * 6];
            w[0] = P3[0] | P3[1] << 16;
            w[1] = P3[2] | C3[0] << 16;
            w[2] = C3[1] | C3[2] << 16;
            w[3] = qw;
            w[4] = S3[0] | S3[1] << 10 | S3[2] << 20;
            w[5] = ou | (uint32_t)lab[i] << 16;
        }
    }
    size_t b0 = ch.size() * 4, b1 = sp.size() * 4, b2 = cb16.size() * 2;
    auto al = [](size_t x) { return (x + 15) & ~size_t(15); };
    size_t o1 = al(b0), o2 = o1 + al(b1);
    char hd[1024];
    int n = snprintf(
        hd, sizeof hd,
        "{\"meta\":{\"kind\":\"gaussian-splats\",\"version\":1,\"count\":%zu,\"chunk\":256,\"shDegree\":2,"
        "\"codebook\":%d,\"near\":%g,\"aaVariance\":%g,\"cutoff\":%g,\"detEps\":%g,\"softplus\":%g,"
        "\"bounds\":[%g,%g,%g,%g,%g,%g]},\"streams\":{\"chunks\":{\"type\":\"f32\",\"n\":16,\"count\":%zu,"
        "\"offset\":0},\"splats\":{\"type\":\"u32\",\"n\":6,\"count\":%zu,\"offset\":%zu},\"shCodebook\":{"
        "\"type\":\"f16\",\"n\":24,\"count\":%d,\"offset\":%zu}}}",
        N, KC, ZNEAR, AA, CUT, DETEPS, BETA, lo[0], lo[1], lo[2], hi[0], hi[1], hi[2], C, N, o1, KC, o2);
    std::string f;
    uint32_t mg[2] = {0x4e494250, (uint32_t)n};
    f.append((char*)mg, 8);
    f.append(hd, n);
    f.resize(al(f.size()), 0);
    size_t base = f.size();
    f.append((char*)ch.data(), b0);
    f.resize(base + o1, 0);
    f.append((char*)sp.data(), b1);
    f.resize(base + o2, 0);
    f.append((char*)cb16.data(), b2);
    FILE* h = fopen(str("out").c_str(), "wb");
    fwrite(f.data(), 1, f.size(), h);
    fclose(h);
    if (!str("decoded").empty())
        saveCloud(str("decoded"), Dq);
    printf(
        "%zu splats -> %zu bytes (%.2f B/splat; raw float cloud %zu bytes), SH codebook %d rms error %.5f\n",
        N, f.size(), f.size() / (double)N, N * NP * 4, KC, rms);
    return 0;
}

int main(int c, char** a) {
    setvbuf(stdout, nullptr, _IOLBF, 0);
    for (int i = 2; i + 1 < c; i += 2)
        opt[a[i] + 2] = a[i + 1];
    g_threads = std::min(2, (int)num("threads", 2));
    std::string m = c > 1 ? a[1] : "";
    if (m == "train")
        return train();
    if (m == "render")
        return render();
    if (m == "export")
        return exportPbin();
    puts("splat train|render|export");
    return 1;
}
