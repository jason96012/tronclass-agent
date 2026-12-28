# Phase 3.4 驗收報告（本次回合狀態）

> 本報告描述**目前狀態**，每一項都標明「已驗證／未完成」。沒有把未完成寫成完成。
> **已完成**：課表 `#timetable` deep link 修正、雷達點名、雷達設定（兩頁遷移＋上線）、
> 遷移工具三缺陷永久回歸測試、全量回歸重跑。
> **未完成**：教材雲端硬碟 `/admin/files`、AI 工具 `/admin/ai`、手機導覽入口補齊
> （shares／logs／health 在「更多」面板仍無入口）。
>
> `cargo`／`rustc`／Docker Build／正式環境部署：**未執行**（本輪禁止，依指示一律記「未執行」）。

## 1. 結果總覽

| 測試 | 指令 | 結果 |
|---|---|---|
| 本階段新增三頁（課表＋雷達兩頁） | `python3 tools/verify_shell_page.py --page <id>` | **128/128 通過**（timetable 46、radar 42、radar-input 40） |
| Phase 3.3 六頁（回歸） | 同上 | **268/268 通過** |
| Phase 3.1／3.2 八頁（回歸） | 同上 | **354/354 通過** |
| 整合回歸 | `python3 tools/integration_acceptance.py` | **263/263 通過**（無 SKIP；含 T09 事件順序） |
| 靜態回歸 | `node tools/v6_navigation_selftest.mjs` | **50/50 通過** |
| 瀏覽器驗收 | `python3 tools/preview_acceptance.py` | **16/16 通過** |
| **工具永久回歸（本階段新增）** | `python3 tools/tool_regression_test.py` | **85/85 通過** |
| Rust 編譯／測試 | `cargo check` / `cargo test` | **未執行**（本輪禁止） |

**斷言總數：128 + 268 + 354 + 263 + 50 + 16 + 85 = 1164 條**（Phase 3.3 的 951 條全部保留並重跑通過，
新增 128 條頁面驗證＋85 條工具回歸）。

**沒有以抽驗取代完整回歸**：14 個 shell 頁面全部逐頁重跑（桌機 1440×900＋手機 390×844）。

### 1.1 未納入本表的頁面

| 頁面 | 狀態 | 原因 |
|---|---|---|
| `/admin/detection-schedule` | 不在 951 基線內 | 驗證器沒有為這頁定義頁面專屬檢查項（E6／E7 一律記 FAIL）；本輪未改動此頁，維持原狀。 |
| `/admin/files`、`/admin/ai` | **未開始** | 依指示排在雷達之後；本輪時間用於雷達與工具回歸。 |

## 2. 課表 `/admin/timetable`：deep link 整頁重載已修好

### 2.1 根因
`dashboard.html` 在 `<head>` 內就註冊了 legacy handler
（`DASHBOARD_TIMETABLE_STANDALONE_REDIRECT_MOBILE_FIX_V1`）：`location.hash === '#timetable'` 時
80ms 後 `location.href = '/admin/timetable'`（整頁）。`navigation.js` 的 boot 段比它晚，攔不住。

### 2.2 修法（沒有改 dashboard.html、沒有用延遲競賽）
新增 `static/workspace/navigation-boot.js`（同步 script），由 `pages.rs`／fixture 伺服器
注入成 **`<head>` 的第一個 script**，只做一件事：把那個 legacy 旗標設為 `true`（關掉 legacy handler），
然後 `navigation.js` 的 `SHELL_REDIRECT_V1（boot）` 用既有 `resolveFromLocation()` →
`navigateTo(url, {push:true})` 做 **in-shell** 導覽。

- 位置保證順序，不是時間競賽：`<head>` 第一個 script 必然早於 `<head>` 內其它 inline script。
- **教訓（已寫進檔案註解）**：插在 `</head>` 之前仍排在 dashboard `<head>` 內 inline 之後 → 無效。
- CSP 仍是 `script-src 'self'`（外部檔案，沒有新增 unsafe-inline）。

### 2.3 驗證（E7c）
直開 `/admin#timetable`：`document` 請求 **1 次**、`mounted() === "timetable"`、
`window.DASHBOARD_TIMETABLE_STANDALONE_REDIRECT_MOBILE_FIX_V1 === true`、網址為 `/admin/timetable`。
修正前為 2 次載入且 `mounted()` 為 `null`。

### 2.4 手機真實入口（不用控制器導覽）
- 真實入口是 `#mobileNavFinalV2 button[data-view="timetable"]`（68×44，SVG 圖示）；
  `<a href="#timetable">` **不存在**。
- 驗證器改用 `page.tap()`（Playwright 自帶可點性檢查：可見、未被遮擋、位置穩定），
  失敗才依序降級 force-tap／DOM click，並在 E0c 標明實際走哪一條路徑。
- **踩到的坑**：驗證器原本在 tap 課表前先 tap 了「更多」——`#mobileMoreFinalV2` 是全螢幕 sheet，
  會蓋住底部導覽，於是 tap 落在 sheet 上。已把課表分支移到「開面板」之前
  （`if mobile and page_id == "timetable"` → `elif mobile`）。

### 2.5 事件順序（Phase 2.3 重跑）
`SHELL_REDIRECT_V1` 使用 `stopImmediatePropagation()` 接管課表分頁點擊。
重跑 `integration_acceptance.py` → **263/263**，其中 **T09（課表 nativeRedirect：事件順序無關＋未儲存保護）15/15 通過**，
其餘 16 組整合測試沒有回歸 → 這個接管沒有吃掉既有處理程序。

## 3. 雷達兩頁：`q()` 回 `null` 的根因與修法

### 3.1 定位（不是用 optional chaining 遮蓋）
執行期錯誤：`TypeError: Cannot read properties of null (reading 'addEventListener')`
→ `pages/radar.js:735`（`$('saveBarReset').addEventListener(...)`），由 `createPage()` 於初始化時觸發。

### 3.2 根因
兩頁的手機版固定儲存列

```html
<div id="saveBarMobile"> … <button id="saveBarReset"> … <button id="saveBarSave"> … </div>
```

寫在 **內容根 `<div class="wrap" data-workspace-content">` 之外**（body 直屬、`wrap` 之後）。
shell 掛載時只匯入 `[data-workspace-content]` 的內容，整塊被丟掉 → `q()` 找不到節點 →
初始化在第一個 `addEventListener` 就中斷（後面的掃碼／授權／監控全部沒綁上）。
靜態比對也一致：`radar.js` 引用 29 個 id、模板只有 28 個，缺的就是這 4 個（`saveBarMobile`／`State`／`Reset`／`Save`）。

同時修掉一個**驗證器**的錯誤：`radar-input` 的 id 是 `radar-input`，但網址是 `/admin/radar/input`；
驗證器把 id 當網址用，`wait_for_url` 必然逾時。現在網址一律取自 `routes.json`（唯一真實來源）。

### 3.3 修法（工具層，不逐頁手改）
`tools/migrate_shell_page.py` 新增 `_move_block_into_content()`（`OUTSIDE_CONTENT_ROOT_V1`）：
把指定區塊從「內容根之外」搬到內容根**收尾標籤之前**（第一次實作插在收尾之後，等於沒搬，已修）。
`radar`／`radar-input` 兩頁套用；搬移只改文件順序，`#saveBarMobile` 由 CSS 固定定位，視覺不變。

### 3.4 上線
`routes.json`：兩頁 `shell=true`、`factory=radar.js`／`radar-input.js`、`styles=[radar.css]`／`[radar-input.css]`；
`workspace.rs` 白名單補上四個檔案（`include_str!`，**未編譯**，Rust 一律記「未執行」）。

### 3.5 驗證（分別驗收）
- `/admin/radar`：**42/42 通過**（桌機＋手機），含掃碼／授權／點名監控／自動恢復／後端任務請求行為。
- `/admin/radar/input`：**40/40 通過**（桌機＋手機），含座標新增／移除上限、定位、儲存列、`OWN_CONFIRM_V1`。
- 直開兩頁（standalone）皆 0 pageerror。

## 4. 工具穩定性：三缺陷已成為永久回歸測試

新增 `tools/tool_regression_test.py`（**85 條**），另附 `tools/fixtures/orig_html/`（11 個遷移前原始 HTML 快照，
讓「重新產生」不必依賴 `/tmp` 暫存檔）。內容：

| 組 | 鎖住的行為 | 條數 |
|---|---|---|
| T1 `ensure_async` | 已合法的 JS **原樣返回**；真正缺 `async` 的函式才補；**同步工具函式（`byId`／`reset`／箭頭函式）不得被 async 化**；輸出 `node --check` 通過；`ensure_async` **冪等** | 6 |
| T2 `ANCHOR_REPLACE_ONCE_V1` | `old ⊂ new` 的規則套用一次後 `old` 只能出現一次；遷移產物不得殘留純替換規則的 `old`（否則再跑一次會二次轉換） | 19 |
| T3 `JS_CONCAT_MULTI_IIFE_V1` | 合成「兩段 inline script」輸入：段間孤兒 `})();` 被剝掉、兩段內容都保留、段標記可追溯；單段頁面不受影響；所有多段頁產物 `node --check` 通過 | 11 |
| T4 可重複生成 | 由原始 HTML fixture **連跑兩次產物 byte 相同**（idempotent）；**repo 內已提交的產物＝重新產生的結果** | 22 |

### 4.1 這套測試當場抓到的第四個缺陷（已修）
`CONTENT_ROOT_CLOSE_V1` 舊寫法是「把內容區最後一個 `</div>` 換成 `</main>`」；
活動紀錄頁那個 `</div>` 其實是頁面自己的 `#toast`，於是 toast 被切壞、`<main>` 只收到一半
（產物變成 `<div id="activityToast" class="toast"></main>`）。
已改成用標準 `html.parser` 計算「到頁面資產 `<script>` 之前還開著哪些元素」，**只補收尾標籤、不改既有節點**，
並加上 `main_downgraded` 閘門（`SHELL_INNER_MAIN_V1` 已降級的頁面不需要、也不該跑這段修補）。
修好後 11 個 fixture 的重新產物與 repo 檔案 byte 相同（T4c）。

## 5. 安全性與範圍

- 未改動 Router 設計、共用 factory 契約、CSS 隔離方式、資源白名單機制。
- CSP 未放寬：`preview/csp.txt` 仍為 `script-src 'self'`、`require-trusted-types-for 'script'`、無 `unsafe-inline`。
- `DOMPurify` 消毒流程未調整；`E15`（來源 id 全在）／`E17`（樣板 id 全在）／`E18`（自建節點都在 outlet 內）
  三頁皆通過。
- Rust 端只新增 `include_str!` 白名單項目；權限判斷邏輯未動。
- 未修改已定稿的 dashboard／管理總覽；未全面視覺改版。

## 6. 未完成項目（誠實列出）

1. **教材雲端硬碟 `/admin/files`**（221KB、13 段 inline script、內容根 `<main class="content">`）：
   尚未遷移。API 端點已盤點（`list`／`delete`／`download`／`import`／`import/status`／`mkdir`／`move`／
   `office`／`preview`／`rename`），下一輪從「內容根以外的節點」與「13 段 script 併檔」兩處開始。
2. **AI 工具 `/admin/ai`**：尚未遷移。0 段 inline script，行為在外部 `/admin/static/ai/js/opencode.js?v=2`，
   需先確認串流協定（不能假設是 SSE）再決定 factory 邊界。
3. **手機導覽補齊**：`shares`／`logs`／`health` 在手機「更多」面板仍**沒有入口**，
   驗證器目前以控制器導覽代入並記錄在「入口可達性」段落；這正是待補項目。
4. `detection-schedule` 的驗證器頁面專屬檢查項（E6／E7）仍未定義，故不在斷言總數內。

## 7. 重跑方式

```bash
# 1) 整合測試站台（fixture，port 8790）
cd tronclass_panel && python3 tools/integration_server.py --port 8790

# 2) 頁面驗證（每頁含桌機 + 手機兩輪）
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/verify_shell_page.py --page <timetable|radar|radar-input|...>

# 3) 三套既有回歸 + 一套新工具回歸
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/integration_acceptance.py   # 263/263
node tools/v6_navigation_selftest.mjs                                                       # 50/50
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/preview_acceptance.py        # 16/16
python3 tools/tool_regression_test.py                                                       # 85/85

# 4) 重新產生某一頁（先覆蓋回 tools/fixtures/orig_html/<page>.html，否則會二次轉換）
cp tools/fixtures/orig_html/<page>.html src/adapters/admin_web/static/<file>.html
python3 tools/migrate_shell_page.py --page <page>
node --check src/adapters/admin_web/static/workspace/pages/<page>.js
```

> 註：`radar-input` 的原始檔名是 `radar-input.html`，目標檔名是 `radar_input.html`（連字號→底線）。

## 8. 交付一致性

```bash
python3 tools/package_delivery.py --phase 3.4
python3 tools/verify_delivery_consistency.py --zip /home/user/tronclass-v6-phase3.4-deliverables.zip
```

---

## Phase 3.4 最終收尾（定稿，2026-12-26）

> 本節是 Phase 3.4 的**最終狀態**。上方各節保留各輪過程記錄；若與本節衝突，以本節為準。
> 已被取代的過程文件：`PHASE3.4-PLAN.md`、`WIP-logshealth.md`（檔頭已標記「過時」）。

### 回歸總表（全部實跑，無 SKIP、無刪除測試、無強制 PASS）

| 套件 | 指令 | 結果 |
| --- | --- | --- |
| Shell 頁面（20 條 shell 路由，桌機＋手機） | `python3 tools/verify_shell_page.py --page <id>` | **927/927** |
| 遷移工具回歸 | `python3 tools/tool_regression_test.py` | **92/92** |
| 整合驗收 | `python3 tools/integration_acceptance.py` | **263/263** |
| 預覽驗收 | `python3 tools/preview_acceptance.py` | **16/16** |
| 靜態契約（導覽核心） | `node tools/v6_navigation_selftest.mjs` | **50/50** |
| **合計** | | **1348 條全數通過** |

逐頁斷言數（桌機＋手機合計）：
`files 57`、`ai 57`、`detection-schedule 51`、`timetable 46`、`suspensions 55`、
`settings 49`、`notifications 48`、`devices 46`、`rest-days 44`、`update-times 42`、
`blacklist 45`、`activity 43`、`shares 45`、`logs 41`、`health 45`、`radar 43`、
`radar-input 41`、`homework 43`、`credits 43`、`bulletins 43` → 共 **927** 條。

### 這一輪修掉的三個問題

1. **AI 取消後 composer 卡在「生成中」（E7d）** — 根因是收尾邏輯分散：
   `sendMessage` 的 `finally` 只改 `isStreaming`，composer 的 `setSending(false)`
   則綁在 `onSend` 的 promise 上，兩邊對「誰負責收尾」沒有共識，取消後
   UI 就停在生成中。修法（AI_RUN_TOKEN_V1）：
   - `opencode.js` 引入 run token：每次送出建立一個 `run` 物件，
     收尾只有一個出口 `finishRun(run)`，且**只結束目前這一個 run**；
     舊 run 晚到的 `finally` 不會把新 run 的狀態蓋回去。
   - `stopGeneration()` 先把 `run.aborted = true` 並立刻 `finishRun()`，
     再去打 `/abort` —— 使用者按下停止就立刻可用，不等後端改狀態。
   - `waitForChatJob()` 在每一輪開頭／await 之後都檢查 `run.aborted` 與
     `__TC6_AI_DISPOSED`，一律以 `{state:'aborted'}` 收斂。
   - `composer.js` 導出 `setSending()` 並加上自己的 send token，
     確保舊的 `send()` 不會關掉新的 `send()` 的生成中狀態；收尾統一一處。
   - 離頁 cleanup 也會把進行中的 run 收掉（停輪詢＋UI 還原）。
   驗收（桌機＋手機各一組，全部通過）：E7 防重複提交、E7b 生成中狀態、
   **E7c 走 `/abort`**、**E7d 取消後可再送出**、**E7e 取消後立刻再送出（舊 run 不干擾）**、
   **E7f 正常完成**、**E7g 網路錯誤後可再送出**、**E7h 離頁清理（module 移除、離開後零輪詢）**。
2. **homework fixture 日期漂移** — `due_at`／`deadline` 原本寫死 2099／2026-01，
   跑到今天就變成「全部遠期或全部過期」，倒數與 24 小時緊急狀態失去意義。
   改成相對現在產生（`_iso_tw_from_now`）：30 分鐘後到期（緊急）、9 天後到期、
   3 天前已過期，三個欄位同值。**沒有改任何產品邏輯**；同時把 E6 的倒數斷言
   改為挑「分秒級」那一個節點（清單預設排序是 deadline_desc，第一個是 9 天後那件，
   取第一個永遠不會每秒變動）。結果 `homework 43/43`。
3. **靜態契約過時** — `isMountable` 的負面案例原本用 `files`（當時還沒遷移），
   Phase 3.4 之後 files／ai 都是 shell 路由。改成正面斷言 files／ai 可掛載、
   負面案例改用 host 分頁 `dashboard`，契約強度不變：`50/50`。

### 交付與一致性

- 打包工具：`python3 tools/package_delivery.py --phase 3.4`
- 檢查項目：20 條 shell 路由、資源白名單（`workspace.rs` 的 `ai.js`／`ai.css`）、
  SHA256、ZIP 完整性、逐檔一致性（缺少／多出／內容不同皆為 0）。
- 截圖：`deliverables/phase3.4/shots/`（files 與 ai 各桌機＋手機一張；手機那張走真實 tap）。

### 仍然沒做的事（不是遺漏，是限制）

- **Rust 端未編譯**：`workspace.rs` 的白名單只改原始碼，依規定不執行 Cargo／rustc，
  因此「編譯層面」未驗證。
- **未部署**：沒有動任何正式環境。
- **`dashboard`（`shell:false` 的主機頁）不在 shell 回歸清單內**：它由
  `preview_acceptance`（16/16）與既有 dashboard 測試覆蓋，Phase 3.4 未修改其版面。
