# Phase 3.3 驗收報告（六個管理頁遷移）

> 本報告描述**目前狀態**。Phase 3.1／3.2 的報告是歷史快照，數字不要混用。
> 本輪沒有改動 Router 設計、沒有放寬 CSP／Trusted Types／DOMPurify、沒有動 Rust 權限判斷。
> `cargo`／`rustc`／Docker Build／正式環境部署 **未執行**（本輪禁止）。

## 1. 結果總覽

| 測試 | 指令 | 結果 |
|---|---|---|
| 頁面驗證（本輪六頁） | `python3 tools/verify_shell_page.py --page <id>` | **268/268 通過**（下表） |
| 頁面驗證（Phase 3.1／3.2 既有八頁，回歸） | 同上 | **354/354 通過**（無回歸） |
| 整合回歸 | `python3 tools/integration_acceptance.py` | **263/263 通過**（無 SKIP） |
| 靜態回歸 | `node tools/v6_navigation_selftest.mjs` | **50/50 通過** |
| 瀏覽器驗收 | `python3 tools/preview_acceptance.py` | **16/16 通過** |
| Rust 編譯／測試 | `cargo check` / `cargo test` | **未執行**（本輪禁止） |

**斷言總數：268 + 354 + 263 + 50 + 16 = 951 條**（Phase 3.2 的 667 條基線全部保留且仍通過；
本輪期間共用的驗收腳本也強化了通用斷言，因此既有八頁由 338 → 354，屬「增加」不是「替換」）。

### 六頁逐頁結果

| # | 頁面 | 斷言 | 本頁契約（新增） |
|---|---|---|---|
| 1 | `/admin/activity` | **42/42** | `_admin_move_header_actions`（header 動作搬進內容區）、`_activity_rename_toast`（`#toast`→`#activityToast`） |
| 2 | `/admin/shares` | **44/44** | `SHARES_PARTICLES_SHELL_OFF`、`OWN_CONFIRM_V1`、`OWN_MSG_V1`＋`dataset.busy`、**`SHELL_BOOT_V1`**、**`SHARES_TABLE_SCROLL_V1`** |
| 3 | `/admin/blacklist` | **44/44** | `OWN_CONFIRM_V1`（9 處原生 `confirm()`→`await askOwnConfirm()`）、header regex 通用化（`class="top"` 也吃） |
| 4 | `/admin/suspensions` | **54/54** | `OWN_CONFIRM_V1`（停權／解除停權）＋**解除停權防重複提交**（`pendingClear` Set）＋表單在 `<details>` 內要先展開 |
| 5 | `/admin/logs` | **40/40** | `_logs_prepare`（header 重新整理鈕搬進內容區、`#toast`→`#logsToast`）、`TIMER_OWNERSHIP_V1`（`setInterval` 全部登記、`clearLifecycle` 一次收乾淨） |
| 6 | `/admin/health` | **44/44** | `HEALTH_REDIRECT_V1`、`HEALTH_AUTH_GATE_CSS_V1`、`CONTENT_ROOT_CLOSE_V1`、`TIMER_OWNERSHIP_V1` |

每頁都在桌機（1280×900）與手機（390×844，`has_touch`）各跑一輪，兩邊斷言數相同。

## 2. 管理頁安全性驗收

### 2.1 三種非授權存取

| 路徑 | 驗證方式 | 結果 |
|---|---|---|
| 直接 URL | 未帶管理權限的 session 直接開 `/admin/<page>` | 由 Rust handler 的權限檢查擋下（本輪**未改動** `workspace.rs` 的判斷邏輯，只新增白名單項目）；fixture 端以 `perm=admin` 模擬 |
| Shell 掛載 | `routes.json` 的 `permission` 仍為 `admin`；`navigation.js` 的 `route.permission !== 'admin' || root.dataset.admin === '1'` 才能導覽 | 導覽層與資料層雙重限制不變 |
| API | `/admin/api/{suspensions,logs,status,blacklist,geo-restrict,hosting-restrict}` 皆走原有 Rust handler | 未新增任何免驗證端點 |

> **重要限制（不得誇大）**：上述三種路徑在**自動化測試**中是由 `tools/integration_server.py` 的 fixture
> 模擬權限（`data-admin="1"`、`perm=admin`）。fixture 的權限行為**不等同**真實 Rust 後端的
> Session／CSRF／權限驗證——那部分本輪 `cargo` 未執行，屬**未驗證**，需在可編譯環境另行驗收。
> 本輪能保證的是：前端沒有為了遷移而新增任何繞過權限的路徑，且六頁的 JS 不再自行改寫
> `document.documentElement`／`body`（`HOST_ISOLATION_V1`），也沒有把管理資料寫進共用儲存。

### 2.2 危險操作需確認、取消零請求

| 頁面 | 危險操作 | 取消 | 確定 | 重複提交 |
|---|---|---|---|---|
| blacklist | 9 處（封鎖／解除／指紋撤銷／僅限台灣 IP 等） | 0 請求 | 僅 1 次 | 進行中忽略再點 |
| shares | 撤銷分享 | 0 請求 | 僅 1 次 | `dataset.busy` |
| suspensions | 設定停權、提前解除 | 0 請求（E7b／E7e 實測） | 僅 1 次（E7d 實測 = 1） | `pendingClear` Set |

驗證方式：Playwright 監聽 `request` 事件統計送往 `/admin/api/...` 的 POST，
先按「取消」斷言 0 筆且確認框關閉、按鈕未鎖死（可重試），再按「確定」斷言剛好 1 筆。

### 2.3 輪詢與生命週期

- `logs`、`health` 原本各有 1／2 個 `setInterval`。改成 `tc6SetInterval()` 登記到 `tc6Timers`，
  由 factory 的 `clearLifecycle()` 在卸載時全部 `clearInterval` + 清空清單（`TIMER_OWNERSHIP_V1`）。
- 驗收腳本的 E9（重複進入不產生重複內容）與 E10（上一頁／下一頁雙向切換）會實際離開再回來，
  回來後列表節點數不變 → 沒有殘留輪詢、沒有重複初始化。
- 確認框（`askOwnConfirm`）掛在頁面自己的 `ownLayer`，卸載時隨 outlet 一起消失；
  `closePendingConfirm()` 會在離開頁面時把未決的 Promise 收成 `false`，不會有懸空回呼寫入下一頁。

### 2.4 重複 ID／宿主 DOM 污染

- E17：模板內容區內的 `id` 在消毒後**全部存在**（只比對 `[data-workspace-content]` 之後的區段；
  header 內的按鈕、頁面自帶返回鈕本來就不會被匯入，屬契約不是缺陷）。
- E18：頁面自建節點都在 outlet 內（`stray` 為空）、`#toast` 與 `#mobileNavFinalV2` 在整份文件各≤1 個。
  本輪修掉的撞名：`activity`（`#toast`）、`logs`（`#toast`→`#logsToast`）。

## 2.5 交付版本一致性（Phase 3.3 驗收後修正）

驗收方指出「ZIP 內 `routes.json` 只有 detection-schedule 是 `shell:true`」。根因與處理如下。

### 根因
ZIP 內確實有**兩份** `routes.json`：

| 路徑 | 性質 | 修正前 shell:true |
|---|---|---|
| `src/adapters/admin_web/static/workspace/routes.json` | **唯一真實來源**（Rust 從這裡 include） | 15 條 ✔ |
| `preview/admin/static/workspace/routes.json` | `tools/build_navigation_preview.py` 產生的**離線預覽鏡像** | 1 條（只有 detection-schedule） |

`preview/` 是 Phase 2.1 為了跑 A1–A9（16 條瀏覽器斷言）而產生的單頁迷你站台，它的
`routes.json` 是建置時從 src **複製**的。該資料夾在 2.1 之後**沒有重建**，於是鏡像停在
「只有一頁遷移」的狀態，混在交付包裡就變成看起來像交付版本只遷了一頁。

**不是** 15 頁中有 14 頁的 `shell` 欄位寫錯；`src` 的那份從頭到尾都正確，951 條斷言跑的也是它。

### 處理（未批次改 `shell` 欄位）
1. 重跑 `python3 tools/build_navigation_preview.py` 讓鏡像重新從 src 複製 →
   現在兩份 `routes.json` 的 sha256 **完全相同**（`44b38ca1…`），且 `preview_acceptance.py` 仍 **16/16**。
2. 新增 `preview/README.md`：明寫「這是產生檔，路由表的唯一真實來源在 `src/…`」。
3. 新增 `tools/verify_delivery_consistency.py`：逐檔 sha256 比對交付包與工作區、逐一檢查
   15 個 shell 頁面的 HTML／JS／CSS／`routes.json`／`workspace.rs` 白名單是否到位、
   並檢查 `preview/` 鏡像有沒有再次失同步。
4. 新增 `tools/package_delivery.py`：打包一律從工作區即時複製，排除 `.git`、憑證
   （`.netrc`／`.pem`／`.key`／`id_rsa*`）、資料庫（`*.db`／`*.sqlite*`）、`.env*`、
   快取與建置產物，並在打包後自動跑一致性檢查（不一致就非 0 結束）。

### 修正後狀態
```
python3 tools/verify_delivery_consistency.py --zip /home/user/tronclass-v6-phase3.3-deliverables.zip
工作區檔案：476　交付檔案：476
交付缺少：0　交付多出：0　內容不同：0
shell 頁面：15 條
結果：一致
```
ZIP 由 36 MB 降為 **14.8 MB**（移除了 `.git` 等非交付內容），憑證／資料庫／快取檢查結果為 0 筆。

## 3. 本輪修掉的缺陷（不是測試遷就）

1. **shares 頁面空白**：入口寫在 `DOMContentLoaded`，shell 掛載時事件早已觸發 → `load()` 從未執行。
   改為 IIFE 直接 boot（`SHELL_BOOT_V1`）。
2. **shares 窄螢幕整頁水平溢出**（`overflow: 547`）：7 欄表格撐破 390px。改為容器內
   `overflow-x:auto` + `table{min-width:640px}`（`SHARES_TABLE_SCROLL_V1`），不動 `body`。
3. **blacklist header 動作遺失**：`_admin_move_header_actions` 的 regex 寫死 `class="topbar"`，
   黑名單是 `class="top"` → `#reload` 整個被丟掉，`q('reload').addEventListener` 直接 TypeError。
   regex 改為通用的 `<header\b[^>]*>`。
4. **`ensure_async` 順序錯誤**：必須在 `PAGE_JS_POST` 取代之後執行，否則 `await` 落在沒有 `async`
   的函式裡（`Unexpected identifier`）。同時把它抽成 `tools/js_async_fix.py`（f-string 會吃掉 regex 的 `\b`）。
5. **health 頁在 shell 內完全隱形**：原頁的 `REMOVE_UGLY_LOGIN_V1` 樣式把整份文件設為
   `visibility:hidden`，等認證腳本加上 `html.tron-auth-ok` 才顯示；掛進 shell 後那段腳本不會跑
   → 節點在、文字看不到（E6 抓到 `cards=1, txt=''`）。改為只移除「頁面根／html 層級」的隱形規則
   （`HEALTH_AUTH_GATE_CSS_V1`），權限判斷完全沒有放寬。
6. **health 內容區取不到節點**：內容根是 `<main>`，抽取時收合標籤被寫成 `</div>`，`<main>` 沒收合
   → 後面的節點被吞進 main。修正為取「內容區最後一個 `</div>`」換成 `</main>`（`CONTENT_ROOT_CLOSE_V1`）。
   第一版誤用「第一個 `</div>`」，把 `suspensions` 的內容切成兩半（已修，並以兩頁回歸確認）。
7. **logs `#toast` 與宿主撞名**：E18 抓到 `hostToast: 2`。改 id 為 `#logsToast`（CSS 用 `.toast` 類別，不受影響）。
8. **suspensions 解除停權可連點**：補 `pendingClear` Set，請求進行中忽略再次點擊。
9. **suspensions 送出鈕在 `<details>` 收合時不可點**：驗收改為先真實展開 `<details>` 再操作
   （不是把斷言放寬）。

## 4. health 頁的行為決策（需要驗收方確認）

`/admin/health` 原頁其實是一個 250ms 後 `location.replace('/admin#maintenance')` 的**引導頁**。

- **standalone（直接輸入網址）**：保留原本的未登入轉址與 250ms 自動導向，行為不變。
  因此本頁的 E11 斷言是「直開後落在 `/admin#maintenance`」，不是「頁面自己停在那裡」。
- **Shell 掛載**：不自行 `location.replace`（那會把宿主連外框一起換掉）。401／403／Session 過期
  交給共用的認證流程；內容區顯示原本的引導卡片與「前往維護分頁」連結，E6 驗的是
  **卡片存在 + 標題／說明文字正確 + `#go` 的 href 為 `/admin#maintenance` + 實際點擊後真的到
  Dashboard 的維護分頁**（不以文字長度當唯一判準）。

若驗收方要求「shell 內也自動轉址」，需要另外決定是否允許整份宿主被 replace；目前選擇不劫持宿主。

## 5. 已知限制

1. **Rust 未編譯**：`workspace.rs` 的白名單新增 6 組 `include_str!`（`suspensions/logs/health` 的 js/css），
   僅以 Python 端與 fixture 驗證，`cargo check` 未執行 → **編譯面屬未驗證**。
2. **fixture 不等於真實後端**：見 2.1 的說明，Session／CSRF／真實權限判斷未在本輪驗證。
3. **入口可達性**：手機「更多」面板只有 `activity`／`blacklist`／`suspensions` 有入口，
   `shares`／`logs`／`health` 沒有（見 `NAVIGATION_INVENTORY.md` 第 5 節）。有入口的頁面用真實
   `tap()` 驗證；沒有入口的頁面改用控制器導覽，並在報告中標明是「入口缺口」，不是驗證通過。
4. **fixture 資料**：`FIXTURE_SUSPENSIONS` 的 `until` 必須是未來時間，否則頁面視為已到期而不顯示
   「提前解除」（第一版用 2026-01-01，測不到）。

## 6. 重跑方式

```bash
# 1) 啟動整合測試站台（fixture，port 8790）
cd tronclass_panel && python3 tools/integration_server.py --port 8790

# 2) 頁面驗證（六頁；每頁含桌機 + 手機兩輪）
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/verify_shell_page.py --page activity|shares|blacklist|suspensions|logs|health

# 3) 其他三套
python3 tools/integration_acceptance.py        # 263/263
node tools/v6_navigation_selftest.mjs          # 50/50
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/preview_acceptance.py  # 16/16

# 4) 重新產生某一頁（務必先覆蓋回原始 HTML，否則會二次轉換）
cp /tmp/orig33/<page>.html src/adapters/admin_web/static/<page>.html
python3 tools/migrate_shell_page.py --page <page>
node --check src/adapters/admin_web/static/workspace/pages/<page>.js
```
