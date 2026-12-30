// Articulated human: CoM / pelvis dynamics with support forces, footstep planner, analytic IK, breathing.
// Heading psi: rotation about +Y, 0 faces the garden (-Z), positive turns left. Pitch positive looks up.
#pragma once
#include "bones_gen.h"
#include "props.h"
enum Mode : uint32_t { M_SEAT = 0, M_RISE = 1, M_STAND = 2, M_SIT = 3 };
enum HandB { H_HANG, H_THIGH, H_PUSH, H_HANDLE, H_MUG, H_CARRY, H_PLACE, H_LEAF, H_WATCH, H_SHOW };
static const float SEAT_X = -1.45f, SEAT_Z = 4.20f, SEAT_TOP = .43f,
                   ISCH = .095f;            // pelvis joint sits .095 above the compressed cushion
static const float BL = .131f, HB = .052f;  // ankle->ball, ankle->heel along the sole
static const float MASS = 76.f;
static inline V3 bh(int b) {
    return v3(BONE_HEAD[b]);
}
static inline V3 bt(int b) {
    return v3(BONE_TAIL[b]);
}
struct Foot {
    V3 A;
    float yaw = 0, tilt = 0;
    float phi = 0, phiv = 0;
    bool sw = false;
    float t = 0, T = .4f;  // A: ground point under the ankle while planted
    V3 ank, v, a;
    V3 land;
    float landYaw = 0;
    V3 pa;
    float yv = 0;
    float bump = .05f;
    float toe = 0;
    Q R;
    float load = .5f;
    int mat = 1;
    float clear = 0;
    float phiL = 0;
    V3 endL;
    float lastT = 0, hold = 0;
    V3 lift;
    float slip = 0;
};
struct HandS {
    Q th = q4(0, 0, 0, 1); /* thumb opposition, in the hand's frame */
    int b = H_THIGH;
    Chan off, roff, poff;
    V3 w, v;
    Q R;
    V3 om;
    V3 pole;
    S3 share, add;
    S3 wall[4]; /* wrist x,z and elbow x,z moved clear of walls */
    float curl[5][3];
    float cv[5][3];
    int grip = -1;
    bool fresh = false;
    V3 raw, rawV; /* where it was asked to be, before the arm ran out */
    V3 arc;
    float arcT = 0, arcN = 1;
    V3 tw;
    Q tR;
    float reach = 0;
    bool sat = false;
};
struct HandT {
    V3 w;
    Q R;
    V3 pole;
    V3 fv;
    V3 fom;
    float share = .55f;
    int track = 0;
    bool pinch = false;
    V3 ta, tb;
    float tr = 0;
    float open[5];
};
struct Input {
    uint32_t b = 0;
    float dy = 0, dp = 0;
    float scale = 1;
};
struct Body {
    // dynamics
    V3 com, cv;
    float py = .47f, pyv = 0;
    float psi = 0, psiv = 0;
    V3 pel, pelV;
    float anchor = SEAT_Z;
    float seatX = SEAT_X;
    float Fseat = 0, Fleg = 0;
    V3 Fgrf;
    float copU = 0;
    float cOff = 0;
    float gy = 0, gp = 0;
    S3 cy, cp;
    S3 ay, ap;  // user gaze, camera filter, attention offset
    S3 lean, ptilt, yref, alpha, sway, list, pyaw, swing, crouch, postLean, walk;
    S3 hy, hp, headFwd, gnd, fm, bob;
    uint32_t mode = M_SEAT;
    int phase = 1;
    float pt = 0;
    float mt = 0;
    bool turning = false;
    Foot f[2];
    int lastSw = 1;
    float ds = 0;
    int swi = -1;
    bool stepped = false;
    HandS h[2];
    Xf S[NBONES];
    V3 trueCom, trueComV;
    V3 shoulder[2];
    float elbowFlex[2], kneeFlex[2], twist[2], wristBend[2];
    float stretch = 0;
    // breathing
    float co2 = 40, met = 1, bph = 0, bT = 4.3f, bamp = .3f, vol = 0, volv = 0;
    float nextSigh = 70;
    bool inh = false;
    float trem[2][3], tremv[2][3];
    float ou[2][5];
    float idle[4];
    float idleT[4];
    V3 shP[2], shV[2], shA[2];
    float mt2[2] = {0, 0}, mtv[2] = {0, 0};  // shoulder motion, wrist sway under a carried mug
    float focus = 8;
    V3 headO, headV;
    V3 eye;
    Q eyeQ;
    float bobY = 0, bobX = 0;
    V3 eyeSlow;
    float cush[3];
    V3 cushP[3];
    Q chestR;
    float doorPush = 0;
    float speedCmd = 0;
    float simT = 0;
    bool assist = false;
    V3 aPos;
    float aYaw = 0;
    bool aYawOn = false;
    float comH = 1;
    float legL = .89f;
    V3 F() const { return v3(-sinf(psi), 0, -cosf(psi)); }
    V3 Rt() const { return v3(cosf(psi), 0, -sinf(psi)); }
    // ---- geometry helpers
    static Q footR0(const Foot& f) { return ry(f.yaw) * rx(f.tilt); }
    static V3 ankleOf(const Foot& f) {
        float ha = bh(B_foot_l).y;
        Q R0 = footR0(f);
        V3 piv = f.phi > 0 ? v3(0, 0, -BL) : v3(0, 0, HB);
        V3 a = v3(0, ha, 0) - piv;
        return f.A + rot(R0, piv + rot(rx(-f.phi), a));
    }
    static void ground(Foot& f) {
        V3 d = v3(-sinf(f.yaw), 0, -cosf(f.yaw));
        V3 b = f.A + d * BL, h = f.A - d * HB;
        float hb = terrainHeight(b.x, b.z), hh = terrainHeight(h.x, h.z);
        f.tilt = atanf((hb - hh) / (BL + HB));
        f.A.y = hh + (hb - hh) * HB / (BL + HB);
    }
    // a foot may only leave a box on a side the body is on: thin walls and glass would otherwise pass it
    // through to their far face
    static bool ejectFoot(V3& q, float r, const Box& B, V3 ref) {
        bool sx0 = ref.x<B.lo.x, sx1 = ref.x> B.hi.x, sz0 = ref.z<B.lo.z, sz1 = ref.z> B.hi.z;
        V3 o = q, n;
        bool hit = pushDisc(q, r, B, &n);
        if (!(sx0 || sx1 || sz0 || sz1))
            return hit;
        if (!hit) {
            float a = 0, b = 1;
            const float P[2] = {ref.x, ref.z}, D[2] = {o.x - ref.x, o.z - ref.z}, l[2] = {B.lo.x, B.lo.z},
                        h[2] = {B.hi.x, B.hi.z};
            for (int i = 0; i < 2; i++) {
                if (fabsf(D[i]) < 1e-6f) {
                    if (P[i] < l[i] || P[i] > h[i])
                        return false;
                } else {
                    float u = (l[i] - P[i]) / D[i], v = (h[i] - P[i]) / D[i];
                    a = maxf(a, minf(u, v));
                    b = minf(b, maxf(u, v));
                }
            }
            if (a >= b)
                return false;
        } else if ((n.x < -.5f && sx0) || (n.x > .5f && sx1) || (n.z < -.5f && sz0) || (n.z > .5f && sz1))
            return true;
        float best = 1e9f;
        V3 c = o;
        auto tryf = [&](bool ok, float d, V3 p) {
            d = fabsf(d);
            if (ok && d < best) {
                best = d;
                c = p;
            }
        };
        tryf(sx0, o.x - (B.lo.x - r), v3(B.lo.x - r, o.y, o.z));
        tryf(sx1, o.x - (B.hi.x + r), v3(B.hi.x + r, o.y, o.z));
        tryf(sz0, o.z - (B.lo.z - r), v3(o.x, o.y, B.lo.z - r));
        tryf(sz1, o.z - (B.hi.z + r), v3(o.x, o.y, B.hi.z + r));
        q = c;
        return true;
    }
    static void pushFoot(V3& p, float yaw, const Box& door, V3 ref) {
        V3 d = v3(-sinf(yaw), 0, -cosf(yaw));
        for (int it = 0; it < 3; it++)
            for (int k = 0; k <= NBOX; k++) {
                const Box& B = k < NBOX ? BOXES[k] : door;
                if (B.lo.y > .15f || B.hi.y < .03f)
                    continue;
                for (int j = 0; j < 3; j++) {
                    V3 q = p + d * (j == 0 ? 0 : (j == 1 ? .17f : -.05f)), o = q;
                    if (ejectFoot(q, .055f, B, ref))
                        p += q - o;
                }
            }
        V3 q = p - TRUNK;
        q.y = 0;
        float r = len(q);
        if (r < TRUNK_R + .12f)
            p += q * ((TRUNK_R + .12f - r) / maxf(r, .01f));
    }
    static void avoidEdge(V3& p, float yaw, V3 hip, float dmax) {
        V3 d = v3(-sinf(yaw), 0, -cosf(yaw));
        float best = 1e9f;
        V3 bp = p;
        for (int i = -7; i <= 7; i++) {
            V3 q = p + d * (i * .022f);
            V3 hh = q - hip;
            hh.y = 0;
            if (i && len(hh) > dmax)
                continue;
            float a = terrainHeight(q.x + d.x * (BL + .07f), q.z + d.z * (BL + .07f)),
                  b = terrainHeight(q.x - d.x * HB, q.z - d.z * HB), c = terrainHeight(q.x, q.z);
            float s = fabsf(a - b) + fabsf(c - (a + b) * .5f);
            float cost = (s > .0065f ? s * 20 : 0) + fabsf(i * .022f);
            if (cost < best) {
                best = cost;
                bp = q;
            }
        }
        p = bp;
    }
    static void limb(V3 r, V3 t, V3 pole, int bu, int bl, int be, Xf& U, Xf& L, V3& mid, float& flex) {
        V3 br = bh(bu), bm = bh(bl), bee = bh(be);
        V3 u = bm - br, l = bee - bm;
        float l1 = len(u), l2 = len(l);
        V3 dv = t - r;
        float d = clampf(len(dv), fabsf(l1 - l2) + .05f, (l1 + l2) * .9995f);
        V3 dir = nrm(dv);
        V3 pn = nrm(pole - dir * dot(pole, dir));
        float a = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = sqrtf(maxf(0, l1 * l1 - a * a));
        mid = r + dir * a + pn * h;
        V3 e = r + dir * d;
        V3 hb = nrm(cross(u, l)), hw = cross(pn, dir);
        U.q = nrm(frame2(mid - r, hw) * conj(frame2(u, hb)));
        L.q = nrm(frame2(e - mid, hw) * conj(frame2(l, hb)));
        U.p = r - rot(U.q, br);
        L.p = mid - rot(L.q, bm);
        flex = PI - acosf(clampf((l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2), -1, 1));
    }
    void setB(int b, Q q) {
        int p = BONE_PARENT[b];
        V3 hd = p < 0 ? pel : apply(S[p], bh(b));
        S[b].q = q;
        S[b].p = hd - rot(q, bh(b));
    }
    static float cTrunk(float th) { return .68f * .37f * sinf(.86f * th); }
    float seatTop(V3 p) const { return (p.x > -2.3f && p.x < .3f && p.z > 3.80f) ? SEAT_TOP : -10; }
    // hand canonical frame in bind space: f = wrist to middle knuckle, n = palm normal
    static void handBind(int s, V3& f, V3& n) {
        int H = s ? B_hand_r : B_hand_l, m = s ? B_middle_01_r : B_middle_01_l,
            i = s ? B_index_01_r : B_index_01_l, p = s ? B_pinky_01_r : B_pinky_01_l,
            m3 = s ? B_middle_03_r : B_middle_03_l;
        f = nrm(bh(m) - bh(H));
        n = nrm(cross(f, bh(i) - bh(p)));
        if (dot(n, bt(m3) - bh(m)) < 0)
            n = -n;
    }
    static Q handR(int s, V3 f, V3 n) {
        V3 fb, nb;
        handBind(s, fb, nb);
        return nrm(frame2(f, n) * conj(frame2(fb, nb)));
    }

    void init() {
        *this = Body();
        for (int s = 0; s < 2; s++) {
            float x = s ? 1.f : -1.f;
            Foot& k = f[s];
            k.A = v3(seatX + .115f * x, 0, 3.70f);
            k.yaw = -x * .10f;
            ground(k);
            k.ank = ankleOf(k);
            k.R = footR0(k);
        }
        lean.set(-13 * DEG);
        ptilt.set(-9 * DEG);
        yref.set(.47f);
        alpha.set(0);
        py = .473f;
        pel = v3(seatX, py, SEAT_Z);
        com = pel + F() * .0f;
        cy.set(0);
        cp.set(0);
        ay.set(0);
        ap.set(0);
        hy.set(0);
        hp.set(0);
        for (int i = 0; i < 2; i++)
            h[i].share.set(.55f);
        gp = -.03f;
        cp.set(gp);
        legL = len(bh(B_calf_l) - bh(B_thigh_l)) + len(bh(B_foot_l) - bh(B_calf_l));
        com = pel + F() * offset();
        eyeSlow = v3(0, 0, 0);
        memset(trem, 0, sizeof trem);
        memset(tremv, 0, sizeof tremv);
        memset(ou, 0, sizeof ou);
        memset(idle, 0, sizeof idle);
        memset(idleT, 0, sizeof idleT);
        for (int s = 0; s < 2; s++) {
            memset(h[s].curl, 0, sizeof h[s].curl);
            memset(h[s].cv, 0, sizeof h[s].cv);
        }
    }
    // horizontal offset pelvis -> whole body CoM along the heading
    float offset() const {
        V3 m = (f[0].ank + f[1].ank) * .5f;
        float d = clampf(dot(m - pel, F()), -.6f, .6f);
        return cTrunk(lean.x) + .20f * d;
    }
    bool planted(int i) const { return !f[i].sw; }

    // ------------------------------------------------------------ feet
    void startStep(int i, float T, float bump) {
        Foot& k = f[i];
        k.sw = true;
        k.t = 0;
        k.hold = 0;
        k.T = T;
        k.bump = bump;
        k.clear = 0;
        k.v = V3();
        k.v = k.pa;
        k.a = V3();
        swi = i;
        lastSw = i;
        ds = 0;
        k.lift = k.A;
    }
    void footLanding(int i, float T, float Ts, V3& A, float& yaw) {
        float s = i ? 1.f : -1.f;
        float sp = len(v3(cv.x, 0, cv.z));
        float w = mixf(.105f, .088f, sstep(.2f, 1, sp));
        float yp = psi + clampf(psiv * (T + .08f), -.6f, .6f);
        V3 F1 = v3(-sinf(yp), 0, -cosf(yp)), R1 = v3(cosf(yp), 0, -sinf(yp));
        V3 dv = (vcm - cv) * (1 - expf(-3.2f * T));
        {
            float l = len(dv), m = 1.9f * T;
            if (l > m)
                dv = dv * (m / l);
        }
        if (Ts <= 0)
            dv = V3();  // where the body will be, and how fast, once it has answered the present intention
        A = com + (cv + dv * .5f) * T + R1 * (s * w) - F1 * .045f + (cv + dv) * (Ts * LAND);
        A += comCorr;
        const Foot& o = f[1 - i];
        float lat = dot(A - o.A, R1) * s;
        float fw = fabsf(dot(A - o.A, F1));
        float need = mixf(.13f, .085f, sstep(.1f, .3f, fw));
        if (lat < need)
            A += R1 * (s * (need - lat));
        yaw = yp - s * .10f;
    }
    V3 comCorr, vcm;
    float yTD = 9, gph = 0, Tstep = .52f;  // pelvis height expected at the next touch-down, current step time
    static constexpr float LAND = .54f, SWING = .7f;  // SWING: share of the constant-jerk profile, whose peak
                                                      // speed is 1.5x the mean instead of 1.9x
    // progress through the step cycle: 0 touch-down, .2 lift-off, 1 next touch-down
    // where the ankle of a planted foot can be when the hip is there: heel up behind the body, toes up in
    // front of it
    static V3 reachAnkle(const Foot& k, V3 hip, float vf) {
        V3 fd = v3(-sinf(k.yaw), 0, -cosf(k.yaw));
        float ah = dot(hip - k.A, fd);
        Foot q = k;
        if (ah > -.03f)
            q.phi = maxf(q.phi, 1.0f * sstep(-.03f, .10f, ah));
        else if (vf < 0)
            q.phi = minf(q.phi, -.30f * sstep(.13f, .26f, -ah));
        return ankleOf(q);
    }
    float stepPhase() const {
        if (swi >= 0)
            return .2f + .8f * clampf(f[swi].t / f[swi].T, 0, 1);
        return minf(ds / maxf(Tstep, .2f), .2f);
    }
    void stepFeet(const Box& door, float dt, V3 vcmd, bool goals, const V3* goal, const float* gyaw,
                  void (*ev)(uint32_t, uint32_t, V3, float)) {
        float sp = len(v3(cv.x, 0, cv.z)), vc = len(vcmd);
        float Ts = clampf(.590f - .068f * maxf(sp, vc * .6f), .42f, .60f);
        {
            float lt = fabsf(dot(cv, Rt()));
            Ts -= .17f * sstep(.2f, .6f, lt) * sstep(.5f, .9f, lt / maxf(sp, .05f));
        }
        Tstep = Ts;
        const float xs =
            .10f *
            sstep(
                .5f, .9f,
                dot(cv, F()) /
                    maxf(sp, .1f));  // forward steps push off over the ball: more leg length behind the body
        bool moving = vc > .05f || sp > .16f;
        vcm = vcmd;
        if (goals)
            moving = false;
        ds += dt;
        for (int i = 0; i < 2; i++) {
            Foot& k = f[i];
            if (!k.sw)
                continue;
            k.t += dt;
            {
                V3 h = pel - f[1 - i].A;
                h.y = 0;
                float r0 = k.T - k.t, lim = .33f + xs * .45f + .08f * sstep(1.3f, 1.8f, sp),
                      ex = len(h + cv * r0) - lim;
                if (!goals && r0 > .07f && ex > 0 && sp > .2f)
                    k.T -= minf(ex / sp * .12f, dt * .9f);
            }  // hurry when the stance leg runs out of length
            float rem = k.T - k.t;
            if (rem > .13f || (rem > .05f && !moving && k.t < .1f)) {
                if (goals) {
                    k.land = goal[i];
                    k.landYaw = gyaw[i];
                } else {
                    V3 nl;
                    float ny;
                    footLanding(i, rem, moving ? Ts : 0, nl, ny);
                    if (k.t <= dt * 1.5f) {
                        k.land = nl;
                        k.landYaw = ny;
                    } else {
                        float c = 1 - expf(-11 * dt);
                        k.land += (nl - k.land) * c;
                        k.landYaw += (ny - k.landYaw) * c;
                    }
                    pushFoot(k.land, k.landYaw, door, com);
                    V3 hp = pel + cv * rem + Rt() * (i ? .11f : -.11f);
                    hp.y = 0;
                    float dm = .345f + .05f * sstep(1.25f, 1.9f, sp);
                    if (k.land.z < .3f && k.land.z > -3.4f)
                        avoidEdge(k.land, k.landYaw, hp, dm);
                }
            }
            Foot L = k;
            L.A = k.land;
            L.yaw = k.landYaw;
            ground(L);
            float fw = dot(cv, v3(-sinf(psi), 0, -cosf(psi)));
            L.phi = -clampf(.27f * fw, 0, .36f);
            if (fw < -.2f)
                L.phi = clampf(-.35f * fw, 0, .3f);
            if (rem > .02f)
                k.phiL = L.phi;
            else
                L.phi = k.phiL;
            V3 end = ankleOf(L);
            if (!goals && rem > .02f) {
                V3 hp = hipOf(i) + (cv + v3(clampf(pelV.x, -2, 2), 0, clampf(pelV.z, -2, 2))) *
                                       (.5f * rem);  // never commit to a landing the leg cannot reach with
                                                     // the height the pelvis will have
                float v = maxf(hp.y - .30f * rem, yTD + hp.y - pel.y) - end.y, L1 = legL * .9980f,
                      dm = minf(.345f + .05f * sstep(1.25f, 1.9f, sp), sqrtf(maxf(.004f, L1 * L1 - v * v)));
                V3 q = end - hp;
                q.y = 0;
                float l = len(q);
                if (l > dm) {
                    V3 c = q * ((1 - dm / l) * (rem > .13f ? 1.f : .5f));
                    k.land -= c;
                    L.A -= c;
                    end -= c;
                }
                {
                    V3 o = L.A;
                    pushFoot(L.A, L.yaw, door, com);
                    V3 c = L.A - o;
                    k.land += c;
                    end += c;
                }
            }
            if (rem <= dt * 1.01f && !goals && mode == M_STAND && k.hold < .06f &&
                len(hipOf(i) - end) > legL * .9990f) {
                k.hold += dt;
                k.T += dt;
                rem += dt;
                V3 q = end - hipOf(i);
                q.y = 0;
                V3 c = q * minf(.06f, .0012f / maxf(len(q), .01f));
                k.land -= c;
                end -= c;
            }  // out of reach: the touch-down waits for the pelvis to come down instead of pulling it
            if (rem <= dt * 1.01f) {
                float drop = k.v.y;
                k.sw = false;
                k.A = L.A;
                k.tilt = L.tilt;
                k.yaw = L.yaw;
                k.phi = L.phi;
                k.phiv = 0;
                k.ank = ankleOf(k);
                k.pa = V3();
                k.v = V3();
                swi = -1;
                ds = 0;
                k.mat = terrainMaterial(k.A.x, k.A.z);
                if (mode == M_STAND || k.bump > .03f)
                    ev(1, k.mat, k.A, clampf(.25f + .35f * sp + fabsf(drop) * .2f, 0, 1));
                k.R = footR0(k) * rx(-k.phi);
                k.toe = maxf(0, k.phi);
                continue;
            }
            float s = k.t / k.T;
            Chan c;
            V3 bump = v3(0, 0, 0);
            auto B = [&](float u) {
                u = clampf(u, 0, 1);
                float m = 1 - u;
                return 64 * u * u * u * m * m * m;
            };
            V3 base = k.ank - v3(0, k.clear, 0);
            c.d = base - end;
            c.v = k.v;
            c.a = k.a;
            c.T = rem + dt;
            {
                Chan q = c;
                q.step(dt);
                float u = minf(dt / c.T, 1), T = c.T;
                V3 A = c.d * -3 - c.v * (2 * T), B2 = c.d * 2 + c.v * T;
                V3 d = c.d + c.v * (T * u) + A * (u * u) + B2 * (u * u * u),
                   v = c.v + (A * (2 * u) + B2 * (3 * u * u)) * (1 / T);
                const float m = SWING;
                c.d = mix(q.d, d, m);
                c.v = mix(q.v, v, m);
                c.a = mix(q.a, (A * 2 + B2 * (6 * u)) * (1 / (T * T)), m);
            }
            base = end + c.d;
            k.v = c.v;
            k.a = c.a;
            k.clear = k.bump * B(s);
            k.ank = base + v3(0, k.clear, 0);
            (void)bump;
            float e = 1 - powf(1 - 1 / maxf(1, (rem + dt) / dt),
                               2.6f);  // eased approach of the angles; exact at touch-down
            k.yaw += (L.yaw - k.yaw) * e;
            k.tilt += (L.tilt - k.tilt) * e;
            k.phi += (L.phi - k.phi) * e * .9f;
            k.toe += (maxf(0, k.phi) - k.toe) * (1 - expf(-60 * dt));
            k.R = ry(k.yaw) * rx(k.tilt) * rx(-k.phi);
        }
        if (swi < 0) {
            int pick = -1;
            float worst = 0;
            for (int i = 0; i < 2; i++) {
                V3 A;
                float y;
                if (goals) {
                    A = goal[i];
                    y = gyaw[i];
                } else {
                    footLanding(i, 0, 0, A, y);
                    A -= cv * 0;
                    V3 A2 = A;
                    pushFoot(A2, y, door, com);
                    A = A2;
                }
                V3 d = A - f[i].A;
                d.y = 0;
                float e = len(d) / .075f + fabsf(wrapPi(y - f[i].yaw)) / (24 * DEG);
                if (goals)
                    e *= 1.8f;
                if (e > worst) {
                    worst = e;
                    pick = i;
                }
            }
            float wait = moving ? Ts * .20f : (goals ? .03f : .10f);
            if (moving) {
                V3 h = pel - f[1 - lastSw].A;
                h.y = 0;
                wait *= 1 - .9f * sstep(.36f + xs * 1.6f, .48f + xs * 1.6f, len(h));
            }
            if (moving && stepped) {
                if (ds >= wait || (ds > .02f && f[1 - lastSw].phi > .90f))
                    startStep(1 - lastSw, Ts * .80f, .035f + .018f * sp);
            } else if (moving) {  // first step: the foot that is furthest behind the intended motion
                V3 d = vc > .01f ? vcmd : cv;
                float a = dot(f[0].A - com, d), b = dot(f[1].A - com, d);
                float lat = dot(d, Rt());
                int i = fabsf(lat) > .35f * len(d) ? (lat > 0 ? 1 : 0) : (a < b ? 0 : 1);
                startStep(i, .36f, .035f);
            } else if (worst > 1 && ds > wait)
                startStep(pick, goals ? .27f : .42f, goals ? .018f : .045f);
        }
        stepped = moving;
        if (!moving)
            stepped = false;
    }
    // ------------------------------------------------------------ planted-foot roll
    void rollFeet(float dt) {
        V3 Fd = F();
        for (int i = 0; i < 2; i++) {
            Foot& k = f[i];
            if (k.sw)
                continue;
            float goal = 0;
            if (mode == M_STAND) {
                V3 hip = pel + rot(ry(psi), v3(i ? .11f : -.11f, 0, 0));
                V3 fd = v3(-sinf(k.yaw), 0, -cosf(k.yaw));
                float ah = dot(hip - k.A, fd);
                goal = clampf((ah - .12f) * 2.0f, 0, .95f);
                if (ah < -.10f && dot(cv, fd) < 0)
                    goal = maxf(-.32f, (ah + .10f) * 2.4f);
                if (f[1 - i].sw && goal > 0)
                    goal *= sstep(.0f, .6f, f[1 - i].t / f[1 - i].T);
                else if (goal >= 0 && stepped && i != lastSw && ah > .05f)
                    goal = minf(1.0f, goal + .42f * sstep(-.02f, .11f, ds) * sstep(.05f, .2f, ah));
            }
            float w = k.phi < 0 ? 20 : 26;
            float d = k.phi - goal, e = expf(-w * dt), t = (k.phiv + w * d) * dt;
            k.phi = goal + (d + t) * e;
            k.phiv = (k.phiv - w * t) * e;
            if (k.phi > -1e-3f && k.phi < 0 && goal <= 0) {
                k.phi = 0;
                k.phiv = 0;
            }
            V3 old = k.ank;
            k.ank = ankleOf(k);
            k.toe = maxf(0, k.phi);
            k.R = footR0(k) * rx(-k.phi);
            k.pa = (k.ank - old) * (1 / dt);
        }
        (void)Fd;
    }
    // posed ankle of a swinging leg: folds softly inside the leg's reach instead of snapping straight
    V3 swingAnkle(int i, V3 hip) const {
        const Foot& k = f[i];
        if (!k.sw)
            return k.ank;
        V3 d = k.ank - hip;
        float l = len(d), a = .955f * legL, r = .040f * legL;
        if (l <= a)
            return k.ank;
        float l2 = a + r * (1 - expf(-(l - a) / r));
        float s = k.t / k.T, w = sstep(0, .12f, s) * (1 - sstep(.80f, 1, s));
        return hip + d * (minf(mixf(l, l2, w), .9988f * legL) / l);
    }
    V3 hipOf(int i) const { return apply(S[B_pelvis], bh(i ? B_thigh_r : B_thigh_l)); }
    void pelvisPose() {
        Q R = ry(psi + pyaw.x) * rz(list.x) * rx(-(.66f * lean.x + ptilt.x));
        S[B_pelvis].q = R;
        S[B_pelvis].p = pel - rot(R, bh(B_pelvis));
    }
    // Legs cannot stretch: first let the heel rise, then lower the pelvis.
    void enforceReach(float dt) {
        const float Lh = legL * .9997f;
        float Lm = legL * .9991f; /* beyond Lm the pelvis yields progressively, Lh is the hard limit */
        for (int it = 0; it < 4; it++)
            for (int i = 0; i < 2; i++) {
                Foot& k = f[i];
                if (k.sw)
                    continue;
                V3 hip = hipOf(i);
                if (len(hip - k.ank) <= Lm)
                    continue;
                {
                    V3 fd = v3(-sinf(k.yaw), 0, -cosf(k.yaw));
                    float ah = dot(hip - k.A, fd);
                    bool bk = ah < -.06f && dot(cv, fd) < 0;
                    if ((ah > -.06f || bk) && it < 3) {
                        float lo = bk ? minf(k.phi, 0) : maxf(k.phi, 0), hi = bk ? -.40f : 1.05f;
                        for (int n = 0; n < 22; n++) {
                            k.phi = .5f * (lo + hi);
                            k.ank = ankleOf(k);
                            if (len(hip - k.ank) > Lm)
                                lo = k.phi;
                            else
                                hi = k.phi;
                        }
                        k.phi = hi;
                        k.ank = ankleOf(k);
                        k.toe = maxf(0, k.phi);
                        k.R = footR0(k) * rx(-k.phi);
                    }
                }
                float d = len(hip - k.ank);
                if (d > Lm) {
                    V3 r = hip - k.ank;
                    float hz = r.x * r.x + r.z * r.z;
                    float drop = maxf(r.y - sqrtf(maxf(.01f, Lh * Lh - hz)),
                                      it ? 0 : .16f * (r.y - sqrtf(maxf(.01f, Lm * Lm - hz))));
                    if (drop > 0) {
                        pel.y -= drop;
                        pelvisPose();
                    }
                }
            }
        float npy = pel.y;
        if (npy < py - 1e-6f) {
            float v = (npy - py) / dt;
            if (pyv > 0)
                pyv = maxf(pyv + v * .35f, minf(pyv, 0));
            py = npy;
            if (yref.x + bob.x > py + .004f && mode == M_STAND) {
                yref.x = mixf(yref.x, py - bob.x + .004f, .25f);
            }
        }
    }
    // ------------------------------------------------------------ breathing
    void breathe(float dt, Rng& r, float power, void (*ev)(uint32_t, uint32_t, V3, float)) {
        met += (1 + power - met) * (1 - expf(-dt / 9));
        float drive = clampf(1 + .42f * (co2 - 40), .55f, 4.5f);
        float vent = bamp / .30f * (4.3f / bT);
        co2 += (met - vent * (co2 / 40)) * .05f * dt * 2.2f;
        float o = vol;
        bph += dt / bT;
        if (bph >= 1) {
            bph -= 1;
            float nz = r.n();
            float rate = 13.8f * powf(drive, .42f) * (1 + .09f * nz);
            bT = 60 / rate;
            bamp = clampf(.30f * powf(drive, .62f) * (1 + .10f * r.n()), .16f, .95f);
            nextSigh -= bT;
            if (nextSigh < 0) {
                bamp = clampf(bamp * 2.4f, 0, .95f);
                bT *= 1.5f;
                nextSigh = 140 + 260 * r.f();
            }
        }
        float ti = .40f, te = .52f;
        if (bph < ti) {
            float u = bph / ti;
            vol = bamp * (u * u * u * (10 - 15 * u + 6 * u * u));
        } else if (bph < ti + te) {
            float u = (bph - ti) / te;
            u = 1 - powf(1 - u, 1.45f);
            vol = bamp * (1 - u * u * u * (10 - 15 * u + 6 * u * u));
        } else
            vol = 0;
        bool in = bph < ti;
        if (in != inh) {
            ev(in ? 9 : 10, 0, eye, clampf(bamp, 0, 1));
            inh = in;
        }
        volv = (vol - o) / dt;
    }
    // ------------------------------------------------------------ fingers
    void fingers(int s, const HandT& T, float dt, Q R, V3 wrist) {
        HandS& H = h[s];
        static const int base[2][5] = {
            {B_thumb_01_l, B_index_01_l, B_middle_01_l, B_ring_01_l, B_pinky_01_l},
            {B_thumb_01_r, B_index_01_r, B_middle_01_r, B_ring_01_r, B_pinky_01_r}};
        V3 fb, nb;
        handBind(s, fb, nb);
        V3 up = nrm(bh(base[s][1]) - bh(base[s][4]));
        int hb = s ? B_hand_r : B_hand_l;
        H.add.go(T.track == 1 ? .85f : (T.track == 2 ? (s ? .72f : .55f) : .12f), 7, dt);
        V3 md = bh(base[s][2] + 1) - bh(base[s][2]);
        const Q R0 = R;  // fingers close side by side on a bar
        for (int k = 0; k < 5; k++) {
            int b = base[s][k];
            V3 d = nrm(bt(b + 2) - bh(b));
            V3 ax = k ? nrm(cross(d, nb)) : nrm(cross(d, nrm(nb * .75f - up * .65f)));
            if (k) {
                V3 fd = bh(b + 1) - bh(b);
                V3 a = nrm(fd - nb * dot(fd, nb)), m = nrm(md - nb * dot(md, nb));
                R = R0 * axang(nb, atan2f(dot(cross(a, m), nb), dot(a, m)) * H.add.x);
            } else
                R = R0;
            float goal[3];
            float o = T.open[k];
            static const float ratio[2][3] = {{.35f, .6f, .7f}, {.8f, 1.0f, .62f}};
            for (int j = 0; j < 3; j++)
                goal[j] = o * ratio[k ? 1 : 0][j] + ou[s][k] * (j == 0 ? 1.f : .6f);
            if (T.track) {  // close each phalanx until its pad reaches the surface
                Q q = R;
                V3 p = apply(S[hb], bh(b));
                float rf = .0085f - .0004f * k;
                static const float mx[2][3] = {{.7f, .8f, .9f}, {1.5f, 1.75f, 1.15f}};
                for (int j = 0; j < 3; j++) {
                    V3 bone = (j < 2 ? bh(b + j + 1) : bt(b + 2)) - bh(b + j);
                    float lo = -.18f, g = mx[k ? 1 : 0][j];
                    if (T.track == 2)
                        g = .45f;
                    bool hit = false;
                    for (float a = lo; a < g; a += .05f) {
                        V3 e = p + rot(q * axang(ax, a), bone);
                        float ds0 = segDist(mix(p, e, j == 0 ? .45f : .15f), e, T.ta, T.tb) - T.tr - rf;
                        if (ds0 < 0) {
                            g = a;
                            hit = true;
                            break;
                        }
                    }
                    if (!hit && T.track == 2)
                        g = .18f;
                    if (!hit && T.track == 1 && j == 0 && k)
                        g = .85f;
                    goal[j] = g;
                    q = q * axang(ax, g);
                    p += rot(q, bone);
                }
            }
            if (k == 0) {
                Q tg = q4(0, 0, 0, 1);
                bool bar = T.track == 1 && len(T.tb - T.ta) > .1f;
                if (bar || T.pinch) {  // the thumb comes round the near side of a bar and its pad lands
                                       // beside the index fingertip
                    V3 p = apply(S[hb], bh(b)), f = rot(R, fb), n = rot(R, nb),
                       ba = bar ? nrm(T.tb - T.ta) : rot(R, up);
                    if (dot(ba, rot(R, up)) < 0)
                        ba = -ba;
                    V3 ix = apply(S[hb], bh(base[s][1])), c = T.ta + ba * dot(ix - T.ta, ba) - ba * .004f;
                    V3 out = nrm(n * .62f - f * .78f);
                    V3 w = c + out * (T.tr + .0085f) - p;
                    if (!bar) {
                        int i3 = base[s][1] + 2;
                        w = mix(apply(S[i3], bh(i3)), apply(S[i3], bt(i3)), .55f) + n * .017f - p;
                    }  // or, holding a twig, meets the pad of the index finger
                    float D = len(w);
                    V3 v, mj;
                    float lo = 0, hi = 1.15f, cu = 0;
                    for (int it = 0; it < 14; it++) {
                        cu = .5f * (lo + hi);
                        Q q = R;
                        v = V3();
                        for (int j = 0; j < 3; j++) {
                            q = q * axang(ax, cu * (j == 0 ? .25f : (j == 1 ? .75f : 1.f)));
                            v += rot(q, (j < 2 ? bh(b + j + 1) : bt(b + 2)) - bh(b + j));
                            if (j == 0)
                                mj = v;
                        }
                        if (len(v) > D)
                            lo = cu;
                        else
                            hi = cu;
                    }
                    goal[0] = cu * .25f;
                    goal[1] = cu * .75f;
                    goal[2] = cu;
                    V3 a = nrm(v), d_ = nrm(w);
                    V3 cx = cross(a, d_);
                    Q al = axang(len(cx) > 1e-5f ? nrm(cx) : f, atan2f(len(cx), dot(a, d_)));
                    V3 m1 = rot(al, mj);
                    m1 = m1 - d_ * dot(m1, d_);
                    V3 o_ = nrm(ba * .2f - f);
                    o_ = o_ - d_ * dot(o_, d_);
                    float tw = atan2f(dot(cross(m1, o_), d_), dot(m1, o_));
                    al = axang(d_, clampf(tw, -1.0f, 1.0f)) * al;
                    tg = conj(R) * al * R;
                    V3 l = qlog(tg);
                    float la = len(l);
                    if (la > 1.5f)
                        tg = qexp(l * (1.5f / la));
                } else if (T.track == 2) {  // at rest the thumb lies along the hand, not out to the side
                    V3 a = nrm(d - nb * dot(d, nb)), m = nrm(md - nb * dot(md, nb));
                    tg = axang(nb, atan2f(dot(cross(a, m), nb), dot(a, m)) * .42f);
                }
                H.th = slerp(H.th, tg, 1 - expf(-12 * dt));
            }
            Q q = k ? R : nrm(R * H.th);
            for (int j = 0; j < 3; j++) {
                float w = T.track ? 17 : 11;
                float dd = H.curl[k][j] - goal[j], e = expf(-w * dt), t = (H.cv[k][j] + w * dd) * dt;
                H.curl[k][j] = goal[j] + (dd + t) * e;
                H.cv[k][j] = (H.cv[k][j] - w * t) * e;
                q = q * axang(ax, H.curl[k][j]);
                setB(b + j, q);
            }
        }
        (void)wrist;
    }
    void armIK(int s, V3 w, Q R, V3 pole, float share) {
        int U = s ? B_upperarm_r : B_upperarm_l, L = s ? B_lowerarm_r : B_lowerarm_l,
            H = s ? B_hand_r : B_hand_l;
        Xf u, l;
        V3 mid;
        float fx;
        limb(shoulder[s], w, pole, U, L, H, u, l, mid, fx);
        V3 ab = nrm(bh(H) - bh(L));
        Q rel = conj(l.q) * R;
        float tw = 2 * atan2f(dot(v3(rel.x, rel.y, rel.z), ab), rel.w);
        tw = wrapPi(tw);
        Q sw = rel * conj(axang(ab, tw));
        wristBend[s] = len(qlog(sw));
        l.q = nrm(l.q * axang(ab, tw * share));
        l.p = mid - rot(l.q, bh(L));
        S[U] = u;
        S[L] = l;
        elbowFlex[s] = fx;
        twist[s] = tw;
        setB(H, R);
    }
    void loadUpdate(float dt) {
        float a = f[0].sw ? 0 : (f[1].sw ? 1 : .5f);
        f[0].load += (a - f[0].load) * (1 - expf(-14 * dt));
        f[1].load = 1 - f[0].load;
    }
    // whole-body centre of mass from the posed segments (Winter's mass fractions)
    void massCenter(float dt) {
        struct Sg {
            int b;
            int e;
            float k, m;
        };
        static const Sg G2[] = {
            {B_pelvis, B_spine_01, .3f, .142f},         {B_spine_01, B_spine_03, .5f, .139f},
            {B_spine_03, B_neck_01, .45f, .216f},       {B_neck_01, B_head, 1.6f, .081f},
            {B_upperarm_l, B_lowerarm_l, .436f, .028f}, {B_upperarm_r, B_lowerarm_r, .436f, .028f},
            {B_lowerarm_l, B_hand_l, .43f, .016f},      {B_lowerarm_r, B_hand_r, .43f, .016f},
            {B_hand_l, B_middle_01_l, .8f, .006f},      {B_hand_r, B_middle_01_r, .8f, .006f},
            {B_thigh_l, B_calf_l, .433f, .1f},          {B_thigh_r, B_calf_r, .433f, .1f},
            {B_calf_l, B_foot_l, .433f, .0465f},        {B_calf_r, B_foot_r, .433f, .0465f},
            {B_foot_l, B_ball_l, .45f, .0145f},         {B_foot_r, B_ball_r, .45f, .0145f}};
        V3 c;
        float m = 0;
        for (const Sg& s : G2) {
            V3 a = apply(S[s.b], bh(s.b)), b = apply(S[s.e], bh(s.e));
            c += mix(a, b, s.k) * s.m;
            m += s.m;
        }
        c = c * (1 / m);
        if (simT > 0)
            trueComV = (c - trueCom) * (1 / dt);
        trueCom = c;
        simT += dt;
        float g = minf(f[0].A.y, f[1].A.y);
        comH = c.y - g;
    }
};
