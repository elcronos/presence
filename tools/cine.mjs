// Stills from the interactive cinematic. Usage: node tools/cine.mjs 3,12,30 /tmp frames width [side]
import { open, save } from './browser.mjs';
const [, , times, dir = '/tmp', n = '5', w = '640', side = ''] = process.argv;
const o = await open();
await o.p.evaluate(() => window.ready);
await o.p.evaluate(() => {
  sim.reset(7);
  sim.cinematic(true);
  window.now = 0;
});
for (const t of times.split(',').map(Number)) {
  const a = Date.now();
  const s = await o.p.evaluate((t) => {
    while (now < t - 1e-6) {
      sim.advance(1 / 60);
      now += 1 / 60;
    }
    const s = sim.state();
    return {
      t: +now.toFixed(2),
      cine: s.cineTime,
      mode: s.mode,
      action: s.action,
      eye: [...s.eyePos].map((v) => +v.toFixed(2)),
      door: s.doorS,
    };
  }, t);
  const u = await o.p.evaluate(
    (a) => {
      const s = sim.state(),
        e = [...s.eyePos],
        q =
          a.side === 'down'
            ? { eye: e, at: [e[0], e[1] - 0.62, e[2] - 0.5], fov: 74, body: true, noHead: true }
            : a.side
              ? { eye: [e[0] + 2.2, 1.35, e[2] + 0.5], at: [e[0], 0.85, e[2] - 0.2], fov: 55, body: true }
              : {};
      return shot({
        ...q,
        dt: 0,
        n: a.n,
        w: a.w,
        h: Math.round((a.w * 9) / 16),
        fov: a.side === 'side' ? 55 : 74,
      });
    },
    { n: +n, w: +w, side },
  );
  save(`${dir}/v_c${t}${side ? side[0] : ''}.jpg`, u);
  console.log(JSON.stringify(s), ((Date.now() - a) / 1000).toFixed(0) + 's');
}
await o.close();
process.exit(0);
