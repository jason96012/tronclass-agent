# HANDOVER — V6 App Shell（Phase 3.3 完成後）

> 交接對象：下一個開發 agent。
> 已完成 **Phase 2.1（穩定共用導覽控制器＋遷移試點）**、**Phase 2.2（最終驗收）**
> 與 **Phase 2.3（真實 dashboard 整合測試＋事件順序收斂）**。
> 全面遷移尚未開始，等批准。請先讀 `NAVIGATION_ARCHITECTURE.md`（契約），
> 再看本檔（進度與待辦）；本輪報告在 `PHASE2.3-ACCEPTANCE.md`。

---

## 0. 基線

| 項目 | 值 |
|---|---|
| Repo | `<repo>`（本機工作目錄，**不要重新 clone**） |
| 分支 | `main` |
| Phase 2.1 起點 commit | `8dd9bfc`（= HEAD，工作區乾淨時） |
| V6 視覺基線文件 | `bef4845`（overview V4 已提交） |
| 未提交內容 | 本輪 Phase 2.1 的修改，見 `changes.diff` |

> `bef4845 → b083178 → 8dd9bfc` 之間是 ptero 自動同步快照，沒有功能改動。

## 1. 這輪做了什麼（一句話一件事）

1. `workspace/navigation.js` **重寫**成完整的 shell controller（約 990 行）：純函式區塊、
   factory 註冊表、chrome 產生、掛載／卸載、dirty 保護、history、捲動還原、錯誤狀態。
2. `workspace/routes.json`：55 條路由加上 `host` / `view` / `shell` / `factory` / `styles`。
3. `workspace/pages/detection-schedule.{js,css}`：試點頁面的 factory 與範圍化樣式。
4. `static/detection_schedule.html`：移除 inline `<style>`／`<script>`，內容區改
   `[data-workspace-content]`，資源改指向白名單。
5. `workspace.rs` + `admin_web/mod.rs`：新增 `GET /admin/static/workspace/pages/{file}`
   的**靜態白名單**端點與兩個單元測試。
6. `workspace/workspace.css`：新增 outlet／loading／error／retry 樣式與
   `main[data-tc6-outlet-host] > .protected { display:none }`。
7. 驗收工具：`tools/v6_navigation_selftest.mjs`（31 項靜態契約測試）、
   `tools/build_navigation_preview.py` + `tools/preview_server.py` + `preview/`（可互動預覽）。

## 1.5 Phase 2.2 追加（2026-12-26）

| 項目 | 動了什麼 |
|---|---|
| 歷史紀錄 | 取消離頁改用 `history.go(±1)` 回捲 + `revertGuard` 吞掉自發事件；不再用 `pushState` 假裝退回 |
| 查詢字串 | `urlWithSearch()`：同 pathname 沿用 `?query`，跨 pathname 不沿用 |
| 掛載位址 | 決定要掛載時**先寫 history** 再 fetch，載入失敗網址仍可 F5 重試、上一頁回得去 |
| 入口統一 | dashboard 6 個膠囊列改走 `openTab()`＋新 API `canNavigate()`，不再依賴事件順序／`stopImmediatePropagation` |
| hash 同步 | 新增 `hashchange` → 只同步 `current()`／chrome，不掛載不卸載 |
| dirty 可觀察 | `updateDirty()` 現在會寫 `html[data-tc6-dirty="1"]` |
| Trusted Types | `script.src` 加 try/catch（被 policy 拒絕時轉成可重試錯誤），並用**正式 CSP** 在真實瀏覽器實測 |
| 修掉 2 個真 bug | 回宿主後 `.protected` 仍被隱藏（空白頁）、回宿主後網址停在排程頁 |

驗收工具新增 `tools/preview_acceptance.py`（16 項，真實 Chromium）。用法：

```bash
python3 tools/build_navigation_preview.py
python3 tools/preview_server.py --port 8787 &
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/preview_acceptance.py
```

> `/opt/playwright/browsers` 是環境**既有**的瀏覽器快取，不需要下載任何東西。
> 若該路徑不存在，`preview_acceptance.py` 會印 `SKIP` 並回傳 0，不會嘗試安裝。

## 1.6 Phase 2.3 追加（2026-12-26）

| 項目 | 動了什麼 |
|---|---|
| 真實整合測試 | 新增 `tools/integration_server.py`（拿**真的** `dashboard.html`／`detection_schedule.html`／資產，只把後端 API 換成假資料，送出正式 CSP）與 `tools/integration_acceptance.py`（14 組 **187 項斷言**） |
| 靜態資產鏡射 | 新增 `tools/rust_static_mirror.py`：直接從 Rust 原始碼解析 72 個 `pages.rs` 常數、53 條 `/admin/static/*` 路由、113 個實體檔名（含 `concat!` bundle）→ fixture 不再用「猜」的檔案對應 |
| 課表分頁 | `routes.json` 新增 `nativeRedirect`（`timetable-view` → `/admin/timetable`）；控制器「認領但送出整頁」，`hostViews()` 跳過它 |
| 事件順序 | dashboard 內嵌 legacy handler 與 `timetable.js` 的 capture handler 都改成先問 `canNavigate()`／`navigate()`；三者誰先跑都一樣 |
| `openTab()` | 改成「`canNavigate()` 為真就整段交給 `navigate()`」，修掉「按取消還是被帶走」 |
| 分頁觸發器 | 新增 `VIEW_TRIGGER`／`viewTriggerOf()`：手機底部導覽（`button[data-view]`）現在也會走控制器 |
| 回宿主 | `activateHostView()` 改看 `#view-<name>.active`（dashboard 真正的畫面狀態），修掉「上一頁後網址與畫面不一致」 |
| 手機「更多」 | 導覽完成後發 `tronclass:shell:navigated`，`mobile-nav.js` 收到就收面板 |
| 文件 | `NAVIGATION_ARCHITECTURE.md` §8.6／§8.7／§10／§12 重寫成目前的契約（不再提 `stopImmediatePropagation` 當主要手段） |

結果：`integration_acceptance.py` **187/187**、`v6_navigation_selftest.mjs` **50/50**、
`preview_acceptance.py` **16/16**。逐項與 6 個修掉的缺陷見 `PHASE2.3-ACCEPTANCE.md`。

### 測試工具要注意的兩件事

* `tools/integration_server.py` 會把 `?legacy=off` 的 dashboard 回應中的課表 legacy handler
  整段抽掉——那是**事件順序**的判別測試（換另一個 owner 先跑），不是「另一種設定」。
* fixture 現在每次請求前會比對 `static/` 最新 mtime 並重建 bundle；但**改 Rust 路由表**
  （`mod.rs` / `pages.rs`）仍需重啟伺服器。

## 1.7 Phase 3.3 追加（2026-12-26）— 六個管理頁遷移完成

**狀態：Phase 3.3 六頁全部通過，等待驗收。** 詳細數據見 `PHASE3.3-ACCEPTANCE.md`。

| 頁面 | 斷言 | 契約／修正 |
|---|---|---|
| activity | 42/42 | header 動作搬進內容區、`#toast`→`#activityToast` |
| shares | 44/44 | `SHELL_BOOT_V1`（IIFE boot）、`SHARES_TABLE_SCROLL_V1`、`OWN_CONFIRM_V1` |
| blacklist | 44/44 | `OWN_CONFIRM_V1`（9 處 `confirm()`）、header regex 通用化（`class="top"`） |
| suspensions | 54/54 | `OWN_CONFIRM_V1`（停權／解除）、`pendingClear` 防重複提交 |
| logs | 40/40 | `#toast`→`#logsToast`、`TIMER_OWNERSHIP_V1`（輪詢登記＋卸載清除） |
| health | 44/44 | `HEALTH_REDIRECT_V1`、`HEALTH_AUTH_GATE_CSS_V1`、`CONTENT_ROOT_CLOSE_V1` |

**測試總數：951 條**（六頁 268 ＋ 既有八頁 354 ＋ 整合 263 ＋ 靜態 50 ＋ 瀏覽器 16）。
Phase 3.2 的 667 條全部保留且仍通過；`cargo`／`rustc`／Docker **未執行**。

### 接手第一件事
1. `cd tronclass_panel && python3 tools/integration_server.py --port 8790`
2. `PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/verify_shell_page.py --page health`
   （任選一頁，確認環境可跑）
3. 讀 `PHASE3.3-ACCEPTANCE.md` 第 2 節（安全性）與第 4 節（health 的行為決策，**需要驗收方拍板**）

### 這一輪最容易被誤解的三件事
1. **fixture 的權限 ≠ 真實 Rust 驗證**：自動化只證明「前端沒有新增繞過權限的路徑」，
   Session／CSRF／後端權限要等可編譯環境再驗（`workspace.rs` 的 `include_str!` 也還沒編譯過）。
2. **health 在 shell 內不再自動轉址**：原頁 250ms 後 `location.replace('/admin#maintenance')`，
   會把整個宿主換掉。現在 shell 內顯示引導卡片（連結目標不變），standalone 行為照舊。
3. **shares／logs／health 沒有手機「更多」面板入口**：這三頁的手機驗證是控制器導覽，
   不是真實 tap；`activity`／`blacklist`／`suspensions` 才是真實 tap。

### 交付前必跑（Phase 3.3 驗收後的教訓）
```bash
python3 tools/package_delivery.py --phase 3.3      # 從工作區即時打包 + 自動一致性檢查
python3 tools/verify_delivery_consistency.py --zip /home/user/tronclass-v6-phase3.3-deliverables.zip
```
曾發生的問題：`preview/`（Phase 2.1 的產生檔）沒有重建，裡面的 `routes.json` 鏡像還停在
「只有 detection-schedule 是 shell:true」，被驗收方當成交付版本只遷了一頁。
**路由表的唯一真實來源是 `src/adapters/admin_web/static/workspace/routes.json`**；
`preview/` 只是 `tools/build_navigation_preview.py` 的產物，動完路由就要重建。

### 重新產生某一頁的鐵律
先 `cp /tmp/orig33/<page>.html src/adapters/admin_web/static/<page>.html` 再跑
`python3 tools/migrate_shell_page.py --page <page>`，然後 `node --check` 產出的 js。
直接對已遷移的 HTML 再跑一次會二次轉換（內容被切掉、`</main>` 收合錯位都發生過）。

## 1.8 Phase 3.4（本次回合狀態）

- **課表**：已遷進 shell。宿主分頁 `timetable-view` 以 `shellRedirect` 指到 `timetable`；
  deep link `/admin#timetable` 的整頁重載已修好（`navigation-boot.js` 必須是 `<head>` 的**第一個** script，
  用來關掉 dashboard legacy handler；插在 `</head>` 前會太晚）。驗證 **46/46**。
- **雷達點名／雷達設定**：`q()` 回 null 的根因是 `#saveBarMobile` 寫在
  `<div class="wrap" data-workspace-content>` **之外**（shell 只匯入內容根，整塊被丟掉，
  初始化在第一個 `addEventListener` 就中斷）。已在遷移工具用
  `_move_block_into_content()`（`OUTSIDE_CONTENT_ROOT_V1`）統一搬進內容根，兩頁上線：
  `radar` **42/42**、`radar/input` **40/40**。直開 standalone 也 0 pageerror。
- **工具永久回歸**：`python3 tools/tool_regression_test.py`（**85 條**），
  鎖住 `ensure_async`（同步函式不得 async 化）、`ANCHOR_REPLACE_ONCE_V1`、
  `JS_CONCAT_MULTI_IIFE_V1`，以及「同一份原始輸入連跑兩次產物 byte 相同／與 repo 一致」。
  原始 HTML 快照放在 `tools/fixtures/orig_html/`（重新產生不必依賴 `/tmp`）。
- 這套測試當場又抓到一個缺陷：`CONTENT_ROOT_CLOSE_V1` 舊寫法會把內容區最後一個 `</div>`
  換成 `</main>`（活動紀錄頁受害的是 `#toast`）。已改成剖析器式「只補未收合元素的收尾標籤」。
- **接手第一件事**：
  `python3 tools/tool_regression_test.py`（確認工具沒被改壞）→
  `python3 tools/verify_shell_page.py --page radar`（確認環境）→
  再開始 `/admin/files`（221KB、13 段 inline script）遷移。
- **未完成**：`/admin/files`、`/admin/ai`、手機導覽入口補齊（shares／logs／health 在「更多」面板無入口）。
  詳見 `PHASE3.4-ACCEPTANCE.md` 第 6 節。

## 2. 目前狀態：Phase 2.1 驗收項對照

| 項目 | 狀態 | 說明 |
|---|---|---|
| P0-01 factory 初始化 | 完成（瀏覽器已驗證） | 顯式 registry + 白名單；缺失／載入失敗 → 可重試錯誤狀態；獨立開啟與 shell 掛載共用同一 factory |
| P0-02 回到宿主 | 完成（瀏覽器已驗證） | `unmountToHost()` 移除 outlet、清 `data-tc6-page`、停用頁面 CSS、`activateHostView()` 還原宿主 view |
| P1-01 未儲存保護 | 完成（瀏覽器已驗證） | `dirty()` → `permitLeave()` → `beforeunload`／`popstate` 單一正本；取消不改 URL／畫面 |
| P1-02 快速切換與生命週期 | 完成（瀏覽器已驗證） | 每頁一個 `AbortController`、`mountSeq` 作廢過期請求、`leave`/`dispose`/`resume`；不觸碰點名監控 API |
| P1-03 資源載入 | 完成（靜態＋瀏覽器已驗證） | 白名單＋去重＋失敗可重試；頁面 CSS 以 `[data-tc6-page]` 範圍化，自測會擋外洩 selector；CSP 未放寬 |
| P1-04 URL 與歷史 | 完成（瀏覽器已驗證） | `pushState` / `popstate` / 捲動位置 / `aria-current`；`/admin` 無 hash 解析回 `overview` |
| P1-05 異常狀態 | 完成（瀏覽器已驗證） | 401/403、重導、非 HTML、逾時、網路錯誤各有分支；登入／封鎖頁不掛載 |
| P1-06 試點功能對等 | 完成（靜態＋瀏覽器已驗證） | API 路徑、POST 欄位、權限、錯誤訊息 1:1 保留（自測會比對） |
| P1-07 預覽真實性 | 完成（伺服器端＋瀏覽器已驗證） | 預覽頁沒有任何模擬 router；假的只有 `tools/preview_server.py` 的兩個端點 |
| P1-08 入口統一 | 完成（靜態＋瀏覽器已驗證） | Sidebar／rail／桌面膠囊列／手機底部／更多表單都走同一 router |

## 3. 明確未完成 / 待驗收

| 項目 | 說明 |
|---|---|
| **Rust 編譯與單元測試** | 本輪禁止 `cargo`。`workspace.rs` 的兩個新測試（`shell_page_assets_match_registry`、`shell_page_asset_names_are_flat`）**仍未執行過**，請在允許的環境跑 `cargo check` / `cargo test`。 |
| **真站驗收** | 禁止部署。Phase 2.3 已把**真實** `dashboard.html`／`switchView()`／六個分頁／手機底部導覽全部納入自動測試（`tools/integration_acceptance.py`，只 mock API），但仍是本機 fixture 站台；正式環境的登入／權限／後端行為仍需人工確認（§5 B）。 |
| **手機寬度／觸控** | 已在 320／390／768／1440 + `is_mobile`/`has_touch` 的 Chromium 驗證（含 `tap()`）；**真機**（iOS Safari／Android Chrome）仍未測。 |
| **bfcache** | 已在真實 dashboard 上驗證「整頁離開 → 上一頁」後 controller 可用、無殘留 outlet、可繼續切分頁（T06）。跨站 bfcache 仍建議人工確認一次。 |
| `preview/` 產物是否入版控 | 目前是產生檔（可重跑 build script）。若團隊習慣把產生檔排除，記得加 `.gitignore`。 |
| 其餘頁面遷移 | 依指示留待 Phase 3+。`routes.json` 已預留欄位；新頁面照 `NAVIGATION_ARCHITECTURE.md` §11 的 6 步做。 |

## 4. 已知風險 / 需要第一個確認的地方

1. **`main[data-tc6-outlet-host] > .protected { display:none }`**：這是「只換內容區」的關鍵。
   若之後 dashboard 改動 `<main>` 的直屬結構（例如多包一層 wrapper），這條會失效，症狀是
   「切到排程頁後舊分頁還留在下面」。改動 `dashboard.html` 的 `<main>` 結構時請一起檢查。
2. ~~`nav.tabs` 上的「點名排程」連結自帶 `location.assign` handler，靠
   `stopImmediatePropagation()` 壓過~~ → **Phase 2.2 已消除**：改走 `openTab()` +
   `canNavigate()`，事件順序不再影響結果。之後新增分頁只要用 `openTab()`。
3. ~~`dashboard.html:1001` 的課表 capture 攔截靠「控制器較早執行」~~ → **Phase 2.3 已消除**：
   dashboard 的 legacy handler 與 `timetable.js` 的 capture handler 都會先問
   `canNavigate()`／`navigate()`，`routes.json` 的 `nativeRedirect` 由控制器送出整頁。
   誰先註冊都一樣（T09 用「legacy handler 被抽掉」的情境驗證過）。
   之後若再新增「其實是整頁導向」的分頁，請在 `routes.json` 補 `nativeRedirect`，
   **不要**在頁面裡自己寫 `location.assign`。
4. **`:scope > [data-tc6-outlet]`**：需要現代瀏覽器（Chrome 88+/Safari 14+），與站上既有 JS
   水準一致；若要支援更舊的瀏覽器需改寫。
5. **standalone 頁面沒有返回連結**：`detection_schedule.html` 的 `#backDashboard` 在 820px 以下
   被隱藏，且 shell chrome 對頂層頁不顯示返回鈕。手機使用者靠底部導覽回首頁。若驗收認為不夠，
   應在 chrome 層統一處理，不要回到各頁自製返回鈕。
6. **`activateHostView()` 以 `#view-<name>.active` 判斷「已經在那一頁」**：這是 dashboard 真正的
   畫面狀態。若之後 dashboard 改掉 `.view.active` 的寫法，這裡會退化成「不再點分頁」。
7. **分頁觸發器 selector `VIEW_TRIGGER`**（`.tab[data-view]`, `button[data-view]`,
   `button[data-switch]`, `[data-switch]`）：新增分頁若用別的標記，控制器不會知道那是分頁。
8. **`tronclass:shell:navigated` 事件**：宿主（例如 `mobile-nav.js`）靠它收尾。
   新增會被「控制器攔截後 stopImmediatePropagation」影響的宿主元件時，記得接這個事件。

## 5. 人工驗收清單（請照順序走）

前置：本輪禁止 `cargo`，所以下面的驗收**不含編譯**；請在允許的環境另外跑
`cargo check` / `cargo test`（`workspace.rs` 有兩個新測試等著被執行）。

### A. 預覽（已自動化，可直接重跑）

```bash
python3 tools/build_navigation_preview.py
python3 tools/preview_server.py --port 8787 &
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/preview_acceptance.py
```

最近一次結果：**16/16 PASS**（A1–A11 + C1–C3）。逐項內容見
`PHASE2.2-ACCEPTANCE.md` §1⑤。想手動操作就開 `http://localhost:8787/`，
對照下列預期：

| # | 操作 | 預期 |
|---|---|---|
| A1 | 開 `/` | 導到 `/admin#overview`，狀態列 `mounted=（宿主）` |
| A2 | 側欄「點名偵測排程」 | URL `/admin/detection-schedule`、Header 不重繪、宿主分頁讓位 |
| A3 | 改「上課前」→ 點側欄「總覽」→ 取消 | 留在排程頁、URL 不變、輸入值還在 |
| A4 | 同上按確定 | 回總覽、頁面 CSS 停用、無殘留 outlet |
| A5 | 上一頁／下一頁 | 回宿主並還原捲動／回排程頁 |
| A6 | 直接開 `/admin/detection-schedule` | standalone boot，資料正常 |
| A7 | 儲存設定 | fixture 回應，訊息更新，dirty 回 clean |
| A8 | factory 404 | 「頁面資源載入失敗」＋重試鈕，放行後成功 |
| A9 | 文件請求中斷 | 「無法載入頁面」＋重試鈕，chrome 仍在 |
| A10 | 文件 401 | 導回入口，不把登入頁掛進 shell |
| A11 | 連點 12 次切換 | 最終狀態一致、無重複節點、無未捕捉例外 |

### B. 真站（本機開發站、非正式環境）

| # | 操作 | 預期 |
|---|---|---|
| B1 | Dashboard 點桌面膠囊列「點名排程」 | 不整頁跳轉，內容區換成排程頁 |
| B2 | 手機寬度點底部導覽／更多表單進排程 | 同上，且底部導覽留在原地 |
| B3 | 排程頁點「雲端硬碟」 | 整頁前往（非 shell 路由），行為與改動前一致 |
| B4 | 停用 cookie 模擬 session 過期後切頁 | 導回登入，不會把登入頁掛進 shell |
| B5 | 觀察後端點名監控 | 切換頁面前後，monitor 沒有重啟、沒有重複啟動（看 log） |

## 6. 下一階段（不要提前開工）

1. Phase 1 收尾：`cargo check`／`cargo test` ＋ 真站 §5 B1–B5 人工驗收通過後，才開始全面遷移。
2. Phase 2：依 inventory 批次遷移其餘站內頁面（每批 3–5 頁，每批都跑
   `node tools/v6_navigation_selftest.mjs`）。
3. Phase 3–7：帳號頁／點名監控／雷達／教材／其餘頁面視覺。
4. Phase 8：全站安全、功能、編譯驗收。

**每次都要更新 `HANDOVER.md`，並保留 `NAVIGATION_ARCHITECTURE.md` 的 §11 新增頁面步驟。**

## 7. 這輪用到的驗證指令（可直接重跑）

```bash
node --check src/adapters/admin_web/static/workspace/navigation.js
node --check src/adapters/admin_web/static/workspace/pages/detection-schedule.js
node tools/v6_navigation_selftest.mjs          # 50 項，全綠

python3 tools/build_navigation_preview.py
python3 tools/preview_server.py --port 8787 &
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/preview_acceptance.py          # 16 項，全綠（真實 Chromium + 正式 CSP）

# Phase 2.3：真實 dashboard 的整合驗收（先起 fixture 站台）
python3 tools/integration_server.py --port 8790 &
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/integration_acceptance.py --base http://127.0.0.1:8790   # 263 項，全綠
```

> 這些都只做靜態分析與本機 HTTP，不編譯、不連網、不動資料。

---

## Phase 3.1 — App Shell 逐頁遷移（3/3 完成，已驗收）

**狀態**：作業截止倒數、學分狀態已完成並通過驗證；學校公告尚未開始。
管理總覽、共用 Router、Header／Sidebar／手機底部導覽、CSP 全部未改動。

### 已遷移頁面

| 頁面 | 產物 | 驗證 |
| --- | --- | --- |
| 作業截止倒數 `/admin/homework` | `homework.html`（6,102 B 薄殼）、`workspace/pages/homework.{css,js}` | 34/34 |
| 學分狀態 `/admin/credits` | `credits.html`（4,822 B）、`workspace/pages/credits.{css,js}` | 34/34 |

當時既有的三套測試全綠（整合 187、靜態 50、瀏覽器 16）；Phase 3.2 之後的現況見文末。
`cargo check`／`cargo test` 本輪未執行（禁跑 Rust）。

### 新增的工具（可重跑，不必手改產物）

* `tools/migrate_shell_page.py --page homework|credits|bulletins [--check]`
  逐頁設定：`scope_host` / `root_sel` / `content_root(_new)` / `js_file` / `main_class`，
  外加 `PAGE_HTML_POST` / `PAGE_CSS_POST` / `PAGE_JS_POST` 後處理掛鉤。
  內建規則：`SHELL_INNER_MAIN_V1`（內容區 `<main>` 降級成 `<div>`）、
  `ROOT_NO_PAINT_V1`（頁面 `body` 底色不塗到 outlet）、`DYNAMIC_NODES_V1`
  （`q()` root 優先、找不到退回 document，供頁面自己建立的 modal／toast 使用）。
* `tools/verify_shell_page.py --page <id>`：桌機＋手機各 17 項檢查（E1–E15），
  任何無法驗證的項目一律記 FAIL，不記 SKIP。
* `tools/shoot_page.py --page <id>`：每頁三張截圖（桌機 shell／桌機直開／手機 shell）。

### 遷移一頁的標準流程（補充 NAVIGATION_ARCHITECTURE.md §11）

1. 先確認真實路由與原始碼，備份原檔。
2. 在 `PAGES_CFG` 加設定 → `python3 tools/migrate_shell_page.py --page <id>`。
3. `node --check` 產出的 factory；確認沒有自我遞迴的 `q()`、IIFE 已剝除、
   `label` 相關元素沒有落在內容區外。
4. `routes.json` 設 `shell:true` + `factory` + `styles`；`workspace.rs` 兩個白名單加入檔案。
5. fixture（`tools/integration_server.py`）補頁面路由與 API 假資料，重啟服務。
6. `python3 tools/verify_shell_page.py --page <id>` 全綠 → `tools/shoot_page.py`。
7. 跑整合／靜態／瀏覽器三套回歸（現為 263／50／16），確認沒有退步。

### 待辦

* **學校公告 `/admin/bulletins`**：`bulletins.html` 80 KB／1,476 行，JS 用 `alert()`、
  讀取面板的 markup 在 `.wrap` 之外，遷移時要一併處理（詳見 `PHASE3.1-PROGRESS.md`）。
* **既有缺陷待決**：`detection_schedule.html` 的 `#before`／`#after` 被 DOMPurify
  的 DOM-clobbering 保護移除，造成離開該頁必跳「尚未儲存變更」。屬已鎖定的 2.3 範圍，
  修法很小（改 id 名稱＋同步 JS），需確認後才動。
* 三頁都完成後才出最終版 ZIP／`changes.diff`／驗收報告。

## Phase 3.1 收尾（三頁完成）

- 已遷移：`/admin/homework`、`/admin/credits`、`/admin/bulletins`（`routes.json` shell:true + `workspace.rs` 的 `PAGE_SCRIPTS`/`PAGE_STYLES` 皆已登記）。
- 重新產生頁面：`python3 tools/migrate_shell_page.py --page <id>`（原始檔覆蓋前先從 `/tmp/orig/` 取回；`PAGE_HTML_POST_FN` 可掛頁面專屬後處理，公告頁的工具列搬移就是一例）。
- 新增頁面時的檢查：`q()` 只能落在 `[data-workspace-content]` 內；頁面專屬控制項不可留在 `<header class="top">`；`alert()` 一律改成頁面內的訊息節點。
- 測試現況（Phase 3.2 結束時）：頁面驗證 40×3、整合 263、靜態 50、瀏覽器 16；Rust 未執行。

## Phase 3.2 收尾（五頁完成）

已遷移（`shell=true`，`PAGE_SCRIPTS`／`PAGE_STYLES` 已登記）：
`/admin/settings`、`/admin/notifications`、`/admin/devices`、`/admin/rest-days`、`/admin/update-times`。

### 遷移工具新增的三個鉤子（`tools/migrate_shell_page.py`）

| 鉤子 | 時機 | 用途 |
|---|---|---|
| `PAGE_HTML_PRE_FN` | 抽出 style／script **之後**、標記內容區**之前** | 搬動內容區外的必要節點（休息日的 `#daySheet`、更新時間的 `#refreshBtn`） |
| `PAGE_HTML_POST_FN` | 標記內容區之後 | 把 header 內被 JS 引用的控制項搬進內容區工具列（公告頁） |
| `PAGE_CSS_APPEND` | CSS 範圍化之後 | 追加已自帶頁面範圍的規則（對話框樣式、宿主樣式覆寫） |

設定檔還多了兩個欄位：`js_concat`（多段 inline script 併入同一 factory）與
`content_root_end: "__SHELL_TAIL__"`（內容區收在 `.shell` 收尾的 `</div>`）。

### 進入 shell 之後才會出現的四類問題（新增頁面必查）

1. **節點查詢**：只用 factory 提供的 `q()`（root → ownLayer，沒有 document fallback）。
   動態 id 可能是空字串，不要自己組 `'#' + id`。
2. **header 內的節點**：`<header class="top">` 不會被匯入 shell，被 JS 引用的控制項
   必須靠 `PAGE_HTML_PRE_FN`／`PAGE_HTML_POST_FN` 搬進內容區。
3. **原生對話框**：不要用 `alert()`／`confirm()`；用頁面自己的節點（`ownLayer`），
   卸載時要 resolve 掉（見 `devices.js` 的 `askOwnConfirm`）。
4. **hash 錨點**：頁面內部用 `#anchor` 切換時，`location.hash = …` 會觸發宿主 router；
   照 `SHELL_HASH_RAIL_V1` 用 `history.replaceState` ＋ 自行派發 `hashchange`。

### 生命週期

- 計時器一律在 `clearLifecycle()` 收掉（`update-times` 的 30 秒自動更新是範例）。
- `MutationObserver`／監聽器要掛 `ctx.signal`，`dispose` 時補一次手動清理。
- `dirty()` 只回報「真的還沒送出的變更」；即時套用的設定（主題、字級）不算。
  沒有儲存鈕的頁面要明確回 `false` 並寫註解說明原因。

### 測試現況（本輪結束時）

頁面驗證 8 頁：homework／credits／bulletins 各 **40/40**、settings **46/46**、
notifications **46/46**、devices **44/44**、rest-days **42/42**、update-times **40/40**（合計 338）；
整合 **263/263**、靜態 **50/50**、瀏覽器 **16/16**；累積 **667 條**。
`cargo check`／`cargo test` **未執行**（本輪禁跑 Rust）。
新增入口鏈測試：通知／裝置／休息日／更新時間的 shell 入口是「設定頁 → 分類卡片」，
`verify_shell_page.py` 與 `shoot_page.py` 都走這條路徑。

---

## Phase 3.4 收尾狀態（定稿，2026-12-26）

- **20 條 shell 路由全部通過**：`files 57`、`ai 57`、`detection-schedule 51`、`timetable 46`、
  `suspensions 55`、`settings 49`、`notifications 48`、`devices 46`、`rest-days 44`、
  `update-times 42`、`blacklist 45`、`activity 43`、`shares 45`、`logs 41`、`health 45`、
  `radar 43`、`radar-input 41`、`homework 43`、`credits 43`、`bulletins 43` → **927/927**。
- 其他套件：`tool_regression 92/92`、`integration 263/263`、`preview 16/16`、
  靜態契約 `v6_navigation_selftest 50/50`。**合計 1348 條全數通過。**
- AI 取消流程（AI_RUN_TOKEN_V1）：run token＋單一 `finishRun()` 收尾、停止立即生效、
  舊 run 不干擾新 run、離頁會停輪詢並還原 UI。E7c／E7d／E7e／E7f／E7g／E7h 全部通過。
- homework fixture 改為相對時間（緊急／遠期／已過期三種狀態固定存在），未改產品邏輯。
- 手機入口只認真實 `tap()`；`shares`／`logs`／`health`／`radar-input` 已補入口。
- **限制**：Rust（`workspace.rs` 白名單）只改原始碼、未編譯；未部署；`dashboard` 屬 host 頁不在 shell 清單。
- 過程文件 `PHASE3.4-PLAN.md`、`WIP-logshealth.md` 已標記過時，正式狀態見 `PHASE3.4-ACCEPTANCE.md`。

---

## Phase 3.5 收尾狀態（視覺完整性修復，2026-12-26／27）

- **全量回歸 1348／1348**（shell 927、tool 92、integration 263、preview 16、selftest 50）＋
  **視覺完整性 742／742**（20 頁 × 桌機/手機 × 淺色/深色）。明細見 `PHASE3.5-ACCEPTANCE.md`。
- 三個根因（全部是遷移造成，非設計變更）：
  1. **AI 頁**：scoper 兩個 bug（註解併進選擇器、`:root:not()` 複合選擇器）＋ 外部 `opencode.css`
     未納入遷移；已修並補 `AI_SHELL_FIT_V1`。
  2. **DOC_PREFIX_ORDER_V1**：`[scope] html/body/:root` 這種永不命中的順序；`migrate_shell_page.py`
     新增 `normalise_doc_prefixes()`，`refresh_page_css.py` 已重建 8 頁 CSS。dangling 只剩 bulletins 1／
     credits 1／files 7（後者為登入態保護規則，良性）。
  3. **SHELL_MAIN_BLEED_V1（本輪新發現）**：宿主用裸 `main`／`body.logged-in main`（`!important`）
     排自己的內容容器，掛載後命中頁面自己的 `<main>`，把 260px rail 留白與 `align-items:stretch`
     灌進 settings／credits／logs／blacklist／activity／notifications／suspensions／timetable／health。
     已把宿主那幾組選擇器收斂成 `body > main`（宿主與 standalone 都是 body 直接子節點 → 渲染不變，
     outlet 內的頁面 main 不再命中），**未新增任何 `!important`**；改動 `theme.css`、
     `dashboard.html`(inline)、`css/dashboard.css`、`css/dashboard-late-fixes.css`。
- 本輪也發現 `settings／notifications／devices／homework／credits／update-times` 的 JS 被未修補版覆蓋
  （dirty 追蹤、頁面自有 confirm、timer 清理、5 分鐘自動刷新），已由 Phase 3.4 交付快照還原並複驗。
- 新增工具：`tools/visual_parity.py`（視覺完整性回歸）、`tools/layout_bleed_probe.py`（版面外洩探測）。
- 交付物：`deliverables/phase3.5/shots/`（80 張視窗截圖＋80 張 standalone↔shell 對照＋4 張總覽＋2 張修復前後）、
  `deliverables/phase3.5/visual/`（含內容區裁切圖）、`diffs/phase3.5-*.diff`、
  `tronclass-v6-phase3.5-deliverables.zip`。
- **限制**：Rust 一律未執行（`cargo check`／`cargo test`／`rustc`）；未 Docker build、未部署；
  Router／管理總覽版面／CSP／後端業務邏輯均未改動。

---

## Phase 4.1 收尾狀態（教材雲端硬碟視覺優化，2026-12-27）

- 只改 `workspace/pages/files.css`（＋1,064 行 diff），**未新增任何 `!important`**；`files.js`／`files.html`
  DOM／外殼／其他 19 頁全部未動。
- 版面：側欄（原 `position:fixed` 蓋住內容）改 236px sticky 卡片；`.main` 改成
  `side / actions / content` 三段 grid；工具列拆成「搜尋＋回總覽／重新整理」與「筆數＋ⓘ＋排序＋檢視切換」兩列。
- 視覺：建立本頁 token`--f-*`（讀 DS `--tc6-*`，舊 `--surface/--violet` 不再參與）→ 統一字級（24/13.5/13/11.5）、
  間距（4/8/12/16/20）、圓角（18/14/10）、按鈕（38px、10px 圓角）、檔案類型磚（46×56）、狀態與選單一致；
  深色另給一組 token。手機改為明確 3 欄列並隱藏頁面自己的 `#mobilebar`（避免與 shell 導覽重疊）。
- 極簡文字（DS §13）：WebDAV 常駐說明收進 ⓘ、移除重複筆數與 chip、根目錄單層麵包屑隱藏、修改時間收 tooltip。
- 舊規則改寫 8 條（桌前固定側欄、`.content` 寬度、`.toolbar` 的 `display:none/contents !important`、
  固定 3／4 欄、舊紫色主鈕、手機卡片模板、`.file-head` 手機 `display`），全部寫進
  `deliverables/phase4.1/diffs/files.css.diff`。
- 測試：`verify_shell_page --page files` **57/57**、`visual_parity --page files` **40/40**、
  靜態契約 **50/50**；互動預覽自測（搜尋／排序／檢視切換／⋯ 選單／深色）零 pageerror。
  依指示未重跑全站 1348。
- 已知問題：standalone 舊版（直接開 `/admin/files`）維持原本破版（Phase 3.5 已記錄，非本輪造成）；
  手機的區塊小標題沿用舊規則隱藏；排序控制只在檔案列右側。
- 交付：`deliverables/phase4.1/`（前後截圖 8、比較圖 4、standalone 2、互動預覽 1、CSS diff、視覺報告）；
  另補回定稿 `DESIGN_SYSTEM.md`（工作區根目錄與 `tronclass_panel/`），並修正 Phase 3.5 交付文件的 ZIP 檔案數量
  （528 → 849 項）。

---

## Phase 4.1.1 收尾狀態（教材雲端硬碟，2026-12-27）

- **standalone 破版真因**：`--rail`／`--gutter`／`--violet` 只掛在 `body[data-section=files]`，直接開
  `/admin/files` 時三組變數失效 → 側欄 fixed 壓住內容、主鈕透明。已在 `body[data-tc6-page="files"]` 補回，
  並改用 `grid-template-columns: var(--rail) minmax(0,1fr)` 明確指定三塊位置。
- **矩形底色真因**：`[data-tc6-page="files"]::before` 的 `position:fixed` 被外殼容器侷限成 outlet 大小的方塊。
  外殼模式改 `content:none`，底色交給全站光暈；粒子層透明度 0.5。像素取樣確認邊界無色差。
- **返回操作統一**：`#sidebarDashboardLink`／`#contentHeadBackDashboard`／`.mobilebar #mDriveHome` 本頁不顯示，
  桌機只留「回總覽」、手機只留「上一層」。
- **檔案圖示**：改為分型 SVG（PDF/DOC/DOCX/XLS/PPT/TXT/圖/壓縮/音/影 九組，含型別色與型別字），
  `data-type` 以 `^=` 前綴比對，`thumb` 44×54（手機 34×42）。
- **手機檢視切換**：三個成因——`theme.css` 手機隱藏 `.view-toggle`、強制 `.list-table{display:table}`、
  `files.js` 用 `matchMedia(max-width:820px)` 強制格狀。已各自做最小改動（`theme.css` `!important` 745→744、
  `files.css` 673→673 未新增、`files.js` 一行改為尊重 `view`）。
- **CSS 清理**：刪除重複的 `.file-thumb-ph` 尺寸宣告、與新功能衝突的手機 `.list-table` 隱藏規則、
  失效的 `.list-table .drive-menu` 樣式。
- 測試：`verify_shell_page --page files` **57/57**、`visual_parity --page files` **40/40**、
  靜態契約 **50/50**、互動預覽自測零 pageerror；未重跑全站 1348。
- 已知問題：手機清單列只留「下載／預覽」（其餘操作在格狀卡片 ⋯ 選單）；standalone 仍為舊版視覺（僅修破版）。
- 交付：`deliverables/phase4.1.1/`（截圖 14、預覽 1、diff 3、視覺報告）＋ `PHASE4.1.1-ACCEPTANCE.md`。

### Phase 4.1.1 交付資訊（已鎖定）
- ZIP：`tronclass-v6-phase4.1.1-deliverables.zip`，4.3 MB，**43 個檔案**（＋8 目錄項＝51 條目），
  內含 `SHA256SUMS` 42 筆；SHA-256 `645c45ec50c954febba373b70691dd9ec0eb0d750b9fcfab370da2e31221409a`。
- 更正：先前的「42 個檔案」應為 43（42 筆雜湊＋`SHA256SUMS` 自身）。
- Phase 4.1.1 成果自此鎖定，不再變更；後續頁面（Phase 4.2 起）不得回改本頁已定稿樣式。

---

## Phase 4.2 收尾狀態（雷達點名／輸入頁，2026-12-27）

- **範圍**：只改 `workspace/pages/radar.css`、`workspace/pages/radar-input.css`，並刪除 `theme.css` 內屬本頁的 legacy 覆寫；
  `radar.js`／`radar-input.js` 一行未動（點名／掃碼／授權／計時器／請求取消／自動恢復行為不變）。
- **宿主 CSS 汙染（真因，皆有對照實驗）**
  1. `theme.css` `body[data-section=radar] #mainGrid{1.15fr 1fr}`、`html body #mainGrid{1fr 1.1fr}`、`#mainGrid .card/h2/.hint`、
     `#mainGrid .stat*`、`#mainGrid .item/.empty/.coord` → 全部刪除（原位置留 `RADAR_LEGACY_RETIRED_V1` 註解）。
     停用 `theme.css` 量測：`521.891/574.109px` → `648.641/447.359px`。
  2. **`dashboard.css` 有全域 `table{min-width:900px}`** → 送出紀錄表格在卡片內橫向捲動。本頁 `table` 補 `min-width:0` 復位；
     同時把 `radar.css` 舊的 `.tbl-wrap table{table-layout:auto}` 就地改成 `fixed`（auto 會被 `th` 的固定寬加總成 900px）。
     結果 `.tbl-wrap` `607/607`，不再捲動。
  3. `theme.css` `.view.active,.panel,.stat,.card,.item{animation:v47-fadeUp .35s both}`＋頁面輪詢重繪 → 清單每次重繪重播淡入，
     看起來像「文字消失」。本頁 `.item/.stat{animation:none}`。
- **視覺**：DS-1.2 token；卡片 14px 圓角 `18px 20px`；標題 15px/650；說明降 12px 並隱藏重複說明；按鈕 36px 高；
  輸入 38px＋`color-mix` 焦點光環；`.badge` 改成「圓點＋文字」膠囊（`ok/bad/warn/info/live`，`live` 呼吸點，reduced-motion 停用）；
  統計磚成功綠／失敗紅；`.empty` 淡底實線框；`radar-input` 頁首去漸層改平面卡片。
- **返回操作統一**：`radar` 只留 `#dashBtn 回總覽`；`radar-input` 在外殼隱藏 `#backRadar`（獨立開啟仍保留），
  外殼只留左上導覽列一顆返回。
- **計數**：`!important` 未新增 —— `theme.css` 744→744、`radar.css` 3→3、`radar-input.css` 1→1。
- **測試**：`verify_shell_page --page radar` **43/43**、`--page radar-input` **41/41**、`visual_parity --page radar` **36/36**
  （三者皆與修改前基線相同）；互動預覽自測零 pageerror；未重跑全站 1348。
- **殘留可接受**：fixture 缺欄位（學校下拉空白、送出者空白、手機紀錄列 `#undefined`）；右欄比左欄高；standalone `/admin/radar` 無側欄（既有）。
- **交付**：`deliverables/phase4.2/{shots,preview,diffs,tests}`＋`PHASE4.2-ACCEPTANCE.md`＋
  `tronclass-v6-phase4.2-deliverables.zip`（3.2 MB，**31 個檔案**＋7 目錄項＝38 條目，`SHA256SUMS` 30 筆；
  ZIP 自身 SHA-256 見包外 `deliverables/phase4.2/ZIP-SHA256.txt`）。
- **狀態：Phase 4.2 完成，等待確認，不進入 Phase 4.3。**

---

## Phase 4.2.1 收尾狀態（雷達點名／輸入，2026-12-27）

- **fixture 補齊**（`tools/integration_server.py`）：`FIXTURE_RADAR` 補 `providers`／`summary`／`accounts[].last`／
  `history[].timestamp,rollcall_id,user_name`／`config` 的座標與精度欄位；`FIXTURE_RADAR_INPUT` 補
  `known_coords`／`effective_coords`／`live`（含 `submitted_point`、`last_error`）／`history`。
- **缺欄位防護**（只動顯示層）：`radar.js` 新增 `isNum()`／`fmtId()`，`fmtCoord()` 缺值回 `—`（原本印 `NaN`）、
  手機歷史卡片點名欄不再輸出 `#undefined`；`radar-input.js` 同樣加 `fmtCoord()`／`fmtId()` 防護；
  七種狀態下 `innerText` 的 `undefined|null|NaN` 命中數 0。
- **真資料排版修正**：電腦版時間改 24 小時制短格式；表格欄寬 118/96/116/60/124/auto＋字級 12.5px；
  舊 `nowrap` 只留結果欄（原本壓到「送出者」）；`[FIXTURE]` 不再從中間斷行；座標列 grid 改
  `26px minmax(0,1fr) minmax(0,1fr) auto` 讓六位小數完整顯示；`.tag` 不再壓到按鈕；訊息欄降為次要色＋2 行；
  radar-input 表格改 `table-layout:fixed`＋欄寬 96/auto/168/66/78/66，「已加入／裝置定位」不再折行。
- **測試（全部重跑）**：稽核 `tools/radar_421_audit.py` **86/86**（七狀態×兩頁、standalone 桌機／手機、
  輪詢不閃爍／不重複計時器、網路異常可重試恢復）；`visual_parity` radar **36/36**、radar-input **36/36**；
  `v6_navigation_selftest` **50/50**；`verify_shell_page` radar 43/43、radar-input 41/41、files 57/57、
  detection-schedule 51/51、settings 49/49、shares 45/45、devices 46/46。
- **計數**：`!important` 未新增 —— `theme.css` 744、`radar.css` 3、`radar-input.css` 1（本輪 `theme.css` 未再變更）。
- **已知限制**：`/admin/radar-input` 在整合伺服器是 FIXTURE 佔位頁，standalone 驗收須開
  `/admin/static/radar_input.html`；手機雷達頁歷史 8 筆、右欄高於左欄為既有設計；訊息欄與座標欄內容重複（後端字串）。
- **交付**：`deliverables/phase4.2.1/{shots,preview,diffs,tests,source}`＋`PHASE4.2.1-ACCEPTANCE.md`＋
  `tronclass-v6-phase4.2.1-deliverables.zip`（檔數／SHA-256 見 `deliverables/phase4.2.1/ZIP-SHA256.txt`）。
- **狀態：Phase 4.2.1 完成，等待確認，不進入 Phase 4.3。**

---

## Phase 4.3 收尾狀態（`/admin/ai` AI 助理視覺優化，2026-12-27）

- **只動這一頁**：`pages/ai.css` 1623 → 1675 行。刪掉檔頭 `@media(max-width:700px)` 舊覆寫、清掉 **158 條**
  與 `opencode.css` 重複的舊視覺規則、刪掉重複的 `.tc6-outlet` 估高規則與失效的 `main:has()` 覆寫；
  token 區換成 **DS-1.2**（淺色預設＋`prefers-color-scheme` 與 `html[data-theme="dark"]` 雙掛載，
  新增 `--ai-thread-max:760px`、`--ai-code-bg/--ai-code-border/--ai-code-text`）；檔尾新增約 716 行
  「Phase 4.3 DS-1.2 元件層」。
- **版面三修**：① 高度不再用 `calc(100dvh - var(--tc6-header-h) * 2)` 猜，改
  `--ai-top:140px`（手機 137）／`--ai-bottom:0`（手機 `74px + safe-area`）／
  `--ai-pad-bottom:48px`（手機 132）＋`margin-bottom:calc(-1 * var(--ai-pad-bottom))` 吃掉宿主 main 的
  `!important` 底部內距 → 文件可捲動高 **1000／844 = 視窗高**（原本 1048／902），不再雙重捲動；
  ② 側欄解除宿主 `html[data-tc6-shell] aside.sidebar{position:sticky}`（用更高特異度），
  左欄 328px → **860px** 撐滿；③ 宿主 `:is(.empty,.empty-state){background:var(--tc-layer)!important}`
  造成的灰卡，以 `.empty-state{--tc-layer:transparent}` 解除（不新增 `!important`）。
- **手機**：390px 時「漢堡＋標題＋模型＋兩顆工具鍵」擠成一排會把標題壓成「新…」→ 標題列改**兩排**；
  輸入框底距改 `74px + safe-area`（導覽高 60＋離底 10＋呼吸 4），輸入框底 770 / 導覽頂 774，**不再被遮**；
  虛擬鍵盤模擬（視窗高 620）下輸入框仍在可視範圍。
- **視覺**：對話串置中限寬 760px；使用者訊息右對齊淡紫氣泡、助理訊息無氣泡靠標題／內文分層；
  程式碼單卡（語言標籤＋複製鍵＋內容）；Markdown 清單恢復 `decimal/disc` 標記與次要色 `::marker`；
  `.app/.app-body/.chat-panel/.tc6-outlet` 改透明，由外殼提供底色（無色差）；空狀態去卡。
- **JS 兩處小修**：`composer.js` 初始化 `autoGrow()` 後補一次 `requestAnimationFrame`（宿主裸
  `textarea{min-height:160px}` 讓輸入框一開始變 160px 高）；`opencode.js` 的 `__TC6_AI_CLEANUP`
  在 abort 監聽器之前送一次 `keepalive` 的 `POST /abort`（**離頁＝取消**，後端不再跑完）。
- **補驗（追加）**：① 手機虛擬鍵盤 —— `ai.html` viewport 加 `interactive-widget=resizes-content`，
  `opencode.js` 以 `visualViewport` 切 `body.ai-kb-open`，`ai.css` 於 ≤820px 把 `--ai-bottom`
  換成 `8px + safe-area`（不再保留被鍵盤蓋住的 74px）；390×620 下輸入框底距視窗底 **8px**。
  ② 後端取消結果 —— 停止後 `chat/status` 轉 `failed/code=aborted`，取消後再送出後端回到 `running`，
  離頁時 `keepalive POST /abort` 也讓後端轉 `aborted`、輪詢 1.2 秒內停止增加。
- **測試**：新增 `tools/ai_43_audit.py`（樣式現況／版面／互動／動效／虛擬鍵盤）**111/111**；
  `verify_shell_page --page ai` **57/57**、`visual_parity --page ai` **54/54**（皆與基線相同）；
  互動預覽零 pageerror；截圖 5 before ＋ 8 after。
- **fixture**：`integration_server.py` 新增 `AI_POLLS／AI_DONE／FIXTURE_AI_REPLY` 與
  `/__fixture/ai-done?after=N`，讓「正常完成」可測；**預設仍永遠 running**，不影響既有腳本。
- **計數**：`!important` 未新增 —— `ai.css` 7 條宣告（6 行）不變、`opencode.css` 未改動（7 條宣告／5 行）。
- **需連動**：`--ai-top:140px／137px` 是外殼高度快照（topbar 76／63＋14、摘要列 44、main 上內距 20／16），
  外殼若改高度要同步這兩個值。
- **交付**：`deliverables/phase4.3/{docs,diffs,shots,tests,preview,source}`＋`PHASE4.3-ACCEPTANCE.md`＋
  `tronclass-v6-phase4.3-deliverables.zip`（**39 檔／45 條目／3.29 MB**；`SHA256SUMS` 39 筆解壓驗證全 OK；
  ZIP 自身 SHA-256 見包外 `deliverables/phase4.3/ZIP-SHA256.txt`）。
- **狀態：Phase 4.3 完成，等待確認，不進入 Phase 4.4。**

---

## Phase 4.4 收尾狀態（課表／作業截止倒數／學分狀態／學校公告，2026-12-27）

- **課表**：修掉「進頁就 `Cannot set properties of null` → 整張表空白」的外殼相容 bug（`timetable.js`
  只在節點存在時才寫 `#brandSub`／`#meLink`）；fixture 補齊 `weekday／period_start／period_end／start_time`
  與 5 門課；表格上方重複的「課表」標題移除；節次欄 `.n/.t` 由白字改 DS-1.2 文字色（舊規則給深色節次欄用，
  淺色下等於隱形）；空格去框、課堂改淡紫卡；手機改淡紫 hero；頁面舊變數（`--bg/--card/--primary/--ink/…`）全部對映 DS-1.2，
  深色以「屬性重複一次」提高特異度覆寫（**不新增 `!important`**）。
- **作業**：繳交概況四條長列 → 四格指標（26px 數字、urgent/warn/info/good 配色，手機 2×2）；篩選收成單一工具列卡片；
  卡片統一邊框／圓角／陰影，meta 小字降階，底部狀態字改次要色。
- **學分**：頁首長說明限 2 行；桌機不再重複頁名（手機 `.page-head` 是橫向排版，不能用同一招，已在 `min-width:821px` 限定）；
  大數字＋8px 進度條＋五格指標（手機 2×2）；右側補充說明限 2 行。
- **公告**：工具列計數靠左、動作靠右；篩選 chips 收成卡片；卡片重複日期只留一處；內文限 3 行；動作鈕縮成 30px 膠囊。
- **測試**：`verify_shell_page` 四頁 **46/46、43/43、43/43、43/43**（與基線相同）；`visual_parity` 四頁皆 **36/36**；
  新增 `tools/phase44_audit.py` **110/110**（32 組合：無 pageerror／無水平溢出／主要內容已渲染／無 <10px 文字／頁名不重複／深淺底正確，
  另含「本輪新增 `!important`＝0」等樣式檢查）。
- **計數**：本輪追加區 `!important` **0 條**（`timetable` 360、`homework` 118、`credits` 15、`bulletins` 18 條皆為原檔既有）。
- **需連動**：`timetable.css` 深色變數被舊規則以 `!important` 釘住，本輪只改淺色與元件色；未來若重寫該檔變數段可一併收斂。
- **交付**：`deliverables/phase4.4/{docs,diffs,shots,tests,preview,source}`＋`PHASE4.4-ACCEPTANCE.md`＋
  `tronclass-v6-phase4.4-deliverables.zip`（**62 檔／68 條目／7.14 MB**；`SHA256SUMS` 60 筆解壓驗證全 OK；
  ZIP 自身 SHA-256 見包外 `deliverables/phase4.4/ZIP-SHA256.txt`）。
- **收尾（追加）**：① 課表深色**就地換值**統一 DS-1.2（變數組與寫死的中間色；`--tc-paper` 指到卡片色以穿過宿主的
  `background:var(--tc-paper)!important`），並移除稍早那段重複覆寫；② 手機學分頁去重複標題（隱藏 `h1` ＋ `.sync-row`
  釘回整列，390×844 實測同步列 350px、無溢出）；③ 新增 `tools/phase44_stress.py` 與 fixture 壓力開關
  `/__fixture/stress?page=&mode=full|empty`（滿課表 18 門含 60 字長課名、24 筆作業、10 則公告含長內文、30 筆學分、各頁空資料），
  **82/82 通過**。收尾後重跑：`verify_shell_page` 46/46、43/43、43/43、43/43；`visual_parity` 四頁皆 36/36；
  `phase44_audit` **110/110**；`phase44_stress` **82/82**。
- **狀態：Phase 4.4 完成並鎖定。**

---

## Phase 4.5 — 設定／管理頁 DS-1.2 對齊（2026-12-27）

- **範圍**：`routes.json` 盤點後剩下的 **12 個設定／管理頁**（shares、detection-schedule、settings、notifications、
  devices、rest-days、update-times、health、logs、activity、blacklist、suspensions）。已鎖定頁面一律未動。
- **做法**：一支共用對齊層 `tools/phase45_layer.tpl.css`，由 `tools/phase45_align.py` 追加到每頁 CSS 檔尾
  （顏色變數、外殼 `--tc-*`／`--tc6-*` 對映、頁底與 ambient 光暈、標題層級、面板、工具列、表格、按鈕、表單、
  狀態籤、空狀態、手機配置）。全部用**提高特異性**處理，**沒有新增 `!important`**。
  `tools/phase45_trim.py` 會用真實 DOM 把「這頁沒命中」的選擇器剪掉，避免死規則稀釋視覺指標。
- **清理**：刪除 `health`／`logs`／`activity` 的 `DARK_MIRROR_V1`（4 段 `!important` 深色補丁）。
  12 頁 `!important` 合計 **395 → 338**。
- **測試工具修正（重要）**：`tools/integration_server.py` 過去沒有注入 `tron-auth-ok`／`dash-auth-ok`，
  導致 `logs`／`health`／`activity` 在 fixture 站其實是 `visibility:hidden`（DOM 檢查會過、畫面是空白的）。
  現已與 `pages.rs::auth_attrs` 一致，之後所有截圖與量測才可信。
- **測試**：`verify_shell_page` **554/554**；`visual_parity` **432/432**（每頁 36 項）；
  新增 `tools/phase45_audit.py` **505/520（97.1%）**，15 項殘留已列管於 `PHASE4.5-ACCEPTANCE.md` §4
  （集中在外殼／`mobile-navigation.css` 更高特異性的手機頁底色，以及未走頁面 CSS 管線的 `health`）。
- **狀態：Phase 4.5 完成並交付；未進入 Phase 4.6。**

---

## Phase 4.6 — 全站 UI 一致性、CSS 收斂與最終視覺驗收（2026-12-26）

- **範圍**：Phase 4.5 遺留的 15 項稽核失敗、`health` 頁 DS-1.2 接入、`routes.json` 55 條路由覆蓋矩陣、
  12 頁（含 health）樣式收斂。已鎖定頁面（files／ai／radar／radar-input／timetable／homework／bulletins／credits）**未改色**。
- **最大結構性改動**：新增全站唯一色票層 `static/workspace/workspace.css` 的 `--ds-*`（19 個 token，淺／深各一份）。
  12 個子頁原本各自複製 4 段相同色票（44 段、396 條宣告），現在每頁檔尾只剩 **1 行**對映，深色由 token 自己切。
  同一層把 `theme.css` 的 `--tc-bg/--tc-paper/--tc-layer/--tc-text/--tc-muted/--tc-line` 對映到 DS 值 ——
  因為 `theme.css` 還有幾條 `background:var(--tc-*)!important` 的全域規則（body 底色／卡片／表頭），
  不對映的話深色模式與「JS 尚未寫 `data-theme` 的第一幀」會拿到淺色值。**只做值對映，沒有新增 `!important`。**
- **health**：HTML 標籤不匹配修好（`div.shell[data-workspace-content] > main.card`）、CSS 從 131 行降到 73 行
  （舊殼死規則全刪）、`!important` 32 → 2、色票改 `--ds-*`、補狀態列、光暈掛 `.shell`；
  `theme.css` 兩條 health 專屬 hack（`…:has(#go)`）移回頁面 CSS。
- **共用樣式表**：`theme.css` 的 `th` 底色改 `var(--ds-layer, var(--soft))`（舊介面自動退回）；
  `mobile-navigation.css` 手機版的 9 個硬寫色值改吃 `--ds-*`（原本會讓 settings／blacklist／suspensions 手機頁底色偏色）。
- **測試（全部重跑）**：`phase45_audit` **528/528**（原 505/520，且 health 已解除表面色豁免）、
  `visual_parity` **432/432**、`verify_shell_page` **12 頁全 PASS**、`integration_acceptance` **263/263**、
  `phase46_routes_matrix` **55/55**、`layout_bleed_probe` 無出血。
- **CSS 統計**：12 頁位元組 −12,188、規則 −60、`!important` **364 → 312**、硬寫色值 **1,531 → 1,116**、
  `var(--ds-*)` 0 → 161。
- **未完成／列管**：另有 8 個 `shell: true` 頁面（Phase 4.1–4.3 鎖定視覺）沒有 DS-1.2 對齊，
  20 頁擴充稽核為 822/880，差異逐條列在 `PHASE4.6-ACCEPTANCE.md` §5.1，**待確認是否納入下一階段**。
  `cargo build`／`cargo test` 於沙箱 BLOCKED（本次未動 Rust）。Phase 4.6 修改尚未 commit。
- **狀態：Phase 4.6 驗收資料已備齊並停下等待確認；未進入 Phase 5。**

## Phase 4.6.1 — 全站 DS-1.2 統一（收尾狀態）

**分支** `feat/ui-ds12-final`（base `6e4f7c1`，checkpoint `deb9908` + 本輪 commit）。未 push、未 merge、未進 Phase 5。

### 這一輪做了什麼
8 個頁面（`files`／`ai`／`radar`／`radar-input`／`timetable`／`homework`／`bulletins`／`credits`）
的色票全部改指 `workspace.css` 的 `--ds-*`，深色不再各抄一份（只留 `color-scheme`），
補上與其他 12 頁相同的背景光暈；`theme.css` 三處全域 `background:` 簡寫改 `background-color:`（避免清掉光暈）。
版面、元件造型、動畫、互動未動；`!important` 淨減 8 條；Rust／API／權限／CSP／業務邏輯零修改。

### 接手時先看
1. `PHASE4.6.1-ACCEPTANCE.md`（驗收數字、逐頁處理、工具調整揭露）。
2. `DESIGN_SYSTEM.md` §18（色票層規則：頁面只可 `var(--ds-*)`、不得宣告 `--ds-*`、光暈選擇器要含 `:has()`）。
3. `reports/phase4.6.1/`（前後截圖 168 張、preview、stats、routes、tests、diff）。

### 環境注意事項（踩過）
- **fixture 要定期重啟**：`tools/integration_server.py` 的作業測資是「相對現在」產生（30 分鐘內到期／9 天後／3 天前過期），
  伺服器連續跑超過約半小時後「30 分鐘內到期」那筆會變逾期，`verify_shell_page --page homework` 會掉 3 項（E6 倒數／E7a 篩選）。
  `bash tools/_srv_restart.sh` 後即恢復 43/43。**這不是 CSS 或程式碼問題。**
- `phase45_audit.py` 的頁面 URL 由 `routes.json` 決定，`radar-input` 的網址是 `/admin/radar/input`。
- `verify_shell_page --page dashboard` 一直是 0/3（宿主頁沒有 `data-tc6-outlet`），由 navigation selftest 與 visual_parity 覆蓋。
- 截圖／量測一律帶 `PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers`；`health` 量測與截圖要關 JS。

### 還可以做（不在本輪範圍）
- `--tc6-*` 舊別名系列仍散在各頁（本輪只對映 `--tc-bg/paper/layer/line/text/muted`），可再收斂一輪。
- 頁面 CSS 剩下 1341 個硬寫 hex 多是品牌漸層、圖表色與 `color-mix` 底色，逐一 token 化需要先擴充 DS 色票。

---

# Phase 5.1 — 全站功能與使用者情境驗收（2026-12-26）

**分支** `feat/ui-ds12-final`，基準 Phase 4.6.1（`98beaf2`／文件 `01ce6cd`）。未 push、未 merge、**未進 Phase 5.2**。
UI 未重新設計（保留 DS-1.2）；`src/` 只動 2 個檔案的 JS，CSS／設計 token 零修改。

## 1. 結果

| 項目 | 數字 |
|---|---|
| 流程測項 A–H | **76 PASS｜4 BLOCKED｜0 FAIL**（80 項） |
| health 啟用 JS | **8/8 PASS** |
| dashboard 宿主頁（新 runner） | **11/11 PASS** |
| 功能覆蓋矩陣（55 路由） | TESTED 28／PARTIAL 8／BLOCKED 17／NOT_TESTED 2 |
| 缺陷 | 產品 2（已修）＋測試夾具 5（已修）＋判定非缺陷 8 |

## 2. 修的兩個真缺陷（細節見 `DEFECTS.md`）

* **P-51-01（高）** dashboard 深連結與瀏覽器上一頁不會切換檢視 → 新增 `PHASE51_HASH_NAV_V1`
  （`hashchange` → `switchView`，白名單 `overview|accounts|rollcall|maintenance`；
  `#timetable` 維持既有 redirect 不動）。
* **P-51-02（高）** `workspace/pages/homework.js` 行 370／380 的 `window.popstate`、`document.keydown`
  是裸 `addEventListener`，每次進出疊一份且握著舊的 `overlayStack` 閉包 →
  改綁 `ctx.signal`（`PHASE51_HW_LISTENER_SCOPE_V1`）。

## 3. 測試工具現在長什麼樣（下一個 agent 直接用）

```bash
bash tools/_srv_restart.sh                      # 起 fixture（輸出 health 200）
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
  python3 tools/phase51_flows.py --group A,B,C,D,E,F,G,H \
    --log reports/phase5.1/tests/flows.log --json reports/phase5.1/stats/flows.json
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase51_health_js.py
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase51_probes.py   # 5 支個案探針
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase51_inventory.py
python3 tools/phase51_coverage.py               # → FUNCTIONAL_COVERAGE.md
python3 tools/package_phase51.py                # → 交付 ZIP
```

`phase51_flows.py` 可只跑部分：`--group H --pages timetable,notifications`（H 組限定頁面）。

## 4. 重要行為知識（下一個 agent 不要再踩）

* **timetable 的「匯入 CSV／下載 CSV 範本」只在編輯模式存在**：`#editor` 進編輯前 `display:none`、`0×0`；
  使用者路徑是「編輯課表」→ 模板與 CSV 工具列。桌機 `#fileTools` 是 `display:none` 的行動版折疊鈕。
  （本階段實測：`#downloadCsvBtn` → `timetable_template.csv`；`#importCsvBtn` → 檔案選擇器。）
* **手機版作業頁 `#searchInput` 是 0×0 是設計**（桌機搜尋框在行動版收合，改用 `.filter-tab`）；
  驗手機輸入請用 AI 頁 `#composerInput`。
* **檔案列的手機操作在 `button.drive-menu` → `#driveSheet`**（預覽／下載／分享／重新命名／移動／刪除）；
  桌機的 `<a download>` 在行動版尺寸是 0×0。
* **`#manageShares` 是整頁導向 `/admin/shares`**，不是彈窗。
* **`AbortController` 移除的 listener 不會經過 `removeEventListener`**：量測洩漏要看
  「有沒有綁 `signal`」，不要只看 add−remove 的總數（本階段假 FAIL 來源）。
* 首頁 `/` → `landing.html`、未知路徑 → `404.html`、health 三端點契約（摘要無 `checks`）都是 fixture 新增的語意。

## 5. 已知限制（BLOCKED，未驗 ≠ 通過）

真實後端一律未驗（禁 Cargo／rustc／Docker build／部署）：Rust handler、SQLite 寫入、OIDC／WebAuthn、
Office 轉檔、Tronclass proxy，以及 A5／B3／B4／B5 四個測項、17 條路由。fixture 只能證明前端
「真的發請求／把錯誤顯示出來／不假成功／不洩漏」，不能證明後端語意。

## 6. 接手時先看

1. `PHASE5.1-ACCEPTANCE.md`（九項任務對照、任務 7 的測試工具稽核表）。
2. `DEFECTS.md`（P-51／T-51／N-51 三類，含重現步驟與判定依據）。
3. `FUNCTIONAL_COVERAGE.md`（55 路由逐條狀態，含 BLOCKED 原因）。
4. `reports/phase5.1/{tests,evidence,stats,diff}`（原始紀錄、探針輸出、統計、diff）。

> 註：`verify_shell_page --page dashboard` 由 Phase 5.1 補上 `run_dashboard()` 後為 **11/11**，
> 先前文件記載的「一直是 0/3」已失效。

---

# Phase 5.2 — 全站安全性、權限及資料隔離稽核（2026-12-26）

**分支** `feat/ui-ds12-final`，基準 `5536217`（Phase 5.1 封版）。未 push、未 merge、**未進 Phase 5.3**。
UI 未動（Phase 4.6.1 鎖定）；未編譯（禁 `cargo`／`rustc`／Docker build）、未部署。

## 1. 結果

| 項目 | 數字 |
|---|---|
| 後端路由（逐個 handler 讀授權） | **269** 條：admin 118／session 39／share_token 14／proxy_token 7／public 80／待人工 11 |
| 前端路由 | **55** 條（permission 宣告，實際守門在後端） |
| STATIC 規則掃描 | 12 條 OWASP 規則，R3（敏感值進日誌）= 0、R6（`eval`）= 0 |
| FIXTURE 測項 | **13 PASS｜0 FAIL｜10 BLOCKED** |
| 缺陷 | 🟠 中 2（**都已修**）＋🟡 低 2（OPEN／接受）＋⚪ 觀察 1 |
| 安全退化（Phase 1–5.1） | **0** |
| 後端待驗 | **35 項**（`BACKEND_PENDING_TESTS.md`） |

## 2. 已修的兩筆（細節 `SECURITY_FINDINGS.md`）

* **F-52-01（中）** `GET /admin/api/waf/stats` 原本**完全沒有授權**，未登入可讀 WAF 遙測
  （規則版本／來源／各類攻擊命中數）→ 改為要求 admin session（`WAF_STATS_AUTH_V1`，
  只動 `waf/telemetry.rs` 一個 handler）。⚠️ **這行程式碼沒有編譯過**，B-52-01 是第一順位待驗。
* **F-52-02（中）** 5 個頁面（timetable／logs／activity／files／health）仍會把 session token 寫進
  localStorage／sessionStorage，`tronAdminToken()` 還會回傳它 —— 安全性完全依賴
  `session-security.js` 的 `Storage.prototype` 攔截。fixture 實測（無該腳本時）token 確實落地。
  → 來源端改為「清除、不落地」＋`tronAdminToken()` 固定回 `''`（`SECURITY_F03_PURGE_V1`）。
  回歸：FIXTURE S1（7 頁）PASS、Phase 5.1 抽測 C,D 25/25、H 8/8。

## 3. 未修的（都有理由，不是漏掉）

| 編號 | 為什麼不修 | 去哪裡看 |
|---|---|---|
| F-52-03（低） | viewer「所有 POST 403」是**文件宣告**，實作只逐端點限制；補 middleware 屬授權行為變更，本階段無法編譯驗證 → 交產品決策 | `BACKEND_PENDING_TESTS.md` B-52-03 |
| F-52-04（低） | IP 黑名單在 DB 失敗時 fail-open（既有設計，有註解）；改 fail-closed 同樣需編譯驗證 | B-52-04 |
| F-52-05（觀察） | `dashboard.html` 3 處動態 `onclick=` 被 CSP `script-src-attr 'none'` 擋掉；屬 UI 行為，Phase 4.6.1 已鎖定 | `SECURITY_FINDINGS.md` |

## 4. 這個 codebase 的安全現況（給下一個人）

**做得好的**（已逐條留證據，不用重做）：CSRF（HMAC(account_id)+同源+`verify_slice`）、
session（256-bit CSPRNG、落盤 SHA-256、refresh 只在 HttpOnly cookie、token 永不進 URL）、
CSP（hash-based script、`script-src-attr 'none'`、Trusted Types）、
路徑處理（`safe_relative_path` + canonicalize + `openat(O_NOFOLLOW)`）、
分享簽章（HMAC 綁 path/exp/sid + 撤銷清單 + 三層解鎖速率限制）、
at-rest 加密（master key 版號輪封裝 + 缺 key fail-closed）、登入防暴力（IP＋帳號雙鑰匙）。

**要注意的**：
1. `waf/telemetry.rs` 的授權修復**未編譯**，下一階段第一步就是 `cargo build`。
2. viewer 角色的語意（F-52-03）還沒定案，別再相信 `mod.rs:2280` 那段註解。
3. 審計事件（`activity_events`／`login_events`）只涵蓋登入、黑名單與部分管理操作；
   管理類寫入（例如分享撤銷、runtime 設定變更）沒有全面落地，屬觀察項。

## 5. 工具（都可重跑）

```bash
bash tools/_srv_restart.sh                                # fixture
python3 tools/phase52_static_audit.py                     # 269 路由 → 授權分類（→ stats/routes.json）
python3 tools/phase52_rules.py                            # 12 條 OWASP 規則（→ stats/rules.json）
python3 tools/phase52_matrix.py                           # → PERMISSION_MATRIX.md
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase52_fixture_security.py   # S1–S17
PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase52_sink_probe.py         # token 落地前後對照
python3 tools/package_phase52.py                          # 交付 ZIP
```

## 6. 接手時先看

1. `SECURITY_FINDINGS.md`（4 筆缺陷＋20 項「已稽核無問題」對照表）。
2. `PERMISSION_MATRIX.md`（269 條路由分類、12 條人工判定、10 條高風險端點防護）。
3. `SECURITY_COVERAGE.md`（OWASP Top 10 × 證據類型；§4 列出本階段**沒做**的範圍）。
4. `BACKEND_PENDING_TESTS.md`（35 項，含建議執行順序；B-52-01 擺第一）。
