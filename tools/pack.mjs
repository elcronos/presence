// Builds dist/: the static site with its binaries split into gzip parts under 20 MB. Usage: node tools/pack.mjs
import fs from 'fs';
import path from 'path';
import zlib from 'zlib';
import { promisify } from 'util';
const gz = promisify(zlib.gzip),
  R = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..'),
  W = R + '/web',
  D = R + '/dist',
  CH = 28 << 20;
fs.rmSync(D, { recursive: true, force: true });
fs.mkdirSync(D + '/assets', { recursive: true });
for (const f of ['index.html', 'main.js', 'film.js']) fs.copyFileSync(`${W}/${f}`, `${D}/${f}`);
fs.cpSync(W + '/engine', D + '/engine', { recursive: true });
fs.cpSync(W + '/sim', D + '/sim', { recursive: true });
async function assets(A, Q) {
  fs.mkdirSync(Q, { recursive: true });
  const files = {},
    images = { parts: [], at: {} };
  const HEAD = Buffer.from('PRESENCE-IMAGES\n');
  let total = 0,
    pack = [HEAD],
    size = 16;
  const flush = () => {
    if (size === 16) return;
    const n = `images-${images.parts.length}.bin`;
    fs.writeFileSync(`${Q}/${n}`, Buffer.concat(pack));
    images.parts.push(n);
    total += size;
    pack = [HEAD];
    size = 16;
  };
  const image = (n) => {
    const b = fs.readFileSync(`${A}/${n}`);
    if (size + b.length > 22e6) flush();
    images.at[n] = [images.parts.length, size, b.length];
    pack.push(b);
    size += b.length;
  };
  for (const f of fs.readdirSync(A + '/tex')) image('tex/' + f);
  for (const f of fs.readdirSync(A)) {
    const p = `${A}/${f}`;
    if (fs.statSync(p).isDirectory()) continue;
    if (/\.(jpg|webp)$/.test(f)) {
      image(f);
      continue;
    }
    if (!f.endsWith('.pbin')) {
      fs.copyFileSync(p, `${Q}/${f}`);
      continue;
    }
    const b = fs.readFileSync(p),
      parts = [];
    await Promise.all(
      Array.from({ length: Math.ceil(b.length / CH) }, async (_, i) => {
        const z = await gz(b.subarray(i * CH, (i + 1) * CH), { level: 9 }),
          n = `${f.replace('.pbin', '')}-${i}.bin`;
        fs.writeFileSync(`${Q}/${n}`, z);
        parts[i] = { file: n, at: i * CH };
        total += z.length;
      }),
    );
    files[f] = { size: b.length, parts };
  }
  flush();
  fs.writeFileSync(Q + '/manifest.json', JSON.stringify({ total, files, images }));
  console.log(path.basename(Q), 'binaries', (total / 1e6).toFixed(1), 'MB');
}
await assets(W + '/assets', D + '/assets');
if (fs.existsSync(W + '/assets/lite')) await assets(W + '/assets/lite', D + '/assets/lite');
