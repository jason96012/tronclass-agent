#!/usr/bin/env python3
"""Phase 5.2 隔離 fixture 安全測試（只打本機 fixture，不碰正式站／真實帳號）。

三種結果：
  PASS／FAIL  fixture 上真的觀測到的行為
  BLOCKED     需要真實後端（Rust + SQLite + 認證）才能驗，fixture 沒有那個語意；
              本階段禁止 Cargo／部署，因此**不標 PASS**

統計寫入 reports/phase5.2/stats/fixture-security.json，原始紀錄寫 tests/fixture-security.log。

用法：bash tools/_srv_restart.sh && python3 tools/phase52_fixture_security.py
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIC = ROOT / "src/adapters/admin_web/static"
ROWS: list[dict] = []


def add(name: str, status: str, detail: str) -> None:
    ROWS.append({"name": name, "status": status, "detail": detail})
    print(f"{status:8} {name} {detail}")


def new_page(browser, viewport=(1440, 900)):
    ctx = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]})
    page = ctx.new_page()
    return ctx, page


def s1_token_not_persisted(browser, base: str) -> None:
    """S1：`?token=` 不得被任何頁面寫進 Web Storage；tronAdminToken 必須永遠空字串。"""
    for pid in ["timetable", "health", "logs", "activity", "files", "homework", "credits"]:
        ctx, page = new_page(browser)
        page.goto(f"{base}/admin/{pid}?token=S-52-PROBE", wait_until="load")
        page.wait_for_timeout(1200)
        r = page.evaluate("""() => ({ls: localStorage.getItem('tronclass_admin_session'),
                                   ss: sessionStorage.getItem('tronclass_admin_session'),
                                   tok: (typeof window.tronAdminToken === 'function') ? window.tronAdminToken() : '',
                                   url: location.search.includes('token=')})""")
        ok = r["ls"] in (None, "", "cookie") and r["ss"] in (None, "", "cookie") and r["tok"] == ""
        add(f"S1 {pid}：token 不落地、tronAdminToken() 空字串", "PASS" if ok else "FAIL", json.dumps(r, ensure_ascii=False))
        ctx.close()


def s2_storage_guard(browser, base: str) -> None:
    """S2：session-security.js 的 Storage 攔截真的會清掉 token（縱深防禦本體）。"""
    ctx, page = new_page(browser)
    page.goto(f"{base}/admin/logs", wait_until="load")
    # 頁面已啟用 Trusted Types（CSP require-trusted-types-for），不能用 textContent 注入；
    # fixture 有服務這支檔案，所以直接以 <script src> 載入（與正式頁面同一份檔案）。
    page.add_script_tag(url=f"{base}/admin/static/js/session-security.js")
    page.wait_for_timeout(500)
    r = page.evaluate("""() => { localStorage.setItem('tronclass_admin_session', 'REAL-TOKEN');
                                sessionStorage.setItem('tronclass_admin_session', 'REAL-TOKEN');
                                localStorage.setItem('tronclass_admin_saved_login', 'pw');
                                return {ls: localStorage.getItem('tronclass_admin_session'),
                                        ss: sessionStorage.getItem('tronclass_admin_session'),
                                        pw: localStorage.getItem('tronclass_admin_saved_login')}; }""")
    ok = r["ls"] in (None, "cookie") and r["pw"] is None
    add("S2 session-security.js：Storage 攔截會清掉 token 與密碼", "PASS" if ok else "FAIL", json.dumps(r, ensure_ascii=False))
    ctx.close()


def s3_csrf_header(browser, base: str) -> None:
    """S3：session-security.js 會替非 GET 的 /admin/api/* 自動附上 X-CSRF-Token。

    觀測點用 Playwright 的 request 事件（伺服器端看到的 header），不靠 JS 內再包一層
    —— 前者才是真正送到伺服器的內容。
    """
    ctx, page = new_page(browser)
    page.goto(f"{base}/admin/logs", wait_until="load")
    page.evaluate("""() => document.documentElement.setAttribute('data-csrf', 'TEST-CSRF-VALUE')""")
    page.add_script_tag(url=f"{base}/admin/static/js/session-security.js")
    page.wait_for_timeout(500)
    seen: list[dict] = []
    page.on("request", lambda req: seen.append({"url": req.url, "method": req.method,
                                                "csrf": req.headers.get("x-csrf-token")})
            if "/admin/api/" in req.url else None)
    page.evaluate("""async () => { try { await fetch('/admin/api/logs', {method: 'POST', body: '{}'}); } catch (_) {} }""")
    page.wait_for_timeout(900)
    post = [s for s in seen if s["method"] == "POST"]
    get = [s for s in seen if s["method"] == "GET"]
    ok = bool(post) and all((s["csrf"] or "") == "TEST-CSRF-VALUE" for s in post) and all(not s["csrf"] for s in get)
    add("S3 session-security.js：非 GET /admin/api/* 會附 X-CSRF-Token（GET 不附）",
        "PASS" if ok else "FAIL", json.dumps({"post": post, "get": get}, ensure_ascii=False))
    ctx.close()


def s4_inline_handlers(browser, base: str) -> None:
    """S4：渲染後 DOM 上不應有 inline 事件屬性（CSP script-src-attr 'none' 的實際效果）。"""
    total = 0
    per_page = {}
    for pid in ["dashboard", "files", "timetable", "homework", "notifications", "settings"]:
        ctx, page = new_page(browser)
        url = f"{base}/admin" if pid == "dashboard" else f"{base}/admin/{pid}"
        page.goto(url, wait_until="load")
        page.wait_for_timeout(1800)
        n = page.evaluate("""() => document.querySelectorAll('[onclick],[onerror],[onload],[onmouseover],[onfocus]').length""")
        per_page[pid] = n
        total += n
        ctx.close()
    add("S4 頁面 DOM 無 inline 事件屬性（CSP 不放行 script-src-attr）", "PASS" if total == 0 else "FAIL",
        json.dumps(per_page, ensure_ascii=False))


def s5_external_scripts(browser, base: str) -> None:
    """S5：不得載入非白名單外部來源的 script（避免供應鏈與 CSP 破口）。"""
    allow = ("static.cloudflareinsights.com",)
    bad = {}
    for pid in ["dashboard", "files", "ai", "homework"]:
        ctx, page = new_page(browser)
        url = f"{base}/admin" if pid == "dashboard" else f"{base}/admin/{pid}"
        page.goto(url, wait_until="load")
        page.wait_for_timeout(1500)
        srcs = page.evaluate("""() => [...document.querySelectorAll('script[src]')].map(s => s.src)""")
        off = [s for s in srcs if not (s.startswith(base) or any(a in s for a in allow))]
        bad[pid] = off
        ctx.close()
    add("S5 只載入同源／白名單 script", "PASS" if not any(bad.values()) else "FAIL", json.dumps(bad, ensure_ascii=False))


def s6_target_blank(browser, base: str) -> None:
    """S6：target=_blank 連結必須帶 rel=noopener（reverse tabnabbing）。"""
    bad = {}
    for pid in ["dashboard", "files", "bulletins", "credits"]:
        ctx, page = new_page(browser)
        url = f"{base}/admin" if pid == "dashboard" else f"{base}/admin/{pid}"
        page.goto(url, wait_until="load")
        page.wait_for_timeout(1500)
        n = page.evaluate("""() => [...document.querySelectorAll('a[target="_blank"]')]
            .filter(a => !/(^|\\s)noopener(\\s|$)/.test(a.rel || '')).length""")
        bad[pid] = n
        ctx.close()
    add("S6 target=_blank 連結都帶 rel=noopener", "PASS" if sum(bad.values()) == 0 else "FAIL",
        json.dumps(bad, ensure_ascii=False))


def s7_no_secret_in_responses(browser, base: str) -> None:
    """S7：API 回應不得夾帶 token／密碼欄位（fixture 的資料即為樣本）。"""
    ctx, page = new_page(browser)
    page.goto(f"{base}/admin/files", wait_until="load")
    bodies = []
    for path in ["/admin/api/files/list", "/admin/api/shares", "/admin/api/homework", "/admin/api/status"]:
        r = page.evaluate("""async (p) => { const res = await fetch(p, {credentials: 'same-origin'});
            const t = await res.text(); return {p, status: res.status, body: t.slice(0, 4000)}; }""", path)
        bodies.append(r)
    leaks = [b["p"] for b in bodies
             if any(k in b["body"] for k in ('"password"', '"token"', '"refresh_token"', 'secret', 'BEGIN PRIVATE KEY'))]
    add("S7 API 回應不含 password／token／secret 欄位", "PASS" if not leaks else "FAIL",
        json.dumps({"leaks": leaks, "checked": [b["p"] for b in bodies]}, ensure_ascii=False))
    ctx.close()


def blocked_items() -> None:
    """需要真實後端的項目：一律 BLOCKED，不假裝驗過。"""
    for name, why in [
        ("S8 未登入 GET /admin/api/waf/stats 應回 401", "fixture 沒有這條路由；修復在 Rust 層"),
        ("S9 檢視者（viewer）不得寫入 /admin/api/*", "需要真實 session 與 SQLite 角色欄位"),
        ("S10 未登入存取 /admin/api/files/download 應回 401", "fixture 的 API 一律注入授權成功"),
        ("S11 路徑穿越（../、絕對路徑、symlink）對檔案端點的防護", "檔案端點在 Rust + 真實檔案系統"),
        ("S12 分享連結簽章／過期／撤銷與 IDOR", "HMAC 簽章驗證在 Rust 層"),
        ("S13 CSRF 缺失時伺服器回 403", "fixture 不實作 admin_same_origin_middleware"),
        ("S14 CSP／HSTS／X-Frame-Options／COOP 實際回應標頭", "fixture 不送安全標頭；標頭由 Rust 中介層產生"),
        ("S15 登入速率限制與 IP 黑名單", "需要真實登入處理器"),
        ("S16 OIDC／Passkey 認證邊界", "需要真實 IdP／WebAuthn"),
        ("S17 審計紀錄（activity_events）寫入內容與遮罩", "fixture 不寫 DB"),
    ]:
        add(name, "BLOCKED", why)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8790")
    ap.add_argument("--log", default=str(ROOT / "reports/phase5.2/tests/fixture-security.log"))
    ap.add_argument("--json", default=str(ROOT / "reports/phase5.2/stats/fixture-security.json"))
    a = ap.parse_args()
    base = a.base.rstrip("/")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        s1_token_not_persisted(browser, base)
        s2_storage_guard(browser, base)
        s3_csrf_header(browser, base)
        s4_inline_handlers(browser, base)
        s5_external_scripts(browser, base)
        s6_target_blank(browser, base)
        s7_no_secret_in_responses(browser, base)
        blocked_items()
        browser.close()
    counts: dict[str, int] = {}
    for r in ROWS:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    p = pathlib.Path(a.log)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(f'{r["status"]:8} {r["name"]} {r["detail"]}' for r in ROWS) +
                 f"\n\n總計 " + "｜".join(f"{k} {v}" for k, v in sorted(counts.items())) + "\n", encoding="utf-8")
    j = pathlib.Path(a.json)
    j.parent.mkdir(parents=True, exist_ok=True)
    j.write_text(json.dumps({"rows": ROWS, "counts": counts}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n總計 " + "｜".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return 1 if counts.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
