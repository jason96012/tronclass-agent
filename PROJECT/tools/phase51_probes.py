#!/usr/bin/env python3
"""Phase 5.1 個案探針：把「人工判定」用可重跑的腳本留下證據。

用法：
  PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase51_probes.py [--base URL] [--log PATH]

每個 probe 都印出「修復／判定所需要的原始數據」，輸出同時寫入
reports/phase5.1/evidence/probes.log，供 DEFECTS.md 的每一筆引用。
"""
from __future__ import annotations

import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT: list[str] = []


def say(tag: str, payload) -> None:
    line = f"{tag} {payload}"
    OUT.append(line)
    print(line)


def list_probe(browser, base: str) -> None:
    """P1：作業頁進出 5 次，監聽器是否累積成洩漏（P-51-02 的證據）。"""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.add_init_script("""
      window.__p51 = {add: 0, rm: 0, iv: new Set(), types: {}};
      const aE = EventTarget.prototype.addEventListener;
      EventTarget.prototype.addEventListener = function (t, f, o) {
        window.__p51.add++;
        if (this === window || this === document) {
          const k = (this === window ? 'win:' : 'doc:') + t + (o && o.signal ? ' [signal]' : ' [NO-SIGNAL]');
          window.__p51.types[k] = (window.__p51.types[k] || 0) + 1;
        }
        return aE.apply(this, [t, f, o]);
      };
      const rE = EventTarget.prototype.removeEventListener;
      EventTarget.prototype.removeEventListener = function (...a) { window.__p51.rm++; return rE.apply(this, a); };
      const si = window.setInterval.bind(window), ci = window.clearInterval.bind(window);
      window.setInterval = function (...a) { const id = si(...a); window.__p51.iv.add(id); return id; };
      window.clearInterval = function (id) { window.__p51.iv.delete(id); return ci(id); };
    """)
    page.goto(f"{base}/admin", wait_until="load")
    page.wait_for_selector(".tab[data-view]", timeout=15000)
    page.wait_for_timeout(1500)
    snap = "() => ({net: window.__p51.add - window.__p51.rm, iv: window.__p51.iv.size, types: window.__p51.types})"
    say("P1 base      ", page.evaluate(snap))
    for k in range(5):
        page.evaluate("() => { window.__p51.types = {}; }")
        page.evaluate("() => window.TronclassWorkspace.navigate('/admin/homework')")
        page.wait_for_timeout(1400)
        inside = page.evaluate(snap)
        page.evaluate("() => window.TronclassWorkspace.navigate('/admin/dashboard')")
        page.wait_for_timeout(1000)
        say(f"P1 cycle{k + 1} in ", inside)
        say(f"P1 cycle{k + 1} out", page.evaluate(snap))
    say("P1 verdict    ", "全域新增必須全部是 [signal]；[NO-SIGNAL] 會逐輪累積 → 洩漏")
    ctx.close()


def ladder_probe(browser, base: str) -> None:
    """P2：通知頁「作業提醒階梯」預設值按鈕是否真的重建輸入列（N-51-02）。"""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(f"{base}/admin/notifications", wait_until="load")
    page.wait_for_timeout(2500)
    js = """() => ({rows: document.querySelectorAll('#hwLadderRows input[data-hw-stage]').length,
                   vals: [...document.querySelectorAll('#hwLadderRows input[data-hw-stage]')].map(i => i.value)})"""
    say("P2 before     ", page.evaluate(js))
    for i in (0, 1):
        page.evaluate("(i) => { const b = [...document.querySelectorAll('[data-hw-ladder]')][i]; b && b.click(); }", i)
        page.wait_for_timeout(800)
        say(f"P2 after preset{i + 1}", page.evaluate(js))
    ctx.close()


def files_probe(browser, base: str) -> None:
    """P3：timetable 的 CSV 匯入／下載是「掃描器看不到」還是真的沒接線（N-51-01）。"""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    page.goto(f"{base}/admin/timetable", wait_until="load")
    page.wait_for_timeout(2500)
    # 「匯入／下載 CSV」只存在於編輯模式（#editor 進入前 display:none、尺寸 0×0）：
    # 使用者必經路徑是「編輯課表」→ 模板與 CSV 工具列出現。桌機上 #fileTools 是行動版折疊鈕（display:none）。
    page.click("#editBtn")
    page.wait_for_timeout(1200)
    try:
        with page.expect_download(timeout=8000) as dl:
            page.click("#downloadCsvBtn")
        say("P3 download   ", f"檔名={dl.value.suggested_filename}")
    except Exception as exc:                                   # noqa: BLE001
        say("P3 download   ", f"沒有觸發下載：{type(exc).__name__}")
    try:
        with page.expect_file_chooser(timeout=8000) as fc:
            page.click("#importCsvBtn")
        say("P3 fileChooser", f"multiple={fc.value.is_multiple()}")
    except Exception as exc:                                   # noqa: BLE001
        say("P3 fileChooser", f"沒有開檔案選擇器：{type(exc).__name__}")
    ctx.close()


def bulletins_probe(browser, base: str) -> None:
    """P4：公告頁「取消／全部」的可見性與狀態（N-51-03）。"""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(f"{base}/admin/bulletins", wait_until="load")
    page.wait_for_timeout(2500)
    say("P4 controls   ", page.evaluate("""() => [...document.querySelectorAll('button')]
        .filter(b => /^(取消|全部)$/.test((b.textContent || '').trim()))
        .map(b => ({t: b.textContent.trim(), id: b.id, cls: b.className,
                    rect: [Math.round(b.getBoundingClientRect().width), Math.round(b.getBoundingClientRect().height)]}))"""))
    ctx.close()


def mobile_probe(browser, base: str) -> None:
    """P5：手機版作業頁的搜尋框收合與行動版篩選鈕（N-51-05）。"""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(f"{base}/admin/homework", wait_until="load")
    page.wait_for_timeout(2500)
    say("P5 mobile     ", page.evaluate("""() => { const s = document.querySelector('#searchInput');
        return {search: s ? [Math.round(s.getBoundingClientRect().width), Math.round(s.getBoundingClientRect().height)] : null,
                filters: document.querySelectorAll('.filter-tab').length,
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth}; }"""))
    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8790")
    ap.add_argument("--log", default=str(ROOT / "reports/phase5.1/evidence/probes.log"))
    a = ap.parse_args()
    base = a.base.rstrip("/")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for fn in (list_probe, ladder_probe, files_probe, bulletins_probe, mobile_probe):
            say(f"--- {fn.__name__}", "")
            fn(browser, base)
        browser.close()
    p = pathlib.Path(a.log)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(OUT) + "\n", encoding="utf-8")
    print(f"\n寫出 {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
