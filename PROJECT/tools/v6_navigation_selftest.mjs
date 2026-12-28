#!/usr/bin/env node
/* ══════════════════════════════════════════════════════════════════════════
   v6_navigation_selftest.mjs — App Shell 導覽控制器的離線自我測試
   --------------------------------------------------------------------------
   用法：node tools/v6_navigation_selftest.mjs
   依賴：僅 Node 內建模組（fs / url / assert）。不安裝任何套件、不連網、
         不啟動瀏覽器、不需要 cargo。

   測什麼（都是「讀真實原始碼」後直接驗證，不是複製一份邏輯來測）：
     1. navigation.js 的純函式區塊 —— 直接切片原始碼後在本檔內求值，
        因此來源被改動時測試會立刻跟上（不會有「測試和實作各寫一份」的問題）。
     2. routes.json 契約 —— id 唯一、parent/back 可解析、每個 shell route
        都有 factory 與 styles，且檔名符合白名單規則。
     3. detection-schedule.css 的範圍化 —— 每一條版面規則都必須掛在
        [data-tc6-page="detection-schedule"] 之下（P1-03 不污染其他頁面）。
     4. detection_schedule.html —— 有且只有一個 [data-workspace-content]、
        沒有 inline <script>、沒有 inline <style>、外部資產指向白名單。

   不做什麼：本檔不模擬 DOM，因此 controller 的 DOM 行為（掛載／解除／
   history／捲動）不在這裡驗證。那部分需要瀏覽器與已部署的伺服器。
   ══════════════════════════════════════════════════════════════════════════ */

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const repo = join(here, '..');
const WEB = join(repo, 'src/adapters/admin_web/static');

const results = [];
function check(name, fn) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (error) {
    results.push({ name, ok: false, error: error && error.message ? error.message : String(error) });
  }
}

/* ── 1. 從原始碼切出純函式區塊並求值 ────────────────────────────────────── */

const NAV_SRC = readFileSync(join(WEB, 'workspace/navigation.js'), 'utf8');
/* 區塊界線：`── 0. 常數` 的註解結束後，到 `── 2. Factory` 的註解開始前
   （含常數與純函式；建構子與 DOM 部分不在此切片內）。
   兩者都是 navigation.js 內的固定標題註解；找不到就直接讓測試失敗，
   避免「切片位置默默跑掉、測到不相干的程式碼」。 */
const markerStart = NAV_SRC.indexOf('── 0. 常數');
assert.ok(markerStart > 0, 'navigation.js 缺少「0. 常數」區塊標題');
const HELPER_START = NAV_SRC.indexOf('*/', markerStart) + 2;
const HELPER_END = NAV_SRC.indexOf('/* ── 2. Factory');
assert.ok(HELPER_END > HELPER_START, 'navigation.js 缺少「2. Factory」區塊標題');

const helperSlice = NAV_SRC.slice(HELPER_START, HELPER_END);
const TC = new Function(`${helperSlice}\nreturn HELPERS;`)();

const ORIGIN = 'https://panel.example';
const loc = (pathname, hash = '', search = '') => ({ pathname, hash, search });

const ROUTES = JSON.parse(readFileSync(join(WEB, 'workspace/routes.json'), 'utf8'));
const byId = id => ROUTES.find(route => route.id === id);

/* ── 2. 純函式行為 ─────────────────────────────────────────────────────── */

check('normalizePath：去尾斜線、空路徑視為 /', () => {
  assert.equal(TC.normalizePath('/admin/'), '/admin');
  assert.equal(TC.normalizePath('/admin'), '/admin');
  assert.equal(TC.normalizePath(''), '/');
  assert.equal(TC.normalizePath('/'), '/');
});

check('parseRouteUrl：同源通過，跨來源／非 http 一律 null', () => {
  assert.equal(TC.parseRouteUrl('/admin/detection-schedule', ORIGIN).pathname, '/admin/detection-schedule');
  assert.equal(TC.parseRouteUrl('admin/relative#x', ORIGIN).hash, '#x');
  assert.equal(TC.parseRouteUrl('https://evil.example/admin', ORIGIN), null);
  assert.equal(TC.parseRouteUrl('javascript:alert(1)', ORIGIN), null);
  assert.equal(TC.parseRouteUrl('//evil.example/admin', ORIGIN), null);
  assert.equal(TC.parseRouteUrl('', ORIGIN), null);
  assert.equal(TC.parseRouteUrl(null, ORIGIN), null);
});

check('parseRouteUrl：origin 為 null（沙箱 iframe）時不拋錯', () => {
  assert.equal(TC.parseRouteUrl('/admin', 'null'), null);
});

check('matchRoute：/admin 依 hash 選分頁，無 hash 退回 overview', () => {
  assert.equal(TC.matchRoute(ROUTES, loc('/admin', '#accounts'), ORIGIN).id, 'accounts');
  assert.equal(TC.matchRoute(ROUTES, loc('/admin', '#rollcall'), ORIGIN).id, 'attendance');
  assert.equal(TC.matchRoute(ROUTES, loc('/admin', ''), ORIGIN).id, 'overview');
  assert.equal(TC.matchRoute(ROUTES, loc('/admin/', ''), ORIGIN).id, 'overview');
});

check('matchRoute：深層路徑與未知路徑', () => {
  assert.equal(TC.matchRoute(ROUTES, loc('/admin/detection-schedule'), ORIGIN).id, 'detection-schedule');
  assert.equal(TC.matchRoute(ROUTES, loc('/admin/radar/input'), ORIGIN).id, 'radar-input');
  assert.equal(TC.matchRoute(ROUTES, loc('/no/such/page'), ORIGIN), null);
});

check('matchRoute：hash 帶 query 時仍能命中', () => {
  const route = TC.matchRoute(ROUTES, loc('/admin', '#overview', '?token=abc'), ORIGIN);
  assert.equal(route.id, 'overview');
});

check('isMountable：只有 shell:true 且 factory 合法才算', () => {
  assert.equal(TC.isMountable(byId('detection-schedule'), ORIGIN), true);
  // Phase 3.4 之後 files／ai 也是 shell 路由，兩者都必須可掛載；
  // 負面案例改用仍是 host 分頁的 dashboard（shell:false）。
  assert.equal(TC.isMountable(byId('files'), ORIGIN), true);
  assert.equal(TC.isMountable(byId('ai'), ORIGIN), true);
  assert.equal(TC.isMountable(byId('dashboard'), ORIGIN), false);
  assert.equal(TC.isMountable({ shell: true, url: '/x', factory: '../evil.js' }, ORIGIN), true,
    'isMountable 只檢查「有沒有 factory 字串」，檔名合法性由 pageAssetUrl 擋');
  assert.equal(TC.isMountable({ shell: true, url: '/x' }, ORIGIN), false);
  assert.equal(TC.isMountable({ shell: true, url: 'https://evil.example/x', factory: 'a.js' }, ORIGIN), false);
  assert.equal(TC.isMountable(null, ORIGIN), false);
});

check('isHost：dashboard 分頁為宿主，遷移頁不是', () => {
  assert.equal(TC.isHost(byId('overview')), true);
  assert.equal(TC.isHost(byId('accounts')), true);
  assert.equal(TC.isHost(byId('detection-schedule')), false);
  assert.equal(TC.isHost(byId('files')), false);
});

check('pageAssetUrl：只接受 pages/ 下的扁平 name.js｜name.css', () => {
  assert.equal(TC.pageAssetUrl('detection-schedule.js'), '/admin/static/workspace/pages/detection-schedule.js');
  assert.equal(TC.pageAssetUrl('a.css'), null, 'factory 不接受 .css');
  assert.equal(TC.pageAssetUrl('../navigation.js'), null);
  assert.equal(TC.pageAssetUrl('sub/a.js'), null);
  assert.equal(TC.pageAssetUrl('/etc/passwd'), null);
  assert.equal(TC.pageAssetUrl('A.js'), null, '只允許小寫');
  assert.equal(TC.pageAssetUrl('a b.js'), null);
  assert.equal(TC.pageAssetUrl(''), null);
  assert.equal(TC.pageAssetUrl(undefined), null);
});

check('allowedStyleUrls：擋掉白名單目錄以外的樣式', () => {
  const route = {
    styles: [
      '/admin/static/workspace/pages/detection-schedule.css',
      '/admin/static/workspace/pages/detection-schedule.css',   // 重複 → 去重
      '/admin/static/theme.css',                                 // 目錄不對
      '/admin/static/workspace/pages/../theme.css',               // 跳目錄
      '/admin/static/workspace/pages/evil.css?x=1',               // 帶 query
      'https://evil.example/x.css',
    ],
  };
  assert.deepEqual(TC.allowedStyleUrls(route), ['/admin/static/workspace/pages/detection-schedule.css']);
  assert.deepEqual(TC.allowedStyleUrls({}), []);
  assert.deepEqual(TC.allowedStyleUrls(null), []);
});

check('classifyFetch：401／403／重導／非 HTML／正常', () => {
  const base = { isHtml: true, finalPath: '/admin/detection-schedule', wantPath: '/admin/detection-schedule' };
  assert.equal(TC.classifyFetch({ ...base, status: 401, ok: false }), 'auth');
  assert.equal(TC.classifyFetch({ ...base, status: 403, ok: false }), 'auth');
  assert.equal(TC.classifyFetch({ ...base, status: 500, ok: false }), 'error');
  assert.equal(TC.classifyFetch({ ...base, status: 200, ok: true }), 'ok');
  assert.equal(TC.classifyFetch({ ...base, status: 200, ok: true, isHtml: false }), 'not-html');
  assert.equal(
    TC.classifyFetch({ ...base, status: 200, ok: true, finalPath: '/admin' }),
    'redirect',
    'session 過期被導回登入頁時不得掛載',
  );
  assert.equal(
    TC.classifyFetch({ ...base, status: 401, ok: false, isHtml: false }),
    'auth',
    '401 優先於其他判定',
  );
});

check('hostViewOf：host route 對應 dashboard 的 data-view', () => {
  assert.equal(TC.hostViewOf(byId('overview')), 'overview');
  assert.equal(TC.hostViewOf(byId('accounts')), 'accounts');
  assert.equal(TC.hostViewOf(byId('attendance')), 'rollcall');
  assert.equal(TC.hostViewOf(byId('materials-view')), 'materials');
  assert.equal(TC.hostViewOf(byId('timetable-view')), 'timetable');
  assert.equal(TC.hostViewOf(byId('dashboard')), 'overview');
  assert.equal(TC.hostViewOf({ id: 'x', view: 'rollcall' }), 'rollcall');
});

/* ── 3. routes.json 契約 ──────────────────────────────────────────────── */

check('routes.json：id 唯一、parent/back 都可解析（對齊 Rust 端測試）', () => {
  const ids = new Set();
  for (const route of ROUTES) {
    assert.ok(route.id, 'route 缺少 id');
    assert.ok(!ids.has(route.id), `重複 id：${route.id}`);
    ids.add(route.id);
    if (typeof route.url === 'string') {
      assert.ok(route.url.startsWith('/') && !route.url.startsWith('//'), `url 不合法：${route.url}`);
    }
  }
  for (const route of ROUTES) {
    for (const key of ['parent', 'back']) {
      if (route[key]) assert.ok(ids.has(route[key]), `${route.id}.${key} 指向不存在的 route`);
    }
  }
});

check('routes.json：每個 shell route 都有合法 factory 與 styles', () => {
  const shellRoutes = ROUTES.filter(route => route.shell === true);
  assert.ok(shellRoutes.length >= 1, '至少要有一個 shell route（試點）');
  for (const route of shellRoutes) {
    assert.equal(typeof route.factory, 'string', `${route.id} 缺少 factory`);
    assert.ok(TC.pageAssetUrl(route.factory), `${route.id}.factory 檔名不合法`);
    for (const style of route.styles || []) {
      assert.deepEqual(TC.allowedStyleUrls({ styles: [style] }), [style], `${route.id} 的 style 不在白名單目錄`);
    }
  }
});

check('routes.json：host route 一定有 nonzero 的 view 對應', () => {
  for (const route of ROUTES.filter(item => item.host === true)) {
    const view = TC.hostViewOf(route);
    assert.ok(typeof view === 'string' && view.length > 0, `${route.id} 缺少 view`);
  }
});

check('routes.json：例外流程保持 native（不誤攔截）', () => {
  for (const id of ['logout', 'oidc', 'share-public', 'file-download', 'scanner', 'proxy']) {
    const route = byId(id);
    assert.ok(route, `缺少 route：${id}`);
    assert.notEqual(route.shell, true, `${id} 不應標記為 shell`);
    assert.notEqual(route.host, true, `${id} 不應標記為 host`);
  }
});

/* ── 4. 頁面 CSS 範圍化（P1-03） ───────────────────────────────────────── */

function topLevelSelectors(css) {
  const out = [];
  let depth = 0;
  let buffer = '';
  for (let i = 0; i < css.length; i++) {
    const ch = css[i];
    if (ch === '/' && css[i + 1] === '*') {
      const end = css.indexOf('*/', i + 2);
      i = end === -1 ? css.length : end + 1;
      continue;
    }
    if (ch === '{') {
      if (depth === 0) out.push(buffer.trim());
      depth += 1;
      buffer = '';
      continue;
    }
    if (ch === '}') { depth -= 1; buffer = ''; continue; }
    if (depth === 0) buffer += ch;
  }
  return out.filter(selector => selector && !selector.startsWith('@'));
}

check('detection-schedule.css：每一條版面規則都在 data-tc6-page 之下', () => {
  const css = readFileSync(join(WEB, 'workspace/pages/detection-schedule.css'), 'utf8');
  const SCOPE = '[data-tc6-page="detection-schedule"]';
  const selectors = topLevelSelectors(css);
  assert.ok(selectors.length > 50, `解析到的 selector 太少（${selectors.length}），可能解析失敗`);
  const offenders = [];
  for (const group of selectors) {
    for (const selector of group.split(',')) {
      const sel = selector.replace(/\s+/g, ' ').trim();
      if (!sel) continue;
      const scoped =
        sel.startsWith(SCOPE) ||
        sel.startsWith('body' + SCOPE) ||
        sel === ':root' ||
        sel.startsWith('html[data-theme') ||
        sel.startsWith('html[data-workspace-mounted');
      if (!scoped) offenders.push(sel);
    }
  }
  assert.deepEqual(offenders, [], `以下 selector 會外洩到其他頁面：\n  ${offenders.join('\n  ')}`);
});

check('detection-schedule.css：不得自行宣告 --ds-*（只可透過 var() 消費全站 token）', () => {
  /* PHASE 4.6.1：全站色票層（workspace.css 的 --ds-*）已成為唯一來源，頁面只「消費」不「宣告」。
     原本的斷言是「整份檔案不得出現 --ds-」，但頁面現在必須寫 var(--ds-bg) 才吃得到全站色票；
     因此改成更精確（也仍然嚴格）的版本：**宣告**一律禁止，消費必須包在 var() 裡。 */
  const css = readFileSync(join(WEB, 'workspace/pages/detection-schedule.css'), 'utf8');
  const stripped = css.replace(/\/\*[\s\S]*?\*\//g, '');
  const declared = [...stripped.matchAll(/(^|[;{\s])--ds-[a-z0-9-]+\s*:/g)].map(m => m[0].trim());
  assert.deepEqual(declared, [], `頁面不得宣告 --ds-*：${declared.join(', ')}`);
  const consumed = [...stripped.matchAll(/var\(--ds-[a-z0-9-]+/g)].map(m => m[0]);
  assert.ok(consumed.length > 0, '頁面應透過 var(--ds-*) 消費全站色票');
  assert.ok(stripped.includes('--dsx-bg'));
});

/* ── 5. 頁面 HTML ─────────────────────────────────────────────────────── */

const PAGE_HTML_RAW = readFileSync(join(WEB, 'detection_schedule.html'), 'utf8');
/* 測試看的是「標記」，不是註解裡的示範文字。 */
const PAGE_HTML = PAGE_HTML_RAW.replace(/<!--[\s\S]*?-->/g, '');

check('detection_schedule.html：只有一個內容區，且沒有巢狀 <main>', () => {
  const hits = PAGE_HTML.match(/<[a-z]+\b[^>]*data-workspace-content/g) || [];
  assert.equal(hits.length, 1, 'data-workspace-content 必須恰好一個真實標記');
  assert.equal(/<main\b/i.test(PAGE_HTML), false, '內容區用 div：掛載後會位於宿主 <main> 內，不可再巢狀 main');
});

check('detection_schedule.html：沒有 inline script／style（CSP 與不重播腳本）', () => {
  const inlineScripts = [...PAGE_HTML.matchAll(/<script\b([^>]*)>/gi)]
    .filter(match => !/\bsrc=/i.test(match[1]));
  assert.deepEqual(inlineScripts.map(match => match[0]), [], '不允許 inline <script>');
  const styles = [...PAGE_HTML.matchAll(/<style\b([^>]*)>/gi)];
  assert.deepEqual(styles.map(match => match[0]), [], '頁面樣式必須在外部白名單 CSS');
});

check('detection_schedule.html：外部資產指向 shell 白名單', () => {
  assert.ok(PAGE_HTML.includes('/admin/static/workspace/pages/detection-schedule.css'));
  assert.ok(PAGE_HTML.includes('/admin/static/workspace/pages/detection-schedule.js'));
  assert.ok(PAGE_HTML.includes('data-tc6-page="detection-schedule"'), 'body 需要範圍屬性');
});

check('detection_schedule.html：保留既有功能節點（P1-06）', () => {
  for (const id of ['account', 'statusBadge', 'usable', 'insideRate', 'outsideRate',
    'activeWindows', 'upcoming', 'serverTime', 'enabled', 'dsBefore', 'dsAfter',
    'outside', 'save', 'reload', 'message', 'lessons']) {
    assert.ok(PAGE_HTML.includes(`id="${id}"`), `缺少功能節點 #${id}`);
  }
});

/* ── 6. factory 功能完整性（靜態檢查） ────────────────────────────────── */

const FACTORY_SRC = readFileSync(join(WEB, 'workspace/pages/detection-schedule.js'), 'utf8');

check('factory：保留原本的 API 路徑與請求格式（P1-06）', () => {
  assert.ok(FACTORY_SRC.includes("'/admin/api/detection-schedule?account_id='"));
  assert.ok(FACTORY_SRC.includes("'/admin/api/detection-schedule'"));
  assert.ok(FACTORY_SRC.includes("'/admin/api/status?include_history=false'"));
  assert.ok(FACTORY_SRC.includes("method: 'POST'"));
  for (const key of ['account_id', 'enabled', 'minutes_before', 'minutes_after', 'outside_interval_secs']) {
    assert.ok(FACTORY_SRC.includes(key), `POST body 缺少欄位 ${key}`);
  }
});

check('factory：401／403 導回入口，且所有 fetch 都帶 signal（P1-02）', () => {
  assert.ok(FACTORY_SRC.includes("response.status === 401 || response.status === 403"));
  assert.ok(FACTORY_SRC.includes("location.replace('/admin')"));
  assert.equal((FACTORY_SRC.match(/fetch\(/g) || []).length, 1, '請求應集中在一處，才保證都帶 signal');
  assert.ok(FACTORY_SRC.includes('opts.signal = signal'));
});

check('factory：生命週期鉤子齊全，且 listener 綁 signal', () => {
  for (const hook of ['dirty()', 'leave()', 'dispose()']) {
    assert.ok(FACTORY_SRC.includes(hook), `缺少 ${hook}`);
  }
  assert.ok(FACTORY_SRC.includes('{ signal }'), 'addEventListener 需帶 signal');
  assert.ok(FACTORY_SRC.includes("register(ROUTE_ID"), 'factory 需向 TronclassWorkspacePages 註冊');
});

/* ── 7. 導覽控制器契約（靜態檢查；DOM 行為需瀏覽器） ──────────────────── */

check('navigation.js：不重播 HTML 內的 script、不使用 innerHTML 作為 HTML sink', () => {
  assert.equal(/insertAdjacentHTML|outerHTML\s*=|document\.write/.test(NAV_SRC), false);
  assert.equal(/\.innerHTML\s*=/.test(NAV_SRC), false, '掛載流程必須用 DOMParser + importNode');
  assert.ok(NAV_SRC.includes('new DOMParser()'));
  assert.ok(NAV_SRC.includes('document.importNode'));
  const scriptTags = [...NAV_SRC.matchAll(/createElement\('script'\)/g)];
  assert.equal(scriptTags.length, 1, '只允許透過白名單載入 factory 的一處 script 注入');
});

check('navigation.js：CSP／Trusted Types 未被放寬', () => {
  assert.equal(/trustedTypes\.createPolicy/.test(NAV_SRC), false, '不得在控制器新增 TT policy');
  assert.equal(/Content-Security-Policy/i.test(NAV_SRC), false);
});

check('navigation.js：401／403／非 HTML／逾時都有明確處理（P1-05）', () => {
  assert.ok(NAV_SRC.includes("fetched.kind === 'auth'"));
  assert.ok(NAV_SRC.includes("fetched.kind === 'redirect'"));
  assert.ok(NAV_SRC.includes("fetched.kind === 'not-html'"));
  assert.ok(NAV_SRC.includes('FETCH_TIMEOUT_MS'));
  assert.ok(NAV_SRC.includes('data-auth'), '必須檢查被取回文件的 data-auth');
  assert.ok(NAV_SRC.includes('tc6-shell-retry'), '錯誤狀態必須可重試');
});

check('navigation.js：不重新載入整頁、不碰後端監控 API', () => {
  assert.equal(/location\.reload\(\)/.test(NAV_SRC), true, '唯一允許的 reload 在 bfcache 還原（pageshow.persisted）');
  const reloadLines = NAV_SRC.split('\n')
    .map((line, index) => ({ line, index }))
    .filter(item => item.line.includes('location.reload()'));
  assert.equal(reloadLines.length, 1);
  assert.ok(reloadLines[0].line.includes('location.reload()'));
  assert.equal(/\/admin\/api\/(start|stop|force|reauth)/.test(NAV_SRC), false, '前端切換不得呼叫監控控制 API');
});

check('navigation.js：白名單資源載入有去重與失敗重試', () => {
  assert.ok(NAV_SRC.includes('factoryLoads'));
  assert.ok(NAV_SRC.includes('factoryLoads.delete(file)'), '失敗要能重試，不能永久快取錯誤');
  assert.ok(NAV_SRC.includes('link.disabled = true'), '頁面專用 CSS 切頁時要停用');
});

check('navigation.js：dirty／permitLeave／beforeunload 只有一處正本（P1-01）', () => {
  assert.equal((NAV_SRC.match(/function permitLeave/g) || []).length, 1);
  assert.equal((NAV_SRC.match(/function dirty/g) || []).length, 1);
  assert.equal((NAV_SRC.match(/addEventListener\('beforeunload'/g) || []).length, 1);
});


/* ── 8. Phase 2.2：歷史紀錄、CSP／Trusted Types、入口統一 ──────────────── */

const DASHBOARD = readFileSync(join(WEB, 'dashboard.html'), 'utf8');
const TT_INIT = readFileSync(join(WEB, 'js/trusted-types-init.js'), 'utf8');
const MOD_RS = readFileSync(join(repo, 'src/adapters/admin_web/mod.rs'), 'utf8');

/** 去掉註解，才不會把說明文字裡的 innerHTML 當成真的用到。 */
function stripComments(src) {
  return src.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:'"`\\])\/\/[^\n]*/g, '$1');
}

const NAV_CODE = stripComments(NAV_SRC);
const FACTORY_CODE = stripComments(FACTORY_SRC);

check('classifyPop：上一頁／下一頁／未知都判斷正確', () => {
  const stack = ['/admin#overview', '/admin/detection-schedule', '/admin#accounts'];
  assert.equal(TC.classifyPop('/admin#overview', stack, 1), 'back');
  assert.equal(TC.classifyPop('/admin#accounts', stack, 1), 'forward');
  assert.equal(TC.classifyPop('/elsewhere', stack, 1), 'unknown');
  assert.equal(TC.classifyPop('/admin/detection-schedule', stack, 1), 'unknown', '同一格不算方向');
  assert.equal(TC.classifyPop('/admin#overview/', stack, 1), 'back', '結尾斜線不影響');
  assert.equal(TC.classifyPop('/admin#overview', stack, 0), 'unknown', '最前面沒有上一頁');
  assert.equal(TC.classifyPop('/admin#overview', null, 0), 'unknown');
  assert.equal(TC.classifyPop('', stack, 1), 'unknown');
});

check('取消離頁不得用 pushState 假裝退回（會截斷下一頁並錯位）', () => {
  const start = NAV_SRC.indexOf('function onPopState');
  const end = NAV_SRC.indexOf('/* ── 12. 公開 API');
  assert.ok(start > 0 && end > start, '找不到 onPopState');
  const body = NAV_SRC.slice(start, end);
  assert.equal(body.includes('pushState'), false, 'onPopState 內不應再用 pushState 回捲');
  assert.ok(body.includes('revertPop('), '取消時要走 revertPop()');
  const revertAt = NAV_SRC.indexOf('function revertPop');
  const revertBody = NAV_SRC.slice(revertAt, revertAt + 600);
  assert.ok(revertAt > 0 && revertBody.includes('history.go('),
    '回捲要用 history.go() 回到原本那一格');
  assert.ok(body.includes('revertGuard'), '自己造成的 popstate 必須被吞掉');
  assert.ok(body.includes('resyncAfterRevert'), '回捲後要重新對齊畫面與 chrome');
});

check('permitLeave 有重入保護（連按上一頁不會疊出第二個 confirm）', () => {
  assert.ok(NAV_SRC.includes('leavePending'), '缺少 leavePending 守衛');
  assert.equal((NAV_SRC.match(/window\.confirm\(/g) || []).length, 1, 'confirm 只應有一處');
});

check('urlWithSearch：同 pathname 保留 query，跨 pathname 不沿用', () => {
  const origin = ORIGIN;
  const target = new URL('/admin/detection-schedule', origin);
  const same = new URL('/admin/detection-schedule?token=abc#x', origin);
  const other = new URL('/admin?token=abc', origin);
  assert.equal(TC.urlWithSearch(target, same).search, '?token=abc');
  assert.equal(TC.urlWithSearch(target, same).hash, '', '不應把來源的 hash 帶過去');
  assert.equal(TC.urlWithSearch(target, other).search, '', '跨 pathname 不沿用 query');
  assert.equal(TC.urlWithSearch(target, null).search, '');
  assert.equal(TC.urlWithSearch(null, same), null);
});

check('writeHistory 會保留目前 query（不再默默丟掉 ?token=…）', () => {
  const start = NAV_SRC.indexOf('function writeHistory');
  const body = NAV_SRC.slice(start, start + 900);
  assert.ok(body.includes('urlWithSearch('), 'writeHistory 需走 urlWithSearch');
  assert.ok(body.includes('historyStack'), 'writeHistory 要同步造訪堆疊');
});

check('canNavigate 存在，且 dashboard 的舊版入口用它決定要不要交給 router', () => {
  assert.ok(NAV_SRC.includes('canNavigate(rawUrl)'));
  assert.ok(DASHBOARD.includes('function openTab(ev, url)'), '缺少共用的分頁入口');
  assert.ok(DASHBOARD.includes('shell.canNavigate(url)'));
  assert.ok(DASHBOARD.includes('shell.navigate(url'), '接管時要呼叫 router');
  assert.equal(
    DASHBOARD.includes("location.assign('/admin/detection-schedule')"),
    false,
    '已遷移分頁不得再直接 location.assign',
  );
  const openTabs = DASHBOARD.match(/openTab\(ev,'\/admin\/[a-z-]+'\)/g) || [];
  assert.ok(openTabs.length >= 6, `桌面膠囊列應全部改走 openTab（目前 ${openTabs.length}）`);
});

check('CSP：未放寬 script-src／style-src，且仍強制 Trusted Types', () => {
  /* 只取「正式送出」的那一條 CSP 字串；Report-Only 版本刻意帶 'unsafe-inline'
     用於觀察 style-src-attr，拿它來判斷會誤判。 */
  const enforcing = MOD_RS.match(/"default-src 'self'; [^"]*"/);
  assert.ok(enforcing, '找不到正式 CSP 字串');
  const csp = enforcing[0];
  assert.ok(csp.includes("script-src 'self'{script_extra}"), 'script-src 必須維持 self + hash');
  assert.ok(csp.includes("script-src-attr 'none'"), 'inline 事件屬性必須維持封鎖');
  assert.ok(csp.includes("style-src 'self'{style_extra}"), 'style-src 必須維持 self + hash');
  assert.ok(csp.includes("require-trusted-types-for 'script'"), 'TT 強制不可移除');
  assert.ok(csp.includes('trusted-types default dompurify'), '只允許 default／dompurify 兩個 policy');
  assert.equal(/script-src[^;]*'unsafe-inline'/.test(csp), false, 'script-src 不得出現 unsafe-inline');
});

check('Trusted Types default policy：createScriptURL 只放行同源', () => {
  assert.ok(TT_INIT.includes("createPolicy('default'"));
  const fn = TT_INIT.match(/createScriptURL:\s*function[\s\S]{0,400}?\n\s*\},/);
  assert.ok(fn, '找不到 default policy 的 createScriptURL');
  const body = fn[0];
  assert.ok(body.includes('url.origin === window.location.origin'), '必須比對同源');
  assert.ok(body.includes('throw'), '非同源必須丟例外');
  assert.equal(/return\s+String\(value\)\s*;/.test(body), false, '不得無條件放行');
});

check('導覽流程沒有任何 HTML 字串 sink（TT 不會被觸發）', () => {
  for (const [name, code] of [['navigation.js', NAV_CODE], ['pages/detection-schedule.js', FACTORY_CODE]]) {
    for (const sink of ['innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write',
      'createContextualFragment', 'setHTML', 'eval(', 'new Function']) {
      assert.equal(code.includes(sink), false, `${name} 使用了 ${sink}`);
    }
  }
  assert.ok(NAV_CODE.includes('new DOMParser()'));
  assert.ok(NAV_CODE.includes('document.importNode'));
});

check('script.src 是 TT sink，必須有 try/catch 轉成可重試錯誤', () => {
  const at = NAV_CODE.indexOf('script.src = url');
  assert.ok(at > 0, '找不到 script.src 指派');
  const before = NAV_CODE.slice(Math.max(0, at - 400), at);
  const after = NAV_CODE.slice(at, at + 400);
  assert.ok(before.includes('try {'), 'script.src 必須包在 try 內');
  assert.ok(after.includes('catch'), '需要 catch 把 TT 拒絕轉成載入錯誤');
  assert.ok(after.includes('factoryLoads.delete(file)'), '失敗要能重試');
});

check('唯一會被動態載入的 script 就是白名單 factory', () => {
  const created = (NAV_CODE.match(/createElement\('script'\)/g) || []).length;
  assert.equal(created, 1);
  const srcAssigns = (NAV_CODE.match(/\.src\s*=/g) || []).length;
  assert.equal(srcAssigns, 1);
});


check('掛載一開始就寫 history（失敗時網址仍可重試、可用上一頁離開）', () => {
  const mountAt = NAV_SRC.indexOf('async function mountPage');
  const body = NAV_SRC.slice(mountAt, NAV_SRC.indexOf('/* ── 10. 回到宿主'));
  const writeAt = body.indexOf('if (opts.push) writeHistory(route, true)');
  const fetchAt = body.indexOf('fetchShellDocument(route');
  assert.ok(writeAt > 0, 'mountPage 內找不到提前寫 history');
  assert.ok(fetchAt > writeAt, 'history 必須早於 fetch');
  assert.ok(body.includes('finish(route, { push: false })'), 'finish 不可再 push 一次');
});

check('失敗狀態會同步 chrome（避免網址是 B、頁首寫 A）', () => {
  const at = NAV_SRC.indexOf('function showState');
  const body = NAV_SRC.slice(at, at + 1200);
  assert.ok(body.includes("state === 'error'"), '缺少錯誤狀態');
  assert.ok(body.includes('markActive(route)'), '錯誤狀態要更新 active 狀態');
  assert.ok(body.includes('display(route.id)'), '錯誤狀態要更新 breadcrumb');
});

check('快速切換：過期請求會被 mountSeq 作廢，且不會覆蓋新頁面', () => {
  const body = NAV_SRC.slice(NAV_SRC.indexOf('async function mountPage'),
    NAV_SRC.indexOf('/* ── 10. 回到宿主'));
  const guards = (body.match(/seq !== mountSeq/g) || []).length;
  assert.ok(guards >= 5, `過期請求的檢查點太少（${guards}）`);
  assert.ok(body.includes('teardown()'), '每次掛載前都要 teardown 上一頁');
  assert.ok(body.includes('next?.dispose?.()'), '掛載完成但已被切走時要立刻釋放');
});

check('生命週期：abort → leave → dispose 順序固定，且每頁一個 controller', () => {
  const at = NAV_SRC.indexOf('function teardown');
  const body = NAV_SRC.slice(at, at + 500);
  const abortAt = body.indexOf('scope.abort()');
  const leaveAt = body.indexOf('previous.leave?.()');
  const disposeAt = body.indexOf('previous.dispose?.()');
  assert.ok(abortAt > 0 && leaveAt > abortAt && disposeAt > leaveAt, '順序必須是 abort → leave → dispose');
  assert.ok(body.includes('++mountSeq'), 'teardown 要作廢進行中的掛載');
});

check('回宿主時停用頁面 CSS；關閉時移除所有頁面樣式', () => {
  const unmount = NAV_SRC.slice(NAV_SRC.indexOf('function unmountToHost'),
    NAV_SRC.indexOf('/* ── 11. 導覽入口'));
  assert.ok(unmount.includes('link.disabled = true'), '回宿主要停用頁面 CSS');
  assert.ok(unmount.includes('delete box.dataset.tc6Page'), '回宿主要清掉樣式範圍屬性');
  const dispose = NAV_SRC.slice(NAV_SRC.indexOf('function dispose()'),
    NAV_SRC.indexOf('/* ── 14. 啟動'));
  assert.ok(dispose.includes('link.remove()'), 'dispose 要移除頁面樣式');
});


check('未儲存狀態會曝露成 html[data-tc6-dirty]（可觀察、可測）', () => {
  const at = NAV_SRC.indexOf('function updateDirty');
  const body = NAV_SRC.slice(at, at + 500);
  assert.ok(body.includes("root.dataset.tc6Dirty = '1'"), 'dirty 時要標記');
  assert.ok(body.includes('delete root.dataset.tc6Dirty'), '乾淨時要移除');
  assert.ok(body.includes("addEventListener('beforeunload'"), '仍需掛 beforeunload');
});

check('回宿主：會重新同步 outlet 宿主屬性，且 history 由 finish() 寫', () => {
  const start = NAV_SRC.indexOf('function unmountToHost');
  const body = NAV_SRC.slice(start, NAV_SRC.indexOf('/* ── 11. 導覽入口'));
  assert.ok(body.includes('outlet(false)'), '移除 outlet 後要重新同步 data-tc6-outlet-host');
  assert.ok(body.includes('finish(route, opts)'), '回宿主要寫 history（push／replace 由 opts 決定）');
  assert.equal(body.includes('finish(route, { push: false })'), false,
    '回宿主沒有非同步載入，不可固定 push:false（否則網址會停在舊頁）');
});

check('hashchange 會同步 current()，但不會自行掛載', () => {
  const start = NAV_SRC.indexOf('function onHashChange');
  assert.ok(start > 0, '缺少 onHashChange');
  const body = NAV_SRC.slice(start, start + 700);
  assert.ok(body.includes('currentId = route.id'));
  assert.equal(body.includes('mountPage('), false, 'hashchange 不應觸發掛載');
  assert.equal(body.includes('unmountToHost('), false, 'hashchange 不應觸發卸載');
  assert.ok(NAV_SRC.includes("addEventListener('hashchange'"));
});

/* ── 輸出 ─────────────────────────────────────────────────────────────── */

const failed = results.filter(item => !item.ok);
for (const item of results) {
  if (item.ok) console.log(`  ok   ${item.name}`);
  else console.log(`  FAIL ${item.name}\n       ${item.error}`);
}
console.log(`\n${results.length - failed.length}/${results.length} passed`);
process.exit(failed.length ? 1 : 0);
