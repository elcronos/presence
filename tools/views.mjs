import { open, save } from './browser.mjs';
export const V = {
  heroA: { eye: [2.6, 1.35, 1.35], at: [-1.5, 0.72, 4.3], fov: 58 },
  heroB: { eye: [-3.9, 1.25, 2.0], at: [-0.3, 0.62, 4.3], fov: 54 },
  heroC: { eye: [0.55, 1.02, 2.55], at: [-0.75, 0.46, 4.1], fov: 44 },
  curtain: { eye: [-1.9, 1.5, 2.6], at: [-3.4, 1.25, 0.1], fov: 58 },
  seated: {},
  room: { eye: [4.9, 1.62, 0.7], at: [-3.6, 0.75, 5.2], fov: 74 },
  kitchen: { eye: [-3.2, 1.62, 1.2], at: [3.6, 0.95, 5.6], fov: 66 },
  sofa: { eye: [-2.2, 1.35, 2.2], at: [-0.8, 0.5, 4.5], fov: 52 },
  table: { eye: [-1.35, 0.95, 3.75], at: [-0.95, 0.36, 2.95], fov: 52 },
  facade: { eye: [1.8, 1.62, -8.2], at: [-0.6, 1.2, 0], fov: 70 },
  tree: { eye: [1.2, 1.62, -1.2], at: [-3.3, 2.3, -5.2], fov: 62 },
  doorway: { eye: [-1.6, 1.65, 0], at: [-2.4, 1.3, -4.4], fov: 75 },
  lawn: { eye: [-0.6, 1.62, -4.2], at: [-0.2, 0, -5.6], fov: 60 },
  up: { eye: [-2, 1.65, -3.9], at: [-3.2, 4.2, -5.4], fov: 75 },
  bark: { eye: [-2.5, 1.4, -4.4], at: [-3.3, 0.9, -5.2], fov: 45 },
  leaves: { eye: [-1.7, 1.6, -3.6], at: [-2.3, 1.6, -4.2], fov: 40 },
  plants: { eye: [-3.6, 1.4, -7], at: [-6.4, 0.5, -6.2], fov: 60 },
};
const [, , names, dir = '/tmp', n = '6', w = '960', view = '', nt = ''] = process.argv;
const o = await open(
  'harness.html?' + (view ? 'view=' + view : '') + (process.env.CAP === '0' ? '&cap=0' : ''),
);
console.log('init ms', await o.p.evaluate(() => window.ready));
for (const k of names.split(',')) {
  const t = Date.now();
  save(
    `${dir}/v_${k}${view ? '_' + view : ''}.jpg`,
    await o.p.evaluate((a) => shot(a), {
      ...V[k],
      taa: nt !== 'raw',
      n: +n,
      scale: +(process.env.SC || 1),
      w: +w,
      h: Math.round((+w * 9) / 16),
    }),
  );
  console.log(
    k,
    ((Date.now() - t) / 1000).toFixed(1),
    's',
    JSON.stringify(await o.p.evaluate(() => r.errors.slice(0, 2)).then((e) => e.map((x) => x.slice(0, 300)))),
  );
}
await o.close();
process.exit(0);
