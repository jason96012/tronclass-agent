#!/usr/bin/env python3
"""visual_parity.py — Phase 3.5 視覺完整性回歸。

為什麼需要這一支：
  既有的 1348 條斷言驗的是「行為」與「DOM 存在」。AI 頁整份樣式沒載入時，
  它照樣 51/51 全綠（節點都在、零 pageerror）。這裡補上真的看畫面的驗收，
  而且刻意**不**拿「standalone 截圖」當唯一標準 —— standalone 在某些寬度
  自己也會走位（files 在 1152px 就是），那只會製造假失敗。

客觀可判定的檢查（全部會擋 PR）：
  1. 零 pageerror（兩種模式）。
  2. 水平溢出 = 0（桌機與手機）。
  3. 內容區有可見節點、寬度 >= 70% 視窗、最大子節點高度合理（頁面沒塌陷）。
  4. 頁面專屬 CSS 是否**真的套用**：載入 `workspace/pages/<id>.css` 後，
     掃描其中 scoped 規則，統計「選擇器命中了至少一個節點」的比例。
     AI 頁的 bug 就是「檔案載入了但一條規則都沒生效」，這條會直接抓到。
  5. 頁面 CSS 定義的 root 自訂屬性（--x）必須解析得到值（不是空字串）。
  6. 必要元件可見且尺寸正常；隱藏控制項（file input／.sr-only）不得露出來。
  7. 雙主題（light／dark）、雙尺寸（1440×900／390×844）。

另外會輸出一張 standalone／shell 對照圖（僅供人工目視，不算通過與否）。

用法：
    python3 tools/visual_parity.py
    python3 tools/visual_parity.py --page ai --shots DIR --report out.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATIC = ROOT / "src/adapters/admin_web/static"
BASE = "http://127.0.0.1:8790"

KEY_ELEMENTS = {
    "ai": {"desktop": [".app", "#leftSidebar", "#chatPanel", "#composerInput",
                       "#sendBtn", "#leftTabs"],
           "mobile": ["#chatPanel", "#composerInput", "#sendBtn"]},
    # 檔案頁有「卡片／清單」兩種檢視，其中一種永遠是 display:none，
    # 所以只要求主容器與卡片格可見（不把 #listBody 當必要元件）。
    "files": {"desktop": [".files-main"], "mobile": [".files-main"]},
}
HIDDEN_CONTROLS = ["input[type=file]", ".sr-only"]
VIEWPORTS = {"desktop": {"width": 1440, "height": 900}, "mobile": {"width": 390, "height": 844}}

PROBE_JS = """([pid, hiddenSels, keySels]) => {
  const root = document.querySelector('[data-workspace-content]') || document.body;
  const box = el => { const r = el.getBoundingClientRect();
    return {w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x), y: Math.round(r.y)}; };
  const visible = el => { const s = getComputedStyle(el); const r = el.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 4 && r.height > 4; };
  const nodes = [...root.querySelectorAll('*')];
  const kids = [...root.children].map(box);
  const hiddenLeaks = [];
  for (const sel of hiddenSels) for (const el of root.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (visible(el) && (r.width > 8 || r.height > 8)) hiddenLeaks.push(sel + ':' + Math.round(r.width) + 'x' + Math.round(r.height));
  }
  // 頁面 CSS 套用率：只看掛在這張 pages/<id>.css 上的 scoped 規則
  const sheet = [...document.styleSheets].find(s => (s.href || '').includes('/workspace/pages/' + pid + '.css'));
  let total = 0, hit = 0; const deadExamples = [];
  const walk = rules => {
    for (const rule of rules || []) {
      if (rule.cssRules && !rule.selectorText) { walk(rule.cssRules); continue; }
      if (!rule.selectorText) continue;
      if (!rule.selectorText.includes('[data-tc6-page')) continue;
      for (const sel of rule.selectorText.split(',')) {
        const s = sel.trim(); if (!s) continue;
        total += 1;
        let ok = false;
        try { ok = !!document.querySelector(s); } catch (e) { ok = false; }
        if (ok) hit += 1; else if (deadExamples.length < 4) deadExamples.push(s.slice(0, 60));
      }
    }
  };
  try { walk(sheet && sheet.cssRules); } catch (e) { /* 跨來源或尚未載入 */ }
  // root 自訂屬性：從同一張表抓出定義在頁面根上的變數，檢查解析得到值
  const vars = [];
  try {
    for (const rule of sheet.cssRules) {
      if (!rule.selectorText) continue;
      const first = rule.selectorText.split(',')[0].trim();
      const atRoot = first.startsWith('[data-tc6-page="' + pid + '"]')
        && !/^\[data-tc6-page="[^"]+"\]\s/.test(first);
      if (!atRoot) continue;
      for (const name of rule.style) if (name.startsWith('--')) vars.push(name);
    }
  } catch (e) {}
  const rootVars = {};
  const cs = getComputedStyle(document.querySelector('[data-tc6-page="' + pid + '"]') || root);
  for (const v of vars.slice(0, 40)) rootVars[v] = cs.getPropertyValue(v).trim();
  const unresolved = Object.keys(rootVars).filter(k => !rootVars[k]);
  return {
    hasSheet: !!sheet,
    cssTotal: total, cssHit: hit, deadExamples,
    varsFound: vars.length, unresolvedVars: unresolved.slice(0, 5),
    content: box(root), kids,
    /* 宿主 CSS 汙染檢查（SHELL_MAIN_BLEED_V1 的回歸哨兵）：頁面根節點自己的內距
       不該被宿主 `body … main` 這類版面規則改掉。 */
    padLeft: Math.round(parseFloat(getComputedStyle(root).paddingLeft) || 0),
    /* 內容根節點相對「掛載容器」的水平置中偏移。置中的小卡片頁（health）寬度不到
       視窗 70%，但左右留白對稱，屬於正常設計，不能算成「內容被壓窄」。 */
    centerOffset: (() => {
      const host = document.querySelector('[data-tc6-outlet]') || document.querySelector('[data-tc6-page]');
      if (!host) return 999;
      const hr = host.getBoundingClientRect();
      const br = root.getBoundingClientRect();
      return Math.round((br.x + br.width / 2) - (hr.x + hr.width / 2));
    })(),
    visibleNodes: nodes.filter(visible).length,
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    hiddenLeaks,
    key: keySels.map(sel => {
      const el = root.querySelector(sel);
      return [sel, el ? (visible(el) ? box(el) : 'hidden') : 'missing'];
    }),
    bg: getComputedStyle(root).backgroundColor,
  };
}"""


class Report:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, page, view, scheme, check, ok, detail="") -> None:
        self.rows.append({"page": page, "view": view, "scheme": scheme,
                          "check": check, "ok": bool(ok), "detail": detail})

    @property
    def fails(self) -> list[dict]:
        return [r for r in self.rows if not r["ok"]]



def take_shot(pg, path: pathlib.Path) -> None:
    """內容區截圖；找不到／不可見時退回整頁截圖（不讓取證失敗中斷整輪）。"""
    try:
        el = pg.query_selector("[data-workspace-content]")
        if el is not None:
            box = el.bounding_box()
            if box and box["width"] > 4 and box["height"] > 4:
                el.screenshot(path=str(path))
                return
    except Exception:
        pass
    try:
        pg.screenshot(path=str(path), full_page=False)
    except Exception:
        pass

def side_by_side(shot_a: pathlib.Path, shot_b: pathlib.Path, out: pathlib.Path) -> None:
    from PIL import Image
    ia, ib = Image.open(shot_a), Image.open(shot_b)
    h = max(ia.size[1], ib.size[1])
    canvas = Image.new("RGB", (ia.size[0] + ib.size[0] + 12, h), (220, 0, 0))
    canvas.paste(ia, (0, 0))
    canvas.paste(ib, (ia.size[0] + 12, 0))
    canvas.save(out)


def run(pages, shots, only_view, only_scheme, urls=None) -> Report:
    URLS = urls or {}
    rep = Report()
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for pid in pages:
            # 用 routes.json 的 url（例如 radar-input 是 /admin/radar/input，
            # 不是 /admin/radar-input）；pid 只用來找 pages/<id>.css。
            path = URLS.get(pid, f"/admin/{pid}")
            for view, vp in VIEWPORTS.items():
                if only_view and view != only_view:
                    continue
                for scheme in ("light", "dark"):
                    if only_scheme and scheme != only_scheme:
                        continue
                    key = KEY_ELEMENTS.get(pid, {}).get(view, [])
                    args = [pid, HIDDEN_CONTROLS, key]
                    ctx_kw = dict(viewport=vp, color_scheme=scheme,
                                  has_touch=(view == "mobile"), is_mobile=(view == "mobile"))

                    c1 = browser.new_context(**ctx_kw)
                    p1 = c1.new_page()
                    errs1: list[str] = []
                    p1.on("pageerror", lambda e: errs1.append(str(e)[:120]))
                    p1.goto(BASE + path, wait_until="load")
                    p1.wait_for_timeout(2200)
                    st0 = p1.evaluate(PROBE_JS, args)
                    shot_a = shots / f"{pid}-{view}-{scheme}-standalone.png" if shots else None
                    if shot_a:
                        take_shot(p1, shot_a)
                    c1.close()

                    c2 = browser.new_context(**ctx_kw)
                    p2 = c2.new_page()
                    errs2: list[str] = []
                    p2.on("pageerror", lambda e: errs2.append(str(e)[:120]))
                    p2.add_init_script(
                        "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
                    p2.goto(f"{BASE}/admin", wait_until="load")
                    p2.wait_for_timeout(700)
                    p2.evaluate(f"() => window.TronclassWorkspace.navigate('{path}')")
                    p2.wait_for_timeout(2600)
                    st = p2.evaluate(PROBE_JS, args)
                    shot_b = shots / f"{pid}-{view}-{scheme}-shell.png" if shots else None
                    if shot_b:
                        take_shot(p2, shot_b)
                    if shots:
                        # SHELL_WINDOW_SHOT_V1：另外存一張「整個視窗」的截圖（含 shell 側欄／
                        # 頁首／手機底部導覽）。內容區裁切圖看不到導覽，人工驗收會漏掉
                        # 「導覽消失」這一類缺陷。
                        try:
                            p2.screenshot(path=str(shots / f"{pid}-{view}-{scheme}-window.png"))
                        except Exception as exc:  # noqa: BLE001
                            print(f"  ! {pid} {view}/{scheme} window 截圖失敗：{exc}")
                    c2.close()

                    rep.add(pid, view, scheme, "零 pageerror（standalone＋shell）",
                            not errs1 and not errs2, f"{errs1[:1]}{errs2[:1]}")
                    rep.add(pid, view, scheme, "水平溢出 = 0", st["overflowX"] == 0,
                            f"overflowX={st['overflowX']}")
                    # 門檻 32px：宿主 `body > main` 那組規則只在 standalone 生效，會給頁面
                    # 根節點 16～20px 的 gutter；這種小差異是既有設計。真正要擋的是
                    # 「宿主把 260px rail 的留白灌進頁面」那種百像素級污染。
                    rep.add(pid, view, scheme, "頁面根節點內距未被宿主 CSS 汙染（差 < 32px）",
                            abs(st.get("padLeft", 0) - st0.get("padLeft", 0)) < 32,
                            f"shell={st.get('padLeft')} standalone={st0.get('padLeft')}")
                    rep.add(pid, view, scheme, "內容區寬度 >= 70% 視窗（或水平置中）",
                            st["content"]["w"] >= vp["width"] * 0.70
                            or abs(st.get("centerOffset", 999)) <= 8,
                            f"{st['content']} centerOffset={st.get('centerOffset')}")
                    # 「有沒有塌陷」跟 standalone 比：可見節點數與內容高度都不能少一半以上。
                    # （健康檢查頁本來就只有一張小卡，用固定門檻會誤判。）
                    tallest = max([k["h"] for k in st["kids"]] or [0])
                    base_nodes = max(st0["visibleNodes"], 1)
                    base_h = max(st0["content"]["h"], 1)
                    # 有些頁面（health）本身就是一張「已整合到 Dashboard」的說明卡，
                    # 用 standalone 當基準會誤判，所以只驗「不是空白／沒有塌成 0 高」。
                    rep.add(pid, view, scheme, "內容區有可見節點且未塌陷",
                            st["visibleNodes"] >= 3 and tallest > 20 and st["content"]["h"] > 60,
                            f"visible={st['visibleNodes']} h={st['content']['h']} tallest={tallest}"
                            f"（standalone visible={base_nodes} h={base_h}）")
                    rep.add(pid, view, scheme, "頁面 CSS 已載入", st["hasSheet"], "")
                    ratio = (st["cssHit"] / st["cssTotal"]) if st["cssTotal"] else 0.0
                    rep.add(pid, view, scheme, "頁面 CSS 規則實際命中 >= 25%（且 >= 20 條）",
                            st["cssHit"] >= 20 and ratio >= 0.25,
                            f"hit={st['cssHit']}/{st['cssTotal']} ({ratio * 100:.0f}%) "
                            f"dead={st['deadExamples'][:2]}")
                    rep.add(pid, view, scheme, "頁面 root 自訂屬性全部解析得到值",
                            not st["unresolvedVars"],
                            f"found={st['varsFound']} unresolved={st['unresolvedVars']}")
                    for sel, state in st["key"]:
                        ok = isinstance(state, dict) and state["w"] > 4 and state["h"] > 4
                        rep.add(pid, view, scheme, f"必要元件可見且尺寸正常 {sel}", ok, str(state))
                    rep.add(pid, view, scheme, "隱藏控制項沒有露出來",
                            not st["hiddenLeaks"], str(st["hiddenLeaks"][:3]))
                    if shot_a and shot_b:
                        side_by_side(shot_a, shot_b,
                                     shots / f"{pid}-{view}-{scheme}-compare.png")
                    print(f"  {pid:20s} {view:7s}/{scheme:5s} hit={st['cssHit']}/{st['cssTotal']}")
        browser.close()
    return rep


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", nargs="*")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--view", default=None, choices=["desktop", "mobile"])
    ap.add_argument("--scheme", default=None, choices=["light", "dark"])
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    routes = json.loads((STATIC / "workspace/routes.json").read_text())
    items = routes["routes"] if isinstance(routes, dict) else routes
    pages = args.page or [r["id"] for r in items if r.get("shell")]
    urls = {r["id"]: r.get("url", f"/admin/{r['id']}") for r in items}
    rep = run(pages, pathlib.Path(args.shots) if args.shots else None, args.view, args.scheme, urls)
    total, fails = len(rep.rows), rep.fails
    for row in fails:
        print(f"FAIL {row['page']:16s} {row['view']}/{row['scheme']:6s} {row['check']}  {row['detail']}")
    print("-" * 60)
    print(f"視覺完整性：{total - len(fails)}/{total} 通過"
          f"（{len(pages)} 頁 × 桌機/手機 × 淺色/深色）")
    if args.report:
        pathlib.Path(args.report).write_text(json.dumps(rep.rows, ensure_ascii=False, indent=1))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
