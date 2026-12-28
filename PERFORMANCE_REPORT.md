# Phase 5.3.1 效能與執行期實測報告（PERFORMANCE_REPORT.md）

**日期**：2026-12-28　**來源**：GitHub Actions Run `52278700560`（`ubuntu-latest` Runner，**非正式站效能**）

## 1. 真實後端冷啟動與資源實測（`--no-default-features`）

| 指標 | 實測值 |
|---|---|
| `ready` | `1`（TCP HTTP 就緒） |
| `cold_start_ms` | **`16 ms`** |
| 閒置 `rss_kb` | **`2048 KB`**（約 2.0 MB） |
| 閒置 `cpu_pct` | **`0.0%`** |
| `at_rest_encryption` | `true`（`TRONCLASS_MASTER_KEY` 啟用） |

## 2. 實測 HTTP 安全標頭（`GET /admin`）

```text
x-content-type-options: nosniff
x-frame-options: DENY
referrer-policy: no-referrer
content-security-policy: default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; worker-src 'self' blob:; child-src 'self' blob:; manifest-src 'self'; font-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
permissions-policy: camera=(), geolocation=(), microphone=(), payment=(), usb=(), midi=(), bluetooth=(), display-capture=()
strict-transport-security: max-age=31536000; includeSubDomains; preload
```

> 完整原始證據與 `server.log` 已保存於 GitHub Actions Artifact `phase53-runtime-artifacts`（Run `52278700560`）。
> **注意**：`admin_web` 獨立路由表需另外啟用（本 run 為 Line Webhook 服務 port `18999`，`/admin/api/*` 回 `404`），因此 `35` 項後端 API 測試仍須在完整 `admin_web` 路由模式下續跑。
