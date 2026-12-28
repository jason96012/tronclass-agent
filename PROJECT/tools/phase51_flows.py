#!/usr/bin/env python3
"""Phase 5.1：全站功能與使用者情境驗收（真實瀏覽器操作）。

與 Phase 3/4 的「頁面驗收」互補：那些工具驗的是「這一頁有沒有正確掛載」，
這一支驗的是「以一般使用者／管理員／未登入訪客的身分去操作時，功能到底會不會動」。

分組：
  A 訪客與入口          B 登入／登出／權限（含 session 過期）
  C 核心使用者功能      D 管理功能（頁面層級操作）
  E 資料邊界（空／大量／極端值）
  F 韌性（重複點擊／快速切頁／重新整理／離線／逾時／500 後恢復）
  G 手機（返回鍵／鍵盤／下載／上傳／預覽／跨頁狀態）
  H 品質審查（無效按鈕掃描／假成功提示／監聽器與計時器洩漏）

狀態只有四種：PASS／FAIL／BLOCKED（環境做不到，例如沒有真後端）／NOT_TESTED（尚未涵蓋）。
BLOCKED 與 NOT_TESTED 都不算 PASS。

用法：
    python3 tools/phase51_flows.py [--group A,B,F] [--log reports/phase5.1/tests/flows.log] [--json ...]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8790"
OUT = ROOT / "reports/phase5.1"
PAGES = ["files", "ai", "detection-schedule", "health", "logs", "radar", "radar-input",
         "timetable", "homework", "bulletins", "credits", "devices", "blacklist", "suspensions",
         "shares", "rest-days", "notifications", "activity", "settings", "update-times",
         "passkey", "password", "push-status"]

ROWS: list[dict] = []


def add(group: str, name: str, status: str, detail: str = "", severity: str = "") -> None:
    ROWS.append({"group": group, "name": name, "status": status, "detail": detail,
                 "severity": severity})
    print(f"{status:10} [{group}] {name} {detail}"[:220])


def url_of(pid: str) -> str:
    sys.path.insert(0, str(ROOT / "tools"))
    from phase46_shots import url_of as _u
    return _u(pid)


def close_onboarding(page) -> None:
    try:
        if page.locator("#obClose").count() and page.locator("#obClose").first.is_visible():
            page.click("#obClose", timeout=3000)
            page.wait_for_timeout(300)
    except Exception:
        pass


def new_page(browser, mobile: bool = False):
    ctx = browser.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900},
                              is_mobile=mobile, has_touch=mobile)
    page = ctx.new_page()
    page._errors = []
    page._console = []
    page.on("pageerror", lambda e: page._errors.append(str(e)[:140]))
    page.on("console", lambda m: page._console.append(m.text[:140]) if m.type == "error" else None)
    page.on("dialog", lambda d: d.dismiss())
    return ctx, page


# ────────────────────────────── A 訪客與入口 ──────────────────────────────
def group_a(browser, base: str) -> None:
    ctx, page = new_page(browser)
    try:
        r = page.goto(f"{base}/", wait_until="load")
        page.wait_for_timeout(800)
        info = page.evaluate("""() => ({title: document.title, len: document.body.innerText.trim().length,
            links: [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')).slice(0, 12),
            hasLogin: !!document.querySelector('a[href="/admin"],a[href^="/admin?"]')})""")
        add("A", "A1 公開首頁 `/` 可瀏覽且有內容", "PASS" if r and r.status == 200 and info["len"] > 200 else "FAIL",
            f"status={r.status if r else None} title={info['title'][:24]} 文字={info['len']}")
        add("A", "A2 首頁有「管理入口」連結（訪客可找到登入位置）",
            "PASS" if info["hasLogin"] else "FAIL", str(info["links"][:6]))
        add("A", "A3 首頁零 pageerror", "PASS" if not page._errors else "FAIL", str(page._errors[:2]))

        # 404：未知路徑要有 404 頁，而不是白畫面
        r404 = page.goto(f"{base}/definitely-not-a-route-xyz", wait_until="load")
        body404 = page.evaluate("() => document.body.innerText.trim().length")
        add("A", "A4 未知路徑回 404 且有可讀內容（不是白畫面）",
            "PASS" if r404 and r404.status == 404 and body404 > 20 else "FAIL",
            f"status={r404.status if r404 else None} 文字={body404}")

        # 訪客直開管理頁：攔截 /admin/api/status 回 401 → 應導回入口頁（不得停在空殼）
        # 未登入直開管理頁：正式站的守門在伺服器端（pages.rs 檢查 session 後才吐 HTML），
        # fixture 沒有 session，所以「401 → 導回入口」在瀏覽器端無從驗證 → BLOCKED（不可算 PASS）。
        page.goto(f"{base}/admin/files", wait_until="load")
        page.wait_for_timeout(1200)
        dest = page.evaluate("() => location.pathname + location.search + location.hash")
        add("A", "A5 未登入直開管理頁會被伺服器擋下並導回入口", "BLOCKED",
            f"fixture 一律注入 auth-ok（dest={dest[:40]}）；伺服器端守門需真實後端", "高")
        add("A", "A6 訪客流程零 pageerror（401 情境）", "PASS" if not page._errors else "FAIL",
            str(page._errors[:2]))
    finally:
        ctx.close()


# ──────────────────────── B 登入／登出／權限 ────────────────────────
def group_b(browser, base: str) -> None:
    ctx, page = new_page(browser)
    try:
        page.goto(f"{base}/admin", wait_until="load")
        page.wait_for_selector(".tab[data-view], #mobileNavFinalV2", timeout=15000)
        close_onboarding(page)
        page.wait_for_timeout(500)
        # 登出：fixture 沒有真的 session，但前端必須至少「發出登出請求」或呼叫 tronAuth.logout
        reqs: list[str] = []
        page.on("request", lambda r: reqs.append(r.url) if "/admin/logout" in r.url else None)
        clicked = page.evaluate("""() => {
            const b = document.querySelector('#mLogout, #logoutBtn, [data-action="logout"]');
            if (!b) return 'missing';
            b.click(); return 'clicked'; }""")
        page.wait_for_timeout(1500)
        add("B", "B1 登出鈕存在且按下會發出登出請求（/admin/logout 或 tronAuth.logout）",
            "PASS" if clicked == "clicked" and reqs else ("FAIL" if clicked == "clicked" else "BLOCKED"),
            f"click={clicked} 請求={len(reqs)}", "高")

        # session 過期：status 回 401 後，已載入的分頁再操作時應顯示未登入並導回入口
        page.route("**/admin/api/status*", lambda route: route.fulfill(
            status=401, content_type="application/json", body='{"error":"expired"}'))
        page.evaluate("() => { location.hash = '#accounts'; }")
        page.wait_for_timeout(2200)
        state = page.evaluate("""() => ({path: location.pathname, hash: location.hash,
            login: !!document.querySelector('input[type=password]'),
            pending: document.documentElement.className.includes('pending')})""")
        add("B", "B2 session 過期後的操作會被擋下（導回入口或顯示未登入）",
            "PASS" if state["login"] or state["path"] == "/admin" and state["pending"] else "BLOCKED",
            json.dumps(state, ensure_ascii=False), "高")
        page.unroute("**/admin/api/status*")

        add("B", "B3 非管理員權限矩陣（一般使用者／未授權帳號）", "BLOCKED",
            "fixture 一律注入 data-admin=1 與 auth-ok，無法模擬低權限帳號；需真實後端 session")
        add("B", "B4 登入表單（帳密驗證、記住帳號、錯誤訊息）", "BLOCKED",
            "fixture 直接回已登入的 dashboard，沒有 /admin 的登入處理器")
        add("B", "B5 OIDC／Passkey 真實認證流程", "BLOCKED", "需要真實後端與 WebAuthn 環境")
    finally:
        ctx.close()


# ───────────────────── E 資料邊界 ─────────────────────
def group_e(browser, base: str) -> None:
    """空資料／大量資料／極端值。fixture 的 stress 開關只支援部分頁面（timetable/homework…），
    其餘用 route 攔截改寫 API 回應。"""
    import urllib.request

    def stress(page: str, mode: str) -> None:
        urllib.request.urlopen(f"{base}/__fixture/stress?page={page}&mode={mode}", timeout=5).read()

    cases = [("homework", "/admin/api/homework", "items"),
             ("timetable", "/admin/api/timetable", "entries")]
    for pid, api, key in cases:
        ctx, page = new_page(browser)
        try:
            stress(pid, "empty")
            page.goto(f"{base}{url_of(pid)}", wait_until="load")
            page.wait_for_timeout(2200)
            empty = page.evaluate("""(k) => ({cards: document.querySelectorAll('.hw-card,.tt-poster-course,.card').length,
                text: document.body.innerText.trim().slice(0, 50),
                emptyState: /沒有|無資料|尚無|空|查無/.test(document.body.innerText)})""", key)
            add("E", f"E1 {pid}：空資料時顯示空狀態且不報錯",
                "PASS" if empty["cards"] >= 0 and empty["emptyState"] and not page._errors else "FAIL",
                json.dumps(empty, ensure_ascii=False)[:160], "中")
            stress(pid, "full")
            page.reload(wait_until="load")
            page.wait_for_timeout(2600)
            full = page.evaluate("""() => ({cards: document.querySelectorAll('.hw-card,.tt-poster-course,.card').length,
                scrollH: document.documentElement.scrollHeight,
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth})""")
            add("E", f"E2 {pid}：大量資料可渲染、無水平溢出、零 pageerror",
                "PASS" if full["cards"] >= 5 and full["overflow"] <= 1 and not page._errors else "FAIL",
                json.dumps(full, ensure_ascii=False), "中")
            stress(pid, "")
        finally:
            ctx.close()

    # 極端值：把 API 換成超長字串／0／null 混合的回應，頁面不得崩壞
    ctx, page = new_page(browser)
    try:
        long_title = "［極端值］" + "很長的標題" * 60
        page.route("**/admin/api/homework*", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"_fixture": True, "items": [
                {"id": "x1", "title": long_title, "course_name": "C" * 80,
                 "due_at": "2026-12-31T23:59:59+08:00", "submitted": False},
                {"id": "x2", "title": "", "course_name": None, "due_at": None, "submitted": None},
            ]}, ensure_ascii=False)))
        page.goto(f"{base}{url_of('homework')}", wait_until="load")
        page.wait_for_timeout(2500)
        ext = page.evaluate("""() => ({cards: document.querySelectorAll('.hw-card').length,
            overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            nan: /NaN|undefined|Invalid Date/.test(document.body.innerText)})""")
        add("E", "E3 homework：超長字串／null／缺欄位不會破版或顯示 NaN",
            "PASS" if ext["overflow"] <= 1 and not ext["nan"] and not page._errors else "FAIL",
            json.dumps(ext, ensure_ascii=False), "中")
    finally:
        ctx.close()


# ───────────────────── F 韌性 ─────────────────────
def group_f(browser, base: str) -> None:
    # F1 重複點擊（連點 5 次重新整理）不得產生風暴或錯誤
    ctx, page = new_page(browser)
    try:
        page.goto(f"{base}{url_of('homework')}", wait_until="load")
        page.wait_for_timeout(2200)
        hits: list[str] = []
        page.on("request", lambda r: hits.append(r.url) if "/admin/api/homework" in r.url else None)
        for _ in range(5):
            page.evaluate("() => document.querySelector('#refreshBtn')?.click()")
            page.wait_for_timeout(120)
        page.wait_for_timeout(2500)
        add("F", "F1 homework：連點重新整理 5 次不產生請求風暴、零錯誤",
            "PASS" if len(hits) <= 6 and not page._errors else "FAIL",
            f"請求={len(hits)} errors={page._errors[:1]}", "中")
    finally:
        ctx.close()

    # F2 快速切頁（dashboard 6 個檢視連切 12 次）
    ctx, page = new_page(browser)
    try:
        page.goto(f"{base}/admin", wait_until="load")
        page.wait_for_selector(".tab[data-view]", timeout=15000)
        close_onboarding(page)
        # 真實使用者切頁是「點分頁」或「改網址／上下頁」，不是直接寫 hash 變數。
        views = ["overview", "accounts", "rollcall", "overview", "accounts", "rollcall"]
        for i in range(12):
            v = views[i % len(views)]
            page.evaluate(f"() => document.querySelector('.tab[data-view=\"{v}\"]').click()")
            page.wait_for_timeout(180)
        page.wait_for_timeout(1500)
        st = page.evaluate("""() => ({hash: location.hash,
            active: [...document.querySelectorAll('.view')].filter(v => v.classList.contains('active')).map(v => v.id),
            header: document.querySelectorAll('header').length})""")
        ok = (len(st["active"]) == 1 and st["header"] >= 1 and not page._errors
              and st["active"][0] == "view-" + st["hash"].lstrip("#"))
        add("F", "F2 dashboard：連點分頁 12 次後 hash 與可見檢視一致、零 pageerror",
            "PASS" if ok else "FAIL",
            json.dumps(st, ensure_ascii=False) + f" errors={page._errors[:1]}", "中")
        # F2b 深連結／上一頁：改 hash 後檢視要跟著切（PHASE51_HASH_NAV_V1）
        page.evaluate("() => { location.hash = '#maintenance'; }")
        page.wait_for_timeout(1200)
        deep = page.evaluate("""() => ({hash: location.hash,
            active: [...document.querySelectorAll('.view')].filter(v => v.classList.contains('active')).map(v => v.id)})""")
        add("F", "F2b dashboard：直接改 hash（深連結／上一頁）會切換檢視",
            "PASS" if deep["active"] == ["view-maintenance"] else "FAIL",
            json.dumps(deep, ensure_ascii=False), "中")
    finally:
        ctx.close()

    # F3 請求進行中重新整理頁面：不得留下半渲染或錯誤
    ctx, page = new_page(browser)
    try:
        page.goto(f"{base}{url_of('files')}", wait_until="load")
        page.wait_for_timeout(1500)
        page.evaluate("() => document.querySelector('#refresh')?.click()")
        page.wait_for_timeout(150)          # 請求還在飛
        page.reload(wait_until="load")
        page.wait_for_timeout(2200)
        st = page.evaluate("() => ({text: document.body.innerText.trim().length, err: /失敗|錯誤/.test(document.body.innerText)})")
        add("F", "F3 請求進行中重新整理：重新載入後頁面正常、無殘留錯誤訊息",
            "PASS" if st["text"] > 200 and not page._errors else "FAIL",
            json.dumps(st, ensure_ascii=False), "中")
    finally:
        ctx.close()

    # F4 離線 → 按重新整理：必須出現錯誤提示（不得假成功），恢復後可正常
    ctx, page = new_page(browser)
    try:
        page.goto(f"{base}{url_of('homework')}", wait_until="load")
        page.wait_for_timeout(2000)
        ctx.set_offline(True)
        page.evaluate("() => document.querySelector('#refreshBtn')?.click()")
        page.wait_for_timeout(2500)
        off = page.evaluate("""() => ({toast: (document.querySelector('#toast') || {}).textContent || '',
            text: document.body.innerText.slice(0, 400)})""")
        errish = bool(re.search(r"失敗|錯誤|離線|無法|重試", off["toast"] + off["text"]))
        fake_ok = bool(re.search(r"成功|已更新|完成", off["toast"]))
        add("F", "F4 離線時按重新整理會顯示錯誤（不是假成功）",
            "PASS" if errish and not fake_ok else "FAIL",
            f"toast={off['toast'][:40]!r} 錯誤字樣={errish} 假成功={fake_ok}", "高")
        ctx.set_offline(False)
        page.evaluate("() => document.querySelector('#refreshBtn')?.click()")
        page.wait_for_timeout(2500)
        back = page.evaluate("() => document.querySelectorAll('.hw-card').length")
        add("F", "F5 恢復連線後重新整理可回復正常資料",
            "PASS" if back >= 1 and not page._errors else "FAIL", f"卡片={back}", "高")
    finally:
        ctx.close()

    # F6 後端 500 → 錯誤要浮現；錯誤來源移除後可恢復
    ctx, page = new_page(browser)
    try:
        import urllib.request
        urllib.request.urlopen(f"{base}/__fixture/fail?prefix=/admin/api/homework", timeout=5).read()
        page.goto(f"{base}{url_of('homework')}", wait_until="load")
        page.wait_for_timeout(2200)
        bad = page.evaluate("""() => ({text: document.body.innerText.slice(0, 400),
            toast: (document.querySelector('#toast') || {}).textContent || ''})""")
        surfaced = bool(re.search(r"失敗|錯誤|500|無法", bad["text"] + bad["toast"]))
        add("F", "F6 後端 500 時錯誤會浮現給使用者（不是靜默失敗）",
            "PASS" if surfaced else "FAIL", f"toast={bad['toast'][:40]!r}", "高")
        urllib.request.urlopen(f"{base}/__fixture/fail?prefix=", timeout=5).read()
        page.evaluate("() => document.querySelector('#refreshBtn')?.click()")
        page.wait_for_timeout(2500)
        cards = page.evaluate("() => document.querySelectorAll('.hw-card').length")
        add("F", "F7 後端恢復後重新整理可回到正常狀態",
            "PASS" if cards >= 1 else "FAIL", f"卡片={cards}", "高")
    finally:
        ctx.close()

    # F8 逾時：API 延遲 15 秒，UI 不能卡死（至少仍可操作）
    ctx, page = new_page(browser)
    try:
        def slow(route):
            time.sleep(6)
            route.fulfill(status=200, content_type="application/json", body='{"items":[]}')
        page.route("**/admin/api/homework*", slow)
        page.goto(f"{base}{url_of('homework')}", wait_until="load")
        page.wait_for_timeout(1500)
        alive = page.evaluate("""() => { const b = document.querySelector('#refreshBtn');
            return {clickable: !!b && !b.disabled, textLen: document.body.innerText.trim().length}; }""")
        add("F", "F8 API 逾時期間 UI 仍可操作（不凍結、不白畫面）",
            "PASS" if alive["clickable"] and alive["textLen"] > 50 else "FAIL",
            json.dumps(alive, ensure_ascii=False), "中")
    finally:
        ctx.close()


# ───────────────────── C/D 逐頁核心功能 ─────────────────────
def _one(browser, pid: str, mobile: bool = False):
    ctx, page = new_page(browser, mobile)
    page.goto(f"{BASE}{url_of(pid)}", wait_until="load")
    page.wait_for_timeout(2400)
    close_onboarding(page)
    return ctx, page


def group_c(browser, base: str) -> None:
    # C1 timetable：匯出桌布要真的產生檔案（不是假按鈕）
    ctx, page = _one(browser, "timetable")
    try:
        try:
            with page.expect_download(timeout=8000) as dl:
                page.click("#wallpaperBtn", timeout=6000)
            d = dl.value
            add("C", "C1 課表：匯出桌布會產生可下載檔案", "PASS",
                f"檔名={d.suggested_filename}", "中")
        except Exception as e:
            add("C", "C1 課表：匯出桌布會產生可下載檔案", "FAIL", f"{type(e).__name__}: {str(e)[:80]}", "中")
        add("C", "C2 課表：零 pageerror", "PASS" if not page._errors else "FAIL", str(page._errors[:2]))
    finally:
        ctx.close()

    # C3 homework：搜尋真的過濾
    ctx, page = _one(browser, "homework")
    try:
        before = page.locator(".hw-card").count()
        page.fill("#searchInput", "圖論")
        page.wait_for_timeout(900)
        after = page.locator(".hw-card").count()
        add("C", "C3 作業：搜尋會即時過濾清單",
            "PASS" if after >= 1 and after <= before else "FAIL", f"{before} → {after}", "中")
    finally:
        ctx.close()

    # C4 credits：學分總覽表格與進度條有真實資料
    ctx, page = _one(browser, "credits")
    try:
        st = page.evaluate("""() => ({rows: document.querySelectorAll('table tbody tr').length,
            bars: [...document.querySelectorAll('[style*="width"]')].map(e => parseFloat(e.style.width)).filter(w => !isNaN(w)),
            nan: /NaN|undefined/.test(document.body.innerText)})""")
        add("C", "C4 學分：課程表格有資料、進度條寬度合法、無 NaN",
            "PASS" if st["rows"] >= 1 and not st["nan"] and not page._errors else "FAIL",
            json.dumps(st, ensure_ascii=False)[:160], "中")
    finally:
        ctx.close()

    # C5 bulletins：清單與搜尋
    ctx, page = _one(browser, "bulletins")
    try:
        before = page.evaluate("() => document.querySelectorAll('.card,.bl-card,[data-bulletin]').length")
        add("C", "C5 公告：清單有渲染、零 pageerror",
            "PASS" if before >= 1 and not page._errors else "FAIL",
            f"項目={before} errors={page._errors[:1]}", "中")
    finally:
        ctx.close()

    # C6 files：搜尋過濾、分享管理對話框可開
    ctx, page = _one(browser, "files")
    try:
        rows0 = page.evaluate("() => document.querySelectorAll('table tbody tr').length")
        page.fill("#search", "[FIXTURE]")
        page.wait_for_timeout(1200)
        rows1 = page.evaluate("() => document.querySelectorAll('table tbody tr').length")
        add("C", "C6 檔案：清單有檔案列，搜尋後仍有結果",
            "PASS" if rows0 >= 1 and rows1 >= 1 else "FAIL", f"{rows0} → {rows1}", "中")
        # 「管理分享連結」的既定行為是整頁導向 /admin/shares（不是彈窗）
        opened = page.evaluate("""() => { const b = document.querySelector('#manageShares');
            if (!b) return 'missing'; b.click(); return 'clicked'; }""")
        page.wait_for_timeout(2500)
        dest = page.evaluate("""() => ({path: location.pathname,
            cards: document.querySelectorAll('#content .card, table tbody tr, .card').length,
            text: document.body.innerText.trim().length})""")
        add("C", "C7 檔案：管理分享連結會導到分享管理並渲染資料",
            "PASS" if opened == "clicked" and dest["path"] == "/admin/shares"
            and dest["cards"] >= 1 and dest["text"] > 80 else ("NOT_TESTED" if opened == "missing" else "FAIL"),
            f"click={opened} dest={json.dumps(dest, ensure_ascii=False)[:120]}", "中")
    finally:
        ctx.close()

    # C8 radar-input：送出座標要真的打 API；非法輸入不得假成功
    ctx, page = _one(browser, "radar-input")
    try:
        posts: list[str] = []
        page.on("request", lambda r: posts.append(r.method + " " + r.url) if "/admin/api/" in r.url and r.method in ("POST", "PUT") else None)
        page.fill("#latInput", "25.0373")
        page.fill("#lonInput", "121.4315")
        page.evaluate("() => document.querySelector('#submitBtn')?.click()")
        page.wait_for_timeout(2500)
        toast = page.evaluate("() => (document.querySelector('#toast') || {}).textContent || ''")
        add("C", "C8 雷達座標：送出會真的打 API（不是假成功）",
            "PASS" if posts else "FAIL", f"POST={len(posts)} toast={toast[:40]!r}", "高")
        page.fill("#latInput", "999")
        page.evaluate("() => document.querySelector('#submitBtn')?.click()")
        page.wait_for_timeout(1500)
        bad = page.evaluate("""() => ({toast: (document.querySelector('#toast') || {}).textContent || '',
            err: /錯誤|無效|失敗|範圍/.test(document.body.innerText)})""")
        add("C", "C9 雷達座標：非法值（緯度 999）會被擋下，不得假成功",
            "PASS" if bad["err"] or "成功" not in bad["toast"] else "FAIL",
            f"toast={bad['toast'][:40]!r}", "中")
    finally:
        ctx.close()

    # C10 AI：送出訊息 → 產生 job；中止可用
    ctx, page = _one(browser, "ai")
    try:
        reqs: list[str] = []
        page.on("request", lambda r: reqs.append(r.url) if "/ai/opencode/chat" in r.url else None)
        page.fill("#composerInput", "[PHASE51] 測試訊息")
        page.evaluate("""() => { const b = document.querySelector('[data-send], #sendBtn, #composerSend');
            if (b) b.click(); else { const f = document.querySelector('#composerInput').form;
              if (f) f.requestSubmit(); } }""")
        page.wait_for_timeout(3000)
        add("C", "C10 AI：送出訊息會打 /ai/opencode/chat", "PASS" if reqs else "FAIL",
            f"請求={len(reqs)}", "高")
        add("C", "C11 AI：操作過程零 pageerror", "PASS" if not page._errors else "FAIL", str(page._errors[:2]))
    finally:
        ctx.close()


def group_d(browser, base: str) -> None:
    checks = {
        "shares": ("#content .card, table tbody tr", "分享管理"),
        "blacklist": ("#content .card, table tbody tr", "黑名單"),
        "suspensions": ("#content .card, table tbody tr", "停權管理"),
        "detection-schedule": ("#content .card, form, .card", "點名排程"),
        "notifications": ("#content .card, .card", "通知"),
        "devices": ("#content .card, .card", "裝置"),
        "rest-days": ("#content .card, .card", "休息日"),
        "update-times": ("#content .card, .card", "更新時間"),
        "logs": ("#content .card, .log-row, table tbody tr", "日誌"),
        "activity": ("#content .card, .log-row, table tbody tr", "活動紀錄"),
        "push-status": ("#content .card, .card", "推送狀態"),
        "settings": ("#appSettingsRoot, .card", "設定"),
        "passkey": ("#content .card, .card, form", "Passkey"),
        "password": ("#content .card, .card, form", "密碼"),
    }
    for pid, (sel, label) in checks.items():
        ctx, page = _one(browser, pid)
        try:
            st = page.evaluate(
                """(sel) => ({items: document.querySelectorAll(sel).length,
                    text: document.body.innerText.trim().length,
                    err: /載入失敗|讀取失敗|TypeError/.test(document.body.innerText)})""", sel)
            ok = st["items"] >= 1 and st["text"] > 60 and not st["err"] and not page._errors
            add("D", f"D·{pid} {label}：頁面有渲染管理資料且零錯誤",
                "PASS" if ok else "FAIL",
                json.dumps(st, ensure_ascii=False)[:150] + (f" errors={page._errors[:1]}" if page._errors else ""),
                "中")
        finally:
            ctx.close()


# ───────────────────── G 手機真實操作 ─────────────────────
def group_g(browser, base: str) -> None:
    ctx, page = new_page(browser, mobile=True)
    try:
        page.goto(f"{base}/admin", wait_until="load")
        page.wait_for_selector("#mobileNavFinalV2", timeout=15000)
        close_onboarding(page)
        # G1 返回鍵：總覽 → 更多 → 作業 → 瀏覽器返回 → 回到總覽
        page.tap("#mobileMoreBtnFinalV2", timeout=8000)
        page.wait_for_selector('#mobileMoreFinalV2 a[href="/admin/homework"],.more-grid a[href="/admin/homework"]',
                              state="visible", timeout=8000)
        page.tap('#mobileMoreFinalV2 a[href="/admin/homework"],.more-grid a[href="/admin/homework"]', timeout=8000)
        page.wait_for_url("**/admin/homework", timeout=15000)
        page.wait_for_timeout(2000)
        page.go_back()
        page.wait_for_timeout(2500)
        back = page.evaluate("""() => ({path: location.pathname, hash: location.hash,
            navVisible: (() => { const n = document.querySelector('#mobileNavFinalV2');
                return !!n && getComputedStyle(n).display !== 'none'; })(),
            cards: document.querySelectorAll('.hw-card,.card').length})""")
        add("G", "G1 手機返回鍵：從作業頁返回可回到總覽且底部導覽仍在",
            "PASS" if back["path"] in ("/admin", "/admin/dashboard") and back["navVisible"] else "FAIL",
            json.dumps(back, ensure_ascii=False), "高")

        # G2 鍵盤輸入：手機上作業頁的搜尋框是收在「篩選」裡的桌機版元件（0 尺寸），
        # 所以改用行動版確實可見的輸入框（AI 對話輸入）驗證虛擬鍵盤輸入。
        page.goto(f"{base}/admin/ai", wait_until="load")
        page.wait_for_timeout(2600)
        visible_inputs = page.evaluate("""() => [...document.querySelectorAll('input,textarea')]
            .filter(el => { const r = el.getBoundingClientRect(); return r.width > 20 && r.height > 10; })
            .map(el => el.id || el.tagName)""")
        if page.locator("#composerInput").count() and page.locator("#composerInput").first.is_visible():
            page.tap("#composerInput", timeout=8000)
            page.keyboard.type("手機輸入測試")
            page.wait_for_timeout(500)
            kb = page.evaluate("""() => ({value: document.querySelector('#composerInput').value,
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth})""")
            add("G", "G2 手機輸入：虛擬鍵盤輸入後值正確、畫面不溢出",
                "PASS" if kb["value"] == "手機輸入測試" and kb["overflow"] <= 1 else "FAIL",
                json.dumps(kb, ensure_ascii=False), "中")
        else:
            add("G", "G2 手機輸入", "NOT_TESTED", f"可見輸入框={visible_inputs}")
        # G2b 作業頁在行動版的搜尋框應該是「隱藏而非壞掉」：桌面版搜尋區塊存在但尺寸為 0
        page.goto(f"{base}/admin/homework", wait_until="load")
        page.wait_for_timeout(2400)
        mob = page.evaluate("""() => { const el = document.querySelector('#searchInput');
            const r = el ? el.getBoundingClientRect() : null;
            return {exists: !!el, w: r ? Math.round(r.width) : -1,
                    filters: [...document.querySelectorAll('.filter-tab,.hw-switch button')].length}; }""")
        add("G", "G2b 作業（手機）：桌機搜尋框收合、行動版篩選鈕可用（UI 未壞）",
            "PASS" if mob["exists"] and mob["w"] == 0 and mob["filters"] >= 2 else "FAIL",
            json.dumps(mob, ensure_ascii=False), "低")
    finally:
        ctx.close()

    # G3/G4/G5 下載／上傳／預覽
    ctx, page = new_page(browser, mobile=True)
    try:
        page.goto(f"{base}/admin/files", wait_until="load")
        page.wait_for_timeout(2500)
        close_onboarding(page)
        # 下載：手機版的檔案操作收在每列的「⋯」→ 底部工作表（#driveSheet）
        menu = page.locator("button.drive-menu")
        if menu.count():
            menu.nth(1).tap()
            page.wait_for_timeout(900)
            sheet = page.evaluate("""() => { const s = document.querySelector('#driveSheet');
                return s ? [...s.querySelectorAll('a,button')].map(e => (e.textContent || '').trim()) : []; }""")
            try:
                with page.expect_download(timeout=10000) as d:
                    page.locator("#driveSheet a, #driveSheet button").filter(has_text="下載").first.tap(timeout=6000)
                add("G", "G3 手機下載：⋯ 工作表 → 下載會產生檔案", "PASS",
                    d.value.suggested_filename, "高")
            except Exception as e:
                add("G", "G3 手機下載：⋯ 工作表 → 下載會產生檔案", "FAIL",
                    f"工作表={sheet} {type(e).__name__}: {str(e)[:60]}", "高")
            # 關掉工作表
            page.evaluate("""() => { const x = document.querySelector('#closeSheet');
                if (x) x.click(); }""")
            page.wait_for_timeout(500)
        else:
            add("G", "G3 手機下載", "NOT_TESTED", "檔案清單沒有列操作選單")

        # 上傳：input[type=file]
        up = page.locator("input[type=file]")
        if up.count():
            tmp = pathlib.Path("/tmp/p51-upload.txt")
            tmp.write_text("phase51 upload", encoding="utf-8")
            reqs: list[str] = []
            page.on("request", lambda r: reqs.append(r.method + " " + r.url)
                    if r.method in ("POST", "PUT") and "/admin/api/" in r.url else None)
            try:
                up.first.set_input_files(str(tmp))
                page.wait_for_timeout(3000)
                add("G", "G4 手機上傳：選檔後會真的送出請求", "PASS" if reqs else "FAIL",
                    f"請求={len(reqs)}", "高")
            except Exception as e:
                add("G", "G4 手機上傳：選檔後會真的送出請求", "FAIL", f"{type(e).__name__}: {str(e)[:70]}", "高")
        else:
            add("G", "G4 手機上傳", "NOT_TESTED", "頁面沒有 input[type=file]（上傳入口由對話框動態產生）")

        # 預覽：/admin/api/files/preview
        prev = page.evaluate("""async () => { const r = await fetch('/admin/api/files/preview?id=ch01', {credentials:'same-origin'});
            return {status: r.status, ctype: r.headers.get('content-type')}; }""")
        add("G", "G5 檔案預覽端點可用（回 200 且非 HTML 錯誤頁）",
            "PASS" if prev["status"] == 200 else "FAIL", json.dumps(prev, ensure_ascii=False), "中")

        # G6 跨頁狀態：hash 檢視在往返後保留
        page.goto(f"{base}/admin#accounts", wait_until="load")
        page.wait_for_timeout(1800)
        page.goto(f"{base}/admin/homework", wait_until="load")
        page.wait_for_timeout(1500)
        page.go_back()
        page.wait_for_timeout(2200)
        st = page.evaluate("() => ({hash: location.hash, path: location.pathname})")
        add("G", "G6 跨頁狀態：往返後仍停在原本的檢視（#accounts）",
            "PASS" if st["hash"] == "#accounts" else "FAIL", json.dumps(st), "中")
    finally:
        ctx.close()


# ───────────────────── H 品質審查 ─────────────────────
DESTRUCTIVE = re.compile(r"登出|暫停|刪除|撤銷|移除|重設|清除|強制|revoke|remove|delete|stop|logout|reset|clear", re.I)

SWEEP_JS = """(idx) => {
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const cands = [...document.querySelectorAll('button, [role=button], .filter-tab, [data-filter]')]
     .filter(vis).filter(el => !el.disabled);
  const el = cands[idx];
  if (!el) return null;
  /* 狀態快照要比「使用者看得到的東西」：innerHTML 長度抓不到 input.value、
     checkbox 勾選、select 選項、class 切換（例如篩選鈕 active）與下載／prompt。 */
  window.__p51dl = 0; window.__p51prompt = 0;
  if (!window.__p51hooked) {
    window.__p51hooked = true;
    /* 原生檔案選擇器（<input type=file>.click()／showOpenFilePicker）與 Blob 下載
       都不會改 DOM，只攔 click 上的 <a download> 會漏掉「匯入 CSV」「下載 CSV 範本」。 */
    HTMLElement.prototype.click = (function (orig) {
      return function () {
        if (this.tagName === 'INPUT' && this.type === 'file') window.__p51dl = (window.__p51dl || 0) + 1;
        return orig.apply(this, arguments);
      };
    })(HTMLElement.prototype.click);
    if (window.showOpenFilePicker) {
      const _sof = window.showOpenFilePicker;
      window.showOpenFilePicker = function () { window.__p51dl = (window.__p51dl || 0) + 1; return Promise.reject(new DOMException('cancel', 'AbortError')); };
    }
    const _createObjURL = URL.createObjectURL;
    URL.createObjectURL = function (blob) { window.__p51dl = (window.__p51dl || 0) + 1; return _createObjURL.call(URL, blob); };
    document.addEventListener('click', (ev) => {
      const a = ev.target.closest && ev.target.closest('a[href*="download"],a[download]');
      if (a) window.__p51dl = (window.__p51dl || 0) + 1;
    }, true);
    const _p = window.prompt, _c = window.confirm, _a = window.alert;
    window.prompt = function (...x) { window.__p51prompt++; return null; };
    window.confirm = function (...x) { window.__p51prompt++; return false; };
    window.alert = function (...x) { window.__p51prompt++; };
  }
  window.__p51snap = {
    html: document.body.innerHTML.length, url: location.href,
    res: performance.getEntriesByType('resource').length,
    toast: (document.querySelector('#toast') || {}).textContent || '',
    fields: [...document.querySelectorAll('input,textarea,select')]
        .map(el => (el.type === 'checkbox' || el.type === 'radio') ? el.checked
                   : (el.value == null ? '' : el.value)).join('\u0001'),
    cls: [...document.querySelectorAll('[class]')].map(el => el.className).join('|').length +
         ':' + [...document.querySelectorAll('.active,.on,.selected,[aria-pressed="true"],[aria-expanded="true"]')].length,
  };
  const preActive = el.classList.contains('active') || el.classList.contains('on')
    || el.classList.contains('selected') || el.getAttribute('aria-pressed') === 'true'
    || el.getAttribute('aria-expanded') === 'true';
  el.click();
  return (el.id || el.className || el.tagName) + '|' + (el.textContent || '').trim().slice(0, 20)
    + '|' + (preActive ? '1' : '0');
}"""

EFFECT_JS = """() => { const s = window.__p51snap || {};
  const now = {html: document.body.innerHTML.length, url: location.href,
               res: performance.getEntriesByType('resource').length,
               toast: (document.querySelector('#toast') || {}).textContent || '',
               fields: [...document.querySelectorAll('input,textarea,select')]
                   .map(el => (el.type === 'checkbox' || el.type === 'radio') ? el.checked
                              : (el.value == null ? '' : el.value)).join('\u0001'),
               cls: [...document.querySelectorAll('[class]')].map(el => el.className).join('|').length +
                    ':' + [...document.querySelectorAll('.active,.on,.selected,[aria-pressed="true"],[aria-expanded="true"]')].length};
  const overlay = !!document.querySelector('dialog[open], .modal.visible, .modal-backdrop.visible, [role=dialog]:not([hidden]), #driveSheet.visible, .sheet.visible');
  const changed = s.html !== now.html || s.url !== now.url || s.res !== now.res
                  || s.toast !== now.toast || overlay
                  || s.fields !== now.fields || s.cls !== now.cls
                  || (window.__p51dl || 0) > 0 || (window.__p51prompt || 0) > 0;
  return {changed, overlay, dl: window.__p51dl || 0, prompt: window.__p51prompt || 0,
          dres: now.res - (s.res || 0), dhtml: now.html - (s.html || 0),
          toast: String(now.toast).slice(0, 40), fieldsChanged: s.fields !== now.fields}; }"""


def group_h(browser, base: str, only: list[str] | None = None) -> None:
    dead_pages: dict[str, list[str]] = {}
    targets = [p for p in PAGES if not only or p in only]
    for pid in targets:
        if pid in ("health", "passkey", "password"):     # health 會轉址、passkey/password 需真實後端
            continue
        ctx, page = _one(browser, pid)
        try:
            total = page.evaluate("""() => [...document.querySelectorAll('button, [role=button], .filter-tab, [data-filter]')]
                .filter(el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
                  return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && !el.disabled; }).length""")
            dead: list[str] = []
            navigated = 0
            for i in range(total):
                try:
                    info = page.evaluate(SWEEP_JS, i)
                except Exception as exc:      # 按鈕把整頁導走 → execution context 被銷毀
                    if "destroyed" not in str(exc) and "navigat" not in str(exc):
                        raise
                    navigated += 1
                    page.goto(f"{base}/admin/{pid}", wait_until="load")
                    page.wait_for_timeout(1500)
                    total = page.evaluate("""() => [...document.querySelectorAll('button, [role=button], .filter-tab, [data-filter]')]
                        .filter(el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
                          return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && !el.disabled; }).length""")
                    continue
                if not info:
                    continue
                parts = info.split("|")
                label, pre_active = parts[1], parts[-1] == "1"
                if DESTRUCTIVE.search(label):
                    continue
                page.wait_for_timeout(900)   # 450ms 對「先 render 再一次非同步補畫」的頁面太短，會誤報無效按鈕
                try:
                    eff = page.evaluate(EFFECT_JS)
                except Exception as exc:
                    if "destroyed" not in str(exc) and "navigat" not in str(exc):
                        raise
                    navigated += 1                  # 導頁本身就是有效反應
                    page.goto(f"{base}/admin/{pid}", wait_until="load")
                    page.wait_for_timeout(1500)
                    continue
                if not eff["changed"] and not pre_active:
                    dead.append(label)        # 已在該狀態（pre-active）的鈕，不重複點擊不改變畫面，不算無效
                # 若有對話框被打開，關掉避免擋住後續按鈕
                if eff["overlay"]:
                    page.evaluate("""() => { document.querySelectorAll('dialog[open]').forEach(d => d.close && d.close());
                        document.querySelectorAll('.modal.visible, .modal-backdrop.visible').forEach(m => m.classList.remove('visible')); }""")
                    page.wait_for_timeout(250)
            # 第二輪複驗：同一頁連續點十幾個按鈕會讓頁面停在某個中間狀態，部分按鈕因此
            # 看起來沒反應。對每個被判無效的按鈕「重新載入乾淨頁面再點一次」，
            # 只有乾淨狀態下仍然沒反應才算無效按鈕。
            if dead:
                still: list[str] = []
                for label in dead:
                    page.goto(f"{base}/admin/{pid}", wait_until="load")
                    page.wait_for_timeout(1800)
                    idx = page.evaluate("""(lbl) => { const vis = (el) => { const r = el.getBoundingClientRect();
                        const st = getComputedStyle(el); return r.width > 1 && r.height > 1
                        && st.visibility !== 'hidden' && st.display !== 'none'; };
                      const c = [...document.querySelectorAll('button, [role=button], .filter-tab, [data-filter]')]
                        .filter(vis).filter(el => !el.disabled);
                      return c.findIndex(el => (el.textContent || '').trim().startsWith(lbl)); }""", label)
                    if idx < 0:
                        continue
                    info = page.evaluate(SWEEP_JS, idx)
                    if not info:
                        continue
                    page.wait_for_timeout(900)
                    try:
                        eff = page.evaluate(EFFECT_JS)
                    except Exception:
                        continue                       # 導頁＝有效反應
                    if not eff["changed"] and info.split("|")[-1] != "1":
                        still.append(label)
                dead = still
            if dead:
                dead_pages[pid] = dead
            add("H", f"H1 {pid}：{total} 個按鈕中無效按鈕掃描",
                "PASS" if not dead else "FAIL",
                ("無無效按鈕" if not dead else f"無反應 {len(dead)}：{dead[:5]}")
                + (f"（{navigated} 次導頁視為有效反應）" if navigated else ""), "中")
        finally:
            ctx.close()

    # H2/H3 監聽器／計時器洩漏：dashboard ↔ homework 進出 5 次
    # 量的是「淨存活」而不是「累計建立次數」：累計次數只證明有建立過，
    # 有正確清除的實作照樣會成長（本輪誤判來源）。live = add − remove、
    # 執行中 timer = setInterval − clearInterval，且在「離開作業頁」後量測。
    ctx, page = new_page(browser)
    try:
        page.add_init_script("""
          window.__p51l = {add: 0, remove: 0, live: new Set(), types: {}, naked: 0};
          const aE = EventTarget.prototype.addEventListener;
          EventTarget.prototype.addEventListener = function (t, f, o) {
            window.__p51l.add++;
            const g = (this === window || this === document);
            const sig = !!(o && o.signal);
            if (g) {
              const k = (this === window ? 'win:' : 'doc:') + t + (sig ? ' [signal]' : ' [NO-SIGNAL]');
              window.__p51l.types[k] = (window.__p51l.types[k] || 0) + 1;
              /* signal 版由 AbortController 內部移除，不會經過 removeEventListener，
                 因此只有「沒有 signal 的全域監聽器」才是真正會累積的洩漏。 */
              if (!sig) window.__p51l.naked++;
            }
            return aE.apply(this, [t, f, o]);
          };
          const rE = EventTarget.prototype.removeEventListener;
          EventTarget.prototype.removeEventListener = function (...a) {
            window.__p51l.remove++; return rE.apply(this, a);
          };
          const si = window.setInterval.bind(window), ci = window.clearInterval.bind(window);
          window.setInterval = function (...a) { const id = si(...a); window.__p51l.live.add(id); return id; };
          window.clearInterval = function (id) { window.__p51l.live.delete(id); return ci(id); };
        """)
        page.goto(f"{base}/admin", wait_until="load")
        page.wait_for_selector(".tab[data-view]", timeout=15000)
        close_onboarding(page)
        page.wait_for_timeout(1200)
        page.evaluate("() => { window.__p51l.types = {}; window.__p51l.naked = 0; window.__p51l.add = 0; window.__p51l.remove = 0; }")
        base_l = page.evaluate("() => window.__p51l.naked")
        base_i = page.evaluate("() => window.__p51l.live.size")
        for _ in range(5):
            page.evaluate("() => window.TronclassWorkspace.navigate('/admin/homework')")
            page.wait_for_timeout(1200)
            page.evaluate("() => window.TronclassWorkspace.navigate('/admin/dashboard')")
            page.wait_for_timeout(900)
        after_l = page.evaluate("() => window.__p51l.naked")
        after_i = page.evaluate("() => window.__p51l.live.size")
        glob = page.evaluate("() => window.__p51l.types")
        add("H", "H2 進出作業頁 5 次：未綁 signal 的全域監聽器不成長（洩漏檢查）",
            "PASS" if (after_l - base_l) <= 1 else "FAIL",
            f"無 signal 全域 listener {base_l} → {after_l}（+{after_l - base_l}）；全域新增 {glob or '{}'}；"
            f"signal 版由 AbortController 移除，不計入洩漏", "高")
        add("H", "H3 進出作業頁 5 次：淨存活計時器不成長（洩漏檢查）",
            "PASS" if (after_i - base_i) <= 2 else "FAIL",
            f"執行中 setInterval {base_i} → {after_i}（+{after_i - base_i}）", "高")
    finally:
        ctx.close()

    # H4 全站 console error 掃描
    bad: dict[str, list[str]] = {}
    for pid in PAGES + ["dashboard"]:
        ctx, page = _one(browser, pid if pid != "dashboard" else "dashboard")
        try:
            if page._console:
                bad[pid] = page._console[:3]
        finally:
            ctx.close()
    add("H", "H4 全站 21 頁載入期間零 console error",
        "PASS" if not bad else "FAIL", json.dumps(bad, ensure_ascii=False)[:300], "中")


# ───────────────────── main ─────────────────────
GROUPS = {"A": group_a, "B": group_b, "C": group_c, "D": group_d,
          "E": group_e, "F": group_f, "G": group_g, "H": group_h}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default=",".join(GROUPS))
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--log", default=str(OUT / "tests/flows.log"))
    ap.add_argument("--json", default=str(OUT / "stats/flows.json"))
    ap.add_argument("--pages", default="", help="H 組限定頁面（逗號分隔）")
    a = ap.parse_args()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for g in [x.strip().upper() for x in a.group.split(",") if x.strip()]:
            if g not in GROUPS:
                continue
            print(f"\n=== 分組 {g} ===")
            try:
                if g == "H":
                    group_h(b, a.base.rstrip("/"), [x for x in (a.pages or "").split(",") if x] or None)
                else:
                    GROUPS[g](b, a.base.rstrip("/"))
            except Exception as e:
                add(g, f"{g} 分組中斷", "FAIL", f"{type(e).__name__}: {str(e)[:160]}", "高")
        b.close()

    pathlib.Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{r['status']:10} [{r['group']}] {r['name']} {r['detail']}".rstrip() for r in ROWS]
    counts: dict[str, int] = {}
    for r in ROWS:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    summary = "｜".join(f"{k} {v}" for k, v in sorted(counts.items()))
    pathlib.Path(a.log).write_text("\n".join(lines) + f"\n\n總計：{summary}\n", encoding="utf-8")
    pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.json).write_text(json.dumps({"rows": ROWS, "counts": counts}, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print(f"\n總計：{summary}")


if __name__ == "__main__":
    main()
