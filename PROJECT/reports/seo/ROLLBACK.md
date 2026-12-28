# 回滾計畫（ROLLBACK）

本次變更的特性：**純程式碼（3 個既有檔 + 4 個新檔），無資料庫遷移、無設定檔格式變更、無環境變數必填項**。
因此回滾 = 回到舊版執行檔／舊 commit，風險低。

## 0. 回滾前先判斷「哪裡出問題」

| 症狀 | 可能原因 | 建議動作 |
|---|---|---|
| 首頁 500／白畫面 | 編譯或執行期錯誤（`not_found_handler` 簽名、`chrono` feature） | 直接回滾（§2），把 panic／log 貼回 |
| `/robots.txt` 空或 500 | `PRIVATE_PATH_PREFIXES` 迭代或格式錯誤 | 回滾（§2） |
| 後台任一頁 404 | `.fallback()` 覆蓋了其他路由 | 回滾（§2） |
| `/api/*` 前端錯誤處理失效 | fallback 對 `/api/` 回 HTML（不應發生：已保留純文字 404） | 只回滾 `mod.rs` 的 fallback 那一行（§3） |
| 首頁樣式跑掉（顏色／對比） | `SEO_THEME_BRIDGE_V1` 的 token 別名衝突 | 只回滾 `landing.html`（§3） |
| 只是 Google 收錄沒改善 | 不是故障，屬觀察期 | **不要**回滾，先看 `DEPLOYMENT.md` §5 |

## 1. 回滾點

| 項目 | 值 |
|---|---|
| 分支 | `fix/seo-indexability` |
| 基準 commit（修復前） | `8dd9bfc` |
| 修復 commit | 見交付訊息的 Commit SHA（本檔隨該 commit 一起提交，故不寫死自身 SHA） |
| 影響檔案 | `src/adapters/admin_web/seo.rs`、`src/adapters/admin_web/mod.rs`、`src/adapters/admin_web/static/landing.html`、`src/adapters/admin_web/static/404.html`（新）、`checks/seo_check.py`（新）、`tools/seo_preview_server.py`（新）、`tools/seo_acceptance.py`（新）、`reports/seo/**`（新） |

## 2. 完整回滾（建議路徑）

```bash
# A. 若還沒合併 main：什麼都不用做，直接不要合併即可
git branch -D fix/seo-indexability     # 可選：刪分支

# B. 若已合併並部署：
git checkout main
git revert --no-edit <SEO_COMMIT_SHA>   # 反向 commit，保留歷史
# 或整批退回：git revert --no-edit <SEO_COMMIT_SHA>^..<SEO_COMMIT_SHA>
cargo build --locked --release
# 依既有流程重啟服務

# C. 邊緣快取
# Cloudflare → Purge Cache（/robots.txt、/sitemap.xml、/ 建議單獨 purge）
```

回滾後**必須**確認：

```bash
curl -s  https://dashboard.jasoncloudserver.me/robots.txt | head -30   # 回到舊規則（含 4 條 admin Allow）
curl -s  https://dashboard.jasoncloudserver.me/sitemap.xml             # 回到無 lastmod
curl -si https://dashboard.jasoncloudserver.me/ | head -5              # 首頁 200
curl -si https://dashboard.jasoncloudserver.me/admin | head -5          # 403（行為不應改變）
```

## 3. 局部回滾（只想退某一項）

| 要退的功能 | 作法 | 影響 |
|---|---|---|
| 404 頁 | 移除 `mod.rs` 的 `.fallback(seo::not_found_handler)`（`seo.rs` 內函式可留著不用） | 未知路徑回空 404（回到舊行為，SEO 缺口重現） |
| 代理前綴 noindex | 移除 `admin_security_headers_middleware` 內 `is_tc_proxy_path` 分支的 `X-Robots-Tag` 插入 | 代理頁可能被索引（重複內容風險回來） |
| 首頁樣式 | `git checkout <BASE> -- src/adapters/admin_web/static/landing.html` | 對比問題（Lighthouse a11y 90）與內容擴充一起消失 |
| robots/sitemap 規則 | `git checkout <BASE> -- src/adapters/admin_web/seo.rs` + `mod.rs` 的 `path_is_private_for_search` 復原 | 回到舊的雙清單（會再度漂移） |

> 局部回滾後請重跑 `python3 checks/seo_check.py`，失敗的 ID 就是該項目的退化點。

## 4. 不會被回滾影響的東西

- 資料庫（SQLite）與教材檔案：本次完全沒有 schema 或檔案格式變更。
- Cloudflare／DNS：本次完全沒有變更，回滾時也不需要動。
- 其他 12 個 workspace 頁面與 Design System 共用資產：本次沒有修改。

## 5. 回滾後的 SEO 狀態說明

回滾會把本次修好的三件事一起退掉：① robots 與 noindex 的單一清單、② 404 頁與代理前綴 noindex、③ 首頁內容／結構化資料／對比。
其中 ① 與 ② 是 Search Console 上「403／已檢索未建立索引」的直接來源，因此若只是「想看舊版樣子」請改用 `§3` 的局部回滾，不要整批退。
