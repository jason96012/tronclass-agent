/* whitescan.js — find large opaque white surfaces per page (mobile-first), light+dark.
   Also flags fixed-height/min-height containers. Uses the visual harness (:18999). */
const { chromium } = require('playwright-core');
const fs = require('fs');
const BASE = 'http://127.0.0.1:18999';
const ROUTES = JSON.parse(fs.readFileSync('/home/user/tronclass-agent/PROJECT/src/adapters/admin_web/static/workspace/routes.json', 'utf8'));
const SHELL_ROUTES = ROUTES.filter(r => r.shell === true && typeof r.url === 'string').map(r => r.id);

const EVAL = () => {
  const vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
  const isLight = (getComputedStyle(document.body).color.match(/\d+/g) || [0])[0] > 100;
  const offenders = [];
  const els = document.querySelectorAll('body, body *');
  for (const el of els) {
    if (!(el instanceof HTMLElement)) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.15) continue;
    const bg = cs.backgroundColor;
    const m = bg.match(/rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)/);
    if (!m) continue;
    const [r, g, b, a] = [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
    if (a < 0.92) continue;                                   // translucent surfaces OK
    if (!(r > 238 && g > 238 && b > 244)) continue;            // white-ish only
    const rect = el.getBoundingClientRect();
    if (rect.width < vw * 0.75 || rect.height < 220) continue;  // large surfaces only
    offenders.push({
      sel: (el.id ? '#' + el.id : '') + '.' + String(el.className).split(' ').slice(0, 2).join('.'),
      tag: el.tagName,
      w: Math.round(rect.width), h: Math.round(rect.height),
      top: Math.round(rect.top),
      bg,
    });
  }
  // dedupe by sel keep the biggest
  const seen = {};
  for (const o of offenders) { if (!seen[o.sel] || seen[o.sel].h < o.h) seen[o.sel] = o; }
  // fixed/min height containers
  const fixed = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!(el instanceof HTMLElement)) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.position === 'fixed') continue;
    const mh = parseFloat(cs.minHeight), h = parseFloat(cs.height);
    const rect = el.getBoundingClientRect();
    if ((mh >= 400 || (h >= 500 && el.childElementCount === 0)) && rect.width > vw * 0.6) {
      fixed.push({ sel: (el.id ? '#' + el.id : '') + '.' + String(el.className).split(' ').slice(0, 2).join('.'), mh, h, childCount: el.childElementCount, scrollH: el.scrollHeight });
    }
  }
  const amb = document.querySelector('.tc6-ambient');
  const ambCovered = amb ? (() => {
    const ar = amb.getBoundingClientRect();
    for (const el of document.querySelectorAll('main, main *')) {
      if (!(el instanceof HTMLElement)) continue;
      const cs = getComputedStyle(el);
      const m = cs.backgroundColor.match(/rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)/);
      if (!m) continue;
      if ((m[4] === undefined ? 1 : +m[4]) < 0.85) continue;
      const rect = el.getBoundingClientRect();
      if (rect.width >= vw * 0.9 && rect.height >= vh * 0.5) return { sel: (el.id ? '#' + el.id : '') + String(el.className).slice(0, 26), bg: cs.backgroundColor };
    }
    return null;
  })() : null;
  return { theme: isLight ? 'light' : 'dark', vw, vh, offenders: Object.values(seen).slice(0, 8), fixedHeights: fixed.slice(0, 6), ambientCoveredBy: ambCovered };
};

(async () => {
  const browser = await chromium.launch({ executablePath: '/tmp/chromium-manual', args: ['--no-sandbox','--no-zygote','--disable-gpu'] });
  const out = {};
  for (const id of SHELL_ROUTES) {
    out[id] = {};
    for (const theme of ['light', 'dark']) {
      const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: 'zh-TW', colorScheme: theme });
      const page = await ctx.newPage();
      try {
        await page.goto(BASE + '/admin/' + (id === 'timetable' ? 'timetable' : id) + '?harness-theme=' + theme, { waitUntil: 'domcontentloaded' });
        await page.waitForTimeout(2300);
        const r = await page.evaluate(EVAL);
        out[id][theme] = r;
      } catch (e) { out[id][theme] = { error: String(e).slice(0, 80) }; }
      await ctx.close();
    }
  }
  fs.writeFileSync('out/whitescan.json', JSON.stringify(out, null, 1));
  // console summary
  for (const id of SHELL_ROUTES) {
    for (const th of ['light', 'dark']) {
      const r = out[id][th];
      if (!r || r.error) continue;
      const o = (r.offenders || []).map(x => `${x.sel}(${x.w}x${x.h})`).join(', ');
      const fx = (r.fixedHeights || []).filter(x => x.mh >= 400 || (x.h >= 500 && x.childCount === 0)).map(x => `${x.sel}(mh${Math.round(x.mh)}/h${Math.round(x.h)}c${x.childCount}s${x.scrollH})`).join(', ');
      if (o || fx || r.ambientCoveredBy) console.log(`${id}/${th}: ${r.ambientCoveredBy ? 'AMBIENT-HIDDEN ' : ''}${o ? 'WHITE ' + o : ''}${fx ? ' MINH ' + fx : ''}`);
    }
  }
  await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });
