# Phase 2.2 驗收報告（共用導覽最終驗收）

**範圍**：只處理 Phase 2.2 指定的 6 件事。沒有重新設計 controller、沒有遷移其他頁面、
沒有動總覽視覺、沒有執行任何 Rust 編譯、沒有部署。

**基線**：`main` @ `8dd9bfc` + Phase 2.1 的未提交修改。

---

## 0. 一句話結論

Phase 2.1 的三個「靠運氣」的地方被拿掉了：**歷史紀錄不再用 `pushState` 假裝退回**、
**舊版 `location.assign` 入口改成先問 router**、**CSP／Trusted Types 改用正式那一條政策在真實
Chromium 裡實測**。另外在瀏覽器驗收過程中抓到 2 個只靠靜態檢查看不到的功能性 bug（見 §3）。
目前：靜態自測 **50/50**、瀏覽器驗收 **16/16**、Rust 未編譯（本輪禁止）。

## 1. 逐項對照

### ① 正式環境 CSP 與 Trusted Types（不放寬）

做法不是「讀程式碼推論」，而是**把正式那一條 CSP 拿去跑真實瀏覽器**：

* `preview/` 的主機頁改成**零 inline `<script>`／`<style>`**，因此可以套用原封不動的政策。
* `tools/build_navigation_preview.py` 用 regex 從 `src/adapters/admin_web/mod.rs` **抽出**
  正式 CSP 字串（展開 `{script_extra}`／`{style_extra}`／`{style_attr}` 佔位符）寫成
  `preview/csp.txt`；`tools/preview_server.py` 原樣送出。**沒有第二條寬鬆政策。**
* `trusted-types-init.js` 也放進預覽，所以 `script.src` 真的會走 default policy。

實測（C1–C3）：

| 檢查 | 結果 |
|---|---|
| `/admin` 回應標頭含 `require-trusted-types-for 'script'`、`trusted-types default dompurify`、`script-src 'self'` 且無 `unsafe-inline` | PASS |
| 同源 `script.src`（factory 載入路徑）**放行** | PASS |
| 跨來源 `script.src` 被 default policy **拒絕並丟錯**（證明 TT 真的在運作，不是「剛好沒 sink」） | PASS |
| 完整掛載／卸載／重試流程中 `securitypolicyviolation` 事件數 = 0 | PASS |

`sink` 稽核結論：整條掛載流程沒有任何 HTML 字串 sink（`innerHTML`／`outerHTML`／
`insertAdjacentHTML`／`document.write`／`eval`／`new Function` 皆 0 次，已由自測鎖住）。
文件解析用 `DOMParser.parseFromString`（**不是** TT sink、也不會執行腳本），節點用
`importNode` 匯入、文字一律 `textContent`。唯一會經過 TT 的是 `script.src`，已由 default
policy 的同源檢查放行。CSP、TT policy 名稱、授權範圍**都沒有任何放寬**。

### ② popstate 取消離頁的歷史紀錄處理

Phase 2.1 的寫法在取消時 `history.pushState()` 把 URL「推回去」，有兩個後果：
歷史紀錄多一格（使用者的「下一頁」被截斷）、瀏覽器實際位置沒回去（下次按上一頁會跳到
意料之外的地方）。

現在改成：

* 自己維護一份造訪堆疊（只放 URL），用 `classifyPop()` 判斷這次是上一頁還是下一頁。
* 取消時 `history.go(±1)` **走回原本那一格**，並用 `revertGuard` 吞掉自己造成的那次
  `popstate`；`go()` 若沒有對應紀錄（不會發事件），守衛 1 秒後自動過期。
* 回捲後 `resyncAfterRevert()` 重新對齊 chrome／捲動；DOM 從未拆掉，**表單內容、展開狀態、
  捲動位置全部原樣保留**。
* `permitLeave()` 加上重入保護，連按上一頁不會疊出第二個 `confirm`。
* `?query` 規則明確化：**同 pathname 才沿用**（`urlWithSearch`），跨 pathname 不沿用
  （那是另一頁的參數）。順帶修掉 Phase 2.1「導覽時默默丟掉 `?token=`」的問題。
* 新增 `hashchange` 同步：側欄 `<a href="/admin#accounts">` 只換 hash、不發 `popstate`，
  以前 `current()` 會停在舊分頁；現在只同步狀態，**不**觸發掛載／卸載。

瀏覽器實測：A3（取消後留在原頁、URL 不變、輸入值還在）、A3b（取消後再按一次上一頁，
仍然被攔住 → 證明歷史沒有被推歪）、A5（上一頁回宿主並還原捲動、下一頁回排程頁）、
A5b（同頁換分頁保留 `?token=`、跨頁導覽不沿用）。

### ③ 舊版 `location.assign` 入口統一

dashboard 桌面膠囊列原本 6 個分頁各自綁 `location.assign('/admin/xxx')`，靠事件順序 +
`stopImmediatePropagation()` 和 router 搶。現在全部改走一個入口：

```js
function openTab(ev, url) {
  ev.preventDefault(); ev.stopPropagation();
  var shell = window.TronclassWorkspace;
  if (shell && shell.canNavigate(url) && shell.navigate(url, { push: true })) return;
  location.assign(url);          // router 未就緒 → 退回整頁（與改動前相同）
}
```

新增的 `TronclassWorkspace.canNavigate(url)` 回答「router 現在願不願意接管這個 URL」。
因此**不論事件誰先跑，結果都一樣**；正確性不再依賴註冊順序或
`stopImmediatePropagation()`；之後任何分頁被遷移，dashboard 一行都不用改。

### ④ 快速切換／載入失敗／重試／Session 過期／CSS 隔離／生命週期清理

| 項目 | 驗證方式 | 結果 |
|---|---|---|
| 快速連續切換 | 瀏覽器連點 12 次（掛載↔回宿主） | A11 PASS：最終狀態一致、`[data-tc6-outlet]`=1、`#account`=1、無未捕捉例外 |
| 過期請求不覆蓋新頁 | `mountSeq` 守衛（6 個檢查點）＋ A11 | PASS |
| 資源載入失敗 → 重試 | 瀏覽器攔截 factory JS 回 404 | A8 PASS：錯誤狀態＋重試鈕，放行後掛載成功 |
| 網路中斷 | 瀏覽器 abort 文件請求 | A9 PASS：可重試錯誤、chrome 未消失 |
| Session 過期 | 瀏覽器回 401 | A10 PASS：導回入口頁，**不會**把登入頁掛進 shell |
| CSS 隔離 | 自測（0 條外洩 selector）＋ A4（回宿主後頁面 CSS `disabled`） | PASS |
| 生命週期清理 | 自測（abort → leave → dispose 順序、dispose 移除樣式）＋ A11（無例外、無重複節點） | PASS |

### ⑤ HANDOVER.md 的 A1–A9

**有瀏覽器，而且跑了。** 環境裡本來就有 `/opt/playwright/browsers`（Playwright 快取），
用既有的 `playwright` Python 套件即可驅動，**沒有安裝任何新東西**。

新增 `tools/preview_acceptance.py`：12 個 A 系列 + 1 個 A11 快速切換 + 3 個 C 系列，
全部在真實 Chromium 中操作 DOM、歷史紀錄、對話框與網路攔截，讀回真實狀態。

**結果：16/16 PASS**（逐項輸出見執行畫面）。

A6 的「重新整理」在預覽中以直接開啟 `/admin/detection-schedule` 驗證（standalone boot 有
真實載入 lesson 資料）；A8／A9／A10 用網路攔截模擬失敗與 401，不是靠改檔名。

### ⑥ 自測

`node tools/v6_navigation_selftest.mjs` → **50/50 passed**（Phase 2.1 是 31 項，本輪 +19）。
新增的測試都對應本輪修的問題：`classifyPop`、`urlWithSearch`、取消離頁不得用 `pushState`、
`permitLeave` 重入、`canNavigate`／`openTab`、CSP／TT 條文、TT sink 稽核、`script.src` 的
try/catch、掛載前先寫 history、失敗時同步 chrome、`data-tc6-dirty`、回宿主重新同步 outlet、
`hashchange` 不自行掛載。

## 2. 修改的檔案

| 檔案 | 變更 |
|---|---|
| `static/workspace/navigation.js` | 歷史紀錄重寫、`classifyPop`／`urlWithSearch`／`normalizeHref`、`canNavigate`、`hashchange`、dirty 屬性、TT 例外處理、掛載前寫 history、失敗時同步 chrome |
| `static/dashboard.html` | 6 個膠囊列入口改走 `openTab()`＋`canNavigate()` |
| `static/workspace/workspace.css` | （本輪未動） |
| `tools/v6_navigation_selftest.mjs` | +19 項測試 |
| `tools/preview_acceptance.py` | **新增**：16 項真實瀏覽器驗收 |
| `tools/build_navigation_preview.py` | 主機頁零 inline、抽出正式 CSP、預覽資源外部化 |
| `tools/preview_server.py` | 宿主文件住 `/admin`、送出正式 CSP |
| `NAVIGATION_ARCHITECTURE.md` | §4／§6／§8.5／§8.6／§12／§13 |
| `HANDOVER.md` | Phase 2.2 段、驗證狀態、待辦 |

未修改：`workspace.rs`、`mod.rs`、`pages.rs`、`static_assets.rs`、`routes.json`、
`pages/detection-schedule.{js,css}`、`detection_schedule.html`（Phase 2.1 已完成且本輪無需改動）。

## 3. 瀏覽器驗收抓到的 2 個真 bug（靜態檢查看不到）

1. **回到宿主後整個內容區是空白**：`unmountToHost()` 移除 outlet 後沒有重新同步
   `main[data-tc6-outlet-host]`，於是 `main > .protected { display:none }` 永遠生效。
   → 修正：移除後再呼叫一次 `outlet(false)` 重新同步屬性。
2. **回宿主後網址停在排程頁**：Phase 2.1 那時我把 `finish(route, { push: false })` 的改動
   誤套到 `unmountToHost()`（它沒有非同步載入，必須照 `opts.push` 寫 history）。
   → 修正：`unmountToHost` 改回 `finish(route, opts)`，並補一條自測擋住這個回歸。

另外還有 3 個在補測試時發現的實作缺口：`updateDirty()` 沒有把狀態曝露成
`html[data-tc6-dirty]`（文件寫了、程式沒做）、`hashchange` 沒同步 `current()`、
`writeHistory` 會丟掉 `?query`。

## 4. 仍然沒做的事（請不要當成已通過）

| 項目 | 原因 |
|---|---|
| `cargo check` / `cargo test` | 本輪明令禁止 Rust 編譯工具；`workspace.rs` 的 2 個測試仍未執行 |
| 真站（非 fixture）瀏覽器驗收 | 禁止部署；預覽用的是同一份前端資產與同一條 CSP，但真實 dashboard 的 3,800 行 inline script、既有 `switchView()`、手機底部導覽尚未在真站跑過 |
| 手機寬度／觸控 | A 系列以 1280×800 執行；`< 820px` 的底部導覽同步仍待人工確認 |
| bfcache／`pageshow.persisted` | 需要在真站以「上一頁離開本站再回來」驗證 |

建議下一步：在允許的環境跑 `cargo check`＋`cargo test`，然後照 `HANDOVER.md` §5 B1–B5
在開發站走一遍（含手機寬度與點名監控 log 確認沒有被重啟）。
