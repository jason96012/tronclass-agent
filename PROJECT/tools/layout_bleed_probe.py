#!/usr/bin/env python3
"""layout_bleed_probe.py — 比較「standalone」與「shell 掛載後」的頁面根節點幾何。

用途：找出宿主 CSS 蓋到頁面上的情形（Phase 3.5 SHELL_MAIN_BLEED_V1）。
宿主用裸 `main`／`body.logged-in main` 選它自己的內容容器，掛載後會連頁面自己的
<main> 一起命中，把 padding-left:260px、align-items:stretch 帶進頁面。

輸出：每個頁面「頁面根節點」在兩種模式下的 (padding / margin-left / align-items /
x / width)。x 或 width 在兩種模式差異過大，就是候選缺陷。

用法：
    python3 tools/layout_bleed_probe.py                 # 20 頁全跑
    python3 tools/layout_bleed_probe.py --page settings credits
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8790"
ROUTES = ROOT / "src/adapters/admin_web/static/workspace/routes.json"

# 頁面根節點：outlet 的第一個元素子節點（shell）／body 內標了 data-tc6-page 的容器（standalone）。
PROBE = """(mode) => {
  const g = n => {
    if (!n) return null;
    const r = n.getBoundingClientRect();
    const s = getComputedStyle(n);
    return {
      key: n.tagName.toLowerCase() + '#' + (n.id || '') + '.' +
           (n.className || '').toString().trim().split(/\\s+/).slice(0, 3).join('.'),
      pt: s.paddingTop, pr: s.paddingRight, pb: s.paddingBottom, pl: s.paddingLeft,
      ml: s.marginLeft, ai: s.alignItems, d: s.display,
      x: Math.round(r.x), w: Math.round(r.width),
    };
  };
  if (mode === 'shell') {
    const o = document.querySelector('[data-tc6-outlet]');
    if (!o) return null;
    return [...o.children].map(g);
  }
  const host = document.querySelector('[data-tc6-page]');
  if (!host) return null;
  return [...host.children]
    .filter(n => !n.classList.contains('tc6-ambient') && !n.classList.contains('tc6-page-head'))
    .map(g);
}"""


def load_urls() -> dict[str, str]:
    raw = json.loads(ROUTES.read_text(encoding="utf-8"))
    entries = raw["routes"] if isinstance(raw, dict) else raw
    return {r["id"]: r["url"] for r in entries}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", nargs="*", default=None)
    args = ap.parse_args()
    urls = load_urls()
    pages = args.page or list(urls)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for pid in pages:
            url = urls[pid]
            out: dict[str, object] = {"pid": pid, "url": url}
            for mode in ("standalone", "shell"):
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
                page.add_init_script(
                    "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
                if mode == "shell":
                    page.goto(BASE + "/admin", wait_until="load")
                    page.wait_for_timeout(600)
                    page.evaluate(f"() => window.TronclassWorkspace.navigate('{url}')")
                else:
                    page.goto(BASE + url, wait_until="load")
                page.wait_for_timeout(2200)
                out[mode] = page.evaluate(PROBE, mode)
                ctx.close()
            print(json.dumps(out, ensure_ascii=False))
            sys.stdout.flush()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
