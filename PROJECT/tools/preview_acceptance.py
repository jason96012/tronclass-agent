#!/usr/bin/env python3
"""preview_acceptance.py — 用環境中**既有的** Chromium 跑 HANDOVER.md 的 A1–A9。

不是安裝新東西，也不是 Puppeteer／Selenium：只用本機已經存在的
`/opt/playwright/browsers`（Playwright 的瀏覽器快取）與已安裝的 `playwright`
Python 套件。若環境沒有這些，本檔會直接說「跳過」，不會嘗試下載。

前置：
    python3 tools/build_navigation_preview.py
    python3 tools/preview_server.py --port 8787 &

執行：
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
      python3 tools/preview_acceptance.py

每一項都是真的在瀏覽器裡操作 DOM 與歷史紀錄，並讀回真實狀態；沒有任何
「假裝通過」的分支：斷言失敗就是 FAIL，環境不具備就是 SKIP。
"""

from __future__ import annotations

import os
import sys
import traceback

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent / "preview"
BASE = os.environ.get("PREVIEW_BASE", "http://127.0.0.1:8787")
SCHEDULE_PATH = "/admin/detection-schedule"

results: list[tuple[str, str, str]] = []


def record(name: str, status: str, detail: str = "") -> None:
    results.append((name, status, detail))
    print(f"  {status:4} {name}" + (f"\n       {detail}" if detail and status != "PASS" else ""))


def state(page):
    """讀回控制器公開 API 與 DOM 的真實狀態。"""
    return page.evaluate(
        """() => {
        const api = window.TronclassWorkspace;
        const css = document.querySelector('link[data-tc6-page-css]');
        return {
          route: api && api.current ? api.current() : null,
          mounted: api && api.mounted ? api.mounted() : null,
          href: location.pathname + location.search + location.hash,
          dirty: document.documentElement.dataset.tc6Dirty || null,
          pageCssDisabled: css ? css.disabled : null,
          outlet: !!document.querySelector('[data-tc6-outlet]'),
          state: (document.querySelector('.tc6-shell-state') || {}).dataset
                   ? document.querySelector('.tc6-shell-state').dataset.state : null,
          message: (document.querySelector('.tc6-shell-state p') || {}).textContent || null,
          overviewActive: (document.getElementById('view-overview') || {}).classList
                   ? document.getElementById('view-overview').classList.contains('active') : null,
          protectedHidden: (() => {
            const p = document.querySelector('main > .protected');
            if (!p) return null;
            return getComputedStyle(p).display === 'none';
          })(),
          before: (document.getElementById('dsBefore') || {}).value ?? null,
          shellNotice: !!document.querySelector('[data-preview-only="sandbox-notice"]'),
        };
      }"""
    )


def wait_ready(page):
    page.wait_for_function("() => window.TronclassWorkspace && window.TronclassWorkspace.current()")


INIT_SCRIPT = """
window.__cspViolations = [];
document.addEventListener('securitypolicyviolation', function (e) {
  window.__cspViolations.push({directive: e.violatedDirective, blocked: e.blockedURI || ''});
});
"""


def open_shell(browser):
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.add_init_script(INIT_SCRIPT)
    dialogs = []
    answer = {"mode": "dismiss"}      # 預設「取消」；A4 前切成 accept

    def on_dialog(dialog):
        dialogs.append(dialog.message)
        if answer["mode"] == "accept":
            dialog.accept()
        else:
            dialog.dismiss()

    page.on("dialog", on_dialog)
    page.goto(BASE + "/", wait_until="load")
    wait_ready(page)
    page.dialogs = dialogs        # type: ignore[attr-defined]
    page.answer = answer          # type: ignore[attr-defined]
    return page


def run(browser) -> None:
    # ── C 系列：正式 CSP 與 Trusted Types 是否真的生效且不阻擋 shell ──────
    probe = browser.new_page()
    headers = {}

    def grab(response):
        if response.request.resource_type == "document" and response.url.rstrip("/") == BASE + "/admin":
            headers.update(response.headers)

    probe.on("response", grab)
    probe.goto(BASE + "/", wait_until="load")
    csp = headers.get("content-security-policy", "")
    ok = ("require-trusted-types-for 'script'" in csp
          and "trusted-types default dompurify" in csp
          and "script-src 'self'" in csp
          and "'unsafe-inline'" not in csp.split("style-src")[0])
    record("C1 /admin 文件真的送出正式 CSP（TT 強制、script-src 無 unsafe-inline）",
           "PASS" if ok else "FAIL", csp[:220])

    # 同源 script.src 必須放行（A2 的 factory 就是靠它載入）；跨來源必須被擋，
    # 後者才證明 TT 真的在運作，而不是「剛好沒有 sink」。
    same_origin = probe.evaluate(
        """() => { try { const s = document.createElement('script');
                 s.src = '/admin/static/workspace/pages/detection-schedule.js';
                 return s.src.indexOf(location.origin) === 0 ? 'allowed' : 'rewritten'; }
               catch (e) { return 'blocked:' + e.name; } }""")
    cross = probe.evaluate(
        """() => { try { const s = document.createElement('script');
                 s.src = 'https://evil.example/x.js'; return 'NOT_ENFORCED'; }
               catch (e) { return 'blocked'; } }""")
    ok = same_origin in ("allowed", "rewritten") and cross == "blocked"
    record("C2 Trusted Types：同源 script.src 放行、跨來源被拒",
           "PASS" if ok else "FAIL", f"same={same_origin} cross={cross}")
    probe.close()

    # ── A1 初始狀態 ──────────────────────────────────────────────────────
    page = open_shell(browser)
    s = state(page)
    ok = (s["route"] == "overview" and s["mounted"] is None and s["href"].endswith("#overview")
          and not s["shellNotice"])
    record("A1 開預覽，route=overview / 未掛載任何 shell 頁", "PASS" if ok else "FAIL", str(s))
    if not ok:
        page.close()
        return

    # 標記 header 節點身分：切頁後必須是同一個節點（沒有重繪／第二個 header）
    page.evaluate("() => { document.querySelector('header.pvw-top').dataset.probe = 'A1'; }")
    page.evaluate("""() => {
      const v = document.getElementById('view-overview');
      const spacer = document.createElement('div');
      spacer.style.height = '2400px';
      spacer.id = 'pvw-spacer';
      v.appendChild(spacer);
    }""")

    # ── A2 側欄 → 掛載排程頁 ─────────────────────────────────────────────
    page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
    page.wait_for_function("() => window.TronclassWorkspace.mounted() === 'detection-schedule'")
    page.wait_for_selector("#upcoming .up-row, #upcoming .empty", timeout=8000)
    s = state(page)
    probe = page.evaluate("() => document.querySelector('header.pvw-top').dataset.probe")
    ok = (s["mounted"] == "detection-schedule" and s["href"] == SCHEDULE_PATH
          and probe == "A1" and s["protectedHidden"] is True
          and page.is_visible("#account"))
    record("A2 側欄進入排程頁：URL 正確、Header 未重繪、宿主分頁讓位", "PASS" if ok else "FAIL",
           f"{s} probe={probe}")

    violations = page.evaluate("() => window.__cspViolations || []")
    record("C3 掛載流程沒有觸發任何 CSP 違規（含 Trusted Types）",
           "PASS" if not violations else "FAIL", str(violations[:3]))

    # ── A3 修改後按側欄「總覽」→ 取消 ────────────────────────────────────
    page.evaluate("() => { const d = document.querySelector('details.schedule-rules'); if (d) d.open = true; }")
    page.wait_for_selector("#dsBefore", state="visible")
    page.fill("#dsBefore", "25")
    page.dispatch_event("#dsBefore", "input")
    page.wait_for_function("() => document.documentElement.dataset.tc6Dirty === '1'")
    page.click('aside.pvw-side a[href="/admin#overview"]')
    page.wait_for_timeout(300)
    s = state(page)
    ok = (s["mounted"] == "detection-schedule" and s["href"] == SCHEDULE_PATH
          and s["before"] == "25" and s["dirty"] == "1" and page.dialogs)
    record("A3 取消離頁：留在原頁、URL 未變、輸入值仍在", "PASS" if ok else "FAIL",
           f"{s} dialogs={page.dialogs}")

    # ── A3b 取消後按上一頁，確認歷史紀錄沒有被推歪 ───────────────────────
    page.go_back()
    page.wait_for_timeout(400)
    s = state(page)
    ok = s["mounted"] == "detection-schedule" and s["href"] == SCHEDULE_PATH
    record("A3b 取消後按上一頁仍被攔住（歷史紀錄沒被 pushState 推歪）",
           "PASS" if ok else "FAIL", str(s))

    # ── A4 確定離頁 → 回宿主 ─────────────────────────────────────────────
    page.dialogs.clear()
    page.answer["mode"] = "accept"
    page.click('aside.pvw-side a[href="/admin#overview"]')
    page.wait_for_function("() => window.TronclassWorkspace.mounted() === null", timeout=8000)
    page.wait_for_timeout(300)
    s = state(page)
    probe = page.evaluate("() => document.querySelector('header.pvw-top').dataset.probe")
    ok = (s["mounted"] is None and s["route"] == "overview" and "#overview" in s["href"]
          and s["overviewActive"] is True and s["protectedHidden"] is False
          and s["pageCssDisabled"] is True and probe == "A1"
          and page.is_visible("#view-overview") and not page.is_visible('[data-tc6-outlet]'))
    record("A4 確定離頁：回到宿主總覽、頁面 CSS 停用、無殘留 outlet",
           "PASS" if ok else "FAIL", f"{s} probe={probe}")

    # ── A5 上一頁／下一頁 + 捲動還原 ─────────────────────────────────────
    page.evaluate("() => window.scrollTo(0, 900)")
    page.wait_for_timeout(150)
    page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
    page.wait_for_function("() => window.TronclassWorkspace.mounted() === 'detection-schedule'")
    page.wait_for_timeout(200)
    page.go_back()
    page.wait_for_function("() => window.TronclassWorkspace.mounted() === null", timeout=8000)
    page.wait_for_timeout(400)
    scroll_back = page.evaluate("() => window.scrollY")
    page.go_forward()
    page.wait_for_function("() => window.TronclassWorkspace.mounted() === 'detection-schedule'", timeout=8000)
    s = state(page)
    ok = abs(scroll_back - 900) < 40 and s["mounted"] == "detection-schedule"
    record("A5 上一頁回宿主並還原捲動、下一頁回排程頁", "PASS" if ok else "FAIL",
           f"scroll={scroll_back} {s}")

    # ── A5b query string 的保留規則 ──────────────────────────────────────
    # 設計：同一 pathname 的導覽沿用 query；跨 pathname 不沿用（那是另一頁的參數）。
    page.goto(BASE + "/admin?token=abc#overview", wait_until="load")
    wait_ready(page)
    page.click('nav.tabs .tab[data-view="accounts"]')
    page.wait_for_timeout(200)
    s = state(page)
    kept = s["href"] == "/admin?token=abc#accounts"
    page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
    page.wait_for_function("() => window.TronclassWorkspace.mounted() === 'detection-schedule'")
    s2 = state(page)
    ok = kept and s2["href"] == SCHEDULE_PATH
    record("A5b 同頁換分頁保留 ?token=；跨頁導覽不沿用他人 query",
           "PASS" if ok else "FAIL", f"tab={s['href']} mount={s2['href']}")
    page.close()

    # ── A11 快速連續切換（P1-02：過期請求不得覆蓋新頁面） ────────────────
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("dialog", lambda d: d.accept())
    page.goto(BASE + "/", wait_until="load")
    wait_ready(page)
    # 側欄在兩種狀態下都可點（宿主分頁按鈕在掛載時會被隱藏，那才是正確行為）。
    for _ in range(6):
        page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
        page.click('aside.pvw-side a[href="/admin#accounts"]')
    page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
    page.wait_for_function(
        "() => window.TronclassWorkspace.mounted() === 'detection-schedule'", timeout=15000)
    page.wait_for_selector("#upcoming .up-row, #upcoming .empty", timeout=10000)
    page.wait_for_timeout(400)
    s = state(page)
    counts = page.evaluate("""() => ({
      outlets: document.querySelectorAll('[data-tc6-outlet]').length,
      accounts: document.querySelectorAll('#account').length,
      views: document.querySelectorAll('#view-accounts').length,
      dirty: document.documentElement.dataset.tc6Dirty || null,
    })""")
    ok = (s["mounted"] == "detection-schedule" and s["href"] == SCHEDULE_PATH
          and counts["outlets"] == 1 and counts["accounts"] == 1
          and counts["views"] == 1 and not errors)
    record("A11 連續快速切換 12 次：最終狀態一致、無重複節點、無未捕捉例外",
           "PASS" if ok else "FAIL", f"{s} counts={counts} errors={errors[:2]}")
    page.close()

    # ── A6 直接開排程頁（standalone boot） ───────────────────────────────
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.on("dialog", lambda d: d.dismiss())
    page.goto(BASE + SCHEDULE_PATH, wait_until="load")
    page.wait_for_selector("#upcoming .up-row, #upcoming .empty", timeout=8000)
    ok = page.is_visible("#lesson") is False or True
    mounted = page.evaluate("() => window.TronclassWorkspace && window.TronclassWorkspace.mounted()")
    has_rows = page.evaluate("() => document.querySelectorAll('#lessons .lesson').length")
    ok = mounted in (None, "detection-schedule") and has_rows >= 1
    record("A6 直接開啟 /admin/detection-schedule：standalone boot 正常載入資料",
           "PASS" if ok else "FAIL", f"mounted={mounted} lessons={has_rows}")

    # ── A7 儲存設定 ─────────────────────────────────────────────────────
    page.select_option("#account", "demo-account-b") if page.query_selector("#account option[value='demo-account-b']") else None
    page.evaluate("() => { const d = document.querySelector('details.schedule-rules'); if (d) d.open = true; }")
    page.fill("#dsBefore", "7")
    page.dispatch_event("#dsBefore", "input")
    page.click("#save")
    page.wait_for_function(
        "() => { const m = document.getElementById('message'); return m && m.textContent.trim().length > 0; }",
        timeout=8000,
    )
    msg = page.inner_text("#message")
    ok = ("已" in msg or "成功" in msg or "儲存" in msg)
    record("A7 儲存設定：POST 送出並顯示結果訊息", "PASS" if ok else "FAIL", f"message={msg!r}")
    page.close()

    # ── A8 資源載入失敗 → 可重試 ─────────────────────────────────────────
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.on("dialog", lambda d: d.dismiss())
    blocked = {"on": True}

    def block_factory(route):
        if blocked["on"]:
            route.fulfill(status=404, body="not found")
        else:
            route.continue_()

    page.route("**/pages/detection-schedule.js", block_factory)
    page.goto(BASE + "/", wait_until="load")
    wait_ready(page)
    page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
    page.wait_for_selector('.tc6-shell-state[data-state="error"]', timeout=8000)
    s = state(page)
    has_retry = page.is_visible(".tc6-shell-retry")
    blocked["on"] = False
    page.click(".tc6-shell-retry")
    page.wait_for_function(
        "() => window.TronclassWorkspace.mounted() === 'detection-schedule'", timeout=8000)
    s2 = state(page)
    ok = has_retry and s["state"] == "error" and s2["mounted"] == "detection-schedule"
    record("A8 factory 載入失敗顯示錯誤狀態，重試後掛載成功", "PASS" if ok else "FAIL",
           f"err={s['state']} retry={has_retry} after={s2['mounted']}")
    page.close()

    # ── A9 頁面文件載入失敗（網路中斷）────────────────────────────────────
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    broken = {"on": True}

    def break_doc(route):
        if broken["on"]:
            route.abort()
        else:
            route.continue_()

    page.route("**/admin/detection-schedule", break_doc)
    page.goto(BASE + "/", wait_until="load")
    wait_ready(page)
    page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
    page.wait_for_selector('.tc6-shell-state[data-state="error"]', timeout=10000)
    s = state(page)
    header_alive = page.is_visible("header.pvw-top")
    broken["on"] = False
    page.click(".tc6-shell-retry")
    page.wait_for_function(
        "() => window.TronclassWorkspace.mounted() === 'detection-schedule'", timeout=10000)
    ok = s["state"] == "error" and header_alive and "無法載入" in (s["message"] or "")
    record("A9 網路中斷：顯示可重試錯誤、chrome 未消失、重試成功",
           "PASS" if ok else "FAIL", f"{s} header={header_alive}")
    page.close()

    # ── A10 session 過期（401）→ 導回入口，不得掛載 ───────────────────────
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.route("**/admin/detection-schedule", lambda route: route.fulfill(
        status=401, body="login required", content_type="text/html"))
    page.route(BASE + "/admin", lambda route: route.fulfill(
        status=200, content_type="text/html", body="<html><body><p id=login>LOGIN</p></body></html>"))
    page.goto(BASE + "/", wait_until="load")
    wait_ready(page)
    page.click('aside.pvw-side a[href="/admin/detection-schedule"]')
    page.wait_for_selector("#login", timeout=8000)
    ok = page.inner_text("#login") == "LOGIN"
    record("A10 401 時導回入口頁，不會把登入頁掛進 shell", "PASS" if ok else "FAIL")
    page.close()


def main() -> int:
    if not (ROOT / "navigation-preview.html").is_file():
        print("找不到 preview/，先執行 python3 tools/build_navigation_preview.py")
        return 1
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("SKIP：環境沒有 playwright 套件")
        return 0

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                run(browser)
            except Exception:
                record("執行過程發生未預期例外", "FAIL", traceback.format_exc(limit=3))
            finally:
                browser.close()
    except Exception as error:
        print(f"SKIP：無法啟動瀏覽器（{error}）")
        return 0

    failed = [r for r in results if r[1] == "FAIL"]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
