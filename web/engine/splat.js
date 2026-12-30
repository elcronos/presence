// WebGPU Gaussian splat layer: compute decode/project -> GPU radix sort -> instanced quads.
// The maths mirrors gs/train/core.hpp exactly (3-sigma shifted kernel, Mip filter, softplus colour).
//
//   const layer = new SplatLayer(device, {colorFormat:'rgba16float', depthFormat:'depth32float', reverseZ:true});
//   await layer.load('assets/room.pbin');
//   layer.encode(encoder, {view, proj, viewport:[w,h], colorView, depthView});       // premultiplied "over" into linear HDR
//   layer.expectedDepthView   r32float, metres along the view axis, 0 where splat coverage < 0.5   (valid after encode)
//   layer.accumView           rg16float, (sum w z, coverage)
//   layer.encodeDepthMerge(encoder, {depthView, proj})   optional: writes splat depth into the depth buffer for later passes
//
// view/proj: column-major, right-handed, camera looks down -Z, WebGPU clip space (z in 0..1). Off-centre (jittered) proj is supported.
// depthView is only read by encode(), so it may stay bound elsewhere as a read-only depth texture.

const COMMON = /* wgsl */ `
struct U { view: mat4x4f, proj: mat4x4f, cam: vec4f, viewport: vec2f, count: u32, pad: u32 };
struct Info { draw: vec4u, blocks: vec4u, scan0: vec4u, count: u32, nBlocks: u32, p0: u32, p1: u32 };
`;
const constants = (m) => /* wgsl */ `
const ZNEAR = f32(${m.near}); const AA = f32(${m.aaVariance}); const CUT = f32(${m.cutoff}); const DETEPS = f32(${m.detEps}); const BETA = f32(${m.softplus});
`;
const PROJECT = /* wgsl */ `
struct Atom { draw: vec4u, blocks: vec4u, scan0: vec4u, count: atomic<u32>, nBlocks: u32, p0: u32, p1: u32 };
@group(0) @binding(0) var<uniform> u: U;
@group(0) @binding(1) var<storage, read> chunks: array<vec4f>;
@group(0) @binding(2) var<storage, read> splats: array<u32>;
@group(0) @binding(3) var<storage, read> book: array<u32>;
@group(0) @binding(4) var<storage, read_write> out2d: array<vec4u>;
@group(0) @binding(5) var<storage, read_write> keys: array<u32>;
@group(0) @binding(6) var<storage, read_write> vals: array<u32>;
@group(0) @binding(7) var<storage, read_write> info: Atom;
fn hi(x: u32) -> f32 { return f32(x >> 16u); }
fn lo(x: u32) -> f32 { return f32(x & 0xffffu); }
fn outside(d: f32, s: vec3f) -> bool { return d < 0.0 && d * d > 9.0 * dot(s, s); }
fn softplus(x: vec3f) -> vec3f { let a = BETA * x; return select(log(1.0 + exp(min(a, vec3f(30.0)))) / BETA, x, a > vec3f(30.0)); }
@compute @workgroup_size(256) fn project(@builtin(global_invocation_id) gid: vec3u) {
  let i = gid.x + gid.y * 16776960u; if (i >= u.count) { return; }
  let c = (i >> 8u) * 4u; let w = i * 6u; let c0 = chunks[c]; let c1 = chunks[c + 1u];
  let w0 = splats[w]; let w1 = splats[w + 1u]; let w2 = splats[w + 2u];
  let p = c0.xyz + vec3f(lo(w0), hi(w0), lo(w1)) / 65535.0 * c1.xyz;
  let vg = (u.view * vec4f(p, 1.0)).xyz; let t = vec3f(vg.x, -vg.y, -vg.z);      // OpenCV axes: y down, z forward
  if (!(t.z > ZNEAR)) { return; }
  let half = u.viewport * 0.5; let f = vec2f(u.proj[0][0], u.proj[1][1]) * half;
  let ctr = half * vec2f(1.0 - u.proj[2][0], 1.0 + u.proj[2][1]); let iz = 1.0 / t.z;
  let uv = f * t.xy * iz + ctr;
  let r0 = vec3f(u.view[0][0], u.view[1][0], u.view[2][0]); let r1 = -vec3f(u.view[0][1], u.view[1][1], u.view[2][1]); let r2 = -vec3f(u.view[0][2], u.view[1][2], u.view[2][2]);
  let m0 = f.x * iz * (r0 - t.x * iz * r2); let m1 = f.y * iz * (r1 - t.y * iz * r2);
  let w3 = splats[w + 3u]; let big = w3 & 3u; let q3 = vec3f(f32((w3 >> 2u) & 1023u), f32((w3 >> 12u) & 1023u), f32(w3 >> 22u)) / 1023.0 * 1.41421356 - 0.70710678;
  let l = sqrt(max(0.0, 1.0 - dot(q3, q3))); var q: vec4f;                       // (w,x,y,z)
  switch (big) { case 0u: { q = vec4f(l, q3); } case 1u: { q = vec4f(q3.x, l, q3.yz); } case 2u: { q = vec4f(q3.xy, l, q3.z); } default: { q = vec4f(q3, l); } }
  q = normalize(q); let w4 = splats[w + 4u];
  let s = exp(c0.w + vec3f(f32(w4 & 1023u), f32((w4 >> 10u) & 1023u), f32((w4 >> 20u) & 1023u)) / 1023.0 * c1.w);
  let a0 = s.x * vec3f(1.0 - 2.0 * (q.z * q.z + q.w * q.w), 2.0 * (q.y * q.z + q.x * q.w), 2.0 * (q.y * q.w - q.x * q.z));
  let a1 = s.y * vec3f(2.0 * (q.y * q.z - q.x * q.w), 1.0 - 2.0 * (q.y * q.y + q.w * q.w), 2.0 * (q.z * q.w + q.x * q.y));
  let a2 = s.z * vec3f(2.0 * (q.y * q.w + q.x * q.z), 2.0 * (q.z * q.w - q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z));
  let k0 = vec3f(dot(r0, a0), dot(r0, a1), dot(r0, a2)); let k1 = vec3f(dot(r1, a0), dot(r1, a1), dot(r1, a2)); let k2 = vec3f(dot(r2, a0), dot(r2, a1), dot(r2, a2));
  if (9.0 * dot(k2, k2) > t.z * t.z) { return; }                                   // eye plane inside the 3-sigma ellipsoid
  let tl = ctr / f; let tr = (u.viewport - ctr) / f;                             // exact ellipsoid/frustum test
  if (outside(t.x + tl.x * t.z, k0 + tl.x * k2) || outside(tr.x * t.z - t.x, tr.x * k2 - k0) || outside(t.y + tl.y * t.z, k1 + tl.y * k2) || outside(tr.y * t.z - t.y, tr.y * k2 - k1)) { return; }
  let b0 = vec3f(dot(m0, a0), dot(m0, a1), dot(m0, a2)); let b1 = vec3f(dot(m1, a0), dot(m1, a1), dot(m1, a2));
  let xx = dot(b0, b0); let xy = dot(b0, b1); let yy = dot(b1, b1);
  let det0 = max(0.0, xx * yy - xy * xy) + DETEPS; let sx = xx + AA; let sy = yy + AA; let det1 = sx * sy - xy * xy + DETEPS;
  let rx = 3.0 * sqrt(sx); let ry = 3.0 * sqrt(sy);
  if (!(uv.x + rx > 0.0 && uv.x - rx < u.viewport.x && uv.y + ry > 0.0 && uv.y - ry < u.viewport.y)) { return; }
  let w5 = splats[w + 5u]; let op = lo(w5) / 65535.0 * sqrt(det0 / det1);
  let d = normalize(p - u.cam.xyz);
  let Y1 = vec3f(-0.4886025119 * d.y, 0.4886025119 * d.z, -0.4886025119 * d.x);
  let Y2 = array<f32, 5>(1.0925484306 * d.x * d.y, -1.0925484306 * d.y * d.z, 0.3153915653 * (3.0 * d.z * d.z - 1.0), -1.0925484306 * d.x * d.z, 0.5462742153 * (d.x * d.x - d.y * d.y));
  var col = 0.2820947918 * (chunks[c + 2u].xyz + vec3f(hi(w1), lo(w2), hi(w2)) / 65535.0 * chunks[c + 3u].xyz);
  let b = (w5 >> 16u) * 12u; var sh: array<f32, 24>;
  for (var k = 0u; k < 12u; k++) { let v = unpack2x16float(book[b + k]); sh[2u * k] = v.x; sh[2u * k + 1u] = v.y; }
  for (var k = 0u; k < 3u; k++) { col += Y1[k] * vec3f(sh[3u * k], sh[3u * k + 1u], sh[3u * k + 2u]); }
  for (var k = 0u; k < 5u; k++) { col += Y2[k] * vec3f(sh[3u * k + 9u], sh[3u * k + 10u], sh[3u * k + 11u]); }
  col = softplus(col);
  let n = atomicAdd(&info.count, 1u);
  out2d[2u * n] = vec4u(bitcast<vec3u>(vec3f(uv, t.z)), pack2x16float(col.xy));
  out2d[2u * n + 1u] = vec4u(bitcast<vec3u>(vec3f(sy, -xy, sx) / det1), pack2x16float(vec2f(col.z, op)));
  // 24-bit key from the float's own bits (relative depth precision 2^-20), inverted so that ascending = far to near
  keys[n] = 0xffffffu - min(0xffffffu, (bitcast<u32>(t.z) - bitcast<u32>(ZNEAR)) >> 3u); vals[n] = n;
}`;
const ARGS = /* wgsl */ `
@group(0) @binding(0) var<storage, read_write> info: Info;
@compute @workgroup_size(1) fn args() { let n = info.count; let b = (n + 255u) / 256u; info.nBlocks = b; info.draw = vec4u(4u, n, 0u, 0u); info.blocks = vec4u(b, 1u, 1u, 0u); info.scan0 = vec4u((b * 16u + 255u) / 256u, 1u, 1u, 0u); }`;
// 4-bit LSD radix pass over blocks of 256 keys: histogram, two-level prefix sum, stable scatter
const SORT = /* wgsl */ `
struct P { shift: u32 };
@group(0) @binding(0) var<storage, read> kIn: array<u32>;
@group(0) @binding(1) var<storage, read> vIn: array<u32>;
@group(0) @binding(2) var<storage, read_write> kOut: array<u32>;
@group(0) @binding(3) var<storage, read_write> vOut: array<u32>;
@group(0) @binding(4) var<storage, read_write> counts: array<u32>;
@group(0) @binding(5) var<storage, read_write> sums: array<u32>;
@group(0) @binding(6) var<storage, read> info: Info;
@group(0) @binding(7) var<uniform> ps: P;
var<workgroup> hist: array<atomic<u32>, 16>;
@compute @workgroup_size(256) fn count(@builtin(workgroup_id) wg: vec3u, @builtin(local_invocation_index) li: u32) {
  let i = wg.x * 256u + li; if (i < info.count) { atomicAdd(&hist[(kIn[i] >> ps.shift) & 15u], 1u); }
  workgroupBarrier(); if (li < 16u) { counts[li * info.nBlocks + wg.x] = atomicLoad(&hist[li]); }
}
var<workgroup> a: array<u32, 256>;
fn scan(li: u32) { for (var s = 0u; s < 8u; s++) { if (((li >> s) & 1u) == 1u) { a[li] += a[((li >> s) << s) - 1u]; } workgroupBarrier(); } }
@compute @workgroup_size(256) fn reduce(@builtin(workgroup_id) wg: vec3u, @builtin(local_invocation_index) li: u32) {
  let i = wg.x * 256u + li; a[li] = select(0u, counts[i], i < info.nBlocks * 16u); workgroupBarrier(); scan(li); if (li == 255u) { sums[wg.x] = a[255]; }
}
@compute @workgroup_size(256) fn scanTop(@builtin(local_invocation_index) li: u32) {
  let v = select(0u, sums[li], li < info.scan0.x); a[li] = v; workgroupBarrier(); scan(li); sums[li] = a[li] - v;
}
@compute @workgroup_size(256) fn scanLow(@builtin(workgroup_id) wg: vec3u, @builtin(local_invocation_index) li: u32) {
  let i = wg.x * 256u + li; let v = select(0u, counts[i], i < info.nBlocks * 16u); a[li] = v; workgroupBarrier(); scan(li);
  if (i < info.nBlocks * 16u) { counts[i] = sums[wg.x] + a[li] - v; }
}
var<workgroup> r: array<vec4u, 256>;    // sixteen 8-bit counters: number of earlier keys in this block per digit
@compute @workgroup_size(256) fn scatter(@builtin(workgroup_id) wg: vec3u, @builtin(local_invocation_index) li: u32) {
  let i = wg.x * 256u + li; let ok = i < info.count; var key = 0u; var dg = 0u; if (ok) { key = kIn[i]; dg = (key >> ps.shift) & 15u; }
  if (li == 0u) { r[0] = vec4u(0u); }
  if (li < 255u) { var v = vec4u(0u); if (ok) { v[dg >> 2u] = 1u << ((dg & 3u) * 8u); } r[li + 1u] = v; }
  workgroupBarrier();
  for (var s = 0u; s < 8u; s++) { if (((li >> s) & 1u) == 1u) { r[li] += r[((li >> s) << s) - 1u]; } workgroupBarrier(); }
  if (ok) { let o = counts[dg * info.nBlocks + wg.x] + ((r[li][dg >> 2u] >> ((dg & 3u) * 8u)) & 255u); kOut[o] = key; vOut[o] = vIn[i]; }
}`;
const DRAW = /* wgsl */ `
@group(0) @binding(0) var<uniform> u: U;
@group(0) @binding(1) var<storage, read> s2d: array<vec4u>;
@group(0) @binding(2) var<storage, read> order: array<u32>;
struct V { @builtin(position) pos: vec4f, @location(0) @interpolate(flat) c: vec3f, @location(1) @interpolate(flat) q: vec3f, @location(2) @interpolate(flat) col: vec4f };
@vertex fn vs(@builtin(vertex_index) vi: u32, @builtin(instance_index) ii: u32) -> V {
  let n = order[ii]; let a = s2d[2u * n]; let b = s2d[2u * n + 1u]; var o: V; o.c = bitcast<vec3f>(a.xyz); o.q = bitcast<vec3f>(b.xyz);
  let bo = unpack2x16float(b.w); o.col = vec4f(unpack2x16float(a.w), bo);
  // ellipse axes from the eigenvectors of Sigma = Q^-1
  let id = 1.0 / max(o.q.x * o.q.z - o.q.y * o.q.y, 1e-20); let xx = o.q.z * id; let xy = -o.q.y * id; let yy = o.q.x * id;
  let m = 0.5 * (xx + yy); let r = sqrt(max(0.0, 0.25 * (xx - yy) * (xx - yy) + xy * xy)); let l1 = m + r; let l2 = max(m - r, 0.05);
  var e = select(vec2f(0.0, 1.0), vec2f(1.0, 0.0), xx >= yy); if (abs(xy) > 1e-6 * m) { e = normalize(vec2f(xy, l1 - xx)); }
  let k = vec2f(f32(vi & 1u), f32(vi >> 1u)) * 2.0 - 1.0; let p = o.c.xy + 3.03 * (k.x * sqrt(l1) * e + k.y * sqrt(l2) * vec2f(-e.y, e.x));
  let z = o.c.z; o.pos = vec4f(p.x / u.viewport.x * 2.0 - 1.0, 1.0 - p.y / u.viewport.y * 2.0, clamp((u.proj[3][2] - u.proj[2][2] * z) / (u.proj[3][3] - u.proj[2][3] * z), 0.0, 1.0), 1.0); return o;
}
struct F { @location(0) col: vec4f, @location(1) dep: vec4f };
@fragment fn fs(v: V) -> F {
  let d = v.pos.xy - v.c.xy; let m = (v.q.x * d.x + 2.0 * v.q.y * d.y) * d.x + v.q.z * d.y * d.y; if (m >= CUT) { discard; }
  let e0 = exp(-0.5 * CUT); let a = v.col.w * (exp(-0.5 * m) - e0) / (1.0 - e0); return F(vec4f(v.col.xyz * a, a), vec4f(v.c.z * a, a, 0.0, a));
}`;
const FULL = /* wgsl */ `
@group(0) @binding(0) var acc: texture_2d<f32>;
@group(0) @binding(1) var<uniform> u: U;
@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return vec4f(f32(i & 1u) * 4.0 - 1.0, f32(i >> 1u) * 4.0 - 1.0, 0.0, 1.0); }
@fragment fn resolve(@builtin(position) p: vec4f) -> @location(0) vec4f { let a = textureLoad(acc, vec2i(p.xy), 0); return vec4f(select(0.0, a.x / a.y, a.y >= 0.5), 0.0, 0.0, 1.0); }
@fragment fn merge(@builtin(position) p: vec4f) -> @builtin(frag_depth) f32 {
  let a = textureLoad(acc, vec2i(p.xy), 0); if (a.y < 0.5) { discard; } let z = a.x / a.y; return clamp((u.proj[3][2] - u.proj[2][2] * z) / (u.proj[3][3] - u.proj[2][3] * z), 0.0, 1.0); }`;

export function parsePbin(buf) {
  const dv = new DataView(buf);
  if (dv.getUint32(0, true) !== 0x4e494250) throw new Error('not a .pbin file');
  const n = dv.getUint32(4, true),
    h = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, n)));
  return { ...h, base: (8 + n + 15) & ~15, buf };
}

export class SplatLayer {
  constructor(device, { colorFormat = 'rgba16float', depthFormat = 'depth32float', reverseZ = true } = {}) {
    this.device = device;
    this.opt = { colorFormat, depthFormat, reverseZ };
    this.count = 0;
    this.size = [0, 0];
  }

  /** @param {string|ArrayBuffer} src */
  async load(src) {
    let buf = src;
    if (typeof src === 'string') {
      const r = await fetch(src);
      if (!r.ok) throw new Error(`splats ${src}: HTTP ${r.status}`);
      buf = await r.arrayBuffer();
    }
    const f = parsePbin(buf),
      d = this.device,
      m = (this.meta = f.meta);
    if (m.kind !== 'gaussian-splats' || m.version !== 1) throw new Error('unsupported splat file');
    if (m.count > 1 << 20) throw new Error('at most 1048576 splats per layer (two-level prefix sum)');
    this.destroy();
    const N = (this.count = m.count),
      S = GPUBufferUsage,
      bytes = { f32: 4, u32: 4, f16: 2 };
    this.buffers = {};
    const mk = (name, size, usage) =>
      (this.buffers[name] = d.createBuffer({
        label: 'splat ' + name,
        size: Math.max(16, (size + 3) & ~3),
        usage,
      }));
    const up = (name, s) => {
      const len = s.n * s.count * bytes[s.type],
        b = mk(name, len, S.STORAGE | S.COPY_DST);
      d.queue.writeBuffer(b, 0, buf, f.base + s.offset, len);
      return b;
    };
    const ch = up('chunks', f.streams.chunks),
      sp = up('splats', f.streams.splats),
      cb = up('book', f.streams.shCodebook);
    const st = S.STORAGE | S.COPY_SRC,
      uni = mk('uniforms', 160, S.UNIFORM | S.COPY_DST),
      s2d = mk('s2d', N * 32, st),
      kA = mk('kA', N * 4, st),
      vA = mk('vA', N * 4, st),
      kB = mk('kB', N * 4, st),
      vB = mk('vB', N * 4, st);
    const nb = Math.ceil(N / 256) * 16,
      counts = mk('counts', nb * 4, st),
      sums = mk('sums', 1024, st),
      info = mk('info', 64, st | S.INDIRECT | S.COPY_DST),
      shift = mk('shift', 256 * 6, S.UNIFORM | S.COPY_DST);
    for (let i = 0; i < 6; i++) d.queue.writeBuffer(shift, i * 256, new Uint32Array([i * 4]));
    const K = constants(m),
      mod = (label, code) => d.createShaderModule({ label, code }),
      comp = (module, entryPoint, layout = 'auto') =>
        d.createComputePipelineAsync({
          label: 'splat ' + entryPoint,
          layout,
          compute: { module, entryPoint },
        });
    const sm = mod('splat sort', COMMON + SORT),
      C = GPUShaderStage.COMPUTE,
      ro = 'read-only-storage',
      rw = 'storage';
    const bgl = d.createBindGroupLayout({
        entries: [ro, ro, rw, rw, rw, rw, ro]
          .map((type, binding) => ({ binding, visibility: C, buffer: { type } }))
          .concat([
            {
              binding: 7,
              visibility: C,
              buffer: { type: 'uniform', hasDynamicOffset: true, minBindingSize: 16 },
            },
          ]),
      }),
      pl = d.createPipelineLayout({ bindGroupLayouts: [bgl] });
    const [project, args, count, reduce, scanTop, scanLow, scatter] = await Promise.all([
      comp(mod('splat project', COMMON + K + PROJECT), 'project'),
      comp(mod('splat args', COMMON + ARGS), 'args'),
      ...['count', 'reduce', 'scanTop', 'scanLow', 'scatter'].map((e) => comp(sm, e, pl)),
    ]);
    this.pipe = { project, args, count, reduce, scanTop, scanLow, scatter };
    this.drawModule = mod('splat draw', COMMON + K + DRAW);
    this.fullModule = mod('splat resolve', COMMON + FULL);
    this.drawPipes = {};
    const bg = (layout, list) =>
      d.createBindGroup({
        layout,
        entries: list.map((b, binding) => ({ binding, resource: b.resource ? b : { buffer: b } })),
      });
    this.bgProject = bg(project.getBindGroupLayout(0), [uni, ch, sp, cb, s2d, kA, vA, info]);
    this.bgArgs = bg(args.getBindGroupLayout(0), [info]);
    const sb = (a, b, c, e) =>
      d.createBindGroup({
        layout: bgl,
        entries: [a, b, c, e, counts, sums, info]
          .map((buffer, binding) => ({ binding, resource: { buffer } }))
          .concat([{ binding: 7, resource: { buffer: shift, size: 16 } }]),
      });
    this.bgSort = [sb(kA, vA, kB, vB), sb(kB, vB, kA, vA)];
    const VF = GPUShaderStage.VERTEX | GPUShaderStage.FRAGMENT;
    this.drawLayout = d.createBindGroupLayout({
      entries: [
        { binding: 0, visibility: VF, buffer: { type: 'uniform' } },
        { binding: 1, visibility: GPUShaderStage.VERTEX, buffer: { type: ro } },
        { binding: 2, visibility: GPUShaderStage.VERTEX, buffer: { type: ro } },
      ],
    });
    this.bgDraw = bg(this.drawLayout, [uni, s2d, vA]); // six passes: the result is back in kA/vA
    this.resolveLayout = d.createBindGroupLayout({
      entries: [
        { binding: 0, visibility: GPUShaderStage.FRAGMENT, texture: { sampleType: 'unfilterable-float' } },
        { binding: 1, visibility: VF, buffer: { type: 'uniform' } },
      ],
    });
    const rl = d.createPipelineLayout({ bindGroupLayouts: [this.resolveLayout] }),
      fm = this.fullModule,
      { depthFormat, reverseZ } = this.opt;
    this.resolvePipe = await d.createRenderPipelineAsync({
      layout: rl,
      vertex: { module: fm, entryPoint: 'vs' },
      fragment: { module: fm, entryPoint: 'resolve', targets: [{ format: 'r32float' }] },
    });
    if (depthFormat)
      this.mergePipe = await d.createRenderPipelineAsync({
        layout: rl,
        vertex: { module: fm, entryPoint: 'vs' },
        fragment: { module: fm, entryPoint: 'merge', targets: [] },
        depthStencil: {
          format: depthFormat,
          depthWriteEnabled: true,
          depthCompare: reverseZ ? 'greater' : 'less',
        },
      });
    this.#drawPipe(true);
    this.#drawPipe(false);
    return this;
  }
  #drawPipe(depth) {
    const key = depth ? 'd' : 'n',
      { colorFormat, depthFormat, reverseZ } = this.opt;
    if (this.drawPipes[key]) return this.drawPipes[key];
    if (depth && !depthFormat) return null;
    const over = { srcFactor: 'one', dstFactor: 'one-minus-src-alpha', operation: 'add' },
      blend = { color: over, alpha: over },
      module = this.drawModule;
    return (this.drawPipes[key] = this.device.createRenderPipeline({
      label: 'splat draw',
      layout: this.device.createPipelineLayout({ bindGroupLayouts: [this.drawLayout] }),
      vertex: { module, entryPoint: 'vs' },
      fragment: {
        module,
        entryPoint: 'fs',
        targets: [
          { format: colorFormat, blend },
          { format: 'rg16float', blend },
        ],
      },
      primitive: { topology: 'triangle-strip' },
      ...(depth
        ? {
            depthStencil: {
              format: depthFormat,
              depthWriteEnabled: false,
              depthCompare: reverseZ ? 'greater-equal' : 'less-equal',
            },
          }
        : {}),
    }));
  }
  #resize(w, h) {
    if (this.size[0] === w && this.size[1] === h) return;
    this.accum?.destroy();
    this.expected?.destroy();
    const usage =
        GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_SRC,
      d = this.device;
    this.accum = d.createTexture({
      label: 'splat depth accumulation',
      size: [w, h],
      format: 'rg16float',
      usage,
    });
    this.expected = d.createTexture({
      label: 'splat expected depth',
      size: [w, h],
      format: 'r32float',
      usage,
    });
    this.accumView = this.accum.createView();
    this.expectedDepthView = this.expected.createView();
    this.size = [w, h];
    this.bgResolve = d.createBindGroup({
      layout: this.resolveLayout,
      entries: [
        { binding: 0, resource: this.accumView },
        { binding: 1, resource: { buffer: this.buffers.uniforms } },
      ],
    });
  }
  /** Draws over colorView. One encode per layer per queue submission: camera uniforms are written with queue.writeBuffer. */
  encode(encoder, { view, proj, viewport, colorView, depthView, colorLoadOp = 'load' }) {
    if (!this.count) return;
    const w = viewport[0] | 0,
      h = viewport[1] | 0;
    this.#resize(w, h);
    const u = new Float32Array(40);
    u.set(view, 0);
    u.set(proj, 16);
    for (let i = 0; i < 3; i++)
      u[32 + i] = -(view[4 * i] * view[12] + view[4 * i + 1] * view[13] + view[4 * i + 2] * view[14]); // camera position = -R^T t (rigid view)
    u[36] = w;
    u[37] = h;
    new Uint32Array(u.buffer)[38] = this.count;
    this.device.queue.writeBuffer(this.buffers.uniforms, 0, u);
    const { info } = this.buffers,
      P = this.pipe;
    encoder.clearBuffer(info);
    let c = encoder.beginComputePass({ label: 'splat project' });
    c.setPipeline(P.project);
    c.setBindGroup(0, this.bgProject);
    c.dispatchWorkgroups(Math.ceil(this.count / 256));
    c.setPipeline(P.args);
    c.setBindGroup(0, this.bgArgs);
    c.dispatchWorkgroups(1);
    c.end();
    // the indirect arguments are copied out: a buffer cannot be both storage-bound and an indirect source in one dispatch
    this.indirect ??= this.buffers.indirect = this.device.createBuffer({
      label: 'splat indirect',
      size: 48,
      usage: GPUBufferUsage.INDIRECT | GPUBufferUsage.COPY_DST,
    });
    encoder.copyBufferToBuffer(info, 0, this.indirect, 0, 48);
    c = encoder.beginComputePass({ label: 'splat sort' });
    for (let p = 0; p < 6; p++) {
      c.setBindGroup(0, this.bgSort[p & 1], [p * 256]);
      for (const [k, off] of [
        ['count', 16],
        ['reduce', 32],
        ['scanTop', -1],
        ['scanLow', 32],
        ['scatter', 16],
      ]) {
        c.setPipeline(P[k]);
        off < 0 ? c.dispatchWorkgroups(1) : c.dispatchWorkgroupsIndirect(this.indirect, off);
      }
    }
    c.end();
    const r = encoder.beginRenderPass({
      label: 'splat draw',
      colorAttachments: [
        { view: colorView, loadOp: colorLoadOp, storeOp: 'store', clearValue: [0, 0, 0, 0] },
        { view: this.accumView, loadOp: 'clear', storeOp: 'store', clearValue: [0, 0, 0, 0] },
      ],
      ...(depthView
        ? {
            depthStencilAttachment: {
              view: depthView,
              depthReadOnly: true,
              ...(/stencil/.test(this.opt.depthFormat) ? { stencilReadOnly: true } : {}),
            },
          }
        : {}),
    });
    r.setPipeline(this.#drawPipe(!!depthView));
    r.setBindGroup(0, this.bgDraw);
    r.drawIndirect(this.indirect, 0);
    r.end();
    const q = encoder.beginRenderPass({
      label: 'splat expected depth',
      colorAttachments: [{ view: this.expectedDepthView, loadOp: 'clear', storeOp: 'store' }],
    });
    q.setPipeline(this.resolvePipe);
    q.setBindGroup(0, this.bgResolve);
    q.draw(3);
    q.end();
  }
  /** Writes the expected splat depth (coverage >= 0.5) into a depth attachment, keeping whichever surface is nearer. Call after encode(). */
  encodeDepthMerge(encoder, { depthView }) {
    const s = /stencil/.test(this.opt.depthFormat) ? { stencilReadOnly: true } : {},
      r = encoder.beginRenderPass({
        label: 'splat depth merge',
        colorAttachments: [],
        depthStencilAttachment: { view: depthView, depthLoadOp: 'load', depthStoreOp: 'store', ...s },
      });
    r.setPipeline(this.mergePipe);
    r.setBindGroup(0, this.bgResolve);
    r.draw(3);
    r.end();
  }
  destroy() {
    for (const b of Object.values(this.buffers ?? {})) b.destroy();
    this.accum?.destroy();
    this.expected?.destroy();
    this.accum = this.expected = this.indirect = undefined;
    this.buffers = {};
    this.size = [0, 0];
    this.count = 0;
  }
}
