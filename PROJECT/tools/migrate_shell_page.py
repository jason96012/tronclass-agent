#!/usr/bin/env python3
"""把一個「獨立整頁」遷移成 App Shell 頁面（Phase 3.1 起的標準流程）。

做的事（機械、可重跑；每頁的人工部分只有 factory 的生命週期鉤子）：

  1. 抽出所有 inline `<style>` → `static/workspace/pages/<id>.css`，
     並把每一條規則**範圍化**到 `[data-tc6-page="<id>"]` 之下
     （`:root` / `html` / `body` 換成 scope 本身，`@media` 內遞迴，
     `@keyframes`／`@font-face` 原樣保留）。
  2. 抽出 inline `<script>` → `static/workspace/pages/<id>.js`，
     包成 `createPage(ctx)`（`ctx.root` 是 outlet，document 查詢改成 root 查詢，
     避免與宿主 id 相撞）＋ `TronclassWorkspacePages.register()` ＋ standalone boot。
  3. HTML：移除 inline style/script、加上白名單的 `<link>`／`<script defer>`、
     把內容區包成 `<div class="shell" data-workspace-content>`（頁面自己的
     `<header>` 留在外面 → 掛載時不會重複 Header）、`<body data-tc6-page>`。
  4. 頂層頁面移除多餘的返回按鈕／麵包屑（只在頁面自己 header 內，shell 由 chrome 提供）。

用法：
    python3 tools/migrate_shell_page.py --page homework
    python3 tools/migrate_shell_page.py --page credits --check
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re

CONTENT_MARK = "data-workspace-content"
RE_MAIN = re.compile(r"</?main\b[^>]*>")
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
STATIC = REPO / "src/adapters/admin_web/static"
PAGES = STATIC / "workspace/pages"

PAGES_CFG = {
    "homework": {
        "html": "homework.html",
        "title": "作業截止追蹤",
        # 外層容器（standalone 的版面容器）＝ scope 根；內容區＝裡面的 .hw-overview
        "scope_host": '<div class="shell">',
        "root_sel": ".shell",
        "content_root": None,
        # `.hw-overview` 只包住 statusbar/帳號/進度三塊，其餘（篩選、清單、主容器）
        # 是它的兄弟節點 → 內容區必須是「它到 </main> 之間的全部」。
        "content_root_new": ('<div class="hw-overview">', "</main>"),
    },
    "credits": {
        "html": "credits.html",
        "title": "學分狀態",
        "scope_host": "<body",              # body 當 scope 根
        "root_sel": None,
        "content_root": "<main>",
        "content_root_new": None,
        # 行為不在 HTML 內嵌，而在 /admin/static/credits.js（實體 static/js/credits.js）
        "js_file": "js/credits.js",
        # <main> 會被降級成 <div class="credit-main">，CSS 的 main 選擇器一併改名
        "main_class": "credit-main",
    },
    "bulletins": {
        "html": "bulletins.html",
        "title": "學校公告",
        "scope_host": '<div class="wrap">',
        "root_sel": ".wrap",
        "content_root": None,
        # 內容區沒有現成容器 → 新包一層（header 留在外面，避免重複 Header）。
        # 收尾用 content_root_end：`</div>` 插在標記「之前」，才不會插進註解裡。
        "content_root_new": ('<div class="pubform hidden-init" id="pubForm">', None),
        "content_root_end": "<!-- BULLETIN_PANEL",
    },

    # ── Phase 3.2 ────────────────────────────────────────────────────────
    "settings": {
        "html": "settings.html",
        "title": "個人設定",
        "scope_host": "<body",              # body[data-section="settings"]
        "root_sel": None,
        "content_root": '<main id="appSettingsRoot">',
        "main_class": "settings-main",      # 不可巢狀 main → 降級成 div
        "js_concat": True,                  # 9 段獨立 IIFE 依序併入同一 factory
    },
    "notifications": {
        "html": "notifications.html",
        "title": "通知設定",
        "scope_host": "<body",
        "root_sel": None,
        "content_root": "<main>",
        # 行為在外部檔案 static/js/notifications-page.js（頁面本身沒有 inline script）
        "js_file": "js/notifications-page.js",
    },
    "devices": {
        "html": "devices.html",
        "title": "裝置管理",
        "scope_host": '<div class="shell">',
        "root_sel": ".shell",
        "content_root": None,
        # 內容區 = .shell 裡「header.top 之後」到 .shell 收尾之間的全部
        # （header 不匯入 shell，避免重複 Header；由 _wrap_shell_content 收尾）
        "content_root_new": ('<section class="hero"', None),
        "content_root_end": "__SHELL_TAIL__",
    },
    "rest-days": {
        "html": "rest_days.html",
        "title": "休息日與寒暑假",
        "scope_host": '<div class="shell">',
        "root_sel": ".shell",
        "content_root": None,
        "content_root_new": ('<section class="hero"', None),
        # 內容區含底部的 #daySheet 日曆編輯面板（同屬 .shell，卸載時一起消失）
        "content_root_end": "__SHELL_TAIL__",
    },
    # ── Phase 3.3（管理功能頁）──────────────────────────
    "activity": {
        "html": "activity.html",
        "title": "活動紀錄",
        "scope_host": "<body",              # body[data-section="activity"]
        "root_sel": None,
        "content_root": "<main>",
        "main_class": "activity-main",      # 不可巢狀 main → 降級成 div
        "js_concat": True,                  # 9 段 inline script 併入同一 factory
    },
    "radar": {
        "html": "radar.html",
        "title": "雷達點名",
        "scope_host": "<body",
        "root_sel": None,
        "content_root": '<div class="wrap">',
        "main_class": "radar-main",
        "js_concat": True,                 # 2 段 inline script
    },
    "radar-input": {
        "html": "radar_input.html",
        "title": "雷達設定",
        "scope_host": "<body",
        "root_sel": None,
        "content_root": '<div class="wrap">',
        "main_class": "radar-input-main",
        "js_concat": True,                 # 1 段 inline script
    },
    "ai": {
        "html": "ai.html",
        "title": "AI 工具",
        # 内容根：<main class="chat-panel" id="chatPanel">（頁面自己就是聊天版面的容器）
        "scope_host": "<body",
        "root_sel": None,
        # 内容根是整個版面容器 <div class="app">：左右側欄與底部面板都在
        # <main class="chat-panel"> **外面**，只取 main 會把它們整塊丢掉
        # （timeline／rightSidebar／bottomPanel 都會消失）。
        # 内容根＝從 <div class="app"> 到 </body> 之前：sidebarOverlay／commandPalette／
        # toastContainer 這些覆蓋層寫在 .app **外面**（body 直屬），只取 .app 會讓它們
        # 整塊消失，模組初始化就會抱怨「缺少元素」而停擺（OUTSIDE_CONTENT_ROOT_V1）。
        "content_root": None,
        "content_root_new": ('<div class="app">', None),
        "content_root_end": "</body>",
        # 内部的 <main class="chat-panel"> 由 SHELL_INNER_MAIN_V1 降級成 <div>。
        # AI_VISUAL_CSS_V1：這一頁的版面 CSS **不在 HTML 裡**，而是 head 的
        # <link rel="stylesheet" href="/admin/static/ai/opencode.css">。
        # shell 掛載只匯入內容節點、不會帶 <link>，所以整頁會變成沒有樣式的裸 HTML
        # （側欄／工具列／輸入框全走位、file input 直接露出來）。這裡把外部樣式表
        # 併進 pages/ai.css 一起範圍化，掛載與直開共用同一份（P1-03）。
        "css_links": ["opencode.css"],
        # 這一頁 0 段 inline script：行為在外部 ES module（/admin/static/ai/js/opencode.js）。
        # factory 是手寫的 pages/ai.js（負責掛載 module 與離頁清理），不由本工具產生。
        "js_handwritten": True,
    },
    "files": {
        "html": "files.html",
        "title": "教材雲端硬碟",
        "scope_host": "<body",
        "root_sel": None,
        # 内容根：header 之後的「全部」（<div class="main"> 到 </body> 之前）。
        # 這一頁的節點散在 <main class="content"> 以外（預覽 modal、手機列、
        # 分享對話框、上傳 input、toast 都在 main 之後；#driveSheet 在 main 之前），
        # 只取 <main> 會把這些全部丢掉——與 radar 的 #saveBarMobile 同一類缺陷。
        "content_root": None,
        "content_root_new": ('<div class="main">', None),
        "content_root_end": "</body>",
        "main_class": "files-main",          # 不可巢狀 main → 降級成 div
        "js_concat": True,
        # 行為依賴的外部全域（原頁以 <script src> 載入）
        "js_prelude": ["js/subpage-fetch.js", "js/material-preview.js"],
    },
    "timetable": {
        "html": "timetable.html",
        "title": "課表",
        "scope_host": "<body",
        "root_sel": None,
        "content_root": '<main class="page">',
        "main_class": "timetable-main",
        "js_concat": True,                 # 10 段 inline script
    },
    "suspensions": {
        "html": "suspensions.html",
        "title": "停權管理",
        "scope_host": "<body",
        "root_sel": None,
        "content_root": '<main class="wrap" id="suspensionsPage">',
        "main_class": "suspensions-main",
        "js_file": "js/suspensions-admin.js",
    },
    "logs": {
        "html": "logs.html",
        "title": "系統日誌",
        "scope_host": "<body",
        "root_sel": None,
        "content_root": "<main>",
        "main_class": "logs-main",
        "js_concat": True,                  # 6 段 inline script
    },
    "health": {
        "html": "health.html",
        "title": "系統健康",
        "scope_host": "<body",
        "root_sel": None,
        "content_root": '<main class="card">',
        # CONTENT_ROOT_CLOSE_V1：內容根是 <main>，收合標籤要跟著寫成 </main>，
        # 否則 <main> 沒收合，瀏覽器會把後面的節點全吞進 main，內容區取 innerHTML 就空了。
        "content_root_new": ('<main class="card">', "</main>"),
        "main_class": "health-main",
        "js_concat": True,                  # 10 段 inline script
    },
    "blacklist": {
        "html": "blacklist.html",
        "title": "IP 黑名單",
        "scope_host": "<body",              # body[data-section="blacklist"]
        "root_sel": None,
        "content_root": "<main>",
        "main_class": "blacklist-main",
    },
    "shares": {
        "html": "shares.html",
        "title": "分享管理",
        "scope_host": '<div class="wrap">',
        "root_sel": ".wrap",
        # scope_host 與 content_root 是同一個節點：scope 標記會先加上 data-tc6-page，
        # 所以這裡要寫「標記後」的字串才比對得到（工具的先後順序如此）。
        "content_root": '<div class="wrap" data-tc6-page="shares">',
        # 行為在外部檔案 static/js/shares-admin.js（頁面只有粒子背景的 inline script）
        "js_file": "js/shares-admin.js",
    },
    "update-times": {
        "html": "update_times.html",
        "title": "更新時間",
        "scope_host": '<div class="shell">',
        "root_sel": ".shell",
        "content_root": None,
        "content_root_new": ('<section class="hero"', None),
        "content_root_end": "__SHELL_TAIL__",
    },
}


# ── CSS 範圍化 ────────────────────────────────────────────────────────────

def _split_top_level_blocks(css: str):
    """把 CSS 切成 [(selector_or_atrule, body_or_None)]，支援 @media 巢狀。"""
    out, i, n = [], 0, len(css)
    buf = []
    while i < n:
        ch = css[i]
        if ch == "/" and i + 1 < n and css[i + 1] == "*":
            j = css.find("*/", i + 2)
            j = n if j < 0 else j + 2
            # COMMENT_NOT_SELECTOR_V1：註解不可以黏進下一條規則的選擇器。
            # 之前 `/* 主題變數 */ :root{…}` 會被 scope 成
            # `[data-tc6-page=x] /* 主題變數 */ :root{…}` —— 這是「後代的 :root」，
            # 永遠不會命中，整段主題變數／版面重置就被靜默丟掉（多頁變半套樣式）。
            # 這裡讓註解自己成為一個獨立片段，選擇器維持乾淨。
            pending = "".join(buf).strip()
            if pending:
                out.append((pending, None))
            buf = []
            out.append((css[i:j], None))
            i = j
            continue
        if ch == "{":
            head = "".join(buf).strip()
            buf = []
            depth, j = 1, i + 1
            while j < n and depth:
                if css[j] == "{":
                    depth += 1
                elif css[j] == "}":
                    depth -= 1
                j += 1
            body = css[i + 1:j - 1]
            out.append((head, body))
            i = j
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append((tail, None))
    return out


def _scope_selector(sel: str, scope: str, root_sel: str | None = None) -> str:
    sel = sel.strip()
    if not sel:
        return sel
    if scope in sel:
        return sel
    # ROOT_COMPOUND_V1：`:root:not([data-theme="dark"])`、`:root.has-x` 這種
    # 「以文件根開頭的複合選擇器」要把開頭換成 scope 本身（而不是變成
    # `[scope] :root…` —— 那是「scope 裡的 :root」，永遠不命中；
    # 之前淺色主題變數就是這樣整段失效，切到淺色仍是深色底）。
    sel = re.sub(r"^:root(?![\w-])", scope, sel)
    if sel.startswith(scope):
        return sel
    # 去掉 html / body / body[...] 這種「文件層」前綴：掛載時 scope 根是 outlet，
    # 這些前綴在兩種模式下都不該是選取條件的一部分。
    sel = re.sub(r"^(?:html\s+body|body\s+html|html|body(?:\[[^\]]*\])?)\s+", "", sel)
    if root_sel and (sel == root_sel or sel.startswith(root_sel + " ")):
        rest = sel[len(root_sel):].strip()
        # `.shell`（scope 根自己）→ `[data-tc6-page=x].shell`；`.shell .x` → `scope .x`
        return f"{scope}{root_sel}" if not rest else f"{scope} {rest}"
    if re.fullmatch(r"(:root|html|body)", sel):
        return scope
    return f"{scope} {sel}"


def normalise_doc_prefixes(css: str, page_id: str) -> str:
    """把「文件層選擇器」擺回正確位置（DOC_PREFIX_ORDER_V1）。

    scope 化之後會出現這種選擇器：
        [data-tc6-page="x"] html[data-theme="dark"] .tbtn
        [data-tc6-page="x"] body::before
    意思是「scope 裡面的 html／body」—— 永遠不存在，規則等於被丟掉
    （深色主題、body 裝飾層、登入態樣式整段失效）。正確順序是
    「文件層條件在前、scope 在後」：
        html[data-theme="dark"] [data-tc6-page="x"] .tbtn
        [data-tc6-page="x"]::before
    這樣直開（scope＝body）與掛載（scope＝outlet）都成立。
    """
    scope = f'[data-tc6-page="{page_id}"]'
    tok = r"(?:html|body|:root)"
    cond = r'(?:\.[\w-]+|#[\w-]+|\[[^\]]*\]|:(?!:)[\w-]+(?:\([^)]*\))?)*'
    pat = re.compile(re.escape(scope) + r"\s+" + tok + cond + r"(\s+[^,{]*)?$")

    def fix_one(sel: str) -> str:
        sel = sel.strip()
        m = pat.match(sel)
        if not m:
            return sel
        core = sel[len(scope):].strip()          # 去掉開頭的 scope
        mm = re.match(tok + cond, core)
        if not mm:
            return sel
        token_part = mm.group(0)
        rest = core[mm.end():].strip()
        # `body::before`、`html::-webkit-scrollbar`：偽元素掛在 scope 上
        pe = re.search(r"::[\w-]+", token_part)
        if pe:
            return f"{scope}{token_part[pe.start():]}" + (f" {rest}" if rest else "")
        conds = token_part[len(re.match(tok, token_part).group(0)):]
        if not conds:
            return f"{scope}" + (f" {rest}" if rest else "")
        base = re.match(tok, token_part).group(0)
        head = "html" if base == ":root" else base
        return f"{head}{conds} {scope}" + (f" {rest}" if rest else "")

    parts = []
    for head, body in _split_top_level_blocks(css):
        if body is None:
            parts.append(head)
            continue
        low = head.lower()
        if low.startswith(("@media", "@supports", "@layer")):
            parts.append(f"{head}{{{normalise_doc_prefixes(body, page_id)}}}")
            continue
        if low.startswith(("@keyframes", "@font-face", "@page")):
            parts.append(f"{head}{{{body}}}")
            continue
        parts.append(",".join(fix_one(x) for x in head.split(",")) + "{" + body + "}")
    out = "\n".join(parts)
    # 最後再收一次：`[scope] body …`／`[scope] html …`（沒有附帶條件）直接去掉該層，
    # 這種殘留來自「多段認證狀態選擇器」被逐段拆解後的結果。
    bare = re.compile(re.escape(scope) + r"\s+(?:body|html|:root)(?=\s|,|\{|::|:)", re.I)
    for _ in range(3):
        new_out = bare.sub(scope, out)
        if new_out == out:
            break
        out = new_out
    return out


def rewrite_main_type(css: str, main_class: str) -> str:
    """把 CSS 裡的 `main` 型別選擇器換成降級後的容器類別（SHELL_INNER_MAIN_V1）。

    只在 `main` 是複合選擇器的型別部分時替換（`main{…}`、`body … main.x{…}`），
    不會動到 `.main-nav`、`#mainContent` 這種名字裡剛好有 main 的選擇器。
    """
    def fix_selector(sel: str) -> str:
        return re.sub(r"(^|[\s>+~])main(?![\w-])", lambda m: m.group(1) + "." + main_class, sel)

    parts = []
    for head, body in _split_top_level_blocks(css):
        if body is None:
            parts.append(head)
            continue
        low = head.lower()
        if low.startswith(("@media", "@supports", "@layer")):
            parts.append(f"{head}{{{rewrite_main_type(body, main_class)}}}")
            continue
        if low.startswith(("@keyframes", "@font-face", "@page")):
            parts.append(f"{head}{{{body}}}")
            continue
        parts.append(",".join(fix_selector(s) for s in head.split(",")) + "{" + body + "}")
    return "\n".join(parts)




def scope_css(css: str, page_id: str, root_sel: str | None = None) -> str:
    scope = f'[data-tc6-page="{page_id}"]'
    parts = []
    for head, body in _split_top_level_blocks(css):
        if body is None:
            parts.append(head)
            continue
        low = head.lower()
        if low.startswith("@media") or low.startswith("@supports") or low.startswith("@layer"):
            parts.append(f"{head}{{{scope_css(body, page_id, root_sel)}}}")
            continue
        if low.startswith("@keyframes") or low.startswith("@font-face") or low.startswith("@page"):
            parts.append(f"{head}{{{body}}}")
            continue
        sels = ",".join(_scope_selector(s, scope, root_sel) for s in head.split(","))
        if root_sel is None and all(part.strip() == scope for part in sels.split(",")):
            # ROOT_NO_PAINT_V1：頁面原本寫在 body 上的「底色／顏色」是用來塗滿整份文件，
            # 掛載後 scope 根只是 outlet（一格內容區），塗上去會變成白色方塊。
            # 只留下變數與字型／盒模型宣告，畫在內容上的由頁面自己負責。
            body = ";".join(
                decl for decl in body.split(";")
                if decl.split(":")[0].strip().lower() not in (
                    "background", "background-color", "background-image",
                    "color", "min-height", "position", "inset", "z-index")
            )
            if not body.strip():
                continue
        parts.append(f"{sels}{{{body}}}")
    return "\n".join(parts)


# ── JS 轉 factory ─────────────────────────────────────────────────────────

def to_factory(js: str, page_id: str, title: str, has_lifecycle: bool) -> str:
    """把原本的 inline IIFE 內容包成 createPage(ctx) 的 factory。"""
    body = js.strip()
    # 去掉最外層 (function(){ ... })(); 或 (()=>{...})()；
    # 前面可能有註解區塊（學分狀態的 static/js/credits.js 就是這樣開頭）。
    lead = re.match(r"^((?:/\*[\s\S]*?\*/\s*)*)", body).group(1)
    rest = body[len(lead):]
    m = re.match(r"^\(\s*(?:function\s*\([^)]*\)|\(\s*\)\s*=>)\s*\{\s*'use strict';?", rest)
    if m:
        rest = re.sub(r"\}\s*\)\s*\(\s*\)\s*;?\s*$", "", rest[m.end():])
        body = lead + rest
        # JS_CONCAT_MULTI_IIFE_V1：多段 inline script 併在一起時，上面只會剝掉「整份字串
        # 最後面」那個 `})();`；第一段的收尾（後面還接著第二段）會留下來，變成孤兒
        # `})();` → 語法錯誤（雷達點名頁就是這樣）。這裡把「緊接在下一段標記之前」的
        # 收尾一併剝掉，只影響被剝過頭的多段頁面。
        # 註：段與段之間的空行數不該是必要條件（合成輸入常常只有一個換行），
        # 所以這裡吃「一個以上」的換行，而不是硬性要求剛好兩個。
        body = re.sub(r"\n\}\s*\)\s*\(\s*\)\s*;\s*(?:\n\s*)+(/\* ── INLINE SCRIPT)",
                      r"\n\n\1", body)
    # 頁面自己的 `const q = id => document.getElementById(id);`（含改寫後的自呼版）
    # 一律移除：factory 已經提供 root 範圍的 q。
    body = re.sub(r"^\s*const q\s*=\s*id\s*=>[^\n]*;\s*\n", "", body, flags=re.M)
    # 全域 `function q(id){ return document.getElementById(id); }` 也由 factory 提供
    # （上面的 getElementById 改寫會讓它變成自我遞迴，直接移除）。
    body = re.sub(r"^\s*function q\(id\)\s*\{\s*return\s+"
                  r"(?:q|document\.getElementById)\(id\)\s*;?\s*\}\s*;?\s*$\n?",
                  "", body, flags=re.M)
    # 原本常見的 `const q = id => document.getElementById(id);` 會被上面那行改成
    # 自我遞迴，直接移除（factory 已經提供 root 範圍的 q）。
    body = re.sub(r"^\s*const q = id => q\(id\);\s*$\n?", "", body, flags=re.M)
    body = body.replace("document.getElementById(", "q(")
    body = body.replace("document.querySelectorAll(", "root.querySelectorAll(")
    body = body.replace("document.querySelector(", "root.querySelector(")
    # 頁面自己建立的 modal／toast／下載用 <a>：改掛 root 內的 ownLayer（見 DIAGNOSTIC 說明）。
    body = body.replace("document.body.appendChild(", "ownLayer.appendChild(")
    hooks = {
        "dirty": "      dirty() { return false; },",
        "leave": "      leave() {},",
        "dispose": "      dispose() { disposed = true; },",
    }
    if has_lifecycle:
        hooks = {
            "dirty": "      dirty() { return false; },",
            "leave": "      leave() {},",
            "dispose": "      dispose() { disposed = true; clearLifecycle(); },",
        }
    return f"""/* ══════════════════════════════════════════════════════════════════════════
   {title} — App Shell factory（Phase 3.1 遷移）
   --------------------------------------------------------------------------
   * 這個檔案是由 `tools/migrate_shell_page.py` 從 `static/{page_id}.html` 內嵌的
     `<script>` 抽出來的，行為與原本逐行相同（只有 document 查詢改成 root 查詢，
     避免與宿主的同名 id／selector 相撞）。
   * 註冊：`TronclassWorkspacePages.register('{page_id}', ctx => createPage(ctx))`
     —— factory 名稱在 routes.json，由 navigation.js 以 <script src> 白名單載入。
   * 兩種啟動路徑共用同一份實作：
       1. 被 shell 掛載 → navigation.js 呼叫 createPage(ctx)，ctx.root 是 outlet。
       2. 直接開啟 /admin/{page_id} → 本檔在 DOMContentLoaded 後自行啟動。
   * 生命週期：factory 回傳 {{dirty, leave, dispose}}；listener 一律綁在
     ctx.signal（AbortController）上，dispose 時一次解除。
   ══════════════════════════════════════════════════════════════════════════ */
(() => {{
  'use strict';

  const ROUTE_ID = '{page_id}';
  let activePage = null;

  function createPage(ctx) {{
    const root = ctx.root;
    const signal = ctx.signal;
    /* DYNAMIC_NODES_V1（強化版）：頁面自己用 JS 建立的 modal／toast 一律掛進
       root 內的專屬圖層 ownLayer，**不再** append 到 document.body。
       好處：(1) 不會誤操作宿主的同名節點（沒有 document fallback 了）；
             (2) 卸載時節點隨 outlet 一起消失，不需要額外清理清單；
             (3) 樣式仍留在 [data-tc6-page] 範圍內。 */
    const ownLayer = document.createElement('div');
    ownLayer.className = 'tc6-page-layer';
    ownLayer.setAttribute('data-tc6-page-layer', ROUTE_ID);
    root.appendChild(ownLayer);
    /* DYNAMIC_SAFE_Q_V1：原本的 `'#' + id` 遇到空字串／含特殊字元的動態 id
       （例如 `getElementById(location.hash.slice(1))` 在沒有 hash 時就是空的）
       會丟 SyntaxError，整個頁面初始化失敗。用屬性選擇器並先擋掉空值。 */
    const q = id => {{
      const key = String(id == null ? '' : id);
      if (!key) return null;
      /* 內容區自己就是那個節點時（settings 的 q('appSettingsRoot')）要回 root 本身，
         否則頁面腳本會拿到 null。 */
      if (root.id === key) return root;
      return byId(root, key) || byId(ownLayer, key);
    }};
    /* 以 id 屬性逐一比對，不用 `'#' + id` 組選擇器：動態 id 可能是空字串、
       含空白或引號，組選擇器會丟 SyntaxError（settings 的
       getElementById(location.hash.slice(1)) 就是這樣炸掉的）。 */
    function byId(host, key) {{
      for (const el of host.querySelectorAll('[id]')) {{
        if (el.id === key) return el;
      }}
      return null;
    }}
    let disposed = false;
    function clearLifecycle() {{ /* 由各頁補上（timer／observer） */ }}

{body}

    activePage = {{
{hooks['dirty']}
{hooks['leave']}
{hooks['dispose']}
    }};
    return activePage;
  }}

  if (window.TronclassWorkspacePages) {{
    window.TronclassWorkspacePages.register(ROUTE_ID, ctx => createPage(ctx));
  }}

  /* 獨立開啟（直接輸入網址或新分頁）：shell 掛載時不會走到這裡。 */
  function standaloneBoot() {{
    if (document.documentElement.dataset.workspaceShell === '1') return;
    const region = document.querySelector('[data-workspace-content]');
    if (!region) return;
    const controller = new AbortController();
    createPage({{ root: region, route: null, signal: controller.signal, standalone: true }});
    window.addEventListener('pagehide', () => controller.abort(), {{ once: true }});
  }}

  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', standaloneBoot, {{ once: true }});
  }} else {{
    standaloneBoot();
  }}
}})();
"""


PAGE_CSS_APPEND = {
    "rest-days": """/* HOST_HEADING_OVERRIDE_V1：宿主的 theme.css 會把 h2 放大到 18px／字重 780，
   掛載後卡片標題（例如「自訂覆寫 config/holidays.json」）在 390px 會撐出 51px 的
   水平溢出。這裡把卡片標題釘回頁面原本的 17px／700，並允許長字串換行。 */
[data-tc6-page="rest-days"] .card h2{font-size:17px;font-weight:700;min-width:0;overflow-wrap:anywhere}
[data-tc6-page="rest-days"] .toolbar{flex-wrap:wrap}
[data-tc6-page="rest-days"] .kv{overflow-wrap:anywhere}
""",
    "devices": '[data-tc6-page="devices"] .tc6-confirm{\n  position:fixed; inset:0; z-index:60; display:flex; align-items:center; justify-content:center;\n  background:rgba(12,16,28,.45); padding:16px;\n}\n[data-tc6-page="devices"] .tc6-confirm-box{\n  width:min(420px,100%); background:var(--surface,#fff); color:inherit;\n  border-radius:14px; padding:18px 18px 14px; box-shadow:0 18px 48px rgba(0,0,0,.28);\n  font-size:15px; line-height:1.6;\n}\n[data-tc6-page="devices"] .tc6-confirm-text{margin:0 0 14px}\n[data-tc6-page="devices"] .tc6-confirm-actions{display:flex; gap:10px; justify-content:flex-end}\n[data-tc6-page="devices"] .tc6-confirm-actions button{\n  min-height:44px; padding:0 18px; border-radius:10px; border:1px solid rgba(0,0,0,.12);\n  background:transparent; font-size:15px; cursor:pointer;\n}\n[data-tc6-page="devices"] .tc6-confirm-ok{background:var(--primary,#2f6fed); color:#fff; border-color:transparent}\n[data-tc6-page="devices"] .hero',
}

PAGE_CSS_POST = {
    "homework": [
        # <main> 已降級為 <div>（SHELL_INNER_MAIN_V1）：手機底部留白改掛在容器本身，
        # 掛載與直開一致。
        ('main{padding-bottom:calc(132px + env(safe-area-inset-bottom,0px))!important}',
         '#homeworkContainer{padding-bottom:calc(132px + env(safe-area-inset-bottom,0px))!important}'),
    ],
}



def _update_times_move_refresh(html: str) -> str:
    """把 header 裡的「重新整理」搬進卡片工具列（REFRESH_IN_CONTENT_V1）。

    header 不會被匯入 shell，留在裡面的 #refreshBtn 掛載後就找不到，
    「重新整理」與它的 click 綁定都會失效。搬到第一張卡片的工具列，
    直開與掛載兩種模式都拿得到（直開時外觀與原本的 header 幾乎相同）。
    """
    m = re.search(r'<button\b[^>]*id="refreshBtn"[^>]*>.*?</button>', html, re.S)
    if not m:
        return html
    button = m.group(0)
    rest = html[:m.start()] + html[m.end():]
    # 這支 hook 在「標記內容區」之前執行，所以用版面順序定位：
    # 第一個 toolbar 一定在 hero 之後（內容區內）。
    start = rest.find('<section class="hero"')
    toolbar = rest.find('<div class="toolbar"', start) if start >= 0 else -1
    if start < 0 or toolbar < 0:
        return html
    insert_at = rest.index('>', toolbar) + 1
    return rest[:insert_at] + button + rest[insert_at:]


def _restdays_move_sheet(html: str) -> str:
    """把 body 層的 #daySheet 搬進 `.shell` 內（REST_DAY_SHEET_INSIDE_V1）。

    原始頁面的日期操作面板是 `.shell` 的**兄弟節點**（body 直屬）。遷移時內容區
    只會匯入 `.shell` 裡 header 之後的部分，面板會留在外面：掛載後 `q('daySheet')`
    找不到節點，點日期直接丟錯。搬到 `.shell` 收尾之前，兩種模式都在同一棵樹裡。
    """
    marker = "<!-- REST_DAY_EDIT_V1"
    start = html.find(marker)
    if start < 0:
        return html
    end = html.rindex("</div>") + len("</div>")
    block = html[start:end]
    rest = html[:start] + html[end:]
    close = rest.rindex("</div>")
    return rest[:close] + block + "\n" + rest[close:]


def _wrap_shell_tail(html: str, start_marker: str) -> str:
    """把 start_marker 到「.shell 收尾的那個 </div>」之間包成內容區。

    這幾頁（devices／rest_days／update_times）的結構是
    `<div class="shell"><header class="top">…</header> 內文… </div>`，
    header 不能匯進 shell（會重複 Header），所以內容區從 header 之後開始，
    到 .shell 的收尾 `</div>`（＝整份文件最後一個 `</div>`）為止。
    """
    i = html.find(start_marker)
    if i < 0:
        return html
    j = html.rfind("</div>")
    if j < i:
        return html
    return html[:i] + '<div data-workspace-content>\n' + html[i:j] + "\n</div>\n" + html[j:]


def _bulletins_move_toolbar(html: str) -> str:
    """把 header 裡被 JS 引用的四顆控制項搬進內容區（BULLETIN_TOOLBAR_V1）。

    header 不會被匯入 shell，留在那裡的 #count／#publishBtn／#refresh／#showReadChip
    在掛載後會變成「找不到節點」，公告數量、發佈、重新整理、未讀篩選全部失效。
    搬到內容區最上方的工具列，兩種模式都拿得到（直開時外觀與原本的 header 相當）。
    """
    moved = []
    for el_id in ("count", "publishBtn", "refresh", "showReadChip"):
        m = re.search(r'\s*<(span|button|div)\b[^>]*id="' + el_id + r'"[^>]*>.*?</\1>',
                      html, re.S)
        if not m:
            continue
        moved.append(m.group(0).strip())
        html = html[:m.start()] + html[m.end():]
    if not moved:
        return html
    bar = ('\n  <div class="bl-page-toolbar" role="group" aria-label="公告工具列">\n    '
           + "\n    ".join(moved) + "\n  </div>")
    marker = '<div data-workspace-content>'
    i = html.find(marker)
    return html[:i + len(marker)] + bar + html[i + len(marker):]



def _div_block_span(html: str, start: int) -> int:
    """從 `<div ...>` 的起點找出對應的收尾位置（含 nested div 與自我收尾）。"""
    import re as _re
    depth = 0
    for m in _re.finditer(r"<(/?)div\b[^>]*?(/?)>", html[start:]):
        if m.group(1) == "/" or m.group(2) == "/":
            depth -= 1
        else:
            depth += 1
        if depth == 0:
            return start + m.end()
    raise ValueError("div 沒有對應的收尾")


def _move_block_into_content(html: str, block_id: str, anchor: str) -> str:
    """OUTSIDE_CONTENT_ROOT_V1：把「內容根之外」的 body 直屬區塊搬進內容根。

    Phase 3.4 的 radar／radar-input 兩頁把手機版儲存列 #saveBarMobile 放在
    `<div class="wrap" data-workspace-content>` 之後（body 直屬）。掛進 shell 時
    只會匯入內容根的內容，那一整塊會被丟掉，於是頁面 JS 的
    `$('saveBarReset').addEventListener(...)` 拿到 null，整個初始化失敗——
    功能是「默默消失」，不是可選的裝飾。這裡把它搬進內容根結尾，語意與原本一致
    （手機版固定列由 CSS 定位，位置不受文件順序影響）。
    """
    marker = f'<div id="{block_id}"'
    if marker not in html:
        return html
    start = html.index(marker)
    end = _div_block_span(html, start)
    block = html[start:end]
    html = html[:start] + html[end:]
    if anchor not in html:
        return html + block
    a = html.index(anchor)
    close = _div_block_span(html, a)
    # 插在內容根「收尾標籤之前」，不是收尾標籤之後（否則還是留在內容根外）。
    insert_at = html.rindex("</div>", a, close)
    return html[:insert_at] + block + html[insert_at:]


def _admin_move_header_actions(html: str, keep: tuple[str, ...] = ("refresh",),
                               anchor: str = "<main>") -> str:
    """把 header 裡被 JS 引用的按鈕搬進內容區（返回鈕留在 header，供直開使用）。

    Phase 3.1 契約：頂層頁面不該有返回鈕；header 也不會被匯入 shell，
    留在那裡的按鈕掛載後 `q()` 找不到，功能默默失效。
    """
    import re as _re
    # 註：各頁 header 的 class 不一樣（topbar／top），不能寫死。
    m = _re.search(r"<header\b[^>]*>(.*?)</header>", html, _re.S)
    if not m:
        return html
    inner = m.group(1)
    moved = []
    for el_id in keep:
        b = _re.search(r'\s*<button\b[^>]*id="' + el_id + r'"[^>]*>.*?</button>', inner, _re.S)
        if b:
            moved.append(b.group(0).strip())
            inner = inner[:b.start()] + inner[b.end():]
    # 註：返回鈕保留在 header。header 不會被匯入 shell（掛載時看不到），
    # 但直開時它仍是必要的出口；Phase 3.1 契約說的是「shell 內不要出現」。
    if not moved:
        return html
    bar = ('\n  <div class="tc6-content-actions" role="group" aria-label="頁面工具列">\n    '
           + "\n    ".join(moved) + "\n  </div>")
    if anchor not in html:
        return html
    head = html[:m.start()] + '<header class="topbar">' + inner + '</header>' + html[m.end():]
    idx = head.index(anchor) + len(anchor)
    return head[:idx] + bar + head[idx:]


def _move_header_nodes(html: str, patterns: tuple[str, ...]) -> tuple[str, list[str]]:
    """把 header 内符合 patterns（正則）的節點整個搬出來，回傳 (html, 節點清單)。"""
    import re as _re
    m = _re.search(r"<header\b[^>]*>(.*?)</header>", html, _re.S)
    if not m:
        return html, []
    inner, moved = m.group(1), []
    for pat in patterns:
        mm = _re.search(pat, inner, _re.S)
        if not mm:
            continue
        moved.append(mm.group(0).strip())
        inner = inner[:mm.start()] + inner[mm.end():]
    head = html[:m.start()] + "<header class=\"topbar\">" + inner + "</header>" + html[m.end():]
    return head, moved


def _files_prepare(html: str) -> str:
    """教材雲端硬碟：header 内的搜尋／匯入／重新整理／上一層搬到内容區。

    header 不會被匯入 shell，留在那裡的節點掛載後 `q()` 全部拿到 null
    （搜尋框、重新整理、匯入、上一層都是 JS 直接綁事件的核心操作，不是裝飾）。
    `#driveSheet`（選擇雲端硬碟的對話框）寫在内容根之前，同樣要搬進來，
    否則 driveSheet／driveChoices／driveItem 全拿 null。
    另外把與宿主同名的 id 改名（`#toast`／`#mRefresh`）。
    """
    import re as _re
    head, moved = _move_header_nodes(html, (
        r'<button\b[^>]*id="driveFind".*?</button>',
        r'<div class="search-wrap">.*?</div>',
        r'<a\b[^>]*id="dashboardLink".*?</a>',
        r'<button\b[^>]*id="refresh".*?</button>',
        r'<button\b[^>]*id="mImportTop".*?</button>',
        r'<button\b[^>]*id="filesBackDashboardBtn".*?</button>',
    ))
    m = _re.search(r'<dialog\b[^>]*id="driveSheet".*?</dialog>', head, _re.S)
    if m:
        moved.append(m.group(0).strip())
        head = head[:m.start()] + head[m.end():]
    anchor = '<div class="main">'
    if moved and anchor in head:
        bar = ('\n  <div class="tc6-content-actions" role="group" aria-label="頁面工具列">\n    '
               + "\n    ".join(moved) + "\n  </div>")
        i = head.index(anchor) + len(anchor)
        head = head[:i] + bar + head[i:]
    # DUP_ID_TOAST_V1：宿主已有 #toast。
    head = head.replace('<div id="toast"', '<div id="filesToast"')
    # DUP_ID_MREFRESH_V1：宿主手機列已有 #mRefresh；同名會互相覆蓋。
    head = head.replace('id="mRefresh"', 'id="filesMRefresh"')
    return head


def _timetable_prepare(html: str) -> str:
    """DUP_ID_TOAST_V1：課表頁自帶 #toast，與宿主的全域提示同名。

    同一份文件出現兩個 #toast，`document.querySelector('#toast')` 會拿到不確定的那一個，
    宿主提示與頁面提示互相蓋掉。JS 的引用同步改成 q('timetableToast')。
    """
    return html.replace('<div id="toast"', '<div id="timetableToast"')


def _logs_prepare(html: str) -> str:
    """logs：header 的重新整理鈕搬進內容區；自帶 #toast 改名避免與宿主同名。

    宿主 dashboard 文件本身有一個 #toast，頁面內容區再帶一個同名節點時，
    `document.querySelector('#toast')` 會拿到不確定的那一個 → 宿主提示與頁面提示互相蓋掉。
    CSS 用的是 `.toast` 類別選擇器，所以只改 id 不影響樣式。
    """
    html = _admin_move_header_actions(html, keep=("refresh", "refreshBtn"))
    return html.replace('<div id="toast" class="toast"></div>',
                        '<div id="logsToast" class="toast"></div>')


def _activity_rename_toast(html: str) -> str:
    """DUP_ID_TOAST_V1：把頁面自己的 #toast 改名。

    宿主的 dashboard 文件裡已經有一個 #toast（全域提示）。頁面內容區也有同名節點時，
    同一份文件會出現兩個 #toast：`document.querySelector('#toast')` 拿到誰不一定，
    宿主提示與頁面提示會互相蓋掉——典型跨頁污染。
    """
    html = _admin_move_header_actions(html)
    return html.replace('<div id="toast" class="toast"></div>',
                        '<div id="activityToast" class="toast"></div>')


def _health_css_unhide(css: str) -> str:
    """HEALTH_AUTH_GATE_CSS_V1：原頁為了避免登入卡閃一下，整份文件先 visibility:hidden，
    等認證腳本加上 html.tron-auth-ok 才顯示。掛進 shell 後那段認證腳本不會跑，
    頁面就永遠隱形（節點在、文字看不到）。

    這裡只移除「頁面根／html 層級的隱形規則」，認證仍由 Rust 端 + shell 共用 401 流程負責
    （沒有放寬任何權限判斷，只是不讓樣式層把內容遮蔽掉）。
    """

    def keep(rule: str) -> bool:
        flat = "".join(rule.split())
        if "visibility:hidden!important" not in flat:
            return True
        sel = flat.split("{")[0]
        return not (sel.endswith("]") or "]html" in sel or "]body" in sel)

    return "".join(r for r in re.split(r"(?<=\})", css) if keep(r))


PAGE_CSS_FN = {"health": _health_css_unhide}

PAGE_CSS_APPEND = dict(PAGE_CSS_APPEND) if isinstance(PAGE_CSS_APPEND, dict) else {}
PAGE_CSS_APPEND["ai"] = """/* ── AI_SHELL_FIT_V1：把 App 版面接到 shell 的內容區 ────────────────────
   AI 頁原本是「整份文件＝一個固定視窗的 App」：body 100% 高、.app 100dvh、
   面板自己內部捲動。掛進 shell 後根節點變成 outlet（一格內容區），因此需要
   三條接線規則，全部走正常 flex 契約，沒有 !important：
     1. 掛載模式的 outlet＝明確高度（扣掉上下 header），App 才能在裡面自己捲。
     2. 內容根 wrapper 撐滿 outlet。
     3. .app 用 flex 撐滿 wrapper（原本 100dvh 在 shell 內會多出 header 的高度）。
   直開模式（body 是根）只多一條 flex 方向，其餘不受影響。 */
.tc6-outlet[data-tc6-page="ai"]{
  display:flex;flex-direction:column;min-height:0;overflow:hidden;
  height:calc(100dvh - var(--tc6-header-h,64px) * 2);
}
body[data-tc6-page="ai"]{display:flex;flex-direction:column}
[data-tc6-page="ai"]>[data-workspace-content]{
  display:flex;flex-direction:column;flex:1 1 auto;min-height:0;min-width:0;
}
[data-tc6-page="ai"] .app{flex:1 1 auto;height:auto;min-height:0;min-width:0}
[data-tc6-page="ai"]{overflow-x:hidden}
"""

PAGE_CSS_APPEND["shares"] = """/* SHARES_TABLE_SCROLL_V1：分享清單是寬表格（7 欄），390px 會把整頁撐出水平捲動。
   讓表格在自己的容器裡橫向捲動，頁面其他部分維持不溢出。 */
@media(max-width:820px){
  [data-tc6-page="shares"] #content{overflow-x:auto;-webkit-overflow-scrolling:touch}
  [data-tc6-page="shares"] #content table{min-width:640px}
}

"""
PAGE_ASYNC_FIX = {"blacklist", "suspensions", "timetable", "radar", "files"}

PAGE_HTML_PRE_FN = {
    "activity": _activity_rename_toast,
    "blacklist": lambda html: _admin_move_header_actions(html, keep=("reload",)),
    "logs": _logs_prepare,
    # radar 兩頁沒有 <main>，內容根是 <div class="wrap">：工具列要插在內容根裡面，
    # 不能插到 header 與 wrap 之間（那樣掛載後就不在內容區裡了）。
    "radar": lambda html: _move_block_into_content(
        _admin_move_header_actions(
            html, keep=("reloadBtn", "dashBtn"), anchor='<div class="wrap">'),
        "saveBarMobile", '<div class="wrap"'),
    "radar-input": lambda html: _move_block_into_content(
        _admin_move_header_actions(html, keep=("reloadBtn",), anchor='<div class="wrap">'),
        "saveBarMobile", '<div class="wrap"'),
    "timetable": _timetable_prepare,
    "files": _files_prepare,
    "rest-days": _restdays_move_sheet,
    "update-times": _update_times_move_refresh,
}

def _shares_strip(html: str) -> str:
    """分享管理：移除多餘的「返回控制台」與粒子背景 script。

    · 返回控制台：頂層頁面在 shell 內是重複的出口（Phase 3.1 契約）。
    · particles：整頁固定的全螢幕 canvas 是給獨立頁用的背景動畫；掛進 shell 後
      會蓋在宿主上面，且 shell 本身已有統一的背景光暈（SHARES_PARTICLES_SHELL_OFF）。
    """
    import re as _re
    html = _re.sub(r'\s*<a\b[^>]*href="/admin"[^>]*>\s*<button[^>]*>返回控制台</button>\s*</a>',
                   '', html)
    html = _re.sub(r'<script id="sharesParticlesV1">.*?</script>', '', html, flags=_re.S)
    return html


def _health_strip_redirects(html: str) -> str:
    """系統健康頁原本內建「沒登入就 location.replace(...)」的 legacy 轉址 IIFE。

    掛進 shell 之後，那些判斷會把整個宿主導回 /admin（頁面看起來像「一進去就被踢出」）。
    權限已經由 Rust 端把關，這裡移除含 location.replace 的 script，其餘照留。
    """
    import re as _re

    def drop(m):
        return "" if "location.replace(" in m.group(0) else m.group(0)

    html = _re.sub(r"<script(?![^>]*\bsrc=)[^>]*>.*?</script>", drop, html, flags=_re.S)
    # 內容根的結尾標籤在抽取過程會被寫成 </div>，這裡還原成 </main>，
    # 否則 <main> 沒有收合，瀏覽器解析後內容區會是空的（卡片在、文字不在）。
    return _re.sub(r'(<a id="go"[^>]*>[^<]*</a>)\s*</div>', r"\1\n  </main>", html)


PAGE_HTML_POST_FN = {
    "health": _health_strip_redirects,
    "shares": _shares_strip,
    "bulletins": _bulletins_move_toolbar,
}

PAGE_HTML_POST = {
    "credits": [
        # 舊的整頁腳本由 workspace/pages/credits.js 取代；留著會在直開時初始化兩次。
        ('\n<script src="/admin/static/credits.js"></script>', ""),
    ],
    "homework": [
        # #brandSub 原本在頁面 header（header 不會被匯入 shell），腳本掛載時只會寫到
        # 宿主的同名節點。搬進內容區的狀態列，兩種模式都由本頁擁有。
        ('<div class="meta" id="brandSub">即時倒數與未繳提醒</div>',
         '<div class="meta">即時倒數與未繳提醒</div>'),
        ('<div class="hw-statusbar-sub">最後更新：<span id="lastUpdated">—</span></div>',
         '<div class="hw-statusbar-sub">最後更新：<span id="lastUpdated">—</span></div>\n'
         '        <div class="hw-statusbar-sub" id="brandSub">即時倒數與未繳提醒</div>'),
    ],
}

_SETTINGS_HASH_RAIL = '\n    /* SHELL_HASH_RAIL_V1：設定頁的分類導覽用 `#grp-*` 錨點切換分類。掛進 shell 之後，\n       改 location.hash 會讓宿主 router 的歷史處理跑一次（頁面被重掛、分類跳回第一個），\n       使用者按分類看起來像「沒反應」。改成 replaceState 寫網址（不觸發 popstate／\n       hashchange）再自己派發 hashchange 讓頁面更新：網址仍可分享／深連結，直開模式不變。 */\n    root.addEventListener(\'click\', event => {\n      const anchor = event.target && event.target.closest\n        ? event.target.closest(\'#settingsRail a[href^="#grp-"]\') : null;\n      if (!anchor) return;\n      const hash = anchor.getAttribute(\'href\');\n      if (!hash || hash === \'#\') return;\n      if (document.documentElement.dataset.workspaceShell !== \'1\') return;  // 直開：維持原樣\n      event.preventDefault();\n      try { history.replaceState(history.state, \'\', hash); } catch { /* ignore */ }\n      window.dispatchEvent(new HashChangeEvent(\'hashchange\'));\n      const panel = q(hash.slice(1));\n      if (panel && panel.matches(\'details\')) panel.open = true;\n    }, { capture: true, signal });\n'

_DEVICES_CONFIRM_HELPER = "\n    /* OWN_CONFIRM_V1：原生 confirm() 會擋住整個宿主（Header／導覽都停住），也無法\n       跟著頁面樣式走。改成頁面自己擁有的對話框：掛在 ownLayer（卸載時隨 outlet\n       一起消失），回傳 Promise<boolean>——確定 true、取消／ESC／點背景 false。\n       頁面原本的「取消＝不做任何事」語意完全不變。 */\n    let pendingConfirmCloser = null;\n    function askOwnConfirm(text) {\n      return new Promise(resolve => {\n        const wrap = document.createElement('div');\n        wrap.className = 'tc6-confirm';\n        wrap.setAttribute('role', 'dialog');\n        wrap.setAttribute('aria-modal', 'true');\n        const box = document.createElement('div');\n        box.className = 'tc6-confirm-box';\n        const p = document.createElement('p');\n        p.className = 'tc6-confirm-text';\n        p.textContent = String(text == null ? '' : text);\n        const row = document.createElement('div');\n        row.className = 'tc6-confirm-actions';\n        const cancelBtn = document.createElement('button');\n        cancelBtn.type = 'button';\n        cancelBtn.className = 'tc6-confirm-cancel';\n        cancelBtn.textContent = '取消';\n        const okBtn = document.createElement('button');\n        okBtn.type = 'button';\n        okBtn.className = 'tc6-confirm-ok';\n        okBtn.textContent = '確定';\n        row.append(cancelBtn, okBtn);\n        box.append(p, row);\n        wrap.append(box);\n        ownLayer.appendChild(wrap);\n        function close(value) {\n          if (!wrap.isConnected) return;\n          wrap.remove();\n          pendingConfirmCloser = null;\n          resolve(value);\n        }\n        cancelBtn.addEventListener('click', () => close(false), { signal });\n        okBtn.addEventListener('click', () => close(true), { signal });\n        wrap.addEventListener('click', event => { if (event.target === wrap) close(false); }, { signal });\n        wrap.addEventListener('keydown', event => { if (event.key === 'Escape') close(false); }, { signal });\n        pendingConfirmCloser = () => close(false);\n        okBtn.focus();\n      });\n    }\n    function closePendingConfirm() { if (pendingConfirmCloser) pendingConfirmCloser(); }\n"

PAGE_JS_POST = {
    "files": [
        # DUP_ID_TOAST_V1／DUP_ID_MREFRESH_V1：與宿主同名節點改名（含 JS 内的字串）。
        ("'toast'", "'filesToast'"),
        ("'mRefresh'", "'filesMRefresh'"),
    ],
    # HOST_ISOLATION_V1：這些管理頁原本是獨立頁，內含「登入狀態／主題 bootstrap」片段，
    # 會改 documentElement／body 的 class 與 data-theme。掛進 shell 之後那些是宿主的節點，
    # 一改就是跨頁污染（主題被別頁改掉、auth class 殘留）。全部改成只作用在本頁 root。
    # 註：本頁只有通過 Rust 權限檢查才會被掛載，這些前端 auth 片段本來就是多餘的。
    "activity": [
        # HOST_ISOLATION_V1：這一頁原本是獨立頁，內含 legacy 的「登入狀態／主題 bootstrap」
        # 片段，會去改 documentElement／body 的 class 與 data-theme。掛進 shell 之後那是
        # 宿主的節點，一改就是跨頁污染（主題被別頁改掉、auth class 殘留）。
        # 作法是把它們的「寫入」目標換成一個游離節點 pageRoot：模組層級不會拋
        # `root is not defined`，也不會碰到宿主；頁面本身已由 Rust 權限檢查保護，
        # 這些前端 auth 片段本來就不需要真的生效。
        # 讀取（getAttribute）維持不變：唯讀不會污染，改成游離節點反而會讓頁面誤判未登入。
        ("    let disposed = false;",
         "    /* 見 PAGE_JS_POST 說明：legacy auth／theme 片段的寫入目標。 */\n"
         "    const pageRoot = document.createElement('div');\n"
         "    let disposed = false;"),
        ("document.documentElement.setAttribute", "pageRoot.setAttribute"),
        ("document.documentElement.classList", "pageRoot.classList"),
        ("document.body.classList", "pageRoot.classList"),
        ("if (document.body)", "if (pageRoot)"),
        ("if(document.body)", "if(pageRoot)"),
    ],

    # OWN_CONFIRM_V1：分享撤銷原本用原生 confirm()／alert()。原生對話框會凍住整個宿主，
    # 而且取消時 Promise 鏈不好收。改成頁面自有的對話框（掛在 ownLayer），並加上
    # 「進行中時忽略重複點擊」避免連點送出兩次撤銷請求。
    # OWN_CONFIRM_V1：停權／解除停權都是危險操作，原本各有一處原生 confirm()。
    # 原生對話框會凍住整個宿主；改用頁面自有確認框，取消＝零寫入請求。
    # 另外替「解除停權」補上防重複提交（同一帳號進行中時忽略再次點擊）。
    "suspensions": [
        ("    let disposed = false;", _DEVICES_CONFIRM_HELPER + "    let disposed = false;"),
        ("if (!window.confirm('確定要停權", "if (!(await askOwnConfirm('確定要停權"),
        ("該帳號所有登入中的裝置會立即被登出。')) return;",
         "該帳號所有登入中的裝置會立即被登出。'))) return;"),
        ("if (!window.confirm('確定要解除「' + username + '」的停權？')) return;",
         "if (!(await askOwnConfirm('確定要解除「' + username + '」的停權？'))) return;"),
        ("      setMsg('解除失敗：' + errorText(error), false);\n    });\n  }",
         "      setMsg('解除失敗：' + errorText(error), false);\n"
         "    }).then(function () { pendingClear.delete(accountId); });\n  }"),
        ("  function clearSuspension(accountId, username) {",
         "  /* 防重複提交：同一帳號的解除請求還在飛時，忽略後續點擊。 */\n"
         "  var pendingClear = new Set();\n"
         "  function clearSuspension(accountId, username) {\n"
         "    if (pendingClear.has(accountId)) return;\n"
         "    pendingClear.add(accountId);"),
        ("    q('susSubmit').addEventListener('click', applySuspension);",
         "    q('susSubmit').addEventListener('click', function () { applySuspension(); });"),
    ],

    "blacklist": [
        # OWN_CONFIRM_V1：這一頁有 9 處原生 confirm()（都是危險操作：開啟僅限台灣 IP、
        # 封鎖雲端機房、放行／撤銷指紋、清空申請、封鎖／解除單一或整批 IP）。
        # 原生對話框會凍住整個宿主。改成頁面自有的對話框：
        #   confirm(X) → await askOwnConfirm(X)
        #   enclosing addEventListener(..., function(){…}) → async function(){…}
        ("confirm(", "await askOwnConfirm("),
        ("'change',function(){", "'change',async function(){"),
        ("'click',function(){", "'click',async function(){"),
        ("    let disposed = false;", _DEVICES_CONFIRM_HELPER + "    let disposed = false;"),
    ],

    "logs": [
        ("setInterval(", "tc6SetInterval("),
        ("    let disposed = false;", "    /* TIMER_OWNERSHIP_V1：日誌與健康頁都有 setInterval 輪詢。掛進 shell 之後，\n       離開頁面必須停掉，否則會在背景持續打 API（跨頁污染＋無謂後端負載）。\n       這裡把 setInterval 包一層記在清單裡，clearLifecycle 時一次收乾淨。 */\n    const tc6Timers = [];\n    const tc6SetInterval = (fn, ms) => { const id = window.setInterval(fn, ms); tc6Timers.push(id); return id; };\n" + "    let disposed = false;"),
        ("    function clearLifecycle() { /* 由各頁補上（timer／observer） */ }",
         "    function clearLifecycle() {\n"
         "      tc6Timers.forEach((id) => window.clearInterval(id));\n"
         "      tc6Timers.length = 0;\n"
         "    }"),
    ],
    # OWN_CONFIRM_V1＋TIMER_OWNERSHIP_V1：課表有 3 處原生 confirm()（刪除模板、重新讀取、
    # 同步他人課表）與一個 60 秒的 setInterval。原生 confirm 會凍住整個宿主；計時器
    # 不登記就無法在離開頁面時清掉（跨頁污染＋無謂後端負載）。
    "timetable": [
        # OWN_MSG_V1：課表有一處 alert()（「目前沒有課表可以匯出」）。原生 alert 會凍住
        # 整個宿主，改成頁面自有的訊息框（沿用 askOwnConfirm 的外觀，只有關閉語意）。
        ("alert(", "await tc6Alert("),
        # DUP_ID_TOAST_V1：頁面自帶 #toast 與宿主的同名節點衝突（E18 抓到 hostToast=2）。
        ("q('toast')", "q('timetableToast')"),
        # 先做 confirm 置換，最後才插入 helper：helper 的註解裡有 `confirm()` 字樣，
        # 反過來做的話連註解都會被改寫（純註解無害，但容易誤導下一位讀的人）。
        ("confirm(", "await askOwnConfirm("),
        ("setInterval(", "tc6SetInterval("),
        # TIMER_OWNERSHIP_V1：課表每 60 秒更新議程，離開頁面必須停掉。
        ("    let disposed = false;",
         "    const tc6Timers = [];\n"
         "    const tc6SetInterval = (fn, ms) => { const id = window.setInterval(fn, ms); tc6Timers.push(id); return id; };\n"
         "    /* OWN_MSG_V1：訊息框（原生 alert 的替代），回傳值不使用。 */\n"
         "    const tc6Alert = (text) => askOwnConfirm(text);\n"
         "    let disposed = false;"),
        ("    let disposed = false;", _DEVICES_CONFIRM_HELPER + "    let disposed = false;"),
        ("    function clearLifecycle() { /* 由各頁補上（timer／observer） */ }",
         "    function clearLifecycle() {\n"
         "      tc6Timers.forEach((id) => window.clearInterval(id));\n"
         "      tc6Timers.length = 0;\n"
         "      closePendingConfirm();\n"
         "    }"),
    ],

    # RADAR_TIMER_OWNERSHIP_V1：兩頁都有 setInterval（狀態輪詢）。掛進 shell 後
    # 離開頁面必須停掉——後端監控／自動恢復／掃描任務都在 Rust 端，前端輪詢只是顯示，
    # 停掉不影響後端任務（絕對不能反過來：不能因為前端輪詢停了就讓後端停止）。
    "radar": [
        # 先吃掉 window. 前綴，否則會變成 `window.await askOwnConfirm(...)`。
        # 這一頁的確認框都寫成 window.confirm(（沒有裸 confirm()），所以只放這一條規則。
        ("window.confirm(", "await askOwnConfirm("),
        ("setInterval(", "tc6SetInterval("),
        ("    let disposed = false;",
         "    const tc6Timers = [];\n"
         "    const tc6SetInterval = (fn, ms) => { const id = window.setInterval(fn, ms); tc6Timers.push(id); return id; };\n"
         "    let disposed = false;"),
        ("    let disposed = false;", _DEVICES_CONFIRM_HELPER + "    let disposed = false;"),
        ("    function clearLifecycle() { /* 由各頁補上（timer／observer） */ }",
         "    function clearLifecycle() {\n"
         "      tc6Timers.forEach((id) => window.clearInterval(id));\n"
         "      tc6Timers.length = 0;\n"
         "      closePendingConfirm();\n"
         "    }"),
    ],
    "radar-input": [
        ("setInterval(", "tc6SetInterval("),
        ("    let disposed = false;",
         "    const tc6Timers = [];\n"
         "    const tc6SetInterval = (fn, ms) => { const id = window.setInterval(fn, ms); tc6Timers.push(id); return id; };\n"
         "    let disposed = false;"),
        ("    function clearLifecycle() { /* 由各頁補上（timer／observer） */ }",
         "    function clearLifecycle() {\n"
         "      tc6Timers.forEach((id) => window.clearInterval(id));\n"
         "      tc6Timers.length = 0;\n"
         "    }"),
    ],

    "health": [
        # HEALTH_NO_REDIRECT_V1：原本「沒登入就 location.replace(...)」的片段會把整個
        # 宿主導走。權限由 Rust 把關，掛載後不自行轉址（改成 no-op）。
        ("location.replace(", "tc6NoRedirect("),  # HEALTH_REDIRECT_V1 包裝器
        ("    let disposed = false;",
         "    /* HEALTH_REDIRECT_V1：standalone 保留原本的未登入轉址；在 shell 內不自行\n"
         "       整頁 replace（會把宿主連外框一起換掉），401／403／Session 過期交給共用認證流程。\n"
         "       維護分頁的導引由內容區的 #go 連結負責（目標與原本相同）。 */\n"
         "    const tc6InShell = () => !!(window.TronclassWorkspace && document.querySelector('[data-tc6-outlet]'));\n"
         "    const tc6NoRedirect = (url) => { if (!tc6InShell()) location.replace(url); };\n"
         "    let disposed = false;"),
        ("setInterval(", "tc6SetInterval("),
        ("    let disposed = false;", "    /* TIMER_OWNERSHIP_V1：日誌與健康頁都有 setInterval 輪詢。掛進 shell 之後，\n       離開頁面必須停掉，否則會在背景持續打 API（跨頁污染＋無謂後端負載）。\n       這裡把 setInterval 包一層記在清單裡，clearLifecycle 時一次收乾淨。 */\n    const tc6Timers = [];\n    const tc6SetInterval = (fn, ms) => { const id = window.setInterval(fn, ms); tc6Timers.push(id); return id; };\n" + "    let disposed = false;"),
        ("    function clearLifecycle() { /* 由各頁補上（timer／observer） */ }",
         "    function clearLifecycle() {\n"
         "      tc6Timers.forEach((id) => window.clearInterval(id));\n"
         "      tc6Timers.length = 0;\n"
         "    }"),
    ],

    "shares": [
        # SHELL_BOOT_V1：原本的入口是 DOMContentLoaded；shell 掛載時那件事早就發生了，
        # 於是 `load()` 從來沒跑、`#refresh` 也沒綁到 → 頁面一片空白。
        # 註：PAGE_JS_POST 在 to_factory 之後執行，`document.getElementById(` 已經被
        # 改寫成 `q(`，所以這裡要對「改寫後」的字串。
        ("  document.addEventListener('DOMContentLoaded', function () {\n"
         "    var rb = q('refresh'); if (rb) rb.addEventListener('click', load);\n"
         "    load();\n"
         "  });",
         "  /* SHELL_BOOT_V1：掛載時 DOMContentLoaded 已觸發，直接 boot。 */\n"
         "  (function bootShares() {\n"
         "    var rb = q('refresh'); if (rb) rb.addEventListener('click', load, { signal });\n"
         "    load();\n"
         "  })();"),
        ("        var rec = list[+b.getAttribute('data-revoke')];\n"
         "        if (!confirm('確定撤銷此分享連結？\\n' + rec.path)) return;\n"
         "        fetch('/admin/api/shares/revoke', {",
         "        var rec = list[+b.getAttribute('data-revoke')];\n"
         "        if (b.dataset.busy === '1') return;          /* 防重複提交 */\n"
         "        b.dataset.busy = '1';\n"
         "        askOwnConfirm('確定撤銷此分享連結？\\n' + rec.path).then(function (ok) {\n"
         "          if (!ok) { delete b.dataset.busy; return; }   /* 取消＝不送出請求 */\n"
         "          fetch('/admin/api/shares/revoke', {"),
        ("          .then(function (result) { if (!result.revoked) { alert('未找到可撤銷的連結，請重新整理確認。'); } load(); })\n"
         "          .catch(function () { alert('撤銷失敗'); });\n"
         "      });",
         "            .then(function (result) {\n"
         "              if (!result.revoked) pageMsg('未找到可撤銷的連結，請重新整理確認。');\n"
         "              load();\n"
         "            })\n"
         "            .catch(function () { pageMsg('撤銷失敗'); })\n"
         "            .then(function () { delete b.dataset.busy; });\n"
         "        });\n"
         "      });"),
        ("  function load() {",
         "  /* OWN_MSG_V1：alert() 的替代品——訊息掛在 ownLayer，卸載時一起消失。 */\n"
         "  function pageMsg(text) {\n"
         "    const box = document.createElement('div');\n"
         "    box.className = 'tc6-msg';\n"
         "    box.setAttribute('role', 'status');\n"
         "    box.textContent = String(text == null ? '' : text);\n"
         "    ownLayer.appendChild(box);\n"
         "    window.setTimeout(function () { if (box.isConnected) box.remove(); }, 4000);\n"
         "  }\n"
         "\n  function load() {"),
        ("    let disposed = false;", _DEVICES_CONFIRM_HELPER.replace("x", "x") + "    let disposed = false;"),
    ],
}



from js_async_fix import ensure_async  # noqa: E402  (同目錄工具模組)

_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}


def _close_unclosed_before_page_assets(html: str, page_id: str) -> str:
    """CONTENT_ROOT_CLOSE_V1：補上「一直到頁面資產 script 都還沒收合」的元素收尾。

    只處理未收合（unclosed）的元素，不會改寫任何既有節點內容——這一點很關鍵：
    舊版用「最後一個 </div> 換成 </main>」的猜法，在活動紀錄頁把 #toast 的收尾
    吃掉了。
    """
    from html.parser import HTMLParser

    anchor = f'/admin/static/workspace/pages/{page_id}.js'
    pos = html.find(anchor)
    if pos < 0:
        return html
    cut = html.rfind("<script", 0, pos)

    class Stack(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=False)
            self.stack: list[str] = []

        def handle_starttag(self, tag, attrs):
            if tag not in _VOID_TAGS:
                self.stack.append(tag)

        def handle_endtag(self, tag):
            if tag in _VOID_TAGS:
                return
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i] == tag:
                    del self.stack[i:]
                    return

    parser = Stack()
    parser.feed(html[:cut])
    parser.close()
    # 文件骨架（html／body）由瀏覽器保證，不需要補；其餘一律補齊。
    closers = [f"</{t}>" for t in reversed(parser.stack) if t not in ("html", "body")]
    if not closers:
        return html
    return html[:cut] + "\n".join(closers) + "\n" + html[cut:]


_OWN_DIALOG_HELPER = """
    /* OWN_DIALOGS_V1（files）：原生 confirm()／alert()／prompt() 會凍住整個宿主，
       而且無法跟著頁面樣式走。改用頁面自有的對話框（掛在 ownLayer，卸載時隨
       outlet 一起消失）。語意與原本一致：
         · askOwnConfirm → Promise<boolean>（確定 true、取消／ESC／點背景 false）
         · tc6Alert      → Promise<void>（只有「知道了」）
         · askOwnPrompt  → Promise<string|null>（取消回 null，等於原本 prompt 回 null）
       pendingDialogCloser 讓 dispose 時一次關掉，不會留下孤兒遮罩。 */
    let pendingDialogCloser = null;
    function tc6Dialog(kind, text, fallback) {
      return new Promise(resolve => {
        const wrap = document.createElement('div');
        wrap.className = 'tc6-confirm';
        wrap.setAttribute('role', 'dialog');
        wrap.setAttribute('aria-modal', 'true');
        const box = document.createElement('div');
        box.className = 'tc6-confirm-box';
        const p = document.createElement('p');
        p.className = 'tc6-confirm-text';
        p.textContent = String(text == null ? '' : text);
        const row = document.createElement('div');
        row.className = 'tc6-confirm-actions';
        let input = null;
        if (kind === 'prompt') {
          input = document.createElement('input');
          input.type = 'text';
          input.className = 'tc6-confirm-input';
          input.value = fallback == null ? '' : String(fallback);
        }
        const cancelBtn = document.createElement('button');
        cancelBtn.type = 'button';
        cancelBtn.className = 'tc6-confirm-cancel';
        cancelBtn.textContent = kind === 'alert' ? '關閉' : '取消';
        const okBtn = document.createElement('button');
        okBtn.type = 'button';
        okBtn.className = 'tc6-confirm-ok';
        okBtn.textContent = '確定';
        if (kind !== 'alert') row.append(cancelBtn);
        row.append(okBtn);
        if (input) box.append(p, input, row); else box.append(p, row);
        wrap.append(box);
        ownLayer.appendChild(wrap);
        function close(value) {
          if (!wrap.isConnected) return;
          wrap.remove();
          pendingDialogCloser = null;
          resolve(value);
        }
        cancelBtn.addEventListener('click', () => close(kind === 'prompt' ? null : false), { signal });
        okBtn.addEventListener('click', () => close(kind === 'prompt' ? input.value : true), { signal });
        wrap.addEventListener('click', event => { if (event.target === wrap) close(kind === 'prompt' ? null : (kind === 'alert' ? undefined : false)); }, { signal });
        wrap.addEventListener('keydown', event => {
          if (event.key === 'Escape') { close(kind === 'prompt' ? null : (kind === 'alert' ? undefined : false)); }
          else if (event.key === 'Enter' && kind === 'prompt') { close(input.value); }
        }, { signal });
        pendingDialogCloser = () => close(kind === 'prompt' ? null : (kind === 'alert' ? undefined : false));
        (input || okBtn).focus();
      });
    }
    const askOwnConfirm = text => tc6Dialog('confirm', text);
    const tc6Alert = text => tc6Dialog('alert', text);
    const askOwnPrompt = (text, fallback) => tc6Dialog('prompt', text, fallback);
"""


def _files_js(js: str) -> str:
    """files：原生對話框改成頁面自有；helper 在改寫之後才插入（避免被自己改寫）。"""
    import re as _re
    js = _re.sub(r"(?<![\w.])confirm\s*\(", "await askOwnConfirm(", js)
    js = _re.sub(r"(?<![\w.])alert\s*\(", "await tc6Alert(", js)
    js = _re.sub(r"(?<![\w.])prompt\s*\(", "await askOwnPrompt(", js)
    # helper 插在 factory 內（不是每頁都有 tc6SetInterval，files 就沒有）。
    for anchor in ("    let disposed = false;", "    const tc6Timers =",
                   "    const ownLayer"):
        if anchor in js:
            i = js.index(anchor)
            js = js[:i] + _OWN_DIALOG_HELPER + "\n" + js[i:]
            break
    else:
        raise RuntimeError("files: 找不到插入 OWN_DIALOGS_V1 helper 的錨點")
    return js


PAGE_JS_FN = {"files": _files_js}


def _files_css(css: str) -> str:
    """AUTH_GATE_CSS_V1（files）：拆掉「等認證腳本才顯示」的隱形規則。

    原頁為了避免登入卡閃一下，整份文件先 `visibility:hidden`，等 inline 認證腳本
    加上 `html.tron-auth-ok`／`body.logged-in` 才顯示。掛進 shell 之後那段腳本不會跑
    （權限已由 Rust 端把關），範圍化後的規則就變成「頁面永遠隱形」——
    節點都在、文字也抓得到，但使用者什麼都看不到、按鈕也點不到。
    這裡只移除「頁面根層級的隱形／顯示切換規則」，沒有放寬任何權限判斷。
    """
    import re as _re
    scope = '[data-tc6-page="files"]'
    parts = []
    for head, body in _split_top_level_blocks(css):
        if body is None:
            parts.append(head)
            continue
        sel = head.strip()
        drop = False
        if _re.search(r"visibility\s*:\s*hidden", body) and scope in sel:
            # 頁面根層級的隱形規則（selector 就是 scope 本身或其 html/body 變體）
            if _re.search(r"^" + _re.escape(scope) + r"\s*(,|$)|" + _re.escape(scope)
                          + r"\s+(html|body)\b", sel):
                drop = True
        if _re.search(r"(tron-auth|dash-auth|logged-in|auth-ok)", sel) and "visibility" in body:
            drop = True
        if not drop:
            parts.append(head + "{" + body + "}")
    return "\n".join(parts)


PAGE_CSS_FN["files"] = _files_css


def migrate(page_id: str, check_only: bool = False) -> int:
    cfg = PAGES_CFG[page_id]
    src = STATIC / cfg["html"]
    html = src.read_text()
    origin = html

    styles = re.findall(r"<style(?:\s[^>]*)?>(.*?)</style>", html, re.S)
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    if len(scripts) > 1:
        if not cfg.get("js_concat"):
            print(f"  ! {page_id}: 有 {len(scripts)} 個 inline script，請人工確認"
                  f"（確認彼此獨立後在 PAGES_CFG 設 js_concat=True 併入同一 factory）")
            return 2
        # JS_CONCAT_V1：多段 IIFE 依原順序併進同一個 factory body。
        # 每段都是自帶 'use strict' 的 IIFE，共用外層 scope 不會互相汙染。
        scripts = ["\n".join(
            "\n/* ── INLINE SCRIPT %d/%d ── */\n%s" % (i + 1, len(scripts), t)
            for i, t in enumerate(scripts))]

    css = "\n".join(s.strip() for s in styles if s.strip())
    # LINKED_CSS_V1：頁面以 <link rel="stylesheet"> 載入的樣式表也要併進來，
    # 否則 shell 掛載後那一頁會完全沒有版面（只匯入內容節點，不匯入 head 的 link）。
    for _extra in cfg.get("css_links", []):
        css += ("\n/* ── LINKED STYLESHEET %s（原頁以 <link rel=stylesheet> 載入）── */\n"
                % _extra) + (STATIC / _extra).read_text(encoding="utf-8")
    if cfg.get("js_file"):
        # 行為放在外部檔案（例如學分狀態的 static/js/credits.js），直接當來源。
        scripts = [(STATIC / cfg["js_file"]).read_text(encoding="utf-8")]
    js = scripts[0] if scripts else ""

    # 移除 inline style/script（保留 external）
    html = re.sub(r"<style(?:\s[^>]*)?>.*?</style>\s*", "", html, flags=re.S)
    html = re.sub(r"<script(?![^>]*\bsrc=)[^>]*>.*?</script>\s*", "", html, flags=re.S)

    if page_id in PAGE_HTML_PRE_FN:
        html = PAGE_HTML_PRE_FN[page_id](html)

    # head：換成白名單資源
    html = html.replace(
        "</head>",
        f'<link rel="stylesheet" href="/admin/static/workspace/pages/{page_id}.css">\n</head>',
        1,
    )
    html = html.replace(
        '<script src="/admin/static/js/mobile-nav.js"></script>',
        f'<script defer src="/admin/static/workspace/pages/{page_id}.js"></script>\n'
        '<script src="/admin/static/js/mobile-nav.js"></script>',
        1,
    )
    # PAGE_ASSET_TAG_V1：不是每一頁都有 mobile-nav.js 這行（files 就沒有），
    # 那樣上面的替換等於沒做事 → 直開時根本沒有載入 pages/<id>.js，
    # standalone 永遠停在初始畫面（曾發生在 files：摘要一直是「載入中…」）。
    _asset = f'<script defer src="/admin/static/workspace/pages/{page_id}.js"></script>'
    if _asset not in html:
        assert html.count("</body>") == 1, (page_id, html.count("</body>"))
        html = html.replace("</body>", _asset + "\n</body>", 1)

    # scope 根標記（standalone 用；掛載時由 navigation.js 標在 outlet）
    host = cfg["scope_host"]
    if host.startswith("<body"):
        html = re.sub(r"<body\b", f'<body data-tc6-page="{page_id}"', html, count=1)
    else:
        assert html.count(host) == 1, (page_id, host, html.count(host))
        html = html.replace(host, host[:-1] + f' data-tc6-page="{page_id}">', 1)
    # 註：頁面自己 header 內的返回連結**保留**（獨立開啟時是唯一的路），
    # 但 header 不會被匯入 shell，所以 shell 內不會出現多餘的返回鈕／麵包屑
    # （回歸測試會斷言這件事）。

    # 內容區：標記「唯一會被匯入 shell 的區塊」
    root = cfg["content_root"]
    if root:
        assert html.count(root) == 1, (page_id, root, html.count(root))
        html = html.replace(root, root[:-1] + " data-workspace-content>", 1)
    elif cfg.get("content_root_new"):
        a, b = cfg["content_root_new"]
        i = html.find(a)
        if i < 0:
            print(f"  ! {page_id}: 找不到內容區起點 {a!r}")
            return 2
        if b is None:
            # content_root_end：收尾插在標記「之前」（標記本身可能是 HTML 註解，
            # 插在它後面就會把註解切斷）。
            marker = cfg.get("content_root_end")
            if marker == "__SHELL_TAIL__":
                html = _wrap_shell_tail(html, a)
            else:
                j = html.find(marker, i) if marker else -1
            if marker == "__SHELL_TAIL__":
                pass
            elif j < 0:
                print(f"  ! {page_id}: 找不到內容區終點標記 {marker!r}")
                return 2
            else:
                html = html[:i] + '<div data-workspace-content>\n' + html[i:j] + "\n</div>\n" + html[j:]
        else:
            j = html.find(b, i)
            if j < 0:
                print(f"  ! {page_id}: 找不到內容區終點 {b!r}")
                return 2
            j += len(b)          # 終點標記含在內容區內
            html = html[:i] + '<div data-workspace-content>\n' + html[i:j] + "\n</div>\n" + html[j:]


    if page_id in PAGE_HTML_POST_FN:
        html = PAGE_HTML_POST_FN[page_id](html)
    for old, new in PAGE_HTML_POST.get(page_id, []):
        if html.count(old) != 1:
            print(f"  ! {page_id}: HTML 後處理對不上 {old[:60]!r}")
            return 2
        html = html.replace(old, new)

    # SHELL_INNER_MAIN_V1：內容區內的 <main> 一律降級成 <div>。
    # 宿主 dashboard 有 `body.logged-in:has(#deskTitle) main{…!important}` 這種
    # 全域規則，會把頁面自己的 <main> 當成宿主內容區（左側 sidebar 留白、max-width），
    # 掛載後版面整塊偏移；而且 main 巢狀 main 本來就不合法。
    head, sep, tail = html.partition(CONTENT_MARK)
    if sep and RE_MAIN.search(tail):
        main_class = cfg.get("main_class")
        def _downgrade(m):
            tag = m.group(0)
            if tag.startswith("</"):
                return tag.replace("</main", "</div", 1)
            if not main_class:
                return tag.replace("<main", "<div", 1)
            if 'class="' in tag:
                return re.sub(r'class="([^"]*)"', lambda c: f'class="{main_class} {c.group(1)}"',
                              tag.replace("<main", "<div", 1), count=1)
            return tag.replace("<main", f'<div class="{main_class}"', 1)
        tail = RE_MAIN.sub(_downgrade, tail)
        html = head + sep + tail
        main_downgraded = True
    else:
        main_downgraded = False

    print(f"[{page_id}] html {len(origin)} → {len(html)} bytes；"
          f"css {len(css)} bytes（{len(styles)} 個 style）；js {len(js)} bytes")
    if check_only:
        return 0

    PAGES.mkdir(parents=True, exist_ok=True)
    if cfg.get("main_class"):
        css = rewrite_main_type(css, cfg["main_class"])
    out_css = scope_css(css, page_id, cfg["root_sel"])
    out_css = normalise_doc_prefixes(out_css, page_id)
    if page_id in PAGE_CSS_FN:
        out_css = PAGE_CSS_FN[page_id](out_css)
    out_css += PAGE_CSS_APPEND.get(page_id, "")
    for old, new in PAGE_CSS_POST.get(page_id, []):
        if out_css.count(old) != 1:
            print(f"  ! {page_id}: CSS 後處理對不上 {old[:50]!r}")
            return 2
        out_css = out_css.replace(old, new)
    (PAGES / f"{page_id}.css").write_text(
        f"/* {cfg['title']} — 由 tools/migrate_shell_page.py 從 {cfg['html']} 抽出並範圍化。\n"
        f"   所有規則都掛在 [data-tc6-page=\"{page_id}\"] 之下：掛載時由 shell 標在 outlet，\n"
        f"   獨立開啟時標在頁面容器，兩種模式共用同一份 CSS（P1-03）。 */\n"
        + out_css + "\n"
    )
    if js:
        out_js = to_factory(js, page_id, cfg["title"], has_lifecycle=True)
        if page_id in PAGE_JS_FN:
            out_js = PAGE_JS_FN[page_id](out_js)
        for old, new in PAGE_JS_POST.get(page_id, []):
            # 機械式改寫（例如把所有 document.documentElement 換成 root）會出現多次，
            # 這裡只要求「至少命中一次」，避免把出現次數當成正確性指標。
            assert out_js.count(old) >= 1, f"{page_id}: 後處理對不上 {old[:40]!r}"
            # ANCHOR_REPLACE_ONCE_V1：如果「插入的文字本身含有比對字串」（例如把
            # `let disposed = false;` 當插入錨點，而插入內容尾巴也帶著它），
            # 全域取代會把剛插入的那一個再改一次，造成插入內容被自己截斷
            #（課表的 tc6SetInterval 就因此被砍掉收尾，radar 直接語法錯誤）。
            # 這種情況只換第一個。
            out_js = out_js.replace(old, new, 1 if old in new else -1)
        # 註：必須在 confirm()→await 之後才跑，否則找不到要補 async 的函式。
        if page_id in PAGE_ASYNC_FIX:
            out_js = ensure_async(out_js)
        # JS_PRELUDE_V1：頁面行為依賴「外部」腳本提供的全域（files 的
        # window.TronMaterialPreview 與共用 fetch 包裝）。原頁用 <script src> 載入，
        # 掛進 shell 後那些標籤不會被执行 → factory 内出現 undefined。
        # 這裡把内容原樣放在檔案最前面（**不套用** document→root 改寫：
        # 這些是全域名義的共用模組，改寫會讓它跟直開模式行為不同），
        # 兩支腳本本身都有 window 旗標守衛，重複執行安全。
        prelude = cfg.get("js_prelude", [])
        if prelude:
            out_js = "".join(
                f"/* ── PRELUDE {extra}（原頁以 <script src> 載入）── */\n"
                + (STATIC / extra).read_text(encoding="utf-8").strip() + "\n\n"
                for extra in prelude) + out_js
        (PAGES / f"{page_id}.js").write_text(out_js)
    # CONTENT_ROOT_CLOSE_V1：內容根是 <main> 的頁面，原檔常常沒有寫 `</main>`
    # （瀏覽器會自己補在文件最後，抽取時就變成「main 沒收合」）。
    # 舊做法是「把內容區最後一個 </div> 換成 </main>」——活動紀錄頁的那個 </div>
    # 其實是頁面自己的 #toast 節點，於是 toast 被切壞、main 也只收到一半。
    # 現在改成用標準剖析器算「到頁面資產 <script> 之前還開著哪些元素」，
    # 依序補上收尾標籤（只補、不改既有節點）。
    html = _close_unclosed_before_page_assets(html, page_id)
    src.write_text(html)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", required=True, choices=sorted(PAGES_CFG))
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    return migrate(args.page, args.check)


if __name__ == "__main__":
    sys.exit(main())
