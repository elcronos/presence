// Renders the conventional engine at the held-out splat cameras as linear HDR, before exposure and tone mapping.
// Usage: node gs/eval/engine.mjs build/gs/env build/gs/engine [frames] [part/parts]
// Glass, curtains and player are hidden and wind is zero, matching the path-traced reference images.
import fs from 'fs';
import { open } from '../../tools/browser.mjs';
const [, , data, out, n = '10', part = '0/1'] = process.argv,
  [pi, pn] = part.split('/').map(Number);
fs.mkdirSync(out, { recursive: true });
const V = JSON.parse(fs.readFileSync(data + '/cams.json'))
    .views.filter((v) => v.split === 'test')
    .filter((v, i) => i % pn === pi),
  o = await open();
await o.p.evaluate(() => window.ready);
for (const v of V) {
  const t = Date.now(),
    b = await o.p.evaluate(
      async ({ v, n }) => {
        r.scale = 1;
        r.fov = (2 * Math.atan(v.w / 2 / v.fx) * 180) / Math.PI;
        r.cine = 0;
        r.resize(v.w, v.h);
        r.first = true;
        sim.param(10, 0);
        const [R, D, F] = v.R,
          p = v.pos,
          cam = new Float32Array([...R, 0, ...D.map((x) => -x), 0, ...F.map((x) => -x), 0, ...p, 1]);
        const tx = r.d.createTexture({ size: [v.w, v.h], format: 'rgba8unorm', usage: 16 }).createView();
        for (let i = 0; i < n; i++) {
          const s = sim.state();
          Object.assign(s, { camera: cam, hideBody: true, hideGlass: true, curtain: null });
          s.gust = s.gust.map(() => 0);
          r.render(s, i ? 1 / 60 : 0, tx);
          await r.d.queue.onSubmittedWorkDone();
        }
        const h = r.rt[6 + ((r.frame - 1) % 2)],
          bpr = Math.ceil((v.w * 8) / 256) * 256,
          bf = r.d.createBuffer({ size: bpr * v.h, usage: 9 }),
          e = r.d.createCommandEncoder();
        e.copyTextureToBuffer({ texture: h }, { buffer: bf, bytesPerRow: bpr }, [v.w, v.h]);
        r.d.queue.submit([e.finish()]);
        await bf.mapAsync(1);
        const u = new Uint8Array(bf.getMappedRange());
        let s = '';
        for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768));
        return btoa(s);
      },
      { v, n: +n },
    );
  fs.writeFileSync(`${out}/${v.name}.f16`, Buffer.from(b, 'base64'));
  console.log(v.name, v.cat, ((Date.now() - t) / 1000).toFixed(0) + 's');
}
process.exit(0);
