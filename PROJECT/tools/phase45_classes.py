#!/usr/bin/env python3
"""收集 12 頁 render 後實際存在的 class/id/tag，供對齊層剪裁選擇器（避免死規則）。"""
import asyncio, json, pathlib
from playwright.async_api import async_playwright
PAGES = ["shares","detection-schedule","settings","notifications","devices","rest-days",
         "update-times","health","logs","activity","blacklist","suspensions"]
JS = """()=>{const s=new Set(['html','body']);
 document.querySelectorAll('*').forEach(e=>{s.add(e.tagName.toLowerCase());
  if(typeof e.className==='string')e.className.split(/\\s+/).forEach(c=>c&&s.add('.'+c));
  if(e.id)s.add('#'+e.id)});
 return [...s]}"""
async def main():
    out = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for pg in PAGES:
            classes = set()
            for scheme in ("light", "dark"):
                for vp in ((1440, 900), (390, 844)):
                    c = await b.new_context(viewport={"width": vp[0], "height": vp[1]}, color_scheme=scheme)
                    p = await c.new_page()
                    await p.goto(f"http://127.0.0.1:8790/admin/{pg}", wait_until="load")
                    await p.wait_for_timeout(1500)
                    classes |= set(await p.evaluate(JS))
                    await c.close()
            out[pg] = sorted(classes)
            print(pg, len(classes))
        await b.close()
    pathlib.Path("/tmp/p45-classes.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
asyncio.run(main())
