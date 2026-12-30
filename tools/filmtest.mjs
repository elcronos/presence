// Exercises the in-app film exporter at a small size. Usage: node tools/filmtest.mjs out.mp4 width seconds [fps] [sub]
import { open } from './browser.mjs';
import fs from 'fs';
const [, , out, w = '320', sec = '1', fps = '12', sub = '1'] = process.argv;
const o = await open('index.html', { width: 256, height: 144 });
await o.p.waitForFunction(() => window.presence?.sim && document.querySelector('#start.ready'));
const t = Date.now();
setInterval(
  () =>
    o.p
      .evaluate(() => window.__n)
      .then((n) => console.log('frame', n, Math.round((Date.now() - t) / 1000) + 's'))
      .catch(() => {}),
  60000,
).unref();
const x = await o.p.evaluate(
  async (a) => {
    const q = await presence.exportFilm(a.w, Math.round((a.w * 9) / 32) * 2, {
      duration: a.sec,
      fps: a.fps,
      sub: a.sub,
      quiet: true,
      onframe: (i, n) => {
        window.__n = i + '/' + n;
      },
      mbps: a.w > 1000 ? 20 : 8,
    });
    if (!q) return null;
    const b = new Uint8Array(await q.blob.arrayBuffer());
    let s = '';
    for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768));
    let pk = 0;
    for (const v of q.audio?.getChannelData(0) || []) pk = Math.max(pk, Math.abs(v));
    return { d: btoa(s), frames: q.frames, codec: q.codec, peak: pk };
  },
  { w: +w, sec: +sec, fps: +fps, sub: +sub },
);
if (!x) {
  console.log('FAILED');
  process.exit(1);
}
fs.writeFileSync(out, Buffer.from(x.d, 'base64'));
console.log(
  JSON.stringify({ frames: x.frames, codec: x.codec, peak: x.peak, seconds: (Date.now() - t) / 1000 }),
);
process.exit(0);
