# 任務 7：Git diff 安全退化審查（Phase 1–5.1）

**範圍**：V6 起點 `bef4845`（ptero auto-sync，Phase 2 之前）→ Phase 5.1 封版 `5536217`。

## 1. 安全核心檔案是否被改過

```
$ git log --oneline bef4845..5536217 -- \
    src/adapters/admin_web/auth.rs src/adapters/admin_web/csrf.rs src/adapters/admin_web/waf \
    src/dashboard_auth.rs src/session_client.rs src/secret_encryption.rs src/trusted_ip.rs
8dd9bfc ptero auto-sync 2026-12-26T15:03:20Z      ← 自動同步快照，之後的 Phase 2–5.1 都沒有再動
b083178 ptero auto-sync 2026-12-26T15:01:44Z
```

Phase 2.1／2.2／2.3／3.x／4.x／4.6.1／5.1 的**人工 commit 對安全核心檔案零變更**。

## 2. 「被刪除的安全相關行」逐條判讀

```
$ git diff bef4845..5536217 -- src | grep '^-' | grep -iE 'authorize|csrf|content-security-policy|httponly|samesite|x-frame|rate_limit|sanitiz|escape|csrf_token'
```

命中 20 行，全部屬於**同檔重構搬移**，不是防護移除：

| 被刪的行 | 判定 | 現在的狀態 |
|---|---|---|
| `" data-auth=\"ok\" data-account=… data-csrf=\"{}\""` | 同一段 `auth_attrs` 被重排／拆行 | `src/adapters/admin_web/pages.rs:757` 仍注入 `data-csrf`（`grep -n "data-csrf" src/adapters/admin_web/pages.rs`） |
| `function sanitizeCurrentUrl(){` ×3 | 頁面內嵌 script 被抽到 workspace 模組 | 仍在（`workspace/pages/{timetable,logs,activity,files}.js`） |
| `// F-03: token removed, auth via HttpOnly cookie` ×4 | 註解跟著程式碼搬家 | 語意不變（cookie-only） |
| `if(window.DOMPurify&&DOMPurify.sanitize){el.innerHTML=DOMPurify.sanitize(...)}` | 搬檔後合併寫法 | `grep -rc "DOMPurify.sanitize" static` → 仍有 7 處 |
| `login_csrf_rejected: '登入請求遭 CSRF 拒絕'` | 文案搬移 | 仍在（CSRF 拒絕仍會記錄登入事件） |
| `Escape` 鍵處理 ×4 | 浮層鍵盤處理重構 | 行為不變（Phase 5.1 H1 按鈕掃描、G 組手機測試皆通過） |

## 3. Phase 4.6.1／5.1 的實際改動範圍

```
$ git diff --name-only bef4845..5536217 -- src | grep -v "static/" 
src/SHA256SUMS.txt
src/adapters/admin_web/pages.rs        ← 只加 navigation-boot.js 注入 + 登入頁剝除該 asset
src/adapters/admin_web/workspace.rs    ← 只加 page/_asset 白名單（include_str! + 精確比對）
```

* `pages.rs`：新增 `WORKSPACE_SHELL_BOOT`（`<head>` 第一個 script）並在登入頁把它剝掉；
  **不影響** `auth_attrs` 的 `data-csrf` 注入。
* `workspace.rs`：`PAGE_SCRIPTS` 以 `include_str!` 在編譯期固定檔名、執行期只做 `==` 比對，
  **不可能**出現 `..`／絕對路徑／編碼繞過（比原本「拼路徑讀檔」更嚴）。

## 4. Phase 5.1（本階段基準 commit）的改動

```
5536217 feat(phase5.1) …
    src/adapters/admin_web/static/dashboard.html                    (+9 行 JS：hashchange → switchView)
    src/adapters/admin_web/static/workspace/pages/homework.js        (2 個 listener 改綁 ctx.signal)
    tools/*（測試工具）
```

* `dashboard.html`：只加 `hashchange` 監聽呼叫既有 `switchView`，白名單四個檢視；
  沒有動 `tronAdminToken`（仍固定回 `''`）、沒有動任何 fetch／token 傳遞。
* `homework.js`：把 `window.popstate`、`document.keydown` 從裸 `addEventListener`
  改成綁 `ctx.signal` —— **收緊**（離頁自動解除），不是放寬。

## 5. 結論

**Phase 1–5.1 沒有引入安全退化。** 唯一與安全相關的實質變化是 Phase 5.1 的 listener 生命週期修正（收緊）。
本階段（5.2）另外收緊了 `waf/stats` 的授權與 5 個頁面的 token 落地（見 `SECURITY_FINDINGS.md`）。
