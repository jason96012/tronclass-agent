// Legitimate test-session bootstrap through the REAL login UI:
//   1. log in with the seeded upstream password (POST /admin/api/login);
//   2. the server marks the session must_change_password, the login page
//      redirects to /admin/password?first=1;
//   3. set the Dashboard password there (POST /admin/api/password);
//   4. save storageState for the route specs.
// No cookies are forged and no API is intercepted.
const { chromium } = require('@playwright/test');
const path = require('path');

const BASE = process.env.P0_BASE || 'http://127.0.0.1:18999';
const USER = process.env.P0_ADMIN_USER || 'admin_test';
const UPSTREAM_PASS = process.env.P0_ADMIN_PASS || 'testadminpass';
const DASH_PASS = process.env.P0_DASH_PASS || 'TestDash!9999';

module.exports = async function globalSetup() {
  const browser = await chromium.launch();
  const context = await browser.newContext({ baseURL: BASE, locale: 'zh-TW', timezoneId: 'Asia/Taipei' });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`); });

  await page.goto('/admin', { waitUntil: 'domcontentloaded' });
  await page.locator('#loginUsername').fill(USER);
  await page.locator('#loginPassword').fill(UPSTREAM_PASS);
  await page.locator('#loginBtn').click();

  // First login with only an upstream password must land on forced password setup.
  try {
    await page.waitForURL(/\/admin\/password/, { timeout: 20_000 });
  } catch (_) {
    // If the account already has a Dashboard password (reused DB), we should
    // arrive at the dashboard directly; anything else is surfaced below.
    if (!/\/admin/.test(page.url())) throw new Error(`login did not reach dashboard/password, url=${page.url()}`);
  }

  if (/\/admin\/password/.test(page.url())) {
    await page.locator('#nw').fill(DASH_PASS);
    await page.locator('#cf').fill(DASH_PASS);
    await page.locator('#save').click();
    await page.waitForURL(/\/admin(#|$)/, { timeout: 20_000 });
  }

  // After first-password setup the page lands on /admin#guide (onboarding);
  // navigate to the overview explicitly before asserting it renders.
  await page.goto('/admin#overview', { waitUntil: 'domcontentloaded' });
  // Dashboard must actually render (tabs + overview view), not just a shell.
  try {
    await page.locator('.tab[data-view="overview"]').first().waitFor({ state: 'visible', timeout: 20_000 });
    await page.locator('#view-overview').waitFor({ state: 'visible', timeout: 20_000 });
  } catch (e) {
    const diag = await page.evaluate(() => ({
      url: location.href,
      title: document.title,
      htmlClass: document.documentElement.className,
      bodyClass: document.body ? document.body.className : '',
      hasLoginUser: !!document.getElementById('loginUsername'),
      loginMsg: (document.getElementById('loginMsg') || {}).textContent || '',
      pwMsg: (document.getElementById('msg') || {}).textContent || '',
      tabCount: document.querySelectorAll('.tab[data-view]').length,
      overviewDisplay: (() => { const el = document.getElementById('view-overview'); return el ? getComputedStyle(el).display : 'no-el'; })(),
      text: (document.body ? document.body.innerText : '').slice(0, 600),
    })).catch(() => ({ url: page.url() }));
    const cookies = await context.cookies().catch(() => []);
    throw new Error(`dashboard not rendered after bootstrap: ${JSON.stringify({ diag, cookies: cookies.map(c => ({ name: c.name, domain: c.domain, path: c.path, secure: c.secure, httpOnly: c.httpOnly })), errors: errors.slice(0, 10) })}`);
  }
  await page.waitForTimeout(800);

  const fatal = errors.filter((e) => /Content Security Policy|Refused|頁面資源載入失敗/.test(e));
  if (fatal.length) throw new Error(`bootstrap hit app errors:\n${fatal.join('\n')}`);

  await context.storageState({ path: path.join(__dirname, 'auth.json') });
  await browser.close();
};
