# SEO 稽核（SEO_AUDIT）

對象：`https://dashboard.jasoncloudserver.me/`（正式站，唯讀 GET 探測）＋ 原始碼 `src/adapters/admin_web/{seo.rs,mod.rs,static/landing.html}`。
狀態只用 **PASS／FAIL／BLOCKED／NOT_TESTED**；「修復後」欄位若為本地預覽伺服器量測，會在備註標明。

## A. 正式站實測（修復前 BEFORE，2026-12-28）

| # | 檢查項目 | 結果 | 證據 |
|---|---|---|---|
| A1 | 首頁 HTTP 狀態與內容 | PASS（200、24,956 B、`text/html; charset=utf-8`） | `evidence/live-http-probe.txt` |
| A2 | 一般 UA vs Googlebot UA 內容 | PASS（排除 Cloudflare beacon 後逐字相同） | `prod-before-http-checks.json` L12 |
| A3 | 首頁 `X-Robots-Tag` | PASS（`index, follow, max-image-preview:large, max-snippet:-1`） | 同上 L2 |
| A4 | meta robots vs `X-Robots-Tag` | PASS（一致，皆 index） | `live-http-probe.txt` |
| A5 | canonical | PASS（自指 `https://dashboard.jasoncloudserver.me/`） | L3 |
| A6 | HTTP→HTTPS、尾斜線、重複網址 | FAIL（`http://` 301 正常；`/index.html` 回 **404 空 body**、`/?utm_source=...` 未正規化） | `live-http-probe-2.txt` |
| A7 | 轉址鏈 | PASS（單跳 301，無無限轉址；未知路徑不轉首頁） | 同上 |
| A8 | sitemap.xml | FAIL（200、XML 合法、只有 1 個 `<loc>`，但**缺 `lastmod`**） | L6 |
| A9 | robots.txt 正確性 | FAIL（同一份規則重複寫給 `Bingbot` 與 `*`；含 4 條 `/admin/*` `Allow`；Lighthouse 判 `robots.txt is not valid`／`Content-Signal` 未知指令） | `evidence/prod-robots-2026-12-28.txt`、`lighthouse-prod-before.json` |
| A10 | robots 是否誤擋公開頁或必要資源 | PASS（首頁、`/robots.txt`、`/sitemap.xml`、根目錄圖示、IndexNow 金鑰檔皆未被擋） | L5 |
| A11 | 公開頁資源是否落在封鎖區 | FAIL（首頁的 `<link rel="icon">` 指向 `/admin/pwa/icon-192.png`，而 `/admin*` 在 robots 內不可爬） | L20 |
| A12 | 未知路徑狀態碼與內容 | FAIL（404 但 **body 0 bytes、無 content-type**） | L8 |
| A13 | 後台未登入存取與 noindex | FAIL（`/admin`、`/admin/timetable` 為 403 + noindex ✅；`/admin/radar`、`/admin/settings` 為 403 **無 noindex** ❌） | L9 |
| A14 | 代理前綴（`/api/`、`/tc/`、`/course/`、`/uploads/`、`/static/`） | FAIL（403、無 `X-Robots-Tag`、非 404 語意） | L10、`live-http-probe-2.txt` |
| A15 | `/healthz` 與 robots 一致性 | FAIL（200、未 noindex，卻被 robots `Disallow`） | L11 |
| A16 | 首頁 HTML 內含足夠公開文字（無 JS） | PASS（約 2,007 字元；不依賴 JS，但仍偏薄 → 見 A17） | `SEO_AUDIT` 內文統計 |
| A17 | 內容價值（thin content 風險） | FAIL（單頁僅 6 張卡 + 6 FAQ、無營運者資訊） | BEFORE L17（字數）＋人工審閱 |
| A18 | JSON-LD 結構化資料 | FAIL（僅 `WebSite`／`SoftwareApplication`／`FAQPage`；缺 `Organization`、`WebPage`） | L18 |
| A19 | OG／Twitter Card | PASS（title/description/image/url/type/locale 齊備） | S5（對原始碼） |
| A20 | 語言與 viewport | PASS（`lang="zh-Hant"`、`width=device-width`、未鎖縮放） | S9、S9b |
| A21 | Cloudflare WAF／Bot Protection／Rate Limiting 影響 | NOT_TESTED（無 Cloudflare 後台權限；僅能確認未授權請求得到 403 而非 5xx） | — |
| A22 | DNS／TLS／IPv4／IPv6 穩定性 | PASS（單一 A 記錄、憑證正常、HSTS preload、20 次請求 0 失敗） | `live-http-probe-2.txt` |
| A23 | Cache-Control／ETag／304 | PASS（首頁 `public, max-age=3600, stale-while-revalidate=86400`；後台頁 `private, no-cache` + ETag/304） | `live-http-probe.txt` |
| A24 | 首頁是否依賴登入／Cookie／JS | PASS（無 `Set-Cookie` 需求、無 JS 亦有全文） | B7（本地實測同構） |
| A25 | 行動相容／CWV | FAIL（Lighthouse mobile：perf 95 / a11y **90** / BP **93** / SEO **92**；`color-contrast` 命中 5 處、`errors-in-console`（CSP 擋下 Cloudflare inline beacon）、`inspector-issues`） | `lighthouse-prod-before.json` |
| A26 | 歷史網址與子網域 | FAIL（`cloud.` 530/1033；`files.`／`www.`／apex NXDOMAIN） | `live-http-probe-2.txt` |
| A27 | GSC「5xx 32」 | NOT_TESTED（本次探測 0 個 5xx，無 GSC 權限無法核對） | `live-http-probe*.txt` |

## B. 原始碼稽核（修復前）

| # | 項目 | 結果 | 位置 |
|---|---|---|---|
| B1 | robots 產生方式 | FAIL（`robots_txt()` 手寫 71 條、對 `Bingbot` 與 `*` 各寫一次、含 4 條 admin Allow） | `seo.rs` |
| B2 | 私人路徑清單 | FAIL（`mod.rs` 本地 `PRIVATE_PREFIXES` 16 條 + `PUBLIC_ADMIN_PATHS` 4 條豁免，與 robots 各自維護 → 必然漂移） | `mod.rs:4293` |
| B3 | noindex 套用位置 | FAIL（`noindex_private_paths_middleware` 在 `admin_security_headers_middleware` **內層**，最外層短路（代理前綴、host 隔離）不會被標記） | `mod.rs:4274-4345` |
| B4 | sitemap `lastmod` | FAIL（完全沒有；也沒有任何環境變數可指定） | `seo.rs` |
| B5 | 404 頁 | FAIL（無自訂 404 檔、無 fallback handler） | `mod.rs` 路由 |
| B6 | 公開頁外部資源 | PASS（landing 全 inline CSS、無外部 JS／字型，CSP `'self'` 相容） | `landing.html` |
| B7 | 公開頁引用私人前綴 | FAIL（`<link rel="icon" href="/admin/pwa/icon-192.png">`） | `landing.html:6` |
| B8 | Design System 一致性 | FAIL（第二段「TC Foundation」覆蓋背景色後，第一段深色主題的字色未同步 → 對比不足） | `landing.html` 兩段 `<style>` |

## C. 修復後（本地真實 HTTP＋瀏覽器，AFTER）

| 檢查 | 結果 | 證據 |
|---|---|---|
| 靜態／樣板檢查（`checks/seo_check.py`） | **23/23 PASS** | `local-http-checks.json` 的 S 系列 |
| 本地 HTTP 全項（含隱私路徑、robots、sitemap、404、UA 對照） | **46/46 PASS** | `local-http-checks.json` |
| 瀏覽器驗收（桌機／手機／深色／無 JS／404／a11y／Vitals） | **15/15 PASS** | `browser-acceptance.json` |
| Lighthouse（本地 Python 預覽伺服器） | SEO **100**、Best Practices **100**、Accessibility **100**、Performance 34（環境 artifact，見 ACCEPTANCE §限制） | `lighthouse-landing.json` |
| 首頁可見文字 | 2,007 → **3,431 字元**；8×H2、25×H3、10×FAQ | `browser-acceptance.json` B1／B7 |
| 首頁大小 | 24,956 → **33,623 B**（0 外部 JS/CSS、CLS 0） | 本地預覽實測 |
| 正式站基準（同套檢查） | 38/46 → 修復後需部署才能重測 | `prod-before-http-checks.json` |

## D. 仍然 BLOCKED／NOT_TESTED 的項目（不掩飾）

| 項目 | 狀態 | 原因 |
|---|---|---|
| 正式站部署後的實測（AFTER on production） | BLOCKED | 依約束不部署；`DEPLOYMENT.md` 提供部署後重跑指令 |
| Search Console 收錄／索引狀態改善 | BLOCKED | 無 GSC 權限 |
| Cloudflare 託管 robots（`Content-Signal`）與 WAF 規則 | BLOCKED | 需使用者於 Cloudflare 後台操作 |
| 子網域 `cloud.`／`files.`／`www.`／apex | BLOCKED | DNS／tunnel 屬正式環境 |
| Rust 建置與既有測試套件 | BLOCKED | 沙箱 rustc 1.85.1 < 依賴需求（1.88/1.89），且 1 GB RAM 無法編譯（詳見 ACCEPTANCE §Rust） |
| GSC「5xx 32」逐筆核對 | NOT_TESTED | 無 GSC 權限、本次探測不可重現 |
| 真實 Googlebot（非 UA 模擬） | NOT_TESTED | 無法觸發；報告僅記錄「模擬 UA 結果一致」 |
