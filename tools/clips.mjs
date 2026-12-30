// Slow-motion clips of real interactions, rendered frame by frame from the interactive engine.
// Usage: node tools/clips.mjs outdir name[,name] width [stills]   (stills: only that many evenly spaced frames, to check framing)
import { open, save } from './browser.mjs';
import fs from 'fs';
import { execFileSync } from 'child_process';
const [, , dir, names, w = '960', stills = ''] = process.argv;
const h = Math.round((+w * 9) / 32) * 2;
const o = await open();
await o.p.evaluate(() => window.ready);
for (const k of names.split(',')) {
  const a = Date.now(),
    fd = `${dir}/${k}_frames`;
  fs.mkdirSync(fd, { recursive: true });
  const c = await o.p.evaluate(async (k) => {
    const m = await import('/clips.js');
    const c = (window.clip = m.CLIPS[k]);
    sim.reset(7);
    const ok = c.ready(m.pilot(sim), sim);
    return { ok, seconds: c.seconds, slow: c.slow };
  }, k);
  console.log(k, 'ready', c.ok.join());
  const N = Math.round(c.seconds * c.slow * 24),
    pick = stills
      ? Array.from({ length: +stills }, (_, i) => Math.round((i * (N - 1)) / (stills - 1)))
      : null;
  for (let i = 0; i < N; i++) {
    const draw = !pick || pick.includes(i);
    const u = await o.p.evaluate(
      async ({ i, dt, w, h, draw, cut }) => {
        const c = window.clip;
        if (c.use) sim.input(i * dt < c.use ? 32 : 0, 0, 0);
        if (!draw) {
          sim.advance(dt);
          return null;
        }
        const v = c.eye ? { eye: c.eye, at: c.at, body: true } : {};
        return shot({ ...v, fov: c.fov || 74, dt, n: 1, cut, w, h });
      },
      { i, dt: 1 / 24 / c.slow, w: +w, h, draw, cut: i === 0 || !!pick },
    );
    if (u) save(`${fd}/${String(i).padStart(4, '0')}.jpg`, u);
    if (!pick && i % 24 === 0) console.log(k, i + '/' + N, ((Date.now() - a) / 1000).toFixed(0) + 's');
  }
  if (!pick)
    execFileSync('ffmpeg', [
      '-v',
      'error',
      '-y',
      '-framerate',
      '24',
      '-i',
      `${fd}/%04d.jpg`,
      '-c:v',
      'libx264',
      '-crf',
      '17',
      '-pix_fmt',
      'yuv420p',
      '-movflags',
      '+faststart',
      `${dir}/${k}-slow${c.slow}x.mp4`,
    ]);
  console.log(k, 'done', ((Date.now() - a) / 1000).toFixed(0) + 's');
}
await o.close();
process.exit(0);
