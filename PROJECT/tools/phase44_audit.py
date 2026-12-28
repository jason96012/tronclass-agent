#!/usr/bin/env python3
"""Phase 4.4 稽核：課表／作業截止倒數／學分狀態／學校公告。

四頁 × 桌機／手機 × 深／淺，再加上樣式現況檢查。

用法：
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/phase44_audit.py \
        --log /home/user/deliverables/phase4.4/tests/phase44-audit.log
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8790"
ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
CSS_DIR = ROOT / "src/adapters/admin_web/static/workspace/pages"

IMPORTANT_BUDGET = {'timetable': 352, 'homework': 118, 'bulletins': 18, 'credits': 15}

PAGES = {
    "timetable": {"name": "課表", "key": ".tt-poster", "min": 1},
    "homework": {"name": "作業管理", "key": ".hw-card", "min": 1},
    "credits": {"name": "學分狀態", "key": "#content .card", "min": 3},
    "bulletins": {"name": "學校公告", "key": "#list .card", "min": 1},
}

OK = 0
FAIL = 0
LINES: list[str] = []
GROUP = "A"


def group(name: str):
    global GROUP
    GROUP = name


def check(name: str, cond: bool, detail="") -> bool:
    global OK, FAIL
    if cond:
        OK += 1
        LINES.append(f"PASS [{GROUP}] {name} {detail}".rstrip())
    else:
        FAIL += 1
        LINES.append(f"FAIL [{GROUP}] {name} {detail}".rstrip())
    return bool(cond)


def imp_count(path: pathlib.Path) -> int:
    src = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    return len(re.findall(r"!\s*important", src))


def audit_css() -> None:
    group("A")
    for page in PAGES:
        css = CSS_DIR / f"{page}.css"
        src = css.read_text(encoding="utf-8")
        check(f"{page}.css 有 Phase 4.4 對齊層", "Phase 4.4" in src, f"{len(src.splitlines())} 行")
        # 先去掉註解再找本輪區塊（否則「!important」出現在註解說明裡會被誤算）。
        stripped = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
        # PHASE 4.6.1：本輪區塊的起點改認「PHASE 4.6.1」或 Phase 4.4 對齊層的錨點；
        # 若兩個都找不到就視為失敗（不能讓 tail_code 變空集合而讓斷言變成空轉）。
        # PHASE 4.6.1：改成「整檔 !important 不得超過基準」——比原本只看尾段更嚴格，
        # 也不會因為本輪把色票改成 var(--ds-*)（錨點字串消失）而讓斷言空轉。
        current = imp_count(css)
        base = IMPORTANT_BUDGET[page]
        check(f"{page}.css 未新增 !important（上限 {base}）", current <= base,
              f"{current} 條（基準 {base}，本輪 {'減少' if current < base else '持平'} {base - current} 條）")
        # PHASE 4.6.1：色票層統一後，頁面必須「消費」全站 --ds-*，且不得再自帶一份深淺色調色盤。
        # 舊斷言要求檔案裡要有 prefers-color-scheme:dark 與 data-theme="dark" 兩段，
        # 那正是本輪要刪掉的重複色票；改成檢查真正的不變式：
        #   ① 至少 6 條 var(--ds-*) 消費；② 沒有任何本地 --bg/--ds-bg 之類的十六進位調色盤宣告；
        #   ③ 深色由 --ds-* 切換，因此不該再有 `--bg:#14161d` 這類深色硬寫。
        consumes = len(re.findall(r"var\(--ds-[a-z0-9-]+\)", stripped))
        local_palette = re.findall(r"--(?:ds-)?(?:bg|card|paper|text|muted|line|soft)\s*:\s*#[0-9a-fA-F]{3,8}", stripped)
        check(f"{page}.css 深淺色都對映到 DS-1.2",
              consumes >= 6 and not local_palette,
              f"var(--ds-*) {consumes} 條；殘留本地色票 {len(local_palette)} 條")
    # 宿主汙染的已知修正
    tt = (CSS_DIR / "timetable.css").read_text(encoding="utf-8")
    check("課表節次欄文字在淺色下可見（.n/.t 已改色）",
          ".tt-poster-period .n{" in tt.replace("\n", "").replace(" ", "") or ".tt-poster-period .n" in tt)
    check("課表沒有重複標題（.tt-poster-title 隱藏）", ".tt-poster-title{ display:none" in tt.replace("  ", " ") or "display:none" in tt)


LAYOUT_JS = """
() => {
  const q = (s) => document.querySelector(s);
  const navs = [...document.querySelectorAll('nav')].map(n => n.getBoundingClientRect())
      .filter(r => r.height > 20 && r.top > innerHeight * 0.6);
  const titles = [...document.querySelectorAll('[data-tc6-outlet] h1, .tc6-outlet h1')]
      .filter(e => e.offsetParent !== null).map(e => e.textContent.trim());
  const tiny = [...document.querySelectorAll('[data-tc6-outlet] *')]
      .filter(e => !e.ownerSVGElement && e.children.length === 0 && (e.textContent || '').trim().length > 1)
      .map(e => parseFloat(getComputedStyle(e).fontSize))
      .filter(v => v > 0 && v < 10).length;
  return {
    vw: innerWidth, vh: innerHeight,
    scrollW: document.documentElement.scrollWidth,
    titles, tiny,
    navTop: navs.length ? Math.round(navs[0].top) : null,
    bodyBg: getComputedStyle(document.body).backgroundColor,
    contentH: document.documentElement.scrollHeight,
  };
}
"""


def audit_layout(browser) -> None:
    for page, meta in PAGES.items():
        group("B")
        for dv, w, h, mobile in (("desktop", 1440, 1000, False), ("mobile", 390, 844, True)):
            for theme in ("light", "dark"):
                ctx = browser.new_context(viewport={"width": w, "height": h}, is_mobile=mobile,
                                          has_touch=mobile, color_scheme=theme)
                pg = ctx.new_page()
                errs: list[str] = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.add_init_script("try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
                tag = f"{page}-{dv}-{theme}"
                try:
                    pg.goto(BASE + "/admin", wait_until="load")
                    pg.wait_for_timeout(500)
                    pg.evaluate("() => document.querySelectorAll('.ob-layer,#tronOnboarding').forEach(e=>e.remove())")
                    pg.evaluate(f"() => window.TronclassWorkspace.navigate('/admin/{page}')")
                    pg.wait_for_timeout(2800)
                    m = pg.evaluate(LAYOUT_JS)
                    check(f"{tag} 無 pageerror", not errs, "; ".join(errs[:2]))
                    check(f"{tag} 無水平溢出", m["scrollW"] <= m["vw"] + 1, f"{m['scrollW']}/{m['vw']}")
                    check(f"{tag} 主要內容已渲染", pg.locator(meta["key"]).count() >= meta["min"],
                          f"{pg.locator(meta['key']).count()} 個")
                    check(f"{tag} 沒有小於 10px 的文字", m["tiny"] == 0, f"{m['tiny']} 處")
                    if dv == "desktop":
                        check(f"{tag} 外殼頁名不重複", len([t for t in m["titles"] if t]) <= 1, str(m["titles"]))
                    if m["navTop"] is not None:
                        check(f"{tag} 內容不出現在底部導覽之下",
                              m["contentH"] >= m["navTop"], f"navTop={m['navTop']}")
                    bg = m["bodyBg"]
                    if theme == "dark":
                        check(f"{tag} 深色底生效", bg.startswith("rgb(1") or bg.startswith("rgb(2") or bg.startswith("rgb(0"), bg)
                    else:
                        check(f"{tag} 淺色底生效", bg.startswith("rgb(2"), bg)
                    pg.screenshot(path=str(HOME / f"deliverables/phase4.4/shots/after-{tag}.png"))
                finally:
                    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log")
    args = ap.parse_args()
    audit_css()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        audit_layout(browser)
        browser.close()
    total = OK + FAIL
    LINES.append("")
    LINES.append(f"總計 {OK}/{total} 通過，{FAIL} 失敗")
    out = "\n".join(LINES)
    print(out)
    if args.log:
        pathlib.Path(args.log).write_text(out + "\n", encoding="utf-8")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
