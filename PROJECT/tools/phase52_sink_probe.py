#!/usr/bin/env python3
"""Phase 5.2 證據補充：`?token=` 落地的「舊寫法 vs 新寫法」對照（可重跑）。

用途：F-52-02 的修復前後差異，用同一支探針在 fixture 上量。
  A) 舊寫法（5536217 之前的程式碼片段，於頁面內執行）→ token 會留在 localStorage
  B) 新寫法（本階段修好的頁面，直接載入）        → token 不落地

用法：python3 tools/phase52_sink_probe.py [--base URL]
輸出：reports/phase5.2/evidence/token-sink-probe.log
"""
from __future__ import annotations

import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/phase5.2/evidence/token-sink-probe.log"
LINES: list[str] = []

# 5536217 之前 5 個頁面裡的舊寫法（等價片段）
OLD_SNIPPET = """
(tokArg) => {
  var LS_SESSION = 'tronclass_admin_session';
  /* 注意：修好的頁面會在載入時把 ?token= 從網址移除，所以要模擬「舊版看到 token」的狀態，
     直接把值傳進來（等價於舊版 `u.searchParams.get('token')` 拿到的結果）。 */
  var token = tokArg;
  if (token) { localStorage.setItem(LS_SESSION, token); }        // 舊寫法
  window.tronAdminToken = function(){ return (localStorage.getItem(LS_SESSION) || '').trim(); };  // 舊寫法
  return {ls: localStorage.getItem(LS_SESSION), tok: window.tronAdminToken()};
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8790")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.goto(f"{base}/admin/logs?token=SINK-PROBE", wait_until="load")
        page.wait_for_timeout(800)
        old = page.evaluate(OLD_SNIPPET, 'SINK-PROBE')
        LINES.append(f"A) 舊寫法（原始碼片段）：{old}")
        page.evaluate("() => { localStorage.removeItem('tronclass_admin_session'); }")
        page.goto(f"{base}/admin/logs?token=SINK-PROBE", wait_until="load")
        page.wait_for_timeout(1200)
        new = page.evaluate("""() => ({ls: localStorage.getItem('tronclass_admin_session'),
                                      tok: (typeof window.tronAdminToken === 'function') ? window.tronAdminToken() : ''})""")
        LINES.append(f"B) 新寫法（本階段修好的頁面）：{new}")
        verdict = ("PASS：舊寫法會落地、新寫法不落地（修復有效）"
                   if old.get("ls") == "SINK-PROBE" and new.get("ls") is None and new.get("tok") == ""
                   else "FAIL：與預期不符")
        LINES.append("結論：" + verdict)
        print("\n".join(LINES))
        ctx.close()
        b.close()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(LINES) + "\n", encoding="utf-8")
    print("寫出", OUT)
    return 0 if "PASS" in LINES[-1] else 1


if __name__ == "__main__":
    sys.exit(main())
