// PRESENCE simulation core. Single translation unit, fixed 120 Hz, deterministic for (seed, input stream).
#include "api.h"
#include "body.h"
static const float HEAD_R = .10f;                 // clearance kept around the eye
static const float STAND_H = .9743f, BOB = .62f;  // standing pelvis height; share of the rigid-leg vault that
                                                  // remains after knee, ankle and pelvis smooth it
static const float DT = 1.f / 120.f;
static const int MAXEV = 64;
struct Cine {
    bool on = false;
    float t = 0;
    float hold = 0;
    int wp = 0;
    float yv = 0, pv = 0;
    float drift[2] = {0, 0};
};
struct Frame {
    Xf bone[NBONES];
    RenderState r;
    V3 cloth[2][CX * CY];
};
struct Sim {
    uint32_t magic = 0x50524553, size = 0;
    Params P;
    Rng rng;
    Rng rngW;
    Body B;
    Door door;
    Mug mug;
    Branch br[NBRANCH];
    Curtain cur[2];
    double time = 0;
    double acc = 0;
    float ph[4] = {0, 0, 2.3f, 0};
    float gustT = 0;
    uint32_t steps = 0;
    Input in;
    uint32_t held = 0, prev = 0;
    float dy = 0, dp = 0;
    int act = 0, sub = 0;
    int hand = 1;
    float at = 0;
    int branch = 0;
    bool sitWish = false;
    float doorDir = 1;
    float userV[2] = {0, 0};
    bool watch = false, show = false, inspect = false;
    Chan mOff, mROff;
    float lastRoll = 0;
    float sofaEv = 0;
    V3 placeAt;
    float gripDist = 0, graspT = 0;
    V3 placeDir;
    float brTouch = 0;
    bool wantE = false, rest = false, leave = false;
    V3 standDir;
    MoveCap legs[8];
    bool legsOn = false;
    Cine cine;
    Frame a, b;
    Event ev[MAXEV];
    uint32_t nev = 0;
    float power = 0;
    float vDes = 0;
    float curtainEv = 0;
    float watch0 = 59400;
};
static Sim G;
static RenderState OUT;
static float CURT[2][CX * CY * 3];
static float DBG[60000];
static void emit(uint32_t t, uint32_t m, V3 p, float s) {
    if (G.nev < MAXEV) {
        Event& e = G.ev[G.nev++];
        e.type = t;
        e.material = m;
        e.pos[0] = p.x;
        e.pos[1] = p.y;
        e.pos[2] = p.z;
        e.strength = s;
        e.time = (float)G.time;
        e.pad = 0;
    }
}
static V3 gazeDir(float y, float p) {
    return v3(-sinf(y) * cosf(p), sinf(p), -cosf(y) * cosf(p));
}
static V3 handleP(float x) {
    return v3(HANDLE_X0 + x, HANDLE_Y, HANDLE_Z);
}
static const float L_ARM = .5195f;  // upper arm + forearm, checked against the bones in the tests
// ------------------------------------------------------------------ context
static int nearestBranch(float* ang, V3 dir) {
    Body& B = G.B;
    int bi = -1;
    float best = 9;
    for (int i = 0; i < NBRANCH; i++) {
        V3 d = G.br[i].tip(i) - B.eye;
        V3 h = G.br[i].tip(i) - B.com;
        h.y = 0;
        if (len(h) > 1.15f)
            continue;
        float a = acosf(clampf(dot(nrm(d), dir), -1, 1)) + len(h) * .1f;
        if (a < best) {
            best = a;
            bi = i;
        }
    }
    *ang = best;
    return bi;
}
static uint32_t context() {
    Body& B = G.B;
    if (G.act == 2 || G.act == 4)
        return G.act;
    if (G.mug.held)
        return 3;
    if (B.mode != M_STAND || G.sitWish)
        return 0;
    V3 dir = gazeDir(B.cy.x, B.cp.x);
    float best = 1.05f;
    int r = 0;
    {
        V3 g = handleP(G.door.s) - B.eye;
        V3 h = handleP(G.door.s) - B.com;
        h.y = 0;
        float a = acosf(clampf(dot(nrm(g), dir), -1, 1));
        if (B.com.z > .12f && len(h) < 1.35f && a < best) {
            best = a;
            r = 2;
        }
    }
    {
        V3 g = G.mug.x - B.eye;
        V3 h = G.mug.x - B.com;
        h.y = 0;
        float a = acosf(clampf(dot(nrm(g), dir), -1, 1));
        if (len(h) < 1.25f && G.mug.x.y < 1.4f && a < minf(best, .6f)) {
            best = a;
            r = 3;
        }
    }
    {
        float a;
        int i = nearestBranch(&a, dir);
        if (i >= 0 && a < minf(best, .75f)) {
            best = a;
            r = 4;
        }
    }
    return r;
}
// ------------------------------------------------------------------ reaching posture: lean and crouch that
// bring the shoulder within reach
static void reachPosture(V3 w, int s, float& lean, float& drop) {
    Body& B = G.B;
    float best = 1e9f;
    V3 rel = w - B.com;
    float fw = dot(rel, B.F()), lt = dot(rel, B.Rt());
    for (int i = 0; i <= 12; i++)
        for (int j = 0; j <= 12; j++) {
            float th = i * 4 * DEG, d = j * .043f;
            float y = .972f - d + .475f * cosf(.93f * th) - .02f,
                  z = -Body::cTrunk(th) * 1.0f + .475f * sinf(.93f * th) + .03f, x = s ? .19f : -.19f;
            float dd = sqrtf((fw - z) * (fw - z) + (w.y - y) * (w.y - y) + (lt - x) * (lt - x));
            float over = maxf(0, dd - .462f), st = maxf(0, th - 48 * DEG),
                  c = over * over * 4000 + th * th * 1.6f + st * st * 90 + d * d * 22 / (1 + 6 * th * th) +
                      /* bending far forward goes with bending the knees */ (dd < .24f ? (.24f - dd) * 3 : 0);
            if (c < best) {
                best = c;
                lean = th;
                drop = d;
            }
        }
}
static const float GRASP = .70f;  // s: close in, hook the fingers, slide home
static float preGrasp() {
    float t = G.graspT;
    return .045f * (1 - sstep(0, .34f, t)) + .035f * (1 - sstep(.36f, .64f, t));
}
static bool hooked() {
    return G.graspT > (G.sub == 4 ? .42f : .20f);
}  // distance of the open hand from the handle while it closes in or lets go
// ------------------------------------------------------------------ a hanging arm beside a wall is drawn in
// and bent before it touches
static V3 wallPush(V3 p, float r) {
    V3 o = p, n;
    for (int it = 0; it < 2; it++)
        for (int j = 0; j <= NBOX; j++) {
            const Box& K = j < NBOX ? BOXES[j] : doorBox(G.door.s);
            if (p.y < K.lo.y - .05f || p.y > K.hi.y + .05f || j == BOX_SEAT || j == BOX_BACK)
                continue;
            pushDisc(p, r, K, &n);
        }
    V3 d = p - o;
    float l = len(d);
    return l > .16f ? d * (.16f / l) : d;
}
static void armWalls(float dt) {
    Body& B = G.B;
    for (int s = 0; s < 2; s++) {
        HandS& H = B.h[s];
        V3 w, e;
        if (B.mode == M_STAND && H.b == H_HANG) {
            V3 sh = B.shoulder[s], R = B.Rt() * (s ? 1.f : -1.f);
            w = wallPush(sh - v3(0, .49f, 0) + R * .055f + B.F() * .02f, .105f);
            e = wallPush(sh - v3(0, .27f, 0) + R * .050f - B.F() * .03f, .115f);
        }
        float g[4] = {w.x, w.z, e.x, e.z};
        for (int k = 0; k < 4; k++)
            H.wall[k].go(g[k], 14, dt);
    }
}
// ------------------------------------------------------------------ hand targets
static HandT handTarget(int s, int b) {
    Body& B = G.B;
    HandT T;
    float sg = s ? 1.f : -1.f;
    V3 F = B.F(), R = B.Rt(), U = v3(0, 1, 0);
    V3 sh = B.shoulder[s];
    V3 SM = (B.shoulder[0] + B.shoulder[1]) * .5f;
    for (int i = 0; i < 5; i++)
        T.open[i] = .28f + .03f * i;
    T.open[0] = .22f;
    T.fv = v3(B.cv.x, B.pyv, B.cv.z);
    T.pole = R * (sg * .55f) - F * .55f - U * .6f;
    T.fom = v3(0, B.psiv, 0);
    V3 eyeR = SM + U * .215f + F * .10f;
    switch (b) {
        case H_HANG: {
            float a = (s ? B.swing.x : -B.swing.x) + .06f;
            float D = .503f - .055f * clampf(a / .35f, 0, 1);
            float out = .055f + .03f * B.walk.x * .3f;
            V3 d = nrm(R * (sg * out / .5f) - U * cosf(a) + F * sinf(a));
            T.w = sh + d * D + F * .012f;
            V3 f = nrm(d + F * .10f - R * (sg * .10f));
            T.R = Body::handR(s, f, R * (-sg * .92f) - F * .40f);
            T.pole = R * (sg * .16f) - F;
            {
                const HandS& H = B.h[s];
                V3 w = v3(H.wall[0].x, 0, H.wall[1].x), e = v3(H.wall[2].x, 0, H.wall[3].x);
                T.w += w + F * (.45f * len(w)) + U * (.10f * len(w));
                T.pole += e * 9;
            }
            break;
        }
        case H_THIGH:
        case H_PUSH: {
            V3 hip = B.hipOf(s), kn = apply(B.S[s ? B_thigh_r : B_thigh_l], bh(s ? B_calf_r : B_calf_l));
            float fr = b == H_PUSH ? .80f : (s ? .60f : .655f),
                  rad = b == H_PUSH ? .074f : (s ? .114f : .1045f);
            V3 td = nrm(kn - hip);
            V3 tn = U - td * td.y;
            tn = tn + R * (sg * (b == H_PUSH ? .12f : (s ? .05f : .13f)));
            tn = nrm(tn - td * dot(tn, td));
            V3 C = hip + td * (fr * len(kn - hip)) + tn * rad;
            V3 f = nrm(td - R * (sg * (b == H_PUSH ? .20f : (s ? .40f : .24f))));
            f = nrm(f - tn * dot(f, tn));
            T.w = C - f * .075f + tn * .022f;
            T.R = Body::handR(s, f, -tn);
            T.track = 2;
            T.ta = hip + R * (-sg * .01f);
            T.tb = kn;
            T.tr = rad - .004f;
            T.pole = R * (sg * .42f) - F * .45f - U * .35f;
            T.fv = v3(B.pelV.x * .4f, B.pyv * .4f, B.pelV.z * .4f);
            T.fom = V3();
            T.open[0] = .05f;
            break;
        }
        case H_HANDLE: {
            V3 g = handleP(G.door.grip ? G.door.q : G.door.s);
            V3 f = nrm(v3(0, -.22f, -1)), n = v3(-sg, 0, 0);
            T.w = g - f * .098f - n * .024f;
            T.R = Body::handR(s, f, n);
            T.fv = v3(G.door.grip ? G.door.qv : G.door.v, 0, 0);
            T.fom = V3();
            T.pole = R * (sg * .45f) - F * .25f - U * .9f;
            if (G.door.grip) {
                T.track = 1;
            }
            T.ta = v3(g.x, .90f, g.z);
            T.tb = v3(g.x, 1.20f, g.z);
            T.tr = HANDLE_R;
            break;
        }
        case H_MUG: {
            V3 u = rot(G.mug.q, v3(0, 1, 0)), r = rot(G.mug.q, v3(1, 0, 0));
            V3 g = G.mug.base() + u * .050f + r * .068f;
            V3 n = -r, f = s ? cross(u, r) : cross(r, u);
            f = nrm(f - U * .03f * (fabsf(u.y)));
            n = nrm(n - f * dot(n, f));
            {
                float pg = preGrasp(), wd = G.sub == 4 ? 1 - sstep(-.12f, .36f, G.graspT) : 0;
                T.w = g - f * .098f - n * .022f + r * (pg + .05f * wd) - f * (.12f * wd) +
                      u * (.20f * pg + .03f * wd);
            }
            if (hooked()) {
                V3 q = g + r * (.002f + preGrasp());
                T.track = 1;
                T.ta = q - u * .02f;
                T.tb = q + u * .02f;
                T.tr = .0055f;
            } else {
                for (int i = 1; i < 5; i++)
                    T.open[i] = .16f + .03f * i;
                T.open[0] = .35f;
            }
            T.R = Body::handR(s, f, n);
            T.fv = G.mug.v;
            T.fom = V3();
            T.pole = R * (sg * .8f) - F * .3f - U * .5f;
            break;
        }
        case H_CARRY:
        case H_PLACE: {
            V3 f = nrm(F - R * (sg * (G.inspect ? .75f : .30f))), n = cross(U, f) * (sg);
            n = nrm(n);  // thumb side up
            T.w = sh - U * (G.inspect ? .10f : .30f) + F * (G.inspect ? .235f : .31f) -
                  R * (sg * (G.inspect ? .10f : .02f));
            if (b == H_PLACE) {
                V3 g = G.placeAt;
                f = G.placeDir;
                n = nrm(cross(U, f) * sg);
                V3 r = -n;
                V3 c = g + U * .050f + r * .068f;
                T.w = c - f * .098f - n * .022f;
                T.fv = V3();
            }
            T.R = Body::handR(s, f, n);
            T.track = 1;
            V3 u = rot(G.mug.q, v3(0, 1, 0)), r = rot(G.mug.q, v3(1, 0, 0));
            V3 c = G.mug.base() + u * .050f + r * .070f;
            T.ta = c - u * .02f;
            T.tb = c + u * .02f;
            T.tr = .0055f;
            T.pole = R * (sg * .6f) - F * .35f - U;
            {
                V3 tl = (F * B.mt2[0] + R * B.mt2[1]) * (b == H_PLACE ? 0.f : 1.f);
                T.R = nrm(qexp(cross(U, tl)) * T.R);
            }
            break;
        }
        case H_LEAF: {
            V3 bd = G.br[G.branch].d;
            float bl = len(bd);
            V3 t =
                BRANCHES[G.branch].tip +
                bd * (bl > .03f ? .03f / bl
                                : 1.f); /* follows the twig's sway, not a push the hand itself is giving it */
            float w = G.sub == 1 ? 1.f : 0.f;
            V3 st = (R * sinf(G.at * 1.7f) * .022f + U * (.018f * sinf(G.at * 1.13f))) *
                    (w * sstep(0, 1.2f, G.brTouch));
            if (G.sub == 1)
                t = BRANCHES[G.branch].tip + G.br[G.branch].d * .55f + st + (B.com - t) * .03f;
            V3 d = t - sh;
            d.y *= .6f; /* thumb up, palm turned inwards: the hanging shoots lie across palm and fingers */
            V3 f = nrm(nrm(d) + U * .16f - R * (sg * .10f));
            V3 n = nrm(U * .12f - R * (sg * .95f) - F * .20f);
            n = nrm(n - f * dot(n, f));
            T.w = t - f * .150f - n * .030f;
            T.R = Body::handR(s, f, n);
            T.fv = V3();
            {
                float cl = G.sub == 1 ? sstep(0, .5f, G.brTouch) : 0;
                for (int i = 1; i < 5; i++)
                    T.open[i] = .34f + .05f * i + cl * (.24f + .04f * i + .07f * sinf(G.at * 1.9f + i * .5f));
                T.open[0] = .42f;
                T.pinch = cl > .5f;
            }
            T.pole = R * (sg * .5f) - F * .3f - U;
            break;
        }
        case H_WATCH: {
            T.w = SM + R * (-sg * .035f) + F * .315f - U * .125f;
            V3 e = T.w - eyeR;
            V3 f = nrm(R * (-sg) + F * .28f + U * .10f);
            T.R = Body::handR(s, f, e);
            T.pole = R * (sg * .9f) - U * .75f + F * .05f;
            T.share = .92f;
            break;
        }
        case H_SHOW: {
            T.w = SM + R * (sg * .125f) + F * .325f - U * .215f;
            V3 e = eyeR - T.w;
            V3 f = nrm(F * .50f + U * .62f - R * (sg * .20f));
            T.R = Body::handR(s, f, e + R * (-sg * .12f));
            T.pole = R * (sg * .8f) - U - F * .2f;
            for (int i = 0; i < 5; i++) {
                float q = G.at * 2.1f - i * .75f + (s ? .5f : 0);
                T.open[i] = .34f + .42f * (.5f + .5f * sinf(q)) * (.5f + .5f * sinf(G.at * .55f));
            }
            break;
        }
    }
    return T;
}
static void setHand(int s, int b) {
    Body& B = G.B;
    HandS& H = B.h[s];
    if (H.b == b)
        return;
    H.b = b;
    HandT T = handTarget(s, b);
    H.off.d = H.raw - T.w;
    H.off.v = H.rawV - T.fv;
    H.off.a = V3();
    H.roff.d = qlog(H.R * conj(T.R));
    H.roff.v = H.om - T.fom;
    H.roff.a = V3();
    H.poff.d = H.pole - nrm(T.pole);
    H.poff.v = V3();
    H.poff.a = V3();
    float Tm = clampf(.42f + .72f * len(H.off.d) + .10f * len(H.roff.d), .45f, 1.15f);
    if (G.leave && s == G.hand && b != H_MUG) {
        G.leave = false;
        Tm = maxf(Tm, .95f);
        H.arc = v3(0, .15f, 0);
        H.arcT = H.arcN = Tm;
    } /* over the mug, not through it */
    H.off.T = H.roff.T = H.poff.T = Tm;
    H.sat = false;
    H.fresh = true;
    H.tw = T.w;
    H.tR = T.R;
}
// ------------------------------------------------------------------ actions
// Where to stand for something in reach of hand s. Low things are taken from beside them, squatting with the
// knees clear of the furniture
static float standFor(V3 m, int s, bool moving) {
    Body& B = G.B;
    V3 d = B.com - m;
    d.y = 0;
    d = nrm(d);
    bool low = m.y < .62f;
    if (low && G.at <= .05f) {
        const Box& T = BOXES[BOX_TABLE];
        if (m.x > T.lo.x && m.x < T.hi.x && m.z > T.lo.z && m.z < T.hi.z) {
            float ox = maxf(T.lo.x - B.com.x, B.com.x - T.hi.x),
                  oz = maxf(T.lo.z - B.com.z, B.com.z - T.hi.z);
            d = ox > oz ? v3(B.com.x < m.x ? -1.f : 1.f, 0, 0) : v3(0, 0, B.com.z < m.z ? -1.f : 1.f);
        }
    } /* square to the edge of the table */
    if (low && G.at > .05f)
        d = G.standDir;
    else
        G.standDir = d;
    B.assist = !moving;
    B.aPos = m + d * (low ? .46f : .46f);
    B.aPos.y = 0;
    B.aYawOn = true;
    float sg = s ? 1.f : -1.f;
    B.aYaw = atan2f(d.x, d.z) + sg * (low ? 1.28f : .24f);
    return low ? 1 - sstep(.30f, .75f, fabsf(wrapPi(B.psi - B.aYaw))) : 1;
}
static void endAct() {
    if (G.act == 2) {
        G.door.grip = false;
    }
    G.act = 0;
    G.sub = 0;
    G.B.assist = G.B.aYawOn = false;
}
static void releaseMug(bool placed) {
    Body& B = G.B;
    G.mug.held = false;
    G.mug.asleep = false;
    G.mug.still = 0;
    if (placed) {
        G.mug.v = G.mug.v * .15f;
        G.mug.L = G.mug.L * .1f;
    }
    (void)B;
    G.act = 0;
    G.sub = 0;
}
static bool findPlace(V3* o) {
    Body& B = G.B;
    V3 best;
    float bd = 1e9f;
    const int ks[2] = {BOX_TABLE, BOX_ISLAND};
    for (int k : ks) {
        const Box& T = BOXES[k];
        V3 p = B.com + B.F() * .62f + B.Rt() * (G.hand ? .12f : -.12f);
        p.x = clampf(p.x, T.lo.x + .09f, T.hi.x - .09f);
        p.z = clampf(p.z, T.lo.z + .09f, T.hi.z - .09f);
        V3 d = p - B.com;
        d.y = 0;
        float l = len(d);
        if (l < .80f && dot(d, B.F()) > .5f * l && l < bd) {
            bd = l;
            best = p;
            best.y = T.hi.y + .0015f;
        }
    }
    *o = best;
    return bd < 1e8f;
}
static void actions(uint32_t btn, uint32_t edge, V3 user, float dt) {
    Body& B = G.B;
    G.at += dt;
    bool E = btn & B_INTERACT;
    bool Ee = edge & B_INTERACT;
    if (Ee)
        G.wantE = true;
    if (!E)
        G.wantE = false;
    if (G.act == 0 && !G.mug.held)
        Ee = Ee || G.wantE; /* a press made before the target was in view stays armed while the key is held */
    B.assist = false;
    B.aYawOn = false;
    float leanG = 0, dropG = 0;
    G.inspect = btn & B_INSPECT;
    if (Ee) {
        uint32_t c = context();
        if (c)
            G.wantE = false;
        if (c == 3 && G.mug.held && G.sub != 2) {
            if (findPlace(&G.placeAt)) {
                G.placeDir = G.placeAt - B.com;
                G.placeDir.y = 0;
                G.placeDir = nrm(G.placeDir);
                G.sub = 2;
                G.at = 0;
                G.act = 3;
            } else
                releaseMug(false);
        } else if (c == 3 && G.act == 0) {
            V3 u = rot(G.mug.q, v3(0, 1, 0)), r = rot(G.mug.q, v3(1, 0, 0));
            G.act = 3;
            G.sub = 0;
            G.at = 0;
            V3 d = G.mug.x - B.com;
            d.y = 0;
            G.hand = dot(cross(u, r), d) > -.02f ? 1 : 0;
        } else if (c == 2 && G.act == 0) {
            G.act = 2;
            G.sub = 0;
            G.at = 0;
            G.hand = 1;
            float s = G.door.s;
            G.doorDir = s < .12f ? 1.f : (s > DOOR_SMAX - .12f ? -1.f : -G.doorDir);
        } else if (c == 4 && G.act == 0 && !G.mug.held) {
            float a;
            G.branch = nearestBranch(&a, gazeDir(B.cy.x, B.cp.x));
            G.act = 4;
            G.sub = 0;
            G.at = 0;
            G.hand = 1;
            G.brTouch = 0;
        }
    }
    G.vDes = 0;
    bool moving = len(user) > .05f;
    if (G.mug.held && G.act == 0)
        G.act = 3, G.sub = 1;
    if (G.act == 2) {
        V3 hp = handleP(G.door.s);
        if (!E && !(G.sub == 1 && false)) {
            endAct();
        } else if (G.sub == 0) {
            B.assist = !moving;
            B.aPos = v3(hp.x - .205f, 0, .36f);
            B.aYawOn = true;
            B.aYaw = 0;
            V3 d = B.com - B.aPos;
            d.y = 0;
            HandS& H = B.h[1];
            bool near = len(d) < .20f && fabsf(wrapPi(B.psi)) < .45f;
            if (near && H.b != H_HANDLE)
                setHand(1, H_HANDLE);
            reachPosture(handTarget(1, H_HANDLE).w, 1, leanG, dropG);
            if (H.b == H_HANDLE) {
                if (len(d) > .55f)
                    setHand(1, H_HANG);
                else if (H.off.T <= 0 && len(H.w - handTarget(1, H_HANDLE).w) < .004f) {
                    G.door.grip = true;
                    G.door.q = G.door.s;
                    G.door.qv = G.door.v;
                    G.sub = 1;
                    G.at = 0;
                    emit(4, 5, hp, .6f);
                }
            }
            if (moving && G.at > .3f && len(d) > .9f)
                endAct();
        } else {
            float dir = G.doorDir;
            float rt = G.userV[0] * (cosf(B.cy.x) < -.3f ? -1.f : 1.f);
            if (fabsf(rt) > .3f) {
                dir = rt > 0 ? 1 : -1;
                G.doorDir = dir;
            }
            float sp = .50f;
            float room = dir > 0 ? DOOR_SMAX - G.door.s : G.door.s;
            sp = minf(sp, .05f + .85f * maxf(0, room));
            G.vDes = dir * sp * sstep(.10f, .55f, G.at);
            if (G.at < .10f)
                G.vDes = 0;
            B.aYawOn = true;
            B.aYaw = dir > 0 ? -.10f : .10f;
            if (fabsf(G.userV[1]) < .3f) {
                B.assist = true;
                B.aPos = v3(hp.x - (dir > 0 ? .27f : .16f), 0, .36f);
            }
            reachPosture(handTarget(1, H_HANDLE).w, 1, leanG, dropG);
            leanG *= .8f;
            float r = len(B.h[1].w - B.shoulder[1]);
            if (r > .962f * L_ARM)
                endAct();
        }
    }
    if (G.act == 3) {
        int s = G.hand;
        HandS& H = B.h[s];
        if (G.sub == 0) {
            V3 m = G.mug.x;
            HandT T = handTarget(s, H_MUG);
            float rdy = standFor(m, s, moving);
            reachPosture(T.w, s, leanG, dropG);
            leanG *= rdy;
            dropG *= rdy;
            V3 e = B.com - m;
            e.y = 0;
            if (H.b != H_MUG && rdy > .35f && len(e) < .72f && len(v3(B.cv.x, 0, B.cv.z)) < .25f) {
                G.graspT = 0;
                setHand(s, H_MUG);
            }
            if (H.b == H_MUG) {
                if (G.graspT > 0 || (H.off.T <= 0 && len(H.w - T.w) < .012f))
                    G.graspT += dt;
                if (G.graspT > GRASP && len(H.w - T.w) < .012f) {
                    G.mug.held = true;
                    G.mug.asleep = false;
                    G.sub = 1;
                    G.at = 0;
                    Q hi = conj(H.R);
                    V3 rel = rot(hi, G.mug.base() - H.w);
                    Q rq = nrm(hi * G.mug.q);
                    HandT C;
                    V3 f = v3(0, 0, -1), n = cross(v3(0, 1, 0), f) * (s ? 1.f : -1.f);
                    Q cR = Body::handR(s, f, n);
                    V3 cc = rot(conj(cR), (f * .098f + n * .022f) - v3(0, .050f, 0) + n * .068f);
                    Q cq = conj(cR) * fromCols(-n, v3(0, 1, 0), cross(-n, v3(0, 1, 0)));
                    G.mOff = Chan();
                    G.mOff.d = rel - cc;
                    G.mOff.T = .7f;
                    G.mROff = Chan();
                    G.mROff.d = qlog(rq * conj(cq));
                    G.mROff.T = .7f;
                    setHand(s, H_CARRY);
                }
            }
            if (!E && G.at > 4.f && H.b != H_MUG)
                endAct();
            if (moving)
                endAct();
            if (G.at > 9)
                endAct();
        } else if (G.sub == 1) {
            if (H.b != H_CARRY)
                setHand(s, H_CARRY);
        } else if (G.sub == 4) {
            G.at = maxf(G.at, .06f);
            standFor(G.mug.x, s, moving);
            reachPosture(handTarget(s, H_MUG).w, s, leanG, dropG);
            G.graspT = GRASP - (G.at - .06f) * 1.15f;
            if (G.graspT < -.12f || moving) {
                G.leave = true;
                endAct();
            }
        }  // open, draw back along the handle, then leave
        else {
            HandT T = handTarget(s, H_PLACE);
            float rdy = standFor(G.placeAt, s, moving);
            reachPosture(T.w, s, leanG, dropG);
            leanG *= rdy;
            dropG *= rdy;
            if (H.b != H_PLACE && rdy > .35f)
                setHand(s, H_PLACE);
            if (H.b == H_PLACE && H.off.T <= 0 && len(H.w - T.w) < .006f &&
                G.mug.base().y < G.placeAt.y + .008f) {
                releaseMug(true);
                G.act = 3;
                G.sub = 4;
                G.at = 0;
                G.graspT = GRASP;
                H.b = -1;
                setHand(s, H_MUG);
                H.off.T = H.roff.T = H.poff.T = .25f;
            } else if (moving || G.at > 7) {
                G.sub = 1;
                setHand(s, H_CARRY);
            }
        }
    }
    if (G.act == 4) {
        V3 t = BRANCHES[G.branch].tip;
        if (!E)
            endAct();
        else {
            V3 d = B.com - t;
            d.y = 0;
            float l = len(d);
            d = d * (1 / maxf(l, .05f));
            V3 rt = cross(-d, v3(0, 1, 0));
            B.assist = !moving;
            B.aPos = t + d * .51f;
            B.aPos.y = 0;
            B.aYawOn = true;
            B.aYaw = atan2f(d.x, d.z) + .27f;
            HandS& H = B.h[1];
            V3 e = B.com - B.aPos;
            e.y = 0;
            if (H.b != H_LEAF && len(e) < .16f)
                setHand(1, H_LEAF);
            if (H.b == H_LEAF) {
                reachPosture(handTarget(1, H_LEAF).w, 1, leanG, dropG);
                leanG *= .6f;
                if (G.sub == 0 && H.off.T <= 0.05f) {
                    G.sub = 1;
                    G.brTouch = 0;
                    H.b = -1;
                    setHand(1, H_LEAF);
                    H.sat = false;
                }
                if (G.sub == 1)
                    G.brTouch += dt;
            }
            if (l > 1.4f)
                endAct();
        }
    }
    if (G.act != 0 || B.mode != M_STAND) {
    }
    B.postLean.go(leanG, 3.6f, dt);
    B.crouch.go(dropG, 3.6f, dt);
}
// ------------------------------------------------------------------ whole-body step
static void lower(uint32_t edge, V3 user, float dt) {
    Body& B = G.B;
    const Box db = doorBox(G.door.s);
    bool move = len(user) > .05f;
    bool sitE = edge & B_SIT;
    V3 F = B.F(), R = B.Rt();
    B.mt += dt;
    B.pt += dt;
    float leanG = 0, ptG = 0;
    V3 goals[2];
    float gyw[2];
    bool useGoals = false;
    float feetZ = 3.70f;
    const float g = G.P.gravity;
    float pelZ = B.pel.z;
    float r = clampf((B.py - .47f) / .47f, 0, 1);
    V3 mid = (B.f[0].A + B.f[1].A) * .5f;
    float am = dot(mid, F);
    float cu = dot(B.com, F), vu = dot(B.cv, F);
    float w0 = sqrtf(g / maxf(B.comH, .4f));
    float xi = cu + vu / w0;
    auto setPhase = [&](int p) {
        if (B.phase != p) {
            B.phase = p;
            B.pt = 0;
        }
    };
    if (B.mode == M_SEAT) {
        leanG = -13 * DEG;
        ptG = -9 * DEG;
        B.alpha.go(0, 8, dt);
        useGoals = true;
        setPhase(1);
        float d = clampf(SEAT_Z - B.anchor, -.28f * dt, .28f * dt);
        B.anchor += d;
        if (sitE || move) {
            B.mode = M_RISE;
            setPhase(2);
            B.mt = 0;
        }
    } else if (B.mode == M_RISE) {
        useGoals = B.phase < 7;
        feetZ = 3.757f;
        float top = 47 * DEG;
        bool tucked = true;
        switch (B.phase) {
            case 2:
                leanG = top;
                B.anchor = maxf(B.anchor - .30f * dt, 4.03f);
                if (B.pt > .15f)
                    setPhase(3);
                break;  // the trunk starts forward while the feet are drawn back
            case 3:
                leanG = top;
                B.anchor = maxf(B.anchor - .40f * dt, 4.03f);
                if (B.lean.x > 2 * DEG)
                    setPhase(4);
                break;
            case 4:
                leanG = top;
                B.anchor = maxf(B.anchor - .50f * dt, 4.03f);
                if (B.lean.x > 12 * DEG)
                    setPhase(5);
                break;
            case 5:
                leanG = top;
                B.anchor = maxf(B.anchor - .50f * dt, 4.03f);
                if (B.lean.x > 24 * DEG)
                    setPhase(6);
                break;
            case 6:
                leanG = top;
                B.anchor = maxf(B.anchor - .50f * dt, B.pt > .35f ? 3.95f : 4.03f);
                {
                    float e = 0;
                    for (int i = 0; i < 2; i++)
                        e = maxf(e, fabsf(B.f[i].A.z - feetZ));
                    tucked = B.swi < 0 && e < .036f;
                }
                if ((tucked && xi > am - HB + .03f) || B.pt > 1.6f) {
                    setPhase(7);
                    B.yref.x = B.py;
                    B.yref.v = B.pyv;
                    B.yref.g = B.py;
                }
                break;
            case 7:
                leanG = top;
                B.alpha.go(1, 13, dt);
                if (B.Fseat < .05f * MASS * g && B.alpha.x > .6f) {
                    setPhase(8);
                    emit(7, 6, B.pel, .5f);
                }
                break;
            default: {
                B.alpha.go(1, 13, dt);
                leanG = top * (1 - sstep(.12f, .92f, r));
                if (B.phase == 8 && r > .12f)
                    setPhase(9);
                if (B.phase == 9 && r > .35f)
                    setPhase(10);
                if (B.phase == 10 && r > .55f)
                    setPhase(11);
                if (B.phase == 11 && r > .95f)
                    setPhase(12);
                if (B.phase == 12 && (B.pt > .10f || move) && fabsf(B.pyv) < .16f) {
                    setPhase(13);
                    B.mode = M_STAND;
                    B.mt = 0;
                }
                if (xi < am - HB - .05f && r < .3f) {
                    B.mode = M_SIT;
                    B.mt = 0;
                }
            }
        }
        if (B.phase >= 7)
            B.yref.go(B.phase >= 8 || B.alpha.x > .35f ? STAND_H : B.py, 4.1f, dt);
        if (sitE) {
            B.mode = M_SIT;
            B.mt = 0;
        }
    } else if (B.mode == M_SIT) {
        bool over = pelZ > 3.86f;
        bool contact = B.Fseat > .35f * MASS * g;
        leanG = 46 * DEG * (1 - sstep(.80f, 1.06f, r));
        if (contact || B.alpha.x < .5f) {
            if (B.pt >= 0 && !B.stepped) {
            }
        }
        if (contact || B.phase == 1) {
            if (B.phase != 1) {
                emit(7, 6, B.pel, clampf(.4f + fabsf(B.pyv), 0, 1));
                B.anchor = B.pel.z;
            }
            B.phase = 1;
            B.alpha.go(0, 7, dt);
            leanG = B.alpha.x > .3f ? 40 * DEG : -13 * DEG;
            ptG = B.alpha.x > .3f ? 0 : -9 * DEG;
            useGoals = B.alpha.x < .15f;
            if (B.lean.x < 26 * DEG && B.alpha.x < .15f)
                B.anchor = minf(B.anchor + .30f * dt, SEAT_Z);
            if (B.alpha.x < .03f && B.lean.x < 0 && B.anchor > SEAT_Z - .01f) {
                B.mode = M_SEAT;
                B.mt = 0;
            }
        } else {
            int p = r > .93f ? 12 : (r > .6f ? 11 : (r > .35f ? 10 : (r > .1f ? 9 : 8)));
            B.phase = p;
            B.alpha.go(1, 13, dt);
            B.yref.go(over || r > .35f ? .44f : .60f, 2.7f, dt);
        }
        if (sitE || (move && B.mt > .2f)) {
            B.mode = M_RISE;
            B.mt = 0;
            setPhase(contact || B.phase == 1 ? 3 : 9);
            if (B.phase == 9 && r < .12f)
                setPhase(8);
            B.yref.v = B.pyv;
        }
    } else {
        B.alpha.go(1, 13, dt);
        setPhase(13);
        leanG = (2.2f * DEG) * B.walk.x + B.postLean.x + .028f * clampf(dot(B.cv, F) < 0 ? -.4f : 0, -1, 1);
    }
    B.lean.go(leanG, B.mode == M_STAND ? 6 : (B.mode == M_SEAT ? 3.2f : 5.4f), dt);
    B.ptilt.go(ptG, 3.5f, dt);
    // --- support forces
    bool over = pelZ > 3.83f && B.pel.x > -2.35f && B.pel.x < .35f && B.mode != M_STAND;
    float Mg = MASS * g;
    float x = over ? SEAT_TOP + ISCH - .003f - B.py : 0;
    B.Fseat = 0;
    if (x > 0)
        B.Fseat = maxf(0, 8000 * x + 1.25e6f * x * x * x - 1500 * minf(1, x / .02f) * B.pyv);
    float freq = MASS * (g + 165 * (B.yref.x - B.py) + 25 * (B.yref.v - B.pyv));
    if (B.mode == M_SEAT || B.phase < 7)
        freq = 0;
    float al = B.alpha.x;
    B.Fleg = (1 - al) * .18f * Mg + al * clampf(freq - (B.mode == M_SIT ? B.Fseat : 0), .12f * Mg, 2300);
    float bobA = 0;
    if (B.mode != M_STAND)
        B.bob.set(0);
    if (B.mode == M_STAND) {  // height the legs can support this instant
        float sp = len(v3(B.cv.x, 0, B.cv.z));
        B.walk.go(clampf(sp / 1.25f, 0, 1.4f), 7, dt);
        B.gnd.go(minf(B.f[0].A.y, B.f[1].A.y) * .6f + maxf(B.f[0].A.y, B.f[1].A.y) * .4f, 7, dt);
        float cap = B.gnd.x + STAND_H - B.crouch.x - .006f * B.postLean.x -
                    .020f * B.walk.x *
                        sstep(.3f, .8f,
                              fabsf(dot(B.cv, R)) /
                                  maxf(sp, .1f));  // side steps spread the legs: slightly lower stance
        // walking: the pelvis vaults over the stance leg, lowest in double support. The arc is known from the
        // step cycle, so it is tracked with feed-forward
        float ww = sstep(.10f, .9f, B.walk.x) *
                   (1 - .9f * sstep(.3f, .8f, fabsf(dot(B.cv, R)) / maxf(sp, .1f))),
              st = sp * B.Tstep, D0 = BOB * st * st / (8 * B.legL),
              D = D0 / sqrtf(sqrtf(1 + D0 * D0 * D0 * D0 / (.055f * .055f * .055f * .055f))), gp0 = 0;
        (void)gp0;
        if (!B.stepped)
            B.gph = B.stepPhase();
        else {
            B.gph += dt / B.Tstep;
            float e = B.stepPhase() - B.gph;
            e -= roundf(e);
            B.gph += e * (1 - expf(-18 * dt));
            if (B.gph > 1)
                B.gph -= 1;
        }
        float ph = B.gph + .055f / B.Tstep;
        auto arc = [&](float p) { return ww * (D * (.5f + .5f * cosf(2 * PI * (p - .06f))) + .005f); };
        float ob = B.bob.v;
        B.bob.go(-arc(ph), 45, dt);
        bobA = (B.bob.v - ob) / dt;
        B.yTD = cap - arc(0);
        float yt = cap;
        const float Lm = B.legL * .9985f,
                    LA = .12f;  // every support leg must still reach the ground LA s ahead (the lag of yref);
                                // a leg that lands later leaves time for a gentle descent
        for (int i = 0; i < 2; i++) {
            Foot& k = B.f[i];
            V3 hip = B.hipOf(i), a;
            float ex = 0, tl = LA;
            V3 fd = v3(-sinf(k.yaw), 0, -cosf(k.yaw));
            if (k.sw) {
                if (k.t < .5f * dt)
                    continue;
                float rem = k.T - k.t;
                tl = maxf(rem, LA);
                ex = 1.1f * (tl - LA) * (tl - LA);
                a = k.land;
                a.y = terrainHeight(a.x, a.z) + bh(B_foot_l).y + .012f;
                hip += B.cv * rem;
            } else {
                if (B.stepped && i != B.lastSw && B.swi < 0)
                    tl = clampf(.2f * B.Tstep - B.ds, 0, LA);
                hip += (B.cv + cross(v3(0, B.psiv, 0), hip - B.pel)) * tl;
                a = B.reachAnkle(k, hip, dot(B.cv, fd));
            }
            float dx = hip.x - a.x, dz = hip.z - a.z;
            float yl = a.y + sqrtf(maxf(.05f, Lm * Lm - dx * dx - dz * dz)) + .0105f + ex +
                       arc(ph + (tl - .055f) / B.Tstep);
            float d = yl - yt;
            yt = d > .016f ? yt : (d < -.016f ? yl : yt - (.016f - d) * (.016f - d) / .064f);
        }
        B.yref.go(yt, B.crouch.x > .02f ? 8 : 20, dt);
    }
    if (B.mode == M_STAND)
        B.Fleg =
            clampf(MASS * (g + bobA + 165 * (B.yref.x + B.bob.x - B.py) + 25 * (B.yref.v + B.bob.v - B.pyv)),
                   .12f * Mg, 2300);
    B.pyv += ((B.Fseat + B.Fleg) / MASS - g) * dt;
    B.py += B.pyv * dt;
    // --- horizontal CoM dynamics
    V3 acc;
    float h = maxf(B.comH, .5f);
    V3 vcmd;
    if (B.mode == M_STAND) {
        vcmd = user;
        bool asw = false;
        if (!move && B.assist) {
            V3 d = B.aPos - B.com;
            d.y = 0;
            float l = len(d);
            vcmd = l > .012f ? d * (minf(.80f, 2.4f * l) / l) : V3();
            if (G.act == 2 && G.sub == 1)
                vcmd = d * 3.2f + v3(G.door.v * sstep(0, .08f, fabsf(d.x) + fabsf(G.door.v) * .2f), 0, 0);
            if (len(vcmd) > .9f)
                vcmd = nrm(vcmd) * .9f;
            asw = true;
        }
        float sp = len(v3(B.cv.x, 0, B.cv.z));
        if (len(vcmd) < .05f && sp < .22f && !B.f[0].sw && !B.f[1].sw) {
            V3 c = mid + F * .045f;
            V3 d = c - B.com;
            d.y = 0;
            float t = (float)G.time;
            V3 sway = R * (.005f * sinf(t * .83f) + .003f * sinf(t * 1.71f + 1)) +
                      F * (.004f * sinf(t * .67f + 2) + .003f * sinf(t * 1.37f));
            acc = (d + sway) * 9 - B.cv * 6.2f;
            vcmd = V3();
        } else {
            acc = (vcmd - B.cv) * (asw ? 5.5f : 4.6f);
            acc.y = 0;
        }
        float al2 = len(acc), mx = 1.9f + 1.1f * sstep(.25f, .95f, sp) + .6f * sstep(1.2f, 1.6f, sp);
        if (al2 > mx)
            acc = acc * (mx / al2);
        B.Fgrf = acc * MASS;
    } else {  // sagittal: cushion friction holds the pelvis, the feet can only push from inside their own
              // support
        float co = B.offset();
        float pu = cu - co;
        float pv = vu - (co - B.cOff) / dt;
        float au = dot(v3(0, 0, B.anchor), F);
        if (F.z > -.8f)
            au = pu;
        float ff = clampf(-45000 * (pu - au) - 3700 * (pv - 0), -.75f * B.Fseat, .75f * B.Fseat);
        float ct = am + .028f + .019f * sstep(.5f, .95f, r);
        if (B.mode == M_SIT)
            ct = am - .025f - .015f * (1 - r);
        float fa = 0;
        if (al > .02f) {
            float want = MASS * (16 * (ct - cu) - 7.2f * vu) - ff;
            float lo = B.Fleg * (cu - (am + BL + .05f)) / h, hi = B.Fleg * (cu - (am - HB)) / h;
            fa = clampf(want, lo, hi) * al;
        }
        acc = F * ((ff + fa) / MASS);
        B.copU = cu - h * (fa) / maxf(B.Fleg, 1);
        float lx = dot(B.com, R), mxl = B.Fseat > 100 && al < .5f ? dot(v3(B.seatX, 0, 0), R) : dot(mid, R);
        acc += R * (20 * (mxl - lx) - 9 * dot(B.cv, R));
        B.Fgrf = acc * MASS;
    }
    B.cv += acc * dt;
    B.cv.y = 0;
    B.com += B.cv * dt;
    B.com.y = 0;
    // --- heading
    float want = B.psi;
    if (B.mode == M_STAND) {
        float gz = B.cy.x;
        float e = gz - B.psi;
        if (B.aYawOn && !move) {
            float t = B.aYaw + 2 * PI * roundf((B.psi - B.aYaw) / (2 * PI));
            want = t;
        } else if (move) {
            want = gz;
        } else if (B.crouch.x > .10f) {
        } else {
            if (fabsf(e) > 50 * DEG)
                B.turning = true;
            if (fabsf(e) < 6 * DEG)
                B.turning = false;
            if (B.turning)
                want = gz;
        }
    } else
        want = 2 * PI * roundf(B.psi / (2 * PI));
    {
        float w = move ? 6.f : 4.2f;
        float d = B.psi - want;
        float a = -w * w * d - 2 * w * B.psiv;
        a = clampf(a, -16, 16);
        B.psiv = clampf(B.psiv + a * dt, -2.7f, 2.7f);
        {
            float e = 0;
            int n = 0;
            for (int i = 0; i < 2; i++)
                if (!B.f[i].sw) {
                    e += wrapPi(B.psi - B.f[i].yaw);
                    n++;
                }
            if (n)
                e /= n;
            if (e * B.psiv > 0) {
                float vm = .15f + 2.55f * (1 - sstep(.35f, .95f, fabsf(e)));
                if (fabsf(B.psiv) > vm)
                    B.psiv += (B.psiv > 0 ? vm - B.psiv : -vm - B.psiv) * (1 - expf(-20 * dt));
            }
        }
        B.psi += B.psiv * dt;
    }
    F = B.F();
    R = B.Rt();
    // --- body against the world: three discs across the shoulders
    if (B.mode == M_STAND) {  // the head needs room too: it may only close on a surface as fast as it can
                              // still stop, turning, leaning and the panel's own motion included
        V3 e = B.com + B.headO;
        e.y = B.eye.y;
        for (int j = 0; j <= NBOX; j++) {
            const Box& K = j < NBOX ? BOXES[j] : db;
            float w = sstep(e.y - .20f, e.y - .08f, K.hi.y);
            if (w <= 0 || K.lo.y > e.y + .12f)
                continue;
            const float rg = .45f;
            V3 q = e;
            if (!Body::ejectFoot(q, rg, K, B.com))
                continue;
            V3 d = q - e;
            d.y = 0;
            float l = len(d);
            if (l < 1e-5f)
                continue;
            V3 n = d * (1 / l);
            float gap = rg - l - HEAD_R;
            float vn = dot(B.cv + B.headV, n) - (j == NBOX ? G.door.v * n.x : 0),
                  lim = -maxf(gap * 5.5f, -.45f);
            if (vn < lim)
                B.cv += n * ((lim - vn) * .35f * w);
        }
    }
    B.doorPush = 0;
    if (B.mode == M_STAND) {
        for (int k = -1; k <= 1; k++)
            for (int j = 0; j <= NBOX + 1;
                 j++) {  // anticipation: approach speed fades over the last centimetres before a surface
                V3 p = B.com + R * (.130f * k), q = p, n;
                float gap;
                if (j == NBOX + 1) {
                    V3 t = p - TRUNK;
                    t.y = 0;
                    float rr = len(t);
                    if (rr > TRUNK_R + .42f)
                        continue;
                    n = t * (1 / maxf(rr, .01f));
                    gap = rr - TRUNK_R - .14f;
                } else {
                    const Box& K = j < NBOX ? BOXES[j] : db;
                    if (K.lo.y > 1.7f || K.hi.y < .15f || j == BOX_BACK || !pushDisc(q, .42f, K, &n))
                        continue;
                    gap = .28f - len(q - p);
                }
                float vn = dot(B.cv, n), lim = -(.03f + maxf(0, gap) * 6.0f);
                if (vn < lim)
                    B.cv += n * ((lim - vn) * .35f);
            }
        for (int it = 0; it < 3; it++)
            for (int k = -1; k <= 1; k++) {
                V3 p = B.com + R * (.130f * k);
                for (int j = 0; j <= NBOX + 1; j++) {
                    V3 q = p, n;
                    bool hit;
                    if (j == NBOX + 1) {
                        V3 t = q - TRUNK;
                        t.y = 0;
                        float rr = len(t);
                        hit = rr < TRUNK_R + .14f;
                        if (hit) {
                            n = t * (1 / maxf(rr, .01f));
                            q += n * (TRUNK_R + .14f - rr);
                        }
                    } else {
                        const Box& K = j < NBOX ? BOXES[j] : db;
                        if (K.lo.y > 1.7f || K.hi.y < .15f)
                            continue;
                        if (j == BOX_BACK)
                            continue;
                        hit = pushDisc(q, .14f, K, &n);
                    }
                    if (!hit)
                        continue;
                    V3 d = q - p;
                    if (j == NBOX && fabsf(n.x) > .5f) {
                        float vr = (B.cv.x - G.door.v) * n.x;
                        if (vr < 0) {
                            float J = -vr * (MASS * G.P.doorMass / (MASS + G.P.doorMass)) * .5f;
                            B.cv.x += n.x * J / MASS;
                            G.door.v -= n.x * J / G.P.doorMass;
                            if (J > .02f)
                                G.door.stuck = false;
                        }
                        B.doorPush -= n.x * clampf(len(d) * 9000, 0, 260) / 9;
                    }
                    float dl = len(d), vn = dot(B.cv, n),
                          mxd =
                              (maxf(0, -vn) + (j == NBOX ? fabsf(G.door.v) : 0)) * dt + .0018f * dl + .00003f;
                    if (dl > mxd)
                        d = d * (mxd / dl);
                    B.com += d;
                    p += d;
                    if (vn < 0)
                        B.cv -= n * vn;
                }
            }
    }
    // --- feet
    for (int i = 0; i < 2; i++) {
        float s = i ? 1.f : -1.f;
        goals[i] = v3(B.seatX + s * .118f, 0, feetZ);
        if (useGoals && B.mode == M_RISE && fabsf(B.f[i].A.z - feetZ) < .035f)
            goals[i] = B.f[i].A;
        gyw[i] = 2 * PI * roundf(B.psi / (2 * PI)) - s * .10f;
    }
    if (B.mode == M_STAND || useGoals)
        B.stepFeet(db, dt, vcmd, useGoals, goals, gyw, emit);
    else {
        B.ds += dt;
        if (B.swi >= 0)
            B.stepFeet(db, dt, V3(), false, goals, gyw, emit);
    }
    B.rollFeet(dt);
    // --- pelvis from the CoM, sway toward the stance side
    float wl = B.f[1].sw ? 1.f : 0.f, wr = B.f[0].sw ? 1.f : 0.f;
    float sd = clampf(wr - wl, -1, 1);
    float sp = len(v3(B.cv.x, 0, B.cv.z));
    B.sway.go(B.mode == M_STAND ? sd * mixf(.030f, .021f, sstep(.3f, 1.3f, sp)) : 0, 8, dt);
    B.list.go(B.mode == M_STAND ? -sd * .045f * B.walk.x : 0, 9, dt);
    float df = dot(B.f[0].ank - B.f[1].ank, F);
    if (B.mode != M_STAND)
        df = 0;
    B.pyaw.go(-df * .14f, 13, dt);
    B.swing.go(clampf(df * .62f, -.55f, .55f), 10, dt);
    float am2 = dot((B.f[0].ank + B.f[1].ank) * .5f, F);
    float cu2 = dot(B.com, F);
    {
        float raw = clampf(am2 - cu2, -.6f, .6f);
        if (B.mode == M_STAND)
            B.fm.go(raw, 13, dt);
        else
            B.fm.set(raw);
        am2 = cu2 + B.fm.x;
    }
    float pu = (cu2 - Body::cTrunk(B.lean.x) - .20f * am2) / (1 - .20f);
    if (fabsf(am2 - pu) > .6f)
        pu = cu2 - Body::cTrunk(B.lean.x) - .20f * (am2 > pu ? .6f : -.6f);
    B.cOff = cu2 - pu;
    V3 np = B.com + F * (pu - cu2) + R * B.sway.x;
    np.y = B.py + (B.mode == M_STAND ? 0 : 0);
    V3 op = B.pel;
    B.pel = np;
    B.pelvisPose();
    B.enforceReach(dt);
    B.pelV = (B.pel - op) * (1 / dt);
    B.loadUpdate(dt);
}
static void upper(float dt) {
    Body& B = G.B;
    float t = (float)G.time;
    V3 F = B.F(), R = B.Rt();
    (void)F;
    // legs
    B.stretch = 0;
    for (int i = 0; i < 2; i++) {
        int T = i ? B_thigh_r : B_thigh_l, C = i ? B_calf_r : B_calf_l, Fo = i ? B_foot_r : B_foot_l,
            Ba = i ? B_ball_r : B_ball_l;
        V3 hip = B.hipOf(i);
        Foot& k = B.f[i];
        V3 fd = rot(ry(k.yaw), v3(0, 0, -1));
        float seat = 1 - sstep(.55f, .9f, B.py);
        V3 pole = B.F() * 1.0f + fd * .6f + R * ((i ? 1.f : -1.f) * (.10f + .10f * seat));
        if (B.mode != M_STAND)
            pole += v3(0, .8f * seat, 0);
        V3 mid;
        Xf u, l;
        Body::limb(hip, B.swingAnkle(i, hip), pole, T, C, Fo, u, l, mid, B.kneeFlex[i]);
        B.S[T] = u;
        B.S[C] = l;
        B.stretch = maxf(B.stretch, k.sw ? 0 : len(k.ank - hip) - B.legL);
        V3 e = apply(l, bh(Fo));
        B.S[Fo].q = k.R;
        B.S[Fo].p = e - rot(k.R, bh(Fo));
        Q br = k.R * rx(k.toe);
        B.setB(Ba, nrm(br));
    }
    // trunk
    float camY = B.cy.x + B.ay.x, camP = B.cp.x + B.ap.x;
    float rel = camY - B.psi;
    float ar = fabsf(rel);
    if (ar > .8f)
        ar = .8f + .6f * tanhf((ar - .8f) / .6f); /* the spine runs out of twist gradually */
    float chestYaw = (rel < 0 ? -ar : ar) * .24f - B.pyaw.x * .8f;
    B.S[B_pelvis] = B.S[B_pelvis];
    Q pr = B.S[B_pelvis].q;
    float br = B.vol;
    Q cr = ry(B.psi + chestYaw) * rz(-B.list.x * .35f + .004f * sinf(t * .31f)) * rx(-B.lean.x + .030f * br);
    B.chestR = cr;
    V3 q = qlog(conj(pr) * cr);
    B.setB(B_spine_01, nrm(pr * qexp(q * .34f)));
    B.setB(B_spine_02, nrm(pr * qexp(q * .68f)));
    B.setB(B_spine_03, cr);
    // head follows the gaze, the eyes take the rest
    B.hy.go(clampf(rel - chestYaw, -1.18f, 1.18f) * .93f, 11, dt);
    B.hp.go(clampf(camP * .74f, -.98f, .62f), 11, dt);
    Q hr = ry(B.psi + chestYaw + B.hy.x) * rx(B.hp.x) * rz(.010f * sinf(t * .23f + 1));
    Q nk = slerp(cr, hr, .45f);
    B.setB(B_neck_01, nk);
    B.setB(B_head, hr);
    // shoulders, arms
    for (int s = 0; s < 2; s++) {
        int C = s ? B_clavicle_r : B_clavicle_l;
        float sg = s ? 1.f : -1.f;
        HandS& H = B.h[s];
        V3 rest = apply(B.S[B_spine_03], bh(s ? B_upperarm_r : B_upperarm_l));
        V3 d = irot(cr, H.w - rest);
        float el = clampf((d.y + .12f) * .75f, 0, .32f) + .028f * br;
        float pro = clampf((-d.z - .22f) * .75f, 0, .24f) * sstep(.36f, .50f, len(d));
        el += sstep(.44f, .52f, len(d)) * .05f * (d.y > -.3f ? 1 : 0);
        Q c = cr * rz(sg * el) * ry(sg * pro);
        B.setB(C, c);
        B.shoulder[s] = apply(B.S[C], bh(s ? B_upperarm_r : B_upperarm_l));
    }
    {
        for (int k = 0; k < 2; k++) {
            V3 v = (B.shoulder[k] - B.shP[k]) * (1 / dt);
            if (G.steps < 3)
                v = V3();
            V3 a = (v - B.shV[k]) * (1 / dt);
            if (G.steps < 4)
                a = V3();
            B.shA[k] += (a - B.shA[k]) * (1 - expf(-22 * dt));
            B.shV[k] = v;
            B.shP[k] = B.shoulder[k];
        }
        int s = G.hand;  // a carried mug hangs from the wrist: it lags behind the shoulder and swings back
        float fa = dot(B.shA[s], B.F()), la = dot(B.shA[s], R) + (s ? -.30f : .30f) * B.shA[s].y;
        const float w = 2 * PI * 1.9f;
        float in[2] = {-fa * .026f, -la * .026f};
        for (int k = 0; k < 2; k++) {
            float g = clampf(in[k], -.050f, .050f);
            B.mtv[k] += (w * w * (g - B.mt2[k]) - 2 * .38f * w * B.mtv[k]) * dt;
            B.mt2[k] += B.mtv[k] * dt;
        }
    }
    armWalls(dt);
    for (int s = 0; s < 2; s++) {
        HandS& H = B.h[s];
        HandT T = handTarget(s, H.b);
        if (H.fresh) {
            H.fresh = false;
            V3 tv = (T.w - H.tw) * (1 / dt), to = qlog(T.R * conj(H.tR)) * (1 / dt);
            if (H.b == H_MUG) {
            } else if (len(tv) < 4) {
                H.off.v = H.rawV - tv;
                H.roff.v = H.om - to;
            }
        } /* the new target's own speed is known one step after the switch */
        H.off.step(dt);
        H.roff.step(dt);
        H.poff.step(dt);
        bool fixed = (H.b == H_HANDLE && G.door.grip);
        for (int k = 0; k < 3; k++) {
            float w = 2 * PI * (8.2f + k * .9f + s * .5f);
            float &x = B.trem[s][k], &v = B.tremv[s][k];
            v += (G.rng.n() * 36.f / sqrtf(dt) * .11f - 2 * .08f * w * v - w * w * x) * dt;
            x += v * dt;
        }
        V3 tr = v3(B.trem[s][0], B.trem[s][1], B.trem[s][2]) *
                (.00042f * (fixed || T.track == 2 ? .12f : 1) * G.P.motion);
        V3 w = T.w + H.off.d + tr;
        if (H.arcT > 0) {
            H.arcT -= dt;
            float q = clampf(H.arcT / H.arcN, 0, 1), e = q * (1 - q);
            w = w + H.arc * (64 * e * e * e);
        }
        H.rawV = (w - H.raw) * (1 / dt);
        H.raw = w;
        if (H.b == H_CARRY || H.b == H_PLACE) {
            V3 q = w - H.w;
            if (len(q) < .03f) {
                T.ta += q;
                T.tb += q;
            }
        } /* the mug comes along with the hand */
        Q Rr = nrm(qexp(H.roff.d + tr * 6) * T.R);
        V3 pole = nrm(nrm(T.pole) + H.poff.d);
        H.share.go(T.share, 6, dt);
        // self clearance: keep the wrist outside the trunk
        V3 dv = w - B.shoulder[s];
        float l = len(dv), a = .965f * L_ARM, rg = .034f * L_ARM;
        if (l > a) {
            float l2 = a + rg * (1 - expf(-(l - a) / rg));
            w = B.shoulder[s] + dv * (l2 / l);
            l = l2;
        }
        H.reach = l;
        V3 ov = H.v;
        H.v = (w - H.w) * (1 / dt);
        (void)ov;
        H.om = qlog(Rr * conj(H.R)) * (1 / dt);
        H.w = w;
        H.R = Rr;
        H.pole = pole;
        H.sat = H.off.T <= 0;
        B.armIK(s, w, Rr, pole, H.share.x);
        if (H.b != H_HANDLE || G.door.grip) {
        }
        B.fingers(s, T, dt, Rr, w);
        for (int k = 0; k < 5; k++) {
            B.ou[s][k] += -B.ou[s][k] * .9f * dt + G.rng.n() * .075f * sqrtf(dt);
        }
    }
    // watch hands: clockwise seen from outside the crystal
    {
        float ws = fmodf(G.watch0 + (float)G.time, 43200.f);
        V3 n = v3(WATCH_NORMAL);
        Q q = B.S[B_lowerarm_l].q;
        float s = floorf(ws * 5) / 5;
        B.setB(B_watch_h, q * axang(n, -2 * PI * ws / 43200));
        B.setB(B_watch_m, q * axang(n, -2 * PI * fmodf(ws, 3600) / 3600));
        B.setB(B_watch_s, q * axang(n, -2 * PI * fmodf(s, 60) / 60));
    }
    // eye and gaze stabilisation: counter-rotate against the residual vertical bob for the fixated distance
    V3 e = apply(B.S[B_head], v3(EYE_BIND));
    if (G.steps < 2) {
        B.eyeSlow = e;
    }
    float k = 1 - expf(-dt / .55f);
    B.eyeSlow.y += (e.y - B.eyeSlow.y) * k;
    float bob = clampf(e.y - B.eyeSlow.y, -.04f, .04f) * B.walk.x;
    B.eye = e;
    {
        V3 o = e - B.com;
        o.y = 0;
        if (G.steps > 1)
            B.headV += ((o - B.headO) * (1 / dt) - B.headV) * (1 - expf(-30 * dt));
        B.headO = o;
    }
    float vor = -atanf(bob / maxf(B.focus, 1.2f));
    B.eyeQ = nrm(ry(camY) * rx(camP + vor));
    B.massCenter(dt);
}
// ------------------------------------------------------------------ held mug follows the hand rigidly; a
// settling offset absorbs the grasp error
static void holdMug(float dt) {
    Mug& M = G.mug;
    if (!M.held)
        return;
    int s = G.hand;
    HandS& H = G.B.h[s];
    G.mOff.step(dt);
    G.mROff.step(dt);
    V3 f = v3(0, 0, -1), n = cross(v3(0, 1, 0), f) * (s ? 1.f : -1.f);
    Q cR = Body::handR(s, f, n);
    V3 cc = rot(conj(cR), f * .098f + n * .090f - v3(0, .050f, 0));
    Q cq = conj(cR) * fromCols(-n, v3(0, 1, 0), cross(-n, v3(0, 1, 0)));
    Q oq = M.q;
    V3 ox = M.x;
    M.setBase(H.w + rot(H.R, cc + G.mOff.d), nrm(H.R * qexp(G.mROff.d) * cq));
    M.v = (M.x - ox) * (1 / dt);
    V3 w = qlog(M.q * conj(oq)) * (1 / dt);
    V3 I = M.inertia(G.P.mugMass);
    V3 l = irot(M.q, w);
    M.L = rot(M.q, v3(l.x * I.x, l.y * I.y, l.z * I.z));
}
static int bodyCaps(Capsule* c) {
    Body& B = G.B;
    auto J = [&](int b) { return apply(B.S[b], bh(b)); };
    int n = 0;
    V3 F = B.F() * .02f;
    c[n++] = {J(B_spine_01) + F, J(B_spine_03) + F, .145f};
    c[n++] = {J(B_spine_03) + F, J(B_neck_01), .135f};
    c[n++] = {J(B_head) + F * 2, J(B_head) + F * 2 + v3(0, .09f, 0), .10f};
    for (int s = 0; s < 2; s++) {
        c[n++] = {J(s ? B_upperarm_r : B_upperarm_l), J(s ? B_lowerarm_r : B_lowerarm_l), .050f};
        c[n++] = {J(s ? B_lowerarm_r : B_lowerarm_l), J(s ? B_hand_r : B_hand_l), .040f};
        int m = s ? B_middle_01_r : B_middle_01_l;
        c[n++] = {J(s ? B_hand_r : B_hand_l), J(m + 1), .032f};
        c[n++] = {J(s ? B_thigh_r : B_thigh_l), J(s ? B_calf_r : B_calf_l), .085f};
        c[n++] = {J(s ? B_calf_r : B_calf_l), J(s ? B_foot_r : B_foot_l), .055f};
    }
    return n;
}
static int legCaps() {
    Body& B = G.B;
    auto set = [&](int i, V3 a, V3 b, float r) {
        MoveCap& c = G.legs[i];
        c.a0 = G.legsOn ? c.a1 : a;
        c.b0 = G.legsOn ? c.b1 : b;
        c.a1 = a;
        c.b1 = b;
        c.r = r;
    };
    int n = 0;
    for (int s = 0; s < 2; s++) {
        int F = s ? B_foot_r : B_foot_l, T = s ? B_ball_r : B_ball_l, C = s ? B_calf_r : B_calf_l;
        float x = s ? .186f : -.186f;
        const Xf &f = B.S[F], &t = B.S[T], &c = B.S[C];
        set(n++, apply(f, v3(x, .045f, .004f)), apply(f, v3(x, .040f, -.110f)), .056f);
        set(n++, apply(t, v3(x, .035f, -.135f)), apply(t, v3(x, .030f, -.182f)), .044f);
        V3 an = bh(F) + v3(0, 0, .006f), kn = bh(C) + v3(0, 0, .008f);
        set(n++, apply(c, an), apply(c, mix(an, kn, .35f)), .074f);
        set(n++, apply(c, mix(an, kn, .35f)), apply(c, kn), .070f);
    }
    G.legsOn = true;
    return n;
}
static V3 fingerPad(int s) {
    HandS& H = G.B.h[s];
    V3 f, n;
    Body::handBind(s, f, n);
    return H.w + rot(H.R, f * .150f + n * .030f);
}
static void branches(const Capsule* c, int nc, float dt) {
    for (int i = 0; i < NBRANCH; i++) {
        Branch& b = G.br[i];
        float was = b.contact;
        b.contact = 0;
        if (G.act == 4 && G.sub == 1 && G.branch == i) {
            V3 p = fingerPad(1);
            V3 f = (p - b.tip(i)) * 60 - b.v * .35f;
            float l = len(f);
            if (l > 2.5f)
                f = f * (2.5f / l);
            b.fext += f;
            b.contact = 1;
        }
        V3 T = b.tip(i);
        if (fabsf(T.x - G.B.com.x) < 1.4f && fabsf(T.z - G.B.com.z) < 1.4f)
            for (int k = 0; k < nc; k++) {
                if (b.contact && (k == 9 || k == 10 || k == 11))
                    continue;
                for (int j = 0; j < 3; j++) {
                    float s = 1 - .2f * j;
                    V3 p = b.at(i, s);
                    V3 q = closestSeg(c[k].a, c[k].b, p);
                    V3 d = p - q;
                    float l = len(d), R = c[k].r + .012f;
                    if (l < R && l > 1e-4f) {
                        b.fext += (d * (1 / l)) * (s * 140 * (R - l)) - b.v * .25f;
                        b.contact = 1;
                    }
                }
            }
        if (b.contact && !was)
            emit(6, 3, T, clampf(.3f + len(b.v), 0, 1));
        b.step(i, G.P, G.ph, dt);
    }
}
static void focus(float dt) {
    Body& B = G.B;
    V3 o = B.eye, d = rot(B.eyeQ, v3(0, 0, -1));
    float t = 60;
    if (G.watch)
        t = len(apply(B.S[B_lowerarm_l], bh(B_watch_m)) - o);
    else if (G.show)
        t = len((B.h[0].w + B.h[1].w) * .5f - o);
    else if (G.mug.held && G.inspect)
        t = len(G.mug.x - o);
    else {
        for (int k = 0; k < NBOX; k++) {
            if (k == 6)
                continue;
            float a = .05f, b = t;
            const Box& X = BOXES[k];
            const float *O = &o.x, *D = &d.x, *l = &X.lo.x, *h = &X.hi.x;
            bool ok = true;
            for (int i = 0; i < 3 && ok; i++) {
                if (fabsf(D[i]) < 1e-6f) {
                    if (O[i] < l[i] || O[i] > h[i])
                        ok = false;
                } else {
                    float u = (l[i] - O[i]) / D[i], v = (h[i] - O[i]) / D[i];
                    if (u > v) {
                        float q = u;
                        u = v;
                        v = q;
                    }
                    a = maxf(a, u);
                    b = minf(b, v);
                    if (a > b)
                        ok = false;
                }
            }
            if (ok && a > .06f)
                t = minf(t, a);
        }
        if (d.y < -.02f)
            t = minf(t, (o.y + .03f) / -d.y);
        for (int i = 0; i < NBRANCH; i++) {
            V3 p = G.br[i].tip(i) - o;
            float a = dot(p, d);
            if (a > .1f && a < t && len(p - d * a) < .06f + .02f * a)
                t = a;
        }
        V3 m = G.mug.x - o;
        float a = dot(m, d);
        if (a > .1f && a < t && len(m - d * a) < .05f)
            t = a;
    }
    float g = 1 / clampf(t, .18f, 60), c = 1 / B.focus;
    c += (g - c) * (1 - expf(-dt * (g > c ? 5.0f : 4.0f)));
    B.focus = 1 / c;
}
// ------------------------------------------------------------------ the cinematic only produces buttons and
// look deltas
static uint32_t cinematic(float dt, Input& I) {
    Cine& C = G.cine;
    Body& B = G.B;
    float t = C.t;
    C.t += dt;
    uint32_t b = 0;
    V3 tgt = v3(-1.2f, 1.15f, -9);
    float rate = 2.2f;
    auto J = [&](int k) { return apply(B.S[k], bh(k)); };
    V3 A = B.com;
    I.scale = .80f;
    bool walk = false;
    V3 wp;
    float o1 = clampf(G.door.s - .05f, .3f, 2.8f), cx = -3.0f + minf(o1 * .5f, .62f);
    static const V3 W0[] = {{-2.20f, 0, 3.52f}, {-3.02f, 0, .62f}};
    auto go = [&](V3 w, float r) {
        V3 d = w - A;
        d.y = 0;
        if (len(d) > r) {
            walk = true;
            wp = w;
            return false;
        }
        return true;
    };
    if (t < 5)
        tgt = t < 2.6f ? v3(-1.6f, 1.2f, -9) : v3(-2.7f, 1.9f, -6);
    else if (t < 10) {
        b |= B_HANDS;
        tgt = (J(B_middle_01_l) + J(B_middle_01_r)) * .5f;
    } else if (t < 15) {
        if (t < 14.4f)
            b |= B_WATCH;
        tgt = t < 14.4f ? apply(B.S[B_lowerarm_l], bh(B_watch_m)) : v3(-1.6f, 1.1f, -6);
        if (t > 14.9f)
            C.wp = 0;
    } else if (t < 20) {
        if (B.mode == M_SEAT && t > 15.7f && t < 16.7f && (G.steps & 8))
            b |= B_SIT;
        tgt = v3(-1.7f, 1.0f, -6);
    } else if (t < 27) {
        if (C.wp < 2 && B.mode == M_STAND) {
            if (go(W0[C.wp], C.wp ? .16f : .42f))
                C.wp++;
        }
        tgt = v3(-2.97f, 1.02f, -.6f);
        if (C.wp == 2)
            tgt = handleP(G.door.s);
    } else if (t < 34) {
        if (G.door.s < 1.30f && t < 33.4f && C.wp < 3)
            b |= B_INTERACT;
        else
            C.wp = 3;
        tgt = t < 30.4f ? handleP(G.door.s) : v3(-2.6f, 1.0f, -4.5f);
        if (B.mode == M_STAND && C.wp < 2) {
            go(W0[1], .16f);
            b &= ~B_INTERACT;
            if (!walk)
                C.wp = 2;
        }
        if (t > 33.9f)
            C.wp = 3;
    } else if (t < 40) {
        static const float zz[] = {.42f, -.75f, -1.55f};
        if (C.wp >= 3 && C.wp < 6) {
            V3 w = v3(C.wp == 5 ? -2.15f : cx, 0, zz[C.wp - 3]);
            if (go(w, .20f))
                C.wp++;
        }
        tgt = v3(-2.3f, 1.15f, -6);
    } else if (t < 47) {
        if (C.wp < 6)
            C.wp = 6;
        if (C.wp < 7) {
            if (go(v3(-1.93f, 0, -3.42f), .12f))
                C.wp++;
        }
        tgt = BRANCHES[0].tip;
    } else if (t < 52) {
        b |= B_INTERACT;
        tgt = G.br[0].tip(0);
    } else if (t < 56) {
        tgt = v3(-3.0f, 4.1f, -5.4f);
        rate = 1.3f;
    } else if (t < 60) {
        tgt = v3(-.6f, 1.45f, 1.5f);
        rate = 1.7f;
    } else {
        C.on = false;
        return 0;
    }
    if (walk) {
        V3 d = wp - A;
        tgt = v3(wp.x + d.x * 2.f, B.eye.y - .16f * (len(d) * 3), wp.z + d.z * 2.f);
        tgt.y = maxf(tgt.y, .3f);
        b |= B_FWD;
        if (len(d) < .45f)
            I.scale = .55f;
    }
    V3 d = tgt - B.eye;
    float yaw = atan2f(-d.x, -d.z), pit = atan2f(d.y, sqrtf(d.x * d.x + d.z * d.z));
    C.drift[0] = .010f * sinf(t * .9f) + .006f * sinf(t * 2.3f);
    C.drift[1] = .007f * sinf(t * .7f + 1);
    float ey = wrapPi(yaw + C.drift[0] - B.gy),
          ep = pit + C.drift[1] - B.gp;  // smooth pursuit with bounded head speed
    float w = 5.2f;
    C.yv += clampf(w * w * ey - 2 * w * C.yv, -9, 9) * dt;
    C.pv += clampf(w * w * ep - 2 * w * C.pv, -9, 9) * dt;
    C.yv = clampf(C.yv, -rate, rate);
    C.pv = clampf(C.pv, -rate, rate);
    I.dy = C.yv * dt;
    I.dp = C.pv * dt;
    if (walk && fabsf(ey) > .75f) {
        b &= ~B_FWD;
    }
    return b;
}
static void step() {
    const float dt = DT;
    Body& B = G.B;
    Input I;
    uint32_t btn = G.held;
    I.dy = G.dy;
    I.dp = G.dp;
    if (G.cine.on && (btn || fabsf(G.dy) + fabsf(G.dp) > 1e-6f))
        G.cine.on = false;
    if (G.cine.on) {
        btn = cinematic(dt, I);
    }
    G.dy = G.dp = 0;
    uint32_t edge = btn & ~G.prev;
    G.prev = btn;
    // wind: slow wandering of the mean, turbulence clock, advection of the pattern
    G.gustT += dt;
    float gw = G.P.wind * (1 + .22f * sinf(G.gustT * .11f) + .15f * sinf(G.gustT * .047f + 1.3f));
    G.ph[2] += (gw - G.ph[2]) * (1 - expf(-dt * .5f));
    G.ph[0] = fmodf(G.ph[0] + WIND_DX * G.ph[2] * .8f * dt, 64);
    G.ph[1] = fmodf(G.ph[1] + WIND_DZ * G.ph[2] * .8f * dt, 64);
    G.ph[3] = fmodf(G.ph[3] + dt, 64);
    B.gy += I.dy;
    B.gp = clampf(B.gp + I.dp, -1.38f, 1.30f);
    if (B.mode != M_STAND) {
        float c = 2 * PI * roundf(B.psi / (2 * PI));
        B.gy = clampf(B.gy, c - 1.9f, c + 1.9f);
    }
    B.cy.go(B.gy, 38, dt);
    B.cp.go(B.gp, 38, dt);
    float fx = (btn & B_RIGHT ? 1.f : 0) - (btn & B_LEFT ? 1.f : 0),
          fz = (btn & B_FWD ? 1.f : 0) - (btn & B_BACK ? 1.f : 0);
    float cy = cosf(B.cy.x), sy = sinf(B.cy.x);
    V3 u = v3(-sy, 0, -cy) * (fz * (fz > 0 ? ((btn & B_FAST) ? 1.8f : 1.25f) : .80f)) +
           v3(cy, 0, -sy) * (fx * .74f);
    float ul = len(u), mx = (btn & B_FAST) && fz > 0 ? 1.8f : 1.25f;
    if (fz <= 0)
        mx = .80f;
    if (ul > mx)
        u = u * (mx / ul);
    u = u * I.scale;
    if (edge & B_SIT && B.mode == M_STAND) {
        bool near = B.com.x > -2.75f && B.com.x < .75f && B.com.z > 2.9f && B.com.z < 4.1f;
        if (G.sitWish)
            G.sitWish = false;
        else if (near && G.act == 0) {
            G.sitWish = true;
            B.seatX = clampf(B.com.x, -1.95f, -.05f);
        }
        edge &= ~B_SIT;
    }
    if (len(u) > .05f)
        G.sitWish = false;
    G.watch = (btn & B_WATCH) && true;
    G.show = (btn & B_HANDS) && !G.watch && G.act != 2 && G.act != 4 && !G.mug.held;
    G.userV[0] = fx;
    G.userV[1] = fz;
    V3 lu = u;
    actions(btn, edge, u, dt);
    if (G.act == 2 && G.sub == 1) {
        lu = v3(-sy, 0, -cy) * (fz * .8f);
    }
    if (G.sitWish) {
        B.assist = true;
        B.aPos = v3(B.seatX, 0, 3.712f);
        B.aYawOn = true;
        B.aYaw = 0;
        V3 d = B.com - B.aPos;
        d.y = 0;
        float fe = 0;
        for (int i = 0; i < 2; i++)
            fe = maxf(fe, fabsf(wrapPi(B.f[i].yaw) - (i ? -.1f : .1f)));
        if (len(d) < .035f && fabsf(wrapPi(B.psi)) < .05f && fabsf(B.psiv) < .1f && B.swi < 0 &&
            len(B.cv) < .06f && fe < .2f) {
            G.sitWish = false;
            B.mode = M_SIT;
            B.mt = 0;
            B.phase = 12;
            B.anchor = SEAT_Z;
            B.pt = 0;
        }
    }
    float v0 = B.pyv;
    V3 cv0 = B.cv;
    lower(edge, G.sitWish ? V3() : lu, dt);
    float pw = maxf(0, B.Fleg * B.pyv) / 75.f * 1.6f + len(B.cv) * len(B.cv) * 1.6f + len(B.cv) * .5f;
    (void)v0;
    (void)cv0;
    G.power += (minf(pw, 9) - G.power) * (1 - expf(-dt / 1.2f));
    B.breathe(dt, G.rng, G.power, emit);
    // door
    float hit = 0;
    G.door.bodyF = B.doorPush;
    bool wasStuck = G.door.stuck;
    if (fabsf(B.doorPush) > 0 && fabsf(G.door.v) > 1e-4f && B.doorPush * G.door.v < 0)
        G.door.bodyF = B.doorPush;
    G.door.step(G.P, dt, G.vDes, &hit);
    if (hit > .015f)
        emit(3, 5, handleP(G.door.s), clampf(hit * 1.3f, 0, 1));
    if (!G.door.stuck) {
        if (wasStuck || G.time - G.lastRoll > .1f) {
            emit(2, 5, handleP(G.door.s), clampf(fabsf(G.door.v), 0, 1));
            G.lastRoll = (float)G.time;
        }
    }
    if (G.door.grip && fabsf(G.door.q - G.door.s) > .02f)
        endAct();
    // hands
    int base = B.mode == M_SEAT ? H_THIGH : (B.mode == M_STAND ? H_HANG : -1);
    if (base < 0) {
        float r = clampf((B.py - .47f) / .47f, 0, 1);
        if (B.mode == M_RISE)
            base = B.phase < 4 ? H_THIGH : (B.phase < 11 ? H_PUSH : H_HANG);
        else
            base = B.phase == 1 && B.lean.x < 20 * DEG ? H_THIGH : (r > .72f ? H_HANG : H_PUSH);
    }
    {
        bool deep = B.mode == M_STAND && B.crouch.g > .16f && B.crouch.x > .13f;
        G.rest = deep || (G.rest && B.mode == M_STAND && B.crouch.x > .11f);
    }
    for (int s = 0; s < 2; s++) {
        int b = base;
        if (G.rest && b == H_HANG)
            b = H_PUSH;
        if (s == 0 && G.watch)
            b = H_WATCH;
        else if (G.show)
            b = H_SHOW;
        bool act = (G.act == 2 && s == 1 && B.h[1].b == H_HANDLE) ||
                   (G.act == 3 && s == G.hand &&
                    (B.h[s].b == H_MUG || B.h[s].b == H_CARRY || B.h[s].b == H_PLACE)) ||
                   (G.act == 4 && s == 1 && B.h[1].b == H_LEAF);
        if (!act)
            setHand(s, b);
    }
    // attention: the gaze is drawn to what the hands do, on top of the user's own look direction
    {
        float gyo = 0, gpo = 0;
        V3 t;
        bool on = false;
        if (G.watch) {
            t = apply(B.S[B_lowerarm_l], bh(B_watch_m));
            on = B.h[0].off.T < .35f;
        } else if (G.show) {
            t = (B.h[0].w + B.h[1].w) * .5f + B.F() * .08f;
            on = true;
        }
        if (on) {
            V3 d = t - B.eye;
            gyo = clampf(wrapPi(atan2f(-d.x, -d.z) - B.cy.x), -1.4f, 1.4f);
            gpo = clampf(atan2f(d.y, sqrtf(d.x * d.x + d.z * d.z)), -1.3f, 1.2f) - B.cp.x;
        }
        if (!on && (G.watch || G.show)) {
            gyo = B.ay.g;
            gpo = B.ap.g;
        }
        B.ay.go(gyo, 5, dt);
        B.ap.go(gpo, 5, dt);
    }
    upper(dt);
    holdMug(dt);
    Capsule caps[16];
    int nc = bodyCaps(caps);
    branches(caps, nc, dt);
    if (G.mug.held) {
    }
    Box db = doorBox(G.door.s);
    bool was = G.mug.asleep;
    int nl = legCaps();
    G.mug.step(G.P, db, G.door.v, G.legs, nl, dt);
    if (!was && !G.mug.held && G.mug.impact > .12f)
        emit(5, 4, G.mug.x, clampf(G.mug.impact / 3.5f, 0.02f, 1));
    for (int w = 0; w < 2; w++) {
        bool near = fabsf(B.com.x - (w ? 3.42f : -3.42f)) < 1.3f && B.com.z < 1.3f && B.com.z > -1.f;
        G.cur[w].step(w, G.P, G.ph, G.door.s, caps, near ? nc : 0, db, dt);
        if (G.cur[w].touch > .25f && G.time - G.curtainEv > .35f) {
            emit(8, 6, G.cur[w].p[CX * 20 + CX / 2], clampf(G.cur[w].touch, 0, 1));
            G.curtainEv = (float)G.time;
        }
    }
    // cushions
    float comp = maxf(0, SEAT_TOP - (B.pel.y - ISCH));
    if (B.pel.z < 3.83f || B.mode == M_STAND)
        comp = 0;
    B.cush[0] = clampf(comp, 0, .14f);
    B.cushP[0] = v3(B.pel.x, SEAT_TOP, B.pel.z + .03f);
    for (int i = 0; i < 2; i++) {
        V3 hip = B.hipOf(i), kn = apply(B.S[i ? B_thigh_r : B_thigh_l], bh(i ? B_calf_r : B_calf_l));
        V3 p = mix(hip, kn, .45f);
        B.cush[1 + i] = p.z > 3.86f && B.mode != M_STAND ? clampf(SEAT_TOP - (p.y - .088f), 0, .10f) : 0;
        B.cushP[1 + i] = v3(p.x, SEAT_TOP, p.z);
    }
    focus(dt);
    G.time += 1.0 / 120.0;
    G.steps++;
}
static void capture(Frame& f) {
    Body& B = G.B;
    RenderState& r = f.r;
    for (int i = 0; i < NBONES; i++)
        f.bone[i] = B.S[i];
    memcpy(r.eyePos, &B.eye, 12);
    memcpy(r.eyeQuat, &B.eyeQ, 16);
    r.doorS = G.door.s;
    r.doorV = G.door.v;
    V3 m = G.mug.base();
    memcpy(r.mugPos, &m, 12);
    memcpy(r.mugQuat, &G.mug.q, 16);
    r.watchSeconds = fmodf(G.watch0 + (float)G.time, 86400.f);
    r.breath = B.vol;
    memcpy(r.cushion, B.cush, 12);
    memcpy(r.cushionPos, B.cushP, 36);
    r.windDir[0] = WIND_DX;
    r.windDir[1] = WIND_DZ;
    float u[3];
    windAt(TRUNK.x, 2.5f, TRUNK.z, G.ph, u);
    r.windSpeed = len(v3(u));
    memcpy(r.gustPhase, G.ph, 16);
    for (int i = 0; i < NBRANCH; i++) {
        float* o = r.branch[i];
        memcpy(o, &G.br[i].d, 12);
        o[3] = G.br[i].tw;
        memcpy(o + 4, &G.br[i].v, 12);
        o[7] = G.br[i].contact;
    }
    r.focusDist = B.focus;
    r.simTime = (float)G.time;
    r.mode = B.mode;
    r.action = G.act ? G.act : (G.watch ? 1u : (G.show ? 5u : 0u));
    r.contextAction = context();
    r.eventCount = G.nev;
    r.cineTime = G.cine.on ? G.cine.t : -1;
    r.standPhase = B.phase;
    r.footLoad[0] = B.f[0].load;
    r.footLoad[1] = B.f[1].load;
    r.grip = G.door.handF;
    for (int w = 0; w < 2; w++)
        memcpy(f.cloth[w], G.cur[w].p, sizeof G.cur[w].p);
}
static void publish(float t) {
    Frame &a = G.a, &b = G.b;
    RenderState& o = OUT;
    RenderState &p = a.r, &q = b.r;
    o = q;
    auto L = [&](float* d, const float* x, const float* y, int n) {
        for (int i = 0; i < n; i++)
            d[i] = x[i] + (y[i] - x[i]) * t;
    };
    L(o.eyePos, p.eyePos, q.eyePos, 3);
    Q e = nlerp(q4(p.eyeQuat[0], p.eyeQuat[1], p.eyeQuat[2], p.eyeQuat[3]),
                q4(q.eyeQuat[0], q.eyeQuat[1], q.eyeQuat[2], q.eyeQuat[3]), t);
    memcpy(o.eyeQuat, &e, 16);
    L(&o.doorS, &p.doorS, &q.doorS, 2);
    L(o.mugPos, p.mugPos, q.mugPos, 3);
    e = nlerp(q4(p.mugQuat[0], p.mugQuat[1], p.mugQuat[2], p.mugQuat[3]),
              q4(q.mugQuat[0], q.mugQuat[1], q.mugQuat[2], q.mugQuat[3]), t);
    memcpy(o.mugQuat, &e, 16);
    if (q.watchSeconds > p.watchSeconds)
        L(&o.watchSeconds, &p.watchSeconds, &q.watchSeconds, 1);
    L(&o.breath, &p.breath, &q.breath, 1 + 3 + 9);
    L(&o.windSpeed, &p.windSpeed, &q.windSpeed, 1);
    for (int i = 0; i < 4; i++) {
        float x = p.gustPhase[i], y = q.gustPhase[i];
        if (i != 2) {
            if (y < x - 32)
                y += 64;
            if (y > x + 32)
                y -= 64;
        }
        x += (y - x) * t;
        if (i != 2) {
            if (x >= 64)
                x -= 64;
            if (x < 0)
                x += 64;
        }
        o.gustPhase[i] = x;
    }
    for (int i = 0; i < NBRANCH; i++)
        L(o.branch[i], p.branch[i], q.branch[i], 7);
    L(&o.focusDist, &p.focusDist, &q.focusDist, 1);
    L(&o.simTime, &p.simTime, &q.simTime, 1);
    L(o.footLoad, p.footLoad, q.footLoad, 2);
    o.eventCount = G.nev;
    for (int i = 0; i < MAX_BONES; i++) {
        float* m = o.bone[i];
        if (i >= NBONES) {
            memset(m, 0, 64);
            m[0] = m[5] = m[10] = m[15] = 1;
            continue;
        }
        Q r = nlerp(a.bone[i].q, b.bone[i].q, t);
        V3 h = bh(i);
        V3 w = mix(apply(a.bone[i], h), apply(b.bone[i], h), t);
        V3 P = w - rot(r, h);
        V3 X = rot(r, v3(1, 0, 0)), Y = rot(r, v3(0, 1, 0)), Z = rot(r, v3(0, 0, 1));
        m[0] = X.x;
        m[1] = X.y;
        m[2] = X.z;
        m[3] = 0;
        m[4] = Y.x;
        m[5] = Y.y;
        m[6] = Y.z;
        m[7] = 0;
        m[8] = Z.x;
        m[9] = Z.y;
        m[10] = Z.z;
        m[11] = 0;
        m[12] = P.x;
        m[13] = P.y;
        m[14] = P.z;
        m[15] = 1;
    }
    for (int w = 0; w < 2; w++)
        for (int k = 0; k < CX * CY; k++) {
            V3 x = mix(a.cloth[w][k], b.cloth[w][k], t);
            memcpy(&CURT[w][k * 3], &x, 12);
        }
}
// ------------------------------------------------------------------ API
API void sim_init(uint32_t seed) {
    G = Sim();
    G.size = sizeof(Sim);
    G.rng.s = seed * 2654435761u + 0x9E3779B9u;
    if (!G.rng.s)
        G.rng.s = 1;
    G.ph[0] = G.rng.f() * 64;
    G.ph[1] = G.rng.f() * 64;
    G.ph[3] = G.rng.f() * 64;
    G.gustT = G.rng.f() * 200;
    G.ph[2] = G.P.wind;
    G.B.init();
    G.mug.setBase(v3(-.62f, .3601f, 3.12f), q4(0, 0, 0, 1));
    G.cur[0].init(0);
    G.cur[1].init(1);
    Body& B = G.B;
    B.pelvisPose();
    for (int i = 1; i < NBONES; i++)
        B.setB(i, q4(0, 0, 0, 1));
    for (int s = 0; s < 2; s++) {
        B.shoulder[s] = apply(B.S[B_spine_03], bh(s ? B_upperarm_r : B_upperarm_l));
        B.h[s].w = B.h[s].raw = B.shoulder[s] - v3(0, .4f, .1f);
        B.h[s].pole = v3(0, -1, 0);
    }
    B.eye = v3(B.pel.x, 1.17f, B.pel.z);
    double ws = G.time;
    for (int k = 0; k < 240; k++) {
        for (int s = 0; s < 2; s++) {
            HandS& H = B.h[s];
            H.off = H.roff = H.poff = Chan();
        }
        step();
        if (k < 200)
            for (int w = 0; w < 2; w++)
                for (int q = 0; q < 3; q++) {
                    Box db = doorBox(0);
                    G.cur[w].step(w, G.P, G.ph, 0, nullptr, 0, db, DT);
                }
    }
    G.time = ws;
    G.steps = 0;
    G.nev = 0;
    B.eyeSlow = B.eye;
    G.cine = Cine();
    G.lastRoll = 0;
    G.curtainEv = 0;
    B.mt = 0;
    capture(G.a);
    G.b = G.a;
    publish(1);
}
API void sim_input(uint32_t buttons, float yawDelta, float pitchDelta) {
    G.held = buttons;
    if (isfinite(yawDelta))
        G.dy += yawDelta;
    if (isfinite(pitchDelta))
        G.dp += pitchDelta;
}
API void sim_advance(double dt) {
    G.nev = 0;
    if (!(dt > 0))
        dt = 0;
    if (dt > .25)
        dt = .25;
    G.acc += dt;
    const double h = 1.0 / 120.0;
    int n = 0;
    for (double a = G.acc; a >= h - 1e-9; a -= h)
        n++;
    float ry_ = G.dy, rp_ = G.dp;
    for (int k = 0; G.acc >= h - 1e-9; k++) {
        G.acc -= h;
        G.a = G.b;
        G.dy = ry_ / n;
        G.dp = rp_ / n;
        step();
        capture(G.b);
    }
    if (G.acc < 0)
        G.acc = 0;
    publish((float)(G.acc / h));
}
API RenderState* sim_state() {
    return &OUT;
}
API Event* sim_events() {
    return G.ev;
}
API float* sim_curtain(int w, int* nx, int* ny) {
    if (nx)
        *nx = CX;
    if (ny)
        *ny = CY;
    return CURT[w ? 1 : 0];
}
API void sim_param(int id, float v) {
    Params& P = G.P;
    float* t[] = {&P.doorMass, &P.doorStatic, &P.doorRoll, &P.doorVisc, &P.handFmax, &P.mugMass, &P.mugMu,
                  &P.mugRest,  &P.branchZeta, &P.branchK,  &P.wind,     &P.cloth,    &P.motion,  &P.gravity};
    if (id >= 0 && id < (int)(sizeof t / sizeof *t) && isfinite(v))
        *t[id] = v;
}
API void sim_cinematic(int on) {
    if (on) {
        G.cine = Cine();
        G.cine.on = true;
        G.held = 0;
        G.dy = G.dp = 0;
    } else
        G.cine.on = false;
}
API int sim_snapshot(uint8_t* out, int cap) {
    int n = (int)sizeof(Sim);
    if (out && cap >= n)
        memcpy(out, &G, n);
    return n;
}
API void sim_restore(const uint8_t* in, int n) {
    if (!in || n != (int)sizeof(Sim))
        return;
    uint32_t m[2];
    memcpy(m, in, 8);
    if (m[0] != 0x50524553 || m[1] != sizeof(Sim))
        return;
    memcpy((void*)&G, in, n);
    publish((float)(G.acc * 120.0));
}
API const float* sim_branches(int* count) {
    static float o[NBRANCH * 8];
    for (int i = 0; i < NBRANCH; i++) {
        memcpy(o + i * 8, &BRANCHES[i].base, 12);
        memcpy(o + i * 8 + 3, &BRANCHES[i].tip, 12);
        o[i * 8 + 6] = BRANCHES[i].hz;
        o[i * 8 + 7] = BRANCHES[i].mass;
    }
    if (count)
        *count = NBRANCH;
    return o;
}
API float* sim_debug(int* count) {
    int n = 0;
    auto V = [&](V3 p, V3 c) {
        if (n + 6 <= 60000) {
            memcpy(DBG + n, &p, 12);
            memcpy(DBG + n + 3, &c, 12);
            n += 6;
        }
    };
    auto Ln = [&](V3 a, V3 b, V3 c) {
        V(a, c);
        V(b, c);
    };
    auto Bx = [&](const Box& b, V3 c) {
        V3 p[8];
        for (int i = 0; i < 8; i++)
            p[i] = v3(i & 1 ? b.hi.x : b.lo.x, i & 2 ? b.hi.y : b.lo.y, i & 4 ? b.hi.z : b.lo.z);
        for (int i = 0; i < 8; i++)
            for (int k = 1; k < 8; k <<= 1)
                if (!(i & k))
                    Ln(p[i], p[i | k], c);
    };
    auto X = [&](V3 p, float r, V3 c) {
        Ln(p - v3(r, 0, 0), p + v3(r, 0, 0), c);
        Ln(p - v3(0, r, 0), p + v3(0, r, 0), c);
        Ln(p - v3(0, 0, r), p + v3(0, 0, r), c);
    };
    Body& B = G.B;
    V3 gr = v3(.3f, .6f, .9f), ye = v3(1, .85f, .1f), re = v3(1, .2f, .15f), gn = v3(.2f, 1, .3f),
       wh = v3(1, 1, 1);
    for (int i = 0; i < NBOX; i++)
        Bx(BOXES[i], gr);
    Bx(doorBox(G.door.s), v3(.1f, .9f, .9f));
    for (int i = 0; i < NBONES; i++) {
        int p = BONE_PARENT[i];
        if (p >= 0)
            Ln(apply(B.S[p], bh(p)), apply(B.S[i], bh(i)), wh);
    }
    X(B.trueCom, .06f, ye);
    V3 gp = v3(B.trueCom.x, terrainHeight(B.trueCom.x, B.trueCom.z), B.trueCom.z);
    Ln(B.trueCom, gp, ye);
    for (int i = 0; i < 2; i++) {
        Foot& k = B.f[i];
        V3 d = v3(-sinf(k.yaw), 0, -cosf(k.yaw)), r = v3(cosf(k.yaw), 0, -sinf(k.yaw)) * .045f,
           h = k.A - d * HB, t = k.A + d * (BL + .075f);
        V3 c = k.sw ? re : gn;
        Ln(h - r, t - r, c);
        Ln(t - r, t + r, c);
        Ln(t + r, h + r, c);
        Ln(h + r, h - r, c);
        if (!k.sw)
            Ln(k.A, k.A + v3(0, B.Fleg * k.load / 1500, 0), v3(1, .4f, .9f));
    }
    if (B.Fseat > 1)
        Ln(B.cushP[0], B.cushP[0] + v3(0, B.Fseat / 1500, 0), v3(1, .4f, .9f));
    if (G.door.grip) {
        V3 h = handleP(G.door.s);
        Ln(h, h + v3(G.door.handF / 150, 0, 0), re);
        X(h, .03f, gn);
    }
    for (int i = 0; i < G.mug.nc && !G.mug.held; i++)
        Ln(G.mug.c[i].p, G.mug.c[i].p + G.mug.c[i].n * .05f, re);
    {
        V3 b = G.mug.base(), u = rot(G.mug.q, v3(0, MUG_H, 0));
        Ln(b, b + u, ye);
        Ln(b, b + rot(G.mug.q, v3(MUG_R, 0, 0)), ye);
    }
    for (int i = 0; i < NBRANCH; i++)
        for (int k = 0; k < 4; k++)
            Ln(G.br[i].at(i, k * .25f), G.br[i].at(i, k * .25f + .25f), G.br[i].contact ? re : gn);
    if (count)
        *count = n / 6;
    return DBG;
}
