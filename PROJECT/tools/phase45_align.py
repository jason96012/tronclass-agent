# -*- coding: utf-8 -*-
"""Phase 4.5：把設定／管理頁面統一接上 DS-1.2。
1) 清理衝突 CSS：移除 health/logs/activity 的 DARK_MIRROR_V1（共 4 段 !important 變數鏡像）。
2) 就地改寫各頁變數：把舊調色盤（slate/blue #2563eb…）換成 DS-1.2。
3) 檔尾追加對齊層：元件（面板/表單/表格/工具列/按鈕/狀態籤/空狀態/確認視窗）＋ 手機配置 ＋ 背景光暈。
不新增任何 !important。
"""
import json, re, pathlib

PAGES = {
 "shares": "", "suspensions": "", "settings": "", "notifications": "", "health": "",
 "logs": "", "activity": "", "blacklist": "",
 "detection-schedule": "--dsx-", "devices": "--dv-", "update-times": "--ut-", "rest-days": "--rd-",
}

LIGHT = dict(bg="#f7f7fa", card="#ffffff", soft="#f4f4f7", soft2="#ececf2", **{"soft-strong":"#ececf2","soft-2":"#ececf2"},
  text="#22232b", ink="#22232b", muted="#767b8a", line="#e7e7ec", line2="#efeff3", **{"line-soft":"#efeff3"},
  primary="#5349df", **{"primaryText":"#ffffff","primary-text":"#ffffff"}, ok="#12795a", okBg="rgba(18,121,90,.10)",
  bad="#c0322a", badBg="rgba(192,50,42,.10)", warn="#9a6708", warnBg="rgba(154,103,8,.10)",
  info="#2f6fd0", infoBg="rgba(47,111,208,.10)", accent="#5349df", **{"hero-a":"#f7f7fa","hero-b":"#f1f0fb","hero-text":"#22232b"},
  input="#ffffff", shadow="0 1px 2px rgba(20,22,29,.06)", idle="#767b8a", radius="16px")

DARK = dict(bg="#14161d", card="#1b1e28", soft="#20242f", soft2="#262b36", **{"soft-strong":"#262b36","soft-2":"#262b36"},
  text="#eceef5", ink="#eceef5", muted="#9aa1b2", line="#2b3040", line2="#262b36", **{"line-soft":"#262b36"},
  primary="#c3baff", **{"primaryText":"#14161d","primary-text":"#14161d"}, ok="#5fd6a8", okBg="rgba(95,214,168,.14)",
  bad="#ff9b93", badBg="rgba(255,155,147,.14)", warn="#e0b45f", warnBg="rgba(224,180,95,.14)",
  info="#7cb8ff", infoBg="rgba(124,184,255,.14)", accent="#c3baff", **{"hero-a":"#14161d","hero-b":"#1e2130","hero-text":"#eceef5"},
  input="#20242f", shadow="0 4px 16px rgba(0,0,0,.40)", idle="#9aa1b2", radius="16px")

TPL = (pathlib.Path(__file__).parent / "phase45_layer.tpl.css").read_text(encoding="utf-8")
CLASSES = json.loads((pathlib.Path(__file__).parent / "phase45_classes.json").read_text(encoding="utf-8"))
TAGS = {"h1","h2","h3","table","th","td","tr","tbody","label","input","select","textarea","button","a","form","p"}

def prune(css, page):
    """只留這頁真的存在的選擇器（避免死規則稀釋套用率）。"""
    have = set(CLASSES.get(page, []))
    out_lines = []
    for line in css.splitlines():
        if "{" not in line or line.lstrip().startswith("@"):
            out_lines.append(line); continue
        sels, _, rest = line.partition("{")
        keep = []
        for sel in sels.split(","):
            sel = sel.strip()
            if not sel:
                continue
            classes = re.findall(r"\.([A-Za-z0-9_-]+)", sel)
            if classes:
                if all("." + c in have for c in classes):
                    keep.append(sel)
                continue
            tags = [t for t in re.findall(r"(?:^|[\s>+~])([a-z][a-z0-9]*)", sel) if t in TAGS]
            if tags or "data-tc6-page" in sel or "data-workspace-route" in sel:
                keep.append(sel)
        if keep:
            out_lines.append(",".join(keep) + "{" + rest)
    return "\n".join(out_lines)
CSSDIR = pathlib.Path("src/adapters/admin_web/static/workspace/pages")
MARK = "/* ===== PHASE 4.5 · DS-1.2 對齊層"
END = "/* ===== PHASE 4.5 END ===== */"

def strip_mirror(txt):
    """移除 DARK_MIRROR_V1 段落（註解 + 其後到換行的規則）。"""
    out, removed = [], 0
    for line in txt.splitlines():
        if "DARK_MIRROR_V1" in line:
            removed += 1
            continue
        if "html[data-theme=\"dark\"]" in line and line.count("!important") >= 6:
            removed += 1
            continue
        out.append(line)
    return "\n".join(out) + "\n", removed

def tokens_for(txt, prefix):
    """此頁出現過的變數名：有前綴的取整族；無前綴的只取 DS-1.2 認得的名字。"""
    names = set(re.findall(r"var\((--[\w-]+)", txt)) | set(re.findall(r"(--[\w-]+)\s*:\s*[^;]+;", txt))
    out = set()
    for n in names:
        if n.startswith("--tc6-"):
            continue
        if prefix:
            if n.startswith(prefix) and n[len(prefix):] in LIGHT:
                out.add(n)
        elif n[2:] in LIGHT:
            out.add(n)
    return out

def layer(page, prefix, txt):
    p = '[data-tc6-page="%s"]' % page
    names = tokens_for(txt, prefix)
    suf = lambda n: (n[len(prefix):] if prefix else n[2:])
    light = ";".join("%s:%s" % (n, LIGHT[suf(n)]) for n in sorted(names) if suf(n) in LIGHT)
    dark  = ";".join("%s:%s" % (n, DARK[suf(n)])  for n in sorted(names) if suf(n) in DARK)
    out = TPL
    out = out.replace("__ROOT__", p)
    out = out.replace("__SCOPE__", 'html[data-workspace-route="%s"]' % page).replace("__PAGE__", page)
    out = out.replace("__SH2__", 'html[data-tc6-shell][data-workspace-route="%s"] [data-tc6-page="%s"]' % (page, page))
    out = out.replace("__SHELL__", 'html[data-tc6-shell][data-workspace-route="%s"]' % page)
    out = out.replace("__LIGHT__", light)
    out = out.replace("__DARKV__", dark)
    # shell 會把 data-tc6-page 標在 <body> 上（不是 body 內的容器）→ 兩種都要命中
    attr = '[data-tc6-page="%s"]' % page
    for pre in ('html:not([data-theme="light"]) body ', 'html[data-theme="dark"] body ', 'html body '):
        out = out.replace(pre + attr, pre.rstrip() + attr + "," + pre + attr)
    return prune(out, page)


EXTRA = {
 # 設定頁每個分類是一張卡；只有一張卡時不要被固定 4 欄擠成 269px
 "settings": """
__ROOT__ .settings-categories{ margin-top:4px; }
""",
}

if __name__ == "__main__":
    for page, prefix in PAGES.items():
        f = CSSDIR / f"{page}.css"
        txt = f.read_text(encoding="utf-8")
        txt, removed = strip_mirror(txt)
        if MARK in txt:                      # 可重複執行：先移除上一次的對齊層
            txt = txt.split(MARK)[0].rstrip() + "\n"
        txt = txt.rstrip() + "\n" + layer(page, prefix, txt).replace("__ROOT__", '[data-tc6-page="%s"]' % page) + EXTRA.get(page, "").replace("__ROOT__", '[data-tc6-page="%s"]' % page)
        f.write_text(txt, encoding="utf-8")
        print(f"{page:20s} mirror_removed={removed} bytes={len(txt)}")
