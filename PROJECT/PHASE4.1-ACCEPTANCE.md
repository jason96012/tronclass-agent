# PHASE 4.1 — 教材雲端硬碟（`/admin/files`）視覺優化

> 基準：Phase 3.5（鎖定）＋ **V6 Design System DS-1.2**（本輪已補回 `DESIGN_SYSTEM.md`）
> 視覺正本：管理總覽（Golden Reference）。**本輪只改本頁，未動其他頁面／Router／App Shell／API／CSP／後端。**
> 未執行：`cargo check`／`cargo test`／`rustc`／Docker build／正式部署。
> 日期：2026-12-27（Asia/Taipei）

---

## 1. 修改摘要

只改一支檔案：`src/adapters/admin_web/static/workspace/pages/files.css`（＋1,064 行 diff）。

| 區域 | 之前 | 之後 |
|---|---|---|
| 版面骨架 | 側欄 `position:fixed` 蓋在內容上、工具列散落、內容欄位被推歪 | 236px 側欄卡片＋26px gutter 的 grid（`side / actions / content`），側欄 sticky 可捲 |
| 工具列 | 搜尋框橫跨整列、按鈕浮在側欄上、排序／檢視藏在 `display:none` 的節點裡 | 單列：搜尋（含 Ctrl K 提示）＋回總覽／重新整理；第二列：筆數＋ⓘ＋排序＋格狀／清單分段控制 |
| 資料夾／檔案卡 | 舊 `--surface/--violet` 變數在 shell 內解析不到 → 主鈕透明、卡片像未上色 | 統一 token（`--f-*` 讀 DS `--tc6-*`）、1px 邊框＋14px 圓角、hover 陰影、檔案類型磚統一（46×56, 10px 字）|
| 字級／間距 | 標題 30px、混用 12～16px | 標題 24/650、區塊標題 13/650、卡片名稱 13.5/600、輔助 11.5–13px；間距 4/8/12/16/20 |
| 極簡文字（DS §13） | 「內建 WebDAV 未啟用…」常駐說明、`1 個資料夾` 與 `資料夾 1 個` 重複、縮圖類型字與 chip 重複、根目錄麵包屑與 H1 重複 | WebDAV 說明收進 ⓘ（`display:none` 只在 `.show-info` 時出現）、移除重複筆數與 chip、根目錄單層麵包屑隱藏、修改時間收進 tooltip |
| 手機 | 檔案列縮圖／名稱／⋯ 錯位、頁面自己的底部列與 shell 導覽重疊 | 明確 3 欄列（thumb / name / menu）、隱藏頁面 `#mobilebar`、工具列換行、標題與筆數分列 |
| 深色 | 卡片底色與文字對比不足 | `html[data-theme="dark"]` 專屬 token（卡片 `#1b1e28`、主色 `#c3baff` 配深色字）|
| 動態 | — | 卡片 180ms hover 過場；沿用 shell 既有極淡 ambient 光暈；`prefers-reduced-motion` 與 `html[data-workspace-ambient="off"]` 下關閉過場 |

### 做法上的三個原則

1. **沒有新增任何 `!important`**（本頁原有 422 條 `!important`，本輪未增加）。
2. 新樣式一律以 `[data-tc6-outlet][data-tc6-page="files"]` 起頭（0,2,x）：只在 shell 掛載時生效。
3. 舊規則只要會擋住新版面，**改寫該條規則本身**而不是疊 `!important` 對撞，共 8 條（見 `diffs/files.css.diff`）：
   * 桌機固定側欄／內容欄寬度 → 收斂成 `body[data-tc6-page="files"]`（standalone 專用）
   * `.content > .toolbar` 從 `display:none !important` 名單移除；`display:contents !important` → `display:flex`
   * 固定 3／4 欄與舊紫色主鈕 → 收斂成 standalone 專用
   * 手機卡片模板 `icon/name/menu` → `thumb/name/menu`；`.file-head` 在手機 `display:flex !important` → `display:contents`

**未動**：`files.js`（3,770 行，含全部生命週期／dirty／預覽／上傳／分享邏輯）、`files.html` 的 DOM 結構與 id、
外殼 `workspace.css`／`navigation.js`、其他 19 頁。

---

## 2. 測試結果（本頁優先）

| 套件 | 結果 |
|---|---|
| `verify_shell_page.py --page files` | **57／57 通過**（行為、生命週期、dirty、預覽、上傳、分享、無 pageerror） |
| `visual_parity.py --page files` | **40／40 通過**（桌機 1440×900／手機 390×844 × 淺色／深色；零 pageerror、水平溢出 0、根節點內距未被宿主汙染、內容寬度、CSS 命中率 ≥25%、root 變數全解析、必要元件可見、隱藏控制項未露出） |
| `v6_navigation_selftest.mjs`（靜態契約，全站共用） | **50／50 通過** |
| 互動預覽自測（Playwright 開 `file://`） | 搜尋過濾 ✔、排序 ✔、格狀↔清單 ✔、⋯ 選單 ✔、深色切換 ✔、**零 pageerror** |

未重跑全站 1348（依指示只跑本頁相關）；其他頁面 CSS 未變動。

---

## 3. 未解決／已知問題

1. **standalone 舊版（直接開 `/admin/files`）仍維持原本的破版**：側欄與內容重疊、主鈕文字透明。
   這在 Phase 3.5 已記錄為既有問題（非本輪造成）；本輪把會衝突的舊規則收斂成 standalone 專用，
   因此它的外觀與本輪修改前一致，沒有再惡化。產品路徑是 shell（`/admin`→教材）。
2. **手機的「檔案／資料夾」區塊標題**沿用舊版隱藏（`section-title{display:none!important}`，在舊行動版規則內）。
   目前以標題列＋筆數代替；若要恢復小標題，需再改一條舊 `!important` 規則（留待確認）。
3. **排序控制只在「檔案」列右側**（JS 會把工具列節點搬位置）；資料夾列右側目前留白。
4. 列表檢視（清單）在手機由舊規則強制隱藏，仍以卡片列呈現。
5. Rust／Docker／部署一律未執行。

---

## 4. 交付物

| 檔案 | 內容 |
|---|---|
| `deliverables/phase4.1/shots/before-files-{desktop,mobile}-{light,dark}.png` | 修改前截圖（4） |
| `deliverables/phase4.1/shots/after-files-{desktop,mobile}-{light,dark}.png` | 修改後截圖（4） |
| `deliverables/phase4.1/shots/compare-files-{desktop,mobile}-{light,dark}.png` | 前後並排比較（4） |
| `deliverables/phase4.1/shots/standalone-files-{d,m}.png` | 舊版 standalone 現況（對照用） |
| `deliverables/phase4.1/preview/files-preview.html` | **可操作 HTML 預覽**（單檔、離線）：搜尋／排序／格狀↔清單／⋯ 選單／深淺色 |
| `deliverables/phase4.1/diffs/files.css.diff` | 完整 CSS 差異（含 8 條舊規則改寫） |
| `deliverables/phase4.1/visual-report-files.json` | 視覺完整性 40 項逐條結果 |
| `DESIGN_SYSTEM.md`（工作區根目錄＋`tronclass_panel/`） | 本輪補回的定稿設計系統 DS-1.2 |

重新產生預覽：`PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/files_preview_v41.py`
