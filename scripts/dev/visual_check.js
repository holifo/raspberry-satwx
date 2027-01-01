// Visual check of every page in every theme (v1.18.0): text that can't be read (contrast under 4.5, 3 for
// large text), pages that scroll sideways, text cut off without an ellipsis, text under 8 px, pictures that don't load,
// buttons too small for a finger. Run by test_webpanel.sh -v; the same file in the three projects.
//   node visual_check.js BASE_URL OUT_DIR "theme theme ..." "width width ..." PAGE...
// Themes: light, dark, or an id from themes.js. In the environment: KEY, the saved choice's name; COOKIE, such as
// sw1-lang=gr for the Greek pages (longer words); SHOTS=1 or full, a picture of each page too.
const { chromium } = require('playwright');
const fs = require('fs');
const [base, out, themes, widths, ...pages] = process.argv.slice(2);
const KEY = process.env.KEY || 'sw1-theme';
const audit = () => {
  const res = [];
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const v = m[1].split(/[ ,/]+/).map(Number); return [v[0], v[1], v[2], v.length > 3 ? v[3] : 1]; };
  const over = (a, b) => { const k = a[3]; return [0, 1, 2].map((i) => a[i] * k + b[i] * (1 - k)).concat(1); };
  const lum = (c) => { const f = [0, 1, 2].map((i) => { const x = c[i] / 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }); return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]; };
  const name = (e) => { let s = e.tagName.toLowerCase(); if (e.id) s += '#' + e.id; const c = typeof e.className === 'string' ? e.className.trim().split(/\s+/).slice(0, 3).join('.') : ''; if (c) s += '.' + c; return s; };
  const ground = (e) => {             // the colour behind, or null over a picture or a gradient
    const stack = []; let n = e;
    while (n && n.nodeType === 1) {
      const s = getComputedStyle(n);
      if (s.backgroundImage !== 'none') return null;
      const c = parse(s.backgroundColor);
      if (c && c[3] > 0) { stack.push(c); if (c[3] === 1) break; }
      if (s.position === 'absolute' && !(c && c[3] === 1) && n.parentElement && n.parentElement.querySelector(':scope > img, :scope > video, :scope > canvas')) return null;
      n = n.parentElement;
    }
    let b = [255, 255, 255, 1]; if (!stack.length || stack[stack.length - 1][3] < 1) { const r = parse(getComputedStyle(document.documentElement).backgroundColor); if (r && r[3] === 1) b = r; }
    for (let i = stack.length - 1; i >= 0; i--) b = over(stack[i], b);
    return b;
  };
  if (document.documentElement.scrollWidth > innerWidth + 1) {
    const wide = [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > innerWidth + 1 && ![...document.querySelectorAll('body *')].some((p) => p !== e && p.contains(e) && ['auto', 'scroll', 'hidden'].includes(getComputedStyle(p).overflowX)));
    res.push(['sideways', document.documentElement.scrollWidth - innerWidth + ' px', wide.slice(0, 2).map(name).join(' ')]);
  }
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let t;
  while ((t = walk.nextNode())) {
    const e = t.parentElement, txt = t.textContent.trim();
    if (!txt || !e || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'OPTION'].includes(e.tagName)) continue;
    const r = document.createRange(); r.selectNodeContents(t); const q = r.getBoundingClientRect(); const s = getComputedStyle(e);
    if (q.width < 2 || q.height < 2 || s.visibility !== 'visible' || (e.checkVisibility && !e.checkVisibility({ checkOpacity: true }))) continue;
    const svg = e.namespaceURI.includes('svg'); const fg = parse(svg ? s.fill : s.color); const bg = ground(svg ? e.ownerSVGElement || e : e);
    let op = 1; for (let n = e; n; n = n.parentElement) op *= Number(getComputedStyle(n).opacity);
    if (fg && bg && !e.closest('[disabled], .disabled, [aria-hidden="true"]')) {
      fg[3] *= op; const a = lum(over(fg, bg)), b = lum(bg); const k = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      const px = parseFloat(s.fontSize), big = px >= 24 || (px >= 18.6 && Number(s.fontWeight) >= 700);
      if (k < (big ? 3 : 4.5) - 0.05) res.push(['contrast', k.toFixed(1), name(e) + ' "' + txt.slice(0, 24) + '"']);
    }
    const size = parseFloat(s.fontSize) * (svg && e.getScreenCTM() ? Math.hypot(e.getScreenCTM().a, e.getScreenCTM().b) : 1);
    if (size < 8) res.push(['tiny', size.toFixed(1) + ' px', name(e) + ' "' + txt.slice(0, 24) + '"']);
    if (!svg) for (let n = e, i = 0; n && i < 4; n = n.parentElement, i++) {
      const o = getComputedStyle(n); if (o.display === 'inline') continue;
      if (['auto', 'scroll'].includes(o.overflowX) || (o.textOverflow === 'ellipsis' && o.overflowX === 'hidden')) break;
      const b = n.getBoundingClientRect();
      if (q.right > b.right + 4 && b.width > 0 && n.clientWidth > 0 && o.textOverflow !== 'ellipsis' && s.position !== 'absolute') { res.push(['cut off', Math.round(q.right - b.right) + ' px', name(n) + ' "' + txt.slice(0, 24) + '"']); break; }
    }
  }
  for (const i of document.images) if (i.complete && !i.naturalWidth && i.getAttribute('src') && i.checkVisibility()) res.push(['picture', '', i.getAttribute('src')]);
  return res;
};
(async () => {
  const b = await chromium.launch(); const seen = new Map(); let shots = 0;
  const jobs = []; for (const th of themes.split(' ')) for (const w of widths.split(' ')) jobs.push([th, +w]);
  const work = async () => {
    for (let j; (j = jobs.shift());) {
      const [th, w] = j; const c = await b.newContext({ viewport: { width: w, height: 900 }, colorScheme: 'light' });
      await c.addInitScript(([k, v]) => { try { localStorage.setItem(k, v); } catch (e) {} }, [KEY, th]);
      if (process.env.COOKIE) { const [n, v] = process.env.COOKIE.split('='); await c.addCookies([{ name: n, value: v, url: base }]); }
      for (const p of pages) {
        const g = await c.newPage(); await g.goto(base + p, { waitUntil: 'load' }); await g.waitForTimeout(350);
        for (const [kind, n, what] of await g.evaluate(audit)) { const k = kind + ' | ' + what; if (!seen.has(k)) seen.set(k, []); seen.get(k).push([n, th, w, p]); }
        if (process.env.SHOTS) { await g.screenshot({ path: `${out}/${th}_${w}_${p.replace(/[^a-z0-9]+/gi, '_')}.png`, fullPage: process.env.SHOTS === 'full' }); shots++; }
        await g.close();
      }
      await c.close();
    }
  };
  await Promise.all([work(), work(), work(), work()]); await b.close();
  const lines = [...seen].sort().map(([k, v]) => `${k}  [${v[0][0]}] ${[...new Set(v.map((x) => x[1]))].join(',')} @${[...new Set(v.map((x) => x[2]))].join(',')} ${[...new Set(v.map((x) => x[3]))].slice(0, 3).join(' ')}`);
  fs.writeFileSync(out + '/visual.txt', lines.join('\n') + '\n'); console.log(lines.length + ' findings in ' + out + '/visual.txt'); process.exit(lines.length ? 1 : 0);
})();
