# Phase 5.1 功能覆蓋矩陣（FUNCTIONAL COVERAGE）

* 路由總數：**55**（來源 `src/adapters/admin_web/static/workspace/routes.json`）
* 流程測項：**80** 項（A–H 八組）→ BLOCKED 4、PASS 76
* health 啟用 JS 執行期測項：**8** 項 → FAIL 0、PASS 8

**狀態定義**：`TESTED`＝在 fixture 上真的被操作過；`PARTIAL`＝只驗到可在 fixture 驗的部分；`BLOCKED`＝需真實後端／認證（本階段禁 Cargo 與部署）；`NOT_TESTED`＝可驗但未驗。

> ⚠️ 本階段**所有**後端行為（Rust HTTP handler、SQLite 寫入、OIDC／WebAuthn、Office 轉檔、Tronclass proxy）一律 `BLOCKED`。fixture 只證明「前端會做出正確動作（真的發請求、把錯誤顯示出來、不假成功）」，不證明後端語意正確。

| # | 路由 | URL | 權限 | 角色 | 外殼 | 實測控件 | 覆蓋測項 | 狀態 | 說明 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `landing` | `/` | public／訪客 | 訪客 | brand | 0 | A1 A2 A3 | **TESTED** | 公開首頁可瀏覽、有管理入口、零 pageerror |
| 2 | `entry` | `/admin` | handler／管理者（handler 判定） | 訪客／已登入 | entry | 0 | A5 | **BLOCKED** | 登入處理器在真實後端；fixture 直接回 dashboard |
| 3 | `overview` | `/admin#overview` | session／已登入（session） | 已登入（session） | workspace | 0 | F2 F2b G1 G6 | **TESTED** | 分頁切換、深連結、手機返回、跨頁狀態 |
| 4 | `accounts` | `/admin#accounts` | handler／管理者（handler 判定） | 管理員 | workspace | 0 | F2 G6 | **TESTED** | 總覽分頁的帳號檢視切換與狀態保存 |
| 5 | `materials-view` | `/admin#materials` | handler／管理者（handler 判定） | 已登入（session） | workspace | 0 | F2 | **PARTIAL** | 分頁存在且可切換；教材雲端硬碟內容需真實後端 |
| 6 | `attendance` | `/admin#rollcall` | session／已登入（session） | 已登入（session） | workspace | 0 | F2 | **PARTIAL** | 點名檢視可切換；實際點名寫入需真實後端 |
| 7 | `timetable-view` | `/admin#timetable` | handler／管理者（handler 判定） | 已登入（session） | workspace | 0 | F2 F3 | **TESTED** | 總覽課表檢視切換、重新整理後不殘留錯誤 |
| 8 | `maintenance` | `/admin#maintenance` | admin／管理員 | 已登入（session） | workspace | 0 | F2b H1 H2 H3 H4 | **TESTED** | 維護分頁深連結＋健康資訊按鈕（health JS 另有 8 項） |
| 9 | `dashboard` | `/admin/dashboard` | session／已登入（session） | 管理員（handler） | workspace | 44 | F2 F2b F3 G1 G6 H1 H2 | **TESTED** | 外殼宿主頁：分頁、深連結、手機導覽、監聽器洩漏 |
| 10 | `me` | `/admin/me` | session／已登入（session） | 已登入（session） | workspace | 0 | D·settings H1 | **TESTED** | 個人設定頁渲染與按鈕反應 |
| 11 | `files` | `/admin/files` | handler／管理者（handler 判定） | 管理員（handler） | shell | 21 | C6 C7 G3 G4 G5 H1 | **TESTED** | 清單、搜尋、分享管理導向、手機⋯選單下載／上傳、預覽端點 |
| 12 | `file-preview` | `/admin/api/files/preview` | handler／管理者（handler 判定） | 管理員（handler） | document | 0 | G5 | **PARTIAL** | 預覽端點回 200 且非 HTML 錯誤頁；Office 轉檔需真實後端 |
| 13 | `file-office` | `/admin/api/files/office-embed` | handler／管理者（handler 判定） | 管理員（handler） | document | 0 | — | **BLOCKED** | Office 線上預覽由 Rust 端轉檔服務提供 |
| 14 | `file-download` | `/admin/api/files/download` | handler／管理者（handler 判定） | 管理員（handler） | native | 0 | G3 G5 | **TESTED** | 下載會產生檔案（手機 ⋯ 選單＋預覽端點） |
| 15 | `radar` | `/admin/radar` | admin／管理員 | 管理員（handler） | shell | 23 | H1 H4 | **PARTIAL** | 頁面渲染與按鈕反應；實際雷達掃描需真實後端 |
| 16 | `radar-input` | `/admin/radar/input` | handler／管理者（handler 判定） | 管理員（handler） | shell | 17 | C8 C9 H1 | **TESTED** | 座標送出會真的打 API；緯度 999 被擋下不假成功 |
| 17 | `timetable` | `/admin/timetable` | handler／管理者（handler 判定） | 管理員（handler） | shell | 11 | C1 C2 E1 E2 H1 | **TESTED** | 匯出桌布 PNG 可下載、空資料／大量資料、匯入與下載 CSV 按鈕有反應 |
| 18 | `homework` | `/admin/homework` | handler／管理者（handler 判定） | 管理員（handler） | shell | 16 | C3 E1 E2 E3 F1 F4 F5 F6 F7 F8 G2b H1 H2 H3 | **TESTED** | 搜尋、空／大量／髒資料、錯誤浮現、逾時、監聽器與計時器不洩漏 |
| 19 | `homework-alias` | `/homework` | handler／管理者（handler 判定） | 管理員（handler） | workspace | 0 | G1 | **TESTED** | 舊網址導向作業頁 |
| 20 | `bulletins` | `/admin/bulletins` | handler／管理者（handler 判定） | 管理員（handler） | shell | 12 | C5 H1 | **TESTED** | 公告清單渲染、零 pageerror、按鈕掃描無無效鈕 |
| 21 | `credits` | `/admin/credits` | handler／管理者（handler 判定） | 管理員（handler） | shell | 4 | C4 H1 | **TESTED** | 課程表格有資料、進度條寬度合法、無 NaN |
| 22 | `shares` | `/admin/shares` | admin／管理員 | 管理員（handler） | shell | 11 | C7 D·shares H1 | **TESTED** | 分享管理渲染 4 筆；由檔案頁導向後仍渲染 |
| 23 | `detection-schedule` | `/admin/detection-schedule` | handler／管理者（handler 判定） | 管理員（handler） | shell | 10 | D H1 | **TESTED** | 點名排程頁渲染 3 筆 |
| 24 | `settings` | `/admin/settings` | session／已登入（session） | 管理員（handler） | shell | 15 | D H1 | **TESTED** | 設定頁渲染 10 個控件 |
| 25 | `notifications` | `/admin/notifications` | handler／管理者（handler 判定） | 管理員（handler） | shell | 45 | D H1 | **TESTED** | 通知頁渲染；作業提醒階梯預設值按鈕會重建輸入列 |
| 26 | `passkey` | `/admin/passkey` | handler／管理者（handler 判定） | 管理員（handler） | workspace | 0 | D | **PARTIAL** | 頁面渲染；WebAuthn 註冊／驗證需真實後端 |
| 27 | `password` | `/admin/password` | handler／管理者（handler 判定） | 管理員（handler） | workspace | 0 | D | **PARTIAL** | 頁面渲染；改密碼寫入需真實後端 |
| 28 | `devices` | `/admin/devices` | handler／管理者（handler 判定） | 管理員（handler） | shell | 7 | D H1 | **TESTED** | 裝置清單渲染 |
| 29 | `rest-days` | `/admin/rest-days` | handler／管理者（handler 判定） | 管理員（handler） | shell | 39 | D H1 | **TESTED** | 休息日清單渲染 5 筆、34 顆按鈕全部有反應 |
| 30 | `update-times` | `/admin/update-times` | handler／管理者（handler 判定） | 管理員（handler） | shell | 5 | D H1 | **TESTED** | 更新時間頁渲染 2 筆 |
| 31 | `push-status` | `/admin/push-status` | handler／管理者（handler 判定） | 管理員（handler） | workspace | 0 | D H1 | **TESTED** | 推送狀態頁渲染 4 筆 |
| 32 | `ai` | `/admin/ai` | handler／管理者（handler 判定） | 管理員（handler） | shell | 16 | C10 C11 G2 H1 | **PARTIAL** | 送訊息會打 /ai/opencode/chat（6 個請求）；真實模型回覆需後端 |
| 33 | `health` | `/admin/health` | admin／管理員 | 管理員（handler） | shell | 42 | health-js H1 H2 H3 H4 H4b H5 H5b H6 | **TESTED** | 直開導向 #maintenance、健康資訊真的打 API、一鍵檢查、離開後計時器歸零 |
| 34 | `logs` | `/admin/logs` | admin／管理員 | 管理員（handler） | shell | 10 | D H1 | **TESTED** | 日誌頁渲染 |
| 35 | `activity` | `/admin/activity` | handler／管理者（handler 判定） | 管理員（handler） | shell | 10 | D H1 | **TESTED** | 活動紀錄渲染 4 筆 |
| 36 | `blacklist` | `/admin/blacklist` | admin／管理員 | 管理員（handler） | shell | 15 | D H1 | **TESTED** | 黑名單渲染 6 筆 |
| 37 | `suspensions` | `/admin/suspensions` | admin／管理員 | 管理員（handler） | shell | 12 | D H1 | **TESTED** | 停權管理渲染 3 筆 |
| 38 | `mock` | `/admin/mock` | handler／管理者（handler 判定） | 管理員（handler） | native | 0 | — | **NOT_TESTED** | 內部 demo 頁，routes.json 保留但無使用者入口 |
| 39 | `share-public` | `/pub/share` | share／分享 token 持有者 | 訪客（share token） | brand | 0 | — | **BLOCKED** | 分享連結解鎖比對在 Rust 端 |
| 40 | `share-unlock` | `/pub/share/unlock` | share／分享 token 持有者 | 訪客（share token） | brand | 0 | — | **BLOCKED** | 同上 |
| 41 | `office-public` | `/pub/office` | share／分享 token 持有者 | 訪客（office token） | document | 0 | — | **BLOCKED** | Office 線上預覽授權在 Rust 端 |
| 42 | `logout` | `/admin/logout` | handler／管理者（handler 判定） | 已登入 | native | 0 | B1 | **PARTIAL** | 登出鈕存在且會發出登出請求；fixture 無真實 session 可失效 |
| 43 | `oidc` | `/admin/oidc/authorize` | handler／管理者（handler 判定） | 訪客 | native | 0 | B5 | **BLOCKED** | OIDC 授權碼流程需真實 IdP |
| 44 | `proxy-entry` | `/admin/tc-go` | handler／管理者（handler 判定） | 管理員（handler） | proxy | 0 | — | **BLOCKED** | proxy 需真實上游 Tronclass |
| 45 | `proxy` | `/tc/{*path}` | handler／管理者（handler 判定） | 管理員（handler） | proxy | 0 | — | **BLOCKED** | 同上 |
| 46 | `proxy-course` | `/course/{*path}` | handler／管理者（handler 判定） | 管理員（handler） | proxy | 0 | — | **BLOCKED** | 同上 |
| 47 | `proxy-upload` | `/uploads/{*path}` | handler／管理者（handler 判定） | 管理員（handler） | proxy | 0 | — | **BLOCKED** | 同上 |
| 48 | `proxy-bulletins` | `/bulletin-list` | handler／管理者（handler 判定） | 管理員（handler） | proxy | 0 | — | **BLOCKED** | 同上 |
| 49 | `proxy-bulletins-desc` | `/bulletin-list/{*path}` | handler／管理者（handler 判定） | 管理員（handler） | proxy | 0 | — | **BLOCKED** | 同上 |
| 50 | `scanner` | `/scanner` | tool／工具端點 | 管理員（handler） | brand | 0 | — | **BLOCKED** | 教材掃描需真實 SQLite／檔案系統 |
| 51 | `number` | `/number` | tool／工具端點 | 已登入（session） | brand | 0 | — | **NOT_TESTED** | 極簡數字頁，無使用者入口 |
| 52 | `radar-tool` | `/radar` | tool／工具端點 | 管理員（handler） | brand | 0 | — | **BLOCKED** | 雷達工具需真實後端 |
| 53 | `blocked` | `None` | handler／管理者（handler 判定） | 任何人 | brand | 0 | A5 | **BLOCKED** | 封鎖頁由真實後端判定後才顯示 |
| 54 | `geo-blocked` | `None` | handler／管理者（handler 判定） | 任何人 | brand | 0 | A5 | **BLOCKED** | 地區封鎖需真實後端 IP 判定 |
| 55 | `hosting-blocked` | `None` | handler／管理者（handler 判定） | 任何人 | brand | 0 | A5 | **BLOCKED** | 主機封鎖需真實後端設定 |

## 狀態合計

| 狀態 | 路由數 |
|---|---|
| TESTED | 28 |
| PARTIAL | 8 |
| BLOCKED | 17 |
| NOT_TESTED | 2 |
| **合計** | **55** |

## 使用者流程 × 測項對照

| 流程 | 測項 | 結果 |
|---|---|---|
| 訪客瀏覽公開頁／404 | A1–A4、A6 | 5/6 PASS、1 BLOCKED |
| 登入登出與權限 | B1、B2 已測；B3/B4/B5 BLOCKED | 2/5 PASS、3 BLOCKED |
| 課表／作業／學分／公告／檔案／雷達／AI 核心功能 | C1–C11 | 11/11 PASS |
| 全管理頁渲染 | D（14 頁） | 14/14 PASS |
| 空資料／大量資料／極端值 | E1–E3 | 5/5 PASS |
| 重複操作／快速切頁／重新整理／離線／500／逾時／恢復 | F1–F8 | 9/9 PASS |
| 手機操作（返回鍵、虛擬鍵盤、下載、上傳、預覽、跨頁狀態） | G1–G6 | 7/7 PASS |
| 無效按鈕掃描／假成功／監聽器與計時器洩漏／console error | H1–H4（21 頁） | 23/23 PASS |
| health 啟用 JS | health-js H1–H6、H4b、H5b | 8/8 PASS |
