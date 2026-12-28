# SEO 根因調查（ROOT_CAUSE）

- 目標：`https://dashboard.jasoncloudserver.me/` 長期無法被 Google 收錄，使用者搜尋「JasonServer」找不到公開首頁。
- 分支：`fix/seo-indexability`（base HEAD `8dd9bfc`）
- 調查日期：2026-12-28（Asia/Taipei）
- 證據來源：
  - 正式站唯讀 HTTP 探測：`evidence/live-http-probe.txt`、`evidence/live-http-probe-2.txt`
  - 正式站 robots.txt 全文與群組分析：`evidence/prod-robots-2026-12-28.txt`
  - 正式站自動檢查（BEFORE）：`evidence/prod-before-http-checks.json`
  - 正式站真實 Chrome / Lighthouse：`evidence/lighthouse-prod-before.json`
  - 修復後本地真實 HTTP + 瀏覽器：`evidence/local-http-checks.json`、`evidence/browser-acceptance.json`、`evidence/lighthouse-landing.json`

> 狀態用語：**已確認**＝有本次實測證據；**疑似**＝證據指向但無法在不改正式環境的前提下確認；**未驗證**＝缺少權限或無法重現；**BLOCKED**＝需使用者／平台操作。

---

## 0. 先排除的假設（全部「已確認」不成立）

| 假設 | 實測結果 | 結論 |
|---|---|---|
| Googlebot 被 WAF／bot protection 擋掉 | 一般 Chrome UA 與 Googlebot UA 取得**位元組相同**的 HTML（排除 Cloudflare 注入的 `__CF$cv$params` beacon 後逐字相同）、皆 200 | 排除 |
| 對 Googlebot 給予不同內容（cloaking） | 同上，回應完全一致 | 排除 |
| 首頁需要登入／導向登入頁 | `/` 回 200、無 `Set-Cookie` 需求、無 JS 亦完整 | 排除 |
| canonical 指向錯誤／跨網域 | `<link rel="canonical" href="https://dashboard.jasoncloudserver.me/">`，自指 | 排除 |
| HTTP→HTTPS 混用、TLS、IPv4/IPv6 | `http://` → 301 `https://`；憑證鏈正常；單一 A 記錄；HSTS preload | 排除 |
| meta robots 與 `X-Robots-Tag` 互相矛盾（首頁） | meta `index,follow,max-image-preview:large,max-snippet:-1`、header `index, follow, max-image-preview:large, max-snippet:-1` | 首頁一致，排除 |
| sitemap 沒提交／格式壞掉 | `sitemap.xml` 200、XML 合法、`<loc>` 只有首頁 | 格式沒壞（內容不足，見 RC-3） |
| 首頁被 `Disallow` | 舊 robots 的 `User-agent: *` 群組沒有封鎖 `/` | 排除 |
| 完全靠 JS 產生內容 | 關閉 JS 後 `<details>`／正文仍在 HTML 內 | 排除 |

---

## RC-1（已確認，主因之一）robots.txt 兩份清單不一致，且主動邀請 Google 爬取會回 403 的後台頁

**證據**（`evidence/prod-robots-2026-12-28.txt`，群組解析）

正式站 robots.txt 由 Cloudflare 託管段（33 個群組：`Content-Signal` + 40 餘個 AI 爬蟲 `Disallow: /`）＋應用產生的規則組成，而應用端把**同一份規則寫了兩次**：一次 `User-agent: Bingbot`、一次 `User-agent: *`。其中 `User-agent: *` 群組含：

```
Allow: /
Allow: /favicon.ico
Allow: /favicon.png
Allow: /apple-touch-icon.png
Allow: /og-image.png
Allow: /a445cd7899914c1491d5c0dfc8e2b02d.txt
Allow: /admin/radar          ← 這四條是問題
Allow: /admin/bulletins      ←
Allow: /admin/settings       ←
Allow: /admin/blacklist      ←
Disallow: /admin/api/ /admin/logs /admin/notifications /admin/password /admin/passkey /admin/oidc
Disallow: /pub/ /api/ /tc/ /static/ /course/ /uploads/ /bulletin-list /homework /scanner /number /healthz /manifest.webmanifest /service-worker.js /.well-known/
```

原始碼對應位置（修復前）：`src/adapters/admin_web/mod.rs` 的 `PUBLIC_ADMIN_PATHS`（4 條豁免）＋ `path_is_private_for_search()`。

**為什麼這是根因**：這四條 `Allow` 明確告訴 Google「這些後台頁可以爬」。實際上它們全部需要登入，未授權請求一律 **403 + `X-Robots-Tag: noindex, nofollow`**（`evidence/live-http-probe.txt`）。結果是：

1. Google 花費爬取預算去抓一定會失敗的 URL（403），
2. Search Console 因此累積「已檢索但未建立索引」與 403 記錄（使用者原始線索：已檢索未建立索引 21，其中約 20 屬後台），
3. 而且 `/admin/radar`、`/admin/settings` 這兩個路徑**連 `noindex` 標頭都沒有**（BEFORE 實測：`status=403 x-robots=''`，見 `prod-before-http-checks.json` L9），因為它們被 4 條豁免排除在 noindex 中介層之外 → 變成「允許爬、但永遠 403、也沒有 noindex」，是 Google 最不喜歡的組合之一。

同一路徑同時出現在 `Allow` 與 `Disallow` 時，Google 只取最長相符者；規則寫得越細越容易自相矛盾。**修復方式：把 robots 與 noindex 都改成由單一清單產生，並移除 4 條豁免。**

## RC-2（已確認，主因之二）403／404 語意與 noindex 覆蓋不完整

**證據**（`evidence/live-http-probe.txt`、`live-http-probe-2.txt`、`prod-before-http-checks.json`）

| 路徑 | 修復前實測 | 問題 |
|---|---|---|
| `/api/`、`/tc/`、`/course/`、`/uploads/`、`/static/` | 403，**無 `X-Robots-Tag`** | 代理前綴在最外層中介層就被短路（`admin_security_headers_middleware` 的 `is_tc_proxy_path` 分支），比 noindex 中介層更外層，所以永遠不會被標 noindex；403 也不是「不存在」的正確語意 |
| `/nonexistent-xyz` | 404，**body 0 bytes、無 content-type** | 空 body 的 404 對使用者與搜尋引擎都是低品質訊號 |
| `/index.html`、`/login` | 404 空 body | 常見探測路徑沒有可導覽的出口 |
| `/pub/` | 404，但帶 noindex | 語意可接受（殘留不一致） |
| `/healthz` | 200、**未 noindex**，但 robots 又 `Disallow: /healthz` | robots 與 noindex 兩套策略互相矛盾：要嘛讓它可索引、要嘛明確 noindex |
| `/manifest.webmanifest` | 200 + noindex + robots Disallow | 一致性尚可（維持） |

**為什麼是根因**：Googlebot 對「同一網域大量 403／空 404」會降低整體信任與爬取效率；403 與「沒有 noindex」的組合又讓這些 URL 長期停在「已檢索未建立索引」。修復動作：在最外層中介層補上 `X-Robots-Tag`、代理回應一律補 noindex（同時解決重複內容）、未知路徑改回可導覽的 404 頁（`/api`、`/admin/api`、`/tc`、`/pub` 仍維持純文字 404 以免前端錯誤處理拿到 HTML）。

## RC-3（已確認）首頁內容單薄、結構化資料不足 → 低價值頁面訊號

**證據**：修復前首頁可見文字僅約 **2,007 字元**（1×H1、5×H2、6 張功能卡、6 組 FAQ）；JSON-LD 只有 `WebSite` / `SoftwareApplication` / `FAQPage`，**沒有 `Organization`、沒有 `WebPage`**（BEFORE L18 FAIL：`types=['WebSite','SoftwareApplication','FAQPage']`）。

**為什麼是根因**：對一個「只有一個公開網址」的網站，首頁被 Google 判定為「已檢索但未建立索引」最常見的原因是**內容太薄、缺少可驗證的實體資訊（誰提供、提供什麼、給誰用）**。約 2,000 字元、6 個 FAQ 的落地頁常被視為 thin content。

**修復**：擴充為 8 個 H2 段落、25 個 H3、10 組 FAQ（JSON-LD 與可見內容逐題一致）、新增 `Organization`＋`WebPage` 節點、頁尾標示實際更新日；可見文字提升到約 **3,431 字元**（頁面總大小 33.6 KB、0 個外部 JS/CSS）。

## RC-4（已確認）淺色主題下多處文字對比不足（頁面體驗／可用性）

**證據**：正式站 Lighthouse（`evidence/lighthouse-prod-before.json`）**accessibility 90**，唯一失分項 `color-contrast`，命中節點：

- `header.top > a.brand > span > span.sub`（`.brand .sub`）
- `div.actions > a.btn.btn-ghost`、`hero-actions > a.btn.btn-ghost`
- `span.eyebrow`
- `p.note`

根因：`landing.html` 第一段 `<style>` 是**深色主題**，第二段「TC Foundation」把背景改成 Design System 淺色 token，但正文、頁尾、chips、hero note 仍用第一段的淺色字（`--fg:#e8eefc`、`--muted:#9fb0cf`、`#cfdcf6`、`#dbe6ff`）→ **淺底配淺字**（實測對比 1.1～2.5，WCAG AA 需 4.5）。這是 Phase 4.x 導入 Design System 時的殘留，與本次 SEO 任務同屬「公開頁品質」範圍，故一併修復（commit 內含 `SEO_THEME_BRIDGE_V1`）。

## RC-5（已確認，但屬 Cloudflare 設定 → BLOCKED）robots.txt 被 Cloudflare 託管段「加料」

**證據**：`lighthouse-prod-before.json` 的 `robots-txt` 稽核 **score=0，「robots.txt is not valid」1 error**，錯誤行是第 31 行：

```
Content-Signal: search=yes,ai-train=no,use=reference
→ Unknown directive
```

這段是 Cloudflare「Managed robots.txt / Content Signals」在邊緣注入的（正式站 robots.txt 內含 `# BEGIN Cloudflare Managed content`），不是應用產生。同時該段還替 40 餘個 AI 爬蟲加上 `Disallow: /`（`GPTBot`、`CCBot`、`Google-Extended`、`GoogleOther` 等）。

**影響評估**：`Content-Signal` 屬未知指令，Google 會忽略並記錄警告，**不會**因此封鎖 Googlebot；但整份檔案在工具層被判無效，且 AI 爬蟲段與我們的規則混在同一份檔案裡，維護上容易再踩不一致。**處置**：應用端已不產生任何 Cloudflare 段（修復後本地 robots.txt 僅 685 bytes、純 `*` 群組）；是否關閉 Cloudflare 託管段屬使用者決定 → 列 BLOCKED，建議見 `DEPLOYMENT.md`。

## RC-6（未驗證）Search Console「5xx 32」

本次探測期間 origin 回應只有 200／403／404，**沒有任何 5xx**（`live-http-probe*.txt` 的 21×2 次請求）。Cloudflare 530/1033 只出現在 `cloud.jasoncloudserver.me`（未設定的子網域），與 `dashboard.` 無關。判定：那些 5xx 極可能是**歷史事件**（部署／重啟期間），或來自 GSC 統計窗口內的舊資料。無 Search Console 權限無法逐筆核對 → **NOT_TESTED／未驗證**，不做為根因。

## RC-7（BLOCKED）子網域治理

- `cloud.jasoncloudserver.me`：與 dashboard 同 IP，但回 Cloudflare **530 / error 1033**（origin 未解析，tunnel 只設了 dashboard 的 hostname）。
- `files.jasoncloudserver.me`、`www.jasoncloudserver.me`、apex `jasoncloudserver.me`：**NXDOMAIN**。

這些屬使用者正式環境（Cloudflare／DNS），依約束不得自行變更 → 於 `DEPLOYMENT.md` 給建議、`ACCEPTANCE.md` 記 BLOCKED。

---

## 根因排序（結論）

1. **RC-1 robots 自相矛盾 + 邀請爬 403 頁**（已確認，可直接解釋「已檢索未建立索引」「403／robots 封鎖」類統計）
2. **RC-2 403/404 與 noindex 覆蓋缺口**（已確認，代理前綴與未知路徑）
3. **RC-3 首頁內容單薄 + 結構化資料不足**（已確認，解釋「已檢索未建立索引」的主頁標記）
4. **RC-4 對比不足的低品質頁面體驗**（已確認，Lighthouse a11y 90）
5. **RC-5 Cloudflare 託管 robots 段**（已確認存在，處置需使用者操作，BLOCKED）
6. RC-6 5xx（未驗證）、RC-7 子網域（BLOCKED）

**明確聲明**：本報告不保證 Google 會收錄或排名提升；上述修復解決的是「可被正確檢索與評估」的前置條件。最終收錄與排名仍需 Search Console 觀察（`DEPLOYMENT.md` 有觀察指標）。
