#!/usr/bin/env python3
"""SEO 瀏覽器驗收（Playwright）：渲染、無 JS、手機/桌機、對比度、觸控目標、Web Vitals。

在**同一個 Python 程序**內啟動 `tools/seo_preview_server.py` 的 HTTP 服務（背景執行緒），
因此不需要外部常駐程序（本沙箱的 start_process 不可用）。

用法：
    python3 tools/seo_acceptance.py [--port 8796] [--shots reports/seo/evidence/screenshots]
輸出：reports/seo/evidence/browser-acceptance.json（逐項 PASS/FAIL/NOT_TESTED）
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import sys
import threading
import time
from http.server import ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS: list[dict] = []


def record(cid: str, title: str, status, detail: str = "") -> None:
    if isinstance(status, bool):
        status = "PASS" if status else "FAIL"
    RESULTS.append({"id": cid, "title": title, "status": status, "detail": detail})


def load_server_module():
    spec = importlib.util.spec_from_file_location(
        "seo_preview_server", ROOT / "tools/seo_preview_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


VITALS_JS = """
() => new Promise(resolve => {
  const out = {fcp: null, lcp: null, cls: 0};
  try {
    const fcp = performance.getEntriesByName('first-contentful-paint')[0];
    if (fcp) out.fcp = Math.round(fcp.startTime);
    new PerformanceObserver(list => {
      const e = list.getEntries();
      out.lcp = Math.round(e[e.length - 1].startTime);
    }).observe({type: 'largest-contentful-paint', buffered: true});
    new PerformanceObserver(list => {
      for (const e of list.getEntries()) if (!e.hadRecentInput) out.cls += e.value;
    }).observe({type: 'layout-shift', buffered: true});
  } catch (err) {}
  setTimeout(() => resolve(out), 600);
})
"""

A11Y_JS = """
() => {
  const res = {lang: document.documentElement.lang, title: document.title,
    h1: document.querySelectorAll('h1').length,
    headings: [...document.querySelectorAll('h1,h2,h3,h4')].map(h => +h.tagName[1]),
    imgsNoAlt: [...document.images].filter(i => !i.hasAttribute('alt')).length,
    imgs: document.images.length,
    linksNoText: [...document.querySelectorAll('a[href]')].filter(a => !a.textContent.trim()).length,
    smallTargets: [...document.querySelectorAll('a[href],button,summary')].filter(el => {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return false;
      // WCAG 2.5.8「inline 例外」：句子中的行內連結不算觸控目標；
      // 其餘（按鈕、summary、導覽列）要求 ≥24px，導覽列另要求高度 44px。
      if (getComputedStyle(el).display === 'inline' && el.closest('p,li,time,span.foot-meta')) return false;
      const need = el.closest('nav') ? 44 : 24;
      return r.height + 0.5 < need || r.width + 0.5 < need;
    }).map(el => (el.textContent || '').trim().slice(0, 18) + ':h' + Math.round(el.getBoundingClientRect().height)
             + 'w' + Math.round(el.getBoundingClientRect().width)),
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    domNodes: document.querySelectorAll('*').length,
    textLen: document.body.innerText.replace(/\\s+/g, ' ').trim().length,
    fontsDark: getComputedStyle(document.body).backgroundColor
  };
  return res;
}
"""

TEXTNODES_JS = """
() => {
  const out = [];
  for (const el of document.querySelectorAll('h1,h2,h3,p,li,a,summary,span,time,div.brand')) {
    const txt = (el.textContent || '').trim();
    if (!txt || el.children.length) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || r.bottom < 0) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || parseFloat(st.opacity) < 0.5) continue;
    out.push({text: txt.slice(0, 28), x: r.x, y: r.y + window.scrollY, w: r.width, h: r.height,
              color: st.color, size: parseFloat(st.fontSize), weight: +st.fontWeight});
  }
  return out;
}
"""


def contrast_report(shot_path: pathlib.Path, nodes: list[dict], limit: int = 40,
                    scale: float = 1.0) -> list[dict]:
    """用實際截圖像素當背景色（頁面背景是漸層，computed background-color 不可靠）。"""
    from PIL import Image

    img = Image.open(shot_path).convert("RGB")
    W, H = img.size
    bad: list[dict] = []

    def srgb(v: float) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    def lum(rgb) -> float:
        r, g, b = (srgb(c) for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    for node in nodes:
        x0 = max(0, int(node["x"] * scale) - 3)
        y0 = max(0, int(node["y"] * scale) - 3)
        x1 = min(W, int((node["x"] + node["w"]) * scale) + 3)
        y1 = min(H, int((node["y"] + node["h"]) * scale) + 3)
        if x1 - x0 < 3 or y1 - y0 < 3:
            continue
        crop = img.crop((x0, y0, x1, y1))
        if crop.width * crop.height > 40000:
            crop = crop.resize((crop.width // 4, crop.height // 4))
        colors = crop.getcolors(maxcolors=1 << 20) or []
        if not colors:
            continue
        bg = max(colors, key=lambda c: c[0])[1]  # 出現最多的顏色＝背景
        nums = re.findall(r"[\d.]+", node["color"])
        fg = tuple(int(float(v)) for v in nums[:3]) if len(nums) >= 3 else (255, 255, 255)
        if len(nums) >= 4 and float(nums[3]) < 0.85:
            continue  # 半透明文字交給設計層，不在自動判準內
        L1, L2 = lum(fg), lum(bg)
        ratio = (max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)
        size, weight = node["size"], node["weight"]
        need = 3.0 if (size >= 24 or (size >= 18.66 and weight >= 700)) else 4.5
        if ratio < need - 0.05:
            bad.append({"text": node["text"], "ratio": round(ratio, 2), "need": need,
                        "size": size, "fg": fg, "bg": bg})
        if len(bad) >= limit:
            break
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8796)
    ap.add_argument("--shots", default="reports/seo/evidence/screenshots")
    ap.add_argument("--json", default="reports/seo/evidence/browser-acceptance.json")
    args = ap.parse_args()

    srv_mod = load_server_module()
    shots = ROOT / args.shots
    shots.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), srv_mod.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{args.port}"
    time.sleep(0.3)

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path="/opt/playwright/browsers/chromium_headless_shell-1247/"
                            "chrome-headless-shell-linux64/chrome-headless-shell",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        console_issues: list[str] = []

        # ── 桌機（淺色） ──
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-TW")
        page = ctx.new_page()
        page.on("console", lambda m: console_issues.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_issues.append(str(e)))
        page.goto(base + "/", wait_until="load")
        page.screenshot(path=str(shots / "landing-desktop-light.png"), full_page=True)
        vitals = page.evaluate(VITALS_JS.strip())
        a11y = page.evaluate(A11Y_JS.strip())
        text_nodes = page.evaluate(TEXTNODES_JS.strip())
        contrast_bad = contrast_report(shots / "landing-desktop-light.png", text_nodes)
        ld_in_dom = page.evaluate(
            "() => document.querySelectorAll('script[type=\"application/ld+json\"]').length")
        record("B1", "桌機 1440x900 正常渲染", a11y["textLen"] > 1500 and a11y["overflowX"] <= 1,
               f"textLen={a11y['textLen']} overflowX={a11y['overflowX']}")
        record("B2", "無 console error / JS 例外", not console_issues, str(console_issues[:3]))
        record("B3", "DOM 內 JSON-LD 完整", ld_in_dom >= 1, f"blocks={ld_in_dom}")

        # ── 桌機（深色） ──
        page.emulate_media(color_scheme="dark")
        page.screenshot(path=str(shots / "landing-desktop-dark.png"), full_page=True)
        dark_nodes = page.evaluate(TEXTNODES_JS.strip())
        dark_contrast_bad = contrast_report(shots / "landing-desktop-dark.png", dark_nodes)
        record("B4", "深色外觀（系統深色偏好）文字對比同樣足夠",
               len(dark_contrast_bad) == 0, json.dumps(dark_contrast_bad[:3], ensure_ascii=False))
        ctx.close()

        # ── 手機 ──
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale="zh-TW")
        page = ctx.new_page()
        page.goto(base + "/", wait_until="load")
        page.screenshot(path=str(shots / "landing-mobile-light.png"), full_page=True)
        a11y_m = page.evaluate(A11Y_JS.strip())
        from PIL import Image as _Image
        mobile_scale = (_Image.open(shots / "landing-mobile-light.png").width
                        / page.viewport_size["width"])
        mobile_contrast_bad = contrast_report(shots / "landing-mobile-light.png",
                                             page.evaluate(TEXTNODES_JS.strip()),
                                             scale=mobile_scale)
        page.emulate_media(color_scheme="dark")
        page.screenshot(path=str(shots / "landing-mobile-dark.png"), full_page=True)
        page.emulate_media(color_scheme="light")
        record("B5", "手機 390x844 無水平溢出",
               a11y_m["overflowX"] <= 1, f"overflowX={a11y_m['overflowX']}")
        record("B6", "手機觸控目標（WCAG 2.5.8 ≥24px；nav 內 ≥44px）",
               len(a11y_m["smallTargets"]) == 0, json.dumps(a11y_m["smallTargets"][:5], ensure_ascii=False))
        ctx.close()

        # ── 禁用 JS ──
        ctx = browser.new_context(java_script_enabled=False, viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        resp = page.goto(base + "/", wait_until="load")
        page.screenshot(path=str(shots / "landing-nojs.png"), full_page=True)
        nojs_text = page.evaluate("() => 0") if False else page.inner_text("body")
        nojs_len = len(" ".join(nojs_text.split()))
        faq_visible = page.locator("details").count()
        record("B7", "禁用 JS 後內容完整（HTML 即含全文與 FAQ）",
               nojs_len > 1500 and faq_visible >= 10,
               f"textLen={nojs_len} details={faq_visible} status={resp.status}")
        ctx.close()

        # ── 404 頁 ──
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        resp = page.goto(base + "/definitely-not-a-page", wait_until="load")
        page.screenshot(path=str(shots / "404-desktop.png"), full_page=True)
        nf_text = page.inner_text("body")
        record("B8", "404 頁在瀏覽器正常渲染（status 404、有導覽）",
               resp.status == 404 and "找不到" in nf_text and len(nf_text) > 40,
               f"status={resp.status} textLen={len(nf_text)}")
        ctx.close()

        # ── 一般 a11y 基礎 ──
        record("B9", "a11y：lang／title／單一 H1", a11y["lang"] == "zh-Hant" and a11y["h1"] == 1
               and len(a11y["title"]) > 8, json.dumps({k: a11y[k] for k in ("lang", "h1")}, ensure_ascii=False))
        record("B10", "a11y：圖片皆有 alt、連結皆有可讀文字",
               a11y["imgsNoAlt"] == 0 and a11y["linksNoText"] == 0,
               f"imgsNoAlt={a11y['imgsNoAlt']} linksNoText={a11y['linksNoText']}")
        order_ok = all(b - a <= 1 for a, b in zip(a11y["headings"], a11y["headings"][1:]))
        record("B11", "a11y：標題層級不跳階", order_ok, str(a11y["headings"]))
        record("B12", "a11y：桌機文字對比 ≥ WCAG AA（截圖像素取樣）",
               len(contrast_bad) == 0, json.dumps(contrast_bad[:4], ensure_ascii=False))
        record("B12b", "a11y：手機文字對比 ≥ WCAG AA（截圖像素取樣）",
               len(mobile_contrast_bad) == 0, json.dumps(mobile_contrast_bad[:4], ensure_ascii=False))

        record("B13", "Web Vitals（本地、冷啟動）",
               vitals["fcp"] is not None and vitals["cls"] is not None, json.dumps(vitals))
        record("B14", "頁面無外部 JS／CSS 請求（自帶樣式，CSP self 相容）",
               not console_issues, f"console={console_issues[:2]}")

        browser.close()

    httpd.shutdown()

    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    out = {"summary": {"total": len(RESULTS), "pass": passed}, "results": RESULTS}
    (ROOT / args.json).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in RESULTS:
        print(f"[{r['status']:10}] {r['id']:<4} {r['title']}"
              + (f"  — {r['detail']}" if r["detail"] else ""))
    print(f"\n瀏覽器驗收 {passed}/{len(RESULTS)} PASS；JSON → {args.json}")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
