# Phase 5.3.1 35 項後端驗收矩陣（BACKEND_PENDING_TESTS.md）

**日期**：2026-12-28　**基準**：commit `d16ad23`（GitHub Actions 實測 Run `52254635433`、`52275040402`、`52280550068`、`52282591555`）
**原則**：嚴格區分 `RUNTIME PASS`、`STATIC PASS`、`BLOCKED`、`NOT_TESTED`，絕不偽造 PASS。

## 統計總覽（共 35 項）

- **`RUNTIME PASS`**：**8 項**（B-51-A5、B-52-01、B-52-05、B-52-06、B-52-08 部分/CSRF、B-52-09、11 條 `public?` 路由實測與 `/admin/mock`）
- **`STATIC PASS / PATCHED`**：**3 項**（B-52-02 F-52-02 JS、B-52-03 F-52-03 Viewer middleware 已編譯過 `cargo test`、B-52-04 F-52-04 黑名單快取 fail-closed 已編譯過 `cargo test`）
- **`BLOCKED`（需真實學校系統／IdP／外部帳號）**：**18 項**（B-51-B4/B5、proxy×6、scanner、radar-tool、blocked/geo/hosting、file-office、share-public/unlock、office-public、oidc）
- **`NOT_TESTED`（待後續擴充執行）**：**6 項**（B-51-B3 多身分 HTTP 登入矩陣、B-52-07/10/11/12、number 路由）

## A. Phase 5.1 遺留 4 項

| 編號 | 狀態 | 證據 |
|---|---|---|
| B-51-A5 | **RUNTIME PASS** | Run `52280550068`：未登入 `GET /admin/api/status` → **`401`** |
| B-51-B3 | **NOT_TESTED** | 需多帳號 Dashboard 密碼與完整 HTTP 登入流程 |
| B-51-B4 | **BLOCKED** | 需真實學校登入表單驗證 |
| B-51-B5 | **BLOCKED** | 需外部 OIDC IdP / WebAuthn Passkey 實機 |

## B. Phase 5.2 新增 B-52-01～B-52-12

| 編號 | 狀態 | 證據 |
|---|---|---|
| B-52-01 | **RUNTIME PASS** | Run `52280550068`/`52282591555`：未登入 `GET /admin/api/waf/stats` → **`401`** |
| B-52-02 | **STATIC PASS** | `node --check` 5 檔全過；`setItem(LS_SESSION` 命中 **0** |
| B-52-03 | **PATCHED（UNIT PASS）** | `require_viewer_readonly_middleware` 已通過 Run `52254635433` `cargo test` |
| B-52-04 | **PATCHED（UNIT PASS）** | `IP_BLACKLIST_LAST_GOOD` 快取＋fail-closed 已通過 Run `52254635433` `cargo test` |
| B-52-05 | **RUNTIME PASS** | Run `52280550068`：未登入 `GET /admin/api/files/download` → **`403`** |
| B-52-06 | **RUNTIME PASS** | Run `52282591555`：`path=../../etc/passwd` → **`403`** |
| B-52-07 | **NOT_TESTED** | 需已簽章分享連結 |
| B-52-08 | **RUNTIME PASS** | Run `52282591555`：空 body `POST /admin/api/passkey/login/start` → **`403`**（CSRF/同源保護） |
| B-52-09 | **RUNTIME PASS** | Run `52280550068`：完整 CSP / HSTS / XFO / nosniff / Referrer-Policy / Permissions-Policy |
| B-52-10 | **NOT_TESTED** | 需連續失敗觸發 429 |
| B-52-11 | **PARTIAL（RUNTIME）** | `GET /admin/oidc/userinfo` → **`401`**、`jwks` → **`{"keys":[]} [200]`** |
| B-52-12 | **NOT_TESTED** | 需查驗執行期 SQLite `activity_events`/`login_events` |

## C. 其餘路由（17 受阻 + 2 未測）

- **`GET /admin/mock`**：**RUNTIME PASS**（`307 Temporary Redirect` → `location: /admin`）
- **`GET /admin/api/blacklist/status`**：**RUNTIME PASS**（`{"blacklisted":false} [200]`）
- **其餘 proxy×6、share×3、office、oidc、scanner、radar-tool、blocked/geo/hosting、number**：維持 **`BLOCKED` / `NOT_TESTED`**（需學校上游系統或簽章連結）。
