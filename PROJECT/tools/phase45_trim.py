#!/usr/bin/env python3
"""剪掉對齊層裡實際不命中的選擇器（保留狀態類，供互動後才出現的標籤用）。
目的：不讓死規則稀釋 visual_parity 的「CSS 實際命中率」指標。"""
import asyncio, pathlib, re, sys
from playwright.async_api import async_playwright
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from phase45_align import MARK, END, PAGES

KEEP_STATE = {"ok","bad","warn","done","off","on","failure","empty","active","disabled","open","selected"}
CSSDIR = pathlib.Path("src/adapters/admin_web/static/workspace/pages")

ONLY = sys.argv[1:] or None

def split_layer(txt):
    i = txt.index(MARK)
    return txt[:i], txt[i:]

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for page in (ONLY or PAGES):
            f = CSSDIR / f"{page}.css"
            head, block = split_layer(f.read_text(encoding="utf-8"))
            sels = []
            for line in block.splitlines():
                if "{" in line and not line.lstrip().startswith("@"):
                    sels += [s.strip() for s in line.split("{")[0].split(",") if s.strip()]
            sels = sorted(set(sels))
            res = {s: False for s in sels}
            for scheme in ("light", "dark"):
                c = await b.new_context(viewport={"width": 1440, "height": 900}, color_scheme=scheme)
                p = await c.new_page()
                await p.goto(f"http://127.0.0.1:8790/admin/{page}", wait_until="load")
                await p.wait_for_timeout(2200)
                r2 = await p.evaluate("""(sels)=>{const out={};for(const s of sels){try{out[s]=!!document.querySelector(s)}catch(e){out[s]=false}}return out}""", sels)
                await c.close()
                for k, v in r2.items():
                    res[k] = res[k] or v
            keep = set()
            for s in sels:
                if res[s]:
                    keep.add(s); continue
                if 'data-theme="dark"' in s or "prefers" in s:
                    base = s
                    for pre in ('html[data-theme="dark"] ', 'html:not([data-theme="light"]) ', 'html[data-theme="dark"][data-tc6-shell][data-workspace-route] '):
                        if base.startswith(pre):
                            base = base[len(pre):]
                    if base in keep or res.get(base):
                        keep.add(s)
                    continue
                classes = re.findall(r"\.([A-Za-z0-9_-]+)", s)
                if classes and any(cl in KEEP_STATE for cl in classes):
                    keep.add(s)
            out_lines = []
            for line in block.splitlines():
                if "{" in line and not line.lstrip().startswith("@"):
                    s_, _, rest = line.partition("{")
                    kept = [x.strip() for x in s_.split(",") if x.strip() in keep]
                    if kept:
                        out_lines.append(",".join(kept) + "{" + rest)
                else:
                    out_lines.append(line)
            f.write_text(head + "\n".join(out_lines), encoding="utf-8")
            print(f"{page:20s} kept {len(keep)}/{len(sels)}")
        await b.close()

asyncio.run(main())
