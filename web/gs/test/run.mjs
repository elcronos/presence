// node run.mjs --pbin F.pbin --cams cams.json --ref DIR --out DIR [--split test]
// Renders the held-out cameras through SplatLayer in Chromium (SwiftShader software WebGPU), saves H*W*4 float RGBA,
// compares with the CPU rasteriser output (`splat render` on the decoded cloud) and runs occlusion / sort / depth checks.
import { createRequire } from 'module';
import http from 'http';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
const { chromium } = createRequire(import.meta.url)('playwright-core');
const arg = (k, d) => {
    const i = process.argv.indexOf('--' + k);
    return i < 0 ? d : process.argv[i + 1];
  },
  here = path.dirname(fileURLToPath(import.meta.url));
const pbin = arg('pbin'),
  out = arg('out', '/tmp/gsweb'),
  ref = arg('ref');
fs.mkdirSync(out, { recursive: true });
const cams = JSON.parse(fs.readFileSync(arg('cams'))).views.filter((v) => v.split === arg('split', 'test'));
const srv = http
  .createServer((q, r) => {
    const f = {
      '/splat.js': [here + '/../splat.js', 'text/javascript'],
      '/page.js': [here + '/page.js', 'text/javascript'],
      '/m.pbin': [pbin, 'application/octet-stream'],
    }[q.url];
    r.setHeader('content-type', f ? f[1] : 'text/html');
    r.end(
      f
        ? fs.readFileSync(f[0])
        : '<script type=module>import * as p from "./page.js";window.T=p;window.ready=1</script>',
    );
  })
  .listen(0);
const b = await chromium.launch({
    executablePath: '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome',
    args: ['--enable-unsafe-webgpu', '--use-webgpu-adapter=swiftshader'],
    headless: true,
  }),
  p = await b.newPage();
let errs = 0;
p.on('console', (m) => {
  if (errs++ < 3) console.log('[page]', m.text().slice(0, 900));
});
p.on('pageerror', (e) => console.log('[page error]', String(e)));
await p.goto(`http://localhost:${srv.address().port}/`);
await p.waitForFunction('window.ready', null, { timeout: 20000 });
console.log(JSON.stringify(await p.evaluate(() => T.init())));
const oetf = (x) => {
  x = 1 - Math.exp(-1.2 * Math.max(0, x));
  return x < 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055;
};
const rows = [];
for (const v of cams) {
  const r = await p.evaluate((v) => T.shot(v), v),
    a = new Float32Array(new Uint8Array(Buffer.from(r.rgba, 'base64')).buffer),
    z = new Float32Array(new Uint8Array(Buffer.from(r.depth, 'base64')).buffer);
  fs.writeFileSync(`${out}/${v.name}.f32`, Buffer.from(a.buffer));
  const row = { view: v.name, cat: v.cat, visible: r.visible, sorted: r.sorted, ms: +r.ms.toFixed(0) };
  if (ref) {
    const c = fs.readFileSync(`${ref}/${v.name}.f32`),
      g = new Float32Array(c.buffer.slice(c.byteOffset, c.byteOffset + c.length)),
      n = v.w * v.h;
    let e = 0,
      mx = 0,
      dz = 0,
      dn = 0;
    for (let i = 0; i < n; i++) {
      for (let k = 0; k < 3; k++) {
        const d = oetf(a[4 * i + k]) - oetf(g[5 * i + k]);
        e += d * d;
        mx = Math.max(mx, Math.abs(d));
      }
      if (z[i] > 0 && g[5 * i + 3] > 0.5) {
        dz += Math.abs(z[i] - g[5 * i + 4] / g[5 * i + 3]) / z[i];
        dn++;
      }
    }
    row.psnr_vs_cpu = +(-10 * Math.log10(e / (3 * n))).toFixed(2);
    row.max_abs = +mx.toFixed(4);
    row.mean_rel_depth_err = +(dz / dn).toExponential(2);
  }
  rows.push(row);
  console.log(JSON.stringify(row));
}
const occ = await p.evaluate((v) => T.occlusion(v), cams[0]);
console.log('occlusion', JSON.stringify(occ));
fs.writeFileSync(
  out + '/web.json',
  JSON.stringify({ renderer: 'SwiftShader (software WebGPU)', views: rows, occlusion: occ }, null, 1),
);
await b.close();
srv.close();
