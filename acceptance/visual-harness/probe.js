// Visual probe runner — renders routes in real Chromium against the local
// visual harness, runs the same audit probes as the phase63 spec, and emits
// JSON findings + screenshots. 草測工具（非驗收證據）。
'use strict';
const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');

const BASE = process.env.HARNESS_BASE || 'http://127.0.0.1:18999';
const OUT = path.join(__dirname, 'out');
fs.mkdirSync(path.join(OUT, 'shots'), { recursive: true });

const ROUTES = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'PROJECT', 'src', 'adapters', 'admin_web', 'static', 'workspace', 'routes.json'), 'utf8'));
const SKIP = new Set(['file-preview', 'file-office', 'file-download', 'oidc', 'proxy-entry', 'proxy', 'proxy-course', 'proxy-upload', 'proxy-bulletins', 'proxy-bulletins-desc', 'logout', 'blocked', 'geo-blocked', 'hosting-blocked', 'share-public', 'share-unlock', 'office-public', 'scanner', 'number', 'radar-tool', 'landing', 'entry']);
const FINAL_OF = { 'timetable-view': 'timetable', 'materials-view': 'files', 'dashboard': 'overview', 'me': 'overview', 'mock': 'overview', 'homework-alias': 'homework' };
const UI = ROUTES.filter(r => r.url && !SKIP.has(r.id));

const PROBE_OVERFLOW = () => {
  const vw = document.documentElement.clientWidth;
  const sc = document.scrollingElement || document.documentElement;
  const docW = sc.scrollWidth;
  const offenders = [];
  if (docW > vw + 2) {
    for (const el of document.body.querySelectorAll('*')) {
      if (offenders.length >= 8) break;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (r.right > vw + 2 || r.left < -2) {
        offenders.push({ tag: el.tagName.toLowerCase(), id: el.id || '', cls: String(el.className).slice(0, 60), left: Math.round(r.left), right: Math.round(r.right), text: (el.textContent || '').trim().slice(0, 30) });
      }
    }
  }
  return { vw, docW, overflow: docW > vw + 2, offenders };
};

const PROBE_CONTRAST = () => {
  function parseColor(s) { const m = s && s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[,\s\/]+/).filter(Boolean).map(Number); if (p.length < 3) return null; return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; }
  function blend(fg, bg) { const a = fg.a == null ? 1 : fg.a; return { r: fg.r * a + bg.r * (1 - a), g: fg.g * a + bg.g * (1 - a), b: fg.b * a + bg.b * (1 - a) }; }
  function lum(c) { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); }
  function ratio(a, b) { const l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); }
  function bgOf(el) { let node = el; while (node && node.nodeType === 1) { const cs = getComputedStyle(node); const bg = parseColor(cs.backgroundColor); if (bg && (bg.a == null || bg.a > 0.85)) return bg; if (cs.backgroundImage && cs.backgroundImage !== 'none') return null; node = node.parentElement; } return { r: 253, g: 253, b: 254, a: 1 }; }
  const violations = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n = 0;
  while (walker.nextNode() && n < 600 && violations.length < 30) {
    const txt = walker.currentNode.textContent.trim();
    if (!txt) continue;
    const el = walker.currentNode.parentElement;
    if (!el) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const fg = parseColor(cs.color); if (!fg) continue;
    const bg = bgOf(el); if (!bg) continue;
    const rr = ratio(blend(fg, bg), bg);
    const px = parseFloat(cs.fontSize) || 16;
    const weight = parseInt(cs.fontWeight) || 400;
    const large = px >= 24 || (px >= 18.66 && weight >= 700);
    const need = large ? 3 : 4.5;
    if (rr < need - 0.02) violations.push({ txt: txt.slice(0, 32), cls: String(el.className).slice(0, 50), px, weight, ratio: Math.round(rr * 100) / 100, need });
    n++;
  }
  return { checked: n, violations };
};

const PROBE_NAV = () => ({
  url: location.pathname + location.hash,
  currents: [...document.querySelectorAll('[aria-current="page"]')].map(e => ({ tag: e.tagName.toLowerCase(), href: e.getAttribute('href') || '', view: (e.dataset && e.dataset.view) || '', text: (e.textContent || '').trim().slice(0, 18) })),
});

(async () => {
  const browser = await chromium.launch({
    executablePath: '/tmp/chromium-manual',
    args: ['--no-sandbox', '--no-zygote', '--disable-gpu', '--font-render-hinting=none', '--hide-scrollbars', '--mute-audio'],
  });
  const findings = [];
  const combos = [
    { key: 'desk-light', scheme: 'light', w: 1440, h: 900, mobile: false },
    { key: 'desk-dark', scheme: 'dark', w: 1440, h: 900, mobile: false },
    { key: 'mob-light', scheme: 'light', w: 390, h: 844, mobile: true },
    { key: 'mob-dark', scheme: 'dark', w: 390, h: 844, mobile: true },
  ];
  for (const route of UI) {
    for (const combo of combos) {
      const ctx = await browser.newContext({
        viewport: { width: combo.w, height: combo.h }, isMobile: combo.mobile, hasTouch: combo.mobile,
        colorScheme: combo.scheme, locale: 'zh-TW', timezoneId: 'Asia/Taipei',
      });
      const page = await ctx.newPage();
      const errors = [];
      page.on('pageerror', e => errors.push(String(e.message).slice(0, 120)));
      const u = new URL(route.url, BASE); u.searchParams.set('harness-theme', combo.scheme); const target = u.href;
      try {
        await page.goto(target, { waitUntil: 'domcontentloaded', timeout: 20000 });
      } catch (e) { errors.push('goto:' + String(e.message).slice(0, 80)); }
      await page.waitForLoadState('networkidle', { timeout: 6000 }).catch(() => {});
      await page.waitForTimeout(900);
      const rec = { route: route.id, combo: combo.key, url: page.url(), errors };
      const ov = await page.evaluate(PROBE_OVERFLOW).catch(e => null);
      if (ov && ov.overflow) rec.overflow = { docW: ov.docW, vw: ov.vw, offenders: ov.offenders };
      const ct = await page.evaluate(PROBE_CONTRAST).catch(e => null);
      if (ct && ct.violations.length) rec.contrast = ct.violations.slice(0, 6);
      const nav = await page.evaluate(PROBE_NAV).catch(e => null);
      if (nav) rec.nav = nav;
      const shellMounted = await page.evaluate(() => !!document.querySelector('[data-workspace-content]') || !!document.documentElement.dataset.workspacePage).catch(() => false);
      rec.shellMounted = shellMounted;
      const title = await page.title().catch(() => '');
      rec.title = title;
      await page.screenshot({ path: path.join(OUT, 'shots', `${route.id}-${combo.key}.png`), fullPage: true }).catch(() => {});
      findings.push(rec);
      await ctx.close();
    }
  }
  fs.writeFileSync(path.join(OUT, 'findings.json'), JSON.stringify(findings, null, 1));
  // compact report
  const lines = [];
  for (const f of findings) {
    const issues = [];
    if (f.overflow) issues.push(`overflow(${f.overflow.docW}>${f.overflow.vw} @${(f.overflow.offenders[0] || {}).cls || (f.overflow.offenders[0] || {}).tag})`);
    if (f.contrast) issues.push(`contrast×${f.contrast.length}:${f.contrast[0].ratio} "${f.contrast[0].txt}"`);
    if (!f.shellMounted) issues.push('shell-not-mounted');
    if (f.errors.length) issues.push('jserr:' + f.errors[0].slice(0, 60));
    lines.push(`${f.route} [${f.combo}] ${issues.length ? issues.join(' | ') : 'ok'}`);
  }
  fs.writeFileSync(path.join(OUT, 'report.txt'), lines.join('\n'));
  console.log(lines.join('\n'));
  await browser.close();
})().catch(e => { console.error('HARNESS FAIL:', e); process.exit(1); });
