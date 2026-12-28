# Phase 5.3 未提交草稿（DO NOT TRUST — 未編譯、未回歸）

這些檔案是 2026-12-28 在 Phase 5.3 早期寫好、但**從未編譯或驗證**的草稿。
`phase53-wip.patch` 是 `git diff`（相對 `30e6c98`，只含已追蹤檔案的修改）；
`tools/phase53_backend_tests.py` 與 `reports/phase5.3/` 是當時新增的未追蹤檔案。

## 套用方式（在乾淨的 30e6c98 上）

```bash
git checkout feat/ui-ds12-final        # HEAD = 30e6c98
git apply --stat WIP-phase5.3/phase53-wip.patch   # 先看範圍
git apply -p1 WIP-phase5.3/phase53-wip.patch      # patch 內路徑為 a/ b/ 前綴
cp WIP-phase5.3/tools/phase53_backend_tests.py tools/
```

套用後**必須**：`cargo check --no-default-features` → `cargo build` → `cargo test` → `cargo clippy`，
並依 MASTER_HANDOVER.md §10 的驗收標準逐項驗證。**不要假設它可用。**

## 內容摘要

1. `src/adapters/admin_web/mod.rs`
   - F-52-03：新增 `require_viewer_readonly_middleware` / `viewer_readonly_allowed()`（18 條自助白名單），
     並以 `viewer_guard_state` 接入 router 的 layer 鏈（位於 CSRF 層內側）。
   - F-52-04：`ip_is_blacklisted()` 改為「`IP_BLACKLIST_LAST_GOOD` 最後有效值快取（TTL 60s、上限 2048 筆）
     ＋ DB 失敗且無有效快取時 fail-closed」。
   - 新增 `#[cfg(test)] mod phase53_security_tests`（4 個純邏輯測試：白名單允許／拒絕／路徑精確比對／快取）。
2. `src/adapters/admin_web/static/dashboard.html`
   - F-52-05：移除 3 處 `onclick="window.openUnattendedModal(...)"`，保留 `data-view-unattended`
     （頁面已有 capture 階段委派監聽呼叫 `openUnattendedModal`）。
   - 註：`var cNameArg=...` 因此變成未使用的變數（`var`，不會報錯）。
3. `tools/phase53_backend_tests.py`
   - 真實後端 HTTP 驗收腳本：三身分登入、`/admin/api/waf/stats` 401/401/200、缺 CSRF 403、
     跨來源 403、viewer 唯讀（403 `viewer_readonly`）與白名單、管理員檔案 mkdir/delete、
     未登入檔案端點 401、路徑穿越、安全標頭、11 條待人工分類路由契約、登出。
   - CSRF token 以 `HMAC-SHA256(TRONCLASS_CSRF_TOKEN_SECRET, account_id)` 自行推導，
     需與伺服器端同一把密鑰。
   - 尚未寫「後端啟動腳本」：需要的步驟見 MASTER_HANDOVER.md §4.2／§8（config ＋ 3 個
     `account add` ＋ `account dashboard-password`），以及 `TRONCLASS_ALLOW_INSECURE_LOCAL_HTTP=1`。

## 已排除的內容

草稿中沒有任何真實密碼、金鑰或 token；測試帳號名稱為 `admin_test`／`user_test`／`viewer_test`，
密碼僅為測試字串，且只會存在於拋棄式的本機 `accounts.db`。
