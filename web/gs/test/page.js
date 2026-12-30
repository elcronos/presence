import { SplatLayer } from './splat.js';
let dev, layer;
const Z = 'depth32float';
export async function init() {
  const a = await navigator.gpu.requestAdapter();
  dev = await a.requestDevice();
  dev.addEventListener('uncapturederror', (e) => console.log('GPU ERROR ' + e.error.message.slice(0, 1500))); // default limits only
  layer = await new SplatLayer(dev, { colorFormat: 'rgba16float', depthFormat: Z, reverseZ: true }).load(
    'm.pbin',
  );
  return { adapter: a.info.architecture, splats: layer.count };
}
export function camera(v, near = 0.05) {
  const R = v.R,
    t = v.t,
    view = [
      R[0][0],
      -R[1][0],
      -R[2][0],
      0,
      R[0][1],
      -R[1][1],
      -R[2][1],
      0,
      R[0][2],
      -R[1][2],
      -R[2][2],
      0,
      t[0],
      -t[1],
      -t[2],
      1,
    ];
  return {
    view,
    proj: [
      (2 * v.fx) / v.w,
      0,
      0,
      0,
      0,
      (2 * v.fy) / v.h,
      0,
      0,
      1 - (2 * v.cx) / v.w,
      (2 * v.cy) / v.h - 1,
      0,
      -1,
      0,
      0,
      near,
      0,
    ],
    viewport: [v.w, v.h],
  };
} // infinite reversed Z
const b64 = (u) => {
  let s = '';
  for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768));
  return btoa(s);
};
const f16 = (h) => {
  const s = h >> 15 ? -1 : 1,
    e = (h >> 10) & 31,
    m = h & 1023;
  return s * (e ? 2 ** (e - 15) * (1 + m / 1024) : m * 2 ** -24);
};
const U = () =>
  GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.COPY_SRC | GPUTextureUsage.TEXTURE_BINDING;
async function read(tex, w, h, bpp) {
  const bpr = Math.ceil((w * bpp) / 256) * 256,
    b = dev.createBuffer({ size: bpr * h, usage: 9 }),
    e = dev.createCommandEncoder();
  e.copyTextureToBuffer({ texture: tex }, { buffer: b, bytesPerRow: bpr }, [w, h]);
  dev.queue.submit([e.finish()]);
  await b.mapAsync(1);
  const s = new Uint8Array(b.getMappedRange()),
    o = new Uint8Array(w * h * bpp);
  for (let y = 0; y < h; y++) o.set(s.subarray(y * bpr, y * bpr + w * bpp), y * w * bpp);
  b.destroy();
  return o;
}
async function readBuf(src, bytes) {
  const b = dev.createBuffer({ size: bytes, usage: 9 }),
    e = dev.createCommandEncoder();
  e.copyBufferToBuffer(src, 0, b, 0, bytes);
  dev.queue.submit([e.finish()]);
  await b.mapAsync(1);
  const o = new Uint32Array(b.getMappedRange().slice(0));
  b.destroy();
  return o;
}
const rgba = async (t, w, h) => Float32Array.from(new Uint16Array((await read(t, w, h, 8)).buffer), f16);

export async function shot(v) {
  const { w, h } = v,
    t = dev.createTexture({ size: [w, h], format: 'rgba16float', usage: U() }),
    d = dev.createTexture({ size: [w, h], format: Z, usage: U() }),
    e = dev.createCommandEncoder();
  const t0 = performance.now();
  e.beginRenderPass({
    colorAttachments: [{ view: t.createView(), loadOp: 'clear', storeOp: 'store', clearValue: [0, 0, 0, 0] }],
    depthStencilAttachment: {
      view: d.createView(),
      depthLoadOp: 'clear',
      depthStoreOp: 'store',
      depthClearValue: 0,
    },
  }).end();
  layer.encode(e, { ...camera(v), colorView: t.createView(), depthView: d.createView() });
  dev.queue.submit([e.finish()]);
  await dev.queue.onSubmittedWorkDone();
  const ms = performance.now() - t0;
  const n = (await readBuf(layer.buffers.info, 64))[12],
    k = await readBuf(layer.buffers.kA, n * 4),
    o = await readBuf(layer.buffers.vA, n * 4);
  let ok = true;
  for (let i = 1; i < n; i++) ok &&= k[i] >= k[i - 1];
  const seen = new Uint8Array(n);
  for (const i of o) seen[i] = 1;
  ok &&= seen.every((x) => x); // ascending and a permutation
  const c = await rgba(t, w, h),
    z = await read(layer.expected, w, h, 4);
  t.destroy();
  d.destroy();
  return { rgba: b64(new Uint8Array(c.buffer)), depth: b64(z), visible: n, sorted: ok, ms };
}

// Conventional geometry: a magenta wall covering the left half of the screen at view depth D, written with ordinary depth testing.
export async function occlusion(v) {
  const { w, h } = v,
    cam = camera(v),
    near = 0.05,
    res = {};
  const m = dev.createShaderModule({
    code: `@vertex fn vs(@builtin(vertex_index) i:u32,@builtin(instance_index) k:u32)->@builtin(position) vec4f{let z=f32(k)*0.01;return vec4f(f32(i&1u)-1.0,f32(i>>1u)*2.0-1.0,${near}/max(z,.05),1.0);}@fragment fn fs()->@location(0) vec4f{return vec4f(2.0,0.0,2.0,1.0);}`,
  });
  const pipe = dev.createRenderPipeline({
    layout: 'auto',
    vertex: { module: m },
    fragment: { module: m, targets: [{ format: 'rgba16float' }] },
    primitive: { topology: 'triangle-strip' },
    depthStencil: { format: Z, depthWriteEnabled: true, depthCompare: 'greater' },
  });
  const go = async (D, merge) => {
    const t = dev.createTexture({ size: [w, h], format: 'rgba16float', usage: U() }),
      d = dev.createTexture({ size: [w, h], format: Z, usage: U() }),
      e = dev.createCommandEncoder();
    const p = e.beginRenderPass({
      colorAttachments: [
        { view: t.createView(), loadOp: 'clear', storeOp: 'store', clearValue: [0, 0, 0, 0] },
      ],
      depthStencilAttachment: {
        view: d.createView(),
        depthLoadOp: 'clear',
        depthStoreOp: 'store',
        depthClearValue: 0,
      },
    });
    if (D) {
      p.setPipeline(pipe);
      p.draw(4, 1, 0, Math.round(D * 100));
    }
    p.end();
    layer.encode(e, { ...cam, colorView: t.createView(), depthView: d.createView() });
    if (merge) layer.encodeDepthMerge(e, { depthView: d.createView() });
    dev.queue.submit([e.finish()]);
    const c = await rgba(t, w, h),
      z = new Float32Array((await read(d, w, h, 4)).buffer);
    const x = new Float32Array((await read(layer.expected, w, h, 4)).buffer);
    t.destroy();
    d.destroy();
    return { c, z, x };
  };
  const base = await go(0),
    D = 3;
  const half = async (D) => {
    const r = await go(D);
    let front = 0,
      frontOk = 0,
      back = 0,
      backOk = 0,
      right = 0;
    for (let y = 0; y < h; y++)
      for (let x = 0; x < w; x++) {
        const i = y * w + x,
          z = base.x[i];
        if (x >= w / 2) {
          right = Math.max(right, Math.abs(r.c[4 * i] - base.c[4 * i]));
          continue;
        }
        if (z > 0 && base.c[4 * i + 3] > 0.98) {
          if (z < D * 0.9) {
            front++;
            frontOk += Math.abs(r.c[4 * i + 1] - base.c[4 * i + 1]) < 0.03;
          } else if (z > D * 1.1) {
            back++;
            backOk += r.c[4 * i + 1] < 0.03 && r.c[4 * i] > 1.9;
          }
        }
      }
    return {
      wallDepth: D,
      splatsInFrontPx: front,
      keptFraction: front ? +(frontOk / front).toFixed(4) : null,
      splatsBehindPx: back,
      hiddenFraction: back ? +(backOk / back).toFixed(4) : null,
      untouchedHalfMaxDiff: right,
    };
  };
  res.walls = [await half(0.3), await half(2), await half(D)];
  const mg = await go(0, true);
  let n = 0,
    bad = 0;
  for (let i = 0; i < w * h; i++)
    if (mg.x[i] > 0) {
      n++;
      bad = Math.max(bad, Math.abs(near / mg.z[i] - mg.x[i]) / mg.x[i]);
    }
  res.depthMerge = { pixels: n, maxRelErr: bad };
  return res;
}
