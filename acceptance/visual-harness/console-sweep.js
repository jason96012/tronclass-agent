const { chromium } = require('playwright-core');
const fs = require('fs');
const BASE = 'http://127.0.0.1:18999';
const ROUTES = JSON.parse(fs.readFileSync('/home/user/tronclass-agent/PROJECT/src/adapters/admin_web/static/workspace/routes.json', 'utf8'));
const PAGE_ROUTES = ROUTES.filter(r => r.url && r.url.startsWith('/admin') && !/[{*]/.test(r.url)
  && !['logout','oidc','proxy-entry','mock','entry','file-preview','file-office','file-download'].includes(r.id));

function classify(msg) {
  // Expected harness noise: API 503s and the fetch failures they cause.
  const t = String(msg.text && msg.text() || '');
  if (/Failed to load resource.*harness_no_api/.test(t)) return null;
  if (/harness_no_api/.test(t)) return null;
  if (/Failed to load resource: the server responded with a status of 503/.test(t)) return null;
  return t.slice(0, 200);
}

(async () => {
  const browser = await chromium.launch({ executablePath: '/tmp/chromium-manual', args: ['--no-sandbox','--no-zygote','--disable-gpu'] });
  const findings = [];
  for (const combo of [['desk', 1440, 900, false, 'light'], ['mob', 390, 844, true, 'dark']]) {
    const [label, w, h, mobile, theme] = combo;
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, isMobile: mobile, hasTouch: mobile, locale: 'zh-TW', colorScheme: theme });
    const page = await ctx.newPage();
    for (const r of PAGE_ROUTES) {
      const errors = [], pageErrors = [], failed = [];
      const onConsole = m => { const c = classify(m); if (m.type() === 'error' && c) errors.push(c); };
      const onPageError = e => pageErrors.push(String(e).slice(0, 200));
      const onReqFailed = q => { const u = q.url(); if (!u.includes('/admin/api/') && !u.includes('/admin/stock-api/')) failed.push(u.replace(BASE, '') + ' :: ' + (q.failure() && q.failure().errorText || '').slice(0, 60)); };
      page.on('console', onConsole); page.on('pageerror', onPageError); page.on('requestfailed', onReqFailed);
      try {
        await page.goto(BASE + r.url + '?harness-theme=' + theme, { waitUntil: 'domcontentloaded', timeout: 15000 });
        await page.waitForTimeout(1300);
      } catch (e) { errors.push('NAV-FAIL ' + String(e).slice(0, 80)); }
      page.off('console', onConsole); page.off('pageerror', onPageError); page.off('requestfailed', onReqFailed);
      if (errors.length || pageErrors.length || failed.length) {
        findings.push({ route: r.url, combo: label + '-' + theme, errors, pageErrors, failed });
        console.log('FINDING', r.url, label + '-' + theme, JSON.stringify({ errors, pageErrors, failed }));
      }
    }
    await ctx.close();
  }
  console.log('routes checked:', PAGE_ROUTES.length * 2, 'findings:', findings.length);
  fs.writeFileSync('out/console-sweep.json', JSON.stringify(findings, null, 1));
  await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });
