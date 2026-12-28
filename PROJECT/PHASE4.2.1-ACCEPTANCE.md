# PHASE 4.2.1 — 雷達點名／輸入頁最終收尾

> 基準：Phase 4.2 視覺成果（DS-1.2）＋管理總覽 Golden Reference。**不重新設計**，只補資料、修實資料下的排版與收尾驗證。
> 範圍：`/admin/radar`、`/admin/radar-input`（含其 fixture 與顯示層防護）。未改點名業務邏輯、未新增 `!important`。
> 未執行：`cargo check`／`cargo test`／`rustc`／Docker build／正式部署。
> 日期：2026-12-27（Asia/Taipei）

---

## 1. 修改摘要

### ① 補齊 fixture（`tools/integration_server.py`）

舊 fixture 只有 `id/username/at/event`，缺 `providers`、`config` 的座標與精度欄位、`summary`、
`accounts[].last`、`history[].timestamp/rollcall_id/user_name` → 學校下拉空白、送出者空白、手機紀錄列出現 `#undefined`。

現在 `FIXTURE_RADAR` 具備完整形狀（2 個學校、summary 12/9/3、3 個帳號含成功／失敗／尚無紀錄、3 筆歷史含 `rollcall_id`、
config 含 `coords/effective_coords/accuracy/altitude/device_location`）；`FIXTURE_RADAR_INPUT` 具備
`known_coords/effective_coords/live(2 場含 submitted_point 與 last_error)／history(2 筆)`。

### ② 缺欄位一律顯示「—」（顯示層防護，不改業務邏輯）

- `radar.js`：新增 `isNum()`／`fmtId()`；`fmtCoord()` 遇到缺值回 `—`（原本會印 `NaN`）；
  手機歷史卡片點名欄改用 `fmtId()`（原本 `'#' + undefined` → `#undefined`）；帳號名稱／送出者缺值回 `—`；
  統計值改走既有 `numOr(value, 0)`。
- `radar-input.js`：`fmtCoord()` 缺值回 `—`；`點名 ID`、`rollcallSelect` 選項與歷史表格的編號改用 `fmtId()`。
- 驗證：七種狀態 × 兩頁，`document.body.innerText` 的 `undefined|null|NaN` 命中數 **0**。

### ③ 真資料下的排版修正（都是「有資料才看得到」的問題）

| 問題（補資料後才浮現） | 真因 | 修法 |
|---|---|---|
| 時間欄折成 4 行 | 電腦版用 `toLocaleString()` → `12/31/2025, 11:30:00 PM` | `fmtTime()` 電腦版改固定 24 小時制 `YYYY/MM/DD HH:mm`（純顯示） |
| 送出者溢出壓到「結果」 | `radar.css` 舊規則把第 3、4 欄都設 `nowrap`，但欄序已是「時間／課程／送出者／結果」 | 只保留結果欄 `nowrap`；送出者可換行 |
| `[FIXTURE]` 從中間斷行 | `overflow-wrap:anywhere` | 第 2、3 欄改 `overflow-wrap:break-word; word-break:normal`，表格字級 12.5px，欄寬 118/96/116/60/124/auto |
| 座標輸入被裁成 `25.037:` | `.coord` 的 ops 欄固定 132px 吃光寬度 | grid 改 `26px minmax(0,1fr) minmax(0,1fr) auto`、輸入框 12.5px／`min-height:32px` |
| 「未列入」徽章壓到「改為預設」 | ops 欄固定寬＋`flex-wrap` 交錯 | ops 改 `nowrap`＋`align-items:center`，`.tag` 縮小 10.5px |
| 訊息欄內容被硬切 | 無行數限制 | 第 6 欄改次要色 11.5px＋`-webkit-line-clamp:2` |
| `已加入／裝置定位` 在窄欄折行 | radar-input 表格為 auto 版面、後兩欄只有 58/73px | 表格改 `table-layout:fixed`＋欄寬 96/auto/168/66/78/66 並 `nowrap` |

---

## 2. 測試結果（全部本次重跑）

| 測試 | 指令 | 結果 |
|---|---|---|
| Phase 4.2.1 稽核（狀態／模式／輪詢） | `python3 tools/radar_421_audit.py` | **86/86 通過** |
| 視覺完整性（雷達） | `python3 tools/visual_parity.py --page radar` | **36/36** |
| 視覺完整性（雷達輸入，桌機／手機 × 淺／深） | `python3 tools/visual_parity.py --page radar-input` | **36/36** |
| 共用導覽靜態契約 | `node tools/v6_navigation_selftest.mjs` | **50/50** |
| 外殼頁面契約（受影響頁回歸） | `verify_shell_page --page …` | radar **43/43**、radar-input **41/41**、files **57/57**、detection-schedule **51/51**、settings **49/49**、shares **45/45**、devices **46/46** |

稽核涵蓋：

- **狀態**：正常／等待／偵測中／成功／失敗／無資料／網路異常（兩頁各一輪），加上「網路異常→重試可恢復」。
- **模式**：standalone 與 shell（shell 由 `verify_shell_page` 的 E10／E11／E13 覆蓋）。standalone 桌機／手機皆無水平溢出、
  返回只有一顆（radar=`#dashBtn 回總覽`、radar-input=`#backRadar 回雷達設定`）、主要按鈕皆可點。
- **輪詢**：連續三次重繪，清單元素 `animation-name` 恆為 `none`、`opacity` 恆 1、項目數與統計文字不變、
  `setInterval` 增量為 0（不會重複建立計時器）。

> 註：`/admin/radar-input` 這個路徑在整合伺服器是 FIXTURE 佔位頁（`[FIXTURE] 獨立頁面`），
> 頁面的真正獨立版本是 `/admin/static/radar_input.html`，standalone 驗收在那裡執行。

---

## 3. 殘留問題（可接受）

1. **訊息欄與「座標／距離」內容重複**：後端 `history[].result` 本身就是完整描述字串；已降為次要色並限 2 行，未改資料契約。
2. **手機雷達頁歷史只顯示 8 筆**（電腦 20 筆）：Phase 3.x 既有設計。
3. **右欄（座標設定＋我的位置）比左欄高**：卡片各自獨立、不拉齊高度的既有決策。
4. **`/admin/radar-input` 獨立路徑仍是佔位頁**：整合伺服器行為，非頁面缺陷；驗收走 shell 或 `static/radar_input.html`。
5. **靜態預覽不含側欄**：側欄由執行期 JS 產生類別。

---

## 4. 交付物

| 路徑 | 內容 |
|---|---|
| `deliverables/phase4.2.1/shots/` | `after-*` 8 張（兩頁 × 桌機／手機 × 淺／深）＋ `compare-*` 4 張（4.2 → 4.2.1） |
| `deliverables/phase4.2.1/preview/radar-preview.html` | 互動預覽（切換兩頁／深淺／手機寬，離線可用） |
| `deliverables/phase4.2.1/diffs/` | `radar.css`、`radar-input.css`、`radar.js`、`radar-input.js`、`integration_server.py` |
| `deliverables/phase4.2.1/tests/` | 稽核、視覺完整性 ×2、導覽契約、頁面回歸原始輸出 |
| `deliverables/phase4.2.1/source/` | 實際修改的原始碼（4 個頁面檔＋fixture 伺服器＋稽核腳本） |
| `PHASE4.2.1-ACCEPTANCE.md`、`HANDOVER.md` | 本文件與交接更新 |
| `tronclass-v6-phase4.2.1-deliverables.zip` | 最終打包（檔數與 SHA-256 見回覆與 `ZIP-SHA256.txt`） |

**Phase 4.2.1 完成，停止等待確認；不進入 Phase 4.3。**
