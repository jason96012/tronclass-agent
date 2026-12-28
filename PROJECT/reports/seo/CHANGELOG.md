# 變更紀錄（CHANGELOG）

分支：`fix/seo-indexability`（base `8dd9bfc`）
主題：`SEO_ROBOTS_V2` / `SEO_SITEMAP_LASTMOD` / `SEO_404_PAGE` / `SEO_THEME_BRIDGE_V1`（fix140）
範圍：**只動 SEO 相關檔案**，未觸碰 Design System 共用資產（`workspace/pages/*.css`、`theme.css`、`navigation.js` 等一律未修改）。

## 1. 修改的既有檔案

### `src/adapters/admin_web/seo.rs`（335 → 400 行）

| 變更 | 內容 | 為什麼 |
|---|---|---|
| 新增 `PRIVATE_PATH_PREFIXES` | 17 條私人路徑前綴，成為 robots 與 noindex 的**單一事實來源** | 舊版 robots 與 `mod.rs` 各自維護清單，必然漂移（正式站已漂移） |
| 新增 `path_is_private_for_search()` | 供 `mod.rs` 直接呼叫（含 `?` / `#` 截斷） | 移除 `mod.rs` 內的重複實作與 4 條 admin 豁免 |
| 重寫 `robots_txt()` | 只輸出 `User-agent: *` 單一群組：`Allow: /` + 由清單產生的 `Disallow`，結尾 `Sitemap:`；**不再對 Bingbot 重複寫一份、不再 Allow 任何 `/admin/*`** | RC-1：舊檔同時邀 Google 爬 403 頁、又被 Lighthouse 判無效 |
| 新增 `sitemap_lastmod()`／`is_iso_date()` | 依序取 `SEO_LASTMOD=YYYY-MM-DD` → 執行檔 mtime → 省略；格式不合格只警告不改寫 | 需求「`lastmod` 反映實際更新時間」，且不得寫假日期 |
| `sitemap_xml()` 加 `<lastmod>` | 只有一個 `<loc>{origin}/</loc>` | 只列有效公開頁 |
| 新增 `NOT_FOUND_HTML` + `not_found_handler()` | `include_str!("static/404.html")`；`/api/`、`/admin/api/`、`/tc/`、`/pub/` 維持純文字 404（不破壞前端錯誤處理）；其餘回 404 HTML + `noindex, nofollow` + `Cache-Control: no-store` | RC-2：未知路徑原本是 0 byte 空 404 |
| `landing_html()` 加 `__LASTMOD__` 替換 | 頁尾、JSON-LD `dateModified`、`og:updated_time` 與 sitemap `lastmod` 同源 | 三處日期一致、不可能洩漏佔位符 |

### `src/adapters/admin_web/mod.rs`

| 變更 | 內容 | 為什麼 |
|---|---|---|
| 刪除 `PUBLIC_ADMIN_PATHS`（4 條豁免）與本地 `PRIVATE_PREFIXES` | `path_is_private_for_search()` 改為轉呼叫 `seo::` | RC-1：`/admin/radar`、`/admin/settings` 原本「允許爬、403、無 noindex」 |
| 路由加 `.fallback(seo::not_found_handler)` | 掛在 `with_state(state)` 之前 | RC-2 |
| `admin_security_headers_middleware` 的 host 隔離 403 分支 | 補 `X-Robots-Tag: noindex, nofollow`（同時保留 `no-store`、`no-referrer`） | 這層在 noindex 中介層之外，原本 403 完全沒有 noindex |
| `admin_security_headers_middleware` 的 `is_tc_proxy_path` 分支 | 代理回應（`/tc`、`/static`、`/api`、`/course`、`/uploads`）一律補 `X-Robots-Tag: noindex, nofollow`，**不動上游 header/CSP** | RC-2＋重複內容：iClass 原始頁掛在我們網域下不該被索引；不動 header 以免重踩 Trusted Types |

### `src/adapters/admin_web/static/landing.html`（427 → 576 行）

| 變更 | 內容 |
|---|---|
| 內容擴充（RC-3） | 新增 3 個段落：`#audience`（適合誰用）、`#scope`（服務範圍與限制）、`#privacy`（資料保存與刪除）；FAQ 6 → **10 組**；頁尾加「最後更新 + Sitemap」與完整導覽 |
| 結構化資料 | JSON-LD 改為 `@graph`：`WebSite`＋**`Organization`**＋**`WebPage`**＋`SoftwareApplication`＋`FAQPage`；FAQ 與可見 `<details>` **逐題一致**（不做 cloaking） |
| meta | `twitter:card` 改 `summary_large_image`、新增 `og:image:type`、`og:image:secure_url`、`og:updated_time`、`<link rel="sitemap">`；`theme-color` 分淺/深色 |
| favicon（RC-1 附帶） | 移除指向 `/admin/pwa/icon-192.png` 的 `<link rel="icon">`（該路徑在 robots 封鎖區），只留根目錄 `/favicon.png`、`/apple-touch-icon.png` |
| 主題一致性（RC-4） | 新增 `SEO_THEME_BRIDGE_V1`：把第一段深色主題的變數（`--fg`、`--muted`、`--brand`、`--line`、`--card`…）重新指向 Design System token（`--tc-*`）；把 `.lead`、`.note`、`.chip`、`.cta p`、`.step`、`.faq details`、`.card` 的寫死淺色換成 token；`h1 .grad` 改 `--tc-brand → --tc-ink`；`a` 改 `color:var(--tc-ink)`（深/淺模式都合格） |
| 可用性 | 頁尾導覽連結 `min-width:44px`（觸控目標）；新增 `.foot-meta` 樣式 |

### 新增檔案

| 檔案 | 行數 | 用途 |
|---|---|---|
| `src/adapters/admin_web/static/404.html` | 70 | 自帶樣式（無外部資源）、沿用 `--tc-*` 變數、淺/深色自適應、`noindex, follow`、回首頁／登入／Sitemap 出口 |
| `checks/seo_check.py` | 453 | 靜態＋HTTP 驗收（S 系列 23 項、L 系列 23 項／每個 base URL），可對本地或正式站跑，輸出 JSON |
| `tools/seo_preview_server.py` | 188 | 不建置 Rust 也能跑起的 SEO 路由鏡像；**直接從 `seo.rs` 解析 `PRIVATE_PATH_PREFIXES`**，避免與 Rust 漂移 |
| `tools/seo_acceptance.py` | 281 | Playwright 驗收（桌機／手機／深色／無 JS／404／a11y／截圖像素對比／Vitals），在進程內啟動預覽伺服器 |
| `reports/seo/**` | — | 本目錄的 8 份報告與 `evidence/` |

## 2. 刻意沒有做的事

- 沒有改 Cloudflare（WAF、Bot Protection、Rate Limiting、Managed robots、DNS、tunnel）。
- 沒有改 Design System 共用 CSS／JS、沒有改任何 `workspace/pages/*`。
- 沒有對 Googlebot 給不同內容（`browser`／`curl`／Googlebot UA 三種取到的 HTML 一致，`local-http-checks.json` L12）。
- 沒有為了讓 noindex 可讀而降低任何認證／授權／WAF。
- 沒有動 `files.`／`cloud.`／`www.`／apex 子網域。
- 沒有 merge main、沒有部署。

## 3. 相容性與風險

| 項目 | 評估 |
|---|---|
| `/api/*`、`/admin/api/*`、`/tc/*`、`/pub/*` 的錯誤格式 | 未知路徑仍為純文字 404，前端依 status code 的處理不受影響 |
| 代理回應新增 `X-Robots-Tag` | 只加回應標頭，不改 body／CSP，iClass 的 Trusted Types 不受影響 |
| 後台 4 頁不再「允許搜尋」 | 這 4 頁本來就需要登入；`noindex` 對已登入使用者的操作沒有任何影響 |
| 首頁 CSS 改動 | 只在 `landing.html` 內部兩段 `<style>`；共用 DS 檔案未動，其他 12 個 workspace 頁面不受影響（回歸：`verify_shell_page --page health` 45/45 PASS） |
| robots 規則改變 | 需要部署後重新在 GSC 檢視「robots.txt 擷取」；舊規則造成的歷史記錄不會立刻消失 |
