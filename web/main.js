import { Renderer, packed } from './engine/renderer.js';
import { loadSim } from './engine/sim.js';
import { Audio } from './engine/audio.js';
import * as M from './engine/m4.js';
import { film } from './film.js';

const $ = (id) => document.getElementById(id);
const canvas = $('view'),
  lines = $('lines');
const KEYS = {
  KeyW: 1,
  ArrowUp: 1,
  KeyS: 2,
  ArrowDown: 2,
  KeyA: 4,
  KeyD: 8,
  ShiftLeft: 16,
  ShiftRight: 16,
  KeyE: 32,
  Space: 64,
  KeyF: 128,
  KeyH: 256,
  KeyT: 512,
};
const PRESETS = {
  performance: { scale: 0.6, turf: 0.35, shadow: [1024, 2048] },
  balanced: { scale: 0.8, turf: 0.7, shadow: [2048, 2048] },
  ultra: { scale: 1, turf: 1, shadow: [2048, 4096] },
  cinematic: { scale: 1.5, turf: 1.6, shadow: [4096, 4096] },
};
const HINTS = {
  2: ['E', 'Hold to slide the door, A and D to reverse'],
  3: ['E', 'Take or put down the mug'],
  4: ['E', 'Hold to touch the leaves'],
};
const mobile = matchMedia('(pointer: coarse)').matches;
const saved = (() => {
  try {
    return JSON.parse(localStorage.getItem('presence')) || {};
  } catch {
    return {};
  }
})();
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const lite = (mobile && !/[?&]full\b/.test(location.search)) || /[?&]lite\b/.test(location.search),
  assets = lite ? './assets/lite/' : './assets/'; // phones cannot hold the full set
const opt = {
  quality: mobile ? 'performance' : 'balanced',
  volume: 0.8,
  fov: 74,
  sens: 1,
  sway: calm ? 0.3 : 1,
  breath: 1,
  blur: !calm,
  blink: false,
  adapt: true,
  gyro: false,
  ...saved,
};

const r = new Renderer(canvas),
  audio = new Audio();
let glance = { bits: 0, t: 0 };
let sim,
  state = 'loading',
  held = 0,
  tapped = 0,
  /* keys pressed since the last frame, so a quick tap survives a slow one */ yaw = 0,
  pitch = 0,
  last = 0,
  lastInput = 0,
  slow = 1,
  stepOnce = false,
  frozen = false,
  diag = false,
  external = false,
  blinkAt = 4;
const ft = new Float32Array(600);
let ftN = 0,
  simMs = 0,
  tested = 0;
let recording = null,
  replay = null,
  lost = false;

function fail(e) {
  console.error(e);
  state = 'failed';
  $('bar').classList.add('hidden');
  $('status').textContent = /WebGPU/.test(e)
    ? mobile
      ? 'This browser cannot draw the house. On iPhone or iPad, update to iOS 26 or later and open this page in Safari itself, not inside another app.'
      : 'This needs WebGPU. Use a recent Chrome or Edge, or Safari 26 or later.'
    : 'The house could not be loaded. ' + (e.message || e);
}

async function load() {
  let got = 0;
  const total = (await packed(assets)).total || 214e6;
  sim = await loadSim('./sim/', 7);
  await r.init(
    assets,
    (n) => {
      got += n;
      $('bar').firstChild.style.width = Math.min(100, (got / total) * 100) + '%';
    },
    lite,
  );
  if (!lite && opt.quality !== 'performance')
    await r
      .loadCapture('./assets/room.pbin', (n) => {
        got += n;
        $('bar').firstChild.style.width = Math.min(100, (got / total) * 100) + '%';
      })
      .catch((e) => console.warn('captured room left out', e));
  r.d.lost.then(() => {
    lost = true;
    fail(Error('The graphics device was lost. Reload the page.'));
  });
  apply();
  state = 'title';
  $('start').classList.add('ready');
  $('bar').classList.add('hidden');
  $('status').textContent = mobile
    ? 'Tap to begin. Headphones recommended.'
    : 'Click to begin. Headphones recommended.';
}

function apply() {
  if (lite) {
    opt.quality = 'performance';
    $('quality').disabled = true;
  } // the other presets need more memory than a phone tab gets
  const q = PRESETS[opt.quality] || PRESETS.balanced;
  r.setQuality({ scale: q.scale * Math.min(1, 1.5 / devicePixelRatio), turf: q.turf, shadow: q.shadow });
  r.fov = opt.fov;
  r.motionBlur = opt.blur;
  audio.volume = opt.volume;
  audio.breathLevel = opt.breath;
  sim.param(12, opt.sway);
  for (const k in opt) {
    const e = $(k);
    if (e) e.type === 'checkbox' ? (e.checked = opt[k]) : (e.value = opt[k]);
  }
  try {
    localStorage.setItem('presence', JSON.stringify(opt));
  } catch {
    /* private browsing */
  }
}

function play() {
  if (state !== 'title' && state !== 'paused') return;
  state = 'playing';
  $('start').classList.add('gone');
  $('pause').classList.add('hidden');
  audio.start();
  lastInput = performance.now();
  if (mobile) $('touch').classList.remove('hidden');
  else lock();
}
let dragLook = false; // some embedded frames refuse pointer lock; holding the mouse button then turns the view
function lock() {
  if (dragLook || !canvas.requestPointerLock) {
    dragLook = true;
    return;
  }
  const no = () => {
    if (!dragLook && state === 'playing') {
      dragLook = true;
      note('Drag to look around');
    }
  };
  try {
    const p = canvas.requestPointerLock({ unadjustedMovement: true });
    p?.catch?.(() => {
      try {
        canvas.requestPointerLock()?.catch?.(no);
      } catch {
        no();
      }
    });
  } catch {
    no();
  }
}
function pause() {
  if (state !== 'playing') return;
  state = 'paused';
  held = 0;
  audio.pause();
  $('pause').classList.remove('hidden');
  $('touch').classList.add('hidden');
  $('hint').classList.remove('on');
  $('resume').focus();
  if (document.pointerLockElement) document.exitPointerLock();
}
const cinematic = () => {
  if (state !== 'playing') play();
  sim.cinematic(sim.state().cineTime < 0);
  lastInput = -1e9;
};

function press(code) {
  if (code === 'Escape') return state === 'paused' ? play() : pause();
  if (state !== 'playing') return;
  if (code === 'KeyC') {
    r.cine = r.cine ? 0 : 1;
    note(r.cine ? 'Camera view' : 'Eye view');
  } else if (code === 'KeyP') cinematic();
  else if (code === 'F1') {
    diag = !diag;
    $('diag').classList.toggle('hidden', !diag);
    lines.classList.toggle('hidden', !diag);
    if (!diag) {
      external = frozen = false;
      slow = 1;
    }
  } else if (diag) {
    if (code === 'BracketLeft') slow = Math.max(0.0625, slow / 2);
    else if (code === 'BracketRight') slow = Math.min(1, slow * 2);
    else if (code === 'Backslash') frozen = !frozen;
    else if (code === 'Period') {
      frozen = true;
      stepOnce = true;
    } else if (code === 'KeyV') external = !external;
    else if (code === 'KeyB') download('presence-benchmark.json', benchmark());
    else if (code === 'KeyR') toggleRecord();
    else if (code === 'KeyY') startReplay();
  }
}
addEventListener('keydown', (e) => {
  if (e.target.closest?.('form') && e.code !== 'Escape') return;
  if (KEYS[e.code] || e.code === 'F1') e.preventDefault();
  if (state === 'title' && (e.code === 'Enter' || e.code === 'Space')) return play();
  if (e.repeat) return;
  lastInput = performance.now();
  if (state === 'playing') {
    held |= KEYS[e.code] || 0;
    tapped |= KEYS[e.code] || 0;
  }
  press(e.code);
});
addEventListener('keyup', (e) => {
  held &= ~(KEYS[e.code] || 0);
});
addEventListener('blur', () => {
  held = 0;
  if (!navigator.webdriver) pause();
});
document.addEventListener('visibilitychange', () => document.hidden && pause());
document.addEventListener('pointerlockchange', () => {
  if (!document.pointerLockElement && !mobile && !dragLook && state === 'playing' && !navigator.webdriver)
    pause();
});
addEventListener('mousemove', (e) => {
  if (
    state === 'playing' &&
    (document.pointerLockElement === canvas || (dragLook && !mobile && e.buttons & 1))
  ) {
    look(e.movementX, e.movementY, 0.0019);
    lastInput = performance.now();
  }
});
canvas.addEventListener('mousedown', (e) => {
  if (state === 'playing' && e.button === 0 && !mobile) {
    if (document.pointerLockElement) held |= 32;
    else if (!dragLook) lock();
  }
});
addEventListener('mouseup', () => {
  held &= ~32;
});
function look(dx, dy, k) {
  yaw -= dx * k * opt.sens;
  pitch -= dy * k * opt.sens;
}

// Touch: left stick walks, dragging elsewhere looks
{
  const stick = $('stick'),
    knob = stick.firstChild;
  let id = null,
    lx = 0,
    ly = 0,
    lookId = null;
  const move = (e) => {
    const b = stick.getBoundingClientRect(),
      x = ((e.clientX - b.left) / b.width) * 2 - 1,
      y = ((e.clientY - b.top) / b.height) * 2 - 1,
      l = Math.max(1, Math.hypot(x, y));
    knob.style.transform = `translate(${(x / l) * 36}px,${(y / l) * 36}px)`;
    held &= ~31;
    held |=
      (y < -0.3 ? 1 : 0) |
      (y > 0.3 ? 2 : 0) |
      (x < -0.35 ? 4 : 0) |
      (x > 0.35 ? 8 : 0) |
      (Math.hypot(x, y) > 1.15 ? 16 : 0);
  };
  stick.addEventListener('pointerdown', (e) => {
    id = e.pointerId;
    stick.setPointerCapture(id);
    move(e);
  });
  stick.addEventListener('pointermove', (e) => e.pointerId === id && move(e));
  for (const n of ['pointerup', 'pointercancel'])
    stick.addEventListener(n, () => {
      id = null;
      held &= ~31;
      knob.style.transform = '';
    });
  canvas.addEventListener('pointerdown', (e) => {
    if (e.pointerType !== 'mouse') {
      lookId = e.pointerId;
      lx = e.clientX;
      ly = e.clientY;
      lastInput = performance.now();
    }
  });
  canvas.addEventListener('pointermove', (e) => {
    if (e.pointerId === lookId) {
      look(e.clientX - lx, e.clientY - ly, 0.0045);
      lx = e.clientX;
      ly = e.clientY;
    }
  });
  for (const n of ['pointerup', 'pointercancel'])
    canvas.addEventListener(n, (e) => {
      if (e.pointerId === lookId) lookId = null;
    });
  for (const b of document.querySelectorAll('#tb button')) {
    b.addEventListener('pointerdown', () => {
      held |= KEYS[b.dataset.k] || 0;
      press(b.dataset.k);
    });
    for (const n of ['pointerup', 'pointercancel', 'pointerleave'])
      b.addEventListener(n, () => {
        held &= ~(KEYS[b.dataset.k] || 0);
      });
  }
  let g0 = null;
  addEventListener('deviceorientation', (e) => {
    if (!opt.gyro || state !== 'playing' || e.alpha == null) {
      g0 = null;
      return;
    }
    const land = screen.orientation?.angle || 0,
      a = [e.alpha, land === 90 ? -e.gamma : land === 270 ? e.gamma : e.beta],
      w = (d) => ((d + 540) % 360) - 180;
    if (g0) {
      const dx = w(a[0] - g0[0]),
        dy = w(a[1] - g0[1]);
      if (Math.abs(dx) < 20 && Math.abs(dy) < 20) {
        yaw += (dx * Math.PI) / 180;
        pitch += (dy * Math.PI) / 180;
      }
    }
    g0 = a;
  });
}
$('start').addEventListener('click', play);
$('resume').addEventListener('click', play);
$('cine').addEventListener('click', cinematic);
$('full').addEventListener('click', async () => {
  try {
    document.fullscreenElement
      ? await document.exitFullscreen()
      : await document.documentElement.requestFullscreen();
    if (mobile) await screen.orientation?.lock?.('landscape');
  } catch {
    /* not offered on this device */
  }
});
$('pause').addEventListener('input', async (e) => {
  const k = e.target.id;
  if (!(k in opt)) return;
  opt[k] =
    e.target.type === 'checkbox'
      ? e.target.checked
      : e.target.type === 'range'
        ? +e.target.value
        : e.target.value;
  if (k === 'gyro' && opt.gyro && window.DeviceOrientationEvent?.requestPermission)
    opt.gyro = await DeviceOrientationEvent.requestPermission().then(
      (p) => p === 'granted',
      () => false,
    );
  apply();
});
// Film export. Embedded frames cannot save files, so the button only shows on a page of its own.
let filming = false;
if (window.VideoEncoder && window.top === window && !mobile) $('film').classList.remove('hidden');
async function exportFilm(width = 3840, height = 2160, extra = {}) {
  if (filming) {
    filming = false;
    return;
  }
  filming = true;
  const was = state;
  state = 'filming';
  audio.pause();
  const t0 = performance.now(),
    b = $('film');
  try {
    const o = await film(r, sim, {
      width,
      height,
      fps: 24,
      sub: 4,
      duration: 60,
      stop: () => !filming,
      onframe: (i, n) => {
        const left = (((performance.now() - t0) / i) * (n - i)) / 6e4;
        b.textContent = `Stop at ${(i / 24).toFixed(1)} s, about ${Math.ceil(left)} min left`;
      },
      ...extra,
    });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(o.blob);
    a.download = `presence-${width}x${height}.mp4`;
    if (!extra.quiet) a.click();
    return o;
  } catch (e) {
    console.error(e);
    b.textContent = 'Export failed';
  } finally {
    filming = false;
    state = was;
    setTimeout(() => {
      b.textContent = 'Export 4K film';
    }, 3000);
    sim.reset(7);
    apply();
    r.resize();
  }
}
$('film').addEventListener('click', () => exportFilm());
let noteUntil = 0;
function note(t) {
  $('hint').textContent = t;
  $('hint').classList.add('on');
  noteUntil = performance.now() + 1600;
}

// Replays restart the simulation from its seed and feed back the same timestamped inputs.
function toggleRecord() {
  if (recording) {
    download('presence-replay.json', recording);
    replayData = recording;
    recording = null;
    note('Recording saved');
  } else {
    sim.reset(7);
    sim.param(12, opt.sway);
    recording = { version: 1, seed: 7, sway: opt.sway, frames: [] };
    note('Recording inputs');
  }
}
let replayData = null;
function startReplay() {
  if (!replayData) return note('Record inputs first with R');
  sim.reset(replayData.seed);
  sim.param(12, replayData.sway);
  replay = { d: replayData, i: 0 };
  note('Replaying');
}
function download(name, data) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: 'application/json' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

function frameStats() {
  const n = Math.min(ftN, ft.length);
  if (!n) return null;
  const a = [...ft.subarray(0, n)].sort((x, y) => x - y),
    p = (q) => +a[Math.min(n - 1, Math.floor(q * n))].toFixed(2);
  return {
    frames: n,
    meanMs: +(a.reduce((x, y) => x + y, 0) / n).toFixed(2),
    p50: p(0.5),
    p95: p(0.95),
    p99: p(0.99),
    max: +a[n - 1].toFixed(2),
  };
}
const benchmark = () => ({
  when: new Date().toISOString(),
  adapter: {
    vendor: r.adapterInfo?.vendor,
    architecture: r.adapterInfo?.architecture,
    description: r.adapterInfo?.description,
  },
  browser: navigator.userAgent,
  quality: opt.quality,
  output: [r.ow, r.oh],
  internal: [r.rw, r.rh],
  frameTime: frameStats(),
  simulationMs: +simMs.toFixed(3),
  heapMB: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1e6) : null,
  loadMs: Math.round(loadedAt),
});
let loadedAt = 0;

function drawLines(cam) {
  const w = (lines.width = canvas.clientWidth),
    h = (lines.height = canvas.clientHeight),
    g = lines.getContext('2d'),
    v = M.inv(cam),
    f = h / 2 / Math.tan((r.fov * Math.PI) / 360),
    d = sim.debug();
  const P = (i) => [
    v[0] * d[i] + v[4] * d[i + 1] + v[8] * d[i + 2] + v[12],
    v[1] * d[i] + v[5] * d[i + 1] + v[9] * d[i + 2] + v[13],
    -(v[2] * d[i] + v[6] * d[i + 1] + v[10] * d[i + 2] + v[14]),
  ];
  g.lineWidth = 1.2;
  for (let i = 0; i + 11 < d.length; i += 12) {
    let a = P(i),
      b = P(i + 6);
    if (a[2] < 0.05 && b[2] < 0.05) continue;
    if (a[2] < 0.05 || b[2] < 0.05) {
      const t = (0.05 - a[2]) / (b[2] - a[2]),
        c = a.map((x, k) => x + (b[k] - x) * t);
      a[2] < 0.05 ? (a = c) : (b = c);
    }
    g.strokeStyle = `rgb(${d[i + 3] * 255},${d[i + 4] * 255},${d[i + 5] * 255})`;
    g.beginPath();
    g.moveTo(w / 2 + (a[0] / a[2]) * f, h / 2 - (a[1] / a[2]) * f);
    g.lineTo(w / 2 + (b[0] / b[2]) * f, h / 2 - (b[1] / b[2]) * f);
    g.stroke();
  }
}

let slowFrames = 0,
  fastFrames = 0,
  adaptScale = 1;
function frame(now) {
  requestAnimationFrame(frame);
  if (state === 'loading' || state === 'failed' || state === 'filming') return;
  const real = Math.min(0.25, (now - last) / 1000 || 0);
  last = now;
  if (state === 'paused') return;
  let dt = state === 'title' ? 0 : real * slow;
  if (frozen) {
    dt = stepOnce ? 1 / 120 : 0;
    stepOnce = false;
  }
  let b = held | tapped,
    y = yaw,
    p = pitch;
  // a tap on T or H holds the look for three seconds; tapping again, or doing anything else, ends it
  if (tapped & 768) {
    const again = glance.t > 0 && glance.bits === (tapped & 768);
    glance = { bits: tapped & 768, t: again ? 0 : 3 };
  }
  if (b & 127) glance.t = 0;
  if (glance.t > 0) {
    b |= glance.bits;
    glance.t -= dt;
  }
  yaw = pitch = tapped = 0;
  if (replay) {
    const f = replay.d.frames[replay.i++];
    if (f) [dt, b, y, p] = f;
    else {
      replay = null;
      note('Replay finished');
    }
  }
  let s = sim.state();
  const cine = s.cineTime >= 0;
  if (state === 'playing' && (dt > 0 || y || p)) {
    if (recording) recording.frames.push([dt, b, y, p]);
    sim.input(b, y, p);
    const t0 = performance.now();
    sim.advance(dt);
    simMs = simMs * 0.95 + (performance.now() - t0) * 0.05;
    s = sim.state();
  }
  audio.update(s, dt, dt > 0 ? sim.events() : []);
  const cam = external
    ? M.lookAt([s.eyePos[0] + 2.6, 1.5, s.eyePos[2] + 0.2], [s.eyePos[0], 0.95, s.eyePos[2]])
    : M.fromQT(s.eyeQuat, s.eyePos);
  s.camera = external ? cam : null;
  s.showHead = external;
  s.lid = opt.blink && !r.cine && !external ? blink(dt) : 0;
  if ((canvas.clientWidth * devicePixelRatio) | 0) r.resize();
  r.render(s, dt);
  if (diag) drawLines(cam);

  if (real > 0) ft[ftN++ % ft.length] = real * 1000;
  if (opt.adapt && state === 'playing' && opt.quality !== 'cinematic' && ftN > 60) {
    slowFrames = real > 1 / 42 ? slowFrames + 1 : Math.max(0, slowFrames - 0.5);
    fastFrames = real < 1 / 57 ? fastFrames + 1 : 0;
    if (slowFrames > 30 && adaptScale > 0.55) {
      adaptScale -= 0.1;
      slowFrames = 0;
      r.adapt = adaptScale;
    } else if (fastFrames > 600 && adaptScale < 1) {
      adaptScale = Math.min(1, adaptScale + 0.1);
      fastFrames = 0;
      r.adapt = adaptScale;
    }
  }
  const h = $('hint');
  if (now > noteUntil) {
    const c = HINTS[s.contextAction],
      idle = now - lastInput > 6000;
    if (c && !cine && !idle && state === 'playing') {
      h.innerHTML = `<b>${c[0]}</b>${c[1]}`;
      h.classList.add('on');
    } else h.classList.remove('on');
  }
  document.body.style.cursor = state === 'playing' ? (dragLook ? 'grab' : 'none') : '';
  if (diag && now - tested > 200) {
    tested = now;
    const q = frameStats(),
      n = (x) => x.toFixed(2);
    $('diag').textContent =
      `frame ${q.p50} ms median, ${q.p95} p95, ${q.p99} p99\nsimulation ${simMs.toFixed(2)} ms at 120 Hz\nimage ${r.rw}x${r.rh} shown at ${r.ow}x${r.oh}, ${opt.quality}\n\ntime ${n(s.simTime)} s, speed x${slow}${frozen ? ', frozen' : ''}\nposture ${['seated', 'standing up', 'standing', 'sitting down'][s.mode]}, action ${['none', 'watch', 'door', 'mug', 'leaves', 'hands'][s.action]}\neye ${[...s.eyePos].map(n).join(' ')}\ndoor ${s.doorS.toFixed(3)} m, ${s.doorV.toFixed(3)} m/s, hand ${s.grip.toFixed(1)} N\nseat ${[...s.cushion].map((v) => (v * 1000).toFixed(0)).join(' ')} mm, wind ${n(s.windSpeed)} m/s\n\n[ ] slow motion   \\ freeze   . step   V side view\nR record inputs   Y replay   B save benchmark`;
  }
}
let lidT = 1;
function blink(dt) {
  blinkAt -= dt;
  if (blinkAt < 0) {
    lidT = 0;
    blinkAt = 2.5 + Math.random() * 5;
  }
  lidT += dt / 0.16;
  return lidT < 1 ? Math.pow(Math.sin(Math.PI * lidT), 0.7) : 0;
}

window.presence = {
  get lost() {
    return lost;
  },
  exportFilm,
  r,
  audio,
  get sim() {
    return sim;
  },
  benchmark,
  opt,
  press,
  set held(v) {
    held = v;
  },
};
load()
  .then(() => {
    loadedAt = performance.now();
    requestAnimationFrame(frame);
  })
  .catch(fail);
