# Phase 5.2 驗收報告（全站安全性、權限及資料隔離稽核）

**基準 commit**：`5536217`（Phase 5.1 封版）　**分支**：`feat/ui-ds12-final`　**日期**：2026-12-26
**範圍**：269 條後端路由 × 55 條前端路由 × 6 種角色；認證／授權／CSRF／XSS／注入／SSRF／路徑穿越／
資訊洩漏／CSP／CORS／速率限制／加密／審計／日誌遮蔽；V6 Router／Shell／快取是否削弱安全；Phase 1–5.1 的 diff 退化檢查。

---

## 0. 結論

| 指標 | 數字 |
|---|---|
| 掃描的路由 | **269** 條後端（逐個 handler 讀授權）＋ **55** 條前端 |
| STATIC 稽核 | 269 條路由分類、12 條 OWASP 規則、20 項人工對照 → **可重跑** |
| FIXTURE 測項 | **13 PASS｜0 FAIL｜10 BLOCKED** |
| 找到的缺陷 | **4 筆**（🟠 中 2、🟡 低 2）＋1 筆觀察 |
| 已修 | **2 筆**（F-52-01、F-52-02），均有回歸證據 |
| 未修（有理由） | F-52-03（授權語意變更，需編譯驗證 → B-52-03）、F-52-04（風險接受 → B-52-04）、F-52-05（UI 已鎖定） |
| 後端待驗清單 | **4＋17＋2＋12 = 35 項**（`BACKEND_PENDING_TESTS.md`） |
| 安全退化（Phase 1–5.1） | **0 筆**（`git diff bef4845..5536217 -- src` 逐條檢視） |

> **沒有任何後端行為被宣稱驗證通過。** 本階段禁止 `cargo`／`rustc`／Docker build／部署，
> 所有需要真實 Rust 後端、SQLite、真實認證的項目一律 `BLOCKED` 並集中列管。

---

## 1. 九項任務對照

| # | 任務 | 做法 | 證據／產出 |
|---|---|---|---|
| 1 | 盤點 55 條路由及相關 API，建立訪客／一般使用者／管理員權限矩陣 | 寫 `phase52_static_audit.py` 解析 `build_admin_router` 的 269 條路由 → 解析每個 handler 原始碼找授權呼叫（含追一層 `*_inner` 委派）→ 人工判定 12 條例外 | `PERMISSION_MATRIX.md`、`reports/phase5.2/stats/routes.json` |
| 2 | 審查認證中介層、Session、Cookie、OIDC、Passkey、登入登出、權限檢查 | 逐檔讀 `auth.rs`（1073 行）、`csrf.rs`、`session_client.rs`、`dashboard_auth.rs`、`passkey.rs`、`oidc.rs`、`mod.rs` 的 session/授權段 | `SECURITY_FINDINGS.md` §三（20 項對照）、`PERMISSION_MATRIX.md` §1 |
| 3 | OWASP Top 10、存取控制、IDOR、CSRF、XSS、SQLi、SSRF、路徑穿越、敏感資訊洩漏 | 12 條規則掃描（`phase52_rules.py`）＋逐條人工複核每個命中 | `SECURITY_COVERAGE.md` §1–§2；`stats/rules.json` |
| 4 | 教材雲端硬碟、公開分享、檔案上下載／預覽、AI 助理、雷達、管理 API 的安全邊界 | 逐端點讀防護（`safe_relative_path`、`secure_existing_material_path`、`openat(O_NOFOLLOW)`、`share_sig_v2`、`verify_office_sig`、`resolve_homework_target`、`resolve_targets`、`opencode::authorize_caller`） | `PERMISSION_MATRIX.md` §7 十條高風險端點 |
| 5 | CSP、CORS、安全標頭、Rate limiting、IP 黑名單、憑證加密、Master Key、審計、日誌遮蔽 | 讀 `admin_security_headers_middleware`／`format_csp`（完整 CSP 字串）、`csrf.rs`、`secret_encryption.rs`（信封＋輪替）、`auth.rs::admin_login_handler`（IP＋帳號雙鑰匙）、`redact_exact_secret` | `SECURITY_COVERAGE.md` §1（A02/A05/A07/A09 列）；FIXTURE S1–S3 |
| 6 | V6 Router／Shell／前端快取／跨頁生命週期是否削弱既有安全 | 讀 `workspace/navigation.js`（`routeScope.signal`）、`subpage-fetch.js`、`session-security.js`、`live-events.js`、`workspace.rs`（`include_str!` 白名單＋精確比對）；FIXTURE 驗 Storage 攔截與 CSRF 標頭仍生效 | `SECURITY_COVERAGE.md` §1 最後兩列；FIXTURE S2／S3 |
| 7 | 檢查 Git diff，確認 Phase 1–5.1 未引入安全退化 | `git diff bef4845..5536217 -- src` 逐條檢視「被刪除的安全相關行」；確認安全檔案在 V6 之後零變更 | `reports/phase5.2/diff/security-diff-review.md` |
| 8 | 靜態分析、原始碼審查、隔離 fixture 測試；修有證據的缺陷並補回歸 | F-52-01（Rust）＋F-52-02（前端）已修；回歸：`phase51_flows.py --group C,D` 25/25、`--group H` 8/8、`node --check` 5 檔、FIXTURE S1／S2 | `SECURITY_FINDINGS.md` 各筆「回歸」段 |
| 9 | Phase 5.1 的 4 項 BLOCKED、17 條受阻路由、2 條未測路由納入後續真實後端清單 | 逐項寫成可執行步驟與通過條件 | `BACKEND_PENDING_TESTS.md` §A／§B／§C（＋本階段新增 §D 12 項） |

---

## 2. 本階段修改的檔案

| 檔案 | 變更 | 對應缺陷 | 可驗證性 |
|---|---|---|---|
| `src/adapters/admin_web/waf/telemetry.rs` | `waf_stats_handler` 加 `session_token` ＋ `authorize` ＋ `is_admin` 檢查；import 補 `Query`／`HeaderMap`／`AdminQuery` | F-52-01 | STATIC 通過；**編譯與執行期 → BLOCKED（B-52-01）** |
| `src/adapters/admin_web/static/workspace/pages/timetable.js` | `?token=` 不再寫 localStorage；`tronAdminToken()` 固定回 `''` | F-52-02 | FIXTURE S1 PASS、`node --check` |
| `.../pages/logs.js` | 同上 | F-52-02 | 同上 |
| `.../pages/activity.js` | 同上 | F-52-02 | 同上 |
| `.../pages/files.js` | 同上（localStorage＋sessionStorage） | F-52-02 | 同上 |
| `.../pages/health.js` | 3 處：`sanitizeCurrentUrl()`×2、`doLogin()` 的 token 落地改為清除 | F-52-02 | 同上 |
| `tools/phase52_static_audit.py`（新） | 路由→handler→授權分類 | 任務 1 | 可重跑 |
| `tools/phase52_rules.py`（新） | 12 條 OWASP 規則 | 任務 3 | 可重跑 |
| `tools/phase52_matrix.py`（新） | 產生 `PERMISSION_MATRIX.md` | 任務 1 | 可重跑 |
| `tools/phase52_fixture_security.py`（新） | fixture 安全測項 S1–S17 | 任務 8 | 可重跑 |
| `tools/package_phase52.py`（新） | 交付 ZIP | 交付 | 可重跑 |

**沒有動**：任何 CSS／設計 token／UI 結構（Phase 4.6.1 鎖定）、任何授權語意（除了 F-52-01 那個端點）、
任何既有測試的通過門檻、任何豁免清單。

---

## 3. 安全防護未被降低的證明

| 檢查 | 結果 |
|---|---|
| CSP 是否放寬 | 未改動（`script-src-attr 'none'`、`require-trusted-types-for 'script'` 原樣） |
| CSRF 是否豁免變多 | 豁免仍只有 `logout` 與 `geo-restrict/request-access` |
| 認證／授權是否放寬 | 只把 `waf/stats` **收緊**成 admin；其餘未動 |
| Cookie 屬性 | 未動 |
| 速率限制 | 未動 |
| 既有測試門檻 | 未降低（Phase 5.1 的 80 項測項門檻原樣，抽測 C／D／H 全綠） |
| 新增 `!important`／降級樣式 | 0 |

---

## 4. 抽測回歸（本階段實際跑過）

```
phase51_flows.py --group C,D  → 25/25 PASS
phase51_flows.py --group H --pages timetable,logs,activity,files,health,homework → 8/8 PASS
phase52_fixture_security.py   → 13 PASS / 0 FAIL / 10 BLOCKED
phase52_static_audit.py       → 269 路由（admin 118 / session 39 / share 14 / proxy 7 / public 80 / 待人工 11）
phase52_rules.py              → 12 條規則（R3/R6 = 0，其餘全部人工複核）
node --check（5 個改動的頁面 JS）→ 全部通過
```

---

## 5. 風險與限制（必須一起讀）

1. **Rust 那一行改動沒有編譯過。** 這是全篇唯一的未編譯程式碼（`waf/telemetry.rs` 一個 handler）。
   它只用到本檔既有模式（`state.authorize` + `session.is_admin` + `unauthorized_response()`），
   但**未經 `cargo build`**，因此 `BACKEND_PENDING_TESTS.md` 把它排在第 1 順位（B-52-01）。
   若下一階段不允許編譯，正確做法是**先回退這一段**再談其他，而不是假設它可用。
2. **viewer 語意未定。** F-52-03 需要產品決定（維持本人範圍自服務寫入，或補全侷限）。本階段只記錄。
3. **fixture 不是後端。** 13 個 PASS 全部只證明「前端會做出正確動作」，不證明後端會拒絕。
4. **沒有做**第三方 CVE 掃描、`cargo clippy`／`cargo audit`、滲透測試、TLS 檢測、多副本一致性（見 `SECURITY_COVERAGE.md` §4）。

---

## 6. 停止點

Phase 5.2 可執行項全部完成：**0 FAIL**、**35 項 BLOCKED 已全部列管並附通過條件**。
依指示**不進入 Phase 5.3**，未 push／未 merge，未修改已鎖定的 UI。
