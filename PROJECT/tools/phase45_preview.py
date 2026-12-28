#!/usr/bin/env python3
"""Phase 4.5 互動前後比較預覽（單一自帶資源的 HTML）。"""
from __future__ import annotations
import base64, io, pathlib
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
SHOTS = HOME / "deliverables/phase4.5/shots"
OUT = HOME / "deliverables/phase4.5/preview/phase4.5-preview.html"

PAGES = [("shares","分享管理"),("detection-schedule","點名偵測排程"),("settings","設定"),
         ("notifications","通知"),("devices","裝置"),("rest-days","放假規則"),
         ("update-times","更新時段"),("health","系統維護"),("logs","系統 Log"),
         ("activity","日誌與活動紀錄"),("blacklist","黑名單"),("suspensions","帳號停權")]
VIEWS = [("desktop-light","桌機・淺色"),("desktop-dark","桌機・深色"),
         ("mobile-light","手機・淺色"),("mobile-dark","手機・深色")]

METRICS = [
    ("色彩", "12 頁各自一套 slate／blue 調色盤（#2563eb、#172033…）", "全部對映 DS-1.2（#5349df／#22232b，深色 #14161d／#1b1e28）"),
    ("表面", "卡片／表頭／頁底由 3～5 張全域樣式表互相搶", "頁底、卡片、表頭三層表面固定在 DS-1.2"),
    ("`!important`", "本輪前 395 條", "338 條（清理 57 條 DARK_MIRROR，未新增任何一條）"),
    ("標題層級", "h1 22～30px 不定、說明小字散落", "h1 22px／h2 15px／說明 12.5px 統一"),
    ("按鈕", "高度 26～44px 混雜", "34px（手機 38px），主動作實心、次動作描邊"),
    ("表單", "標籤與控制項寬度不一", "標籤在上、控制項同寬、focus 有外框"),
    ("狀態標籤", "各自實作膠囊", "同一尺寸膠囊，顏色只表達狀態"),
    ("手機", "部分表格直接溢出", "表格可橫向捲動；工具列與按鈕滿寬"),
    ("背景光暈", "只有 2 頁有", "12 頁統一掛在內容區，強度收斂"),
    ("測試旗標", "fixture 站未注入 tron-auth-ok", "本輪修正：legacy 頁 visibility 閘門一致"),
]


def b64(p: pathlib.Path, width: int = 880) -> str:
    im = Image.open(p).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=68, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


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
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Phase 4.5 前後比較</title>
<style>
:root{--bg:#0f1116;--panel:#171a22;--line:#262b36;--text:#eef1f7;--dim:#98a0b3;--accent:#a79bff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.6 "Noto Sans TC",system-ui,sans-serif}
header{padding:26px 24px 12px;border-bottom:1px solid var(--line)}h1{margin:0 0 6px;font-size:20px}
header p{margin:0;color:var(--dim);font-size:13px}
main{max-width:1240px;margin:0 auto;padding:18px 24px 60px}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 12px}
.tabs button{padding:8px 14px;border-radius:999px;border:1px solid var(--line);background:var(--panel);color:var(--dim);font:600 13px/1 inherit;cursor:pointer}
.tabs button[aria-selected="true"]{background:var(--accent);border-color:var(--accent);color:#0f1116}
.sub{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.sub button{padding:5px 11px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--dim);font:600 12px/1 inherit;cursor:pointer}
.sub button[aria-selected="true"]{border-color:var(--accent);color:var(--accent)}
.stage{position:relative;border:1px solid var(--line);border-radius:16px;overflow:hidden;background:var(--panel)}
.stage img{display:block;width:100%;height:auto}
.stage .after{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:top left;clip-path:inset(0 0 0 50%)}
.stage .bar{position:absolute;top:0;bottom:0;left:50%;width:2px;background:var(--accent)}
.badge{position:absolute;top:10px;padding:4px 10px;border-radius:999px;font:600 11.5px/1.5 inherit;background:#0009;color:#fff}
.badge.l{left:10px}.badge.r{right:10px}
.range{display:flex;align-items:center;gap:10px;margin:10px 0 0;color:var(--dim);font-size:12.5px}
input[type=range]{flex:1;accent-color:var(--accent)}
table{width:100%;border-collapse:collapse;margin-top:22px;font-size:13px}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-weight:600}
td:first-child{white-space:nowrap;color:var(--accent)}
.foot{margin-top:26px;color:var(--dim);font-size:12.5px}
</style></head><body>
<header><h1>Phase 4.5 — 設定／管理頁 DS-1.2 對齊</h1>
<p>12 頁 × 桌機／手機 × 淺色／深色。拖曳分隔線或滑桿比較「本輪前 → 本輪後」。</p></header>
<main>
<div class="tabs" id="tabs"></div>
<div class="sub" id="sub"></div>
<div class="stage" id="stage">
  <img id="before" alt="before"><img id="after" class="after" alt="after">
  <div class="bar" id="bar"></div>
  <span class="badge l">本輪前</span><span class="badge r">本輪後</span>
</div>
<div class="range"><span>拖曳</span><input type="range" id="range" min="0" max="100" value="50"><span id="pct">50%</span></div>
<table><thead><tr><th>項目</th><th>本輪前</th><th>本輪後</th></tr></thead><tbody id="metrics"></tbody></table>
<div class="foot">截圖為 fixture 站（/admin/…）實際渲染，內容區截圖；深色以系統偏好與外殼 theme 切換鈕兩條路徑驗證。</div>
</main>
<script>
const DATA = __DATA__;
let page = DATA.pages[0].id, view = DATA.pages[0].views[0].key;
const tabs = document.getElementById('tabs'), sub = document.getElementById('sub');
DATA.pages.forEach(p => { const b = document.createElement('button'); b.textContent = p.label;
  b.setAttribute('aria-selected', p.id === page); b.onclick = () => { page = p.id; view = DATA.pages.find(x=>x.id===page).views[0].key; render(); };
  tabs.appendChild(b); });
const VIEWS = [['desktop-light','桌機・淺色'],['desktop-dark','桌機・深色'],['mobile-light','手機・淺色'],['mobile-dark','手機・深色']];
VIEWS.forEach(([k,l]) => { const b = document.createElement('button'); b.dataset.k = k; b.textContent = l;
  b.onclick = () => { view = k; render(); }; sub.appendChild(b); });
function render(){
  const p = DATA.pages.find(x=>x.id===page); const v = p.views.find(x=>x.key===view) || p.views[0];
  [...tabs.children].forEach((b,i)=>b.setAttribute('aria-selected', DATA.pages[i].id===page));
  [...sub.children].forEach(b=>b.setAttribute('aria-selected', b.dataset.k===v.key && p.views.some(x=>x.key===b.dataset.k)));
  document.getElementById('before').src = 'data:image/jpeg;base64,' + v.before;
  document.getElementById('after').src = 'data:image/jpeg;base64,' + v.after;
  split();
}
function split(v = document.getElementById('range').value){
  document.getElementById('after').style.clipPath = `inset(0 0 0 ${v}%)`;
  document.getElementById('bar').style.left = v + '%';
  document.getElementById('pct').textContent = v + '%';
}
document.getElementById('range').oninput = e => split(e.target.value);
document.getElementById('stage').onmousemove = e => {
  const r = e.currentTarget.getBoundingClientRect();
  const p = Math.max(0, Math.min(100, (e.clientX - r.left) / r.width * 100));
  document.getElementById('range').value = p; split(p);
};
document.getElementById('metrics').innerHTML = DATA.metrics.map(m =>
  `<tr><td>${m[0]}</td><td>${m[1]}</td><td>${m[2]}</td></tr>`).join('');
render();
</script></body></html>"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html.replace("__DATA__", __import__("json").dumps(data, ensure_ascii=False)), encoding="utf-8")
    print(OUT, f"{OUT.stat().st_size / 1048576:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
