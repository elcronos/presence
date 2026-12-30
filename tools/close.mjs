// Close external views of a hand at a moment of the cinematic. Usage: node tools/close.mjs time bone out.jpg [width]   bone: index of the bone looked at
import { open, save } from './browser.mjs';
const [, , t, bone, out, w = '560', dist = '.34'] = process.argv;
const o = await open();
await o.p.evaluate(() => window.ready);
const h = Math.round((+w * 9) / 32) * 2;
const dirs = [
  [0, 0.25, 1],
  [-1, 0.2, 0.3],
  [0.15, 1, 0.35],
  [1, 0.2, 0.4],
];
await o.p.evaluate((t) => {
  sim.reset(7);
  sim.cinematic(true);
  for (let i = 0; i < Math.round(t * 60); i++) sim.advance(1 / 60);
}, +t);
for (let i = 0; i < dirs.length; i++) {
  const u = await o.p.evaluate(
    async ({ d, b, w, h, D }) => {
      const s = sim.state(),
        js = window.r.bones[b],
        m = s.bone,
        k = b * 16,
        p = js.head,
        c = [0, 1, 2].map((j) => m[k + j] * p[0] + m[k + 4 + j] * p[1] + m[k + 8 + j] * p[2] + m[k + 12 + j]),
        l = Math.hypot(...d);
      return shot({
        eye: c.map((v, j) => v + (d[j] / l) * D),
        at: c,
        body: true,
        fov: 40,
        n: 4,
        dt: 0,
        w,
        h,
        ev: 0.6,
      });
    },
    { d: dirs[i], b: +bone, w: +w, h, D: +dist },
  );
  save(out.replace('.jpg', `_${i}.jpg`), u);
}
await o.close();
process.exit(0);
