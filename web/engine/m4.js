export const mul = (a, b) => {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++)
    for (let r = 0; r < 4; r++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
      o[c * 4 + r] = s;
    }
  return o;
};
export const inv = (m) => {
  const a = Array.from(m),
    n = 4,
    I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  for (let i = 0; i < n; i++) {
    let p = i;
    for (let j = i + 1; j < n; j++) if (Math.abs(a[i * 4 + j]) > Math.abs(a[i * 4 + p])) p = j;
    if (p !== i)
      for (let k = 0; k < n; k++) {
        [a[k * 4 + i], a[k * 4 + p]] = [a[k * 4 + p], a[k * 4 + i]];
        [I[k * 4 + i], I[k * 4 + p]] = [I[k * 4 + p], I[k * 4 + i]];
      }
    const d = 1 / a[i * 4 + i];
    for (let k = 0; k < n; k++) {
      a[k * 4 + i] *= d;
      I[k * 4 + i] *= d;
    }
    for (let j = 0; j < n; j++)
      if (j !== i) {
        const f = a[i * 4 + j];
        for (let k = 0; k < n; k++) {
          a[k * 4 + j] -= f * a[k * 4 + i];
          I[k * 4 + j] -= f * I[k * 4 + i];
        }
      }
  }
  return new Float32Array(I);
};
export const fromQT = (q, t) => {
  const [x, y, z, w] = q;
  return new Float32Array([
    1 - 2 * (y * y + z * z),
    2 * (x * y + z * w),
    2 * (x * z - y * w),
    0,
    2 * (x * y - z * w),
    1 - 2 * (x * x + z * z),
    2 * (y * z + x * w),
    0,
    2 * (x * z + y * w),
    2 * (y * z - x * w),
    1 - 2 * (x * x + y * y),
    0,
    t[0],
    t[1],
    t[2],
    1,
  ]);
};
export const ident = () => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
export const trans = (x, y, z) => {
  const m = ident();
  m[12] = x;
  m[13] = y;
  m[14] = z;
  return m;
};
export const proj = (fovx, asp, n, jx = 0, jy = 0) => {
  const fx = 1 / Math.tan(fovx / 2);
  return new Float32Array([fx, 0, 0, 0, 0, fx * asp, 0, 0, -jx, -jy, 0, -1, 0, 0, n, 0]);
};
export const lookAt = (e, a) => {
  const n = (v) => {
      const l = Math.hypot(...v);
      return v.map((x) => x / l);
    },
    x = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const z = n([e[0] - a[0], e[1] - a[1], e[2] - a[2]]),
    r = n(x([0, 1, 0], z)),
    u = x(z, r);
  return new Float32Array([...r, 0, ...u, 0, ...z, 0, ...e, 1]);
};
