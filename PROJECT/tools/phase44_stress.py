#!/usr/bin/env python3
"""Phase 4.4 補測：滿資料／空資料 × 四頁 × 桌機／手機。

用法：
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase44_stress.py \
        --log /home/user/deliverables/phase4.4/tests/phase44-stress.log
"""
from __future__ import annotations

import argparse
import pathlib
from urllib.parse import quote

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8790"
ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
OUT = HOME / "deliverables/phase4.4/shots"

CASES = [
    # page, mode, 內容選擇器, 最少數量（full）
    ("timetable", "full", ".tt-poster-course", 12),
    ("timetable", "empty", ".tt-poster-course", 0),
    ("homework", "full", ".hw-card", 10),
    ("homework", "empty", ".hw-card", 0),
    ("bulletins", "full", "#list .card", 5),
    ("bulletins", "empty", "#list .card", 0),
    ("credits", "full", "#content .card", 3),
    ("credits", "empty", "#content .card", 2),  # 空學期仍有固定的幾張說明卡
]

OK = 0
FAIL = 0
LINES: list[str] = []


def check(name: str, cond: bool, detail="") -> bool:
    global OK, FAIL
    if cond:
        OK += 1
        LINES.append(f"PASS {name} {detail}".rstrip())
    else:
        FAIL += 1
        LINES.append(f"FAIL {name} {detail}".rstrip())
    return bool(cond)


M_JS = """
() => {
  const tiny = [...document.querySelectorAll('[data-tc6-outlet] *')]
    .filter(e => !e.ownerSVGElement && e.children.length === 0 && (e.textContent || '').trim().length > 1)
    .map(e => parseFloat(getComputedStyle(e).fontSize)).filter(v => v > 0 && v < 10).length;
  const wide = [...document.querySelectorAll('[data-tc6-outlet] *')]
    .filter(e => e.getBoundingClientRect().right > innerWidth + 2).length;
  return {scrollW: document.documentElement.scrollWidth, vw: innerWidth, vh: innerHeight,
          tiny, wide, h: document.documentElement.scrollHeight};
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page_id, mode, sel, minimum in CASES:
            for dv, w, h, mobile in (("desktop", 1440, 1000, False), ("mobile", 390, 844, True)):
                ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
                pg = ctx.new_page()
                errs: list[str] = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.add_init_script("try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
                tag = f"{page_id}-{mode}-{dv}"
                try:
                    # 先切換情境再開頁：外殼會預先抓頁面資料，太晚切會被舊資料蓋掉。
                    pg.request.get(f"{BASE}/__fixture/stress?page={page_id}&mode={mode}")
                    pg.goto(BASE + "/admin", wait_until="load")
                    pg.wait_for_timeout(400)
                    pg.evaluate("() => document.querySelectorAll('.ob-layer,#tronOnboarding').forEach(e=>e.remove())")
                    pg.evaluate(f"() => window.TronclassWorkspace.navigate('/admin/{page_id}')")
                    pg.wait_for_timeout(3000)
                    pg.evaluate("() => document.querySelectorAll('.ob-layer,#tronOnboarding').forEach(e=>e.remove())")
                    pg.wait_for_timeout(200)
                    n = pg.locator(sel).count()
                    m = pg.evaluate(M_JS)
                    check(f"{tag} 無 pageerror", not errs, "; ".join(errs[:2]))
                    check(f"{tag} 無水平溢出", m["scrollW"] <= m["vw"] + 1 and m["wide"] == 0,
                          f"scrollW={m['scrollW']}/{m['vw']} wide={m['wide']}")
                    if mode == "full":
                        check(f"{tag} 滿資料有渲染（≥{minimum}）", n >= minimum, f"{n} 個")
                    elif page_id == "credits":
                        txt = pg.evaluate("() => document.querySelector('[data-tc6-outlet]').innerText")
                        check(f"{tag} 空資料沒有 undefined／NaN", "undefined" not in txt and "NaN" not in txt)
                        check(f"{tag} 空資料仍顯示說明卡", n >= 2, f"{n} 張")
                    else:
                        check(f"{tag} 空資料不報錯且不殘留卡片", n == 0, f"{n} 個")
                    check(f"{tag} 沒有小於 10px 的文字", m["tiny"] == 0, f"{m['tiny']} 處")
                    check(f"{tag} 有內容（高度合理）", m["h"] > 400, f"h={m['h']}")
                    pg.screenshot(path=str(OUT / f"stress-{tag}.png"))
                finally:
                    pg.request.get(f"{BASE}/__fixture/stress?page=&mode=")
                    ctx.close()
        browser.close()

    total = OK + FAIL
    LINES.append("")
    LINES.append(f"總計 {OK}/{total} 通過，{FAIL} 失敗")
    out = "\n".join(LINES)
    print(out)
    if args.log:
        pathlib.Path(args.log).write_text(out + "\n", encoding="utf-8")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
