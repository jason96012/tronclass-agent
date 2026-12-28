# Phase 5.1 缺陷紀錄（DEFECTS）

> 本階段以「真實使用者視角」操作 fixture 上的全部頁面，把每一個**確認**的問題記在這裡。
> 每筆都要求：重現步驟 → 根因 → 嚴重度 → 修復 → 回歸證據（可重跑的測項名稱）。
>
> 分類：
> * **產品缺陷（P-51-xx）**：`src/` 內的前端程式碼真的有問題，本階段已修並回歸。
> * **測試夾具缺陷（T-51-xx）**：`tools/integration_server.py` 等測試替身的問題；會造成**假 PASS（更危險）**
>   或**假 FAIL**，本階段已修。
> * **判定為非缺陷（N-51-xx）**：一度被自動化判為無效按鈕／異常，經真實操作與原始碼確認是正確行為，
>   附上判定依據，供後續階段不要重複懷疑。
>
> ⚠️ 後端（Rust handler／SQLite 寫入／OIDC／WebAuthn／Office 轉檔／Tronclass proxy）本階段**禁止編譯與部署**，
> 相關行為一律 `BLOCKED`，不列入缺陷（未驗 ≠ 無缺陷）。

---

## 一、產品缺陷（已修）

### P-51-01　Dashboard 深連結與瀏覽器上一頁不會切換檢視（Phase 4.6.1 遺留的 0/3 缺口）　🔴 高

**現象**
`/admin#accounts`、`/admin#rollcall`、`/admin#maintenance` 直接開啟時，頁面永遠停在 `#overview`；
把網址 hash 改成 `#accounts` 或用瀏覽器「上一頁／下一頁」也不會換檢視。
`#timetable` 更糟：被 `dashboard.html` 行 1001 的既有 redirect 清成空 hash。

**重現步驟（修復前）**
1. `bash tools/_srv_restart.sh`（fixture 起在 `http://127.0.0.1:8790`）
2. 瀏覽器開 `/admin#accounts` → 顯示的是總覽（`view-overview` 為 active），hash 雖是 `#accounts` 但沒有切換。
3. 開 `/admin`，點「帳號」分頁，再按瀏覽器上一頁 → 檢視不變。
4. `location.hash = '#timetable'` → hash 被清成 `''`。

**根因**
`dashboard.html` 只有 `.tab[data-view]` 的 click handler（行 2833 `switchView`），
**沒有任何 `hashchange` 監聽**；初始化的 `ensureNav`（行 3080）也只讀一次 hash。
行為只在使用者「點分頁」時才成立，深連結與上一頁／下一頁完全失效。
（`#timetable` 的 redirect 是 Phase 4.6.1 的刻意設計：課表已遷到 shell 課表頁，維持不動。）

**修復**：`PHASE51_HASH_NAV_V1`（`src/adapters/admin_web/static/dashboard.html`）
新增 `hashchange` 監聽 → 呼叫既有 `switchView`，白名單 `overview|accounts|rollcall|maintenance`；
只在 `/admin`、`/admin/`、`/admin/dashboard` 生效，避免影響其他宿主頁。
diff：`reports/phase5.1/diff/dashboard-hash-nav.diff`

**回歸證據**
* `F2 dashboard：連點分頁 12 次後 hash 與可見檢視一致、零 pageerror` → `{"hash": "#rollcall", "active": ["view-rollcall"], "header": 1} errors=[]`
* `F2b dashboard：直接改 hash（深連結／上一頁）會切換檢視` → `{"hash": "#maintenance", "active": ["view-maintenance"]}`
* `G1`（手機返回）、`G6`（跨頁狀態停在 `#accounts`）皆 PASS
* `tools/verify_shell_page.py --page dashboard`（本階段新增 dashboard runner）desktop／mobile 全綠

---

### P-51-02　作業頁把 2 個全域名稱空間監聽器綁在沒有 `ctx.signal` 的裸 `addEventListener` 上（每次進出疊一份）　🔴 高

**現象**
反覆在「總覽 ↔ 作業截止追蹤」之間切 5 次：`window`／`document` 上的監聽器持續增加，
沒有任何一個被移除。這些回呼還握著**前一次掛載**的 `overlayStack` 閉包，
所以返回鍵／Escape 會作用在已經卸載的浮層上。

**重現步驟（修復前）**
1. 開 `/admin`，等外殼載入完成。
2. 在 console 掛樁（本階段用的就是這支）：
   ```js
   window.__p51l={add:0,rm:0};
   const a=EventTarget.prototype.addEventListener, r=EventTarget.prototype.removeEventListener;
   EventTarget.prototype.addEventListener=function(...x){window.__p51l.add++;return a.apply(this,x)};
   EventTarget.prototype.removeEventListener=function(...x){window.__p51l.rm++;return r.apply(this,x)};
   ```
3. 迴圈 5 次：`TronclassWorkspace.navigate('/admin/homework')` → 1.2s → `navigate('/admin/dashboard')`。
4. 讀 `__p51l`：淨存活 126 → 203（**每輪 +15，全程只有 5 次 remove**）。
   逐筆追 stack 後確認每輪新增的 3 個全域監聽器是：
   `win:popstate`、`doc:keydown`（**無 signal**）＋ `doc:visibilitychange`（有 signal，正常）。

**根因**
`src/adapters/admin_web/static/workspace/pages/homework.js`
行 370 `window.addEventListener('popstate', …)` 與行 380 `document.addEventListener('keydown', …)`
是裸呼叫。同檔開頭註解（第 12–13 行）與行 2164 的 `HOMEWORK_SHELL_LIFECYCLE_V1`
都明訂「listener 一律綁在 `ctx.signal`」，這兩處是漏改。

**修復**：`PHASE51_HW_LISTENER_SCOPE_V1` — 兩處都改為 `signal ? { signal } : undefined`
（`createPage(ctx)` 內 `signal` 已在作用域）。diff：`reports/phase5.1/diff/homework-listener-scope.diff`

**回歸證據**
* `H2 進出作業頁 5 次：未綁 signal 的全域監聽器不成長` →
  `無 signal 全域 listener 0 → 0（+0）；全域新增 {'win:popstate [signal]': 5, 'doc:keydown [signal]': 5, 'doc:visibilitychange [signal]': 5}`
* `H3 進出作業頁 5 次：淨存活計時器不成長` → `執行中 setInterval 15 → 10（+-5）`（離頁後歸零，無計時器洩漏）
* 同頁 `C3/E1/E2/E3/F1/F4–F8/G2b` 全數維持 PASS（修 listener 未改變行為）

**殘留說明（誠實標註）**
每次掛載另有 15 個**元素層級**監聽器綁在被卸載的 DOM 節點上。這些節點連同監聽器會被 GC，
不是可累積的洩漏（H2 的判定因此只看 `window`／`document`）。未改動，屬既有設計。

---

## 二、測試夾具缺陷（已修，會造成假 PASS／假 FAIL）

### T-51-01　`FAIL_PREFIXES` 只作用在 `do_POST`，`GET /admin/api/*` 永遠成功 → F6 有假 PASS 風險　🔴 高

**現象**
F6（「後端 500 時錯誤要浮現」）開關 `/__fixture/fail?prefix=/admin/api/homework` 後，
`GET /admin/api/homework` 仍回 200，頁面顯示正常資料。測試看似「有測到失敗路徑」，其實根本沒注入失敗。

**重現**：`curl -s 'http://127.0.0.1:8790/__fixture/fail?prefix=/admin/api/homework'` 後
`curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8790/admin/api/homework` → `200`（修復前）。

**根因**：`tools/integration_server.py` 只有 `do_POST`（行 1106 附近）會消費 `FAIL_PREFIXES`。

**修復**：`FAIL_INJECTION_V2` — `do_GET` 的 `/admin/api/` 分支也比對 `FAIL_PREFIXES`，命中回 500 JSON。
**回歸證據**：`F6 後端 500 時錯誤會浮現給使用者（不是靜默失敗）`、`F7 後端恢復後重新整理可回到正常狀態`、
`F4 離線時按重新整理會顯示錯誤（不是假成功）` 三項 PASS（F4/F6 明確認到錯誤字樣且 `假成功=False`）。

### T-51-02　`/admin/<page>` 一律回 `STANDALONE_PAGE` 佔位頁 → 3 個管理頁假 FAIL　🟠 中

**現象**：`/admin/push-status`、`/admin/passkey`、`/admin/password` 在 D 組 `items=0`、`text` 只有 48–52 字，
被判定「頁面沒有渲染資料」。

**根因**：fixture 只認得白名單頁面，其餘 `/admin/x` 全部回通用佔位 HTML；
但這三頁在 `static/` 下**確實有自己的 HTML**，正式服務會直接服務檔案。

**修復**：`PHASE51_GENERIC_PAGES_V1` — `/admin/<name>` 若 `static/<name>.html`（`-`→`_`）存在就服務它並注入 `route_id`，
找不到才回佔位頁。**回歸證據**：`D·push-status items=4`、`D·passkey 1`、`D·password 1`，
C+D 共 25/25 PASS。

### T-51-03　公開路由語意不對：`/` 回佔位、未知路徑沒有 404 語意　🟠 中

**現象**：訪客流程（A 組）無法在 fixture 上驗首頁與 404，因為 `/` 回的是佔位頁、
任意未知路徑也回 200 佔位頁。

**修復**：`PHASE51_PUBLIC_ROUTES_V1`（`/` → `landing.html`）＋ `PHASE51_404_V1`（未知路徑 → `404.html`）。
**回歸證據**：`A1 / 可瀏覽`（200、標題 `jasonserver｜Tronclass 作業`、2756 字）、
`A4 未知路徑回 404 且有可讀內容（不是白畫面）`。

### T-51-04　health 三個端點回同一份 payload，契約不明　🟠 中

**現象**：`#refreshHealth`／`#healthBox` 相關斷言在 fixture 上會「看似通過」，
但 `/api/health`、`/health/check`、`/health/history` 三者回傳形狀相同，前端若接錯端點也測不出來。

**修復**：`PHASE51_HEALTH_CONTRACT_V1` — 摘要（**無** `checks`）／`{checks:[…]}`／`{started_at, samples:[…]}`
三種形狀分開；SSE 另給正確 MIME。
**回歸證據**：`tools/phase51_health_js.py` **8/8 PASS**，其中
`H4 健康資訊按鈕真的打 /admin/api/health 並渲染摘要與資源卡片`（請求=2、卡片=11）、
`H4b 一鍵檢查會渲染檢查結果（#maintChecks 有項目）`（items=6）、
`H6 離開 health 頁後計時器歸零`（駐留 0／離開 0）。

### T-51-05　Phase 4.6.1 改動過的測試工具，有 6 處斷言過弱（會假 PASS 或假 FAIL）　🔴 高

詳見 `PHASE5.1-ACCEPTANCE.md` 的「任務 7：測試工具斷言稽核」一節（逐條列新舊斷言與等效／更強的理由）。

---

## 三、判定為非缺陷（N-51-xx，附判定依據）

| 編號 | 一度被判為 | 真實判定 | 判定依據（本階段實測） |
|---|---|---|---|
| N-51-01 | `timetable` 的「匯入 CSV」「下載 CSV 範本」是無效按鈕（H1 連續兩輪 FAIL） | 兩顆都會動作，是**掃描器看不到**開啟檔案選擇器與 Blob 下載 | Playwright 實測：`#downloadCsvBtn` 真的產生 `timetable_template.csv` 下載；`#importCsvBtn` 真的觸發 `filechooser`。掃描器補上 `fileChooser`／`URL.createObjectURL`／`<input type=file>.click()` 攔截後 PASS |
| N-51-02 | `notifications`「標準推薦 24/6/1」「密集提醒 48/24/12/6/2/1」是假按鈕 | 真的會重建 `#hwLadderRows` | 實測點擊後 `#hwLadderRows` 由 0 列 → 3 列 `['24','6','1']`，再點 → 6 列 `['48','24','12','6','2','1']`；`js/notifications-page.js:426` 有 `[data-hw-ladder]` 綁定 |
| N-51-03 | `bulletins`「取消」「全部」無效 | 需先進入「發布公告」狀態才有意義；`全部` 是 chip 且預設即 active | 乾淨頁面重載後逐一驗證：`取消`（`#pubCancel`）在發布列展開時可見且會關閉該列；`全部`（`.chip.active`）已是選中狀態，重點不會有變化 |
| N-51-04 | `homework`「⏳ 未繳交 2」無效 | 該篩選**預設就是 active** | 點擊前後都 `class="filter-tab active"`，屬 idempotent；掃描器改為「pre-active 不計入無效按鈕」 |
| N-51-05 | 作業頁手機版 `#searchInput` 尺寸 0×0（疑似版面壞掉） | 桌機搜尋框在行動版**刻意收合**，行動版改用篩選鈕 | `G2b`：`#searchInput` `w=0`、`.filter-tab` 10 個可見可用；`G2` 改在 AI 頁 `#composerInput` 驗虛擬鍵盤輸入 → 值正確、`overflow=0` |
| N-51-06 | 檔案列「下載」`<a>` 尺寸 0×0 | 行動版走 `button.drive-menu` → `#driveSheet` | 實測 8 個 `drive-menu`；tap 第 2 個 → sheet 顯示 預覽／下載／分享／重新命名／移動到…／刪除；`G3` 下載得 `報告.docx` |
| N-51-07 | `#manageShares` 沒開彈窗 | 它是**整頁導向** `/admin/shares` | `C7`：點擊後 `path=/admin/shares`、`cards=4`、`text=385` |
| N-51-08 | `health` 頁的 `#healthBox`／`#refreshHealth` 找不到 | 實際控件是 `#maintFinalSummary`／`#maintRefresh`（維護分頁） | `phase51_health_js.py` H2/H4 以真實 id 驗證通過 |

---

## 四、統計

| 類別 | 數量 | 已修 | 回歸證據 |
|---|---|---|---|
| 產品缺陷（P-51） | 2 | 2 | F2／F2b／G1／G6；H2／H3 |
| 測試夾具缺陷（T-51） | 5 | 5 | A1／A4／C+D 25/25／F4–F7／health 8/8 |
| 判定非缺陷（N-51） | 8 | —（非缺陷） | 見上表 |
| BLOCKED（需真實後端，禁 Cargo／部署） | 4 測項 ＋ 17 條路由 | — | 見 `FUNCTIONAL_COVERAGE.md` |
