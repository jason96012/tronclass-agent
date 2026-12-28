#!/usr/bin/env python3
"""Phase 4.2.1 稽核：雷達點名／雷達輸入的狀態、模式、輪詢與閃爍。

檢查項目
--------
1. 七種狀態（正常／等待／偵測中／成功／失敗／無資料／網路異常）在兩頁的呈現，
   而且任何狀態下都不得出現 undefined／null／NaN。
2. standalone（直接開頁）與 shell（外掛載）兩種模式：無破版（無水平溢出）、
   無重複返回、主要操作可點擊。
3. 輪詢重繪：不會重播進場動畫（閃爍）、不會重複建立計時器、狀態不會消失。

用法：
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/radar_421_audit.py
"""
from __future__ import annotations

import json
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8790"
BAD_WORDS = ("undefined", "null", "NaN")

OK = 0
FAIL = 0
LINES: list[str] = []


def check(name: str, cond: bool, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        LINES.append(f"PASS {name} {detail}")
    else:
        FAIL += 1
        LINES.append(f"FAIL {name} {detail}")


def badge_words(text: str) -> list[str]:
    return [w for w in BAD_WORDS if w in text]


# ── 測試資料變體（只影響攔截到的回應，不動伺服器）──────────────────────────
BASE_RADAR = {
    "_fixture": True, "ok": True, "monitoring": True,
    "providers": ["[FIXTURE] 台灣科技大學"], "provider": "[FIXTURE] 台灣科技大學",
    "summary": {"total": 2, "success": 1, "failed": 1, "days": 90, "last_success_at": 1767223800},
    "accounts": [
        {"account_id": "demo-account-a", "status": "ok",
         "last": {"user_name": "[FIXTURE] 王小明", "success": True, "course_name": "[FIXTURE] 演算法",
                  "timestamp": 1767223800, "result": "座標 (25.037300, 121.431500)"}},
        {"account_id": "demo-account-b", "status": "ok",
         "last": {"user_name": "[FIXTURE] 陳美玲", "success": False, "course_name": "[FIXTURE] 資料結構",
                  "timestamp": 1767222000, "result": "所有座標均失敗（嘗試 3 個座標，最後距離 42.17m）"}},
    ],
    "history": [
        {"timestamp": 1767223800, "course_name": "[FIXTURE] 演算法", "user_name": "[FIXTURE] 王小明",
         "account_id": "demo-account-a", "rollcall_id": 4821, "success": True,
         "result": "座標 (25.037300, 121.431500)"},
        {"timestamp": 1767222000, "course_name": "[FIXTURE] 資料結構", "user_name": "[FIXTURE] 陳美玲",
         "account_id": "demo-account-b", "rollcall_id": 4820, "success": False,
         "result": "所有座標均失敗（嘗試 3 個座標，最後距離 42.17m）"},
    ],
    "config": {"coords": [[25.0373, 121.4315]], "effective_coords": [[25.0373, 121.4315]],
               "source": "panel", "accuracy": 30, "altitude": 12, "max_coords": 20,
               "device_location": [25.0330, 121.5654], "device_label": "[FIXTURE] 手機定位",
               "use_device_location": False, "updated_at": 1767220000},
}

BASE_INPUT = {
    "_fixture": True, "ok": True, "provider": "[FIXTURE] 台灣科技大學",
    "providers": ["[FIXTURE] 台灣科技大學"], "lat": 25.0373, "lon": 121.4315,
    "source": "config.toml", "known_coords": [[25.0373, 121.4315]],
    "effective_coords": [[25.0373, 121.4315]],
    "live": [], "history": [],
}

RADAR_STATES = {
    "正常": BASE_RADAR,
    "等待": {**BASE_RADAR, "accounts": [
        {"account_id": "demo-account-a", "status": "ok", "last": None}]},
    "偵測中": {**BASE_RADAR, "monitoring": True},
    "成功": {**BASE_RADAR,
             "summary": {"total": 2, "success": 2, "failed": 0, "days": 90, "last_success_at": 1767223800},
             "accounts": [{"account_id": "demo-account-a", "status": "ok",
                           "last": {"user_name": "[FIXTURE] 王小明", "success": True,
                                    "course_name": "[FIXTURE] 演算法", "timestamp": 1767223800,
                                    "result": "座標 (25.037300, 121.431500)"}}],
             "history": [BASE_RADAR["history"][0]]},
    "失敗": {**BASE_RADAR,
             "summary": {"total": 1, "success": 0, "failed": 1, "days": 90},
             "accounts": [{"account_id": "demo-account-b", "status": "ok",
                           "last": {"user_name": "[FIXTURE] 陳美玲", "success": False,
                                    "course_name": "[FIXTURE] 資料結構", "timestamp": 1767222000,
                                    "result": "所有座標均失敗（嘗試 3 個座標，最後距離 42.17m）"}}],
             "history": [BASE_RADAR["history"][1]]},
    "無資料": {"_fixture": True, "ok": True, "monitoring": False, "providers": [], "provider": "",
               "accounts": [], "history": [], "summary": None, "config": None},
}

LIVE_ENTRY = {
    "rollcall_id": 4821, "course_name": "[FIXTURE] 演算法", "pending_count": 3,
    "total_count": 48, "completed_count": 45, "expires_in_secs": 96,
    "submitted_point": {"latitude": 25.0373, "longitude": 121.4315, "from_device": False},
    "last_error": None,
}

INPUT_STATES = {
    "正常": {**BASE_INPUT, "live": [LIVE_ENTRY],
             "history": [{"timestamp": 1767223800, "course_name": "[FIXTURE] 演算法",
                          "rollcall_id": 4821, "latitude": 25.0373, "longitude": 121.4315,
                          "from_device": False, "delivered_count": 3, "added_to_panel": True,
                          "note": "[FIXTURE] 3 個帳號已送出"}]},
    "等待": {**BASE_INPUT, "live": [{**LIVE_ENTRY, "submitted_point": None, "pending_count": 12}]},
    "偵測中": {**BASE_INPUT, "live": [{**LIVE_ENTRY, "pending_count": 5, "expires_in_secs": 30,
                                     "last_error": None}]},
    "成功": {**BASE_INPUT, "live": [{**LIVE_ENTRY, "pending_count": 0, "completed_count": 48}]},
    "失敗": {**BASE_INPUT, "live": [{**LIVE_ENTRY, "last_error": "上一次送出逾時：等待回應 12 秒"}]},
    "無資料": {**BASE_INPUT, "live": [], "history": []},
}


def route_payload(page, kind: str, state: str):
    """把 /admin/api/radar* 換成指定狀態；state='網路異常' 時直接讓請求失敗。"""
    def handler(r):
        if state == "網路異常":
            r.abort()
            return
        body = RADAR_STATES[state] if kind == "radar" else INPUT_STATES[state]
        r.fulfill(status=200, content_type="application/json",
                  body=json.dumps(body, ensure_ascii=False))
    page.route("**/admin/api/radar**", handler)


def unmount_route(page):
    page.unroute("**/admin/api/radar**")


def mount(page, path: str):
    page.evaluate("p => window.TronclassWorkspace.navigate(p)", path)
    page.wait_for_timeout(2600)


def page_text(page):
    return page.evaluate("() => document.body.innerText")


def main() -> int:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ── 1. 七種狀態 ────────────────────────────────────────────────
        for state in list(RADAR_STATES) + ["網路異常"]:
            for kind, path in (("radar", "/admin/radar"), ("input", "/admin/radar/input")):
                ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
                pg = ctx.new_page()
                pg.add_init_script(
                    "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
                pg.goto(BASE + "/admin", wait_until="load")
                pg.wait_for_timeout(600)
                route_payload(pg, kind, state)
                mount(pg, path)
                text = page_text(pg)
                bad = badge_words(text)
                label = f"[{kind}/{state}]"
                check(f"{label} 無 undefined/null/NaN", not bad, str(bad))
                if state == "網路異常":
                    check(f"{label} 顯示讀取失敗", "讀取失敗" in text,
                          text.split("\n")[0][:40])
                else:
                    info = pg.evaluate("""() => ({
                        badgeOk: document.querySelectorAll('.badge.ok').length,
                        badgeBad: document.querySelectorAll('.badge.bad').length,
                        empty: document.querySelectorAll('.empty').length,
                        items: document.querySelectorAll('.item').length,
                        err: !![...document.querySelectorAll('.msgs')].find(m => /讀取失敗/.test(m.textContent||''))
                    })""")
                    if kind == "radar":
                        if state == "成功":
                            check(f"{label} 有成功標籤", info["badgeOk"] >= 1, str(info))
                        if state == "失敗":
                            check(f"{label} 有失敗標籤", info["badgeBad"] >= 1, str(info))
                    else:
                        # 雷達輸入頁的狀態語彙是「已點到／等待中」＋「上次結果」錯誤列，
                        # 不像雷達頁用 .badge ok/bad，所以改驗文字。
                        if state == "成功":
                            check(f"{label} 顯示已點到", "已點到" in text, "缺少「已點到」")
                        if state == "失敗":
                            check(f"{label} 顯示上次結果錯誤", "上次結果" in text, "缺少「上次結果」")
                    if state in ("無資料", "等待"):
                        check(f"{label} 有空狀態或列表", info["empty"] >= 1 or info["items"] >= 1, str(info))
                    check(f"{label} 無錯誤訊息", not info["err"], str(info["err"]))
                # 破版檢查（狀態變體下也要成立）
                ov = pg.evaluate("() => document.documentElement.scrollWidth")
                check(f"{label} 無水平溢出", ov <= 1440, str(ov))
                ctx.close()

        # ── 2. 網路異常後重試可恢復 ────────────────────────────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
        pg = ctx.new_page()
        pg.add_init_script(
            "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
        pg.goto(BASE + "/admin", wait_until="load")
        pg.wait_for_timeout(600)
        route_payload(pg, "radar", "網路異常")
        mount(pg, "/admin/radar")
        failed = "讀取失敗" in page_text(pg)
        unmount_route(pg)
        pg.click("#reloadBtn")
        pg.wait_for_timeout(1600)
        recovered = pg.evaluate("() => document.querySelectorAll('#historyBox tbody tr').length") > 0
        check("網路異常→重試可恢復", failed and recovered, f"failed={failed} recovered={recovered}")
        ctx.close()

        # ── 3. standalone 模式（直接開頁）────────────────────────────────
        # /admin/radar → 真正的獨立頁；/admin/radar-input 在整合伺服器是 FIXTURE 佔位頁，
        # 獨立模式要開 static/radar_input.html（頁面自己的整頁版本）。
        for path, name, kids in (("/admin/radar", "radar", ["#saveBtn", "#reloadBtn", "#dashBtn"]),
                                 ("/admin/static/radar_input.html", "radar-input",
                                  ["#submitBtn", "#reloadBtn", "#backRadar"])):
            for w, h, mob, tag in ((1440, 1000, False, "桌機"), (390, 844, True, "手機")):
                ctx = browser.new_context(viewport={"width": w, "height": h},
                                          is_mobile=mob, has_touch=mob)
                pg = ctx.new_page()
                pg.add_init_script(
                    "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
                pg.goto(BASE + path, wait_until="load")
                pg.wait_for_timeout(2400)
                info = pg.evaluate("""() => {
                    const vis = el => { if(!el) return false; const r = el.getBoundingClientRect();
                        const c = getComputedStyle(el);
                        return r.width > 0 && r.height > 0 && c.visibility !== 'hidden' && c.display !== 'none'; };
                    const backs = [...document.querySelectorAll('a,button')]
                        .filter(n => /返回|回總覽|回雷達/.test(n.textContent || ''))
                        .filter(vis).map(n => (n.id || n.className) + ':' + (n.textContent||'').trim());
                    return {overflow: document.documentElement.scrollWidth,
                            backs, bad: (document.body.innerText.match(/undefined|null|NaN/g)||[]).length};
                }""")
                check(f"[standalone/{name}/{tag}] 無水平溢出", info["overflow"] <= w, str(info["overflow"]))
                check(f"[standalone/{name}/{tag}] 返回只有一顆", len(info["backs"]) == 1, str(info["backs"]))
                check(f"[standalone/{name}/{tag}] 無 undefined/null/NaN", info["bad"] == 0, str(info["bad"]))
                for kid in kids:
                    ok = pg.evaluate("""k => { const el = document.querySelector(k);
                        if(!el) return false; const r = el.getBoundingClientRect();
                        const c = getComputedStyle(el);
                        return r.width > 0 && r.height > 0 && !el.disabled
                               && c.visibility !== 'hidden' && c.display !== 'none'; }""", kid)
                    check(f"[standalone/{name}/{tag}] {kid} 可操作", bool(ok))
                ctx.close()

        # ── 4. 輪詢重繪：不閃爍、狀態不消失、計時器不重複 ─────────────
        for w, h, mob, tag in ((1440, 1000, False, "桌機"), (390, 844, True, "手機")):
            ctx = browser.new_context(viewport={"width": w, "height": h},
                                      is_mobile=mob, has_touch=mob)
            pg = ctx.new_page()
            pg.add_init_script(
                "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
            pg.add_init_script("""
                // 記錄頁面建立了幾個 setInterval / clearInterval，驗證不會重複建立
                window.__iv = 0; window.__clr = 0;
                const _si = window.setInterval, _ci = window.clearInterval;
                window.setInterval = function(...a){ window.__iv++; return _si.apply(this, a); };
                window.clearInterval = function(...a){ window.__clr++; return _ci.apply(this, a); };
            """)
            pg.goto(BASE + "/admin", wait_until="load")
            pg.wait_for_timeout(600)
            mount(pg, "/admin/radar")
            iv_before = pg.evaluate("() => window.__iv")
            first = pg.evaluate("""() => ({
                iv: window.__iv,
                items: document.querySelectorAll('#accountStatus .item').length,
                rows: document.querySelectorAll('#historyBox tbody tr, #historyBox .item').length,
                text: (document.querySelector('#statGrid')||{}).innerText || ''
            })""")
            # 連續重繪三次（重新整理鈕），檢查元素不重新播進場動畫（opacity/transform 恆為 1/0）
            flashes = []
            for _ in range(3):
                pg.click("#reloadBtn")
                for _ in range(6):
                    pg.wait_for_timeout(120)
                    s = pg.evaluate("""() => {
                        const it = document.querySelector('#accountStatus .item');
                        if (!it) return null;
                        const c = getComputedStyle(it);
                        return {op: c.opacity, tr: c.transform, anim: c.animationName};
                    }""")
                    if s:
                        flashes.append(s)
            anim_off = all(f["anim"] == "none" for f in flashes)
            stable = all(float(f["op"]) >= 0.99 for f in flashes)
            after = pg.evaluate("""() => ({
                iv: window.__iv,
                items: document.querySelectorAll('#accountStatus .item').length,
                rows: document.querySelectorAll('#historyBox tbody tr, #historyBox .item').length,
                text: (document.querySelector('#statGrid')||{}).innerText || ''
            })""")
            check(f"[輪詢/{tag}] 清單項目不重播淡入（animation:none）", anim_off,
                  str({f["anim"] for f in flashes}))
            check(f"[輪詢/{tag}] 不透明閃爍（opacity 恆 1）", stable,
                  str(sorted({f["op"] for f in flashes})))
            check(f"[輪詢/{tag}] 重繪後項目數不變", first["items"] == after["items"],
                  f'{first["items"]}→{after["items"]}')
            check(f"[輪詢/{tag}] 重繪後狀態不消失", first["text"] == after["text"] and after["text"] != "",
                  first["text"].replace("\n", "/") + " | " + after["text"].replace("\n", "/"))
            # 只比較「掛載完成後」到「三次重新整理後」的增量：宿主本身也有自己的計時器，
            # 全域計數會把那些一起算進來（之前就誤判過）。
            check(f"[輪詢/{tag}] 重繪不新增計時器", after["iv"] - iv_before == 0,
                  f"before={iv_before} after={after['iv']}")
            ctx.close()

        # ── 5. 雷達輸入頁的即時倒數計時器只有一個 ──────────────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
        pg = ctx.new_page()
        pg.add_init_script(
            "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
        pg.add_init_script("""
            window.__iv = 0;
            const _si = window.setInterval;
            window.setInterval = function(...a){ window.__iv++; return _si.apply(this, a); };
        """)
        pg.goto(BASE + "/admin", wait_until="load")
        pg.wait_for_timeout(600)
        mount(pg, "/admin/radar/input")
        iv_before = pg.evaluate("() => window.__iv")
        for _ in range(2):
            pg.click("#reloadBtn")
            pg.wait_for_timeout(900)
        iv = pg.evaluate("() => window.__iv")
        check("[輪詢/radar-input] 重繪不新增倒數計時器", iv - iv_before == 0,
              f"before={iv_before} after={iv}")
        ctx.close()

        browser.close()

    print("\n".join(LINES))
    print("-" * 60)
    print(f"{OK}/{OK + FAIL} 通過")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
