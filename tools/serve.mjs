// Serves the built page on this computer: node tools/serve.mjs [folder] [port]. No dependencies.
import http from 'http';
import fs from 'fs';
import path from 'path';
const root = path.resolve(process.argv[2] || 'dist'),
  port = +(process.argv[3] || 8080);
const types = {
  '.html': 'text/html',
  '.js': 'text/javascript',
  '.wasm': 'application/wasm',
  '.json': 'application/json',
  '.webp': 'image/webp',
  '.jpg': 'image/jpeg',
};
http
  .createServer((q, r) => {
    let p = path.join(root, decodeURIComponent(new URL(q.url, 'http://x').pathname));
    if (p.endsWith(path.sep)) p += 'index.html';
    if (!(p + path.sep).startsWith(root + path.sep) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) {
      r.writeHead(404);
      return r.end();
    }
    r.writeHead(200, { 'content-type': types[path.extname(p)] || 'application/octet-stream' });
    fs.createReadStream(p).pipe(r);
  })
  .listen(port, '127.0.0.1', () => console.log(`Open http://localhost:${port}`));
