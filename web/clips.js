// Scripted interactions for the slow-motion clips. They press the same buttons and turn the same head a player would;
// nothing is placed or posed directly.
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a)),
  B = { FWD: 1, BACK: 2, LEFT: 4, RIGHT: 8, USE: 32, SIT: 64 };
export function pilot(sim) {
  const step = 1 / 120;
  let buttons = 0,
    aim = null;
  const gaze = (s) => {
    const [x, y, z, w] = s.eyeQuat;
    return [-2 * (x * z + w * y), -2 * (y * z - w * x), -(1 - 2 * (x * x + y * y))];
  };
  const P = {
    B,
    set aim(v) {
      aim = v;
    },
    set buttons(v) {
      buttons = v;
    },
    advance(dt) {
      const s = sim.state();
      let dy = 0,
        dp = 0;
      if (aim) {
        const g = gaze(s),
          d = aim.map((v, i) => v - s.eyePos[i]),
          k = Math.min(1, dt * 7);
        dy = wrap(Math.atan2(-d[0], -d[2]) - Math.atan2(-g[0], -g[2])) * k;
        dp = (Math.atan2(d[1], Math.hypot(d[0], d[2])) - Math.asin(Math.max(-1, Math.min(1, g[1])))) * k;
      }
      sim.input(buttons, dy, dp);
      sim.advance(dt);
      return sim.state();
    },
    wait(t) {
      for (let i = 0; i < t * 120; i++) P.advance(step);
      return P;
    },
    until(f, max = 12) {
      for (let i = 0; i < max * 120; i++) if (f(P.advance(step))) return true;
      return false;
    },
    stand() {
      buttons = B.SIT;
      P.wait(0.05);
      buttons = 0;
      const ok = P.until((s) => s.mode === 2);
      P.wait(0.8);
      return ok;
    },
    walk(x, z, near = 0.12, max = 14) {
      aim = [x, 1.3, z];
      P.wait(0.7);
      buttons = B.FWD;
      const ok = P.until((s) => {
        const d = Math.hypot(x - s.eyePos[0], z - s.eyePos[2]);
        aim = d > 0.5 ? [x, 1.3, z] : null;
        return d < near;
      }, max);
      buttons = 0;
      P.wait(0.7);
      return ok;
    },
  };
  return P;
}
/** Each clip brings the player to the moment (ready), then plays `seconds` of simulated time, `slow` times slower. */
const film = (t) => (p, sim) => {
  sim.cinematic(true);
  for (let i = 0; i < t * 120; i++) sim.advance(1 / 120);
  return [true];
};
export const CLIPS = {
  mug: {
    seconds: 1.5,
    slow: 3,
    eye: [1.9, 0.62, 4.7],
    at: [0.78, 0.58, 2.2],
    fov: 50,
    use: 0.05,
    ready(p) {
      const ok = [p.stand()];
      p.aim = [-0.62, 0.42, 3.12];
      p.wait(1.4);
      p.buttons = B.USE;
      p.wait(0.1);
      p.buttons = 0;
      ok.push(p.until((s) => s.action === 3, 3));
      p.wait(3);
      ok.push(p.walk(0.1, 2));
      p.aim = [1.5, 1.2, 2];
      p.wait(1);
      p.aim = null;
      return ok;
    },
  },
  stand: {
    seconds: 3.2,
    slow: 2,
    eye: [1.35, 1.1, 3.45],
    at: [-1.45, 0.92, 3.95],
    fov: 50,
    ready: film(15.6),
  },
  door: { seconds: 2.6, slow: 2, eye: [-0.75, 1.45, 1.75], at: [-2.55, 1.0, 0.15], fov: 56, ready: film(28) },
  leaf: { seconds: 2.6, slow: 2, ready: film(48) },
};
