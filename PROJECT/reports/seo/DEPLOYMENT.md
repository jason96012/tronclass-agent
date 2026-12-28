# 部署建議（DEPLOYMENT）

> ⚠️ **本分支尚未部署、未合併 main、未修改 Cloudflare／DNS。** 以下步驟需使用者批准後由使用者執行或授權執行。

## 0. 部署前必做（在具備完整 toolchain 的機器上）

本沙箱的 rustc 1.85.1 低於 `Cargo.lock` 需求（1.88／1.89），且 1 GB RAM 無法編譯，因此**編譯驗證是本次未完成的最重要一項**：

```bash
# 需求：rustc ≥ 1.89（Cargo.lock 內 uuid 1.30 需要）
rustc --version            # 必須 ≥ 1.89.0
cargo build --locked --release
cargo test --locked        # 既有測試套件
```

若 `cargo build` 有錯，**不要部署**，把錯誤貼回即可（預期風險點見 `ACCEPTANCE.md` §7，主要是型別／可見度：
`seo::path_is_private_for_search` 為 `pub(super)`、`not_found_handler` 需符合 axum `Handler` 簽名、
`chrono::DateTime<Utc>` 需 `chrono` 的 `std` feature 已啟用）。

## 1. 部署步驟

1. 合併／cherry-pick 到部署分支（此步需批准）：
   ```bash
   git checkout main && git merge --no-ff fix/seo-indexability
   ```
2. 設定（可選）內容更新日，讓 `sitemap` 的 `<lastmod>` 與頁尾「最後更新」顯示正確日期：
   ```bash
   SEO_LASTMOD=2026-12-29   # YYYY-MM-DD，未設定則用執行檔 mtime
   ```
3. 依既有流程建置與重啟服務（單一執行檔部署；`sitemap` 的 `lastmod` 會跟著執行檔 mtime）。
4. 不需要資料庫遷移、不需要清任何表。

## 2. 部署後驗證（必跑，唯讀）

```bash
# 1) 同一支驗收程式對正式站（含 ROBOTS／sitemap／404／noindex／UA 對照）
python3 checks/seo_check.py --base-url https://dashboard.jasoncloudserver.me \
        --label prod-after --json reports/seo/evidence/prod-after-http-checks.json
# 期望：46/46 PASS（BEFORE 為 38/46）

# 2) 快速人工確認
curl -s https://dashboard.jasoncloudserver.me/robots.txt | head -25      # 應只有一個 User-agent: * 群組、無 Allow: /admin/*
curl -s https://dashboard.jasoncloudserver.me/sitemap.xml                 # 應含 <lastmod>
curl -si https://dashboard.jasoncloudserver.me/no-such-page | head -8     # 404 + x-robots-tag: noindex + HTML
curl -si https://dashboard.jasoncloudserver.me/admin | head -8            # 403 + x-robots-tag: noindex（行為不變）
curl -si https://dashboard.jasoncloudserver.me/api/ | head -8             # 403/404 + x-robots-tag: noindex（新增）
curl -s https://dashboard.jasoncloudserver.me/ | wc -c                    # 約 33 KB

# 3) Lighthouse（正式站）
npx -y lighthouse@12 https://dashboard.jasoncloudserver.me/ \
  --only-categories=performance,accessibility,best-practices,seo \
  --output=json --output-path=reports/seo/evidence/lighthouse-prod-after.json
# 期望：SEO 100、A11y 100（BEFORE 92/90）
```

## 3. Cloudflare 相關（需使用者決定，未變更）

| 項目 | 現況 | 建議 | 為什麼 |
|---|---|---|---|
| Managed robots.txt / Content Signals | 在 robots.txt 前注入 `# BEGIN Cloudflare Managed content` + `Content-Signal:` + 40 餘個 AI 爬蟲 `Disallow: /` | **建議關閉 robots 託管段**（Dashboard → Security/Scrape Shield → 相關選項，或依帳號方案位置） | Lighthouse 將 `Content-Signal` 判為「Unknown directive」→ robots.txt 無效；且和應用產生的 `*` 群組混在一起，維護容易再次不一致。關閉後 robots.txt 只剩應用產生的 685 bytes。若不關閉：Google 會忽略未知指令，**不會阻擋 Googlebot**（AI 爬蟲段只影響 GPTBot/CCBot/Google-Extended 等）。 |
| WAF / Bot Fight Mode / Rate Limiting | 未登入請求 `/admin*` 一律 403 | **維持不變** | 這些是安全防護；本次修復只補 `X-Robots-Tag`，不要求放行任何未授權請求 |
| Cache | 首頁 `public, max-age=3600, stale-while-revalidate=86400` | 部署後如仍看到舊 robots/sitemap，**Purge Cache** 一次 | 舊 robots 可能被邊緣快取 |
| `/index.html`、`/login` | 404 | 維持 404 | 內容都在 `/` 與 `/admin`；不再以 200 重複提供首頁（`L16`） |

## 4. DNS／子網域（需使用者決定，未變更）

| 名稱 | 現況 | 建議 |
|---|---|---|
| `cloud.jasoncloudserver.me` | Cloudflare **530 / error 1033**（與 dashboard 同 IP，origin 未解析） | 若沒有要提供此服務：移除 DNS 記錄，避免 530 被外部工具記錄成「伺服器錯誤」；若要提供：在 tunnel 加上該 hostname 並確認 origin |
| `files.jasoncloudserver.me` | NXDOMAIN | 若教材要用獨立網域，需在 tunnel/DNS 新增；否則不要在公開頁引用（目前也未引用） |
| `www.jasoncloudserver.me`、apex `jasoncloudserver.me` | NXDOMAIN | 建議把 `www` 設為 301 → `dashboard`（或反之），並在 GSC 明確宣告 canonical 主機，避免未來出現重複主機 |

## 5. Search Console 後續（BLOCKED：無權限）

1. **不要只靠「重新提交索引」**——本次修的是 robots/A11y/內容/404 的根因；重新提交只是流程。
2. 部署後執行：
   - `Sitemaps` → 重新提交 `https://dashboard.jasoncloudserver.me/sitemap.xml`（內容已含 `lastmod`）。
   - `網址檢查` → 輸入 `/` → **測試實際網址** → 確認「已允許索引」「已找到使用者宣告的標準網址」「robots.txt 允許」。
   - `設定 → robots.txt 擷取`：確認 Google 解析到新的 robots.txt（只有一個 `*` 群組）。
   - `網頁體驗 / Core Web Vitals`：觀察是否擺脫「需要改進」。
3. 觀察指標（建議每週看一次，連續 4 週）：
   - 「已檢索未建立索引」中是否還有 `/admin/*`（應逐步歸零）
   - 「已建立索引」是否 ≥1（首頁）
   - `robots.txt 封鎖` 是否下降
   - 搜尋 `JasonServer` / `jasonserver` / `Tronclass 作業提醒` 的曝光數（曝光 >0 才是有效收錄訊號）
4. 收錄時間不可控（常見 3 天～數週），且**本報告不保證收錄或排名**。

## 6. 建議的部署後 24 小時檢查

- [ ] `checks/seo_check.py` 對正式站 46/46 PASS
- [ ] Lighthouse 正式站 SEO 100 / A11y 100
- [ ] `robots.txt` 只剩一個 `*` 群組（或 CF 段已關閉）
- [ ] `sitemap.xml` 有 `lastmod` 且日期合理
- [ ] 隨機 3 個不存在網址 → 404 且有導覽頁
- [ ] 未登入 `/admin`、`/admin/settings` 皆 403 且帶 `noindex`
- [ ] 登入後台、教材預覽、點名流程正常（人工抽驗）
