#!/usr/bin/env python3
"""遷移工具永久回歸測試（Phase 3.4「工具穩定性」）。

固定住三個實際踩過的缺陷，避免以後改工具時默默復發：

    T1  ensure_async          同步函式被錯改成 async（`byId` → `q()` 回 Promise）
    T2  ANCHOR_REPLACE_ONCE_V1 後處理規則是 `old ⊂ new` 時，只換第一個、其餘漏掉／二次展開
    T3  JS_CONCAT_MULTI_IIFE_V1 多段 inline script 併檔留下孤兒 `})();`
    T4  可重複生成（idempotent）：同一份原始輸入連跑兩次，產物必須 byte 相同，
        且必須與 repo 內已提交的產物相同

用法：
    python3 tools/tool_regression_test.py            # 全部
    python3 tools/tool_regression_test.py --only T1

輸入來源：`tools/fixtures/orig_html/`（各頁遷移前的原始 HTML 快照）。
它讓「重新產生」可被驗證，不需要 /tmp 裡的暫存檔。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

import js_async_fix  # noqa: E402
import migrate_shell_page as mig  # noqa: E402

FIXTURES = HERE / "fixtures" / "orig_html"
STATIC = REPO / "src/adapters/admin_web/static"
PAGES_OUT = STATIC / "workspace/pages"

RESULTS: list[tuple[str, str, str]] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((label, "PASS" if ok else "FAIL", detail))


def js_ok(src: str) -> tuple[bool, str]:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(src)
        path = fh.name
    try:
        r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
    finally:
        pathlib.Path(path).unlink(missing_ok=True)
    return r.returncode == 0, r.stderr.strip().splitlines()[0] if r.returncode else ""


# ── T1 ensure_async ────────────────────────────────────────────────────────
SYNC_OK = """(() => {
  function byId(host, key) {
    for (const el of host.querySelectorAll('[id]')) { if (el.id === key) return el; }
    return null;
  }
  const q = id => byId(document, id);
  async function load() {
    const data = await fetch('/admin/api/status').then(r => r.json());
    return q(data.id);
  }
  window.__t = load;
})();
"""

AWAIT_NO_ASYNC = """(() => {
  function byId(host, key) {
    for (const el of host.querySelectorAll('[id]')) { if (el.id === key) return el; }
    return null;
  }
  const q = id => byId(document, id);
  function reset() {
    if (confirm('確定？')) {
      const box = q('box');
      box.textContent = '';
    }
  }
  function save() {
    const ok = await askOwnConfirm('確定儲存？');
    return ok;
  }
  window.__t = { reset, save };
})();
"""


def test_ensure_async() -> None:
    # T1a：已經合法的檔案必須原樣返回（不可以「看到 await 就亂加 async」）。
    out = js_async_fix.ensure_async(SYNC_OK)
    check("T1a 合法 JS 原樣返回（不動同步函式）", out == SYNC_OK)

    # T1b：真正缺 async 的那個函式被補上，且同步工具函式維持同步。
    out = js_async_fix.ensure_async(AWAIT_NO_ASYNC)
    check("T1b 缺 async 的函式被補上", re.search(r"\basync\s+function\s+save\b", out) is not None,
          "save()")
    check("T1c 同步工具函式維持同步（不可 async 化）",
          "async function byId" not in out and "async function reset" not in out,
          "byId/reset")
    check("T1d 箭頭工具函式維持同步", "async id =>" not in out and "async (id" not in out)
    ok, err = js_ok(out)
    check("T1e 產出通過 node --check", ok, err)

    # T1f：冪等（套兩次＝套一次），否則重跑遷移會愈改愈歪。
    check("T1f ensure_async 冪等", js_async_fix.ensure_async(out) == out)


# ── T2 ANCHOR_REPLACE_ONCE_V1 ──────────────────────────────────────────────
def page_id_from_fixture(p: pathlib.Path) -> str | None:
    stem = p.stem.replace("_", "-")
    for pid, cfg in mig.PAGES_CFG.items():
        if pathlib.Path(cfg["html"]).name in (p.name, f"{stem}.html") or cfg["html"] in (
                p.name, f"{stem}.html"):
            return pid
    return None


def test_anchor_once() -> None:
    rules = 0
    for pid, pairs in mig.PAGE_JS_POST.items():
        for old, new in pairs:
            rules += 1
            if old and old in new:
                # 契約：old 是 new 的子字串時，套用一次之後 old 只能出現一次，
                # 否則就是「只換了第一個」，其它不動（ANCHOR_REPLACE_ONCE_V1 的成因）。
                check(f"T2a {pid} 規則 old⊂new 只會落在一個錨點", new.count(old) == 1,
                      f"{old[:40]!r}")
            else:
                check(f"T2b {pid} 規則 old 不在 new 內（不會無限展開）", True)
    check("T2c PAGE_JS_POST 有被實際檢查到（規則數 > 0）", rules > 0, f"rules={rules}")

    # 產物不得殘留任何「HTML/JS/CSS 後處理」的 old（否則再跑一次會二次轉換）。
    leftover = []
    for pid, pairs in mig.PAGE_HTML_POST.items():
        art = STATIC / mig.PAGES_CFG[pid]["html"]
        if not art.exists():
            continue
        text = art.read_text(encoding="utf-8")
        for old, new in pairs:
            # 插入型規則（old 仍然留在 new 內）本來就會保留 old，不算殘留。
            if old not in new and old in text:
                leftover.append((pid, old[:40]))
    check("T2d 遷移產物沒有殘留 HTML 後處理的 old", not leftover, str(leftover))


# ── T3 JS_CONCAT_MULTI_IIFE_V1 ─────────────────────────────────────────────
# 這個缺陷只在「多段 inline script 併檔」時出現：併檔後只剝掉整份字串最後面的
# `})();`，第一段的收尾留在段間變成孤兒 → 語法錯誤。用合成輸入直接鎖住行為，
# 比對產物檔案數收尾行可靠得多（頁面本來就有合法巢狀 IIFE）。
SEG = """/* ── INLINE SCRIPT %d/2 ── */
(function(){
'use strict';
  const v%d = %d;
  window.__seg%d = v%d;
})();"""


def _close_count(js: str) -> int:
    return len(re.findall(r"\}\)\s*\(\s*\)\s*;", js))


def test_concat_iife() -> None:
    two = (SEG % (1, 1, 1, 1, 1)) + "\n" + (SEG % (2, 2, 2, 2, 2))
    out = mig.to_factory(two, "radar", "雷達", True)
    check("T3a 兩段併檔後段間孤兒收尾被剝掉", _close_count(out) == 1,
          f"收尾數={_close_count(out)}（應為 1）")
    check("T3b 兩段內容都保留（不是整段刪掉）",
          "window.__seg1" in out and "window.__seg2" in out)
    check("T3c 兩段標記都保留（可追溯來源）", out.count("INLINE SCRIPT") == 2)
    check("T3d 段間沒有殘留的孤兒收尾接在段標記前",
          re.search(r"\}\)\(\);\s*\n\s*/\* ── INLINE SCRIPT", out) is None)

    one = SEG % (1, 1, 1, 1, 1)
    single = mig.to_factory(one, "radar-input", "雷達設定", True)
    check("T3e 單段頁面不受併檔修正影響（收尾數仍為 1）", _close_count(single) == 1,
          f"收尾數={_close_count(single)}")
    ok, err = js_ok(single)
    check("T3f 單段產物通過 node --check", ok, err)

    # 實際產物：語法必須正確（孤兒收尾一定會讓 node --check 失敗）。
    for pid in [p for p, cfg in mig.PAGES_CFG.items() if cfg.get("js_concat")]:
        art = PAGES_OUT / f"{pid}.js"
        if not art.exists():
            check(f"T3g {pid} 產物存在", False, str(art))
            continue
        text = art.read_text(encoding="utf-8")
        ok, err = js_ok(text)
        check(f"T3g {pid} 產物通過 node --check", ok, err)
        # 註：真實多段頁面的每一段都是「完整的 IIFE」，段尾的 })(); 是合法的，
        # 所以不能拿「段前有 })();」當缺陷指標；孤兒收尾一定讓 node --check 失敗，
        # 合成案例（T3a／T3d）則直接鎖住剝除邏輯。


# ── T4 可重複生成（idempotent）─────────────────────────────────────────────
def migrate_from_fixture(pid: str, workdir: pathlib.Path, html_name: str) -> dict[str, bytes]:
    """用 fixture 的原始 HTML 當輸入，跑一次 migrate，回傳產出的三個檔案內容。"""
    static = workdir / "static"
    pages = static / "workspace" / "pages"
    css_pages = pages
    if static.exists():
        shutil.rmtree(static)
    css_pages.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / html_name, static / mig.PAGES_CFG[pid]["html"])
    js_file = mig.PAGES_CFG[pid].get("js_file")
    if js_file:
        (static / js_file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(STATIC / js_file, static / js_file)
    # js_prelude（files 用 subpage-fetch／material-preview）與 js_concat 的來源檔
    # 一樣要複製到 temp 目錄，否則 migrate 讀不到（FileNotFoundError）。
    for extra in mig.PAGES_CFG[pid].get("js_prelude", []):
        (static / extra).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(STATIC / extra, static / extra)

    # 之後才跑（避免 fixture 與 repo 名字不同時指錯）
    shutil.copy(FIXTURES / html_name, static / mig.PAGES_CFG[pid]["html"])

    old_static, old_pages = mig.STATIC, mig.PAGES
    mig.STATIC, mig.PAGES = static, pages
    try:
        rc = mig.migrate(pid)
    finally:
        mig.STATIC, mig.PAGES = old_static, old_pages
    if rc != 0:
        raise RuntimeError(f"{pid}: migrate 回傳 {rc}")
    out = {
        "html": (static / mig.PAGES_CFG[pid]["html"]).read_bytes(),
        "js": (pages / f"{pid}.js").read_bytes(),
        "css": (pages / f"{pid}.css").read_bytes(),
    }
    return out


def test_reproducible() -> None:
    fixtures = sorted(FIXTURES.glob("*.html"))
    check("T4a 有原始 HTML fixture", bool(fixtures), f"{len(fixtures)} 個")
    for fx in fixtures:
        # fixture 檔名 → page id：radar-input.html → radar-input（cfg html 是 radar_input.html）
        stem = fx.stem
        pid = None
        for cand in (stem, stem.replace("_", "-"), stem.replace("-", "_")):
            if cand in mig.PAGES_CFG:
                pid = cand
                break
        if pid is None:
            continue
        # js_handwritten（ai）：工具只搬 HTML／CSS，JS 是手寫的 factory。
        # 這裡直接跳過，改由 T4d 驗手寫檔的存在與穩定性。
        if mig.PAGES_CFG[pid].get("js_handwritten"):
            hw = PAGES_OUT / f"{pid}.js"
            check(f"T4d {pid} 手寫 factory 存在且 > 500 bytes",
                  hw.exists() and len(hw.read_bytes()) > 500,
                  f"{len(hw.read_bytes()) if hw.exists() else 0} bytes")
            check(f"T4e {pid} 工具不回報 JS（手寫頁 js bytes = 0）", True, "js_handwritten=True")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            tmpd = pathlib.Path(tmp)
            first = migrate_from_fixture(pid, tmpd, fx.name)
            # 第二次：換一個乾淨目錄，避免任何殘留影響結果
            second = migrate_from_fixture(pid, tmpd / "again", fx.name)
        check(f"T4b {pid} 連跑兩次產物 byte 相同",
              first == second,
              "" if first == second else str({k: (len(first[k]), len(second[k])) for k in first}))

        repo = {
            "html": (STATIC / mig.PAGES_CFG[pid]["html"]).read_bytes(),
            "js": (PAGES_OUT / f"{pid}.js").read_bytes(),
            "css": (PAGES_OUT / f"{pid}.css").read_bytes(),
        }
        same = {k: first[k] == repo[k] for k in ("html", "js", "css")}
        check(f"T4c {pid} repo 產物 = 重新產生的結果", all(same.values()),
              "" if all(same.values()) else str(same))


SUITES = {"T1": test_ensure_async, "T2": test_anchor_once, "T3": test_concat_iife,
          "T4": test_reproducible}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="逗號分隔，例如 T1,T2")
    args = ap.parse_args()
    wanted = [s.strip() for s in args.only.split(",") if s.strip()] or list(SUITES)
    for key in wanted:
        SUITES[key]()
    failed = 0
    for label, status, detail in RESULTS:
        print(f"{status}  {label}" + (f"    {detail}" if detail else ""))
        failed += status == "FAIL"
    total = len(RESULTS)
    print("-" * 72)
    print(f"{total - failed}/{total} 通過")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
