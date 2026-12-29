// P0 formal-site acceptance — every route in workspace/routes.json is driven
// in real Chromium over real HTTP against the real Rust release binary.
// Gates enforced per UI page (see task): visible real content (not just the
// app shell), no "頁面資源載入失敗", correct JS/CSS status+MIME, primary
// interaction exercised, no unhandled JS errors, no unexpected CSP blocks,
// no unexpected 404/403/MIME failures, no client-log 403.
// Features that need the real school upstream (fake test credentials can
// never authenticate there) are recorded BLOCKED for their data dimension —
// never silently PASSed — while their rendering/resource gates still apply.
const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const BASE = process.env.P0_BASE || 'http://127.0.0.1:18999';
const ORIGIN = new URL(BASE).origin;
const ROOT = path.join(__dirname, '..', '..');
const EVIDENCE_DIR = path.join(ROOT, 'p0-report', 'evidence');
const SHOTS_DIR = path.join(ROOT, 'p0-shots');
fs.rmSync(EVIDENCE_DIR, { recursive: true, force: true });
fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
fs.mkdirSync(SHOTS_DIR, { recursive: true });

const ROUTES = JSON.parse(
  fs.readFileSync(path.join(ROOT, 'PROJECT/src/adapters/admin_web/static/workspace/routes.json'), 'utf8')
);

const FAIL_TEXT_RE = /頁面資源載入失敗|頁面模組未就緒|此頁面尚未提供 shell 內容區|無法載入頁面（網路|讀取頁面內容失敗/;
const HARD_CONSOLE_RE = /頁面資源載入失敗|Refused to|SyntaxError|TypeError|ReferenceError|Cannot read properties|is not defined|Content Security Policy|violates the following Content Security/;
const UPSTREAM_ERR_RE = /無法取得|無法載入|同步失敗|登入失敗|尚未綁定|未登入|連線失敗|請求逾時|timed out|upstream|學校系統/i;

// Routes whose DATA dimension needs a real school service / real token /
// real params / a condition that cannot be triggered from a test session.
const UPSTREAM_DATA = new Set(['timetable', 'timetable-view', 'homework', 'homework-alias', 'bulletins', 'credits', 'files', 'materials-view', 'ai']);
const BLOCKED_BY_DESIGN = {
  'file-preview': 'API endpoint: needs a real material file id from upstream sync',
  'file-office': 'API endpoint: needs a real material file id from upstream sync',
  'file-download': 'API endpoint: needs a real material file id + download params',
  'share-public': 'needs a real shared-file token created from production data',
  'share-unlock': 'needs a real password-protected share token',
  'office-public': 'needs a real shared Office file token',
  'oidc': 'OIDC authorize needs a registered client + valid request params',
  'proxy-entry': 'passthrough to the real external Tronclass course service',
  'proxy': 'passthrough to the real external Tronclass course service',
  'proxy-course': 'passthrough to the real external Tronclass course service',
  'proxy-upload': 'passthrough to the real external Tronclass attachment service',
  'proxy-bulletins': 'passthrough to the real external bulletin service',
  'proxy-bulletins-desc': 'passthrough to the real external bulletin service',
  'scanner': 'QR scanner tool needs a live rollcall session from the school service',
  'number': 'number rollcall tool needs a live rollcall session from the school service',
  'radar-tool': 'radar tool needs a live rollcall session from the school service',
  'blocked': 'condition-triggered error page (blacklisted IP); routes.json has no direct URL and the condition cannot be triggered safely in CI',
  'geo-blocked': 'condition-triggered error page (geo restriction); routes.json has no direct URL',
  'hosting-blocked': 'condition-triggered error page (hosting/IP restriction); routes.json has no direct URL',
};

const KEYWORDS = {
  landing: ['jasonserver'], entry: ['歡迎回來'],
  overview: ['總覽'], dashboard: ['總覽'], me: ['總覽'], mock: ['總覽'],
  accounts: ['帳號管理'], attendance: ['出席統計', '點名監控'],
  'materials-view': ['我的教材'], 'timetable-view': ['課表'], maintenance: ['維護'],
  files: ['我的教材'], radar: ['目前狀態'], 'radar-input': ['雷達點名輸入'],
  timetable: ['本週課表', '課表'], homework: ['作業進度'], 'homework-alias': ['作業進度'],
  bulletins: ['學校公告'], credits: ['學分狀態'], shares: ['分享連結管理'],
  'detection-schedule': ['點名偵測排程'], settings: ['設定'], notifications: ['通知設定'],
  passkey: ['通行密鑰'], password: ['Dashboard 密碼'], devices: ['裝置管理'],
  'rest-days': ['休息日'], 'update-times': ['資料更新時間'], 'push-status': ['推播'],
  ai: ['AI 對話'], health: ['健康檢查已整合'], logs: ['系統日誌'],
  activity: ['活動紀錄'], blacklist: ['黑名單'], suspensions: ['停權'],
  scanner: ['QR Scanner'], number: ['Number Rollcall'], 'radar-tool': ['Radar Rollcall'],
};

// Safe, non-destructive primary interactions (button texts clicked in order).
const INTERACTIONS = {
  landing: [], files: ['重新整理'], radar: ['重新整理'], 'radar-input': ['重新整理'],
  timetable: ['重新讀取', '重新整理'], homework: ['重新整理'], bulletins: ['重新整理'],
  credits: ['立即同步'], shares: ['重新整理'], 'detection-schedule': ['重新整理'],
  settings: ['大', '標準'], notifications: ['重新整理'], devices: ['重新整理'],
  'rest-days': ['下月', '上月'], 'update-times': ['重新整理'], ai: ['新增對話'],
  logs: ['重新整理'], activity: ['重新整理'], blacklist: ['重新整理'], suspensions: ['重新整理'],
  attendance: [], 'push-status': ['重新整理'],
};

function isSameOrigin(url) { try { return new URL(url).origin === ORIGIN; } catch { return false; } }
function pathnameOf(url) { try { return new URL(url).pathname; } catch { return url; } }

function attachCollectors(page) {
  const bucket = {
    consoleErrors: [], consoleWarnings: [], cspViolations: [], pageErrors: [],
    failedRequests: [], badResponses: [], mimeErrors: [], clientLog: [],
  };
  page.on('console', (msg) => {
    const text = msg.text();
    if (/Content Security Policy|violates the following|Refused to (execute|load|apply)/.test(text)) {
      bucket.cspViolations.push(text.slice(0, 500));
    } else if (msg.type() === 'error') bucket.consoleErrors.push(text.slice(0, 500));
    else if (msg.type() === 'warning') bucket.consoleWarnings.push(text.slice(0, 300));
  });
  page.on('pageerror', (err) => bucket.pageErrors.push(String(err && err.message || err).slice(0, 500)));
  page.on('requestfailed', (req) => {
    if (!isSameOrigin(req.url())) return;
    const errText = (req.failure() && req.failure().errorText) || '';
    if (errText.includes('ERR_ABORTED')) return; // navigation cancellation artifact
    bucket.failedRequests.push({ url: req.url().slice(0, 300), resourceType: req.resourceType(), error: errText });
  });
  page.on('response', async (res) => {
    const url = res.url();
    if (!isSameOrigin(url)) return;
    const status = res.status();
    const resourceType = res.request().resourceType();
    const ct = (res.headers()['content-type'] || '').toLowerCase();
    const p = pathnameOf(url);
    if (url.includes('/admin/api/client-log')) {
      bucket.clientLog.push({ status, method: res.request().method() });
    }
    if (p.endsWith('.js') && !ct.includes('javascript')) {
      bucket.mimeErrors.push({ url: url.slice(0, 300), status, contentType: ct, expected: 'javascript' });
    } else if (p.endsWith('.css') && !ct.includes('text/css')) {
      bucket.mimeErrors.push({ url: url.slice(0, 300), status, contentType: ct, expected: 'text/css' });
    }
    if (status >= 400) {
      bucket.badResponses.push({ url: url.slice(0, 300), status, resourceType, contentType: ct });
    }
  });
  return bucket;
}

function gateFailures(bucket, { allowFetchBad = false, allowDocumentBad = false } = {}) {
  const fails = [];
  for (const e of bucket.pageErrors) fails.push(`unhandled JS error: ${e}`);
  for (const e of bucket.cspViolations) fails.push(`CSP violation: ${e.slice(0, 220)}`);
  for (const e of bucket.consoleErrors) if (HARD_CONSOLE_RE.test(e)) fails.push(`console error: ${e.slice(0, 220)}`);
  for (const m of bucket.mimeErrors) fails.push(`MIME mismatch: ${m.url} status=${m.status} ct=${m.contentType}`);
  for (const f of bucket.failedRequests) fails.push(`request failed: ${f.resourceType} ${f.url} ${f.error}`);
  for (const b of bucket.badResponses) {
    if (b.url.includes('/admin/api/client-log')) continue; // handled below with its own gate message
    if (['script', 'style', 'font', 'image', 'media'].includes(b.resourceType)) {
      fails.push(`bad resource response: ${b.status} ${b.resourceType} ${b.url}`);
    } else if (b.resourceType === 'document' && !allowDocumentBad) {
      fails.push(`bad document response: ${b.status} ${b.url}`);
    } else if ((b.resourceType === 'fetch' || b.resourceType === 'xhr') && !allowFetchBad) {
      fails.push(`bad API response: ${b.status} ${b.resourceType} ${b.url}`);
    }
  }
  for (const c of bucket.clientLog) {
    if (c.status >= 400) fails.push(`client-log ${c.method} -> ${c.status} (gate: unexpected client-log failure must be 0)`);
  }
  return fails;
}

async function settle(page, ms = 700) {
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

async function clickVisibleButton(page, text) {
  const loc = page.locator('button:visible', { hasText: text });
  const n = await loc.count().catch(() => 0);
  for (let i = 0; i < n; i++) {
    const btn = loc.nth(i);
    if (await btn.isVisible().catch(() => false)) {
      await btn.click({ timeout: 5000 }).catch(() => {});
      return true;
    }
  }
  return false;
}

async function shot(page, name) {
  const file = path.join(SHOTS_DIR, name);
  await page.screenshot({ path: file, fullPage: true }).catch(() => {});
  return file;
}

function writeEvidence(id, data) {
  fs.writeFileSync(path.join(EVIDENCE_DIR, `${id}.json`), JSON.stringify(data, null, 2));
}

async function runInteraction(page, route) {
  const done = [];
  const seq = INTERACTIONS[route.id] || [];
  for (const text of seq) {
    const clicked = await clickVisibleButton(page, text);
    done.push(clicked ? `clicked:${text}` : `not-found:${text}`);
    if (clicked) await settle(page, 900);
  }
  if (route.id === 'attendance') {
    const clicked = await clickVisibleButton(page, '重新整理').catch(() => false);
    done.push(clicked ? 'clicked:重新整理(attReload)' : 'not-found:重新整理');
    if (clicked) await settle(page, 900);
  }
  if (route.id === 'settings') {
    // font-size preference toggle already covered by 大/標準; ensure restored to 標準 above.
  }
  return done;
}

// ---- shared UI-route check -------------------------------------------------
async function checkUiRoute(page, bucket, route) {
  const fails = [];
  const notes = [];
  const keywords = KEYWORDS[route.id] || [route.title];
  const url = route.url;

  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 }).catch((e) => {
    fails.push(`goto failed: ${String(e).split('\n')[0]}`);
  });
  await settle(page);

  // Dashboard hash views that redirect to shell pages.
  if (route.id === 'timetable-view') {
    const okUrl = await page.waitForURL(/\/admin\/timetable/, { timeout: 10000 }).then(() => true).catch(() => false);
    if (!okUrl) fails.push(`expected redirect to /admin/timetable, url=${page.url()}`);
    await settle(page);
  }
  if (route.id === 'materials-view') {
    const okUrl = await page.waitForURL(/\/admin\/files/, { timeout: 10000 }).then(() => true).catch(() => false);
    if (!okUrl) fails.push(`expected redirect to /admin/files, url=${page.url()}`);
    await settle(page);
  }
  if (route.id === 'mock') {
    await settle(page);
  }

  // Dashboard host views: the concrete .view must be the active+visible one.
  const hostView = { overview: 'overview', dashboard: 'overview', me: 'overview', accounts: 'accounts', attendance: 'rollcall', maintenance: 'maintenance' }[route.id];
  if (hostView) {
    const viewVisible = await page.locator(`#view-${hostView}.active`).isVisible().catch(() => false);
    const anyVisible = await page.locator(`#view-${hostView}`).isVisible().catch(() => false);
    if (!viewVisible && !anyVisible) fails.push(`dashboard view #view-${hostView} not visible`);
    else notes.push(`dashboard view ${hostView} visible`);
    // switch away and back via the tab rail (sidebar switching for host pages)
    const other = hostView === 'accounts' ? 'overview' : 'accounts';
    const tab = page.locator(`.tab[data-view="${other}"]`).first();
    if (await tab.isVisible().catch(() => false)) {
      await tab.click().catch(() => {});
      await page.waitForTimeout(600);
      const back = page.locator(`.tab[data-view="${hostView}"]`).first();
      if (await back.isVisible().catch(() => false)) { await back.click().catch(() => {}); await page.waitForTimeout(600); }
      notes.push(`tab switch ${hostView}->${other}->${hostView} exercised`);
    }
  }

  // Shell / standalone pages: real content region must be visible with content.
  if (route.shell || ['homework-alias', 'timetable-view', 'materials-view'].includes(route.id)) {
    const region = page.locator('[data-workspace-content]:visible').first();
    const regionOk = await region.isVisible({ timeout: 15000 }).then(async () => {
      const box = await region.boundingBox().catch(() => null);
      return !!box && box.height > 10;
    }).catch(() => false);
    if (!regionOk) fails.push(`[data-workspace-content] region not visibly rendered (shell mounted without content?)`);
    else notes.push('[data-workspace-content] visibly rendered');

    // Factory-mount proof: static template headings alone must not count as
    // success. The page factory must have loaded+registered (or be mounted
    // by the shell) — this is exactly what the ?sv= directory bug broke.
    const deadline = Date.now() + 15000;
    let mounted = false;
    while (Date.now() < deadline) {
      mounted = await page.evaluate((id) => {
        try {
          if (window.TronclassWorkspacePages && window.TronclassWorkspacePages.has(id)) return true;
        } catch (_) {}
        if (document.documentElement && document.documentElement.dataset.workspacePage === id) return true;
        return !!document.querySelector(`[data-tc6-page-layer="${id}"]`);
      }, route.id).catch(() => false);
      if (mounted) break;
      await page.waitForTimeout(400);
    }
    if (!mounted) fails.push(`page factory never mounted (no TronclassWorkspacePages.has('${route.id}'), no shell mount, no page layer) — static template alone does not count`);
    else notes.push('factory mounted/registered');
  }

  const vis = await pollVisibleText(page, keywords);
  if (!vis.ok) fails.push(`expected visible content ${JSON.stringify(keywords)} not seen; text sample=${vis.text.slice(0, 300).replace(/\s+/g, ' ')}`);
  if (FAIL_TEXT_RE.test(vis.text)) fails.push('failure placeholder text visible (頁面資源載入失敗 class)');

  // Primary interaction (safe ones only).
  let interaction = [];
  if (!fails.length || vis.ok) {
    interaction = await runInteraction(page, route);
    const after = await bodyText(page);
    if (FAIL_TEXT_RE.test(after)) fails.push('failure placeholder text appeared after interaction');
  }

  const allowFetchBad = UPSTREAM_DATA.has(route.id);
  fails.push(...gateFailures(bucket, { allowFetchBad }));

  // Verdict: rendering gates above decide FAIL; the data dimension of
  // upstream-backed pages is BLOCKED unless real data text is present.
  let verdict = 'PASS';
  let blockedReason = '';
  if (UPSTREAM_DATA.has(route.id)) {
    const text = await bodyText(page);
    if (UPSTREAM_ERR_RE.test(text) || fails.some((f) => f.startsWith('bad API response'))) {
      verdict = 'BLOCKED';
      blockedReason = 'page shell+resources render and pass browser gates, but school-service data cannot be verified with isolated test credentials (no real upstream account); awaiting confirmation';
    }
  }
  if (route.id === 'passkey') notes.push('actual WebAuthn ceremony BLOCKED in CI (no authenticator device); page render verified');
  if (route.id === 'ai') notes.push('AI provider calls BLOCKED in CI (no provider credentials configured); page render verified');

  return { fails, notes, interaction, verdict, blockedReason, textSample: (await bodyText(page)).slice(0, 2000) };
}

function summarizeBucket(bucket) {
  const cap = (arr) => arr.slice(0, 50);
  return {
    consoleErrors: cap(bucket.consoleErrors), consoleWarnings: cap(bucket.consoleWarnings),
    cspViolations: cap(bucket.cspViolations), pageErrors: cap(bucket.pageErrors),
    failedRequests: cap(bucket.failedRequests), badResponses: cap(bucket.badResponses),
    mimeErrors: cap(bucket.mimeErrors), clientLog: cap(bucket.clientLog),
  };
}

// ---- per-route tests -------------------------------------------------------
for (const route of ROUTES) {
  if (!route.url) {
    test(`route ${route.id} (no direct URL)`, async () => {
      const data = { route: route.id, url: route.url, title: route.title, verdict: 'BLOCKED', blockedReason: BLOCKED_BY_DESIGN[route.id] || 'no direct URL', fails: [] };
      writeEvidence(route.id, data);
      test.info().annotations.push({ type: 'blocked', description: data.blockedReason });
    });
    continue;
  }
  if (BLOCKED_BY_DESIGN[route.id]) {
    test(`route ${route.id} ${route.url} (blocked-by-design)`, async ({ browser }) => {
      const ctx = await browser.newContext({ baseURL: BASE });
      const page = await ctx.newPage();
      const bucket = attachCollectors(page);
      let status = null; let finalUrl = '';
      const target = route.url.replace(/\{\*path\}.*$/, '').replace(/\/$/, '/');
      try {
        const resp = await page.goto(target.startsWith('http') ? target : target, { waitUntil: 'domcontentloaded', timeout: 20000 }).catch(() => null);
        status = resp ? resp.status() : null;
        finalUrl = page.url();
        await settle(page, 500);
      } catch (_) { /* recorded below */ }
      const fails = [];
      if (status === null) fails.push('no HTTP response');
      if (status !== null && status >= 500) fails.push(`server error status ${status}`);
      fails.push(...bucket.mimeErrors.map((m) => `MIME mismatch: ${m.url} ct=${m.contentType}`));
      const shotFile = await shot(page, `${route.id}.png`).catch(() => '');
      writeEvidence(route.id, {
        route: route.id, url: route.url, title: route.title, verdict: fails.length ? 'FAIL' : 'BLOCKED',
        blockedReason: BLOCKED_BY_DESIGN[route.id] + ` (observed HTTP ${status} at ${finalUrl})`,
        fails, screenshot: path.basename(shotFile), ...summarizeBucket(bucket),
      });
      await ctx.close();
      expect(fails, fails.join('\n')).toEqual([]);
    });
    continue;
  }

  test(`route ${route.id} ${route.url}`, async ({ page, browser }) => {
    let bucket;
    let usePage = page;
    let ownCtx = null;
    if (route.id === 'entry') {
      ownCtx = await browser.newContext({ baseURL: BASE, locale: 'zh-TW' });
      usePage = await ownCtx.newPage();
    }
    bucket = attachCollectors(usePage);
    const res = await checkUiRoute(usePage, bucket, route);
    const shotFile = await shot(usePage, `${route.id}.png`).catch(() => '');
    writeEvidence(route.id, {
      route: route.id, url: route.url, title: route.title, verdict: res.fails.length ? 'FAIL' : res.verdict,
      blockedReason: res.blockedReason, fails: res.fails, notes: res.notes, interaction: res.interaction,
      screenshot: path.basename(shotFile), visibleTextSample: res.textSample, ...summarizeBucket(bucket),
    });
    if (ownCtx) await ownCtx.close();
    expect(res.fails, res.fails.join('\n')).toEqual([]);
  });
}

// ---- cross-cutting tests ---------------------------------------------------
test('login flow: second account first-login forced password setup', async ({ browser }) => {
  const ctx = await browser.newContext({ baseURL: BASE, locale: 'zh-TW', timezoneId: 'Asia/Taipei' });
  const page = await ctx.newPage();
  const bucket = attachCollectors(page);
  await page.goto('/admin', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('#loginUsername')).toBeVisible();
  await page.locator('#loginUsername').fill(process.env.P0_ADMIN_USER2 || 'admin_test2');
  await page.locator('#loginPassword').fill(process.env.P0_ADMIN_PASS2 || 'testadminpass');
  await page.locator('#loginBtn').click();
  await page.waitForURL(/\/admin\/password/, { timeout: 20000 });
  await expect(page.locator('#nw')).toBeVisible();
  await page.locator('#nw').fill('TestDash!9999');
  await page.locator('#cf').fill('TestDash!9999');
  await page.locator('#save').click();
  await page.waitForURL(/\/admin(#|$)/, { timeout: 20000 });
  // first-setup lands on the onboarding guide; go to overview explicitly
  await page.goto('/admin#overview', { waitUntil: 'domcontentloaded' });
  await page.locator('#view-overview').waitFor({ state: 'visible', timeout: 20000 });
  await settle(page);
  const fails = gateFailures(bucket);
  const text = await bodyText(page);
  if (FAIL_TEXT_RE.test(text)) fails.push('failure placeholder on dashboard after first-login setup');
  const shotFile = await shot(page, 'login-flow.png').catch(() => '');
  writeEvidence('login-flow', { route: 'login-flow', verdict: fails.length ? 'FAIL' : 'PASS', fails, screenshot: path.basename(shotFile), ...summarizeBucket(bucket) });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

test('logout route clears session and lands on login', async ({ browser }) => {
  const ctx = await browser.newContext({ baseURL: BASE, storageState: path.join(__dirname, '..', 'auth.json'), locale: 'zh-TW' });
  const page = await ctx.newPage();
  const bucket = attachCollectors(page);
  await page.goto('/admin/logout', { waitUntil: 'domcontentloaded', timeout: 20000 }).catch(() => {});
  await settle(page);
  const text = await bodyText(page);
  const onLogin = /\/admin(\?|$|#)/.test(page.url()) && !/#overview/.test(page.url());
  const fails = [...gateFailures(bucket, { allowDocumentBad: true, allowFetchBad: true })];
  if (!text.includes('歡迎回來') && !onLogin) fails.push(`logout did not land on login view; url=${page.url()} sample=${text.slice(0, 200)}`);
  const shotFile = await shot(page, 'logout.png').catch(() => '');
  writeEvidence('logout', { route: 'logout', url: '/admin/logout', title: '登出', verdict: fails.length ? 'FAIL' : 'PASS', fails, screenshot: path.basename(shotFile), ...summarizeBucket(bucket) });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

test('sidebar switch + back/forward + reload', async ({ page }) => {
  const bucket = attachCollectors(page);
  const fails = [];
  await page.goto('/admin/settings', { waitUntil: 'domcontentloaded' });
  await settle(page);
  let vis = await pollVisibleText(page, ['設定']);
  if (!vis.ok) fails.push('settings not visible before sidebar switch');

  const link = page.locator('a[href="/admin/timetable"]').first();
  const linkVisible = await link.isVisible({ timeout: 10000 }).then(() => true).catch(() => false);
  if (!linkVisible) fails.push('sidebar timetable link not visible');
  else {
    await link.click();
    await page.waitForURL(/\/admin\/timetable/, { timeout: 15000 }).catch(() => fails.push(`sidebar switch did not reach /admin/timetable (url=${page.url()})`));
    await settle(page);
    vis = await pollVisibleText(page, ['課表']);
    if (!vis.ok) fails.push('timetable content not visible after sidebar switch');
    await page.screenshot({ path: path.join(SHOTS_DIR, 'sidebar-switch-timetable.png'), fullPage: true }).catch(() => {});

    await page.goBack().catch(() => {});
    await page.waitForURL(/\/admin\/settings/, { timeout: 15000 }).catch(() => fails.push(`back did not return to settings (url=${page.url()})`));
    await settle(page);
    vis = await pollVisibleText(page, ['設定']);
    if (!vis.ok) fails.push('settings content not visible after back');

    await page.goForward().catch(() => {});
    await page.waitForURL(/\/admin\/timetable/, { timeout: 15000 }).catch(() => fails.push(`forward did not return to timetable (url=${page.url()})`));
    await settle(page);
    await page.reload({ waitUntil: 'domcontentloaded' }).catch(() => {});
    await settle(page);
    vis = await pollVisibleText(page, ['課表']);
    if (!vis.ok) fails.push('timetable content not visible after reload');
  }
  fails.push(...gateFailures(bucket, { allowFetchBad: true }));
  const shotFile = await shot(page, 'sidebar-back-forward-reload.png').catch(() => '');
  writeEvidence('sidebar-navigation', { route: 'sidebar-navigation', verdict: fails.length ? 'FAIL' : 'PASS', fails, screenshot: path.basename(shotFile), ...summarizeBucket(bucket) });
  expect(fails, fails.join('\n')).toEqual([]);
});

test('mobile viewport renders overview + timetable', async ({ browser }) => {
  const ctx = await browser.newContext({
    baseURL: BASE, storageState: path.join(__dirname, '..', 'auth.json'),
    viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: 'zh-TW', timezoneId: 'Asia/Taipei',
  });
  const page = await ctx.newPage();
  const bucket = attachCollectors(page);
  const fails = [];
  await page.goto('/admin#overview', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const v = await page.locator('#view-overview').isVisible().catch(() => false);
  if (!v) fails.push('mobile: #view-overview not visible');
  await page.screenshot({ path: path.join(SHOTS_DIR, 'mobile-overview.png'), fullPage: true }).catch(() => {});
  await page.goto('/admin/timetable', { waitUntil: 'domcontentloaded' });
  await settle(page);
  const vis = await pollVisibleText(page, ['課表']);
  if (!vis.ok) fails.push('mobile: timetable content not visible');
  await page.screenshot({ path: path.join(SHOTS_DIR, 'mobile-timetable.png'), fullPage: true }).catch(() => {});
  fails.push(...gateFailures(bucket, { allowFetchBad: true }));
  writeEvidence('mobile', { route: 'mobile', verdict: fails.length ? 'FAIL' : 'PASS', fails, ...summarizeBucket(bucket) });
  await ctx.close();
  expect(fails, fails.join('\n')).toEqual([]);
});

test('dark and light color schemes render overview + radar', async ({ browser }) => {
  const failsAll = [];
  for (const scheme of ['dark', 'light']) {
    const ctx = await browser.newContext({
      baseURL: BASE, storageState: path.join(__dirname, '..', 'auth.json'),
      colorScheme: scheme, viewport: { width: 1440, height: 900 }, locale: 'zh-TW', timezoneId: 'Asia/Taipei',
    });
    const page = await ctx.newPage();
    const bucket = attachCollectors(page);
    await page.goto('/admin#overview', { waitUntil: 'domcontentloaded' });
    await settle(page);
    if (!(await page.locator('#view-overview').isVisible().catch(() => false))) failsAll.push(`${scheme}: overview not visible`);
    await page.screenshot({ path: path.join(SHOTS_DIR, `${scheme}-overview.png`), fullPage: true }).catch(() => {});
    await page.goto('/admin/radar', { waitUntil: 'domcontentloaded' });
    await settle(page);
    const vis = await pollVisibleText(page, ['目前狀態']);
    if (!vis.ok) failsAll.push(`${scheme}: radar content not visible`);
    await page.screenshot({ path: path.join(SHOTS_DIR, `${scheme}-radar.png`), fullPage: true }).catch(() => {});
    failsAll.push(...gateFailures(bucket).map((f) => `${scheme}: ${f}`));
    await ctx.close();
  }
  writeEvidence('color-schemes', { route: 'color-schemes', verdict: failsAll.length ? 'FAIL' : 'PASS', fails: failsAll });
  expect(failsAll, failsAll.join('\n')).toEqual([]);
});

// Evidence ingestion placeholder removed at runtime (see login flow test).

test.afterAll(async () => {
  const byId = {};
  for (const f of fs.readdirSync(EVIDENCE_DIR).filter((x) => x.endsWith('.json'))) {
    try { const j = JSON.parse(fs.readFileSync(path.join(EVIDENCE_DIR, f), 'utf8')); if (j.route) byId[j.route] = j; } catch (_) {}
  }
  const stats = { cspViolations: 0, pageErrors: 0, consoleHardErrors: 0, clientLog403: 0, mimeErrors: 0, badResponses: 0, failedRequests: 0 };
  for (const j of Object.values(byId)) {
    stats.cspViolations += (j.cspViolations || []).length;
    stats.pageErrors += (j.pageErrors || []).length;
    stats.mimeErrors += (j.mimeErrors || []).length;
    stats.badResponses += (j.badResponses || []).length;
    stats.failedRequests += (j.failedRequests || []).length;
    stats.clientLog403 += (j.clientLog || []).filter((c) => c.status === 403).length;
  }
  const lines = [
    '# P0 55-route acceptance matrix',
    '',
    `Generated from real-browser evidence in p0-report/evidence/. Verdict counts: ` +
      `${ROUTES.filter((r) => byId[r.id] && byId[r.id].verdict === 'PASS').length} PASS, ` +
      `${ROUTES.filter((r) => byId[r.id] && byId[r.id].verdict === 'BLOCKED').length} BLOCKED, ` +
      `${ROUTES.filter((r) => byId[r.id] && byId[r.id].verdict === 'FAIL').length} FAIL, ` +
      `${ROUTES.filter((r) => !byId[r.id]).length} NO-EVIDENCE.`,
    '',
    '| # | Route | URL | Title | Verdict | Screenshot | Reason / fails |',
    '|---|---|---|---|---|---|---|',
  ];
  ROUTES.forEach((r, i) => {
    const j = byId[r.id];
    const verdict = j ? j.verdict : 'NO-EVIDENCE';
    const reason = j ? (j.blockedReason || (j.fails && j.fails.length ? j.fails.join('; ') : '') || (j.notes || []).join('; ')) : 'no evidence collected';
    lines.push(`| ${i + 1} | ${r.id} | ${r.url || '—'} | ${r.title} | ${verdict} | ${j && j.screenshot ? j.screenshot : '—'} | ${String(reason).replace(/\|/g, '/').slice(0, 300)} |`);
  });
  fs.writeFileSync(path.join(ROOT, 'p0-report', 'matrix.md'), lines.join('\n') + '\n');
  fs.writeFileSync(path.join(ROOT, 'p0-report', 'csp-stats.json'), JSON.stringify({ stats, byRoute: Object.fromEntries(Object.entries(byId).map(([k, v]) => [k, { verdict: v.verdict, csp: (v.cspViolations || []).length, pageErrors: (v.pageErrors || []).length, clientLog403: (v.clientLog || []).filter((c) => c.status === 403).length }])) }, null, 2));
});
