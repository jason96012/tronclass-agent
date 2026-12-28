#!/usr/bin/env python3
"""產生 Phase 4.3 的互動式前後比較預覽（單一自帶資源的 HTML）。

用法：
    python3 tools/ai_43_preview.py
輸出：
    deliverables/phase4.3/preview/phase4.3-preview.html
"""
from __future__ import annotations

import base64
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
SHOTS = HOME / "deliverables/phase4.3/shots"
OUT = HOME / "deliverables/phase4.3/preview/phase4.3-preview.html"

VIEWS = [
    ("desktop-light", "桌機・淺色（1440×1000）", "before-ai-desktop-light.png", "after-ai-desktop-light.png"),
    ("desktop-dark", "桌機・深色", "before-ai-desktop-dark.png", "after-ai-desktop-dark.png"),
    ("mobile-light", "手機・淺色（390×844）", "before-ai-mobile-light.png", "after-ai-mobile-light.png"),
    ("mobile-dark", "手機・深色", "before-ai-mobile-dark.png", "after-ai-mobile-dark.png"),
    ("conv", "對話中・桌機淺色", "before-ai-conv-desktop-light.png", "after-ai-conv-desktop-light.png"),
]

METRICS = [
    ("外框底部（桌機 1000px 視窗）", "1016px（超出 16px）", "1000px（貼齊）"),
    ("外框底部（手機 844px 視窗）", "869px（超出 25px）", "770px（導覽上方 4px）"),
    ("文件可捲動高度（桌機）", "1048px（多出 48px 空白 → 雙重捲動）", "1000px（無多餘捲動）"),
    ("文件可捲動高度（手機）", "902px（多出 58px）", "844px"),
    ("輸入框是否被底部導覽遮住", "是（y=795，導覽 774 起）", "否（bottom 770 / nav top 774）"),
    ("左欄高度", "328px（黏在捲動容器上）", "860px（撐滿應用區）"),
    ("對話區最大寬度", "無限制（長文橫向拉滿）", "760px 置中"),
    ("舊視覺規則", "1623 行、約 158 條重複規則", "926 行骨架 + 716 行 DS-1.2 元件層"),
    ("`!important`", "6 條宣告", "6 條宣告（未新增）"),
    ("頁面錯誤（pageerror）", "0", "0"),
]


def b64(p: pathlib.Path) -> str:
    return base64.b64encode(p.read_bytes()).decode("ascii")


def main() -> int:
    images = {}
    for key, _label, before, after in VIEWS:
        images[key] = {"before": b64(SHOTS / before), "after": b64(SHOTS / after)}

    audit_log = (HOME / "deliverables/phase4.3/tests/ai43-audit.log")
    log_text = audit_log.read_text(encoding="utf-8") if audit_log.exists() else ""

    data = json.dumps({"views": [{"key": k, "label": l} for k, l, _, _ in VIEWS],
                       "images": images, "metrics": METRICS},
                      ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phase 4.3 /admin/ai 視覺優化 — 前後比較</title>
<style>
  :root {{
    --bg:#0f1116; --panel:#171a22; --line:#262b36; --text:#eef1f7; --dim:#98a0b3;
    --accent:#a79bff; --ok:#4ade80; --bad:#fb7185;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
    font:14px/1.6 "Noto Sans TC",system-ui,-apple-system,"Segoe UI",sans-serif; }}
  header {{ padding:28px 24px 14px; border-bottom:1px solid var(--line); }}
  h1 {{ margin:0 0 6px; font-size:20px; letter-spacing:-.01em; }}
  header p {{ margin:0; color:var(--dim); font-size:13px; }}
  main {{ max-width:1240px; margin:0 auto; padding:20px 24px 64px; }}
  .tabs {{ display:flex; flex-wrap:wrap; gap:8px; margin:18px 0 14px; }}
  .tabs button {{ padding:8px 14px; border-radius:999px; border:1px solid var(--line);
    background:var(--panel); color:var(--dim); font:600 13px/1 inherit; cursor:pointer; }}
  .tabs button[aria-selected="true"] {{ color:#0f1116; background:var(--accent); border-color:var(--accent); }}
  .stage {{ position:relative; border:1px solid var(--line); border-radius:16px; overflow:hidden;
    background:var(--panel); }}
  .stage .frame {{ position:relative; }}
  .stage img {{ display:block; width:100%; height:auto; }}
  .stage .before {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; object-position:top left;
    clip-path:inset(0 calc(100% - var(--pos,50%)) 0 0); }}
  .badge {{ position:absolute; top:10px; padding:4px 10px; border-radius:999px;
    font:600 11.5px/1.5 inherit; background:#0009; color:#fff; backdrop-filter:blur(4px); }}
  .badge.b {{ left:10px; }} .badge.a {{ right:10px; background:#5349dfcc; }}
  .slider {{ display:flex; align-items:center; gap:12px; margin:12px 0 6px; color:var(--dim); font-size:12.5px; }}
  .slider input {{ flex:1; accent-color:var(--accent); }}
  h2 {{ font-size:15px; margin:34px 0 10px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ color:var(--dim); font-weight:600; font-size:12px; letter-spacing:.02em; }}
  td.before {{ color:var(--bad); }}
  td.after {{ color:var(--ok); }}
  pre {{ background:#11141b; border:1px solid var(--line); border-radius:12px; padding:14px;
    overflow:auto; max-height:420px; font-size:12px; line-height:1.55; color:#cfd6e6; }}
  details summary {{ cursor:pointer; color:var(--accent); font-weight:600; margin-bottom:8px; }}
  .note {{ color:var(--dim); font-size:12.5px; }}
</style>
</head>
<body>
<header>
  <h1>Phase 4.3 — <code>/admin/ai</code> AI 助理視覺優化</h1>
  <p>拖曳中間的滑桿可以左右對照「優化前 / 優化後」；下方是可量化差異與稽核原始輸出。</p>
</header>
<main>
  <div class="tabs" id="tabs" role="tablist"></div>

  <div class="stage">
    <div class="frame">
      <img id="imgAfter" alt="優化後">
      <img id="imgBefore" class="before" alt="優化前">
    </div>
    <span class="badge b">優化前</span>
    <span class="badge a">優化後</span>
  </div>
  <div class="slider">
    <span>前</span>
    <input id="pos" type="range" min="0" max="100" value="50" aria-label="前後比較位置">
    <span>後</span>
  </div>
  <p class="note" id="caption"></p>

  <h2>可量化差異</h2>
  <table>
    <thead><tr><th style="width:34%">項目</th><th style="width:33%">優化前</th><th style="width:33%">優化後</th></tr></thead>
    <tbody id="metrics"></tbody>
  </table>

  <h2>稽核原始輸出（tools/ai_43_audit.py）</h2>
  <details>
    <summary>展開／收合 101 項檢查結果</summary>
    <pre id="log"></pre>
  </details>
</main>
<script>
const DATA = {data};
const stage = document.querySelector('.stage');
const imgB = document.getElementById('imgBefore');
const imgA = document.getElementById('imgAfter');
const pos = document.getElementById('pos');
const caption = document.getElementById('caption');
const tabs = document.getElementById('tabs');

function setView(key) {{
  const imgs = DATA.images[key];
  imgA.src = 'data:image/png;base64,' + imgs.after;
  imgB.src = 'data:image/png;base64,' + imgs.before;
  const view = DATA.views.find(v => v.key === key);
  caption.textContent = view ? view.label : '';
  [...tabs.children].forEach(b => b.setAttribute('aria-selected', String(b.dataset.key === key)));
}}

DATA.views.forEach((v, i) => {{
  const b = document.createElement('button');
  b.textContent = v.label; b.dataset.key = v.key; b.setAttribute('role', 'tab');
  b.onclick = () => setView(v.key);
  tabs.appendChild(b);
  if (i === 0) b.setAttribute('aria-selected', 'true');
}});

pos.addEventListener('input', () => {{
  stage.style.setProperty('--pos', pos.value + '%');
  imgB.style.clipPath = 'inset(0 ' + (100 - pos.value) + '% 0 0)';
}});

DATA.metrics.forEach(([k, before, after]) => {{
  const tr = document.createElement('tr');
  tr.innerHTML = '<td>' + k + '</td><td class="before">' + before + '</td><td class="after">' + after + '</td>';
  document.getElementById('metrics').appendChild(tr);
}});

document.getElementById('log').textContent = {json.dumps(log_text, ensure_ascii=False)};
setView(DATA.views[0].key);
</script>
</body>
</html>
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
