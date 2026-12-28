# Phase 2.3 驗收：真實 dashboard 的整合測試

Phase 2.1／2.2 已驗收鎖定（共用導覽控制器 + 試點頁 + 瀏覽器硬化）。
本階段**不新增功能、不重構、不遷移其他頁面**，只做三件事：

1. 用**真實**的 `dashboard.html`／`switchView()`／`navigation.js` 跑整合測試（只 mock 後端 API）。
2. 修掉測試實際找出來的缺陷（含事件的「誰先註冊誰贏」殘留）。
3. 讓文件與程式一致。

---

## 1. 測試結果（全部在 `/opt/playwright/browsers`，Chromium）

| 測試 | 內容 | 結果 |
|---|---|---|
| `tools/integration_acceptance.py` | 14 組、**187 項斷言**，真實 dashboard + 真實 CSP + 假後端 | **187/187 通過** |
| `tools/v6_navigation_selftest.mjs` | 50 項靜態契約 | **50/50 通過** |
| `tools/preview_acceptance.py` | 16 項（預覽站台，Phase 2.2 既有） | **16/16 通過** |

`integration_acceptance.py` 沒有任何 SKIP：無法驗證的情境一律記成 FAIL 並印出原因。

| 組 | 主題 | 斷言 |
|---|---|---|
| T01 | 宿主基線（1440、catalog 55 條、六個分頁、無 outlet） | 10 |
| T02 | 五頁雙向切換（總覽 ↔ 帳號管理 ↔ 點名監控 ↕ 點名偵測排程）＋程式化 `navigate()` 回宿主 | 30 |
| T03 | 響應式 320 / 390 / 768 / 1440 + 手機觸控（含掛載後不溢出） | 41 |
| T04 | 手機底部導覽／「更多」面板／課表整頁導向 | 14 |
| T05 | 重新整理、返回、前進 | 8 |
| T06 | bfcache：返回後不得卡在舊狀態 | 9 |
| T07 | 重複 URL 不留重複歷史 | 7 |
| T08 | 多格歷史跳轉 `history.go(-2)`／連按前進 | 7 |
| T09 | 課表 `nativeRedirect`：**事件順序無關** ＋未儲存保護 | 15 |
| T10 | 取消離頁（連結／上一頁的 revert） | 13 |
| T11 | `?query` / `#hash` 保留與還原 | 9 |
| T12 | 快速切換（連點＋程式化交錯，含「無歷史陷阱」） | 6 |
| T13 | **DOMParser ↔ Trusted Types 實測** ＋真實掛載路徑零違規 | 12 |
| T14 | fixture 站台本身（零 404、假後端真的有被呼叫） | 6 |

執行方式：

```bash
python3 tools/integration_server.py --port 8790 &
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/integration_acceptance.py --base http://127.0.0.1:8790
```

---

## 2. 測試找出來的缺陷（都已修）

| # | 缺陷 | 影響 | 修法 |
|---|---|---|---|
| 1 | `openTab()` 把 `navigate()` 的 `false` 當成「shell 不接手」，再 `location.assign()` 一次 | 使用者在「尚未儲存變更」按**取消**後仍被整頁帶走（變更遺失） | `canNavigate()` 為真就整段交給 `navigate()`，不再看回傳值（`SHELL_OWNED_V1`） |
| 2 | 課表在 `routes.json` 裡是 `host:true`，控制器把它當本地 `#hash` 分頁 | 每次點課表多壓一格 `#timetable` 歷史，並與 legacy handler 競速 | 新增 `nativeRedirect`：`hostViews()` 跳過、`navigateTo()`／`onClick()` 由控制器送出**單跳**整頁，已在目的地上則 no-op |
| 3 | 課表點擊有三個 capture handler（dashboard 內嵌 legacy、`timetable.js`、控制器），結果取決於誰先註冊 | 抽掉任一 owner 就退化成網址停在 `#timetable`＋`timetable.js` 反覆重送 click 的迴圈 | legacy handler 與 `timetable.js` 都改成先問 `canNavigate()`／`navigate()`；目的地、歷史格數、未儲存詢問三者一致 |
| 4 | `activateHostView()` 用**分頁按鈕的 `.active`** 判斷「已經在那一頁」，而這個 class 控制器自己也會寫 | 上一頁回到總覽：網址 `#overview`、畫面仍停在帳號管理 | 改看 dashboard 真正的畫面狀態 `#view-<name>.active`（`VIEW_STATE_IS_DOM_V1`） |
| 5 | 分頁觸發器 selector 只認 `.tab[data-view]` | 手機底部導覽（`button[data-view]`）切分頁完全繞過控制器：不 `pushState`、`current()` 不更新 | 抽出 `VIEW_TRIGGER` / `viewTriggerOf()`，桌機與手機共用 |
| 6 | 控制器攔截點擊時 `stopImmediatePropagation()`，宿主綁在連結上的收尾不會跑 | 手機「更多」面板蓋在新掛載的頁面上 | 導覽完成後發 `tronclass:shell:navigated`，`mobile-nav.js` 收到就收面板 |

另外修掉兩個**測試工具**的假陽性（不影響產品程式，但會讓結論不可信）：

* `?nav=first`（把 `navigation.js` 改成 `<head>` 內同步載入）其實是「控制器根本沒啟動」
  ——`document.body` 還不存在，catalog 永遠是 0。因此先前的「順序比較」是空的。
  現在改成 `?legacy=off`：伺服器端把 dashboard 內嵌的課表 legacy handler 整段抽掉，
  其他資產完全相同 → 真正換一個 owner 先跑。
* fixture 的 `concat!` bundle 在 import 時就展開，改了來源檔不重啟伺服器會 serve 舊內容
  （曾讓兩個修正「看起來沒生效」）。現在每次請求前比對 `static/` 最新 mtime，變了就重建。

---

## 3. 事件順序：現在的契約

```js
// 任何舊版入口都照這個形狀寫（dashboard openTab、課表 legacy handler、timetable.js）
var sh = window.TronclassWorkspace;
if (sh && sh.canNavigate(url)) { sh.navigate(url); return; }
location.assign(url);                  // 控制器未就緒才自己整頁
```

* `canNavigate(url)` 回答「這個 URL 現在歸 shell 管嗎」；`navigate(url)` 執行（掛載、回宿主、
  詢問未儲存變更、或依 `nativeRedirect` 送出整頁）。
* `navigate()` 的 `false` **只**代表「使用者取消」或「這個網址不歸 shell」，呼叫端不得再導一次。
* 控制器自己的 `onClick` 會先處理 `nativeRedirect`（早於 `event.defaultPrevented` 判斷），
  因為 dashboard 的 legacy handler 註冊得更早、會先 `preventDefault()`。

T09 用兩個情境驗證同一件事：預設順序、`?legacy=off`（換 owner 先跑）——
目的地都是 `/admin/timetable`、歷史都只增加一格、返回鍵都回到 dashboard、取消都留得住。

---

## 4. DOMParser ↔ Trusted Types（實測，不是推論）

CSP 維持 `require-trusted-types-for 'script'; trusted-types default dompurify`，未放寬。

| 檢查 | 結果 |
|---|---|
| `trustedTypes` API 存在、`defaultPolicy` 已安裝 | ✅ |
| `new DOMParser().parseFromString(html,'text/html')` | ✅ 可用（不是 TT sink 例外） |
| `document.implementation.createHTMLDocument()` | ✅ 可用 |
| `createPolicy('dompurify', …)` 重複建立 | ❌ `TypeError`（名稱已被佔用） |
| `createPolicy('<任意名稱>', …)` | ❌ `TypeError`（allowlist 生效） |
| 裸 `innerHTML = '<img src=x onerror=…>'` | 走 default policy → `onerror` 被移除（`ok-sanitized`） |
| 真實掛載路徑（DOMParser → `importNode`） | ✅ 成功、內容非空、**零** CSP 違規、零 JS 錯誤 |

結論：`DOMParser.parseFromString` **不會**因為 TT 強制而失效；遷移頁的掛載流程在正式 CSP
下可運作，且沒有開任何後門（不能自建 policy、字串 `innerHTML` 仍被消毒）。

---

## 5. 響應式與觸控

| 寬度 | 底部導覽 | 「更多」面板 | 水平溢出 | 掛載後溢出 |
|---|---|---|---|---|
| 320 | grid，5 顆按鈕 | 預設隱藏 | 無 | 無 |
| 390 | grid，5 顆按鈕 | 預設隱藏 | 無 | 無 |
| 768 | grid，5 顆按鈕 | 預設隱藏 | 無 | 無 |
| 1440 | 不存在 | 不存在 | 無 | 無 |

手機（`is_mobile` + `has_touch`，全部用 `tap()`）：底部導覽切分頁、課表整頁導向、「更多」→
點名排程掛載後面板自動收起、返回恢復宿主底部導覽。

---

## 6. 未執行項目（誠實列出）

| 項目 | 狀態 |
|---|---|
| `cargo check` / `cargo test` | **未執行**（本輪禁止 cargo） |
| 真機（iOS Safari／Android Chrome） | 未測；只在 Chromium 上驗證 |
| 其他尚未遷移的頁面 | 不在本階段範圍（只驗證不遷移） |
