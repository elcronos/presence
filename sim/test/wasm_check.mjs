// Loads the WASM build in node, runs the cinematic and reports size, timing and final state.
import create from '../../web/sim/presence_sim.js';
import fs from 'fs';
const M = await create({
  wasmBinary: fs.readFileSync(new URL('../../web/sim/presence_sim.wasm', import.meta.url)),
});
const L = JSON.parse(fs.readFileSync(new URL('../../web/sim/layout.json', import.meta.url)));
M._sim_init(7);
M._sim_cinematic(1);
let worst = 0,
  t0 = performance.now();
const N = 3600;
const S = M._sim_state();
const f = (n, i = 0) => M.HEAPF32[(S + L[n].offset) / 4 + i];
for (let i = 0; i < N; i++) {
  const a = performance.now();
  M._sim_advance(1 / 60);
  worst = Math.max(worst, performance.now() - a);
}
console.log(
  JSON.stringify({
    ms_per_frame60: (performance.now() - t0) / N,
    worst_ms: worst,
    simTime: f('simTime'),
    eye: [f('eyePos'), f('eyePos', 1), f('eyePos', 2)],
    doorS: f('doorS'),
    watch: f('watchSeconds'),
    nanBones: [...M.HEAPF32.subarray((S + 28) / 4, (S + 28) / 4 + 1280)].filter((x) => !isFinite(x)).length,
  }),
);
