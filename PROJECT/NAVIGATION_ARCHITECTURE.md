# NAVIGATION_ARCHITECTURE — V6 App Shell 共用導覽契約

本文件描述**實際落地**的共用導覽機制（Phase 2.1）。所有敘述都以原始碼為準：

| 檔案 | 角色 |
|---|---|
| `src/adapters/admin_web/static/workspace/navigation.js` | 唯一的導覽控制器（IIFE，約 990 行） |
| `src/adapters/admin_web/static/workspace/routes.json` | 唯一的導覽資料來源（55 條路由） |
| `src/adapters/admin_web/static/workspace/workspace.css` | 外殼樣式契約（`--tc6-*`、`[data-tc6-shell]`、`.tc6-*`） |
| `src/adapters/admin_web/static/workspace/pages/*.{js,css}` | 已遷移頁面的 factory 與頁面專用樣式（白名單） |
| `src/adapters/admin_web/workspace.rs` | routes.json／controller／styles／glow／**page_asset** 的靜態端點 |

> 與 Phase 2 初期草稿的三個差異（已依實際限制修正）
>
> 1. **不重播 HTML 內的 `<script>`**。CSP 有 sha256/hash 白名單，Trusted Types 又強制
>    `require-trusted-types-for 'script'`，任何從抓回來的文件重播的 inline script 都不會執行
>    （就算硬塞也只會被擋掉，還會噴 CSP violation）。因此改成**顯式的 factory 註冊表**。
> 2. 內容區標記由 `[data-shell-mount]`／`data-shell-strip` 改為單一的
>    `[data-workspace-content]`：只匯入這一塊，重複的 header 自然不會進來，不需要「掛載後再刪」。
> 3. 工廠函式掛在 `window.TronclassWorkspacePages`（而不是 `TronclassPages`），與
>    `window.TronclassWorkspace` 同一個命名空間家族，且必須通過白名單才會被載入。

---

## 1. 兩種 document 角色

| 角色 | 判定方式 | 控制器行為 |
|---|---|---|
| **宿主（host）** | `document.querySelector('main > .protected')` 存在 | 產生 chrome、管理 hash/history、攔截連結把頁面**掛進** outlet；不接管宿主既有的 `switchView()` |
| **遷移頁（shell page）** | 直接開啟 `/admin/xxx` | 產生 chrome，但不自行掛載；由頁面自己的 factory 啟動（`pages/*.js` 的 standalone boot） |

宿主 document 會被標上 `html[data-workspace-shell="1"]`，供頁面 CSS 區分「被掛載」與「獨立開啟」。

## 2. 路由資料（`routes.json`）

在原欄位上新增 5 個欄位，既有欄位語意不動：

```jsonc
{
  "id": "detection-schedule",
  "url": "/admin/detection-schedule",
  "breadcrumb": "偵測排程",
  "title": "點名偵測排程",

  "host":   false,                              // true = dashboard 內的一個 data-view
  "view":   null,                               // host 專用：對應 dashboard 的 data-view 名稱
  "shell":  true,                               // true = 可以在 App Shell 內掛載
  "factory":"detection-schedule.js",            // shell 專用：白名單檔名（不是路徑）
  "styles": ["/admin/static/workspace/pages/detection-schedule.css"]  // shell 專用：頁面專用 CSS
}
```

* `host: true` 的 8 條（`overview / accounts / materials-view / attendance / timetable-view /
  maintenance / dashboard / me`）由 dashboard 自己的 `switchView()` 負責切換，controller 只補
  history 與 dirty 檢查。`view` 必須對應實際存在的 `#view-<view>`，否則不會被視為宿主分頁。
* `shell: true` 目前只有 `detection-schedule`。
* 其餘路由（登入／登出／OIDC／公開分享／下載／代理／掃碼／檔案瀏覽…）**永遠不會被攔截**，
  維持原本的整頁流程。

`navigation.js` 會把每一條 `styles` 與 `factory` 重新驗證一次：

```
factory 必須符合 ^[a-z0-9][a-z0-9-]*\.js$（只接受 .js）
styles  必須位於 /admin/static/workspace/pages/ 且符合 ^[a-z0-9][a-z0-9-]*\.css$
```

即使 `routes.json` 被改壞，也不會變成任意資源載入的入口。

## 3. 資源白名單的伺服器端

`GET /admin/static/workspace/pages/{file}` → `workspace::page_asset`

* 檔案以 `include_str!` 在**編譯期**固定成靜態表（`PAGE_SCRIPTS`／`PAGE_STYLES`）。
* 執行期只做字串完全比對，不做任何路徑拼接或正規化 → `..`、絕對路徑、編碼繞過都不可能命中。
* 非白名單一律 **404**（不是 403，避免洩漏白名單內容）。
* 兩個單元測試（`shell_page_assets_match_registry`、`shell_page_asset_names_are_flat`）擋下
  「routes.json 指了但白名單沒有」與「白名單出現非扁平檔名」。
* 這些檔案是普通的同源靜態資源，`script-src 'self'`／`style-src 'self'` 已足夠，**CSP 沒有放寬**。

## 4. 掛載流程（`mountPage()`）

1. `savePosition()` 記下目前捲動位置；`teardown()` 釋放上一頁（abort → `leave()` → `dispose()`）。
2. 建立新的 `AbortController`（整個頁面共用），`mountSeq += 1`。
3. 確保 outlet 存在：`main` 的第一個子節點 `<div class="tc6-outlet" data-tc6-outlet>`；
   同時設定 `main[data-tc6-outlet-host]`，CSS 用它把宿主的 `.protected` 整塊讓位。
4. 在 outlet 上標 `data-tc6-page="<route.id>"` —— 這是頁面專用 CSS 的作用範圍。
   接著**先**寫 history（`writeHistory`，會保留同 pathname 的 query），再開始抓文件。
5. 顯示 `loading` 狀態（`.tc6-shell-state[data-state="loading"]`），不覆蓋 chrome。
6. `fetchShellDocument()`：`cache:'no-store'`、`credentials:'same-origin'`、15 秒逾時，
   結果經 `classifyFetch()` 分成 `ok / auth / redirect / error / not-html`。
7. `new DOMParser().parseFromString(html, 'text/html')` → 取 `[data-workspace-content]`；
   再檢查 `data-auth` 必須是 `ok`（登入頁／封鎖頁即使回 200 也不掛載）。
8. `loadFactoryScript(route.factory)`（去重、失敗可重試）＋ `syncStyles(route)` 並行。
   `script.src` 是 Trusted Types 的 sink，會走 `trusted-types-init.js` 的 default policy
   （只放行同源）；被拒絕時以 try/catch 轉成可重試的載入錯誤，不會靜默失敗。
9. `waitForFactory(route.id, signal)`（8 秒逾時）→ 拿到 factory。
10. `box.replaceChildren(document.importNode(content, true))` —— 只匯入節點，不重播腳本。
11. `await factory({root, route, signal, navigate, standalone:false})`，回傳值即 lifecycle owner。
12. 掛載期間若使用者已切走（`seq !== mountSeq`）→ 立刻 `leave()`＋`dispose()` 後放棄。
13. `finish()`：`display()`（title／breadcrumb／返回鈕）、`markActive()`、`syncStyles()`、
    `restorePosition()`、`updateDirty()`（history 已在第 4 步寫過）。

## 5. 生命週期契約（factory）

```js
window.TronclassWorkspacePages.register('page-id', ctx => {
  const { root, route, signal, navigate, standalone } = ctx;
  const q = sel => root.querySelector(sel);       // 只在掛載範圍內查詢
  /* …建立 listener / timer / observer，全部綁 signal 或自行在 leave() 清除… */
  return {
    dirty: () => false,      // 選用：true 時離頁會先確認
    leave: () => {},         // 選用：保留畫面狀態（捲動、展開中的表單）
    dispose: () => {},       // 必要：abort、clearTimeout、disconnect、關閉 modal
    resume: () => {},        // 選用：回到此頁時恢復輪詢
  };
});
```

* controller 一定 `abort(signal)` 之後才呼叫 `leave()`／`dispose()`，所以 `fetch(…, {signal})`
  是預設做法；timer／observer／WebSocket 仍要頁面自己在 `dispose()` 清掉。
* 所有 `addEventListener` 都應帶 `{signal}`，離開時自動解除，不需手動 remove。
* 切換頁面**不碰後端點名監控**：router 只發 GET HTML，不呼叫任何 `/admin/api/*`。
  前端切換不可能啟動／停止／重複啟動掃描迴圈。

## 6. 未儲存變更（P1-01）

單一正本：

```
pageOwner.dirty()  →  updateDirty()  →  html[data-tc6-dirty="1"]（可觀察、可測）
                                     →  beforeunload（只在 dirty 時掛）
                                     →  permitLeave()（confirm 一次，且不可重入）
```

* `permitLeave()` 在任何攔截點之前呼叫：站內連結、宿主分頁、`popstate`、`beforeunload`。
* 使用者取消時**不改 URL、不動歷史、不換畫面、不清表單**。`popstate` 被取消時會用
  `history.pushState` 把 URL 推回原狀態，避免「網址換了但畫面沒換」。
* 宿主頁可以透過 `TronclassWorkspace.setHostDirtyProvider(fn)` 把自己的未儲存狀態併進來。

## 7. 返回與 breadcrumb

| 情境 | 行為 |
|---|---|
| 頂層功能頁 | chrome 隱藏：不顯示返回鈕，breadcrumb 只有一段時也不顯示 |
| 子頁（`parent` / `back`） | 由 catalog 產生唯一的 `← 返回<父標題>`，各頁不得自製 |
| 簡單編輯 | Modal／Drawer，不新增導覽層級 |
| 雷達／檔案預覽 | 專用全屏／獨立頁面（非 shell 路由），不誤攔截 |

## 8. 失敗與重試（P1-05）

| 情況 | 行為 |
|---|---|
| 401 / 403 | `location.assign('/admin')`（與既有頁面一致） |
| 被重導到別的 pathname（session 過期、地區限制） | `location.assign(finalUrl)`，不把登入頁掛進 shell |
| 200 但 `data-auth !== 'ok'` | 同上，直接整頁前往 |
| Content-Type 不是 `text/html` | 整頁前往該 URL（下載／JSON／圖片交給瀏覽器） |
| 5xx / 網路錯誤 | `.tc6-shell-state[data-state="error"]` ＋「重新載入」（同路由重試，不 push history） |
| 逾時（15 秒） | 同上，訊息為「載入逾時，請重試。」 |
| factory 載入失敗／未註冊 | `.tc6-shell-state[data-state="error"]`，可重試 |
| 文件的內容區不存在 | 「此頁面尚未提供 shell 內容區」，不白屏 |

## 8.5 歷史紀錄紀律（Phase 2.2）

瀏覽器不會告訴你這次 `popstate` 是上一頁還是下一頁，但它一定站在某個歷史格子上。
所以控制器自己維護一份造訪堆疊（只放 URL，不放資料）：

| 情況 | 處理 |
|---|---|
| 掛載剛開始 | **先** `pushState` 再 fetch。載入失敗時網址仍指向目標頁 → F5 就是重試，上一頁一定回得去 |
| `popstate` 被 dirty 取消 | `history.go(±1)` 走回原本那一格，並吞掉自己造成的 `popstate`（`revertGuard`）；**不再**用 `pushState` 假裝退回 |
| 方向判斷 | `classifyPop(location.href, stack, pos)`；兩個鄰居都比對不上時視為「上一頁」並重設堆疊 |
| 回捲沒有對應紀錄 | `go()` 不會發事件，守衛 1 秒後自動過期（避免下一次真的 `popstate` 被吞掉） |
| 回到宿主 | `finish(route, opts)` 照常寫 history（回宿主沒有非同步載入，`push:false` 會讓網址停在舊頁） |
| `?query` | 同 pathname 才沿用（`urlWithSearch`）；跨 pathname 屬於另一頁的參數，不沿用 |
| `hashchange` | 側欄 `<a href="/admin#accounts">` 只換 hash、不發 `popstate`；`onHashChange()` 只同步 `current()`／chrome，**不掛載也不卸載** |

被取消時，DOM 從未拆掉，所以表單內容、展開中的 `<details>`、捲動位置都原樣保留；
`confirm` 有重入保護，連按上一頁不會疊出第二個對話框。

## 8.6 舊版入口統一（不再依賴事件順序）

dashboard 的桌面膠囊列原本每個分頁各自 `location.assign('/admin/xxx')`。現在全部改走
同一個入口，而且**判斷與結果都由控制器決定**：

```js
function openTab(ev, url) {
  ev.preventDefault(); ev.stopPropagation();
  var shell = window.TronclassWorkspace;
  if (shell && typeof shell.canNavigate === 'function' && shell.canNavigate(url)) {
    shell.navigate(url, { push: true });   // 掛載／回宿主／被使用者取消，全由控制器決定
    return;
  }
  location.assign(url);                    // router 未就緒 → 退回整頁（與改動前相同）
}
```

`canNavigate(url)` 回答「router 現在願不願意接管這個 URL」，`navigate(url)` 執行它。
兩者合起來構成一條契約，舊版入口只要照這個形狀寫，事件註冊順序就不再是正確性的一部分：

* 只要 `canNavigate()` 為真，就**一定**交給 `navigate()`，不要再用它的回傳值決定要不要
  自己 `location.assign()`。`navigate()` 回傳 `false` 代表「使用者按了取消」或「這個網址
  其實不歸 shell」，前者再導一次整頁等於把使用者剛保住的东西丟掉（Phase 2.3 修掉的真實
  缺陷，`SHELL_OWNED_V1`）。
* 控制器先跑會攔截；舊版 handler 先跑會先問 `canNavigate()` → 兩條路都到同一個結果。

## 8.7 整頁導向的分頁（`nativeRedirect`）

課表分頁在 `routes.json` 裡仍然是 `host:true`，但它其實是「整頁前往 `/admin/timetable`」：

```json
{"id": "timetable-view", "view": "timetable", "nativeRedirect": "/admin/timetable"}
```

因此控制器對它的處理是「認領但送出整頁」：

| 位置 | 行為 |
|---|---|
| `hostViews()` | 跳過 `nativeRedirect` 的分頁 → 不再把它當成本地 `#hash` 分頁，不會多壓一格 `#timetable` 歷史 |
| `navigateTo()` | `nativeRedirectFor()` 命中時直接 `location.assign(<nativeRedirect>)`；**已經站在目的地上就 no-op**（避免課表頁自己的觸發器造成重載迴圈） |
| `onClick()` 最前面（早於 `event.defaultPrevented`） | 任何 `.tab[data-view]`／`button[data-view]`／`[data-switch]` 命中 `nativeRedirect` 就由控制器送出整頁 |

dashboard 內嵌的 `dashboardTimetableStandaloneRedirectMobileFixV1` 與 `timetable.js` 的
capture handler 都改成**先問控制器**：

```js
var sh = window.TronclassWorkspace;
if (sh && sh.canNavigate && sh.navigate && sh.canNavigate('/admin#timetable')) {
  sh.navigate('/admin#timetable');            // 控制器負責整頁導向 + 未儲存詢問
  return;
}
```

於是課表分頁有三個可能先跑的 capture handler，但目的地、歷史格數與未儲存詢問都一樣：

| 誰先跑 | 結果 |
|---|---|
| dashboard 內嵌 legacy handler | 問控制器 → `/admin/timetable`，+1 格歷史 |
| `timetable.js` 的 capture handler | 問控制器 → 同上 |
| 控制器自己 | `nativeRedirect` → 同上 |

實測方式見 `tools/integration_acceptance.py` 的 T09：預設順序與
`?legacy=off`（伺服器端把 legacy handler 整段抽掉，等於換另一個 owner 先跑）兩個情境的
目的地、歷史格數、返回鍵行為都必須一致。

## 9. 安全邊界（本階段未變更）

| 項目 | 狀態 |
|---|---|
| Session／CSRF／CSP／Trusted Types | 未修改、未放寬 |
| 授權 | 前端 `permission` 只用於顯示；真正授權仍在 Rust handler |
| 檔案路徑／下載 | `file-preview`／`file-download`／`/pub/*` 不在 shell 名單，維持原流程 |
| 登入／登出／OIDC／公開分享 | 永不被攔截 |
| 點名監控與自動恢復 | 前端切換完全不觸碰 |

## 10. 導覽入口盤點（P1-08）

已確認以下入口都會走同一個 router（`onClick` 的 capture 階段）：

| 入口 | 形式 | 處理 |
|---|---|---|
| Sidebar／rail | `<a href="/admin#view">`、`<a href="/admin/detection-schedule">` | 攔截；`aria-current` 由 `markActive()` 同步 |
| 桌面膠囊列（`nav.tabs`） | 「點名排程」是 `<a href>`，並自帶 `location.assign` | 攔截（capture）後交給 `navigate()`；舊版 handler 自己也會先問 `canNavigate()`（§8.6） |
| 桌面分頁 | `<button class="tab" data-view>`／`button[data-switch]` | 不接管 `switchView()`，只補 `pushState`／dirty 檢查；`nativeRedirect` 分頁（課表）由控制器送出整頁（§8.7） |
| 手機底部導覽／更多表單 | `<button data-view>`／`<a href>` | 同一組 `VIEW_TRIGGER`／連結 selector，`aria-current` 同步；導覽完成後發 `tronclass:shell:navigated` 讓宿主收尾（收起「更多」面板） |
| `routes.json` | — | 唯一資料來源 |

`nav.tabs a[href]` 已加入 `NAV_LINK_SELECTOR`，因此「點名排程」入口也會有 `aria-current`。
判斷宿主分頁時不再使用手寫清單，而是由 `routes.json` 的 `host`／`view` 推導，並以 DOM 是否
存在 `#view-<view>` 為最後依據（原本手寫的 4 個清單漏了 timetable／materials）。

## 11. 新增一個遷移頁面的步驟（給後續 phase）

1. `static/<page>.html`：
   * 內容區包成 `<div class="shell" data-workspace-content>`，**不要再放 inline `<script>`／`<style>`**。
   * `<body data-tc6-page="<route-id>">`，讓獨立開啟時頁面 CSS 也生效。
   * 樣式 `<link href="/admin/static/workspace/pages/<route-id>.css">`、行為
     `<script defer src="/admin/static/workspace/pages/<route-id>.js">`。
   * 頁面自己的 `<header>` 留在內容區**外面**（掛載時不會被匯入）。
2. `workspace/pages/<route-id>.css`：所有規則掛在 `[data-tc6-page="<route-id>"]` 之下，
   變數用頁面專屬前綴（試點用 `--dsx-*`），`html`／`body` 規則只作用在
   `body[data-tc6-page="<route-id>"]`。
3. `workspace/pages/<route-id>.js`：`TronclassWorkspacePages.register('<route-id>', factory)`，
   回傳 `{dirty, leave, dispose}`；保留 standalone boot 並以
   `document.documentElement.dataset.workspaceShell === '1'` 判斷是否被掛載。
4. `workspace.rs`：把兩個檔案加進 `PAGE_SCRIPTS`／`PAGE_STYLES`。
5. `routes.json`：設 `shell:true`、`factory`、`styles`。
6. 執行 `node tools/v6_navigation_selftest.mjs`（會同時檢查上面 1–5 的契約）。

## 12. 驗證狀態

| 項目 | 狀態 |
|---|---|
| `node --check`（navigation.js、pages/detection-schedule.js、dashboard 內嵌分頁腳本） | 已執行，通過 |
| `tools/v6_navigation_selftest.mjs`（50 項靜態契約） | 已執行，50/50 通過 |
| `tools/preview_acceptance.py`（16 項，真實 Chromium，預覽站台） | 已執行，16/16 通過（見 §13） |
| `tools/integration_acceptance.py`（14 組、187 項斷言，**真實 dashboard**） | 已執行，187/187 通過（Phase 2.3；見 `PHASE2.3-ACCEPTANCE.md`） |
| Rust 編譯／單元測試 | **未執行**（本輪禁止 cargo） |

## 13. 驗收環境：用正式 CSP 跑真實瀏覽器

`preview/` 這個迷你站台刻意做到「與線上同一條 CSP」：

* 主機頁**沒有任何 inline `<script>`／`<style>`**，所以可以直接套用 `mod.rs` 的正式 CSP。
* `tools/build_navigation_preview.py` 從 `mod.rs` **抽出**該條 CSP 字串寫成 `preview/csp.txt`，
  `tools/preview_server.py` 原樣送出 —— 不是另寫一條寬鬆政策。
* `trusted-types-init.js` 也放進預覽，因此 `script.src` 真的會走 default policy 的
  `createScriptURL`。

實測結果（`tools/preview_acceptance.py`）：

| 檢查 | 結果 |
|---|---|
| C1 `/admin` 文件送出的 CSP 含 `require-trusted-types-for 'script'`、`trusted-types default dompurify`，`script-src` 無 `unsafe-inline` | PASS |
| C2 同源 `script.src` 放行、跨來源 `script.src` 被 default policy 拒絕（TT 確實生效） | PASS |
| C3 完整掛載流程 0 個 `securitypolicyviolation` | PASS |
