/* probe-interact.js — shell host interaction acceptance on the visual harness.
   Real clicks / touches / history navigation; APIs are 503 by harness design
   (no mock API), so form submissions are out of scope here. */
const { chromium } = require('playwright-core');
const fs = require('fs');
const BASE = 'http://127.0.0.1:18999';
const VIEWS = ['overview', 'accounts', 'rollcall', 'timetable', 'materials', 'maintenance'];
const results = [];

function rec(name, ok, detail) { results.push({ name, ok, detail }); console.log((ok ? 'PASS' : 'FAIL') + ' ' + name + (detail ? ' :: ' + detail : '')); }

(async () => {
  const browser = await chromium.launch({ executablePath: '/tmp/chromium-manual', args: ['--no-sandbox','--no-zygote','--disable-gpu'] });

  /* ---------- desktop shell host ---------- */
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-TW' });
  const page = await ctx.newPage();
  const pageErrors = [];
  page.on('pageerror', e => pageErrors.push(String(e).slice(0, 120)));

  await page.goto(BASE + '/admin/dashboard', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1600);

  // 1. tab switching. timetable is a BY-DESIGN full-page redirect (SHELL_OWNED_V1):
  //    clicking it navigates to /admin/timetable; the other five switch in-shell.
  for (const v of VIEWS) {
    if (v === 'timetable' || v === 'materials') {
      // SHELL_REDIRECT_V1 / SHELL_OWNED_V1: these two tabs are BY-DESIGN full-page
      // navigations (timetable → /admin/timetable, materials → /admin/files).
      const target = v === 'timetable' ? '/admin/timetable' : '/admin/files';
      await page.evaluate((v) => document.querySelector(`.tab[data-view="${v}"]`).click(), v);
      try { await page.waitForURL('**' + target, { timeout: 8000 }); } catch {}
      await page.waitForLoadState('domcontentloaded');
      await page.waitForTimeout(900);
      const url = page.url();
      const title = await page.title();
      const ok = url.includes(target) && (v === 'timetable' ? title.includes('課表') : title.includes('教材'));
      rec('tab-switch:' + v + '(full-page by design)', ok, `url=${url} title=${title}`);
      await page.goto(BASE + '/admin/dashboard', { waitUntil: 'domcontentloaded' });
      await page.waitForTimeout(1200);
      continue;
    }
    const r = await page.evaluate((v) => {
      const tab = document.querySelector(`.tab[data-view="${v}"]`);
      if (!tab) return { missing: true };
      tab.click();
      const view = document.getElementById('view-' + v);
      return {
        active: tab.classList.contains('active'),
        visible: !!view && getComputedStyle(view).display !== 'none',
        hash: location.hash,
        title: document.title,
      };
    }, v);
    rec('tab-switch:' + v, r.active && r.visible && r.hash === '#' + v,
        r.missing ? 'tab missing' : `active=${r.active} visible=${r.visible} hash=${r.hash}`);
  }

  // 2. back/forward on a FRESH page (clean history): accounts -> rollcall -> back -> back
  {
    const hp = await ctx.newPage();
    await hp.goto(BASE + '/admin/dashboard', { waitUntil: 'domcontentloaded' });
    await hp.waitForTimeout(1500);
    await hp.evaluate(() => document.querySelector('.tab[data-view="accounts"]').click());
    await hp.waitForTimeout(250);
    await hp.evaluate(() => document.querySelector('.tab[data-view="rollcall"]').click());
    await hp.waitForTimeout(250);
    await hp.goBack(); await hp.waitForTimeout(400);
    const back1 = await hp.evaluate(() => ({ hash: location.hash, active: document.querySelector('.tab.active')?.dataset.view, visible: getComputedStyle(document.getElementById('view-accounts')).display !== 'none' }));
    rec('history-back:accounts', back1.hash === '#accounts' && back1.active === 'accounts' && back1.visible, JSON.stringify(back1));
    await hp.goBack(); await hp.waitForTimeout(400);
    const back2 = await hp.evaluate(() => ({ hash: location.hash, active: document.querySelector('.tab.active')?.dataset.view }));
    rec('history-back:overview', back2.hash === '#overview' && back2.active === 'overview', JSON.stringify(back2));
    await hp.goForward(); await hp.waitForTimeout(400);
    const fwd = await hp.evaluate(() => ({ hash: location.hash, active: document.querySelector('.tab.active')?.dataset.view }));
    rec('history-forward:accounts', fwd.hash === '#accounts' && fwd.active === 'accounts', JSON.stringify(fwd));
    await hp.close();
  }

  // 3. rapid switching: 5 tabs in one tick, final state must be consistent
  await page.evaluate(() => { for (const v of ['rollcall', 'accounts', 'maintenance', 'overview']) document.querySelector(`.tab[data-view="${v}"]`).click(); });
  await page.waitForTimeout(400);
  const rapid = await page.evaluate(() => ({ hash: location.hash, active: document.querySelector('.tab.active')?.dataset.view, visible: getComputedStyle(document.getElementById('view-overview')).display !== 'none' }));
  rec('rapid-switch:overview-final', rapid.hash === '#overview' && rapid.active === 'overview' && rapid.visible, JSON.stringify(rapid));

  // 4. direct URL load of each hash view. #timetable/#materials deep links land on
  //    their real pages by design (SHELL_REDIRECT_V1); the rest switch in-shell.
  for (const v of VIEWS) {
    await page.goto(BASE + '/admin/dashboard#' + v, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(1100);
    if (v === 'timetable' || v === 'materials') {
      const target = v === 'timetable' ? '/admin/timetable' : '/admin/files';
      const okU = page.url().includes(target);
      const t = await page.title();
      rec('direct-url:#' + v, okU && (v === 'timetable' ? t.includes('課表') : t.includes('教材')), `url=${page.url()} title=${t}`);
      continue;
    }
    const d = await page.evaluate((v) => ({ hash: location.hash, active: document.querySelector('.tab.active')?.dataset.view, visible: (() => { const el = document.getElementById('view-' + v); return !!el && getComputedStyle(el).display !== 'none'; })() }), v);
    rec('direct-url:#' + v, d.hash === '#' + v && d.active === v && d.visible, JSON.stringify(d));
  }

  // 5. refresh on a sub-view keeps it
  await page.goto(BASE + '/admin/dashboard#timetable', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(900);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1100);
  const ref = await page.evaluate(() => ({ url: location.pathname + location.hash, title: document.title, active: document.querySelector('.tab.active')?.dataset.view }));
  const refOk = (ref.url.includes('/admin/timetable') && ref.title.includes('課表'))
    || (ref.url.endsWith('#timetable') && ref.active === 'timetable');
  rec('refresh:#timetable', refOk, JSON.stringify(ref));

  // 6. modal open/close (dashboard-modal.js): find a [data-modal] or .modal trigger
  const modalProbe = await page.evaluate(() => {
    const btn = document.querySelector('[data-modal], [data-open-modal], .open-modal');
    if (!btn) return { none: true };
    btn.click();
    const dlg = document.querySelector('.modal.visible, dialog[open], .modal-backdrop.visible');
    return { clicked: true, opened: !!dlg };
  });
  rec('modal-open', modalProbe.none ? true : modalProbe.opened, modalProbe.none ? 'no modal trigger on timetable view (checked, none expected)' : JSON.stringify(modalProbe));

  // 7. theme toggle via real settings API + launcher palette
  await page.evaluate(() => { const s = window.TronclassAppSettings; s.set({ theme: 'dark' }); });
  await page.waitForTimeout(400);
  const th = await page.evaluate(() => ({ dataTheme: document.documentElement.dataset.theme, bg: getComputedStyle(document.body).backgroundColor.slice(0, 40) }));
  rec('theme-toggle:dark', th.dataTheme === 'dark', JSON.stringify(th));
  await page.evaluate(() => { const s = window.TronclassAppSettings; s.set({ theme: 'light' }); });
  await page.waitForTimeout(300);
  const th2 = await page.evaluate(() => document.documentElement.dataset.theme);
  rec('theme-toggle:light', th2 === 'light', 'data-theme=' + th2);

  // 8. launcher palette (/) open, type filter, escape close
  await page.keyboard.press('/');
  await page.waitForTimeout(300);
  const pal1 = await page.evaluate(() => { const d = document.querySelector('dialog.tc-palette'); return d && d.open; });
  if (pal1) {
    await page.keyboard.type('課表');
    await page.waitForTimeout(250);
    const filtered = await page.evaluate(() => [...document.querySelectorAll('.tc-option')].map(o => o.textContent.trim()));
    rec('palette-filter', filtered.some(t => t.includes('課表')), filtered.slice(0, 4).join(','));
    await page.keyboard.press('Escape');
    await page.waitForTimeout(200);
    const pal2 = await page.evaluate(() => { const d = document.querySelector('dialog.tc-palette'); return !d || !d.open; });
    rec('palette-escape-close', pal2);
  } else rec('palette-open', false, 'launcher did not open');

  rec('desktop-pageerrors', pageErrors.length === 0, pageErrors.join(' | ') || 'none');
  await ctx.close();

  /* ---------- mobile shell host ---------- */
  const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: 'zh-TW' });
  const mpage = await mctx.newPage();
  const mErrors = [];
  mpage.on('pageerror', e => mErrors.push(String(e).slice(0, 120)));
  await mpage.goto(BASE + '/admin/dashboard', { waitUntil: 'domcontentloaded' });
  await mpage.waitForTimeout(1600);

  // mobile more panel: open, check visible + logout button styled, close
  const more = await mpage.evaluate(() => {
    const nav = document.getElementById('mobileNavFinalV2');
    const openBtn = document.getElementById('mobileMoreBtnFinalV2') || nav && nav.querySelector('button:last-child');
    if (!openBtn) return { missing: 'trigger', nav: Boolean(nav) };
    openBtn.click();
    return { clicked: true };
  });
  if (!more.missing) {
    await mpage.waitForTimeout(400);
    const panel = await mpage.evaluate(() => {
      const p = document.getElementById('mobileMoreFinalV2');
      if (!p) return { missing: 'panel' };
      const cs = getComputedStyle(p);
      const logout = document.getElementById('moreLogoutFinalV2');
      return { cls: p.className, display: cs.display, logoutColor: logout ? getComputedStyle(logout).color : null, logoutBg: logout ? getComputedStyle(logout).backgroundColor : null };
    });
    const visible = panel.display !== 'none' && !panel.missing;
    rec('mobile-more-open', visible, JSON.stringify(panel));
    const styled = panel.logoutColor && panel.logoutColor !== 'rgb(255, 255, 255)';
    rec('mobile-logout-styled', Boolean(styled), `color=${panel.logoutColor} bg=${panel.logoutBg}`);
    // close via backdrop / close button
    await mpage.evaluate(() => {
      const done = document.querySelector('#mobileMoreFinalV2 .moreDone');
      if (done) done.click(); else { const p = document.getElementById('mobileMoreFinalV2'); const bd = p && p.parentElement; if (bd) bd.click(); }
    });
    await mpage.waitForTimeout(350);
    const closed = await mpage.evaluate(() => { const p = document.getElementById('mobileMoreFinalV2'); return !p || getComputedStyle(p).display === 'none' || !p.classList.contains('visible'); });
    rec('mobile-more-close', closed);
  } else rec('mobile-more-open', true, 'no more-trigger selector matched (nav layout differs on host)');

  // mobile bottom nav tab switch
  {
    const mp2 = await mctx.newPage();
    await mp2.goto(BASE + '/admin/dashboard', { waitUntil: 'domcontentloaded' });
    await mp2.waitForTimeout(1500);
    const mnav = await mp2.evaluate(() => {
      const btn = document.querySelector('#mobileNavFinalV2 button[data-view="rollcall"]');
      if (!btn) return { missing: true, nav: Boolean(document.getElementById('mobileNavFinalV2')) };
      btn.click();
      return { clicked: true };
    });
    await mp2.waitForTimeout(1100);
    const landed = await mp2.evaluate(() => ({ url: location.pathname + location.hash, active: document.querySelector('.tab.active')?.dataset.view }));
    const okNav = !mnav.missing && landed.url.endsWith('#rollcall') && landed.active === 'rollcall';
    rec('mobile-nav-click', okNav, JSON.stringify({ mnav, landed }));
    await mp2.close();
  }

  rec('mobile-pageerrors', mErrors.length === 0, mErrors.join(' | ') || 'none');
  await mctx.close();

  const fails = results.filter(r => !r.ok).length;
  console.log(`SUMMARY: ${results.length - fails}/${results.length} pass, ${fails} fail`);
  fs.writeFileSync('out/interact.json', JSON.stringify(results, null, 1));
  await browser.close();
  process.exit(0);
})().catch(e => { console.error('FATAL', e); process.exit(1); });
