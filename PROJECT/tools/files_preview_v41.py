#!/usr/bin/env python3
"""files_preview_v41.py — 產生 Phase 4.1 教材雲端硬碟的「可操作 HTML 預覽」。

做法：用 Playwright 打開真正的 shell 頁面（/admin/files），把
  1. 所有同源樣式表（含 workspace.css、files.css、theme.css…）內嵌成 <style>；
  2. outlet 內已渲染好的頁面 HTML；
  3. 外殼標頭（header）的 DOM；
抓成一個**單一、離線可用**的 HTML，再補上一小段預覽專用互動：
  · 搜尋即時過濾資料夾／檔案
  · 排序（最新修改／名稱／大小）
  · 格狀 ↔ 清單切換
  · ⋯ 操作選單（示範用，只顯示提示，不會真的改資料）
  · 淺色／深色切換
輸出：deliverables/phase4.1/preview/files-preview.html

用法：python3 tools/files_preview_v41.py
"""
from __future__ import annotations

import os
import pathlib
import re

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(os.environ.get("P41_PREVIEW_OUT", str(ROOT.parent / "deliverables/phase4.1/preview/files-preview.html")))
BASE = "http://127.0.0.1:8790"

INTERACTIONS = r"""
<script>
(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const $$ = s => [...document.querySelectorAll(s)];
  const outlet = $('[data-tc6-outlet]');
  const grid = $('#fileGrid'), table = $('#listTable'), tbody = $('#listBody');
  const toast = document.createElement('div');
  toast.className = 'p41-toast';
  document.body.appendChild(toast);
  let toastTimer = 0;
  function say(text) {
    toast.textContent = text;
    toast.classList.add('visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('visible'), 1800);
  }
  function cards(root, sel) { return [...root.querySelectorAll(sel)]; }

  /* ── 搜尋 ── */
  const search = $('#search');
  if (search) {
    search.addEventListener('input', () => {
      const q = search.value.trim().toLowerCase();
      cards(grid, ':scope > *').forEach(n => {
        const hit = !q || n.textContent.toLowerCase().includes(q);
        n.style.display = hit ? '' : 'none';
      });
      if (tbody) {
        [...tbody.querySelectorAll('tr')].forEach(tr => {
          tr.style.display = (!q || tr.textContent.toLowerCase().includes(q)) ? '' : 'none';
        });
      }
    });
  }

  /* ── 排序 ── */
  const sizeOf = n => {
    const m = (n.textContent.match(/([\d.]+)\s*(KB|MB|GB|B)/i) || []);
    const v = parseFloat(m[1] || '0');
    return v * ({B: 1, KB: 1e3, MB: 1e6, GB: 1e9}[(m[2] || 'B').toUpperCase()] || 1);
  };
  const nameOf = n => (n.querySelector('.file-name')?.textContent || n.textContent).trim();
  const sortBy = $('#sortBy');
  if (sortBy) {
    sortBy.addEventListener('change', () => {
      const mode = sortBy.value;
      const list = cards(grid, '.file-card');
      const keyed = list.map((n, i) => ({n, i, name: nameOf(n), size: sizeOf(n)}));
      keyed.sort((a, b) => {
        if (mode === 'name_asc') return a.name.localeCompare(b.name, 'zh-Hant');
        if (mode === 'name_desc') return b.name.localeCompare(a.name, 'zh-Hant');
        if (mode === 'size_desc') return b.size - a.size;
        if (mode === 'size_asc') return a.size - b.size;
        if (mode === 'modified_asc') return b.i - a.i;
        return a.i - b.i;
      });
      keyed.forEach(({n}) => grid.appendChild(n));
      say('已依「' + sortBy.options[sortBy.selectedIndex].text + '」重新排序');
    });
  }

  /* ── 格狀／清單 ── */
  function setView(mode) {
    const isGrid = mode === 'grid';
    grid.style.display = isGrid ? 'grid' : 'none';
    table.classList.toggle('visible', !isGrid);
    grid.classList.toggle('active', isGrid);
    $('#gridView')?.classList.toggle('active', isGrid);
    $('#listView')?.classList.toggle('active', !isGrid);
  }
  $('#gridView')?.addEventListener('click', () => setView('grid'));
  $('#listView')?.addEventListener('click', () => setView('list'));

  /* ── ⋯ 操作選單 ── */
  let menu = null;
  function closeMenu() { if (menu) { menu.remove(); menu = null; } }
  document.addEventListener('click', event => {
    const trigger = event.target.closest('.drive-menu');
    if (!trigger) { if (!event.target.closest('.p41-menu')) closeMenu(); return; }
    event.preventDefault();
    const same = menu && menu.dataset.owner === trigger.dataset.ownerKey;
    closeMenu();
    if (same) return;
    const key = (trigger.dataset.ownerKey = String(Date.now()));
    menu = document.createElement('div');
    menu.className = 'p41-menu';
    menu.dataset.owner = key;
    menu.innerHTML = ['下載', '分享連結', '重新命名', '刪除']
      .map((label, i) => `<button type="button" data-i="${i}"${i === 3 ? ' class="danger"' : ''}>${label}</button>`)
      .join('');
    const r = trigger.getBoundingClientRect();
    menu.style.top = (r.bottom + window.scrollY + 6) + 'px';
    menu.style.left = Math.max(8, r.right + window.scrollX - 148) + 'px';
    document.body.appendChild(menu);
    menu.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) return;
      say('預覽示範：' + b.textContent + '（實際頁面會執行對應操作）');
      closeMenu();
    });
  });

  /* ── 資料夾／檔案開啟（示範） ── */
  $$('#folderGrid .folder-card').forEach(card => {
    card.addEventListener('click', e => {
      if (e.target.closest('.drive-menu')) return;
      say('預覽示範：進入資料夾 ' + (card.querySelector('.folder-name')?.textContent || ''));
    });
  });
  $$('#fileGrid .file-head').forEach(head => {
    head.addEventListener('click', () => {
      say('預覽示範：開啟預覽 ' + (head.querySelector('.file-name')?.textContent || ''));
    });
  });

  /* ── 深／淺色 ── */
  const themeBtn = $('#p41Theme');
  themeBtn?.addEventListener('click', () => {
    const html = document.documentElement;
    const next = html.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', next);
    themeBtn.textContent = next === 'dark' ? '淺色' : '深色';
  });
})();
</script>
"""

PREVIEW_CSS = """
/* ── 預覽專用：把 shell 的固定定位改成一般文件流，方便單檔閱讀 ── */
html, body { height: auto !important; }
body { margin: 0; background: #f0f0f3; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", system-ui, sans-serif; }
[data-theme="dark"] body { background: #14161d; }
.p41-bar { position: sticky; top: 0; z-index: 60; display: flex; align-items: center; gap: 12px;
  padding: 10px 20px; border-bottom: 1px solid var(--f-line, #e7e7ec); background: rgba(253,253,254,.92);
  backdrop-filter: blur(8px); font-size: 13px; color: var(--f-muted, #606473); }
[data-theme="dark"] .p41-bar { background: rgba(20,22,29,.92); }
.p41-bar b { color: var(--f-ink, #22232b); font-size: 13.5px; }
.p41-bar .p41-spacer { flex: 1; }
.p41-bar button { height: 30px; padding: 0 12px; border: 1px solid var(--f-line, #e7e7ec);
  border-radius: 8px; background: var(--f-card, #fff); color: var(--f-ink, #22232b); font: 600 12.5px/1 inherit; cursor: pointer; }
[data-tc6-outlet] { display: block; position: static !important; height: auto !important; }
[data-tc6-outlet]::before { content: none !important; }
[data-tc6-outlet] .main { position: static !important; }
[data-tc6-outlet] .sidebar { position: static !important; max-height: none !important; }
[data-tc6-outlet] .mobilebar, [data-tc6-outlet] #mobileBottomSpacer, [data-tc6-outlet] .tc6-page-layer { display: none !important; }
.p41-menu { position: absolute; z-index: 90; width: 148px; padding: 5px; border: 1px solid var(--f-line, #e7e7ec);
  border-radius: 12px; background: var(--f-card, #fff); box-shadow: 0 16px 36px rgba(20,24,35,.18); }
.p41-menu button { display: block; width: 100%; height: 34px; padding: 0 10px; border: 0; border-radius: 8px;
  background: transparent; color: var(--f-ink, #22232b); font: 500 13px/1 inherit; text-align: left; cursor: pointer; }
.p41-menu button:hover { background: var(--f-soft, #f4f4f7); }
.p41-menu button.danger { color: var(--f-danger, #c0322a); }
.p41-toast { position: fixed; left: 50%; bottom: 24px; transform: translate(-50%, 12px); opacity: 0;
  padding: 10px 16px; border: 1px solid var(--f-line, #e7e7ec); border-radius: 12px;
  background: var(--f-card, #fff); color: var(--f-ink, #22232b); font: 600 13px/1.4 inherit;
  box-shadow: 0 14px 34px rgba(20,24,35,.2); transition: opacity .18s ease, transform .18s ease; pointer-events: none; }
.p41-toast.visible { opacity: 1; transform: translate(-50%, 0); }
"""


def collect_css(page) -> str:
    """把頁面所有樣式表（含 inline <style>）串成一份 CSS。"""
    hrefs = page.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.href)")
    parts: list[str] = []
    for href in hrefs:
        try:
            resp = page.request.get(href)
            if resp.ok:
                body = resp.text()
                body = re.sub(r"@import[^;]+;", "", body)
                parts.append(f"/* ── {href.split('/')[-1]} ── */\n{body}")
        except Exception:
            pass
    inline = page.evaluate(
        "() => [...document.querySelectorAll('style')].map(s => s.textContent).join('\\n')")
    if inline:
        parts.append("/* ── inline <style> ── */\n" + inline)
    return "\n".join(parts)


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.add_init_script(
            "try{localStorage.setItem('tronclass_onboarding_v1_done:demo-account','1')}catch(e){}")
        page.goto(BASE + "/admin", wait_until="load")
        page.wait_for_timeout(600)
        page.evaluate("() => window.TronclassWorkspace.navigate('/admin/files')")
        page.wait_for_timeout(2800)
        page.evaluate("() => { const m = document.querySelector('[data-tc6-outlet] .mobilebar'); if (m) m.style.display = 'none'; }")
        css = collect_css(page)
        outlet = page.evaluate("() => document.querySelector('[data-tc6-outlet]').outerHTML")
        theme = page.evaluate("() => document.documentElement.getAttribute('data-theme') || 'light'")
        ctx.close()
        browser.close()

    html = f"""<!doctype html>
<html lang="zh-Hant" data-theme="{theme}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>教材雲端硬碟｜Phase 4.1 互動預覽</title>
<style>
{css}
</style>
<style>{PREVIEW_CSS}</style>
</head>
<body class="logged-in auth-ok dash-auth-ok">
<div class="p41-bar">
  <b>教材雲端硬碟</b>
  <span>Phase 4.1 互動預覽（單檔、離線可用）</span>
  <span class="p41-spacer"></span>
  <button type="button" id="p41Theme">{'淺色' if theme == 'dark' else '深色'}</button>
</div>
{outlet}
{INTERACTIONS}
</body>
</html>
"""
    OUT.write_text(html, encoding="utf-8")
    print(f"寫出 {OUT}（{len(html) / 1024:.0f} KB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
