# Phase 2.1 驗收報告（App Shell 共用導覽控制器）

**範圍**：只做 Phase 2.1。沒有開始遷移其他頁面、沒有動帳號／點名監控／雷達／教材的視覺，
沒有改任何 API、CSP、Session、授權或後端監控邏輯。

**基線**：`main` @ `8dd9bfc`，工作區乾淨。所有改動都在這之上，未提交（附 `changes.diff`）。

---

## 1. 一頁看完的結論

共用導覽控制器現在有**明確的掛載契約**：頁面要透過白名單註冊 factory 才能被掛進 shell，
`routes.json` 決定「哪些路由可以在 shell 內開」，頁面樣式用 `data-tc6-page` 範圍化，
任何失敗都有可重試的錯誤狀態。試點 `/admin/detection-schedule` 已完成遷移，
功能、API 請求格式與權限行為 1:1 保留。

**但**：Rust 未編譯、瀏覽器未實跑（環境限制），這兩點是本輪驗收的天花板，見 §5。

## 2. 對照驗收項

| 驗收項 | 結果 | 落地位置 |
|---|---|---|
| **P0-01** factory 初始化 | 達成 | `navigation.js`：`TronclassWorkspacePages` + `waitForFactory` + `loadFactoryScript`；`routes.json.factory` 只能是小寫扁平的 `*.js`；`workspace.rs` 以 `include_str!` 靜態白名單提供檔案 |
| **P0-02** 回到宿主 | 達成 | `unmountToHost()`：移除 outlet、清 `data-tc6-page`、停用頁面 CSS、`activateHostView()` 還原 `data-view`；`outlet()` 維護 `main[data-tc6-outlet-host]` |
| **P1-01** 未儲存保護 | 達成 | `dirty()` → `updateDirty()` → `permitLeave()`；`beforeunload` 只在 dirty 時掛；`popstate` 被取消時用 `pushState` 把 URL 推回 |
| **P1-02** 快速切換 | 達成 | 每頁一個 `AbortController`；`mountSeq` 作廢過期請求並即時 `leave/dispose`；`teardown()` 順序 abort → leave → dispose；不呼叫任何監控 API |
| **P1-03** 資源載入 | 達成 | 白名單＋`factoryLoads` 去重＋失敗刪除可重試；`syncStyles()` 切頁時 `link.disabled=true`；CSS 全掛 `[data-tc6-page="detection-schedule"]`（自測驗證 0 外洩） |
| **P1-04** URL 與歷史 | 達成 | `pushState`/`popstate`/`positions` 捲動還原/`markActive()` 同步 `aria-current`；`/admin` 無 hash 會解析回 `overview`（修正了會解析成 `entry` 的問題） |
| **P1-05** 異常狀態 | 達成 | `classifyFetch()` 分 `auth/redirect/error/not-html/ok`；`data-auth` 檢查；15s 逾時；四種失敗都有訊息與重試鈕 |
| **P1-06** 試點功能對等 | 達成 | API 路徑／POST 欄位／401·403 導回／狀態徽章／課表清單／儲存流程全部保留，由自測逐項比對字串 |
| **P1-07** 預覽真實性 | 達成 | `preview/navigation-preview.html` 載入**正式環境同一份** `navigation.js`；假的只有 `tools/preview_server.py` 的兩個端點，回應內容標記 `[FIXTURE]` |
| **P1-08** 入口統一 | 達成 | `NAV_LINK_SELECTOR` 涵蓋 Sidebar／rail／`nav.tabs`／手機底部／更多表單；宿主分頁清單改由 `routes.json` 推導（原本手寫 4 個，漏了 timetable／materials） |

## 3. 過程中修掉的真問題（不是重構，是 bug）

1. **`/admin` 無 hash 被解析成 `entry`（登入入口）**，而不是 `overview`。
   原因：`'' === ''` 被當成「精確命中」，且路由宣告順序決定結果。已改成
   「有空 hash 才比對 hash，否則優先選宿主路由」。
2. **宿主分頁清單手寫漏了 `timetable`／`materials`**：點那兩個分頁不會 `pushState`、
   不會檢查未儲存變更。已改為由 `routes.json` 的 `host`/`view` 推導並以 DOM `#view-*` 驗證。
3. **`pageAssetUrl()` 會接受 `.css`**：`routes.json` 若把 `factory` 寫成 `.css`，仍會注入
   `<script>`。已限制 factory 只接受 `.js`。
4. **`sessionStorage` 未防護**：沙箱化 iframe／Safari 私密模式會丟 `SecurityError`，
   整個導覽會初始化失敗。已加 try/catch。
5. **掛載後宿主內容沒有讓位**：controller 建了 outlet，但沒有任何機制隱藏 `main > .protected`，
   實際會變成「新頁面在上、舊分頁在下」。已加 `main[data-tc6-outlet-host]` +
   `main[data-tc6-outlet-host] > .protected{display:none}`。

## 4. 已執行的驗證（可重跑）

```
node --check navigation.js                                  → OK
node --check pages/detection-schedule.js                   → OK
node tools/v6_navigation_selftest.mjs                      → 31/31 passed
python3 tools/build_navigation_preview.py                  → preview/ 產生成功
python3 tools/preview_server.py --port 8787                → 啟動成功
curl 9 個端點（HTML／JS／CSS／JSON／POST）                  → 全部 200，Content-Type 正確
```

`v6_navigation_selftest.mjs` 的 31 項包含：純函式行為（路由比對、跨來源拒絕、
資產檔名白名單、`classifyFetch`）、`routes.json` 契約（id 唯一、parent/back 可解析、
shell route 必有合法 factory/styles、例外流程不得標成 shell/host）、
頁面 CSS 零外洩 selector、試點 HTML 無 inline script/style 且功能節點齊全、
factory 的 API 契約與生命週期鉤子。

## 5. 沒有執行的驗證（請不要當成已通過）

| 項目 | 原因 |
|---|---|
| `cargo check` / `cargo test` | 本輪明令禁止任何 Rust 編譯工具。`workspace.rs` 的 `shell_page_assets_match_registry`、`shell_page_asset_names_are_flat` 兩個測試**從未執行**。 |
| 真實瀏覽器行為（切換／上一頁／confirm 取消／手機底部同步／捲動還原） | 環境無瀏覽器執行檔，且禁止下載（Playwright/Chromium 屬大量下載）。 |
| 正式站部署驗證 | 禁止部署。 |

替代方案：`preview/` + `tools/preview_server.py` 可在任何有瀏覽器的機器上完整走一遍
（步驟見 `HANDOVER.md` §5 A1–A9、B1–B5）。

## 6. 沒有被削弱的東西

Session、CSRF、CSP（`script-src 'self'`／`style-src 'self'` 原樣）、Trusted Types
（新增程式碼只用 DOMParser + `importNode`，不新增 TT policy）、管理員／檢視者權限分離、
API 授權、檔案路徑與存取限制、登入與分享密碼限流、稽核紀錄、點名監控與自動恢復：
**全部未修改**。前端只負責顯示過濾，不取代後端授權。
