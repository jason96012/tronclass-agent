# 索引政策（INDEX_POLICY）

本檔說明「哪些 URL 可以被搜尋引擎收錄、用什麼機制決定、以及為什麼不能反過來用這些機制做存取控制」。
所有規則都來自**一個地方**：`src/adapters/admin_web/seo.rs` 的 `PRIVATE_PATH_PREFIXES`。
`checks/seo_check.py`（S12/S14、L4/L10）會驗證「程式清單 == robots 輸出 == noindex 覆蓋」，任一漂移即 FAIL。

## 1. 公開（可索引）

| 路徑 | 回應 | 索引控制 |
|---|---|---|
| `/`（公開介紹頁） | 200 HTML | `X-Robots-Tag: index, follow, max-image-preview:large, max-snippet:-1` + `<meta name="robots">` 同值 + 自指 canonical |
| `/robots.txt` | 200 `text/plain` | 協定檔，不需索引（未 noindex，Google 需讀取） |
| `/sitemap.xml` | 200 `application/xml` | 只列 `/`，附 `<lastmod>` |
| `/favicon.png`、`/apple-touch-icon.png`、`/og-image.png` | 200 `image/png` | 公開圖示，供搜尋結果與社群卡片取用（**不得**放在被封鎖前綴下） |
| `/a445cd7899914c1491d5c0dfc8e2b02d.txt` | 200 `text/plain` | IndexNow 金鑰驗證檔，必須可被讀取 |

> 站上**只有 `/` 一個可索引網頁**。這是刻意設計：面板、教材、點名、API 全部在登入牆後。
> `sitemap.xml` 因此只有一筆 `<loc>`——把需要登入或會轉址的網址放進 sitemap 只會製造「已檢索未建立索引」。

## 2. 私人（不可索引）：`PRIVATE_PATH_PREFIXES` 的 17 條

| 前綴 | 涵蓋內容 | 為什麼不可索引 |
|---|---|---|
| `/admin` | 所有後台頁面（含 `/admin/radar`、`/admin/bulletins`、`/admin/settings`、`/admin/blacklist`、`/admin/api/*`） | 需登入；未授權一律 403。過去這 4 條曾被「允許收錄」，是本次修掉的主因之一 |
| `/api/` | 對外 API | 非內容頁 |
| `/pub/` | 公開分享／串流端點 | 一次性簽章 URL，不是穩定內容 |
| `/tc/` | iClass 反向代理頁面 | 上游內容掛在我們網域＝重複內容 |
| `/course/` | 課程頁代理 | 同上 |
| `/uploads/` | 教材／附件 | 私人教材檔案 |
| `/static/` | 代理靜態資源 | 非內容 |
| `/bulletin-list` | 公告清單端點 | 需登入 |
| `/homework` | 作業頁 | 需登入 |
| `/scanner` | 掃碼／點名 | 需登入，個人資料 |
| `/number` | 點名／號碼相關 | 需登入 |
| `/radar` | 雷達（對外觀測） | 內部工具 |
| `/healthz` | 健康檢查 | 系統狀態，無內容價值 |
| `/csp-report` | CSP 回報端點 | 只收 POST |
| `/manifest.webmanifest` | PWA manifest | 非文件 |
| `/service-worker.js` | Service Worker | 非文件 |
| `/.well-known/` | 協定檔案（ACME 等） | 非內容 |

**其他未知路徑**：回 `404` + 404 頁（`noindex, nofollow`、`no-store`），不會轉址到首頁（避免「所有不存在網址都變首頁」的軟 404）。

## 3. 三層機制各司其職（不可混用）

| 機制 | 作用 | 不作用 |
|---|---|---|
| **認證／授權**（session、Passkey、WAF、host 隔離） | **真正的存取控制**：未授權者拿不到資料 | — |
| **`X-Robots-Tag: noindex`** | 告訴爬蟲「這個網址不要放進索引」 | **不能阻止爬取**，也不能防止未授權存取 |
| **`robots.txt` `Disallow`** | 告訴爬蟲「不要抓這條路徑」（省爬取預算、避免 403 噪音） | **不能阻止收錄**（若外部有連結，Google 仍可收錄無內容的條目）；不是安全機制 |

實務結論：

- 私人資料的保護**只靠認證／授權**。本專案沒有因為「要讓 Google 讀到 noindex」而公開任何私人頁面（`noindex` 由中介層對**已存在的回應**加標頭，不改變存取判定）。
- `robots.txt` 的 `Disallow` 與 `noindex` 現在**指向同一份清單**，因此不會再出現「一邊允許、一邊封鎖」或「擋了爬取卻忘了 noindex」的狀況。
- 最外層中介層（host 隔離 403、代理前綴）也會補 `noindex`，因為它們的回應比 noindex 中介層更早產生。

## 4. sitemap 規則

1. 只放**回 200 且可索引**的網址（`checks/seo_check.py` L7 會逐一 HEAD 驗證）。
2. 一律用正式站 origin（`request_origin()`，`https://dashboard.jasoncloudserver.me`），不使用相對路徑或 `http://`。
3. 只有一筆 `<loc>` 時也要有 `<lastmod>`；`lastmod` 取值順序：`SEO_LASTMOD`（YYYY-MM-DD，格式驗證不過只警告）→ 執行檔 mtime → 省略。**不寫推測日期**。
4. 頁尾「最後更新」、JSON-LD `dateModified`、`og:updated_time` 與 `sitemap` 的 `lastmod` 同源，三處永遠一致。

## 5. 未來若要新增公開頁

1. 在 `PRIVATE_PATH_PREFIXES` **之外**設計新路由，並確認它不像 `/admin` 一樣被前綴命中。
2. 提供自指 canonical、`<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">`、對應的 `X-Robots-Tag`。
3. 加進 `sitemap_xml()`（目前是單一 URL 的常數式輸出，新增時改成清單）。
4. 用 `python3 checks/seo_check.py --base-url <本地預覽>` 驗證：L4（robots 一致）、L7（sitemap 內網址可索引）、L12（UA 內容一致）、L20（不引用封鎖中資源）。
5. 更新本檔 §1 的表格。
