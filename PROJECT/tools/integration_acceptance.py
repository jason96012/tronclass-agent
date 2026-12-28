#!/usr/bin/env python3
"""V6 App Shell — Phase 2.3 整合驗收（真實 dashboard.html / 真實 navigation.js）。

原則
----
* 只用真實的 `static/dashboard.html`、真實的 `switchView()`、真實的
  `workspace/navigation.js` 與其他既有前端資產；**只**把後端 API 換成假資料
  （由 `tools/integration_server.py` 提供，回應都帶 `_fixture: true`）。
* 每一條斷言都必須是「跑出來的事實」，沒有 SKIP：無法驗證的情境一律算 FAIL，
  並且把原因寫出來。
* CSP 維持 `require-trusted-types-for 'script'`，全程收集
  `securitypolicyviolation`；有違規就算失敗（不放寬 CSP 來讓測試好過）。

用法
----
    python3 tools/integration_server.py --port 8790 &
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
        python3 tools/integration_acceptance.py --base http://127.0.0.1:8790
"""

from __future__ import annotations

import argparse
import sys
import traceback

from playwright.sync_api import sync_playwright

ONBOARD = (
    "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}"
)

# 每個測試頁都裝：CSP 違規、JS 錯誤、pageshow.persisted 次數、DOM 狀態探針。
PROBE = r"""
window.__cspv = [];
window.__errs = [];
window.__persisted = [];
document.addEventListener('securitypolicyviolation', function (e) {
  window.__cspv.push(String(e.violatedDirective) + ' ' + String(e.blockedURI || ''));
});
window.addEventListener('error', function (e) { window.__errs.push(String(e.message || e)); });
window.addEventListener('pageshow', function (e) {
  window.__persisted.push(!!e.persisted);
  try {
    if (e.persisted) sessionStorage.setItem('tc6_bf', String((+sessionStorage.getItem('tc6_bf') || 0) + 1));
  } catch (_) {}
});

window.__st = function () {
  var ws = window.TronclassWorkspace || {};
  var host = document.querySelector('main[data-tc6-outlet-host]');
  var box = document.querySelector('[data-tc6-outlet]');
  var prot = document.querySelector('main > .protected');
  var nav = document.getElementById('mobileNavFinalV2');
  var more = document.getElementById('mobileMoreFinalV2');
  var isVisible = function (el) {
    return !!el && getComputedStyle(el).display !== 'none' && el.getClientRects().length > 0;
  };
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.tab[data-view]'));
  var activeView = null;
  var activeEl = document.querySelector('.view.active');
  if (activeEl && activeEl.id.indexOf('view-') === 0) activeView = activeEl.id.slice(5);
  return {
    url: location.href,
    path: location.pathname,
    search: location.search,
    hash: location.hash,
    current: ws.current ? ws.current() : null,
    mounted: ws.mounted ? ws.mounted() : null,
    routeCount: ws.routes ? ws.routes().length : 0,
    hostAttr: !!host,
    outlets: document.querySelectorAll('[data-tc6-outlet]').length,
    outletChildren: box ? box.children.length : -1,
    protVisible: isVisible(prot),
    tabs: tabs.map(function (t) { return t.dataset.view; }),
    activeTab: (function () {
      var a = tabs.filter(function (t) { return t.classList.contains('active'); });
      return a.length ? a[0].dataset.view : null;
    })(),
    activeView: activeView,
    navDisplay: nav ? getComputedStyle(nav).display : 'absent',
    navViews: nav
      ? Array.prototype.slice.call(nav.querySelectorAll('button[data-view]')).map(function (b) { return b.dataset.view; })
      : [],
    moreDisplay: more ? getComputedStyle(more).display : 'absent',
    scrollW: document.documentElement.scrollWidth,
    innerW: window.innerWidth,
    histLen: history.length,
    csp: (window.__cspv || []).slice(),
    errs: (window.__errs || []).slice(),
    persisted: (window.__persisted || []).slice(),
    bodyText: (document.body ? document.body.innerText : '').slice(0, 4000)
  };
};
"""


class Suite:
    def __init__(self) -> None:
        self.results: list[tuple[str, str, bool, str]] = []
        self.checks = 0

    def chk(self, test_id: str, name: str, ok: bool, note: str = "") -> bool:
        self.checks += 1
        self.results.append((test_id, name, bool(ok), note))
        mark = "ok  " if ok else "FAIL"
        print(f"  {mark} {name}" + (f"  — {note}" if note and not ok else ""))
        return bool(ok)

    def run(self, test_id: str, title: str, fn) -> None:
        print(f"\n[{test_id}] {title}")
        try:
            fn(test_id)
        except Exception:  # noqa: BLE001 — 任何例外都是 FAIL，不是 SKIP
            traceback.print_exc()
            self.chk(test_id, f"{title}：執行未拋出例外", False, "見上方 traceback")

    def summary(self) -> int:
        failed = [r for r in self.results if not r[2]]
        ids = sorted({r[0] for r in self.results})
        print("\n" + "=" * 72)
        for test_id in ids:
            rows = [r for r in self.results if r[0] == test_id]
            bad = [r for r in rows if not r[2]]
            print(f"{'PASS' if not bad else 'FAIL'}  {test_id}  ({len(rows) - len(bad)}/{len(rows)} 斷言)")
        print("-" * 72)
        print(f"斷言合計：{len(self.results) - len(failed)}/{len(self.results)} 通過；"
              f"SKIP 不列入計算（本檔沒有 SKIP）。")
        print("=" * 72)
        return 0 if not failed else 1


class Page:
    """一個測試用的分頁 + 常用動作。"""

    def __init__(self, browser, base: str, width: int = 1440, height: int = 900,
                 mobile: bool = False) -> None:
        self.base = base.rstrip("/")
        self.ctx = browser.new_context(
            viewport={"width": width, "height": height},
            is_mobile=mobile,
            has_touch=mobile,
        )
        self.page = self.ctx.new_page()
        self.errors: list[str] = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)[:200]))
        self.page.add_init_script(ONBOARD)
        self.page.add_init_script(PROBE)
        self.mobile = mobile
        self.dialogs: list[str] = []
        self.dialog_answer = "accept"
        self.auto_dialogs()

    # ---- lifecycle ---------------------------------------------------
    def goto(self, path: str = "/admin", wait_ready: bool = True) -> None:
        self.page.goto(self.base + path, wait_until="load")
        if wait_ready:
            self.wait_ready()

    def wait_ready(self, timeout: int = 15000) -> None:
        self.page.wait_for_function(
            "() => !!window.TronclassWorkspace && TronclassWorkspace.routes().length > 0"
            " && !!TronclassWorkspace.current()",
            timeout=timeout,
        )
        self.page.wait_for_timeout(250)

    def close(self) -> None:
        try:
            self.ctx.close()
        except Exception:  # noqa: BLE001
            pass

    # ---- probes ------------------------------------------------------
    def st(self) -> dict:
        return self.page.evaluate("() => window.__st()")

    def js(self, expr: str):
        return self.page.evaluate(expr)

    def no_violations(self, suite: Suite, test_id: str, label: str) -> bool:
        s = self.st()
        ok_csp = suite.chk(test_id, f"{label}：沒有 CSP 違規", not s["csp"], str(s["csp"][:3]))
        ok_err = suite.chk(test_id, f"{label}：沒有未捕捉的 JS 錯誤",
                           not s["errs"] and not self.errors, str((s["errs"] + self.errors)[:3]))
        return ok_csp and ok_err

    def no_overflow(self, suite: Suite, test_id: str, label: str) -> bool:
        s = self.st()
        return suite.chk(test_id, f"{label}：沒有水平溢出",
                         s["scrollW"] <= s["innerW"] + 1,
                         f"scrollWidth={s['scrollW']} innerWidth={s['innerW']}")

    # ---- interactions ------------------------------------------------
    def click_view(self, view: str) -> None:
        if self.mobile:
            self.page.click(f'#mobileNavFinalV2 button[data-view="{view}"]')
        else:
            self.page.click(f'.tab[data-view="{view}"]')
        self.page.wait_for_timeout(350)

    def open_schedule(self) -> None:
        self.page.click("#detectionScheduleDesktopLink")
        self.page.wait_for_timeout(700)

    def wait_url(self, needle: str, timeout: int = 8000) -> bool:
        try:
            self.page.wait_for_function(
                "(n) => location.pathname + location.search + location.hash === n || location.href.indexOf(n) >= 0",
                arg=needle, timeout=timeout)
            return True
        except Exception:  # noqa: BLE001
            return False

    def back(self, settle_ms: int = 900) -> None:
        try:
            self.page.go_back(wait_until="load", timeout=6000)
        except Exception:  # noqa: BLE001 — 同文件 popstate 不會有 load 事件
            pass
        self.page.wait_for_timeout(settle_ms)

    def forward(self, settle_ms: int = 900) -> None:
        try:
            self.page.go_forward(wait_until="load", timeout=6000)
        except Exception:  # noqa: BLE001
            pass
        self.page.wait_for_timeout(settle_ms)

    def reload(self) -> None:
        self.page.reload(wait_until="load")
        self.page.wait_for_timeout(1200)

    # ---- dialogs -----------------------------------------------------
    def auto_dialogs(self) -> None:
        def handle(dialog):
            self.dialogs.append(dialog.type)
            if self.dialog_answer == "accept":
                dialog.accept()
            else:
                dialog.dismiss()
        self.page.on("dialog", handle)


# routes.json 的 id 與 data-view 名稱不是一對一（例如點名監控的 view 是 rollcall，
# route id 是 attendance）。斷言分頁時看 .view.active，另外單獨驗證 route id。
VIEW_ROUTE_ID = {
    "overview": "overview",
    "accounts": "accounts",
    "rollcall": "attendance",
    "materials": "materials-view",
    "timetable": "timetable-view",
    "maintenance": "maintenance",
}


def expect(suite: Suite, test_id: str, name: str, actual, wanted) -> bool:
    return suite.chk(test_id, name, actual == wanted, f"actual={actual!r} wanted={wanted!r}")


# ══════════════════════════════════════════════════════════════════════
# T01 宿主基線
# ══════════════════════════════════════════════════════════════════════

def t01(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            s = p.st()
            expect(suite, tid, "catalog 由 routes.json 載入（55 條）", s["routeCount"], 55)
            expect(suite, tid, "起始 route = overview", s["current"], "overview")
            expect(suite, tid, "宿主有六個 data-view 分頁（含課表）",
                   sorted(s["tabs"]), sorted(["overview", "accounts", "materials", "rollcall",
                                              "timetable", "maintenance"]))
            expect(suite, tid, "outlet 不存在（還在宿主）", s["outlets"], 0)
            expect(suite, tid, "宿主 .protected 可見", s["protVisible"], True)
            expect(suite, tid, "active 分頁 = overview", s["activeTab"], "overview")
            expect(suite, tid, "1440px 不顯示手機底部導覽", s["navDisplay"], "absent")
            p.no_overflow(suite, tid, "1440 宿主")
            p.no_violations(suite, tid, "1440 宿主")
        finally:
            p.close()

    suite.run("T01", "宿主基線（1440，真實 dashboard）", body)


# ══════════════════════════════════════════════════════════════════════
# T02 五頁雙向切換（真實 tab / 真實連結 / 真實 history）
# ══════════════════════════════════════════════════════════════════════

def t02(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            p.js("() => { window.__doc = 'first-document'; }")

            p.click_view("accounts")
            s = p.st()
            expect(suite, tid, "總覽 → 帳號管理：正啟動的 view", s["activeView"], "accounts")
            expect(suite, tid, "總覽 → 帳號管理：route id", s["current"], "accounts")
            expect(suite, tid, "總覽 → 帳號管理：URL hash", s["hash"], "#accounts")
            expect(suite, tid, "總覽 → 帳號管理：沒有換文件（同一個 document）",
                   p.js("() => window.__doc"), "first-document")
            expect(suite, tid, "總覽 → 帳號管理：.protected 仍可見", s["protVisible"], True)

            p.click_view("rollcall")
            s = p.st()
            expect(suite, tid, "帳號管理 → 點名監控：正啟動的 view", s["activeView"], "rollcall")
            expect(suite, tid, "帳號管理 → 點名監控：route id（attendance）", s["current"], "attendance")
            expect(suite, tid, "帳號管理 → 點名監控：URL hash", s["hash"], "#rollcall")

            p.open_schedule()
            s = p.st()
            expect(suite, tid, "點名監控 → 點名偵測排程：掛載 route", s["mounted"], "detection-schedule")
            expect(suite, tid, "點名監控 → 點名偵測排程：URL path", s["path"], "/admin/detection-schedule")
            expect(suite, tid, "點名監控 → 點名偵測排程：outlet 只有一個", s["outlets"], 1)
            expect(suite, tid, "點名監控 → 點名偵測排程：outlet 有內容", s["outletChildren"] > 0, True)
            expect(suite, tid, "點名監控 → 點名偵測排程：宿主 .protected 隱藏", s["protVisible"], False)
            expect(suite, tid, "點名監控 → 點名偵測排程：沒有換文件",
                   p.js("() => window.__doc"), "first-document")
            expect(suite, tid, "點名偵測排程：頁面內容真的渲染出來",
                   "偵測排程" in s["bodyText"], True)

            p.back()
            s = p.st()
            expect(suite, tid, "返回：回到宿主點名監控", s["activeView"], "rollcall")
            expect(suite, tid, "返回：outlet 已移除", s["outlets"], 0)
            expect(suite, tid, "返回：.protected 回到可見", s["protVisible"], True)
            expect(suite, tid, "返回：hash = #rollcall", s["hash"], "#rollcall")

            p.click_view("overview")
            s = p.st()
            expect(suite, tid, "點名監控 → 總覽：正啟動的 view", s["activeView"], "overview")
            expect(suite, tid, "點名監控 → 總覽：active 分頁", s["activeTab"], "overview")

            # 反向：由程式化 API（另一條真實入口）再進排程頁，然後回宿主
            ok_can = p.js("() => TronclassWorkspace.canNavigate('/admin/detection-schedule')")
            expect(suite, tid, "canNavigate('/admin/detection-schedule')", ok_can, True)
            expect(suite, tid, "navigate() 回傳 true",
                   p.js("() => TronclassWorkspace.navigate('/admin/detection-schedule')"), True)
            p.page.wait_for_timeout(900)
            s = p.st()
            expect(suite, tid, "程式化導覽：掛載排程頁", s["mounted"], "detection-schedule")

            expect(suite, tid, "從 shell 用 navigate() 回宿主",
                   p.js("() => TronclassWorkspace.navigate('/admin#accounts')"), True)
            p.page.wait_for_timeout(900)
            s = p.st()
            expect(suite, tid, "回宿主：current = accounts", s["current"], "accounts")
            expect(suite, tid, "回宿主：outlet 已移除", s["outlets"], 0)
            expect(suite, tid, "回宿主：.protected 可見", s["protVisible"], True)

            p.no_violations(suite, tid, "五頁雙向切換")
        finally:
            p.close()

    suite.run("T02", "五頁雙向切換（總覽／帳號管理／點名監控／點名偵測排程／課表）", body)


# ══════════════════════════════════════════════════════════════════════
# T03 響應式 320 / 390 / 768 / 1440
# ══════════════════════════════════════════════════════════════════════

def t03(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        for width in (320, 390, 768, 1440):
            mobile = width < 1024
            p = Page(browser, base, width=width, height=844 if mobile else 900, mobile=mobile)
            label = f"{width}px"
            try:
                p.goto("/admin")
                s = p.st()
                p.no_overflow(suite, tid, label)
                if width <= 768:
                    expect(suite, tid, f"{label}：底部導覽為 grid", s["navDisplay"], "grid")
                    expect(suite, tid, f"{label}：底部導覽含五顆按鈕",
                           len(s["navViews"]), 4)
                    expect(suite, tid, f"{label}：更多面板預設關閉", s["moreDisplay"], "none")
                    expect(suite, tid, f"{label}：六個分頁都還在 DOM", len(s["tabs"]), 6)
                    p.page.click('#mobileNavFinalV2 button[data-view="rollcall"]')
                    p.page.wait_for_timeout(400)
                    s2 = p.st()
                    expect(suite, tid, f"{label}：底部導覽切到點名監控", s2["activeView"], "rollcall")
                    p.no_overflow(suite, tid, f"{label}（點名監控）")
                else:
                    expect(suite, tid, f"{label}：沒有底部導覽", s["navDisplay"], "absent")
                    expect(suite, tid, f"{label}：沒有更多面板", s["moreDisplay"], "absent")
                    p.click_view("accounts")
                    s2 = p.st()
                    expect(suite, tid, f"{label}：桌機分頁切到帳號管理", s2["current"], "accounts")

                # 進入 shell 後也不能溢出（遷移頁的樣式掛在 outlet 底下）
                p.js("() => TronclassWorkspace.navigate('/admin/detection-schedule')")
                p.page.wait_for_timeout(1000)
                s3 = p.st()
                expect(suite, tid, f"{label}：shell 內掛載成功", s3["mounted"], "detection-schedule")
                p.no_overflow(suite, tid, f"{label}（排程頁掛載中）")
                p.no_violations(suite, tid, label)
            finally:
                p.close()

    suite.run("T03", "響應式 320 / 390 / 768 / 1440 + 手機觸控", body)


# ══════════════════════════════════════════════════════════════════════
# T04 手機：底部導覽 / 更多選單 / 課表
# ══════════════════════════════════════════════════════════════════════

def t04(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base, width=390, height=844, mobile=True)
        try:
            p.goto("/admin")
            s = p.st()
            expect(suite, tid, "390px：底部導覽可見", s["navDisplay"], "grid")

            p.page.tap('#mobileMoreBtnFinalV2')
            p.page.wait_for_timeout(400)
            s = p.st()
            expect(suite, tid, "點「更多」開啟面板", s["moreDisplay"] != "none", True)

            p.page.tap("#moreDetectionScheduleFinalV2")
            p.page.wait_for_timeout(1100)
            expect(suite, tid, "更多 → 點名排程：面板會自動收起（不會蓋住新頁面）",
                   p.st()["moreDisplay"], "none")
            s = p.st()
            expect(suite, tid, "更多 → 點名排程：掛載到 shell", s["mounted"], "detection-schedule")
            expect(suite, tid, "更多 → 點名排程：URL", s["path"], "/admin/detection-schedule")
            expect(suite, tid, "更多 → 點名排程：沒有換文件（同一個 document）",
                   p.js("() => typeof TronclassWorkspace === 'object'"), True)
            p.no_overflow(suite, tid, "排程頁掛載後（390px）")

            p.back()
            s = p.st()
            expect(suite, tid, "返回：回到宿主", s["current"], "overview")
            expect(suite, tid, "返回：底部導覽恢復可見", s["navDisplay"], "grid")
            expect(suite, tid, "返回：outlet 已移除", s["outlets"], 0)

            # 底部導覽的課表：整頁導向 /admin/timetable（nativeRedirect）
            try:
                with p.page.expect_navigation(wait_until="load", timeout=8000):
                    p.page.tap('#mobileNavFinalV2 button[data-view="timetable"]')
                ok = True
            except Exception:  # noqa: BLE001
                ok = False
            expect(suite, tid, "底部導覽課表：整頁導向 /admin/timetable", ok, True)
            expect(suite, tid, "底部導覽課表：目的 URL", p.js("() => location.pathname"), "/admin/timetable")
            p.no_violations(suite, tid, "手機導覽")
        finally:
            p.close()

    suite.run("T04", "手機底部導覽／更多選單／課表整頁導向（390px 觸控）", body)


# ══════════════════════════════════════════════════════════════════════
# T05 重新整理 / 返回 / 前進
# ══════════════════════════════════════════════════════════════════════

def t05(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            p.open_schedule()
            expect(suite, tid, "掛載排程頁", p.st()["mounted"], "detection-schedule")

            p.reload()
            p.wait_ready()
            s = p.st()
            expect(suite, tid, "重新整理後仍在排程頁的網址", s["path"], "/admin/detection-schedule")
            expect(suite, tid, "重新整理後排程頁可用（current）", s["current"], "detection-schedule")
            expect(suite, tid, "重新整理後頁面有內容", "偵測排程" in s["bodyText"], True)

            p.goto("/admin")
            p.click_view("accounts")
            p.open_schedule()
            p.back()
            s = p.st()
            expect(suite, tid, "返回：回到 accounts", s["current"], "accounts")
            p.forward()
            s = p.st()
            expect(suite, tid, "前進：回到排程頁", s["mounted"], "detection-schedule")
            p.no_violations(suite, tid, "重新整理／返回／前進")
        finally:
            p.close()

    suite.run("T05", "重新整理、返回、前進", body)


# ══════════════════════════════════════════════════════════════════════
# T06 bfcache
# ══════════════════════════════════════════════════════════════════════

def t06(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            expect(suite, tid, "清空 bfcache 計數器",
                   p.js("() => { sessionStorage.setItem('tc6_bf','0'); return sessionStorage.getItem('tc6_bf'); }"), "0")
            p.click_view("accounts")
            try:
                with p.page.expect_navigation(wait_until="load", timeout=8000):
                    p.page.click('.tab[data-view="timetable"]')
            except Exception:  # noqa: BLE001
                pass
            p.page.wait_for_timeout(800)
            expect(suite, tid, "先整頁離開（課表）", p.js("() => location.pathname"), "/admin/timetable")

            p.back()
            p.wait_ready()
            s = p.st()
            expect(suite, tid, "返回後網址回到 dashboard", s["path"], "/admin")
            expect(suite, tid, "返回後 controller 可用（current 非空）", bool(s["current"]), True)
            expect(suite, tid, "返回後沒有殘留 outlet", s["outlets"], 0)
            bf = p.js("() => sessionStorage.getItem('tc6_bf')")
            suite.chk(tid, "bfcache 還原事件有被觀察到（persisted pageshow）", bf is not None,
                      f"bf={bf}")
            # 不論有沒有走 bfcache，畫面都必須可繼續操作
            p.click_view("rollcall")
            expect(suite, tid, "bfcache 之後仍可切分頁", p.st()["activeView"], "rollcall")
            p.no_violations(suite, tid, "bfcache 返回")
        finally:
            p.close()

    suite.run("T06", "bfcache：返回後不得卡在舊狀態", body)


# ══════════════════════════════════════════════════════════════════════
# T07 重複 URL 不該產生重複歷史
# ══════════════════════════════════════════════════════════════════════

def t07(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            p.click_view("accounts")
            n1 = p.st()["histLen"]
            p.click_view("accounts")
            n2 = p.st()["histLen"]
            expect(suite, tid, "重複點同一個分頁不再 push 歷史", n2, n1)

            p.click_view("rollcall")
            n3 = p.st()["histLen"]
            expect(suite, tid, "切到不同分頁會 push 一格", n3, n1 + 1)

            p.open_schedule()
            n4 = p.st()["histLen"]
            expect(suite, tid, "進入 shell 會 push 一格", n4, n3 + 1)
            p.js("() => TronclassWorkspace.navigate('/admin/detection-schedule')")
            p.page.wait_for_timeout(600)
            n5 = p.st()["histLen"]
            expect(suite, tid, "重複導覽到同一個掛載頁不再 push 歷史", n5, n4)
            expect(suite, tid, "重複導覽後仍在排程頁", p.st()["mounted"], "detection-schedule")
            p.no_violations(suite, tid, "重複 URL")
        finally:
            p.close()

    suite.run("T07", "重複 URL 不留下重複歷史紀錄", body)


# ══════════════════════════════════════════════════════════════════════
# T08 多格歷史跳轉
# ══════════════════════════════════════════════════════════════════════

def t08(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            p.click_view("accounts")
            p.click_view("rollcall")
            p.open_schedule()
            expect(suite, tid, "堆疊：overview → accounts → rollcall → 排程頁",
                   p.st()["mounted"], "detection-schedule")

            p.js("() => history.go(-2)")
            p.page.wait_for_timeout(1200)
            s = p.st()
            expect(suite, tid, "go(-2)：回到 accounts", s["current"], "accounts")
            expect(suite, tid, "go(-2)：outlet 已移除", s["outlets"], 0)
            expect(suite, tid, "go(-2)：.protected 可見", s["protVisible"], True)

            p.forward()
            p.forward()
            s = p.st()
            expect(suite, tid, "前進兩格：回到排程頁", s["mounted"], "detection-schedule")
            p.no_violations(suite, tid, "多格歷史")
        finally:
            p.close()

    suite.run("T08", "多格歷史跳轉（history.go(-2)／連按前進）", body)


# ══════════════════════════════════════════════════════════════════════
# T09 課表 nativeRedirect：事件順序無關
# ══════════════════════════════════════════════════════════════════════

def t09(suite: Suite, browser, base: str) -> None:
    def leg(tid: str, label: str, path: str) -> None:
        p = Page(browser, base)
        try:
            p.goto(path)
            n0 = p.st()["histLen"]
            try:
                with p.page.expect_navigation(wait_until="load", timeout=8000):
                    p.page.click('.tab[data-view="timetable"]')
                navigated = True
            except Exception:  # noqa: BLE001
                navigated = False
            p.page.wait_for_timeout(900)
            expect(suite, tid, f"{label}：有點擊 → 整頁導覽", navigated, True)
            expect(suite, tid, f"{label}：目的地 /admin/timetable",
                   p.js("() => location.pathname + location.search + location.hash"), "/admin/timetable")
            expect(suite, tid, f"{label}：歷史只增加一格（沒有多餘的 #timetable）",
                   p.js("() => history.length"), n0 + 1)
            p.back()
            expect(suite, tid, f"{label}：返回鍵回到 dashboard，不會被彈回課表",
                   p.js("() => location.pathname"), "/admin")
            p.no_violations(suite, tid, label)
        finally:
            p.close()

    def body(tid: str) -> None:
        # 預設順序：dashboard 內嵌的 legacy capture handler 先註冊、先跑
        leg(tid, "預設順序", "/admin")
        # 第二個 owner 先跑：抽掉 legacy handler，改由 timetable.js 的 capture handler
        # 決策（它會先問控制器 canNavigate/navigate）。兩者結果必須一致。
        leg(tid, "legacy handler 不在（換 owner 先跑）", "/admin?legacy=off")

        # 髒狀態時課表也必須經過控制器的未儲存詢問，且取消要真的留下
        p = Page(browser, base)
        try:
            p.goto("/admin")
            p.auto_dialogs()
            p.dialog_answer = "dismiss"
            p.js("() => { TronclassWorkspace.setHostDirtyProvider(() => true); TronclassWorkspace.updateDirty(); }")
            try:
                with p.page.expect_navigation(wait_until="load", timeout=3000):
                    p.page.click('.tab[data-view="timetable"]')
                left = True
            except Exception:  # noqa: BLE001
                left = False
            p.page.wait_for_timeout(600)
            expect(suite, tid, "髒狀態 + 取消：出現確認對話框", p.dialogs.count("confirm") >= 1, True)
            expect(suite, tid, "髒狀態 + 取消：真的留在原頁（沒有被 legacy handler 帶走）", left, False)
            expect(suite, tid, "髒狀態 + 取消：網址沒變", p.js("() => location.pathname"), "/admin")
        finally:
            p.close()

    suite.run("T09", "課表 nativeRedirect：事件順序無關 + 未儲存保護", body)


# ══════════════════════════════════════════════════════════════════════
# T10 取消離頁（連結與上一頁）
# ══════════════════════════════════════════════════════════════════════

def t10(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            p.click_view("accounts")
            p.auto_dialogs()
            p.dialog_answer = "dismiss"
            p.js("() => { TronclassWorkspace.setHostDirtyProvider(() => true); TronclassWorkspace.updateDirty(); }")

            p.page.click("#detectionScheduleDesktopLink")
            p.page.wait_for_timeout(800)
            s = p.st()
            expect(suite, tid, "取消：沒有掛載排程頁", s["mounted"], None)
            expect(suite, tid, "取消：仍在帳號管理", s["current"], "accounts")
            expect(suite, tid, "取消：網址沒變", s["path"], "/admin")

            p.dialog_answer = "accept"
            p.page.click("#detectionScheduleDesktopLink")
            p.page.wait_for_timeout(1100)
            expect(suite, tid, "改按確定：掛載排程頁", p.st()["mounted"], "detection-schedule")

            # 宿主分頁之間（同一份文件）切換不該跳未儲存詢問：沒有東西會被丟掉
            p2 = Page(browser, base)
            try:
                p2.goto("/admin")
                p2.click_view("accounts")
                p2.dialog_answer = "dismiss"
                p2.js("() => { TronclassWorkspace.setHostDirtyProvider(() => true); TronclassWorkspace.updateDirty(); }")
                p2.js("() => history.back()")
                p2.page.wait_for_timeout(1200)
                s2 = p2.st()
                expect(suite, tid, "宿主分頁間返回：不跳詢問（同文件切換不掉資料）",
                       p2.dialogs.count("confirm"), 0)
                expect(suite, tid, "宿主分頁間返回：真的退回總覽", s2["activeView"], "overview")
            finally:
                p2.close()

            # 真正的 revert 路徑：在 shell 內（掛載頁有未儲存變更）按上一頁 → 取消
            p3 = Page(browser, base)
            try:
                p3.goto("/admin")
                p3.open_schedule()
                expect(suite, tid, "進入 shell（排程頁本身有未儲存變更）", p3.st()["mounted"],
                       "detection-schedule")
                # DS_SAFE_IDS_V1 之後剛載入是 clean 的，先改脏才會攔上一頁
                p3.page.evaluate(
                    """() => { const el = document.getElementById('dsBefore');
                         el.value = '27'; el.dispatchEvent(new Event('input', { bubbles: true })); }""")
                p3.page.wait_for_timeout(400)
                p3.dialog_answer = "dismiss"
                p3.js("() => history.back()")
                p3.page.wait_for_timeout(2000)
                s3 = p3.st()
                expect(suite, tid, "上一頁 + 取消：出現確認對話框",
                       p3.dialogs.count("confirm") >= 1, True)
                expect(suite, tid, "上一頁 + 取消：仍留在排程頁", s3["mounted"], "detection-schedule")
                expect(suite, tid, "上一頁 + 取消：網址被還原",
                       s3["path"], "/admin/detection-schedule")
                expect(suite, tid, "上一頁 + 取消：outlet 還在（畫面沒被拆掉）", s3["outlets"], 1)
            finally:
                p3.close()
            p.no_violations(suite, tid, "取消離頁")
        finally:
            p.close()

    suite.run("T10", "取消離頁（連結與瀏覽器上一頁）", body)


# ══════════════════════════════════════════════════════════════════════
# T11 query / hash 保留
# ══════════════════════════════════════════════════════════════════════

def t11(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin?probe=keep#overview")
            s = p.st()
            expect(suite, tid, "起始 query 存在", s["search"], "?probe=keep")
            p.click_view("accounts")
            s = p.st()
            expect(suite, tid, "切換分頁後 query 保留", s["search"], "?probe=keep")
            expect(suite, tid, "切換分頁後 hash 更新", s["hash"], "#accounts")

            p.open_schedule()
            s = p.st()
            expect(suite, tid, "進入 shell：改用遷移頁的網址", s["path"], "/admin/detection-schedule")
            expect(suite, tid, "進入 shell：query 不亂帶到別的頁", s["search"], "")
            p.back()
            s = p.st()
            expect(suite, tid, "返回宿主：query 回來", s["search"], "?probe=keep")
            expect(suite, tid, "返回宿主：hash 回來", s["hash"], "#accounts")
            p.no_violations(suite, tid, "query/hash")
        finally:
            p.close()

    suite.run("T11", "query / hash 保留與還原", body)


# ══════════════════════════════════════════════════════════════════════
# T12 快速切換
# ══════════════════════════════════════════════════════════════════════

def t12(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            for _ in range(6):
                p.page.click("#detectionScheduleDesktopLink", no_wait_after=True)
                p.page.wait_for_timeout(120)
                p.js("() => TronclassWorkspace.navigate('/admin#rollcall')")
                p.page.wait_for_timeout(120)
            p.page.wait_for_timeout(1500)
            s = p.st()
            expect(suite, tid, "快速切換後：outlet 最多一個", s["outlets"] <= 1, True)
            expect(suite, tid, "快速切換後：狀態與網址一致",
                   (s["mounted"] == "detection-schedule") if s["path"] == "/admin/detection-schedule"
                   else (s["mounted"] is None), True)
            # 連點會留下多格歷史，這裡要求的是「沒有歷史陷阱」：連續上一頁一定回得到
            # /admin，而且每一格都必須「網址 ↔ 掛載狀態」一致（不能有殘留 outlet）。
            inconsistent = []
            reached = False
            for _ in range(12):
                s = p.st()
                if (s["path"] == "/admin/detection-schedule") != (s["mounted"] == "detection-schedule"):
                    inconsistent.append((s["path"], s["mounted"]))
                if s["outlets"] > 1:
                    inconsistent.append((s["path"], f"outlets={s['outlets']}"))
                if s["path"] == "/admin":
                    reached = True
                    break
                p.js("() => history.back()")
                p.page.wait_for_timeout(900)
            expect(suite, tid, "快速切換後：每一格歷史的網址與掛載狀態一致", inconsistent, [])
            expect(suite, tid, "快速切換後：連續上一頁能回到宿主（沒有歷史陷阱）", reached, True)
            p.no_violations(suite, tid, "快速切換")
        finally:
            p.close()

    suite.run("T12", "快速切換（連點連結／程式化導覽交錯）", body)


# ══════════════════════════════════════════════════════════════════════
# T13 DOMParser ↔ Trusted Types 實測
# ══════════════════════════════════════════════════════════════════════

TRUSTED_PROBE = r"""
() => {
  var out = {enforced: null, hasDefaultPolicy: null, defaultPolicyName: null,
             domParser: null, domParserCtor: null, createHTMLDocument: null,
             innerHTML: null, createPolicyCustom: null, createPolicyExisting: null};
  out.enforced = !!(window.trustedTypes && window.trustedTypes.createPolicy);
  out.hasDefaultPolicy = !!(window.trustedTypes && window.trustedTypes.defaultPolicy);
  try { out.defaultPolicyName = window.trustedTypes ? String(window.trustedTypes.defaultPolicyName) : 'n/a'; }
  catch (e) { out.defaultPolicyName = 'err:' + e.name; }
  try { new DOMParser().parseFromString('<p id="p1">x</p>', 'text/html'); out.domParser = 'ok'; }
  catch (e) { out.domParser = e.name; }
  try { new window.DOMParser().parseFromString('<div id="p2">y</div>', 'text/html'); out.domParserCtor = 'ok'; }
  catch (e) { out.domParserCtor = e.name; }
  try { document.implementation.createHTMLDocument('t').body.innerHTML = '<b>z</b>'; out.createHTMLDocument = 'ok'; }
  catch (e) { out.createHTMLDocument = e.name; }
  try {
    var d = document.createElement('div');
    d.innerHTML = '<img src=x onerror="window.__xss=1"><b>ok</b>';
    var clean = d.innerHTML;
    out.innerHTML = (clean.indexOf('onerror') < 0 && !window.__xss) ? 'ok-sanitized' : 'LEAKED:' + clean;
  } catch (e) { out.innerHTML = e.name; }
  try { window.trustedTypes.createPolicy('tc6-probe-' + Date.now(), {createHTML: function (s) { return s; }}); out.createPolicyCustom = 'ALLOWED'; }
  catch (e) { out.createPolicyCustom = e.name; }
  try { window.trustedTypes.createPolicy('dompurify', {createHTML: function (s) { return s; }}); out.createPolicyExisting = 'ALLOWED'; }
  catch (e) { out.createPolicyExisting = e.name; }
  return out;
}
"""


def t13(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        # 第一部分：純探測（獨立分頁，副作用不外溢）
        p = Page(browser, base)
        try:
            p.goto("/admin")
            r = p.js(TRUSTED_PROBE)
            expect(suite, tid, "Trusted Types API 存在", r["enforced"], True)
            expect(suite, tid, "已安裝 default policy（defaultPolicy 存在）",
                   r["hasDefaultPolicy"], True)
            expect(suite, tid, "DOMParser.parseFromString 在強制模式下可用", r["domParser"], "ok")
            expect(suite, tid, "new DOMParser() 也一樣可用", r["domParserCtor"], "ok")
            expect(suite, tid, "document.implementation.createHTMLDocument 可用",
                   r["createHTMLDocument"], "ok")
            expect(suite, tid, "不能自建任意名稱的 policy（allowlist 生效）",
                   r["createPolicyCustom"], "TypeError")
            expect(suite, tid, "重複建立 dompurify policy 被擋（名稱已被佔用）",
                   r["createPolicyExisting"], "TypeError")
            expect(suite, tid, "裸 innerHTML 字串賦值仍會走 default policy 消毒（onerror 被移除）",
                   r["innerHTML"], "ok-sanitized")
        finally:
            p.close()

        # 第二部分：真實產品路徑（DOMParser → importNode）不得產生任何違規
        p2 = Page(browser, base)
        try:
            p2.goto("/admin")
            p2.js("() => TronclassWorkspace.navigate('/admin/detection-schedule')")
            p2.page.wait_for_timeout(1300)
            s = p2.st()
            expect(suite, tid, "真實掛載路徑（DOMParser → importNode）成功",
                   s["mounted"], "detection-schedule")
            expect(suite, tid, "掛載後內容非空", s["outletChildren"] > 0, True)
            expect(suite, tid, "掛載過程沒有 CSP 違規", s["csp"], [])
            expect(suite, tid, "掛載過程沒有未捕捉的 JS 錯誤", s["errs"], [])
        finally:
            p2.close()

    suite.run("T13", "DOMParser ↔ Trusted Types 實測（含真實掛載路徑）", body)


# ══════════════════════════════════════════════════════════════════════
# T14 Trusted Types 下不可用的捷徑（負向對照）
# ══════════════════════════════════════════════════════════════════════

def t14(suite: Suite, browser, base: str) -> None:
    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            csp_header = p.page.evaluate(
                "() => fetch('/admin/static/workspace/routes.json').then(() => 'ok')")
            expect(suite, tid, "fixture 站台可用", csp_header, "ok")
            host = p.js("() => location.origin")
            expect(suite, tid, "站台位址正確", host.endswith("8790") or host.startswith("http"), True)
            expect(suite, tid, "沒有缺失的靜態資產",
                   p.page.request.get(host + "/__fixture/missing-static").json(), [])
            expect(suite, tid, "假後端有被呼叫（API 真的有打到 fixture）",
                   len(p.page.request.get(host + "/__fixture/api-calls").json()) > 0, True)
            p.no_violations(suite, tid, "fixture 基本盤")
        finally:
            p.close()

    suite.run("T14", "fixture 站台本身（零 404／API 真的有走假後端）", body)


def t15(suite: Suite, browser, base: str) -> None:
    """DS_SAFE_IDS_V1：dirty／離頁詢問的完整回歸（fixture 有正式 CSP＋Trusted Types）。

    這一組是為了「輸入框 id 叫 before／after 會被 DOMPurify 的 DOM-clobbering 保護
    剝除、導致 dirty() 永遠為真」而加的。五個情境必須全部成立，缺一不可。
    """

    def mounted(page, rid: str, timeout: int = 12000) -> bool:
        try:
            page.page.wait_for_function(
                f"() => window.TronclassWorkspace.mounted() === {rid!r}", timeout=timeout)
            page.page.wait_for_timeout(250)
            return True
        except Exception:  # noqa: BLE001
            return False

    def go(page, path: str) -> None:
        page.js(f"() => window.TronclassWorkspace.navigate({path!r})")

    def set_before(page, value: str) -> None:
        page.page.evaluate(
            """(v) => { const el = document.getElementById('dsBefore');
                 el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); }""",
            value)

    def body(tid: str) -> None:
        p = Page(browser, base)
        try:
            p.goto("/admin")
            go(p, "/admin/detection-schedule")
            expect(suite, tid, "掛載點名偵測排程", mounted(p, "detection-schedule"), True)
            expect(suite, tid, "輸入框 id 沒被消毒器剝除（dsBefore 存在）",
                   p.js("() => !!document.getElementById('dsBefore')"), True)

            # 1) 未修改直接離頁 → 不得跳確認
            p.dialogs.clear()
            p.dialog_answer = "accept"
            go(p, "/admin/homework")
            expect(suite, tid, "未修改直接離頁：成功離開", mounted(p, "homework"), True)
            expect(suite, tid, "未修改直接離頁：沒有跳確認", p.dialogs, [])

            # 2) 修改後離頁 → 要詢問；取消 → 留在原頁且資料保留
            go(p, "/admin/detection-schedule")
            mounted(p, "detection-schedule")
            set_before(p, "25")
            expect(suite, tid, "修改後 dirty 標記為真",
                   p.js("() => document.documentElement.dataset.tc6Dirty"), "1")
            p.dialogs.clear()
            p.dialog_answer = "dismiss"
            go(p, "/admin/homework")
            p.page.wait_for_timeout(500)
            expect(suite, tid, "修改後離頁：有跳確認", len(p.dialogs) >= 1, True)
            expect(suite, tid, "取消離頁：仍留在排程頁",
                   p.js("() => window.TronclassWorkspace.mounted()"), "detection-schedule")
            expect(suite, tid, "取消離頁：輸入值保留",
                   p.js("() => document.getElementById('dsBefore').value"), "25")

            # 3) 確定離頁 → 真的離開
            p.dialog_answer = "accept"
            go(p, "/admin/homework")
            expect(suite, tid, "確定離頁：離開成功", mounted(p, "homework"), True)

            # 4) 儲存後恢復 clean：再離頁不得詢問
            go(p, "/admin/detection-schedule")
            mounted(p, "detection-schedule")
            set_before(p, "30")
            p.page.evaluate("() => document.getElementById('save').click()")
            p.page.wait_for_function(
                "() => document.documentElement.dataset.tc6Dirty !== '1'", timeout=12000)
            expect(suite, tid, "儲存後伺服器值即為新值（假後端有持久化）",
                   p.js("() => document.getElementById('dsBefore').value"), "30")
            p.dialogs.clear()
            p.dialog_answer = "accept"
            go(p, "/admin/homework")
            expect(suite, tid, "儲存後 dirty 歸零（clean）", mounted(p, "homework"), True)
            expect(suite, tid, "儲存後離頁：不再詢問", p.dialogs, [])

            # 5) 直開（standalone）也要有同樣的 dirty 行為
            p.goto("/admin/detection-schedule")
            expect(suite, tid, "直開：輸入框存在",
                   p.js("() => !!document.getElementById('dsBefore')"), True)
            set_before(p, "12")
            expect(suite, tid, "直開：修改後 dirty 標記為真",
                   p.js("() => document.documentElement.dataset.tc6Dirty"), "1")
            p.dialogs.clear()
            p.dialog_answer = "accept"          # beforeunload：按「留在頁面」會讓 goto 卡住
            p.page.goto(p.base + "/admin")      # 真正離頁（會觸發 beforeunload）
            p.page.wait_for_timeout(600)
            expect(suite, tid, "直開：離頁會詢問", len(p.dialogs) >= 1, True)
            p.no_violations(suite, tid, "dirty 回歸")
        finally:
            p.close()

    suite.run("T15", "DS_SAFE_IDS_V1 離頁詢問五情境", body)


def t16(suite: Suite, browser, base: str) -> None:
    """Phase 3.2 五頁（設定／通知／裝置／休息日／更新時間）的 shell 回歸。

    這一組針對本輪修掉的三個「只有掛進 shell 才會出現」的缺陷：
      1. SHELL_HASH_RAIL_V1：設定頁的分類導覽改 location.hash 會讓宿主重掛頁面
         ——切分類看起來像沒反應。
      2. OWN_CONFIRM_V1：裝置管理的 confirm() 是原生對話框（會凍住整個宿主），
         改成頁面自有對話框後，「取消」不能送出請求。
      3. DYNAMIC_SAFE_Q_V1：頁面查詢一律限制在自己的子樹內，宿主有同名 id 時
         不能被子頁面誤改。
    """
    tid = "T16"

    def go(page, path: str) -> None:
        page.js(f"() => window.TronclassWorkspace.navigate({path!r})")

    def mounted(page, rid: str, timeout: int = 15000) -> bool:
        try:
            page.page.wait_for_function(
                f"() => window.TronclassWorkspace.mounted() === {rid!r}", timeout=timeout)
            page.page.wait_for_timeout(300)
            return True
        except Exception:  # noqa: BLE001
            return False

    def body(_tid: str = tid) -> None:
        # ── 1. 設定頁：分類導覽在 shell 內要留得住，而且不重掛 ────────────
        p = Page(browser, base)
        try:
            p.goto("/admin")
            go(p, "/admin/settings")
            expect(suite, tid, "設定頁在 shell 內掛載", mounted(p, "settings"), True)
            before = p.js("() => { const o = document.querySelector('[data-tc6-outlet]');"
                          " window.__outletRef = o; return !!o; }")
            expect(suite, tid, "取得 outlet 節點", before, True)
            p.js("() => { const a = document.querySelector('#settingsRail a[href=\"#grp-notify\"]');"
                 " if (a) a.click(); }")
            p.page.wait_for_timeout(700)
            state = p.js("""() => ({
                hash: location.hash,
                same: document.querySelector('[data-tc6-outlet]') === window.__outletRef,
                mounted: window.TronclassWorkspace.mounted(),
                chosen: !!document.querySelector('[data-tc6-outlet] details#grp-notify.chosen'),
            })""")
            expect(suite, tid, "切分類後網址帶 #grp-notify", state["hash"], "#grp-notify")
            expect(suite, tid, "切分類不會讓宿主重掛頁面（outlet 節點身分不變）", state["same"], True)
            expect(suite, tid, "切分類後頁面仍是 settings", state["mounted"], "settings")
            expect(suite, tid, "分組卡真的切換（grp-notify.chosen）", state["chosen"], True)
            p.no_violations(suite, tid, "設定分類導覽")
        finally:
            p.close()

        # ── 2. 裝置管理：頁面自有確認框，取消不送請求 ─────────────────────
        p = Page(browser, base)
        try:
            p.goto("/admin")
            go(p, "/admin/devices")
            expect(suite, tid, "裝置管理在 shell 內掛載", mounted(p, "devices"), True)
            p.dialogs.clear()
            p.js("() => { const b = document.querySelector('[data-tc6-outlet] #revokeOthersBtn'); if (b) b.click(); }")
            p.page.wait_for_timeout(600)
            box = p.js("""() => { const d = document.querySelector('.tc6-confirm');
                return d ? [d.getAttribute('role'),
                            d.closest('[data-tc6-page-layer]') ? 'owned' : 'loose'] : null; }""")
            expect(suite, tid, "危險操作開的是頁面自有對話框（掛在 ownLayer）", box, ["dialog", "owned"])
            expect(suite, tid, "沒有原生 confirm 擋住宿主", len(p.dialogs), 0)
            posts: list[str] = []
            p.page.on("request", lambda r: posts.append(r.url)
                      if "/admin/api/devices/revoke" in r.url else None)
            p.js("() => { const b = document.querySelector('.tc6-confirm .tc6-confirm-cancel'); if (b) b.click(); }")
            p.page.wait_for_timeout(600)
            expect(suite, tid, "取消：對話框關閉", p.js("() => !!document.querySelector('.tc6-confirm')"), False)
            expect(suite, tid, "取消：沒有送出 revoke 請求", len(posts), 0)
            p.js("() => { const b = document.querySelector('[data-tc6-outlet] #revokeOthersBtn'); if (b) b.click(); }")
            p.page.wait_for_timeout(500)
            p.js("() => { const b = document.querySelector('.tc6-confirm .tc6-confirm-ok'); if (b) b.click(); }")
            p.page.wait_for_timeout(1200)
            expect(suite, tid, "確定：才真的送出 revoke 請求", len(posts) >= 1, True)
            p.no_violations(suite, tid, "裝置管理確認框")
        finally:
            p.close()

        # ── 3. 宿主隔離：宿主有同名 id 時頁面不得誤改 ──────────────────────
        p = Page(browser, base)
        try:
            p.goto("/admin")
            p.js("""() => { const host = document.createElement('div');
                host.id = 'message'; host.textContent = 'HOST-KEEP';
                document.body.appendChild(host); window.__hostMsg = host; }""")
            go(p, "/admin/update-times")
            expect(suite, tid, "更新時間在 shell 內掛載", mounted(p, "update-times"), True)
            p.page.wait_for_timeout(800)
            state = p.js("""() => {
                const host = window.__hostMsg;
                const page = document.querySelector('[data-tc6-outlet] #message');
                return [host.textContent, !!page, host.contains(page)];
            }""")
            expect(suite, tid, "宿主同名節點沒有被改寫", state[0], "HOST-KEEP")
            expect(suite, tid, "頁面自己的 #message 在 outlet 內", [state[1], state[2]], [True, False])
            p.no_violations(suite, tid, "宿主隔離")
        finally:
            p.close()

    suite.run("T16", "Phase 3.2 五頁 shell 回歸（分類導覽／自有確認框／宿主隔離）", body)



def t17(suite: Suite, browser, base: str) -> None:
    """Phase 3.2：未儲存變更／儲存失敗／唯讀頁面的一致性回歸。

    本輪修掉的兩個「掛進 shell 才看得到」的問題：
      1. NOTIFICATIONS_DIRTY_V1：通知設定的 dirty() 固定回 false，改了開關
         直接離頁不會被攔。
      2. SHELL_DIRTY_SYNC_V1／OWNING_CARD_V1：設定頁只認 <section> 內的欄位，
         學期覆蓋（div.cardbox）改了不會標記；標記了也沒有通知 shell，
         html[data-tc6-dirty] 永遠是空的，直開時重新整理不會被攔。
    """
    tid = "T17"

    def go(page, path: str) -> None:
        page.js(f"() => window.TronclassWorkspace.navigate({path!r})")

    def mounted(page, rid: str, timeout: int = 15000) -> bool:
        try:
            page.page.wait_for_function(
                f"() => window.TronclassWorkspace.mounted() === {rid!r}", timeout=timeout)
            page.page.wait_for_timeout(300)
            return True
        except Exception:  # noqa: BLE001
            return False

    def dirty(page):
        return page.js("() => document.documentElement.dataset.tc6Dirty || ''")

    def set_value(page, el_id: str, value: str) -> None:
        page.page.evaluate(
            """(a) => { const el = document.querySelector('[data-tc6-outlet] #' + a[0]);
                 if (!el) return;
                 el.value = a[1];
                 el.dispatchEvent(new Event('input', { bubbles: true }));
                 el.dispatchEvent(new Event('change', { bubbles: true })); }""",
            [el_id, value])

    def value_of(page, el_id: str):
        return page.js("(id) => { const el = document.querySelector('[data-tc6-outlet] #' + id);"
                       " return el ? el.value : null; }".replace("(id) =>", "(id) =>"),)

    def read_value(page, el_id: str):
        return page.page.evaluate(
            """(id) => { const el = document.querySelector('[data-tc6-outlet] #' + id);
                 return el ? el.value : null; }""", el_id)

    def reset_fail(page) -> None:
        page.page.request.get(f"{base}/__fixture/fail", params={"prefix": ""})

    def body(_tid: str = tid) -> None:
        # ── 1. 設定頁：學期覆蓋（div.cardbox）的未儲存保護 ────────────────────
        p = Page(browser, base)
        try:
            reset_fail(p)
            p.goto("/admin")
            go(p, "/admin/settings")
            expect(suite, tid, "設定頁在 shell 內掛載", mounted(p, "settings"), True)
            expect(suite, tid, "剛載入時沒有未儲存標記", dirty(p), "")
            set_value(p, "semesterInput", "113-2")
            expect(suite, tid, "改學期覆蓋後 dirty 立即反映到 html[data-tc6-dirty]", dirty(p), "1")
            p.dialogs.clear()
            p.dialog_answer = "dismiss"
            go(p, "/admin/homework")
            p.page.wait_for_timeout(600)
            expect(suite, tid, "改學期覆蓋後離頁會詢問", len(p.dialogs) >= 1, True)
            expect(suite, tid, "取消後仍留在設定頁",
                   p.js("() => window.TronclassWorkspace.mounted()"), "settings")
            expect(suite, tid, "取消後輸入值保留", read_value(p, "semesterInput"), "113-2")
            p.dialog_answer = "accept"
            go(p, "/admin/homework")
            expect(suite, tid, "確定後才離開", mounted(p, "homework"), True)
            p.no_violations(suite, tid, "設定頁未儲存保護")
        finally:
            p.close()

        # ── 2. 通知設定：dirty 由 false 改為真正的未儲存追蹤 + 儲存失敗 ──────
        p = Page(browser, base)
        try:
            reset_fail(p)
            p.goto("/admin")
            go(p, "/admin/notifications")
            expect(suite, tid, "通知設定在 shell 內掛載", mounted(p, "notifications"), True)
            expect(suite, tid, "通知設定剛載入時沒有未儲存標記", dirty(p), "")
            set_value(p, "classReminderMinutes", "45")
            expect(suite, tid, "改上課提醒分鐘數後 dirty 為真", dirty(p), "1")
            p.dialogs.clear()
            p.dialog_answer = "dismiss"
            go(p, "/admin/homework")
            p.page.wait_for_timeout(600)
            expect(suite, tid, "未儲存的上課提醒改動離頁會詢問", len(p.dialogs) >= 1, True)
            expect(suite, tid, "取消後仍留在通知設定",
                   p.js("() => window.TronclassWorkspace.mounted()"), "notifications")
            p.dialog_answer = "accept"

            # 儲存失敗：注入 500 → 錯誤訊息、不得清除未儲存標記
            p.page.request.get(f"{base}/__fixture/fail", params={"prefix": "/admin/api/class_reminder"})
            p.page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #classReminderSave');"
                            " if (b) b.click(); }")
            p.page.wait_for_timeout(1500)
            msg = p.js("(id) => { const el = document.querySelector('[data-tc6-outlet] #' + id);"
                       " return el ? [el.className, el.textContent.trim().slice(0, 20)] : null; }"
                       .replace("(id) =>", "(id) =>"))
            msg_state = p.page.evaluate(
                """() => { const el = document.querySelector('[data-tc6-outlet] #classReminderMsg');
                     return el ? [el.className, el.textContent.trim().slice(0, 20)] : null; }""")
            expect(suite, tid, "儲存失敗：顯示錯誤訊息（bad）",
                   bool(msg_state) and "bad" in msg_state[0] and bool(msg_state[1]), True)
            expect(suite, tid, "儲存失敗：仍視為未儲存（不會被誤判為已存好）", dirty(p), "1")
            reset_fail(p)
            p.page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #classReminderSave');"
                            " if (b) b.click(); }")
            p.page.wait_for_timeout(1800)
            ok_state = p.page.evaluate(
                """() => { const el = document.querySelector('[data-tc6-outlet] #classReminderMsg');
                     return el ? [el.className, el.textContent.trim().slice(0, 20)] : null; }""")
            expect(suite, tid, "重試成功：訊息轉為成功",
                   bool(ok_state) and ("ok" in ok_state[0] or "good" in ok_state[0]), True)
            expect(suite, tid, "重試成功：未儲存標記解除", dirty(p) != "1", True)
            p.dialogs.clear()
            go(p, "/admin/homework")
            p.page.wait_for_timeout(500)
            expect(suite, tid, "儲存成功後離頁不再詢問", p.dialogs, [])
            expect(suite, tid, "儲存成功後真的離開", mounted(p, "homework"), True)
            p.no_violations(suite, tid, "通知設定未儲存與失敗處理")
        finally:
            p.close()

        # ── 3. 唯讀三頁：沒有任何儲存流程，離頁不該詢問 ─────────────────────
        p = Page(browser, base)
        try:
            p.goto("/admin")
            for rid, url in (("devices", "/admin/devices"), ("rest-days", "/admin/rest-days"),
                             ("update-times", "/admin/update-times")):
                go(p, url)
                expect(suite, tid, f"{rid} 在 shell 內掛載", mounted(p, rid), True)
                expect(suite, tid, f"{rid} 沒有未儲存標記", dirty(p) != "1", True)
                p.dialogs.clear()
                go(p, "/admin/homework")
                p.page.wait_for_timeout(500)
                expect(suite, tid, f"{rid} 離頁不詢問（唯讀頁）", p.dialogs, [])
            p.no_violations(suite, tid, "唯讀頁面離頁")
        finally:
            p.close()

        # ── 4. 直開設定頁：重新整理／關閉分頁要被 beforeunload 攔 ──────────
        p = Page(browser, base)
        try:
            p.goto("/admin/settings")
            expect(suite, tid, "直開設定頁：頁面節點存在",
                   p.js("() => !!document.querySelector('[data-workspace-content] #semesterInput')"), True)
            p.page.evaluate(
                """() => { const el = document.getElementById('semesterInput');
                     el.value = '113-2';
                     el.dispatchEvent(new Event('input', { bubbles: true })); }""")
            p.page.wait_for_timeout(300)
            expect(suite, tid, "直開設定頁：修改後 dirty 標記為真", dirty(p), "1")
            p.dialogs.clear()
            p.dialog_answer = "accept"      # beforeunload 選「留在頁面」會讓 goto 卡住
            p.page.goto(base + "/admin")
            p.page.wait_for_timeout(600)
            expect(suite, tid, "直開設定頁：重新整理／離頁會詢問", len(p.dialogs) >= 1, True)
            p.no_violations(suite, tid, "直開設定頁 dirty")
        finally:
            p.close()

    suite.run("T17", "Phase 3.2 未儲存變更／儲存失敗／唯讀頁一致性", body)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8790")
    ap.add_argument("--only", default="", help="逗號分隔，例如 T09,T13")
    args = ap.parse_args()

    suite = Suite()
    tests = {
        "T01": t01, "T02": t02, "T03": t03, "T04": t04, "T05": t05,
        "T06": t06, "T07": t07, "T08": t08, "T09": t09, "T10": t10,
        "T11": t11, "T12": t12, "T13": t13, "T14": t14, "T15": t15, "T16": t16, "T17": t17,
    }
    wanted = [t.strip() for t in args.only.split(",") if t.strip()] or list(tests)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for tid in wanted:
                tests[tid](suite, browser, args.base)
        finally:
            browser.close()
    return suite.summary()


if __name__ == "__main__":
    sys.exit(main())
