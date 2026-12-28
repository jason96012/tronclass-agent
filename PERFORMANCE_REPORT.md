# Phase 5.3.1 效能與執行期實測報告（PERFORMANCE_REPORT.md）

**日期**：2026-12-28　**環境**：GitHub Actions `ubuntu-latest` Runner（**非正式站效能**）

## 1. 獨立服務效能比較（Webhook vs 完整 `admin_web`）

| 指標 | Line Webhook（Run `52278700560`） | 完整 `admin_web`（Run `52282591555`） |
|---|---|---|
| `ready` | `1`（TCP HTTP） | **`1`（`/admin/api/blacklist/status` = `200`）** |
| `cold_start_ms` | `16 ms` | **`495 ms`** |
| 負載前 `rss_kb` | `2048 KB`（~2.0 MB） | **`1988 KB`（~1.9 MB）** |
| 負載後 `rss_after_load_kb` | N/A | **`1988 KB`（Δ = `0 KB`）** |
| 閒置 `cpu_pct` | `0.0%` | **`0.0%`** |

## 2. 完整 `admin_web` 並行延遲實測（Run `52282591555`，共 350 筆請求）

| 並行數 `c` | 樣本數 `n` | P50 | P95 | P99 |
|---|---|---|---|---|
| `1` | `50` | **`1.16 ms`** | **`1.58 ms`** | **`11.71 ms`** |
| `10` | `100` | **`6.06 ms`** | **`10.13 ms`** | **`13.16 ms`** |
| `25` | `100` | **`15.90 ms`** | **`20.80 ms`** | **`29.75 ms`** |
| `50` | `100` | **`19.00 ms`** | **`27.52 ms`** | **`30.58 ms`** |

## 3. 真實 `admin_web` `public?` 與安全契約實測（Run `52282591555`）

| 路由 | 實測回應 | 判定 |
|---|---|---|
| `GET /admin/api/blacklist/status` | `{"blacklisted":false} [HTTP 200]` | **PASS**（無敏感資訊外洩） |
| `GET /admin/mock` | `307 Temporary Redirect` → `location: /admin` | **PASS**（無資料洩漏） |
| `GET /admin/oidc/jwks` | `{"keys":[]} [HTTP 200]` | **PASS**（僅空陣列） |
| `GET /admin/oidc/userinfo` | `401` | **PASS** |
| `GET /admin/api/waf/stats`（未登入，**F-52-01**） | **`401`** | **RUNTIME PASS** |
| `GET /admin/api/files/download?path=../../etc/passwd` | **`403`** | **RUNTIME PASS** |
| `POST /admin/api/passkey/login/start`（空 body） | **`403`** | **PASS**（同源/CSRF 防護生效） |
| `GET /admin/api/geo-restrict/access-status` | `200` | **PASS** |
| `GET /.well-known/openid-configuration` / `/admin/oidc/.well-known/openid-configuration` / `/admin/oidc/authorize` / `POST /admin/oidc/token` | `404` | 需另行確認 OIDC 路由註冊 |

> 完整原始日誌已保存於 GitHub Actions Artifact `phase53-runtime-artifacts`（Run `52282591555`）。
