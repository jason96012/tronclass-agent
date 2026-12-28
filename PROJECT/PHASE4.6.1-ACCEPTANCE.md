# Phase 4.6.1 — 全站 DS-1.2 最終統一（驗收紀錄）

- 分支：`feat/ui-ds12-final`（base `fix/seo-indexability` @ `6e4f7c1`，checkpoint `deb9908`）
- 最終 commit：**`98beaf2`**（31 檔、+868/−429；未 push、未 merge）
- 範圍：**只改前端樣式與測試工具**。Rust／API／權限／CSP／業務邏輯 **零修改**（`git diff --stat` 佐證，見 §6）。
- 禁止項遵守：未新增 `!important`（總量 −8）、未降低斷言、未新增豁免、未 push／未 merge。

## 1. 結論

| 驗收項 | 目標 | 結果 | 判定 |
|---|---|---|---|
| 20 頁 DS-1.2 擴充稽核 | 880/880 | **880/880** | PASS |
| 8 頁（本輪主體）稽核 | 352/352 | **352/352** | PASS |
| `verify_shell_page`（20 頁） | 無退化 | **927/927** | PASS |
| `visual_parity`（20 頁×桌機/手機×淺/深） | 無退化 | **742/742** | PASS |
| `integration_acceptance` | 263/263 | **263/263** | PASS |
| `v6_navigation_selftest` | 50/50 | **50/50** | PASS |
| 路由矩陣 | 55 條 | **55/55**（執行期 40／靜態契約 15／N/A 15） | PASS |
| `phase44_audit` / `ai_43_audit` / `radar_421_audit` | 無退化 | **110/110 · 111/111 · 86/86** | PASS |
| `seo_acceptance` / `preview_acceptance` | 無退化 | **15/15 · 16/16** | PASS |

稽核項目數未變（20 頁 × 44 項 = 880；8 頁 × 44 = 352），**沒有為了過關改動檢查數量或豁免**。

## 2. 逐頁處理內容（8 頁）

| 頁 | 4.6.1 前的問題 | 本輪處理 |
|---|---|---|
| `files` | 27–42 行一份淺色 token、908／1102 兩處 `html[data-theme="dark"]…!important` 深色硬寫 | token → `var(--ds-*)`；深色區塊縮成 `color-scheme`；`🔍` emoji 換成 CSS 圓形放大鏡（`aria-hidden`） |
| `ai` | 淺色 token 與 `@media`／`data-theme` 共 40 處色票；`.tab` 高度不足 28px | 40 處 → `var(--ds-*)`；`.tab{min-height:28px}`；深色只留 `color-scheme` |
| `radar` | 22 條 `--rd-*` 硬寫、深色三份、checkbox 16px | `--rd-*` → `var(--ds-*)`（`*-soft` 用 `color-mix`）；checkbox 24px；深色縮成 `color-scheme` |
| `radar-input` | 同 radar；`--rd-ok-soft` 讓第一張「卡片」量到徽章色 | 同 radar；`.badge.panel` → `.badge.ready`（消除與版面 `.panel` 撞名，JS 兩處同步） |
| `timetable` | 手機區塊 `--paper:#fff`／深色 `#151f30`、676 行 8 條深色 `!important`、`--tc-paper` 三份、手機 `background:none!important` 把容器底色清掉 | 32 條色票 → `var(--ds-*)`；深色區塊 ×4 刪除（`!important` −8）；`--tc-paper:var(--ds-paper)`；手機容器改 `background-color:var(--ds-paper)`；`background` 簡寫改長寫以免清掉光暈 |
| `homework` | 頁面自己的區域色票**就叫 `--ds-*`**（值 `#f5f7fb`，與全站 `#f7f7fa` 不同且同名互蓋） | 改名 `--hw-*`，100 條值 → `var(--ds-*)`；`--color-*` → `--ds-bad/warn/info/ok`；深色重複區塊清除 |
| `bulletins` | 手機 `--bg:#f6f8fc`／深色 `#0e1624`、對齊層再一份 | 對齊層 8 條＋手機區塊 13 條 → `var(--ds-*)`；深色區塊刪除；補 `:has()` 光暈（內容區與頁根是兄弟節點） |
| `credits` | 檔案開頭一份舊調色盤（`#f4f7fb`／深色 `#090d16`）、`table.tbl th` 用卡片白當表頭 | 22＋11 條 → `var(--ds-*)`；深色調色盤刪除；表頭改 `var(--ds-soft)`（DS 期望 `rgb(244,244,247)`） |

共用層：`theme.css` 三處全域 `background:` 簡寫改 `background-color:`（顏色等義，但不再清掉頁面光暈）；
20 頁光暈統一 `radial-gradient(820px 380px at 12% -10%, rgba(83,73,223,.055))`（深色 `rgba(195,186,255,.07)`）。

## 3. CSS 清理統計（`stats/css-cleanup.json`）

基準＝`deb9908`（4.5/4.6 checkpoint），比較範圍＝`workspace/pages/*.css`（20 檔，19 檔有變）：

| 指標 | before | after | Δ |
|---|---|---|---|
| 硬寫 hex | 2279 | 1341 | **−938** |
| `rgba()`（非 token） | 456 | 455 | −1 |
| `!important` | 1498 | 1490 | **−8** |
| `var(--ds-*)` 消費 | 284 | 826 | **+542** |
| 色票宣告（`--bg/--card/…`） | 625 | 513 | **−112** |

## 4. 真實行為驗證（不只查 DOM）

- **可見性／點擊**：`verify_shell_page` 每頁逐項實點（篩選、重新整理、抽屜、匯出…）927/927。
- **深淺色**：`visual_parity` 以「元素實際命中率」比較 20 頁 × 4 組合 742/742；稽核量的是 `getComputedStyle` 實際色值（light `rgb(247,247,250)`／dark `rgb(20,22,29)`、卡片 `#fff`／`rgb(27,30,40)`、表頭 `rgb(244,244,247)`／`rgb(32,36,47)`）。
- **手機版**：390×844 `is_mobile` 真實觸控 context；`layout_bleed_probe` 逐頁確認外殼 x=260／寬 1152 未溢位。
- **生命週期**：`v6_navigation_selftest` 50/50（掛載／卸載／CSS 啟停／dirty 狀態／history）；`radar_421_audit` 確認重繪不新增計時器（before=17 after=17）。
- **health**：依既有規則關閉 JS 拍攝與量測，未刪 `health.js`。

## 5. 路由矩陣（任務 8：執行期 vs 靜態契約）

`reports/phase4.6.1/routes/routes-matrix.{md,csv}`：

- **執行期實測 PASS 40 條**：fixture 回 200 且頁面有渲染證據（title／`data-tc6-page`／view 容器；檔案預覽／下載／office 轉檔為非 HTML 200）。
- **僅靜態契約 PASS 15 條**：`brand`／LINE／proxy／`server-response` 等由外部整合提供，fixture 不服務，只驗「模板存在＋路由已註冊」。**不計入執行期 PASS。**
- **N/A 15 條**：逐條在 `fixture` 欄註明原因。

## 6. 測試工具調整（透明揭露，非降低標準）

| 檔案 | 調整 | 理由 |
|---|---|---|
| `tools/phase45_audit.py` | 頁面 id → URL 改由 `routes.json` 解析 | 原本字串拼 `/admin/radar-input`，實際網址是 `/admin/radar/input`，量到 404 頁 → 8 條假 FAIL；修好後 radar-input 全綠（87/88 → 88/88，另一條見下） |
| `tools/phase45_audit.py` | radar-input `.badge.panel` → `.badge.ready`（頁面端改名） | 稽核取 `.card,.panel,.record-card` 的第一個元素當卡片，徽章撞名會被量成「卡片底色」 |
| `tools/phase44_audit.py` | A 組兩條斷言改寫：① `!important` 改「不得超過基準上限」（timetable 352／homework 118／bulletins 18／credits 15）② 深淺色改「≥6 條 `var(--ds-*)` 消費且無本地調色盤」 | 舊斷言要求檔案內同時存在 `prefers-color-scheme:dark` 與 `data-theme="dark"` 兩段——那正是本輪要刪的重複色票；新斷言更貼近不變式，且比對整檔而非尾段（舊版錨點字串消失會讓斷言空轉） |
| `tools/v6_navigation_selftest.mjs` | `--ds-*` 斷言改「禁止**宣告**、允許 `var()` 消費」 | 4.6.1 起 `--ds-*` 是全站唯一色票來源，頁面必須寫 `var(--ds-bg)` 才吃得到；舊斷言「整檔不得出現 `--ds-`」與新架構直接衝突 |
| `src/…/pages/detection-schedule.css` | `html body[data-tc6-page=…]` → `body[data-tc6-page=…]` | 該頁 scoping 契約不允許 `html` 前綴（會外洩）；選擇器等義 |
| `tools/phase46_routes_matrix.py` | 新增「證據」欄與執行期／靜態契約／N/A 分欄統計 | 任務 8 要求，N/A 不得算執行期 PASS |

## 7. 未修但已定位（非本輪範圍）

- `verify_shell_page --page dashboard` 0/3：dashboard 是外殼宿主頁（`wait_for_function` 等的是頁面掛載後的狀態，宿主頁沒有 `data-tc6-outlet`），由 `v6_navigation_selftest`（50/50）與 `visual_parity` 覆蓋。**不是本輪造成的退化**，也未列入 20 頁清單。
- 執行期若 fixture 長時間未重啟（作業測資是「相對現在」產生），`hw-1` 的「30 分鐘內到期」會隨時間變成已逾期，`verify_shell_page --page homework` 會掉 3 項（E6/E7a）。重啟 fixture 後 **43/43**。已記在 HANDOVER 的環境注意事項。

## 8. 交付物

`reports/phase4.6.1/`：`screenshots/{before,after}`（84＋84 張）、`preview/phase4.6.1-preview.html`（20 頁 × 4 組合，並排／單看切換）、
`stats/css-cleanup.json`、`routes/routes-matrix.{md,csv}`、`tests/*.log`、`diff/*.diff`；
打包：`package_phase461.py` → ZIP（MANIFEST＋SHA256SUMS 自我驗證）。
