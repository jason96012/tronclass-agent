# Phase 3.1 驗收報告（三頁遷移）

> **歷史文件**：本報告的數字（36/36 ×3、204/204、50/50、16/16＝378 條）是 Phase 3.1
> 交付當時的快照。Phase 3.2 之後三頁的驗證腳本多了共用檢查（E17／E18），
> 現為 40/40 ×3；Phase 3.2 結束時累積 667 條。現況與缺陷清單請看 `PHASE3.2-ACCEPTANCE.md`；
> 導覽清單的四分類版本在 `NAVIGATION_INVENTORY.md`。

## 最終驗收結果（學校公告完成後）

| 測試 | 指令 | 結果 |
|---|---|---|
| 頁面驗證（三頁） | `python3 tools/verify_shell_page.py --page homework\|credits\|bulletins` | **36/36 ×3 通過** |
| 整合回歸 | `python3 tools/integration_acceptance.py` | **204/204 通過**（含 T15 五情境 17 條） |
| 靜態回歸 | `node tools/v6_navigation_selftest.mjs` | **50/50 通過** |
| 瀏覽器驗收 | `python3 tools/preview_acceptance.py` | **16/16 通過** |
| Rust 編譯／測試 | `cargo check` / `cargo test` | **未執行**（本輪禁止） |

### 本輪修的缺陷（非測試遷就）
1. **`document.getElementById` 改寫遺失**：`to_factory()` 少了一行，三頁重新產生後全部退回 document 範圍查詢（會誤抓宿主同名節點）。已補回並重生成三頁，`grep -c document.getElementById` 皆為 0。
2. **公告頁 header 控制項孤兒化**：`#count`／`#publishBtn`／`#refresh` 留在不會匯入的 `<header class="top">`，掛載後公告數量、發佈、重新整理全部失效。新增 `_bulletins_move_toolbar()`（BULLETIN_TOOLBAR_V1）把它們搬進內容區工具列。
3. **儲存成功訊息被自己蓋掉**：`save()` 先寫「設定已儲存並立即套用」再 `await load()`，而 `load()` 會把 `#message` 清空 → 使用者永遠看不到成功訊息（A7 因此抓不到）。改為 `await load()` 之後才寫（SAVE_MESSAGE_AFTER_RELOAD_V1）。
4. **T10 測試原本靠缺陷通過**：舊斷言假設「一進排程頁就有未儲存變更」，DS_SAFE_IDS_V1 修好後前提不成立。改為先真的修改表單再按上一頁（13/13）。
5. **預覽站台殘留舊 id**：`preview/admin/detection-schedule.html` 與其 js 仍是 `before`/`after`，A7/A3 因此逾時。已同步改名。

### 學校公告（第三頁）覆蓋
公告列表／未讀篩選／釘選排序／附件（`/attachment`）／已讀（`/read`）／翻譯與狀態（`/translate`、`/translate/status`）／AI 摘要（`/admin/api/ai/chat/status`、`/admin/api/ai/summarize`）／管理權限發佈（`is_admin`）皆保留；`:has(#blPanel)` 造成 `#mobileNavFinalV2` 隱藏的 CSS 已隨頁面樣板限定在掛載層內。直開與 shell 掛載兩種模式都通過 E1–E16。

# Phase 3.1 驗收報告（App Shell 逐頁遷移）

**狀態（歷史快照，勿當成現況）：Phase 3.1 交付當時為 2 / 3 頁完成；第 3 頁（學校公告 bulletins）
在同一天稍後完成，Phase 3.1 最終為 3/3。**

> **現況對照（Phase 3.3 結束時）**
> - 學校公告早在 Phase 3.1 收尾時就已遷移完成，`routes.json` 現為 `shell:true` ——
>   本文件下方「學校公告尚未遷移」「`shell:false`」等描述**只反映交付當下的中間狀態**。
> - Shell 掛載頁面已由 3 條成長到 **15 條**（3.1：homework／credits／bulletins；
>   3.2：settings／notifications／devices／rest-days／update-times／detection-schedule；
>   3.3：activity／shares／blacklist／suspensions／logs／health）。
> - 斷言總數由 378 條（3.1）→ 667 條（3.2）→ **951 條**（3.3）。
> - 目前狀態一律以 `PHASE3.3-ACCEPTANCE.md` 與 `NAVIGATION_INVENTORY.md` 為準。
> - 本文件保留原始數字（36/36 ×3、204/204、50/50、16/16＝378）作為歷史紀錄，**不更新**。
`cargo` / `rustc` 依約未執行，Rust 編譯與 `cargo test` 一律記為「未執行」。

## 1. 這一輪做了什麼

| # | 頁面 | 路由 | 狀態 |
| --- | --- | --- | --- |
| 1 | 作業截止倒數 | `/admin/homework` | ✅ 已遷移、驗證 34/34 |
| 2 | 學分狀態 | `/admin/credits` | ✅ 已遷移、驗證 34/34 |
| 3 | 學校公告 | `/admin/bulletins` | ⏳ 未開始（下一輪第一件事） |

共用部分未改動：Router（`navigation.js`）、Header／Sidebar／手機底部導覽、背景光暈、
管理總覽（`dashboard.html`）皆原封不動；CSP 未放寬。

## 2. 測試結果

| 測試 | 指令 | 結果 |
| --- | --- | --- |
| 整合測試（既有） | `python3 tools/integration_acceptance.py` | **187 / 187** |
| 靜態測試（既有） | `node tools/v6_navigation_selftest.mjs` | **50 / 50** |
| 瀏覽器回歸（既有） | `python3 tools/preview_acceptance.py` | **16 / 16** |
| 新：頁面遷移驗證 | `python3 tools/verify_shell_page.py --page homework` | **34 / 34** |
| 新：頁面遷移驗證 | `python3 tools/verify_shell_page.py --page credits` | **34 / 34** |
| Rust 編譯／測試 | `cargo check` / `cargo test` | **未執行（本輪禁用）** |

沒有刪除任何既有測試；新增測試全部是追加。

### 新驗證腳本涵蓋的項目（桌機 1440×900 與手機 390×844 各跑一次）

E1 進入不整頁重載（Header／Sidebar 節點身分不變）、E2 網址與 mounted 狀態、
E3 只有一份 Header／Sidebar 且頁面自帶 header 未出現、E4 頁面 CSS 掛載時啟用／離開後停用、
E5 只有一層垂直捲動、E6 功能面（倒數每秒跳／學分報告與課程表渲染）、
E7 功能面（篩選與重新整理／卡片展開收合與立即同步）、E8 離頁後計時器歸零、
E9 可重複進入且不重複插入、E10 上一頁／下一頁雙向、E11 直開仍可獨立使用、
E12 抓取失敗顯示錯誤且重試可恢復、E13 手機底部導覽可見且無水平溢出、
E13b 手機「更多」面板連結走 shell、E14 全程無 pageerror、
**E15 掛載後來源 id 全部存在**（消毒器若吃掉 id 就是行為壞掉）。

## 3. 遷移時修掉的真缺陷

1. **作業頁的內容區抓錯**：`.hw-overview` 只包住前三塊，篩選列／清單／卡片容器是它的兄弟節點。
2. **`#brandSub` 在頁面 header**：header 不會被匯入 shell，掛載時腳本會寫到宿主同名節點。
3. **頁面自帶 `<main>` 被宿主全域規則命中**：`dashboard-late-fixes.css` 的
   `body.logged-in:has(#deskTitle) main{…!important}` 讓卡片區右移、只剩一欄。
   內容區內的 `<main>` 一律降級成 `<div>`，CSS 的 `main` 型別選擇器同步改名。
4. **頁面寫在 `body` 的底色被塗到 outlet**（學分頁）：掛載後出現白色方塊。
   改成只保留變數與字型，畫面塗色交給頁面自己的孩子（`ROOT_NO_PAINT_V1`）。
5. **學分頁的舊整頁腳本**：`<script src="/admin/static/credits.js">` 留著會在直開時初始化兩次，已移除。

## 4. 已知問題／限制（誠實列出）

1. ~~**學校公告尚未遷移**，`routes.json` 中仍是 `shell:false`（本輪未動）。~~
   **【已解決，屬歷史紀錄】** 學校公告已在 Phase 3.1 收尾時遷移完成（`shell:true`），
   現行狀態見 `NAVIGATION_INVENTORY.md` 第 1 節。
2. **既有缺陷（Phase 2.3 pilot，未修改）**：`detection_schedule.html` 的輸入框 id
   是 `before` / `after`，會被 DOMPurify 的 DOM-clobbering 保護在 shell 掛載時移除，
   導致表單讀到 `NaN`、`dirty()` 永遠為真 → 離開「點名偵測排程」必跳「尚未儲存變更」。
   修法很小（改 id 名稱＋同步 JS），但屬已鎖定範圍，**待確認後再動**；
   驗證腳本遇到該頁時以「按下確定」繞過。
3. **手機底部導覽的「更多」面板**：fixture 內 `#mobileMore` 為 `display:none`
   （手機外觀由 dashboard 的 `#mobileNavFinalV2` 提供），因此面板入口是以
   DOM click 驗證「仍走 shell、不整頁重載」，沒有做真實點擊的視覺驗證。
4. **未驗證項目**：Rust 編譯與 `cargo test`（禁用）、真機（iOS／Android）、
   生產環境 bfcache、以及多分頁同時開同一頁的行為。
5. 遷移頁面仍會受宿主通用樣式（例如 `.card`）影響；本輪只修到「看得出來壞掉」的程度，
   沒有做視覺重設計（依 DS-1.2「不大幅改版」）。

## 5. 交付物

| 檔案 | 說明 |
| --- | --- |
| `PHASE3.1-ACCEPTANCE.md` | 本報告 |
| `PHASE3.1-PROGRESS.md` | 逐頁進度與踩坑細節 |
| `NAVIGATION_INVENTORY.md` | 全站路由清單（含 shell 與否、factory、樣式白名單、遷移頁入口與 API） |
| `HANDOVER.md` | 已追加 Phase 3.1 段落 |
| `phase3.1-changes.diff` | 產品檔 diff（相對 snapshot `8dd9bfc`）＋新增檔案清單 |
| `phase3.1-homework-html.diff`、`phase3.1-credits-html.diff` | 兩頁 HTML 遷移前後的精確差異 |
| `tronclass-v6-phase3.1-review.zip` | 本輪全部修改／新增的原始碼與文件 |
| `~/phase3.1-shots/*.png` | 每頁三張：桌機 shell、桌機直開、手機 shell |
