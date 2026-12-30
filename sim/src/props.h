// Sliding door (1 DOF), mug (6 DOF), branches (damped oscillators), curtains (position based cloth).
#pragma once
#include "world.h"
#include "wind.h"
// Door panel 3.05 x 2.70 m, 24 mm: two 6 mm panes (12 mm of glass at 2500 kg/m3 = 247 kg) and an 11.5 m
// aluminium perimeter at .95 kg/m = 258 kg. Rolling resistance .009 of the weight, break-out twice that; one
// arm with the body behind it pulls up to 150 N.
struct Params {
    float doorMass = 258, doorStatic = 45, doorRoll = 22, doorVisc = 14, handFmax = 150, mugMass = .34f,
          mugMu = .45f, mugRest = .22f, branchZeta = 1, branchK = 1, wind = 2.3f, cloth = 1, motion = 1,
          gravity = 9.81f;
};
struct Door {
    float s = 0, v = 0;
    bool grip = false;
    float q = 0, qv = 0;
    float handF = 0;
    float bodyF = 0;
    bool stuck = true;
    // q: hand position along the track in handle coordinates; the grip is a compliant palm/finger pad between
    // q and the handle
    float step(const Params& P, float dt, float vDes, float* stopHit) {
        const float kg = 34000, cg = 1800;
        *stopHit = 0;
        handF = 0;
        if (grip) {  // arm controller: bounded acceleration, back-driven when the force bound is reached
            float want = clampf((vDes - qv) * 8, -1.6f, 1.6f);
            qv += want * dt;
            q += qv * dt;
        }
        float f = 0;
        if (grip) {
            f = kg * (q - s) + cg * (qv - v);
            if (fabsf(f) > P.handFmax) {
                f = f > 0 ? P.handFmax : -P.handFmax;
                float lim = P.handFmax / kg;
                float nq = clampf(q, s - lim, s + lim);
                if (nq != q) {
                    q = nq;
                    qv += (v - qv) * .35f;
                }
            }
            handF = f;
        }
        f += bodyF;
        float ks = 75000, cs = 2500;  // rubber end stops
        float pen = 0;
        if (s < 0) {
            pen = -s;
            f += maxf(0, ks * pen - (v < 0 ? cs : cs * 1.0f) * v);
        } else if (s > DOOR_SMAX) {
            pen = s - DOOR_SMAX;
            f -= maxf(0, ks * pen + cs * v);
        }
        float before = v;
        if (stuck) {
            if (fabsf(f) <= P.doorStatic) {
                v = 0;
                return f;
            }
            stuck = false;
        }
        float fr = P.doorRoll * (v > 0 ? 1.f : (v < 0 ? -1.f : (f > 0 ? 1.f : -1.f))) + P.doorVisc * v;
        float nv = v + (f - fr) / P.doorMass * dt;
        if (v != 0 && nv * v < 0 && fabsf(f) <= P.doorStatic) {
            nv = 0;
        }
        if (nv == 0 || (fabsf(nv) < 1e-4f && fabsf(f) <= P.doorStatic)) {
            nv = 0;
            stuck = true;
        }
        v = nv;
        float os = s;
        s += v * dt;
        if ((os >= 0 && s < 0) || (os <= DOOR_SMAX && s > DOOR_SMAX))
            *stopHit = fabsf(before);
        return f;
    }
};
// ---------------------------------------------------------------- mug
static const float MUG_H = .095f, MUG_R = .041f, MUG_HR = .060f;  // handle bar centre radius
struct Contact {
    V3 p, n;
    float pen, jn, jt1, jt2;
    V3 vs;
};  // vs: velocity of the surface that is touched
struct MoveCap {
    V3 a0, b0, a1, b1;
    float r;
};  // a foot or shin over one step, from (a0,b0) to (a1,b1)
struct Mug {
    V3 x;
    Q q;
    V3 v, L;
    bool held = false, asleep = true;
    float still = 0;
    int nc = 0;
    Contact c[24];
    float impact = 0;
    float com = .041f;  // x: centre of mass
    // hollow cylinder (wall .004, thicker base) plus handle: principal inertia per kg, summed analytically
    // over wall 68%, base 17%, handle 15%
    V3 inertia(float m) const { return v3(m * .00150f, m * .00170f, m * .00175f); }
    V3 omega(float m) const {
        V3 I = inertia(m);
        V3 l = irot(q, L);
        return rot(q, v3(l.x / I.x, l.y / I.y, l.z / I.z));
    }
    V3 base() const { return x + rot(q, v3(-.003f, -com, 0)); }
    void setBase(V3 b, Q r) {
        q = r;
        x = b + rot(q, v3(.003f, com, 0));
    }
    float energy(float m, float g) const {
        V3 w = omega(m);
        return .5f * m * dot(v, v) + .5f * dot(w, L) + m * g * x.y;
    }
    static int points(V3* o) {
        int n = 0;
        for (int k = 0; k < 3; k++)
            for (int i = 0; i < 12; i++) {
                float a = i * (PI / 6);
                float r = k == 0 ? .034f : MUG_R;
                o[n++] = v3(cosf(a) * r, k == 0 ? 0 : (k == 1 ? .045f : MUG_H), sinf(a) * r);
            }
        for (int i = 0; i < 12; i++) {
            float a = (i + .5f) * (PI / 6);
            o[n++] = v3(cosf(a) * MUG_R, .006f, sinf(a) * MUG_R);
        }
        o[n++] = v3(.074f, .030f, 0);
        o[n++] = v3(.074f, .048f, 0);
        o[n++] = v3(.074f, .066f, 0);
        o[n++] = v3(.062f, .078f, 0);
        o[n++] = v3(.062f, .018f, 0);
        return n;
    }
    void collide(const Box& door, float doorV, const MoveCap* mc, int nm, float u, float dt) {
        nc = 0;
        V3 P[64];
        int n = points(P);
        V3 b = base();
        auto add = [&](V3 p, V3 nn, float pen, V3 vs = V3()) {
            if (nc < 24) {
                Contact& k = c[nc++];
                k.p = p;
                k.n = nn;
                k.pen = pen;
                k.jn = k.jt1 = k.jt2 = 0;
                k.vs = vs;
            } else {
                int m = 0;
                for (int i = 1; i < 24; i++)
                    if (c[i].pen < c[m].pen)
                        m = i;
                if (pen > c[m].pen) {
                    c[m].p = p;
                    c[m].n = nn;
                    c[m].pen = pen;
                    c[m].jn = c[m].jt1 = c[m].jt2 = 0;
                    c[m].vs = vs;
                }
            }
        };
        {
            V3 A = b + rot(q, v3(0, .018f, 0)), B = b + rot(q, v3(0, MUG_H - .018f, 0));
            for (int i = 0; i < nm; i++) {
                V3 a = mix(mc[i].a0, mc[i].a1, u), e = mix(mc[i].b0, mc[i].b1, u);
                float s, t;
                segNear(a, e, A, B, &s, &t);
                V3 g = mix(a, e, s), m = mix(A, B, t), d = m - g;
                if (d.y < 0 || m.y < .08f)
                    d.y = 0;
                float l = len(d), R = mc[i].r + MUG_R;
                if (len(m - g) >= R || l >= R)
                    continue;
                V3 nn = l > .004f ? d * (1 / l) : nrm(v3(x.x - g.x, 0, x.z - g.z + 1e-4f));
                V3 vs = mix(mc[i].a1 - mc[i].a0, mc[i].b1 - mc[i].b0, s) * (1 / dt);
                add(m - nn * MUG_R, nn, minf(R - l, .03f), vs);
            }
        }
        const float slop = .0008f;
        for (int i = 0; i < n; i++) {
            V3 p = b + rot(q, P[i]);
            float h = terrainHeight(p.x, p.z);
            if (p.y < h + slop)
                add(p, v3(0, 1, 0), h - p.y);
            for (int k = 0; k <= NBOX; k++) {
                const Box& B = k < NBOX ? BOXES[k] : door;
                if (p.x < B.lo.x - slop || p.x > B.hi.x + slop || p.y < B.lo.y - slop ||
                    p.y > B.hi.y + slop || p.z < B.lo.z - slop || p.z > B.hi.z + slop)
                    continue;
                float d[6] = {p.x - B.lo.x, B.hi.x - p.x, p.y - B.lo.y,
                              B.hi.y - p.y, p.z - B.lo.z, B.hi.z - p.z};
                int m = 0;
                if (k == NBOX && minf(x.x - B.lo.x, B.hi.x - x.x) > .03f) {
                    m = x.z < (B.lo.z + B.hi.z) * .5f ? 4 : 5;
                    d[m] = minf(d[m], .03f);
                } /* thin panel: out on the side its centre is on */ else
                    for (int j = 1; j < 6; j++)
                        if (d[j] < d[m])
                            m = j;
                if (m == 2 && B.lo.y <= 0)
                    continue;
                static const V3 N[6] = {{-1, 0, 0}, {1, 0, 0}, {0, -1, 0}, {0, 1, 0}, {0, 0, -1}, {0, 0, 1}};
                add(p, N[m], d[m], k == NBOX ? v3(doorV, 0, 0) : V3());
            }
            V3 t = p - TRUNK;
            t.y = 0;
            float r = len(t);
            if (r < TRUNK_R && p.y < 1.6f)
                add(p, t * (1 / maxf(r, 1e-4f)), TRUNK_R - r);
        }
    }
    void sub(const Params& P, const Box& door, float doorV, const MoveCap* mc, int nm, float u, float dt,
             float h) {
        float m = P.mugMass;
        V3 I = inertia(m);
        // free flight: exact ballistic step, angular momentum conserved with a midpoint orientation update
        V3 x0 = x;
        Q q0 = q;
        V3 w0 = omega(m);
        Q qm = nrm(qexp(w0 * (h * .5f)) * q);
        {
            Q s = q;
            q = qm;
            w0 = omega(m);
            q = s;
        }
        x += v * h - v3(0, .5f * P.gravity * h * h, 0);
        q = nrm(qexp(w0 * h) * q);
        v.y -= P.gravity * h;
        collide(door, doorV, mc, nm, u, dt);
        if (!nc)
            return;
        auto invI = [&](V3 a) {
            V3 l = irot(q, a);
            return rot(q, v3(l.x / I.x, l.y / I.y, l.z / I.z));
        };
        V3 w = omega(m);
        float bias[24];
        float vin = 0;
        for (int i = 0; i < nc; i++) {
            V3 r = c[i].p - x;
            float vn = dot(v + cross(w, r) - c[i].vs, c[i].n);
            vin = maxf(vin, -vn);
            bias[i] = vn < -.18f ? -P.mugRest * vn : 0;
        }
        impact = maxf(impact, vin);
        for (int it = 0; it < 14; it++)
            for (int i = 0; i < nc; i++) {
                Contact& k = c[i];
                V3 r = k.p - x, t1 = fabsf(k.n.y) > .7f ? v3(1, 0, 0) : v3(0, 1, 0), t2 = cross(k.n, t1);
                auto apply1 = [&](V3 d, float j) {
                    v += d * (j / m);
                    w += invI(cross(r, d * j));
                };
                auto eff = [&](V3 d) { return 1 / (1 / m + dot(cross(invI(cross(r, d)), r), d)); };
                float vn = dot(v + cross(w, r) - k.vs, k.n);
                float j = (bias[i] - vn) * eff(k.n);
                float o = k.jn;
                k.jn = maxf(0, o + j);
                apply1(k.n, k.jn - o);
                float lim = P.mugMu * k.jn;
                for (int a = 0; a < 2; a++) {
                    V3 t = a ? t2 : t1;
                    float& J = a ? k.jt2 : k.jt1;
                    float jt = -dot(v + cross(w, r) - k.vs, t) * eff(t);
                    o = J;
                    J = clampf(o + jt, -lim, lim);
                    apply1(t, J - o);
                }
            }
        for (int it = 0; it < 3; it++)
            for (int i = 0; i < nc; i++) {  // positional correction with no velocity side effect
                Contact& k = c[i];
                float e = k.pen - .0004f;
                if (e <= 0)
                    continue;
                float corr = .35f * e;
                x += k.n * corr;
                for (int j = 0; j < nc; j++)
                    c[j].pen -= corr * dot(k.n, c[j].n);
            }
        V3 l = irot(q, w);
        L = rot(q, v3(l.x * I.x, l.y * I.y, l.z * I.z));
        L = L * (1 - .8f * h);
        (void)x0;
        (void)q0;
    }  // rolling losses in the clay/rug contact
    bool disturbed(const Box& door, float doorV, const MoveCap* mc, int nm) const {
        V3 b = base(), A = b + rot(q, v3(0, .018f, 0)), B = b + rot(q, v3(0, MUG_H - .018f, 0));
        if (fabsf(doorV) > 1e-4f) {
            V3 m = (A + B) * .5f;
            const float r = .09f;
            if (m.x > door.lo.x - r && m.x < door.hi.x + r && m.z > door.lo.z - r && m.z < door.hi.z + r &&
                m.y < door.hi.y)
                return true;
        }
        for (int i = 0; i < nm; i++) {
            if (segDist(mc[i].a1, mc[i].b1, A, B) < mc[i].r + MUG_R + .012f &&
                maxf(len(mc[i].a1 - mc[i].a0), len(mc[i].b1 - mc[i].b0)) > 2e-5f)
                return true;
        }
        return false;
    }
    void step(const Params& P, const Box& door, float doorV, const MoveCap* mc, int nm, float dt) {
        impact = 0;
        if (held)
            return;
        bool near = disturbed(door, doorV, mc, nm);
        if (asleep) {
            if (!near)
                return;
            asleep = false;
            still = 0;
        }
        float vc = 0;
        if (near) {
            vc = fabsf(doorV);
            for (int i = 0; i < nm; i++)
                vc = maxf(vc, maxf(len(mc[i].a1 - mc[i].a0), len(mc[i].b1 - mc[i].b0)) / dt);
        }
        float sp = vc + len(v) + len(omega(P.mugMass)) * .09f + P.gravity * dt;
        int n = (int)ceilf(sp * dt / .003f);
        n = n < 2 ? 2 : (n > 40 ? 40 : n);
        for (int i = 0; i < n; i++)
            sub(P, door, doorV, mc, near ? nm : 0, (i + 1.f) / n, dt, dt / n);
        if (nc >= 3 && len(v) < .012f && len(omega(P.mugMass)) < .12f) {
            still += dt;
            if (still > .35f) {
                asleep = true;
                v = L = V3();
            }
        } else
            still = 0;
    }
};
// ---------------------------------------------------------------- branches
struct Branch {
    V3 d, v;
    float tw = 0, twv = 0;
    float contact = 0;
    V3 fext;
    V3 tip(int i) const { return BRANCHES[i].tip + d; }
    V3 at(int i, float s) const { return mix(BRANCHES[i].base, BRANCHES[i].tip, s) + d * (s * s); }
    void step(int i, const Params& P, const float ph[4], float dt) {
        const BranchDef& B = BRANCHES[i];
        float w = 2 * PI * B.hz * sqrtf(P.branchK), m = B.mass;
        V3 T = tip(i);
        float u[3];
        windAt(T.x, T.y, T.z, ph, u);
        V3 rel = v3(u) - v;
        V3 F = rel * (.026f * len(rel)) + fext;
        V3 ax = nrm(B.tip - B.base);
        V3 a = F * (1 / m) - d * (w * w) - v * (2 * B.zeta * P.branchZeta * w);
        a -= ax * (dot(F, ax) / m * .85f);
        float r = len(d) / .35f;
        a -= d * (w * w * r * r);  // stiffening towards the elastic limit
        v += a * dt;
        d += v * dt;
        float wt = w * 1.7f;
        twv += (-wt * wt * tw - 2 * .12f * wt * twv + (F.x * .7f - F.z * .5f) * 9.f) * dt;
        tw += twv * dt;
        fext = V3();
    }
};
// ---------------------------------------------------------------- curtains
static const int CX = 40, CY = 40;
static const float CH = 2.65f, CW = 1.2f;
struct Capsule {
    V3 a, b;
    float r;
};
struct Curtain {
    V3 p[CX * CY], o[CX * CY];
    float touch = 0;
    static float pinX(int w, int i) {
        float u = i / (float)(CX - 1);
        float x = -3.80f + .75f * u;
        return w ? -x : x;
    }
    // Hand-dressed pinch pleats: fold width, depth and roll all vary, and the two curtains differ
    static V3 pin(int w, int i) {
        float u = i / (float)(CX - 1), q = w ? 1.9f : 0;
        float ph = 2 * PI *
                   (6 * u + .27f * sinf(2 * PI * 1.7f * u + 1 + q) +
                    .15f * sinf(2 * PI * 2.9f * u + 2.2f * q + .4f));
        float a = .035f + .013f * sinf(2 * PI * 1.3f * u + .7f + q) + .009f * sinf(2 * PI * 3.1f * u + 2 + q);
        return v3(pinX(w, i) - .0040f * sinf(2 * ph + .2f), 2.665f, .105f + a * sinf(ph));
    }
    void init(int w) {
        for (int j = 0; j < CY; j++)
            for (int i = 0; i < CX; i++) {
                V3 a = pin(w, i);
                a.y -= j * CH / (CY - 1);
                float k = 1 - (.25f + .30f * sinf(i * .41f + 1.3f * w) * sinf(i * .17f + .6f)) * j / (CY - 1);
                a.z = .105f + (a.z - .105f) * k;
                p[j * CX + i] = o[j * CX + i] = a;
            }
    }
    void step(int w, const Params& P, const float ph[4], float doorS, const Capsule* cap, int nc,
              const Box& door, float dt) {
        const float ry = CH / (CY - 1);
        float lr[CX] = {0};
        V3 pn[CX];
        for (int i = 0; i < CX; i++) {
            pn[i] = pin(w, i);
            if (i)
                lr[i] = len(pn[i] - pn[i - 1]);
        }
        float damp = expf(-.55f * dt);
        touch = 0;
        static float fx[CX * CY], fy[CX * CY], fz[CX * CY];
        for (int j = 0; j < CY; j++)
            for (int i = 0; i < CX; i++) {
                int k = j * CX + i;
                int i0 = i ? i - 1 : 0, i1 = i < CX - 1 ? i + 1 : i, j0 = j ? j - 1 : 0,
                    j1 = j < CY - 1 ? j + 1 : j;
                V3 n = nrm(cross(p[j * CX + i1] - p[j * CX + i0], p[j1 * CX + i] - p[j0 * CX + i]));
                V3 vel = (p[k] - o[k]) * (1 / dt);
                float u[3];
                windAt(p[k].x, p[k].y, p[k].z, ph, u);
                float f = indoorFactor(p[k].x, p[k].z, doorS) * P.cloth;
                V3 drift = v3(.035f * sinf(ph[3] * .9f + p[k].x * 2), 0, .03f * sinf(ph[3] * .7f + p[k].y));
                V3 rel = v3(u) * f + drift - vel;
                float vn = dot(rel, n);
                float a = clampf(9.0f * fabsf(vn) + 1.1f, 0, .6f / dt) * vn;
                float hem = j >= CY - 2 ? .35f : 1;
                fx[k] = n.x * a * hem;
                fy[k] = n.y * a * hem - P.gravity;
                fz[k] = n.z * a * hem;
            }
        for (int k = CX; k < CX * CY; k++) {
            V3 v = (p[k] - o[k]) * damp;
            float l = len(v);
            if (l > .05f)
                v = v * (.05f / l);
            o[k] = p[k];
            p[k] += v + v3(fx[k], fy[k], fz[k]) * (dt * dt);
        }
        for (int i = 0; i < CX; i++) {
            p[i] = o[i] = pn[i];
        }
        auto link = [&](int a, int b, float r, float s) {
            V3 d = p[b] - p[a];
            float l = len(d);
            if (l < 1e-6f)
                return;
            float e = (l - r) / l * s;
            float wa = a < CX ? 0 : 1, wb = b < CX ? 0 : 1;
            if (wa + wb == 0)
                return;
            V3 c = d * (e / (wa + wb));
            p[a] += c * wa;
            p[b] -= c * wb;
        };
        for (int it = 0; it < 3; it++) {
            for (int j = 1; j < CY; j++)
                for (int i = 0; i < CX; i++)
                    link((j - 1) * CX + i, j * CX + i, ry, 1);
            for (int j = 1; j < CY; j++) {
                for (int i = 1; i < CX; i++)
                    link(j * CX + i - 1, j * CX + i, lr[i], .9f);
                for (int i = 2; i < CX; i++) {
                    int a = j * CX + i - 2, b = j * CX + i;
                    V3 d = p[b] - p[a];
                    float l = len(d), m = (lr[i] + lr[i - 1]) * .675f;
                    if (l < m)
                        link(a, b, m, .06f);
                }
            }
            if (it == 2)
                break;
            for (int j = 2; j < CY; j++)
                for (int i = 0; i < CX; i++) {
                    int a = (j - 2) * CX + i, b = j * CX + i;
                    float l = len(p[b] - p[a]);
                    if (l < ry * 1.93f)
                        link(a, b, ry * 1.93f, .08f);
                }
        }
        for (int k = CX; k < CX * CY; k++) {
            int i = k % CX, j = k / CX;
            V3& x = p[k];
            for (int c = 0; c < nc; c++) {
                V3 q = closestSeg(cap[c].a, cap[c].b, x);
                V3 d = x - q;
                float l = len(d), R = cap[c].r + .008f;
                if (l < R && l > 1e-5f) {
                    V3 nx = q + d * (R / l);
                    V3 slide = (x - o[k]) * .5f;
                    o[k] = nx - slide + (nx - x) * .6f;
                    x = nx;
                    touch = maxf(touch, len(slide) / dt);
                }
            }
            if (x.z < .012f && (x.x < -3.0f || x.x > 3.0f) && x.z > -.12f)
                x.z = .012f;  // reveal wall
            if (x.x > door.lo.x && x.x < door.hi.x && x.z < .0f && x.z > -.1f)
                x.z = .0f;
            if (x.x > 0 && x.x < 3.05f && x.z < -.12f && x.z > -.2f)
                x.z = -.12f;
            if (x.y < .006f)
                x.y = .006f;
            V3 top = p[i];
            V3 d = x - top;
            float L = ry * j * 1.004f, l = len(d);
            if (l > L)
                x = top + d * (L / l);
        }
    }
};
