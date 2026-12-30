// Film export: the interactive scene stepped at a fixed rate, one frame at a time, encoded in the browser. Same renderer, same
// simulation, no camera cuts. Slower than real time by design, so a file made here says nothing about interactive frame rate.
import { Audio } from './engine/audio.js';

const FT = 90000;
/** opt: {width, height, fps, sub, duration, mbps, seed, cine, before(sim), onframe(i, n), stop()} */
export async function film(r, sim, opt) {
  const { width, height, fps = 24, sub = 4, duration = 60, mbps = 60, seed = 7, cine = 1 } = opt,
    n = Math.round(duration * fps),
    dt = 1 / fps / sub;
  const vc = await pick(
    [
      ['avc1.640034', 'avcC'],
      ['avc1.640033', 'avcC'],
      ['hev1.1.6.L153.B0', 'hvcC'],
    ],
    (c) => VideoEncoder.isConfigSupported({ codec: c, width, height, bitrate: mbps * 1e6, framerate: fps }),
  );
  if (!vc) throw Error('This browser cannot encode ' + width + 'x' + height + ' video.');
  const V = { samples: [], conf: null };
  let err = null;
  const enc = new VideoEncoder({
    output: (c, m) => {
      const b = new Uint8Array(c.byteLength);
      c.copyTo(b);
      V.samples.push({ b, key: c.type === 'key', d: FT / fps });
      if (m?.decoderConfig?.description) V.conf = copy(m.decoderConfig.description);
    },
    error: (e) => {
      err = e;
    },
  });
  enc.configure({
    codec: vc[0],
    width,
    height,
    bitrate: mbps * 1e6,
    framerate: fps,
    latencyMode: 'quality',
    ...(vc[0].startsWith('avc') ? { avc: { format: 'avc' } } : { hevc: { format: 'hevc' } }),
  });
  const keep = [r.scale, r.cine, r.adapt, r.motionBlur];
  r.scale = 1;
  r.adapt = 1;
  r.cine = cine;
  r.motionBlur = true;
  r.resize(width, height);
  r.first = true;
  const tex = r.d.createTexture({ size: [width, height], format: 'rgba8unorm', usage: 16 }),
    tv = tex.createView();
  let im;
  try {
    sim.reset(seed);
    opt.before ? opt.before(sim) : sim.cinematic(true);
    for (let i = 0; i < n && !opt.stop?.(); i++) {
      for (let k = 0; k < sub; k++) {
        opt.drive?.(sim, i / fps + k * dt);
        sim.advance(dt);
        sim.events();
        const s = sim.state();
        s.camera = opt.camera?.(s) || null;
        s.showHead = !!s.camera;
        s.resetExposure = !i && !k;
        if (k < sub - 1) {
          r.render(s, dt, tv);
          await r.d.queue.onSubmittedWorkDone();
        } else im = await r.grab(s, dt);
      }
      const f = new VideoFrame(im.data, {
        format: 'RGBX',
        codedWidth: width,
        codedHeight: height,
        timestamp: Math.round((i * 1e6) / fps),
        duration: Math.round(1e6 / fps),
      });
      enc.encode(f, { keyFrame: i % (fps * 2) === 0 });
      f.close();
      while (enc.encodeQueueSize > 3) await new Promise((k) => setTimeout(k, 4));
      if (err) throw err;
      opt.onframe?.(i + 1, n);
    }
    await enc.flush();
    enc.close();
    if (err) throw err;
  } finally {
    tex.destroy();
    [r.scale, r.cine, r.adapt, r.motionBlur] = keep;
    r.resize();
    r.first = true;
  }
  const buf =
    opt.sound === false
      ? null
      : await sound(sim, { duration: V.samples.length / fps, seed, before: opt.before, drive: opt.drive });
  return {
    blob: mp4(V, vc[1], width, height, buf && (await encodeAudio(buf))),
    frames: V.samples.length,
    codec: vc[0],
    audio: buf,
  };
}

/** The soundscape for the same seed and inputs, rendered offline from the simulation's own contact events. */
export async function sound(sim, { duration, seed = 7, before, drive, step = 1 / 60 }) {
  const ac = new OfflineAudioContext(2, Math.ceil(duration * 48000), 48000),
    a = new Audio();
  a.start(ac);
  sim.reset(seed);
  before ? before(sim) : sim.cinematic(true);
  for (let i = 0; i < Math.floor(duration / step) - 1; i++)
    ac.suspend(Math.max(i * step, 128 / 48000)).then(() => {
      drive?.(sim, i * step);
      sim.advance(step);
      a.update(sim.state(), step, sim.events());
      ac.resume();
    });
  return ac.startRendering();
}

const copy = (d) =>
  new Uint8Array(
    ArrayBuffer.isView(d) ? d.buffer.slice(d.byteOffset, d.byteOffset + d.byteLength) : d.slice(0),
  );
async function pick(list, test) {
  for (const c of list)
    try {
      if ((await test(c[0])).supported) return c;
    } catch {
      /* unknown codec string */
    }
}
async function encodeAudio(buf) {
  const base = { sampleRate: 48000, numberOfChannels: 2, bitrate: 192000 },
    c =
      window.AudioEncoder &&
      (await pick(
        [
          ['mp4a.40.2', 'aac'],
          ['opus', 'opus'],
        ],
        (codec) => AudioEncoder.isConfigSupported({ ...base, codec }),
      ));
  if (!c) return null;
  const A = { samples: [], conf: null, kind: c[1] },
    e = new AudioEncoder({
      output: (k, m) => {
        const b = new Uint8Array(k.byteLength);
        k.copyTo(b);
        A.samples.push({
          b,
          key: true,
          d: Math.round((k.duration || (c[1] === 'aac' ? 21333.3 : 20000)) * 0.048),
        });
        if (m?.decoderConfig?.description) A.conf = copy(m.decoderConfig.description);
      },
      error: console.error,
    });
  e.configure({ ...base, codec: c[0] });
  const L = buf.getChannelData(0),
    R = buf.getChannelData(1);
  for (let i = 0; i < L.length; i += 4800) {
    const k = Math.min(4800, L.length - i),
      d = new Float32Array(k * 2);
    d.set(L.subarray(i, i + k));
    d.set(R.subarray(i, i + k), k);
    const x = new AudioData({
      format: 'f32-planar',
      sampleRate: 48000,
      numberOfFrames: k,
      numberOfChannels: 2,
      timestamp: Math.round(i / 0.048),
      data: d,
    });
    e.encode(x);
    x.close();
  }
  await e.flush();
  e.close();
  return A;
}

// ---- a minimal MP4 writer: one chunk per sample, index at the end
const u8 = (...v) => new Uint8Array(v),
  u16 = (v) => u8((v >> 8) & 255, v & 255),
  u32 = (v) => u8(v >>> 24, (v >>> 16) & 255, (v >>> 8) & 255, v & 255),
  str = (s) => new TextEncoder().encode(s),
  zero = (n) => new Uint8Array(n);
const cat = (a) => {
  let n = 0;
  for (const x of a) n += x.length;
  const o = new Uint8Array(n);
  n = 0;
  for (const x of a) {
    o.set(x, n);
    n += x.length;
  }
  return o;
};
const box = (t, ...c) => {
    const b = cat(c);
    return cat([u32(b.length + 8), str(t), b]);
  },
  full = (t, f, ...c) => box(t, u32(f), ...c);
const table = (a, f) => {
  const o = new Uint8Array(a.length * 4),
    d = new DataView(o.buffer);
  a.forEach((x, i) => d.setUint32(i * 4, f(x)));
  return o;
};
function mp4(V, confBox, w, h, A) {
  const ftyp = box('ftyp', str('isom'), u32(512), str('isomiso2avc1mp41')),
    parts = [ftyp],
    tr = [V, A].filter(Boolean);
  let at = ftyp.length + 16;
  const total = tr.reduce((s, t) => s + t.samples.reduce((q, x) => q + x.b.length, 0), 0);
  parts.push(cat([u32(1), str('mdat'), u32(Math.floor((total + 16) / 2 ** 32)), u32((total + 16) >>> 0)]));
  for (const t of tr)
    for (const s of t.samples) {
      s.at = at;
      at += s.b.length;
      parts.push(s.b);
    }
  const matrix = cat([u32(65536), zero(12), u32(65536), zero(12), u32(0x40000000)]),
    dur = V.samples.reduce((s, x) => s + x.d, 0),
    ms = Math.round(dur / 90);
  const trak = (t, id, ts, video, entry) => {
    const d = t.samples.reduce((s, x) => s + x.d, 0),
      key = t.samples.map((x, i) => (x.key ? i + 1 : 0)).filter(Boolean);
    return box(
      'trak',
      full(
        'tkhd',
        3,
        zero(8),
        u32(id),
        zero(4),
        u32(Math.round((d / ts) * 1000)),
        zero(8),
        u16(0),
        u16(video ? 0 : 1),
        u16(video ? 0 : 256),
        zero(2),
        matrix,
        u32(video ? w * 65536 : 0),
        u32(video ? h * 65536 : 0),
      ),
      box(
        'mdia',
        full('mdhd', 0, zero(8), u32(ts), u32(d), u16(0x55c4), zero(2)),
        full('hdlr', 0, zero(4), str(video ? 'vide' : 'soun'), zero(12), str('presence'), zero(1)),
        box(
          'minf',
          video ? full('vmhd', 1, zero(8)) : full('smhd', 0, zero(4)),
          box('dinf', full('dref', 0, u32(1), full('url ', 1))),
          box(
            'stbl',
            full('stsd', 0, u32(1), entry),
            full(
              'stts',
              0,
              u32(t.samples.length),
              table(
                t.samples.flatMap((s) => [1, s.d]),
                (x) => x,
              ),
            ),
            ...(video
              ? [
                  full(
                    'stss',
                    0,
                    u32(key.length),
                    table(key, (x) => x),
                  ),
                ]
              : []),
            full('stsc', 0, u32(1), u32(1), u32(1), u32(1)),
            full(
              'stsz',
              0,
              u32(0),
              u32(t.samples.length),
              table(t.samples, (s) => s.b.length),
            ),
            full(
              'co64',
              0,
              u32(t.samples.length),
              table(
                t.samples.flatMap((s) => [Math.floor(s.at / 2 ** 32), s.at >>> 0]),
                (x) => x,
              ),
            ),
          ),
        ),
      ),
    );
  };
  const colr = box('colr', str('nclx'), u16(1), u16(13), u16(1), u8(0));
  const ve = box(
      confBox === 'avcC' ? 'avc1' : 'hvc1',
      zero(6),
      u16(1),
      zero(16),
      u16(w),
      u16(h),
      u32(0x480000),
      u32(0x480000),
      zero(4),
      u16(1),
      zero(32),
      u16(24),
      u16(0xffff),
      box(confBox, V.conf),
      colr,
    ),
    traks = [trak(V, 1, FT, true, ve)];
  if (A) {
    const head = cat([zero(6), u16(1), zero(8), u16(2), u16(16), zero(4), u32(48000 * 65536)]),
      ds = (t, ...c) => {
        const b = cat(c);
        return cat([u8(t, b.length), b]);
      };
    traks.push(
      trak(
        A,
        2,
        48000,
        false,
        A.kind === 'aac'
          ? box(
              'mp4a',
              head,
              full(
                'esds',
                0,
                ds(
                  3,
                  u16(2),
                  u8(0),
                  ds(4, u8(64, 21), zero(3), u32(192000), u32(192000), ds(5, A.conf || u8(0x11, 0x90))),
                  ds(6, u8(2)),
                ),
              ),
            )
          : box('Opus', head, box('dOps', u8(0, 2), u16(312), u32(48000), u16(0), u8(0))),
      ),
    );
  }
  parts.push(
    box(
      'moov',
      full(
        'mvhd',
        0,
        zero(8),
        u32(1000),
        u32(ms),
        u32(65536),
        u16(256),
        zero(10),
        matrix,
        zero(24),
        u32(tr.length + 1),
      ),
      ...traks,
    ),
  );
  return new Blob(parts, { type: 'video/mp4' });
}
