#!/usr/bin/env python3
"""Phase 4.5 稽核：12 個設定／管理頁 × 桌機/手機 × 淺色/深色。
檢查：pageerror、水平溢出、DS-1.2 表面色、表格表頭色、<10px 文字、可見 h1 數、
      互動元件尺寸、背景光暈存在，並統計 !important 是否增加（另由 diff 复核）。"""
import asyncio, json, pathlib, sys
from playwright.async_api import async_playwright

# PHASE 4.6：涵蓋 routes.json 中全部 shell=true 的 20 個頁面（原本 12 頁）。
# 需要只跑子集合時：PHASE46_PAGES=files,ai python3 tools/phase45_audit.py <log>
import os
_ALL_SHELL_PAGES = ["shares","detection-schedule","settings","notifications","devices","rest-days",
                    "update-times","health","logs","activity","blacklist","suspensions",
                    "files","radar","radar-input","timetable","homework","bulletins","credits","ai"]
PAGES = [p for p in os.environ.get("PHASE46_PAGES", "").split(",") if p] or _ALL_SHELL_PAGES
BASE = "http://127.0.0.1:8790"
# 頁面 id → 實際 URL：以 routes.json 為單一來源（例如 radar-input 的網址是 /admin/radar/input，
# 不是 /admin/radar-input；硬拼字串會量到 404 頁面）。
def _urls() -> dict:
    import json as _json
    f = pathlib.Path(__file__).resolve().parents[1] / "src/adapters/admin_web/static/workspace/routes.json"
    try:
        routes = _json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {r["id"]: (r.get("url") or "").split("#")[0] for r in routes if r.get("url")}
URLS = _urls()
EXPECT = {
    "light": {"bg": "rgb(247, 247, 250)", "card": "rgb(255, 255, 255)", "th": "rgb(244, 244, 247)"},
    "dark":  {"bg": "rgb(20, 22, 29)", "card": "rgb(27, 30, 40)", "th": "rgb(32, 36, 47)"},
}
PROBE = """()=>{
 const q=s=>document.querySelector(s);
 const cs=e=>getComputedStyle(e);
 const vis=e=>{const r=e.getBoundingClientRect();const c=cs(e);return r.width>2&&r.height>2&&c.visibility!=='hidden'&&c.display!=='none'&&parseFloat(c.opacity)>.05};
 const tiny=[...document.querySelectorAll('main *, [data-workspace-content] *')]
   .filter(e=>e.children.length===0&&e.textContent.trim()&&e.tagName.toLowerCase()!=='text')
   .filter(e=>vis(e)&&parseFloat(cs(e).fontSize)<10).map(e=>e.textContent.trim().slice(0,26));
 const scrollable=e=>{for(let n=e.parentElement;n&&n!==document.body;n=n.parentElement){const s=cs(n);
   if((s.overflowX==='auto'||s.overflowX==='scroll')&&n.scrollWidth>n.clientWidth+2)return true}return false};
 const over=[...document.querySelectorAll('main *')].filter(e=>{const r=e.getBoundingClientRect();
   return vis(e)&&r.width>8&&(r.right>innerWidth+2||r.left<-2)&&!scrollable(e)}).map(e=>(e.className||e.tagName).toString().slice(0,28)).slice(0,5);
 const card=q('.card,.panel,.record-card');
 const th=q('th');
 const btns=[...document.querySelectorAll('button')].filter(vis);
 const small=[...document.querySelectorAll('input,select,textarea')].filter(vis).filter(e=>e.getBoundingClientRect().height<24);
 const body=cs(document.body);
 const rootEl=q('[data-tc6-page]')||document.body;
 const content=q('[data-workspace-content]');
 const glow=[body,cs(rootEl),content?cs(content):null].some(c=>c&&c.backgroundImage.includes('radial-gradient'));
 return {docW:document.documentElement.scrollWidth, vw:innerWidth,
  bodyBg:cs(rootEl).backgroundColor, glow,
  cardBg:card?cs(card).backgroundColor:null, thBg:th?cs(th).backgroundColor:null,
  tiny:tiny.slice(0,5), tinyN:tiny.length, over,
  h1:[...document.querySelectorAll('h1')].filter(vis).length,
  minBtn:btns.length?Math.round(Math.min(...btns.map(b=>b.getBoundingClientRect().height))):null,
  tinyInputs:small.length}}"""

LEGACY_SURFACE = set()  # PHASE 4.6：health 已接入 DS-1.2，不再豁免表面色檢查

async def main(log_path):
    rows, errs = [], []
    def add(page, view, scheme, name, ok, note=""):
        rows.append({"page": page, "view": view, "scheme": scheme, "check": name, "ok": bool(ok), "note": note})
        if not ok:
            errs.append(rows[-1])
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for page in PAGES:
            for view, vp in (("desktop", (1440, 900)), ("mobile", (390, 844))):
                for scheme in ("light", "dark"):
                    # PHASE 4.6：health 是「導向 Dashboard 維護分頁」的中繼頁（行為由
                    # verify_shell_page E11 鎖定），JS 一執行就會轉走。這裡關掉 JS，
                    # 量測的是這一頁自己的 CSS 表面（DS-1.2／光暈），而不是轉址後的
                    # Dashboard —— 測試標準提高而非放寬。
                    c = await b.new_context(viewport={"width": vp[0], "height": vp[1]}, color_scheme=scheme,
                                            is_mobile=(view == "mobile"), has_touch=(view == "mobile"),
                                            java_script_enabled=(page != "health"))
                    p = await c.new_page()
                    perrs = []
                    p.on("pageerror", lambda e: perrs.append(str(e)[:120]))
                    await p.goto(f"{BASE}{URLS.get(page, f'/admin/{page}')}", wait_until="load")
                    await p.wait_for_timeout(2000)
                    st = await p.evaluate(PROBE)
                    await c.close()
                    add(page, view, scheme, "無 JS 例外", not perrs, ";".join(perrs[:2]))
                    add(page, view, scheme, "無水平溢出", st["docW"] <= st["vw"] + 2, f"docW={st['docW']} vw={st['vw']}")
                    add(page, view, scheme, "元素未超出視窗", not st["over"], str(st["over"]))
                    if page in LEGACY_SURFACE:
                        # health 由舊版頁面自己上色（未走 pages/<id>.css 管線），表面色留待 Phase 4.6
                        add(page, view, scheme, "表面色檢查（legacy 頁面，暫不納入 DS-1.2）", True, "SKIP")
                    else:
                        add(page, view, scheme, "頁面底色符合 DS-1.2", st["bodyBg"] == EXPECT[scheme]["bg"], st["bodyBg"])
                        add(page, view, scheme, "卡片底色符合 DS-1.2",
                            st["cardBg"] in (None, EXPECT[scheme]["card"]), str(st["cardBg"]))
                        add(page, view, scheme, "表頭底色符合 DS-1.2",
                            st["thBg"] in (None, EXPECT[scheme]["th"]), str(st["thBg"]))
                    add(page, view, scheme, "無 <10px 可見文字", st["tinyN"] == 0, f"{st['tinyN']} {st['tiny'][:3]}")
                    add(page, view, scheme, "可見主標 <= 1", st["h1"] <= 1, f"h1={st['h1']}")
                    add(page, view, scheme, "按鈕高度 >= 28", st["minBtn"] is None or st["minBtn"] >= 28, str(st["minBtn"]))
                    add(page, view, scheme, "輸入框未塌陷", st["tinyInputs"] == 0, str(st["tinyInputs"]))
                    add(page, view, scheme, "背景光暈存在", st["glow"], "")
        await b.close()
    ok = sum(1 for r in rows if r["ok"])
    lines = [f"{r['page']:20s} {r['view']:7s}/{r['scheme']:5s} {'PASS' if r['ok'] else 'FAIL'} {r['check']} {r['note']}"
             for r in rows]
    lines.append(f"總計 {ok}/{len(rows)} 通過")
    pathlib.Path(log_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join([l for l in lines if "FAIL" in l][:30]))
    print(lines[-1])

if __name__ == "__main__":
    log = sys.argv[1] if len(sys.argv) > 1 else "/home/user/deliverables/phase4.5/tests/phase45-audit.log"
    asyncio.run(main(log))
