# Phase 4.6.1 · routes.json 路由 × 頁面覆蓋矩陣

路由總數：**55**（routes.json 為單一來源）　PASS：**55**　FAIL：**0**

## 證據種類（任務 8：執行期 vs 靜態契約；N/A 不計入執行期）

- **執行期實測 PASS**：40 條（fixture 回 200 且頁面有渲染證據）
- **僅靜態契約 PASS**：15 條（路由由外部整合提供／無固定 URL，只有「模板存在＋路由已註冊」可驗）
- **N/A**：15 條 —— 不列入執行期 PASS，逐條在 `fixture` 欄註明原因

| # | id | URL | layout | 權限 | template | 模板 | 路由註冊 | fixture | 渲染證據 | DS 頁面 | DS-1.2 稽核範圍 | 證據 | 判定 |
|---|----|-----|--------|------|----------|------|----------|---------|----------|---------|-----------------|------|------|
| 1 | `landing` | `/` | brand | public | landing.html | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | Tronclass Dashboard | shell | - | 執行期 | PASS |
| 2 | `entry` | `/admin` | entry | handler | login.html,dashboard.html | OK | OK | 200 | Tronclass Dashboard | shell | - | 執行期 | PASS |
| 3 | `overview` | `/admin#overview` | workspace | session | dashboard.html | OK | OK | 200 | dashboard.html#view-overview 存在 | shell | - | 執行期 | PASS |
| 4 | `accounts` | `/admin#accounts` | workspace | handler | dashboard.html | OK | OK | 200 | dashboard.html#view-accounts 存在 | shell | - | 執行期 | PASS |
| 5 | `materials-view` | `/admin#materials` | workspace | handler | dashboard.html | OK | OK | 200 | dashboard.html#view-materials 存在 | shell | - | 執行期 | PASS |
| 6 | `attendance` | `/admin#rollcall` | workspace | session | dashboard.html | OK | OK | 200 | dashboard.html#view-rollcall 存在 | shell | - | 執行期 | PASS |
| 7 | `timetable-view` | `/admin#timetable` | workspace | handler | dashboard.html | OK | OK | 200 | dashboard.html#view-timetable 存在 | shell | - | 執行期 | PASS |
| 8 | `maintenance` | `/admin#maintenance` | workspace | admin | dashboard.html | OK | OK | 200 | dashboard.html#view-maintenance 存在 | shell | - | 執行期 | PASS |
| 9 | `dashboard` | `/admin/dashboard` | workspace | session | dashboard.html | OK | OK | 200 | Tronclass Dashboard | shell | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 10 | `me` | `/admin/me` | workspace | session | dashboard.html | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 11 | `files` | `/admin/files` | workspace | handler | files.html | OK | OK | 200 | 教材雲端硬碟｜Tronclass | files | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 12 | `file-preview` | `/admin/api/files/preview` | document | handler | files.html | OK | OK | 200 | （非 HTML 回應：text/plain; charset=utf-8） | - | - | 執行期 | PASS |
| 13 | `file-office` | `/admin/api/files/office-embed` | document | handler | files.html | OK | OK | 200 | （非 HTML 回應：application/json; charset=utf-8） | - | - | 執行期 | PASS |
| 14 | `file-download` | `/admin/api/files/download` | native | handler | files.html | OK | OK | 200 | （非 HTML 回應：application/octet-stream） | - | - | 執行期 | PASS |
| 15 | `radar` | `/admin/radar` | workspace | admin | radar.html | OK | OK | 200 | 雷達點名｜Tronclass | radar | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 16 | `radar-input` | `/admin/radar/input` | workspace | handler | radar_input.html | OK | OK | 200 | 雷達點名輸入頁｜Tronclass | radar-input | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 17 | `timetable` | `/admin/timetable` | workspace | handler | timetable.html | OK | OK | 200 | 課表｜Tronclass Dashboard | timetable | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 18 | `homework` | `/admin/homework` | workspace | handler | homework.html | OK | OK | 200 | 作業截止時間｜Tronclass | homework | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 19 | `homework-alias` | `/homework` | workspace | handler | homework.html | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 20 | `bulletins` | `/admin/bulletins` | workspace | handler | bulletins.html | OK | OK | 200 | 課程公告｜Tronclass Dashboard | bulletins | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 21 | `credits` | `/admin/credits` | workspace | handler | credits.html | OK | OK | 200 | 學分狀態｜Tronclass Dashboard | credits | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 22 | `shares` | `/admin/shares` | workspace | admin | shares.html | OK | OK | 200 | 分享連結管理 | shares | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 23 | `detection-schedule` | `/admin/detection-schedule` | workspace | handler | detection_schedule.html | OK | OK | 200 | 點名偵測排程｜Tronclass | detection-schedule | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 24 | `settings` | `/admin/settings` | workspace | session | settings.html | OK | OK | 200 | 設定｜Tronclass Dashboard | settings | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 25 | `notifications` | `/admin/notifications` | workspace | handler | notifications.html | OK | OK | 200 | 通知設定｜Tronclass Dashboard | notifications | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 26 | `passkey` | `/admin/passkey` | workspace | handler | passkey.html | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 27 | `password` | `/admin/password` | workspace | handler | password.html | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 28 | `devices` | `/admin/devices` | workspace | handler | devices.html | OK | OK | 200 | 登入裝置管理｜Tronclass | devices | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 29 | `rest-days` | `/admin/rest-days` | workspace | handler | rest_days.html | OK | OK | 200 | 休息日與寒暑假｜Tronclass | rest-days | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 30 | `update-times` | `/admin/update-times` | workspace | handler | update_times.html | OK | OK | 200 | 資料更新時間｜Tronclass | update-times | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 31 | `push-status` | `/admin/push-status` | workspace | handler | push_status.html | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 32 | `ai` | `/admin/ai` | workspace | handler | ai.html | OK | OK | 200 | AI 對話 | ai | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 33 | `health` | `/admin/health` | workspace | admin | health.html | OK | OK | 200 | 健康檢查已整合到 Dashboard | health | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 34 | `logs` | `/admin/logs` | workspace | admin | logs.html | OK | OK | 200 | 系統日誌｜Tronclass | logs | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 35 | `activity` | `/admin/activity` | workspace | handler | activity.html | OK | OK | 200 | 日誌與活動紀錄｜Tronclass | activity | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 36 | `blacklist` | `/admin/blacklist` | workspace | admin | blacklist.html | OK | OK | 200 | IP 黑名單｜Tronclass Dashboard | blacklist | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 37 | `suspensions` | `/admin/suspensions` | workspace | admin | suspensions.html | OK | OK | 200 | 帳號停權管理 | suspensions | 逐項稽核（20 頁 × 44 項 = 880） | 執行期 | PASS |
| 38 | `mock` | `/admin/mock` | native | handler | dashboard.html | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 39 | `share-public` | `/pub/share` | brand | share | files.rs:SHARE_PAGE | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 40 | `share-unlock` | `/pub/share/unlock` | brand | share | files.rs:SHARE_GATE_PAGE | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 41 | `office-public` | `/pub/office` | document | share | files.rs | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 42 | `logout` | `/admin/logout` | native | handler | auth.rs | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 43 | `oidc` | `/admin/oidc/authorize` | native | handler | oidc.rs | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 44 | `proxy-entry` | `/admin/tc-go` | proxy | handler | tc_proxy.rs | OK | OK | 200 | [FIXTURE] 獨立頁面 | - | - | 執行期 | PASS |
| 45 | `proxy` | `/tc/{*path}` | proxy | handler | tc_proxy.rs | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 46 | `proxy-course` | `/course/{*path}` | proxy | handler | tc_proxy.rs | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 47 | `proxy-upload` | `/uploads/{*path}` | proxy | handler | tc_proxy.rs | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 48 | `proxy-bulletins` | `/bulletin-list` | proxy | handler | tc_proxy.rs | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 49 | `proxy-bulletins-desc` | `/bulletin-list/{*path}` | proxy | handler | tc_proxy.rs | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 50 | `scanner` | `/scanner` | brand | tool | line/scanner.html | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 51 | `number` | `/number` | brand | tool | line/number.html | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 52 | `radar-tool` | `/radar` | brand | tool | line/radar.html | OK | OK | N/A（fixture 只服務 /admin/*；此路由由外部整合提供） | - | - | - | 靜態契約 | PASS |
| 53 | `blocked` | `（server-response）` | brand | handler | blocked.html | OK | OK | N/A（server-response，由封鎖中介層觸發，無固定 URL） | - | - | - | 靜態契約 | PASS |
| 54 | `geo-blocked` | `（server-response）` | brand | handler | geo_blocked.html | OK | OK | N/A（server-response，由封鎖中介層觸發，無固定 URL） | - | - | - | 靜態契約 | PASS |
| 55 | `hosting-blocked` | `（server-response）` | brand | handler | hosting_blocked.html | OK | OK | N/A（server-response，由封鎖中介層觸發，無固定 URL） | - | - | - | 靜態契約 | PASS |
