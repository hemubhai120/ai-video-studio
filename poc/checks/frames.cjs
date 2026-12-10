// Steps the built composition frame by frame (30 fps) and records geometry + rig state.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const build = process.argv[2], vars = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')), out = process.argv[4];
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } }); p.on('pageerror', (e) => console.log('ERR', e.message));
  await p.addInitScript((v) => { window.__hyperframes = { getVariables: () => v }; }, vars);
  await p.goto('file://' + path.resolve(build, 'index.html')); await p.waitForTimeout(1500);
  const D = await p.evaluate(() => window.__timelines.main.duration());
  const rows = [];
  for (let i = 0; i <= Math.floor(D * 30); i++) {
    rows.push(await p.evaluate((t) => {
      window.__timelines.main.seek(t, false); apply();
      const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; };
      const pt = (sel, x, y) => { const e = document.querySelector(sel); const m = e.getScreenCTM(); const q = new DOMPoint(x, y).matrixTransform(m); return [q.x, q.y]; };
      const bubC = document.querySelector('#bubble circle');
      const labs = [...document.querySelectorAll('#labs > *')].filter((e) => +getComputedStyle(e).opacity > .05).map(R);
      return { t, S: Object.fromEntries(Object.entries(S).filter(([k, v]) => typeof v === 'number')), face: R(document.querySelector('#face')), bub: R(bubC), bubOp: +document.querySelector('#bubble').getAttribute('opacity'),
        mouth: pt('#mouth', 0, 0), rimW: pt('#water', -34, -60), rimM: pt('#milk', -34, -60), chTip: pt('#heldChilli', -98, 4), chBite: pt('#heldChilli', -58, 0),
        handL: pt('#armL circle', +document.querySelector('#armL circle').getAttribute('cx'), +document.querySelector('#armL circle').getAttribute('cy')),
        labs };
    }, i / 30));
  }
  fs.writeFileSync(out, JSON.stringify(rows)); await b.close(); console.log('frames', rows.length);
})();
