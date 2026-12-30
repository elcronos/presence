// Compile every shader module and print diagnostics.
import { open } from './browser.mjs';
const o = await open('blank.html');
console.log(
  await o.p.evaluate(async () => {
    const S = await import('/engine/shaders.js');
    const a = await navigator.gpu.requestAdapter();
    const d = await a.requestDevice();
    let out = '';
    for (const k of [
      'gbuffer',
      'turf',
      'skin',
      'body',
      'shadow',
      'shade',
      'forward',
      'post',
      'expo',
      'down',
      'final',
    ]) {
      const m = d.createShaderModule({ code: S[k] });
      const i = await m.getCompilationInfo();
      const L = S[k].split('\n');
      for (const x of i.messages)
        if (x.type === 'error')
          out += `${k}:${x.lineNum}:${x.linePos} ${x.message}\n   ${L[x.lineNum - 1]?.slice(Math.max(0, x.linePos - 60), x.linePos + 80)}\n`;
    }
    return out || 'all shaders compile';
  }),
);
await o.close();
process.exit(0);
