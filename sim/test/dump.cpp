// Dumps the RenderState layout, or skeleton trajectories for stick.py.
#include "../src/sim.cpp"
#include <stdio.h>
#include <stddef.h>
#include <string>
static void pose() {
    Body& B = G.B;
    printf(
        "{\"t\":%.3f,\"mode\":%u,\"phase\":%d,\"act\":%d,\"door\":%.3f,\"com\":[%.4f,%.4f,%.4f],\"eye\":[%."
        "4f,%.4f,%.4f],\"load\":%.2f,\"seat\":%.0f,\"leg\":%.0f,\"feet\":[%d,%d],\"mug\":[%.3f,%.3f,%.3f],"
        "\"mugq\":[%.4f,%.4f,%.4f,%.4f],\"J\":[",
        G.time, B.mode, B.phase, G.act, G.door.s, B.trueCom.x, B.trueCom.y, B.trueCom.z, B.eye.x, B.eye.y,
        B.eye.z, B.f[0].load, B.Fseat, B.Fleg, !B.f[0].sw, !B.f[1].sw, G.mug.base().x, G.mug.base().y,
        G.mug.base().z, G.mug.q.x, G.mug.q.y, G.mug.q.z, G.mug.q.w);
    for (int i = 0; i < NBONES; i++) {
        V3 a = apply(B.S[i], bh(i)), b = apply(B.S[i], bt(i));
        printf("%s[%.4f,%.4f,%.4f,%.4f,%.4f,%.4f]", i ? "," : "", a.x, a.y, a.z, b.x, b.y, b.z);
    }
    printf("],\"S\":[");
    for (int i = 0; i < NBONES; i++) {
        Xf& x = B.S[i];
        printf("%s[%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f]", i ? "," : "", x.q.x, x.q.y, x.q.z, x.q.w, x.p.x,
               x.p.y, x.p.z);
    }
    printf("]}\n");
}
int main(int c, char** v) {
    std::string m = c > 1 ? v[1] : "layout";
    if (m == "layout") {
#define O(f)                                                                               \
    printf("  \"%s\": {\"offset\": %zu, \"bytes\": %zu},\n", #f, offsetof(RenderState, f), \
           sizeof(((RenderState*)0)->f))
        printf("{\n");
        O(eyePos);
        O(eyeQuat);
        O(bone);
        O(doorS);
        O(doorV);
        O(mugPos);
        O(mugQuat);
        O(watchSeconds);
        O(breath);
        O(cushion);
        O(cushionPos);
        O(windDir);
        O(windSpeed);
        O(gustPhase);
        O(branch);
        O(focusDist);
        O(simTime);
        O(mode);
        O(action);
        O(eventCount);
        O(contextAction);
        O(cineTime);
        O(standPhase);
        O(footLoad);
        O(grip);
        printf("  \"sizeof\": %zu, \"sizeofEvent\": %zu, \"bones\": %d\n}\n", sizeof(RenderState),
               sizeof(Event), NBONES);
        return 0;
    }
    // scripted run:  dump run <every> <seconds> [t:buttons:yaw:pitch ...]   yaw/pitch are absolute look
    // targets in rad (or 'c' for the cinematic)
    int every = atoi(v[2]);
    float T = atof(v[3]);
    sim_init(7);
    struct K {
        float t;
        unsigned b;
        float y, p;
    };
    K k[64];
    int n = 0;
    bool cin = false;
    for (int i = 4; i < c; i++) {
        if (v[i][0] == 'c') {
            cin = true;
            continue;
        }
        sscanf(v[i], "%f:%u:%f:%f", &k[n].t, &k[n].b, &k[n].y, &k[n].p);
        n++;
    }
    if (cin)
        sim_cinematic(1);
    int N = (int)(T * 120);
    for (int i = 0; i < N; i++) {
        if (!cin) {
            K s = {0, 0, 0, -.05f};
            for (int j = 0; j < n; j++)
                if (i / 120.f >= k[j].t)
                    s = k[j];
            sim_input(s.b, clampf(s.y - G.B.gy, -.025f, .025f), clampf(s.p - G.B.gp, -.02f, .02f));
        }
        sim_advance(1.0 / 120);
        if (i % every == 0)
            pose();
    }
}
