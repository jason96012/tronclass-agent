#!/usr/bin/env python3
"""Phase 4.6：12 頁 × 桌機/手機 × 淺色/深色 截圖（Phase 4.5 版的位置寫死在 deliverables）。

用法：
    python3 tools/phase46_shots.py --tag after
輸出：reports/phase4.6/screenshots/<tag>/<page>-<view>-<scheme>.png
備註：health 是目前唯一會自動轉址的頁面（導向 Dashboard 維護分頁），截圖時關閉 JS，
      拍到的才是這一頁自己的畫面，而不是轉址後的 Dashboard。
"""
from __future__ import annotations

import argparse
import asyncio
import pathlib

from playwright.async_api import async_playwright

PAGES = ["shares", "detection-schedule", "settings", "notifications", "devices", "rest-days",
         "update-times", "health", "logs", "activity", "blacklist", "suspensions"]
# PHASE 4.6.1：全站 20 頁（與 phase45_audit 的 PHASE46_PAGES 同一份清單）
PAGES20 = ["dashboard", "files", "ai", "detection-schedule", "health", "logs", "radar", "radar-input",
           "timetable", "homework", "bulletins", "credits", "devices", "blacklist", "suspensions",
           "shares", "rest-days", "notifications", "activity", "settings", "update-times"]
BASE = "http://127.0.0.1:8790"
OUT = pathlib.Path(__file__).resolve().parents[1] / "reports/phase4.6/screenshots"
VIEWS = {"desktop": (1440, 900), "mobile": (390, 844)}


def url_of(page: str) -> str:
    """頁面 id → 網址（routes.json 是單一來源；radar-input 的網址是 /admin/radar/input）。"""
    import json
    f = pathlib.Path(__file__).resolve().parents[1] / "src/adapters/admin_web/static/workspace/routes.json"
    try:
        routes = json.loads(f.read_text(encoding="utf-8"))
        for r in routes:
            if r.get("id") == page:
                return (r.get("url") or f"/admin/{page}").split("#")[0]
    except Exception:
        pass
    return f"/admin/{page}"


async def main(tag: str, base: str = BASE, pages=None, out_dir=None) -> None:
    pages = pages or PAGES20
    out = pathlib.Path(out_dir) / tag if out_dir else OUT / tag
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for page in pages:
            for view, vp in VIEWS.items():
                for scheme in ("light", "dark"):
                    c = await b.new_context(viewport={"width": vp[0], "height": vp[1]},
                                            color_scheme=scheme,
                                            is_mobile=(view == "mobile"),
                                            has_touch=(view == "mobile"),
                                            java_script_enabled=(page != "health"))
                    p = await c.new_page()
                    await p.goto(f"{base}{url_of(page)}", wait_until="load")
                    await p.wait_for_timeout(1600)
                    f = out / f"{page}-{view}-{scheme}.png"
                    await p.screenshot(path=str(f), full_page=True)
                    await c.close()
                    n += 1
    print(f"{n} 張 -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--pages", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    asyncio.run(main(a.tag, a.base, [x for x in a.pages.split(",") if x] or None, a.out or None))
