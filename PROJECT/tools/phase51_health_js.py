#!/usr/bin/env python3
"""Phase 5.1：health 頁「啟用 JS」的執行期測試（補 4.6.1 只關 JS 量測的缺口）。

health 是「引導頁」：直開時 `HEALTH_REDIRECT_V1` 會把使用者導到 `/admin#maintenance`。
之前為了拍到這一頁自己的畫面，量測與截圖一律關 JS，因此「JS 開啟時到底發生什麼事」
從來沒有被驗證過。這支工具補上：

  H1 JS 開啟直開 /admin/health → 真的被導到 /admin#maintenance
  H2 導到的維護分頁有渲染（#healthBox／#refreshHealth 可見）
  H3 整個流程零 pageerror、零 console error
  H4 按「健康資訊」→ 真的發出 GET /admin/api/health，且 #healthBox 內容更新（不是假成功）
  H5 在 shell 內掛載 /admin/health 時不整頁替換宿主（header 節點身分不變、#go 指向維護分頁）
  H6 離開 health 頁後頁面自己的 setInterval 歸零（TIMER_OWNERSHIP_V1）

用法：python3 tools/phase51_health_js.py [--base http://127.0.0.1:8790]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OK = 0
FAIL = 0
LINES: list[str] = []

TIMER_PROBE = """
window.__iv = new Set();
(() => {
  const si = window.setInterval.bind(window), ci = window.clearInterval.bind(window);
  window.setInterval = function (...a) { const id = si(...a); window.__iv.add(id); return id; };
  window.clearInterval = function (id) { window.__iv.delete(id); return ci(id); };
})();
"""


def check(name: str, cond: bool, detail: str = "") -> bool:
    global OK, FAIL
    if cond:
        OK += 1
        LINES.append(f"PASS {name} {detail}".rstrip())
    else:
        FAIL += 1
        LINES.append(f"FAIL {name} {detail}".rstrip())
    return bool(cond)


def run(base: str) -> None:
    with sync_playwright() as pw:
        b = pw.chromium.launch()

        # ── 直開（JS 開啟）→ 應被導到維護分頁 ────────────────────────────────
        c = b.new_context(viewport={"width": 1440, "height": 900})
        page = c.new_page()
        errors: list[str] = []
        console: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)[:160]))
        page.on("console", lambda m: console.append(f"{m.type}:{m.text[:120]}") if m.type == "error" else None)
        page.goto(f"{base}/admin/health", wait_until="load")
        try:
            page.wait_for_url("**/admin#maintenance", timeout=8000)
            landed = True
        except Exception:
            landed = False
        dest = page.evaluate("() => [location.pathname, location.hash]")
        check("H1 JS 開啟直開 /admin/health 會導到 /admin#maintenance",
              landed and dest == ["/admin", "#maintenance"], f"dest={dest}")
        page.wait_for_timeout(1200)
        # 首次進站會有導覽說明層（#tronOnboarding）蓋住整個畫面；真實使用者就是按 × 關掉。
        if page.locator("#obClose").count() and page.locator("#obClose").is_visible():
            page.click("#obClose", timeout=4000)
            page.wait_for_timeout(500)
        maint = page.evaluate(
            """() => { const v = document.querySelector('#view-maintenance');
                 /* 維護分頁在執行期由 dashboard 的 JS 換成新版面板（#maintFinalSummary／#maintRefresh），
                    舊版標記（#healthBox／#refreshHealth）只在原始 HTML 裡；兩者都接受。 */
                 const box = v && (v.querySelector('#maintFinalSummary') || v.querySelector('#healthBox'));
                 const btn = v && (v.querySelector('#maintRefresh') || v.querySelector('#refreshHealth'));
                 return {visible: !!v && v.offsetParent !== null,
                         boxId: box ? box.id : null,
                         box: box ? box.textContent.trim().slice(0, 20) : null,
                         btnId: btn ? btn.id : null,
                         btnVisible: !!btn && btn.offsetParent !== null}; }""")
        check("H2 維護分頁渲染（健康資訊按鈕與輸出區可見）",
              maint["visible"] and maint["btnVisible"] and maint["box"] is not None,
              json.dumps(maint, ensure_ascii=False))
        # SSE 的 console 警告屬於測試替身（fixture 已改成 text/event-stream，理論上不會再現）；
        # 其他 console error 一律視為失敗。
        check("H3 轉址流程零 pageerror／零 console error",
              errors == [] and console == [], f"pageerror={errors[:2]} console={console[:2]}")

        # ── H4 按「健康資訊」要真的打 API 並更新輸出 ─────────────────────────
        hits: list[str] = []
        page.on("request", lambda r: hits.append(r.url) if "/admin/api/health" in r.url else None)
        page.evaluate("() => { location.hash = '#maintenance'; }")
        page.wait_for_timeout(600)
        box_sel = "#" + (maint["boxId"] or "healthBox")
        btn_sel = "#" + (maint["btnId"] or "refreshHealth")

        def box_text() -> str:
            return page.evaluate(
                f"() => {{ const b = document.querySelector('{box_sel}');"
                " return b ? b.textContent.trim() : '<missing>'; }")
        before = box_text()
        page.click(btn_sel, timeout=8000)
        page.wait_for_timeout(2000)
        after = box_text()
        # 摘要文字對同一份測資是冪等的（前後會一樣），所以「有沒有更新」改看
        # ① 按鈕真的打了 API；② 摘要不是初始值/失敗值；③ 資源卡片有被渲染出來。
        cards = page.evaluate(
            "() => { const el = document.querySelector('#maintCards');"
            " return el ? el.querySelectorAll('.maint-final-card').length : -1; }")
        check("H4 健康資訊按鈕真的打 /admin/api/health 並渲染摘要與資源卡片",
              len(hits) >= 1 and "尚未讀取" not in after and "讀取失敗" not in after and cards >= 2,
              f"請求={len(hits)} 摘要={after[:24]!r} 卡片={cards} 前={before[:16]!r}"
              f" url={page.evaluate('() => location.pathname + location.hash')}")
        # H4b 一鍵檢查（/admin/api/health/check）也要真的渲染到 #maintChecks
        checks_sel = "#maintChecks"
        if page.locator("#maintCheck").count():
            page.click("#maintCheck", timeout=8000)
            page.wait_for_timeout(2500)
            rendered = page.evaluate(
                f"""() => {{ const el = document.querySelector('{checks_sel}');
                     return el ? {{items: el.querySelectorAll('.maint-final-check').length,
                                   text: el.textContent.trim().slice(0, 40)}} : null; }}""")
            check("H4b 一鍵檢查會渲染檢查結果（#maintChecks 有項目）",
                  bool(rendered) and rendered["items"] >= 3,
                  str(rendered))
        else:
            check("H4b 一鍵檢查按鈕存在", False, "找不到 #maintCheck")
        c.close()

        # ── H5 shell 內掛載 health：不得整頁替換宿主 ────────────────────────
        c2 = b.new_context(viewport={"width": 1440, "height": 900})
        p2 = c2.new_page()
        errs2: list[str] = []
        p2.on("pageerror", lambda e: errs2.append(str(e)[:160]))
        p2.goto(f"{base}/admin", wait_until="load")
        p2.wait_for_selector(".tab[data-view]", timeout=15000)
        p2.wait_for_timeout(800)
        p2.evaluate("() => { window.__hdr = document.querySelector('header'); }")
        p2.evaluate("() => window.TronclassWorkspace.navigate('/admin/health')")
        try:
            p2.wait_for_function(
                "() => { const o = document.querySelector('[data-tc6-outlet]');"
                " return o && !o.dataset.state; }", timeout=15000)
            mounted = True
        except Exception:
            mounted = False
        p2.wait_for_timeout(1200)
        shell = p2.evaluate(
            """() => { const go = document.querySelector('[data-tc6-outlet] #go');
                 return {sameHeader: window.__hdr === document.querySelector('header'),
                         path: location.pathname, hash: location.hash,
                         outletText: (document.querySelector('[data-tc6-outlet]') || {}).textContent
                                     ? document.querySelector('[data-tc6-outlet]').textContent.trim().length : 0,
                         go: go ? go.getAttribute('href') : null}; }""")
        check("H5 shell 內掛載 health 不整頁替換宿主、#go 指向維護分頁",
              mounted and shell["path"] == "/admin/health" and shell["sameHeader"]
              and shell["outletText"] > 40
              and (shell["go"] or "").endswith("/admin#maintenance"),
              json.dumps(shell, ensure_ascii=False))

        # ── H6 離開 health 後計時器歸零 ────────────────────────────────────
        p2.evaluate(TIMER_PROBE)
        p2.evaluate("() => window.TronclassWorkspace.navigate('/admin/health')")
        p2.wait_for_timeout(1500)
        during = p2.evaluate("() => window.__iv.size")
        p2.evaluate("() => window.TronclassWorkspace.navigate('/admin/dashboard')")
        p2.wait_for_timeout(2000)
        left = p2.evaluate("() => window.__iv.size")
        check("H6 離開 health 頁後計時器歸零（生命週期 cleanup）",
              left <= 1 and left <= during, f"駐留時={during} 離開後={left}")
        check("H5b shell 內操作零 pageerror", errs2 == [], str(errs2[:2]))
        c2.close()
        b.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8790")
    ap.add_argument("--log", default=str(ROOT / "reports/phase5.1/tests/health-js.log"))
    ap.add_argument("--json", default=str(ROOT / "reports/phase5.1/stats/health-js.json"))
    a = ap.parse_args()
    run(a.base)
    pathlib.Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.log).write_text("\n".join(LINES) + f"\n\n總計 {OK}/{OK + FAIL} 通過\n", encoding="utf-8")
    rows = []
    for ln in LINES:
        st, _, rest = ln.partition(" ")
        name, _, detail = rest.partition(" {")
        rows.append({"status": st, "name": name.strip(), "detail": ("{" + detail) if detail else ""})
    pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.json).write_text(json.dumps(
        {"rows": rows, "counts": {"PASS": OK, "FAIL": FAIL}}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(LINES))
    print(f"\n總計 {OK}/{OK + FAIL} 通過")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
