# PHASE 4.2 — 雷達點名／輸入頁視覺優化（`/admin/radar`、`/admin/radar-input`）

> 基準：V6 Design System **DS-1.2**；視覺正本＝管理總覽（Golden Overview）＋ Phase 4.1.1 已定稿風格。
> 範圍：只改 `radar.css`、`radar-input.css`，並**只刪除** `theme.css` 內屬於本頁的 legacy 覆寫。
> 未執行：`cargo check`／`cargo test`／`rustc`／Docker build／正式部署。
> 未觸碰：`files.css`／`files.js`（Phase 4.1.1 已鎖定）、Router／App Shell／API／CSP／後端、`radar.js`／`radar-input.js` 的業務邏輯。
> 日期：2026-12-27（Asia/Taipei）

---

## 1. 修改摘要

### ① 視覺語彙統一（`radar.css`、`radar-input.css`）

- **Token 換成 DS-1.2**：`--rd-bg/-card/-text/-muted/-line/-accent/-accent-soft/-ok/-bad/-warn/-info/-on-accent`
  與圓角尺度 `--rd-r-card:14px`／`--rd-r-tile:12px`／`--rd-r-ctl:10px`，淺色 + 深色兩組（`prefers-color-scheme` 與 `html[data-theme]` 雙軌）。
- **字級節奏**：root 14.5px／行高 1.6；卡片標題 15px/650；說明文字降到 12px 並隱藏重複說明
  （`#historyHint`、`details.tc-advanced` 後的 `.hint`、`#liveBadge` 卡片內的長說明）。
- **元件**：卡片 `18px 20px`＋14px 圓角；輸入框 `min-height:38px`、`focus-visible` 用 `color-mix` 3px 光環；
  按鈕 `min-height:36px`、`.secondary` 為白底描邊、`.danger` 走 `--rd-bad-soft`；`input[type=checkbox]` 用 `accent-color`。
- **狀態標籤**：`.badge` 改為「6px 圓點＋文字」的膠囊（`ok/bad/warn/panel/info/live`），
  `live` 有 `rd-pulse` 呼吸點，並在 `prefers-reduced-motion` 下停用 → 正常／等待／偵測中／成功／失敗可一眼區分。
- **資訊層級**：統計磚（雷達送出次數／成功／未成功／最近成功）成功綠、失敗紅、最近成功縮小；
  `.item` 加 hover；`.empty` 改成淡底實線框的居中說明；`.msgs:empty` 不佔高度。
- **radar-input 頁首**：移除漸層 hero（矩形色差來源），改為平面卡片標題；`#backRadar` 在**外殼模式**隱藏
  （返回由左上導覽列負責），獨立開啟時仍保留 → 返回操作只剩一顆。手機上標題與徽章改為上下排列。

### ② 宿主 CSS 汙染（真因，逐項做過對照實驗）

| 症狀 | 真因（用「停用某檔 CSS 再量」確認） | 處置 |
|---|---|---|
| 兩欄比例被改成 `1.15fr 1fr`，手機留白不對 | `theme.css` `body[data-section=radar] #mainGrid`、`html body #mainGrid{1fr 1.1fr}` | 刪除，改由 `radar.css` 的 `minmax(0,1.45fr) minmax(0,1fr)` 決定 |
| 卡片標題／說明／統計磚字級不受控 | `theme.css` `#mainGrid .card/h2/.hint`、`#mainGrid .stat*`、`#mainGrid .item/.empty/.coord` | 刪除（原位置留 `RADAR_LEGACY_RETIRED_V1` 註解） |
| 送出紀錄表格在桌機也要橫向捲動 | ① `radar.css` 舊規則 `.tbl-wrap table{table-layout:auto}` 蓋掉 `fixed`；② **`dashboard.css` 有全域 `table{min-width:900px}`** | 舊規則就地改成 `fixed`；本頁 `table` 補 `min-width:0` 復位 |
| 帳號／統計項目偶爾「淡到看不見」 | `theme.css` `.view.active,.panel,.stat,.card,.item{animation:v47-fadeUp .35s both}`＋頁面輪詢重繪 → 每次重繪重播淡入 | 本頁 `.item/.stat{animation:none}`，只留卡片進場 |

`theme.css` 的 `!important` 總數 **744 → 744**（只刪規則、沒新增）；本輪**沒有新增任何 `!important`**
（`radar.css` 3→3、`radar-input.css` 1→1）。

---

## 2. 修改後實測

| 項目 | 修改前 | 修改後 |
|---|---|---|
| `#mainGrid` 欄寬（1440，外殼） | `521.891px / 574.109px`（被宿主改成 1.15fr 1fr） | `648.641px / 447.359px`（1.45fr / 1fr，gap 14px） |
| 送出紀錄表格 | `.tbl-wrap` `scrollWidth 900 / clientWidth 607` → 卡片內橫向捲軸 | `607 / 607`，**無橫向捲動** |
| `table-layout` / `min-width` | `auto` / `900px` | `fixed` / `0` |
| 手機 390px 內容寬 | 322px（含溢出風險） | 322px、`scrollWidth == 390` |
| 水平溢出 | 1440／390 皆無 | 1440／390 皆無 |
| `radar-input` 表格 | `900px` 硬寬 | `670 / 670` |

---

## 3. 測試結果

| 測試 | 指令 | 結果 |
|---|---|---|
| 外殼頁面契約（雷達點名） | `python3 tools/verify_shell_page.py --page radar` | **43/43 通過**（與修改前基線相同） |
| 外殼頁面契約（雷達輸入） | `python3 tools/verify_shell_page.py --page radar-input` | **41/41 通過**（與修改前基線相同） |
| 視覺完整性 | `python3 tools/visual_parity.py --page radar` | **36/36 通過**（與修改前基線相同） |
| 互動預覽自測 | Playwright 開 `preview/radar-preview.html`（切頁／切深淺） | 零 `pageerror`、無水平溢出 |

> 依指示只跑本頁相關測試，未重跑全站 1348。業務邏輯（點名、掃碼、授權、計時器、請求取消、自動恢復）未改動一行 JS。

---

## 4. 殘留問題（可接受）

1. **fixture 資料不完整**：學校下拉空白、送出紀錄「送出者」空白、手機紀錄列出現 `#undefined`／`—`
   —— 皆為測試資料缺欄位，DOM 與樣式正常，非本輪造成。
2. **兩欄高度不對稱**：左欄（目前狀態＋送出紀錄）比右欄（座標設定＋我的位置）短，右欄下方留白；
   這是「卡片各自獨立、不拉齊高度」的既有結構決策，維持不變。
3. **standalone `/admin/radar` 沒有側欄**（Phase 3.5 既有行為，本輪未改）；`/admin/radar-input` 獨立開啟仍是 FIXTURE 頁，
   驗收一律走外殼 `/admin/radar/input`。
4. **靜態預覽不含側欄**：側欄由執行期 JS 產生類別，預覽只內嵌了頁首／內容區；互動預覽供視覺比對，非功能複本。

---

## 5. 交付物

| 路徑 | 內容 |
|---|---|
| `deliverables/phase4.2/shots/` | `before-*` 4 張、`after-*` 8 張（桌機／手機 × 淺／深 × 兩頁）、`compare-*` 4 張前後並排 |
| `deliverables/phase4.2/preview/radar-preview.html` | 互動預覽（可切「雷達點名／雷達輸入」、切深淺、切手機寬） |
| `deliverables/phase4.2/diffs/` | `radar.css.diff`、`radar-input.css.diff`、`theme.css.diff` |
| `PHASE4.2-ACCEPTANCE.md` | 本文件 |
| `HANDOVER.md` | 已追加 Phase 4.2 段 |
| `tronclass-v6-phase4.2-deliverables.zip` | 內含上述檔案＋實際修改的原始碼（`radar.css`、`radar-input.css`、`theme.css`） |

### 交付包資訊（以最終打包結果為準）

- 檔案：`tronclass-v6-phase4.2-deliverables.zip`，3.2 MB
- 內容：**31 個檔案**（＋7 個目錄項＝38 條目）；`SHA256SUMS` 內含 30 筆雜湊
- 目錄：`source/`（3：radar.css、radar-input.css、theme.css）、`diffs/`（3）、`shots/phase4.2/`（16）、
  `preview/`（1）、`tests/`（3）、`docs/`（3：PHASE4.2-ACCEPTANCE、HANDOVER、DESIGN_SYSTEM）、
  `MANIFEST.txt`、`SHA256SUMS`
- ZIP 自身的 SHA-256 記在包外的 `deliverables/phase4.2/ZIP-SHA256.txt`（重新打包會變動，故不寫進包內文件）

**Phase 4.2 到此停止，等待確認；不進入 Phase 4.3。**
