# Phase 3.2 驗收報告（五頁遷移）

基準：`tronclass_panel/`（`main@8dd9bfc` 工作副本，本輪修改未 commit）。
所有驗證都在本地 fixture（`tools/integration_server.py`，含正式 CSP／Trusted Types header）執行，
**未部署正式站**；`cargo check` / `cargo test` **未執行**（本輪禁止）。

## 1. 結果總覽

| 測試 | 指令 | 結果 |
|---|---|---|
| 頁面驗證（本輪五頁） | `python3 tools/verify_shell_page.py --page <id>` | settings **46/46**、notifications **46/46**、devices **44/44**、rest-days **42/42**、update-times **40/40** |
| 頁面驗證（3.1 回歸） | 同上 | homework **40/40**、credits **40/40**、bulletins **40/40** |
| 整合回歸 | `python3 tools/integration_acceptance.py` | **263/263**（既有 204 ＋ T16 21 條 ＋ 新增 T17 38 條） |
| 靜態契約 | `node tools/v6_navigation_selftest.mjs` | **50/50** |
| 瀏覽器驗收 | `python3 tools/preview_acceptance.py` | **16/16** |

斷言總數：**338**（8 頁：40×3 ＋ 46 ＋ 46 ＋ 44 ＋ 42 ＋ 40）＋ **263** ＋ **50** ＋ **16** = **667 條**。
Phase 3.1 交付時是 378 條（108 + 204 + 50 + 16）；本輪淨增 289 條，**沒有刪除或放寬任何既有斷言**
（Phase 3.1 三頁的 36 條也全部還在，另外多出 E17／E18 兩項共用檢查）。

## 2. 逐頁結果

| 頁面 | URL | 掛載 | 直開 | 離頁後計時器 | 功能面驗證（E6／E7） |
|---|---|---|---|---|---|
| 個人設定 | `/admin/settings` | ✅ | ✅ | ✅ | 11 張卡片＋分類導覽；儲存送出 `POST /admin/api/action`、成功訊息 `tmsg ok` |
| 通知設定 | `/admin/notifications` | ✅ | ✅ | ✅ | 通知偏好清單依 fixture 渲染；儲存送出 **2** 次 `POST preferences`（Discord＋Push）＋成功訊息 |
| 裝置管理 | `/admin/devices` | ✅ | ✅ | ✅ | 裝置清單；危險操作改用**頁面自有確認框**：取消 → 0 次請求、確定 → 送出 revoke |
| 休息日與寒暑假 | `/admin/rest-days` | ✅ | ✅ | ✅ | 月曆＋寒暑假清單；點日期開當日面板、關閉不寫入 |
| 更新時間 | `/admin/update-times` | ✅ | ✅ | ✅ | 更新時間表；`#refreshBtn` 重打 `/admin/api/update-times`（30 秒自動更新由 E8 驗證會停） |

每一頁都通過 E1–E16：不整頁重載、網址／mounted 一致、Header 只有一份、CSS 進出、
單層捲動、重複進入、上一頁／下一頁、直開、抓取失敗→重試恢復、手機底部導覽、
「更多」面板 tap 入口（面板會收起）、來源 id 全在（消毒器沒有剝掉）、全程無 pageerror、
無多餘的「尚未儲存變更」確認框。

## 3. 本輪修掉的缺陷（都是「只有掛進 shell 才會出現」的）

1. **`q()` 遇到空字串動態 id 會丟 SyntaxError**（`DYNAMIC_SAFE_Q_V1`）
   個人設定的 `getElementById(location.hash.slice(1))` 在沒有 hash 時是空字串，
   `'#' + ''` 不是合法選擇器 → 整個 factory 建構失敗、頁面顯示「初始化失敗」。
   改成用 `[id]` 逐節點比對，並加上「內容區自己就是目標節點」的處理。
2. **頁面查詢有可能碰到宿主節點**（`q()` 沒有 document fallback，且以子樹為界）
   現在一律 `root` → `ownLayer`，不碰 `document`；T16 第 3 段用「宿主塞同名 `#message`」
   驗證宿主節點不會被誤改。
3. **設定頁分類導覽在 shell 內失效**（`SHELL_HASH_RAIL_V1`）
   分類用 `#grp-*` 錨點切換，改 `location.hash` 會觸發宿主 router 的歷史處理 →
   頁面被重掛、分類跳回第一個。改成 `replaceState` 寫網址後自行派發 `hashchange`：
   網址仍可分享／深連結，**沒有改 Router**，直開模式行為不變。
4. **設定頁的儲存狀態不會回報**（`SETTINGS_DIRTY_V1`）
   本頁是「卡片各自儲存」，只有含儲存鈕的卡片才有未儲存變更；以卡片自己的訊息節點
   `class` 帶 `ok`／`good` 當作成功訊號（失敗維持 dirty），並在 `dispose` 收掉 observer。
5. **`confirm()` 會凍住整個宿主**（`OWN_CONFIRM_V1`）
   裝置管理的兩個確認改用頁面自有對話框（掛在 `ownLayer`，卸載時隨 outlet 消失、
   Promise 一定 resolve），取消＝不做任何事，ESC／點背景亦同。
6. **`#daySheet` 留在內容區外**（`REST_DAY_SHEET_INSIDE_V1`）
   休息日的日期面板是 `.shell` 的兄弟節點，遷移後 `q('daySheet')` 找不到 → 點日期直接丟錯。
   遷移時把它搬進 `.shell` 收尾之前。
7. **`#refreshBtn` 留在 header**（`REFRESH_IN_CONTENT_V1`）
   更新時間的「重新整理」在 `header.top`，shell 不匯入 header → 按鈕與綁定都不存在。
   搬進第一張卡片的工具列。
8. **30 秒自動更新沒有生命週期**（`PAGE_TIMER_CLEANUP_V1`）
   `dispose` 時一併 `clearInterval`，否則離開頁面後仍持續打 API。
9. **宿主標題樣式造成手機水平溢出**（`HOST_HEADING_OVERRIDE_V1`）
   休息日卡片標題被宿主 `theme.css` 放大到 18px／780 → 390px 溢出 51px；
   把卡片標題釘回頁面原本的 17px／700 並允許長字串換行。
10. **factory 失敗完全靜默**（`FACTORY_ERROR_TRACE_V1`）
    宿主只顯示「頁面初始化失敗」，查不到原因。補一行 `console.error` 與
    `tronclass:shell:factory-error` 事件（不改任何控制流程）。

11. **通知設定的未儲存變更完全沒被追蹤**（`NOTIFICATIONS_DIRTY_V1`）
    五張卡片（綁定／通知管道／上課提醒／晨間摘要／作業階梯）都有儲存鈕，但
    `dirty()` 固定回 `false`：改了「上課前幾分鐘」直接離頁，變更默默消失。
    改為與設定頁同一套規則（有儲存鈕的卡片才算；訊息節點變 `ok`／`good` 為成功訊號），
    `dispose` 時清旗標並斷開 observer。
12. **設定頁只認 `<section>` 內的欄位**（`OWNING_CARD_V1`）
    學期覆蓋的卡片是 `div.cardbox`，`el.closest('section')` 找不到 → 改了學期卻不算未儲存。
    改成「往上找最近的、含儲存鈕的祖先」，卡片用什麼標籤都不影響。
13. **未儲存狀態沒有通知 shell、直開時也沒有攔阻**（`SHELL_DIRTY_SYNC_V1`／`STANDALONE_DIRTY_PARITY_V1`）
    旗標只在導覽當下被讀到，`html[data-tc6-dirty]` 一直是空的；直開時更没有
    `beforeunload`。補上 `TronclassWorkspace.updateDirty()`（有無 shell 都不拋錯）與
    直開的 dirty 反映＋`beforeunload`（bubble 階段，與 detection-schedule 同一份實作）。
    另外直開分支忘了接住 `createPage()` 的回傳值（`page is not defined`），一併修掉。

另外修好遷移工具本身的三個問題：`document.getElementById(` 改寫整行遺失、
`const q=id=>…`（無空白寫法）沒被收掉、多段 inline script 沒有併入同一 factory（`JS_CONCAT_V1`）。

## 4. 新增的測試（不得刪除）

- `tools/integration_acceptance.py::t16`（21 條）：設定分類導覽不重掛且分組真的切換；
  裝置管理頁面自有確認框（owned、無原生 confirm、取消不送、確定才送）；
  宿主同名 id 不被頁面改寫、頁面自己的節點在 outlet 內。
- `tools/verify_shell_page.py`：五頁的 E6／E7 功能面分支、`MIN_CARDS`（每頁合理卡片數）、
  設定頁三種入口（齒輪→更多設定／手機「更多」／設定頁分類卡片）、
  devices 的確認框取消／確定兩條路徑、rest-days 的當日面板開關。
- `tools/integration_acceptance.py::t17`（38 條）：設定頁 `div.cardbox` 的未儲存保護
  （dirty 立即反映 → 離頁詢問 → 取消保留值 → 確定才離開）；通知設定的未儲存攔阻與
  **儲存失敗**（注入 500 → 訊息 `bad`、仍算未儲存 → 解除注入重試 → 成功並清除）；
  唯讀三頁（裝置／休息日／更新時間）離頁不得詢問；直開設定頁的 `beforeunload`。
- `tools/verify_shell_page.py` 共用檢查：**E17** 樣板 id 全數保留（消毒器沒有剝掉必要節點）、
  **E18** 頁面自建節點都在 outlet 內（宿主 body 沒有被塞東西、宿主 `#toast` 與手機導覽沒被複製）、
  **E19** 儲存失敗／重試（設定、通知）與唯讀頁「沒有儲存流程也不會標記未儲存」。
- `tools/integration_server.py`：新增 **`FAIL_INJECTION_V1`**（`GET /__fixture/fail?prefix=…`
  讓指定前綴的寫入請求回 500，空前綴即解除），測試不再需要改產品程式碼來製造失敗。
- `tools/shoot_page.py`：截圖腳本支援「設定頁 → 分類卡片」入口鏈，並補上設定頁自己的入口
  （桌機由控制器導向、手機走真實「更多」選單 `tap()`）。

## 5. 文件同步修正（本輪）

| 檔案 | 修正內容 |
|---|---|
| `PHASE3.1-ACCEPTANCE.md` | 標題註記確認為歷史快照，累積斷言由 579 更正為 **667**；三頁驗證數字註明現為 40/40。 |
| `HANDOVER.md` | 「Phase 3.1 進行中 2/3」改為 3/3 完成；重跑指令的「187 項」改為 **263 項**；Phase 3.2 的測試現況由舊值改為實測值。 |
| `NAVIGATION_INVENTORY.md` | 依 `routes.json` 重算並分成四類：宿主內部分頁 8／Shell 掛載 9／獨立頁面 18／必要外部流程 20（合計 55）。 |

## 6. 尚未驗證（不計入通過）

- `cargo check` / `cargo test`：**未執行**。`workspace.rs`（`PAGE_SCRIPTS`／`PAGE_STYLES`）與
  `routes.json` 的變更只做字串層編輯，未經編譯驗證。
- 真實裝置（iOS Safari／Android Chrome）、正式站 CDN 與 bfcache 行為。
- 通知／裝置／休息日／更新時間在 dashboard 上沒有直達連結：shell 內入口是設定頁分類卡片，
  驗證走的就是這條路；若日後要在底部導覽加捷徑，需另開工作項。
