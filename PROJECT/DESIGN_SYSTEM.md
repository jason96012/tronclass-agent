# TronClass Panel · V6 Design System（共用外殼）

> 版本：**DS-1.2**（1.0 共用外殼首次完整版；1.1 新增 §13 極簡文字規範；1.2 移除頁面位置列並定稿 v4）　對應原始碼：`main` `bef4845` ＋ 共用外殼修復
> 適用範圍：`/admin/*` 全部**已驗證頁面**（`<html data-tc6-shell="1">`）。
> 正本檔案：`src/adapters/admin_web/static/workspace/workspace.css`（樣式）、
> `src/adapters/admin_web/static/workspace/navigation.js`（導覽行為）。
> 本文件只在**設計規範變更**時重新提供；一般頁面修復不需重發。
>
> 本文件所有數值都取自實際程式碼（行號見〈10. 實作對照〉），沒有「預計要做」的規格。

---

## 1. 設計原則

1. **Golden Reference 是唯一視覺正本**：
   * **管理總覽**＝`overview-preview-v4.html`（**唯一基準，已鎖定**，SHA-256 `2aafd4ef…c194f3a326`）。
     總覽的版面、比例、色彩、字級、留白、元件與動態光暈一律以此檔為準；正式頁只照抄，不再另立基準。
   * 其他頁面之外殼沿用 `src/previews/v5/index.html`。
   兩者皆為設計資產，不參與編譯。
2. **一個元件只定義一次**：共用外殼的樣式只寫在 `workspace.css`；個別頁面不得再為
   header／sidebar／container 另寫一份。legacy 頁面用**既有類名當別名**接入契約，不改 markup。
3. **漸進式接管**：所有外殼規則都掛在 `html[data-tc6-shell]` 之下。沒有這個屬性的頁面
   （登入、介紹、IP 阻擋、地緣阻擋、機房 IP 阻擋）完全不受影響。
4. **不與既有 `!important` 對撞**：需要壓過 `theme.css` 時，用**提高選擇器特異性**
   （`html[data-tc6-shell]`）解決，不新增 `!important`。
5. **可達性優先於裝飾**：所有可點元素 ≥ 44px、狀態用 `aria-current` 表達、尊重
   `prefers-reduced-motion`、遵守 iOS 安全區。

---

## 2. 色彩 Token

定義位置：`workspace.css` L5–L41（light 在 `:is(html[data-tc6-shell], html[data-workspace-route])`，
dark 在同選擇器加 `[data-theme=dark]`）。

| Token | Light | Dark | 用途 |
|---|---|---|---|
| `--tc6-paper` | `#fdfdfe` | `#23252f` | 卡片／sidebar／頁面表層 |
| `--tc6-ink` | `#22232b` | `#f2f2f6` | 主要文字、header 文字 |
| `--tc6-muted` | `#606473` | `#afb2c1` | 次要文字、breadcrumb、sub |
| `--tc6-border` | `#e7e7ec` | `#333642` | header 底線、sidebar 分隔線 |
| `--tc6-indigo` / `--tc6-accent` | `#4f46c6` | `#c3baff` | 品牌、連結、active 前景 |
| `--tc6-soft` | `#f4f4f7` | `#262832` | hover 底色 |
| `--tc6-tint` | `#eeecfa` | `#2d2947` | active 底色 |
| `--tc6-glass` | `rgb(253 253 254 / .94)` | `rgb(27 29 37 / .95)` | header／手機列半透明底 |
| `--tc6-glow-row` / `--tc6-glow-opacity` / `--tc6-glow-soft` | `0%` / `.21` / `.34` | `100%` / `.14` / `.24` | ambient 光暈位置與強度 |

既有 `theme.css` 的 `--tc-*`／`--bg`／`--ink` 等變數**保留不動**；`--tc6-*` 只給外殼層使用，
避免兩套系統互相覆寫。

---

## 3. 尺寸 Token

| Token | 桌機 | ≤760px | 說明 |
|---|---|---|---|
| `--tc6-shell-max` | `1400px` | 同 | 內容容器最大寬（與 dashboard 既有 `main` 寬度一致） |
| `--tc6-gutter` | `20px` | `10px`（`--tc6-gutter-sm`） | 內容左右留白、header 左右留白 |
| `--tc6-header-h` | `62px` | `56px` | header 最小高度（sticky 定位基準） |
| `--tc6-rail` | `224px` | — | 側欄參考寬（dashboard 左 rail 收合由頁面自身控制，見〈12〉） |
| `--tc6-item-h` | `42px` | — | 導覽項目最小高度（實際下限 44px 由手機列規則保證） |
| `--tc6-radius` | `9px` | 同 | 導覽項目圓角 |

---

## 4. 版面骨架

```
<html data-tc6-shell="1">            ← 伺服器端標記（pages.rs::auth_attrs）
  <body>
    .tc6-ambient                     ← 背景光暈（3 層，navigation.js 建立，z-index:-1）
    header.top|.topbar|.top-header…  ← 單一 header 契約（sticky, 62px, 玻璃底, 單底線）
      .brand … / .top-actions …
    .tc6-page-head                   ← breadcrumb + 返回鈕（navigation.js 建立）
      nav.tc6-breadcrumb / a.tc6-back
    main / .shell / .protected       ← 內容容器（1400px 置中 + gutter）
      aside.sidebar                  ← 側欄（sticky, 紙色, 右側分隔線）
    .mobile-nav|.mobilebar|#mobileNavFinalV2  ← 手機底部列（玻璃底 + safe-area）
```

### 4.1 Header 契約（`workspace.css` L89–L139）

六種 legacy 命名全部套用同一契約：`header.topbar`、`header.top`、`header.top-header`、
`header.head`、`header.hw-page-header`、`header.push-page-header`，外加 `body > header:not([class])`。

- `position:sticky; top:0; z-index:40`（手機列 45，抽屜／modal 之上不動）
- `display:flex; align-items:center; justify-content:space-between; gap:10px`
- `min-height:var(--tc6-header-h)`；`padding:6px var(--tc6-gutter)`
- 底色 `--tc6-glass` ＋ `backdrop-filter: blur(10px)`（`prefers-reduced-motion` 時退回實色）
- **滿版寬度**（不設 `max-width`），置中交給內容容器
- 邊框：`border-width: env(safe-area-inset-top) 0 1px`，僅保留底部 1px `--tc6-border`
- 品牌字級：標題 15px/680，副標 11px `--tc6-muted`

### 4.2 內容容器（L141–L147）

`body > main`、`main > .protected`、`.shell`、`.wrap`、`main.wrap` →
`width:min(1400px,100%)`、`max-width:1400px`、`margin-inline:auto`。
**只統一寬度與置中**，不動各頁自有的 grid／padding。

### 4.3 Sidebar（L149–L162）

- 項目層：`aside.sidebar` / `.rail` / `nav.tabs:has(#railToggle)` 內的 `a,button` → `border-radius:9px`
- `aside.sidebar`：`position:sticky; top:var(--tc6-header-h)`、`align-self:start`、
  底色 `--tc6-paper`、右側 1px `--tc6-border`
- **不動** dashboard rail 的寬度與 `.deskCompact` 收合行為（由 `dashboard.css` / `theme.css` 既有規則負責）

### 4.4 手機底部列（L186–L196）

`.mobile-nav`、`.mobilebar`、`#mobileNavFinalV2` 三種實作共用：
`z-index:45`、`background:--tc6-glass`、`border-top:1px --tc6-border`、
`padding-bottom:max(4px, env(safe-area-inset-bottom))`、項目 `min-height:44px`。

### 4.5 Breadcrumb／返回（L24–L25、L198–L205）

`.tc6-page-head` 為 flex 容器，`max-width:--tc6-shell-max` 置中；`.tc6-breadcrumb` 以
`/` 分隔（separator 具 `aria-hidden`），當前頁 `aria-current="page"` 且顏色升為 `--tc6-ink`。
`.tc6-back` 為「← 返回<父頁>」，`min-height:44px`。

---

## 5. Legacy 別名對照表

| 契約 | 別名（實際出現在哪些頁面） |
|---|---|
| Header | `dashboard.html .topbar`、`activity/logs/blacklist/bulletins/credits/settings/notifications/landing .top`、`radar .top-header`、`radar_input .head`、`homework .top.hw-page-header`、`push_status .push-page-header`、`timetable/passkey/password` 的裸 `<header>` |
| 內容容器 | `dashboard main > .protected`、`files main.content`、`homework/detection_schedule/devices/rest_days/update_times .shell`、其他 `.wrap` |
| Sidebar | `files.html aside.sidebar`、`ai.html aside.sidebar[data-panel]`、`dashboard nav.tabs:has(#railToggle)` |
| 手機列 | `dashboard .mobile-nav#mobileNav`、`files #mobilebar.mobilebar`、`mobile-nav.js` 建立的 `#mobileNavFinalV2` |
| 導覽 active | 一律 `[aria-current]`（由 `navigation.js::markActive` 標記），不再以 `.active` 顏色各自表述 |

---

## 6. 狀態與互動

| 狀態 | 規範 | 實作 |
|---|---|---|
| active | `aria-current="page"` → 底 `--tc6-tint`、字 `--tc6-accent`、字重 640 | `workspace.css` L164–L184；`navigation.js::markActive` |
| hover / focus | 沿用既有 `theme.css`；focus-visible 必須有 2px 輪廓 | `theme.css` |
| 未儲存離頁 | `beforeunload` 加上 `confirm('尚未儲存變更，確定離開此頁面？')` | `navigation.js::permitLeave` |
| 背景模式 | `data-workspace-ambient=off|soft`（可選）、`data-workspace-paused`（分頁隱藏自動暫停） | `navigation.js::startAmbient` |
| 主題 | `html[data-theme=light|dark]` ＋ `html[data-app-settings]`；由 `app-settings.js` 在 body 解析前掛上 | `pages.rs` SHARED_ASSETS |
| 標題 | `document.title = "<route.title> · TronClass Panel"` | `navigation.js::display` |

---

## 7. 動態

- ambient 三層 glow：`drift` 動畫 24s／31s／37s（`ease-in-out infinite alternate`），
  位移 `translate(-5%,-3%) scale(.95)` → `translate(8%,7%) scale(1.07)`。
- `≤620px`：只留第一層；`prefers-reduced-motion: reduce`：關閉 ambient 動畫與 header 毛玻璃。
- header／sidebar **不做**入場動畫（避免導頁抖動）。

---

## 8. 無障礙檢查清單

- [x] 導覽項目 ≥ 44px（手機列、`.tc6-back`）
- [x] 當前頁以 `aria-current="page"` 表達，不只靠顏色
- [x] breadcrumb 有 `aria-label="頁面位置"`，分隔線 `aria-hidden`
- [x] ambient 容器 `aria-hidden="true"`、`pointer-events:none`
- [x] iOS 安全區：header `border-top: env(safe-area-inset-top)`、手機列 `padding-bottom: env(safe-area-inset-bottom)`
- [x] 尊重 `prefers-reduced-motion`
- [x] 未登入頁不載入外殼資產（登入頁由 `strip_asset_tags` 剝除）

---

## 9. 使用規則

**Do**
- 新頁面只要走 `inject_theme()` ＋ `auth_attrs()`，就自動取得外殼，不需要再寫 header CSS。
- 新頁面的 header 請沿用既有類名之一（建議 `.top` 或 `.topbar`），不要發明第七種。
- 導覽 active 請用 `aria-current`；`navigation.js` 會依 `routes.json` 自動標記。

**Don't**
- 不要在頁面 inline `<style>` 針對 `header`／`.shell`／`main` 再寫寬度與內距（`files.html`
  現存的 `body[data-section=files] .topbar{height:86px!important;…}` 即為待清技術債）。
- 不要新增 `!important` 去蓋外殼；要改就改 `workspace.css` 的 token。
- 不要在 `workspace.css` 內加頁面專屬選擇器。

---

## 10. 實作對照（檔案：行號）

| 功能 | 位置 |
|---|---|
| 外殼資產統一注入（`</head>` 前、冪等） | `src/adapters/admin_web/pages.rs:233`(`inject_theme`)、`:251`(`WORKSPACE_SHELL_ASSETS`)、`:257`(`workspace_shell_assets`) |
| `data-tc6-shell` 標記 | `src/adapters/admin_web/pages.rs:950`(`auth_attrs`)、`:956` |
| 登入頁剝除外殼資產 | `src/adapters/admin_web/pages.rs:1005` 起 |
| 伺服器端路由提示（`data-workspace-route`） | `src/adapters/admin_web/workspace.rs:46`(`decorate`) |
| 色票／尺寸 token | `static/workspace/workspace.css:5-41` |
| Header 契約 | `static/workspace/workspace.css:89-139` |
| 內容容器 | `static/workspace/workspace.css:141-147` |
| Sidebar 契約 | `static/workspace/workspace.css:149-162` |
| 導覽 active 正本 | `static/workspace/workspace.css:164-184` |
| 手機底部列 | `static/workspace/workspace.css:186-196` |
| breadcrumb／page-head 定位 | `static/workspace/workspace.css:198-205` |
| 路由解析（pathname 反查） | `static/workspace/navigation.js:70`(`resolveByPath`) |
| active 標記 | `static/workspace/navigation.js:84`(選擇器)、`:95`(`markActive`) |
| 掛載目標與背景 | `static/workspace/navigation.js:274`(`startAmbient`)、`:291`(`mount`) |
| 路由註冊表 | `static/workspace/routes.json`（55 筆，id／url／parent／back／permission／template） |

---

## 11. 驗收要點（給審查方）

1. 四個預覽變體的 header 是否呈現**同一個**高度、留白、底線、玻璃底。
2. `files`（aside.sidebar）與 `dashboard`（nav.tabs rail）的 active 狀態是否都吃 `aria-current`。
3. `detection-schedule`（無 `<main>`）是否出現 breadcrumb 與背景光暈。
4. 390px 寬度下 header 是否 56px、gutter 是否 10px、手機列是否留安全區。
5. 深色模式下 `--tc6-glass`／`--tc6-tint`／`--tc6-ink` 對比是否足夠。

---

## 12. 尚未納入（下一階段候選）

- 個別頁面**內容區**（卡片、表格、表單、KPI 版面）尚未套用 V6 間距與字級。→ 共用元件層已於 Phase 6（§19）落地；各頁版面結構仍留待逐頁覆核。
- `theme.css` 內仍有多條 `body[data-section=…]` 的 header／sidebar 補洞規則
  （例如 `theme.css:1136`、`1170`、`1202`），確認新契約穩定後應整段移除。
- `files.html` inline 樣式自行把 header 改成 `height:86px`、sidebar 改成 `position:fixed` rail，
  目前與新契約並存（兩者都以 `!important` 宣告），需在該頁修復階段收斂。
- dashboard rail 寬度與 `.deskCompact` 收合動畫仍由 `dashboard.css` 控制，未收進 token。
- `--tc6-accent` 目前固定指 `--tc6-indigo`，尚未跟隨使用者在 `app-settings` 選的 accent。

---

## 13. 極簡文字規範（Minimal Copy，DS-1.1 新增）

**目的**：減少常駐解釋性小字，提高資訊密度與質感。規範適用於全站（含總覽、各功能頁、面板與手機版），
且**優先於**任何「多寫一行比較好懂」的直覺。此節為新增規範，不變更 §1–§12 的既有設計方向。

### 13.1 十條規則

| # | 規則 | 判斷方式 |
|---|---|---|
| M1 | 一個元素只說一次 | 標題、數字、按鈕、狀態不得再搭配重述同一件事的小字 |
| M2 | KPI 只保留**名稱 + 數值 + 必要單位** | 例：`運行中 9 / 12`。補充說明一律移到 tooltip |
| M3 | 卡片標題下不加說明文字 | 卡片標題只用 2–4 字的名詞（今日課表、近期點名、帳號摘要） |
| M4 | 技術參數與解釋收進 Tooltip／Popover／系統資訊 | 版本、排程、偵測窗口、時區、上次檢查時間、筆數細節 |
| M5 | Empty State＝圖示 ＋ **一句**短文字 | 不寫「偵測到之後會出現在這裡」這類推測句 |
| M6 | 相同狀態／統計數字不得重複出現在兩處 | 例：KPI「運行中 9」與狀態 chip「9/12」只能留一個 |
| M7 | 優先用狀態標籤與語意化圖示，而不是文字句子 | `下一堂`、`成功`、`失敗 3 次`、`運作中` |
| M8 | 正式頁面不得出現設計說明、操作教學、開發備註 | 說明文件留在 `DESIGN_SYSTEM.md`／`CHANGELOG.md` |
| M9 | **不得**以縮小字級換取塞入更多文字 | 要嘛刪字，要嘛移進 tooltip；字級不得為了塞字而低於 11px |
| M10 | 刪字後必須同步縮減容器高度 | 內距、`min-height`、空節點一起收（`[hidden]`／`:empty{display:none}`） |

### 13.2 不得刪除的例外（白名單）

錯誤訊息、安全警告（HTTPS／IP／機房 IP／session 提示）、表單標籤與 `label`、
破壞性操作確認（登出、強制結束、全部暫停）、`aria-label` 與 `title` 等無障礙文字、
資料狀態的語意標籤（`成功`／`未成功`／`失敗 N 次`／`已結束`／`下一堂`）。

### 13.3 收納位置對照

| 內容 | 去處 |
|---|---|
| 版本、排程、偵測窗口、時區 | 頁首「系統資訊」Popover |
| 「上次檢查 8 秒前」、筆數細節、分類小計 | 對應元素的 `title`（tooltip） |
| 帳號角色（管理員／一般／唯讀） | 列表內的 `em`（已在原位，不重述） |
| 未繳份數、學分明細、近期紀錄筆數 | 快速存取／KPI 的 `title` |
| 操作說明、設計理由、變更紀錄 | `DESIGN_SYSTEM.md`／`CHANGELOG.md`（**不進頁面**） |

### 13.4 已套用的置換（overview-preview-v3）

| 原 | 新 |
|---|---|
| KPI 下四行說明（管理員 2 · 一般 9 · 唯讀 1／暫停 3（休息日 1）／近 30 分鐘…／user07 · 連續 3 次） | 移除，改為 KPI 的 `title` |
| 頁首「<b>12</b> 個帳號」（與 KPI 總帳號重複） | 移除 |
| chip「監控運作中 9/12」＋「1 個帳號待處理」 | 只留「監控運作中」；待處理交給異常警示條 |
| 卡片標題計數「4 堂／0 筆／12」 | 移除 |
| 監控副標「監控 9 個帳號／待送出 3／上次檢查 8 秒前」 | 只留「待送出 3」；上次檢查移入 `title` |
| 「其他操作」小標 | 移除（按鈕本身已語意清楚） |
| 帳號摘要三類計數（運行中／暫停／需處理） | 移除（與 KPI、警示條重複） |
| 快速存取說明（3 份未繳／86 / 128／24 小時 18 筆） | 移入各自 `title`，磚高 54→46 |
| Empty State「目前沒有近期點名紀錄。偵測到點名後會出現在這裡。」 | 「目前沒有近期點名紀錄」 |
| 頁內「設計對照／修正說明」區塊 | 移除（改記於本文件與 CHANGELOG） |
| 頁面位置列（麵包屑「監控／管理總覽」） | 整列移除（與 h1 重述；`page-head-bar`／`tc6-breadcrumb` CSS 同步刪除） |
| `<title>`「設計預覽 v2」 | 「設計預覽 v4」 |
| 容器高度 | KPI 16/18→14/16、標題列 13→12、Empty 52→44、快捷磚 54→46、`.mon-note:empty` 不佔高度 |

### 13.5 新頁面自我檢查（送審前逐項打勾）

- [ ] 沒有任何一行是「重述上一行」的輔助文字
- [ ] 每個統計數字只出現在一個地方
- [ ] 卡片標題下沒有說明句
- [ ] 技術參數都在 tooltip／系統資訊內
- [ ] Empty State 只有一句
- [ ] 沒有為了塞字而把字級降到 11px 以下
- [ ] 刪掉文字的地方，高度也一起收掉了
- [ ] 錯誤訊息、安全警告、表單標籤、操作確認**都還在**

### 13.7 整合落地（管理總覽 v6）

| 項目 | 落地方式 |
|---|---|
| 樣式來源 | `static/css/dashboard-late-fixes.css` 的 `#view-overview` 區段整段替換為 V4 Golden 版（單一樣式來源，無新增檔案） |
| KPI | 名稱＋數值＋單位（`9 / 12`）；暫停數、角色分佈、30 分鐘窗口改放 `title` |
| 課表列 | 沿用既有 `.deskRow` 結構，列尾新增 `ov-tag` 狀態（下一堂／進行中／已結束／未開始，僅由既有時間資料推算） |
| 監控卡 | 狀態句＋主要操作（全寬）＋次要操作（2 欄），不加說明文字 |
| Empty / 載入 | 單句，44px 下限，不佔多餘高度 |
| 移除項目 | KPI 下四行輔助小字、30 分鐘內／各帳號次數加總、課表 `phoneOnly` 重複標籤、示範資料與預覽控制（不進正式頁） |
| 連續失敗 KPI | **計「帳號數」**（`accounts.filter(needsReview).length`），判斷條件與異常警示條完全相同；不採失敗次數加總 |
| 保留項目 | 所有 DOM ID、事件綁定、`data-switch`、權限屬性、錯誤訊息、警示條、表單標籤 |

### 13.6 版本紀錄

| 版本 | 內容 | 套用對象 |
|---|---|---|
| DS-1.1 | 新增 §13 極簡文字規範（M1–M10） | `overview-preview-v3.html` |
| DS-1.2 | 移除頁面位置列（重述 h1）與其專用 CSS；修正 `<title>`／版本標記；不新增任何解釋性小字、不動版面與元件 | `overview-preview-v4.html`（總覽定稿候選） |

### 13.9 管理總覽 Golden Reference 鎖定

| 項目 | 內容 |
|---|---|
| 基準檔案 | `overview-preview-v4.html`（唯一，已鎖定，不再迭代） |
| SHA-256 | `2aafd4ef66920dc5c70ff5e44ce9248ef67bd966cdf986fc17fe27c194f3a326` |
| 適用範圍 | 僅管理總覽（`#view-overview`）；其他頁面與 App Shell／全站導覽不在本基準內，留待後續統一 |
| 落地位置 | `static/dashboard.html`（`#view-overview` markup／renderer）＋ `static/css/dashboard-late-fixes.css`（`#view-overview` 樣式區段） |
| 一致性要求 | 新頁面或修正若與本檔衝突，一律以本檔為準；不得以「更好」為由改動已鎖定的版面 |
| 統計語意 | 「連續失敗」＝連續失敗的**帳號數**（`Number(consecutive_failures) > 0`），與警示條同一判斷 |

---

## 14. `/admin/ai` AI 助理頁（Phase 4.3 落地）

> 本節只描述 **AI 助理頁**在自己檔案裡的做法；外殼（header／sidebar／GSAP 光暈）仍以 §3–§5 為正本。
> 原始碼：`src/adapters/admin_web/static/workspace/pages/ai.css`（唯一視覺來源）、
> `static/js/{opencode,timeline,markdown,composer,panels}.js`（行為）。

### 14.1 資訊層級

| 層 | 內容 | 規格 |
|---|---|---|
| 左欄 264px | 分頁（對話紀錄／模型／opencode）、新增對話、搜尋、歷史清單 | 白底 `--bg-elevated`、右側 1px `--border-base` |
| 主欄 | 標題列 56px → 對話串（限寬 760px 置中）→ 輸入區 | 背景透明，底色由外殼提供 |
| 訊息 | 使用者：右對齊淡紫氣泡（`--accent-muted`）；助理：無氣泡，僅標題＋內文 | 標題 15px/650、內文 13.5px/1.75、角色標籤只出現一次 |
| 輸入 | 單列膠囊，聚焦 `color-mix` 光環；送出鍵 `↑`／生成中 `■` | 高度 36px 起、`max-height:180px` 自動長高 |

### 14.2 Token 對映（DS-1.2）

`--bg-base`／`--bg-elevated`／`--bg-hover`／`--border-base`／`--text-primary`／`--text-secondary`／`--text-muted`／
`--accent`／`--accent-hover`／`--accent-muted`／`--success`／`--error`／`--warning`，圓角 `sm8/md10/lg14/xl18/full999`，
字級 `ui14/sm12.5/xs11.5`，另加本頁專用 `--ai-thread-max:760px`、`--ai-code-bg`、`--ai-code-border`、`--ai-code-text`。

深色雙掛載：`@media (prefers-color-scheme: dark) html:not([data-theme="light"])` 與 `html[data-theme="dark"]`
（使用者手選淺色不會被系統偏好蓋掉）。

### 14.3 全幅頁面的高度契約

```css
.tc6-outlet[data-tc6-page="ai"]{
  --ai-top:140px;        /* topbar 76 + 摘要列 44 + main 上內距 20 */
  --ai-bottom:0;
  --ai-pad-bottom:48px;  /* = 宿主 main 的 !important 底部內距 */
  height:calc(100dvh - var(--ai-top) - var(--ai-bottom));
  margin-bottom:calc(-1 * var(--ai-pad-bottom));   /* 吃掉多出的可捲動空白 */
}
@media (max-width:820px){ /* --ai-top:137; --ai-bottom:74px+safe-area; --ai-pad-bottom:132px+safe-area */ }
body[data-tc6-page="ai"]{ --ai-top:0; --ai-bottom:0; height:100dvh; overflow:hidden; }  /* standalone */
```

**規則：全幅頁面不得再用 `calc(100dvh - header * N)` 猜高度**，要明確列出上方佔用與下方佔用（含底部導覽與安全區）。

### 14.4 與宿主 CSS 共存的四個手法（皆不新增 `!important`）

1. **覆寫變數**：宿主 `:is(.empty,.empty-state){background:var(--tc-layer)!important}` → 子樹設 `--tc-layer:transparent`。
2. **負外距**：宿主 `main{padding-bottom:48px !important}` → 元素 `margin-bottom:-48px` 抵銷，捲動高度歸零。
3. **提高特異度**：宿主 `html[data-tc6-shell] aside.sidebar{position:sticky}` →
   `html[data-tc6-shell] [data-tc6-page="ai"] aside.sidebar{position:relative;align-self:stretch}`。
4. **透明化**：`.app/.app-body/.chat-panel/.tc6-outlet` 用 `background:transparent`，由外殼提供底色（避免色差）。

### 14.5 手機（≤820px）

* 標題列**兩排**：第一排 漢堡＋標題（可省略號），第二排 模型選擇＋工具鍵（390px 單排會把標題壓成「新…」）。
* 輸入框底距 `74px + env(safe-area-inset-bottom)`＝導覽 60 ＋ 離底 10 ＋ 呼吸 4；實測底 770 / 導覽頂 774。
* 側欄改抽屜（`width:min(86vw,320px)`），保留 44px 觸控高度與安全區 padding。
* 輸入框字級 16px（iOS 聚焦不放大）。

### 14.6 行為面（本輪一併修）

| 行為 | 做法 |
|---|---|
| 初次輸入框高度 | `autoGrow()` 後補 `requestAnimationFrame(autoGrow)`（宿主裸 `textarea{min-height:160px}` 會讓它一開始就 160px 高） |
| 離頁取消 | `__TC6_AI_CLEANUP` 先送 `keepalive` 的 `POST /abort`，再 abort 監聽器（後端不再跑完） |
| 停止生成 | `run.aborted` → 立即回到可送出，再通知後端；舊 run 晚到的 finally 不會覆蓋新 run |
| 防重複送出 | 生成中送出鍵收起、`isStreaming` 守門、每次 send 有 token |

### 14.7 送審自我檢查（AI 頁）

- [ ] 外框底部 ≤ 視窗高、文件 `scrollHeight` ≤ 視窗高（無雙重捲動）
- [ ] 手機輸入框底 ≤ 底部導覽頂
- [ ] 左欄撐滿應用區、對話串限寬 760px
- [ ] 深／淺色都沒有第二種背景色
- [ ] `!important` 未新增
- [ ] `tools/ai_43_audit.py` 全數通過

---

## 15. 四個內頁的落地要點（Phase 4.4）

> 範圍：`/admin/timetable`、`/admin/homework`、`/admin/credits`、`/admin/bulletins`。
> 共同做法：**不重寫舊檔的 `!important` 規則**，只在檔尾追加「DS-1.2 對齊層」，並優先調整頁面自己的變數。

### 15.1 變數對映（最有效的第一步）

舊頁各自有一套變數（課表 `--bg/--card/--primary/--ink/…`、作業 `--ds-*`、學分 `--bg/--card/--line`、
公告 `--bg/--card/--primary`）。把它們指到 DS-1.2 值（淺色預設 ＋ `prefers-color-scheme` 與 `html[data-theme="dark"]` 雙掛載），
所有既有的 `!important` 宣告會自動拿到新色，等於一次換掉整頁配色而不碰任何規則。

若原檔已用 `!important` 釘住變數（課表深色），可在同一個 `html[data-theme="dark"]` 下把屬性選擇器**重複一次**
（`[data-tc6-page="timetable"][data-tc6-page="timetable"]`）提高特異度，仍然不必新增 `!important`。

### 15.2 各頁結構決策

| 頁 | 決策 |
|---|---|
| 課表 | 週表格：空格透明、只有 hover 上底色；課堂＝淡紫卡（`color-mix` 邊框＋底、課名可折 3 行）；節次欄做成「節次籤」（圓角 10px、數字 12.5px/650、時間 11px）；手機 hero 由深藍色塊改淡紫卡。 |
| 作業 | 概況清單（`.hw-row`）→ 四格指標：`flex-direction:column-reverse` 讓數字在上、說明在下，26px/700；只套在含 `#statUrgent` 的那一組（帳號那組維持橫列）。篩選收成單一工具列卡。 |
| 學分 | 大數字 26px＋8px 進度條＋五格指標（22px 數字）；長說明一律 `-webkit-line-clamp` 2～3 行、11～12px 次要色。 |
| 公告 | 工具列 `count` 靠左（`margin-right:auto`）、動作靠右；卡片日期只留一處；動作鈕 30px 膠囊、hover 才上主色。 |

### 15.3 重複頁名的處理

外殼已在左上印出頁名，內頁不該再印一次。桌機／單欄頁面用
`html[data-tc6-shell] [data-tc6-page="…"] h1{display:none}`；
但**橫向排版的頁首（如 `credits` 手機）不能直接隱藏 `h1`**，否則同步列會被擠成 0 寬 → 以 `@media (min-width:821px)` 限定。

### 15.4 送審自我檢查（內頁）

- [ ] 本輪追加區 `!important` ＝ 0
- [ ] 深／淺色都拿到 DS-1.2 值（含舊變數名）
- [ ] 頁名不重複（且手機排版沒被隱藏 `h1` 弄壞）
- [ ] 沒有小於 10px 的文字（圖表 SVG 除外）
- [ ] `verify_shell_page`／`visual_parity` 與基線相同

---

## 16. 設定／管理頁對齊層（Phase 4.5）

**適用**：shares、detection-schedule、settings、notifications、devices、rest-days、update-times、
health、logs、activity、blacklist、suspensions（12 頁）。

### 16.1 檔案與產生方式

- 模板：`tools/phase45_layer.tpl.css`；產生器：`tools/phase45_align.py`（可重複執行，會先移除舊區塊再重寫）。
- 剪裁：`tools/phase45_trim.py` —— 用真實 DOM 檢查每個選擇器是否命中，只留命中的；
  含 `data-theme="dark"` 或 `prefers-color-scheme` 的選擇器，若其對應的淺色選擇器也在，才保留。
- 還原：`tools/phase45_revert.py`（含被清掉的 `DARK_MIRROR_V1`，僅供重拍 before 對照）。

### 16.2 三層表面（本階段的核心結論）

舊頁面「頁底／卡片／表頭」是由 `theme.css`、`workspace.css`、`mobile-navigation.css`、`dashboard*.css`
與頁面自己的 CSS 互相搶，只改一層永遠會被另一層蓋掉。因此對齊層固定處理三件事：

| 表面 | 淺色 | 深色 | 說明 |
|---|---|---|---|
| 頁底 | `#f7f7fa` | `#14161d` | 同時掛在 `html[data-workspace-route]`、`body` 與頁面根節點上 |
| 卡片／面板 | `#ffffff` | `#1b1e28` | 來源是 `--tc6-paper` 與 `--tc-paper`，**改變數不改用法** |
| 表頭 | `#f4f4f7` | `#20242f` | `--tc6-soft` |

> 若某頁的 `data-tc6-page` 標在 `<body>` 上（settings、detection-schedule…），
> 選擇器必須寫成 `html body[data-tc6-page="x"]`；標在容器 `<div>` 上（devices、rest-days、update-times…）
> 則用 `html body [data-tc6-page="x"]`。**兩種都要寫**，否則會出現「深色生效、淺色沒生效」這種半套狀態。

### 16.3 元件規格

| 元件 | 規格 |
|---|---|
| h1／h2／h3 | 22px（手機 20）／15px／13.5px，字重 700／650 |
| 說明小字 | `.sub .hint .desc .small .muted .form-help` = 12.5px、次要色、行高 1.6 |
| 面板／卡片 | 圓角 14px（手機 12）、1px `--tc6-border`、`0 1px 2px rgba(20,22,29,.05)` |
| 工具列 | flex＋wrap，`.toolbar-right` 靠右，手機滿寬 |
| 表格 | 表頭 11.5px、列 12.5px、列高一致、外層可橫向捲動 |
| 按鈕 | 34px（手機 38）、圓角 9px —— **只統一尺寸，不覆寫各頁底色** |
| 表單 | 標籤 12px 在上、控制項 36/40px、focus 2px 外框 |
| 狀態籤 | 膠囊 22px、11.5px；`.ok/.done/.on`＝`#12795a`、`.bad/.failure`＝`#c0322a`、`.warn`＝`#9a6708` |
| 空狀態 | 虛線邊框 12px 圓角、12.5px 次要色、置中 |
| 光暈 | `radial-gradient(820px 380px at 12% -10%, …)`，淺色 `rgba(83,73,223,.055)`、深色 `rgba(195,186,255,.07)`，掛在 `[data-workspace-content]` |

### 16.4 已知邊界（Phase 4.6 已全部處理，保留條目作為歷史說明）

- ~~`health` 未走 `pages/<id>.css` 管線，表面色仍由舊版頁面自己的樣式決定（列管至 4.6）。~~
  → 4.6 已接入：色票改 `--ds-*`、結構修正、舊殼死規則全刪（131 → 73 行），見 §17。
- ~~`mobile-navigation.css` 會用 `body:is([data-section=…])` 在 ≤820px 覆寫頁底變數，特異性高於單層對齊層。~~
  → 4.6 已把該處 9 個硬寫色值改成 `var(--ds-*)`，不再與對齊層打架。
- ~~表格內的迷你按鈕（blacklist 的「複製／解除封鎖」）以固定 `height:26px` 寫死。~~
  → 4.6 已改為 28px（符合 28px 觸控門檻）。

---

## 17. DS-1.2 統一色票層（Phase 4.6 起新增，**這是現在唯一的顏色來源**）

### 17.1 為什麼要有這一層

Phase 4.5 的 DS-1.2 對齊層在 12 個頁面各寫了一份，而且是 4 段重複（淺色／`prefers-color-scheme:dark`／
`data-theme="dark"`／`data-theme="light"` 覆寫）：44 段、396 條宣告、1,531 個硬寫色值。
任何一次色票微調都要改 44 個地方，實務上必然漂移（Phase 4.5 的 15 項稽核失敗全部來自這裡）。

### 17.2 結構

`static/workspace/workspace.css` 檔尾宣告 `--ds-*`，scope 與外殼一致
（`:is(html[data-tc6-shell],html[data-workspace-route])`）：

| token | 淺色 | 深色 | 用途 |
|---|---|---|---|
| `--ds-bg` | `#f7f7fa` | `#14161d` | 頁面底色 |
| `--ds-paper` | `#ffffff` | `#1b1e28` | 卡片 |
| `--ds-layer` | `#f4f4f7` | `#20242f` | 表頭／輸入框底／次級面 |
| `--ds-soft2` | `#ececf2` | `#262b36` | 次級面（hover／條紋） |
| `--ds-line` / `--ds-line2` | `#e7e7ec` / `#efeff3` | `#2b3040` / `#262b36` | 邊框（主／淡） |
| `--ds-text` / `--ds-muted` | `#22232b` / `#767b8a` | `#eceef5` / `#9aa1b2` | 文字（主／次要） |
| `--ds-brand` / `--ds-on-brand` | `#5349df` / `#ffffff` | `#c3baff` / `#14161d` | 主色／主色上的字 |
| `--ds-ok` / `--ds-bad` / `--ds-warn` / `--ds-info` | `#12795a` / `#c0322a` / `#9a6708` / `#2f6fd0` | `#5fd6a8` / `#ff9b93` / `#e0b45f` / `#7cb8ff` | 狀態 |
| `--ds-tint` / `--ds-hero-b` / `--ds-input` | `#eeecfa` / `#f1f0fb` / `#ffffff` | `#2d2947` / `#1e2130` / `#20242f` | 強調底／hero 漸層終點／輸入框 |
| `--ds-shadow` | `0 1px 2px rgba(20,22,29,.06)` | `0 4px 16px rgba(0,0,0,.40)` | 卡片陰影 |
| `--ds-radius` | `16px` | `16px` | 卡片圓角 |

深色切換由三條規則負責（順序即層級）：`[data-theme=dark]` →
`@media (prefers-color-scheme:dark)` 且 `:not([data-theme=light])` → `@media (prefers-color-scheme:light)` 且 `[data-theme=light]`。
**因此 JS 還沒寫上 `data-theme` 的第一幀也是正確的深色**（Phase 4.5 時期這裡會閃一下淺色）。

### 17.3 舊 token 對映（不要在新程式碼使用）

同一層也把 `theme.css` 的舊 token 對映到 DS 值：

```
--tc-bg → --ds-bg     --tc-paper → --ds-paper   --tc-layer → --ds-layer
--tc-text → --ds-text --tc-muted → --ds-muted   --tc-line  → --ds-line
```

原因：`theme.css` 仍有 `html,body{background:var(--bg)!important}` 這類全域規則，
不對映的話深色或第一幀會拿到淺色值。`--tc6-*`（`workspace.css` 舊的 paper/ink/soft 系列）**沒有**整組對映，
只在各頁真的用到的地方逐條改成 `--ds-*`；`--tc-secondary` 刻意保留原值（與 `--ds-muted` 差距較大會影響內文）。

### 17.4 規則（寫新樣式時照這個做）

1. **顏色只寫 `var(--ds-*)`**，不要在頁面 CSS 裡寫 `#rrggbb`；真的需要一次性色塊時，寫在頁面 CSS 且說明原因。
2. **不要新增 `!important`**。需要蓋過既有規則時，先確認是不是對方的特異性太高（例如 `body :is(main,.shell,…) table th`），
   優先把對方收斂成 `var(--ds-layer, var(--soft))` 這種「有 DS 用 DS、沒有就退回舊值」的形式。
3. 頁面檔尾的對齊層保持 **1 行**：`html body[data-tc6-page="x"],html[data-workspace-route="x"] [data-tc6-page="x"]{--bg:var(--ds-bg);…}`。
4. 背景光暈固定用 `radial-gradient(820px 380px at 12% -10%, rgba(83,73,223,.055) 0%, transparent 62%)`，
   深色 `rgba(195,186,255,.07)`；掛在 `[data-workspace-content]`／`.shell`，**不要**掛 `body`
   （body 的 background 被 `theme.css` 的 `!important` 佔住）。
5. 新增／改名 `workspace/pages/*.css` 必須同步 `src/adapters/admin_web/workspace.rs` 的 `PAGE_STYLES`（`include_str!` 白名單）。

## 18. Phase 4.6.1：8 頁接入全站 `--ds-*`（色票層收斂完成）

### 18.1 這輪在做什麼
4.1–4.6 之後，全站 20 頁裡有 12 頁吃 `workspace.css` 的 `--ds-*`，其餘 8 頁
（`files`、`ai`、`radar`、`radar-input`、`timetable`、`homework`、`bulletins`、`credits`）
各自留著一份「值雖然對、但寫死成 `#rrggbb`」的色票，深色再各抄一份。結果是同一個顏色有 2～4 份來源，
改一個 token 要動四個地方。本輪把這 8 頁也接上 `--ds-*`，**只動顏色／共用 token／背景／必要衝突**，
版面、元件造型、動畫、互動一律不動。

### 18.2 收斂規則（本輪定案）
1. 頁面**不宣告** `--ds-*`；只在自己的命名空間宣告別名，值一律 `var(--ds-*)`：
   `[data-tc6-page="x"]{--bg:var(--ds-bg);--card:var(--ds-paper);--soft:var(--ds-layer);…}`。
   指標型色票用 `color-mix(in srgb, var(--ds-brand) 12%, transparent)`。
2. **深色不再另寫一份**：`@media (prefers-color-scheme:dark)` 只留 `color-scheme:dark`，
   `html[data-theme="dark"]` 的硬寫值整段刪除（由 `workspace.css` 切 token）。
3. 舊宿主別名 `--tc-*`／區域前綴（例如 homework 自己的 `--ds-*`）一律改成
   `var(--ds-*)` 或改名前綴（本輪 homework 的 `--ds-*` → `--hw-*`，避免與全站同名互蓋）。
4. 背景光暈選擇器要多一條 `html:has([data-tc6-page="x"]) :is([data-workspace-content])`，
   因為 `bulletins` 這類頁面的 `[data-workspace-content]` 與頁面根節點是**兄弟節點**，不是父子。
5. 全域 `background:var(--bg)!important` 這種簡寫會把光暈的 `background-image` 一起清掉，
   寫成 `background-color` 長寫即可（`theme.css` 3 處已改，未新增 `!important`）。

### 18.3 驗收基線（不得退化）
| 項目 | 4.6.1 結果 |
|---|---|
| 20 頁 DS-1.2 擴充稽核 | **880/880**（4.6 前 822/880） |
| 8 頁稽核 | **352/352**（4.6 前 294/352） |
| `visual_parity`（20 頁×4 組合） | **742/742** |
| `verify_shell_page`（20 頁） | **927/927** |
| `integration_acceptance` | **263/263** |
| `v6_navigation_selftest` | **50/50** |
| 路由矩陣 | **55/55**（執行期實測 40、靜態契約 15、N/A 15 不計入執行期） |
| `phase44_audit`／`ai_43_audit`／`radar_421_audit` | 110/110、111/111、86/86 |
| CSS 清理 | hex −938、`var(--ds-*)` +542、色票宣告 −112、`!important` −8 |

---

## 19. Phase 6：共用內容元件層與第一批精修（DS-1.2 維護更新）

> 範圍：管理總覽（驗證、未改版面）、課表、雷達點名、作業截止、學分狀態、學校公告。
> 回滾基準：`13046fb`（tag `phase6-rollback-baseline-13046fb`）。
> 原則不變：不改 API／DOM ID／事件／權限；不新增 `!important`；頁面專屬調整留在各頁檔尾，
> 共用規則只進 `workspace.css` 的共用層（不用頁面專屬選擇器）。

### 19.1 共用內容元件層（`workspace.css` 的 `PHASE6_CONTENT_V1`）

殼層統一（Phase 4）之後，內容區元件第一次有共用正本（§12 的未納入項就此關閉）。
作用域：`:is(html[data-tc6-shell],html[data-workspace-route]) :is([data-tc6-page],[data-workspace-content])`，
靠特異度 `(0,2,1)` 前綴勝過各頁 `[data-tc6-page] .x` 的 `(0,2,0)`，**不新增任何 `!important`**；
頁面以 ID／深選擇器寫的規則（bulletins `#list .card` 等）仍由頁面自己決定。

| 元件 | 統一值 | 來源 |
|---|---|---|
| `color-scheme`（html） | light／dark 依 `data-theme`＋`prefers-color-scheme`（第一幀捲軸與控件顏色正確） | §17.2 同模式 |
| `.card` 圓角／陰影 | `var(--ds-radius)`／`var(--ds-shadow)` | §17.2、Golden 總覽 16px |
| 按鈕高度下限 | 34px（桌機）、44px（`pointer:coarse`） | §16.3、§8 |
| 狀態籤 `.badge/.chip/.tag/.pill/.status-pill/.countdown-badge` | 11.5px、行高 20、min-height 22（顏色仍由語意類名決定） | §16.3 |
| 表格 `th` | 底 `--ds-layer`、字 `--ds-muted` 11.5px/600 | §16.3 |
| 空狀態 `.empty/.err` | 1px dashed `--ds-line`、圓角 12、12.5px muted；`:empty` 不畫框 | §13 M5、§16.3 |
| 輸入控件 | min-height 36px（觸控 40）；checkbox/radio 除外 | §16.3 |
| 焦點 | `button/a/summary/[role=button]:focus-visible` 一律 2px `--ds-brand` 輪廓 | §6 |
| `.toast` 形狀、`.skel` 圓角、圖片 `max-width:100%` | 12px、字重 650、避免撐破容器 | §16.3 |
| `prefers-reduced-motion` | `.skel` 與狀態籤動畫停止 | §7、§8 |

### 19.2 第一批各頁（只換值，不動版型）

共同問題與修法：舊 slate/blue 硬編碼色改吃 `--ds-*`（含 `var(--x,#舊色)` 這種淺色 fallback，
深色下原本會錯色）；深色 `--ds-brand:#c3baff` 上原本配白字（幾乎看不見）改 `--ds-on-brand`；
primary 色塊漸層（logo／進度條／active 分頁）改 DS brand 純色；卡片圓角改 `var(--ds-radius)`。

| 頁 | 硬編碼 hex（前→後） | `!important`（前→後） | 附帶修正 |
|---|---|---|---|
| 課表 timetable | 205→65 | 352→352 | 手機週列 active/今日色改 token；header 底色改 `--ds-bg` color-mix（刪深色硬寫一份）；`.now` 10px→11px |
| 作業 homework | 157→46 | 118→106 | pill-btn 深色雙生規則刪除（改由 `--ds-info/--ds-warn` 切換）；倒數徽章粉彩底改 DS tint；`.hw-meta-label` 10px→11px |
| 學分 credits | 25→7 | 15→15 | 進度條漸層原本因特異度蓋過 DS 對齊層（真 bug），改 `var(--primary)`；手機 hero 與總覽同款 navy 漸層停數 |
| 雷達 radar | 2→0 | 3→3 | logo 改 brand tint；badge 重複死規則刪除；`--rd-r-card` 改 `var(--ds-radius)`；手機座標輸入 16px（防 iOS 放大） |
| 公告 bulletins | 11→4 | 18→18 | 補頁面 `--soft/--soft2/--ok/--bad` 對映（原本吃宿主舊 slate）；`.smmeta/.blp-att-ext` 10.5/10px→11.5/11px |
| 管理總覽 overview | — | — | Golden Reference 鎖定（§13.9），仅驗證 parity，**版面與數值未動** |

保留未動：跨頁手機 navy hero 漸層 motif（停數已統一）、各頁版面結構、DOM ID、JS 行為、
`theme.css` 的 `:root` 舊 token（dashboard 宿主所有，留待其專屬批次）。

### 19.3 本機驗收清單（第一批）

- [ ] 五頁 × 桌機/手機 × 深/淺色截圖：卡片圓角一致、深色下無淺色硬編碼殘影（尤其舊 fallback 色）
- [ ] 深色下主按鈕／active 分頁／active 日鈕文字可讀（`--ds-on-brand`）
- [ ] 觸控 44px 下限沒有撐破工具列：公告卡片底按鈕列、作業篩選分頁籤、雷達座標操作列、課表週列
- [ ] 雷達手機座標輸入聚焦時 iOS 不再放大、六位小數完整可見
- [ ] 學分手機版透明卡片列表（ID 規則）未被共用層蓋回卡片樣式
- [ ] 管理總覽畫面與基準 `13046fb` 完全一致（本批未改）

### 19.4 尚未納入（第二批候選）

- 各頁自有 modal／sheet／toast 的底色與形狀再統一（目前只統形狀：`.toast`、confirm 已共用）
- `theme.css` `:root` 舊 slate token 與 dashboard 宿主（總覽 Golden 鎖定範圍外另行評估）
- 其餘頁面（Phase 4.5 的 12 頁）套用同一共用層後的逐頁覆核
