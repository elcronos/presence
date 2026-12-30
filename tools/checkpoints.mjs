// The 16 fixed evaluation viewpoints, all from the interactive engine. Usage: node tools/checkpoints.mjs outdir frames width [only,ids]
import { open, save } from './browser.mjs';
import fs from 'fs';
const [, , dir, n = '8', w = '960', only = ''] = process.argv;
fs.mkdirSync(dir, { recursive: true });
// t: seconds into the cinematic; otherwise a free camera, with the body posed at time b if given
const C = [
  ['01-seated', { t: 2 }],
  ['02-hands', { t: 3, down: 1 }],
  ['03-watch', { t: 12.6, fov: 42 }],
  ['04-room', { eye: [4.9, 1.62, 0.7], at: [-3.6, 0.75, 5.2], fov: 74 }],
  ['05-sofa-fabric', { eye: [-0.95, 0.95, 3.35], at: [-0.55, 0.44, 4.0], fov: 55 }],
  ['06-kitchen', { eye: [-3.2, 1.62, 1.2], at: [3.6, 0.95, 5.6], fov: 66 }],
  ['07-countertop', { eye: [2.35, 1.35, 2.75], at: [3.05, 0.9, 3.3], fov: 55 }],
  ['08-through-glass', { eye: [-0.6, 1.62, 1.6], at: [-1.6, 1.2, -5], fov: 70 }],
  ['09-door-in-hand', { t: 29.6 }],
  ['10-threshold', { b: 36.6, eye: [-2.3, 1.65, -0.1], at: [-2.6, 1.25, -5], fov: 80 }],
  ['11-looking-in', { b: 46, eye: [-2.3, 1.62, -1.6], at: [0.6, 1.05, 5], fov: 74 }],
  ['12-grass', { eye: [-0.6, 0.75, -4.4], at: [-0.35, 0, -5.0], fov: 60 }],
  ['13-trunk', { eye: [-2.55, 1.35, -4.55], at: [-3.3, 0.95, -5.2], fov: 52 }],
  ['14-foliage', { t: 54 }],
  ['15-hand-on-branch', { t: 50 }],
  ['16-house', { b: 59.5, eye: [1.6, 1.62, -8.1], at: [-0.6, 1.25, 0], fov: 68 }],
];
const o = await open();
await o.p.evaluate(() => window.ready);
await o.p.evaluate((s) => {
  window.SC = s;
}, process.env.SC || 1);
let clock = -1;
for (const [k, c] of C) {
  if (only && !only.split(',').includes(k.slice(0, 2))) continue;
  const a = Date.now(),
    t = c.t ?? c.b;
  const u = await o.p.evaluate(
    async ({ c, t, n, w }) => {
      if (t !== undefined) {
        sim.reset(7);
        sim.cinematic(true);
        for (let i = 0; i < Math.round(t * 60); i++) sim.advance(1 / 60);
      }
      const s = sim.state(),
        e = [...s.eyePos];
      let q = { fov: c.fov || 74 };
      if (c.down) q = { ...q, eye: e, at: [e[0], e[1] - 0.62, e[2] - 0.5], body: true, noHead: true };
      else if (c.eye) q = { ...q, eye: c.eye, at: c.at, body: c.b !== undefined };
      return shot({ ...q, dt: 0, n, w, scale: +(globalThis.SC || 1), h: Math.round((w * 9) / 16) });
    },
    { c, t, n: +n, w: +w },
  );
  save(`${dir}/${k}.jpg`, u);
  console.log(k, ((Date.now() - a) / 1000).toFixed(0) + 's');
}
await o.close();
process.exit(0);
