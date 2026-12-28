# Phase 4.5 驗收紀錄 — 設定／管理頁 DS-1.2 對齊

日期：2026-12-27　範圍：`src/adapters/admin_web/static/workspace/pages/*.css`（只改這 12 頁）
依據：`workspace/routes.json`（55 條）盤點後，扣掉已鎖定頁面（3.5／4.1／4.1.1／4.2／4.2.1／4.3 `ai`／4.4 四頁）與
入口／總覽／學習類頁面，剩餘 **12 個設定與管理頁**。

## 1. 頁面清單（routes.json → 實際 URL）

| # | page id | URL | 本輪 |
|---|---|---|---|
| 1 | `shares` | `/admin/shares` | 對齊層 |
| 2 | `detection-schedule` | `/admin/detection-schedule` | 對齊層 |
| 3 | `settings` | `/admin/settings` | 對齊層 |
| 4 | `notifications` | `/admin/notifications` | 對齊層 |
| 5 | `devices` | `/admin/devices` | 對齊層 |
| 6 | `rest-days` | `/admin/rest-days` | 對齊層 |
| 7 | `update-times` | `/admin/update-times` | 對齊層 |
| 8 | `health` | `/admin/health` | 對齊層（表面色另列殘留） |
| 9 | `logs` | `/admin/logs` | 對齊層 |
| 10 | `activity` | `/admin/activity` | 對齊層 |
| 11 | `blacklist` | `/admin/blacklist` | 對齊層 |
| 12 | `suspensions` | `/admin/suspensions` | 對齊層 |

`passkey`／`password`／`push-status`／`radar`／`radar-input`／`files`／`materials-view`／`accounts`／
`attendance`／`maintenance` 屬帳號、雷達、教材與總覽類，已在 4.1～4.2.1 鎖定或不在本階段範圍，**未動**。

## 2. 做了什麼

### 2.1 一支對齊層，12 頁共用（`tools/phase45_layer.tpl.css` → `tools/phase45_align.py`）

每頁 CSS 檔尾追加同一段標記為 `PHASE 4.5 · DS-1.2 對齊層` 的規則，內容分十段：

1. **色彩**：把該頁自己的變數（`--bg / --card / --text / --muted / --line / --primary / --ok / --bad / --warn`，
   以及 `--dsx-* / --dv-* / --ut-* / --rd-*` 四組前綴變數）就地改寫成 DS-1.2 值。
   用**提高選擇器特異性**（`html body [data-tc6-page=…]`、`html[data-workspace-route=…] body [data-tc6-page=…]`）
   蓋過舊規則，**沒有新增任何 `!important`**。
2. **外殼 token**：`--tc-*`（`theme.css`）與 `--tc6-*`（`workspace.css`）只在這一頁的範圍內對映到 DS-1.2，
   宿主樣式檔完全不動 —— 沿用 4.4 課表 `--tc-paper` 的做法。
3. **頁底與光暈**：頁底固定 `#f7f7fa`／`#14161d`；ambient 光暈掛在內容區（`[data-workspace-content]`），
   避開 `body` 的 `background` 簡寫衝突，12 頁強度一致。
4. **標題層級**：h1 22px（手機 20px）／h2 15px／h3 13.5px；`.sub/.hint/.desc/.small/.muted/.form-help` 統一 12.5px 次要色。
5. **面板／卡片**：14px 圓角、1px 邊線、極淡陰影、`--tc6-paper` 底。
6. **工具列**：`flex + wrap`，`.toolbar-right` 靠右，手機自動換行。
7. **表格**：表頭 11.5px 次要色 + `--tc6-soft` 底、列高一致、`table-wrap` 可橫向捲動。
8. **按鈕**：只統一**尺寸與圓角**（34px／手機 38px、9px），**不改各頁自訂底色**，避免壓平既有語意按鈕。
9. **表單**：標籤在上、控制項同寬、focus 有 2px 外框，`form-grid` 自動 1～N 欄。
10. **狀態標籤與空狀態**：`pill/badge/tag/chip/state` 同一膠囊規格，`.ok/.bad/.warn/.done/.on` 三色對映；`.empty` 改虛線框小卡。

### 2.2 清理衝突 CSS（不是新增覆寫）

- 刪除 `health`（2 段）、`logs`（1 段）、`activity`（1 段）的 `DARK_MIRROR_V1`：那是一組用 `!important`
  把深色變數硬蓋兩次的舊補丁（`health` 甚至有兩份互斥的深色值），深色由對齊層統一接手。
- 全 12 頁 `!important` 統計：**395 → 338（-57），本輪新增 0 條**。

### 2.3 測試工具的兩處修正（只動 `tools/`）

- `tools/integration_server.py`：fixture 站現在會在 `<html>` 注入 `class="tron-auth-ok dash-auth-ok"`
  並把 `tron-auth-pending` 換掉，與正式站 `pages.rs::auth_attrs` 一致。
  **這是本輪最重要的發現**：`logs / health / activity` 等 legacy 頁有 `visibility:hidden` 閘門，
  以前 fixture 站沒注入這組 class，頁面在截圖與量測時其實是**整頁隱形**的（DOM 檢查仍會過關，所以一直沒被抓到）。
- 新增 `tools/phase45_classes.py`、`tools/phase45_dump.py`：抓每頁實際存在的 class／現況指標，
  用來**剪裁對齊層**（`tools/phase45_trim.py`）——只留這頁真的命中的選擇器，避免死規則稀釋
  `visual_parity` 的「CSS 實際命中率」指標。

## 3. 測試結果

| 測試 | 範圍 | 結果 |
|---|---|---|
| `tools/verify_shell_page.py` | 12 頁 × 功能檢查 | **554/554 通過** |
| `tools/visual_parity.py` | 12 頁 × 桌機/手機 × 淺色/深色 | **432/432 通過**（每頁 36 項） |
| `tools/phase45_audit.py`（本輪新增） | 12 頁 × 4 情境 × 11 項 | **505/520 通過（97.1%）** |

逐頁 verify：shares 45/45、detection-schedule 51/51、settings 49/49、notifications 48/48、devices 46/46、
rest-days 44/44、update-times 42/42、health 45/45、logs 41/41、activity 43/43、blacklist 45/45、suspensions 55/55。

audit 檢查項目：無 JS 例外、無水平溢出、元素未超出視窗、頁底／卡片／表頭符合 DS-1.2、無 <10px 可見文字、
可見 h1 ≤ 1、按鈕高度 ≥ 28、輸入框未塌陷、背景光暈存在。

## 4. 殘留（15 項，全部列管，未隱藏）

| 頁面 | 情境 | 項目 | 現況 |
|---|---|---|---|
| `blacklist` | 桌機 | 按鈕高度 26px（表格內的「複製／解除封鎖」小鈕） | 該鈕以 `height:26px` 寫死且特異性高於對齊層；要修需改 markup 或加 `!important`，本輪不動 |
| `blacklist` | 手機 | 表格 `TABLE/THEAD/TR/TH` 寬於視窗 | 表格在可橫向捲動容器內（設計如此），audit 已放寬捲動容器判斷，仍被判為超出 |
| `blacklist` | 手機淺色／深色 | 頁底 `#f5f7fc`／`#0c1422` | `css/mobile-navigation.css` 以 `body:is([data-section=…])` 在 ≤820px 指定，特異性高於單層對齊層 |
| `suspensions` | 手機深色 | 同上 | 同上 |
| `settings` | 手機淺色 | 同上 | 同上 |
| `detection-schedule` | 手機 | 卡片底色 | 該頁手機卡片自帶漸層底色 |
| `update-times` | 桌機深色／手機淺色 | 表頭底色 | 該頁表頭規則特異性較高 |
| `health` | 四情境 | 頁底／卡片／表頭色、光暈 | `health` **未走 `pages/<id>.css` 管線**（舊版頁面自帶 inline CSS 與 dashboard 樣式表），本輪只在深色變數上接手；表面色列入 Phase 4.6 |

處理原則：以上都要嘛是「外殼／全域樣式表在更強的特異性下指定」，要嘛是「舊版頁面根本不是走頁面 CSS 管線」。
在不新增 `!important`、不動 markup、不動 `theme.css`／`mobile-navigation.css`（會影響已鎖定頁面）的前提下，
只能先列管，交給 Phase 4.6 以「全域樣式表分層」方式處理。

## 5. 約束遵守

- 未改 API、權限、CSP、Router、已鎖定頁面；只改 12 頁的 CSS 與 `tools/`。
- 未新增 `!important`（395 → 338），並實質清掉 4 段衝突補丁。
- 未執行 Cargo／rustc／Docker build／正式部署。
- 既有提醒仍成立：standalone 模式仍載舊 `opencode.css`；`color-mix` 無 fallback；`/__fixture/ai-done` 為 4.3 測試旗標；
  `--ai-top` 是外殼高度快照，改外殼高度要連動。
- 本輪新增的 fixture 行為（`tron-auth-ok` 注入）**只影響測試站**，正式站由 `pages.rs::auth_attrs` 產生，契約未變。

## 6. 重跑方式

```bash
bash tools/_srv_restart.sh                                   # 127.0.0.1:8790
python3 tools/phase45_align.py                               # 產生／更新對齊層
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase45_trim.py
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase45_audit.py
for p in shares detection-schedule settings notifications devices rest-days \
         update-times health logs activity blacklist suspensions; do
  PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/verify_shell_page.py --page $p
  PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/visual_parity.py --page $p
done
```

`tools/phase45_revert.py` 可以還原成「本輪前」狀態（含被清掉的 `DARK_MIRROR_V1`），用來重拍 before 截圖。
