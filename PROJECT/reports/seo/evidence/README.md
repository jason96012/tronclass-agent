# 證據索引（evidence）

所有檔案都是本次調查／驗收的原始輸出，未經手動修改（除標注者）。

## 正式站（BEFORE，唯讀 GET，2026-12-28）

| 檔案 | 內容 |
|---|---|
| `live-http-probe.txt` | 21 條路徑 × 2 種 UA（一般 Chrome／Googlebot）的狀態碼、轉址、大小、`content-type`、`X-Robots-Tag`、`Cache-Control`、`meta robots` |
| `live-http-probe-2.txt` | 第二批：`http→https`、`www.`／`index.html`／`?utm_source`、子網域（`files.`／`cloud.`）、apex、`/tc/`、`/course/`、`/homework`、`/healthz`、`/admin/*`、DNS 查詢 |
| `prod-robots-2026-12-28.txt` | 正式站 `robots.txt` **全文**（含 Cloudflare 託管段） |
| `prod-before-http-checks.json` | `checks/seo_check.py` 對正式站的結果：**38/46 PASS，8 FAIL**（失敗明細見 `BEFORE_AFTER.md` §3） |
| `lighthouse-prod-before.json` | 正式站 Lighthouse 12（mobile）：Perf 95／**A11y 90**／**BP 93**／**SEO 92**；`robots-txt` 稽核判「無效」、`color-contrast` 命中 5 節點 |

## 修復後（AFTER，本地預覽伺服器，規則直接解析自 `seo.rs`）

| 檔案 | 內容 |
|---|---|
| `local-http-checks.json` | `checks/seo_check.py`：**46/46 PASS**（靜態 23 + HTTP 23） |
| `browser-acceptance.json` | Playwright 驗收：**15/15 PASS** |
| `lighthouse-landing.json` | 本地 Lighthouse：**SEO 100／A11y 100／BP 100**／Perf 34（Python 伺服器＋沙箱 CPU artifact，見 `ACCEPTANCE.md` §4） |
| `local-landing-rendered.html` | 首頁最終送出內容（`__ORIGIN__`／`__LASTMOD__` 已替換，26,002 字／33,623 bytes） |
| `local-robots.txt` | 新的 `robots.txt`（單一 `User-agent: *` 群組、18 條規則、含 `Sitemap:`） |
| `local-sitemap.xml` | 新的 `sitemap.xml`（1 筆 `<loc>` + `<lastmod>`） |
| `local-404.html` | 新的 404 頁 |
| `screenshots/landing-desktop-light.png` | 桌機 1440×900 全頁 |
| `screenshots/landing-desktop-dark.png` | 桌機深色偏好 |
| `screenshots/landing-mobile-light.png` | 手機 390×844（DPR 2） |
| `screenshots/landing-mobile-dark.png` | 手機深色偏好 |
| `screenshots/landing-nojs.png` | **JavaScript 已停用**時的全頁截圖 |
| `screenshots/404-desktop.png` | 404 頁（HTTP 404） |

## 重新產生這些證據

```bash
# 靜態 + 本地 HTTP（會自動起一個 in-process 預覽伺服器）
python3 tools/seo_acceptance.py                 # Playwright：截圖 + 15 項驗收
python3 checks/seo_check.py                     # 只跑靜態／樣板（23 項）
# 需要 HTTP 時，先起預覽伺服器（或用 tools/seo_acceptance.py 內建的）
python3 tools/seo_preview_server.py --port 8795 &
python3 checks/seo_check.py --base-url http://127.0.0.1:8795 --label preview \
        --json reports/seo/evidence/local-http-checks.json
# 對正式站（部署後才重跑；唯讀 GET）
python3 checks/seo_check.py --base-url https://dashboard.jasoncloudserver.me \
        --label prod --json reports/seo/evidence/prod-after-http-checks.json
```

> 註：本沙箱的 `start_process` 無法常駐服務、`/tmp` 只有 992 MB，因此伺服器一律在測試指令的同一個程序／同一次 shell 呼叫內啟動與關閉。
