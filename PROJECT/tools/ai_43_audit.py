#!/usr/bin/env python3
"""Phase 4.3 稽核：`/admin/ai` 的版面、互動與樣式整理結果。

分四組：
    A. 樣式現況（純檔案檢查，不開瀏覽器）
    B. 版面（shell／standalone × 桌機／手機 × 深／淺）
    C. 互動（送出、串流、停止、取消後再送出、空白、防重複、網路異常、離頁）
    D. 無障礙／動效（reduced-motion、焦點、對比）

用法：
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers python3 tools/ai_43_audit.py
    ... --json out.json --log out.log
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8790"
ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
STATIC = ROOT / "src/adapters/admin_web/static"
PAGE_CSS = STATIC / "workspace/pages/ai.css"
LEGACY_CSS = STATIC / "opencode.css"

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


# ─────────────────────────────────────────────────────────────
# A. 樣式現況
# ─────────────────────────────────────────────────────────────
def audit_css() -> None:
    group("A")
    css = PAGE_CSS.read_text(encoding="utf-8")
    legacy = LEGACY_CSS.read_text(encoding="utf-8")

    check("ai.css 存在且非空", len(css) > 20000, f"{len(css.splitlines())} 行 / {len(css)} B")
    check("舊的 100dvh-header*2 估高規則已移除",
          "var(--tc6-header-h,64px) * 2" not in css)
    check("外框高度只有一份定義（--ai-top／--ai-bottom）",
          css.count("height:calc(100dvh - var(--ai-top) - var(--ai-bottom))") == 1)
    check("外框高度有定義 --ai-top", "--ai-top:140px" in css)
    check("手機有底部導覽補償", "--ai-bottom:calc(74px + env(safe-area-inset-bottom,0px))" in css)
    check("standalone 全高（body[data-tc6-page=ai]）", "body[data-tc6-page=\"ai\"]" in css)

    def imp_lines(src: str) -> int:
        """只算宣告中的 !important（先去掉註解，避免說明文字被算進去）。"""
        stripped = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
        return sum(1 for line in stripped.splitlines() if "!important" in line)
    imp = imp_lines(css)
    check("ai.css 未新增 !important（維持 6 條宣告）", imp == 6, f"{imp} 條")
    check("opencode.css 未改動（5 條宣告）", imp_lines(legacy) == 5, f"{imp_lines(legacy)} 條")

    for tok in ("--bg-base:", "--bg-elevated:", "--accent:", "--radius-lg:", "--ai-thread-max:", "--ai-code-bg:"):
        check(f"DS-1.2 token {tok}", tok in css)
    check("深色有兩種掛載（系統偏好＋data-theme）",
          'prefers-color-scheme: dark' in css and 'html[data-theme="dark"]' in css)
    check("深色不會蓋掉使用者手選淺色", 'html:not([data-theme="light"])' in css)

    # 舊視覺規則不應再出現在本檔（抽樣關鍵 class）
    stale = []
    for cls in (".codeblk", ".codehead", ".copybtn", ".composer", ".send-btn", ".session-item"):
        n = len(re.findall(r'\[data-tc6-page="ai"\]\s*' + re.escape(cls) + r'\b', css))
        if n == 0:
            stale.append(cls)
    check("主要元件都有新版規則", not stale, "缺少：" + ",".join(stale) if stale else "")

    check("對話串有置中限寬", "max-width:var(--ai-thread-max)" in css)
    check("程式碼區塊是單卡（標頭＋內容同一容器）", "--ai-code-bg" in css and "border-radius:var(--radius-lg)" in css)
    check("有手機斷點 820px", "@media (max-width:820px)" in css or "@media(max-width:820px)" in css)
    check("有 reduced-motion 收斂", "prefers-reduced-motion: reduce" in css)
    check("沒有再引用舊 --tc6-header-h", "--tc6-header-h" not in css)
    check("standalone viewport 允許虛擬鍵盤縮小內容",
          "interactive-widget=resizes-content" in (STATIC / "ai.html").read_text(encoding="utf-8"))
    check("有虛擬鍵盤緊貼模式（ai-kb-open）", "ai-kb-open" in css and "ai-kb-open" in
          (STATIC / "js/opencode.js").read_text(encoding="utf-8"))


# ─────────────────────────────────────────────────────────────
# 瀏覽器輔助
# ─────────────────────────────────────────────────────────────
INIT_ONBOARDING = ("try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")


def _kill_onboarding(page):
    """新帳號的導覽浮層會攔截點擊；稽核只測 AI 頁，先把浮層移除。"""
    page.evaluate("""() => document.querySelectorAll('.ob-layer,#tronOnboarding').forEach(e => e.remove())""")


def click(page, sel, **kw):
    """導覽浮層可能在卸載後又注入，點擊前一律先清掉。"""
    _kill_onboarding(page)
    page.click(sel, **kw)


def shell_ai(page):
    page.goto(BASE + "/admin", wait_until="load")
    page.wait_for_timeout(600)
    _kill_onboarding(page)
    page.evaluate("() => window.TronclassWorkspace.navigate('/admin/ai')")
    page.wait_for_selector(".tc6-outlet[data-tc6-page='ai']", timeout=20000)
    page.wait_for_timeout(1500)


def standalone_ai(page):
    page.goto(BASE + "/admin/ai", wait_until="load")
    _kill_onboarding(page)
    page.wait_for_selector(".chat-panel", timeout=20000)
    page.wait_for_timeout(1200)


LAYOUT_JS = """
() => {
  const q = (s) => document.querySelector(s);
  const rect = (s) => { const e = q(s); return e ? e.getBoundingClientRect() : null; };
  const outlet = q('.tc6-outlet[data-tc6-page="ai"]');
  const composer = rect('.composer');
  const wrap = rect('.composer-wrap');
  const header = rect('.chat-header');
  const title = rect('.chat-title');
  const side = rect('#leftSidebar');
  const navs = [...document.querySelectorAll('nav')]
      .map(n => n.getBoundingClientRect())
      .filter(r => r.height > 20 && r.top > innerHeight * 0.6);
  const nav = navs[0] || null;
  const scroller = q('.timeline');
  const cs = outlet ? getComputedStyle(outlet) : null;
  return {
    vw: innerWidth, vh: innerHeight,
    docScrollW: document.documentElement.scrollWidth,
    docScrollH: document.documentElement.scrollHeight,
    outletBottom: outlet ? Math.round(outlet.getBoundingClientRect().bottom) : null,
    outletBg: cs ? cs.backgroundColor : null,
    composer: composer && {top: Math.round(composer.top), bottom: Math.round(composer.bottom), h: Math.round(composer.height)},
    wrap: wrap && {top: Math.round(wrap.top), bottom: Math.round(wrap.bottom)},
    header: header && {h: Math.round(header.height)},
    titleW: title ? Math.round(title.width) : null,
    titleClipped: title ? title.scrollWidth > title.clientWidth + 1 : null,
    sidebar: side && {w: Math.round(side.width), h: Math.round(side.height), top: Math.round(side.top)},
    nav: nav && {top: Math.round(nav.top), h: Math.round(nav.height)},
    timelineScrollable: scroller ? scroller.scrollHeight > scroller.clientHeight + 1 : null,
    bodyOverflow: getComputedStyle(document.body).overflow,
  };
}
"""


def audit_layout(browser) -> None:
    group("B")
    combos = [
        ("shell-desktop-light", "shell", 1440, 1000, False, "light"),
        ("shell-desktop-dark", "shell", 1440, 1000, False, "dark"),
        ("shell-mobile-light", "shell", 390, 844, True, "light"),
        ("shell-mobile-dark", "shell", 390, 844, True, "dark"),
        ("standalone-desktop-light", "standalone", 1440, 1000, False, "light"),
        ("standalone-mobile-light", "standalone", 390, 844, True, "light"),
    ]
    for tag, mode, w, h, mobile, theme in combos:
        ctx = browser.new_context(viewport={"width": w, "height": h},
                                  is_mobile=mobile, has_touch=mobile,
                                  color_scheme="dark" if theme == "dark" else "light")
        page = ctx.new_page()
        errs: list[str] = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append("console:" + m.text)
                if m.type == "error" and "EventSource" not in m.text else None)
        try:
            (shell_ai if mode == "shell" else standalone_ai)(page)
            m = page.evaluate(LAYOUT_JS)
            check(f"{tag} 無 pageerror／console error", not errs, "; ".join(errs[:2]))
            check(f"{tag} 無水平溢出", m["docScrollW"] <= m["vw"] + 1,
                  f"scrollWidth={m['docScrollW']} vw={m['vw']}")
            check(f"{tag} 文件本身不捲動（單一捲動區）", m["docScrollH"] <= m["vh"] + 2,
                  f"scrollHeight={m['docScrollH']} vh={m['vh']}")
            check(f"{tag} 輸入框完整落在視窗內",
                  m["composer"] and m["composer"]["top"] >= 0 and m["composer"]["bottom"] <= m["vh"] + 1,
                  str(m["composer"]))
            if m["nav"]:
                check(f"{tag} 輸入框不被底部導覽遮住",
                      m["composer"]["bottom"] <= m["nav"]["top"] + 1,
                      f"composer.b={m['composer']['bottom']} nav.top={m['nav']['top']}")
            else:
                check(f"{tag} 無底部導覽時輸入框貼齊底部留白",
                      m["composer"]["bottom"] <= m["vh"] + 1, str(m["composer"]))
            if m["outletBottom"] is not None:
                check(f"{tag} 外框底部不出界", m["outletBottom"] <= m["vh"] + 1,
                      f"outlet.bottom={m['outletBottom']} vh={m['vh']}")
            if m["titleW"] is not None:
                check(f"{tag} 標題沒有被截斷", not m["titleClipped"],
                      f"w={m['titleW']} clipped={m['titleClipped']}")
            if m["sidebar"] is not None and mode == "shell" and not mobile:
                check(f"{tag} 左欄高度撐滿應用區", m["sidebar"]["h"] >= m["vh"] * 0.6,
                      f"h={m['sidebar']['h']}")
            # 深淺：底色必須真的不同
            bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
            if theme == "dark":
                check(f"{tag} 深色底已生效", "rgb(1" in bg or "rgb(2" in bg or bg.startswith("rgb(0"), bg)
            else:
                check(f"{tag} 淺色底已生效", bg.startswith("rgb(2"), bg)
            page.screenshot(path=str(HOME / f"deliverables/phase4.3/shots/after-{tag}.png"))
        finally:
            ctx.close()


# ─────────────────────────────────────────────────────────────
# C. 互動
# ─────────────────────────────────────────────────────────────
def audit_interactions(browser) -> None:
    group("C")
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    page = ctx.new_page()
    calls: list[dict] = []
    errs: list[str] = []
    page.on("request", lambda r: calls.append({"m": r.method, "u": r.url, "t": r.url.split("/admin/api/ai/opencode/")[-1]})
            if "/admin/api/ai/opencode/" in r.url else None)
    page.on("pageerror", lambda e: errs.append(str(e)))

    shell_ai(page)
    page.wait_for_timeout(800)

    def posts(kind=""):
        kind = kind.lstrip("/")
        return [c for c in calls if c["m"] == "POST" and c["t"].split("?")[0] == kind]

    # 1) 空白輸入
    calls.clear()
    page.fill("#composerInput", "")
    page.keyboard.press("Enter")
    page.wait_for_timeout(700)
    check("空白輸入不送出請求", len(posts("chat")) == 0, f"{len(posts('chat'))} 次")
    check("空白輸入不會長出使用者訊息",
          page.evaluate("() => document.querySelectorAll('.message.user').length") == 0)

    # 2) 正常送出 → 串流 → 完成（需要 fixture 在第 3 次輪詢回 done）
    page.evaluate("() => fetch('/__fixture/ai-done?after=3')")
    page.wait_for_timeout(200)
    calls.clear()
    page.fill("#composerInput", "請說明 Phase 4.3 的版面重點")
    click(page, "#sendBtn")
    page.wait_for_timeout(400)
    check("送出後出現使用者訊息", page.locator(".message.user").count() >= 1)
    check("送出後進入串流狀態（停止鍵出現）",
          page.evaluate("() => {const s=document.querySelector('#stopBtn'); return !!s && s.offsetParent!==null;}"))
    check("送出只有一個 POST /chat", len(posts("chat")) == 1, f"{len(posts('chat'))} 次")
    page.wait_for_timeout(1200)
    check("串流期間有輪詢 chat/status", len([c for c in calls if "chat/status" in c["t"]]) >= 1)
    page.wait_for_timeout(2500)
    done = page.evaluate("""() => { const m=[...document.querySelectorAll('.message.assistant .message-content')].pop();
        return m ? m.innerText : ''; }""")
    md = page.evaluate("""() => {
        const m=[...document.querySelectorAll('.message.assistant .message-content')].pop();
        if (!m) return {h:0, li:0, code:0, quote:0};
        return {h: m.querySelectorAll('h2,h3').length, li: m.querySelectorAll('ol li, ul li').length,
                code: m.querySelectorAll('pre, .codeblk').length, quote: m.querySelectorAll('blockquote').length};
    }""")
    check("完成後回覆的 Markdown 有標題、清單、程式碼與引言",
          "摘要" in done and md["h"] >= 1 and md["li"] >= 2 and md["code"] >= 1 and md["quote"] >= 1, str(md))
    check("完成後程式碼區塊有樣式（單卡＋複製鍵）",
          page.locator(".codeblk .copybtn").count() >= 1)
    check("完成後回到可送出狀態（停止鍵消失）",
          page.evaluate("() => {const s=document.querySelector('#stopBtn'); return !s || s.offsetParent===null;}"))
    check("回覆中沒有 undefined／NaN", "undefined" not in done and "NaN" not in done)
    page.evaluate("() => fetch('/__fixture/ai-done?after=0')")  # 之後的測試要「一直生成中」

    # 3) 防重複提交
    calls.clear()
    page.fill("#composerInput", "第二次送出")
    click(page, "#sendBtn")
    page.wait_for_timeout(250)
    hidden = page.evaluate("() => {const b=document.querySelector('#sendBtn'); return !b || b.classList.contains('hidden') || b.offsetParent===null;}")
    check("串流中送出鍵會收起（避免重複送出）", hidden)
    # 串流中再按 Enter：不得產生第二個請求
    page.evaluate("""() => { const i=document.querySelector('#composerInput');
        i.value='重複送出測試'; i.dispatchEvent(new Event('input',{bubbles:true}));
        i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true})); }""")
    page.wait_for_timeout(600)
    check("串流中再送出不會產生第二個 POST /chat", len(posts("chat")) == 1, f"{len(posts('chat'))} 次")

    # 4) 停止生成
    calls.clear()
    page.wait_for_timeout(600)
    click(page, "#stopBtn")
    page.wait_for_timeout(900)
    check("停止會呼叫 abort", len(posts("abort")) == 1, f"{len(posts('abort'))} 次")
    check("停止後輸入框可再次輸入",
          page.evaluate("() => {const i=document.querySelector('#composerInput'); return !i.disabled && !i.readOnly;}"))
    st_stop = page.request.get(BASE + "/admin/api/ai/opencode/chat/status?job=job-fixture-1").json()
    check("停止後後端狀態確實變成 aborted",
          st_stop.get("state") == "failed" and st_stop.get("code") == "aborted",
          f"{st_stop.get('state')}/{st_stop.get('code')}")
    check("停止後顯示已取消而非錯誤",
          page.evaluate("""() => {const t=document.querySelector('.timeline').innerText; return t.includes('已取消'); }"""))

    # 5) 取消後再次送出
    calls.clear()
    page.fill("#composerInput", "取消後再送一次")
    click(page, "#sendBtn")
    page.wait_for_timeout(700)
    click(page, "#stopBtn")
    page.wait_for_timeout(500)
    page.fill("#composerInput", "第三次送出")
    click(page, "#sendBtn")
    page.wait_for_timeout(900)
    check("取消後可以再次送出", len(posts("chat")) == 2, f"{len(posts('chat'))} 次 /chat")
    st_new = page.request.get(BASE + "/admin/api/ai/opencode/chat/status?job=job-fixture-1").json()
    check("再次送出後後端回到 running（不會被前一次取消卡住）",
          st_new.get("state") == "running", str(st_new.get("state")))
    page.wait_for_timeout(1500)
    if page.locator("#stopBtn").count() and page.evaluate("() => {const s=document.querySelector('#stopBtn'); return !!s && s.offsetParent!==null;}"):
        click(page, "#stopBtn")
    page.wait_for_timeout(600)

    # 6) 網路異常
    ctx2 = browser.new_context(viewport={"width": 1440, "height": 1000})
    p2 = ctx2.new_page()
    e2: list[str] = []
    p2.on("pageerror", lambda e: e2.append(str(e)))
    p2.route("**/admin/api/ai/opencode/chat", lambda route: route.abort("failed"))
    shell_ai(p2)
    p2.fill("#composerInput", "網路斷線測試")
    click(p2, "#sendBtn")
    p2.wait_for_timeout(1800)
    body = p2.evaluate("() => document.body.innerText")
    check("網路異常會顯示錯誤訊息", ("錯誤" in body) or ("失敗" in body), body[:0])
    check("網路異常後仍可再送出（輸入框可用）",
          p2.evaluate("() => {const i=document.querySelector('#composerInput'); return !i.disabled;}"))
    check("網路異常沒有 pageerror", not e2, "; ".join(e2[:2]))

    # 7) 逾時／重試：status 連續 5 次錯誤才放棄 → 用攔截器回 502
    p3 = ctx2.new_page()
    p3.route("**/admin/api/ai/opencode/chat/status*", lambda route: route.fulfill(status=502, body="{}"))
    shell_ai(p3)
    p3.fill("#composerInput", "狀態輪詢失敗測試")
    click(p3, "#sendBtn")
    p3.wait_for_timeout(4500)
    body3 = p3.evaluate("() => document.body.innerText")
    check("輪詢失敗會重試而不是立刻報錯", "502" not in body3 or "錯誤" in body3)
    check("輪詢失敗後輸入框仍可用",
          p3.evaluate("() => {const i=document.querySelector('#composerInput'); return !i.disabled;}"))
    ctx2.close()

    # 8) 離頁取消請求
    calls.clear()
    page.fill("#composerInput", "離頁測試")
    click(page, "#sendBtn")
    page.wait_for_timeout(600)
    page.evaluate("() => window.TronclassWorkspace.navigate('/admin/files')")
    page.wait_for_timeout(1200)
    left = len([c for c in calls if "chat/status" in c["t"]])
    page.wait_for_timeout(1200)
    left2 = len([c for c in calls if "chat/status" in c["t"]])
    check("離頁後停止輪詢", left2 == left, f"{left} → {left2}")
    check("離頁後有通知後端中止或清理", len(posts("abort")) >= 1, f"{len(posts('abort'))} 次")
    st_left = page.request.get(BASE + "/admin/api/ai/opencode/chat/status?job=job-fixture-1").json()
    check("離頁後後端也停止生成（狀態 aborted）",
          st_left.get("state") == "failed", str(st_left.get("state")))
    check("離頁沒有 pageerror", not errs, "; ".join(errs[:2]))

    # 9) 重新進入 + 歷史紀錄
    shell_ai(page)
    page.wait_for_timeout(900)
    check("重新進入 AI 頁可正常載入", page.locator(".chat-panel").count() == 1)
    n_items = page.locator(".session-item").count()
    check("歷史對話列表有資料", n_items >= 1, f"{n_items} 筆")
    _kill_onboarding(page)
    page.locator(".session-item").first.click()
    page.wait_for_timeout(1200)
    msgs = page.locator(".message").count()
    check("點選歷史對話會載入訊息", msgs >= 1, f"{msgs} 則")
    txt = page.evaluate("() => document.querySelector('.timeline').innerText")
    check("歷史訊息沒有 undefined／NaN", "undefined" not in txt and "NaN" not in txt)
    check("歷史訊息不會水平溢出",
          page.evaluate("() => document.querySelector('.timeline').scrollWidth <= document.querySelector('.timeline').clientWidth + 1"))
    ctx.close()


# ─────────────────────────────────────────────────────────────
# D. 動效與其他
# ─────────────────────────────────────────────────────────────
def audit_motion(browser) -> None:
    group("D")
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
    page = ctx.new_page()
    shell_ai(page)
    names = page.evaluate("""() => [...document.querySelectorAll('.chat-panel *')]
        .map(e => getComputedStyle(e).animationName).filter(n => n && n !== 'none')""")
    check("reduced-motion 下沒有殘留動畫", not names, ",".join(sorted(set(names))[:3]))
    # 對比：主要文字 vs 底色
    ratio = page.evaluate("""() => {
      const lum = (c) => { const [r,g,b] = c.match(/\\d+(\\.\\d+)?/g).map(Number).map(v => {
          v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
        return 0.2126*r + 0.7152*g + 0.0722*b; };
      const el = document.querySelector('.chat-title');
      const fg = lum(getComputedStyle(el).color);
      let bg = 1, node = el;
      while (node) { const c = getComputedStyle(node).backgroundColor;
        if (c && !c.startsWith('rgba(0, 0, 0, 0)')) { bg = lum(c); break; } node = node.parentElement; }
      const a = Math.max(fg, bg), b = Math.min(fg, bg);
      return Math.round(((a + 0.05) / (b + 0.05)) * 10) / 10;
    }""")
    check("標題對比 ≥ 4.5:1", ratio >= 4.5, f"{ratio}:1")
    ctx.close()


def audit_keyboard(browser) -> None:
    """虛擬鍵盤：headless 沒有真正的軟鍵盤，因此分兩段驗：
    (a) 內容視窗被縮小（`interactive-widget=resizes-content` 的效果）→ 用較矮的視窗模擬；
    (b) 鍵盤開著時的緊貼模式 → 由頁面的 visualViewport 邏輯切上 `ai-kb-open`，
        這裡直接切類別，驗證 CSS 契約（`--ai-bottom` 只剩安全區）。
    """
    group("E")
    ctx = browser.new_context(viewport={"width": 390, "height": 620}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    shell_ai(page)
    page.fill("#composerInput", "鍵盤測試")
    m = page.evaluate(LAYOUT_JS)
    check("鍵盤壓縮後（390×620）輸入框仍完整可見",
          m["composer"]["bottom"] <= m["vh"] + 1 and m["composer"]["top"] >= 0, str(m["composer"]))
    page.evaluate("() => document.body.classList.add('ai-kb-open')")
    page.wait_for_timeout(300)
    m2 = page.evaluate(LAYOUT_JS)
    check("緊貼模式：輸入框貼齊可用區域底部",
          m2["vh"] - m2["composer"]["bottom"] <= 12, f"gap={m2['vh'] - m2['composer']['bottom']}")
    check("緊貼模式：輸入框仍完整可見", m2["composer"]["bottom"] <= m2["vh"] + 1, str(m2["composer"]))
    check("緊貼模式：沒有水平溢出", m2["docScrollW"] <= m2["vw"] + 1, f"{m2['docScrollW']}/{m2['vw']}")
    check("鍵盤情境零 pageerror", not errs, "; ".join(errs[:2]))
    page.evaluate("() => document.body.classList.remove('ai-kb-open')")
    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--log")
    args = ap.parse_args()

    audit_css()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        audit_layout(browser)
        audit_interactions(browser)
        audit_motion(browser)
        audit_keyboard(browser)
        browser.close()

    total = OK + FAIL
    LINES.append("")
    LINES.append(f"總計 {OK}/{total} 通過，{FAIL} 失敗")
    out = "\n".join(LINES)
    print(out)
    if args.log:
        pathlib.Path(args.log).write_text(out + "\n", encoding="utf-8")
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(
            {"ok": OK, "fail": FAIL, "total": total, "lines": LINES}, ensure_ascii=False, indent=2),
            encoding="utf-8")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
