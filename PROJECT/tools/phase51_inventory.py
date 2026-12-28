#!/usr/bin/env python3
"""Phase 5.1：把每一頁的使用者可操作元素（按鈕／連結／輸入／選單）盤點成 JSON，
作為 FUNCTIONAL_COVERAGE.md 的「控件清冊」與 Phase 5.1 控件掃描的輸入。

用法：python3 tools/phase51_inventory.py [--out reports/phase5.1/stats/controls.json]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import pathlib

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8790"
ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGES = ["dashboard", "files", "ai", "detection-schedule", "health", "logs", "radar", "radar-input",
         "timetable", "homework", "bulletins", "credits", "devices", "blacklist", "suspensions",
         "shares", "rest-days", "notifications", "activity", "settings", "update-times",
         "passkey", "password", "push-status"]
VIEWS = ["overview", "accounts", "materials", "rollcall", "timetable", "maintenance"]

INV = """() => {
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const label = (el) => (el.getAttribute('aria-label') || el.dataset.label || el.title
    || (el.textContent || '').replace(/\\s+/g, ' ').trim()).slice(0, 40);
  const key = (el) => el.tagName.toLowerCase()
    + (el.id ? '#' + el.id : '')
    + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.') : '')
    + `[${label(el)}]`;
  const out = { buttons: [], links: [], inputs: [], selects: [], forms: 0 };
  for (const el of document.querySelectorAll('button, [role=button], [data-filter], [data-tab], .tab, .filter-tab, [data-filter-jump]'))
    if (vis(el)) out.buttons.push({ key: key(el), label: label(el), disabled: el.disabled === true, id: el.id || '' });
  for (const el of document.querySelectorAll('a[href]'))
    if (vis(el)) out.links.push({ key: key(el), label: label(el), href: el.getAttribute('href').slice(0, 80) });
  for (const el of document.querySelectorAll('input, textarea'))
    if (vis(el)) out.inputs.push({ key: key(el), label: label(el), type: el.type || el.tagName.toLowerCase(), id: el.id || '' });
  for (const el of document.querySelectorAll('select'))
    if (vis(el)) out.selects.push({ key: key(el), label: label(el), id: el.id || '', options: el.options.length });
  out.forms = document.querySelectorAll('form').length;
  return out;
}"""


async def main(out_path: pathlib.Path) -> None:
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    from phase46_shots import url_of  # 頁面 id → URL（routes.json 是單一來源）

    data = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        c = await b.new_context(viewport={"width": 1440, "height": 900})
        p = await c.new_page()
        for page in PAGES + [f"dashboard#{v}" for v in VIEWS]:
            pid, _, view = page.partition("#")
            url = url_of(pid) + (f"#{view}" if view else "")
            rec = {"url": url, "controls": {}, "errors": []}
            p.on("pageerror", lambda e, r=rec: r["errors"].append(str(e)[:160]))
            try:
                await p.goto(f"{BASE}{url}", wait_until="load")
                await p.wait_for_timeout(2200)
                rec["controls"] = await p.evaluate(INV)
            except Exception as e:  # 頁面載入失敗也要留紀錄
                rec["errors"].append(f"load: {e}"[:160])
            data[page] = rec
        await b.close()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tot = {k: 0 for k in ("buttons", "links", "inputs", "selects")}
    for rec in data.values():
        for k in tot:
            tot[k] += len(rec["controls"].get(k, []))
    print(f"頁面 {len(data)}｜控件 {tot}｜錯誤頁 {sum(1 for r in data.values() if r['errors'])}")
    print(f"→ {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "reports/phase5.1/stats/controls.json"))
    asyncio.run(main(pathlib.Path(ap.parse_args().out)))
