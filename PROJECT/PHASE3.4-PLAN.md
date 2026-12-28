> ⚠️ **已過時（SUPERSEDED）**：本檔是 Phase 3.4 開工前的計畫稿，僅供追溯。
> 正式狀態與驗收數字見 `PHASE3.4-ACCEPTANCE.md`（定稿）與 `HANDOVER.md`。

# Phase 3.4 計畫與現況（五頁，依序）

**最新狀態（見 `PHASE3.4-ACCEPTANCE.md`）**
- ✅ 課表 `/admin/timetable`：完成，42/42。
- ⏸ 雷達 `/admin/radar`、雷達設定 `/admin/radar/input`：遷移後 factory 執行期錯誤未解，**已回滾** `shell:false`。
- ⬜ 教材 `/admin/files`、AI 工具 `/admin/ai`：未開始。
- ⬜ 手機導覽補齊（shares／logs／health）：未開始。

> 本檔只記錄**已查證的事實**與工作順序。尚未開始任何一頁的遷移。

## 0. 前置：交付一致性（已完成）

見 `PHASE3.3-ACCEPTANCE.md` 第 2.5 節。ZIP 內 `routes.json` 只有一頁 `shell:true` 的根因是
`preview/`（Phase 2.1 產生檔）的鏡像沒有重建；已重建、加上 `preview/README.md`，並新增
`tools/verify_delivery_consistency.py`＋`tools/package_delivery.py`。
現況：交付包與工作區 **逐檔 sha256 相同（476 檔、0 差異）**，15 條 shell 頁面全部到位。

## 1. 五頁現況調查（2026-12-26）

原始 HTML 已備份到 `/tmp/orig34/<page>.html`（重跑 migration 前必須先覆蓋回去）。

| 頁面 | 檔案 | 大小 | inline script | `confirm()` | `setInterval` | header | 內容根 | routes.json 現況 |
|---|---|---|---|---|---|---|---|---|
| 課表 | `timetable.html` | 110 KB | 10 | 3 | 1 | 無 | `<main class="page">` | `shell:false`／`permission:handler` |
| 教材 | `files.html` | 221 KB | 13 | 4 | 1 | `topbar` | `<main class="content">` | `shell:false`／`permission:handler` |
| 雷達點名 | `radar.html` | 39 KB | 2 | 1 | 1 | `top-header` | 無 `<main>` | `shell:false`／`permission:admin` |
| 雷達設定 | `radar_input.html` | 25 KB | 1 | 0 | 1 | `head` | 無 `<main>` | `shell:false`／`permission:handler` |
| AI 工具 | `ai.html` | 15 KB | 0 | 0 | 0 | `chat-header` | `<main class="chat-panel" id="chatPanel">` | `shell:false`／`permission:handler` |

主要 API：`/admin/api/timetable[/sync,/sync/run,/import]`、`/admin/api/files/[list,download,import,delete,mkdir,…]`、
`/admin/api/radar`、`/admin/api/radar/input`；`ai.html` 本身不直接打 API（走外部 JS 與串流端點）。

**待查項目（尚未確認，不得先假設）**
1. 「`nativeRedirect`」在 `timetable.html` 內出現 0 次 —— 需要進一步確認它是否在
   `static/js/timetable-*.js`、`navigation.js` 或 Rust handler 裡，才能談「解除」。
2. `radar.html`／`radar_input.html` 沒有 `<main>`，內容根要用 `content_root_new` 指定，
   且要先確認是否有「掃碼／授權」的整頁流程必須留在 shell 外。
3. `files.html` 含全螢幕預覽、掃碼、下載、Office 預覽：這些依約**維持獨立**，
   遷移時要確保連結仍是整頁開啟（不能被 shell 攔截）。
4. `ai.html` 的串流與取消請求要確認端點（SSE？），才能設計「離頁清理＋防重複提交」的驗收。
5. `shares`／`logs`／`health` 的手機入口：`navigation.js` 目前的手機「更多」面板是硬編清單，
   要改為由 `routes.json` 依權限產生（且不得影響既有 12 條入口）。

## 2. 工作順序與每頁的關卡

| # | 頁面 | 專屬必驗項目 |
|---|---|---|
| 1 | `/admin/timetable` | 解除 nativeRedirect 前先證明「所有入口＋歷史紀錄」正常（上一頁／下一頁、直開、側欄與手機入口） |
| 2 | `/admin/files` | 上傳、下載、分享、資料夾、檔案預覽、Office 預覽全部保留；預覽／下載維持獨立開頁 |
| 3 | `/admin/radar` | 既有點名流程不變；不影響後端監控／自動恢復／掃描任務 |
| 4 | `/admin/radar/input` | 設定寫入、與 radar 頁的資料一致性 |
| 5 | `/admin/ai` | 串流、取消請求、離頁清理、重複提交 |
| 6 | 跨頁 | `shares`／`logs`／`health` 手機入口（依權限顯示、真實 `tap()` 驗證） |

每頁固定流程（與 3.3 相同）：
覆蓋回 `/tmp/orig34/<page>.html` → 設定 `PAGES_CFG`／`PAGE_*_POST` → migrate →
`node --check` → `routes.json` ＋ `workspace.rs` ＋ `integration_server.py` fixture →
verifier 分支 → 跑 `--page <id>` 到全綠 → 才動下一頁。

**驗收基線**：951 條全部保留；追加的新斷言另計，不得刪除或弱化既有斷言。
**禁止**：Cargo／rustc／Docker Build／大型依賴安裝／正式環境部署；不重構 Router、
不改已定稿總覽、不放寬 CSP／Trusted Types／DOMPurify。


---

## 追加：本次回合完成状態（2026-12-26）

| 項目 | 狀態 |
|---|---|
| 課表 deep link `/admin#timetable` 整頁重載 | **已修**（`navigation-boot.js` 為 `<head>` 第一個 script）→ timetable 46/46 |
| 手機真實入口 tap 驗證 | **已修驗證器**（課表入口在底部導覽，不可先開「更多」全螢幕面板） |
| Phase 2.3 事件順序重跑 | 263/263（T09 事件順序 15/15） |
| 雷達兩頁 `q()` 回 null | **根因：#saveBarMobile 在內容根之外**；工具 `OUTSIDE_CONTENT_ROOT_V1` 修正 → radar 42/42、radar-input 40/40 |
| 驗證器把 id 當網址（radar-input） | **已修**：網址一律取自 routes.json |
| 工具三缺陷永久回歸 | `tools/tool_regression_test.py` 85/85（另含可重複生成） |
| 額外抓到的第四個工具缺陷 | `CONTENT_ROOT_CLOSE_V1` 改為剖析器式「只補收尾、不改節點」 |
| 全量回歸 | 頁面 750＋整合 263＋靜態 50＋瀏覽器 16＋工具 85 ＝ **1164 條全通過** |
| 教材 /admin/files、AI /admin/ai、手機導覽入口補齊 | **未開始**（下一回合） |
