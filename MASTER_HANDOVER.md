# MASTER HANDOVER — tronclass_panel（V6，Phase 1–5.2 完成，Phase 5.3 未開始）

**交付日期**：2026-12-28（Asia/Taipei）
**交接點**：commit **`30e6c98`**，分支 **`feat/ui-ds12-final`**
**狀態**：Phase 5.2 已封版並 commit；**Phase 5.3 只做了極少量的未提交草稿，未編譯、未驗證**（見 §11）。
**本包不含**：`target/`（編譯產物）、任何真實資料庫、API Key／Token／Master Key／Cookie。

> ⚠️ **接手第一件事**：`30e6c98` 裡有一個**從未被編譯過**的 Rust 改動（`src/adapters/admin_web/waf/telemetry.rs`）。
> 詳見 §6.1 與 §9。請先 `cargo build` 驗證它，再考慮做任何其他事。

---

## 1. 專案是什麼

輔仁大學 TronClass 的自動點名／課程助理。單一 Rust binary 同時提供：

1. **監控與自動點名**：多帳號輪詢學校系統、自動送出席、QR／雷達／數字碼點名。
2. **管理後台（`/admin`）**：帳號、點名紀錄、教材雲端硬碟、作業追蹤、時間表、推播、安全（黑名單／WAF／地區限制）。
3. **公開分享入口（`/pub/*`）**：教材分享連結、Office 線上預覽（簽章 + 密碼解鎖）。
4. **通知整合**：LINE Bot、Discord Bot、Web Push（VAPID）、Google Calendar 訂閱。
5. **AI 助理**：作業／公告摘要、翻譯，以及 opencode 整合（管理員專用）。

### 技術棧

| 層 | 用什麼 |
|---|---|
| 語言／工具鏈 | Rust **edition 2021**；**實際需要 rustc ≥ 1.89**（見 §5.2） |
| Web | axum 0.8.8 + tower / tower-http 0.6（trace、compression、fs）；12 層中介層 |
| 非同步 | tokio 1（full）、futures |
| 資料庫 | SQLite（sqlx 0.8，`sqlite` + `runtime-tokio` + `derive`），WAL、10 條讀取連線 |
| HTTP client | reqwest 0.12（rustls-tls，無 OpenSSL 依賴） |
| 通知 | serenity 0.12（Discord）、LINE Messaging API（手寫 client）、Web Push（p256 + aes-gcm + hkdf） |
| 加解密 | hmac + sha2（CSRF／分享簽章）、argon2（Dashboard 密碼）、aes-gcm（at-rest 加密）、getrandom |
| 前端 | **無框架**：伺服器端注入的 HTML 頁 + `static/` 下的原生 JS／CSS。管理後台採「Shell + 子頁模組」架構（見 `NAVIGATION_ARCHITECTURE.md`） |
| 其他 | chrono、regex、qrcode、brotli（靜態資產預壓縮）、config（TOML）、miette |

### 目錄結構（重點）

```
tronclass_panel/
├── Cargo.toml / Cargo.lock          # 623 個 crate；lock 已固定版本（不要隨意升級）
├── config/config.toml.example       # ← 設定範例（唯一進版控的設定檔）
├── ptero-start.sh                   # Pterodactyl 容器啟動腳本（含測試模式 RUN_MODE=test）
├── src/
│   ├── main.rs                      # CLI：run / init / account（含 dashboard-password）
│   ├── config.rs                    # AppConfig（providers / adapters / monitor / security）
│   ├── account.rs, api/, auth/      # 上游 TronClass 帳號與認證
│   ├── adapters/
│   │   ├── admin_web/               # ★ 後台本體（mod.rs 是路由＋中介層＋session）
│   │   │   ├── mod.rs               # 269 條路由、12 層 layer、CSP／安全標頭、session
│   │   │   ├── auth.rs csrf.rs waf/  # 認證、CSRF token、WAF 防火牆與遙測
│   │   │   ├── files.rs shares…     # 教材硬碟、分享簽章、Office 預覽
│   │   │   ├── blacklist.rs passkey.rs oidc.rs mock.rs …
│   │   │   └── static/              # dashboard.html、各頁 HTML、workspace/（Shell 與子頁）
│   │   ├── line/ discord/ events/   # 通知
│   │   └── scanner/                 # QR 掃描 registry
│   ├── db/                          # schema + 各領域 repository（accounts/sessions/materials/…）
│   └── previews/                    # V4／V5 設計系統預覽（含 tokens.css）
├── tools/                           # 65 個測試／驗收／打包工具（Python + Playwright）
│   ├── integration_server.py        # ★ fixture 伺服器（前端測試用，預設 8790）
│   ├── _srv_restart.sh              # 重啟 fixture（測試腳本會自己呼叫）
│   ├── phase51_*.py phase52_*.py    # 各階段驗收腳本
│   └── package_phase*.py            # 各階段交付打包
├── reports/                         # 各階段測試證據（含 Phase 4.6／4.6.1 的 458 張截圖）
├── checks/seo_check.py
└── *.md                             # 各階段 ACCEPTANCE／稽核報告（見 §2）
```

---

## 2. 各階段成果與目前進度

| 階段 | 主題 | 結果 | 對應 commit |
|---|---|---|---|
| 1 | 基礎整理、設定與啟動 | 完成 | 早期 auto-sync |
| 2.1–2.3 | 後台骨架、路由、設定頁 | 完成（`PHASE2.x-ACCEPTANCE.md`） | — |
| 3.1–3.5 | 功能補齊（作業、課表、通知、AI） | 完成（`PHASE3.x-ACCEPTANCE.md`） | — |
| 4.1–4.5 | UI 重構、DS-1.2 色票層、CSS 收斂 | 完成（`PHASE4.x-ACCEPTANCE.md`） | `deb9908`、`98beaf2` |
| 4.6 / 4.6.1 | 全站視覺稽核、20 頁 DS-1.2 統一 | **UI 已鎖定** | `deb9908`、`98beaf2`、`01ce6cd` |
| SEO fix | `SEO_ROBOTS_V2` 索引政策 | 完成 | `6e4f7c1` |
| **5.1** | **全站功能與使用者情境驗收** | 流程 **76 PASS／4 BLOCKED／0 FAIL**；55 條路由 TESTED 28／PARTIAL 8／BLOCKED 17／NOT_TESTED 2；修 2 個真缺陷 | **`5536217`** |
| **5.2** | **全站安全、權限與資料隔離稽核** | 269 條後端路由矩陣、12 條 OWASP 規則、FIXTURE **13 PASS／0 FAIL／10 BLOCKED**；找到 4 個缺陷（2 個已修）；安全退化 0 | **`30e6c98`（HEAD）** |
| 5.3 | Rust 編譯／程式品質／效能／安全收尾 | **未開始**（只有未提交草稿＋環境結論） | — |
| 5.4 / 5.5 | 真實後端驗收／正式部署準備 | 未開始 | — |

### 目前進度一句話

功能面 5.1 已驗收完畢；安全面 5.2 完成靜態＋fixture 稽核並修掉 2 個缺陷；
**所有需要「真的編譯、真的跑後端」的項目都還卡著（35 項，見 §8）**，因為上一個環境無法用相容工具鏈完成編譯。

---

## 3. 已鎖定的 UI 設計（不可破壞）

* **Design System DS-1.2**：`DESIGN_SYSTEM.md` 是規格書；色票層為 `--ds-*` CSS 變數，
  20 頁已 880/880 對齊（`PHASE4.6.1-ACCEPTANCE.md`）。
* **禁止**：新增 `!important`、修改 CSS／design token、改動已驗收的版面結構與文案、
  在頁面裡塞新的 inline style 屬性（CSP `style-src-attr` 目前在 Report 模式）。
* **鎖定的檔案**：`static/dashboard.html`、`static/workspace/pages/*.js`、
  `static/*.html`（各頁）、`src/previews/**`。要動之前先看 `PHASE4.6.1-ACCEPTANCE.md` 的驗收條件。
* 版面容許的變更只有「不改變視覺與行為」的技術性修正（例如把 inline `onclick` 換成事件監聽，
  這也是 Phase 5.3 的 F-52-05 草稿在做的事）。
* **UI 驗收工具**：`tools/phase46_preview.py`（截圖）、`tools/phase461_audit.py`、
  `tools/verify_shell_page.py --page dashboard`（11/11）。

---

## 4. 開發環境

### 4.1 必要條件

| 項目 | 版本／說明 |
|---|---|
| Rust | **≥ 1.89**（Cargo.lock 內 `uuid 1.30` 要 1.89；`icu_*`／`time`／`image`／`textwrap` 要 1.88） |
| Python | 3.11+（測試工具）；需要 `playwright`（`PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers`） |
| 系統 | Linux x86_64；**不需要 OpenSSL**（全部 rustls／純 Rust） |
| 記憶體 | 建議 ≥ 2 GB 可用（本專案以 `-j1` 編譯時，單一 rustc 峰值約 0.3–1 GB） |
| 磁碟 | `target/` 約 1–2 GB（debug）、3–5 GB（release + LTO） |

### 4.2 啟動指令

```bash
# 1) 設定檔（第一次）
cp config/config.toml.example config/config.toml
$EDITOR config/config.toml          # 至少設 providers.*.base_url 與 [adapters.*].enabled

# 2) 環境變數（正式部署必需）
export TRONCLASS_MASTER_KEY=$(openssl rand -hex 32)   # at-rest 加密金鑰；遺失會導致密碼解不開
# 選用：TRONCLASS_MASTER_KEY_OLD=<舊 key>（輪替期）
# 選用：TRONCLASS_CSRF_TOKEN_SECRET=<hex>（多副本共用時）
# 本機 http 測試（非正式）：TRONCLASS_ALLOW_INSECURE_LOCAL_HTTP=1

# 3) 帳號
./target/release/tronclass_rollcall account add <id> -p fju -u <學號> --password-stdin
./target/release/tronclass_rollcall account dashboard-password <id> --stdin
./target/release/tronclass_rollcall account add <id> --admin ...   # 管理員
./target/release/tronclass_rollcall account add <id> --viewer ...  # 檢視者（唯讀）

# 4) 啟動
./target/release/tronclass_rollcall run            # 或 ./ptero-start.sh（容器用）
# 只驗證設定： ./target/release/tronclass_rollcall run --validate-only
```

服務埠：後台與 LINE webhook **共用** `[adapters.line_bot].webhook_port`（預設 8080）。
綁非 loopback 位址時，`[adapters.admin_web].allow_public_admin` 必須為 `true`，否則啟動時 validate 會拒絕。

---

## 5. 編譯與測試指令

### 5.1 標準順序

```bash
cargo check --no-default-features        # 1. 最快確認可編譯
cargo build                              # 2. debug binary（要跑本機後端時）
cargo test --no-default-features         # 3. 單元／整合測試
cargo clippy --all-targets -- -D warnings  # 4. 靜態檢查（先看 §9.2 的既有警告）
cargo build --release                    # 5. 正式（LTO、codegen-units=1；記憶體需求最高）
```

> `--no-default-features` 與 `ptero-start.sh` 一致（預設 features 為空；`ocr` 需要 C++ 工具鏈，正式環境不用）。

### 5.2 ★ 工具鏈陷阱（上一個環境踩到，務必先確認）

* 上一台沙箱預設 `cargo/rustc 1.85.1` → `cargo check` **在解析階段就失敗**：
  `addr2line@0.27.1 / backtrace / icu_* / time / uuid@1.30 … requires rustc 1.88–1.89`。
* 解法：安裝 rustc **1.89.0**（官方 tarball 解壓安裝即可，不需要 rustup）後編譯。
* **專案本身沒有宣告 MSRV**：`Cargo.toml` 沒有 `rust-version`，`ptero-start.sh` 又會主動刪除
  `rust-toolchain(.toml)`，因此「用哪個 rustc 編譯」完全取決於容器映像。
  → **建議**（未執行）：在 `Cargo.toml` 加 `rust-version = "1.89"`，並確認 Pterodactyl 映像的
  rustc ≥ 1.89，否則線上會以「解析失敗」的形式炸掉。
* 記憶體吃緊時：
  ```bash
  CARGO_BUILD_JOBS=1 CARGO_PROFILE_DEV_DEBUG=0 TMPDIR=/var/tmp cargo check --offline
  ```
  （`target/` 與 `TMPDIR` 放在本機磁碟，不要放在網路檔案系統——上一個環境放 JuiceFS，單一 crate 編譯要 2–3 分鐘。）

### 5.3 前端／fixture 測試（不需要編譯 Rust）

```bash
export PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers
python3 tools/integration_server.py --port 8790 &     # 或 bash tools/_srv_restart.sh
bash tools/_srv_restart.sh                            # 重啟並等待 health 200

python3 tools/phase51_flows.py --group A,B            # 功能流程（76 項）
python3 tools/phase51_flows.py --group C,D            # 25 PASS
python3 tools/phase51_flows.py --group H --pages timetable,logs,activity,files,health,homework
python3 tools/verify_shell_page.py --page dashboard   # 11/11
python3 tools/phase52_static_audit.py                 # 269 條路由 → 授權分類（20–25 s）
python3 tools/phase52_rules.py                        # 12 條 OWASP 規則
python3 tools/phase52_matrix.py                       # 產生 PERMISSION_MATRIX.md
python3 tools/phase52_fixture_security.py             # 安全 fixture（S1–S17，約 44 s）
python3 tools/phase52_sink_probe.py                   # token 落地前後對照
```

fixture 開關：`/__fixture/stress?page=…&mode=empty|full`、`/__fixture/fail?prefix=…`、`/__fixture/api-calls`。

---

## 6. 已知缺陷與風險

### 6.1 ⚠️ 最高優先：`30e6c98` 裡的 Rust 改動從未編譯過

`src/adapters/admin_web/waf/telemetry.rs::waf_stats_handler` 加了授權檢查（F-52-01）。

* 為什麼沒編譯：上一個環境的 rustc 1.85.1 與 lockfile 不符（§5.2），且當時禁止編譯。
* 風險評估：只用到本檔既有模式（`session_token` + `state.authorize` + `session.is_admin` +
  `unauthorized_response()`），語法風險低，但**未經任何編譯器檢查**。
* 行動：`cargo build` 若失敗 → 依實際錯誤修（**不要直接移除安全檢查**）。
  若真的必須先回退才能出貨，回退這一個 handler 並把 waf/stats 暫時關閉，而不是恢復成無授權。

### 6.2 缺陷清單（詳細證據見 `SECURITY_FINDINGS.md`、`DEFECTS.md`）

| 編號 | 嚴重度 | 內容 | 狀態 |
|---|---|---|---|
| F-52-01 | 🟠 中 | `GET /admin/api/waf/stats` 完全無授權，未登入可讀 WAF 遙測 | **已修（未編譯）** |
| F-52-02 | 🟠 中 | 5 個頁面仍把 session token 寫進 localStorage（繞過 HttpOnly） | **已修（fixture 驗證）** |
| F-52-03 | 🟡 低 | viewer「所有 POST 403」只寫在註解，`require_viewer_readonly_middleware` 不存在 | 未修（草稿見 §11） |
| F-52-04 | 🟡 低 | IP 黑名單 DB 失敗時 fail-open | 未修（草稿見 §11） |
| F-52-05 | ⚪ 觀察 | `dashboard.html` 3 處動態 `onclick=` 被 CSP 擋（功能問題，非安全） | 未修（草稿見 §11） |

---

## 7. 已驗證的安全現況（可直接信任，不需重做）

CSRF（HMAC + 同源 + `verify_slice`）、session（256-bit CSPRNG、落盤 SHA-256、refresh 只在 HttpOnly cookie、
token 永不進 URL）、CSP（hash-based script + `script-src-attr 'none'` + Trusted Types）、
安全標頭（nosniff／XFO／Referrer-Policy／COOP／COEP／CORP／HSTS／Permissions-Policy）、
路徑處理（`safe_relative_path` + canonicalize + `openat(O_NOFOLLOW)`）、
分享簽章（HMAC 綁 path/exp/sid + 撤銷清單 + 三層解鎖限流）、
at-rest 加密（master key 信封 + 缺 key fail-closed）、
登入防暴力（IP + 帳號雙鑰匙 + 自動黑名單 + IPv6 群組鍵）。
20 項「稽核過無問題」的對照表在 `SECURITY_FINDINGS.md` §三。

---

## 8. 35 項待後端驗收（`BACKEND_PENDING_TESTS.md`）

**全部為 `BLOCKED`**（需要可編譯的環境）。

* **A. Phase 5.1 遺留 4 項**：未登入直開管理頁（B-51-A5）、三角色權限矩陣（B-51-B3）、
  登入表單與限流（B-51-B4）、OIDC／Passkey（B-51-B5）。
* **B. Phase 5.1 受阻 17 條路由**：entry、file-office、share-public、share-unlock、office-public、
  oidc、6 條 proxy、scanner、radar-tool、blocked／geo-blocked／hosting-blocked。
* **C. Phase 5.1 未測 2 條**：`/admin/mock`、`number`。
* **D. Phase 5.2 fixture 無法驗的 12 項**：B-52-01（F-52-01 修復驗證，**第一順位**）、
  B-52-02（前端 token 不落地，部署後複驗）、B-52-03（viewer 語意）、B-52-04（黑名單 fail-closed）、
  檔案端點 401、路徑穿越、分享簽章／IDOR、缺 CSRF 403、安全標頭實值、登入限流、
  OIDC／Passkey 邊界、審計寫入。

建議執行順序（同文件 §F）：`cargo build` → `cargo test` → B-52-01／08／09／06（curl 即可）→
B-51-A5／B-51-B3／B-52-03（需多個帳號）→ proxy／OIDC／Passkey／審計。

`tools/phase53_backend_tests.py`（草稿）已把這些寫成可執行的 HTTP 測試，等 binary 可以跑就能直接用，見 §11。

---

## 9. 測試限制（不要誤讀成 PASS）

1. **fixture 不是後端**：13 個 FIXTURE PASS 只證明「前端會做出正確動作」，不證明後端會拒絕。
2. **Phase 5.1 的 76 PASS** 也是 fixture 層；17 條路由因為需要真實認證／簽章而 BLOCKED。
3. 沒有做過：第三方 CVE 掃描、`cargo clippy`／`cargo audit`、滲透測試、fuzz、TLS 檢測、多副本 session 一致性。
4. 上一環境的所有「編譯相關」結論都**沒有**產生：`30e6c98` 從未 `cargo check` 過。

---

## 10. Phase 5.3–5.5 後續任務與驗收標準

### Phase 5.3：Rust 編譯、程式品質、效能、安全收尾

| # | 任務 | 驗收標準 |
|---|---|---|
| 1 | 工具鏈與環境 | 用 ≥1.89 的 rustc；`-j1`；記錄 CPU／RSS／磁碟；建議在 `Cargo.toml` 宣告 `rust-version` |
| 2 | `cargo check` → `build` → `test` → `clippy` | 四者全部產出完整日誌；clippy 不得有 `-D warnings` 失敗（既有警告逐一處理或明確記錄） |
| 3 | 確認 F-52-01 可編譯 | `cargo build` 通過；若失敗修根因，**不得移除授權檢查** |
| 4 | 真實後端 B-52-01 | 未登入／一般／管理員三種身分對 `/admin/api/waf/stats` → 401／401／200 |
| 5 | F-52-03 viewer 唯讀 | viewer 對業務寫入 403 `viewer_readonly`；logout／改密碼／passkey／client-log 仍可用 |
| 6 | F-52-04 黑名單 fail-closed | DB 故障時：60 秒內用最後有效快取，過期且無快取則拒絕 |
| 7 | F-52-05 inline onclick | 全站 DOM 無 inline handler；`data-view-unattended` 點擊仍能開名單 |
| 8 | 11 條待人工分類路由 | 每條寫出授權契約與證據（5.2 已完成靜態判定，見 `SECURITY_FINDINGS.md` §二） |
| 9 | 相依套件漏洞檢查 | `cargo audit`（或等效）；**禁止**未評估的大規模升級 |
| 10 | 效能 | CPU／RSS／啟動時間／API 延遲 p50-p95／SQLite 鎖等待／背景任務／事件監聽器洩漏 |
| 11 | 回歸 | 重跑 Phase 4.6.1／5.1／5.2 受影響的測試，結果不得低於原紀錄 |
| 12 | 文件 | `PHASE5.3-ACCEPTANCE.md`、`BUILD_REPORT.md`、`PERFORMANCE_REPORT.md`、`DEPENDENCY_AUDIT.md`、更新的 `SECURITY_FINDINGS.md`／`BACKEND_PENDING_TESTS.md` |

### Phase 5.4：真實後端驗收

清空 §8 的 35 項；每項標 PASS／FAIL／BLOCKED／NOT_TESTED；產出 `PHASE5.4-ACCEPTANCE.md`。

### Phase 5.5：上線準備

部署演練（Pterodactyl）、備份／還原、master key 輪替演練、監控與告警、回滾計畫。

**共同規則**（沿用迄今）：不得為了通過而放寬斷言；不得降低安全標準；不得修改已鎖定 UI；
每個缺陷都要有「重現步驟／根因／嚴重度／修復／回歸證據」。

---

## 11. Phase 5.3 未提交草稿（本包 `WIP-phase5.3/`）

上一個環境在 Phase 5.3 只做到「寫好、但沒編譯」就中止。**這些都沒有 commit**，
`git status` 會看到：

| 檔案 | 內容 | 狀態 |
|---|---|---|
| `src/adapters/admin_web/mod.rs` | （a）`require_viewer_readonly_middleware` + `viewer_readonly_allowed()` 白名單 + 接進 layer 鏈（F-52-03）；（b）`ip_is_blacklisted` 改為「最後有效值快取 + 失敗時 fail-closed」（F-52-04）；（c）新增 `phase53_security_tests` 4 個單元測試 | **未編譯** |
| `src/adapters/admin_web/static/dashboard.html` | 移除 3 處 inline `onclick`（保留 `data-view-unattended`，由既有委派監聽處理）（F-52-05） | 未做瀏覽器回歸 |
| `tools/phase53_backend_tests.py` | 真實後端 HTTP 驗收腳本（登入三角色、waf/stats、CSRF、viewer、路徑穿越、安全標頭、11 條路由契約） | 未執行 |
| `reports/phase5.3/` | 編譯嘗試的日誌（含 1.85.1 失敗原因）與記憶體監測 | 僅證據 |

處理建議（三選一，由接手者決定）：
1. **先驗證再用**：`git stash` 收起來 → 先把 `30e6c98` 編譯通過 → 再 `git stash pop` 逐項驗證。
2. **先丟棄再做**：`git checkout -- src/ && rm -f tools/phase53_backend_tests.py`，從乾淨的 `30e6c98` 重新實作（規格見 §10）。
3. **保留但隔離**：把草稿放到新分支 `wip/phase5.3`，不影響 `feat/ui-ds12-final`。

本包已把草稿存成 `WIP-phase5.3/phase53-wip.patch`（`git diff`）與原檔備份，即使丟棄也拿得回來。

---

## 12. Commit／分支／修改紀錄

| 分支 | HEAD | 說明 |
|---|---|---|
| `feat/ui-ds12-final` | **`30e6c98`** | 目前開發分支（未 push） |
| `main` | `8dd9bfc` | `origin/main` 跟隨；比開發分支少 6 個 commit |
| `fix/seo-indexability` | `6e4f7c1` | SEO 修正，已含在開發分支歷史內 |

`main..feat/ui-ds12-final` 的 6 個 commit（全部**未 push**）：

```
30e6c98 feat(phase5.2): 全站安全性、權限及資料隔離稽核（269 路由矩陣、2 個真缺陷已修）
5536217 feat(phase5.1): 全站功能與使用者情境驗收（76 PASS／4 BLOCKED，修 2 個真缺陷）
01ce6cd docs(phase4.6.1): ACCEPTANCE 補上程式碼 commit 98beaf2 與交付位置
98beaf2 feat(ui): Phase 4.6.1 全站 DS-1.2 統一（8 頁接入 --ds-* 色票層、20 頁稽核 880/880）
deb9908 chore(ui): Phase 4.5/4.6 checkpoint（12 頁 DS-1.2、CSS 收斂、測試與預覽）
6e4f7c1 fix(seo): 修正索引政策矛盾並補齊公開首頁內容（SEO_ROBOTS_V2 / fix140）
```

完整歷史：**461 個 commit**，起點 `d967922`（2026-08-22）。`GIT/tronclass-v6-history.bundle` 內含
**全部分支與未 push 的 commit**，可用 `git bundle verify` 驗證。

---

## 13. 文件索引（先讀這幾份）

| 檔案 | 用途 |
|---|---|
| `HANDOVER.md` | 逐階段的技術交接（最長，含 5.1／5.2 細節） |
| `PHASE5.2-ACCEPTANCE.md` | 安全稽核驗收：做了什麼、改了什么、限制 |
| `SECURITY_FINDINGS.md` | 5 個缺陷（含證據／根因／修復）＋20 項已稽核無問題 |
| `PERMISSION_MATRIX.md` | 269 條後端路由 × 12 層 layer × 10 條高風險端點防護 |
| `SECURITY_COVERAGE.md` | OWASP Top 10 對照＋「本階段沒做什麼」 |
| `BACKEND_PENDING_TESTS.md` | 35 項待後端驗收（含執行順序） |
| `PHASE5.1-ACCEPTANCE.md` | 功能驗收 76 PASS 的明細與 55 條路由狀態 |
| `FUNCTIONAL_COVERAGE.md` / `DEFECTS.md` | 功能覆蓋率與缺陷清單 |
| `DESIGN_SYSTEM.md` / `PHASE4.6.1-ACCEPTANCE.md` | 已鎖定 UI 的規格與驗收 |
| `NAVIGATION_ARCHITECTURE.md` / `NAVIGATION_INVENTORY.md` | V6 Shell／子頁架構與 55 條前端路由清單 |
| `CONTRIBUTING.md` | 貢獻規範 |

---

## 14. 交接檢查清單

- [ ] 確認 `git log -1` = `30e6c98`、分支 `feat/ui-ds12-final`
- [ ] `git bundle verify GIT/tronclass-v6-history.bundle`
- [ ] `cd PROJECT && sha256sum -c ../SHA256SUMS.txt`（在 `PROJECT/` 內應為全 OK）
- [ ] 安裝 rustc ≥ 1.89，`cargo check --no-default-features` 通過
- [ ] `cargo build` → 驗證 F-52-01 那 3 行授權檢查
- [ ] 依 §8 順序跑後端驗收，把 BLOCKED 逐項結案
- [ ] 決定 §11 草稿要保留或丟棄

---

## 15. 交付包驗證（2026-12-28 實測）

驗證方式與結果見 `DOCS/VERIFICATION-RECORD.md`；摘要：

| 檢查 | 結果 |
|---|---|
| `unzip -tq` | OK |
| 解壓檔案數 | 1237（1236 條雜湊 + `SHA256SUMS.txt`） |
| `sha256sum -c SHA256SUMS.txt` | **1236 條全 OK、0 FAILED**（請在**套件根目錄**執行，不是 `PROJECT/` 裡） |
| `git bundle verify` | The bundle records a complete history |
| 從 bundle clone | HEAD `30e6c98`、461 commits、3 分支、工作區乾淨 |
| `PROJECT/` 對照 git | 1222 個受版控檔案完全一致 |
| 敏感／編譯產物 | 0 個（無 `target`／`node_modules`／`*.db`／`*.secret`／`config.toml`） |

> 修正 §14 第 3 點的指令：應為
> `cd tronclass-v6-complete-handover && sha256sum -c SHA256SUMS.txt`
