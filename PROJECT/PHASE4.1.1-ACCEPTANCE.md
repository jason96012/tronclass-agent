# PHASE 4.1.1 — 教材雲端硬碟最終收尾（`/admin/files`）

> 基準：Phase 4.1（已驗收）＋ V6 Design System DS-1.2；視覺正本＝管理總覽（Golden Reference）。
> 本輪**不重新設計版面**，只收尾六項：standalone 破版、矩形底色、重複返回、檔案圖示、手機檢視切換、重複 CSS。
> 未執行：`cargo check`／`cargo test`／`rustc`／Docker build／正式部署。
> 日期：2026-12-27（Asia/Taipei）

---

## 1. 修改摘要（每項都先做對照實驗才動手）

### ① standalone（直接開 `/admin/files`）破版

**真因**：舊版面用 `var(--rail)`／`var(--gutter)`／`var(--violet)` 排版，但這組變數只定義在
`body[data-section=files] [data-tc6-page="files"]`；standalone 的 body 沒有 `data-section`，
三組變數全部無效 → 側欄寬度、內容位移、主鈕底色同時失效（側欄 `position:fixed` 直接壓在內容上）。

**修法**：在 `body[data-tc6-page="files"]` 補回同一組尺度變數；`.main` 改為
`grid-template-columns: var(--rail) minmax(0,1fr)` 並顯式指定
`tc6-content-actions / sidebar / files-main` 的格線位置；舊的 `width:calc(100% - var(--rail))!important`
與 `margin-left` 改成 `auto／0`（同一條規則改寫，`!important` 數量不變）。

**結果**：1440px 下側欄 282px、內容 1158px、無重疊；390px 下單欄、側欄隱藏、無水平溢出。

### ② 內容區突兀的矩形底色

**真因**：頁面自帶的漸層寫在 `[data-tc6-page="files"]::before`（`position:fixed; inset:0`）。
外殼建立了 fixed 容器，這層 `::before` 變成「outlet 大小」的靜態方塊 → 出現 x=260／y=140 的硬邊矩形。

**修法**：外殼模式下 `::before{content:none}`，底色交給外殼的全站極淡光暈（與 Golden Reference 同層）。
粒子層 `#filesBgParticlesV1` 保留，透明度降到 0.5。

**驗證**：取樣 (100,400)(250,400)(265,400)(700,150)(1300,800) 全部 `rgb(240,240,243)`，邊界不再有色差。

### ③ 重複的返回操作

| 模式 | 之前可見 | 之後可見 |
|---|---|---|
| 外殼 桌機 | `回總覽`（同時殘留 `返回控制台` ×2 在 DOM） | `回總覽` ×1 |
| 外殼 手機 | `上一層` | `上一層` ×1（底部導覽的「總覽」屬外殼，不重複） |
| standalone 桌機 | `回總覽` + 側欄 `返回控制台` | `回總覽` ×1 |
| standalone 手機 | `上一層` + 內容區 `返回控制台` | `上一層` ×1 |

作法：`#sidebarDashboardLink`／`#contentHeadBackDashboard`／`.mobilebar #mDriveHome` 在本頁一律不顯示；
「上一層」只在資料夾內屬於階層導覽，予以保留。

### ④ 檔案類型圖示辨識度

原本只有「型別文字」放在灰底方塊裡，PDF／DOCX／TXT 幾乎無法分辨。改為 **分型 SVG 圖示＋型別色＋型別字**：

| 型別 | 顏色 | 圖示 |
|---|---|---|
| PDF | `#c0322a` | 頁面＋粗體 P |
| DOC/DOCX | `#1f5fbf` | 頁面＋文字行＋方塊 |
| XLS/XLSX/CSV | `#0f7a4a` | 頁面＋表格格線 |
| PPT/PPTX | `#b4530f` | 頁面＋投影片框 |
| TXT/MD/RTF/LOG | `#4b5563` | 頁面＋兩行 |
| PNG/JPG/WEBP/SVG… | `#6d3fc4` | 頁面＋山景 |
| ZIP/RAR/7Z/TAR/GZ | `#9a6708` | 頁面＋拉鍊 |
| MP3/WAV/M4A/OGG | `#b02a67` | 頁面＋音符 |
| MP4/MOV/MKV/AVI | `#12697a` | 頁面＋播放鍵 |

磚尺寸 44×54（手機 34×42），圖示 22px、型別字 8px；`data-type` 以 `^=` 前綴比對，
所以 `e.slice(0,4)` 產生的 `docx／pptx／xlsx／jpeg` 都能命中。SVG 以 data URI 內嵌，離線可用、無外部請求。

### ⑤ 手機格狀／清單切換

三個成因（都有實測）：

1. `theme.css` 手機媒體查詢把 `.view-toggle` 放進 `display:none!important` 清單 → 切換鈕根本看不到。
2. 同檔把 `.list-table,.list-table.visible` 一律 `display:table!important` → 清單永遠顯示，和卡片同時出現。
3. `files.js` 第 1168 行 `const isGrid = view === 'grid' || matchMedia('(max-width:820px)').matches;`
   → 手機被強制成格狀，點「清單」不會有任何變化。

修法（各 1 處，最小改動）：
- `theme.css`：`.view-toggle` 從隱藏清單移除；`.file-grid{display:none!important}` 移除；
  清單只留 `.list-table.visible` 強制顯示。**`!important` 總數 745 → 744（未新增）**。
- `files.css`：手機 `.file-grid` 不再用強制宣告壓過 JS 的 inline display（`.folder-grid` 維持原樣）。
- `files.js`：`const isGrid = view === 'grid';`（尊重使用者選擇，預設仍為格狀，與原驗收一致）。

**驗證**：390px 下點「清單」→ `#listTable.visible=true / #fileGrid display:none`；點「格狀」→ 反向；
`scrollWidth 290 ≤ 292`、`documentElement.scrollWidth 390`（無水平溢出）。

### ⑥ 重複 CSS 清理

- 刪掉 §4 與 §14 重複的 `.file-thumb-ph` 尺寸宣告（40×48／30×36 兩份），統一由 §14／§18 管理。
- 上一輪在手機隱藏 `.list-table` 的自訂規則（與新功能衝突）移除。
- 移除試作後失效的 `.list-table .drive-menu` 樣式共 2 條。
- `files.css` 的 `!important` 數量 **673 → 673（未新增）**；本輪所有新規則都是
  `[data-tc6-outlet][data-tc6-page="files"]` 或 `body[data-tc6-page="files"]` 起頭。

---

## 2. 測試結果

| 套件 | 結果 |
|---|---|
| `verify_shell_page.py --page files` | **57／57 通過**（含手機 `#fileGrid .drive-menu`→`#driveSheet`→`預覽` 流程） |
| `visual_parity.py --page files` | **40／40 通過**（桌機／手機 × 淺／深；零 pageerror、無水平溢出） |
| `v6_navigation_selftest.mjs` | **50／50 通過** |
| 互動預覽自測 | 搜尋 ✔、排序 ✔、格狀↔清單 ✔、⋯ 選單 ✔、深淺色 ✔、零 pageerror |
| standalone（1440／390） | 零 pageerror、側欄不壓字、主鈕可見、無水平溢出 |

全站 1348 未重跑（依指示只跑本頁與必要回歸）。

---

## 3. 殘留／已知問題

1. **手機清單檢視的操作欄**只保留下載／預覽（其餘分享／改名／移動／刪除在格狀卡片的「⋯」選單），
   這是刻意的取捨：390px 放 7 顆按鈕會溢位。若要在清單列也能直接改名／刪除，需再加一列展開設計。
2. **standalone 仍是舊版視覺**（未套用外殼的 DS 圖層），本輪只修「破版」與重複文字，
   不把它改成與外殼一致；若要比照外殼，屬於另一輪範圍（需重新 scope 整層選擇器）。
3. 手機沒有頁內搜尋框（外殼頂欄有搜尋入口），沿用 Phase 4.1 的決定。
4. 資料夾列的排序控制仍只在「檔案」列右側（JS 會搬移工具列節點）。
5. Rust／Docker／部署一律未執行。

---

## 4. 交付物

| 路徑 | 內容 |
|---|---|
| `deliverables/phase4.1.1/shots/after-files-{desktop,mobile}-{light,dark}.png` | 修改後四組合（預設檢視） |
| `deliverables/phase4.1.1/shots/after-files-*-list.png` | 清單檢視（四組合） |
| `deliverables/phase4.1.1/shots/compare-{desktop,mobile}-{light,dark}.png` | 4.1 → 4.1.1 並排比較 |
| `deliverables/phase4.1.1/shots/compare-standalone-{desktop,mobile}.png` | standalone 前後 |
| `deliverables/phase4.1.1/shots/golden-overview-desktop.png` | Golden Reference（管理總覽）對照 |
| `deliverables/phase4.1.1/preview/files-preview.html` | 可操作單檔預覽（搜尋／排序／格狀↔清單／⋯／深淺色） |
| `deliverables/phase4.1.1/diffs/{files.css,theme.css,files.js}.diff` | 本輪完整差異 |
| `deliverables/phase4.1.1/visual-report-files.json` | 視覺完整性 40 項逐條 |

重新產生預覽：
`P41_PREVIEW_OUT=… PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/files_preview_v41.py`

### Phase 4.1.1 交付包（已鎖定，2026-12-27）

| 項目 | 最終值 |
|---|---|
| ZIP | `tronclass-v6-phase4.1.1-deliverables.zip` |
| 大小 | 4.3 MB（5,326,378 bytes） |
| 檔案數 | **43 個檔案**（含 `SHA256SUMS` 本身）＋ 8 個目錄項 = ZIP 條目 51 |
| `SHA256SUMS` | 內含 42 筆（不含自身） |
| SHA-256 | `645c45ec50c954febba373b70691dd9ec0eb0d750b9fcfab370da2e31221409a` |
| 驗證 | `unzip -tq` 無錯誤、`sha256sum -c` 42/42 OK |

> 先前回覆曾誤植為「42 個檔案」，正確為 **43 個檔案／51 個 ZIP 條目**；以本表為準。
