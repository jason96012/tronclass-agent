# Phase 4.4 驗收文件 — 課表／作業截止倒數／學分狀態／學校公告

> 日期：2026-12-27　範圍：`/admin/timetable`、`/admin/homework`、`/admin/credits`、`/admin/bulletins`
> 鎖定不動：Phase 3.5、4.1／4.1.1（files）、4.2／4.2.1（radar、radar-input）、4.3（ai）
> 狀態：**完成，等待確認，不進入 Phase 4.5**

## 1. 範圍與限制

* 沿用 DS-1.2、Golden Overview 與已鎖定頁面的風格；四頁只做資訊層級、卡片、表格、狀態標籤、手機配置與深淺色。
* 保留既有功能、API、權限、生命週期；**未修改任何 API／Router／權限／CSP**。
* 禁止：Cargo、rustc、Docker build、正式部署、高記憶體操作 —— 皆未使用。
* **`!important` 未新增**：四頁的本輪追加區 0 條（`timetable` 360、`homework` 118、`credits` 15、`bulletins` 18 條皆為原檔既有）。

## 2. 各頁問題與處理

### 2.1 課表 `/admin/timetable`

| 問題 | 處理 |
|---|---|
| 進頁就出現「讀取帳號／權限失敗：Cannot set properties of null」→ 整張課表空白 | `timetable.js` 的 `loadStatus()` 直接對 `#brandSub`／`#meLink` 賦值，外殼沒有這兩個節點。改為取到節點才寫入（`timetable.js` 唯一改動，19 行 diff）。 |
| fixture 欄位與頁面 `normalize()` 不一致（`day/period/course` vs `weekday/period_start/course_name`） | `tools/integration_server.py` 的 `FIXTURE_TIMETABLE` 補齊 `weekday／period_start／period_end／start_time／end_time／classroom`，並補到 5 門課。 |
| 「課表」在頁首與表格上方各印一次 | 表格上方的 `.tt-poster-title` 隱藏；外殼模式下頁內 `h1` 不再重複。 |
| 節次欄 `.n/.t` 是白字（舊版給深色節次欄用），淺色下幾乎看不見 | 以同特異度、較晚的規則改回 DS-1.2 文字色（深色另有兩條掛載）。 |
| 每個空格都是一個白框＋陰影，視覺噪音大 | 空格透明、只有 hover 才上底色；課堂改成淡紫卡（`color-mix` 邊框＋底），課名可折 3 行。 |
| 手機「今天課表」是深藍大色塊 | 改成淡紫卡片（accent 8%），週列按鈕改 DS-1.2 樣式。 |
| 頁面自己的舊變數（`--bg/--card/--primary`…） | 全部指到 DS-1.2；深色以「屬性重複一次」提高特異度覆寫，不新增 `!important`。 |

### 2.2 作業截止倒數 `/admin/homework`

* 「繳交概況」四條長列 → **四格指標**（數字 26px 為主角、顏色對應 urgent/warn/info/good），手機 2×2。
* 篩選（分頁籤＋三個下拉＋搜尋）收進同一張工具列卡片；膠囊按鈕 32px。
* 卡片：單一 14px 圓角、`0 1px 2px` 陰影；標題 15px/650；`類型／開放時間／截止期限／分數` 標籤降為 11px 次要色，值 12.5px；底部狀態字改次要色，紅色只留給倒數。
* 變數（`--ds-*`、`--color-*`）指到 DS-1.2，淺色／深色雙掛載。

### 2.3 學分狀態 `/admin/credits`

* 頁首那段長說明限制 2 行、12.5px 次要色；外殼已印頁名，桌機不再重複 `h1`（手機 `.page-head` 是橫向排版，保留 `h1` 以免同步列被擠成 0 寬）。
* 學分總覽：大數字 26px、進度條 8px 圓角、右側補充說明限 2 行。
* 五格指標（必修／通識／本系選修／自由選修／修業學期）統一 14px 圓角與 22px 數字；手機 2×2。
* 科目列、缺口列、chips、表格表頭統一 DS-1.2 邊框與字級。

### 2.4 學校公告 `/admin/bulletins`

* 工具列：計數靠左、發佈／重新整理靠右（原本混在一起）。
* 篩選 chips 收成一張卡片、30px 高。
* 公告卡：右上與標題下的日期重複 → 只留一處；內文限 3 行；底部四顆動作鈕縮成 30px 膠囊、hover 才上主色。

## 2.5 收尾補強（2026-12-27 追加）

1. **課表深色統一 DS-1.2（最小修正）**：不改結構，只就地換掉衝突規則裡的值 ——
   `@media(prefers-color-scheme:dark)` 與 `html[data-theme="dark"]` 的變數組（`--bg #0b0f19→#14161d`、
   `--card #182232→#1b1e28`、`--line #334155→#2b3040`、`--primary #3b82f6→#c3baff`…），
   以及深色寫死的中間色（節次籤 `#334155→#20242f`、次要文字 `#94a3b8→#9aa1b2`、主要文字 `#f1f5f9→#eceef5`、
   頁首 `#0b0f19→#14161d`）。另外宿主以 `background:var(--tc-paper)!important` 上底，
   本頁把 `--tc-paper` 指到 DS-1.2 卡片色（淺 `#fff` / 深 `#1b1e28`），不必覆寫宿主的 `!important`。
   本輪稍早那段「重複屬性提高特異度」的深色覆寫已移除，避免兩份定義。
2. **手機學分頁重複標題**：`html[data-tc6-shell]` 下隱藏頁內 `h1`（原本只在桌面），
   並於 `@media (max-width:820px)` 把 `.sync-row` 釘回整列（`grid-column:1/-1; width:100%`），
   避免 `.page-head` 是 grid 時同步列被擠成 0 寬。實測 390×844：可見 `h1` 0 個、同步列 350px、無水平溢出。
3. **壓力情境補測**（新增 `tools/phase44_stress.py`，fixture 以 `/__fixture/stress?page=&mode=full|empty` 切換）：
   滿課表 18 門（含 60 字長課名）、24 筆作業（含長標題與過期／已繳混合）、10 則公告（首則 12 段長內文）、
   30 筆學分紀錄（GPA／四類學分／通識領域），以及各頁空資料。結果 **82/82 通過**
   （4 頁 × 滿／空 × 桌機／手機：無 pageerror、無水平溢出與超出視窗的元素、滿資料確實渲染、空資料不報錯不殘留卡片、
   無 <10px 文字；學分空資料另驗無 `undefined`／`NaN`）。

## 3. 測試結果

| 測試 | 課表 | 作業 | 學分 | 公告 |
|---|---|---|---|---|
| `verify_shell_page`（改前 → 改後） | 46/46 → **46/46** | 43/43 → **43/43** | 43/43 → **43/43** | 43/43 → **43/43** |
| `visual_parity`（改前 → 改後） | 36/36 → **36/36** | 36/36 → **36/36** | 36/36 → **36/36** | 36/36 → **36/36** |
| `tools/phase44_audit.py`（新增） | — | — | — | **110/110** |
| `tools/phase44_stress.py`（新增，滿／空資料） | 20/20 | 20/20 | 20/20 | 22/22（**合計 82/82**） |

`phase44_audit.py` 內容：四頁 × 桌機／手機 × 深／淺（32 組合）——
無 pageerror、無水平溢出、主要內容已渲染、無小於 10px 的文字（圖表 SVG 除外）、
桌機外殼頁名不重複、深／淺底色確實不同；另有樣式現況檢查（對齊層存在、本輪新增 `!important`＝0、深淺雙掛載、課表節次欄與重複標題修正）。

## 4. 殘留問題

1. ~~課表深色沿用舊值~~ → **已於收尾統一為 DS-1.2**（就地換值，未新增 `!important`）。
2. **課表 `timetable.css` 內仍有 360 條 `!important`**（舊 migration 遺留）。本輪只做「不被 `!important` 佔住的屬性」與變數對映，沒有刪改既有規則。
3. **fixture 資料量**：課表 5 門課、作業 3 筆、公告 1 則、學分為空學期快照，長列表與極端值未涵蓋。
4. ~~手機 `credits` 無法去重複標題~~ → **已處理**（隱藏 `h1` 並把 `.sync-row` 釘回整列）。
5. **壓力資料來自 fixture**：長課名／大量資料是為驗證版面而造，非真實使用者資料。

## 5. 交付物

```
deliverables/phase4.4/
├── docs/    HANDOVER.md、DESIGN_SYSTEM.md、PHASE4.4-ACCEPTANCE.md
├── diffs/   四頁 CSS diff、timetable.js diff、fixture diff、新工具 diff
├── shots/   16 張 before ＋ 16 張 after（4 頁 × 桌機/手機 × 深/淺）
├── tests/   四頁 verify_shell_page 與 visual_parity 原始輸出、phase44-audit.log
├── preview/ phase4.4-preview.html（互動前後比較，自帶圖檔）
├── source/  四頁 CSS、timetable.js、fixture、兩支稽核／預覽工具
├── MANIFEST.txt、SHA256SUMS
└── ZIP 外的 ZIP-SHA256.txt
```

最終打包（`tools/package_phase44.py`，打包後重新計算並獨立驗證）：

| 項目 | 值 |
|---|---|
| ZIP | `tronclass-v6-phase4.4-deliverables.zip` |
| 檔案數 | **62**（ZIP 內非目錄項）＋ 6 目錄項 = **68 條目** |
| 大小 | **7.14 MB** |
| 內容 SHA-256 | `SHA256SUMS` 60 筆，解壓後 `sha256sum -c` 全部 OK |
| ZIP 自身 SHA-256 | 見包外 `ZIP-SHA256.txt` |

## 6. 狀態

**Phase 4.4 完成，等待確認，不進入 Phase 4.5。**
