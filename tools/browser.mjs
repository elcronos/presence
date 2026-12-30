// Headless Chromium with software WebGPU, serving web/. Usage: import {open} from './browser.mjs'
import http from 'http';
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
const require = createRequire(import.meta.url); // needs: npm install playwright-core
const { chromium } = require('playwright-core');
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), process.env.ROOT || '../web');
const T = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.wasm': 'application/wasm',
  '.json': 'application/json',
  '.webp': 'image/webp',
  '.jpg': 'image/jpeg',
  '.png': 'image/png',
};
export async function open(page = 'harness.html', vp = { width: 960, height: 540 }) {
  const sv = http.createServer((q, r) => {
    const p = path.join(root, decodeURIComponent(q.url.split('?')[0]));
    if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) {
      r.writeHead(404);
      return r.end();
    }
    r.writeHead(200, {
      'content-type': T[path.extname(p)] || 'application/octet-stream',
      'cache-control': 'no-store',
    });
    fs.createReadStream(p).pipe(r);
  });
  await new Promise((k) => sv.listen(0, k));
  const b = await chromium.launch({
    executablePath: '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome',
    args: [
      '--enable-unsafe-webgpu',
      '--use-webgpu-adapter=swiftshader',
      ...(process.env.PRESENT
        ? [
            '--enable-features=Vulkan',
            '--use-vulkan=swiftshader',
            '--use-angle=vulkan',
            '--disable-vulkan-surface',
            '--ignore-gpu-blocklist',
          ]
        : []),
      '--disable-gpu-watchdog',
      '--disable-dev-shm-usage',
      '--js-flags=--max-old-space-size=4096',
    ],
    headless: true,
  });
  b.on('disconnected', () => console.log('browser gone'));
  const p = await b.newPage({ viewport: vp });
  p.setDefaultTimeout(0);
  p.on('console', (m) => {
    const t = m.text();
    if (m.type() === 'error' || m.type() === 'warning') console.log('[' + m.type() + ']', t.slice(0, 1500));
  });
  p.on('pageerror', (e) => console.log('PAGEERR', String(e).slice(0, 800)));
  await p.goto(`http://localhost:${sv.address().port}/${page}`);
  return {
    p,
    b,
    sv,
    close: async () => {
      await b.close();
      sv.close();
    },
  };
}
export const save = (f, u) => fs.writeFileSync(f, Buffer.from(u.split(',')[1], 'base64'));
