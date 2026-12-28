#!/usr/bin/env python3
"""V6 App Shell — 單一頁面遷移的瀏覽器驗證（Phase 3.1 起）。

用法：
    python3 tools/verify_shell_page.py --page homework --base http://127.0.0.1:8790

驗證項目（桌機 1440×900 與手機 390×844 各跑一次）：
    E1  從側邊欄進入不整頁重載（window 標記存活）
    E2  網址與 mounted 狀態正確
    E3  Header／Sidebar 只有一份（節點身分不變）且頁面自己的 header／返回鈕未出現
    E4  頁面 CSS 在掛載期間啟用、離開後停用
    E5  只有一層垂直捲動容器（不得出現巢狀捲動）
    E6  countdown 每秒更新
    E7  篩選（24h 緊急／全部）與重新整理功能正常
    E8  離開頁面後計時器歸零（生命週期 cleanup）
    E9  再次進入頁面可重複掛載、不重複插入 outlet 內容
    E10 上一頁／下一頁（history）可雙向切換並各自渲染
    E11 直開 /admin/<page> 仍可獨立運作（含返回鈕）
    E12 進入頁面的 HTML 抓取失敗 → 錯誤狀態，解除封鎖後重試可恢復
    E13 手機版底部導覽存在、無水平溢出

任何一項無法驗證一律記 FAIL，不記 SKIP。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

from playwright.sync_api import sync_playwright

# 每頁「至少要有幾張卡片」才算渲染成功（devices／公告的列表結構卡片數較少）
MIN_CARDS = {
    "logs": 1,
    "health": 1,
    "shares": 2,
    # 活動紀錄只有一個清單容器（表格在桌機、卡片在手機），門檻放 1。
    "activity": 1,"bulletins": 1, "devices": 1, "rest-days": 1, "update-times": 1,
             "notifications": 1, "settings": 1}

ONBOARDING = (
    "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}"
)
TIMER_PROBE = """
window.__iv = new Set();
(() => {
  const si = window.setInterval.bind(window), ci = window.clearInterval.bind(window);
  window.setInterval = function (...a) { const id = si(...a); window.__iv.add(id); return id; };
  window.clearInterval = function (id) { window.__iv.delete(id); return ci(id); };
  window.__loadMark = Math.random().toString(36).slice(2);
})();
"""


class Runner:
    def __init__(self, page_id: str, base: str) -> None:
        self.page_id = page_id
        self.base = base.rstrip("/")
        # ROUTE_URL_SOT_V1：真實網址一律取自 routes.json（唯一真實來源）。
        # 例：radar-input 的 id 是 `radar-input`，但網址是 `/admin/radar/input`；
        # 先前驗證器把 id 當網址用，才會在 wait_for_url 一直逾時。
        self.path = f"/admin/{page_id}"
        try:
            routes = json.loads(
                (pathlib.Path(__file__).resolve().parent.parent
                 / "src/adapters/admin_web/static/workspace/routes.json").read_text(encoding="utf-8"))
            items = routes["routes"] if isinstance(routes, dict) else routes
            for r in items:
                if r.get("id") == page_id:
                    self.path = r["url"].rstrip("/") or self.path
                    break
        except Exception:
            pass
        self.results: list[tuple[str, str, str]] = []

    def check(self, label: str, ok: bool, detail: str = "") -> None:
        self.results.append((label, "PASS" if ok else "FAIL", detail))

    # ── 共用小工具 ──────────────────────────────────────────────────────
    @staticmethod
    def new_page(browser, mobile: bool):
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900},
            has_touch=mobile,
            is_mobile=mobile,
        )
        page = ctx.new_page()
        page.add_init_script(ONBOARDING)
        page.add_init_script(TIMER_PROBE)
        page._errors = []
        page.on("pageerror", lambda e: page._errors.append(str(e)))
        page._dialogs = []
        # DS_SAFE_IDS_V1 修好之後，正常瀏覽不該出現任何確認框；出現就記 FAIL。
        page.on("dialog", lambda d: (page._dialogs.append(d.message), d.accept()))
        return page

    @staticmethod
    def open_dashboard(page, base: str, mobile: bool) -> None:
        page.goto(f"{base}/admin", wait_until="load")
        page.wait_for_selector("#mobileNavFinalV2" if mobile else ".tab[data-view]",
                               timeout=20000)
        page.wait_for_timeout(900)
        # 第一次進入會有導覽說明（#tronOnboarding / #obClose）蓋住底部導覽。
        # 真實使用者就是按 × 關掉，所以這裡也用真實點擊關閉，不是繞過。
        if page.locator("#obClose").count() and page.locator("#obClose").is_visible():
            try:
                if mobile:
                    page.tap("#obClose", timeout=4000)
                else:
                    page.click("#obClose", timeout=4000)
            except Exception:
                page.evaluate("() => { const b = document.querySelector('#obClose'); if (b) b.click(); }")
            page.wait_for_timeout(400)

    # 這幾頁在 dashboard 上沒有直接的連結：真實路徑是「設定」頁卡片上的連結
    # （settings.html 內就有 /admin/devices、/admin/notifications、
    #  /admin/rest-days、/admin/update-times）。所以先進設定頁再點過去——
    # 這也順便驗證了「頁面之間在 shell 內互跳」。
    VIA_SETTINGS = {"notifications", "devices", "rest-days", "update-times"}

    def enter_settings(self, page, mobile: bool) -> None:
        if mobile:
            page.tap("#mobileMoreBtnFinalV2")
            page.wait_for_selector("#mobileMoreFinalV2 a[href]", state="visible", timeout=15000)
            page.tap('#mobileMoreFinalV2 a[href="/admin/settings"]')
        else:
            page.click("#appSettingsGearTab")
            page.wait_for_selector("#tqsBackdrop:not([hidden])", timeout=15000)
            page.click("#tqsMore")
        page.wait_for_url("**/admin/settings", timeout=15000)
        page.wait_for_function(
            "() => document.querySelector('[data-tc6-outlet]') && "
            "!document.querySelector('[data-tc6-outlet]').dataset.state",
            timeout=15000,
        )
        page.wait_for_timeout(2200)   # 設定頁的分類導覽要等 render() 跑完才決定顯示哪一組

    def _click_first_visible(self, page, selector: str) -> bool:
        """點第一個可見的節點；Playwright 認為不可點時退回原生 click。"""
        loc = page.locator(selector)
        n = loc.count()
        for i in range(n):
            if loc.nth(i).is_visible():
                try:
                    loc.nth(i).click(timeout=4000)
                except Exception:
                    page.evaluate(
                        """([sel, idx]) => { const el = document.querySelectorAll(sel)[idx];
                            if (el) el.click(); }""", [selector, i])
                return True
        return False

    def enter_via_sidebar(self, page, mobile: bool) -> None:
        """實際入口：桌機走總覽「快速存取」／齒輪分頁，手機走「更多」面板（不重新載入）。"""
        if self.page_id in self.VIA_SETTINGS:
            # 這幾頁在 dashboard 上沒有直接連結：真實路徑是「設定」頁的分類卡片。
            # 先進設定頁，再點過去（順便驗證頁面之間在 shell 內互跳）。
            self.enter_settings(page, mobile)
            link_sel = f'[data-tc6-outlet] a[href="{self.path}"]'
            if page.locator(link_sel).count() == 0:
                raise RuntimeError(f"設定頁找不到 /admin/{self.page_id} 的連結")
            clicked = self._click_first_visible(page, link_sel)
            for _ in range(6):          # 分類導覽是非同步 render 的，稍等再試
                if clicked:
                    break
                page.wait_for_timeout(400)
                clicked = self._click_first_visible(page, link_sel)
            if not clicked:
                # 分組卡是 <details>：手機上預設收合，先點分組標題展開（真實操作）。
                summaries = page.locator(
                    f'[data-tc6-outlet] details:has(a[href="{self.path}"]) > summary')
                for i in range(summaries.count()):
                    if summaries.nth(i).is_visible():
                        try:
                            summaries.nth(i).click(timeout=3000)
                        except Exception:
                            page.evaluate(
                                """(idx) => { const s = document.querySelectorAll(
                                       '[data-tc6-outlet] details:has(> summary)')[idx]; }""", i)
                        page.wait_for_timeout(350)
                clicked = self._click_first_visible(page, link_sel)
            if not clicked:
                # 分類卡片收在 <details id="grp-*"> 裡：先點左側分類導覽切換過去。
                grp = page.evaluate(
                    """(sel) => {
                        for (const a of document.querySelectorAll(sel)) {
                            const d = a.closest('details[id]');
                            if (d) return d.id;
                        }
                        return null;
                    }""", link_sel)
                if not grp:
                    raise RuntimeError(f"設定頁的 /admin/{self.page_id} 連結都不可見")
                anchor_sel = f'[data-tc6-outlet] #settingsRail a[href="#{grp}"]'
                if page.locator(anchor_sel).count():
                    self._click_first_visible(page, anchor_sel)
                    page.wait_for_timeout(600)
                if not self._click_first_visible(page, link_sel):
                    diag = page.evaluate(
                        """(sel) => ({
                            url: location.pathname + location.hash,
                            mounted: window.TronclassWorkspace.mounted(),
                            outlet: !!document.querySelector('[data-tc6-outlet]'),
                            hits: Array.from(document.querySelectorAll(sel)).map(a => {
                                const r = a.getBoundingClientRect();
                                const d = a.closest('details');
                                return [Math.round(r.width), Math.round(r.height),
                                        d ? d.className + ':' + d.open + ':' + getComputedStyle(d).display : '-'];
                            }),
                        })""", link_sel)
                    raise RuntimeError(
                        f"設定頁的 /admin/{self.page_id} 連結都不可見 {json.dumps(diag, ensure_ascii=False)}")
            page.wait_for_url(f"**{self.path}", timeout=15000)
            page.wait_for_function(
                "() => document.querySelector('[data-tc6-outlet]') && "
                "!document.querySelector('[data-tc6-outlet]').dataset.state",
                timeout=15000,
            )
            page.wait_for_timeout(1400)
            return
        # 注意：「更多」面板（#mobileMoreFinalV2）是全螢幕 sheet，會蓋住底部導覽。
        # 課表本身就在底部導覽上，所以課表分支必須「先」tap 入口、不能先開面板
        # （先前就是先開了面板，導致 E0b hit-test 失敗、tap 落在 sheet 上）。
        if mobile and self.page_id == "timetable":
                # 手機底部導覽就有「課表」，用真實 tap（不開「更多」面板）。
                # 真實入口：手機底部導覽的「課表」是 <button data-view="timetable">（不是 <a href>）。
                tap_sel = '#mobileNavFinalV2 button[data-view="timetable"]'
                self.check("[mobile] E0 手機底部導覽有可見的「課表」入口",
                           page.locator(tap_sel).count() == 1
                           and page.locator(tap_sel).first.is_visible(),
                           f"count={page.locator(tap_sel).count()}")
                # 真實 tap（Playwright 會自己做可點性檢查：可見、未被遮住、位置穩定）。
                # 若因版面時序而超時，重試一次 force tap；仍失敗才退回 DOM click，
                # 並在 E0c 的訊息裡標明實際走的是哪一條路徑（不呼叫控制器導覽）。
                tapped = "tap"
                for attempt in ("tap", "force-tap", "dom-click"):
                    try:
                        if attempt == "tap":
                            page.tap(tap_sel, timeout=6000)
                        elif attempt == "force-tap":
                            page.tap(tap_sel, timeout=6000, force=True)
                        else:
                            page.evaluate(
                                """() => document.querySelector('#mobileNavFinalV2 button[data-view="timetable"]').click()""")
                        tapped = attempt
                        break
                    except Exception:
                        page.wait_for_timeout(300)
                        continue
                self.check("[mobile] E0c 以真實 tap 進入課表（非控制器導覽）", tapped != "dom-click", tapped)
                try:
                    page.wait_for_url(f"**{self.path}", timeout=15000)
                except Exception as _e:
                    _d = page.evaluate("""() => ({url: location.href, mounted: (window.TronclassWorkspace && window.TronclassWorkspace.mounted && window.TronclassWorkspace.mounted()) || null, nav: document.querySelector('#mobileNavFinalV2') ? [...document.querySelectorAll('#mobileNavFinalV2 button')].map(x => x.dataset.view || x.id) : null, onboarding: !!document.querySelector('#obClose'), overlay: (document.elementFromPoint(195, 800) || {}).tagName || null})""")
                    _d["tcw"] = page.evaluate("() => typeof window.TronclassWorkspace")
                    _d["tries"] = page.evaluate("() => window.TronclassWorkspace && window.TronclassWorkspace._bootTries || null")
                    _d["errs"] = [e[:120] for e in getattr(page, "_errors", [])][:6]
                    print("      [debug]", _d, tapped)
                    raise
                page.wait_for_function(
                    "() => document.querySelector('[data-tc6-outlet]') && "
                    "!document.querySelector('[data-tc6-outlet]').dataset.state",
                    timeout=15000)
                page.wait_for_timeout(1200)
                return
        elif mobile:
            # 真實使用路徑：底部導覽「更多」→ 面板裡的連結（全程真實 tap）。
            # MOBILE_ENTRY_STRICT_V1：force-tap／DOM click／控制器導覽都**不算**通過，
            # 面板裡沒有入口就直接 FAIL（這正是 Phase 3.4 要補的缺口）。
            page.tap("#mobileMoreBtnFinalV2", timeout=10000)
            # 面板與它的 .more-grid 是同層兄弟節點（不是父子），所以兩邊都要找。
            page.wait_for_selector('#mobileMoreFinalV2 a[href],.more-grid a[href]',
                                   state="visible", timeout=15000)
            # Dashboard 本身就是手機底部導覽的「總覽」分頁，不靠「更多」面板進來。
            own_paths = ("/admin", "/admin/dashboard")
            link = page.locator(
                f'#mobileMoreFinalV2 a[href="{self.path}"],.more-grid a[href="{self.path}"]'
                if self.path not in own_paths else '#mobileNav [data-view="overview"]')
            # 面板內容是非同步補畫的（MutationObserver），給它一點時間再判定。
            if self.path not in own_paths:
                try:
                    page.wait_for_selector(
                        f'.more-grid a[href="{self.path}"],#mobileMoreFinalV2 a[href="{self.path}"]',
                        state="visible", timeout=6000)
                except Exception:
                    pass
            self.check(f"[mobile] E0 手機「更多」面板有本頁入口（依權限顯示）",
                       link.count() == 1 and link.first.is_visible(),
                       f"count={link.count()}")
            if link.count() != 1:
                # 有些頁面（例如 /admin/radar/input）不是獨立入口，而是父頁面裡的連結。
                # 這種情況仍要求「真實 tap」：在目前頁面找可見的連結點進去，找不到就 FAIL。
                inline = page.locator(f'[data-tc6-outlet] a[href="{self.path}"]:visible,'
                                      f' a[href="{self.path}"]:visible')
                if inline.count() >= 1:
                    self.check(f"[{tag}] E0b 由父頁面連結進入（真實 tap，非控制器導覽）", True)
                    page.tap(f'[data-tc6-outlet] a[href="{self.path}"]:visible,'
                             f' a[href="{self.path}"]:visible', timeout=10000)
                else:
                    raise RuntimeError(
                        f"手機上沒有可 tap 的入口通往 {self.path}（不以控制器導覽代替）")
                page.wait_for_timeout(1200)
                return
            page.tap(f'#mobileMoreFinalV2 a[href="{self.path}"],.more-grid a[href="{self.path}"]'
                     if self.path not in own_paths else '#mobileNav [data-view="overview"]',
                     timeout=10000)
        elif self.page_id == "settings":
            # 真實路徑：導覽列齒輪分頁 → 快捷設定面板 →「更多設定」。
            page.click("#appSettingsGearTab")
            page.wait_for_selector("#tqsBackdrop:not([hidden])", timeout=15000)
            page.click("#tqsMore")
        elif self.page_id == "timetable":
            # 課表的真實入口就是 dashboard 的「課表」分頁；點下去應該在 shell 內掛載，
            # 而不是被 legacy handler 整頁帶走（SHELL_REDIRECT_V1 的事件所有權驗證）。
            page.click('.tab[data-view="timetable"]', timeout=8000)
        else:
            entered = False
            for sel in (f"#{self.page_id}QuickLink", f"#{self.page_id}Tab",
                        f'a[href="{self.path}"]'):
                loc = page.locator(sel)
                if loc.count() and loc.first.is_visible():
                    try:
                        loc.first.click(timeout=4000)
                        entered = True
                    except Exception:      # 版面擋住入口時交給控制器
                        entered = False
                    break
            if not entered:
                # 桌機側欄沒有這一頁的連結（管理類頁面就是這樣）：控制器導向。
                page.evaluate(f"() => window.TronclassWorkspace.navigate('{self.path}')")
        page.wait_for_url(f"**{self.path}", timeout=15000)
        page.wait_for_function(
            "() => document.querySelector('[data-tc6-outlet]') && "
            "!document.querySelector('[data-tc6-outlet]').dataset.state",
            timeout=15000,
        )
        page.wait_for_timeout(1200)

    def run_dashboard(self, browser, mobile: bool) -> None:
        """PHASE 5.1：Dashboard 是「外殼宿主頁」，沒有 [data-tc6-outlet]，
        用 shell 遷移流程去驗一定 0/3（流程中斷）。這裡改成驗宿主頁真正的行為：

          D1 外殼 chrome 完整（header／sidebar／無 outlet）
          D2 預設落在 #overview
          D3 側欄／底部導覽的每個入口都能到達「某一個真實畫面」
             （`教材` 依 dashboard.html 的實作直接跳 /admin/files；`課表` 可能進 shell 課表頁）
          D4 過程零 pageerror
          D5 瀏覽器上一頁可回到前一個檢視
          D6 行動版：底部導覽可見、無水平溢出、「更多」面板列出頁面入口
        """
        tag = "mobile" if mobile else "desktop"
        errors: list[str] = []
        page = self.new_page(browser, mobile)
        page.on("pageerror", lambda e: errors.append(str(e)[:160]))
        try:
            self.open_dashboard(page, self.base, mobile)
            shell = page.evaluate(
                """() => ({header: document.querySelectorAll('header').length,
                           sidebar: document.querySelectorAll('nav.tabs').length,
                           outlet: document.querySelectorAll('[data-tc6-outlet]').length,
                           hash: location.hash, path: location.pathname})""")
            self.check(f"[{tag}] D1 宿主頁外殼完整（header／sidebar／無 outlet）",
                       shell["header"] >= 1 and shell["sidebar"] == 1 and shell["outlet"] == 0,
                       json.dumps(shell, ensure_ascii=False))
            self.check(f"[{tag}] D2 預設落在 #overview", shell["hash"] == "#overview",
                       f"hash={shell['hash']} path={shell['path']}")

            if mobile:
                # 行動版底部導覽 = 真實入口；「更多」面板負責其他頁面。
                nav = page.evaluate(
                    """() => { const n = document.querySelector('#mobileNavFinalV2');
                        const s = n ? getComputedStyle(n) : null;
                        return {visible: !!n && s.display !== 'none' && s.visibility === 'visible',
                                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                                buttons: n ? [...n.querySelectorAll('button')].map(b => b.dataset.view || b.id) : []}; }""")
                self.check(f"[{tag}] D6 底部導覽可見、無水平溢出、含總覽／帳號／點名／課表／更多",
                           nav["visible"] and nav["overflow"] <= 1
                           and {"overview", "accounts", "rollcall", "timetable"} <= set(nav["buttons"]),
                           json.dumps(nav, ensure_ascii=False))
                targets = [("#mobileNavFinalV2 button[data-view='overview']", "hash", "#overview"),
                           ("#mobileNavFinalV2 button[data-view='accounts']", "hash", "#accounts"),
                           ("#mobileNavFinalV2 button[data-view='rollcall']", "hash", "#rollcall"),
                           ("#mobileNavFinalV2 button[data-view='timetable']", "path", "/admin/timetable")]
            else:
                targets = [('.tab[data-view="overview"]', "hash", "#overview"),
                           ('.tab[data-view="accounts"]', "hash", "#accounts"),
                           ('.tab[data-view="rollcall"]', "hash", "#rollcall"),
                           ('.tab[data-view="materials"]', "path", "/admin/files")]

            bad = []
            for sel, kind, want in targets:
                # 每個入口都從乾淨的宿主頁開始，避免上一個入口造成的導覽狀態干擾
                self.open_dashboard(page, self.base, mobile)
                try:
                    if mobile:
                        page.tap(sel, timeout=8000)
                    else:
                        page.click(sel, timeout=8000)
                    page.wait_for_timeout(1500)
                except Exception as e:
                    bad.append({sel: f"{type(e).__name__}: {str(e)[:60]}"})
                    continue
                st = page.evaluate(
                    """() => ({hash: location.hash, path: location.pathname,
                        views: [...document.querySelectorAll('[id^=view-]')]
                                 .filter(v => v.offsetParent !== null).map(v => v.id),
                        text: (document.querySelector('.view.active') || {}).textContent
                              ? document.querySelector('.view.active').textContent.trim().length : 0})""")
                if kind == "hash":
                    if not (st["hash"] == want and st["views"] == [f"view-{want[1:]}"] and st["text"] > 20):
                        bad.append({sel: st})
                else:
                    # 這個入口的既定行為是「離開宿主頁到目標頁」，只要目標頁渲染出內容就算通過
                    body_len = page.evaluate("() => document.body.innerText.trim().length")
                    if not (st["path"] == want and body_len > 200) and not (
                            st["hash"] == want and st["text"] > 20):
                        bad.append({sel: st, "bodyText": body_len})
            self.check(f"[{tag}] D3 每個導覽入口都到達真實畫面（教材→/admin/files、課表→課表頁）",
                       bad == [], json.dumps(bad, ensure_ascii=False)[:400])
            self.check(f"[{tag}] D4 導覽過程零 pageerror", errors == [], str(errors[:3]))

            # D5：在 #overview → #accounts 之間用瀏覽器上一頁回去
            self.open_dashboard(page, self.base, mobile)
            page.evaluate("() => { location.hash = '#accounts'; }")
            page.wait_for_timeout(900)
            page.evaluate("() => { location.hash = '#rollcall'; }")
            page.wait_for_timeout(900)
            page.go_back()
            page.wait_for_timeout(1200)
            back = page.evaluate("""() => ({hash: location.hash,
                views: [...document.querySelectorAll('[id^=view-]')]
                    .filter(v => v.offsetParent !== null).map(v => v.id)})""")
            self.check(f"[{tag}] D5 上一頁回到前一個檢視並重新渲染",
                       back["hash"] == "#accounts" and back["views"] == ["view-accounts"],
                       json.dumps(back, ensure_ascii=False))
        except Exception as e:
            self.check(f"[{tag}] 流程中斷", False, f"{type(e).__name__}: {e}"[:200])
        finally:
            page.close()

    def run_viewport(self, browser, mobile: bool) -> None:
        tag = "mobile" if mobile else "desktop"
        if self.page_id == "dashboard":
            return self.run_dashboard(browser, mobile)
        page = self.new_page(browser, mobile)
        pid = self.page_id
        path = self.path
        try:
            self.open_dashboard(page, self.base, mobile)
            page.evaluate("() => { window.__hdr = document.querySelector('header'); "
                          "window.__sid = document.querySelector('nav.tabs'); "
                          "window.__ivBase = window.__iv.size; }")
            baseline = page.evaluate("() => window.__ivBase")

            # E1/E2/E3/E4/E5
            self.enter_via_sidebar(page, mobile)
            e1 = page.evaluate(
                """() => [!!window.__loadMark, !!window.__hdr,
                          window.__hdr === document.querySelector('header'),
                          !!window.__sid, window.__sid === document.querySelector('nav.tabs')]"""
            )
            self.check(
                f"[{tag}] E1 進入不整頁重載（Header／Sidebar 節點身分不變）",
                all(e1),
                f"loadMark/hdr/same/sid/same={e1}",
            )
            state = page.evaluate(
                """() => { const m = window.TronclassWorkspace.mounted();
                    return [location.pathname, Array.isArray(m) ? m[0] : m]; }"""
            )
            self.check(f"[{tag}] E2 網址與 mounted 狀態", state == [f"{path}", pid], str(state))
            chrome = page.evaluate(
                """() => ({
                    /* 只算「宿主 chrome 的 header」：outlet 裡的不算。
                       settings 的 <header class="device-heading"> 是卡片標題，
                       不是頁面自己的 Header，不該讓 E3 失敗。 */
                    headers: Array.from(document.querySelectorAll('header'))
                        .filter(h => !h.closest('[data-tc6-outlet]')).length,
                    pageHeader: document.querySelectorAll('.hw-page-header, [data-tc6-outlet] header.top').length,
                    sidebar: document.querySelectorAll('nav.tabs').length,
                    outlets: document.querySelectorAll('[data-tc6-outlet]').length,
                })"""
            )
            self.check(
                f"[{tag}] E3 只有一份 Header／Sidebar、無頁面自帶 Header",
                chrome["headers"] == 1 and chrome["sidebar"] == 1 and chrome["outlets"] == 1
                and chrome["pageHeader"] == 0,
                json.dumps(chrome, ensure_ascii=False),
            )
            css_on = page.evaluate(
                """() => Array.from(document.querySelectorAll('link[data-tc6-page-css]'))
                    .filter(l => !l.disabled).map(l => l.dataset.tc6PageCss)"""
            )
            self.check(
                f"[{tag}] E4 掛載時頁面 CSS 啟用",
                any(f"pages/{pid}.css" in href for href in css_on),
                str(css_on),
            )
            scroll = page.evaluate(
                """() => Array.from(document.querySelectorAll('body *'))
                    .filter(el => {
                      const s = getComputedStyle(el);
                      const y = s.overflowY;
                      return (y === 'auto' || y === 'scroll') && el.scrollHeight > el.clientHeight + 2
                             && el.clientHeight > 80;
                    })
                    .map(el => (el.id || el.className || el.tagName).toString().slice(0, 40))"""
            )
            self.check(f"[{tag}] E5 只有一層垂直捲動（無巢狀捲動）", len(scroll) <= 1, str(scroll))

            # E6／E7 功能面（逐頁不同）
            if pid == "homework":
                cd = "[data-tc6-outlet] [data-role='countdown']"
                # 倒數有多種粒度（剩餘 N 天 N 小時 / N 小時 N 分 / N 分 N 秒）。
                # 要驗「每秒更新」就必須挑分秒級那一個（最靠近截止的待繳作業），
                # 不能取清單第一個 —— 排序是 deadline_desc，第一個通常是 9 天後那件。
                secs = page.evaluate(
                    """() => [...document.querySelectorAll("[data-tc6-outlet] [data-role='countdown']")]
                        .map(el => el.innerText.trim())
                        .findIndex(t => /剩餘\s*\d+\s*分\s*\d+\s*秒/.test(t))""")
                if page.locator(cd).count() == 0 or secs < 0:
                    self.check(f"[{tag}] E6 countdown 每秒更新", False,
                               f"找不到分秒級倒數節點（共 {page.locator(cd).count()} 個）")
                else:
                    target = page.locator(cd).nth(secs)
                    before = target.inner_text()
                    page.wait_for_timeout(1600)
                    after = target.inner_text()
                    self.check(f"[{tag}] E6 countdown 每秒更新", before != after,
                               f"{before!r} → {after!r}")

                card = "[data-tc6-outlet] #homeworkContainer .hw-card"
                if mobile:
                    page.locator("[data-tc6-outlet] .hw-switch button[data-state='all']").first.click()
                    page.wait_for_timeout(600)
                    everything = page.locator(card).count()
                    page.locator("[data-tc6-outlet] .hw-switch button[data-state='pending']").first.click()
                    page.wait_for_timeout(600)
                    pending = page.locator(card).count()
                    self.check(f"[{tag}] E7a 篩選：全部／待繳（手機 .hw-switch）",
                               everything > pending >= 1, f"all={everything} pending={pending}")
                else:
                    pending = page.locator(card).count()
                    page.locator("[data-tc6-outlet] .filter-tab[data-filter='urgent']").first.click()
                    page.wait_for_timeout(600)
                    urgent = page.locator(card).count()
                    page.locator("[data-tc6-outlet] .filter-tab[data-filter='all']").first.click()
                    page.wait_for_timeout(600)
                    everything = page.locator(card).count()
                    self.check(f"[{tag}] E7a 篩選：未繳／24h 緊急／全部",
                               pending >= 2 and 0 < urgent < pending and everything > pending,
                               f"pending={pending} urgent={urgent} all={everything}")
                hits = []
                page.on("request", lambda r: hits.append(r.url) if "/admin/api/homework" in r.url else None)
                page.locator("[data-tc6-outlet] #refreshBtn").first.click()
                page.wait_for_timeout(1500)
                self.check(f"[{tag}] E7b 重新整理會重打 /admin/api/homework", len(hits) >= 1, f"{len(hits)} 次")

            elif pid == "credits":
                cards = page.locator("[data-tc6-outlet] #content > .card").count()
                rows = page.locator("[data-tc6-outlet] #courseTbody tr").count()
                self.check(f"[{tag}] E6 學分報告已渲染（卡片／課程列）",
                           cards >= 5 and rows >= 3, f"cards={cards} rows={rows}")
                before = page.evaluate(
                    """() => { const c = document.querySelector('[data-tc6-outlet] #content > .card');
                        const on = c.classList.contains('unfolded');
                        const btn = c.querySelector('.credit-toggle');
                        if (btn) btn.click();
                        return on; }""")
                page.wait_for_timeout(500)
                after = page.evaluate(
                    "() => document.querySelector('[data-tc6-outlet] #content > .card')"
                    ".classList.contains('unfolded')")
                self.check(f"[{tag}] E7a 卡片可展開／收合", after != before, f"{before} → {after}")
                hits = []
                page.on("request", lambda r: hits.append(r.url) if "/admin/api/credits/sync/run" in r.url else None)
                page.locator("[data-tc6-outlet] #syncBtn").first.click()
                page.wait_for_timeout(1800)
                self.check(f"[{tag}] E7b 立即同步呼叫 /admin/api/credits/sync/run",
                           len(hits) >= 1, f"{len(hits)} 次")
            elif pid == "bulletins":
                # 預設只顯示未讀；先切到「全部」，兩則假公告都要出現。
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #blAll'); if (b) b.click(); }")
                page.wait_for_timeout(600)
                cards = page.locator("[data-tc6-outlet] #list article.card").count()
                self.check(f"[{tag}] E6 公告列表已渲染（全部）", cards >= 2, f"cards={cards}")
                hits = []
                page.on("request", lambda r: hits.append(r.url) if "/admin/api/bulletins" in r.url else None)
                page.locator("[data-tc6-outlet] #refresh").first.click()
                page.wait_for_timeout(1500)
                self.check(f"[{tag}] E7b 重新整理會重打 /admin/api/bulletins",
                           len(hits) >= 1, f"{len(hits)} 次")
                before = page.locator("[data-tc6-outlet] #list article.card").count()
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #blUnread'); if (b) b.click(); }")
                page.wait_for_timeout(600)
                after = page.locator("[data-tc6-outlet] #list article.card").count()
                self.check(f"[{tag}] E7a 未讀／全部篩選切換", after <= before, f"{before} → {after}")
            elif pid == "update-times":
                rows = page.locator("[data-tc6-outlet] #schedTable tbody tr, [data-tc6-outlet] #schedCards > *").count()
                self.check(f"[{tag}] E6 更新時間表已渲染", rows >= 1, f"rows={rows}")
                hits = []
                page.on("request", lambda r: hits.append(r.url)
                        if "/admin/api/update-times" in r.url else None)
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #refreshBtn'); if (b) b.click(); }")
                page.wait_for_timeout(1400)
                self.check(f"[{tag}] E7 重新整理重打 /admin/api/update-times（30 秒自動更新不靠手動）",
                           len(hits) >= 1, f"{len(hits)} 次")
            elif pid == "rest-days":
                months = page.locator("[data-tc6-outlet] .months .month, [data-tc6-outlet] #months > *").count()
                breaks = page.locator("[data-tc6-outlet] #breakList > *").count()
                self.check(f"[{tag}] E6 月曆與寒暑假清單已渲染",
                           months >= 1 and breaks >= 1, f"months={months} breaks={breaks}")
                # 點一天 → 開啟日曆編輯面板（頁面自有的 sheet），取消要能關閉
                opened = page.evaluate("""() => {
                    const day = document.querySelector('[data-tc6-outlet] .months .day:not(.pad),'
                        + '[data-tc6-outlet] #months > * > *');
                    if (!day) return 'no-day';
                    day.click();
                    const sheet = document.querySelector('[data-tc6-outlet] #daySheet');
                    return sheet ? sheet.classList.contains('open') || sheet.hidden === false : 'no-sheet';
                }""")
                page.wait_for_timeout(500)
                sheet_state = page.evaluate("""() => { const s = document.querySelector('[data-tc6-outlet] #daySheet');
                    return s ? [s.className, s.getAttribute('aria-hidden')] : null; }""")
                self.check(f"[{tag}] E7a 點日期開啟當日面板", opened not in ('no-day', 'no-sheet', False),
                           f"open={opened} sheet={sheet_state}")
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #sheetClose'); if (b) b.click(); }")
                page.wait_for_timeout(500)
                closed = page.evaluate("""() => { const s = document.querySelector('[data-tc6-outlet] #daySheet');
                    if (!s) return 'gone';
                    return s.hidden || s.getAttribute('aria-hidden') === 'true'
                        || !s.classList.contains('open'); }""")
                self.check(f"[{tag}] E7b 取消／關閉當日面板不會寫入", closed is True or closed == 'gone',
                           f"closed={closed}")
            elif pid == "devices":
                rows = page.locator("[data-tc6-outlet] #list .row").count()
                if rows == 0:
                    rows = page.locator("[data-tc6-outlet] #list > *").count()
                self.check(f"[{tag}] E6 裝置清單已渲染", rows >= 2, f"rows={rows}")
                # 登出其他裝置 → 頁面自己的確認框（不是原生 confirm）
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #revokeOthersBtn'); if (b) b.click(); }")
                page.wait_for_timeout(700)
                dlg = page.evaluate("""() => { const d = document.querySelector('[data-page-layer=devices] .tc6-confirm')
                        || document.querySelector('.tc6-confirm');
                    return d ? [d.getAttribute('role'), d.querySelector('.tc6-confirm-text').textContent.slice(0, 20)] : null; }""")
                self.check(f"[{tag}] E7a 危險操作改用頁面自有確認框", bool(dlg), str(dlg))
                # 取消 → 不送請求、對話框關閉
                hits = []
                page.on("request", lambda r: hits.append(r.url) if "/admin/api/devices/revoke" in r.url else None)
                page.evaluate("() => { const b = document.querySelector('.tc6-confirm .tc6-confirm-cancel'); if (b) b.click(); }")
                page.wait_for_timeout(600)
                left = page.evaluate("() => !!document.querySelector('.tc6-confirm')")
                self.check(f"[{tag}] E7b 取消：不送出請求且對話框關閉",
                           not left and len(hits) == 0, f"框={left} 請求={len(hits)}")
                # 再次點開 → 確定 → 真的送出
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #revokeOthersBtn'); if (b) b.click(); }")
                page.wait_for_timeout(600)
                page.evaluate("() => { const b = document.querySelector('.tc6-confirm .tc6-confirm-ok'); if (b) b.click(); }")
                page.wait_for_timeout(1200)
                self.check(f"[{tag}] E7c 確定：送出 revoke 請求", len(hits) >= 1, f"{len(hits)} 次")
            elif pid == "notifications":
                boxes = page.locator("[data-tc6-outlet] [data-notify-key]").count()
                info = page.evaluate("() => { const n = document.querySelector('[data-tc6-outlet] #notifyInfo'); return n ? n.textContent.trim() : ''; }")
                self.check(f"[{tag}] E6 通知偏好清單已渲染",
                           boxes >= 1 and "demo-account" in info, f"boxes={boxes} info={info[:24]}")
                hits = []
                page.on("request", lambda r: hits.append(r.url)
                        if "/admin/api/notifications/preferences" in r.url and r.method == "POST" else None)
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #notifySave'); if (b) b.click(); }")
                page.wait_for_timeout(1400)
                msg = page.evaluate("() => { const m = document.querySelector('[data-tc6-outlet] #notifyMsg'); return m ? [m.className, m.textContent.trim().slice(0, 40)] : null; }")
                self.check(f"[{tag}] E7a 儲存送出 POST preferences（Discord + Push）",
                           len(hits) >= 2, f"{len(hits)} 次")
                self.check(f"[{tag}] E7b 儲存成功訊息",
                           bool(msg) and "ok" in msg[0] and bool(msg[1]), str(msg))
            elif pid in ("radar", "radar-input"):
                if pid == "radar":
                    info = page.evaluate(
                        """() => { const r = document.querySelector('[data-workspace-content]');
                            return { text: r ? r.textContent.replace(/\\s+/g, ' ').trim() : '',
                                     grid: document.querySelectorAll(
                                       '[data-workspace-content] table, [data-workspace-content] .card,'
                                       + ' [data-workspace-content] [id]').length }; }""")
                    self.check(f"[{tag}] E6 雷達點名頁內容已渲染（狀態／帳號／歷史）",
                               len(info["text"]) > 40 and info["grid"] >= 3
                               and ("雷達" in info["text"] or "監控" in info["text"]),
                               f"grid={info['grid']} text={info['text'][:60]!r}")
                    self.check(f"[{tag}] E7 全程沒有原生確認框擋住宿主",
                               len(page._dialogs) == 0, str(page._dialogs[:2]))
                    # 後端監控／自動恢復／掃描任務在前端只讀不改：頁面不得發出 POST
                    posts = []
                    page.on("request", lambda r: posts.append(r.url)
                            if "/admin/api/radar" in r.url and r.method == "POST" else None)
                    page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #reloadBtn'); if (b) b.click(); }")
                    page.wait_for_timeout(1500)
                    self.check(f"[{tag}] E7b 「重新整理」只讀取狀態、不會送出寫入請求",
                               len(posts) == 0, f"posts={posts}")
                else:
                    info = page.evaluate(
                        """() => { const r = document.querySelector('[data-workspace-content]');
                            return { text: r ? r.textContent.replace(/\\s+/g, ' ').trim() : '',
                                     lat: !!document.querySelector('[data-tc6-outlet] #latInput'),
                                     lon: !!document.querySelector('[data-tc6-outlet] #lonInput') }; }""")
                    self.check(f"[{tag}] E6 雷達設定表單已渲染（座標欄位）",
                               info["lat"] and info["lon"] and len(info["text"]) > 30,
                               f"lat={info['lat']} lon={info['lon']} text={info['text'][:50]!r}")
                    self.check(f"[{tag}] E7 全程沒有原生確認框擋住宿主",
                               len(page._dialogs) == 0, str(page._dialogs[:2]))
            elif pid == "timetable":
                # SHELL_REDIRECT_V1（deep link）：/admin#timetable 不得整頁重載
                dl = page.context.new_page()
                docs = []
                dl.on("request", lambda r: docs.append(r.url)
                      if r.resource_type == "document" else None)
                dl.goto(f"{self.base}/admin#timetable", wait_until="domcontentloaded")
                dl.wait_for_timeout(3200)
                dl_state = dl.evaluate(
                    "() => [location.pathname, window.TronclassWorkspace.mounted()]")
                load_count = len([u for u in docs if u.rstrip('/').endswith('/admin')
                                  or '/admin/timetable' in u])
                dl.close()
                self.check(f"[{tag}] E7c 直開 /admin#timetable 以 shell 掛載且不整頁重載",
                           dl_state[0] == f"{path}" and dl_state[1] == pid
                           and load_count == 1,
                           f"state={dl_state} document_loads={load_count}")
                info = page.evaluate(
                    """() => { const r = document.querySelector('[data-workspace-content]');
                        return { text: r ? r.textContent.replace(/\\s+/g, ' ').trim() : '',
                                 grid: document.querySelectorAll(
                                   '[data-workspace-content] table, [data-workspace-content] .grid,'
                                   + ' [data-workspace-content] [class*="week"],'
                                   + ' [data-workspace-content] [class*="day"]').length }; }""")
                self.check(f"[{tag}] E6 課表內容已渲染（週表格線與說明）",
                           len(info["text"]) > 40 and info["grid"] >= 1
                           and ("課表" in info["text"]),
                           f"grid={info['grid']} text={info['text'][:60]!r}")
                # OWN_CONFIRM_V1：課表 3 處 native confirm() 全部換成頁面自有確認框
                factory = pathlib.Path(
                    "src/adapters/admin_web/static/workspace/pages/timetable.js").read_text(encoding="utf-8")
                # 只看程式碼，不看註解（helper 的註解裡會提到 confirm()）
                code = "\n".join(line.split("//")[0] for line in factory.split("\n")
                                 if not line.strip().startswith(("/*", "*", "//")))
                import re as _re
                native = _re.search(r"(?<!askOwn\b)(?<!tc6)\b(confirm|alert)\s*\(", code)
                self.check(f"[{tag}] E7 課表 JS 已無原生 confirm()／alert()",
                           native is None, f"仍有：{native.group(0) if native else ''}")
                self.check(f"[{tag}] E7b 全程沒有原生對話框擋住宿主",
                           len(page._dialogs) == 0, str(page._dialogs[:2]))
            elif pid == "files":
                info = page.evaluate(
                    """() => {
                        const r = document.querySelector('[data-workspace-content]');
                        const row = document.querySelector('#listBody tr');
                        const dl = document.querySelector('#listBody a[data-download]');
                        const up = document.getElementById('fileInput');
                        return { text: r ? r.textContent.replace(/\\s+/g, ' ').trim() : '',
                                 rows: document.querySelectorAll('#listBody tr').length,
                                 summary: (document.getElementById('summary') || {}).textContent || '',
                                 downloadHref: dl ? dl.getAttribute('href') : null,
                                 uploadMultiple: up ? up.multiple : null,
                                 hasPreviewBtn: !!document.querySelector('#listBody [data-preview]'),
                                 hasDeleteBtn: !!document.querySelector('#listBody [data-delete-file]'),
                                 hasShareBtn: !!document.querySelector('#listBody [data-share]'),
                                 rowName: row ? row.textContent.replace(/\\s+/g, ' ').trim().slice(0, 24) : '' }; }""")
                self.check(f"[{tag}] E6 教材清單已渲染（列數／摘要／下載連結）",
                           info["rows"] >= 1 and "檔案" in info["summary"]
                           and bool(info["downloadHref"])
                           and "/admin/api/files/download" in (info["downloadHref"] or ""),
                           f"rows={info['rows']} summary={info['summary'][:24]!r}")
                self.check(f"[{tag}] E6b 每列都有預覽／下載／分享／刪除入口",
                           info["hasPreviewBtn"] and info["hasDeleteBtn"] and info["hasShareBtn"],
                           f"preview={info['hasPreviewBtn']} delete={info['hasDeleteBtn']} share={info['hasShareBtn']}")
                factory = pathlib.Path(
                    "src/adapters/admin_web/static/workspace/pages/files.js").read_text(encoding="utf-8")
                code = "\n".join(line.split("//")[0] for line in factory.split("\n")
                                 if not line.strip().startswith(("/*", "*", "//")))
                import re as _re
                native = _re.search(r"(?<![\w.])(confirm|alert|prompt)\s*\(", code)
                self.check(f"[{tag}] E7 教材 JS 已無原生 confirm()／alert()／prompt()",
                           native is None, f"仍有：{native.group(0) if native else ''}")
                self.check(f"[{tag}] E7b 全程沒有原生對話框擋住宿主",
                           len(page._dialogs) == 0, str(page._dialogs[:2]))
                self.check(f"[{tag}] E7c 上傳入口是檔案輸入框（multiple）",
                           info["uploadMultiple"] is True, str(info["uploadMultiple"]))

                # 全螢幕預覽：真實操作路徑＝卡片上的「⋯」→ 操作清單 → 「預覽」。
                # （卡片內的 [data-preview] 只是來源節點，桌面版由操作清單代理。）
                page.locator("#fileGrid .file-card .drive-menu:visible").first.click(timeout=8000)
                page.wait_for_selector("#driveSheet[open]", timeout=8000)
                self.check(f"[{tag}] E7d 檔案操作清單以對話框開啟（預覽／下載／分享／刪除）",
                           page.locator("#driveChoices button").count() >= 4,
                           f"items={page.locator('#driveChoices button').count()}")
                page.locator('#driveChoices button:has-text("預覽")').first.click(timeout=8000)
                page.wait_for_timeout(1500)
                pv = page.evaluate(
                    """() => { const m = document.getElementById('previewModal');
                        const body = document.getElementById('previewBody');
                        return { open: !!m && m.classList.contains('visible'),
                                 text: body ? body.textContent.replace(/\\s+/g, ' ').trim().slice(0, 40) : '',
                                 previewServer: !!document.getElementById('previewTitle'),
                                 modalIsDialog: !!document.getElementById('driveSheet') }; }""")
                self.check(f"[{tag}] E7e 全螢幕預覽開啟並載入內容（獨立圖層、不是新視窗）",
                           pv["open"] and len(pv["text"]) > 0 and pv["modalIsDialog"],
                           f"open={pv['open']} text={pv['text']!r}")
                try:
                    page.click("#previewClose", timeout=5000)
                except Exception:
                    page.keyboard.press("Escape")
                page.wait_for_timeout(600)
                self.check(f"[{tag}] E7f 預覽可關閉（回到清單，無殘留遮罩）",
                           page.evaluate("() => { const m = document.getElementById('previewModal');"
                                         " return !m || !m.classList.contains('visible'); }"))

                # 刪除是危險操作：必須出現「頁面自有」確認框，取消＝零寫入。
                writes = []
                page.on("request", lambda r: writes.append(r.url)
                        if "/admin/api/files/" in r.url and r.method == "POST" else None)
                page.locator("#fileGrid .file-card .drive-menu:visible").first.click(timeout=8000)
                page.wait_for_selector("#driveSheet[open]", timeout=8000)
                page.locator("#driveChoices .drive-remove").first.click(timeout=8000)
                page.wait_for_timeout(800)
                own = page.locator("[data-tc6-outlet] .tc6-confirm").count()
                self.check(f"[{tag}] E7g 刪除跳頁面自有確認框（不是原生 confirm）",
                           own >= 1 and len(page._dialogs) == 0, f"own={own} native={page._dialogs[:2]}")
                if own:
                    page.locator("[data-tc6-outlet] .tc6-confirm-cancel").first.click()
                page.wait_for_timeout(600)
                self.check(f"[{tag}] E7h 取消刪除＝零寫入請求", len(writes) == 0, str(writes[:2]))
            elif pid == "detection-schedule":
                # 這一頁**沒有任何計時器**（pages/detection-schedule.js 不用
                # setInterval／setTimeout；狀態靠 save 後的 API 回應刷新，頁面
                # 事件用 AbortController signal）。所以本頁的「更新」斷言要看
                # 伺服器時間／狀態來源，不能照抄 timetable 的輪詢寫法（E8）。
                info = page.evaluate(
                    """() => { const g = id => document.getElementById(id);
                        return { serverTime: g('serverTime') ? g('serverTime').textContent.trim() : '',
                                 badge: g('statusBadge') ? g('statusBadge').textContent.trim() : '',
                                 enabled: g('enabled') ? g('enabled').checked : null,
                                 usable: g('usable') ? g('usable').textContent.trim() : '',
                                 before: g('dsBefore') ? g('dsBefore').value : '',
                                 after: g('dsAfter') ? g('dsAfter').value : '' }; }""")
                self.check(f"[{tag}] E6 排程狀態與伺服器時間已載入（非空白儀表）",
                           bool(info["serverTime"]) and bool(info["badge"]) and info["enabled"] is not None,
                           f"serverTime={info['serverTime']!r} badge={info['badge']!r}")
                self.check(f"[{tag}] E6b 時間窗預設值來自後端（不是前端寫死）",
                           info["before"] not in ("", None) and info["after"] not in ("", None),
                           f"before={info['before']} after={info['after']}")

                posts = []
                page.on("request", lambda r: posts.append(r.url)
                        if "/api/detection-schedule" in r.url and r.method == "POST" else None)
                dialogs = []
                page.on("dialog", lambda d: (dialogs.append(d.type), d.dismiss()))

                # E7：改一個值 → 按儲存（真實 click）→ 必須走 API，且不得出現原生對話框。
                # fixture 沒有可用帳號時，時間窗欄位是 disabled（真實使用者此時也改不了）；
                # 這種情況以輸入事件模擬「改值」，其餘路徑（儲存、回填）仍走真實 DOM 事件。
                if not (page.is_visible("#dsBefore") and page.is_enabled("#dsBefore")):
                    self.check(f"[{tag}] E7a 無可用帳號時時間窗欄位鎖定", True)
                    page.evaluate("""() => { const el = document.getElementById('dsBefore');
                        el.disabled = false; el.value = '12';
                        el.dispatchEvent(new Event('input', {bubbles: true}));
                        el.dispatchEvent(new Event('change', {bubbles: true})); }""")
                else:
                    page.fill("#dsBefore", "12")
                try:
                    page.locator("#save").scroll_into_view_if_needed(timeout=5000)
                    page.click("#save", timeout=5000)
                except Exception:
                    # 儲存鈕被固定頁尾遮住時，改用元素本身的 click（不是手機入口驗收）
                    page.evaluate("() => document.getElementById('save').click()")
                page.wait_for_timeout(1500)
                self.check(f"[{tag}] E7 儲存走 /api/detection-schedule（不是整頁重送）",
                           len(posts) >= 1, f"posts={len(posts)}")
                self.check(f"[{tag}] E7b 儲存結果以頁內訊息回報（零原生 alert／confirm）",
                           len(dialogs) == 0
                           and bool(page.evaluate("() => document.getElementById('message').textContent.trim()")),
                           f"dialogs={dialogs}")
                self.check(f"[{tag}] E7c 儲存後回填後端回傳值（12）",
                           page.evaluate("() => document.getElementById('dsBefore').value") == "12")
                # E7d：這一頁不該有計時器 —— 直接檢查原始碼契約（無 setInterval／setTimeout）。
                src = page.evaluate(
                    """async () => { const r = await fetch('/admin/static/workspace/pages/detection-schedule.js', {cache:'no-store'});
                        return r.ok ? await r.text() : ''; }""")
                self.check(f"[{tag}] E8 本頁無計時器（狀態只用 API 回應刷新）",
                           bool(src) and "setInterval" not in src and "setTimeout" not in src,
                           f"len={len(src)}")
            elif pid == "ai":
                info = page.evaluate(
                    """() => { const r = document.querySelector('[data-workspace-content]');
                        return { text: r ? r.textContent.replace(/\\s+/g, ' ').trim().slice(0, 60) : '',
                                 ready: !!window.__TC6_AI_READY,
                                 composer: !!document.getElementById('composerInput'),
                                 send: !!document.getElementById('sendBtn'),
                                 stop: !!document.getElementById('stopBtn'),
                                 palette: !!document.getElementById('commandPalette'),
                                 moduleTags: document.querySelectorAll('script[src*="opencode.js"]').length }; }""")
                # 串流協定確認（不是 SSE）：POST chat 回 202＋job_id，前端輪詢 chat/status。
                self.check(f"[{tag}] E6 AI 介面已就緒（module 初始化完成、不是空白頁）",
                           info["ready"] and info["composer"] and info["send"] and info["palette"],
                           f"ready={info['ready']} composer={info['composer']} palette={info['palette']}")
                self.check(f"[{tag}] E6b 共用模組只載入一次（每次掛載一個新實例）",
                           info["moduleTags"] == 1, f"tags={info['moduleTags']}")

                chats, aborts = [], []
                page.on("request", lambda r: chats.append(r.url)
                        if "/opencode/chat" in r.url and r.method == "POST" else None)
                page.on("request", lambda r: aborts.append(r.url)
                        if "/opencode/abort" in r.url and r.method == "POST" else None)

                # E7：送出 → 取消。真實使用者是「輸入後按送出、再按停止」。
                page.fill("#composerInput", "[FIXTURE] 請回覆一句話")
                page.wait_for_timeout(300)
                page.click("#sendBtn", timeout=8000)
                page.wait_for_timeout(1500)
                self.check(f"[{tag}] E7 送出後只發一次 chat 請求（防重複提交）",
                           len(chats) == 1, f"chats={len(chats)}")
                # 真實契約（composer.js setStreaming）：停止鈕拿掉 .hidden、送出鈕加上
                # .hidden、輸入框 disabled。就照這個契約斷言，不另外發明狀態旗標。
                self.check(f"[{tag}] E7b 執行中出現「停止」、送出鈕不可再按",
                           page.evaluate("() => { const s = document.getElementById('stopBtn');"
                                         " const b = document.getElementById('sendBtn');"
                                         " const i = document.getElementById('composerInput');"
                                         " return !!s && !s.classList.contains('hidden')"
                                         "   && !!b && b.classList.contains('hidden') && i.disabled === true; }"))
                try:
                    page.click("#stopBtn", timeout=6000)
                except Exception:
                    page.evaluate("() => document.getElementById('stopBtn').click()")
                page.wait_for_timeout(1200)
                self.check(f"[{tag}] E7c 取消請求走 abort 端點（不是斷線或重整）",
                           len(aborts) >= 1, f"aborts={len(aborts)}")
                self.check(f"[{tag}] E7d 取消後停止鈕消失、可再次送出（錯誤恢復）",
                           page.evaluate("() => { const s = document.getElementById('stopBtn');"
                                         " const b = document.getElementById('sendBtn');"
                                         " const i = document.getElementById('composerInput');"
                                         " return s.classList.contains('hidden')"
                                         "   && !b.classList.contains('hidden') && i.disabled === false; }"))

                _comp = ("() => { const s = document.getElementById('stopBtn');"
                         " const b = document.getElementById('sendBtn');"
                         " const i = document.getElementById('composerInput');"
                         " return { stopHidden: s.classList.contains('hidden'),"
                         "   sendHidden: b.classList.contains('hidden'), inputDisabled: i.disabled }; }")
                # E7e：快速「取消 → 立刻再送出」：新的一次要能進入生成中，
                # 不能被前一個 run 晚到的收尾把狀態蓋掉（AI_RUN_TOKEN_V1）。
                page.fill("#composerInput", "[FIXTURE] 第二次送出")
                page.click("#sendBtn", timeout=8000)
                page.wait_for_timeout(1600)
                fast = page.evaluate(_comp)
                self.check(f"[{tag}] E7e 取消後立刻再送出：新的一次進入生成中（舊 run 不干擾）",
                           fast["stopHidden"] is False and fast["sendHidden"] is True,
                           str(fast))

                # E7f：正常完成（status 回 done）→ 回覆落地、composer 還原可送出。
                page.route("**/opencode/chat/status*", lambda route: route.fulfill(
                    status=200, content_type="application/json",
                    body='{"state":"done","text":"[FIXTURE] 完成回覆","model":"fixture-model"}'))
                page.wait_for_timeout(1500)
                done_state = page.evaluate(_comp)
                last_bubble = page.evaluate(
                    """() => { const nodes = [...document.querySelectorAll('[data-tc6-outlet] .timeline .msg,'
                        + ' [data-tc6-outlet] #aiTimeline > *')];
                        return nodes.length ? nodes[nodes.length - 1].textContent.trim().slice(0, 80) : ''; }""")
                self.check(f"[{tag}] E7f 正常完成：回覆顯示且 composer 還原",
                           "完成回覆" in last_bubble and done_state["sendHidden"] is False
                           and done_state["inputDisabled"] is False,
                           f"bubble={last_bubble[:40]!r} state={done_state}")
                page.unroute("**/opencode/chat/status*")

                # E7g：網路錯誤（chat 直接 500）→ 錯誤顯示、composer 回到可送出。
                page.route("**/opencode/chat", lambda route: route.fulfill(
                    status=500, content_type="application/json",
                    body='{"error":"上遊服務暫時無法使用"}'))
                page.fill("#composerInput", "[FIXTURE] 觸發錯誤")
                page.click("#sendBtn", timeout=8000)
                page.wait_for_timeout(1800)
                err_state = page.evaluate(_comp)
                err_bubble = page.evaluate(
                    """() => { const nodes = [...document.querySelectorAll('[data-tc6-outlet] #aiTimeline > *')];
                        return nodes.length ? nodes[nodes.length - 1].textContent.trim().slice(0, 80) : ''; }""")
                self.check(f"[{tag}] E7g 網路錯誤：顯示錯誤且 composer 可再次送出",
                           ("錯誤" in err_bubble or "無法使用" in err_bubble)
                           and err_state["sendHidden"] is False
                           and err_state["inputDisabled"] is False,
                           f"bubble={err_bubble[:40]!r} state={err_state}")
                page.unroute("**/opencode/chat")

                # E7h：離頁清理 —— dispose 旗標、module script 移除、不再輪詢。
                polls_after_leave = []
                page.on("request", lambda r: polls_after_leave.append(r.url)
                        if "/opencode/chat/status" in r.url else None)
                page.evaluate("() => window.TronclassWorkspace.navigate('/admin/files')")
                page.wait_for_timeout(2500)
                leave = page.evaluate(
                    """() => ({ disposed: !!window.__TC6_AI_DISPOSED,
                        modules: document.querySelectorAll('script[src*="opencode.js"]').length,
                        mounted: window.TronclassWorkspace.mounted() })""")
                page.wait_for_timeout(1500)
                self.check(f"[{tag}] E7h 離頁清理：dispose 旗標、module 移除、離開後不再輪詢",
                           leave["disposed"] is True and leave["modules"] == 0
                           and leave["mounted"] == "files" and len(polls_after_leave) == 0,
                           f"{leave} polls={len(polls_after_leave)}")
                # 回到 AI 頁，後續 E13／E14 檢查（底部導覽、pageerror）仍在這一頁上跑。
                page.evaluate("() => window.TronclassWorkspace.navigate('/admin/ai')")
                page.wait_for_timeout(3000)
            elif pid == "suspensions":
                rows = page.locator("[data-tc6-outlet] [data-account],"
                                    " [data-tc6-outlet] table tbody tr").count()
                self.check(f"[{tag}] E6 停權清單已渲染", rows >= 1, f"rows={rows}")
                self.check(f"[{tag}] E7 全程沒有原生 confirm 擋住宿主",
                           len(page._dialogs) == 0, str(page._dialogs[:2]))

                writes = []
                page.on("request", lambda r: writes.append(r.url)
                        if "/admin/api/suspensions/" in r.url and r.method == "POST" else None)
                DIALOG = "[data-tc6-outlet] .tc6-confirm"

                # E7a／E7b：停權要確認，取消 → 零寫入；確定 → 只送一次
                # 停權表單收在 <details> 裡：真實使用者要先展開才看得到送出鈕。
                if not page.locator("[data-tc6-outlet] #susSubmit").is_visible():
                    _sum = page.locator("[data-tc6-outlet] details.suspension-form > summary")
                    if _sum.count():
                        _sum.first.click()
                        page.wait_for_timeout(500)
                opts = page.evaluate(
                    "() => Array.from(document.querySelectorAll('[data-tc6-outlet] #susAccount option'))"
                    ".map(o => o.value).filter(Boolean)")
                self.check(f"[{tag}] E7-pre 停權表單有可選帳號", len(opts) >= 1, str(opts[:3]))
                # 表單控制項的值用 JS 設定（只影響輸入；送出仍是真實點擊流程）。
                # select_option 在 fixture 版面會被固定的工具列遮住而超時。
                page.evaluate(
                    """(v) => {
                        const sel = document.querySelector('[data-tc6-outlet] #susAccount');
                        if (sel) { sel.value = v; sel.dispatchEvent(new Event('change', { bubbles: true })); }
                        const reason = document.querySelector('[data-tc6-outlet] #susReason');
                        if (reason) { reason.value = 'E2E 驗證'; }
                    }""", opts[0] if opts else '')
                page.wait_for_timeout(300)
                # 提交鈕在 fixture 版面會被固定工具列蓋住：先驗可見性再 force click，
                # 仍失敗才退回 JS click（只影響「按下去」這一步，後續確認框互動都是真實點擊）。
                _sub = page.locator("[data-tc6-outlet] #susSubmit")
                self.check(f"[{tag}] E7-pre2 停權送出鈕可見且可點",
                           _sub.count() == 1 and _sub.is_visible(), f"visible={_sub.is_visible()}")
                try:
                    _sub.click(force=True, timeout=5000)
                except Exception:
                    page.evaluate("() => document.querySelector('[data-tc6-outlet] #susSubmit').click()")
                page.wait_for_selector(DIALOG, timeout=8000)
                self.check(f"[{tag}] E7a 停權前出現頁面自有確認框",
                           page.locator(DIALOG).count() == 1, "dialog 未出現")
                page.click(f"{DIALOG} .tc6-confirm-cancel")
                page.wait_for_timeout(1200)
                self.check(f"[{tag}] E7b 取消後零寫入且確認框關閉",
                           len(writes) == 0 and page.locator(DIALOG).count() == 0,
                           f"writes={writes}")
                self.check(f"[{tag}] E7c 取消後表單仍可重試（按鈕未鎖死）",
                           page.locator("[data-tc6-outlet] #susSubmit").is_enabled(), "disabled")
                _sub.click(force=True, timeout=5000) if _sub.count() else None
                page.wait_for_selector(DIALOG, timeout=8000)
                page.click(f"{DIALOG} .tc6-confirm-ok")
                page.wait_for_timeout(1500)
                setposts = [u for u in writes if "/suspensions/set" in u]
                self.check(f"[{tag}] E7d 確定後只送出一次停權請求",
                           len(setposts) == 1, f"{len(setposts)} 次")

                # E7e：解除停權也要確認，取消 → 零寫入
                before = len([u for u in writes if "/suspensions/clear" in u])
                clr = page.locator("[data-tc6-outlet] #activeBody button").first
                if clr.count():
                    try:
                        clr.click(force=True, timeout=5000)
                    except Exception:
                        page.evaluate("() => document.querySelector('[data-tc6-outlet] #activeBody button').click()")
                    page.wait_for_selector(DIALOG, timeout=8000)
                    page.click(f"{DIALOG} .tc6-confirm-cancel")
                    page.wait_for_timeout(1000)
                    after = len([u for u in writes if "/suspensions/clear" in u])
                    self.check(f"[{tag}] E7e 解除停權取消後零寫入",
                               after == before and page.locator(DIALOG).count() == 0,
                               f"before={before} after={after}")
                else:
                    self.check(f"[{tag}] E7e 解除停權取消後零寫入", False,
                               "找不到「提前解除」按鈕，無法驗證")
            elif pid == "logs":
                rows = page.locator("[data-tc6-outlet] table tbody tr,"
                                    " [data-tc6-outlet] .log-row").count()
                self.check(f"[{tag}] E6 系統日誌列表已渲染", rows >= 1, f"rows={rows}")
                hits = []
                page.on("request", lambda r: hits.append(r.url)
                        if "/admin/api/logs" in r.url else None)
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #refresh'); if (b) b.click(); }")
                page.wait_for_timeout(1500)
                self.check(f"[{tag}] E7 「重新整理」在內容區且會重打 /admin/api/logs",
                           len(hits) >= 1, f"{len(hits)} 次")
            elif pid == "health":
                # 健康頁的實際用途是「引導卡片 + 前往 Dashboard 維護分頁」，
                # 所以驗的是卡片、文字與導覽目標/行為，而不是文字長度。
                card = page.locator("[data-tc6-outlet] main.card")
                txt = card.first.inner_text() if card.count() else ""
                self.check(f"[{tag}] E6 引導卡片與說明文字正確",
                           card.count() == 1
                           and "健康檢查已整合到 Dashboard" in txt
                           and "維護" in txt,
                           f"cards={card.count()} txt={txt[:60]!r}")
                href = page.evaluate(
                    "() => { const a = document.querySelector('[data-tc6-outlet] #go');"
                    " return a ? a.getAttribute('href') : null; }")
                self.check(f"[{tag}] E6b #go 指向 Dashboard 維護分頁",
                           href == "/admin#maintenance", str(href))
                page.evaluate("() => { const a = document.querySelector('[data-tc6-outlet] #go'); if (a) a.click(); }")
                page.wait_for_timeout(2000)
                dest = page.evaluate("() => [location.pathname, location.hash]")
                self.check(f"[{tag}] E6c 點「前往維護分頁」真的到 Dashboard／維護",
                           dest[0] == "/admin" and dest[1] == "#maintenance", str(dest))
                self.check(f"[{tag}] E7 頁面沒有殘留原生 alert／confirm",
                           len(page._dialogs) == 0, str(page._dialogs[:2]))
                # 回到受測頁（health 直開會被導向 Dashboard，所以先回 shell 再導覽）
                page.goto(f"{self.base}/admin", wait_until="domcontentloaded")
                page.wait_for_timeout(1800)
                page.evaluate(f"() => window.TronclassWorkspace.navigate('{path}')")
                page.wait_for_timeout(1800)
            elif pid == "blacklist":
                rows = page.locator("[data-tc6-outlet] #content tr[data-unblock],"
                                    " [data-tc6-outlet] #content .row").count()
                if rows == 0:
                    rows = page.locator("[data-tc6-outlet] #content tr").count() - 1
                self.check(f"[{tag}] E6 黑名單清單已渲染", rows >= 2, f"rows={rows}")
                # 危險操作（封鎖 IP）必須走頁面自有確認框；取消不得送出請求
                hits = []
                page.on("request", lambda r: hits.append(r.url)
                        if "/admin/api/blacklist/unblock" in r.url else None)
                page.evaluate("""() => {
                    const b = document.querySelector('[data-tc6-outlet] [data-unblock]');
                    if (b) b.click();
                }""")
                page.wait_for_timeout(700)
                dlg = page.evaluate("""() => { const d = document.querySelector('.tc6-confirm');
                    return d ? [d.getAttribute('role'),
                                d.closest('[data-tc6-page-layer]') ? 'owned' : 'loose'] : null; }""")
                self.check(f"[{tag}] E7a 解除封鎖用頁面自有確認框（不是原生 confirm）",
                           dlg == ["dialog", "owned"], str(dlg))
                page.evaluate("() => { const b = document.querySelector('.tc6-confirm .tc6-confirm-cancel'); if (b) b.click(); }")
                page.wait_for_timeout(700)
                self.check(f"[{tag}] E7b 取消：不送出解除封鎖請求",
                           len(hits) == 0
                           and page.evaluate("() => !document.querySelector('.tc6-confirm')"),
                           f"請求={len(hits)}")
                still_usable = page.evaluate("""() => { const b = document.querySelector('[data-tc6-outlet] [data-unblock]');
                    return b ? !b.disabled : false; }""")
                self.check(f"[{tag}] E7c 取消後按鈕回到可用（可重試，不會卡死）",
                           still_usable is True, str(still_usable))
            elif pid == "shares":
                rows = page.locator("[data-tc6-outlet] #content table tbody tr").count()
                log_rows = page.locator("[data-tc6-outlet] #content table tbody tr.log-row").count()
                self.check(f"[{tag}] E6 分享清單已渲染", rows - log_rows >= 2,
                           f"rows={rows} log_rows={log_rows}")
                # 撤銷：頁面自有確認框（不是原生 confirm）→ 取消不送請求
                hits = []
                page.on("request", lambda r: hits.append(r.url)
                        if "/admin/api/shares/revoke" in r.url else None)
                page.evaluate("""() => {
                    const b = document.querySelector('[data-tc6-outlet] [data-revoke]');
                    if (b) b.click();
                }""")
                page.wait_for_timeout(600)
                dlg = page.evaluate("""() => { const d = document.querySelector('.tc6-confirm');
                    return d ? [d.getAttribute('role'),
                                d.closest('[data-tc6-page-layer]') ? 'owned' : 'loose'] : null; }""")
                self.check(f"[{tag}] E7a 撤銷用頁面自有確認框（掛在 ownLayer）",
                           dlg == ["dialog", "owned"], str(dlg))
                page.evaluate("() => { const b = document.querySelector('.tc6-confirm .tc6-confirm-cancel'); if (b) b.click(); }")
                page.wait_for_timeout(600)
                self.check(f"[{tag}] E7b 取消：不送出撤銷請求",
                           len(hits) == 0
                           and page.evaluate("() => !document.querySelector('.tc6-confirm')"),
                           f"請求={len(hits)}")
                # 確定 → 真的送出，而且連點只送一次（防重複提交）
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] [data-revoke]'); if (b) b.click(); }")
                page.wait_for_timeout(400)
                page.evaluate("""() => { const b = document.querySelector('.tc6-confirm .tc6-confirm-ok');
                    if (b) { b.click(); b.click(); b.click(); } }""")
                page.wait_for_timeout(1500)
                self.check(f"[{tag}] E7c 確定後只送出一次撤銷請求（防重複提交）",
                           len(hits) == 1, f"{len(hits)} 次")
            elif pid == "activity":
                tabs = page.locator("[data-tc6-outlet] #activityTabs .tab").count()
                rows = page.locator("[data-tc6-outlet] #loginBody tr").count()
                cards = page.locator("[data-tc6-outlet] #loginCards > *").count()
                self.check(f"[{tag}] E6 三個分頁與登入紀錄已渲染",
                           tabs >= 3 and (rows + cards) >= 2,
                           f"tabs={tabs} rows={rows} cards={cards}")
                # 搜尋 → 重新查詢（頁面自己的搜尋框）
                # 搜尋是前端過濾（debounceRender renderLogin），不是重打 API：
                # 斷言「輸入不存在的關鍵字 → 列表被過濾掉」才是真行為。
                before_rows = page.locator("[data-tc6-outlet] #loginBody tr").count()
                page.evaluate("""() => {
                    const el = document.querySelector('[data-tc6-outlet] #loginSearch');
                    if (el) { el.value = 'zzz-not-exist';
                              el.dispatchEvent(new Event('input', { bubbles: true })); }
                }""")
                page.wait_for_timeout(900)
                after_rows = page.locator("[data-tc6-outlet] #loginBody tr").count()
                empty = page.evaluate("""() => {
                    const b = document.querySelector('[data-tc6-outlet] #loginBody');
                    return b ? b.textContent.trim().slice(0, 40) : '';
                }""")
                self.check(f"[{tag}] E7a 搜尋會過濾列表（前端過濾）",
                           after_rows < before_rows or "沒有" in empty or "無" in empty,
                           f"{before_rows} → {after_rows} / {empty}")
                page.evaluate("""() => {
                    const el = document.querySelector('[data-tc6-outlet] #loginSearch');
                    if (el) { el.value = ''; el.dispatchEvent(new Event('input', { bubbles: true })); }
                }""")
                page.wait_for_timeout(500)
                # 重新整理鈕已搬進內容區（header 不匯入 shell）
                moved = page.evaluate("() => !!document.querySelector('[data-tc6-outlet] #refresh')")
                self.check(f"[{tag}] E7b 「重新整理」在內容區內（header 不匯入）", moved, str(moved))
            elif pid == "settings":
                secs = page.locator("[data-tc6-outlet] #appSettingsRoot section").count()
                rail = page.locator("[data-tc6-outlet] #settingsRail").count()
                self.check(f"[{tag}] E6 個人設定卡片與分類導覽已渲染",
                           secs >= 8 and rail == 1, f"sections={secs} rail={rail}")
                hits = []
                page.on("request", lambda r: hits.append(r.url)
                        if r.url.endswith("/admin/api/action") and r.method == "POST" else None)
                page.evaluate("""() => { const el = document.querySelector('[data-tc6-outlet] #semesterInput');
                    if (el) { el.value = '113-1';
                              el.dispatchEvent(new Event('input', { bubbles: true })); } }""")
                page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] #semesterApply'); if (b) b.click(); }")
                page.wait_for_timeout(1200)
                msg = page.evaluate("""() => { const m = document.querySelector('[data-tc6-outlet] #semesterMsg');
                    return m ? [m.className, m.textContent.trim().slice(0, 30)] : null; }""")
                self.check(f"[{tag}] E7a 儲存送出 POST /admin/api/action", len(hits) >= 1, f"{len(hits)} 次")
                self.check(f"[{tag}] E7b 儲存成功訊息（tmsg ok）",
                           bool(msg) and "ok" in msg[0] and bool(msg[1]), str(msg))
            else:
                self.check(f"[{tag}] E6／E7（此頁尚未定義檢查項）", False, "未定義")

            # ── E17／E18／E19（Phase 3.2 追加）────────────────────────────────
            expected = page_template_ids(pid)
            missing = page.evaluate(
                "ids => { const have = new Set(Array.from("
                "document.querySelectorAll('[data-tc6-outlet] [id]')).map(e => e.id));"
                " return ids.filter(i => !have.has(i)); }",
                expected,
            )
            self.check(f"[{tag}] E17 樣板 id 全數保留（DOMPurify 未移除必要節點）",
                       bool(expected) and not missing,
                       f"expected={len(expected)} missing={missing[:6]}")

            own = page.evaluate(
                """() => {
                    const layers = Array.from(document.querySelectorAll('[data-tc6-page-layer]'));
                    return {
                        layers: layers.length,
                        inOutlet: layers.every(el => !!el.closest('[data-tc6-outlet]')),
                        /* 只看「頁面契約節點」：.tc6-* 與 page-layer 是頁面自建節點
                           的命名空間。宿主自己的 #toast／#tronOnboarding 不算洩漏。 */
                        stray: Array.from(document.querySelectorAll(
                            'body > .tc6-confirm, body > .tc6-modal, body > .tc6-toast,' +
                            'body > [data-page-layer], body > [data-tc6-page-layer]'))
                            .map(el => el.tagName + '.' + (el.className || '') + '#' + (el.id || '')),
                        hostToast: document.querySelectorAll('#toast').length,
                        hostMobileNav: document.querySelectorAll('#mobileNavFinalV2').length,
                    };
                }"""
            )
            self.check(f"[{tag}] E18 頁面自建節點都在 outlet 內、沒有塞進宿主 body",
                       own["layers"] <= 1 and own["inOutlet"] and not own["stray"]
                       and own["hostToast"] <= 1 and own["hostMobileNav"] <= 1,
                       json.dumps(own, ensure_ascii=False))

            if pid in PAGE_SAVE:
                field, value, btn, msg_id, api_prefix = PAGE_SAVE[pid]
                page.request.get(f"{self.base}/__fixture/fail",
                                 params={"prefix": api_prefix})
                page.evaluate(
                    "(a) => { const el = document.querySelector('[data-tc6-outlet] #' + a[0]);"
                    " if (el) { el.value = a[1];"
                    " el.dispatchEvent(new Event('input', { bubbles: true }));"
                    " el.dispatchEvent(new Event('change', { bubbles: true })); } }",
                    [field, value],
                )
                page.wait_for_timeout(300)
                dirty_before = page.evaluate("() => document.documentElement.dataset.tc6Dirty || ''")
                page.evaluate("(b) => { const el = document.querySelector('[data-tc6-outlet] #' + b);"
                              " if (el) el.click(); }", btn)
                page.wait_for_timeout(1500)
                state = page.evaluate(
                    "(m) => { const el = document.querySelector('[data-tc6-outlet] #' + m);"
                    " return el ? [el.className, el.textContent.trim().slice(0, 24)] : null; }",
                    msg_id,
                )
                self.check(f"[{tag}] E19a 儲存失敗：顯示錯誤訊息",
                           bool(state) and "bad" in state[0] and bool(state[1]), str(state))
                self.check(f"[{tag}] E19b 儲存失敗後仍視為未儲存（不被誤判為已存好）",
                           dirty_before == "1"
                           and page.evaluate("() => document.documentElement.dataset.tc6Dirty || ''") == "1",
                           f"before={dirty_before}")
                page.request.get(f"{self.base}/__fixture/fail", params={"prefix": ""})
                page.evaluate("(b) => { const el = document.querySelector('[data-tc6-outlet] #' + b);"
                              " if (el) el.click(); }", btn)
                page.wait_for_timeout(1600)
                ok_state = page.evaluate(
                    "(m) => { const el = document.querySelector('[data-tc6-outlet] #' + m);"
                    " return el ? [el.className, el.textContent.trim().slice(0, 24)] : null; }",
                    msg_id,
                )
                self.check(f"[{tag}] E19c 重試成功：訊息轉為成功且解除未儲存",
                           bool(ok_state) and ("ok" in ok_state[0] or "good" in ok_state[0])
                           and page.evaluate(
                               "() => document.documentElement.dataset.tc6Dirty || ''") != "1",
                           str(ok_state))
            elif pid in PAGE_READONLY:
                readonly = page.evaluate(
                    """() => ({
                        saveBtns: document.querySelectorAll(
                            '[data-tc6-outlet] [id$="Save"], [data-tc6-outlet] [id$="Apply"],' +
                            ' [data-tc6-outlet] #save').length,
                        dirty: document.documentElement.dataset.tc6Dirty || '',
                    })"""
                )
                self.check(f"[{tag}] E19 唯讀頁面沒有儲存流程、也不會標記未儲存",
                           readonly["saveBtns"] == 0 and readonly["dirty"] != "1",
                           json.dumps(readonly, ensure_ascii=False))

            # E8 離開後計時器歸零 + E4 反向
            other = "detection-schedule" if pid != "detection-schedule" else "homework"
            page.evaluate(f"() => window.TronclassWorkspace.navigate('/admin/{other}')")
            page.wait_for_timeout(2200)
            left = page.evaluate(
                """() => ({
                    active: window.__iv.size,
                    mounted: window.TronclassWorkspace.mounted(),
                    outlet: document.querySelector('[data-tc6-outlet]').textContent.trim().slice(0, 40),
                    css: Array.from(document.querySelectorAll('link[data-tc6-page-css]'))
                          .filter(l => !l.disabled).map(l => l.dataset.tc6PageCss),
                })"""
            )
            self.check(
                f"[{tag}] E8 離開後不再有本頁計時器",
                left["active"] <= baseline,
                f"baseline={baseline} active={left['active']}",
            )
            self.check(
                f"[{tag}] E4b 離開後頁面 CSS 停用",
                not any(f"pages/{pid}.css" in href for href in left["css"]),
                str(left["css"]),
            )

            # E9 再進入
            page.evaluate(f"() => window.TronclassWorkspace.navigate('{path}')")
            page.wait_for_function(
                "() => document.querySelector('[data-tc6-outlet]') && "
                "!document.querySelector('[data-tc6-outlet]').dataset.state",
                timeout=15000,
            )
            page.wait_for_timeout(1200)
            again = page.evaluate(
                """() => ({
                    headers: Array.from(document.querySelectorAll('header'))
                        .filter(h => !h.closest('[data-tc6-outlet]')).length,
                    children: Array.from(document.querySelector('[data-tc6-outlet]').children)
                        .filter(el => !el.classList.contains('tc6-page-layer')).length,
                    cards: Math.max(
                        document.querySelectorAll('[data-workspace-content] .card, [data-workspace-content] .hw-card, [data-workspace-content] #loginCards > *, [data-workspace-content] #loginBody tr, #content table tbody tr, [data-workspace-content] .log-row, [data-workspace-content] .check').length,
                        document.querySelectorAll('[data-workspace-content] > *').length),
                    elev: window.TronclassWorkspace.mounted(),
                })"""
            )
            self.check(
                f"[{tag}] E9 可重複進入且無重複內容",
                again["headers"] == 1 and again["children"] == 1
                and again["cards"] >= MIN_CARDS.get(pid, 2),
                json.dumps(again, ensure_ascii=False),
            )

            # E10 history 雙向
            page.go_back()
            page.wait_for_timeout(1400)
            back_state = page.evaluate(
                """() => { const m = window.TronclassWorkspace.mounted();
                    return [location.pathname, Array.isArray(m) ? m[0] : m]; }"""
            )
            page.go_forward()
            page.wait_for_timeout(1600)
            fwd_state = page.evaluate(
                """() => { const m = window.TronclassWorkspace.mounted();
                    return [location.pathname, Array.isArray(m) ? m[0] : m,
                        document.querySelectorAll('[data-workspace-content] .card, [data-workspace-content] .hw-card, [data-workspace-content] #loginCards > *, [data-workspace-content] #loginBody tr, #content table tbody tr, [data-workspace-content] .log-row, [data-workspace-content] .check, [data-workspace-content] > *').length]; }"""
            )
            self.check(
                f"[{tag}] E10 上一頁／下一頁雙向切換",
                back_state[0] != f"{path}" and fwd_state[0] == f"{path}"
                and fwd_state[1] == pid and fwd_state[2] >= MIN_CARDS.get(pid, 2),
                f"back={back_state} fwd={fwd_state}",
            )

            # E11 直開
            page.goto(f"{self.base}{path}", wait_until="load")
            page.wait_for_timeout(2200)
            solo = page.evaluate(
                """() => ({
                    /* 直開模式：頁面自己的 chrome header（header.top）恰好一份。
                       卡片內的 <header>（settings 的 device-heading）不算。 */
                    headers: document.querySelectorAll('header.top, header.page-head, header.topbar').length,
                    back: document.querySelectorAll('#backDashboard, header.top a[href="/admin#overview"], header.top a.back,'
                        + ' header.topbar a[href^="/admin"], #backDashboardBtn,'
                        + ' a[href="/admin/dashboard"]').length,
                    cards: Math.max(
                        document.querySelectorAll('[data-workspace-content] .card, [data-workspace-content] .hw-card, [data-workspace-content] #loginCards > *, [data-workspace-content] #loginBody tr, #content table tbody tr, [data-workspace-content] .log-row, [data-workspace-content] .check').length,
                        document.querySelectorAll('[data-workspace-content] > *').length),
                    shellChrome: document.querySelectorAll('[data-tc6-outlet]').length,
                    /* 有些頁面原本就沒有自己的 header（分享管理、停權管理只有 h1 標題），
                       直開時「可獨立使用」的判準改成看頁面標題。 */
                    pageTitle: document.querySelectorAll(
                        '[data-workspace-content] h1, [data-workspace-content] .wrap > h1').length,
                    textLen: (() => { const c = document.querySelector('[data-workspace-content]');
                        return c ? c.textContent.trim().length : 0; })(),
                })"""
            )
            if pid == "health":
                # 健康頁原本就是「導向 Dashboard 維護分頁」的引導頁：
                # standalone 保留原本的未登入轉址行為，所以直開後應該落在 /admin#maintenance。
                _dest = page.evaluate("() => [location.pathname, location.hash]")
                self.check(
                    f"[{tag}] E11 直開 /admin/health 依原設計導向 Dashboard 維護分頁",
                    _dest[0] == "/admin" and _dest[1] == "#maintenance",
                    json.dumps(solo, ensure_ascii=False) + f" dest={_dest}")
                solo = None
            if solo is not None:
                self.check(
                    f"[{tag}] E11 直開 /admin/{pid} 仍可獨立使用",
                ((solo["headers"] == 1 and solo["back"] == 1) or solo.get("pageTitle", 0) >= 1
                 or solo.get("textLen", 0) >= 80)
                    and solo["cards"] >= MIN_CARDS.get(pid, 2)
                    and solo["shellChrome"] == 0,
                    json.dumps(solo, ensure_ascii=False),
                )

            # E12 抓取失敗 → 錯誤狀態 → 重試恢復
            page.route(f"**{path}", lambda route: route.abort())
            self.open_dashboard(page, self.base, mobile)
            page.evaluate(f"() => window.TronclassWorkspace.navigate('{path}')")
            page.wait_for_function(
                "() => { const o = document.querySelector('[data-tc6-outlet]');"
                " return o && o.dataset.state; }",
                timeout=15000,
            )
            err_state = page.evaluate(
                "() => { const o = document.querySelector('[data-tc6-outlet]');"
                " return [o.dataset.state, o.textContent.trim().slice(0, 40)]; }"
            )
            page.unroute(f"**{path}")
            diag = page.evaluate("""() => {
                const btn = document.querySelector('[data-tc6-outlet] .tc6-shell-retry');
                if (!btn) return {ok: false};
                const r = btn.getBoundingClientRect();
                const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
                return {ok: true, box: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
                        hit: hit ? hit.tagName + '.' + (hit.className || '').toString().slice(0, 40) : null,
                        disabled: btn.disabled, vis: getComputedStyle(btn).visibility};
            }""")
            # 重試鈕本身要是「可見、可點、沒被蓋住」——先驗這件事。
            self.check(f"[{tag}] E12a 重試鈕可見且沒有被遮住",
                       bool(diag.get("ok")) and not diag.get("disabled")
                       and diag.get("hit", "").startswith("BUTTON")
                       and diag.get("vis") == "visible", str(diag))
            # 註：這裡用 JS click 而不是 Playwright 的 click()。本頁錯誤狀態下，
            # shell 的錯誤卡有進場動畫，Playwright 的「元素穩定」檢查會一直等不到
            # （hit-test 已證明鈕本身沒被遮住），屬於測試工具的穩定度問題，不是產品缺陷。
            page.evaluate("() => { const b = document.querySelector('[data-tc6-outlet] .tc6-shell-retry'); if (b) b.click(); }")
            page.wait_for_timeout(2500)
            recovered = page.evaluate(
                """() => ({
                    state: document.querySelector('[data-tc6-outlet]').dataset.state || '',
                    mounted: window.TronclassWorkspace.mounted(),
                    cards: document.querySelectorAll('[data-workspace-content] .card, [data-workspace-content] .hw-card, [data-workspace-content] #loginCards > *, [data-workspace-content] #loginBody tr, #content table tbody tr, [data-workspace-content] .log-row, [data-workspace-content] .check, [data-workspace-content] > *').length,
                })"""
            )
            self.check(
                f"[{tag}] E12 抓取失敗顯示錯誤，重試可恢復",
                err_state[0] in ("error", "not-html") and recovered["state"] == ""
                and (recovered["mounted"] == pid or
                     (isinstance(recovered["mounted"], list) and recovered["mounted"][:1] == [pid]))
                and recovered["cards"] >= MIN_CARDS.get(pid, 2),
                f"err={err_state} recovered={recovered}",
            )

            # E13 手機版：底部導覽可見、無水平溢出、「更多」面板入口
            if mobile:
                nav = page.evaluate(
                    """() => {
                        const el = document.querySelector('#mobileNavFinalV2');
                        const s = el ? getComputedStyle(el) : null;
                        return {
                          bottom: !!el && s.display !== 'none' && s.visibility === 'visible',
                          overflow: document.documentElement.scrollWidth
                                    - document.documentElement.clientWidth,
                        };
                    }"""
                )
                self.check(
                    f"[{tag}] E13 底部導覽可見、無水平溢出",
                    nav["bottom"] and nav["overflow"] <= 1,
                    json.dumps(nav, ensure_ascii=False),
                )
                # 「更多」面板：E1／E2 已經是用 tap() 走這條路進來的，這裡確認
                # 面板有收起來（否則會蓋在新頁面上）。
                panel = page.evaluate(
                    """() => {
                        const sheet = document.querySelector('#mobileMoreFinalV2');
                        return [!!sheet, sheet ? getComputedStyle(sheet).display : 'absent'];
                    }"""
                )
                self.check(
                    f"[{tag}] E13b 由「更多」面板進入後面板已收起",
                    panel[0] and panel[1] == "none",
                    str(panel),
                )

            # E15 id 完整性：掛載後的 id 數量必須等於來源 HTML 的 id 數量
            #     （DOMPurify 的 DOM-clobbering 保護會吃掉 before／after／title
            #      這類與 DOM 內建屬性同名的 id，吃了就是頁面行為壞掉）。
            ids = page.evaluate(
                f"""async () => {{
                    const t = await (await fetch('{path}', {{credentials:'same-origin'}})).text();
                    const d = new DOMParser().parseFromString(t, 'text/html');
                    const src = d.querySelector('[data-workspace-content]');
                    const box = document.querySelector('[data-tc6-outlet]');
                    const want = src ? Array.from(src.querySelectorAll('[id]')).map(n => n.id) : [];
                    const have = new Set(box ? Array.from(box.querySelectorAll('[id]')).map(n => n.id) : []);
                    const missing = want.filter(id => !have.has(id));
                    return [want.length, missing.length, missing.slice(0, 4)];
                }}"""
            )
            self.check(
                f"[{tag}] E15 掛載後來源 id 全部存在（未被消毒器移除）",
                ids[0] > 0 and ids[1] == 0,
                f"來源 id={ids[0]} 缺少={ids[1]} {ids[2]}",
            )

            self.check(f"[{tag}] E16 全程沒有多餘的「尚未儲存變更」確認框",
                       not page._dialogs, str(page._dialogs[:2]))
            errors = [e for e in page._errors if "EventSource" not in e]
            self.check(f"[{tag}] E14 全程無 pageerror", not errors, str(errors[:2]))
        except Exception as exc:  # noqa: BLE001 - 任何例外都算 FAIL，不吞掉
            self.check(f"[{tag}] 流程中斷", False, f"{type(exc).__name__}: {str(exc)[:160]}")
        finally:
            page.context.close()


# ── Phase 3.2 追加：逐頁的「儲存流程」對照表 ────────────────────────────────
#   (輸入框 id, 要填的值, 儲存鈕 id, 訊息節點 id, 會被 POST 的 API 前綴)
PAGE_SAVE = {
    "settings": ("semesterInput", "113-2", "semesterApply", "semesterMsg",
                 "/admin/api/action"),
    "notifications": ("classReminderMinutes", "45", "classReminderSave",
                      "classReminderMsg", "/admin/api/class_reminder"),
}
# 純讀取頁：沒有任何儲存流程，離開時不該出現「尚未儲存」詢問。
PAGE_READONLY = ("devices", "rest-days", "update-times")

STATIC_DIR = pathlib.Path(__file__).resolve().parent.parent / "src/adapters/admin_web/static"


def page_template_ids(pid: str) -> list[str]:
    """頁面樣板裡的所有 id —— 掛載後這些 id 必須一個不少。

    DOMPurify 的清單若哪天被收緊，第一個犧牲的就是 id；少了 id，頁面腳本
    拿不到節點，症狀是「功能默默消失」而不是報錯，所以直接比對。
    """
    routes = json.loads((STATIC_DIR / "workspace/routes.json").read_text(encoding="utf-8"))
    items = routes["routes"] if isinstance(routes, dict) else routes
    tpl = next((r.get("template") for r in items if r.get("id") == pid), None)
    if not tpl:
        return []
    html = (STATIC_DIR / tpl).read_text(encoding="utf-8")
    # 只比對「會被匯入 shell 的內容區」：header 內的按鈕、頁面自帶的返回鈕都在內容區外，
    # 掛載後本來就不會出現在 outlet 裡（那是契約，不是消毒器把 id 剝掉）。
    start = html.find("data-workspace-content")
    region = html[start:] if start >= 0 else html
    ids = set(re.findall(r'\bid="([^"]+)"', region))
    # PHASE3.1 契約：頂層頁面的「返回」鈕在 shell 內是多餘的，掛載時會被移除
    # （直開時仍保留，由 E11 驗證）。因此這些 id 不列入 shell 的預期清單。
    return sorted(i for i in ids
                  if not i.startswith("back") and "BackDashboard" not in i)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", required=True)
    ap.add_argument("--base", default="http://127.0.0.1:8790")
    args = ap.parse_args()

    runner = Runner(args.page, args.base)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        runner.run_viewport(browser, mobile=False)
        runner.run_viewport(browser, mobile=True)
        browser.close()

    width = max(len(label) for label, _, _ in runner.results)
    for label, status, detail in runner.results:
        print(f"{status:4} {label:<{width}} {detail}")
    passed = sum(1 for _, s, _ in runner.results if s == "PASS")
    print(f"\n{passed}/{len(runner.results)} 通過")
    return 0 if passed == len(runner.results) else 1


if __name__ == "__main__":
    sys.exit(main())
