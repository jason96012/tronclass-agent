#!/usr/bin/env python3
"""Phase 4.5：12 頁 × 桌機/手機 × 淺色/深色 截圖。用法 --tag before|after"""
import argparse, pathlib, asyncio
from playwright.async_api import async_playwright
PAGES = ["shares","detection-schedule","settings","notifications","devices","rest-days",
         "update-times","health","logs","activity","blacklist","suspensions"]
BASE = "http://127.0.0.1:8790"
OUT = pathlib.Path("/home/user/deliverables/phase4.5/shots")
VIEWS = {"desktop": (1440, 900), "mobile": (390, 844)}

async def main(tag):
    OUT.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for page in PAGES:
            for view, vp in VIEWS.items():
                for scheme in ("light", "dark"):
                    c = await b.new_context(viewport={"width": vp[0], "height": vp[1]},
                                            color_scheme=scheme,
                                            is_mobile=(view == "mobile"),
                                            has_touch=(view == "mobile"))
                    p = await c.new_page()
                    await p.add_init_script("try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
                    await p.goto(f"{BASE}/admin/{page}", wait_until="networkidle")
                    try:
                        await p.wait_for_selector("[data-workspace-content]", timeout=8000)
                    except Exception:
                        pass
                    await p.wait_for_timeout(1600)
                    f = OUT / f"{tag}-{page}-{view}-{scheme}.png"
                    el = await p.query_selector("[data-workspace-content]")
                    shot = False
                    if el is not None:
                        box = await el.bounding_box()
                        if box and box["width"] > 200 and box["height"] > 200:
                            await el.screenshot(path=str(f))
                            shot = True
                    if not shot:
                        await p.screenshot(path=str(f))
                    await c.close()
                    print(f.name, f.stat().st_size)
        await b.close()

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True)
    asyncio.run(main(ap.parse_args().tag))
