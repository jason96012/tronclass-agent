# Phase 3.1 進度（逐頁遷移）

## 1. 作業截止倒數 `/admin/homework` — 完成，驗證通過

| 項目 | 結果 |
| --- | --- |
| `homework.html` | 133,721 B → 6,102 B（薄殼，直開仍可用） |
| `workspace/pages/homework.css` | 658 行（範圍化到 `[data-tc6-page="homework"]`） |
| `workspace/pages/homework.js` | 2,176 行 factory（`createPage`／`register`／`standaloneBoot`） |
| `workspace.rs` | `PAGE_SCRIPTS`／`PAGE_STYLES` 加入 homework |
| `routes.json` | `homework` → `shell:true`、`factory:"homework.js"`、`styles:[…homework.css]` |
| 新增驗證 | `tools/verify_shell_page.py --page homework` → **34/34**（桌機＋手機各 17） |
| 回歸 | `integration_acceptance.py` **187/187**、`v6_navigation_selftest.mjs` **50/50**、`preview_acceptance.py` **16/16** |
| 截圖 | `~/phase3.1-shots/homework-desktop-shell.png`、`-desktop-standalone.png`、`-mobile-shell.png` |

### 這一頁踩到、已修掉的三個真缺陷

1. **內容區抓錯**：`.hw-overview` 只包住狀態列／帳號／繳交概況三塊，篩選列、清單、
   `#homeworkContainer` 是它的兄弟節點。改成「`.hw-overview` 到 `</main>` 全部」，
   `content_root_new` 的結束錨點改為含尾端標記。
2. **`#brandSub` 在頁面 header**：header 不匯入 shell，掛載時腳本只會寫到宿主同名節點。
   搬進內容區狀態列（`PAGE_HTML_POST`），兩種模式都由本頁擁有。
3. **頁面的 `<main>` 被宿主全域規則命中**：`dashboard-late-fixes.css` 有
   `body.logged-in:has(#deskTitle) main{padding:…calc(var(--rail) + 28px)!important;
   max-width:1680px!important}`，掛載後卡片區整塊右移、只剩一欄。內容區內的 `<main>`
   一律降級成 `<div>`（`SHELL_INNER_MAIN_V1`），CSS 的 `main{padding-bottom…}`
   改掛 `#homeworkContainer`。

### 生命週期

`clearLifecycle()` 會清 1 秒倒數 ticker 與 5 分鐘自動刷新；`visibilitychange`
改用 `signal ? { signal } : undefined` 綁定，離頁自動解除（`tools/verify_shell_page.py`
的 E8 以 `setInterval` 計數驗證：離開後回到 baseline）。

### 順帶發現的既有缺陷（Phase 2.3 pilot，未修改）

`detection_schedule.html` 的兩個輸入框 id 是 `before` / `after`，會撞上
DOMPurify `SANITIZE_DOM`（DOM clobbering 保護）→ shell 以
`DOMParser.parseFromString` 解析時，這兩個 id 被消毒器移除。結果：

* 掛載後 `#before`／`#after` 不存在，表單讀到 `NaN`；
* `dirty()` 的 `NaN !== NaN` 永遠為真 → **每次離開點名偵測排程都跳「尚未儲存變更」**。

實測（同一頁面內）：`before`／`after`／`title`／`body` 這類與 DOM 內建屬性同名的 id
會被剝除，`zz`／`hwState`／`lastUpdated` 等不受影響。修法很小（改 id 名稱＋同步 JS），
但屬於已鎖定的 2.3 範圍，**待確認後再動**；本輪驗證腳本遇到該頁時是以「按下確定」繞過。

## 2. 學分狀態 `/admin/credits` — 完成，驗證通過

| 項目 | 結果 |
| --- | --- |
| `credits.html` | 22,759 B → 4,822 B |
| `workspace/pages/credits.css` | 241 行（3 個 `<style>` 抽出、範圍化） |
| `workspace/pages/credits.js` | 907 行（來源是外部的 `static/js/credits.js`，不是 inline） |
| `routes.json`／`workspace.rs` | credits → `shell:true`、`factory:"credits.js"`、styles 白名單 |
| 驗證 | `verify_shell_page.py --page credits` → **34/34** |
| 回歸 | 187/187、50/50、16/16 全綠 |
| 截圖 | `~/phase3.1-shots/credits-desktop-shell.png`／`-desktop-standalone.png`／`-mobile-shell.png` |

### 這一頁多做的三件事

1. **外部腳本來源**：`tools/migrate_shell_page.py` 新增 `js_file` 設定，直接吃
   `static/js/credits.js`；同時移除 `credits.html` 內舊的
   `<script src="/admin/static/credits.js">`（留著會直開時初始化兩次）。
2. **IIFE 前面有註解**：`credits.js` 以註解區塊開頭，原本「剝掉最外層 IIFE」的
   正則比對不到，改成先取出前置註解再剝。
3. **`<main>` 降級 + 變數不外漏**：`SHELL_INNER_MAIN_V1`（`main` → `div.credit-main`，
   CSS 的 `main` 型別選擇器一併改名）＋ `ROOT_NO_PAINT_V1`：頁面寫在 `body` 上的
   底色／文字色不再塗到 outlet 上（原本掛載後會出現一塊白色方塊），變數與字型保留。

### 生命週期

`matchMedia('(max-width:820px)')` 的 `#earnedNote` 搬移監聽改綁 `ctx.signal`；
`dirty()` 回 `false`（本頁沒有待送出表單，切換帳號立即重讀）。

## 3. 學校公告 `/admin/bulletins` — 未開始（下一步）

## 工具改進（本輪累積）

`tools/migrate_shell_page.py`：`content_root_new` 支援含尾端錨點、`js_file`、
`main_class`＋CSS `main` 選擇器改名、`ROOT_NO_PAINT_V1`、
`PAGE_HTML_POST`／`PAGE_CSS_POST`／`PAGE_JS_POST` 逐頁後處理掛鉤
（遷移可重跑，不再需要手改產物）。

`tools/verify_shell_page.py`：14 項／17 檢查 × 桌機＋手機，逐頁分支（E6／E7 功能面），
含計時器歸零、CSS 啟停、id 完整性、抓取失敗重試、手機底部導覽與「更多」面板入口。
