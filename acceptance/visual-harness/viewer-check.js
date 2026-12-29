/* viewer-check.js — permission-differentiated UI at the static layer.
   harness-viewer=1 injects data-admin=0 data-viewer=1 (as pages.rs does for a
   viewer session); admin-only affordances must disappear, admin routes must be
   filtered from the launcher catalog, and the viewer dashboard must still render. */
const { chromium } = require('playwright-core');
(async () => {
  const browser = await chromium.launch({ executablePath: '/tmp/chromium-manual', args: ['--no-sandbox','--no-zygote','--disable-gpu'] });
  const out = {};
  for (const kind of ['admin', 'viewer']) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-TW' });
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', e => errs.push(String(e).slice(0, 120)));
    await page.goto('http://127.0.0.1:18999/admin/dashboard' + (kind === 'viewer' ? '?harness-viewer=1' : ''), { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(1600);
    const info = await page.evaluate(() => ({
      admin: document.documentElement.dataset.admin,
      tabs: [...document.querySelectorAll('.tab[data-view]')].map(t => t.dataset.view),
      resetRollcallsShown: (() => { const el = document.getElementById('resetRollcalls'); return el ? getComputedStyle(el).display !== 'none' : null; })(),
      quickAddVisible: (() => { const el = document.getElementById('quickAddAccountBtn'); return el ? getComputedStyle(el).display !== 'none' : null; })(),
      promoteBtn: Boolean(document.getElementById('quickPromoteAdminBtn') && getComputedStyle(document.getElementById('quickPromoteAdminBtn')).display !== 'none'),
    }));
    // launcher palette: admin routes should be filtered for viewer
    await page.keyboard.press('/');
    await page.waitForTimeout(350);
    const palette = await page.evaluate(() => {
      const items = [...document.querySelectorAll('.tc-option')].map(o => o.textContent.trim());
      return { count: items.length, hasMaintenance: items.includes('系統維護'), hasSettings: items.includes('設定'), items: items.slice(0, 18) };
    });
    out[kind] = { info, palette, pageErrors: errs };
    await ctx.close();
  }
  console.log(JSON.stringify(out, null, 1));
  // assertions
  const a = out.admin, v = out.viewer;
  const checks = [
    ['viewer data-admin=0', v.info.admin === '0'],
    ['admin data-admin=1', a.info.admin === '1'],
    ['viewer: no resetRollcalls', v.info.resetRollcallsShown === false || v.info.resetRollcallsShown === null],
    ['admin: resetRollcalls visible or null', a.info.resetRollcallsShown !== false],
    ['viewer palette: no 系統維護', v.palette.hasMaintenance === false],
    ['admin palette: has 系統維護', a.palette.hasMaintenance === true],
    ['viewer: no pageerrors', v.pageErrors.length === 0],
    ['admin: no pageerrors', a.pageErrors.length === 0],
  ];
  let fail = 0;
  for (const [name, ok] of checks) { console.log((ok ? 'PASS' : 'FAIL') + ' ' + name); if (!ok) fail++; }
  console.log('SUMMARY: ' + (checks.length - fail) + '/' + checks.length);
  await browser.close();
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error('FATAL', e); process.exit(1); });
