const { chromium } = require('playwright-core');
const fs = require('fs');
const ROUTES = JSON.parse(fs.readFileSync('/home/user/tronclass-agent/PROJECT/src/adapters/admin_web/static/workspace/routes.json', 'utf8'));
(async () => {
  const browser = await chromium.launch({ executablePath: '/tmp/chromium-manual', args: ['--no-sandbox','--no-zygote','--disable-gpu'] });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-TW' });
  const page = await ctx.newPage();
  const problems = [];
  for (const r of ROUTES) {
    if (!r.url || r.url.includes('{*path}') || !r.url.startsWith('/admin')) continue;
    const u = 'http://127.0.0.1:18999' + r.url;
    try {
      await page.goto(u, { waitUntil: 'domcontentloaded', timeout: 15000 });
      await page.waitForTimeout(900);
      const t = await page.title();
      const srcTitle = await page.evaluate(() => {
        // fetch the RAW template to compare source <title> vs runtime title
        return fetch(location.pathname + '?harness-raw=1').then(r => r.text()).then(html => {
          const m = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
          return m ? m[1].trim() : null;
        }).catch(() => null);
      });
      const expect = r.title;
      const diffs = [];
      if (expect && t !== expect) diffs.push(`runtime="${t}" != routes.json="${expect}"`);
      if (srcTitle && t !== srcTitle) diffs.push(`runtime="${t}" != source<title>="${srcTitle}"`);
      if (diffs.length) problems.push({ route: r.url, id: r.id, diffs });
    } catch (e) {
      problems.push({ route: r.url, id: r.id, diffs: ['LOAD-FAIL ' + e.message.slice(0, 60)] });
    }
  }
  console.log('checked routes, problems:', problems.length);
  for (const p of problems) console.log(JSON.stringify(p));
  await browser.close();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
