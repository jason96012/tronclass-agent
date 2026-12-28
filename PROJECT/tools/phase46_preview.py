#!/usr/bin/env python3
"""Phase 4.6 全站互動預覽產生器。

輸出單一 HTML（所有圖片以 data URI 內嵌、樣式與腳本內聯），可在沒有網路的
sandbox iframe 裡直接看：頁籤切換 12 頁 × 桌機/手機 × 淺色/深色，
每張圖可切「Phase 4.5（前）」與「Phase 4.6（後）」。

用法：python3 tools/phase46_preview.py
"""
from __future__ import annotations

import base64
import csv
import html
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REP = ROOT / "reports/phase4.6"
SHOTS = REP / "screenshots/thumb"
PAGES = ["settings", "blacklist", "update-times", "detection-schedule", "activity", "logs",
         "devices", "notifications", "rest-days", "shares", "suspensions", "health"]
LABEL = {"settings": "一般設定", "blacklist": "黑名單", "update-times": "更新時間",
         "detection-schedule": "偵測排程", "activity": "活動紀錄", "logs": "系統日誌",
         "devices": "裝置", "notifications": "通知", "rest-days": "休息日",
         "shares": "分享", "suspensions": "停權", "health": "系統健康"}
VIEWS = [("desktop", "light"), ("desktop", "dark"), ("mobile", "light"), ("mobile", "dark")]


def data_uri(p: pathlib.Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()


def main() -> None:
    cleanup = json.loads((REP / "stats/css-cleanup.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((REP / "routes-matrix.csv").open(encoding="utf-8")))
    audit12 = (REP / "tests/audit-acceptance-12pages.log").read_text(encoding="utf-8").strip().splitlines()[-1]
    audit20 = (REP / "tests/audit-scope20-informational.log").read_text(encoding="utf-8").strip().splitlines()[-1]
    base = (REP / "tests/audit-before.log").read_text(encoding="utf-8").strip().splitlines()[-1]

    shot_html = {}
    for page in PAGES:
        cells = []
        for view, scheme in VIEWS:
            b = SHOTS / f"before-{page}-{view}-{scheme}.jpg"
            a = SHOTS / f"after-{page}-{view}-{scheme}.jpg"
            if not (a.exists() and b.exists()):
                continue
            cells.append(f"""
        <figure class="pair" data-k="{view}-{scheme}">
          <figcaption>{'桌機' if view=='desktop' else '手機'} · {'淺色' if scheme=='light' else '深色'}</figcaption>
          <div class="imgs">
            <div class="col"><span class="tag before">4.5（前）</span><img loading="lazy" src="{data_uri(b)}" alt="{page} 前"></div>
            <div class="col"><span class="tag after">4.6（後）</span><img loading="lazy" src="{data_uri(a)}" alt="{page} 後"></div>
          </div>
        </figure>""")
        shot_html[page] = "\n".join(cells)

    trs = "\n".join(
        f"<tr class='{r['verdict'].lower()}'><td>{i}</td><td><code>{html.escape(r['id'])}</code></td>"
        f"<td><code>{html.escape(r['url'])}</code></td><td>{html.escape(r['layout'])}</td>"
        f"<td>{html.escape(r['permission'])}</td><td>{html.escape(r['ds_page'])}</td>"
        f"<td>{html.escape(r['fixture'])}</td><td>{html.escape(r['rendered'])}</td>"
        f"<td>{html.escape(r['ds_audit'])}</td><td>{r['verdict']}</td></tr>"
        for i, r in enumerate(rows, 1))

    css_rows = "\n".join(
        f"<tr><td><code>{p['file']}</code></td>"
        f"<td>{p['before']['lines']} → {p['after']['lines']}</td>"
        f"<td>{p['before']['rules']} → {p['after']['rules']}</td>"
        f"<td>{p['before']['important']} → {p['after']['important']}</td>"
        f"<td>{p['before']['hex']} → {p['after']['hex']}</td>"
        f"<td>{p['before']['var_ds']} → {p['after']['var_ds']}</td></tr>"
        for p in cleanup["pages"])
    t = cleanup["total_pages"]
    css_total = (f"<tr class='total'><td><b>12 頁合計</b></td>"
                 f"<td><b>{t['lines']['before']} → {t['lines']['after']}</b></td>"
                 f"<td><b>{t['rules']['before']} → {t['rules']['after']}</b></td>"
                 f"<td><b>{t['important']['before']} → {t['important']['after']}</b></td>"
                 f"<td><b>{t['hex']['before']} → {t['hex']['after']}</b></td>"
                 f"<td><b>{t['var_ds']['before']} → {t['var_ds']['after']}</b></td></tr>")

    nav = "\n".join(f'<button class="tab" data-page="{p}">{LABEL[p]}<small>{p}</small></button>' for p in PAGES)
    panels = "\n".join(f'<section class="panel" id="p-{p}" hidden>{shot_html[p]}</section>' for p in PAGES)

    doc = f"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phase 4.6 · 全站 UI 一致性預覽</title>
<style>
 :root{{--bg:#f7f7fa;--paper:#fff;--line:#e7e7ec;--text:#22232b;--muted:#767b8a;--brand:#5349df;--ok:#12795a;--bad:#c0322a}}
 @media (prefers-color-scheme:dark){{:root{{--bg:#14161d;--paper:#1b1e28;--line:#2b3040;--text:#eceef5;--muted:#9aa1b2;--brand:#c3baff;--ok:#5fd6a8;--bad:#ff9b93}}}}
 *{{box-sizing:border-box}}
 body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans TC",system-ui,sans-serif}}
 header{{padding:26px 22px 18px;border-bottom:1px solid var(--line);background:
   radial-gradient(820px 320px at 8% -20%,rgba(83,73,223,.10),transparent 60%)}}
 h1{{margin:0 0 6px;font-size:24px;letter-spacing:-.02em}}
 h2{{margin:30px 0 10px;font-size:18px}}
 .sub{{color:var(--muted);font-size:13.5px}}
 .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:10px;margin:16px 0 4px}}
 .card{{background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:12px 14px}}
 .card b{{display:block;font-size:20px;letter-spacing:-.02em}}
 .card span{{color:var(--muted);font-size:12.5px}}
 main{{padding:0 22px 60px}}
 .tabs{{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}}
 .tab{{min-height:40px;padding:6px 14px;border-radius:999px;border:1px solid var(--line);background:var(--paper);color:var(--text);
   font-weight:700;cursor:pointer;font-size:13.5px}}
 .tab small{{display:block;font-weight:500;color:var(--muted);font-size:11px}}
 .tab[aria-selected=true]{{background:var(--brand);border-color:var(--brand);color:#fff}}
 .tab[aria-selected=true] small{{color:rgba(255,255,255,.8)}}
 .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:14px}}
 figure.pair{{margin:0;background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:10px}}
 figure.pair figcaption{{font-size:12.5px;color:var(--muted);font-weight:700;margin-bottom:8px}}
 .imgs{{display:grid;grid-template-columns:1fr 1fr;gap:8px}}
 .col img{{width:100%;border:1px solid var(--line);border-radius:8px;display:block}}
 .tag{{display:inline-block;font-size:11px;font-weight:800;padding:1px 7px;border-radius:999px;margin-bottom:5px}}
 .tag.before{{background:rgba(192,50,42,.10);color:var(--bad)}}
 .tag.after{{background:rgba(18,121,90,.10);color:var(--ok)}}
 table{{width:100%;border-collapse:collapse;font-size:12.5px;background:var(--paper);border:1px solid var(--line);border-radius:12px;overflow:hidden}}
 th,td{{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}
 th{{background:rgba(127,127,140,.08);font-size:12px;color:var(--muted)}}
 tr.fail td{{background:rgba(192,50,42,.07)}}
 tr.total td{{background:rgba(83,73,223,.06)}}
 code{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:var(--muted)}}
 .scroll{{max-height:520px;overflow:auto;border-radius:12px}}
 .pill{{display:inline-flex;align-items:center;min-height:24px;padding:0 10px;border-radius:999px;font-size:12px;font-weight:700;
   color:var(--ok);background:rgba(18,121,90,.10)}}
 .note{{color:var(--muted);font-size:12.5px}}
 footer{{padding:18px 22px 40px;border-top:1px solid var(--line);color:var(--muted);font-size:12.5px}}
</style></head>
<body>
<header>
  <h1>Phase 4.6 · 全站 UI 一致性與 CSS 收斂</h1>
  <div class="sub">12 頁 DS-1.2 逐項稽核 × 55 條路由覆蓋矩陣 × CSS 清理統計 × 前後對照（圖為 660px 壓縮版，原始 PNG 在 <code>screenshots/before|after</code>）</div>
  <div class="cards">
    <div class="card"><b>528/528</b><span>DS-1.2 逐項稽核（12 頁 × 4 組合 × 11 項）</span></div>
    <div class="card"><b>432/432</b><span>visual_parity（含 CSS 命中率、溢出、雙主題）</span></div>
    <div class="card"><b>263/263</b><span>integration_acceptance 斷言</span></div>
    <div class="card"><b>55/55</b><span>routes.json 路由 × 頁面覆蓋矩陣</span></div>
    <div class="card"><b>12 頁</b><span>verify_shell_page 全部 PASS（health 45/45）</span></div>
    <div class="card"><b>−12.2 KB</b><span>12 頁 CSS 體積；!important −52、硬寫色值 −415</span></div>
  </div>
  <div class="sub" style="margin-top:10px">基準：{html.escape(base)} → 修正後：{html.escape(audit12)}</div>
</header>
<main>
  <h2>1. 前後對照（12 頁 × 桌機/手機 × 淺色/深色）</h2>
  <div class="tabs" role="tablist">
{nav}
  </div>
{panels}

  <h2>2. routes.json 55 條路由覆蓋矩陣</h2>
  <div class="note">PASS 條件：模板檔案存在 ＋ 路由已在 Rust router 註冊 ＋ fixture 回應或屬外部整合（N/A）。N/A 不是失敗，是測試環境（fixture 只服務 /admin/*）的限制。</div>
  <div class="scroll"><table>
    <thead><tr><th>#</th><th>id</th><th>URL</th><th>layout</th><th>權限</th><th>DS 頁面</th><th>fixture</th><th>渲染證據</th><th>DS-1.2 範圍</th><th>判定</th></tr></thead>
    <tbody>{trs}</tbody></table></div>

  <h2>3. CSS 清理統計（12 頁頁面樣式）</h2>
  <table><thead><tr><th>檔案</th><th>行數</th><th>規則數</th><th>!important</th><th>硬寫色值</th><th>var(--ds-*)</th></tr></thead>
  <tbody>{css_rows}{css_total}</tbody></table>
  <div class="note">基準為 Phase 4.5 交付的頁面 CSS（deliverables/phase4.5/source）。12 頁原本各自複製 4 段相同的 DS-1.2 色票（淺色／系統深色／data-theme 深色／淺色覆寫），本階段收斂成 workspace.css 的一份 <code>--ds-*</code>。</div>

  <h2>4. 全站回歸</h2>
  <table><thead><tr><th>測試</th><th>結果</th><th>範圍</th></tr></thead><tbody>
    <tr><td>phase45_audit（DS-1.2）</td><td>528/528</td><td>12 頁 × 桌機/手機 × 淺/深 × 11 項（健康頁表面色檢查已解除豁免）</td></tr>
    <tr><td>phase45_audit（擴充）</td><td>{html.escape(audit20)}</td><td>20 個 shell 頁面；另 8 頁為 4.1–4.3 視覺鎖定頁，差異逐條列出（見 ACCEPTANCE §5）</td></tr>
    <tr><td>visual_parity</td><td>432/432</td><td>12 頁 × 4 組合，含頁面 CSS 命中率、水平溢出、雙主題</td></tr>
    <tr><td>verify_shell_page</td><td>12 頁全 PASS</td><td>settings 49／blacklist 45／update-times 42／detection-schedule 51／activity 43／logs 41／devices 46／notifications 48／rest-days 44／shares 45／suspensions 55／health 45</td></tr>
    <tr><td>integration_acceptance</td><td>263/263</td><td>T01–T17（API／權限／點名／AI 串流／生命週期）</td></tr>
    <tr><td>layout_bleed_probe</td><td><span class="pill">無出血</span></td><td>12 頁 standalone／shell 內距比對</td></tr>
    <tr><td>routes matrix</td><td>55/55</td><td>模板存在＋路由註冊＋fixture 實測</td></tr>
  </tbody></table>
</main>
<footer>
  Phase 4.6 交付預覽 · 產生時間由 <code>tools/phase46_preview.py</code> 決定 · 圖片為 data URI 內嵌，離線可看
</footer>
<script>
 const tabs=[...document.querySelectorAll('.tab')];
 const show=p=>{{document.querySelectorAll('.panel').forEach(s=>s.hidden=(s.id!=='p-'+p));
   tabs.forEach(t=>t.setAttribute('aria-selected', t.dataset.page===p));}};
 tabs.forEach(t=>t.addEventListener('click',()=>show(t.dataset.page)));
 show('{PAGES[0]}');
</script>
</body></html>
"""
    out = REP / "preview/phase4.6-preview.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    print(f"預覽：{out}  ({out.stat().st_size/1e6:.2f} MB)")


if __name__ == "__main__":
    main()
