// Drives the real page through its own input path and checks the outcome. Run with PRESENT=1: without it this headless
// browser loses the graphics device on the first visible frame. What reaches the screen can only be checked on a real GPU.
// Usage: node tools/play.mjs [out.jpg]
import { open } from './browser.mjs';
const out = process.argv[2] || '/tmp/play.png';
const o = await open('index.html', { width: 256, height: 144 }),
  p = o.p;
const S = () =>
  p.evaluate(() => {
    const s = presence.sim.state();
    return {
      t: +s.simTime.toFixed(2),
      mode: s.mode,
      action: s.action,
      ctx: s.contextAction,
      cine: +s.cineTime.toFixed(2),
      x: +s.eyePos[0].toFixed(2),
      y: +s.eyePos[1].toFixed(2),
      z: +s.eyePos[2].toFixed(2),
      door: +s.doorS.toFixed(3),
      mug: [...s.mugPos].map((v) => +v.toFixed(2)),
    };
  });
const res = [];
const ok = (n, c, i) => {
  res.push([c ? 'pass' : 'FAIL', n, JSON.stringify(i || '')]);
  console.log(c ? 'pass' : 'FAIL', n, JSON.stringify(i || ''));
};
await p.waitForFunction(() => document.getElementById('start').classList.contains('ready'));
await p.evaluate(() => {
  presence.opt.quality = 'performance';
});
const wait = async (f, ms = 60000) =>
  p.waitForFunction(f, null, { timeout: ms, polling: 200 }).then(
    () => 1,
    () => 0,
  );
await p.click('#start');
ok('click starts', await wait(() => presence.sim.state().simTime > 0.5), await S());
ok('sound running', await wait(() => presence.audio.ready && presence.audio.ac.state === 'running'));
await p.keyboard.press('KeyT', { delay: 1500 });
ok('T raises the watch', await wait(() => presence.sim.state().action === 1), await S());
await p.keyboard.press('Space', { delay: 1500 });
ok('Space stands up', await wait(() => presence.sim.state().mode === 2), await S());
const z0 = (await S()).z;
await p.keyboard.down('KeyD');
await wait(() => presence.sim.state().eyePos[0] > -1.2, 20000);
await p.keyboard.up('KeyD');
ok('D walks right', (await S()).x > -1.35, await S());
await p.keyboard.press('KeyP', { delay: 200 });
ok('P starts the cinematic', await wait(() => presence.sim.state().cineTime > 1), await S());
await p.keyboard.press('KeyW', { delay: 1200 });
ok('any key takes control', await wait(() => presence.sim.state().cineTime < 0), await S());
await p.keyboard.press('F1');
ok(
  'F1 shows diagnostics',
  await wait(
    () =>
      !document.getElementById('diag').classList.contains('hidden') &&
      document.getElementById('diag').textContent.length > 50,
  ),
);
await p.screenshot({ path: out }).catch(() => {});
await p.keyboard.press('F1');
await p.keyboard.press('KeyC');
ok('C switches view', await p.evaluate(() => presence.r.cine === 1));
await p.keyboard.press('Escape');
ok('Escape pauses', await wait(() => !document.getElementById('pause').classList.contains('hidden')));
await p.selectOption('#quality', 'balanced');
ok('quality setting applies', await p.evaluate(() => presence.r.turfDensity === 0.7));
await p.click('#resume');
ok('resume', await wait(() => document.getElementById('pause').classList.contains('hidden')));
ok('graphics device kept', !(await p.evaluate(() => presence.lost)));
ok(
  'no GPU errors',
  await p.evaluate(() => presence.r.errors.length === 0),
  await p.evaluate(() => presence.r.errors.slice(0, 2)),
);
console.log(res.filter((r) => r[0] === 'FAIL').length, 'failed of', res.length);
await o.close();
process.exit(0);
