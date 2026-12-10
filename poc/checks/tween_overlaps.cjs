const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
(async () => { const b = await chromium.launch(); const p = await b.newPage();
  const v = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  await p.addInitScript((v) => { window.__hyperframes = { getVariables: () => v }; }, v);
  await p.goto('file://' + path.resolve(process.argv[2], 'index.html')); await p.waitForTimeout(1500);
  const r = await p.evaluate(() => { const tw = window.__timelines.main.getChildren(false, true, false).filter((x) => x.targets()[0] === S)
      .map((x) => ({ s: x.startTime(), e: x.startTime() + x.duration(), k: Object.keys(x.vars).filter((k) => typeof S[k] === 'number' && k !== 't'), y: !!x.vars.yoyo }));
    const out = []; for (let i = 0; i < tw.length; i++) for (let j = i + 1; j < tw.length; j++) { const a = tw[i], c = tw[j];
      const ov = Math.min(a.e, c.e) - Math.max(a.s, c.s); const sh = a.k.filter((k) => c.k.includes(k));
      if (ov > 0.001 && sh.length) out.push(`${sh.join(',')}: ${a.s.toFixed(2)}-${a.e.toFixed(2)} vs ${c.s.toFixed(2)}-${c.e.toFixed(2)}`); }
    return out; });
  console.log(r.length + ' overlapping tween pairs'); r.forEach((x) => console.log('  ' + x)); await b.close(); })();
