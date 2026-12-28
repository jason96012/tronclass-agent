# 導覽清單（NAVIGATION_INVENTORY）— Phase 3.3

來源：`src/adapters/admin_web/static/workspace/routes.json`（Phase 3.3 交付版本）；驗證結果見 `PHASE3.3-ACCEPTANCE.md`。

路由總數 **55**：
- **Shell 掛載頁面 16 條**（同一個 App Shell 內切換，不整頁重載）
- **宿主內部分頁 8 條**（dashboard 自己的 view，不是獨立頁面）
- **獨立頁面 18 條**（整頁載入，shell=false、host=false）
- **必要外部流程 20 條**（登入／登出／OAuth／代理與分享連結，本來就必須離開 shell）

## 1. Shell 掛載頁面（shell=true，共 18 條）

| route id | URL | 麵包屑 | factory／樣式白名單 |
| --- | --- | --- | --- |
| `homework` | `/admin/homework` | 作業管理 | `homework.js`／`homework.css` |
| `bulletins` | `/admin/bulletins` | 學校公告 | `bulletins.js`／`bulletins.css` |
| `credits` | `/admin/credits` | 學分狀態 | `credits.js`／`credits.css` |
| `detection-schedule` | `/admin/detection-schedule` | 偵測排程 | `detection-schedule.js`／`detection-schedule.css` |
| `settings` | `/admin/settings` | 個人設定 | `settings.js`／`settings.css` |
| `notifications` | `/admin/notifications` | 通知設定 | `notifications.js`／`notifications.css` |
| `devices` | `/admin/devices` | 裝置管理 | `devices.js`／`devices.css` |
| `rest-days` | `/admin/rest-days` | 休息日 | `rest-days.js`／`rest-days.css` |
| `update-times` | `/admin/update-times` | 更新時間 | `update-times.js`／`update-times.css` |
| `activity` | `/admin/activity` | 活動紀錄 | `activity.js`／`activity.css` |
| `shares` | `/admin/shares` | 分享管理 | `shares.js`／`shares.css` |
| `blacklist` | `/admin/blacklist` | IP 黑名單 | `blacklist.js`／`blacklist.css` |
| `suspensions` | `/admin/suspensions` | 停權管理 | `suspensions.js`／`suspensions.css` |
| `logs` | `/admin/logs` | 系統日誌 | `logs.js`／`logs.css` |
| `health` | `/admin/health` | 系統健康 | `health.js`／`health.css` |
| `timetable` | `/admin/timetable` | 課表 | `timetable.js`／`timetable.css`（Phase 3.4；宿主分頁 `timetable-view` 以 `shellRedirect` 指過來，`nativeRedirect` 已解除） |
| `radar` | `/admin/radar` | 雷達點名 | `radar.js`／`radar.css`（Phase 3.4；`OUTSIDE_CONTENT_ROOT_V1`：`#saveBarMobile` 搬進內容根） |
| `radar-input` | `/admin/radar/input` | 雷達設定 | `radar-input.js`／`radar-input.css`（Phase 3.4；同上；網址是 `/admin/radar/input`，不是 `/admin/radar-input`） |

全部具備：獨立 URL、直接開啟、上一頁／下一頁、離開後 CSS 與計時器停用、頁面自有的確認框（不呼叫原生 `confirm()`）。

六個管理頁（activity／shares／blacklist／suspensions／logs／health）另外滿足：
header 動作搬進內容區（header 不匯入）、`#toast` 等 id 不與宿主撞名、
`logs`／`health` 的 `setInterval` 在卸載時全部清除、危險操作一律走 `askOwnConfirm`。

## 2. 宿主內部分頁（host=true，共 8 條）

| route id | URL | 分頁（view） | 說明 |
| --- | --- | --- | --- |
| `overview` | `/admin#overview` | `overview` | 總覽（已定稿，本輪未動） |
| `accounts` | `/admin#accounts` | `accounts` | 帳號管理（分頁） |
| `materials-view` | `/admin#materials` | `materials` | 教材雲端硬碟（分頁） |
| `attendance` | `/admin#rollcall` | `rollcall` | 點名紀錄（分頁） |
| `timetable-view` | `/admin#timetable` | `timetable` | 課表（分頁） |
| `maintenance` | `/admin#maintenance` | `maintenance` | 維護工具（分頁） |
| `dashboard` | `/admin/dashboard` | `overview` | 管理總覽（直達 /admin/dashboard，掛在 overview 分頁） |
| `me` | `/admin/me` | `overview` | 我的頁面（掛在 overview 分頁） |

這些是 dashboard 內建的 view，切換由既有 legacy handler 負責，Phase 3 未改動。

## 3. 獨立頁面（整頁載入，共 16 條）

| route id | URL | 麵包屑 | 權限 |
| --- | --- | --- | --- |
| `files` | `/admin/files` | 教材雲端硬碟 | handler |
| `timetable` | `/admin/timetable` | 課表 | handler |
| `shares` | `/admin/shares` | 分享管理 | admin |
| `passkey` | `/admin/passkey` | Passkey | handler |
| `password` | `/admin/password` | 密碼管理 | handler |
| `push-status` | `/admin/push-status` | 推播狀態 | handler |
| `ai` | `/admin/ai` | AI 工具 | handler |
| `health` | `/admin/health` | 系統健康 | admin |
| `logs` | `/admin/logs` | 系統日誌 | admin |
| `activity` | `/admin/activity` | 活動紀錄 | handler |
| `blacklist` | `/admin/blacklist` | 黑名單 | admin |
| `suspensions` | `/admin/suspensions` | 停權管理 | admin |
| `mock` | `/admin/mock` | 模擬點名 | handler |
| `blocked` | `—` | 封禁頁 | handler |
| `geo-blocked` | `—` | 地區限制 | handler |
| `hosting-blocked` | `—` | 網路位置限制 | handler |

尚未遷移（Phase 3.3+ 候選）：仍以整頁載入，行為與 Phase 3 之前相同。

## 4. 必要外部流程（共 20 條）

| route id | URL | 說明 |
| --- | --- | --- |
| `landing` | `/` | 未登入的介紹頁 |
| `entry` | `/admin` | 管理入口（決定要進 dashboard 或登入） |
| `file-preview` | `/admin/api/files/preview` | 教材預覽（回傳檔案） |
| `file-office` | `/admin/api/files/office-embed` | Office embed |
| `file-download` | `/admin/api/files/download` | 教材下載 |
| `homework-alias` | `/homework` | 舊網址 `/homework` → 轉 /admin/homework |
| `share-public` | `/pub/share` | 公開分享頁（無 session） |
| `share-unlock` | `/pub/share/unlock` | 分享密碼驗證 |
| `office-public` | `/pub/office` | Office 線上預覽 |
| `logout` | `/admin/logout` | 登出（必須整頁，session 會失效） |
| `oidc` | `/admin/oidc/authorize` | OIDC 授權端點 |
| `proxy-entry` | `/admin/tc-go` | Tronclass 外部課程入口 |
| `proxy` | `/tc/{*path}` | Tronclass 內容代理 |
| `proxy-course` | `/course/{*path}` | 課程頁代理 |
| `proxy-upload` | `/uploads/{*path}` | 附件代理 |
| `proxy-bulletins` | `/bulletin-list` | 公告代理 |
| `proxy-bulletins-desc` | `/bulletin-list/{*path}` | 公告內容代理 |
| `scanner` | `/scanner` | 掃碼小工具（獨立視窗） |
| `number` | `/number` | 數字點名小工具 |
| `radar-tool` | `/radar` | 雷達小工具 |

## 5. 已遷移頁面的入口（可達性）

| 頁面 | shell 內入口 | 直開 |
| --- | --- | --- |
| 作業截止倒數 | 總覽分頁列「作業截止」／手機「更多」 | `/admin/homework` |
| 學分狀態 | 總覽分頁列「學分狀態」／手機「更多」 | `/admin/credits` |
| 學校公告 | 總覽分頁列「學校公告」／手機「更多」 | `/admin/bulletins` |
| 偵測排程 | 總覽分頁列「點名排程」／手機「更多」 | `/admin/detection-schedule` |
| 個人設定 | 導覽列齒輪分頁 → 快捷設定面板 →「更多設定」／手機「更多」 | `/admin/settings` |
| 通知設定 | 設定頁「通知」分類卡片（手機：通知圖示） | `/admin/notifications` |
| 裝置管理 | 設定頁「帳號與安全」分類卡片 | `/admin/devices` |
| 休息日與寒暑假 | 設定頁「其他」分類卡片 | `/admin/rest-days` |
| 更新時間 | 設定頁「其他」分類卡片 | `/admin/update-times` |
| 活動紀錄 | 總覽「快速存取」／手機「更多」 | `/admin/activity` |
| IP 黑名單 | 設定頁分類卡片／手機「更多」 | `/admin/blacklist` |
| 停權管理 | 設定頁分類卡片／手機「更多」 | `/admin/suspensions` |
| 分享管理 | **無 shell 內入口**（只有側欄「維護工具」群組的一般連結與直開） | `/admin/shares` |
| 系統日誌 | **無 shell 內入口** | `/admin/logs` |
| 系統健康 | **無 shell 內入口**（引導卡片指向 Dashboard 維護分頁） | `/admin/health` |

> **入口缺口（已知，非本輪新增）**：`shares`／`logs`／`health` 三頁在桌機側欄與手機「更多」面板都
> **沒有**可見連結，只能靠直接輸入網址或由控制器導覽。因此這三頁的「手機真實 tap 入口」驗證
> 不成立——驗收腳本以 `TronclassWorkspace.navigate()` 進入，並在本報告與 `PHASE3.3-ACCEPTANCE.md`
> 標明為缺口，不宣稱為通過。`activity`／`blacklist`／`suspensions` 有真實入口，使用 Playwright `tap()`。
>
> 通知／裝置／休息日／更新時間在 dashboard 上沒有獨立連結，入口就是設定頁的分類卡片；
> 驗證腳本走的正是這條路徑（先進設定頁、切分類、再點卡片），因此同時驗證了
> 「頁面之間在 shell 內互跳」。

## 6. 新增／變更的資源白名單（PAGE_SCRIPTS／PAGE_STYLES）

`workspace.rs` 已加入：`settings.js/.css`、`notifications.js/.css`、`devices.js/.css`、
`rest-days.js/.css`、`update-times.js/.css`、`activity.js/.css`、`shares.js/.css`、`blacklist.js/.css`、
`suspensions.js/.css`、`logs.js/.css`、`health.js/.css`。沒有任何 inline script／style 留在 HTML 內。

> 注意：白名單是以 `include_str!` 加入 `workspace.rs`，本輪**未編譯**（`cargo` 禁止），
> 編譯面屬未驗證；CSP／Trusted Types／DOMPurify 沒有放寬。

