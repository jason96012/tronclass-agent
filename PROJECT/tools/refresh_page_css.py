#!/usr/bin/env python3
"""refresh_page_css.py — 只重建 pages/<id>.css（不動 HTML／JS）。

用途：`migrate_shell_page.py` 的 CSS 範圍化曾經有兩個 bug（已修）：
  1. 註解黏進選擇器 → `[data-tc6-page=x] /* 說明 */ :root{…}`，主題變數整段失效。
  2. `:root:not(...)` 這種「以文件根開頭的複合選擇器」被當成後代選擇器
     → `[scope] :root…` 永遠不命中，淺色主題／重置樣式消失。

修好 scoper 之後，**沒有保留原始 HTML fixture 的頁面**無法用
`migrate_shell_page.py` 重跑（原檔的 inline `<style>` 在遷移時已被移除），
但原始 HTML 還在 git HEAD 裡，所以這裡從 HEAD 取出 inline CSS，
套用與 migrate 完全相同的 CSS 管線，只覆寫 pages/<id>.css。

用法：
    python3 tools/refresh_page_css.py                # 全部缺 fixture 的頁面
    python3 tools/refresh_page_css.py --page settings credits
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import migrate_shell_page as m  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def head_html(rel: str) -> bytes | None:
    out = subprocess.run(["git", "show", f"HEAD:src/adapters/admin_web/static/{rel}"],
                         capture_output=True, cwd=ROOT)
    return out.stdout or None


def rebuild_css(pid: str) -> int:
    cfg = m.PAGES_CFG[pid]
    raw = head_html(cfg["html"])
    if not raw:
        print(f"  ! {pid}: git HEAD 找不到 {cfg['html']}")
        return 2
    text = raw.decode("utf-8")
    styles = m.re.findall(r"<style(?:\s[^>]*)?>(.*?)</style>", text, m.re.S)
    css = "\n".join(s.strip() for s in styles if s.strip())
    for extra in cfg.get("css_links", []):
        css += ("\n/* ── LINKED STYLESHEET %s（原頁以 <link rel=stylesheet> 載入）── */\n"
                % extra) + (m.STATIC / extra).read_text(encoding="utf-8")
    if not css.strip():
        print(f"  ! {pid}: 原始 HTML 沒有 inline CSS")
        return 2
    if cfg.get("main_class"):
        css = m.rewrite_main_type(css, cfg["main_class"])
    out_css = m.scope_css(css, pid, cfg.get("root_sel"))
    out_css = m.normalise_doc_prefixes(out_css, pid)
    if pid in m.PAGE_CSS_FN:
        out_css = m.PAGE_CSS_FN[pid](out_css)
    out_css += m.PAGE_CSS_APPEND.get(pid, "")
    for old, new in m.PAGE_CSS_POST.get(pid, []):
        if out_css.count(old) != 1:
            print(f"  ! {pid}: CSS 後處理對不上 {old[:50]!r}")
            return 2
        out_css = out_css.replace(old, new)
    target = m.PAGES / f"{pid}.css"
    before = len(target.read_bytes()) if target.exists() else 0
    target.write_text(
        f"/* {cfg['title']} — 由 tools/migrate_shell_page.py 從 {cfg['html']} 抽出並範圍化。\n"
        f"   所有規則都掛在 [data-tc6-page=\"{pid}\"] 之下：掛載時由 shell 標在 outlet，\n"
        f"   獨立開啟時標在頁面容器，兩種模式共用同一份 CSS（P1-03）。 */\n"
        + out_css + "\n"
    )
    print(f"  {pid:16s} css {before} → {target.stat().st_size} bytes")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", nargs="*", default=None)
    args = ap.parse_args()
    # 預設：所有沒有原始 HTML fixture 的頁面
    fixtures = {p.stem.replace("-", "_") for p in (m.STATIC.parent.parent.parent.parent
                / "tools/fixtures/orig_html").glob("*.html")} if False else set()
    fx_dir = ROOT / "tools/fixtures/orig_html"
    have_fixture = {p.stem for p in fx_dir.glob("*.html")}
    targets = args.page or [
        pid for pid, cfg in m.PAGES_CFG.items()
        if pathlib.Path(cfg["html"]).stem not in have_fixture
        and pathlib.Path(cfg["html"]).stem.replace("_", "-") not in have_fixture
    ]
    rc = 0
    for pid in targets:
        rc |= rebuild_css(pid)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
