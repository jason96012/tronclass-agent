# 後續真實後端驗收清單（BACKEND PENDING TESTS）

**用途**：把所有「本階段無法驗證」的項目集中成一張可執行清單。
任何人只要在**允許編譯與部署**的環境（下一階段）按表操作，就能把這些從 `BLOCKED` 變成有結論。

**本階段狀態**：全部 **BLOCKED**（使用者明令禁止 `cargo`／`rustc`／Docker build／正式部署）。
**絕不可**在 Phase 5.2 的報告裡把下列任一項標成 PASS。

前置（每個環境做一次）：

```bash
bash tools/_srv_restart.sh                     # 本機 fixture（前端用）
cargo build --release                           # ← Phase 5.3 才可執行
cargo test                                      # ← Phase 5.3 才可執行
TRONCLASS_ALLOW_INSECURE_LOCAL_HTTP=1 ./target/release/<binary>   # 本機隔離
```

---

## A. Phase 5.1 遺留的 4 項 BLOCKED 測項

| 編號 | 測項 | 如何驗（真實後端） | 通過條件 |
|---|---|---|---|
| B-51-A5 | 未登入直開管理頁會被伺服器擋下並導回入口 | 無 cookie 直接 `GET /admin/dashboard`、`/admin/files`、`/admin/api/status` | HTML 頁面導向登入；API 回 401 `{"error":"unauthorized"}`；不得回任何資料 |
| B-51-B3 | 非管理員權限矩陣 | 建三個帳號：admin／一般使用者／viewer，逐一 `curl` §5 的 POST 端點 | 一般使用者對他人 `account_id` → 401；viewer 見 B-52-03；admin 全通 |
| B-51-B4 | 登入表單（帳密、記住帳號、錯誤訊息） | 正確／錯誤密碼各一次；連錯 6 次看 429 與自動黑名單；勾「記住帳號」 | 錯誤訊息不洩漏帳號是否存在；第 6 次 429；黑名單生效 |
| B-51-B5 | OIDC／Passkey 真實認證流程 | `/admin/oidc/*`（目前一律 401）、Passkey 註冊＋登入 | 401 契約不變；Passkey 只在使用者自己的帳號生效 |

## B. Phase 5.1 遺留的 17 條受阻路由

| # | 路由 | 驗什麼 |
|---|---|---|
| 1 | `entry` `/admin` | 登入表單送出、CSRF 拒絕時的錯誤訊息、`must_change_password` 導向 |
| 2 | `file-office` | Office 線上預覽的 `src` 簽章過期／竄改 → 403 |
| 3 | `share-public` `/pub/share` | 簽章正確可讀、`path` 被改一個字元 → 403、撤銷後 → 403 |
| 4 | `share-unlock` `/pub/share/unlock` | 錯誤密碼 20 次 → 429；成功後 cookie 只在 `/pub` 生效 |
| 5 | `office-public` `/pub/office` | 同上（office purpose 簽章） |
| 6 | `oidc` | 見 B-51-B5 |
| 7-12 | `proxy-entry`、`proxy`、`proxy-course`、`proxy-upload`、`proxy-bulletins`、`proxy-bulletins-desc` | 非 GET 需同源 `Origin`＋代理 CSRF；跨來源 POST → 403；未帶 grant → 401 |
| 13 | `scanner` | 掃描結果只回本人帳號的教材 |
| 14 | `radar-tool` | 僅 admin；非 admin → 401 |
| 15-17 | `blocked`、`geo-blocked`、`hosting-blocked` | 黑名單／地區／機房限制實際生效，且「聯絡管理員」申請可送出（CSRF 豁免） |

## C. Phase 5.1 的 2 條 NOT_TESTED 路由

| # | 路由 | 說明 |
|---|---|---|
| 1 | `mock` `/admin/mock` | 只做 302 → `/admin`；確認不因誤開而洩漏任何資料 |
| 2 | `number` | 極簡數字頁；確認無使用者入口且不回敏感內容 |

## D. Phase 5.2 fixture 測項 S8–S17（10 項）

| 編號 | 測項 | 通過條件 |
|---|---|---|
| B-52-01 | **F-52-01 修復驗證**：未登入 `GET /admin/api/waf/stats` | 401 `{"error":"unauthorized"}`；admin session 才回統計；非 admin session 也 401 |
| B-52-02 | **F-52-02 修復驗證（前端）** | 部署後開 `/admin/timetable?token=x`：DevTools Application → localStorage 無 `tronclass_admin_session`；`tronAdminToken()` 回 `''` |
| B-52-03 | **F-52-03 決策**：viewer 寫入邊界 | 若決定維持現狀 → 修正註解；若補 middleware → viewer 對 `POST /admin/api/files/upload`、`/admin/api/action` 回 403，且 logout／refresh／password／client-log 仍可用 |
| B-52-04 | **F-52-04**：DB 故障時的黑名單行為 | 讓 SQLite 唯讀／鎖住，確認 `/admin/*` 對黑名單 IP 仍拒絕（fail-closed）或明確接受 fail-open |
| B-52-05 | 未登入存取檔案端點 | `GET /admin/api/files/download?path=…`、`/preview`、`/homework/file` 皆 401 |
| B-52-06 | 路徑穿越（檔案端點） | `path=../../etc/passwd`、`path=/etc/passwd`、`path=C:\\x`、`path=a%00b`、symlink 指向 root 外 → 全部 4xx，且無檔案內容 |
| B-52-07 | 分享簽章／IDOR | 有效簽章可讀；改 `path`／`exp`／`sid` 任一 → 403；已撤銷 → 403 |
| B-52-08 | 缺少 `X-CSRF-Token` 的寫入 | `POST /admin/api/settings`（帶有效 cookie、正確 Origin）→ 403 `missing or invalid csrf token` |
| B-52-09 | 安全標頭實際值 | `curl -I` 檢查 `CSP`（含 `script-src-attr 'none'`、`require-trusted-types-for`）、`HSTS`、`XFO`、`COOP`、`Referrer-Policy`、`Permissions-Policy`、`nosniff` |
| B-52-10 | 登入速率限制與 IP 黑名單 | 同 IP／同帳號 6 次失敗 → 429；>5 次失敗後 IP 進黑名單；IPv6 輪換無效 |
| B-52-11 | OIDC／Passkey 邊界 | `/admin/oidc/authorize|token|userinfo` 一律 401；Passkey 不能用他人 `username` 註冊 |
| B-52-12 | 審計紀錄內容 | 登入成功／失敗、黑名單、分享撤銷、管理員操作都在 `activity_events`／`login_events`；欄位不含密碼／token |

## E. 本階段**無法**執行、但仍列為待辦的檢查

| 項目 | 原因 |
|---|---|
| `cargo clippy -- -D warnings`、`cargo audit` | 禁 `cargo` |
| 相依套件 CVE 掃描（前端＋後端） | 禁外部連線／安裝 |
| 滲透測試與 fuzz | 只允許 fixture，對 fixture 做攻擊無意義 |
| TLS 憑證鏈與密碼套件 | 由反向代理／Cloudflare 提供，不在 repo |
| 多副本 session 一致性 | 需真實部署 |

---

## F. 建議執行順序（最快把 BLOCKED 清零）

1. `cargo build --release` → 若 F-52-01 的 patch 有語法問題，會在這一關就現形（唯一未編譯的 Rust 改動，
   只動 `waf/telemetry.rs` 一個函式簽章＋3 行授權檢查）。
2. `cargo test` → 既有的 Rust 測試（含 `workspace.rs` 的 `shell_page_assets_match_registry`）。
3. B-52-01、B-52-08、B-52-09、B-52-06（單一 `curl` 就能驗，最快）。
4. B-51-A5、B-51-B3、B-52-03（需要多組帳號，決定 viewer 語意）。
5. 其餘 proxy／OIDC／Passkey／審計（需要學校系統或 IdP 沙箱）。
