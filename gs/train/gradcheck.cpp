// Central finite differences in double precision against the analytic gradient of the complete training loss.
#include "core.hpp"
#include <cstdio>
#include <random>
using namespace gs;
int main() {
    std::mt19937 r(3);
    auto U = [&](double a, double b) { return std::uniform_real_distribution<double>(a, b)(r); };
    Camera K{61, 45, 55, 57, 30.3, 22.1, {}, {}, {}};
    double q[4] = {.9, .2, -.3, .1}, l;
    quatMat(q, K.R, l);
    double c[3] = {.3, -.2, .4};
    for (int i = 0; i < 3; i++) {
        K.c[i] = c[i];
        K.t[i] = -(K.R[3 * i] * c[0] + K.R[3 * i + 1] * c[1] + K.R[3 * i + 2] * c[2]);
    }
    const int N = 40;
    std::vector<double> P(N * NP);
    for (int i = 0; i < N; i++) {
        double *p = &P[i * NP], z = U(1, 4), e[3] = {U(-.5, .5) * z, U(-.35, .35) * z, z};
        for (int j = 0; j < 3; j++)
            p[j] = c[j] + K.R[j] * e[0] + K.R[3 + j] * e[1] + K.R[6 + j] * e[2];
        for (int j = 0; j < 3; j++)
            p[3 + j] = std::log(U(.02, .3));
        for (int j = 0; j < 4; j++)
            p[6 + j] = U(-1, 1);
        p[10] = U(-2, 2.5);
        for (int j = 0; j < 27; j++)
            p[11 + j] = j < 3 ? U(.2, 4) : U(-.4, .4);
    }
    Target<double> t{K.w, K.h, {}, {}, {}};
    size_t n = K.w * K.h;
    for (size_t i = 0; i < 3 * n; i++)
        t.tone3.push_back(U(0, 1.2));
    for (size_t i = 0; i < n; i++) {
        t.alpha.push_back(U(0, 1));
        t.z.push_back(U(0, 1) < .1 ? 0 : U(1, 4));
    }
    Raster<double> R;
    R.earlyOut = false;
    Loss<double> L;
    LossCfg cfg;
    Image<double> im, g;
    auto f = [&] {
        R.prepare(P.data(), N, K);
        R.forward(im);
        return L.eval(im, t, cfg, nullptr);
    };
    R.prepare(P.data(), N, K);
    R.forward(im);
    double L0 = L.eval(im, t, cfg, &g);
    R.backward(g);
    std::vector<double> G(N * NP, 0.);
    for (size_t i = 0; i < R.pr.size(); i++) {
        Geo<double> ge;
        Proj<double> o;
        auto id = R.pr[i].id;
        project(&P[id * NP], K, ge, o, 9);
        backproject(&P[id * NP], K, ge, o, R.acc[0][i], 9, &G[id * NP]);
    }
    struct {
        const char* n;
        int a, b;
    } grp[] = {{"position", 0, 3},      {"log-scale", 3, 6},     {"quaternion", 6, 10},  {"opacity", 10, 11},
               {"SH degree 0", 11, 14}, {"SH degree 1", 14, 23}, {"SH degree 2", 23, 38}};
    printf(
        "loss %.6f, %zu of %d splats visible; h=1e-6, central differences\n%-13s %8s %12s %12s %12s %12s\n",
        L0, R.pr.size(), N, "parameter", "checked", "|grad| max", "max abs err", "rel L2 err", "median rel");
    bool ok = true;
    for (auto& s : grp) {
        double e2 = 0, g2 = 0, ma = 0, mg = 0;
        int cnt = 0;
        std::vector<double> rel;
        for (int i = 0; i < N; i++)
            for (int j = s.a; j < s.b; j++) {
                double& p = P[i * NP + j];
                double o = p, h = 1e-6;
                p = o + h;
                double a = f();
                p = o - h;
                double b = f();
                p = o;
                double fd = (a - b) / (2 * h), e = fd - G[i * NP + j];
                e2 += e * e;
                g2 += fd * fd;
                ma = std::max(ma, std::abs(e));
                mg = std::max(mg, std::abs(fd));
                rel.push_back(std::abs(e) / std::max(std::abs(fd), 1e-9));
                cnt++;
            }
        std::nth_element(rel.begin(), rel.begin() + rel.size() / 2, rel.end());
        double re = std::sqrt(e2 / g2);
        ok &= re < 1e-3;
        printf("%-13s %8d %12.3e %12.3e %12.3e %12.3e\n", s.n, cnt, mg, ma, re, rel[rel.size() / 2]);
    }
    puts(ok ? "PASS (relative L2 < 1e-3)" : "FAIL");
    return !ok;
}
