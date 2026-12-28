# Phase 4.6 — 全站 UI 一致性、CSS 收斂與最終視覺驗收

> 本文件只陳述**已實測**的結果。未完成、無法驗證或範圍外的項目全部列在 §5，不宣稱完成。

- 日期：2026-12-26
- 分支：`fix/seo-indexability`（Phase 4.6 的修改目前**尚未 commit**，見 §6）
- 基準：Phase 4.5 交付（`deliverables/phase4.5/`）
- 測試站：fixture `http://127.0.0.1:8790`（`tools/integration_server.py`，與正式 handler 同一套 HTML／CSS 來源）

---

## 1. 任務對應

| 使用者要求 | 本階段做的事 | 證據 |
|---|---|---|
| 1. 修復 Phase 4.5 全部 15 項未通過稽核，不得降低標準 | 15 項全部修掉，並**拿掉 `health` 的表面色豁免**（檢查從 520 項變 528 項） | §2、`tests/audit-before.log` → `tests/audit-acceptance-12pages.log` |
| 2. health 完整接入 DS-1.2、解衝突 | `health.css` 改吃 `--ds-*`、修 HTML 標籤不匹配、補狀態列、搬移主題光暈；刪掉 `theme.css` 兩條 health 專屬 hack | §3.2 |
| 3. `routes.json` 55 條路由覆蓋矩陣 | `tools/phase46_routes_matrix.py` → 55/55 PASS | `routes-matrix.md`／`.csv` |
| 4. 統一背景光暈、字體、間距、卡片、按鈕、表單、表格、狀態標籤、返回、確認視窗、深淺色 | 新增全域 `--ds-*` 色票層（`workspace.css`），12 頁頁面 CSS 全部改引用；表格表頭、卡片、狀態籤、按鈕統一 | §3.1、§4 |
| 5. 收斂重複 CSS／衝突；不新增 `!important`、不盲目提高特異性 | 12 頁 × 4 段重複色票 → 1 份 token；`!important` 364 → 312；**本階段沒有新增任何 `!important`** | §4、`stats/css-cleanup.json` |
| 6. 可見性、真實點擊、手機導覽、溢出、雙捲動、截斷、空狀態、錯誤狀態 | 12 頁 `verify_shell_page`（含手機導覽、真實點擊、E12 錯誤狀態、E13 溢出）全 PASS；`layout_bleed_probe` 無出血 | §2.3 |
| 7. fixture 認證標記與正式站契約一致；不以 DOM 存在判定正常 | 以 `visual_parity` 的**規則命中率**＋`phase45_audit` 的**實際計算色**判定，不以節點存在為準 | §2.2 |
| 8. 保留鎖定頁面視覺；共用 CSS 需全站回歸證據 | 4.1–4.3 鎖定頁面（files／ai／radar／radar-input／timetable／homework／bulletins／credits）**未改色**，差異逐條列出（§5.1）；共用 `theme.css`／`workspace.css`／`mobile-navigation.css` 的改動附 12 頁回歸 | §2、§5.1 |
| 9. 重跑 Shell／整合／視覺／靜態契約／各階段專項稽核 | 見 §2 全表 | `tests/` |

---

## 2. 測試結果（本次全部重跑）

| 測試 | 修正前 | 修正後 | 範圍 |
|---|---|---|---|
| `tools/phase45_audit.py`（DS-1.2 逐項） | **505/520**（15 FAIL） | **528/528** | 12 頁 × 桌機/手機 × 淺/深 × 11 項；`health` 已解除表面色豁免（+12 項） |
| `tools/visual_parity.py` | 430/432 | **432/432** | 12 頁 × 4 組合 × 9 項（含頁面 CSS 命中率、水平溢出、雙主題、root 變數可解析） |
| `tools/verify_shell_page.py` | health 43/45（E6 失敗） | **12 頁全 PASS** | settings 49、blacklist 45、update-times 42、detection-schedule 51、activity 43、logs 41、devices 46、notifications 48、rest-days 44、shares 45、suspensions 55、health 45 |
| `tools/integration_acceptance.py` | — | **263/263** | T01–T17：API／權限／router／點名／AI 串流／生命週期（無 SKIP） |
| `tools/phase46_routes_matrix.py` | — | **55/55** | 模板存在 ＋ Rust router 已註冊 ＋ fixture 實測 |
| `tools/layout_bleed_probe.py` | — | 12 頁無出血 | standalone／shell 內距比對 |

原始輸出：`reports/phase4.6/tests/`（`audit-before.log`、`audit-acceptance-12pages.log`、`audit-scope20-informational.log`、`shell-pages.log`、`visual-parity.json`）。

### 2.1 15 項未通過 → 修法對照

| # | 頁面／組合 | 量到的值 | 根因 | 修法 |
|---|---|---|---|---|
| 1–2 | detection-schedule mobile 淺/深 | 卡片 `rgb(253,253,254)`／`rgb(35,37,47)` | `.card` 吃外殼 `--tc6-paper`（`#fdfdfe`／`#23252f`），該頁沒有任何 `--tc6-*` 覆寫 | `.card` 改 `var(--ds-paper)`；`--tc6-paper` 於 token 層對映到 `--ds-paper` |
| 3 | settings mobile/light | 頁底 `rgb(245,247,252)` | `mobile-navigation.css` 在 `≤820px` 寫死 `--bg:#f5f7fc` | 硬寫值改 `var(--ds-bg)` 等 token |
| 4–5 | update-times 表頭 | `rgb(244,244,247)`／`rgb(255,255,255)` | `.tbl th` 用 `--ut-card`（卡片色）＋ `theme.css` 全域 `th{background:var(--soft)}` 在深色拿到淺色值 | 表頭改 `var(--ds-layer)`；`theme.css` 該條改 `var(--ds-layer,var(--soft))`（舊介面自動退回，不加 `!important`） |
| 6–9 | health 四組合 | 無 `radial-gradient` | 這一頁完全沒走 DS-1.2，且 `<main class="card">` 用 `</div>` 收尾 | 重寫 `health.css`（DS token＋光暈）、修 HTML 結構、狀態列 |
| 10–11 | blacklist 桌機 | `.copy-ip` 高 26px | 迷你按鈕寫死 `height:26px` | 26 → 28px（符合 28px 觸控門檻） |
| 12、14 | blacklist 手機 淺/深 | `TABLE/THEAD/TR/TH/TBODY` 溢出 | 手機卡片化的選擇器只列 `#content table`／`.recent-table`，漏掉 `#fpContent table` | 補選擇器（同一組規則，不是提高特異性） |
| 13 | blacklist mobile/light | 頁底 `rgb(245,247,252)` | 同 #3 | 同 #3 |
| 15 | suspensions mobile/dark | 頁底 `rgb(12,20,34)` | `mobile-navigation.css` 寫死深色 `--bg:#0c1422`／`--card:#182336` | 同 #3 |

---

## 3. 實際修改（原始碼）

完整 diff：`reports/phase4.6/diff/phase4.6.diff`（2,228 行）、`phase4.6-shared.diff`、`phase45_audit.diff`。

### 3.1 新增：全站唯一色票層 `static/workspace/workspace.css`

12 個子頁原本各自複製 **4 段**相同的 DS-1.2 色票（淺色／`prefers-color-scheme:dark`／`data-theme="dark"`／
`data-theme="light"` 覆寫），合計 44 段、396 條宣告。現在改成：

```css
:is(html[data-tc6-shell],html[data-workspace-route]){ --ds-bg:#f7f7fa; --ds-paper:#fff; … }
:is(…)[data-theme=dark]{ … }
@media (prefers-color-scheme:dark){ :is(…):not([data-theme=light]){ … } }
@media (prefers-color-scheme:light){ :is(…)[data-theme=light]{ … } }
```

- 19 個 token：`--ds-bg/paper/layer/soft2/line/line2/text/muted/brand/on-brand/ok/bad/warn/info/tint/hero-b/input/shadow/radius`。
  值與 Phase 4.5 完全相同（逐頁比對過，無衝突）。
- 同一層把 `theme.css` 的舊 token 對映到 DS：`--tc-bg/--tc-paper/--tc-layer/--tc-text/--tc-muted/--tc-line`。
  這是必要的：`theme.css` 還有幾條 `background:var(--tc-*)!important` 的全域規則（body 底色、卡片、表頭），
  若不對映，深色模式或「JS 尚未寫上 `data-theme`」的第一幀會拿到淺色值。
  **只做值對映，沒有新增 `!important`，也沒有提高任何選擇器特異性。**
- 每頁檔尾的對齊層由 7 行 → 1 行（`{--bg:var(--ds-bg);…}`），深色由 token 自動切換。

### 3.2 `health` 頁

- `static/health.html`：`<main class="card" data-workspace-content> … </div></main>` 標籤不匹配 → 改成
  `div.shell[data-workspace-content] > main.card`（`main.card` 是 `verify_shell_page` E6 的契約），
  內容加一段狀態列（服務狀態／健康檢查 API／導向目標）。
- `workspace/pages/health.css`：從 131 行／65 條規則降到 **73 行／41 條規則**；`!important` 32 → 2；
  硬寫色值 37 → 2。刪掉整段舊殼死規則（`#loginCard`／`#authCard`／`#brandSub`／`.tabs`／`.view`／`.hero`／
  `.health-main`／`#mobileNav` 系列）；色票改 `--ds-*`；光暈掛在 `.shell`（body 的 background 被
  `theme.css` 的全域 `!important` 佔住，且該規則讀 `--tc-bg`，已對映到 `--ds-bg`）。
- `static/theme.css`：移除兩條 health 專屬 hack（`html body>main.card:has(#go){…!important}`、
  `html body:has(#go) #go{…}`）——全域樣式表不該為單一頁面上色；`#go` 樣式改寫在 `health.css` 並吃 DS token
  （淺色 `#5349df` 底／白字、深色 `#c3baff` 底／`#14161d` 字，兩者對比都合格）。

### 3.3 其他

- `static/css/mobile-navigation.css`：手機版硬寫的 `--bg/#f5f7fc`、`--card:white`、`--bg:#0c1422`、`--card:#182336`
  等 9 個硬寫色值 → `var(--ds-*)`。
- `workspace/pages/update-times.css`：表頭兩處硬寫（含 `#20242f` 的深色補丁）→ `var(--ds-layer)`；同時刪掉兩段
  `!important` 深色補丁。
- `workspace/pages/blacklist.css`：`.copy-ip` 26 → 28px；手機卡片化選擇器補 `#fpContent table`。
- `tools/phase45_audit.py`：頁面集合由 12 頁擴到 20 頁（`PHASE46_PAGES` 可只跑子集）；health 量測改為關閉 JS
  （否則 250ms 後就被導向 Dashboard，量的不是這一頁）——這是**提高**標準，不是放寬。

---

## 4. CSS 收斂統計

`reports/phase4.6/stats/css-cleanup.json`（基準＝`deliverables/phase4.5/source` 的頁面 CSS）：

| 指標 | Phase 4.5 | Phase 4.6 | 差異 |
|---|---|---|---|
| 位元組 | 269,701 | 257,513 | **−12,188** |
| 行數 | 3,060 | 2,945 | −115 |
| 規則數 | 1,850 | 1,790 | −60 |
| `!important` | 364 | 312 | **−52** |
| 硬寫色值 | 1,531 | 1,116 | **−415** |
| `var(--ds-*)` | 0 | 161 | **+161** |

逐檔明細見 `stats/css-cleanup.json` 與預覽頁 §3。共用樣式表的數字見 `stats/shared-css.json`
（`theme.css` 與 `mobile-navigation.css` 的「before」是 git HEAD，也就是**尚未包含 Phase 4.5** 的版本，
因此那兩支的差異含 4.5＋4.6 兩階段，需以 `diff/phase4.6-shared.diff` 為準）。

---

## 5. 未解決／範圍外（必須看）

### 5.1 另外 8 個 shell 頁面沒有做 DS-1.2 對齊（**列管，非本階段驗收項**）

`routes.json` 有 **20** 個 `shell: true` 頁面；本階段逐項稽核的 12 頁是 Phase 4.5 定義的設定／管理頁。
另外 8 頁（`files`、`ai`、`radar`、`radar-input`、`timetable`、`homework`、`bulletins`、`credits`）的視覺是
Phase 4.1–4.3 **已鎖定**的成果，依「保留已鎖定頁面視覺」的要求**沒有改色**。

以同一支稽核擴充到 20 頁的結果：**822/880**（58 項差異，全部集中在這 8 頁）。差異類型：

- 這 8 頁刻意**不自己畫頁面底色**（透明，讓外殼 DS 背景透出來），所以「頁面底色符合 DS-1.2」對它們不適用；
- `radar` 有 1 個 <24px 的輸入框（手機/桌機皆同）；
- 這 8 頁沒有 ambient 光暈（光暈只在外殼層）。

**決策待確認**：要把這 8 頁也納入 DS-1.2（會動到已鎖定的視覺），或維持現狀並在下一階段另立範圍。
本次**沒有**改動它們的任何樣式。原始輸出：`tests/audit-scope20-informational.log`。

### 5.2 無法驗證（BLOCKED）

- `cargo build`／`cargo test`／`rustc`：沙箱 rustc 1.85.1 低於 `Cargo.lock` 需求、記憶體不足，**一律未執行**。
  本次改動只涉及 `static/` 下的 HTML／CSS 與 Python 測試工具，Rust 端沒有任何行數變動
  （`workspace.rs` 的 `PAGE_STYLES` 白名單未動 —— 沒有新增／改名頁面 CSS 檔）。
- 正式站部署與正式站視覺：未執行（不可部署）。fixture 站與正式站共用同一份 `static/` 來源，但**不等於**已在正式站驗證。
- `fixture` 只服務 `/admin/*`：`/pub/*`、`/scanner`、`/number`、`/radar`、`/tc/*`、`/course/*`、`/uploads/*`、
  `/bulletin-list*` 的**執行期**回應無法在本機驗證，矩陣中以 N/A 標示，改用「模板存在＋router 已註冊」的靜態契約判定。

### 5.3 其他已知事項

- `health` 的「Phase 4.5 前」截圖（`screenshots/before/health-*`）其實是**導向後的 Dashboard**（4.5 截圖時 JS 開著），
  4.6 的截圖是關 JS 拍本頁。這一組前後對照不能當「同一畫面」比較，只能佐證「4.5 時期這一頁沒有自己的 DS 表面」。
- 預覽頁 `preview/phase4.6-preview.html` 為 6.8 MB（96 張圖以 data URI 內嵌，離線可看）；原始 PNG 在 `screenshots/`。
- `--tc-secondary` 未對映到 `--ds-muted`（值差較大 `#566176` → `#767b8a`，會影響內文次要色），刻意保留原值。
- Phase 4.6 的修改**尚未 commit**；工作區另有 Phase 4.5 遺留的大量未 commit 變更（本次未動）。
- 未進入 Phase 5。

---

## 6. 如何自己重跑

```bash
# 測試站（fixture）
bash tools/_srv_restart.sh                       # http://127.0.0.1:8790

# DS-1.2 逐項稽核（12 頁驗收範圍）
PHASE46_PAGES=shares,detection-schedule,settings,notifications,devices,rest-days,update-times,health,logs,activity,blacklist,suspensions \
  python3 tools/phase45_audit.py reports/phase4.6/tests/audit-acceptance-12pages.log
# 20 頁（含 8 個鎖定頁，僅供記錄）
python3 tools/phase45_audit.py reports/phase4.6/tests/audit-scope20-informational.log

python3 tools/visual_parity.py --page settings blacklist update-times detection-schedule activity \
  logs devices notifications rest-days shares suspensions health \
  --shots reports/phase4.6/screenshots/parity --report reports/phase4.6/tests/visual-parity.json
python3 tools/integration_acceptance.py
python3 tools/phase46_routes_matrix.py            # 55 條路由矩陣
python3 tools/phase46_shots.py --tag after        # 重新截圖
python3 tools/phase46_preview.py                  # 重新產生預覽頁
```
