# Phase 4.3 驗收文件 — `/admin/ai` AI 助理視覺優化

> 日期：2026-12-27　範圍：**只有 `/admin/ai`**（`src/adapters/admin_web/static/workspace/pages/ai.css` 為主）
> 鎖定不動：Phase 3.5、Phase 4.1／4.1.1（files）、Phase 4.2／4.2.1（radar、radar-input）
> 狀態：**完成，等待確認，不進入 Phase 4.4**

---

## 1. 範圍與限制（依指示）

| 項目 | 本輪做法 |
|---|---|
| 設計語言 | 沿用 DS-1.2、Golden Overview、Phase 4.1.1／4.2.1 定稿風格；不引入新設計系統 |
| 參考 | 現代 ChatGPT 對話介面的**資訊層級**（單欄對話、訊息分層、輸入框固定底部），不抄其配色 |
| 修改範圍 | `pages/ai.css`（主要）、`js/composer.js`、`js/opencode.js`（各一處小修）、`tools/integration_server.py`（測試 fixture）、新增 `tools/ai_43_audit.py`、`tools/ai_43_preview.py` |
| 不動 | API 路徑與契約、權限、CSP、Router、`opencode.css`（standalone 基礎樣式）、已鎖定頁面 |
| 禁止事項 | 未使用 Cargo／rustc／Docker build／高記憶體操作／正式部署 |
| `!important` | **7 條宣告（6 行）→ 7 條宣告（6 行），未新增** |
| 既有 CSS 整理 | 刪除 158 條與 `opencode.css` 重複的舊視覺規則、刪除檔頭舊手機覆寫區塊、刪除重複的 `.tc6-outlet` 估高規則、刪除失效的 `main:has()` 覆寫 |

---

## 2. 基線量測（改動前，Playwright 實測）

| 視窗 | 外框底部 | 文件可捲動高 | 輸入框 | 左欄 |
|---|---|---|---|---|
| 1440×1000 | 1016px（**超出 16px**） | 1048px（+48 空白） | y=926 h=86 | 328px（`sticky`，浮在半空） |
| 390×844 | 869px（**超出 25px**） | 902px（+58 空白） | y=795，**被底部導覽（774 起、高 60）遮住** | 抽屜（不適用） |

三個成因：

1. 舊規則用 `height: calc(100dvh - var(--tc6-header-h) * 2)` 猜高度，實際外殼是
   header 76 ＋ 摘要列 44 ＋ main 內距 20（手機 63＋14＋44＋16）。
2. 宿主 `body.logged-in:has(#deskTitle) > main` 以 `!important` 給 main 底部內距（桌機 48／手機 132），
   本頁是全幅應用，這段內距變成多出來的可捲動空白 → 雙重捲動。
3. 宿主 `html body :is(.empty,.empty-state):not(:empty)` 以 `!important` 把空狀態畫成一張灰卡；
   宿主 `html[data-tc6-shell] aside.sidebar` 把本頁側欄變成 `position:sticky` 的小卡。

---

## 3. 設計決策

* **單欄對話 + 置中限寬**：`.timeline` 內容最大 `var(--ai-thread-max)`＝760px，長文字與程式碼不再橫向拉滿；
  左欄 264px 只放歷史與分頁，資訊層級是「歷史／對話／輸入」三段，不再有右上右下的重複面板標題。
* **訊息分層**：使用者訊息為右對齊淡紫氣泡；助理訊息無氣泡，沿用頁面底色，靠 15px/650 標題與 12.5px 內文分層；
  角色標籤只留一處（`AI 助理`），不再每則重複頭像＋模型名。
* **程式碼單卡**：語言標籤、複製鍵、內容在同一張卡（`--ai-code-bg`／`--ai-code-border`），不再「外框＋內框」兩層。
* **輸入框**：單列膠囊，聚焦時 `color-mix` 光環；送出鍵只在有內容/生成中切換 `↑`／`■`，不再並排兩顆。
* **減少小字**：刪除重複說明與裝飾性 badge；空狀態去掉灰卡，只留圖示、標題、一行說明與四顆建議膠囊。
* **深淺色**：淺色預設；深色雙掛載（`@media (prefers-color-scheme: dark) html:not([data-theme="light"])`
  與 `html[data-theme="dark"]`），使用者的手選主題不會被系統偏好蓋掉。
* **由外殼提供底色**：`.app/.app-body/.chat-panel/.tc6-outlet` 改 `background: transparent`，
  這一頁不再自帶第二層底色，邊界不出現色差。

---

## 4. 變更清單

| 檔案 | 變更 |
|---|---|
| `src/adapters/admin_web/static/workspace/pages/ai.css` | 1623 → 1675 行。① 刪檔頭 `@media(max-width:700px)` 舊覆寫；② 移除 158 條舊視覺規則；③ token 區換 DS-1.2（淺色預設＋深色雙掛載，新增 `--ai-thread-max`、`--ai-code-*`）；④ 檔尾新增約 716 行 DS-1.2 元件層；⑤ 高度改 `--ai-top／--ai-bottom／--ai-pad-bottom`＋負外距抵銷宿主內距；⑥ 側欄解除宿主 `sticky`；⑦ 空狀態以 `--tc-layer:transparent` 解除宿主灰卡；⑧ 手機 ≤820px 標題列改兩排、底部導覽補償 74px。 |
| `src/adapters/admin_web/static/js/composer.js` | 初始化 `autoGrow()` 後補一次 `requestAnimationFrame(autoGrow)`：初次量測在樣式生效前，輸入框會停在 160px 高（宿主裸 `textarea{min-height:160px}`），下一帧重算回到單行 36px。 |
| `src/adapters/admin_web/static/js/opencode.js` | `__TC6_AI_CLEANUP` 在 abort 監聽器之前，對進行中的 run 送一次 `keepalive` 的 `POST /abort`：離頁＝取消，後端不再繼續跑完（原本只停前端輪詢）。 |
| `tools/integration_server.py` | 新增 `AI_POLLS`／`AI_DONE`／`FIXTURE_AI_REPLY` 與 `/__fixture/ai-done?after=N`：可測「正常完成」狀態（預設仍永遠 running，不影響既有腳本）。 |
| `tools/ai_43_audit.py` | **新增**，101 項稽核（樣式現況／版面／互動／動效）。 |
| `tools/ai_43_preview.py` | **新增**，產生互動式前後比較 HTML（自帶 base64 圖，可離線開）。 |
| `src/adapters/admin_web/static/ai.html` | viewport meta 加 `interactive-widget=resizes-content`（Chrome 108+ 讓虛擬鍵盤縮小內容視窗而不是蓋住）。 |
| `opencode.js`（續） | 新增 `bindKeyboardInset()`：以 `visualViewport` 判斷鍵盤開關，切換 `body.ai-kb-open` 並寫入 `--ai-kb`。 |
| `opencode.css` | **未改動**（standalone 基礎樣式；本頁最終樣式以 `pages/ai.css` 為準，載入順序在後且特異度較高）。 |

### 對抗宿主 `!important` 的三種「不加 `!important`」手法

| 宿主規則 | 手法 |
|---|---|
| `:is(.empty,.empty-state):not(:empty){background:var(--tc-layer)!important}` | 在 `.empty-state` 上覆寫 `--tc-layer:transparent`（變數在得勝宣告內解析） |
| `body.logged-in:has(#deskTitle) > main{padding:…48px…!important}` | `.tc6-outlet` 加 `margin-bottom: calc(-1 * var(--ai-pad-bottom))`，吃掉多出的可捲動空白 |
| `html[data-tc6-shell] aside.sidebar{position:sticky;align-self:start}` | `html[data-tc6-shell] [data-tc6-page="ai"] aside.sidebar{position:relative;align-self:stretch}`（提高特異度） |

---

## 5. 測試結果

| 測試 | 結果 | 與基線比較 |
|---|---|---|
| `tools/ai_43_audit.py`（新增） | **111/111 通過** | 新增 |
| `tools/verify_shell_page.py --page ai` | **57/57 通過** | 與基線相同（57/57） |
| `tools/visual_parity.py --page ai` | **54/54 通過**（mobile dark hit=224/516） | 與基線相同（54/54） |
| 截圖 | 5 張 before ＋ 6 張 after（含 standalone）＋ 6 張稽核版面矩陣 | pageerror 全空、`scrollWidth` 等於視窗寬 |
| 互動 HTML 預覽 | 5 個視角 × 前後滑桿，零 pageerror | — |

`ai_43_audit.py` 五組：

* **A 樣式現況（20 項）**：舊估高規則已移除、外框高度只有一份定義、`--ai-top/--ai-bottom` 存在、
  手機底部補償、DS-1.2 token、深色雙掛載、`!important` 未新增、`opencode.css` 未動、主要元件都有新版規則、reduced-motion 收斂。
* **B 版面（6 組合 × 平均 10 項）**：shell／standalone × 桌機／手機 × 深／淺 —
  無水平溢出、文件不捲動（單一捲動區）、輸入框完整在視窗內、不被底部導覽遮住、外框底部不出界、
  標題沒被截斷、左欄撐滿、深淺色底確實不同、零 pageerror／console error。
* **C 互動（24 項）**：空白輸入不送出、正常送出只一個 `POST /chat`、串流中送出鍵收起且再送不產生第二個請求、
  完成後 Markdown（標題／清單／程式碼／引言）與複製鍵都在、停止呼叫 `/abort` 且顯示「已取消」、
  取消後可再次送出、網路異常顯示錯誤且仍可送、狀態輪詢失敗會重試、離頁停止輪詢並送 `/abort`、
  重新進入可載入、歷史對話 3 筆可點開且無 `undefined/NaN`／無水平溢出。
* **D 動效與對比（2 項）**：`prefers-reduced-motion` 下無殘留動畫；標題對比 **15.6:1**。
* **E 虛擬鍵盤（5 項）**：390×620（內容視窗被鍵盤縮小）下輸入框完整可見；切上 `ai-kb-open`
  緊貼模式後輸入框底距視窗底 8px、仍完整可見、無水平溢出、零 pageerror。

---

## 5.1 補驗（2026-12-27，追加）

### (a) 手機虛擬鍵盤

| 檢查 | 做法 | 結果 |
|---|---|---|
| 內容視窗被鍵盤縮小 | 390×620（模擬 `resizes-content` 後的可用高度） | 輸入框完整可見（bottom 612 / vh 620） |
| 緊貼模式 | `opencode.js` 的 `visualViewport` 監聽在鍵盤開啟時切 `body.ai-kb-open`；CSS 於 ≤820px 把 `--ai-bottom`／`--ai-pad-bottom` 換成 `8px + safe-area`（不再保留已被蓋住的 74px 導覽位） | 輸入框底距視窗底 **8px**、無水平溢出、零 pageerror |
| 證據 | `shots/after-ai-mobile-keyboard.png` | — |
| 限制 | headless 無真正的軟鍵盤，因此以「縮小內容視窗 ＋ 頁面自身的鍵盤判斷類別」兩段驗證 | 已記錄 |

### (b) 後端取消生成結果

| 檢查 | 結果 |
|---|---|
| 按下停止後，後端 job 狀態 | `GET /chat/status` → `state=failed`、`code=aborted`（前端顯示「已取消」而非錯誤） |
| 取消後再次送出 | 新的 `POST /chat` 會清掉中止旗標，後端回到 `state=running`（不會被前一次取消卡住） |
| 離頁（shell 換頁） | 清理函式先送 `keepalive` 的 `POST /abort`，後端狀態轉為 `aborted`；前端輪詢在 1.2 秒內停止增加 |

補驗後重跑：`ai_43_audit` **111/111**、`verify_shell_page --page ai` **57/57**、`visual_parity --page ai` **54/54**。

---

## 6. 殘留問題（可接受，已記錄）

1. **`color-mix()` 依賴**：焦點光環與部分邊框色用 `color-mix(in srgb, …)`。Chromium／Safari 16.4＋／Firefox 113＋ 正常；
   更舊的瀏覽器會失去該值（退回無光環），不影響操作。
2. **`--ai-top` 為外殼高度快照**：目前是 `140px`（桌機）／`137px`（手機），對應 topbar 76／63＋14、摘要列 44、main 上內距 20／16。
   外殼若改 header 高度需同步這兩個值；已在 HANDOVER 標記為「需連動」。
3. **內容區左側導覽軌**：宿主以 `!important` 指定 `calc(var(--rail) + 28px)` 的左內距，本輪不得新增 `!important`，
   因此不改軌道，改為讓本頁底色透明、與外殼同色，邊界沒有第二種背景色（截圖可見）。生產環境該軌由真正的導覽列填充。
4. **`opencode.css` 仍是 standalone 的基礎樣式**：內含舊版規則（本頁已被 `pages/ai.css` 覆蓋）。
   檔案本身未改動以避免影響 standalone 載入順序；未來若要完全收斂，建議以 `tools/migrate_shell_page.py` 重生。
5. **`EventSource` MIME 警告**：外殼其他元件在整合伺服器上的既有 console 訊息（`Response MIME type application/json`），
   與本頁無關，稽核已排除該字串但仍記錄於此。
6. **fixture 完成狀態需開啟旗標**：`/__fixture/ai-done?after=3`；預設仍永遠 running，其他階段的測試腳本不受影響。

---

## 7. 交付物

```
deliverables/phase4.3/
├── docs/    HANDOVER.md、DESIGN_SYSTEM.md、PHASE4.3-ACCEPTANCE.md
├── diffs/   phase4.3-ai-css.diff、phase4.3-js.diff、phase4.3-fixture.diff、phase4.3-audit-tool.diff
├── shots/   before-ai-*（5）、after-ai-*／after-shell-*（8）
├── tests/   ai43-audit.log、before／after 的 verify_shell_page 與 visual_parity 原始輸出
├── preview/ phase4.3-preview.html（互動前後比較，自帶圖檔）
├── source/  本輪實際修改／新增的 5 個原始檔
├── MANIFEST.txt、SHA256SUMS
└── ZIP 外的 ZIP-SHA256.txt
```

最終打包（`tools/package_phase43.py`，打包後重新計算並獨立驗證）：

| 項目 | 值 |
|---|---|
| ZIP | `tronclass-v6-phase4.3-deliverables.zip` |
| 檔案數 | **39**（ZIP 內非目錄項）＋ 6 個目錄項 = **45 條目** |
| 大小 | **3.29 MB** |
| 內容 SHA-256 | `SHA256SUMS` 39 筆，解壓後 `sha256sum -c` **全部 OK** |
| ZIP 自身 SHA-256 | 見包外 `deliverables/phase4.3/ZIP-SHA256.txt`（不寫進 ZIP，避免自我引用） |

---

## 8. 狀態

**Phase 4.3 完成，等待確認，不進入 Phase 4.4。**
