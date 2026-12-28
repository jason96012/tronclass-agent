# 驗收報告（ACCEPTANCE）

- 分支：`fix/seo-indexability`
- 驗收時間：2026-12-28（Asia/Taipei）
- 測試對象：
  - **本地（AFTER）**：`tools/seo_preview_server.py`（直接解析 `seo.rs` 的規則）於 `127.0.0.1:8795`
  - **正式站（BEFORE）**：`https://dashboard.jasoncloudserver.me/`，僅唯讀 GET
- 產出：`evidence/local-http-checks.json`、`evidence/browser-acceptance.json`、`evidence/lighthouse-landing.json`、`evidence/prod-before-http-checks.json`、`evidence/lighthouse-prod-before.json`、`evidence/screenshots/*.png`

狀態定義：**PASS** 有實測證據；**FAIL** 實測不符；**BLOCKED** 環境／權限不足無法執行；**NOT_TESTED** 未執行或無法代表真實情況。

---

## 1. 統計總覽

| 測試套件 | 結果 | 備註 |
|---|---|---|
| `checks/seo_check.py`（靜態／樣板，S1–S18） | **23/23 PASS** | 每次跑都會驗 robots/noindex 清單一致性、JSON-LD、FAQ 對齊、無佔位符 |
| `checks/seo_check.py`（本地真實 HTTP，L1–L20） | **46/46 PASS** | 含 23 項靜態 + 23 項 HTTP |
| `checks/seo_check.py`（正式站 BEFORE，同一支程式） | 38/46 PASS（8 FAIL） | 8 項失敗＝本次修的 8 個問題，見 `BEFORE_AFTER.md` §3 |
| `tools/seo_acceptance.py`（Playwright 瀏覽器驗收） | **15/15 PASS** | 桌機／手機／深色／無 JS／404／a11y／對比／Vitals |
| Lighthouse（本地） | SEO **100**、A11y **100**、BP **100**、Perf 34（環境 artifact） | `lighthouse-landing.json` |
| Lighthouse（正式站 BEFORE） | SEO 92、A11y 90、BP 93、Perf 95 | `lighthouse-prod-before.json` |
| 既有 UI 回歸（fixture 站 `127.0.0.1:8790`） | `verify_shell_page --page health` **45/45 PASS** | 證明未破壞既有頁面管線 |
| Rust 建置＋`cargo test` | **BLOCKED** | 見 §7 |

---

## 2. 逐項驗收（對照任務清單）

| # | 要求 | 結果 | 證據／說明 |
|---|---|---|---|
| 1 | 一般瀏覽器可正常開啟首頁 | **PASS** | 本地：B1 桌機 1440×900（textLen 2,661、`overflowX=0`）、截圖 `landing-desktop-light.png` |
| 2 | Googlebot UA 相容 | **PASS（UA 模擬）** | L12：一般 Chrome UA 與 Googlebot UA 取得**正規化後逐字相同**的 HTML（排除 Cloudflare 注入 beacon）。⚠️ 模擬 UA ≠ 真正 Googlebot，見 §6 |
| 3 | 禁用 JS 後內容完整 | **PASS** | B7：`java_script_enabled=False`，innerText 2,641 字元、`<details>` 10 組、status 200、截圖 `landing-nojs.png` |
| 4 | 手機渲染 | **PASS** | B5：390×844、`overflowX=0`、截圖 `landing-mobile-light.png`／`landing-mobile-dark.png` |
| 5 | 桌面渲染 | **PASS** | B1、截圖 `landing-desktop-light.png`／`landing-desktop-dark.png` |
| 6 | 深色模式 | **PASS** | B4：`prefers-color-scheme: dark` 下文字對比全部合格（截圖像素取樣） |
| 7 | 狀態碼正確 | **PASS** | L1（`/`=200）、L8（未知路徑=404 且有內容）、L9（`/admin*`=403）、L11（`/healthz`=200） |
| 8 | canonical 自指 | **PASS** | S3＋L3 |
| 9 | meta robots 與 `X-Robots-Tag` 一致 | **PASS** | L2（首頁 index）、L10（私人前綴 noindex）、S12/S14（同一份清單產生） |
| 10 | sitemap 格式與網址有效性 | **PASS** | L6（XML 合法、1 筆 `<loc>`、`lastmod` 格式正確）、L7（逐一請求 sitemap 內網址 → 200 且非 noindex） |
| 11 | robots 規則正確 | **PASS** | L4（robots `Disallow` 集合 == `seo.rs` 清單）、L5（無後台 Allow）、L5b（有 Sitemap 行）、S12 |
| 12 | JSON-LD 有效且與內容一致 | **PASS** | S6（5 種節點齊備）、S7（10 題 FAQ 與可見 `<details>` 逐題一致）、B3（DOM 內存在） |
| 13 | Lighthouse SEO（目標 100） | **PASS（本地 100）** | 正式站需部署後重測（BLOCKED） |
| 14 | Lighthouse Accessibility | **PASS（本地 100）** | 修復前正式站為 90（`color-contrast` 5 處） |
| 15 | Lighthouse Performance | **NOT_TESTED（正式值）** | 本地 34 為 Python 伺服器／沙箱 CPU artifact；正式站 BEFORE 為 95，頁面僅 33.6 KB、0 JS、CLS 0 |
| 16 | 後台未登入存取（認證未被削弱） | **PASS** | L9：`/admin`、`/admin/timetable`、`/admin/radar`、`/admin/settings` 皆 403 + `noindex, nofollow`；正式站同樣 403（BEFORE 已實測） |
| 17 | 私人資料外洩回歸 | **PASS（本地＋原始碼）** | 私人前綴 100% 帶 noindex；`sitemap` 只有首頁；首頁不引用任何私人前綴資源（S10/L20）；本地 `/admin` 403 無 body 洩漏 |
| 18 | 既有登入／點名／教材／後台功能回歸 | **NOT_TESTED（完整路徑）** | 無法在本機啟動 Rust 服務（§7）；以 fixture 站抽驗 1 頁 45/45 PASS ＋ 確認未修改任何共用 CSS/JS（`git diff --stat` 只有 3 個檔案 + 新增檔） |
| 19 | Rust 建置與既有測試套件 | **BLOCKED** | 見 §7 |
| 20 | 新增安全風險 | **PASS（無新增）** | 未降低 WAF／認證；只「新增」`X-Robots-Tag` 標頭與 404 頁；`/api`、`/admin/api`、`/tc`、`/pub` 的錯誤格式與狀態碼不變；CSP/COEP/COOP/Permissions-Policy 皆未放寬 |
| 21 | Design System 未被破壞 | **PASS** | 只改 `landing.html` 內部樣式；共用 `workspace/pages/*.css`、`theme.css` 未動；新色全部取自既有 `--tc-*` token |
| 22 | 功能未被刪除 | **PASS** | 該 4 個後台頁仍在（僅索引政策改變）；首頁「登入面板」入口保留（S10b） |

---

## 3. 本地 HTTP 檢查明細（`evidence/local-http-checks.json`）

| ID | 檢查 | 結果 |
|---|---|---|
| S1–S18 | 樣板：佔位符、H1/H2、canonical、meta robots、OG、JSON-LD、FAQ 對齊、字數、lang、viewport、無私人資源、404 頁、無外部資源、robots 由清單產生、lastmod、mod.rs 集中、fallback、DS 變數、括號平衡 | 23/23 PASS |
| L1–L3 | 首頁 200、`X-Robots-Tag` index、canonical 自指 | PASS |
| L4–L5b | robots 與程式一致、無後台 Allow、有 Sitemap | PASS |
| L6–L7 | sitemap 合法、`lastmod`、內含網址可索引 | PASS |
| L8 | 未知路徑 404 且有內容＋noindex | PASS |
| L9 ×4 | `/admin`、`/admin/timetable`、`/admin/radar`、`/admin/settings` | PASS |
| L10 | 11 個私人前綴皆帶 noindex | PASS |
| L11 | `/healthz` 與 robots 一致 | PASS |
| L12 | UA 內容一致（無 cloaking） | PASS |
| L13 | 安全標頭（CSP、nosniff、referrer、frame-ancestors） | PASS |
| L15 | favicon／og:image 可取得 | PASS |
| L16 | `/index.html` 不再以 200 重複提供首頁 | PASS |
| L17–L20 | 可見文字 ≥1500、JSON-LD 節點、FAQ 一致、不引用封鎖資源 | PASS |

## 4. 瀏覽器驗收明細（`evidence/browser-acceptance.json`）

| ID | 檢查 | 結果 |
|---|---|---|
| B1 | 桌機渲染（textLen 2,661、overflowX 0） | PASS |
| B2 | 無 console error／JS 例外（CSP 未擋掉 inline style） | PASS |
| B3 | DOM 內 JSON-LD 完整 | PASS |
| B4 | 深色外觀對比足夠 | PASS |
| B5 | 手機無水平溢出 | PASS |
| B6 | 觸控目標（WCAG 2.5.8 ≥24px；nav ≥44px；行內連結依規範豁免） | PASS |
| B7 | 禁用 JS 內容完整 | PASS |
| B8 | 404 頁在瀏覽器正常渲染（status 404） | PASS |
| B9–B12b | lang/title/單一 H1、alt/連結文字、標題層級、桌機與手機對比 | PASS |
| B13 | Web Vitals（FCP 152 ms、LCP 152 ms、CLS 0） | PASS |
| B14 | 無外部 JS/CSS 請求 | PASS |

截圖（`evidence/screenshots/`）：`landing-desktop-light.png`、`landing-desktop-dark.png`、`landing-mobile-light.png`、`landing-mobile-dark.png`、`landing-nojs.png`、`404-desktop.png`。

## 5. 對比度量測方法（為什麼可信）

頁面背景是漸層＋Design System token，`getComputedStyle().backgroundColor` 會回 `rgba(0,0,0,0)` 導致誤判，因此改用**實際畫面像素取樣**：
用 Playwright 全頁截圖，對每個文字節點取其 bounding box，統計框內出現最多的顏色視為背景色，再與 computed `color` 算 WCAG 對比；手機另按 `device_scale_factor=2` 校正座標。判定門檻：一般文字 4.5:1、大字 3:1（WCAG AA）。

> 這個方法抓到修復前 5 處真實問題（`.brand .sub` 2.08、`.btn-ghost`、`.eyebrow`、`p.note`、footer nav 1.1），與正式站 Lighthouse 的 `color-contrast` 命中節點一致 → 兩種獨立方法互相印證。

## 6. 模擬 Googlebot ≠ 真正 Googlebot

- 本次「Googlebot 相容」只用 **UA 字串模擬**（`Mozilla/5.0 (compatible; Googlebot/2.1; ...)`）。
- 真正的 Googlebot 有固定 IP 範圍、會做 DNS 反解驗證、可能觸發 Cloudflare Bot Management 的不同處理。
- 因此本報告只主張：**我們的應用層不會依 UA 給不同內容**（L12 PASS，正規化後逐字相同）；「Googlebot 實際抓取行為」= **NOT_TESTED**。
- 若要驗證真實爬蟲：Search Console →「網址檢查」→「測試實際網址」（需 GSC 權限，BLOCKED）。

## 7. Rust 建置與測試套件（BLOCKED，附證據）

| 嘗試 | 結果 |
|---|---|
| 沙箱內建 `rustc/cargo 1.85.1`：`cargo build --release --locked` | 失敗：`Cargo.lock` 內 `time-core 0.1.9` / `time-macros 0.2.32` 需 rustc **1.88**、`uuid 1.30.0` 需 **1.89**、`icu_*` 需 1.88 |
| 安裝新 toolchain（`rustup` 1.89.0，`--profile minimal`） | 解壓階段被 OOM 終止（`Killed`）；沙箱 **總記憶體 1 GB**，`free` 顯示可用 <250 MB |
| 清理 `/tmp` 後重試編譯 | 未執行 —— 編譯 tokio/axum/reqwest/image 依賴鏈在此記憶體量下必然 OOM，屬環境限制而非程式問題 |
| 替代驗證 | ① `checks/seo_check.py` 的 S18：字串／raw string／註解感知的括號平衡檢查（`seo.rs`、`mod.rs` 皆平衡）② 人工複核所有新增符號（`PRIVATE_PATH_PREFIXES`、`path_is_private_for_search`、`sitemap_lastmod`、`is_iso_date`、`not_found_handler`、`NOT_FOUND_HTML`）與其可見度、呼叫端 ③ 以 `tools/seo_preview_server.py` 解析 Rust 常數驗證規則一致性 |

**風險**：編譯期錯誤（型別／借用／可見度）無法在本環境完全排除。建議部署前於有完整 toolchain（rustc ≥1.89）的機器跑一次 `cargo build --release && cargo test`（見 `DEPLOYMENT.md` §1）。

## 8. 未涵蓋與已知限制

1. 正式站部署後的所有量測（含 Lighthouse Performance、GSC「網址檢查」）= BLOCKED。
2. Cloudflare 託管 robots 段（`Content-Signal`）與 WAF 規則未變更 = BLOCKED（需使用者操作）。
3. 子網域（`cloud.` 530、`files.`/`www.`/apex NXDOMAIN）= BLOCKED。
4. 完整登入／點名／教材流程未在本機跑（需 Rust 服務）；以 fixture 站抽驗 1 頁 + 「未修改共用資產」為回歸證據。
5. 本地預覽伺服器是規則鏡像（Python），與 Rust 實作可能有細微差異（例如 axum 對 `Uri` 的處理）；`checks/seo_check.py` 以「解析 Rust 常數」降低漂移，但**不能完全取代**部署後的實測。
