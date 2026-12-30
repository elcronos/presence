// Records sitting on the sofa, standing up and walking from the physics simulation for offline rendering: eye, body and time, `sub` samples per frame.
// Usage: node tools/walk.mjs out.json [seconds]
import fs from 'fs';
import path from 'path';
import { pathToFileURL } from 'url';
const R = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..') + '/web/sim/';
const mod = await (
  await import(pathToFileURL(R + 'presence_sim.js').href)
).default({ wasmBinary: fs.readFileSync(R + 'presence_sim.wasm') });
const L = JSON.parse(fs.readFileSync(R + 'layout.json')),
  off = {};
(L.fields || L).forEach?.((f) => (off[f.name] = f.offset));
if (!Object.keys(off).length)
  for (const k in L.fields || L) off[k] = (L.fields || L)[k].offset ?? (L.fields || L)[k];
mod._sim_init(7);
const S = () => {
  const b = mod._sim_state(),
    f = (k, n) => Array.from(mod.HEAPF32.subarray((b + off[k]) >> 2, ((b + off[k]) >> 2) + n)),
    u = (k) => mod.HEAPU32[(b + off[k]) >> 2];
  return {
    eye: f('eyePos', 3),
    q: f('eyeQuat', 4),
    bone: f('bone', 1280),
    mode: u('mode'),
    mug: [...f('mugPos', 3), ...f('mugQuat', 4)],
    watch: f('watchSeconds', 1)[0],
  };
};
const fwd = (q) => {
  const [x, y, z, w] = q;
  return [-2 * (x * z + w * y), -2 * (y * z - w * x), -(1 - 2 * (x * x + y * y))];
};
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const H = 1 / 120;
// yaw grows to the left in the simulation's look input; measured, not assumed
const aim = (s, x, y, z, k) => {
  const f = fwd(s.q),
    yaw = Math.atan2(f[0], -f[2]),
    pit = Math.asin(f[1]);
  const d = [x - s.eye[0], y - s.eye[1], z - s.eye[2]],
    l = Math.hypot(...d);
  return [wrap(Math.atan2(d[0], -d[2]) - yaw) * k, (Math.asin(d[1] / l) - pit) * k];
};
let sg = [1, 1];
{
  const a = S();
  mod._sim_input(0, 0.01, 0);
  for (let i = 0; i < 60; i++) mod._sim_advance(H);
  const b = S();
  const y = (s) => {
    const f = fwd(s.q);
    return Math.atan2(f[0], -f[2]);
  };
  sg[0] = Math.sign(wrap(y(b) - y(a))) || 1;
  const p = Math.asin(fwd(b.q)[1]);
  mod._sim_input(0, 0, 0.05);
  for (let i = 0; i < 60; i++) mod._sim_advance(H);
  sg[1] = Math.sign(Math.asin(fwd(S().q)[1]) - p) || 1;
}
const step = (btn, t, k) => {
  const s = S();
  const [a, b] = t ? aim(s, ...t, k) : [0, 0];
  mod._sim_input(btn, a * sg[0], b * sg[1]);
  mod._sim_advance(H);
};

const plan = JSON.parse(
  fs.readFileSync(process.argv[4] || path.dirname(new URL(import.meta.url).pathname) + '/walkplan.json'),
);
const T = +(process.argv[3] || plan.seconds),
  out = [];
const ease = (u) => u * u * (3 - 2 * u);
const look = (t) => {
  const K = plan.look;
  let i = 0;
  while (i < K.length - 2 && K[i + 1][0] < t) i++;
  const [a, p] = K[i],
    [b, q] = K[i + 1],
    u = ease(Math.max(0, Math.min(1, (t - a) / (b - a))));
  return p.map((v, k) => v + (q[k] - v) * u);
};
for (let i = 0; i < 600; i++) step(0, look(0), 0.03);
let w = 0,
  modes = [];
for (let i = 0; i <= T * 120; i++) {
  const t = i * H,
    s = S();
  out.push({
    t,
    eye: s.eye,
    q: s.q,
    mode: s.mode,
    ...(i % 5 === 0 ? { bone: s.bone.map((v) => +v.toFixed(6)), mug: s.mug } : {}),
  });
  if (modes.at(-1)?.[1] !== s.mode) modes.push([+t.toFixed(2), s.mode]);
  let b = 0;
  if (t >= plan.stand && t < plan.stand + 0.1) b |= 64;
  if (s.mode === 2 && t > plan.walk && w < plan.path.length) {
    const g = plan.path[w],
      f = fwd(s.q),
      d = [g[0] - s.eye[0], g[1] - s.eye[2]],
      l = Math.hypot(...d),
      h = Math.hypot(f[0], f[2]),
      fw = (d[0] * f[0] + d[1] * f[2]) / l / h,
      rt = (d[0] * -f[2] + d[1] * f[0]) / l / h;
    if (l < (g[2] || 0.3)) w++;
    else {
      if (fw > 0.38) b |= 1;
      if (fw < -0.38) b |= 2;
      if (rt > 0.38) b |= 8;
      if (rt < -0.38) b |= 4;
    }
  }
  step(b, look(t), plan.gain || 0.014);
}
console.log('modes', JSON.stringify(modes), 'waypoints', w);
fs.writeFileSync(process.argv[2], JSON.stringify({ fps: 24, frames: out }));
for (let i = 0; i < out.length; i += 60)
  console.log(
    out[i].t.toFixed(1),
    out[i].eye.map((v) => v.toFixed(2)).join(' '),
    fwd(out[i].q)
      .map((v) => v.toFixed(2))
      .join(' '),
  );
