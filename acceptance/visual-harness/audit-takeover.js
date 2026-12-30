/* audit-takeover.js — phase 6.4 closure audits
   A. mobile more panel: 16 link entries + containment + injected 4 + click nav
   B. STANDALONE_SHELL_BOUNCE_V1: loop / history / deep-link / post-login / viewer
   C. all page routes: visible content + nav state (not just title)
   D. !important scope: chrome-only styling must not leak to page links */
const { chromium } = require('playwright-core');
const fs = require('fs');
const BASE = 'http://127.0.0.1:18999';
const ROUTES = JSON.parse(fs.readFileSync('/home/user/tronclass-agent/PROJECT/src/adapters/admin_web/static/workspace/routes.json', 'utf8'));
const SKIP = new Set(['logout', 'oidc', 'proxy-entry', 'mock', 'file-download', 'file-preview', 'file-office', 'entry']);
const PAGE_ROUTES = ROUTES.filter(r => r.url && typeof r.url === 'string' && r.url.startsWith('/admin') && !/[{*]/.test(r.url) && !SKIP.has(r.id));
const findings = [];
const F = (name, ok, detail) => { if (!ok) findings.push({ name, detail }); console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail ? ' :: ' + JSON.stringify(detail) : '')); };

(async () => {
  const browser = await chromium.launch({ executablePath: '/tmp/chromium-manual', args: ['--no-sandbox','--no-zygote','--disable-gpu'] });

  /* ---------- A. mobile more panel ---------- */
  {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: 'zh-TW' });
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', e => errs.push(String(e).slice(0, 120)));
    await page.goto(BASE + '/admin/dashboard', { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(1800);
    await page.evaluate(() => document.getElementById('mobileMoreBtnFinalV2').click());
    await page.waitForTimeout(450);
    const menu = await page.evaluate(() => {
      const panel = document.getElementById('mobileMoreFinalV2');
      const links = panel ? [...panel.querySelectorAll('a')] : [];
      const injectedHidden = ['moreSharesFinalV2','moreLogsFinalV2','moreHealthFinalV2','moreRadarInputFinalV2'].map(id => {
        const el = document.getElementById(id);
        return { id, inPanel: !!el && !!el.closest('#mobileMoreFinalV2'), visible: !!el && el.getClientRects().length > 0, text: el && el.textContent.trim() };
      });
      return {
        panelVisible: panel && panel.classList.contains('visible'),
        linkCount: links.length,
        links: links.map(a => ({ id: a.id, href: a.getAttribute('href'), text: a.textContent.trim(), inPanel: !!a.closest('#mobileMoreFinalV2'), grid: !!a.closest('[data-shared-menu]') })),
        injectedHidden,
        buttons: panel ? [...panel.querySelectorAll('button')].map(b => b.textContent.trim()) : [],
      };
    });
    F('more-panel opens', menu.panelVisible === true);
    F('more-panel 16 link entries', menu.linkCount === 16, { count: menu.linkCount });
    F('all links inside panel+grid', menu.links.every(l => l.inPanel && l.grid));
    const want = { moreSharesFinalV2: '/admin/shares', moreLogsFinalV2: '/admin/logs', moreHealthFinalV2: '/admin/health', moreRadarInputFinalV2: '/admin/radar/input' };
    for (const inj of menu.injectedHidden) {
      F('injected:' + inj.id, inj.inPanel && inj.visible && inj.text && want[inj.id], inj);
    }
    F('logout+refresh buttons', menu.buttons.includes('登出') && menu.buttons.includes('重新整理'), menu.buttons);
    // click 連結管理 → bounce/mount to /admin/shares
    await page.evaluate(() => document.getElementById('moreSharesFinalV2').click());
    await page.waitForTimeout(2400);
    const afterNav = await page.evaluate(() => ({
      url: location.pathname, wsPage: document.documentElement.dataset.workspacePage || null,
      outlet: Boolean(document.querySelector('[data-tc6-outlet]')),
      bottomNav: Boolean(document.getElementById('mobileNavFinalV2')),
      panelClosed: (() => { const p = document.getElementById('mobileMoreFinalV2'); return !p || !p.classList.contains('visible'); })(),
    }));
    F('more-panel: shares click navigates+mounts', afterNav.url === '/admin/shares' && afterNav.wsPage === 'shares' && afterNav.outlet && afterNav.bottomNav && afterNav.panelClosed, afterNav);
    // radar input entry click
    await page.evaluate(() => document.getElementById('mobileMoreBtnFinalV2') && (document.getElementById('mobileNavFinalV2').querySelector('button:last-child') || document.getElementById('mobileMoreBtnFinalV2')).click());
    await page.waitForTimeout(400);
    const hasRadarInput = await page.evaluate(() => { const a = document.getElementById('moreRadarInputFinalV2'); return a && a.closest('#mobileMoreFinalV2') && a.getClientRects().length > 0; });
    F('radar-input entry reachable in panel', Boolean(hasRadarInput));
    await page.evaluate(() => document.getElementById('moreRadarInputFinalV2').click());
    await page.waitForTimeout(2400);
    const rIn = await page.evaluate(() => ({ url: location.pathname, wsPage: document.documentElement.dataset.workspacePage || null }));
    F('radar-input click mounts', rIn.url === '/admin/radar/input' && rIn.wsPage === 'radar-input', rIn);
    F('mobile no pageerrors (admin)', errs.length === 0, errs.slice(0, 3));
    // viewer: admin entries absent
    const vpage = await ctx.newPage();
    await vpage.goto(BASE + '/admin/dashboard?harness-viewer=1', { waitUntil: 'domcontentloaded' });
    await vpage.waitForTimeout(1800);
    const vmenu = await vpage.evaluate(() => {
      document.getElementById('mobileMoreBtnFinalV2') && document.getElementById('mobileMoreBtnFinalV2').click();
      return new Promise(res => setTimeout(() => {
        const panel = document.getElementById('mobileMoreFinalV2');
        const ids = panel ? [...panel.querySelectorAll('a')].map(a => a.id) : [];
        res({ count: ids.length, adminIds: ids.filter(i => ['moreActivityFinalV2','moreBlacklistFinalV2','moreSuspensionsV1','moreRadarFinalV2','moreMaintFinalV2','moreSharesFinalV2','moreLogsFinalV2','moreHealthFinalV2','moreRadarInputFinalV2'].includes(i)) });
      }, 450));
    });
    F('viewer: admin entries filtered', vmenu.adminIds.length === 0 && vmenu.count > 0, vmenu);
    await ctx.close();
  }

  /* ---------- B. bounce: loop/history/deep-link/post-login ---------- */
  {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-TW' });
    const page = await ctx.newPage();
    // deep link with query
    await page.goto(BASE + '/admin/rest-days?harness-theme=dark&x=1', { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(2400);
    const land = await page.evaluate(() => ({ url: location.pathname + location.search, wsPage: document.documentElement.dataset.workspacePage || null, outlet: Boolean(document.querySelector('[data-tc6-outlet]')), hostViewsHidden: [...document.querySelectorAll('.protected > .view')].every(v => getComputedStyle(v).display === 'none') }));
    F('bounce lands mounted with query', land.url === '/admin/rest-days?harness-theme=dark&x=1' && land.wsPage === 'rest-days' && land.outlet && land.hostViewsHidden, land);
    // history shape: back → host, forward → rest-days, and no immediate re-bounce
    await page.goBack(); await page.waitForTimeout(700);
    const back = await page.evaluate(() => ({ url: location.pathname, wsPage: document.documentElement.dataset.workspacePage || null }));
    F('bounce back → host doc', back.url === '/admin/dashboard' && back.wsPage === null, back);
    await page.goForward(); await page.waitForTimeout(900);
    const fwd = await page.evaluate(() => ({ url: location.pathname, wsPage: document.documentElement.dataset.workspacePage || null }));
    F('bounce forward → rest-days (no loop)', fwd.url === '/admin/rest-days' && fwd.wsPage === 'rest-days', fwd);
    await page.waitForTimeout(1200);
    const stable = await page.evaluate(() => ({ url: location.pathname, wsPage: document.documentElement.dataset.workspacePage || null }));
    F('no re-bounce after settle', stable.url === '/admin/rest-days' && stable.wsPage === 'rest-days', stable);
    // reload mounted page stays mounted
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(2400);
    const rel = await page.evaluate(() => ({ url: location.pathname, wsPage: document.documentElement.dataset.workspacePage || null, outlet: Boolean(document.querySelector('[data-tc6-outlet]')) }));
    F('refresh mounted stays mounted', rel.url === '/admin/rest-days' && rel.wsPage === 'rest-days' && rel.outlet, rel);
    // login-entry doc must not bounce nor stash mount-on-load
    const lp = await ctx.newPage();
    await lp.goto(BASE + '/admin', { waitUntil: 'domcontentloaded' });
    await lp.waitForTimeout(1200);
    const entry = await lp.evaluate(() => ({ url: location.pathname, stashed: sessionStorage.getItem('tc6.mount-on-load'), auth: document.documentElement.dataset.auth, loginCard: Boolean(document.querySelector('#animatedLoginForm, .animated-login-card')) }));
    F('entry doc: no bounce/no stash', entry.url === '/admin' && entry.stashed === null && entry.loginCard, entry);
    await lp.close();
    await ctx.close();
  }

  /* ---------- C. every page route: visible content + nav state ---------- */
  {
    for (const mob of [false, true]) {
      const ctx = await browser.newContext({ viewport: mob ? { width: 390, height: 844 } : { width: 1440, height: 900 }, isMobile: mob, hasTouch: mob, locale: 'zh-TW' });
      const page = await ctx.newPage();
      const errs = [];
      page.on('pageerror', e => errs.push(String(e).slice(0, 100)));
      for (const r of PAGE_ROUTES) {
        try {
          await page.goto(BASE + r.url, { waitUntil: 'domcontentloaded', timeout: 15000 });
          /* bounce = two doc loads + mount; poll instead of fixed sleeps */
          await page.waitForFunction(() =>
            Boolean(document.querySelector('[aria-current="page"]'))
            || Boolean(document.querySelector('#animatedLoginForm, .animated-login-card')),
            null, { timeout: 7000 }).catch(() => {});
          await page.waitForTimeout(700); // factory settle
          const st = await page.evaluate((expect) => {
            const outlet = document.querySelector('[data-tc6-outlet]');
            const mounted = document.documentElement.dataset.workspacePage || null;
            const main = document.querySelector('main');
            const scope = (mounted && outlet) ? outlet : main;
            let textLen = 0;
            if (scope) {
              const w = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT);
              let n; const view = document.createElement('div');
              while ((n = w.nextNode())) {
                const el = n.parentElement;
                if (!el) continue;
                const cs = getComputedStyle(el);
                if (cs.display !== 'none' && cs.visibility !== 'hidden') textLen += (n.textContent || '').trim().length;
              }
            }
            const aria = document.querySelector('[aria-current="page"]');
            const outletErr = outlet && outlet.dataset.state === 'error';
            return {
              url: location.pathname,
              mounted,
              outletErr: Boolean(outletErr),
              textLen,
              ariaText: aria ? aria.textContent.trim().slice(0, 12) : null,
              bottomNav: Boolean(document.getElementById('mobileNavFinalV2')),
              rail: Boolean(document.querySelector('nav.tabs')),
              title: document.title.slice(0, 24),
              login: Boolean(document.querySelector('#animatedLoginForm, .animated-login-card')),
            };
          }, r);
          const shellExpected = ROUTES.find(x => x.id === r.id && x.shell === true);
          const isHostHash = r.url === '/admin' || r.url === '/admin/dashboard';
          if (st.login) { F('C:' + r.url + (mob ? '[m]' : '') + ' login-page shape', true); continue; }
          if (shellExpected) F('C:' + r.url + (mob ? '[m]' : '') + ' shell-mounted', st.mounted === r.id && !st.outletErr && st.textLen > 20, { mounted: st.mounted, err: st.outletErr, len: st.textLen });
          else if (isHostHash) F('C:' + r.url + (mob ? '[m]' : '') + ' host view', !st.outletErr && st.textLen > 20, { len: st.textLen, err: st.outletErr });
          else F('C:' + r.url + (mob ? '[m]' : '') + ' standalone content', st.textLen > 20 && !st.outletErr, { len: st.textLen, mounted: st.mounted });
          // nav state: aria-current must appear (atomic poll — markActive rebuilds
          // crumbs synchronously, so a two-step sample can race the rebuild)
          if (!st.login && !isHostHash) {
            let diag = st.ariaText;
            if (!st.ariaText) {
              const appeared = await page.waitForFunction(
                () => document.querySelector('[aria-current="page"]'),
                null, { timeout: 4000 },
              ).then(() => true).catch(() => false);
              diag = appeared ? 'appeared-after-poll' : await page.evaluate(() => ({
                mounted: document.documentElement.dataset.workspacePage || null,
                crumbs: [...document.querySelectorAll('.tc6-breadcrumb a, .tc6-breadcrumb span')].map(e => e.tagName + ':' + e.textContent.trim() + ':' + (e.getAttribute('aria-current') || '-')),
                anyAriaAll: [...document.querySelectorAll('[aria-current]')].map(e => e.tagName + ':' + (e.getAttribute('aria-current'))),
              })).catch(e => String(e).slice(0, 100));
            }
            F('C:' + r.url + (mob ? '[m]' : '') + ' aria-current present', Boolean(st.ariaText) || diag === 'appeared-after-poll', diag);
          }
          if (mob && shellExpected) F('C:' + r.url + '[m] bottom-nav', st.bottomNav);
        } catch (e) {
          F('C:' + r.url + (mob ? '[m]' : '') + ' LOAD', false, String(e).slice(0, 80));
        }
      }
      F('C: no pageerrors ' + (mob ? 'mobile' : 'desktop'), errs.length === 0, errs.slice(0, 4));
      await ctx.close();
    }
  }

  /* ---------- D. !important scope: chrome styles must not leak ---------- */
  {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-TW', colorScheme: 'dark' });
    const page = await ctx.newPage();
    await page.goto(BASE + '/admin/rest-days?harness-theme=dark', { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(2400);
    const leak = await page.evaluate(() => {
      const probe = [];
      const a = [...document.querySelectorAll('[data-tc6-outlet] a, [data-tc6-outlet] button')].filter(el => el.getClientRects().length && !el.closest('.tc6-page-head')).slice(0, 6);
      for (const el of a) probe.push({ cls: String(el.className).slice(0, 20), color: getComputedStyle(el).color });
      const toastProbe = (() => { const t = document.querySelector('.toast'); return t && t.getClientRects().length ? getComputedStyle(t).color : null; })();
      return { pageLinks: probe, toastColor: toastProbe, backLeak: [...document.querySelectorAll('a.tc6-back')].length };
    });
    F('D: chrome back-link count small (chrome only)', leak.backLeak <= 1, leak.backLeak);
    F('D: page links not forced to chrome indigo', leak.pageLinks.every(l => l.color !== 'rgb(195, 186, 255)'), leak.pageLinks);
    /* contrast-based: resolve toast ink vs its (composited) background */
    const toastRatio = await page.evaluate(() => {
      const t = [...document.querySelectorAll('.toast')].find(x => x.getClientRects().length);
      if (!t) return null;
      const lum = (rgbStr) => {
        const m = rgbStr.match(/[\d.]+/g).map(Number);
        const a = rgbStr.includes('rgba') ? (m[3] ?? 1) : 1;
        const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
        return [0.2126 * f(m[0]), 0.7152 * f(m[1]), 0.0722 * f(m[2]), a];
      };
      const page_bg = getComputedStyle(document.body).backgroundColor;
      const tb = lum(getComputedStyle(t).backgroundColor), pb = lum(page_bg);
      const comp = tb[3] >= 1 ? tb.slice(0, 3) : tb.slice(0, 3).map((c, i) => c * tb[3] + pb[i] * (1 - tb[3]));
      const L = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
      const ink = lum(getComputedStyle(t).color).slice(0, 3);
      const l1 = L(comp), l2 = L(ink);
      return { ratio: ((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)), color: getComputedStyle(t).color, bg: getComputedStyle(t).backgroundColor };
    });
    F('D: visible toast ink contrast >=4.5', toastRatio === null || toastRatio.ratio >= 4.5, toastRatio);
    await ctx.close();
  }

  console.log('\nAUDIT SUMMARY: ' + findings.length + ' failures');
  fs.writeFileSync('out/audit-takeover.json', JSON.stringify(findings, null, 1));
  await browser.close();
  process.exit(0);
})().catch(e => { console.error('FATAL', e); process.exit(1); });
