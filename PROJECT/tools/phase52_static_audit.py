#!/usr/bin/env python3
"""Phase 5.2 靜態稽核：從原始碼抽出「路由 → handler → 授權強度」的權限矩陣。

這支工具**只讀原始碼**，不執行任何東西、不連網、不編譯。
輸出：
  reports/phase5.2/stats/routes.json   每條路由的 path／method／handler／auth 分類／CSRF 跡象
  reports/phase5.2/stats/middleware.json 全域中介層（layer）順序
  PERMISSION_MATRIX.md                 人可讀的權限矩陣

分類規則（由弱到強，取 handler 內實際出現的最強證據）：
  public        沒有任何 session／token 檢查
  share_token   走分享 token（/pub/*、/admin/api/shares 驗 token）
  session       有 session 檢查（authorize／authorize_any／resolve_page_session…）
  admin         另有角色檢查（require_admin／is_admin→403）
  proxy_token   走 tc-go 代理授權（authorize_tc_grant 等）

用法：python3 tools/phase52_static_audit.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
MOD = SRC / "adapters/admin_web/mod.rs"
OUT = ROOT / "reports/phase5.2/stats"
MD = ROOT / "PERMISSION_MATRIX.md"

MARK_SESSION = ("authorize_any(", "authorize_any_from_cookies(", "authorize(&", "resolve_page_session(",
                "authorize_caller(", "authorized_response(", "unauthorized_response(")
MARK_ADMIN = ("require_admin(", "is_admin", "require_viewer_readonly", "forbidden_response(")
MARK_CSRF = ("verify_csrf", "csrf_ok", "check_csrf", "csrf_rejected", "csrf_token_matches", "csrf::")
MARK_SHARE = ("share_token", "share_unlock", "access_token", "allowlist_token", "verify_share")
MARK_PROXY = ("authorize_tc_grant", "tc_grant", "authorize_proxy")


def balanced(text: str, start: int) -> int:
    """從 text[start]（應為 '('）起算，回傳對應的 ')' 之後的位置。"""
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == '"':
            j = i + 1
            while j < len(text):
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    break
                j += 1
            i = j
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    return -1


def router_text() -> str:
    text = MOD.read_text(encoding="utf-8")
    start = text.index("pub fn build_admin_router")
    end = text.index("\n}\n", text.index(".with_state(state)", start))
    return text[start:end]


def parse_routes() -> list[dict]:
    text = router_text()
    routes: list[dict] = []
    for m in re.finditer(r"\.route\(", text):
        close = balanced(text, m.end() - 1)
        if close < 0:
            continue
        blob = text[m.end():close - 1]
        path_m = re.match(r'\s*"([^"]+)"', blob)
        if not path_m:
            continue
        path = path_m.group(1)
        rest = blob[path_m.end():]
        pairs = re.findall(r"\b(get|post|put|patch|delete|any)\s*\(([^()]*)\)", rest)
        if not pairs:
            continue
        for method, handler in pairs:
            h = handler.strip().replace("axum::routing::", "")
            routes.append({"path": path, "method": method.upper(), "handler": h.replace(" ", "")})
    return routes


def resolve_handler(spec: str) -> tuple[pathlib.Path | None, str]:
    """'files::files_list_handler' → (檔案, 函式名)。

    同名的 handler（例如 radar 與 radar_input 都有 post_handler）必須用模組名解析，
    否則會把 A 模組的授權檢查誤算到 B 模組的路由上。
    """
    parts = spec.split("::")
    name = parts[-1].split("(")[0].strip()
    module = parts[-2] if len(parts) >= 2 else ""
    candidates = sorted(SRC.rglob("*.rs"))
    # 1) 檔名（或資料夾名）與模組名相同者優先
    for f in candidates:
        if f.stem == module or f.parent.name == module:
            if re.search(rf"\bfn {re.escape(name)}\b", f.read_text(encoding="utf-8", errors="ignore")):
                return f, name
    # 2) 退而求其次：全樹搜尋；多個候選時回傳第一個但標記 ambiguous
    hits = [f for f in candidates
            if re.search(rf"\bfn {re.escape(name)}\b", f.read_text(encoding="utf-8", errors="ignore"))]
    if len(hits) > 1:
        print(f"⚠ handler 名稱不唯一：{spec} → {[str(h.relative_to(ROOT)) for h in hits]}")
    return (hits[0] if hits else None), name


def body_of(path: pathlib.Path, name: str) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(rf"\bfn {re.escape(name)}\b", text)
    if not m:
        return ""
    brace = text.find("{", m.end())
    if brace < 0:
        return ""
    depth, i = 0, brace
    while i < len(text):
        c = text[i]
        if c == '"':
            j = i + 1
            while j < len(text):
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    break
                j += 1
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[brace:i + 1]
        i += 1
    return text[brace:]


def expand_delegation(path: pathlib.Path | None, body: str, depth: int = 1) -> str:
    """handler 常常只是 `xxx_inner(...)` 的包裝（panic 攔截、逾時控制）。

    只看最外層會把「內部才有 authorize_any」的端點誤判成 public —— 本工具會
    跟著同檔案內被呼叫的函式再往下看 depth 層（預設 1 層）。
    """
    if path is None or depth <= 0:
        return body
    text = path.read_text(encoding="utf-8", errors="ignore")
    called = set(re.findall(r"\b([a-z_][a-z0-9_]{3,})\(", body))
    extra = []
    for name in sorted(called):
        if name in ("json", "format", "matches", "spawn", "from_slice", "new", "to_string"):
            continue
        m = re.search(rf"\bfn {re.escape(name)}\b", text)
        if not m:
            continue
        start = text.find("{", m.end())
        if start < 0:
            continue
        depth_b, i = 0, start
        while i < len(text):
            if text[i] == "{":
                depth_b += 1
            elif text[i] == "}":
                depth_b -= 1
                if depth_b == 0:
                    break
            i += 1
        extra.append(text[start:i + 1])
    return body + "\n" + "\n".join(extra)


def classify(path: str, body: str) -> tuple[str, list[str]]:
    ev: list[str] = []
    has_session = [m for m in MARK_SESSION if m in body]
    has_admin = [m for m in MARK_ADMIN if m in body]
    has_csrf = [m for m in MARK_CSRF if m in body]
    has_share = [m for m in MARK_SHARE if m in body]
    has_proxy = [m for m in MARK_PROXY if m in body]
    ev += [f"session:{m}" for m in has_session]
    ev += [f"admin:{m}" for m in has_admin]
    ev += [f"csrf:{m}" for m in has_csrf]
    ev += [f"share:{m}" for m in has_share]
    ev += [f"proxy:{m}" for m in has_proxy]
    if path.startswith("/pub/") or path.startswith("/pub"):
        return "share_token", ev
    if has_proxy:
        return "proxy_token", ev
    if has_admin and has_session:
        return "admin", ev
    if has_session:
        return "session", ev
    if has_share:
        return "share_token", ev
    if path in ("/", "/robots.txt", "/sitemap.xml", "/healthz", "/csp-report", "/manifest.webmanifest",
                "/service-worker.js") or path.startswith(("/favicon", "/apple-touch-icon", "/og-image",
                                                          "/admin/static/", "/admin/pwa/")):
        return "public", ev
    return "public?", ev      # 需要人工檢視：路由看起來該受保護卻找不到檢查


def middleware_chain() -> list[str]:
    text = router_text()
    out = []
    for m in re.finditer(r"\.layer\(\s*(?:axum::middleware::from_fn\(\s*)?([A-Za-z_:][\w:]*)", text):
        name = m.group(1)
        if name.startswith("DefaultBodyLimit"):
            continue
        out.append(name)
    return out


def main() -> int:
    routes = parse_routes()
    for r in routes:
        f, name = resolve_handler(r["handler"])
        r["file"] = str(f.relative_to(ROOT)) if f else ""
        body = body_of(f, name) if f else ""
        body = expand_delegation(f, body)
        r["auth"], r["evidence"] = classify(r["path"], body)
        r["has_csrf"] = any(m in body for m in MARK_CSRF)
        r["has_token_check"] = any(m in body for m in MARK_SESSION)
        r["lines"] = len(body.splitlines())
    chain = middleware_chain()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "routes.json").write_text(json.dumps(
        {"routes": routes, "middleware": chain, "total": len(routes)}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (OUT / "middleware.json").write_text(json.dumps(chain, ensure_ascii=False, indent=2), encoding="utf-8")

    tally: dict[str, int] = {}
    for r in routes:
        tally[r["auth"]] = tally.get(r["auth"], 0) + 1
    print(f"路由 {len(routes)} 條；分類：" + "、".join(f"{k}={v}" for k, v in sorted(tally.items())))
    print(f"全域 layer {len(chain)} 層：{chain}")
    unresolved = [r for r in routes if not r["file"]]
    if unresolved:
        print("⚠ 找不到 handler 原始碼：", [(r["path"], r["handler"]) for r in unresolved][:10])
    return 0


if __name__ == "__main__":
    sys.exit(main())
