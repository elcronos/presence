// Thin view over the C++ simulation's memory. Nothing here keeps state of its own.
export async function loadSim(base, seed = 7) {
  const mod = await (
    await import(new URL(base + 'presence_sim.js', location.href).href)
  ).default({ locateFile: (f) => new URL(base + f, location.href).href });
  const L = await (await fetch(base + 'layout.json')).json();
  const off = {};
  (L.fields || L).forEach?.((f) => (off[f.name] = f.offset));
  if (!Object.keys(off).length)
    for (const k in L.fields || L) off[k] = (L.fields || L)[k].offset ?? (L.fields || L)[k];
  mod._sim_init(seed);
  const p1 = mod._malloc(8);
  const st = () => {
    const b = mod._sim_state(),
      H = mod.HEAPF32,
      Q = mod.HEAPU32,
      f = (k, n) => H.subarray((b + off[k]) >> 2, ((b + off[k]) >> 2) + n),
      u = (k) => Q[(b + off[k]) >> 2];
    const cur = [0, 1].map((w) => {
      const p = mod._sim_curtain(w, p1, p1 + 4) >> 2;
      return H.subarray(p, p + 40 * 40 * 3);
    });
    return {
      eyePos: f('eyePos', 3),
      eyeQuat: f('eyeQuat', 4),
      bone: f('bone', 1280),
      doorS: f('doorS', 1)[0],
      doorV: f('doorV', 1)[0],
      mugPos: f('mugPos', 3),
      mugQuat: f('mugQuat', 4),
      watchSeconds: f('watchSeconds', 1)[0],
      breath: f('breath', 1)[0],
      cushion: f('cushion', 3),
      cushionPos: f('cushionPos', 9),
      windSpeed: f('windSpeed', 1)[0],
      gust: f('gustPhase', 4),
      branch: f('branch', 64),
      focusDist: f('focusDist', 1)[0],
      simTime: f('simTime', 1)[0],
      mode: u('mode'),
      action: u('action'),
      eventCount: u('eventCount'),
      contextAction: u('contextAction'),
      cineTime: f('cineTime', 1)[0],
      grip: f('grip', 1)[0],
      curtain: cur,
    };
  };
  return {
    mod,
    off,
    state: st,
    input: (b, y, p) => mod._sim_input(b, y, p),
    advance: (t) => mod._sim_advance(t),
    param: (i, v) => mod._sim_param(i, v),
    cinematic: (o) => mod._sim_cinematic(o ? 1 : 0),
    reset: (s) => mod._sim_init(s),
    events() {
      const n = st().eventCount,
        p = mod._sim_events(),
        F = mod.HEAPF32,
        U = mod.HEAPU32,
        o = [];
      for (let i = 0; i < n; i++) {
        const q = (p + i * 32) >> 2;
        o.push({
          type: U[q],
          material: U[q + 1],
          pos: [F[q + 2], F[q + 3], F[q + 4]],
          strength: F[q + 5],
          time: F[q + 6],
        });
      }
      return o;
    },
    debug() {
      const c = mod._sim_debug(p1);
      const n = mod.HEAP32[p1 >> 2];
      return mod.HEAPF32.subarray(c >> 2, (c >> 2) + n * 6);
    },
  };
}
