# 修復前後對照（BEFORE_AFTER）

- **BEFORE**：正式站 `https://dashboard.jasoncloudserver.me/`（部署中的舊版），2026-12-28 唯讀實測。
- **AFTER**：分支 `fix/seo-indexability` 的程式碼，於本地以 `tools/seo_preview_server.py`（直接解析 `seo.rs` 的規則）＋真實 HTTP／Playwright／Lighthouse 量測。
- ⚠️ AFTER 是**本地量測**，不是正式站。正式站要等部署後才能重測（`DEPLOYMENT.md` 有指令），依約束本次不部署。

## 1. 逐項對照

| 項目 | BEFORE（正式站實測） | AFTER（本地實測） |
|---|---|---|
| 首頁狀態碼 | 200 | 200 |
| 首頁 HTML 大小 | 24,956 B | 33,623 B |
| 首頁可見文字（無 JS） | 2,007 字元 | **3,431 字元** |
| H2 / H3 數 | 5 / 18 | **8 / 25** |
| FAQ 題數（可見 `<details>`） | 6 | **10** |
| JSON-LD 節點 | `WebSite`、`SoftwareApplication`、`FAQPage` | `WebSite`、**`Organization`**、**`WebPage`**、`SoftwareApplication`、`FAQPage` |
| JSON-LD 與可見內容一致 | 是（6 題皆在頁面） | 是（10 題逐題一致，`S7` PASS） |
| 首頁引用被封鎖路徑 | **是**（`/admin/pwa/icon-192.png`） | 否 |
| 外部 JS／CSS／字型 | 0 | 0 |
| `robots.txt` 大小 | 4,219 B（Cloudflare 段 + 應用段） | 685 B（應用段；CF 段仍會在邊緣注入） |
| `robots.txt` `User-agent: *` 規則數 | 31（且與 Bingbot 群組重複一份） | **18**（`Allow: /` + 17 條 `Disallow`） |
| `robots.txt` 允許後台頁 | **4 條**（`/admin/radar`、`/admin/bulletins`、`/admin/settings`、`/admin/blacklist`） | **0 條** |
| `robots.txt` 有效性（Lighthouse 稽核） | **無效**（`Content-Signal` 未知指令） | 有效（本地檔案無未知指令；CF 段仍存在 → 需使用者決定） |
| `robots.txt` 宣告 Sitemap | 是 | 是 |
| `sitemap.xml` `<loc>` 數 | 1（首頁） | 1（首頁） |
| `sitemap.xml` `<lastmod>` | **缺** | 有（`SEO_LASTMOD` 或執行檔 mtime，格式驗證） |
| 未知路徑（`/nonexistent-xyz`） | 404，**body 0 B、無 content-type、無 noindex** | **404 + 404 頁 HTML + `noindex, nofollow` + `no-store`** |
| `/index.html` | 404 空 body | 404 404 頁（帶 noindex） |
| `/healthz` | 200、無 noindex（但 robots `Disallow`） | 200 + `noindex, nofollow`（與 robots 一致） |
| `/admin`、`/admin/timetable` | 403 + `noindex, nofollow` | 403 + `noindex, nofollow`（不變，維持認證） |
| `/admin/radar`、`/admin/settings` | 403 **無 noindex** | 403 + `noindex, nofollow` |
| `/api/`、`/tc/`、`/course/`、`/uploads/`、`/static/` | 403 **無 `X-Robots-Tag`** | 一律帶 `noindex, nofollow`（代理回應另補，避免重複內容） |
| `X-Robots-Tag` 分佈一致性 | robots 與 noindex 兩套清單互相矛盾 | 由 `PRIVATE_PATH_PREFIXES` 單一來源產生，`L4`/`L10` PASS |
| 一般 UA vs Googlebot UA | 相同（排除 CF beacon） | 相同 |
| canonical | 自指 | 自指（`__ORIGIN__` 執行期替換） |
| 首頁 Lighthouse（mobile）Performance | 95 | 34 ⚠️（見下方限制，非真實落差） |
| 首頁 Lighthouse Accessibility | **90**（`color-contrast` 5 處） | **100** |
| 首頁 Lighthouse Best Practices | **93**（`errors-in-console`：CSP 擋下 Cloudflare inline beacon；`inspector-issues`） | **100** |
| 首頁 Lighthouse SEO | **92**（`robots-txt` 無效） | **100** |
| 同套自動檢查通過率 | 38/46 | **46/46** |
| 瀏覽器驗收 | 未量測 | 15/15（桌機/手機/深色/無 JS/404/a11y/對比/Vitals） |

## 2. Lighthouse 明細

| 分類 | BEFORE（正式站，真實 Chrome） | AFTER（本地預覽） |
|---|---|---|
| Performance | 95（FCP 2.0 s、LCP 2.0 s、TBT 180 ms、CLS 0） | 34（FCP 2.8 s、LCP 5.9 s、TBT 17,380 ms、CLS 0） |
| Accessibility | 90 | 100 |
| Best Practices | 93 | 100 |
| SEO | 92 | 100 |

### ⚠️ Performance 34 是量測環境 artifact，不是修復造成的退步

1. 本地預覽伺服器是 **Python `ThreadingHTTPServer`**：無 gzip／無 HTTP/2／無 CDN，Lighthouse 直接扣 `uses-text-compression`（可省 23 KiB）與 `document-latency`（22 KiB）。
2. 沙箱只有 **1 GB RAM 且 CPU 被共享**（同機還在跑 fixture 伺服器與 Lighthouse 本身），`total-blocking-time 17,380 ms`、`speed-index 15.0 s` 與「頁面 0 個 JS」在物理上不可能同時成立 —— TBT／FCP 量到的是**伺服器與 CPU 排隊時間**。
3. 頁面本身：33.6 KB HTML、0 外部請求、CLS 0、無 JS。
4. 正式站（Rust + Cloudflare CDN + gzip）修復前的 baseline 是 perf 95；修復只**增加 HTML 內文**（+8.7 KB，仍由 gzip 壓縮）。

**結論**：AFTER 的 Performance 正式值 = **NOT_TESTED**（需部署後量測）。SEO／A11y／BP 三項 100 為本地有效結果（不受網路影響）。

## 3. 正式站 BEFORE 檢查明細（`evidence/prod-before-http-checks.json`）

失敗的 8 項，全部都是本次要修的問題：

| ID | 內容 |
|---|---|
| L4 | robots.txt 的 `Disallow` 與程式清單不一致（重複群組 + 缺 `/admin` 整體封鎖） |
| L5 | robots.txt 含 4 條後台 `Allow` 例外 |
| L8 | 未知路徑 404 且 body 0 bytes、無 noindex |
| L9/admin/radar | 403 但無 `X-Robots-Tag` |
| L9/admin/settings | 403 但無 `X-Robots-Tag` |
| L10 | `11` 個代理前綴 403 但無 `X-Robots-Tag` |
| L18 | JSON-LD 缺 `Organization`／`WebPage` |
| L20 | 首頁引用 robots 封鎖區資源（`/admin/pwa/icon-192.png`） |

對應修復後本地結果：`evidence/local-http-checks.json` → **46/46 PASS**（同一支檢查程式、同一組 ID）。
