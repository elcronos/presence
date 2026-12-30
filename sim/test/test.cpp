// The nine mandatory validations, then 10-16: gait, walls, rising and seated hands, mug handling, mug
// disturbed, door, film timeline. Prints measurements and writes sim/test/results.json. 17: arms beside
// walls. Thresholds are fixed; failures are reported.
#include "../src/sim.cpp"
#include <stdio.h>
#include <string>
#include <vector>
#include <functional>
#include <time.h>
#include <algorithm>
struct Row {
    std::string id, name, note;
    double v;
    std::string unit;
    double lim;
    int cmp;
};  // cmp -1 value<=lim, 1 value>=lim, 0 information
static std::vector<Row> R_;
static void rec(const char* id, const char* n, double v, const char* u, int cmp = 0, double lim = 0,
                const char* note = "") {
    R_.push_back({id, n, note, v, u, lim, cmp});
    bool ok = cmp == 0 || (cmp < 0 ? v <= lim : v >= lim);
    printf("%-4s %-62s %12.5g %-6s %s\n", id, n, v, u, cmp == 0 ? "" : (ok ? "pass" : "FAIL"));
}
static uint32_t gb = 0;
static float gyT = 0, gpT = -.05f;
struct Mon {
    double drift = 0, foot = 0, stretchLeg = 0, stretchArm = 0, eyeStep = 0, eyeV = 0, eyeA = 0, handStep = 0,
           handV = 0, boneStep = 0, yawV = 0, twist = 0, wrist = 0, kneeMin = 9, kneeMax = 0, elbMax = 0,
           elbowIn = 9, slope = 0, penet = 0, eyeRot = 0;
    V3 pe, pv;
    V3 ph[2], phv[2];
    V3 pf[2][2];
    bool fp[2] = {0, 0};
    int n = 0;
    V3 pb[NBONES], pbv[NBONES];
    double boneV = 0;
    int bv = -1;
    Q pq;
    V3 lpen;
    double tb = 0;
};
static V3 bheadW(int b) {
    return apply(G.B.S[b], bh(b));
}
static void mon(Mon& m) {
    Body& B = G.B;
    const float dt = DT;
    for (int i = 0; i < 2; i++) {
        Foot& f = B.f[i];  // material point on the sole that should not move: ball while the heel is up, heel
                           // while the toes are up, both when flat
        int F = i ? B_foot_r : B_foot_l;
        V3 sole = bh(F);
        V3 ball = apply(B.S[F], v3(sole.x, 0, sole.z - BL)), heel = apply(B.S[F], v3(sole.x, 0, sole.z + HB));
        V3 q[2] = {ball, heel};
        if (!f.sw && m.fp[i]) {
            for (int k = 0; k < 2; k++) {
                if (k == 0 && f.phi < 0)
                    continue;
                if (k == 1 && f.phi > 0)
                    continue;
                V3 d = q[k] - m.pf[i][k];
                if (m.pf[i][k].y > -90) {
                    double e = len(d);
                    if (e > m.drift)
                        m.drift = e;
                } else
                    m.pf[i][k] = q[k];
            }
            for (int k = 0; k < 2; k++)
                if ((k == 0 && f.phi < 0) || (k == 1 && f.phi > 0))
                    m.pf[i][k].y = -100;
        } else {
            m.pf[i][0] = v3(0, -100, 0);
            m.pf[i][1] = v3(0, -100, 0);
        }
        m.fp[i] = !f.sw;
        if (!f.sw) {
            if (f.phi >= 0)
                if (m.pf[i][0].y < -90)
                    m.pf[i][0] = ball;
            if (f.phi <= 0)
                if (m.pf[i][1].y < -90)
                    m.pf[i][1] = heel;
        }
        V3 k = bheadW(i ? B_calf_r : B_calf_l), h = bheadW(i ? B_thigh_r : B_thigh_l), a = bheadW(F);
        double L = B.legL;
        if (!f.sw)
            m.stretchLeg = maxf(m.stretchLeg, fabs(len(f.ank - a)));
        m.stretchLeg = maxf(m.stretchLeg, fabs(len(k - h) + len(a - k) - L));
        if (f.sw) {
            V3 hh = h;
            m.stretchLeg = maxf(m.stretchLeg, len(B.swingAnkle(i, hh) - a));
        }
        m.kneeMin = minf(m.kneeMin, B.kneeFlex[i]);
        m.kneeMax = maxf(m.kneeMax, B.kneeFlex[i]);
        V3 w = bheadW(i ? B_hand_r : B_hand_l);
        m.stretchArm = maxf(m.stretchArm, len(w - B.h[i].w));
        m.elbMax = maxf(m.elbMax, B.elbowFlex[i]);
        m.twist = maxf(m.twist, fabsf(B.twist[i]));
        m.wrist = maxf(m.wrist, B.wristBend[i]);
        V3 e = bheadW(i ? B_lowerarm_r : B_lowerarm_l);
        V3 s0 = bheadW(B_spine_01), s1 = bheadW(B_neck_01);
        m.elbowIn = minf(m.elbowIn, len(e - closestSeg(s0, s1, e)));
    }
    if (m.n > 0) {
        V3 v = (B.eye - m.pe) * (1 / dt);
        m.eyeStep = maxf(m.eyeStep, len(B.eye - m.pe));
        m.eyeRot = maxf(m.eyeRot, len(qlog(B.eyeQ * conj(m.pq))));
        for (int s = 0; s < 2; s++) {
            V3 hv = (B.h[s].w - m.ph[s]) * (1 / dt);
            m.handStep = maxf(m.handStep, len(B.h[s].w - m.ph[s]));
            if (m.n > 1)
                m.handV = maxf(m.handV, len(hv - m.phv[s]));
            m.phv[s] = hv;
        }
        if (m.n > 1)
            m.eyeV = maxf(m.eyeV, len(v - m.pv));
        m.pv = v;
        for (int b = 0; b < NBONES; b++) {
            V3 p = bheadW(b);
            V3 vv = (p - m.pb[b]) * (1 / dt);
            m.boneStep = maxf(m.boneStep, len(p - m.pb[b]));
            if (m.n > 1) {
                double dv = len(vv - m.pbv[b]);
                if (dv > m.boneV) {
                    m.boneV = dv;
                    m.bv = b;
                    m.tb = G.time;
                }
            }
            m.pbv[b] = vv;
        }
    }
    for (int b = 0; b < NBONES; b++)
        m.pb[b] = bheadW(b);
    m.pe = B.eye;
    m.pq = B.eyeQ;
    for (int s = 0; s < 2; s++)
        m.ph[s] = B.h[s].w;
    m.n++;
}
static void look(float x, float y, float z) {
    V3 d = v3(x, y, z) - G.B.eye;
    float a = atan2f(-d.x, -d.z);
    gyT = G.B.gy + wrapPi(a - G.B.gy);
    gpT = atan2f(d.y, sqrtf(d.x * d.x + d.z * d.z));
}
static void tick(Mon* m = nullptr) {
    sim_input(gb, clampf(gyT - G.B.gy, -.025f, .025f), clampf(gpT - G.B.gp, -.02f, .02f));
    sim_advance(1.0 / 120);
    if (m)
        mon(*m);
}
static void run(float T, Mon* m = nullptr, std::function<void()> f = nullptr) {
    int n = (int)(T * 120 + .5f);
    for (int i = 0; i < n; i++) {
        tick(m);
        if (f)
            f();
    }
}
static void press(uint32_t b, float T, Mon* m = nullptr) {
    gb = b;
    run(T, m);
    gb = 0;
}
// test fixture only: places an upright, resting body somewhere so that a scenario can start there
static float doorAt = 0;
static void placeAt(float x, float z, float yaw) {
    sim_init(7);
    G.door.s = doorAt;
    gb = 0;
    gyT = 0;
    gpT = -.05f;
    Body& B = G.B;
    B.mode = M_STAND;
    B.phase = 13;
    B.alpha.set(1);
    B.lean.set(0);
    B.ptilt.set(0);
    B.py = .972f;
    B.pyv = 0;
    B.yref.set(.972f);
    B.psi = yaw;
    B.psiv = 0;
    B.gy = yaw;
    B.cy.set(yaw);
    gyT = yaw;
    V3 F = B.F(), R = B.Rt();
    B.com = v3(x, 0, z);
    B.cv = V3();
    B.pel = B.com;
    B.pel.y = .972f;
    for (int i = 0; i < 2; i++) {
        Foot& k = B.f[i];
        k = Foot();
        k.A = B.com + R * (i ? .105f : -.105f) - F * .045f;
        k.yaw = yaw - (i ? .1f : -.1f);
        Body::ground(k);
        k.ank = Body::ankleOf(k);
        k.R = Body::footR0(k);
    }
    B.swi = -1;
    for (int k = 0; k < 240; k++) {
        for (int s = 0; s < 2; s++)
            B.h[s].off = B.h[s].roff = B.h[s].poff = Chan();
        tick();
    }
}
static bool walkTo(float x, float z, float T, Mon* m = nullptr, uint32_t extra = 0, float r = .12f) {
    for (int i = 0; i < T * 120; i++) {
        V3 d = v3(x, 0, z) - G.B.com;
        d.y = 0;
        if (len(d) < r) {
            gb = 0;
            return true;
        }
        float a = atan2f(-d.x, -d.z);
        gyT = G.B.gy + wrapPi(a - G.B.gy);
        gb = fabsf(wrapPi(a - G.B.gy)) < .6f ? B_FWD | extra : 0;
        tick(m);
    }
    gb = 0;
    return false;
}

static void t1() {
    sim_init(1);
    gyT = 0;
    gpT = -.05f;
    run(1);
    Mon m;
    int ok = 0;
    double standT = 0;
    float eMin = 9, eMax = 0;
    for (int c = 0; c < 5; c++) {
        press(B_SIT, .05f, &m);
        float t0 = G.time;
        while (G.B.mode != M_STAND && G.time - t0 < 8)
            tick(&m);
        standT = maxf(standT, G.time - t0);
        bool s = G.B.mode == M_STAND;
        run(1.2f, &m);
        eMax = maxf(eMax, G.B.eye.y);
        press(B_SIT, .05f, &m);
        t0 = G.time;
        while (G.B.mode != M_SEAT && G.time - t0 < 10)
            tick(&m);
        bool d = G.B.mode == M_SEAT;
        run(1.5f, &m);
        eMin = minf(eMin, G.B.eye.y);
        ok += s && d;
    }
    rec("1", "sit/stand cycles completed of 5", ok, "", 1, 5);
    rec("1", "planted sole drift, sit/stand", m.drift * 1000, "mm", -1, 10);
    rec("1", "ankle target vs posed ankle (leg stretch)", m.stretchLeg * 1000, "mm", -1, 1);
    rec("1", "longest rise time", standT, "s", 0);
    rec("1", "standing eye height", eMax, "m", 0);
    rec("1", "seated eye height", eMin, "m", 0);
    rec("1", "knee flexion max", m.kneeMax / DEG, "deg", -1, 150);
    rec("1", "elbow distance from spine axis, min", m.elbowIn * 100, "cm", 1, 15);
    // interrupted stands
    int good = 0;
    Mon mi;
    for (int k = 0; k < 8; k++) {
        press(B_SIT, .05f, &mi);
        run(.3f + .3f * k, &mi);
        press(B_SIT, .05f, &mi);
        run(6, &mi);
        if (G.B.mode == M_SEAT || G.B.mode == M_STAND)
            good++;
        if (G.B.mode == M_STAND) {
            press(B_SIT, .05f, &mi);
            run(6, &mi);
        }
    }
    rec("1", "interrupted stands that resolve (of 8)", good, "", 1, 8);
    rec("1", "planted sole drift, interrupted", mi.drift * 1000, "mm", -1, 10);
    // walking
    placeAt(-3.5f, 5.5f, 0);
    Mon w;
    float ymin = 9, ymax = 0;
    int st = 0;
    walkTo(-3.4f, 1.0f, 8, &w);
    walkTo(4.5f, 1.5f, 14, &w);
    rec("1", "planted sole drift, walking 12 m", w.drift * 1000, "mm", -1, 10);
    rec("1", "leg stretch, walking", w.stretchLeg * 1000, "mm", -1, 1);
    placeAt(-4.8f, 2.0f, -PI / 2);
    gb = B_FWD;
    float dip = 9;
    run(2.0f, nullptr, [&] { dip = minf(dip, G.B.eye.y); });
    rec("1", "lowest eye height while starting to walk", dip, "m", 1, 1.56);
    float x0 = G.B.com.x;
    run(1.5f, nullptr, [&] {
        ymin = minf(ymin, G.B.eye.y);
        ymax = maxf(ymax, G.B.eye.y);
        st += 0;
    });
    rec("1", "steady walking speed", (G.B.com.x - x0) / 1.5f, "m/s", 0);
    rec("1", "eye vertical excursion, walking (peak to peak)", (ymax - ymin) * 1000, "mm", 0);
    (void)st;
    gb = 0;
    placeAt(-4.8f, 2.0f, -PI / 2);
    gb = B_FWD | B_FAST;
    dip = 9;
    run(2.0f, nullptr, [&] { dip = minf(dip, G.B.eye.y); });
    rec("1", "lowest eye height while starting to walk fast", dip, "m", 1, 1.52);
    x0 = G.B.com.x;
    Mon fw;
    run(1.5f, &fw);
    rec("1", "steady fast speed", (G.B.com.x - x0) / 1.5f, "m/s", 0);
    rec("1", "planted sole drift, fast walk", fw.drift * 1000, "mm", -1, 10);
    gb = 0;
}
static void t2() {
    const float st[][3] = {
        {-2.6f, .55f, .2f}, {-3.4f, .5f, -.3f}, {-3.1f, .9f, 0}, {-2.2f, .6f, .9f}, {-3.0f, .42f, 0}};
    double drift = 0, pre = 0, str = 0, contact = 0, armStr = 0, fmax = 0, reach = 0, wr = 0, tw = 0;
    int got = 0;
    for (auto& s : st) {
        placeAt(s[0], s[1], s[2]);
        float d0 = G.door.s;
        Mon m;
        bool g = false;
        gb = B_INTERACT;
        for (int i = 0; i < 120 * 5; i++) {
            if (!g)
                look(HANDLE_X0 + G.door.s, HANDLE_Y, HANDLE_Z);
            tick(&m);
            if (!G.door.grip && !g)
                pre = maxf(pre, fabsf(G.door.s - d0));
            if (G.door.grip) {
                if (!g) {
                    contact = maxf(contact, G.time);
                }
                g = true;
                fmax = maxf(fmax, fabsf(G.door.handF));
                reach = maxf(reach, G.B.h[1].reach / L_ARM);
                // physical grip point on the posed right hand against the bar
                V3 f, n;
                Body::handBind(1, f, n);
                V3 p = apply(G.B.S[B_hand_r], bh(B_hand_r) + f * .098f + n * .024f);
                V3 e = p - handleP(G.door.s);
                e.y = 0;
                drift = maxf(drift, len(e));
            }
        }
        got += g;
        armStr = maxf(armStr, m.stretchArm);
        wr = maxf(wr, m.wrist);
        tw = maxf(tw, m.twist);
        str = maxf(str, m.drift);
        printf("     from (%.1f,%.1f): grabbed %d, opened to %.2f m, still held %d\n", s[0], s[1], g,
               G.door.s, G.door.grip);
    }
    rec("2", "grabs that reached the handle (of 5)", got, "", 1, 5);
    rec("2", "panel motion before contact", pre * 1000, "mm", -1, .001);
    rec("2", "grip drift, hand vs bar", drift * 1000, "mm", -1, 5);
    rec("2", "arm stretch (wrist target vs posed wrist)", armStr * 1000, "mm", -1, 1);
    rec("2", "peak hand force", fmax, "N", -1, G.P.handFmax + .01);
    rec("2", "largest arm extension while gripping", reach * 100, "%", -1, 100);
    rec("2", "planted sole drift while pulling", str * 1000, "mm", -1, 10);
    rec("2", "forearm twist max", tw / DEG, "deg", -1, 95);
    rec("2", "wrist bend max", wr / DEG, "deg", -1, 75);
}
static void t3() {
    placeAt(-3.1f, .5f, 0);
    look(HANDLE_X0, HANDLE_Y, HANDLE_Z);
    gb = B_INTERACT;
    float t = 0;
    while (G.door.s < 1.2f && t < 8) {
        tick();
        t += DT;
    }
    float v0 = G.door.v, s0 = G.door.s;
    gb = 0;
    run(.02f);
    run(6);
    float coast = G.door.s - s0;
    rec("3", "velocity at release", v0, "m/s");
    rec("3", "coasting distance after release", coast, "m", 1, .05);
    rec("3", "travel where it came to rest", G.door.s, "m");
    double a = G.P.doorRoll / G.P.doorMass, b = G.P.doorVisc / G.P.doorMass;
    double pred = v0 / b - a / (b * b) * log(1 + b * v0 / a);
    rec("3", "coasting distance, analytic", pred, "m");
    rec("3", "coasting error vs analytic", fabs(pred - coast) * 1000, "mm", -1, 10);
    float s1 = G.door.s;
    look(HANDLE_X0 + s1, HANDLE_Y, HANDLE_Z);
    run(1);
    walkTo(HANDLE_X0 + s1 - .2f, .5f, 4);
    gyT = 0;
    look(HANDLE_X0 + s1, HANDLE_Y, HANDLE_Z);
    run(.8f);
    gb = B_INTERACT;
    t = 0;
    while (G.door.s > s1 * .5f && t < 8) {
        tick();
        t += DT;
    }
    float sr = G.door.s, vr = G.door.v;
    rec("3", "second grab reverses: velocity at half way", vr, "m/s", -1, -.05);
    gb = B_INTERACT | B_RIGHT;
    run(1.6f);
    rec("3", "reversed again without letting go: velocity", G.door.v, "m/s", 1, .05);
    gb = 0;
    (void)sr;
    // end stop
    for (int k = 0; k < 2; k++) {
        sim_init(3);
        G.door.stuck = false;
        G.door.s = k ? 2.5f : .35f;
        G.door.v = k ? 1.0f : -1.0f;
        float mx = 0, vin = 0, vout = 0;
        for (int i = 0; i < 600; i++) {
            float pv = G.door.v;
            run(DT);
            mx = maxf(mx, k ? G.door.s - DOOR_SMAX : -G.door.s);
            if ((k ? G.door.v : -G.door.v) > 0)
                vin = fabsf(pv);
            if ((k ? -G.door.v : G.door.v) > vout)
                vout = fabsf(G.door.v);
            if (vin && (k ? G.door.s < DOOR_SMAX : G.door.s > 0) && vout > 0) {
            }
        }
        rec("3", k ? "open stop: compression from 1 m/s" : "closed stop: compression from 1 m/s", mx * 1000,
            "mm", -1, 60);
        float vi = sqrtf(maxf(0, 1 - 2 * (G.P.doorVisc + G.P.doorRoll) / G.P.doorMass * .35f));
        rec("3", k ? "open stop: rebound / impact speed" : "closed stop: rebound / impact speed", vout / vi,
            "", -1, .6);
    }
}
static float doorPen() {
    float pen = 0;
    Box b = doorBox(G.door.s);
    for (int k = -1; k <= 1; k++) {
        V3 p = G.B.com + G.B.Rt() * (.105f * k), q = p, n;
        if (pushDisc(q, .14f, b, &n))
            pen = maxf(pen, len(q - p));
        q = p;
        if (pushDisc(q, .14f, BOXES[6], &n))
            pen = maxf(pen, len(q - p));
        if (pushDisc(q = p, .14f, BOXES[0], &n))
            pen = maxf(pen, len(q - p));
    }
    return pen;
}
static void t4() {
    struct C {
        float s;
        float x, z, yaw;
        uint32_t b;
        const char* n;
    };
    float mid = -3.0f;
    int wrong = 0, ntot = 0;
    double pen = 0, footIn = 0;
    const float ss[] = {0, .30f, .44f, .62f, 1.2f, 2.85f};
    for (float s : ss)
        for (int a = 0; a < 5; a++) {
            float cx = -3.0f + maxf(s - .05f, .2f) * .5f;
            if (s > 2)
                cx = -2.2f;
            float yaw[] = {0, .45f, -.45f, PI, PI / 2};
            uint32_t b[] = {B_FWD, B_FWD, B_FWD, B_BACK, B_RIGHT};
            float an = a == 1 ? .45f : (a == 2 ? -.45f : 0);
            float z0 = .85f;
            doorAt = s;
            placeAt(cx + sinf(an) * (z0 + .12f), z0, yaw[a]);
            doorAt = 0;
            G.door.v = 0;
            gb = b[a];
            float zmin = 9;
            double p = 0;
            for (int i = 0; i < 120 * 4 && G.B.com.z > -1.6f; i++) {
                float t = yaw[a];
                if (a == 1 || a == 2) {
                }
                gyT = t;
                tick();
                p = maxf(p, doorPen());
                zmin = minf(zmin, G.B.com.z);
                for (int f = 0; f < 2; f++)
                    if (!G.B.f[f].sw) {
                        V3 q = G.B.f[f].A;
                        Box d = doorBox(G.door.s);
                        if (q.z > d.lo.z && q.z < d.hi.z && q.x > d.lo.x && q.x < d.hi.x)
                            footIn = maxf(footIn, minf(q.z - d.lo.z, d.hi.z - q.z));
                    }
            }
            gb = 0;
            bool through = zmin < -.6f;
            float clear = s - .05f;
            bool sideways = a == 4;
            float need = sideways ? .28f : .49f;
            bool expect = clear > need;
            if (a == 1 || a == 2) {
                if (clear < need)
                    expect = false;
                else if (clear < 1.0f)
                    expect = through;
            }
            if (sideways && clear > .28f && clear < .45f)
                expect = through;
            ntot++;
            if (through != expect) {
                wrong++;
                printf("     mismatch: gap %.2f approach %d through=%d\n", clear, a, through);
            }
            pen = maxf(pen, p);
        }
    rec("4", "approaches tried", ntot, "");
    rec("4", "outcomes inconsistent with clearance", wrong, "", -1, 0);
    rec("4", "deepest body/panel/wall overlap", pen * 1000, "mm", -1, 15);
    rec("4", "planted foot inside the panel plane", footIn * 1000, "mm", -1, 0);
    // door closing on someone standing in the opening
    doorAt = 1.2f;
    placeAt(-2.55f, -.08f, 0);
    doorAt = 0;
    run(1);
    G.door.stuck = false;
    G.door.v = -.6f;
    double p = 0;
    for (int i = 0; i < 360; i++) {
        tick();
        p = maxf(p, doorPen());
    }
    printf("     body at (%.2f,%.2f), panel edge %.2f\n", G.B.com.x, G.B.com.z, G.door.s - 3.05f);
    rec("4", "closing panel stopped by the body: overlap", p * 1000, "mm", -1, 30);
    rec("4", "closing panel stopped by the body: final speed", fabs(G.door.v), "m/s", -1, .02);
    (void)mid;
}
static bool takeMug() {
    placeAt(-.95f, 3.52f, .0f);
    look(-.62f, .4f, 3.12f);
    run(1.3f);
    look(-.62f, .4f, 3.12f);
    run(.4f);
    gb = B_INTERACT;
    run(.1f);
    gb = 0;
    for (int i = 0; i < 120 * 7 && !G.mug.held; i++)
        tick();
    return G.mug.held;
}
static void t5() {
    Mon m;
    bool got = takeMug();
    rec("5", "mug taken from the table", got, "", 1, 1);
    run(1.5f, &m);
    if (got) {
        placeAt(3.0f, 2.0f, -PI / 2);
        G.mug.held = true;
        G.mug.asleep = false;
        G.hand = 1;
        G.act = 3;
        G.sub = 1;
        run(1.5f);
        gb = B_FWD;
        run(1.2f);
        gb = B_FWD | B_INTERACT;
        tick();
        if (G.mug.held)
            tick();
        gb = 0;
        V3 p0 = G.mug.x, v0 = G.mug.v;
        double t0 = G.time, err = 0, ey0 = G.mug.energy(G.P.mugMass, 9.81f), rise = 0, first = 0, last = ey0;
        bool rel = !G.mug.held, cont = false;
        float penMax = 0;
        for (int i = 0; i < 120 * 6; i++) {
            tick();
            double t = G.time - t0;
            if (G.mug.nc || G.mug.impact > 0) {
                if (!cont) {
                    cont = true;
                    first = t;
                }
            }
            if (!cont) {
                V3 p = p0 + v0 * (float)t + v3(0, -.5f * 9.81f * (float)(t * t), 0);
                err = maxf(err, len(p - G.mug.x));
            }
            double e = G.mug.energy(G.P.mugMass, 9.81f);
            rise = maxf(rise, e - last);
            last = e;
            for (int c = 0; c < G.mug.nc; c++)
                penMax = maxf(penMax, G.mug.c[c].pen);
        }
        rec("5", "released", rel, "", 1, 1);
        rec("5", "horizontal speed at release", len(v3(v0.x, 0, v0.z)), "m/s", 1, .3);
        rec("5", "free-flight time before contact", first, "s");
        rec("5", "deviation from analytic ballistics", err * 1000, "mm", -1, 1);
        rec("5", "largest per-step energy rise / initial energy", 100 * rise / ey0, "%", -1, .1);
        rec("5", "deepest contact penetration", penMax * 1000, "mm", -1, 3);
        rec("5", "at rest after 6 s", G.mug.asleep, "", 1, 1);
        printf("     rests at (%.3f,%.3f,%.3f)\n", G.mug.x.x, G.mug.x.y, G.mug.x.z);
    }
    // stability and tunnelling drops
    sim_init(5);
    G.mug.asleep = false;
    V3 a = G.mug.base();
    run(5);
    rec("5", "creep of the mug resting on the table over 5 s", len(G.mug.base() - a) * 1000, "mm", -1, .5);
    int bad = 0;
    double worst = 0;
    Rng r;
    r.s = 99;
    for (int k = 0; k < 60; k++) {
        sim_init(5);
        G.mug.asleep = false;
        G.mug.setBase(v3(-1.0f + r.n() * .5f, 1.2f + r.f(), 2.95f + r.n() * .4f),
                      nrm(q4(r.n(), r.n(), r.n(), r.n())));
        G.mug.v = v3(r.n() * 3, -9 * r.f(), r.n() * 3);
        double last = G.mug.energy(G.P.mugMass, 9.81f), e0 = last, rr = 0;
        for (int i = 0; i < 720; i++) {
            tick();
            double e = G.mug.energy(G.P.mugMass, 9.81f);
            rr = maxf(rr, e - last);
            last = e;
        }
        worst = maxf(worst, rr / e0 * 100);
        V3 x = G.mug.x;
        if (x.y < .02f || x.y > 1.0f || !isfinite(x.x))
            bad++;
    }
    rec("5", "random throws (60) that tunnel or explode", bad, "", -1, 0);
    rec("5", "worst per-step energy rise over 60 throws", worst, "%", -1, .5);
    // place
    if (takeMug()) {
        run(1.6f);
        gb = B_INTERACT;
        run(.1f);
        gb = 0;
        run(5);
        rec("5", "placed back: height above the table top", (G.mug.base().y - .36f) * 1000, "mm", -1, 3);
        V3 u = rot(G.mug.q, v3(0, 1, 0));
        rec("5", "placed back: tilt", acosf(clampf(u.y, -1, 1)) / DEG, "deg", -1, 2);
    } else
        rec("5", "placed back", 0, "", 1, 1);
}
static float openTime(float mass) {
    placeAt(-3.1f, .5f, 0);
    sim_param(P_DOOR_MASS, mass);
    look(HANDLE_X0, HANDLE_Y, HANDLE_Z);
    gb = B_INTERACT;
    float t0 = 0;
    for (int i = 0; i < 1200; i++) {
        tick();
        if (G.door.grip && !t0)
            t0 = G.time;
        if (t0 && G.door.s > .5f)
            break;
    }
    gb = 0;
    return G.time - t0;
}
static void t6() {
    float a = openTime(95), b = openTime(285);
    rec("6", "time from grab to 0.5 m, 95 kg", a, "s");
    {
        Params q;
        rec("6", "time from grab to 0.5 m, real panel", openTime(q.doorMass), "s");
    }
    rec("6", "time from grab to 0.5 m, 285 kg", b, "s", 1, a + .05);
    double dec[2];
    for (int k = 0; k < 2; k++) {
        sim_init(4);
        sim_param(P_WIND_MEAN, 0);
        sim_param(P_BRANCH_DAMPING, k ? 3 : 1);
        run(8);
        G.br[4].d = v3(0, .1f, 0);
        G.br[4].v = V3();
        float mx = 0;
        int n = 0;
        for (int i = 0; i < 480; i++) {
            tick();
            if (i > 240)
                mx = maxf(mx, len(G.br[4].d));
        }
        dec[k] = mx;
        (void)n;
    }
    rec("6", "branch amplitude 2 s after a 10 cm pull, damping x1", dec[0] * 1000, "mm");
    rec("6", "same, damping x3", dec[1] * 1000, "mm", -1, dec[0] * 1000 * .5);
}
static void t7() {
    placeAt(-1.93f, -3.42f, .35f);
    V3 r0 = G.br[0].d;
    float base0 = 0, base2 = 0;
    run(1);
    for (int i = 0; i < 240; i++) {
        tick();
        base0 = maxf(base0, len(G.br[0].v));
        base2 = maxf(base2, len(G.br[4].v));
    }
    look(-2.2f, 1.45f, -4.1f);
    run(.5f);
    gb = B_INTERACT;
    bool c = false;
    float ct = 0;
    double dist = 9;
    float t0 = G.time;
    for (int i = 0; i < 120 * 4; i++) {
        look(-2.2f, 1.45f, -4.1f);
        tick();
        if (G.act == 4 && G.sub == 1) {
            if (!c)
                ct = G.time - t0;
            c = true;
            dist = minf(dist, len(fingerPad(1) - G.br[0].tip(0)));
        }
    }
    int which = G.branch;
    float hold = len(G.br[which].d);
    gb = 0;
    float pk = 0, n4 = 0;
    for (int i = 0; i < 240; i++) {
        tick();
        pk = maxf(pk, len(G.br[which].v));
        n4 = maxf(n4, len(G.br[4].v));
    }
    rec("7", "branch reached and touched", c, "", 1, 1);
    rec("7", "touched branch index", which, "");
    rec("7", "time to contact", ct, "s");
    rec("7", "finger to leaf distance in contact", dist * 1000, "mm", -1, 15);
    rec("7", "displacement while held", hold * 1000, "mm", 1, 5);
    rec("7", "touched branch peak speed after release", pk, "m/s");
    rec("7", "untouched neighbour peak speed, same window", n4, "m/s", -1, pk * .6);
    {
        sim_init(7);
        sim_cinematic(1);
        float top = 0, sp = 0, mv = 0, end = 0;
        V3 p0;
        for (int i = 0; i < 120 * 51; i++) {
            step();
            if (G.time < 47.5) {
                p0 = G.B.S[B_hand_r].p;
                continue;
            }
            V3 h = apply(G.B.S[B_hand_r], bh(B_hand_r));
            static V3 q;
            if (G.time > 47.6) {
                sp = maxf(sp, len(h - q) * 120);
                top = maxf(top, h.y);
                mv = maxf(mv, len(G.br[0].d));
            }
            q = h;
            end = h.y;
        }
        rec("7", "reaching for the twig: hand rises above where it settles", (top - end) * 1000, "mm", -1,
            150);
        rec("7", "reaching for the twig: peak hand speed", sp, "m/s", -1, 1.8);
        rec("7", "reaching for the twig: peak twig displacement", mv * 1000, "mm", -1, 150);
        (void)p0;
    }
    (void)r0;
    (void)base0;
    (void)base2;
}
static void t8() {
    struct K {
        const char* n;
        float t;
    };
    const K ks[] = {
        {"standing up", 17.6f},         {"walking to the door", 22.6f},  {"reaching for the handle", 27.9f},
        {"door in hand", 29.0f},        {"crossing the doorway", 35.8f}, {"touching the branch", 49.5f},
        {"looking at the watch", 12.0f}};
    Mon ref;
    sim_init(7);
    sim_cinematic(1);
    for (int i = 0; i < 7200; i++) {
        sim_advance(1.0 / 120);
        mon(ref);
    }
    rec("8", "cinematic undisturbed: largest eye step", ref.eyeStep * 1000, "mm");
    rec("8", "cinematic undisturbed: largest eye velocity change per step", ref.eyeV, "m/s");
    rec("8", "cinematic undisturbed: largest bone velocity change per step", ref.boneV, "m/s");
    printf("     at bone %s t=%.2f\n", BONE_NAME[ref.bv], ref.tb);
    rec("8", "cinematic: planted sole drift", ref.drift * 1000, "mm", -1, 10);
    rec("8", "cinematic: end position x", G.B.com.x, "m");
    rec("8", "cinematic: end position z", G.B.com.z, "m");
    rec("8", "cinematic: door travel", G.door.s, "m");
    for (const K& k : ks) {
        sim_init(7);
        sim_cinematic(1);
        while (G.time < k.t)
            sim_advance(1.0 / 120);
        Mon m;
        mon(m);
        bool was = G.cine.on;
        for (int i = 0; i < 180; i++) {
            sim_input(i < 90 ? B_FWD : 0, i < 30 ? .01f : 0, 0);
            sim_advance(1.0 / 120);
            mon(m);
        }
        char b[120];
        sprintf(b, "%s: eye step", k.n);
        rec("8", b, m.eyeStep * 1000, "mm", -1, 25);
        sprintf(b, "%s: eye velocity jump", k.n);
        rec("8", b, m.eyeV, "m/s", -1, .15);
        sprintf(b, "%s: hand velocity jump", k.n);
        rec("8", b, m.handV, "m/s", -1, .6);
        (void)was;
    }
}
static void t9() {
    std::vector<std::vector<V3>> tr;
    std::vector<std::vector<float>> dr;
    const int fps[] = {30, 60, 120};
    for (int f : fps) {
        sim_init(11);
        std::vector<V3> p;
        std::vector<float> d;
        uint32_t prevB = 0;
        for (int i = 0; i < 30 * f; i++) {  // the same input signal in time, held over each 1/30 s
            int t30 = i * 30 / f;
            float t = t30 / 30.f;
            uint32_t b = 0;
            float y = 0;
            if (t > .5f && t < .6f)
                b = B_SIT;
            if (t > 4 && t < 5)
                y = .9f * 30 / f / 30;
            if (t > 5 && t < 9)
                b = B_FWD;
            if (t > 9 && t < 9.6f)
                y = -1.4f / .6f / f;
            if (t > 9.6f && t < 13)
                b = B_FWD;
            if (t > 14 && t < 20)
                b = B_INTERACT;
            if (t > 22 && t < 26)
                b = B_FWD | B_FAST;
            (void)prevB;
            sim_input(b, y, 0);
            sim_advance(1.0 / f);
            if ((i + 1) % (f / 30) == 0) {
                p.push_back(G.B.eye);
                d.push_back(G.door.s);
            }
        }
        tr.push_back(p);
        dr.push_back(d);
    }
    for (int k = 0; k < 2; k++) {
        double e = 0, d = 0;
        for (size_t i = 0; i < tr[2].size(); i++) {
            e = maxf(e, len(tr[k][i] - tr[2][i]));
            d = maxf(d, fabsf(dr[k][i] - dr[2][i]));
        }
        char b[90];
        sprintf(b, "eye divergence over 30 s, %d vs 120 fps", fps[k]);
        rec("9", b, e * 1000, "mm", -1, 5);
        sprintf(b, "door divergence, %d vs 120 fps", fps[k]);
        rec("9", b, d * 1000, "mm", -1, 5);
    }
    // determinism and snapshot
    std::vector<uint8_t> s(sim_snapshot(nullptr, 0));
    sim_init(7);
    sim_cinematic(1);
    for (int i = 0; i < 3000; i++)
        sim_advance(1.0 / 120);
    sim_snapshot(s.data(), s.size());
    for (int i = 0; i < 1200; i++)
        sim_advance(1.0 / 120);
    V3 e1 = G.B.eye;
    std::vector<uint8_t> a(s.size());
    sim_snapshot(a.data(), a.size());
    sim_restore(s.data(), s.size());
    for (int i = 0; i < 1200; i++)
        sim_advance(1.0 / 120);
    std::vector<uint8_t> b(s.size());
    sim_snapshot(b.data(), b.size());
    int diff = 0;
    for (size_t i = 0; i < a.size(); i++)
        diff += a[i] != b[i];
    rec("9", "snapshot, replay 10 s: differing state bytes", diff, "", -1, 0);
    rec("9", "snapshot size", s.size() / 1024.0, "KiB");
    (void)e1;
}
// ------------------------------------------------------------------ 10-16: limits taken from human movement
// and from the real objects, not from what the code reaches
struct Smp {
    V3 eye, com, tc, an[2], h[2];
    bool sw[2];
    float knee[2], sole[2];
};
static std::vector<Smp> S_;
static void smp() {
    Body& B = G.B;
    Smp a;
    a.eye = B.eye;
    a.com = B.com;
    a.tc = B.trueCom;
    for (int i = 0; i < 2; i++) {
        int F = i ? B_foot_r : B_foot_l, Ba = i ? B_ball_r : B_ball_l;
        a.an[i] = bheadW(F);
        a.h[i] = bheadW(i ? B_hand_r : B_hand_l);
        a.sw[i] = B.f[i].sw;
        a.knee[i] = B.kneeFlex[i] / DEG;
        float x = bh(F).x, m = 9;
        V3 p[3] = {apply(B.S[F], v3(x, 0, bh(F).z + HB)), apply(B.S[F], v3(x, 0, bh(F).z - BL)),
                   apply(B.S[Ba], v3(x, 0, bh(Ba).z - .07f))};
        for (auto& q : p)
            m = minf(m, q.y - terrainHeight(q.x, q.z));
        a.sole[i] = m;
    }
    S_.push_back(a);
}
static void runS(float T, std::function<void()> f = nullptr) {
    run(T, nullptr, [&] {
        smp();
        if (f)
            f();
    });
}
template <class F>
static double accel(F f, size_t i0 = 0) {
    double a = 0;
    for (size_t i = i0 + 2; i < S_.size(); i++)
        a = maxf(a, len(f(S_[i]) - f(S_[i - 1]) * 2 + f(S_[i - 2])) * 14400);
    return a;
}
static double eyeAcc(size_t i0 = 0) {
    return accel([](const Smp& s) { return s.eye; }, i0);
}
static double handAcc(int k, size_t i0 = 0) {
    return accel([k](const Smp& s) { return s.h[k]; }, i0);
}
static float eyeClear() {
    V3 e = G.B.eye;
    float m = 9;
    for (int k = 0; k <= NBOX; k++) {
        Box b = k < NBOX ? BOXES[k] : doorBox(G.door.s);
        if (b.hi.y < e.y - .05f || b.lo.y > e.y + .05f)
            continue;
        float dx = maxf(maxf(b.lo.x - e.x, e.x - b.hi.x), 0), dz = maxf(maxf(b.lo.z - e.z, e.z - b.hi.z), 0),
              d = sqrtf(dx * dx + dz * dz);
        if (d <= 0)
            d = -minf(minf(e.x - b.lo.x, b.hi.x - e.x), minf(e.z - b.lo.z, b.hi.z - e.z));
        m = minf(m, d);
    }
    return m;
}
static void recf(const char* id, const char* a, const char* b, double v, const char* u, int cmp = 0,
                 double lim = 0) {
    char s[160];
    snprintf(s, sizeof s, "%s: %s", a, b);
    rec(id, s, v, u, cmp, lim);
}
// the real skin of hands and trousers, exported from the body mesh (rebuild test/skin.bin when that mesh
// changes)
#pragma pack(push, 1)
struct SV {
    int q;
    float p[3];
    uint8_t j[4];
    float w[4];
    float s[3][3];
};
#pragma pack(pop)
static std::vector<SV> SV_;
static bool loadSkin() {
    if (SV_.size())
        return true;
    FILE* f = fopen("test/skin.bin", "rb");
    if (!f)
        f = fopen("skin.bin", "rb");
    if (!f)
        f = fopen("sim/test/skin.bin", "rb");
    if (!f)
        return false;
    int n = 0;
    if (fread(&n, 4, 1, f) == 1 && n > 0 && n < 100000) {
        SV_.resize(n);
        if (fread(SV_.data(), sizeof(SV), n, f) != (size_t)n)
            SV_.clear();
    }
    fclose(f);
    return SV_.size() > 0;
}
static void skinPose(std::vector<V3>& o) {
    Xf* S = G.B.S;
    auto A = [&](int a, int b) { return len(qlog(conj(S[a].q) * S[b].q)); };
    float w[3] = {clampf(A(B_upperarm_l, B_lowerarm_l) / (62 * DEG), 0, 1),
                  clampf(A(B_upperarm_r, B_lowerarm_r) / (62 * DEG), 0, 1),
                  clampf((A(B_pelvis, B_thigh_l) + A(B_pelvis, B_thigh_r)) / 2 / (84 * DEG), 0, 1)};
    o.resize(SV_.size());
    for (size_t i = 0; i < SV_.size(); i++) {
        SV& m = SV_[i];
        V3 p = v3(m.p), r;
        for (int k = 0; k < 3; k++)
            p += v3(m.s[k]) * w[k];
        for (int k = 0; k < 4; k++)
            if (m.w[k] > 0)
                r += apply(S[m.j[k]], p) * m.w[k];
        o[i] = r;
    }
}
struct Gait {
    double cad, step, speed, kneeMid, drop, eye, foot, grf, sole, stretch;
};
static Gait gait(uint32_t b, float x, float z, float yaw, float T, int fwd) {
    placeAt(x, z, yaw);
    float e0 = G.B.eye.y;
    S_.clear();
    Mon m;
    gb = b;
    run(T, &m, [&] { smp(); });
    gb = 0;
    Gait g{};
    int N = S_.size(), i0 = N - 1 - (int)((T - 1.6f) * 120);
    std::vector<int> td;
    double lo = 9, hi = 0;
    g.grf = 9;
    g.stretch = m.stretchLeg * 1000;
    g.eye = eyeAcc();
    for (int i = 1; i < N; i++)
        for (int k = 0; k < 2; k++) {
            g.foot = maxf(g.foot, len(S_[i].an[k] - S_[i - 1].an[k]) * 120);
            g.sole = maxf(g.sole, -S_[i].sole[k] * 1000);
        }
    for (int i = i0; i < N; i++) {
        lo = minf(lo, S_[i].eye.y);
        hi = maxf(hi, S_[i].eye.y);
        if (i < N - 2)
            g.grf = minf(g.grf, 1 + (S_[i + 2].tc.y - 2 * S_[i].tc.y + S_[i - 2].tc.y) * 3600 / 9.81f);
        for (int k = 0; k < 2; k++) {
            if (S_[i - 1].sw[k] && !S_[i].sw[k])
                td.push_back(i);
            if (!S_[i].sw[k] && S_[i].sw[1 - k]) {
                V3 v = S_[i].com - S_[i - 1].com;
                if (dot(S_[i - 1].com - S_[i - 1].an[k], v) <= 0 && dot(S_[i].com - S_[i].an[k], v) > 0)
                    g.kneeMid = maxf(g.kneeMid, S_[i].knee[k]);
            }
        }
    }
    g.drop = (e0 - (lo + hi) / 2) * 1000;
    if (td.size() > 1) {
        int n = td.size() - 1;
        double per = (td.back() - td[0]) / 120.0 / n;
        g.cad = 60 / per;
        g.step = len(S_[td.back()].com - S_[td[0]].com) / n;
        g.speed = g.step / per;
    }
    (void)fwd;
    return g;
}
static void t10() {
    placeAt(0, 1.4f, 0);
    run(1);
    rec("10", "standing knee flexion", maxf(G.B.kneeFlex[0], G.B.kneeFlex[1]) / DEG, "deg", -1, 5);
    struct K {
        const char* n;
        uint32_t b;
        float x, z, yaw, T;
    };
    const K ks[] = {{"walk", B_FWD, -4.8f, 1.4f, -PI / 2, 4},
                    {"fast walk", B_FWD | B_FAST, -4.8f, 1.5f, -PI / 2, 3.8f},
                    {"backwards", B_BACK, 4.6f, 1.5f, -PI / 2, 4},
                    {"lawn", B_FWD, -1, -3.6f, -PI / 2, 4}};
    for (int i = 0; i < 4; i++) {
        const K& k = ks[i];
        Gait g = gait(k.b, k.x, k.z, k.yaw, k.T, 1);
        bool fast = i == 1;
        recf("10", k.n, "speed", g.speed, "m/s");
        if (i == 0) {
            recf("10", k.n, "cadence, low side", g.cad, "/min", 1, 100);
            recf("10", k.n, "cadence, high side", g.cad, "/min", -1, 125);
        } else
            recf("10", k.n, "cadence", g.cad, "/min", fast ? -1 : 0, 138);
        recf("10", k.n, "step length", g.step, "m", fast ? 1 : 0, .80);
        if (i < 3)
            recf("10", k.n, "knee flexion at midstance", g.kneeMid, "deg", -1, 20);
        if (i < 3)
            recf("10", k.n, "mean eye lowering", g.drop, "mm", -1, fast ? 40 : 30);
        recf("10", k.n, "eye acceleration", g.eye, "m/s2", -1, fast ? 9 : 6);
        recf("10", k.n, "swing foot peak speed", g.foot, "m/s", -1, fast ? 6.5 : 4.5);
        recf("10", k.n, "least vertical ground reaction", g.grf, "BW", 1, fast ? .3 : .5);
        recf("10", k.n, "sole below the ground", g.sole, "mm", -1, 5);
        recf("10", k.n, "leg stretch", g.stretch, "mm", -1, 1);
    }
    for (int k = 0; k < 2; k++) {
        placeAt(-1, k ? -4.2f : -1.8f, 0);
        S_.clear();
        gb = k ? B_BACK : B_FWD;
        runS(3);
        gb = 0;
        recf("10", k ? "step up" : "step down", "eye acceleration", eyeAcc(), "m/s2", -1, 9);
    }
    placeAt(-4.4f, 1.5f, -PI / 2);
    gb = B_FWD;
    run(3);
    gb = 0;
    S_.clear();
    runS(2);
    rec("10", "stopping: eye acceleration", eyeAcc(), "m/s2", -1, 9);
}
static void t11() {
    struct C {
        const char* n;
        float x, z, yaw;
        uint32_t b;
        float door, p;
    };
    const C cs[] = {{"fixed glass", 1.5f, 1.3f, 0, B_FWD, 0, 0},
                    {"fixed glass, fast", 1.5f, 2.3f, 0, B_FWD | B_FAST, 0, 0},
                    {"right wall", 4, 2.5f, -PI / 2, B_FWD, 0, 0},
                    {"right wall, looking down", 4, 2.5f, -PI / 2, B_FWD, 0, -1.2f},
                    {"right wall, fast", 3, 2.5f, -PI / 2, B_FWD | B_FAST, 0, 0},
                    {"right wall, backwards", 4, 2.5f, PI / 2, B_BACK, 0, 0},
                    {"cabinetry", 3, 5.5f, PI, B_FWD, 0, 0},
                    {"sliding panel", -1.6f, 1.3f, 0, B_FWD, 0, 0},
                    {"sliding panel, half open", -.8f, 1.3f, 0, B_FWD, 1.4f, 0},
                    {"panel edge", -2.6f, .8f, -.4f, B_FWD, .75f, 0}};
    double low = 9, ank = -9;
    for (auto& c : cs) {
        doorAt = c.door;
        placeAt(c.x, c.z, c.yaw);
        doorAt = 0;
        if (c.p)
            gpT = c.p;
        S_.clear();
        float m = 9;
        gb = c.b;
        runS(4, [&] {
            m = minf(m, eyeClear());
            low = minf(low, G.B.eye.y + (c.p ? .2f : 0));
            if (c.x >= 3 && c.z < 3)
                for (int k = 0; k < 2; k++)
                    ank = maxf(ank, bheadW(k ? B_foot_r : B_foot_l).x);
        });
        gb = 0;
        recf("11", c.n, "eye to surface", m * 1000, "mm", 1, 50);
        recf("11", c.n, "eye acceleration", eyeAcc(), "m/s2", -1, 15);
    }
    rec("11", "lowest eye against walls", low, "m", 1, 1.56);
    rec("11", "farthest ankle, wall face at 5.5", ank, "m", -1, 5.5);
    {
        placeAt(-3.1f, .5f, 0);
        float m = 9;
        gb = B_INTERACT;
        for (int i = 0; i < 900; i++) {
            if (!G.door.grip)
                look(HANDLE_X0 + G.door.s, HANDLE_Y, HANDLE_Z);
            tick();
            m = minf(m, eyeClear());
        }
        gb = 0;
        rec("11", "working the handle: eye to panel", m * 1000, "mm", 1, 50);
    }
    Rng r;
    r.s = 77;
    double M = 9, A = 0;
    for (int k = 0; k < 12; k++) {
        float xs[] = {-4.6f, 3.5f, 0, -1, 4.5f, -4.3f};
        doorAt = k % 3 == 0 ? 1.4f : 0;
        placeAt(xs[k % 6], k % 6 == 3 ? 5.8f : 1.4f, r.f() * 6);
        doorAt = 0;
        S_.clear();
        for (int q = 0; q < 10; q++) {
            const uint32_t bs[] = {B_FWD, B_BACK, B_LEFT, B_RIGHT, B_FWD | B_FAST, B_FWD | B_RIGHT, 0};
            gyT += r.n() * 1.5f;
            gb = bs[r.u() % 7];
            runS(1, [&] { M = minf(M, eyeClear()); });
        }
        gb = 0;
        A = maxf(A, eyeAcc());
    }
    rec("11", "random walking 120 s: eye to surface", M * 1000, "mm", 1, 50);
    rec("11", "random walking 120 s: eye acceleration", A, "m/s2", -1, 50);
}
static void t12() {
    sim_init(1);
    gyT = 0;
    gpT = -.05f;
    run(1);
    S_.clear();
    smp();
    V3 e0 = G.B.eye;
    double at25 = 0, lean = 0, g = 0;
    float t0 = G.time, T = 0;
    gb = B_SIT;
    for (int i = 0; i < 480; i++) {
        if (i == 6)
            gb = 0;
        tick();
        smp();
        if (i == 29)
            at25 = len(G.B.eye - e0);
        lean = maxf(lean, G.B.lean.x / DEG);
        if (G.B.mode == M_STAND && !T)
            T = G.time - t0;
    }
    for (size_t i = 4; i < S_.size(); i++)
        g = maxf(g, 1 + (S_[i].tc.y - 2 * S_[i - 2].tc.y + S_[i - 4].tc.y) * 3600 / 9.81f);
    rec("12", "rise time, low side", T, "s", 1, 1.6);
    rec("12", "rise time, high side", T, "s", -1, 2.5);
    rec("12", "eye travel 0.25 s after the key", at25 * 1000, "mm", 1, 10);
    rec("12", "trunk lean while rising", lean, "deg", -1, 52);
    rec("12", "peak ground reaction while rising", g, "BW", -1, 1.5);
    rec("12", "eye acceleration while rising", eyeAcc(), "m/s2", -1, 12);
    bool ok = loadSkin();
    rec("12", "skin fixture loaded", ok, "", 1, 1);
    if (!ok)
        return;
    sim_init(1);
    run(2);
    std::vector<V3> o;
    skinPose(o);
    for (int s = 0; s < 2; s++) {
        std::vector<float> d, u;
        for (size_t i = 0; i < o.size(); i++)
            if (SV_[i].q == s) {
                bool top = true, bot = true;
                float y = -9;
                for (size_t k = 0; k < o.size(); k++) {
                    float dx = fabsf(o[k].x - o[i].x), dz = fabsf(o[k].z - o[i].z);
                    if (SV_[k].q == s && dx < .006f && dz < .006f) {
                        if (o[k].y > o[i].y + .004f)
                            top = false;
                        if (o[k].y < o[i].y - .004f)
                            bot = false;
                    }
                    if (SV_[k].q == 7 && dx < .012f && dz < .012f)
                        y = maxf(y, o[k].y);
                }
                if (y < -8)
                    continue;
                if (top)
                    d.push_back(o[i].y - y);
                if (bot)
                    u.push_back(o[i].y - y);
            }
        int b = 0;
        for (float x : d)
            b += x < 0;
        std::sort(u.begin(), u.end());
        const char* n = s ? "seated right hand" : "seated left hand";
        recf("12", n, "back of hand inside the trousers", d.empty() ? 100 : 100.0 * b / d.size(), "%", -1, 5);
        double md = u.empty() ? -99 : u[u.size() / 2] * 1000;
        recf("12", n, "palm above the cloth, median, low side", md, "mm", 1, -4);
        recf("12", n, "palm above the cloth, median, high side", md, "mm", -1, 8);
    }
}
static float gvy = 0, gvp = 0;
static void glance(float x, float y, float z) {
    look(x, y, z);
    const float w = 6, dt = DT;
    gvy += clampf(w * w * (gyT - G.B.gy) - 2 * w * gvy, -20, 20) * dt;
    gvp += clampf(w * w * (gpT - G.B.gp) - 2 * w * gvp, -20, 20) * dt;
    gyT = G.B.gy + gvy * dt;
    gpT = G.B.gp + gvp * dt;
}  // a gaze shift with a beginning and an end, as a hand on a mouse makes it
static void t13() {
    bool sk = loadSkin();
    rec("13", "skin fixture loaded", sk, "", 1, 1);
    const float st[][3] = {{-.95f, 3.52f, 0}, {-.3f, 3.6f, .3f}};
    const Box& T = BOXES[BOX_TABLE];
    for (int q = 0; q < 2; q++) {
        placeAt(st[q][0], st[q][1], st[q][2]);
        gvy = gvp = 0;
        S_.clear();
        double lean = 0, knee = 0, mug = 0, left = 0, right = 0;
        float tHeld = 0;
        bool rel = false, back = false;
        std::vector<V3> o;
        for (int i = 0; i < 960; i++) {
            glance(tHeld ? -.95f : -.62f, .40f, tHeld ? 2.75f : 3.12f);
            gb = !tHeld && (i < 20 || i % 60 < 10) ? B_INTERACT : 0;
            if (G.mug.held && !tHeld)
                tHeld = G.time;
            if (tHeld && !rel && G.time - tHeld > 1.6f) {
                gb = B_INTERACT;
                rel = true;
            }
            tick();
            smp();
            back = rel && !G.mug.held;
            lean = maxf(lean, G.B.lean.x / DEG);
            knee = maxf(knee, maxf(G.B.kneeFlex[0], G.B.kneeFlex[1]) / DEG);
            if (sk && i % 3 == 0) {
                skinPose(o);
                for (size_t k = 0; k < o.size(); k++) {
                    int p = SV_[k].q;
                    if (p > 1)
                        continue;
                    V3 r = irot(G.mug.q, o[k] - G.mug.base());
                    if (r.y > 0 && r.y < MUG_H)
                        mug = maxf(mug, MUG_R - sqrtf(r.x * r.x + r.z * r.z));
                    V3 x = o[k];
                    if (x.x > T.lo.x && x.x < T.hi.x && x.z > T.lo.z && x.z < T.hi.z && x.y < T.hi.y) {
                        double e =
                            minf(minf(minf(x.x - T.lo.x, T.hi.x - x.x), minf(x.z - T.lo.z, T.hi.z - x.z)),
                                 T.hi.y - x.y);
                        (p ? right : left) = maxf(p ? right : left, e);
                    }
                }
            }
        }
        const char* n = q ? "mug from the other side" : "mug from the table";
        recf("13", n, "taken and put back", (tHeld > 0) + back, "", 1, 2);
        recf("13", n, "trunk lean", lean, "deg", -1, 52);
        recf("13", n, "knee flexion used", knee, "deg", 1, 60);
        recf("13", n, "free hand inside the table", left * 1000, "mm", -1, 2);
        recf("13", n, "working hand inside the table", right * 1000, "mm", -1, 5);
        recf("13", n, "hand inside the mug, take and put", mug * 1000, "mm", -1, 5);
        recf("13", n, "left hand acceleration", handAcc(0), "m/s2", -1, 60);
        recf("13", n, "right hand acceleration", handAcc(1), "m/s2", -1, 60);
        recf("13", n, "eye acceleration", eyeAcc(), "m/s2", -1, 12);
    }
    // carried mug follows the walk
    placeAt(-4.8f, 2.0f, -PI / 2);
    G.mug.held = true;
    G.mug.asleep = false;
    G.hand = 1;
    G.act = 3;
    G.sub = 1;
    run(1.5f);
    gb = B_FWD;
    run(1.5f);
    double t = 0;
    run(2, nullptr, [&] {
        V3 u = rot(G.mug.q, v3(0, 1, 0));
        t = maxf(t, acosf(clampf(u.y, -1, 1)) / DEG);
    });
    gb = 0;
    rec("13", "carried mug: tilt while walking, low side", t, "deg", 1, 1);
    rec("13", "carried mug: tilt while walking, high side", t, "deg", -1, 4);
}
static void t14() {
    double ov = 0, least = 9;
    for (float off : {-.10f, .10f}) {
        placeAt(-4.4f, 1.4f, -PI / 2);
        G.mug.setBase(v3(-2.2f, .0003f, 1.4f + off), Q());
        G.mug.asleep = false;
        G.mug.v = V3();
        run(1.2f);
        recf("14", "mug on the floor", "asleep before the foot comes", G.mug.asleep, "", 1, 1);
        V3 a = G.mug.x;
        gb = B_FWD;
        run(2.75f, nullptr, [&] {
            V3 A = G.mug.base() + rot(G.mug.q, v3(0, .02f, 0)),
               C = G.mug.base() + rot(G.mug.q, v3(0, MUG_H - .02f, 0));
            for (int i = 0; i < 8; i++)
                ov = maxf(ov, G.legs[i].r + MUG_R - segDist(G.legs[i].a1, G.legs[i].b1, A, C));
        });
        gb = 0;
        least = minf(least, len(G.mug.x - a));
    }
    rec("14", "mug in the way of a foot: moved at least", least * 1000, "mm", 1, 10);
    rec("14", "mug in the way of a foot: overlap", ov * 1000, "mm", -1, 8);
    for (int k = 0; k < 2; k++) {
        placeAt(4, 4.5f, 0);
        G.door.s = 1;
        G.mug.setBase(v3(k ? -2.35f : 1.4f, .0125f, -.08f), Q());
        G.mug.v = V3();
        G.mug.asleep = false;
        run(1.5f);
        bool as = G.mug.asleep;
        V3 a = G.mug.x;
        G.door.stuck = false;
        G.door.v = k ? -.6f : .6f;
        double in = 0;
        run(2, nullptr, [&] {
            Box d = doorBox(G.door.s);
            V3 m = G.mug.x;
            in = maxf(in, minf(minf(m.x - d.lo.x, d.hi.x - m.x), minf(m.z - d.lo.z, d.hi.z - m.z)));
        });
        const char* n = k ? "mug behind the closing panel" : "mug before the opening panel";
        recf("14", n, "asleep, then moved by", as ? len(G.mug.x - a) * 1000 : 0, "mm", 1, 50);
        recf("14", n, "centre inside the panel", in * 1000, "mm", -1, 0);
    }
}
static void t15() {
    double glass = .012 * 2500 * 3.05 * 2.70;
    rec("15", "glass alone, 12 mm of 3.05 x 2.70 m", glass, "kg");
    rec("15", "panel mass above glass, for the frame", G.P.doorMass - glass, "kg", 1, 5);
    rec("15", "panel mass above glass, for the frame, high side", G.P.doorMass - glass, "kg", -1, 40);
    rec("15", "rolling drag / weight", G.P.doorRoll / (G.P.doorMass * 9.81), "", -1, .02);
    placeAt(-3.1f, .5f, 0);
    gb = B_INTERACT;
    float tg = 0, t5 = 0;
    double pk = 0, st = 0;
    for (int i = 0; i < 960; i++) {
        if (!G.door.grip)
            look(HANDLE_X0 + G.door.s, HANDLE_Y, HANDLE_Z);
        tick();
        if (G.door.grip) {
            if (!tg)
                tg = G.time;
            pk = maxf(pk, fabsf(G.door.handF));
            if (!t5 && G.door.v > .40f)
                t5 = G.time;
            if (t5 && G.time - t5 > .4f && G.door.s < 1.2f && !st)
                st = fabsf(G.door.handF);
        }
    }
    gb = 0;
    rec("15", "peak pull", pk, "N", -1, 200);
    rec("15", "pull once moving", st, "N", -1, 60);
    rec("15", "grab to 0.40 m/s", t5 - tg, "s", -1, 1.6);
    rec("15", "grab to 0.40 m/s, low side", t5 - tg, "s", 1, .5);
    rec("15", "door opened", G.door.s, "m", 1, 1);
    placeAt(-3.1f, .5f, 0);
    look(HANDLE_X0, HANDLE_Y, HANDLE_Z);
    gb = B_INTERACT;
    for (int i = 0; i < 600 && !G.door.grip; i++)
        tick();
    rec("15", "held before backing away", G.door.grip, "", 1, 1);
    run(.2f);
    S_.clear();
    gb = B_INTERACT | B_BACK;
    runS(2.5f);
    gb = 0;
    rec("15", "backing away from the held handle: hand acceleration", handAcc(1), "m/s2", -1, 30);
    rec("15", "backing away from the held handle: eye acceleration", eyeAcc(), "m/s2", -1, 9);
}
static void t16() {
    sim_init(7);
    sim_cinematic(1);
    S_.clear();
    double rise = 0, stand = 0, atDoor = 0, grab = 0, open = 0, out = 0, tree = 0, touch = 0, up = 0;
    for (int i = 0; i < 60 * 120 + 60; i++) {
        sim_advance(1.0 / 120);
        smp();
        double t = G.time;
        Body& B = G.B;
        if (!rise && B.mode == M_RISE)
            rise = t;
        if (!stand && B.mode == M_STAND)
            stand = t;
        V3 h = B.com - handleP(0);
        h.y = 0;
        if (!atDoor && len(h) < .75f)
            atDoor = t;
        if (!grab && G.door.grip)
            grab = t;
        if (!open && G.door.s > .9f)
            open = t;
        if (!out && B.com.z < -.30f)
            out = t;
        V3 b = B.com - BRANCHES[0].tip;
        b.y = 0;
        if (!tree && len(b) < .8f)
            tree = t;
        for (int k = 0; k < NBRANCH; k++)
            if (!touch && G.br[k].contact > 0)
                touch = t;
        if (t > 52 && t < 57)
            up = maxf(up, B.cp.x / DEG);
    }
    auto W = [&](const char* n, double v, double a, double b) {
        recf("16", n, "not before", v, "s", 1, a);
        recf("16", n, "not after", v > 0 ? v : 99, "s", -1, b);
    };
    W("starts to stand", rise, 15, 17);
    W("standing", stand, 16, 20);
    W("at the door", atDoor, 20, 27);
    W("hand on the handle", grab, 27, 30);
    W("door open", open, 28, 34);
    W("outside", out, 33, 40);
    W("at the tree", tree, 38, 47);
    W("leaves touched", touch, 47, 52);
    rec("16", "looks up", up, "deg", 1, 35);
    rec("16", "script finished", !G.cine.on, "", 1, 1);
    rec("16", "eye acceleration over the whole film", eyeAcc(), "m/s2", -1, 12);
}
// deepest overlap of the upper arms, forearms and hands with walls and furniture
static double armIn() {
    double m = 0;
    Capsule c[16];
    int n = bodyCaps(c);
    for (int i = 3; i < n; i++) {
        int k = (i - 3) % 5;
        if (k > 2)
            continue;
        for (int j = 0; j <= 6; j++) {
            V3 p = mix(c[i].a, c[i].b, j / 6.f);
            for (int b = 0; b < NBOX; b++) {
                const Box& K = BOXES[b];
                if (p.y < K.lo.y || p.y > K.hi.y)
                    continue;
                V3 q = p, w;
                if (pushDisc(q, c[i].r, K, &w))
                    m = maxf(m, len(q - p));
            }
        }
    }
    return m;
}
static void t17() {
    struct C {
        const char* n;
        float x, z, yaw;
        uint32_t b;
    };
    const C cs[] = {{"strafe right into wall", 4.6f, 2.5f, 0, B_RIGHT},
                    {"strafe left into wall", 4.6f, 2.5f, PI, B_LEFT},
                    {"diagonal into wall", 4.4f, 3.2f, 0, B_FWD | B_RIGHT},
                    {"diagonal into wall, left", 4.4f, 1.0f, PI, B_FWD | B_LEFT},
                    {"along the facade", 3.4f, .8f, -PI / 2, B_FWD | B_LEFT},
                    {"strafe into the island", 3.2f, 3.2f, -PI / 2, B_RIGHT},
                    {"fast diagonal into wall", 4.0f, 3.2f, 0, B_FWD | B_RIGHT | B_FAST},
                    {"walking into wall", 4.0f, 2.2f, -PI / 2, B_FWD}};
    for (auto& c : cs) {
        placeAt(c.x, c.z, c.yaw);
        S_.clear();
        double m = 0;
        gb = c.b;
        runS(3.5f, [&] { m = maxf(m, armIn()); });
        gb = 0;
        recf("17", c.n, "arm or hand inside a surface", m * 1000, "mm", -1, 10);
        recf("17", c.n, "right hand acceleration", handAcc(1), "m/s2", -1, 60);
        recf("17", c.n, "left hand acceleration", handAcc(0), "m/s2", -1, 60);
    }
}
// usage: test [group ...]; without arguments every group runs and results.json is written. Groups are
// independent, so several processes can share them.
int main(int c, char** v) {
    void (*T[])() = {t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12, t13, t14, t15, t16, t17};
    const int NT = 17;
    timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (int i = 0; i < NT; i++) {
        bool on = c < 2;
        for (int k = 1; k < c; k++)
            on |= atoi(v[k]) == i + 1;
        if (on)
            T[i]();
    }
    {
        rec("0", "upper arm + forearm, bones vs reach constant",
            fabs(len(bh(B_lowerarm_r) - bh(B_upperarm_r)) + len(bh(B_hand_r) - bh(B_lowerarm_r)) - L_ARM) *
                1000,
            "mm", -1, 2);
        double e = 0;
        for (int i = 0; i < 2; i++) {
            int F = i ? B_foot_r : B_foot_l, Ba = i ? B_ball_r : B_ball_l;
            e = maxf(e, fabsf(bh(F).z - bh(Ba).z - BL));
        }
        rec("0", "ankle to ball, bones vs sole constant", e * 1000, "mm", -1, 3);
    }
    clock_gettime(CLOCK_MONOTONIC, &b);
    int f = 0;
    for (auto& r : R_)
        f += r.cmp && !(r.cmp < 0 ? r.v <= r.lim : r.v >= r.lim);
    printf("%zu measurements, %d outside their limit, %.1f s\n", R_.size(), f,
           (b.tv_sec - a.tv_sec) + (b.tv_nsec - a.tv_nsec) * 1e-9);
    if (c < 2) {
        FILE* o = fopen("test/results.json", "w");
        if (!o)
            o = fopen("results.json", "w");
        fprintf(o, "{\"build\":\"native clang++ -O2, fixed 120 Hz\",\"outsideLimit\":%d,\"measurements\":[\n",
                f);
        for (size_t i = 0; i < R_.size(); i++) {
            Row& r = R_[i];
            fprintf(o, "  {\"test\":%s,\"name\":\"%s\",\"value\":%.6g,\"unit\":\"%s\"", r.id.c_str(),
                    r.name.c_str(), r.v, r.unit.c_str());
            if (r.cmp)
                fprintf(o, ",\"limit\":\"%s %.6g\",\"pass\":%s", r.cmp < 0 ? "<=" : ">=", r.lim,
                        (r.cmp < 0 ? r.v <= r.lim : r.v >= r.lim) ? "true" : "false");
            fprintf(o, "}%s\n", i + 1 < R_.size() ? "," : "");
        }
        fprintf(o, "]}\n");
        fclose(o);
    }
    return 0;
}
