// Native helpers: UV rasteriser, BVH-free grid raycast/closest point, XPBD cloth. gcc -O3 -march=native
// -fopenmp -shared -fPIC
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef float f;
typedef double D;
// rasterise triangles in uv (pixel units) writing nc interpolated attributes per corner. attr: ntri*3*nc ;
// img: h*w*nc ; mask h*w (tri+1)
void raster(int nt, const f* uv, const f* attr, int nc, int w, int h, f* img, int* mask) {
#pragma omp parallel for schedule(dynamic, 256) num_threads(2)
    for (int t = 0; t < nt; t++) {
        const f *a = uv + 6 * t, *b = a + 2, *c = a + 4;
        f ar = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]);
        if (fabsf(ar) < 1e-12f)
            continue;
        int x0 = floorf(fminf(a[0], fminf(b[0], c[0])) - 1), x1 = ceilf(fmaxf(a[0], fmaxf(b[0], c[0])) + 1),
            y0 = floorf(fminf(a[1], fminf(b[1], c[1])) - 1), y1 = ceilf(fmaxf(a[1], fmaxf(b[1], c[1])) + 1);
        if (x0 < 0)
            x0 = 0;
        if (y0 < 0)
            y0 = 0;
        if (x1 > w - 1)
            x1 = w - 1;
        if (y1 > h - 1)
            y1 = h - 1;
        for (int y = y0; y <= y1; y++)
            for (int x = x0; x <= x1; x++) {
                f px = x + .5f, py = y + .5f;
                f l0 = ((b[0] - px) * (c[1] - py) - (c[0] - px) * (b[1] - py)) / ar,
                  l1 = ((c[0] - px) * (a[1] - py) - (a[0] - px) * (c[1] - py)) / ar, l2 = 1 - l0 - l1;
                if (l0 < -1e-4f || l1 < -1e-4f || l2 < -1e-4f)
                    continue;
                long i = (long)y * w + x;
                mask[i] = t + 1;
                const f* A = attr + (long)t * 3 * nc;
                for (int k = 0; k < nc; k++)
                    img[i * nc + k] = l0 * A[k] + l1 * A[nc + k] + l2 * A[2 * nc + k];
            }
    }
}
// uniform grid over triangles for closest point and rays
typedef struct {
    int n[3];
    D o[3], cs;
    int *st, *it;
    int nt;
    const D* V;
    const int* T;
} G;
static int cl(int a, int b) {
    return a < 0 ? 0 : a >= b ? b - 1 : a;
}
void* grid_new(int nv, const D* V, int nt, const int* T, D cs) {
    G* g = calloc(1, sizeof(G));
    D lo[3] = {1e9, 1e9, 1e9}, hi[3] = {-1e9, -1e9, -1e9};
    for (int i = 0; i < nt * 3; i++)
        for (int k = 0; k < 3; k++) {
            D x = V[T[i] * 3 + k];
            if (x < lo[k])
                lo[k] = x;
            if (x > hi[k])
                hi[k] = x;
        }
    g->cs = cs;
    for (int k = 0; k < 3; k++) {
        g->o[k] = lo[k] - cs * .5;
        g->n[k] = (int)((hi[k] - lo[k]) / cs) + 2;
    }
    long N = (long)g->n[0] * g->n[1] * g->n[2];
    g->st = calloc(N + 1, 4);
    g->V = V;
    g->T = T;
    g->nt = nt;
    for (int pass = 0; pass < 2; pass++) {
        if (pass) {
            int s = 0;
            for (long i = 0; i <= N; i++) {
                int c = g->st[i];
                g->st[i] = s;
                s += c;
            }
            g->it = malloc(4 * (size_t)s + 4);
        }
        for (int t = 0; t < nt; t++) {
            int a[3], b[3];
            for (int k = 0; k < 3; k++) {
                D x = V[T[3 * t] * 3 + k], y = V[T[3 * t + 1] * 3 + k], z = V[T[3 * t + 2] * 3 + k];
                a[k] = cl((int)((fmin(x, fmin(y, z)) - g->o[k]) / cs), g->n[k]);
                b[k] = cl((int)((fmax(x, fmax(y, z)) - g->o[k]) / cs), g->n[k]);
            }
            for (int z = a[2]; z <= b[2]; z++)
                for (int y = a[1]; y <= b[1]; y++)
                    for (int x = a[0]; x <= b[0]; x++) {
                        long c = ((long)z * g->n[1] + y) * g->n[0] + x;
                        if (pass)
                            g->it[g->st[c]++] = t;
                        else
                            g->st[c]++;
                    }
        }
        if (pass) {
            for (long i = N; i > 0; i--)
                g->st[i] = g->st[i - 1];
            g->st[0] = 0;
        }
    }
    return g;
}
void grid_free(void* p) {
    G* g = p;
    free(g->st);
    free(g->it);
    free(g);
}
static D cptri(const D* p, const D* a, const D* b, const D* c, D* q, D* bc) {
    D ab[3], ac[3], ap[3];
    for (int k = 0; k < 3; k++) {
        ab[k] = b[k] - a[k];
        ac[k] = c[k] - a[k];
        ap[k] = p[k] - a[k];
    }
#define DOT(u, v) (u[0] * v[0] + u[1] * v[1] + u[2] * v[2])
    D d1 = DOT(ab, ap), d2 = DOT(ac, ap), v, w;
    D bp[3], cp[3];
    for (int k = 0; k < 3; k++) {
        bp[k] = p[k] - b[k];
        cp[k] = p[k] - c[k];
    }
    D d3 = DOT(ab, bp), d4 = DOT(ac, bp), d5 = DOT(ab, cp), d6 = DOT(ac, cp);
    D vc = d1 * d4 - d3 * d2, vb = d5 * d2 - d1 * d6, va = d3 * d6 - d5 * d4;
    if (d1 <= 0 && d2 <= 0) {
        v = 0;
        w = 0;
    } else if (d3 >= 0 && d4 <= d3) {
        v = 1;
        w = 0;
    } else if (vc <= 0 && d1 >= 0 && d3 <= 0) {
        v = d1 / (d1 - d3);
        w = 0;
    } else if (d6 >= 0 && d5 <= d6) {
        v = 0;
        w = 1;
    } else if (vb <= 0 && d2 >= 0 && d6 <= 0) {
        v = 0;
        w = d2 / (d2 - d6);
    } else if (va <= 0 && (d4 - d3) >= 0 && (d5 - d6) >= 0) {
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
        v = 1 - w;
    } else {
        D de = 1 / (va + vb + vc);
        v = vb * de;
        w = vc * de;
    }
    D s = 0;
    for (int k = 0; k < 3; k++) {
        q[k] = a[k] + ab[k] * v + ac[k] * w;
        s += (p[k] - q[k]) * (p[k] - q[k]);
    }
    bc[0] = 1 - v - w;
    bc[1] = v;
    bc[2] = w;
    return s;
}
static int closest(const G* g, const D* p, D rmax, D* q, D* bc) {
    D best = rmax * rmax;
    int bt = -1;
    int c[3];
    for (int k = 0; k < 3; k++)
        c[k] = (int)floor((p[k] - g->o[k]) / g->cs);
    int R = (int)(rmax / g->cs) + 1;
    for (int r = 0; r <= R; r++) {
        if (bt >= 0 && (r - 1) * g->cs > 0 && best <= (r - 1) * g->cs * (r - 1) * g->cs)
            break;
        for (int z = c[2] - r; z <= c[2] + r; z++) {
            if (z < 0 || z >= g->n[2])
                continue;
            for (int y = c[1] - r; y <= c[1] + r; y++) {
                if (y < 0 || y >= g->n[1])
                    continue;
                int shell = (abs(z - c[2]) == r || abs(y - c[1]) == r);
                for (int x = c[0] - r; x <= c[0] + r; x += (shell || r == 0) ? 1 : 2 * r) {
                    if (x < 0 || x >= g->n[0])
                        continue;
                    long cc = ((long)z * g->n[1] + y) * g->n[0] + x;
                    for (int i = g->st[cc]; i < g->st[cc + 1]; i++) {
                        int t = g->it[i];
                        D qq[3], b[3];
                        D s = cptri(p, g->V + 3 * g->T[3 * t], g->V + 3 * g->T[3 * t + 1],
                                    g->V + 3 * g->T[3 * t + 2], qq, b);
                        if (s < best) {
                            best = s;
                            bt = t;
                            memcpy(q, qq, 24);
                            memcpy(bc, b, 24);
                        }
                    }
                }
            }
        }
    }
    return bt;
}
void grid_closest(void* g, int n, const D* P, D rmax, int* tri, D* Q, D* BC) {
#pragma omp parallel for schedule(dynamic, 512) num_threads(2)
    for (int i = 0; i < n; i++)
        tri[i] = closest(g, P + 3 * i, rmax, Q + 3 * i, BC + 3 * i);
}
void grid_ray(void* gp, int n, const D* O, const D* Dr, D tmax, D* tout, int* tri, D* bcs) {
    G* g = gp;
#pragma omp parallel for schedule(dynamic, 256) num_threads(2)
    for (int i = 0; i < n; i++) {
        const D *o = O + 3 * i, *d = Dr + 3 * i;
        D best = tmax;
        int bt = -1;
        D st = g->cs * .5;
        long last = -1;
        for (D s = 0; s < best + 2 * g->cs; s += st)
            for (int oz = -1; oz <= 1; oz++)
                for (int oy = -1; oy <= 1; oy++)
                    for (int ox = -1; ox <= 1; ox++) {
                        int c[3];
                        int off[3] = {ox, oy, oz};
                        int ok = 1;
                        for (int k = 0; k < 3; k++) {
                            c[k] = (int)floor((o[k] + d[k] * s - g->o[k]) / g->cs) + off[k];
                            if (c[k] < 0 || c[k] >= g->n[k])
                                ok = 0;
                        }
                        if (!ok)
                            continue;
                        if ((ox || oy || oz) && 0)
                            continue;
                        long cc = ((long)c[2] * g->n[1] + c[1]) * g->n[0] + c[0];
                        last = cc;
                        for (int j = g->st[cc]; j < g->st[cc + 1]; j++) {
                            int t = g->it[j];
                            const D *a = g->V + 3 * g->T[3 * t], *b = g->V + 3 * g->T[3 * t + 1],
                                    *e = g->V + 3 * g->T[3 * t + 2];
                            D e1[3], e2[3], h[3], sv[3], q[3];
                            for (int k = 0; k < 3; k++) {
                                e1[k] = b[k] - a[k];
                                e2[k] = e[k] - a[k];
                                sv[k] = o[k] - a[k];
                            }
                            h[0] = d[1] * e2[2] - d[2] * e2[1];
                            h[1] = d[2] * e2[0] - d[0] * e2[2];
                            h[2] = d[0] * e2[1] - d[1] * e2[0];
                            D det = DOT(e1, h);
                            if (fabs(det) < 1e-18)
                                continue;
                            D u = DOT(sv, h) / det;
                            if (u < -1e-9 || u > 1 + 1e-9)
                                continue;
                            q[0] = sv[1] * e1[2] - sv[2] * e1[1];
                            q[1] = sv[2] * e1[0] - sv[0] * e1[2];
                            q[2] = sv[0] * e1[1] - sv[1] * e1[0];
                            D v = DOT(d, q) / det;
                            if (v < -1e-9 || u + v > 1 + 1e-9)
                                continue;
                            D tt = DOT(e2, q) / det;
                            if (tt > 1e-9 && tt < best) {
                                best = tt;
                                bt = t;
                                bcs[3 * i] = 1 - u - v;
                                bcs[3 * i + 1] = u;
                                bcs[3 * i + 2] = v;
                            }
                        }
                    }
        tout[i] = bt >= 0 ? best : NAN;
        tri[i] = bt;
    }
}
// ---- XPBD cloth. x:nv*3, w inverse mass. colours precomputed: constraints sorted by colour (edge distance
// and bend pairs share the form) body: moving triangles V (interpolated between V0,V1 over the call).
// vertex-vertex self repulsion with thickness th.
typedef struct {
    int a, b;
} P2;
void cloth(int nv, D* x, D* v, const D* w, int nc, const int* ci, const D* rest, const D* comp, int ncol,
           const int* cst, int nbv, const D* V0, const D* V1, int nbt, const int* T, D cs, D gap, D fric,
           D dt, int steps, int iters, D damp, const D* grav, D th, int selfevery, const int* lay,
           const int* nbst, const int* nb, const D* push, D maxv, int nact) {
    D *p = malloc(24L * nv), *V = malloc(24L * nbv), *pn = malloc(24L * nv);
    int* ct = malloc(4L * nv);
    D *cq = malloc(24L * nv), *cb = malloc(24L * nv);
    int hs = 1;
    while (hs < nv * 2)
        hs <<= 1;
    int *head = malloc(4L * hs), *nxt = malloc(4L * nv);
    D* dx = malloc(24L * nv);
    int* dc = malloc(4L * nv);
    for (int s = 0; s < steps; s++) {
        D al = (D)(s + 1) / steps;
        for (int i = 0; i < 3 * nbv; i++)
            V[i] = V0[i] * (1 - al) + V1[i] * al;
        D dv = 1.0 / steps;
        D mv = maxv * dt;
#pragma omp parallel for num_threads(2)
        for (int i = 0; i < nv; i++)
            for (int k = 0; k < 3; k++) {
                if (w[i] > 0)
                    v[3 * i + k] = (v[3 * i + k] + grav[k] * dt + (push ? push[3 * i + k] * dt : 0)) * damp;
                D d = v[3 * i + k] * dt;
                d = d > mv ? mv : d < -mv ? -mv : d;
                p[3 * i + k] = x[3 * i + k] + (w[i] > 0 ? d : 0);
            }
        void* gp = NULL;
        if (s % 2 == 0)
            gp = grid_new(nbv, V, nbt, T, cs);
        G* g = gp;
#pragma omp parallel for schedule(dynamic, 512) num_threads(2)
        for (int i = 0; i < nv; i++)
            if (s % 2 == 0)
                ct[i] = w[i] > 0 ? closest(g, p + 3 * i, gap + .022, cq + 3 * i, cb + 3 * i) : -1;
        if (s % 2 == 0)
            for (int i = 0; i < nv; i++)
                if (ct[i] >= nact)
                    ct[i] = -1;
        for (int it = 0; it < iters; it++) {
            for (int c = 0; c < ncol; c++) {
#pragma omp parallel for num_threads(2)
                for (int j = cst[c]; j < cst[c + 1]; j++) {
                    int a = ci[2 * j], b = ci[2 * j + 1];
                    D ws = w[a] + w[b];
                    if (ws <= 0)
                        continue;
                    D d[3], l = 0;
                    for (int k = 0; k < 3; k++) {
                        d[k] = p[3 * a + k] - p[3 * b + k];
                        l += d[k] * d[k];
                    }
                    l = sqrt(l) + 1e-12;
                    D C = l - rest[j];
                    D cm = comp[j];
                    if (cm < 0) {
                        if (C < 0) {
                            C *= .0;
                        }
                        cm = -cm;
                    }
                    D lam = -C / (ws + cm / (dt * dt)) / l;
                    for (int k = 0; k < 3; k++) {
                        p[3 * a + k] += w[a] * lam * d[k];
                        p[3 * b + k] -= w[b] * lam * d[k];
                    }
                }
            }
            if (th > 0 && it % selfevery == selfevery - 1) {
                memset(head, 255, 4L * hs);
                D ih = 1 / th;
#define H(a, b, c) \
    ((((unsigned)(a) * 73856093u) ^ ((unsigned)(b) * 19349663u) ^ ((unsigned)(c) * 83492791u)) & (hs - 1))
                for (int i = 0; i < nv; i++) {
                    int h = H((int)floor(p[3 * i] * ih), (int)floor(p[3 * i + 1] * ih),
                              (int)floor(p[3 * i + 2] * ih));
                    nxt[i] = head[h];
                    head[h] = i;
                }
#pragma omp parallel for schedule(dynamic, 512) num_threads(2)
                for (int i = 0; i < nv; i++) {
                    D ac[3] = {0, 0, 0};
                    int n = 0;
                    int c[3];
                    for (int k = 0; k < 3; k++)
                        c[k] = (int)floor(p[3 * i + k] * ih);
                    for (int a = -1; a <= 1; a++)
                        for (int b = -1; b <= 1; b++)
                            for (int e = -1; e <= 1; e++)
                                for (int j = head[H(c[0] + a, c[1] + b, c[2] + e)]; j >= 0; j = nxt[j]) {
                                    if (j == i)
                                        continue;
                                    D d[3], l = 0;
                                    for (int k = 0; k < 3; k++) {
                                        d[k] = p[3 * i + k] - p[3 * j + k];
                                        l += d[k] * d[k];
                                    }
                                    if (l >= th * th || l < 1e-16)
                                        continue;
                                    int skip = 0;
                                    for (int q = nbst[i]; q < nbst[i + 1]; q++)
                                        if (nb[q] == j) {
                                            skip = 1;
                                            break;
                                        }
                                    if (skip)
                                        continue;
                                    l = sqrt(l);
                                    D m = (th - l) * .5 / l;
                                    for (int k = 0; k < 3; k++)
                                        ac[k] += d[k] * m;
                                    n++;
                                }
                    dc[i] = n;
                    for (int k = 0; k < 3; k++)
                        dx[3 * i + k] = n ? ac[k] / n : 0;
                }
                for (int i = 0; i < nv; i++)
                    if (dc[i] && w[i] > 0)
                        for (int k = 0; k < 3; k++)
                            p[3 * i + k] += dx[3 * i + k];
            }
#pragma omp parallel for num_threads(2)
            for (int i = 0; i < nv; i++)
                if (ct[i] >= 0) {
                    const int* t = T + 3 * ct[i];
                    const D *a = V + 3 * t[0], *b = V + 3 * t[1], *c = V + 3 * t[2];
                    D q[3], bc[3];
                    cptri(p + 3 * i, a, b, c, q, bc);
                    D e1[3], e2[3], n[3];
                    for (int k = 0; k < 3; k++) {
                        e1[k] = b[k] - a[k];
                        e2[k] = c[k] - a[k];
                    }
                    n[0] = e1[1] * e2[2] - e1[2] * e2[1];
                    n[1] = e1[2] * e2[0] - e1[0] * e2[2];
                    n[2] = e1[0] * e2[1] - e1[1] * e2[0];
                    D nl = sqrt(DOT(n, n)) + 1e-18;
                    D s2 = 0, l = 0;
                    for (int k = 0; k < 3; k++) {
                        D d = p[3 * i + k] - q[k];
                        s2 += d * n[k] / nl;
                        l += d * d;
                    }
                    l = sqrt(l);
                    D gp2 = gap;
                    if (s2 < 0 || l < gp2) {
                        D pen = s2 > 0 ? gp2 - l : gp2 + l;
                        D dir[3];
                        for (int k = 0; k < 3; k++)
                            dir[k] = (l > 1e-5 && s2 > 0)   ? (p[3 * i + k] - q[k]) / l
                                     : (l > 1e-5 && s2 < 0) ? -(p[3 * i + k] - q[k]) / l
                                                            : n[k] / nl;
                        if (l < (s2 > 0 ? .045 : .014)) {
                            for (int k = 0; k < 3; k++)
                                p[3 * i + k] += dir[k] * pen;
                            // friction relative to the moving surface
                            D bm[3], r[3], rn = 0;
                            for (int k = 0; k < 3; k++)
                                bm[k] = (bc[0] * (V1[3 * t[0] + k] - V0[3 * t[0] + k]) +
                                         bc[1] * (V1[3 * t[1] + k] - V0[3 * t[1] + k]) +
                                         bc[2] * (V1[3 * t[2] + k] - V0[3 * t[2] + k])) *
                                        dv;
                            for (int k = 0; k < 3; k++) {
                                r[k] = p[3 * i + k] - x[3 * i + k] - bm[k];
                            }
                            for (int k = 0; k < 3; k++)
                                rn += r[k] * dir[k];
                            D rl = 0;
                            for (int k = 0; k < 3; k++) {
                                r[k] -= rn * dir[k];
                                rl += r[k] * r[k];
                            }
                            rl = sqrt(rl) + 1e-15;
                            D mu = fric * pen;
                            D f_ = rl <= mu * 2 ? 1 : mu / rl;
                            f_ *= .5;
                            for (int k = 0; k < 3; k++)
                                p[3 * i + k] -= r[k] * f_;
                        }
                    }
                }
        }
        for (int i = 0; i < nv; i++)
            for (int k = 0; k < 3; k++) {
                v[3 * i + k] = (p[3 * i + k] - x[3 * i + k]) / dt;
                x[3 * i + k] = p[3 * i + k];
            }
        if (gp)
            grid_free(gp);
    }
    free(p);
    free(V);
    free(pn);
    free(ct);
    free(cq);
    free(cb);
    free(head);
    free(nxt);
    free(dx);
    free(dc);
}
static inline unsigned hh(int x, int y, int z, unsigned s) {
    unsigned h =
        s * 374761393u + (unsigned)x * 668265263u + (unsigned)y * 2246822519u + (unsigned)z * 3266489917u;
    h = (h ^ (h >> 13)) * 1274126177u;
    h ^= h >> 16;
    h *= 2654435761u;
    return h ^ (h >> 15);
}
static inline f gr(unsigned h, f x, f y, f z) {
    f a = (h & 1023) / 511.5f - 1, b = ((h >> 10) & 1023) / 511.5f - 1, c = ((h >> 20) & 1023) / 511.5f - 1;
    return a * x + b * y + c * z;
}
void perlin(long n, const f* P, unsigned seed, f* o) {
#pragma omp parallel for num_threads(2)
    for (long i = 0; i < n; i++) {
        f x = P[3 * i], y = P[3 * i + 1], z = P[3 * i + 2];
        int X = floorf(x), Y = floorf(y), Z = floorf(z);
        x -= X;
        y -= Y;
        z -= Z;
        f u = x * x * x * (x * (x * 6 - 15) + 10), v = y * y * y * (y * (y * 6 - 15) + 10),
          w = z * z * z * (z * (z * 6 - 15) + 10), r[2][2];
        for (int c = 0; c < 2; c++)
            for (int b = 0; b < 2; b++) {
                f a0 = gr(hh(X, Y + b, Z + c, seed), x, y - b, z - c),
                  a1 = gr(hh(X + 1, Y + b, Z + c, seed), x - 1, y - b, z - c);
                r[c][b] = a0 + u * (a1 - a0);
            }
        f p = r[0][0] + v * (r[0][1] - r[0][0]), q = r[1][0] + v * (r[1][1] - r[1][0]);
        o[i] = (p + w * (q - p)) * 1.4f;
    }
}
// worley: out F1,F2,cell random
void worley(long n, const f* P, unsigned seed, f jit, f* o) {
#pragma omp parallel for num_threads(2)
    for (long i = 0; i < n; i++) {
        f x = P[3 * i], y = P[3 * i + 1], z = P[3 * i + 2];
        int X = floorf(x), Y = floorf(y), Z = floorf(z);
        f a = 1e9, b = 1e9;
        unsigned id = 0;
        for (int c = -1; c <= 1; c++)
            for (int e = -1; e <= 1; e++)
                for (int g = -1; g <= 1; g++) {
                    unsigned h = hh(X + g, Y + e, Z + c, seed);
                    f px = X + g + .5f + jit * ((h & 1023) / 1023.f - .5f),
                      py = Y + e + .5f + jit * (((h >> 10) & 1023) / 1023.f - .5f),
                      pz = Z + c + .5f + jit * (((h >> 20) & 1023) / 1023.f - .5f);
                    f d = (px - x) * (px - x) + (py - y) * (py - y) + (pz - z) * (pz - z);
                    if (d < a) {
                        b = a;
                        a = d;
                        id = h;
                    } else if (d < b)
                        b = d;
                }
        o[3 * i] = sqrtf(a);
        o[3 * i + 1] = sqrtf(b);
        o[3 * i + 2] = ((id * 2654435761u) >> 12) / 1048575.f;
    }
}
