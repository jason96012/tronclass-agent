#!/usr/bin/env python3
"""Phase 4.4 互動前後比較預覽（單一自帶資源的 HTML）。"""
from __future__ import annotations
import base64, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
SHOTS = HOME / "deliverables/phase4.4/shots"
OUT = HOME / "deliverables/phase4.4/preview/phase4.4-preview.html"

PAGES = [("timetable", "課表"), ("homework", "作業截止倒數"), ("credits", "學分狀態"), ("bulletins", "學校公告")]
VIEWS = [("desktop-light", "桌機・淺色"), ("desktop-dark", "桌機・深色"),
         ("mobile-light", "手機・淺色"), ("mobile-dark", "手機・深色")]

METRICS = [
    ("課表：讀取失敗", "TypeError，整張表空白", "修正外殼節點判斷；5 門課正常顯示"),
    ("課表：重複標題／節次欄", "「課表」印兩次；節次白字看亮度", "單一標題；節次籤可讀"),
    ("作業：繳交概況", "四列長條清單，數字靠右", "四格指標，數字為主角"),
    ("作業：篩選", "分頁籤與下拉散在兩張卡", "一整條工具列"),
    ("學分：頁名", "頁首與頁內各印一次", "外殼頁名 + 頁內副標"),
    ("學分：長說明", "整段小字鋪滿", "限 2 行、降為次要色"),
    ("公告：工具列", "篩選與動作混在一起", "計數在左、動作在右"),
    ("公告：日期", "卡片內出現兩次", "只留一處"),
    ("四頁：色彩", "四套不同的藍／灰", "全部對映 DS-1.2"),
    ("`!important`", "未變動", "本輪新增 0 條"),
]


def b64(p):
    return base64.b64encode(p.read_bytes()).decode("ascii")


def main() -> int:
    data = {"pages": [], "metrics": METRICS}
    for pid, label in PAGES:
        views = []
        for key, vlabel in VIEWS:
            b = SHOTS / f"before-{pid}-{key}.png"
            a = SHOTS / f"after-{pid}-{key}.png"
            if b.exists() and a.exists():
                views.append({"key": key, "label": vlabel, "before": b64(b), "after": b64(a)})
        data["pages"].append({"id": pid, "label": label, "views": views})
    html = """<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Phase 4.4 前後比較</title>
<style>
:root{--bg:#0f1116;--panel:#171a22;--line:#262b36;--text:#eef1f7;--dim:#98a0b3;--accent:#a79bff;--ok:#4ade80;--bad:#fb7185}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.6 "Noto Sans TC",system-ui,sans-serif}
header{padding:26px 24px 12px;border-bottom:1px solid var(--line)}h1{margin:0 0 6px;font-size:20px}
header p{margin:0;color:var(--dim);font-size:13px}
main{max-width:1240px;margin:0 auto;padding:18px 24px 60px}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 12px}
.tabs button{padding:8px 14px;border-radius:999px;border:1px solid var(--line);background:var(--panel);color:var(--dim);font:600 13px/1 inherit;cursor:pointer}
.tabs button[aria-selected="true"]{background:var(--accent);border-color:var(--accent);color:#0f1116}
.sub{display:flex;gap:6px;margin-bottom:12px}
.sub button{padding:5px 11px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--dim);font:600 12px/1 inherit;cursor:pointer}
.sub button[aria-selected="true"]{border-color:var(--accent);color:var(--accent)}
.stage{position:relative;border:1px solid var(--line);border-radius:16px;overflow:hidden;background:var(--panel)}
.stage img{display:block;width:100%;height:auto}
.stage .before{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:top left;clip-path:inset(0 50% 0 0)}
.badge{position:absolute;top:10px;padding:4px 10px;border-radius:999px;font:600 11.5px/1.5 inherit;background:#0009;color:#fff}
.badge.b{left:10px}.badge.a{right:10px;background:#5349dfcc}
.slider{display:flex;align-items:center;gap:12px;margin:12px 0 4px;color:var(--dim);font-size:12.5px}
.slider input{flex:1;accent-color:var(--accent)}
h2{font-size:15px;margin:30px 0 10px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-size:12px}td.before{color:var(--bad)}td.after{color:var(--ok)}
pre{background:#11141b;border:1px solid var(--line);border-radius:12px;padding:14px;overflow:auto;max-height:420px;font-size:12px;color:#cfd6e6}
details summary{cursor:pointer;color:var(--accent);font-weight:600;margin-bottom:8px}
</style></head><body>
<header><h1>Phase 4.4 — 課表／作業截止倒數／學分狀態／學校公告</h1>
<p>選擇頁面與視角，拖曳滑桿對照「優化前 / 優化後」。</p></header>
<main>
<div class="tabs" id="tabs"></div><div class="sub" id="sub"></div>
<div class="stage"><img id="imgAfter"><img id="imgBefore" class="before"></div>
<span class="badge b">優化前</span><span class="badge a">優化後</span>
<div class="slider"><span>前</span><input id="pos" type="range" min="0" max="100" value="50"><span>後</span></div>
<h2>可量化差異</h2><table><thead><tr><th style="width:30%">項目</th><th>優化前</th><th>優化後</th></tr></thead><tbody id="metrics"></tbody></table>
<h2>稽核原始輸出</h2><details><summary>展開 110 項檢查</summary><pre id="log"></pre></details>
</main><script>
const DATA = __DATA__;
const LOG = __LOG__;
const tabs=document.getElementById('tabs'), sub=document.getElementById('sub');
const imgA=document.getElementById('imgAfter'), imgB=document.getElementById('imgBefore');
const pos=document.getElementById('pos'), stage=document.querySelector('.stage');
let pageIdx=0, viewIdx=0;
function render(){
  const page=DATA.pages[pageIdx]; const v=page.views[viewIdx]||page.views[0];
  imgA.src='data:image/png;base64,'+v.after; imgB.src='data:image/png;base64,'+v.before;
  [...tabs.children].forEach((b,i)=>b.setAttribute('aria-selected',i===pageIdx));
  [...sub.children].forEach((b,i)=>b.setAttribute('aria-selected',i===viewIdx));
}
DATA.pages.forEach((p,i)=>{const b=document.createElement('button');b.textContent=p.label;b.onclick=()=>{pageIdx=i;viewIdx=0;buildSub();render();};tabs.appendChild(b);});
function buildSub(){sub.innerHTML='';DATA.pages[pageIdx].views.forEach((v,i)=>{const b=document.createElement('button');b.textContent=v.label;b.onclick=()=>{viewIdx=i;render();};sub.appendChild(b);});}
pos.addEventListener('input',()=>{imgB.style.clipPath='inset(0 '+(100-pos.value)+'% 0 0)';});
DATA.metrics.forEach(([k,b,a])=>{const tr=document.createElement('tr');tr.innerHTML='<td>'+k+'</td><td class="before">'+b+'</td><td class="after">'+a+'</td>';document.getElementById('metrics').appendChild(tr);});
document.getElementById('log').textContent=LOG;
buildSub();render();
</script></body></html>"""
    log_path = HOME / "deliverables/phase4.4/tests/phase44-audit.log"
    log_text = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace("__LOG__", json.dumps(log_text, ensure_ascii=False))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size/1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
