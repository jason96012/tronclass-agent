# Phase 5.3.1 效能與執行期實測報告（PERFORMANCE_REPORT.md）

**日期**：2026-12-28　**環境**：GitHub Actions `ubuntu-latest` Runner（**非正式站效能**）

## 1. 獨立服務效能比較（Webhook vs 完整 `admin_web`）

| 指標 | Line Webhook（Run `52278700560`） | 完整 `admin_web`（Run `52280550068`） |
|---|---|---|
| `ready` | `1`（TCP HTTP） | **`1`（`/admin/api/blacklist/status` = `200`）** |
| `cold_start_ms` | `16 ms` | **`474 ms`** |
| 閒置 `rss_kb` | `2048 KB`（~2.0 MB） | **`1976 KB`（~1.9 MB）** |
| 閒置 `cpu_pct` | `0.0%` | **`0.0%`** |
| API 延遲（`n=50`） | N/A（`/admin/api/*` 404） | **`p50=1.18ms` / `p95=1.55ms` / `p99=10.31ms`** |

## 2. 真實 `admin_web` HTTP 安全與契約實測（Run `52280550068`）

| 測項 | HTTP 回應碼 | 判定 |
|---|---|---|
| `GET /admin/api/waf/stats`（未登入，**F-52-01**） | **`401`** | **RUNTIME PASS** |
| `GET /admin/api/status`（未登入，**B-51-A5**） | **`401`** | **RUNTIME PASS** |
| `GET /admin/api/files/download?path=../../etc/passwd`（**B-52-05/06**） | **`403`** | **RUNTIME PASS** |
| `GET /admin/api/blacklist/status`（public?） | **`200`** | **RUNTIME PASS** |
| `GET /admin/oidc/userinfo`（public?） | **`401`** | **RUNTIME PASS** |
| `GET /admin/oidc/jwks`（public?） | **`200`** | **RUNTIME PASS** |
| `GET /admin/mock`（public?） | **`307`** | **RUNTIME PASS** |
| `GET /admin/oidc/authorize` / `POST /admin/oidc/token` | `404` | 需另行確認路由契約 |

## 3. 實測安全標頭（**B-52-09 RUNTIME PASS**）

- `content-security-policy`：含 `script-src-attr 'none'`、`require-trusted-types-for 'script'`、`trusted-types default dompurify`、`frame-ancestors 'none'`、`object-src 'none'`、`block-all-mixed-content`、`upgrade-insecure-requests`。
- `x-content-type-options: nosniff`、`x-frame-options: DENY`、`referrer-policy: no-referrer`、`strict-transport-security: max-age=31536000; includeSubDomains; preload`、完整 `permissions-policy`。
