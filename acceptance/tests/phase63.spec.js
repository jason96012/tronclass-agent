// Phase 6.3 deep acceptance — extends p0.spec.js (which stays untouched) with:
//   1. Per-route VISUAL audit: horizontal overflow, document title, sidebar
//      selection state, text contrast, tap targets — desktop light/dark + mobile.
//   2. Role matrix: admin / regular handler / read-only viewer through real UI logins.
//   3. Data states through REAL writes: empty → seeded via UI form (suspensions
//      with 200-char CJK+emoji reason) → bulk via real CSRF'd API (blacklist),
//      never fixtures, never interception.
//   4. Navigation stress: rapid sidebar switching, back/forward, reload, direct URL.
//   5. Error surfaces: invalid share token, invalid file id, unknown route (404).
// Everything runs against the real Rust release binary over real HTTP.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const BASE = process.env.P0_BASE || 'http://127.0.0.1:18999';
const ORIGIN = new URL(BASE).origin;
const ROOT = path.join(__dirname, '..', '..');
const EVIDENCE_DIR = path.join(ROOT, 'p0-report', 'p63-evidence');
const SHOTS_DIR = path.join(ROOT, 'p0-shots');
fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
fs.mkdirSync(SHOTS_DIR, { recursive: true });

const DASH_PASS = process.env.P0_DASH_PASS || 'TestDash!9999';
const ADMIN_ACC = { id: process.env.P0_ADMIN_USER || 'admin_test', pass: process.env.P0_ADMIN_PASS || 'testadminpass' };
const USER_ACC = { id: process.env.P0_USER_USER || 'user_test', pass: process.env.P0_USER_PASS || 'testuserpass' };
const VIEWER_ACC = { id: process.env.P0_VIEWER_USER || 'viewer_test', pass: process.env.P0_VIEWER_PASS || 'testviewerpass' };

const ROUTES = JSON.parse(
  fs.readFileSync(path.join(ROOT, 'PROJECT/src/adapters/admin_web/static/workspace/routes.json'), 'utf8')
);

// API-endpoint / passthrough routes have no visual surface to audit.
const NO_VISUAL = new Set([
  'file-preview', 'file-office', 'file-download', 'oidc', 'proxy-entry', 'proxy',
  'proxy-course', 'proxy-upload', 'proxy-bulletins', 'proxy-bulletins-desc', 'logout',
]);
// Condition-triggered pages without a direct URL (p0 covers them).
const NO_DIRECT_URL = new Set(['blocked', 'geo-blocked', 'hosting-blocked']);
// Public / no-session pages (audited in a fresh context).
const PUB_IDS = new Set(['landing', 'entry', 'share-public', 'share-unlock', 'office-public', 'scanner', 'number', 'radar-tool']);
// Dashboard hash views / aliases render their final target; map for expectations.
const FINAL_OF = {
  'timetable-view': 'timetable', 'materials-view': 'files', 'dashboard': 'overview',
  'me': 'overview', 'mock': 'overview', 'homework-alias': 'homework',
};

const UI_ROUTES = ROUTES.filter(r => r.url && !NO_VISUAL.has(r.id) && !NO_DIRECT_URL.has(r.id));

function writeEvidence(id, data) {
  fs.writeFileSync(path.join(EVIDENCE_DIR, `${id}.json`), JSON.stringify(data, null, 2));
}
function attachCollectors(page) {
  const bucket = {
    consoleErrors: [], cspViolations: [], pageErrors: [],
    failedRequests: [], badResponses: [], mimeErrors: [], clientLog: [],
  };
  page.on('console', (msg) => {
    const text = msg.text();
    if (/Content Security Policy|violates the following|Refused to (execute|load|apply)/.test(text)) {
      bucket.cspViolations.push(text.slice(0, 500));
    } else if (msg.type() === 'error') bucket.consoleErrors.push(text.slice(0, 500));
  });
  page.on('pageerror', (err) => bucket.pageErrors.push(String(err && err.message || err).slice(0, 500)));
  page.on('requestfailed', (req) => {
    if (!isSameOrigin(req.url())) return;
    const errText = (req.failure() && req.failure().errorText) || '';
    if (errText.includes('ERR_ABORTED')) return;
    bucket.failedRequests.push({ url: req.url().slice(0, 240), resourceType: req.resourceType(), error: errText });
  });
  page.on('response', async (res) => {
    const url = res.url();
    if (!isSameOrigin(url)) return;
    const status = res.status();
    const resourceType = res.request().resourceType();
    const ct = (res.headers()['content-type'] || '').toLowerCase();
    const p = pathnameOf(url);
    if (url.includes('/admin/api/client-log')) bucket.clientLog.push({ status, method: res.request().method() });
    if (p.endsWith('.js') && !ct.includes('javascript') && status < 400) {
      bucket.mimeErrors.push({ url: url.slice(0, 240), status, contentType: ct, expected: 'javascript' });
    } else if (p.endsWith('.css') && !ct.includes('text/css') && status < 400) {
      bucket.mimeErrors.push({ url: url.slice(0, 240), status, contentType: ct, expected: 'text/css' });
    }
    if (status >= 400 && !url.includes('/admin/api/client-log')) {
      bucket.badResponses.push({ url: url.slice(0, 240), status, resourceType, contentType: ct });
    }
  });
  return bucket;
}
function isSameOrigin(url) { try { return new URL(url).origin === ORIGIN; } catch { return false; } }
function pathnameOf(url) { try { return new URL(url).pathname; } catch { return url; } }

const HARD_CONSOLE_RE = /頁面資源載入失敗|Refused to|SyntaxError|TypeError|ReferenceError|Cannot read properties|is not defined|Content Security Policy|violates the following Content Security/;
const FAIL_TEXT_RE = /頁面資源載入失敗|頁面模組未就緒|此頁面尚未提供 shell 內容區|無法載入頁面（網路|讀取頁面內容失敗/;
// Pages whose data comes from the (unreachable-with-test-creds) school upstream:
// their API 4xx/5xx responses are the documented BLOCKED dimension, not UI defects.
const UPSTREAM_DATA = new Set(['timetable', 'timetable-view', 'homework', 'homework-alias', 'bulletins', 'credits', 'files', 'materials-view', 'ai']);

function gateFailures(bucket, { allowFetchBad = false, allowDocumentBad = false } = {}) {
  const fails = [];
  for (const e of bucket.pageErrors) fails.push(`unhandled JS error: ${e}`);
  for (const e of bucket.cspViolations) fails.push(`CSP violation: ${e.slice(0, 220)}`);
  for (const e of bucket.consoleErrors) if (HARD_CONSOLE_RE.test(e)) fails.push(`console error: ${e.slice(0, 220)}`);
  for (const m of bucket.mimeErrors) fails.push(`MIME mismatch: ${m.url} status=${m.status} ct=${m.contentType}`);
  for (const f of bucket.failedRequests) fails.push(`request failed: ${f.resourceType} ${f.url} ${f.error}`);
  for (const b of bucket.badResponses) {
    if (b.url.includes('/admin/api/client-log')) continue;
    if (['script', 'style', 'font', 'image', 'media'].includes(b.resourceType)) {
      fails.push(`bad resource response: ${b.status} ${b.resourceType} ${b.url}`);
    } else if (b.resourceType === 'document' && !allowDocumentBad) {
      fails.push(`bad document response: ${b.status} ${b.url}`);
    } else if ((b.resourceType === 'fetch' || b.resourceType === 'xhr') && !allowFetchBad) {
      fails.push(`bad API response: ${b.status} ${b.resourceType} ${b.url}`);
    }
  }
  for (const c of bucket.clientLog) {
    if (c.status >= 400) fails.push(`client-log ${c.method} -> ${c.status}`);
  }
  return fails;
}

async function settle(page, ms = 800) {
  await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(ms);
}
async function bodyText(page) {
  return page.locator('body').innerText({ timeout: 5000 }).catch(() => '');
}
async function pollVisibleText(page, keywords, timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  let last = '';
  while (Date.now() < deadline) {
    last = await bodyText(page);
    if (keywords.some((k) => last.includes(k)) && !FAIL_TEXT_RE.test(last)) return { ok: true, text: last };
    await page.waitForTimeout(400);
  }
  return { ok: false, text: last };
}
async function shot(page, name) {
  const file = path.join(SHOTS_DIR, name);
  await page.screenshot({ path: file, fullPage: true }).catch(() => {});
  return path.basename(file);
}

// ---- in-page audit probes ----------------------------------------------------
const PROBE_OVERFLOW = () => {
  const vw = document.documentElement.clientWidth;
  const sc = document.scrollingElement || document.documentElement;
  const docW = sc.scrollWidth;
  const offenders = [];
  if (docW > vw + 2) {
    for (const el of document.body.querySelectorAll('*')) {
      if (offenders.length >= 10) break;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (r.right > vw + 2 || r.left < -2) {
        offenders.push({
          tag: el.tagName.toLowerCase(), id: el.id || '',
          cls: String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className).slice(0, 70),
          left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width),
          text: (el.textContent || '').trim().slice(0, 40),
        });
      }
    }
  }
  return { vw, docW, overflow: docW > vw + 2, offenders };
};

const PROBE_CONTRAST = () => {
  function parseColor(s) {
    const m = s && s.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[,\s\/]+/).filter(Boolean).map(Number);
    if (p.length < 3) return null;
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  function blend(fg, bg) {
    const a = fg.a == null ? 1 : fg.a;
    return {
      r: fg.r * a + bg.r * (1 - a), g: fg.g * a + bg.g * (1 - a), b: fg.b * a + bg.b * (1 - a),
    };
  }
  function lum(c) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function ratio(a, b) {
    const l1 = lum(a); const l2 = lum(b);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  function bgOf(el) {
    let node = el;
    while (node && node.nodeType === 1) {
      const cs = getComputedStyle(node);
      const bg = parseColor(cs.backgroundColor);
      if (bg && (bg.a == null || bg.a > 0.85)) return bg;
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return null; // unknown bg: skip
      node = node.parentElement;
    }
    return { r: 253, g: 253, b: 254, a: 1 };
  }
  const violations = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n = 0;
  while (walker.nextNode() && n < 600 && violations.length < 40) {
    const txt = walker.currentNode.textContent.trim();
    if (!txt) continue;
    const el = walker.currentNode.parentElement;
    if (!el) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const fg = parseColor(cs.color);
    if (!fg) continue;
    const bg = bgOf(el);
    if (!bg) continue;
    const eff = blend(fg, bg);
    const rr = ratio(eff, bg);
    const px = parseFloat(cs.fontSize) || 16;
    const weight = parseInt(cs.fontWeight) || 400;
    const large = px >= 24 || (px >= 18.66 && weight >= 700);
    const need = large ? 3 : 4.5;
    if (rr < need - 0.02) {
      violations.push({
        txt: txt.slice(0, 36), cls: String(el.className).slice(0, 60), px,
        weight, ratio: Math.round(rr * 100) / 100, need,
      });
    }
    n++;
  }
  return { checked: n, violations };
};

const PROBE_NAV_STATE = () => ({
  url: location.pathname + location.hash,
  currents: [...document.querySelectorAll('[aria-current="page"]')]
    .map((e) => ({ tag: e.tagName.toLowerCase(), href: e.getAttribute('href') || '', view: (e.dataset && e.dataset.view) || '', text: (e.textContent || '').trim().slice(0, 24) })),
});

const PROBE_TAP_TARGETS = () => {
  const offenders = [];
  const sel = 'aside.sidebar a, aside.sidebar button, .mobile-nav a, .mobile-nav button, #mobileNavFinalV2 a, #mobileNavFinalV2 button';
  for (const el of document.querySelectorAll(sel)) {
    if (offenders.length >= 12) break;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.height < 39 || r.width < 39) {
      offenders.push({
        tag: el.tagName.toLowerCase(), cls: String(el.className).slice(0, 60), text: (el.textContent || '').trim().slice(0, 20),
        w: Math.round(r.width), h: Math.round(r.height),
      });
    }
  }
  return offenders;
};

// ---- route navigation with redirect awareness ---------------------------------
async function openRoute(page, route) {
  await page.goto(route.url, { waitUntil: 'domcontentloaded', timeout: 30000 }).catch(() => {});
  await settle(page);
  const finalId = FINAL_OF[route.id] || route.id;
  return ROUTES.find((r) => r.id === finalId) || route;
}

// ---- per-route visual audit ----------------------------------------------------
const COMBOS = [
  { key: 'desktop-light', scheme: 'light', width: 1440, height: 900, navGate: true },
  { key: 'desktop-dark', scheme: 'dark', width: 1440, height: 900, navGate: true },
  { key: 'mobile-light', scheme: 'light', width: 390, height: 844, mobile: true, tapGate: true },
];

for (const route of UI_ROUTES) {
  test(`p63 visual audit: ${route.id} (${route.url})`, async ({ browser }) => {
    const pub = PUB_IDS.has(route.id);
    const storage = pub ? undefined : path.join(__dirname, '..', 'auth.json');
    const fails = [];
    const warnings = [];
    const shots = [];

    for (const combo of COMBOS) {
      const ctx = await browser.newContext({
        baseURL: BASE, locale: 'zh-TW', timezoneId: 'Asia/Taipei', storageState: storage,
        colorScheme: combo.scheme, viewport: { width: combo.width, height: combo.height },
        isMobile: !!combo.mobile, hasTouch: !!combo.mobile,
      });
      const page = await ctx.newPage();
      const bucket = attachCollectors(page);
      const finalRoute = await openRoute(page, route);

      // 1. content really renders (not a bare shell)
      const kw = pub ? [route.title] : [finalRoute.title];
      const vis = await pollVisibleText(page, kw, 15000);
      if (!vis.ok) fails.push(`${combo.key}: expected content ${JSON.stringify(kw)} not visible; sample=${vis.text.slice(0, 160).replace(/\s+/g, ' ')}`);
      if (FAIL_TEXT_RE.test(vis.text)) fails.push(`${combo.key}: failure placeholder text visible`);

      // 2. document title must reflect the final route
      const title = await page.title().catch(() => '');
      if (!pub) {
        const expected = `${finalRoute.title} · TronClass Panel`;
        if (title !== expected) fails.push(`${combo.key}: title "${title}" != "${expected}"`);
      } else if (!title.trim()) {
        fails.push(`${combo.key}: empty document title`);
      }

      // 3. horizontal overflow (document level + offenders for diagnosis)
      const ov = await page.evaluate(PROBE_OVERFLOW).catch(() => null);
      if (!ov) fails.push(`${combo.key}: overflow probe failed`);
      else if (ov.overflow) fails.push(`${combo.key}: horizontal overflow docW=${ov.docW} > vw=${ov.vw}; offenders=${JSON.stringify(ov.offenders.slice(0, 4))}`);

      // 4. text contrast
      const ct = await page.evaluate(PROBE_CONTRAST).catch(() => null);
      if (!ct) fails.push(`${combo.key}: contrast probe failed`);
      else {
        for (const v of ct.violations.filter((x) => x.ratio < 3.0)) {
          fails.push(`${combo.key}: contrast ${v.ratio} < 3.0 (need ${v.need}) on "${v.txt}" .${v.cls} ${v.px}px/${v.weight}`);
        }
        for (const v of ct.violations.filter((x) => x.ratio >= 3.0)) {
          warnings.push(`${combo.key}: contrast ${v.ratio} (need ${v.need}) on "${v.txt}" .${v.cls} ${v.px}px/${v.weight}`);
        }
      }

      // 5. sidebar selection state (desktop, authed workspace pages only)
      if (combo.navGate && !pub) {
        const nav = await page.evaluate(PROBE_NAV_STATE).catch(() => null);
        if (!nav) fails.push(`${combo.key}: nav probe failed`);
        else {
          const expectedHref = finalRoute.url;
          const hostView = { overview: 'overview', accounts: 'accounts', attendance: 'rollcall', maintenance: 'maintenance' }[finalRoute.id];
          const match = nav.currents.find((c) =>
            (hostView && c.view === hostView) ||
            (c.href && (c.href === expectedHref || c.href.split('#')[0] === expectedHref.split('#')[0])));
          if (!nav.currents.length) fails.push(`${combo.key}: no element carries aria-current="page"`);
          else if (!match) fails.push(`${combo.key}: aria-current element(s) ${JSON.stringify(nav.currents.slice(0, 3))} do not match route ${expectedHref}`);
        }
      }

      // 6. tap targets on mobile shell nav
      if (combo.tapGate) {
        const taps = await page.evaluate(PROBE_TAP_TARGETS).catch(() => null);
        if (!taps) fails.push(`${combo.key}: tap probe failed`);
        else for (const t of taps) warnings.push(`${combo.key}: tap target ${t.w}x${t.h}px < 40 on "${t.text || t.cls}"`);
      }

      // 7. real-browser resource gates
      fails.push(...gateFailures(bucket, { allowFetchBad: UPSTREAM_DATA.has(finalRoute.id) }).map((f) => `${combo.key}: ${f}`));

      shots.push(await shot(page, `p63-${route.id}-${combo.key}.png`));
      await ctx.close();
    }

    writeEvidence(`p63-${route.id}`, {
      route: route.id, url: route.url, verdict: fails.length ? 'FAIL' : 'PASS',
      fails, warnings, shots,
    });
    console.log(`P63 ${route.id}: ${fails.length ? 'FAIL' : 'PASS'} warns=${warnings.length}${fails.length ? ' :: ' + fails[0] : ''}`);
    expect(fails, fails.join('\n')).toEqual([]);
  });
}

// ---- real logins for the extra roles --------------------------------------------
async function loginThroughUi(browser, acc) {
  const ctx = await browser.newContext({ baseURL: BASE, locale: 'zh-TW', timezoneId: 'Asia/Taipei' });
  const page = await ctx.newPage();
  await page.goto('/admin', { waitUntil: 'domcontentloaded' });
  await page.locator('#loginUsername').fill(acc.id);
  await page.locator('#loginPassword').fill(acc.pass);
  await page.locator('#loginBtn').click();
  try {
    await page.waitForURL(/\/admin\/password/, { timeout: 15000 });
    await page.locator('#nw').fill(DASH_PASS);
    await page.locator('#cf').fill(DASH_PASS);
    await page.locator('#save').click();
    await page.waitForURL(/\/admin(#|$)/, { timeout: 20000 });
  } catch (_) { /* already had a dashboard password */ }
  return { ctx, page };
}

test('p63 viewer role: read-only gating + hidden admin entries', async ({ browser }) => {
  const fails = [];
  const { ctx, page } = await loginThroughUi(browser, VIEWER_ACC);
  const bucket = attachCollectors(page);
  await page.goto('/admin#overview', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const vis = await pollVisibleText(page, ['總覽']);
  if (!vis.ok) fails.push('viewer: overview not visible after login');

  // admin-only entries must be hidden in the visible nav
  const adminLinks = await page.evaluate(() =>
    [...document.querySelectorAll('aside.sidebar a, nav a, .mobile-nav a')]
      .filter((a) => a.offsetParent !== null && /^\/admin\/(radar|shares|health|logs|blacklist|suspensions)$/.test(a.getAttribute('href') || ''))
      .map((a) => a.getAttribute('href'))
  ).catch(() => ['probe-failed']);
  if (adminLinks.length) fails.push(`viewer: admin-only links visible in nav: ${adminLinks.join(', ')}`);

  // direct navigation to admin-only pages must NOT land on the page itself
  for (const url of ['/admin/radar', '/admin/logs']) {
    await page.goto(url, { waitUntil: 'domcontentloaded' }).catch(() => {});
    await settle(page, 500);
    const state = await page.evaluate(() => ({
      path: location.pathname,
      text: (document.body ? document.body.innerText : '').slice(0, 200).replace(/\s+/g, ' '),
    })).catch(() => ({ path: 'probe-failed', text: '' }));
    const redirectedAway = state.path !== url;
    const denial = /403|無權限|沒有權限|權限不足|只有管理員|僅限管理員|拒絕存取/i.test(state.text);
    if (!redirectedAway && !denial) fails.push(`viewer: ${url} rendered for a viewer (path=${state.path}, sample=${state.text.slice(0, 120)})`);
  }

  // viewer CAN open session-level pages
  await page.goto('/admin/settings', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const sv = await pollVisibleText(page, ['設定']);
  if (!sv.ok) fails.push('viewer: /admin/settings (session-level) did not render');

  fails.push(...gateFailures(bucket, { allowFetchBad: true, allowDocumentBad: true }));
  await shot(page, 'p63-viewer-overview.png');
  writeEvidence('p63-viewer-role', { route: 'viewer-role', verdict: fails.length ? 'FAIL' : 'PASS', fails });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

test('p63 handler role: workspace access + shell chrome present', async ({ browser }) => {
  const fails = [];
  const { ctx, page } = await loginThroughUi(browser, USER_ACC);
  const bucket = attachCollectors(page);
  await page.goto('/admin/timetable', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const vis = await pollVisibleText(page, ['課表'], 15000);
  if (!vis.ok) fails.push(`handler: timetable not visible; sample=${vis.text.slice(0, 140).replace(/\s+/g, ' ')}`);
  const shellOk = await page.evaluate(() => !!document.querySelector('[data-workspace-content]')).catch(() => false);
  if (!shellOk) fails.push('handler: [data-workspace-content] region missing on shell page');
  fails.push(...gateFailures(bucket, { allowFetchBad: true }));
  await shot(page, 'p63-handler-timetable.png');
  writeEvidence('p63-handler-role', { route: 'handler-role', verdict: fails.length ? 'FAIL' : 'PASS', fails });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

// ---- data states through REAL writes --------------------------------------------
async function adminApi(page, method, apiPath, body) {
  return page.evaluate(({ method, apiPath, body }) => {
    const csrf = document.documentElement.getAttribute('data-csrf') || '';
    return fetch(apiPath, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
      credentials: 'same-origin',
      body: body === undefined ? undefined : JSON.stringify(body),
    }).then((r) => r.text().then((t) => ({ status: r.status, body: t.slice(0, 300) })));
  }, { method, apiPath, body });
}

test('p63 suspensions: UI form accepts 200-char CJK/emoji reason and renders it back', async ({ browser }) => {
  const fails = [];
  const { ctx, page } = await loginThroughUi(browser, ADMIN_ACC);
  const bucket = attachCollectors(page);
  await page.goto('/admin/suspensions', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const vis = await pollVisibleText(page, ['停權']);
  if (!vis.ok) fails.push('suspensions page did not render');
  await expect(page.locator('#susAccount')).toBeVisible({ timeout: 15000 });
  const optVal = await page.evaluate(() => {
    const sel = document.getElementById('susAccount');
    if (!sel) return '';
    const opt = [...sel.options].find((o) => (o.value || '').includes('user_test'));
    return opt ? opt.value : '';
  }).catch(() => '');
  if (!optVal) {
    fails.push('suspensions: user_test option not found in #susAccount');
  } else {
    await page.locator('#susAccount').selectOption(optVal);
    const longReason = ('違反使用規範：重複測試'.padEnd(60, '測') + '🎉🚀 特殊字元 <script>alert(1)</script> & "quotes" — '
      + 'x'.repeat(200)).slice(0, 200);
    await page.locator('#susReason').fill(longReason);
    await page.locator('#susDuration').selectOption({ index: 0 }).catch(() => {});
    await page.locator('#susSubmit').click();
    const ok = page.locator('.tc6-confirm-ok');
    if (await ok.isVisible({ timeout: 5000 }).catch(() => false)) await ok.click();
    await settle(page, 1200);
    const after = await bodyText(page);
    if (!after.includes('停權中')) fails.push(`suspensions: after set, no 停權中 row visible; sample=${after.slice(0, 200).replace(/\s+/g, ' ')}`);
    if (/<script>/.test(after)) fails.push('suspensions: raw <script> rendered unescaped (XSS)');
    const ov = await page.evaluate(PROBE_OVERFLOW).catch(() => null);
    if (ov && ov.overflow) fails.push(`suspensions: horizontal overflow with long reason; offenders=${JSON.stringify((ov.offenders || []).slice(0, 3))}`);
    await shot(page, 'p63-suspensions-longtext.png');
    // cleanup via the real API with the admin's real CSRF token
    const clear = await adminApi(page, 'POST', '/admin/api/suspensions/clear', { account_id: USER_ACC.id }).catch((e) => ({ status: 0, body: String(e) }));
    if (clear.status >= 400) fails.push(`suspensions: clear failed ${clear.status} ${clear.body}`);
    await settle(page, 600);
  }
  fails.push(...gateFailures(bucket, { allowFetchBad: true }));
  writeEvidence('p63-suspensions-longtext', { route: 'suspensions-longtext', verdict: fails.length ? 'FAIL' : 'PASS', fails });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

test('p63 blacklist: empty state → bulk seed (30 IPs) → table integrity → cleanup', async ({ browser }) => {
  const fails = [];
  const { ctx, page } = await loginThroughUi(browser, ADMIN_ACC);
  const bucket = attachCollectors(page);
  await page.goto('/admin/blacklist', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const vis = await pollVisibleText(page, ['黑名單']);
  if (!vis.ok) fails.push('blacklist: page not visible');

  // bulk seed via real CSRF'd API — TEST-NET-3 IPs, never routable to real hosts
  let seeded = 0;
  let lastErr = '';
  for (let i = 1; i <= 30; i++) {
    const ip = `203.0.113.${i}`;
    const r = await adminApi(page, 'POST', '/admin/api/blacklist/block', { ip }).catch((e) => ({ status: 0, body: String(e) }));
    if (r.status < 300 || /already/i.test(r.body)) seeded++;
    else lastErr = `${r.status} ${r.body}`;
  }
  if (seeded < 25) fails.push(`blacklist: bulk seed only ${seeded}/30 ok; last=${lastErr}`);

  await page.locator('#reload').click().catch(() => {});
  await settle(page, 1500);
  const count = await page.evaluate(() => (document.body.innerText.match(/203\.0\.113\.\d+/g) || []).length).catch(() => 0);
  if (count < 25) fails.push(`blacklist: only ${count} seeded entries visible after reload`);
  const ov = await page.evaluate(PROBE_OVERFLOW).catch(() => null);
  if (ov && ov.overflow) fails.push(`blacklist: horizontal overflow with ${count} rows; offenders=${JSON.stringify((ov.offenders || []).slice(0, 3))}`);
  if (ov && ov.offenders && ov.offenders.length) {
    writeEvidence('p63-blacklist-overflow-offenders', { offenders: ov.offenders });
  }
  await shot(page, 'p63-blacklist-bulk.png');

  // cleanup via the real API, then confirm the list emptied
  for (let i = 1; i <= 30; i++) {
    await adminApi(page, 'POST', '/admin/api/blacklist/unblock', { ip: `203.0.113.${i}` }).catch(() => {});
  }
  await page.locator('#reload').click().catch(() => {});
  await settle(page, 1000);
  const left = await page.evaluate(() => (document.body.innerText.match(/203\.0\.113\.2\d/g) || []).length).catch(() => -1);
  if (left > 0) fails.push(`blacklist: ${left} seeded entries survived cleanup`);

  fails.push(...gateFailures(bucket, { allowFetchBad: true }));
  writeEvidence('p63-blacklist-bulk', { route: 'blacklist-bulk', verdict: fails.length ? 'FAIL' : 'PASS', fails, seeded, visible: count });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

test('p63 devices: real session renders device rows', async ({ browser }) => {
  const fails = [];
  const { ctx, page } = await loginThroughUi(browser, ADMIN_ACC);
  const bucket = attachCollectors(page);
  await page.goto('/admin/devices', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const vis = await pollVisibleText(page, ['裝置'], 15000);
  if (!vis.ok) fails.push('devices: page not visible');
  const rows = await page.evaluate(() => document.body.innerText.split('\n').filter((l) => /127\.0\.0\.1|本機|Chrome|Headless/.test(l)).length).catch(() => 0);
  if (rows < 1) fails.push('devices: no rows referencing this browser session');
  const ov = await page.evaluate(PROBE_OVERFLOW).catch(() => null);
  if (ov && ov.overflow) fails.push(`devices: horizontal overflow; offenders=${JSON.stringify((ov.offenders || []).slice(0, 3))}`);
  fails.push(...gateFailures(bucket, { allowFetchBad: true }));
  await shot(page, 'p63-devices.png');
  writeEvidence('p63-devices', { route: 'devices-data', verdict: fails.length ? 'FAIL' : 'PASS', fails, rows });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

// ---- navigation stress ----------------------------------------------------------
test('p63 nav stress: rapid switching + back/forward + reload + direct URL', async ({ browser }) => {
  const fails = [];
  const ctx = await browser.newContext({
    baseURL: BASE, storageState: path.join(__dirname, '..', 'auth.json'),
    locale: 'zh-TW', timezoneId: 'Asia/Taipei', viewport: { width: 1440, height: 900 },
  });
  const page = await ctx.newPage();
  const bucket = attachCollectors(page);
  await page.goto('/admin/settings', { waitUntil: 'domcontentloaded' });
  await settle(page);

  // rapid sidebar clicking without waiting for settle
  const seq = ['/admin/timetable', '/admin/homework', '/admin/credits', '/admin/bulletins', '/admin/settings', '/admin/notifications'];
  for (const target of seq) {
    const link = page.locator(`aside.sidebar a[href="${target}"], nav a[href="${target}"]`).first();
    if (await link.isVisible().catch(() => false)) await link.click({ timeout: 4000 }).catch(() => {});
  }
  await settle(page, 1500);
  const lastTarget = seq[seq.length - 1];
  if (!page.url().includes(lastTarget)) fails.push(`nav stress: rapid clicking did not land on ${lastTarget} (url=${page.url()})`);
  const vis = await pollVisibleText(page, ['通知']);
  if (!vis.ok) fails.push('nav stress: notifications content not visible after rapid clicking');

  // back x3 must walk real history
  for (let i = 0; i < 3; i++) {
    await page.goBack().catch(() => {});
    await settle(page, 700);
  }
  const backOk = seq.some((t) => page.url().includes(t));
  if (!backOk) fails.push(`nav stress: 3x back did not land in history (url=${page.url()})`);

  // forward, then direct URL + reload convergence
  await page.goForward().catch(() => {});
  await settle(page, 700);
  await page.goto('/admin/credits', { waitUntil: 'domcontentloaded' });
  await page.reload({ waitUntil: 'domcontentloaded' });
  await settle(page);
  const r1 = await pollVisibleText(page, ['學分']);
  if (!r1.ok) fails.push('nav stress: credits content not visible after direct URL + reload');

  // reload must not require a forced refresh: sidebar selection must be correct immediately
  const nav = await page.evaluate(PROBE_NAV_STATE).catch(() => null);
  if (!nav || !nav.currents.some((c) => (c.href || '').includes('/admin/credits'))) {
    fails.push(`nav stress: after reload sidebar selection wrong: ${JSON.stringify(nav && nav.currents.slice(0, 3))}`);
  }
  fails.push(...gateFailures(bucket, { allowFetchBad: true }));
  await shot(page, 'p63-nav-stress.png');
  writeEvidence('p63-nav-stress', { route: 'nav-stress', verdict: fails.length ? 'FAIL' : 'PASS', fails, finalUrl: page.url() });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

// ---- error surfaces --------------------------------------------------------------
test('p63 error surfaces: unknown route 404, invalid share token, invalid file id', async ({ browser }) => {
  const fails = [];
  const ctx = await browser.newContext({
    baseURL: BASE, storageState: path.join(__dirname, '..', 'auth.json'),
    locale: 'zh-TW', timezoneId: 'Asia/Taipei', viewport: { width: 1440, height: 900 },
  });
  const page = await ctx.newPage();
  const bucket = attachCollectors(page);

  // unknown workspace route → styled 404, not a bare server error
  const resp = await page.goto('/admin/definitely-not-a-route', { waitUntil: 'domcontentloaded' }).catch(() => null);
  const status404 = resp ? resp.status() : 0;
  if (status404 !== 404) fails.push(`404: expected HTTP 404 for unknown route, got ${status404}`);
  const t404 = await bodyText(page);
  if (!/404|找不到|不存在|無此頁面/.test(t404)) fails.push('404: page does not communicate "not found"');

  // invalid share token → graceful error surface, no stack trace
  await page.goto('/pub/share?t=invalid-token-test', { waitUntil: 'domcontentloaded' }).catch(() => {});
  await settle(page, 500);
  const tShare = await bodyText(page);
  if (/panicked|RUST_BACKTRACE|stack backtrace/i.test(tShare)) fails.push('share: raw stack trace leaked on invalid token');
  if (!tShare.trim()) fails.push('share: blank page on invalid token');

  // invalid file preview id → graceful error (not blank, no stack)
  await page.goto('/admin/api/files/preview?id=nonexistent', { waitUntil: 'domcontentloaded' }).catch(() => {});
  const tPrev = await bodyText(page);
  if (/panicked|stack backtrace/i.test(tPrev)) fails.push('file preview: raw stack trace leaked on invalid id');

  fails.push(...gateFailures(bucket, { allowFetchBad: true, allowDocumentBad: true }));
  await shot(page, 'p63-error-surfaces.png');
  writeEvidence('p63-error-surfaces', { route: 'error-surfaces', verdict: fails.length ? 'FAIL' : 'PASS', fails });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

// ---- unauthenticated access redirects to login -----------------------------------
test('p63 unauth access: protected route surfaces login without loops', async ({ browser }) => {
  const fails = [];
  const ctx = await browser.newContext({ baseURL: BASE, locale: 'zh-TW' });
  const page = await ctx.newPage();
  await page.goto('/admin/settings', { waitUntil: 'domcontentloaded' }).catch(() => {});
  await settle(page, 600);
  const t = await bodyText(page);
  if (!/歡迎回來|登入/.test(t)) fails.push(`unauth: /admin/settings did not surface login (url=${page.url()}, sample=${t.slice(0, 100).replace(/\s+/g, ' ')})`);
  await page.waitForTimeout(1200);
  const t2 = await bodyText(page);
  if (t2.length > 20000) fails.push('unauth: possible redirect loop (body kept growing)');
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});
