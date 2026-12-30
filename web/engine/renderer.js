import * as S from './shaders.js';
import * as M from './m4.js';
import { SplatLayer } from './splat.js';
const U = GPUBufferUsage,
  X = GPUTextureUsage,
  NEAR = 0.02;
// Packed builds split each binary into gzip parts listed in manifest.json; source checkouts serve the plain file.
const manifest = {};
export const packed = (base) =>
  (manifest[base] ??= fetch(base + 'manifest.json').then(
    (r) => (r.ok ? r.json() : {}),
    () => ({}),
  ));
async function bytes(res, onp) {
  const rd = res.body.getReader(),
    ch = [];
  let n = 0;
  for (;;) {
    const { done, value } = await rd.read();
    if (done) break;
    ch.push(value);
    n += value.length;
    onp?.(value.length);
  }
  const u = new Uint8Array(n);
  let o = 0;
  for (const c of ch) {
    u.set(c, o);
    o += c.length;
  }
  return u;
}
export async function pbin(url, onp, lean) {
  const cut = url.lastIndexOf('/') + 1,
    base = url.slice(0, cut),
    name = url.slice(cut),
    m = (await packed(base)).files?.[name];
  let b;
  if (m) {
    const u = new Uint8Array(m.size);
    if (lean)
      for (const p of m.parts) {
        const r = await fetch(base + p.file);
        if (!r.ok) throw Error(p.file + ' ' + r.status);
        const count = new TransformStream({
            transform(c, o) {
              onp?.(c.length);
              o.enqueue(c);
            },
          }),
          rd = r.body.pipeThrough(count).pipeThrough(new DecompressionStream('gzip')).getReader();
        let o = p.at;
        for (;;) {
          const { done, value } = await rd.read();
          if (done) break;
          u.set(value, o);
          o += value.length;
        }
      }
    else
      await Promise.all(
        m.parts.map(async (p) => {
          const r = await fetch(base + p.file);
          if (!r.ok) throw Error(p.file + ' ' + r.status);
          const z = await bytes(r, onp);
          u.set(
            await bytes(new Response(new Blob([z]).stream().pipeThrough(new DecompressionStream('gzip')))),
            p.at,
          );
        }),
      );
    b = u.buffer;
  } else {
    const r = await fetch(url);
    if (!r.ok) throw Error(url + ' ' + r.status);
    b = (await bytes(r, onp)).buffer;
  }
  const h = new Uint32Array(b, 0, 2),
    j = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 8, h[1]))),
    o = (8 + h[1] + 15) & ~15,
    T = {
      f32: Float32Array,
      u32: Uint32Array,
      u16: Uint16Array,
      u8: Uint8Array,
      i16: Int16Array,
      f16: Uint16Array,
    },
    s = {};
  for (const k in j.streams) {
    const d = j.streams[k];
    s[k] = new T[d.type](b, o + d.offset, d.n * d.count);
    s[k].n = d.n;
    s[k].cnt = d.count;
  }
  return { meta: j.meta, s, raw: b };
}
const halton = (i, b) => {
  let f = 1,
    r = 0;
  while (i > 0) {
    f /= b;
    r += f * (i % b);
    i = Math.floor(i / b);
  }
  return r;
};
export class Renderer {
  constructor(canvas) {
    this.cv = canvas;
    this.frame = 0;
    this.scale = 1;
    this.cine = 0;
    this.fov = 74;
    this.ev = 0;
    this.taa = true;
    this.hideHead = true;
    this.first = true;
    this.turfDensity = 1;
    this.sh = [2048, 4096];
  }
  async init(base, prog = () => {}, lean = false) {
    this.prog = prog; // lean: one file at a time, each released before the next, for phones
    const ad = await navigator.gpu?.requestAdapter({ powerPreference: 'high-performance' });
    if (!ad) throw Error('WebGPU is not available in this browser.');
    const L = ad.limits;
    const d = (this.d = await ad.requestDevice({
      requiredLimits: {
        maxBufferSize: Math.min(L.maxBufferSize, 1 << 30),
        maxStorageBufferBindingSize: Math.min(L.maxStorageBufferBindingSize, 1 << 30),
        maxColorAttachmentBytesPerSample: 32,
      },
      requiredFeatures: ['timestamp-query'].filter((f) => ad.features.has(f)),
    }));
    this.adapterInfo = ad.info;
    this.errors = [];
    d.addEventListener('uncapturederror', (e) => {
      this.errors.push(e.error.message);
      console.error('GPU', e.error.message.slice(0, 1200));
    });
    this.ctx = this.cv.getContext('webgpu');
    this.fmt = navigator.gpu.getPreferredCanvasFormat();
    this.ctx.configure({
      device: d,
      format: this.fmt,
      alphaMode: 'opaque',
      usage: X.RENDER_ATTACHMENT | X.COPY_SRC,
    });
    const get = (n) => pbin(base + n, prog, lean),
      [js, bones] = await Promise.all(
        ['env.json', 'bones.json'].map((n) => fetch(base + n).then((r) => r.json())),
      );
    let env = get('env.pbin'),
      later = lean ? null : ['turf', 'light', 'body'].map((n) => get(n + '.pbin'));
    const next = (i) => (later ? later[i] : get(['turf', 'light', 'body'][i] + '.pbin'));
    this.js = js;
    this.bones = Array.isArray(bones) ? bones : bones.bones;
    this.base = base;
    const buf = (a, u, l) => {
      const b = d.createBuffer({
        size: Math.max(16, (a.byteLength + 3) & ~3),
        usage: u | U.COPY_DST,
        label: l,
      });
      d.queue.writeBuffer(b, 0, a.buffer, a.byteOffset, a.byteLength & ~3);
      if (a.byteLength & 3) {
        const t = new Uint8Array(4);
        t.set(new Uint8Array(a.buffer, a.byteOffset + (a.byteLength & ~3)));
        d.queue.writeBuffer(b, a.byteLength & ~3, t);
      }
      return b;
    };
    this.buf = buf;
    env = await env;
    let e = env.s;
    this.vb = ['pos', 'nrm', 'uv', 'ext', 'tint', 'wind'].map((k) => buf(e[k], U.VERTEX, k));
    this.ib = buf(e.idx, U.INDEX);
    e = env = null;
    if (lean) await d.queue.onSubmittedWorkDone();
    const turf = await next(0);
    this.turf = turf;
    const t = turf.s;
    this.tvb = ['pos', 'nrm', 'tint', 'wind'].map((k) => buf(t[k], U.VERTEX));
    this.tib = buf(t.idx, U.INDEX);
    this.F = d.createBuffer({ size: 1024, usage: U.UNIFORM | U.COPY_DST });
    this.Fa = new Float32Array(256);
    this.sm = d.createSampler({
      addressModeU: 'repeat',
      addressModeV: 'repeat',
      magFilter: 'linear',
      minFilter: 'linear',
      mipmapFilter: 'linear',
      maxAnisotropy: 8,
    });
    this.sl = d.createSampler({
      magFilter: 'linear',
      minFilter: 'linear',
      mipmapFilter: 'linear',
      addressModeU: 'clamp-to-edge',
      addressModeV: 'clamp-to-edge',
    });
    this.sr = d.createSampler({
      magFilter: 'linear',
      minFilter: 'linear',
      mipmapFilter: 'linear',
      addressModeU: 'repeat',
      addressModeV: 'clamp-to-edge',
    });
    this.sc = d.createSampler({ compare: 'greater-equal', magFilter: 'linear', minFilter: 'linear' });
    this.mod = (c, l) => d.createShaderModule({ code: c, label: l });
    this.downM = this.mod(S.down, 'down');
    // draws: one record per object instance group
    this.nd = js.draws.length;
    this.Da = new Float32Array(this.nd * 36);
    js.draws.forEach((x, i) => {
      this.Da.set(M.ident(), i * 36);
      this.Da.set(M.ident(), i * 36 + 16);
      this.Da.set(
        [
          x.mat,
          x.kind === 'lm' || x.atlas === -3
            ? x.atlas
            : ['door', 'mug', 'glass_door', 'glass_fixed'].includes(x.group)
              ? -2
              : -1,
          0,
          0,
        ],
        i * 36 + 32,
      );
    });
    this.Db = buf(this.Da, U.STORAGE);
    const ma = new Float32Array(js.materials.length * 12);
    js.materials.forEach((m, i) =>
      ma.set([...m.color, m.metal, m.rough, m.scale, m.layer, m.tex, m.type, m.alpha, 0, 0], i * 12),
    );
    this.Mb = buf(ma, U.STORAGE);
    await this.textures(js);
    {
      const l = await next(1);
      this.lm = l.meta;
      await this.lights(l);
    }
    {
      const b = await next(2);
      await this.bodyInit(b);
    }
    later = null;
    this.packs = null;
    this.instA = new Float32Array(turf.meta.inst.length * 8);
    turf.meta.inst.forEach((q, i) => this.instA.set([q[0], q[1], q[2], q[3], q[4], q[5], 1, 0], i * 8));
    this.instB = buf(this.instA, U.STORAGE);
    this.exB = d.createBuffer({ size: 32, usage: U.STORAGE | U.COPY_SRC });
    this.cvb = [0, 1].map(() => d.createBuffer({ size: 118 * 79 * 32, usage: U.VERTEX | U.COPY_DST }));
    const ci = [];
    for (let j = 0; j < 78; j++)
      for (let i = 0; i < 117; i++) {
        const a = j * 118 + i;
        ci.push(a, a + 1, a + 119, a, a + 119, a + 118);
      }
    this.cib = buf(new Uint32Array(ci), U.INDEX);
    this.cic = ci.length;
    this.shT = this.sh.map((n) =>
      d.createTexture({
        size: [n, n],
        format: 'depth32float',
        usage: X.RENDER_ATTACHMENT | X.TEXTURE_BINDING,
      }),
    );
    await this.pipes();
    this.resize();
  }
  mips(t, layers, fmt) {
    const d = this.d,
      p = ((this.mp ??= {})[fmt] ??= d.createRenderPipeline({
        layout: 'auto',
        vertex: { module: this.downM },
        fragment: { module: this.downM, entryPoint: 'mip', targets: [{ format: fmt }] },
      }));
    const en = d.createCommandEncoder();
    for (let l = 0; l < layers; l++)
      for (let m = 1; m < t.mipLevelCount; m++) {
        const pa = en.beginRenderPass({
          colorAttachments: [
            {
              view: t.createView({
                dimension: '2d',
                baseArrayLayer: l,
                arrayLayerCount: 1,
                baseMipLevel: m,
                mipLevelCount: 1,
              }),
              loadOp: 'clear',
              storeOp: 'store',
            },
          ],
        });
        pa.setPipeline(p);
        pa.setBindGroup(
          0,
          d.createBindGroup({
            layout: p.getBindGroupLayout(0),
            entries: [
              {
                binding: 0,
                resource: t.createView({
                  dimension: '2d',
                  baseArrayLayer: l,
                  arrayLayerCount: 1,
                  baseMipLevel: m - 1,
                  mipLevelCount: 1,
                }),
              },
              { binding: 1, resource: this.sl },
            ],
          }),
        );
        pa.draw(3);
        pa.end();
      }
    d.queue.submit([en.finish()]);
  }
  async image(u, px) {
    const im = (await packed(this.base)).images,
      at = im?.at[u.slice(this.base.length)];
    let b;
    if (at) {
      const f = ((this.packs ??= {})[at[0]] ??= fetch(this.base + im.parts[at[0]]).then((r) => {
        if (!r.ok) throw Error(im.parts[at[0]] + ' ' + r.status);
        return bytes(r, this.prog);
      }));
      b = new Blob([(await f).subarray(at[1], at[1] + at[2])], {
        type: u.endsWith('.jpg') ? 'image/jpeg' : 'image/webp',
      });
    } else b = await (await fetch(u)).blob();
    return createImageBitmap(b, {
      premultiplyAlpha: 'none',
      colorSpaceConversion: 'none',
      ...(px ? { resizeWidth: px, resizeHeight: px } : {}),
    });
  }
  async textures(js) {
    const d = this.d,
      [big, small] = js.px || [2048, 1024],
      mk = async (L, px, suf, fmt) => {
        const t = d.createTexture({
          size: [px, px, Math.max(L.length, 2)],
          format: fmt,
          mipLevelCount: Math.log2(px) + 1,
          usage: X.TEXTURE_BINDING | X.COPY_DST | X.RENDER_ATTACHMENT,
        });
        for (let i = 0; i < L.length; i += 4)
          await Promise.all(
            L.slice(i, i + 4).map(async (n, k) => {
              const im = await this.image(this.base + `tex/${n}_${suf}.webp`);
              d.queue.copyExternalImageToTexture({ source: im }, { texture: t, origin: [0, 0, i + k] }, [
                px,
                px,
              ]);
              im.close();
            }),
          );
        this.mips(t, L.length, fmt);
        return t.createView({ dimension: '2d-array' });
      };
    this.tA2 = await mk(js.tex2048, big, 'a', 'rgba8unorm-srgb');
    this.tN2 = await mk(js.tex2048, big, 'n', 'rgba8unorm');
    this.tA1 = await mk(js.tex1024, small, 'a', 'rgba8unorm-srgb');
    this.tN1 = await mk(js.tex1024, small, 'n', 'rgba8unorm');
  }
  async lights(l) {
    const d = this.d,
      s = l.s,
      e5 = (w, h, ms) => {
        const t = d.createTexture({
          size: [w, h],
          format: 'rgb9e5ufloat',
          mipLevelCount: ms.length,
          usage: X.TEXTURE_BINDING | X.COPY_DST,
        });
        ms.forEach((a, i) => {
          const mw = Math.max(1, w >> i),
            mh = Math.max(1, h >> i);
          d.queue.writeTexture({ texture: t, mipLevel: i }, a, { bytesPerRow: mw * 4 }, [mw, mh]);
        });
        return t.createView();
      };
    const sq = (a) => Math.sqrt(a.length);
    const flip = (a, n) => {
      const o = new Uint32Array(a.length);
      for (let y = 0; y < n; y++) o.set(a.subarray((n - 1 - y) * n, (n - y) * n), y * n);
      return o;
    };
    this.lmv = ['interior', 'exterior', 'lawn'].map((k) => {
      const a = s['lm_' + k],
        n = sq(a);
      return e5(n, n, [flip(a, n)]);
    });
    const grey = () => e5(4, 4, [new Uint32Array(16).fill(0x80000000 | 256 | (256 << 9) | (256 << 18))]);
    this.rv = [0, 1, 2, 3].map((i) =>
      s[`refl${i}_0`]
        ? e5(
            ...l.meta.refl[i].sizes[0],
            [0, 1, 2, 3, 4, 5].map((j) => s[`refl${i}_${j}`]),
          )
        : grey(),
    );
    this.skv = s.sky ? e5(2048, 1024, [s.sky]) : grey();
    this.shB = ['in', 'out'].map((k) => this.buf(s['sh_' + k], U.STORAGE));
    this.dist = l.meta.dist
      .map((c, i) => {
        const a = s['dist' + i];
        if (!a) return null;
        const n = Math.sqrt(a.length / 4);
        const t = d.createTexture({
          size: [n, n],
          format: 'rgba8unorm',
          mipLevelCount: 1,
          usage: X.TEXTURE_BINDING | X.COPY_DST,
        });
        d.queue.writeTexture({ texture: t }, a, { bytesPerRow: n * 4 }, [n, n]);
        const v = new Float32Array([
          ...c[0],
          0,
          0,
          ...c[1],
          1,
          0,
          ...c[2],
          1,
          1,
          ...c[0],
          0,
          0,
          ...c[2],
          1,
          1,
          ...c[3],
          0,
          1,
        ]);
        const m = [0, 1, 2].map((k) => (c[0][k] + c[2][k]) / 2);
        return { v: this.buf(v, U.VERTEX), t: t.createView(), m };
      })
      .filter(Boolean);
  }
  async bodyInit(b) {
    const d = this.d,
      s = b.s,
      me = b.meta;
    const keys = [
      'pos',
      'nrm',
      'tan',
      'uv',
      'joints',
      'weights',
      'shape_elbow_l',
      'shape_elbow_l_nrm',
      'shape_elbow_r',
      'shape_elbow_r_nrm',
      'shape_seated',
      'shape_seated_nrm',
    ];
    let n = 0;
    const of = keys.map((k) => {
      const o = n;
      n += s[k].byteLength >> 2;
      return o;
    });
    const a = new Uint32Array(n);
    keys.forEach((k, i) => a.set(new Uint32Array(s[k].buffer, s[k].byteOffset, s[k].byteLength >> 2), of[i]));
    this.nb = s.pos.cnt;
    this.bsrc = this.buf(a, U.STORAGE);
    this.bout = d.createBuffer({ size: this.nb * 48, usage: U.STORAGE | U.VERTEX });
    this.bib = this.buf(s.idx, U.INDEX);
    this.bonB = d.createBuffer({ size: 160 * 64, usage: U.STORAGE | U.COPY_DST });
    this.bonA = new Float32Array(160 * 16);
    for (let i = 0; i < 160; i++) this.bonA.set(M.ident(), i * 16);
    this.bP = new Uint32Array(16);
    this.bP.set([this.nb, ...of.slice(1)]);
    this.bPf = new Float32Array(this.bP.buffer);
    this.bPb = d.createBuffer({ size: 64, usage: U.UNIFORM | U.COPY_DST });
    this.meta = me;
    const px1 = (r, g, bb, al = 255, f = 'rgba8unorm') => {
      const t = d.createTexture({ size: [1, 1], format: f, usage: X.TEXTURE_BINDING | X.COPY_DST });
      d.queue.writeTexture({ texture: t }, new Uint8Array([r, g, bb, al]), { bytesPerRow: 4 }, [1, 1]);
      return t.createView();
    };
    const W = px1(255, 255, 255),
      N = px1(128, 128, 255),
      O = px1(255, 128, 0),
      T = {};
    const lt = async (u, f) => {
      const im = await this.image(this.base + u);
      const t = d.createTexture({
        size: [im.width, im.height],
        format: f,
        mipLevelCount: Math.floor(Math.log2(Math.max(im.width, im.height))) + 1,
        usage: X.TEXTURE_BINDING | X.COPY_DST | X.RENDER_ATTACHMENT,
      });
      d.queue.copyExternalImageToTexture({ source: im }, { texture: t }, [im.width, im.height]);
      this.mips(t, 1, f);
      return t.createView();
    };
    for (const k in me.textures) {
      const q = me.textures[k];
      T[k] = {
        a: q.albedo ? await lt(q.albedo, 'rgba8unorm-srgb') : W,
        n: q.normal ? await lt(q.normal, 'rgba8unorm') : null,
        o: q.orm ? await lt(q.orm, 'rgba8unorm') : null,
      };
    }
    me.parts = me.parts.filter((p) => p.indexCount);
    const TY = { skin: 5, nail: 5, shirt: 4, trousers: 1, watch_strap: 0 };
    this.parts = me.parts.map((p) => {
      const m = me.materials[p.material] || {},
        tk =
          p.texture ||
          p.tex ||
          (p.material === 'skin'
            ? p.name.startsWith('hand')
              ? 'hand'
              : p.name.startsWith('forearm')
                ? 'arm'
                : 'body'
            : p.material === 'nail'
              ? 'hand'
              : T[p.material]
                ? p.material
                : null),
        t = T[tk] || {};
      const c = m.baseColorLinear || [1, 1, 1];
      const ub = this.buf(
        new Float32Array([
          ...c,
          m.metallic || 0,
          t.o ? -1 : (m.roughness ?? m.roughnessIfNoOrm ?? 0.5),
          TY[p.material] ?? 0,
          m.alphaMask ? m.cutoff : 0,
          t.n ? 1 : 0,
        ]),
        U.UNIFORM,
      );
      return {
        ...p,
        ub,
        t: { a: t.a || W, n: t.n || N, o: t.o || O },
        head: !!p.hideInFirstPerson,
        glass: p.material === 'watch_glass',
        fine: p.material === 'hair_fine',
      };
    });
  }
  async pipes() {
    const d = this.d,
      vb = (f, l, st) => ({ arrayStride: st, attributes: [{ format: f, offset: 0, shaderLocation: l }] });
    const env = [
      vb('float32x3', 0, 12),
      vb('snorm16x2', 1, 4),
      vb('float32x2', 2, 8),
      vb('uint32', 3, 4),
      vb('unorm8x4', 4, 4),
      vb('unorm8x4', 5, 4),
    ];
    const bodyV = [
      {
        arrayStride: 48,
        attributes: [
          { format: 'float32x3', offset: 0, shaderLocation: 0 },
          { format: 'snorm16x2', offset: 12, shaderLocation: 1 },
          { format: 'snorm16x2', offset: 16, shaderLocation: 2 },
          { format: 'float32x2', offset: 20, shaderLocation: 3 },
          { format: 'float32x3', offset: 28, shaderLocation: 4 },
          { format: 'float32', offset: 40, shaderLocation: 5 },
        ],
      },
    ];
    const gT = ['rgba8unorm', 'rgba16float', 'rgba16float', 'rg16float'].map((format) => ({ format })),
      dg = { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'greater' },
      H = [{ format: 'rgba16float' }];
    const m = (k) => this.mod(k === 'shade' && this.view ? S.shadeView(this.view) : S[k], k);
    const gm = m('gbuffer'),
      tm = m('turf'),
      bm = m('body'),
      sm = m('shadow'),
      fm = m('forward'),
      pm = m('post');
    const V = GPUShaderStage.VERTEX,
      Fr = GPUShaderStage.FRAGMENT,
      C = GPUShaderStage.COMPUTE;
    const b = (i, v, o) => ({ binding: i, visibility: v, ...o });
    const st = { buffer: { type: 'read-only-storage' } },
      un = { buffer: { type: 'uniform' } },
      tx = (dim = '2d', s = 'float') => ({ texture: { viewDimension: dim, sampleType: s } }),
      sa = { sampler: { type: 'filtering' } },
      sac = { sampler: { type: 'comparison' } },
      dt = tx('2d', 'depth');
    const BL = (e) => d.createBindGroupLayout({ entries: e });
    this.L = {
      F: BL([b(0, V | Fr | C, un)]),
      G: BL([
        b(0, Fr | V, st),
        b(1, V | Fr, st),
        b(2, Fr, sa),
        ...[3, 4, 5, 6].map((i) => b(i, Fr, tx('2d-array'))),
        ...[7, 8, 9].map((i) => b(i, Fr, tx())),
        b(10, Fr, st),
        b(11, Fr, st),
        b(12, Fr, sa),
      ]),
      T: BL([b(0, V, st), b(1, Fr, tx()), b(2, Fr, sa)]),
      B: BL([b(0, V | Fr, un), b(1, Fr, tx()), b(2, Fr, tx()), b(3, Fr, tx()), b(4, Fr, sa)]),
      Lt: BL([
        b(0, Fr, dt),
        b(1, Fr, dt),
        b(2, Fr, sac),
        b(3, Fr, sa),
        ...[4, 5, 6, 7, 8].map((i) => b(i, Fr, tx())),
      ]),
      D: BL([b(0, Fr, tx()), b(1, Fr, tx()), b(2, Fr, tx()), b(3, Fr, dt), b(4, Fr, tx())]),
      FG: BL([b(0, Fr, st), b(1, Fr, st), b(2, V, st), b(3, Fr, tx())]),
      X1: BL([b(0, Fr, tx())]),
      X2: BL([b(1, Fr, un), b(2, Fr, tx()), b(3, Fr, sa)]),
      S: BL([b(0, Fr, st), b(1, V | Fr, st), b(2, Fr, sa), b(5, Fr, tx('2d-array'))]),
      P: BL([
        b(0, Fr, tx()),
        b(1, Fr, tx()),
        b(2, Fr, tx('2d', 'unfilterable-float')),
        b(3, Fr, dt),
        b(4, Fr, sa),
      ]),
      E: BL([b(0, C, tx()), b(1, C, { buffer: { type: 'storage' } })]),
      Z: BL([
        b(0, Fr, tx()),
        b(1, Fr, tx()),
        b(2, Fr, sa),
        b(3, Fr, st),
        b(4, Fr, dt),
        b(5, Fr, tx('2d', 'unfilterable-float')),
      ]),
      K: BL([b(0, C, st), b(1, C, st), b(2, C, { buffer: { type: 'storage' } }), b(3, C, un)]),
    };
    const L = this.L,
      PL = (...x) => d.createPipelineLayout({ bindGroupLayouts: x });
    const mk = (lay, vm, ve, bu, fr, ds, pr = {}) =>
      d.createRenderPipelineAsync({
        layout: lay,
        vertex: { module: vm, entryPoint: ve, buffers: bu, constants: pr.c },
        fragment: fr ? { module: fr[0], entryPoint: fr[1], targets: fr[2] } : undefined,
        depthStencil: ds,
        primitive: { topology: 'triangle-list', cullMode: pr.cull || 'none', unclippedDepth: false },
      });
    const add = [
        {
          format: 'rgba16float',
          blend: {
            color: { srcFactor: 'one', dstFactor: 'src-alpha' },
            alpha: { srcFactor: 'zero', dstFactor: 'one' },
          },
        },
      ],
      dr = { format: 'depth32float', depthWriteEnabled: false, depthCompare: 'greater' },
      f3 = [vb('float32x3', 0, 12)],
      Q = {},
      w = [];
    const P = (k, p) => w.push(p.then((x) => (Q[k] = x)));
    P('g', mk(PL(L.F, L.G), gm, 'vs', env, [gm, 'fs', gT], dg));
    P(
      't',
      mk(
        PL(L.F, L.T),
        tm,
        'vs',
        [vb('float32x3', 0, 12), vb('snorm16x2', 1, 4), vb('unorm8x4', 2, 4), vb('unorm8x4', 3, 4)],
        [tm, 'fs', gT],
        dg,
      ),
    );
    P('b', mk(PL(L.F, L.G, L.B), bm, 'vs', bodyV, [bm, 'fs', gT], dg));
    const sds = {
      format: 'depth32float',
      depthWriteEnabled: true,
      depthCompare: 'greater',
      depthBias: -1,
      depthBiasSlopeScale: -1.2,
    };
    for (const c of [0, 1]) {
      P('s' + c, mk(PL(L.F, L.S), sm, 'vs', [env[0], env[2], env[5]], null, sds, { c: { C: c } }));
      P(
        'sa' + c,
        mk(PL(L.F, L.S), sm, 'vs', [env[0], env[2], env[5]], [sm, 'fsA', []], sds, { c: { C: c } }),
      );
      P('sb' + c, mk(PL(L.F), sm, 'vsP', [vb('float32x3', 0, 48)], null, sds, { c: { C: c } }));
      P(
        'sc' + c,
        mk(PL(L.F), sm, 'vsP', [vb('float32x3', 0, 32)], [sm, 'fsCurtain', []], sds, { c: { C: c } }),
      );
    }
    const sh = m('shade');
    P('l', mk(PL(L.F, L.Lt, L.D), sh, 'vs', [], [sh, 'fs', H]));
    P(
      'fd',
      mk(
        PL(L.F, L.Lt, L.FG, L.X1),
        fm,
        'vsD',
        [
          {
            arrayStride: 20,
            attributes: [
              { format: 'float32x3', offset: 0, shaderLocation: 0 },
              { format: 'float32x2', offset: 12, shaderLocation: 1 },
            ],
          },
        ],
        [fm, 'fsD', add],
        dr,
      ),
    );
    P(
      'fc',
      mk(
        PL(L.F, L.Lt, L.FG),
        fm,
        'vsC',
        [
          {
            arrayStride: 32,
            attributes: [
              { format: 'float32x3', offset: 0, shaderLocation: 0 },
              { format: 'float32x3', offset: 12, shaderLocation: 1 },
              { format: 'float32x2', offset: 24, shaderLocation: 2 },
            ],
          },
        ],
        [fm, 'fsC', add],
        dr,
      ),
    );
    P('fg', mk(PL(L.F, L.Lt, L.FG), fm, 'vsG', [env[0], env[1]], [fm, 'fsG', add], dr));
    P('fw', mk(PL(L.F, L.Lt, L.FG), fm, 'vsW', bodyV, [fm, 'fsW', add], dr, { cull: 'none' }));
    P('fm', mk(PL(L.F, L.Lt, L.FG, L.X2), fm, 'vsM', bodyV, [fm, 'fsM', H], dg));
    L.Cp = BL([b(0, Fr, tx()), b(1, Fr, tx()), b(2, Fr, tx()), b(3, Fr, tx()), b(4, Fr, dt), b(5, Fr, un)]);
    {
      const cm = m('capture');
      P('cap', mk(PL(L.F, L.Cp), cm, 'vs', [], [cm, 'fs', H]));
    }
    P('taa', mk(PL(L.F, L.P), pm, 'vs', [], [pm, 'taa', H]));
    const dn = this.downM,
      L0 = BL([b(0, Fr, tx()), b(1, Fr, sa)]);
    this.L.dn = L0;
    P('dn', mk(PL(L0), dn, 'vs', [], [dn, 'dn', H]));
    P(
      'up',
      mk(
        PL(L0),
        dn,
        'vs',
        [],
        [
          dn,
          'up',
          [
            {
              format: 'rgba16float',
              blend: {
                color: { srcFactor: 'constant', dstFactor: 'one-minus-constant' },
                alpha: { srcFactor: 'one', dstFactor: 'zero' },
              },
            },
          ],
        ],
      ),
    );
    const fi = m('final');
    P('fin', mk(PL(L.F, L.Z), fi, 'vs', [], [fi, 'fs', [{ format: this.fmt }]]));
    P('fin8', mk(PL(L.F, L.Z), fi, 'vs', [], [fi, 'fs', [{ format: 'rgba8unorm' }]]));
    P('ex', d.createComputePipelineAsync({ layout: PL(L.F, L.E), compute: { module: m('expo') } }));
    P('sk', d.createComputePipelineAsync({ layout: PL(L.K), compute: { module: m('skin') } }));
    await Promise.all(w);
    this.P = Q;
    const g = (l, e) =>
      d.createBindGroup({
        layout: l,
        entries: e.map(([i, r]) => ({ binding: i, resource: r instanceof GPUBuffer ? { buffer: r } : r })),
      });
    this.g = g;
    this.gF = g(L.F, [[0, this.F]]);
    this.gG = g(L.G, [
      [0, this.Mb],
      [1, this.Db],
      [2, this.sm],
      [3, this.tA2],
      [4, this.tN2],
      [5, this.tA1],
      [6, this.tN1],
      [7, this.lmv[0]],
      [8, this.lmv[1]],
      [9, this.lmv[2]],
      [10, this.shB[0]],
      [11, this.shB[1]],
      [12, this.sl],
    ]);
    this.gT = g(L.T, [
      [0, this.instB],
      [1, this.lmv[2]],
      [2, this.sl],
    ]);
    this.gS = g(L.S, [
      [0, this.Mb],
      [1, this.Db],
      [2, this.sm],
      [5, this.tA1],
    ]);
    this.bindLight();
    this.gK = g(L.K, [
      [0, this.bsrc],
      [1, this.bonB],
      [2, this.bout],
      [3, this.bPb],
    ]);
    for (const p of this.parts) {
      p.g = g(L.B, [
        [0, p.ub],
        [1, p.t.a],
        [2, p.t.n],
        [3, p.t.o],
        [4, this.sm],
      ]);
      p.gm = g(L.X2, [
        [1, p.ub],
        [2, p.t.a],
        [3, this.sm],
      ]);
    }
    for (const q of this.dist) q.g = g(L.X1, [[0, q.t]]);
  }
  setQuality({ scale, turf, shadow }) {
    this.scale = scale;
    this.turfDensity = turf;
    if (!this.shT || shadow.every((n, i) => n === this.sh[i])) return;
    this.sh = shadow;
    this.shT.forEach((t) => t.destroy());
    this.shT = shadow.map((n) =>
      this.d.createTexture({
        size: [n, n],
        format: 'depth32float',
        usage: X.RENDER_ATTACHMENT | X.TEXTURE_BINDING,
      }),
    );
    this.bindLight();
  }
  /** Loads the captured room; the picture works without it. */
  async loadCapture(src, onp) {
    const l = new SplatLayer(this.d, { depthFormat: null });
    await l.load((await pbin(src, onp)).raw);
    this.capB = this.d.createBuffer({ size: 16, usage: U.UNIFORM | U.COPY_DST });
    this.splats = l;
    this.rw = 0;
  }
  bindLight() {
    this.gL = this.g(this.L.Lt, [
      [0, this.shT[0].createView()],
      [1, this.shT[1].createView()],
      [2, this.sc],
      [3, this.sr],
      [4, this.skv],
      ...this.rv.map((v, i) => [5 + i, v]),
    ]);
  }
  resize(w, h) {
    const c = this.cv;
    w = w || Math.max(2, Math.round(c.clientWidth * devicePixelRatio));
    h = h || Math.max(2, Math.round(c.clientHeight * devicePixelRatio));
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }
    const k = this.scale * (this.adapt || 1),
      rw = Math.max(2, Math.round(w * k)),
      rh = Math.max(2, Math.round(h * k));
    if (this.rw === rw && this.rh === rh && this.ow === w) return;
    this.rw = rw;
    this.rh = rh;
    this.ow = w;
    this.oh = h;
    const d = this.d,
      g = this.g,
      L = this.L;
    (this.rt || []).forEach((t) => t.destroy());
    this.rt = [];
    const T = (f, x = rw, y = rh, u = 0, m = 1) => {
      const t = d.createTexture({
        size: [x, y],
        format: f,
        mipLevelCount: m,
        usage: X.RENDER_ATTACHMENT | X.TEXTURE_BINDING | u,
      });
      this.rt.push(t);
      return t;
    };
    this.G = ['rgba8unorm', 'rgba16float', 'rgba16float', 'rg16float'].map((f) => T(f).createView());
    this.Dp = T('depth32float').createView();
    this.H0 = T('rgba16float').createView();
    this.Hs = this.splats ? T('rgba16float').createView() : null;
    this.Sp = this.splats ? T('rgba16float').createView() : null;
    this.Hi = [0, 1].map(() => T('rgba16float', rw, rh, X.COPY_SRC).createView());
    this.Mi = T('rgba16float').createView();
    this.Md = T('depth32float').createView();
    this.B = [];
    let x = rw,
      y = rh;
    for (let i = 0; i < 6; i++) {
      x = Math.max(2, x >> 1);
      y = Math.max(2, y >> 1);
      this.B.push(T('rgba16float', x, y).createView());
    }
    this.gD = [0, 1].map((i) =>
      g(L.D, [
        [0, this.G[0]],
        [1, this.G[1]],
        [2, this.G[2]],
        [3, this.Dp],
        [4, this.Hi[i]],
      ]),
    );
    this.gFG = [
      g(L.FG, [
        [0, this.shB[0]],
        [1, this.shB[1]],
        [2, this.Db],
        [3, this.Mi],
      ]),
      g(L.FG, [
        [0, this.shB[0]],
        [1, this.shB[1]],
        [2, this.Db],
        [3, this.dist[0]?.t || this.skv],
      ]),
    ];
    if (this.splats)
      this.gCap = g(L.Cp, [
        [0, this.Hs],
        [1, this.Sp],
        [2, this.G[1]],
        [3, this.G[2]],
        [4, this.Dp],
        [5, this.capB],
      ]);
    this.gP = [0, 1].map((i) =>
      g(L.P, [
        [0, this.H0],
        [1, this.Hi[i]],
        [2, this.G[3]],
        [3, this.Dp],
        [4, this.sl],
      ]),
    );
    this.gE = [0, 1].map((i) =>
      g(L.E, [
        [0, this.Hi[i]],
        [1, this.exB],
      ]),
    );
    this.gZ = [0, 1].map((i) =>
      g(L.Z, [
        [0, this.Hi[i]],
        [1, this.B[0]],
        [2, this.sl],
        [3, this.exB],
        [4, this.Dp],
        [5, this.G[3]],
      ]),
    );
    this.gdn = [0, 1].map((i) =>
      [this.Hi[i], ...this.B].map((v) =>
        g(L.dn, [
          [0, v],
          [1, this.sl],
        ]),
      ),
    );
    this.first = true;
  }
  shadowM(c, half, rng, res) {
    const s = this.js.sun,
      l = Math.hypot(s[0], s[2]),
      r = [-s[2] / l, 0, s[0] / l].map((v) => -v),
      u = [s[1] * r[2] - s[2] * r[1], s[2] * r[0] - s[0] * r[2], s[0] * r[1] - s[1] * r[0]],
      dt = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
      t = (2 * half) / res,
      cx = Math.round(dt(c, r) / t) * t,
      cy = Math.round(dt(c, u) / t) * t,
      cz = dt(c, s);
    return new Float32Array([
      r[0] / half,
      u[0] / half,
      s[0] / rng,
      0,
      r[1] / half,
      u[1] / half,
      s[1] / rng,
      0,
      r[2] / half,
      u[2] / half,
      s[2] / rng,
      0,
      -cx / half,
      -cy / half,
      -cz / rng + 0.5,
      1,
    ]);
  }
  setCurtain(w, a, nx, ny) {
    // Catmull-Rom refinement of the simulated cloth, 40x40 to 118x79
    const KX = 118,
      KY = 79,
      o = (this.co ??= [0, 1].map(() => new Float32Array(KX * KY * 8)))[w],
      T = (this.ct ??= new Float32Array(KX * ny * 3));
    const cr = (p0, p1, p2, p3, t) =>
      0.5 *
      (2 * p1 +
        (p2 - p0) * t +
        (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t +
        (3 * p1 - p0 - 3 * p2 + p3) * t * t * t);
    for (let j = 0; j < ny; j++)
      for (let i = 0; i < KX; i++) {
        const x = Math.min(i / 3, nx - 1.0001),
          k = Math.floor(x),
          t = x - k,
          g = (q) => (j * nx + Math.max(0, Math.min(nx - 1, q))) * 3;
        for (let c = 0; c < 3; c++)
          T[(j * KX + i) * 3 + c] = cr(a[g(k - 1) + c], a[g(k) + c], a[g(k + 1) + c], a[g(k + 2) + c], t);
      }
    for (let j = 0; j < KY; j++)
      for (let i = 0; i < KX; i++) {
        const y = j / 2,
          k = Math.min(Math.floor(y), ny - 1),
          t = y - k,
          g = (q) => (Math.max(0, Math.min(ny - 1, q)) * KX + i) * 3,
          p = (j * KX + i) * 8;
        for (let c = 0; c < 3; c++)
          o[p + c] = t ? cr(T[g(k - 1) + c], T[g(k) + c], T[g(k + 1) + c], T[g(k + 2) + c], t) : T[g(k) + c];
        o[p + 6] = (i / 117) * 1.2;
        o[p + 7] = (j / 78) * 2.65;
      }
    for (let j = 0; j < KY; j++)
      for (let i = 0; i < KX; i++) {
        const q = (a, b) => (Math.max(0, Math.min(KY - 1, b)) * KX + Math.max(0, Math.min(KX - 1, a))) * 8,
          l = q(i - 1, j),
          r = q(i + 1, j),
          u = q(i, j - 1),
          v = q(i, j + 1),
          ax = o[r] - o[l],
          ay = o[r + 1] - o[l + 1],
          az = o[r + 2] - o[l + 2],
          bx = o[v] - o[u],
          by = o[v + 1] - o[u + 1],
          bz = o[v + 2] - o[u + 2];
        let x = ay * bz - az * by,
          y = az * bx - ax * bz,
          z = ax * by - ay * bx;
        const n = 1 / (Math.hypot(x, y, z) || 1),
          p = (j * KX + i) * 8;
        o[p + 3] = x * n;
        o[p + 4] = y * n;
        o[p + 5] = z * n;
      }
    this.d.queue.writeBuffer(this.cvb[w], 0, o);
  }
  /** s: plain object of simulation state (see sim.js). Optional s.camera overrides the eye for inspection. */
  render(s, dt, target) {
    const d = this.d,
      q = d.queue,
      f = this.Fa,
      fr = this.frame++,
      W = this.rw,
      Hh = this.rh,
      asp = W / Hh;
    const cam = s.camera || M.fromQT(s.eyeQuat, s.eyePos),
      view = M.inv(cam);
    const j = [halton((fr % 16) + 1, 2) - 0.5, halton((fr % 16) + 1, 3) - 0.5];
    const fov = ((s.fov || this.fov) * Math.PI) / 180;
    const p = M.proj(fov, asp, NEAR, (j[0] * 2) / W, (-j[1] * 2) / Hh),
      pn = M.proj(fov, asp, NEAR),
      vp = M.mul(p, view),
      vn = M.mul(pn, view);
    const pv = this.first ? vn : this.pvp;
    this.pvp = vn;
    const eye = [cam[12], cam[13], cam[14]];
    const fw = [-cam[8], 0, -cam[10]],
      fl = Math.hypot(fw[0], fw[2]) || 1;
    const c0 =
      s.camera && !s.keepNear
        ? [eye[0] - cam[8] * 2, eye[1] - cam[9] * 2, eye[2] - cam[10] * 2]
        : [eye[0] + (fw[0] / fl) * 1.1, eye[1] - 0.75, eye[2] + (fw[2] / fl) * 1.1];
    const s0 = this.shadowM(c0, 2.6, 24, this.sh[0]),
      s1 = this.shadowM([0, 0.9, -1.4], 9.6, 44, this.sh[1]);
    f.set(view, 0);
    f.set(p, 16);
    f.set(vp, 32);
    f.set(M.inv(vp), 48);
    f.set(pv, 64);
    f.set(vn, 80);
    f.set(s0, 96);
    f.set(s1, 112);
    f.set([...eye, s.simTime], 128);
    f.set([...this.js.sun, 0.005], 132);
    f.set([...this.js.sunE, s.focusDist || 2], 136);
    f.set([2.6, 9.6, 24, 44], 140);
    f.set(s.gust, 144);
    f.set(this.pg || s.gust, 148);
    f.set([s.simTime % 64, fr % 64, this.taa ? 0 : 1, this.ow], 152);
    f.set([W, Hh, 1 / W, 1 / Hh], 156);
    for (let i = 0; i < 8; i++) {
      const b = s.branch.subarray(i * 8, i * 8 + 3);
      f.set(
        [b[0], b[1], b[2], i === 0 ? s.lid || 0 : i === 1 ? (this.motionBlur === false ? 0 : 1) : 0],
        160 + i * 4,
      );
      f.set(
        this.pb ? [this.pb[i * 8], this.pb[i * 8 + 1], this.pb[i * 8 + 2], 0] : [b[0], b[1], b[2], 0],
        192 + i * 4,
      );
    }
    for (let i = 0; i < 3; i++)
      f.set(
        [s.cushionPos[i * 3], s.cushionPos[i * 3 + 1], s.cushionPos[i * 3 + 2], s.cushion[i]],
        224 + i * 4,
      );
    const fb = (n) => {
      const k = this.bones.findIndex((b) => b.name === n),
        B = this.bones[k],
        m = s.bone,
        o = k * 16,
        h = B.tail || B.head;
      return [0, 1, 2].map(
        (c) => m[o + c] * h[0] + m[o + 4 + c] * h[1] + m[o + 8 + c] * h[2] + m[o + 12 + c],
      );
    };
    ['foot_l', 'foot_r'].forEach((n, i) => {
      const x = fb(n);
      f.set([x[0], x[1], x[2], x[2] < -3 && x[1] < 0.12 ? 1 : 0], 236 + i * 4);
    });
    f.set([0.35, this.ev, this.first || s.resetExposure ? -1 : dt, NEAR], 244);
    const mz = s.doorS < 1.2 || eye[0] > s.doorS - 1 ? -0.08 : -0.16;
    f.set([this.cine, mz, j[0], j[1]], 248);
    q.writeBuffer(this.F, 0, f);
    this.pg = s.gust.slice();
    this.pb = s.branch.slice();
    const dm = M.trans(s.doorS, 0, 0),
      mm = M.fromQT(s.mugQuat, s.mugPos),
      pm = this.pm || { door: dm, mug: mm };
    this.js.draws.forEach((x, i) => {
      const m = x.group === 'door' || x.group === 'glass_door' ? 'door' : x.group === 'mug' ? 'mug' : 0;
      if (m) {
        this.Da.set(m === 'door' ? dm : mm, i * 36);
        this.Da.set(pm[m], i * 36 + 16);
      }
    });
    this.pm = { door: dm, mug: mm };
    q.writeBuffer(this.Db, 0, this.Da);
    // body
    if (this.first) this.bonA.set(s.bone, 80 * 16);
    else this.bonA.copyWithin(80 * 16, 0, 80 * 16);
    this.bonA.set(s.bone, 0);
    if (this.first) this.bonA.set(s.bone, 80 * 16);
    q.writeBuffer(this.bonB, 0, this.bonA);
    const ix = (n) => this.bones.findIndex((b) => b.name === n),
      ang = (a, b) => {
        const m = s.bone,
          A = ix(a) * 16,
          B = ix(b) * 16;
        let t = 0;
        for (let c = 0; c < 3; c++) for (let r = 0; r < 3; r++) t += m[A + c * 4 + r] * m[B + c * 4 + r];
        return Math.acos(Math.max(-1, Math.min(1, (t - 1) / 2)));
      },
      cl = (x) => Math.max(0, Math.min(1, x)),
      R = Math.PI / 180;
    this.bPf.set(
      [
        cl(ang('upperarm_l', 'lowerarm_l') / (62 * R)),
        cl(ang('upperarm_r', 'lowerarm_r') / (62 * R)),
        cl((ang('pelvis', 'thigh_l') + ang('pelvis', 'thigh_r')) / 2 / (84 * R)),
        0,
      ],
      12,
    );
    q.writeBuffer(this.bPb, 0, this.bP);
    [0, 1].forEach((w) => s.curtain && this.setCurtain(w, s.curtain[w], 40, 40));
    const en = d.createCommandEncoder(),
      P = this.P,
      k = fr & 1;
    {
      const c = en.beginComputePass();
      c.setPipeline(P.sk);
      c.setBindGroup(0, this.gK);
      c.dispatchWorkgroups(Math.ceil(this.nb / 64));
      c.end();
    }
    const D = this.js.draws,
      env = (pa, list) => {
        pa.setIndexBuffer(this.ib, 'uint32');
        for (const i of list) pa.drawIndexed(D[i].count, 1, D[i].first, 0, i);
      };
    this.op ??= D.map((x, i) => i).filter((i) => !D[i].group.startsWith('glass'));
    this.isA ??= D.map((x) => !!this.js.materials[x.mat].alpha);
    for (const c of [0, 1]) {
      const pa = en.beginRenderPass({
        colorAttachments: [],
        depthStencilAttachment: {
          view: this.shT[c].createView(),
          depthClearValue: 0,
          depthLoadOp: 'clear',
          depthStoreOp: 'store',
        },
      });
      pa.setBindGroup(0, this.gF);
      const m = c ? s1 : s0,
        ok = (i) => {
          if (D[i].group === 'lawn') return false;
          if (D[i].group === 'door' || D[i].group === 'mug' || c) return true;
          let a = [9, 9],
            b = [-9, -9];
          for (let n = 0; n < 8; n++) {
            const v = [
              n & 1 ? D[i].hi[0] : D[i].lo[0],
              n & 2 ? D[i].hi[1] : D[i].lo[1],
              n & 4 ? D[i].hi[2] : D[i].lo[2],
            ];
            for (const e of [0, 1]) {
              const t = m[e] * v[0] + m[4 + e] * v[1] + m[8 + e] * v[2] + m[12 + e];
              a[e] = Math.min(a[e], t);
              b[e] = Math.max(b[e], t);
            }
          }
          return a[0] < 1 && b[0] > -1 && a[1] < 1 && b[1] > -1;
        };
      const L = this.op.filter(ok);
      pa.setVertexBuffer(0, this.vb[0]);
      pa.setVertexBuffer(1, this.vb[2]);
      pa.setVertexBuffer(2, this.vb[5]);
      pa.setBindGroup(1, this.gS);
      pa.setPipeline(P['s' + c]);
      env(
        pa,
        L.filter((i) => !this.isA[i]),
      );
      pa.setPipeline(P['sa' + c]);
      env(
        pa,
        L.filter((i) => this.isA[i]),
      );
      if (!s.hideBody) {
        pa.setPipeline(P['sb' + c]);
        pa.setVertexBuffer(0, this.bout);
        pa.setIndexBuffer(this.bib, 'uint32');
        for (const x of this.parts) if (!x.glass && !x.fine) pa.drawIndexed(x.indexCount, 1, x.firstIndex);
      }
      if (s.curtain) {
        pa.setPipeline(P['sc' + c]);
        pa.setIndexBuffer(this.cib, 'uint32');
        for (const v of this.cvb) {
          pa.setVertexBuffer(0, v);
          pa.drawIndexed(this.cic);
        }
      }
      pa.end();
    }
    {
      const pa = en.beginRenderPass({
        colorAttachments: this.G.map((view) => ({
          view,
          clearValue: [0, 0, 0, 0],
          loadOp: 'clear',
          storeOp: 'store',
        })),
        depthStencilAttachment: {
          view: this.Dp,
          depthClearValue: 0,
          depthLoadOp: 'clear',
          depthStoreOp: 'store',
        },
      });
      pa.setBindGroup(0, this.gF);
      if (!s.hideBody) {
        pa.setPipeline(P.b);
        pa.setBindGroup(1, this.gG);
        pa.setVertexBuffer(0, this.bout);
        pa.setIndexBuffer(this.bib, 'uint32');
        for (const x of this.parts) {
          if (!x.indexCount || x.glass || (x.head && this.hideHead && !s.showHead)) continue;
          pa.setBindGroup(2, x.g);
          pa.drawIndexed(x.indexCount, 1, x.firstIndex);
        }
      }
      pa.setPipeline(P.g);
      pa.setBindGroup(1, this.gG);
      this.vb.forEach((v, i) => pa.setVertexBuffer(i, v));
      env(pa, this.op);
      pa.setPipeline(P.t);
      pa.setBindGroup(1, this.gT);
      this.tvb.forEach((v, i) => pa.setVertexBuffer(i, v));
      pa.setIndexBuffer(this.tib, 'uint32');
      const I = this.instA,
        n = I.length / 8,
        tl = this.turf.meta.tiles,
        fpx = W / (2 * Math.tan(fov / 2)),
        draws = [];
      for (let i = 0; i < n; i++) {
        const x = I[i * 8],
          z = I[i * 8 + 2],
          vx = view[0] * x + view[8] * z + view[12],
          vz = -(view[2] * x + view[10] * z + view[14]),
          vy = view[1] * x + view[9] * z + view[13];
        if (vz < -0.5) continue;
        const h = Math.tan(fov / 2);
        if (Math.abs(vx) > vz * h + 0.75 || Math.abs(vy) > (vz * h) / asp + 0.75) continue;
        const ds = Math.max(0.6, Math.hypot(vx, vy, vz)),
          k1 = Math.max(0.1, Math.min(2, Math.pow(((fpx / 900) * 2.6) / ds, 1.1))) * this.turfDensity,
          kf = k1 / 2; /*the second half of a tile is short infill for close views*/
        I[i * 8 + 6] = 1 / Math.sqrt(Math.min(1, k1));
        draws.push([i, I[i * 8 + 4], kf]);
      }
      q.writeBuffer(this.instB, 0, I);
      let tris = 0;
      for (const [i, t, kf] of draws) {
        const c = Math.floor((tl[t].count / 15) * kf) * 15;
        pa.drawIndexed(c, 1, tl[t].first, 0, i);
        tris += c / 3;
      }
      this.turfTris = tris;
      pa.end();
    }
    const cap =
      this.splats && this.capture !== false
        ? Math.max(0, Math.min(1, (eye[2] - 0.05) / 0.5, (eye[0] + 5.2) / 0.4, (5.2 - eye[0]) / 0.6))
        : 0;
    if (cap > 0) {
      q.writeBuffer(this.capB, 0, new Float32Array([cap, 0, 0, 0]));
      this.splats.encode(en, {
        view,
        proj: p,
        viewport: [W, Hh],
        colorView: this.Sp,
        depthView: null,
        colorLoadOp: 'clear',
      });
    }
    {
      const pa = en.beginRenderPass({
        colorAttachments: [{ view: cap > 0 ? this.Hs : this.H0, loadOp: 'clear', storeOp: 'store' }],
      });
      pa.setPipeline(P.l);
      pa.setBindGroup(0, this.gF);
      pa.setBindGroup(1, this.gL);
      pa.setBindGroup(2, this.gD[k]);
      pa.draw(3);
      pa.end();
    }
    if (cap > 0) {
      const pa = en.beginRenderPass({
        colorAttachments: [{ view: this.H0, loadOp: 'clear', storeOp: 'store' }],
      });
      pa.setPipeline(P.cap);
      pa.setBindGroup(0, this.gF);
      pa.setBindGroup(1, this.gCap);
      pa.draw(3);
      pa.end();
    }
    {
      const near = Math.abs(eye[2] + 0.1) < 7 && !s.hideBody;
      const pa = en.beginRenderPass({
        colorAttachments: [{ view: this.Mi, clearValue: [0, 0, 0, 0], loadOp: 'clear', storeOp: 'store' }],
        depthStencilAttachment: {
          view: this.Md,
          depthClearValue: 0,
          depthLoadOp: 'clear',
          depthStoreOp: 'discard',
        },
      });
      if (near) {
        pa.setPipeline(P.fm);
        pa.setBindGroup(0, this.gF);
        pa.setBindGroup(1, this.gL);
        pa.setBindGroup(2, this.gFG[1]);
        pa.setVertexBuffer(0, this.bout);
        pa.setIndexBuffer(this.bib, 'uint32');
        for (const x of this.parts)
          if (!x.glass && !x.fine) {
            pa.setBindGroup(3, x.gm);
            pa.drawIndexed(x.indexCount, 1, x.firstIndex);
          }
      }
      pa.end();
    }
    {
      const pa = en.beginRenderPass({
        colorAttachments: [{ view: this.H0, loadOp: 'load', storeOp: 'store' }],
        depthStencilAttachment: { view: this.Dp, depthReadOnly: true },
      });
      pa.setBindGroup(0, this.gF);
      pa.setBindGroup(1, this.gL);
      pa.setBindGroup(2, this.gFG[0]);
      if (this.dist.length) {
        pa.setPipeline(P.fd);
        const o = [...this.dist].sort(
          (a, b) =>
            Math.hypot(b.m[0] - eye[0], b.m[2] - eye[2]) - Math.hypot(a.m[0] - eye[0], a.m[2] - eye[2]),
        );
        for (const x of o) {
          pa.setBindGroup(3, x.g);
          pa.setVertexBuffer(0, x.v);
          pa.draw(6);
        }
      }
      const cu = () => {
          if (!s.curtain) return;
          pa.setPipeline(P.fc);
          pa.setIndexBuffer(this.cib, 'uint32');
          for (const v of this.cvb) {
            pa.setVertexBuffer(0, v);
            pa.drawIndexed(this.cic);
          }
        },
        gl = (n) => {
          if (s.hideGlass) return;
          pa.setPipeline(P.fg);
          pa.setVertexBuffer(0, this.vb[0]);
          pa.setVertexBuffer(1, this.vb[1]);
          env(
            pa,
            D.map((x, i) => i).filter((i) => D[i].group === n),
          );
        };
      if (eye[2] > 0) {
        gl('glass_fixed');
        gl('glass_door');
        cu();
      } else {
        cu();
        gl('glass_door');
        gl('glass_fixed');
      }
      if (!s.hideBody) {
        pa.setPipeline(P.fw);
        pa.setVertexBuffer(0, this.bout);
        pa.setIndexBuffer(this.bib, 'uint32');
        for (const x of this.parts) if (x.glass) pa.drawIndexed(x.indexCount, 1, x.firstIndex);
      }
      pa.end();
    }
    const fs = (p, v, g1, bl) => {
      const pa = en.beginRenderPass({
        colorAttachments: [{ view: v, loadOp: bl ? 'load' : 'clear', storeOp: 'store' }],
      });
      pa.setPipeline(p);
      g1.forEach((g, i) => pa.setBindGroup(i, g));
      if (bl) pa.setBlendConstant([bl, bl, bl, bl]);
      pa.draw(3);
      pa.end();
    };

    fs(P.taa, this.Hi[1 - k], [this.gF, this.gP[k]]);
    {
      const c = en.beginComputePass();
      c.setPipeline(P.ex);
      c.setBindGroup(0, this.gF);
      c.setBindGroup(1, this.gE[1 - k]);
      c.dispatchWorkgroups(1);
      c.end();
    }
    const g = this.gdn[1 - k];
    for (let i = 0; i < 6; i++) fs(P.dn, this.B[i], [g[i]]);
    for (let i = 4; i >= 0; i--) fs(P.up, this.B[i], [g[i + 2]], 0.62);
    fs(target ? P.fin8 : P.fin, target || this.ctx.getCurrentTexture().createView(), [
      this.gF,
      this.gZ[1 - k],
    ]);
    q.submit([en.finish()]);
    this.first = false;
  }
  async grab(s, dt) {
    const d = this.d,
      w = this.ow,
      h = this.oh,
      t = d.createTexture({ size: [w, h], format: 'rgba8unorm', usage: X.RENDER_ATTACHMENT | X.COPY_SRC });
    this.render(s, dt, t.createView());
    const bpr = Math.ceil((w * 4) / 256) * 256,
      b = d.createBuffer({ size: bpr * h, usage: U.COPY_DST | U.MAP_READ }),
      en = d.createCommandEncoder();
    en.copyTextureToBuffer({ texture: t }, { buffer: b, bytesPerRow: bpr }, [w, h]);
    d.queue.submit([en.finish()]);
    await b.mapAsync(GPUMapMode.READ);
    const src = new Uint8Array(b.getMappedRange()),
      o = new Uint8ClampedArray(w * h * 4);
    for (let y = 0; y < h; y++) o.set(src.subarray(y * bpr, y * bpr + w * 4), y * w * 4);
    b.destroy();
    t.destroy();
    return new ImageData(o, w, h);
  }
}
