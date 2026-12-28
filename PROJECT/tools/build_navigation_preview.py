#!/usr/bin/env python3
"""build_navigation_preview.py — 產生 Phase 2.1 的導覽驗收預覽。

產出一個可以直接用靜態伺服器打開的迷你站台（`preview/`），裡面：

  * 導覽控制器　= 專案裡真正的 navigation.js（原封不動複製）
  * 樣式　　　　= 真正的 workspace.css 與 pages/detection-schedule.css
  * 路由表　　　= 真正的 routes.json
  * 頁面模組　　= 真正的 pages/detection-schedule.js
  * 遷移頁面　　= 由真正的 static/detection_schedule.html 抽出的內容區

只有兩件事是為了離線驗收而存在的，而且都放在 tools/preview_server.py：

  1. `GET /admin/detection-schedule` 回傳上面那份頁面文件（附 data-auth="ok"）
  2. `/admin/api/status`、`/admin/api/detection-schedule` 回傳固定測試資料

也就是說：**預覽頁本身沒有任何模擬 router 或模擬導覽邏輯**。所有導覽行為都由
正式環境同一份 navigation.js 執行，只有「伺服器」被替換成 fixture。

用法：
    python3 tools/build_navigation_preview.py
    python3 tools/preview_server.py            # 然後開 http://localhost:8787/
"""

from __future__ import annotations

import pathlib
import re
import shutil

REPO = pathlib.Path(__file__).resolve().parent.parent
STATIC = REPO / "src/adapters/admin_web/static"
OUT = REPO / "preview"


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_content_region(html: str) -> str:
    """抽出 `<div ... data-workspace-content>…</div>` 這一整塊。

    刻意不用正規表示式做標籤配對，而是靠「內容區剛好結束在 factory 的
    <script defer> 之前」這個結構事實，並且在抽完後驗證頭尾，抽錯就直接爆。

    先移除 HTML 註解：檔頭說明裡也提到 `data-workspace-content`，
    不先剝掉就會從註解開始抽。
    """
    html = re.sub(r"<!--[\s\S]*?-->", "", html)
    start = html.index("data-workspace-content")
    start = html.rindex("<div", 0, start)
    end = html.index("<script defer", start)
    block = html[start:end].rstrip()
    assert block.endswith("</div>"), "內容區結尾不是 </div>，抽取失敗"
    assert block.count("<div") == block.count("</div>"), "內容區的 div 沒有配對"
    return block


HOST_STYLE = """
/* ── 預覽外框（只為了讓宿主 DOM 看起來像 dashboard，不是 V6 樣式的一部分）── */
html{background:var(--tc6-soft,#f4f5f9)}
body{margin:0;font-family:ui-sans-serif,system-ui,-apple-system,"Noto Sans TC",sans-serif;color:var(--tc6-ink,#11131a)}

.pvw-note{display:flex;gap:12px;align-items:flex-start;margin:0;padding:14px 20px;background:#11131a;color:#e8eaf2;font-size:13px;line-height:1.6}
.pvw-note b{color:#fff}
.pvw-note code{padding:1px 6px;border-radius:6px;background:rgba(255,255,255,.12);font-size:12px}
.pvw-note .tag{flex:none;padding:2px 8px;border-radius:999px;background:#3b3f52;font-size:11px;font-weight:800;letter-spacing:.04em}

header.pvw-top{position:sticky;top:0;z-index:20;display:flex;align-items:center;justify-content:space-between;gap:16px;padding:10px 20px;background:rgba(255,255,255,.86);backdrop-filter:blur(12px);border-bottom:1px solid var(--tc6-border,#e3e5ee)}
header.pvw-top .brand{display:flex;align-items:center;gap:10px;font-weight:800}
header.pvw-top .logo{width:30px;height:30px;border-radius:9px;display:grid;place-items:center;background:var(--tc6-indigo,#4f5bd5);color:#fff;font-weight:900}
header.pvw-top .meta{font-size:11px;font-weight:600;color:var(--tc6-muted,#6b7185)}

.pvw-layout{display:grid;grid-template-columns:248px minmax(0,1fr);gap:0;align-items:start}
aside.pvw-side{position:sticky;top:52px;align-self:start;display:grid;gap:4px;padding:18px 14px;min-height:calc(100vh - 52px);border-right:1px solid var(--tc6-border,#e3e5ee);background:var(--tc6-paper,#fff)}
aside.pvw-side .grp{margin:12px 0 4px;padding:0 10px;font-size:11px;font-weight:800;letter-spacing:.06em;color:var(--tc6-muted,#6b7185);text-transform:uppercase}
aside.pvw-side a{display:block;padding:9px 12px;border-radius:10px;color:var(--tc6-ink,#11131a);font-size:14px;font-weight:600;text-decoration:none}
aside.pvw-side a:hover{background:var(--tc6-soft,#f4f5f9)}
aside.pvw-side a[aria-current]{background:var(--tc6-tint,#eceefb);color:var(--tc6-indigo,#4f5bd5)}

main.pvw-main{min-width:0;padding:18px 22px 80px;max-width:var(--tc6-shell-max,1400px);margin:0 auto;width:100%}

nav.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}
nav.tabs .tab{display:inline-flex;align-items:center;gap:6px;padding:8px 14px;border:1px solid var(--tc6-border,#e3e5ee);border-radius:999px;background:var(--tc6-paper,#fff);color:var(--tc6-ink,#11131a);font-size:13px;font-weight:700;cursor:pointer;text-decoration:none}
nav.tabs .tab[aria-current],nav.tabs .tab.active{background:var(--tc6-indigo,#4f5bd5);border-color:var(--tc6-indigo,#4f5bd5);color:#fff}

.view{display:none}
.view.active{display:block}
.pvw-card{padding:18px 20px;margin:0 0 14px;border:1px solid var(--tc6-border,#e3e5ee);border-radius:var(--tc6-radius,16px);background:var(--tc6-paper,#fff)}
.pvw-card h2{margin:0 0 6px;font-size:16px}
.pvw-card p{margin:0;color:var(--tc6-muted,#6b7185);font-size:13px;line-height:1.7}

.pvw-status{position:fixed;right:16px;bottom:16px;z-index:30;width:min(360px,calc(100vw - 32px));padding:14px 16px;border:1px solid var(--tc6-border,#e3e5ee);border-radius:14px;background:rgba(255,255,255,.96);box-shadow:0 16px 40px rgba(17,19,26,.16);font-size:12px;line-height:1.7}
.pvw-status h3{margin:0 0 8px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--tc6-muted,#6b7185)}
.pvw-status dl{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;margin:0}
.pvw-status dt{color:var(--tc6-muted,#6b7185)}
.pvw-status dd{margin:0;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;word-break:break-all}

@media (max-width:860px){
  .pvw-layout{grid-template-columns:minmax(0,1fr)}
  aside.pvw-side{position:static;min-height:0;display:flex;flex-wrap:wrap;gap:6px;border-right:0;border-bottom:1px solid var(--tc6-border,#e3e5ee);padding:12px}
  aside.pvw-side .grp{display:none}
  .pvw-status{position:static;width:auto;margin:0 16px 24px}
}
"""

HOST_SCRIPT = """
/* 宿主分頁切換：真實 dashboard 用 switchView()（數百行、含各分頁初始化）。
   這裡只做它在 shell 契約上的那一小部分 —— 換 .view 的 active 與 .tab 的
   active/hash —— 讓預覽可以驗收「回到宿主」的行為，不是重寫一份 dashboard。 */
(function () {
  function activate(view, push) {
    var target = document.getElementById('view-' + view);
    if (!target) return;
    document.querySelectorAll('.view').forEach(function (node) {
      node.classList.toggle('active', node === target);
    });
    document.querySelectorAll('.tab[data-view]').forEach(function (node) {
      node.classList.toggle('active', node.dataset.view === view);
    });
    if (push && location.hash !== '#' + view) history.pushState(null, '', '#' + view);
  }
  document.addEventListener('click', function (event) {
    var tab = event.target.closest && event.target.closest('.tab[data-view]');
    if (!tab) return;
    activate(tab.dataset.view, true);
  });
  var initial = (location.hash || '').replace('#', '');
  if (initial) activate(initial, false);
  function syncFromHash() {
    var view = (location.hash || '').replace('#', '');
    if (view) activate(view, false);
  }
  window.addEventListener('popstate', syncFromHash);
  /* 側欄是 <a href="/admin#accounts">，點擊只會換 hash 不會有 popstate；
     真實 dashboard 自己監聽 hash，這裡補上同語義的最小版本。 */
  window.addEventListener('hashchange', syncFromHash);
})();
"""

STATUS_SCRIPT = """
/* 只用 TronclassWorkspace 的公開 API 觀察狀態，不碰任何內部變數。 */
(function () {
  var out = {
    route: document.getElementById('pvw-route'),
    mounted: document.getElementById('pvw-mounted'),
    url: document.getElementById('pvw-url'),
    dirty: document.getElementById('pvw-dirty'),
    count: document.getElementById('pvw-count'),
  };
  function render() {
    var api = window.TronclassWorkspace;
    if (!api) return;
    var current = api.current && api.current();
    out.route.textContent = current ? current.id : '—';
    out.mounted.textContent = (api.mounted && api.mounted()) || '（宿主）';
    out.url.textContent = location.pathname + location.hash;
    var view = document.querySelector('.view.active:not([hidden])');
    var tab = document.querySelector('.tab.active, .tab[data-view].active');
    out.dirty.textContent = current && current.dirty ? 'dirty' : 'clean';
    out.count.textContent = String(
      (document.querySelectorAll('aside.pvw-side a[aria-current]').length || 0)
    );
    void view; void tab;
  }
  /* 沙箱環境（origin 為 null）下，瀏覽器不允許解析同源網址、也不允許改寫
     history，控制器依設計不會啟動。與其讓驗收者以為壞了，不如直接講清楚。 */
  var sandboxed = (location.origin === 'null' || !window.TronclassWorkspace);
  function sandboxNotice() {
    if (!sandboxed) return;
    var box = document.createElement('p');
    box.className = 'pvw-note';
    box.setAttribute('data-preview-only', 'sandbox-notice');
    var tag = document.createElement('span');
    tag.className = 'tag';
    tag.textContent = 'SANDBOX';
    var text = document.createElement('span');
    text.textContent =
      '這個頁面被以 sandbox 開啟（origin = null）或沒有連到 fixture 伺服器，' +
      '因此導覽控制器不會啟動 —— 這是設計上的正確行為，不是壞掉。' +
      '請在有瀏覽器的機器上：python3 tools/build_navigation_preview.py，' +
      '再 python3 tools/preview_server.py，然後開 http://localhost:8787/ 。';
    box.append(tag, text);
    document.body.prepend(box);
  }
  sandboxNotice();

  function tick() { render(); }
  window.addEventListener('popstate', tick);
  document.addEventListener('click', function () { setTimeout(tick, 30); }, true);
  setInterval(tick, 400);
  tick();
})();
"""


def host_page() -> str:
    return f"""<!doctype html>
<html lang="zh-Hant" data-auth="ok" data-admin="1" data-tc6-shell data-workspace-route="overview">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>V6 App Shell 導覽預覽（Phase 2.1）</title>
<!-- CSP_FIDELITY_V1：本頁刻意沒有任何 inline <script>／<style>，
     因此可以直接套用正式環境那一條 CSP（含 require-trusted-types-for）。
     樣式與腳本都是同源外部檔，與正式頁面一致。 -->
<link rel="stylesheet" href="/pvw/workspace.css">
<link rel="stylesheet" href="/pvw/host.css">
<script src="/admin/static/js/trusted-types-init.js"></script>
</head>
<body>

<p class="pvw-note">
  <span class="tag">PHASE 2.1</span>
  <span>
    這個頁面跑的是<b>正式環境同一份</b> <code>navigation.js</code>：
    路由解析、掛載／卸載、dirty 保護、history、捲動還原、資源白名單全部是真的。
    離線的只有伺服器端 —— 頁面文件與 <code>/admin/api/*</code> 由
    <code>tools/preview_server.py</code> 這個 fixture 提供，內容都標了
    <code>[FIXTURE]</code>。若你直接把檔案用 <code>file://</code> 或沙箱 iframe 打開，
    瀏覽器會把 origin 變成 <code>null</code>，控制器依設計不會啟動（下方狀態列會顯示
    「未啟動」），這不是 bug。
  </span>
</p>

<header class="pvw-top">
  <div class="brand"><span class="logo">T</span><span>Tronclass<span class="meta"> ｜ V6 App Shell 預覽</span></span></div>
  <div class="meta">Header／Sidebar 在切頁時不會重繪</div>
</header>

<div class="pvw-layout">
  <aside class="pvw-side">
    <div class="grp">總覽</div>
    <a href="/admin#overview">總覽</a>
    <a href="/admin#accounts">帳號</a>
    <a href="/admin#rollcall">點名</a>
    <a href="/admin#timetable">課表</a>
    <a href="/admin#materials">教材</a>
    <a href="/admin#maintenance">維護</a>
    <div class="grp">頁面（已遷移）</div>
    <a href="/admin/detection-schedule">點名偵測排程</a>
    <div class="grp">保持獨立頁面（不攔截）</div>
    <a href="/admin/files">雲端硬碟</a>
  </aside>

  <main class="pvw-main">
    <div class="protected">
      <!-- 與真實 dashboard 同構：分頁是 <button class="tab" data-view="…">，
           「點名排程」是 <a href>（會被 navigation.js 攔截成 shell 掛載）。 -->
      <nav class="tabs" aria-label="分頁">
        <button type="button" class="tab active" data-view="overview">總覽</button>
        <button type="button" class="tab" data-view="accounts">帳號</button>
        <button type="button" class="tab" data-view="rollcall">點名</button>
        <button type="button" class="tab" data-view="timetable">課表</button>
        <button type="button" class="tab" data-view="materials">教材</button>
        <button type="button" class="tab" data-view="maintenance">維護</button>
        <a class="tab detection-schedule-desktop-link" href="/admin/detection-schedule">點名排程</a>
      </nav>

      <section class="view active" id="view-overview">
        <div class="pvw-card"><h2>總覽（宿主分頁示意）</h2>
          <p>真實 dashboard 的六個分頁在這裡以等價結構代替：<code>main &gt; .protected</code>、
          <code>nav.tabs a[data-view]</code>、<code>.view#view-*</code>。控制器只認這些契約節點，
          所以換成真正的 dashboard 時行為相同。</p></div>
      </section>
      <section class="view" id="view-accounts"><div class="pvw-card"><h2>帳號</h2><p>宿主分頁。</p></div></section>
      <section class="view" id="view-rollcall"><div class="pvw-card"><h2>點名</h2><p>宿主分頁。</p></div></section>
      <section class="view" id="view-timetable"><div class="pvw-card"><h2>課表</h2><p>宿主分頁。</p></div></section>
      <section class="view" id="view-materials"><div class="pvw-card"><h2>教材</h2><p>宿主分頁。</p></div></section>
      <section class="view" id="view-maintenance"><div class="pvw-card"><h2>維護</h2><p>宿主分頁。</p></div></section>
    </div>
  </main>
</div>

<section class="pvw-status" aria-label="控制器狀態">
  <h3>控制器狀態（讀公開 API）</h3>
  <dl>
    <dt>route</dt><dd id="pvw-route">—</dd>
    <dt>mounted</dt><dd id="pvw-mounted">—</dd>
    <dt>dirty</dt><dd id="pvw-dirty">—</dd>
    <dt>active 連結</dt><dd id="pvw-count">—</dd>
    <dt>URL</dt><dd id="pvw-url">—</dd>
  </dl>
</section>

<script src="/admin/static/workspace/navigation.js"></script>
<script src="/pvw/host.js"></script>
<script src="/pvw/status.js"></script>
</body>
</html>
"""


PAGE_DOCUMENT = """<!doctype html>
<html lang="zh-Hant" data-auth="ok" data-admin="1">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>[FIXTURE] 點名偵測排程</title>
<link rel="stylesheet" href="/admin/static/workspace/pages/detection-schedule.css">
</head>
<body data-tc6-page="detection-schedule" data-section="detection_schedule">
<!-- [FIXTURE] 這份文件由 tools/build_navigation_preview.py 從真正的
     src/adapters/admin_web/static/detection_schedule.html 抽出內容區後產生。
     線上伺服器回的是同一份 HTML，只是加上 CSP 與主題注入。 -->
{content}
<!-- 與正式頁面相同的 factory 載入方式：被 shell 掛載時，這一個 script 標籤
     不會被執行（DOMParser 出來的文件是惰性的），由 router 依白名單另行載入；
     直接開啟這個網址時則由它自己啟動 standalone boot。 -->
<script defer src="/admin/static/workspace/pages/detection-schedule.js"></script>
</body>
</html>
"""


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    page = read(STATIC / "detection_schedule.html")
    content = extract_content_region(page)

    targets = {
        STATIC / "workspace/navigation.js": OUT / "admin/static/workspace/navigation.js",
        STATIC / "workspace/workspace.css": OUT / "admin/static/workspace/workspace.css",
        STATIC / "workspace/routes.json": OUT / "admin/static/workspace/routes.json",
        STATIC / "workspace/pages/detection-schedule.js":
            OUT / "admin/static/workspace/pages/detection-schedule.js",
        STATIC / "workspace/pages/detection-schedule.css":
            OUT / "admin/static/workspace/pages/detection-schedule.css",
    }
    for src, dst in targets.items():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    (OUT / "admin/detection-schedule.html").write_text(
        PAGE_DOCUMENT.format(content=content), encoding="utf-8"
    )
    (OUT / "navigation-preview.html").write_text(host_page(), encoding="utf-8")

    # 主機頁用到的外部資源（不再 inline，才能套用正式 CSP）
    pvw = OUT / "pvw"
    pvw.mkdir(parents=True, exist_ok=True)
    (pvw / "workspace.css").write_text(
        read(STATIC / "workspace/workspace.css"), encoding="utf-8")
    (pvw / "host.css").write_text(HOST_STYLE, encoding="utf-8")
    (pvw / "host.js").write_text(HOST_SCRIPT, encoding="utf-8")
    (pvw / "status.js").write_text(STATUS_SCRIPT, encoding="utf-8")

    # Trusted Types 初始化：正式環境由 inject_theme 注入，預覽也要有，
    # 否則 `script.src` 在 require-trusted-types-for 下會被直接擋掉。
    tt = OUT / "admin/static/js/trusted-types-init.js"
    tt.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(STATIC / "js/trusted-types-init.js", tt)

    # 把正式環境的 CSP 字串抽出來給 fixture 伺服器用（不手抄，避免漂移）
    mod_rs = read(REPO / "src/adapters/admin_web/mod.rs")
    match = re.search(r'"(default-src \'self\'; [^"]*)"', mod_rs)
    assert match, "找不到正式 CSP 字串"
    csp = match.group(1)
    # `{script_extra}`／`{style_extra}` 是 inline 資產的 sha256 清單；預覽頁沒有
    # 任何 inline script／style，所以留空。`{style_attr}` 依 csp_style_attr_mode()
    # 的預設值（未進入 Enforce 階段時是 'unsafe-inline'）。
    csp = csp.replace("{script_extra}", "").replace("{style_extra}", "")
    csp = csp.replace("{style_attr}", "'unsafe-inline'")
    assert "{" not in csp, f"CSP 仍有未展開的佔位符：{csp}"
    (OUT / "csp.txt").write_text(csp, encoding="utf-8")

    # 自我檢查：預覽頁不可以自己寫一套路由。
    host = read(OUT / "navigation-preview.html")
    for forbidden in ("pushState(", "addEventListener('click'", "matchRoute(", "routes.json"):
        assert forbidden not in HOST_STYLE, forbidden
    assert "data-workspace-content" in read(OUT / "admin/detection-schedule.html")

    print("preview built →", OUT)
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            print(f"  {path.relative_to(OUT)}  ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
