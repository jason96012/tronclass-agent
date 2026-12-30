# Phase 6.3 任務清單（TASKS.md）

狀態標記：[x] 完成（附證據）、[~] 部分完成、[ ] 未做。

## 1. 全站視覺/一致性（靜態殼層，33 路由 × 桌機/手機 × 深淺色）
- [x] dashboard.html batch-2 兩處 inline script 缺 `}` → 修復（node --check 20/20；全站 30 HTML+79 JS 0 錯誤）
- [x] 淺色 `--ds-muted` 對比不足 → `#666b7a`（≥4.52）
- [x] DS token-map 缺 `--primaryText` → activity/settings 深色按鈕 1.09/1.78 → ≥4.5
- [x] devices 深色 `.danger/.bad`、detection-schedule/rest-days 深色 `.message.bad` → `#ff9b93`
- [x] rest-days 色票 + `.tag.soft` 4.08 → 4.65（深 5.81）
- [x] login.html 分隔符/👁 對比 + 22 個深色選擇器 `:is(html.dark-mode,html[data-theme=dark])` 穩健化
- [x] blacklist 手機版頂列溢出（docW 436→390、brand 壓成 0）→ 修復
- [x] 最終 probe run 7：HARD(ratio<3/溢出)=0；nav aria-current 一致（hostViewOf 修復後迴歸通過）

## 2. 導覽穩定性（55 路由）
- [x] 直接 URL 載入 + title 稽核（runtime 全站一致 `X · TronClass Panel`）
- [x] **hostViewOf() 忽略 hash 缺陷**：popstate 回 `/admin/dashboard#accounts` 被強制改寫成 `#overview`（真實產品缺陷，probe-interact 捕捉）→ hash 指向本文件 in-shell 分頁時以 hash 為準（nativeRedirect 視圖除外）→ back/forward 全過
- [x] 宿主分頁語意確認：overview/accounts/rollcall/maintenance = in-shell；timetable→`/admin/timetable`、materials→`/admin/files` = 整頁導向（by design）
- [x] 快速切換 / 前進後退 / 深連結直接載入 / 子視圖重整 → probe-interact 28/28 PASS
- [x] 手機底部導覽 + 更多面板開合/登出樣式 → PASS（`#mobileMoreBtnFinalV2`/`.moreDone`）

## 3. 功能互動（Console / pageerror / 資源載入）
- [x] console-sweep：62 route-combos — pageerror=0、console error=0、資源 404=0
  （修正過程中發現並補齊 harness 映射：js/ 白名單 4 檔、AI 白名單 10 檔、
  `dashboard-ui.js` 與 `dashboard-extras.css` concat bundle、`/admin/mock` 307）
- [x] viewer（非管理員）權限 UI：data-admin=0 → resetRollcalls 隱藏、啟動器無「系統維護」、管理入口過濾，viewer/admin 兩態 0 pageerror（viewer-check.js 8/8 PASS）
- [x] routes.json ERR_ABORTED（password/passkey）= navigation.js 刻意的防護式可選 fetch，預期雜訊
- [ ] 真實 API 資料流（loading/empty/error/permission）— **未驗證**：無 Rust 工具鏈 + Actions 禁用
- [ ] Modal/表單提交後的 API 錯誤呈現 — 同上，僅完成開合與 UI 層驗證

## 4. 交付
- [x] 分支 `arena/aafed865-tronclass-agent` + rollback tag `rollback/phase6.3-base`
- [x] commits：54c7bb8（dashboard 語法）、5f86b20（AA/深色/手機）、4f95b25（harness 工具）+ 本輪 hostViewOf/互動探針
- [x] TASKS.md / PROGRESS.md 維護

## 5. 接管後（Codex 分支不存在，見備註）
> Codex 宣稱 `arena/038228ea-phase6.3` @ `4259b23`：遠端 ls-remote 無此 branch、GitHub API 422 無此 SHA、無對應 PR → 無可整合內容。本分支已含 Codex 已推送的全部成果（基底 18b8d68 + 移植 3bbd618）。回滾點 tag `rollback/pre-takeover-f91ce44`。

- [x] **重整恢復舊版介面**（STANDALONE_SHELL_BOUNCE_V1）：20 條 shell 路由直接載入/重整交回宿主掛載、網址寫回、宿主視圖 ID 級隱藏修復 → probe run 9 HARD=0、interact 28/28
- [x] 電腦版移除重複返回總覽鈕（≥761px 隱藏 .tc6-back）、手機保留（≤760px）→ 實測 desktop hidden / mobile visible
- [x] 衍生缺陷修復：chrome 深色連結 2.95（CHROME_LINK_OWNER_V1）、toast 深底深字 1.04/2.89（TOAST_INK_V1，儀表板自身 toast 一併修復）
- [x] Codex 手機更多選單保留並驗證（mobile-more-open/close/logout styled）
- [x] 導航/排版/觸控/溢出/跨裝置迴歸：probe 132 組合 + interact 28 + console 62 全綠
- [x] 深連結 query 穿越 bounce 保留（BOUNCE_QUERY_V1）：?token=/主題/檢視參數實測保留、data-admin=0 正確
- [x] viewer 權限 UI bounce 後迴歸：8/8 PASS
- [x] 55 路由 title 稽核重跑：與接管前一致（39 條皆為已分類的非缺陷差異）

## 6. 收尾稽核（Commit 08962ee 之後）
- [x] STANDALONE_SHELL_BOUNCE_V1 稽核：無重導向循環（back/forward/settle/reload 實測）、歷史無污染（back→宿主、forward→原頁、無重複 entry）、深連結 query 保留、entry/登入文件不 bounce、viewer 目錄過濾不 bounce（audit-takeover B 段）
- [x] 新增 !important 逐條稽核：OUTLET_HIDE_ID_V1（限 main[data-tc6-outlet-host]+列舉宿主視圖）、CHROME_LINK_OWNER_V1（限 .tc6-breadcrumb a/.tc6-back）、TOAST_INK_V1→收斂至 #toast、BACK_DUPLICATE_DESKTOP（無 !important）；實測頁面連結未被 chrome 色污染（D 段）
- [x] 手機更多面板 **16 條連結入口**逐一驗證：全數位於 #mobileMoreFinalV2 的 `.more-grid[data-shared-menu]` 內（修復 MORE_GRID_HOST_V1：注入的 shares/logs/health/radar-input 原本 append 在面板根、版位錯誤）、點擊 shares/radar-input 實際掛載、viewer 過濾 9 條管理入口
- [x] 55 路由「實際可見內容+導航狀態」稽核：150 檢查全過（shell 掛載/宿主/獨立內容 >20 可見字元、無 outlet error、aria-current、手機底部導覽、登入形狀）
- [x] 新程式碼安全性/生命週期/事件清理/競態：sessionStorage+URL try/catch、同源 replace、無新 listener、stash 一次性消費、grid 搬移一次性（保留 Codex 防 MutationObserver 迴圈）、bounce 先於 chrome 插入（無閃爍）
- [x] 迴歸：probe run 11 HARD=0/nav=0、probe-interact 28/28、console-sweep 62 組合僅預期 ERR_ABORTED
- [ ] **保留未驗證（待本機驗收）**：真實 Rust Release binary + 真實登入流程（登入後返回 next、Passkey/密碼變更/登出全流程）、獨立測試 DB 的資料態（有資料/空資料/大量資料/API 錯誤/權限拒絕）、iOS Safari（bounce 的 location.replace + sessionStorage、:has() 支援 iOS 15.4+ 需實機確認）

## 6. 2026-12-30 Phase 6.3 追加視覺修復（DS-BASE_V1）
- [x] whitescan.js（20 shell 路由 × 手機 390×844 × light/dark）：定位手機大面積純白根因
  - 首因：11 頁根規則繪不透明 `#f7f7fa`（activity/blacklist/detection-schedule/devices/logs/notifications/rest-days/settings/shares/suspensions/update-times），蓋掉 html 畫布與 `.tc6-ambient` 光暈
  - 次因：radar/bulletins 根繪 `var(--ds-bg)`、homework/devices/rest-days/update-times `min-height:100%`+`var(--xx-bg)!important`、timetable 手機版 `#panel` 同繪、shares 根 `min-height:100vh`、health `.shell` `min-height:100dvh`
- [x] 修復：上述根/outlet 繪底全改透明（畫布由 theme.css `html,body{background:var(--bg)!important}` 統一）；卡片維持白面
- [x] token 統一：`--ds-bg` #f7f7fa→#f0f0f3（=殼層畫布/Golden Reference）、`--ds-paper` #ffffff→#fdfdfe（=--tc6-paper）；settings/devices/rest-days/update-times/detection-schedule 字面淺色 token 改指向 DS 變數
- [x] 高度收斂：shares min-height:100vh、health .shell min-height:100dvh、timetable .panel min-height:70vh 移除（內容自適應）
- [x] 驗收：whitescan 重掃 → 殘餘 offender 僅白卡片（--ds-paper，保留項）+ radar-input（= harness 404 頁 artifact，非產品）；ambientCoveredBy 全 null（光暈全站可見）
- [x] 截圖目視 63 張（20 路由 × 手機深淺 + 桌機 + overview Golden Reference 深淺）：health 卡貼合、radar/timetable/homework/bulletins 光暈透出、深色無回歸
- [x] 迴歸：audit-takeover.js 150/150、probe-interact 28/28、0 pageerror
- [ ] 真實後端資料流：仍未驗證（沙箱無 Rust 工具鏈 + egress 擋，先前已如實回報）
- [x] 收尾修正：`src/SHA256SUMS.txt` 為 13046fb 時代的過期 manifest（跟著 zip 出貨，導致逐檔驗證 30 個「不符」誤判為未更新）→ 已刷新為 @HEAD 全量 434 entries，zip/orphan 分支同步重建
