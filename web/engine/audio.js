// Spatial soundscape. Every sound is synthesised here, no recordings are used. Contact sounds are
// started by the simulation's own events; continuous sounds follow its wind, door and breath state.
const OLIVE = [-3.3, 2.6, -5.2],
  OPENING = [-1.4, 1.3, -0.1];
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));

export class Audio {
  constructor() {
    this.ready = false;
    this.volume = 0.8;
    this.breathLevel = 1;
    this.nextBird = 2;
    this.t = 0;
  }

  /** Live by default; pass an OfflineAudioContext to render the same soundscape to a file. */
  start(offline) {
    if (this.ready) {
      this.ac.resume();
      return;
    }
    this.offline = !!offline;
    const ac = (this.ac =
      offline || new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' }));
    const rate = ac.sampleRate;
    this.out = ac.createGain();
    this.out.gain.value = this.volume;
    const limiter = ac.createDynamicsCompressor();
    limiter.threshold.value = -10;
    limiter.ratio.value = 6;
    this.out.connect(limiter).connect(ac.destination);

    this.noise = ac.createBuffer(1, rate * 5, rate);
    this.pink = ac.createBuffer(1, rate * 7, rate);
    const w = this.noise.getChannelData(0),
      p = this.pink.getChannelData(0);
    for (let i = 0; i < w.length; i++) w[i] = Math.random() * 2 - 1;
    let a = 0,
      b = 0,
      c = 0;
    for (let i = 0; i < p.length; i++) {
      const x = Math.random() * 2 - 1;
      a = 0.99765 * a + x * 0.099046;
      b = 0.963 * b + x * 0.2965164;
      c = 0.57 * c + x * 1.0526913;
      p[i] = (a + b + c + x * 0.1848) * 0.2;
    }
    const fade = rate * 0.4; // cross-fade the loop point so the bed never clicks or pulses
    for (let i = 0; i < fade; i++) {
      const k = i / fade,
        j = p.length - fade + i;
      p[j] = p[j] * Math.sqrt(1 - k) + p[i] * Math.sqrt(k);
    }

    // Garden sounds reach the ear through the opening: a low-pass and gain that follow the door.
    this.garden = ac.createGain();
    this.gardenLP = ac.createBiquadFilter();
    this.gardenLP.type = 'lowpass';
    this.gardenLP.Q.value = 0.4;
    this.garden.connect(this.gardenLP).connect(this.out);
    this.near = ac.createGain();
    this.near.connect(this.out);

    // Furnished 220 m3 room, RT60 about 0.45 s; the garden adds only a faint early return.
    const ir = ac.createBuffer(2, rate * 0.6, rate);
    for (let ch = 0; ch < 2; ch++) {
      const d = ir.getChannelData(ch);
      let lp = 0;
      for (let i = 0; i < d.length; i++) {
        const t = i / rate,
          k = 0.25 + 0.5 * Math.exp(-t * 9);
        lp += (Math.random() * 2 - 1 - lp) * k;
        d[i] = t < 0.006 ? 0 : lp * Math.exp((-6.91 * t) / 0.45);
      }
    }
    const conv = ac.createConvolver();
    conv.buffer = ir;
    this.room = ac.createGain();
    this.room.gain.value = 0.3;
    this.near.connect(conv).connect(this.room).connect(this.out);

    this.wind = this.bed(this.pink, 'lowpass', 520, 0.3, [2, 5, -18], this.garden);
    this.leaves = this.bed(this.noise, 'bandpass', 4300, 0.55, OLIVE, this.garden);
    this.leaves2 = this.bed(this.noise, 'bandpass', 2600, 0.5, [5, 1, -8], this.garden);
    this.sea = this.bed(this.pink, 'lowpass', 230, 0.2, [-60, 2, -40], this.garden);
    this.door = this.bed(this.pink, 'bandpass', 210, 1.1, OPENING, this.near);
    this.doorHi = this.bed(this.noise, 'bandpass', 1700, 1.6, OPENING, this.near);
    this.breath = this.bed(this.noise, 'bandpass', 900, 0.8, null, this.near);
    this.ready = true;
  }

  panner(pos, refDistance = 1) {
    const n = this.ac.createPanner();
    n.panningModel = 'HRTF';
    n.distanceModel = 'inverse';
    n.refDistance = refDistance;
    n.positionX.value = pos[0];
    n.positionY.value = pos[1];
    n.positionZ.value = pos[2];
    return n;
  }

  bed(buffer, type, freq, q, pos, bus) {
    const ac = this.ac,
      src = ac.createBufferSource(),
      f = ac.createBiquadFilter(),
      g = ac.createGain();
    src.buffer = buffer;
    src.loop = true;
    f.type = type;
    f.frequency.value = freq;
    f.Q.value = q;
    g.gain.value = 0;
    src.connect(f).connect(g);
    if (pos) {
      const n = this.panner(pos, 3);
      g.connect(n).connect(bus);
      g.pan = n;
    } else g.connect(bus);
    src.start(0, Math.random() * 3);
    g.filter = f;
    return g;
  }

  // Filtered noise burst
  burst(
    pos,
    bus,
    { type = 'bandpass', freq, q = 1, gain, attack = 0.003, decay, delay = 0, rate = 1, soft = false },
  ) {
    const ac = this.ac,
      t = ac.currentTime + delay,
      s = ac.createBufferSource(),
      f = ac.createBiquadFilter(),
      g = ac.createGain(),
      n = this.panner(pos);
    s.buffer = soft ? this.pink : this.noise;
    s.playbackRate.value = rate;
    f.type = type;
    f.frequency.value = freq;
    f.Q.value = q;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(gain, t + attack);
    g.gain.setTargetAtTime(0, t + attack, decay / 3);
    s.connect(f).connect(g).connect(n).connect(bus);
    s.start(t, Math.random() * 4, attack + decay * 2.5);
    s.onended = () => n.disconnect();
  }

  // Struck body as a set of decaying modes: [frequency, gain, decay]
  modes(pos, bus, list, gain) {
    const ac = this.ac,
      t = ac.currentTime,
      n = this.panner(pos);
    n.connect(bus);
    let left = list.length;
    for (const [freq, level, decay] of list) {
      const o = ac.createOscillator(),
        g = ac.createGain();
      o.frequency.value = freq * (0.99 + Math.random() * 0.02);
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(gain * level, t + 0.0012);
      g.gain.setTargetAtTime(0, t + 0.0012, decay / 3);
      o.connect(g).connect(n);
      o.start(t);
      o.stop(t + decay * 2.5);
      o.onended = () => {
        if (--left === 0) n.disconnect();
      };
    }
  }

  event(e) {
    const p = e.pos,
      s = e.strength,
      j = 0.9 + Math.random() * 0.2;
    if (e.type === 1) {
      if (e.material === 3) {
        // grass: crushed blades, almost no impact tone
        for (let i = 0; i < 4; i++)
          this.burst(p, this.near, {
            freq: 2300 * j * (0.7 + Math.random()),
            q: 0.6,
            gain: 0.035 * (0.4 + s),
            attack: 0.02,
            decay: 0.09,
            delay: i * 0.028 + Math.random() * 0.02,
          });
        this.burst(p, this.near, {
          type: 'lowpass',
          freq: 130,
          gain: 0.16 * (0.4 + s),
          attack: 0.008,
          decay: 0.07,
          soft: true,
        });
      } else if (e.material === 2) {
        this.burst(p, this.near, {
          type: 'lowpass',
          freq: 420 * j,
          gain: 0.2 * (0.4 + s),
          decay: 0.045,
          soft: true,
        });
        this.burst(p, this.near, { freq: 2900 * j, q: 0.8, gain: 0.03 * (0.4 + s), decay: 0.03 });
        this.burst(p, this.near, {
          freq: 1900 * j,
          q: 0.8,
          gain: 0.02 * (0.4 + s),
          attack: 0.03,
          decay: 0.06,
          delay: 0.09,
        });
      } else {
        // engineered oak on battens: board resonance under a soft sole
        this.modes(
          p,
          this.near,
          [
            [86 * j, 1, 0.11],
            [147 * j, 0.6, 0.08],
            [263 * j, 0.22, 0.05],
          ],
          0.13 * (0.4 + s),
        );
        this.burst(p, this.near, {
          type: 'lowpass',
          freq: 650 * j,
          gain: 0.14 * (0.4 + s),
          decay: 0.04,
          soft: true,
        });
        this.burst(p, this.near, {
          freq: 2100 * j,
          q: 0.7,
          gain: 0.014 * (0.4 + s),
          attack: 0.02,
          decay: 0.05,
          delay: 0.1,
        });
      }
      this.burst(p, this.near, { freq: 3600, q: 0.5, gain: 0.006, attack: 0.05, decay: 0.12 }); // trouser hem
    } else if (e.type === 3) {
      this.modes(
        p,
        this.near,
        [
          [58, 1, 0.22],
          [111, 0.7, 0.16],
          [203, 0.3, 0.1],
          [640, 0.08, 0.12],
        ],
        0.4 * s,
      );
      this.burst(p, this.near, { freq: 900, q: 0.7, gain: 0.25 * s, decay: 0.05 });
    } else if (e.type === 4) {
      this.modes(
        p,
        this.near,
        [
          [930, 0.5, 0.05],
          [2210, 0.25, 0.04],
        ],
        0.035,
      );
      this.burst(p, this.near, { freq: 1400, q: 0.8, gain: 0.03, decay: 0.03 });
    } else if (e.type === 5) {
      // stoneware: high, inharmonic, quickly damped by the clay body
      this.modes(
        p,
        this.near,
        [
          [1830, 1, 0.16],
          [3120, 0.6, 0.11],
          [4710, 0.35, 0.07],
          [6650, 0.2, 0.04],
          [240, 0.7, 0.06],
        ],
        0.3 * Math.sqrt(s),
      );
      this.burst(p, this.near, { type: 'highpass', freq: 2500, gain: 0.12 * s, decay: 0.02 });
    } else if (e.type === 6) {
      for (let i = 0; i < 6; i++)
        this.burst(p, this.near, {
          freq: 3000 + Math.random() * 4000,
          q: 1.2,
          gain: 0.03 * s,
          attack: 0.008,
          decay: 0.05,
          delay: Math.random() * 0.22,
        });
    } else if (e.type === 7) {
      this.burst(p, this.near, {
        type: 'lowpass',
        freq: 240,
        gain: 0.3 * s,
        attack: 0.05,
        decay: 0.3,
        soft: true,
      });
      this.burst(p, this.near, { freq: 1500, q: 0.5, gain: 0.03 * s, attack: 0.05, decay: 0.3 });
    } else if (e.type === 8)
      this.burst(p, this.near, { freq: 2400, q: 0.5, gain: 0.03 * s, attack: 0.06, decay: 0.25 });
  }

  // Whistled syllables with small pitch glides, in the manner of honeyeaters and distant magpies
  bird(open) {
    const ac = this.ac,
      far = Math.random() < 0.6,
      magpie = Math.random() < 0.35;
    const a = Math.random() * Math.PI,
      r = far ? 24 : 9,
      pos = [Math.cos(a) * r, 3 + Math.random() * 6, -6 - Math.sin(a) * r];
    const n = this.panner(pos, 6);
    n.connect(this.garden);
    let t = ac.currentTime + 0.05;
    const count = magpie ? 4 + Math.random() * 5 : 2 + Math.random() * 4,
      base = magpie ? 780 : 2700 + Math.random() * 1200;
    let last;
    for (let i = 0; i < count; i++) {
      const d = magpie ? 0.11 + Math.random() * 0.2 : 0.05 + Math.random() * 0.08,
        f0 = base * (0.8 + Math.random() * 0.6),
        f1 = f0 * (0.8 + Math.random() * 0.45);
      const o = (last = ac.createOscillator()),
        g = ac.createGain(),
        m = ac.createOscillator(),
        mg = ac.createGain();
      o.frequency.setValueAtTime(f0, t);
      o.frequency.exponentialRampToValueAtTime(f1, t + d);
      m.frequency.value = magpie ? 38 : 24;
      mg.gain.value = f0 * (magpie ? 0.05 : 0.015);
      m.connect(mg).connect(o.frequency);
      const level = (magpie ? 0.05 : 0.03) * (0.6 + Math.random() * 0.5);
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(level, t + d * 0.2);
      g.gain.linearRampToValueAtTime(level * 0.7, t + d * 0.7);
      g.gain.linearRampToValueAtTime(0, t + d);
      o.connect(g).connect(n);
      o.start(t);
      o.stop(t + d + 0.02);
      m.start(t);
      m.stop(t + d + 0.02);
      t += d + (magpie ? 0.02 + Math.random() * 0.06 : 0.04 + Math.random() * 0.12);
    }
    last.onended = () => n.disconnect();
  }

  update(s, dt, events) {
    if (!this.ready || (!this.offline && this.ac.state !== 'running') || dt <= 0) return;
    const ac = this.ac,
      t = ac.currentTime,
      set = (p, v, k = 0.08) => p.setTargetAtTime(v, t, k),
      [x, y, z] = s.eyePos,
      q = s.eyeQuat,
      l = ac.listener;
    const fwd = [
      -2 * (q[0] * q[2] + q[3] * q[1]),
      -2 * (q[1] * q[2] - q[3] * q[0]),
      -(1 - 2 * (q[0] * q[0] + q[1] * q[1])),
    ];
    const up = [
      2 * (q[0] * q[1] - q[3] * q[2]),
      1 - 2 * (q[0] * q[0] + q[2] * q[2]),
      2 * (q[1] * q[2] + q[3] * q[0]),
    ];
    if (l.positionX) {
      l.positionX.value = x;
      l.positionY.value = y;
      l.positionZ.value = z;
      ['X', 'Y', 'Z'].forEach((a, i) => {
        l['forward' + a].value = fwd[i];
        l['up' + a].value = up[i];
      });
    } else {
      l.setPosition(x, y, z);
      l.setOrientation(...fwd, ...up);
    }

    const inside = clamp((z + 0.4) / 0.8),
      open = clamp(s.doorS / 2.6);
    // Closed double glazing takes about 28 dB off the top end; the open area sets how much returns.
    const path = 1 - inside * (1 - (0.1 + 0.62 * Math.sqrt(open)));
    set(this.garden.gain, path);
    set(this.gardenLP.frequency, 420 * Math.pow(40, clamp(1 - inside * (1 - Math.pow(open, 0.45)))));
    set(this.room.gain, 0.05 + 0.33 * inside);
    const w = s.windSpeed;
    set(this.wind.gain, 0.06 + 0.035 * w, 0.3);
    set(this.wind.filter.frequency, 330 + 110 * w, 0.3);
    set(this.leaves.gain, 0.012 * Math.pow(w, 1.6), 0.15);
    set(this.leaves.filter.frequency, 3500 + 420 * w, 0.2);
    set(this.leaves2.gain, 0.005 * Math.pow(w, 1.5), 0.35);
    set(this.sea.gain, 0.5 + 0.1 * Math.sin(t * 0.5) * Math.sin(t * 0.23), 0.5);
    const v = Math.abs(s.doorV),
      dx = OPENING[0] + s.doorS;
    set(this.door.gain, 0.5 * clamp(v * 1.3), 0.03);
    set(this.door.filter.frequency, 130 + 210 * v, 0.05);
    set(this.doorHi.gain, 0.028 * clamp(v * 1.2), 0.03);
    set(this.door.pan.positionX, dx, 0.03);
    set(this.doorHi.pan.positionX, dx, 0.03);
    const flow = (s.breath - (this.lastBreath ?? s.breath)) / dt;
    this.lastBreath = s.breath; // air speed is the rate of volume change
    set(this.breath.gain, 0.012 * this.breathLevel * Math.pow(clamp(Math.abs(flow), 0, 2), 1.4), 0.05);
    set(this.breath.filter.frequency, flow > 0 ? 1250 : 720, 0.1);
    this.out.gain.value = this.volume;
    for (const e of events) if (e.type !== 2 && e.type < 9) this.event(e);
    if ((this.nextBird -= dt) < 0) {
      this.bird(open);
      this.nextBird = 2.5 + Math.random() * 9;
    }
  }
  pause() {
    this.ready && this.ac.suspend();
  }
}
