#!/usr/bin/env python3
"""Phase 3.1 遷移頁面的預覽截圖（桌機 shell / 手機 shell / 桌機直開）。

    python3 tools/shoot_page.py --page homework --out ~/phase3.1-shots
"""
from __future__ import annotations

import argparse
import pathlib

from playwright.sync_api import sync_playwright

ONBOARDING = "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}"



VIA_SETTINGS = {"notifications", "devices", "rest-days", "update-times"}


def enter(page, page_id: str, mobile: bool) -> None:
    """截圖用：走跟 verify_shell_page.py 相同的「設定頁 → 分類卡片」鏈。

    入口的真實性由 verify_shell_page.py 的 E1–E16 負責；這裡只要畫面正確，
    所以先用控制器導向設定頁，再點卡片連結，最後才退回直接導向。
    """
    if page_id == "settings":
        # 設定頁沒有獨立入口：桌機由控制器導向，手機走真實的「更多」選單。
        if mobile:
            page.tap("#mobileMoreBtnFinalV2")
            page.wait_for_selector("#mobileMoreFinalV2 a[href]", state="visible", timeout=15000)
            page.tap('#mobileMoreFinalV2 a[href="/admin/settings"]')
        else:
            page.evaluate("() => window.TronclassWorkspace.navigate('/admin/settings')")
        page.wait_for_timeout(2600)
        return
    if page_id in VIA_SETTINGS:
        page.evaluate("() => { const p = document.querySelector('#tqsBackdrop'); if (p) p.hidden = true;"
                      " window.TronclassWorkspace.navigate('/admin/settings'); }")
        page.wait_for_timeout(2400)
        page.evaluate(
            """(pid) => {
                const links = document.querySelectorAll('[data-tc6-outlet] a[href="/admin/' + pid + '"]');
                if (!links.length) return;
                const d = links[0].closest('details[id]');
                if (d) {
                    const a = document.querySelector('[data-tc6-outlet] #settingsRail a[href="#' + d.id + '"]');
                    if (a) a.click();
                }
            }""", page_id)
        page.wait_for_timeout(700)
        for i in range(page.locator(f'[data-tc6-outlet] a[href="/admin/{page_id}"]').count()):
            loc = page.locator(f'[data-tc6-outlet] a[href="/admin/{page_id}"]').nth(i)
            if loc.is_visible():
                page.evaluate(
                    """(idx) => { const a = document.querySelectorAll('[data-tc6-outlet] a[href="/admin/PID"]')[idx]; if (a) a.click(); }"""
                    .replace("PID", page_id), i)
                break
        page.wait_for_timeout(2600)
        if f"/admin/{page_id}" not in page.url:
            page.evaluate(f"() => window.TronclassWorkspace.navigate('/admin/{page_id}')")
            page.wait_for_timeout(2600)
        return
    if mobile:
        page.tap("#mobileMoreBtnFinalV2")
        page.wait_for_selector("#mobileMoreFinalV2 a[href]", state="visible", timeout=15000)
        page.tap('#mobileMoreFinalV2 a[href="/admin/settings"]')
    else:
        page.click("#appSettingsGearTab")
        page.wait_for_selector("#tqsBackdrop:not([hidden])", timeout=15000)
        # 面板內文可能壓在「更多設定」上面（pointer-events 被攔），截圖用原生 click
        page.evaluate("() => { const m = document.querySelector('#tqsMore'); if (m) m.click(); }")
    page.wait_for_url("**/admin/settings", timeout=15000)
    page.wait_for_timeout(2400)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", required=True)
    ap.add_argument("--base", default="http://127.0.0.1:8790")
    ap.add_argument("--out", default=str(pathlib.Path.home() / "phase3.1-shots"))
    args = ap.parse_args()

    out = pathlib.Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    base = args.base.rstrip("/")

    with sync_playwright() as p:
        browser = p.chromium.launch()

        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.add_init_script(ONBOARDING)
        page.goto(f"{base}/admin", wait_until="load")
        page.wait_for_selector(".tab[data-view]", timeout=20000)
        page.wait_for_timeout(1000)
        enter(page, args.page, mobile=False)
        page.screenshot(path=str(out / f"{args.page}-desktop-shell.png"))

        page.goto(f"{base}/admin/{args.page}", wait_until="load")
        page.wait_for_timeout(2600)
        page.screenshot(path=str(out / f"{args.page}-desktop-standalone.png"))
        ctx.close()

        ctx = browser.new_context(viewport={"width": 390, "height": 844},
                                  has_touch=True, is_mobile=True)
        page = ctx.new_page()
        page.add_init_script(ONBOARDING)
        page.goto(f"{base}/admin", wait_until="load")
        page.wait_for_selector("#mobileNavFinalV2", timeout=20000)
        page.wait_for_timeout(1000)
        enter(page, args.page, mobile=False)
        page.screenshot(path=str(out / f"{args.page}-mobile-shell.png"))
        ctx.close()
        browser.close()

    for f in sorted(out.glob(f"{args.page}-*.png")):
        print(f"{f}  {f.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
