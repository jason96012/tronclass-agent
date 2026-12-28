#!/usr/bin/env python3
"""Phase 5.2：由靜態稽核結果產生 PERMISSION_MATRIX.md（權限矩陣）。

輸入：reports/phase5.2/stats/routes.json（tools/phase52_static_audit.py 的產物）
      src/adapters/admin_web/static/workspace/routes.json（55 條前端路由）
輸出：PERMISSION_MATRIX.md

只做資料整理，不下新的判斷；人工判定結果寫在 ADJUDICATED 表裡（附理由）。
"""
from __future__ import annotations

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATS = ROOT / "reports/phase5.2/stats"
OUT = ROOT / "PERMISSION_MATRIX.md"

# 12 條「掃描器找不到授權檢查」的路由，逐一人工判定的結果。
ADJUDICATED: dict[str, tuple[str, str]] = {
    "/admin/api/waf/stats": ("FIXED", "原本無任何授權（F-52-01）；已改為要求 admin session"),
    "/admin/mock": ("OK", "只回 302 → /admin，無資料"),
    "/.well-known/openid-configuration": ("OK", "OIDC discovery，只回 keys:[]"),
    "/admin/oidc/.well-known/openid-configuration": ("OK", "同上"),
    "/admin/oidc/authorize": ("OK", "一律 401（未實作授權碼流程）"),
    "/admin/oidc/token": ("OK", "一律 401"),
    "/admin/oidc/userinfo": ("OK", "一律 401"),
    "/admin/oidc/jwks": ("OK", "只回 keys:[]"),
    "/admin/api/blacklist/status": ("OK", "只回 {blacklisted:bool}，有 IP 速率限制"),
    "/admin/api/geo-restrict/request-access": ("OK", "公開申請端點；有 IP 速率限制、body 上限、失敗一律當無 path、CSRF 豁免但同源檢查仍在"),
    "/admin/api/geo-restrict/access-status": ("OK", "只回自己 IP 的申請狀態；有速率限制"),
    "/admin/api/passkey/login/start": ("OK", "登入前置，設計上必須公開；有 IP 黑名單與速率限制（IP_RATE_LIMIT_MAX_ATTEMPTS）"),
}

ROLE_DOC = """\
| 角色 | 取得方式 | 可做的事 | 程式碼依據 |
|---|---|---|---|
| 訪客（未登入） | — | 讀公開頁（`/`、robots、sitemap、靜態資產）、OIDC 401 端點、繳交 API 前的登入端點 | 路由分類 `public`／`public?`（逐條人工判定，見 §4） |
| 分享連結持有者 | `/pub/share`、`/pub/office` 簽章 | 讀「那一份」被分享的檔案；有密碼者需先 `POST /pub/share/unlock` | `share_sig_v2`（HMAC-SHA256，綁 path+exp+sid）、撤銷清單、解鎖 cookie `Path=/pub` |
| 一般使用者（session） | 帳號密碼／Passkey 登入 | 自己的作業、課表、通知設定、裝置；`resolve_targets` 只允許 `session.account_id` | `authorize()`、`resolve_targets()`、`resolve_homework_target()` |
| 檢視者（viewer） | 管理員設定 `set_viewer` | 文件宣稱「所有 POST /admin/api/* 一律 403」，**實作僅逐端點限制**（F-52-03） | 註解引用的 `require_viewer_readonly_middleware` 不存在 |
| 管理員 | `is_admin` 帳號 | 全部管理 API（帳號增修、黑名單、停權、分享撤銷、檔案寫入、runtime 設定…） | 各 handler 內 `if !session.is_admin { unauthorized }`／`require_admin()` |
| 代理授權（tc-go） | `/admin/tc-go` 簽發的 grant + ticket cookie | 只走 iClass 反向代理路徑；只接受獨立代理網域 + HTTPS | `consume_tc_grant`、`tc_grant_active`、`tc_ticket_from_cookie` |
"""


def main() -> int:
    data = json.loads((STATS / "routes.json").read_text(encoding="utf-8"))
    routes = data["routes"]
    chain = data["middleware"]
    front = json.loads((ROOT / "src/adapters/admin_web/static/workspace/routes.json").read_text(encoding="utf-8"))

    tally: dict[str, int] = {}
    for r in routes:
        tally[r["auth"]] = tally.get(r["auth"], 0) + 1

    lines = [
        "# Phase 5.2 權限矩陣（PERMISSION MATRIX）",
        "",
        f"* 後端路由：**{len(routes)}** 條（來源 `src/adapters/admin_web/mod.rs::build_admin_router`，由 `tools/phase52_static_audit.py` 解析）",
        f"* 前端路由：**{len(front)}** 條（`src/adapters/admin_web/static/workspace/routes.json`）",
        "* 分類方式：**逐個 handler 讀原始碼**，找出實際的授權呼叫（`authorize`／`authorize_any`／`require_admin`／`is_admin`／"
        "分享簽章／代理 grant），並追一層委派（`*_inner`）。不是靠命名慣例猜。",
        "",
        "## 1. 角色模型",
        "",
        ROLE_DOC,
        "## 2. 路由分類統計",
        "",
        "| 分類 | 路由數 | 意義 |",
        "|---|---|---|",
        f"| admin | {tally.get('admin', 0)} | 需要有效 session **且** `is_admin` |",
        f"| session | {tally.get('session', 0)} | 需要有效 session（含自本人範圍的讀寫） |",
        f"| share_token | {tally.get('share_token', 0)} | 公開端點，但以 HMAC 簽章／解鎖 cookie 限定單一檔案 |",
        f"| proxy_token | {tally.get('proxy_token', 0)} | iClass 代理 grant／ticket |",
        f"| public | {tally.get('public', 0)} | 真正公開（含靜態資產） |",
        f"| public? | {tally.get('public?', 0)} | 掃描器找不到授權呼叫 → 全部人工判定（見 §4） |",
        "",
        "## 3. 全域中介層順序（由外到內）",
        "",
        "```",
    ]
    for i, name in enumerate(chain, 1):
        lines.append(f"{i:2d}. {name}")
    lines += [
        "```",
        "",
        "> 授權**不在**這些全域層裡，而是在每個 handler（以及 `admin_same_origin_middleware` 的 CSRF／同源檢查）。"
        "因此「路由有沒有授權」必須逐個 handler 讀，這正是本矩陣的做法。",
        "",
        "## 4. 需要人工判定的 12 條路由（掃描器找不到授權呼叫）",
        "",
        "| 路由 | 判定 | 依據 |",
        "|---|---|---|",
    ]
    for r in routes:
        if r["auth"] != "public?":
            continue
        verdict, why = ADJUDICATED.get(r["path"], ("UNREVIEWED", "⚠ 尚未人工判定"))
        lines.append(f"| `{r['method']} {r['path']}` | **{verdict}** | {why} |")

    lines += [
        "",
        "## 5. 寫入端點（POST／PUT／PATCH／DELETE）與 CSRF",
        "",
        "`admin_same_origin_middleware` 對所有 `/admin/api/*` 的變更方法要求："
        "(1) 同源（`Origin`／`Sec-Fetch-Site`），(2) 若解析得到有效 session 則必須帶 `X-CSRF-Token`"
        "（HMAC-SHA256(帳號)，固定時間比較）。豁免只有 `/admin/api/logout` 與 "
        "`/admin/api/geo-restrict/request-access`（被擋的瀏覽器也要能申請／登出）。",
        "",
        "| 方法 | 路由 | 授權分類 | 是否變更狀態 |",
        "|---|---|---|---|",
    ]
    for r in sorted((x for x in routes if x["method"] in ("POST", "PUT", "PATCH", "DELETE")),
                    key=lambda x: x["path"]):
        lines.append(f"| {r['method']} | `{r['path']}` | {r['auth']} | 是 |")

    lines += [
        "",
        "## 6. 前端 55 條路由 × 角色",
        "",
        "`permission` 欄位是前端路由表自己的宣告；實際守門一律在後端 handler。"
        "「最嚴後端端點」是該頁主要 API 的分類，用來說明「就算前端只做顯示，資料仍受後端保護」。",
        "",
        "| # | 路由 | URL | permission | 外殼 | 最嚴後端端點分類 |",
        "|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(front, 1):
        lines.append(f"| {i} | `{r['id']}` | `{r['url']}` | {r['permission']} | "
                     f"{'shell' if r['shell'] else r['layout']} | 見 §5／§7 |")

    lines += [
        "",
        "## 7. 高風險端點與其防護（逐條對照）",
        "",
        "| 端點 | 風險 | 實際防護（原始碼位置） |",
        "|---|---|---|",
        "| `GET /admin/api/files/download` | IDOR／路徑穿越 | `session_materials_root(session)` 以**本人**帳號推導根目錄；`safe_relative_path` 拒絕絕對路徑／`..`／磁碟機代號／NUL／控制字元；`secure_existing_material_path` 再 canonicalize 並確認仍在 root 內、拒絕 symlink；Linux 用 `openat(O_NOFOLLOW)` 開檔 |",
        "| `GET /admin/api/files/preview` | 同上 + XSS（HTML 預覽） | 同上；回應另有 `nosniff`、內容型別嗅探與 framable 限制 |",
        "| `GET /admin/api/homework/file`／`attachment` | IDOR（他人作業附件） | `resolve_homework_target()`：非管理員帶別的 `account_id` 直接 401 |",
        "| `GET /pub/share` | 未授權取得檔案 | `verify_share_sig_v2`（HMAC 綁 path/exp/sid）+ `share_snapshot_by_sid` 比對 path + 撤銷清單 |",
        "| `POST /pub/share/unlock` | 密碼暴力破解 | 三層速率限制（IP 60s、每分享 20 次/15min、全域 120 次/60s）+ Argon2 + 每次嘗試寫 `share_access_append` |",
        "| `GET /pub/office` | 任意檔案讀取 | `verify_office_sig`（HMAC 綁 path+exp，獨立 purpose 字串） |",
        "| `POST /admin/api/action` | 權限提升 | 敏感 action 需 `is_admin`；其餘由 `resolve_targets` 限制在本人帳號 |",
        "| `GET /tc/{*path}` 等代理 | SSRF／CSRF 轉發 | 只允許獨立代理網域 + HTTPS；上游 base 取自 config；非 GET 需同源 `Origin` + 代理 CSRF token + `Sec-Fetch-Site: same-origin` |",
        "| `POST /admin/api/ai/opencode/chat` | 提示注入／越權模型呼叫 | 需 admin session；`authorize_caller` 另驗 allowlist |",
        "| `POST /admin/api/client-log` | 日誌注入／DoS | 需 session；每帳號每分鐘上限；欄位全部 `sanitize_client_field` 截斷 |",
        "",
        "## 8. 前端 55 條路由的角色對照（Phase 5.1 覆蓋沿用）",
        "",
        "Phase 5.1 的 `FUNCTIONAL_COVERAGE.md` 已逐條列出 55 條路由的功能覆蓋與 BLOCKED 原因；"
        "本階段補的是「權限邊界」：該表的 `BLOCKED` 條目同時代表**權限無法在 fixture 驗證**，"
        "已全部納入 `BACKEND_PENDING_TESTS.md`。",
        "",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"寫出 {OUT.relative_to(ROOT)}：後端 {len(routes)} 條、前端 {len(front)} 條、中介層 {len(chain)} 層")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
