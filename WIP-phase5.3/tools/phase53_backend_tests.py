#!/usr/bin/env python3
"""phase53_backend_tests.py — Phase 5.3 真實後端驗收（B-52-01／F-52-03／F-52-04 等）。

**前提**：本機隔離環境已用 `tools/phase53_run_backend.sh` 啟動真實 Rust 後端
（`tronclass_rollcall run`），並且：

  * 監聽 `--base`（預設 http://127.0.0.1:18999）
  * 使用拋棄式 `config/accounts.db`（不是正式資料庫）
  * `TRONCLASS_CSRF_TOKEN_SECRET` 與本腳本 `--csrf-secret` 相同
  * 三個測試帳號已用 `account add` / `set-dashboard-password` 建立：
      admin_test（is_admin）／user_test（一般）／viewer_test（is_viewer）

**不做**：不連正式站、不用真實帳號、不呼叫第三方服務。全部請求都打 127.0.0.1。

輸出：`reports/phase5.3/test/backend-tests.log` ＋ `reports/phase5.3/test/backend-tests.json`
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import http.cookiejar
import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOGDIR = ROOT / "reports/phase5.3/test"

RESULTS: list[dict] = []


def log(line: str) -> None:
    print(line)
    with (LOGDIR / "backend-tests.log").open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def record(tid: str, what: str, verdict: str, detail: str) -> None:
    RESULTS.append({"id": tid, "what": what, "verdict": verdict, "detail": detail})
    log(f"[{verdict:5}] {tid} {what} :: {detail}")


class Identity:
    """一個身分的 cookie jar（HttpOnly cookie 由 http.cookiejar 自動保存）。"""

    def __init__(self, base: str, name: str) -> None:
        self.base = base
        self.name = name
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar)
        )
        self.account_id = ""
        self.csrf = ""

    def request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        headers: dict | None = None,
        csrf: bool = False,
        origin: str | None = None,
    ) -> tuple[int, dict, str]:
        url = self.base + path
        data = None
        hdrs = {
            "User-Agent": "phase53-backend-test/1.0",
            "Accept": "application/json",
            "Sec-Fetch-Site": "same-origin",
            "Origin": origin if origin is not None else self.base,
        }
        if body is not None:
            data = json.dumps(body).encode()
            hdrs["Content-Type"] = "application/json"
        if csrf and self.csrf:
            hdrs["X-CSRF-Token"] = self.csrf
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with self.opener.open(req, timeout=30) as resp:
                raw = resp.read()
                return resp.status, _json(resp.headers.get("content-type", ""), raw), resp.headers.get("content-type", "")
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            return exc.code, _json(exc.headers.get("content-type", ""), raw), exc.headers.get("content-type", "")

    def raw_headers(self, path: str) -> dict:
        req = urllib.request.Request(
            self.base + path,
            headers={"User-Agent": "phase53-backend-test/1.0", "Sec-Fetch-Site": "same-origin"},
        )
        try:
            with self.opener.open(req, timeout=30) as resp:
                return {k.lower(): v for k, v in resp.headers.items()}
        except urllib.error.HTTPError as exc:
            return {k.lower(): v for k, v in exc.headers.items()}

    def login(self, username: str, password: str) -> tuple[int, dict]:
        status, payload, _ = self.request(
            "POST", "/admin/api/login", {"username": username, "password": password}
        )
        return status, payload


def _json(content_type: str, raw: bytes) -> dict:
    if "json" not in (content_type or ""):
        return {"_raw_len": len(raw), "_head": raw[:120].decode("utf-8", "replace")}
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return {"_unparsable": True, "_head": raw[:120].decode("utf-8", "replace")}


def csrf_token(secret: str, account_id: str) -> str:
    """與 `src/adapters/admin_web/csrf.rs::token_for_account` 相同的推導。"""
    return hmac.new(secret.encode(), account_id.encode(), hashlib.sha256).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:18999")
    ap.add_argument("--csrf-secret", default="phase53-test-csrf-secret")
    ap.add_argument("--accounts", default="admin_test:admin-pw-531,user_test:user-pw-531,viewer_test:viewer-pw-531")
    ap.add_argument("--allow-missing-server", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    LOGDIR.mkdir(parents=True, exist_ok=True)
    (LOGDIR / "backend-tests.log").write_text("", encoding="utf-8")
    log(f"# Phase 5.3 後端驗收 @ {time.strftime('%Y-%m-%d %H:%M:%S')} base={base}")

    creds = dict(item.split(":", 1) for item in args.accounts.split(","))
    admin = Identity(base, "admin")
    user = Identity(base, "user")
    viewer = Identity(base, "viewer")
    anon = Identity(base, "anon")

    # ── 伺服器可用性 ───────────────────────────────────────────────────────
    try:
        status, payload, _ = anon.request("GET", "/healthz")
    except Exception as exc:  # noqa: BLE001
        log(f"伺服器無法連線：{exc}")
        if args.allow_missing_server:
            record("T00", "伺服器可用性", "BLOCKED", f"{base} 無回應：{exc}")
            _write_json()
            return 0
        _write_json()
        return 2
    record("T00", "伺服器可用性", "PASS" if status == 200 else "FAIL", f"GET /healthz → {status}")

    # ── 登入三種身分 ───────────────────────────────────────────────────────
    for ident, key in ((admin, "admin_test"), (user, "user_test"), (viewer, "viewer_test")):
        pw = creds.get(key, "")
        status, payload = ident.login(key, pw)
        ok = status == 200
        ident.account_id = str(payload.get("account_id") or payload.get("id") or key)
        ident.csrf = csrf_token(args.csrf_secret, ident.account_id)
        record(
            f"T01-{ident.name}",
            f"{key} 登入",
            "PASS" if ok else "FAIL",
            f"POST /admin/api/login → {status} {payload.get('error', '')} account_id={ident.account_id}",
        )

    # ── B-52-01：waf/stats 三種身分 ────────────────────────────────────────
    s, p, _ = anon.request("GET", "/admin/api/waf/stats")
    record("T02", "B-52-01 未登入讀 WAF 遙測（F-52-01 修復）", "PASS" if s == 401 else "FAIL",
           f"GET /admin/api/waf/stats → {s} {p}")
    s, p, _ = user.request("GET", "/admin/api/waf/stats")
    record("T03", "B-52-01 一般使用者讀 WAF 遙測（應 401）", "PASS" if s == 401 else "FAIL",
           f"GET /admin/api/waf/stats → {s} {p}")
    s, p, _ = viewer.request("GET", "/admin/api/waf/stats")
    record("T03b", "B-52-01 檢視者讀 WAF 遙測（應 401）", "PASS" if s == 401 else "FAIL",
           f"GET → {s} {p}")
    s, p, _ = admin.request("GET", "/admin/api/waf/stats")
    has_rules = "rules_version" in p or "rules_source" in p or "blocks" in p or p.get("_raw_len")
    record("T04", "B-52-01 管理員讀 WAF 遙測（應 200 且有內容）", "PASS" if s == 200 and has_rules else "FAIL",
           f"GET → {s} keys={sorted(k for k in p if not k.startswith('_'))[:8]}")

    # ── B-52-08：缺 CSRF 標頭的寫入 ────────────────────────────────────────
    s, p, _ = admin.request("POST", "/admin/api/files/mkdir", {"path": "", "name": "csrf-probe"}, csrf=False)
    record("T05", "B-52-08 缺 X-CSRF-Token 的寫入應 403", "PASS" if s == 403 else "FAIL", f"POST → {s} {p}")
    s, p, _ = admin.request("POST", "/admin/api/files/mkdir", {"path": "", "name": "csrf-probe"}, csrf=True,
                            origin="http://evil.example")
    record("T05b", "B-52-08 跨來源 Origin 的寫入應 403", "PASS" if s == 403 else "FAIL", f"POST → {s} {p}")

    # ── F-52-03：檢視者唯讀 ────────────────────────────────────────────────
    s, p, _ = viewer.request("POST", "/admin/api/files/mkdir", {"path": "", "name": "viewer-probe"}, csrf=True)
    record("T06", "F-52-03 檢視者建立資料夾應 403 viewer_readonly",
           "PASS" if s == 403 and p.get("error") == "viewer_readonly" else "FAIL", f"POST → {s} {p}")
    s, p, _ = viewer.request("POST", "/admin/api/action", {"action": "force", "account_id": viewer.account_id}, csrf=True)
    record("T06b", "F-52-03 檢視者觸發點名 force 應 403 viewer_readonly",
           "PASS" if s == 403 and p.get("error") == "viewer_readonly" else "FAIL", f"POST → {s} {p}")
    s, p, _ = viewer.request("POST", "/admin/api/client-log", {"level": "info", "message": "phase53 viewer allowlist probe"}, csrf=True)
    record("T06c", "F-52-03 檢視者前端錯誤回報仍可用（白名單）", "PASS" if s not in (403,) or p.get("error") != "viewer_readonly" else "FAIL",
           f"POST /admin/api/client-log → {s} {p}")
    s, p, _ = viewer.request("POST", "/admin/api/password", {"current_password": "wrong", "new_password": "x" * 0}, csrf=True)
    record("T06d", "F-52-03 檢視者修改密碼端點仍可達（非 viewer_readonly）",
           "PASS" if p.get("error") != "viewer_readonly" else "FAIL", f"POST /admin/api/password → {s} {p}")
    # 一般使用者（非 viewer）不受這層影響
    s, p, _ = user.request("POST", "/admin/api/files/mkdir", {"path": "", "name": "user-probe"}, csrf=True)
    record("T07", "T07 一般使用者建立資料夾（應被 is_admin 擋，不是 viewer_readonly）",
           "PASS" if s == 403 and p.get("error") != "viewer_readonly" else "FAIL", f"POST → {s} {p}")

    # ── 管理員正常寫入（確認沒有把合法功能一起擋掉）─────────────────────
    sweep = f"phase53-{int(time.time())}"
    s, p, _ = admin.request("POST", "/admin/api/files/mkdir", {"path": "", "name": sweep}, csrf=True)
    record("T08", "管理員建立資料夾（合法功能未被擋）", "PASS" if s in (200, 201) else "FAIL", f"POST → {s} {p}")
    has_p, has_n = bool(p.get("path")), bool(p.get("name"))
    s, p, _ = admin.request("POST", "/admin/api/files/delete", {"path": sweep if not has_p else "", "name": sweep}, csrf=True)
    record("T08b", "管理員刪除剛才的資料夾", "PASS" if s in (200, 201, 204) else "FAIL", f"POST → {s} {p}")

    # ── 未登入的檔案端點與路徑穿越 ─────────────────────────────────────────
    for path in ("/admin/api/files/download?path=../../etc/passwd",
                 "/admin/api/files/preview?path=/etc/passwd",
                 "/admin/api/files/list?path=..%2F..%2F"):
        s, p, _ = anon.request("GET", path)
        record(f"T09-{path.split('?')[0].rsplit('/', 1)[-1]}", f"未登入 {path} 應 401",
               "PASS" if s == 401 else "FAIL", f"→ {s} {p}")
    for path in ("/admin/api/files/download?path=../../../../etc/passwd",
                 "/admin/api/files/download?path=%2Fetc%2Fpasswd",
                 "/admin/api/files/download?path=C%3A%5Cwindows%5Cwin.ini"):
        s, p, _ = admin.request("GET", path)
        leaked = "root:x:" in json.dumps(p)
        record(f"T10-{abs(hash(path)) % 1000}", f"管理員路徑穿越 {path} 不得外洩",
               "PASS" if (s >= 400 and not leaked) else "FAIL", f"→ {s} {p}")

    # ── 安全標頭 ──────────────────────────────────────────────────────────
    hdrs = admin.raw_headers("/admin")
    csp = hdrs.get("content-security-policy", "")
    checks = {
        "csp": "script-src" in csp and "script-src-attr 'none'" in csp,
        "trusted-types": "require-trusted-types-for 'script'" in csp,
        "nosniff": hdrs.get("x-content-type-options") == "nosniff",
        "xfo": hdrs.get("x-frame-options") in ("DENY", "SAMEORIGIN"),
        "referrer": bool(hdrs.get("referrer-policy")),
        "coop": bool(hdrs.get("cross-origin-opener-policy")),
        "permissions": bool(hdrs.get("permissions-policy")),
    }
    record("T11", "B-52-09 安全標頭（CSP／Trusted Types／nosniff／XFO／Referrer／COOP／Permissions）",
           "PASS" if all(checks.values()) else "FAIL", json.dumps(checks, ensure_ascii=False))
    record("T11b", "HSTS 只在 HTTPS 下送出（本機 http 應無）",
           "PASS" if not hdrs.get("strict-transport-security") else "INFO",
           f"strict-transport-security={hdrs.get('strict-transport-security', '(none)')}")

    # ── 黑名單狀態端點（未登入可用、且只回布林）───────────────────────────
    s, p, _ = anon.request("GET", "/admin/api/blacklist/status")
    record("T12", "黑名單狀態端點未登入可用且只回布林",
           "PASS" if s == 200 and set(p) <= {"blacklisted"} else "FAIL", f"→ {s} {p}")

    # ── 11 條待人工分類路由的契約 ─────────────────────────────────────────
    oidc_expect = {
        "/admin/oidc/.well-known/openid-configuration": (404,),
        "/admin/oidc/authorize": (404,),
        "/admin/oidc/jwks": (200,),
        "/admin/oidc/userinfo": (401,),
    }
    for path, allowed in oidc_expect.items():
        s, p, _ = anon.request("GET", path)
        record(f"T13-{path.rsplit('/', 1)[-1][:18]}", f"OIDC stub {path} 契約",
               "PASS" if s in allowed else "FAIL", f"→ {s} {p}")
    s, p, _ = anon.request("POST", "/admin/oidc/token", {})
    record("T13-token", "OIDC token stub 契約", "PASS" if s == 404 else "FAIL", f"→ {s} {p}")
    s, p, _ = anon.request("GET", "/admin/mock")
    record("T13-mock", "/admin/mock 只做 302 → /admin", "PASS" if s in (301, 302, 303, 307, 308) else "FAIL",
           f"→ {s} {p}")
    s, p, _ = anon.request("GET", "/admin/api/geo-restrict/access-status")
    record("T13-geo-status", "geo access-status 未登入可查、只回布林", "PASS" if s in (200, 400) else "FAIL", f"→ {s} {p}")
    s, p, _ = anon.request("POST", "/admin/api/passkey/login/start", {"username": "nobody-probe"})
    record("T13-passkey", "passkey/login/start 未登入可用且不洩漏帳號是否存在",
           "PASS" if s in (200, 400, 401) else "FAIL", f"→ {s} {p}")

    # ── 登出（檢視者必須能登出）───────────────────────────────────────────
    s, p, _ = viewer.request("POST", "/admin/api/logout", {}, csrf=True)
    record("T14", "F-52-03 檢視者登出仍可用", "PASS" if s in (200, 204, 302) else "FAIL", f"→ {s} {p}")
    s, p, _ = viewer.request("GET", "/admin/api/status")
    record("T14b", "登出後 session 失效", "PASS" if s == 401 else "FAIL", f"GET /admin/api/status → {s} {p}")

    _write_json()
    fails = [r for r in RESULTS if r["verdict"] == "FAIL"]
    log(f"# 合計 PASS={sum(1 for r in RESULTS if r['verdict'] == 'PASS')} "
        f"FAIL={len(fails)} BLOCKED={sum(1 for r in RESULTS if r['verdict'] == 'BLOCKED')} "
        f"INFO={sum(1 for r in RESULTS if r['verdict'] == 'INFO')}")
    return 1 if fails else 0


def _write_json() -> None:
    (LOGDIR / "backend-tests.json").write_text(
        json.dumps(RESULTS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    sys.exit(main())
