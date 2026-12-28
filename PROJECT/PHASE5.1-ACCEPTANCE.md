# Phase 5.1 驗收報告（PHASE 5.1 ACCEPTANCE）

**範圍**：全站功能與使用者情境驗收（55 條路由）。基準 Phase 4.6.1（`98beaf2`／`01ce6cd`）已封版，
本階段**不重設計 UI、保留 DS-1.2**。
**日期**：2026-12-26　**分支**：`feat/ui-ds12-final`

---

## 0. 結論（先看這裡）

| 項目 | 結果 |
|---|---|
| 流程測項（A–H 八組） | **76 PASS｜4 BLOCKED｜0 FAIL**（共 80 項） |
| health 啟用 JS 執行期測試 | **8/8 PASS** |
| Dashboard 宿主頁專屬驗證（新增 runner） | **11/11 PASS**（desktop 5＋mobile 6） |
| 功能覆蓋矩陣 | 55 條路由：TESTED **28**、PARTIAL **8**、BLOCKED **17**、NOT_TESTED **2** |
| 產品缺陷 | **2 筆，皆已修並回歸**（P-51-01／P-51-02） |
| 測試夾具缺陷 | **5 筆，皆已修**（T-51-01…T-51-05） |
| 判定為非缺陷（曾被誤判） | 8 筆（N-51-01…08），依據見 `DEFECTS.md` |

**唯一未能驗證的部分是「真實後端」**：本階段禁止 Cargo／rustc／Docker build／部署，
所以 Rust HTTP handler、SQLite 寫入、OIDC／WebAuthn、Office 轉檔、Tronclass proxy 一律 **BLOCKED**。
fixture 只能證明「前端在使用者操作後做出正確動作」（真的發請求、把錯誤顯示出來、不假成功、不洩漏監聽器），
**不能**證明後端語意正確。這一點在 `FUNCTIONAL_COVERAGE.md` 逐條標註。

---

## 1. 測試環境與方法

* 被測服務：`tools/integration_server.py`（fixture）`http://127.0.0.1:8790`，以 `bash tools/_srv_restart.sh` 起停。
* 瀏覽器：Playwright Chromium（`PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers`），桌面 1440×900、手機 390×844。
* 每個測項都以**真實使用者動作**驅動：滑鼠點擊／鍵盤輸入／檔案選擇／下載／瀏覽器上一頁／改 hash／
  切離線／注入 500／注入逾時；不以「元素存在」代替「行為正確」。
* 失敗注入開關：`/__fixture/fail?prefix=…`（GET 與 POST 皆生效）、`/__fixture/stress?page=…&mode=empty|full`。
* 測項總表：`reports/phase5.1/tests/flows.log`（逐項 PASS/FAIL/BLOCKED 與實測數據）、
  統計：`reports/phase5.1/stats/flows.json`、`stats/health-js.json`、`stats/controls.json`。

可重跑指令：

```bash
bash tools/_srv_restart.sh                                     # 起 fixture，輸出 health 200
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/phase51_flows.py --group A,B,C,D,E,F,G,H \
    --log reports/phase5.1/tests/flows.log --json reports/phase5.1/stats/flows.json
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase51_health_js.py
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase51_inventory.py   # → stats/controls.json
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/verify_shell_page.py --page dashboard --base http://127.0.0.1:8790
python3 tools/phase51_coverage.py                              # → FUNCTIONAL_COVERAGE.md
```

---

## 2. 九項任務對照

| # | 任務 | 做法 | 證據 |
|---|---|---|---|
| 1 | 55 條路由／API／按鈕／表單／選單／流程盤點 → 覆蓋矩陣 | `tools/phase51_inventory.py` 以 Playwright 實地走訪 30 個目標頁面，抽出每頁按鈕／輸入／選單（`stats/controls.json`）；再與 `routes.json` 55 條路由交叉成矩陣 | `FUNCTIONAL_COVERAGE.md`、`reports/phase5.1/stats/controls.json` |
| 2 | 登入登出、權限、課表、作業、學分、公告、教材雲端硬碟、雷達點名、AI、全部管理功能 | B1／B2（登出、session 過期）＋C1–C11（核心功能）＋D（14 個管理頁渲染）＋H（21 頁按鈕） | `tests/flows.log`；B3/B4/B5 與 17 條路由 BLOCKED（見 §4） |
| 3 | 空資料／大量資料／極端值／重複操作／快速切頁／重新整理／網路中斷／逾時／異常恢復 | E1–E3（empty/full/髒資料）、F1–F8（連點、快速切頁、請求中重載、離線、500、逾時、恢復） | `E1/E2` 卡片 0→17／18、`overflow=0`、`nan=false`；`F4/F6` 錯誤真的浮現且 `假成功=False`；`F5/F7` 恢復後 2 卡 |
| 4 | 手機真實操作、返回鍵、虛擬鍵盤、下載、上傳、預覽、跨頁狀態 | G1–G6（390×844，tap／type／filechooser／download 事件） | `G1` 返回 `/admin#overview`＋nav 可見；`G2` 值正確 `overflow=0`；`G3` 下載 `報告.docx`＋`fileChooser YES`；`G4` 上傳 1 請求；`G5` 200 `text/plain`；`G6` `#accounts` |
| 5 | 修復 dashboard 0/3 缺口；health 啟用 JS 執行期測試 | P-51-01（`PHASE51_HASH_NAV_V1`）＋新增 `verify_shell_page.py --page dashboard` runner（11 項宿主頁斷言）；`tools/phase51_health_js.py` 8 項 | `F2/F2b/G1/G6`；dashboard 11/11；health 8/8（H1 轉址、H2 渲染、H3 零錯誤、H4 真的打 `/api/health`、H4b 一鍵檢查 6 項、H5/H5b shell 內掛載、H6 離頁計時器歸零） |
| 6 | 修正 homework fixture 時間漂移，測試可重複執行、不依賴手動重啟 | `fixture_homework()` 工廠：每次請求以「現在」為基準重算截止時間，不再用固定時間戳；`_srv_restart.sh` 由測試腳本自行呼叫 | `F1`（連點 5 次 → 請求 5）、`F5/F7`（恢復後 2 卡）、`E2`（大量資料 17 卡）連續多輪重跑數字一致 |
| 7 | 審查 Phase 4.6.1 改過的四個測試工具，確認新舊斷言等效或更強 | 見 §3 逐條稽核表（7 處，全部**更強**） | `DEFECTS.md` T-51-05 |
| 8 | 找無效按鈕、假成功提示、功能缺漏、資料不同步、事件監聽器與計時器洩漏 | H1（21 頁、共 216 顆可見按鈕逐一實點）＋H2/H3（監聽器／計時器）＋H4（console error）；假成功由 F4/F6/C8/C9 專項驗 | H1 無無效按鈕；H2 找到並修掉 P-51-02；H3 執行中計時器 15→10（離頁歸零）；H4 21 頁零 console error |
| 9 | 每項缺陷記錄重現步驟、根因、嚴重度、修復、回歸證據 | `DEFECTS.md`：P-51-01/02、T-51-01…05、N-51-01…08 | 各筆均附可重跑測項名稱與實測輸出 |

### H1 無效按鈕掃描的規模（本輪）

| 頁面 | 可見按鈕 | 結果 |
|---|---|---|
| rest-days | 34 | 無無效按鈕 |
| notifications | 24 | 無無效按鈕 |
| files | 18 | 無無效按鈕 |
| ai | 14 | 無無效按鈕 |
| radar | 13 | 無無效按鈕 |
| homework | 12 | 無無效按鈕 |
| bulletins | 11 | 無無效按鈕 |
| timetable／shares／blacklist／radar-input | 9／8／8／8 | 無無效按鈕 |
| settings／push-status／activity／rest 等 10 頁 | 2–6 | 無無效按鈕 |
| **合計** | **216** | **0 顆無反應** |

---

## 3. 任務 7：測試工具斷言稽核（新舊等效／更強）

> 原則：**可以改得更貼近真實行為，但不能為了 PASS 而放寬**。以下 7 處都是「原本測錯對象」→
> 改成測真實行為，且新斷言比舊斷言**更難通過**。每一處都附上人工實測證據。

| # | 位置 | 舊斷言（問題） | 新斷言（更強的理由） | 人工證據 |
|---|---|---|---|---|
| 1 | `tools/verify_shell_page.py` dashboard | 用 shell 遷移流程驗宿主頁 → 找不到 `[data-tc6-outlet]`，**必然 0/3 假 FAIL** | 新增 `run_dashboard()`：D1 外殼完整、D2 預設 `#overview`、D3 每個導覽入口都到真實畫面、D4 零 pageerror、D5 上一頁換檢視、D6 行動版底部導覽＋無溢出（5＋6 項） | `11/11 通過`（D5 `{"hash":"#accounts","views":["view-accounts"]}`） |
| 2 | `F2` 快速切頁 | 用 `location.hash = '#x'` 直接改 → 只測到 hash 賦值，沒測到使用者點擊 | 真的點 `.tab[data-view]` **12 次**，每次比對 `hash` 與唯一 active 的 `view-*`，並要求 header 只有 1 個 | `{"hash":"#rollcall","active":["view-rollcall"],"header":1} errors=[]` |
| 3 | `F2b`（新增） | 無此測項 | 深連結／上一頁專項：改 hash 後檢視必須跟著換 | `{"hash":"#maintenance","active":["view-maintenance"]}`（修復前此項必 FAIL → P-51-01） |
| 4 | `C6/C7` 檔案頁 | 期待 `#list tr` 與 `dialog[open]`（都不存在）→ 假 FAIL | `C6` 改真實表格 `table tbody tr`（4→1 過濾）；`C7` 改驗**整頁導向** `/admin/shares` 且目標頁真的有卡片 | `dest={"path":"/admin/shares","cards":4,"text":385}` |
| 5 | `G2/G2b/G3` 手機 | tap 手機上 0×0 的桌機元件 → TimeoutError 假 FAIL | `G2` 改在 AI 頁 `#composerInput` 真輸入，驗輸入值與 `overflow`；`G2b` 驗桌機搜尋框收合且行動版篩選鈕 ≥2；`G3` 走 `drive-menu → #driveSheet → 下載`，驗實際下載檔名與 `filechooser` | `G2 value=手機輸入測試 overflow=0`；`G2b w=0 filters=10`；`G3 報告.docx fileChooser YES` |
| 6 | `H1` 無效按鈕掃描 | 只比 `document.body.innerHTML` 長度 → 篩選鈕／預設值／下載／開檔選擇器全被判無反應 | 快照加入：所有 `input/textarea/select` 的 value 與 checked、`.active/.on/.selected/[aria-pressed]` 計數、`__p51dl`（`<a download>`、`<input type=file>`、`URL.createObjectURL`、`showOpenFilePicker`）、`__p51prompt`（prompt/confirm/alert）、`#driveSheet` 等浮層；並排除「點擊前已 active」的 idempotent 鈕、對每個疑似無效鈕**重新載入乾淨頁面再點一次**複驗 | timetable 兩顆鈕由假 FAIL → PASS（實際會下載 CSV／開檔案選擇器）；notifications 預設值鈕實測 0→3 列→6 列 |
| 7 | `H2/H3` 洩漏 | 量「累計建立次數」，門檻 +40／+6 → 有清乾淨的實作照樣成長，**假 PASS 風險** | 量「淨存活」：`add−remove`、`setInterval−clearInterval`，且只認**沒有 `signal` 的全域監聽器**（`signal` 版由 `AbortController` 移除，不經 `removeEventListener`），門檻收緊到 **+1／+2** | 改量測後立刻抓到真缺陷 P-51-02（修前 5 輪淨存活 +77、每輪 2 個裸全域）；修後 `0 → 0（+0）`、計時器 `15 → 10` |

**沒有放寬的證明**：本階段未新增 `!important`、未降低任何既有斷言門檻、未新增豁免清單、
未修改任何 CSS／設計 token（合計 `src` 只動 2 個檔案：`dashboard.html` 9 行 JS、`homework.js` 7 行 JS）。

---

## 4. BLOCKED 清單（誠實標註，未驗不等於通過）

**測項**（4 項，全部因「fixture 無真實認證／需真實後端」）

| 測項 | 為何 BLOCKED |
|---|---|
| A5 未登入直開管理頁會被伺服器擋下 | fixture 一律注入 `auth-ok` 並改寫 `dest`；伺服器端守門在 Rust handler |
| B3 非管理員權限矩陣 | fixture 固定注入 `data-admin=1`，無法模擬低權限 session |
| B4 登入表單（帳密、記住帳號、錯誤訊息） | fixture 沒有 `/admin` 登入處理器，直接回已登入 dashboard |
| B5 OIDC／Passkey 真實認證 | 需真實 IdP 與 WebAuthn 環境 |

**路由**（17 條，見 `FUNCTIONAL_COVERAGE.md`）：`entry`、`file-office`、`share-public`、`share-unlock`、
`office-public`、`oidc`、`proxy-entry`、`proxy`、`proxy-course`、`proxy-upload`、`proxy-bulletins`、
`proxy-bulletins-desc`、`scanner`、`radar-tool`、`blocked`、`geo-blocked`、`hosting-blocked`。

**PARTIAL 的 8 條**（只驗到 fixture 能驗的部分）：`materials-view`、`attendance`、`file-preview`、
`radar`、`passkey`、`password`、`ai`、`logout`。

**NOT_TESTED 的 2 條**：`mock`、`number`（`routes.json` 保留但無使用者入口）。

---

## 5. 本階段修改的檔案

| 檔案 | 變更 | 目的 |
|---|---|---|
| `src/adapters/admin_web/static/dashboard.html` | +9 行 JS（`PHASE51_HASH_NAV_V1`） | P-51-01 深連結／上一頁 |
| `src/adapters/admin_web/static/workspace/pages/homework.js` | 2 處監聽器改綁 `ctx.signal`（`PHASE51_HW_LISTENER_SCOPE_V1`） | P-51-02 洩漏 |
| `tools/integration_server.py` | `FAIL_INJECTION_V2`、`PHASE51_GENERIC_PAGES_V1`、`PHASE51_PUBLIC_ROUTES_V1`、`PHASE51_404_V1`、`PHASE51_HEALTH_CONTRACT_V1`、SSE MIME、`fixture_homework()` | T-51-01…04、任務 6 |
| `tools/verify_shell_page.py` | 新增 `run_dashboard()`（+104 行） | 任務 5 |
| `tools/phase51_flows.py`（新） | A–H 八組 80 測項 | 任務 2–4、8 |
| `tools/phase51_health_js.py`（新） | health 8 項＋`--json` | 任務 5 |
| `tools/phase51_inventory.py`（新） | 控件盤點 → `stats/controls.json` | 任務 1 |
| `tools/phase51_coverage.py`（新） | 產生 `FUNCTIONAL_COVERAGE.md` | 任務 1 |
| `tools/package_phase51.py`（新） | 產生交付 ZIP | 交付 |

diff：`reports/phase5.1/diff/*.diff`（dashboard、homework、fixture、verify_shell_page）。

---

## 6. 停止點

Phase 5.1 可執行項全部完成：**0 FAIL、0 NOT_TESTED（除 2 條無入口路由）、4 項 BLOCKED 均已標註原因**。
依指示**不進入 Phase 5.2**，亦未 push／merge。
