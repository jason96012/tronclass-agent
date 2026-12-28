# PHASE 3.5 — 視覺完整性修復・驗收報告

> 範圍：**只修「遷移造成的版面退化」**，不做全面改版。
> 未動：已定稿的管理總覽（dashboard 版面）、Router 架構、CSP、後端業務邏輯。
> 未執行：`cargo check`／`cargo test`／`rustc`／Docker build／正式部署（本輪禁用）。
> 執行日期：2026-12-26／27（Asia/Taipei）

---

## 0. 結論（可對帳）

| 項目 | 結果 |
|---|---|
| 既有回歸（全量） | **1348／1348 通過**（shell 927、tool 92、integration 263、preview 16、selftest 50） |
| 視覺完整性回歸（新增） | **742／742 通過**（20 頁 × 桌機/手機 × 淺色/深色，每組 9～10 條斷言） |
| 交付 ZIP | `tronclass-v6-phase3.5-deliverables.zip`（76 MB／849 項：`source/` 507＋`shots/` 166＋`visual/` 166＋`docs/` 6＋`diffs/` 2＋MANIFEST.txt＋visual-report.json）<br>SHA-256 記在 `tronclass-v6-phase3.5-deliverables.zip.sha256`（ZIP 內文件無法自我包含最終雜湊） |
| 截圖 | 20 頁 × 桌機/手機 × 淺色/深色 = **80 張視窗截圖**（含 shell 導覽）＋ 80 張 standalone↔shell 對照圖 ＋ 4 張總覽拼圖 ＋ 2 張修復前後比較圖 |
| 修復的頁面 | `/admin/ai`（前輪根因修復）＋ 9 頁「宿主 CSS 外洩」＋ 6 頁「JS 功能被覆蓋」 |

---

## 1. 根因（三類，全部是遷移造成，不是設計變更）

### 1.1 AI 頁（`/admin/ai`）— 前輪已修，本報告確認

- CSS 範圍化器兩個 bug：**註解被併進選擇器**（`[scope] /* 說明 */ :root{…}` → 主題變數整段失效）、
  **`:root:not(...)` 複合選擇器**被當成後代選擇器（`[scope] :root…` 永不命中）。
- 外部樣式表 `opencode.css`（1688 行，AI 頁真正的版面來源）原本不在遷移管線內，已納入 `css_links`。
- 補 `AI_SHELL_FIT_V1`（`.tc6-outlet[data-tc6-page="ai"]` 的 flex 高度鏈）。
- 全程**沒有新增任何 `!important`** 來掩蓋，量測：outlet 1152×776 ＝ `.app` 1152×776、`#leftSidebar` 280px、
  `#composerInput` 13px、`#fileInput` `position:static`、水平溢出 0、零 pageerror。

### 1.2 文件層選擇器錯位（`DOC_PREFIX_ORDER_V1`）

範圍化後出現 `[scope] html[data-theme="dark"] .x`、`[scope] body::before`、`[scope] :root` 這種
**永遠不命中**的順序（`html`／`body` 是 `[scope]` 的祖先，不可能是子孫）。
`tools/migrate_shell_page.py` 新增 `normalise_doc_prefixes()`，把文件層選擇器擺回正確位置
（含 `@media`／`@supports`／`@layer` 遞迴與最後一輪裸 `[scope] body/html/:root` 收斂），
並接進 `migrate()` 與 `tools/refresh_page_css.py`。8 頁 CSS 已用新管線重建。

修正後 dangling（`[data-tc6-page="x"] html|body|:root`）統計：**bulletins 1、credits 1、files 7，其餘 0**
（files 的 7 條是登入態保護規則 `body .files-main > :not(#loginCard)…`，良性）。

### 1.3 宿主 CSS 外洩到頁面（`SHELL_MAIN_BLEED_V1`）— **本輪新發現、本輪修復**

宿主（dashboard 等 host 頁）用它自己的「裸 `main`」選擇器排版：

```css
/* theme.css / dashboard.html(inline) / css/dashboard.css / css/dashboard-late-fixes.css */
body.logged-in main{ … padding:26px 34px 44px 282px !important … align-items:stretch !important }
body.logged-in:has(#deskTitle) main{ … padding:20px 28px 48px calc(var(--rail) + 28px) !important }
main{ … width:min(1400px,100%) !important … }
```

掛載後頁面自己的 `<main>`（settings `#appSettingsRoot`、logs、credits、blacklist、activity、
notifications、suspensions、timetable、health）**也是 `main`**，於是整組 `!important` 規則命中頁面：

| 頁面 | standalone 頁面根 padding-left | 修復前（shell） | 修復後（shell） |
|---|---|---|---|
| settings | 0 | **260px**（側欄被撐高、內容壓成 130px 寬） | **0** |
| credits／blacklist／activity | 0 | **260px**（整頁右移、右側被壓窄） | **0** |
| logs | 20px | **260px** | 0 |
| notifications | 24px | **260px** | 24px |
| suspensions | 16px | **260px** | 16px |
| timetable | 18px | **260px** | 18px |

**修法（根因，不加 `!important`）**：把宿主那幾組選擇器從 `… main` 收斂成 `… > main`。
宿主的 `<main>` 是 `<body>` 的直接子節點（已用 DOM 深度驗證），standalone 頁面的 `<main>` 亦然
→ **宿主與 standalone 的渲染完全不變**；而 outlet 內的頁面 `<main>` 不再是 body 直接子節點 → 不再命中。
改動檔案：`static/theme.css`、`static/dashboard.html`（inline `<style>`）、`static/css/dashboard.css`、
`static/css/dashboard-late-fixes.css`。
驗證：管理總覽本體 padding 仍為 `20px 28px 48px 260px`（桌機）、`16px 20px 132px 20px`（手機），
`integration 263/263`、`preview 16/16`、`selftest 50/50` 全綠；截圖見
`shots/dashboard-host-*.png`。

### 1.4 JS 功能被覆蓋（本輪新發現、本輪修復）

`settings.js`、`notifications.js`、`devices.js`、`homework.js`、`credits.js`、`update-times.js`
在過程中被「未修補版」覆蓋，導致 Phase 3.1～3.4 已驗收的行為消失：

| 頁面 | 遺失的行為 | 症狀（回歸測試） |
|---|---|---|
| settings／notifications | `SETTINGS_DIRTY_V1`／`NOTIFICATIONS_DIRTY_V1`＋`SHELL_DIRTY_SYNC_V1` | E19b「儲存失敗仍算未儲存」失敗 |
| devices | `OWN_CONFIRM_V1`（頁面自有確認框） | E7a 出現原生 `confirm()`、E16 多餘對話框 |
| homework | `HOMEWORK_SHELL_LIFECYCLE_V1`（1 秒倒數 ticker、5 分鐘自動刷新、離頁清 `hw-overlay-open`） | E6／E7a／E8 失敗 |
| credits／update-times | `dirty()`／`clearLifecycle()` 收尾、`signal` 綁定 | 對應斷言失敗 |

修法：以 **Phase 3.4 交付快照**（`deliverables/phase3.4/source/…/workspace/pages/*.js`）逐檔還原並複驗。
還原後 6 頁一次全綠（homework 43/43、credits 43/43、settings 49/49、notifications 48/48、
devices 46/46、update-times 42/42）。

---

## 2. 新增的視覺完整性回歸（不得只用 DOM 存在／零 pageerror 判定）

### 2.1 `tools/visual_parity.py`

每個「頁面 × 桌機(1440×900)／手機(390×844) × 淺色／深色」都跑下列**全數會擋**的斷言：

1. 零 `pageerror`（standalone ＋ shell 兩邊都算）
2. 水平溢出 = 0（`scrollWidth - clientWidth`）
3. 頁面根節點內距未被宿主 CSS 汙染（與 standalone 差 < 32px；擋的就是 1.3 的 260px 級外洩）
4. 內容區寬度 ≥ 70% 視窗，**或**水平置中（health 這種置中小卡頁）
5. 內容區有可見節點且未塌陷（`visibleNodes ≥ 3`、`tallest > 20`、`h > 60`）
6. 頁面 CSS 已載入且**選擇器命中率** `hit ≥ 20` 且 `hit/total ≥ 25%`
7. 頁面根自訂屬性（`--*`）全部解析得到值
8. 必要元件可見且尺寸正常（AI：`.app`／`#leftSidebar`／`#chatPanel`／`#composerInput`／`#sendBtn`／`#leftTabs`；files：`.files-main`）
9. 隱藏控制項未意外顯示（`input[type=file]`、`.sr-only`）

命中率實測（淺色，命中/總數）：ai・files 343–353／753、timetable 161–163／500、homework 180–189／477、
credits 158–159／243、bulletins 98／269、radar 54／128、radar-input 63／88、shares 43／64。

### 2.2 `tools/layout_bleed_probe.py`

逐頁比對「standalone vs shell 掛載後」頁面根節點的 `padding／margin-left／align-items／x／width`，
是 1.3 那類外洩的探測器（也是修復前後量測表的來源）。

---

## 3. 修復前後比較（圖）

| 檔案 | 內容 |
|---|---|
| `shots/ai-before-after.png` | `/admin/ai` Phase 3.4（塌陷）→ Phase 3.5（側欄／對話區／工具列／輸入框正常） |
| `shots/layout-bleed-before-after.png` | settings（側欄被撐高、內容壓成窄條）＋ credits（整頁右移、右側壓窄）修復前後 |
| `shots/contactsheet-desktop-light.png` 等 4 張 | 20 頁縮圖總覽（桌機/手機 × 淺色/深色） |
| `shots/<page>-<view>-<scheme>-window.png` | 80 張視窗截圖（含 shell 頁首／手機底部導覽，可檢查「導覽消失」） |
| `shots/<page>-<view>-<scheme>-compare.png` | 80 張 standalone ↔ shell 並排對照 |

人工目視結論（20 頁 × 4 組）：未見內容截斷、元件重疊、整塊空白、導覽消失或水平溢出。
分頁人工確認：手機底部導覽在 20 頁都在、AI 手機只看對話區＋輸入框＋送出鍵、health 的
「已整合到 Dashboard」置中卡片為頁面本身設計（standalone 相同）。

### 保留可接受的差異（非退化，已記錄）

- `.app` 背景：淺色 `255,255,255` vs `248,249,252`；深色 `13,17,23` vs `14,18,27`。
- 側欄背景：淺色 `253,253,254` vs `255,255,255`；深色 `35,37,47` vs `23,29,41`（`backdrop-filter` 疊 shell 底色的效果）。
- `.sidebar-title` 18px vs 14px（宿主標題層級）。
- 宿主 `body > main` 那組規則只在 standalone 生效，頁面根節點因此有 0～20px 的 gutter 差異（量測門檻 32px 已涵蓋）。

---

## 4. 驗收指令（可重跑）

```bash
cd /home/user/tronclass_panel
bash tools/_srv_restart.sh                                   # 服務跑在 127.0.0.1:8790

# 視覺完整性（20 頁；約 10 分鐘）
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/visual_parity.py \
  --page ai files timetable homework detection-schedule radar radar-input shares logs health \
         credits bulletins settings notifications devices rest-days update-times blacklist \
         activity suspensions \
  --shots /home/user/deliverables/phase3.5/visual --report /tmp/visual-report.json

# 版面外洩探測
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/layout_bleed_probe.py

# 既有回歸（1348）
for p in ai files timetable homework detection-schedule radar radar-input shares logs health credits \
         bulletins settings notifications devices rest-days update-times blacklist activity suspensions; do
  PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/verify_shell_page.py --page $p; done
python3 tools/tool_regression_test.py
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/integration_acceptance.py
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/preview_acceptance.py
node tools/v6_navigation_selftest.mjs
```

只重建頁面 CSS（不動 HTML／JS）：`python3 tools/refresh_page_css.py [--page <id>]`
用 fixture 重跑單頁遷移：`cp tools/fixtures/orig_html/<stem>.html src/adapters/admin_web/static/<name> && python3 tools/migrate_shell_page.py --page <id>`

---

## 5. 逐頁回歸明細（本輪結束時）

`ai 57`、`files 57`、`detection-schedule 51`、`suspensions 55`、`timetable 46`、`settings 49`、
`notifications 48`、`devices 46`、`rest-days 44`、`update-times 42`、`blacklist 45`、`activity 43`、
`shares 45`、`logs 41`、`health 45`、`radar 43`、`radar-input 41`、`homework 43`、`credits 43`、
`bulletins 43` → **927／927**；tool **92／92**、integration **263／263**、preview **16／16**、
靜態契約 **50／50**；視覺完整性 **742／742**。

## 6. 未執行／限制

- Rust：`cargo check`、`cargo test`、`rustc` **未執行**（本輪禁跑）；`workspace.rs` 白名單只改原始碼。
- Docker build、正式環境部署：**未執行**。
- 未改 Router、未改管理總覽版面、未放寬 CSP、未動後端業務邏輯。
- `deliverables/phase3.5/visual/` 另存 160 張內容區裁切圖（`-standalone`／`-shell`）＋ 2 張修復前後比較圖，供逐頁比對用；
  `shots/` 內的 80 張 `-compare.png` 就是 standalone↔shell 並排對照（由 `tools/visual_parity.py --shots` 產生）。
