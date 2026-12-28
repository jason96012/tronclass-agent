#!/usr/bin/env python3
"""verify_delivery_consistency.py — 交付前檢查：ZIP 內的原始碼是否與工作區一致。

會做三件事：

1. 逐檔比對 `source/tronclass_panel/` 與工作區的 sha256（排除 .git／快取／建置產物）。
2. 檢查 15 個 shell 頁面在交付包裡是不是「HTML＋JS＋CSS＋routes.json＋workspace.rs」都到位。
3. 檢查 `preview/`（產生檔）裡的鏡像路由表與真正的 routes.json 是否同步——
   Phase 3.3 交付時就是在這裡出錯：鏡像停在 Phase 2.1，只顯示一頁 shell:true。

用法：
    python3 tools/verify_delivery_consistency.py --zip /home/user/tronclass-v6-phase3.3-deliverables.zip
    python3 tools/verify_delivery_consistency.py --dir /tmp/extracted/source/tronclass_panel
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_PARTS = {".git", "target", "node_modules", "__pycache__", ".pytest_cache",
              ".mypy_cache", ".ruff_cache", ".venv", "build", "dist", ".DS_Store"}


def digest(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def walk(root: pathlib.Path) -> dict[str, str]:
    out = {}
    for f in root.rglob("*"):
        if not f.is_file() or any(part in SKIP_PARTS for part in f.parts):
            continue
        out[f.relative_to(root).as_posix()] = digest(f)
    return out


def load_shell_pages(routes_json: pathlib.Path) -> list[dict]:
    data = json.loads(routes_json.read_text(encoding="utf-8"))
    routes = data["routes"] if isinstance(data, dict) else data
    return [r for r in routes if r.get("shell")]


def check_pages(pkg: pathlib.Path) -> list[str]:
    """每個 shell 頁面都要有 html／factory js／css，且都在 workspace.rs 的白名單裡。"""
    ws = pkg / "src/adapters/admin_web"
    pages = load_shell_pages(ws / "static/workspace/routes.json")
    rs = (ws / "workspace.rs").read_text(encoding="utf-8")
    problems = []
    for r in pages:
        pid = r["id"]
        # 檔名有兩種慣例：activity.html（新頁）與 detection_schedule.html（舊頁用底線）
        html = None
        for name in (r.get("html"), f"{pid}.html", f"{pid.replace('-', '_')}.html"):
            if name and (ws / "static" / name).exists():
                html = ws / "static" / name
                break
        if html is None:
            html = ws / "static" / f"{pid}.html"
        factory = r.get("factory") or f"{pid}.js"
        js = ws / "static/workspace/pages" / factory
        css = ws / "static/workspace/pages" / f"{pid}.css"
        for label, path in (("html", html), ("js", js), ("css", css)):
            if not path.exists():
                problems.append(f"{pid}: 缺少 {label}（{path.relative_to(pkg)}）")
        if f'"{factory}"' not in rs:
            problems.append(f"{pid}: workspace.rs 白名單沒有 {factory}")
        if f'"{pid}.css"' not in rs:
            problems.append(f"{pid}: workspace.rs 白名單沒有 {pid}.css")
    return problems


def check_preview_mirror(pkg: pathlib.Path) -> list[str]:
    """preview/ 是產生檔；它的 routes.json 必須與真正的路由表一致。"""
    src = pkg / "src/adapters/admin_web/static/workspace/routes.json"
    mirror = pkg / "preview/admin/static/workspace/routes.json"
    if not mirror.exists():
        return []
    if digest(src) != digest(mirror):
        return ["preview/ 的 routes.json 與 src 的不同步（請重跑 tools/build_navigation_preview.py）"]
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip")
    ap.add_argument("--dir")
    args = ap.parse_args()

    tmp = None
    if args.zip:
        tmp = pathlib.Path("/tmp/_delivery_audit")
        if tmp.exists():
            for f in sorted(tmp.rglob("*"), reverse=True):
                f.unlink() if f.is_file() else f.rmdir()
        tmp.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.zip) as zf:
            zf.extractall(tmp)
        pkg = tmp / "source/tronclass_panel"
    else:
        pkg = pathlib.Path(args.dir or ROOT)

    if not pkg.exists():
        print(f"找不到交付原始碼：{pkg}")
        return 2

    local, packed = walk(ROOT), walk(pkg)
    only_local = sorted(set(local) - set(packed))
    only_zip = sorted(set(packed) - set(local))
    differ = sorted(k for k in set(local) & set(packed) if local[k] != packed[k])

    problems = check_pages(pkg) + check_preview_mirror(pkg)

    print(f"工作區檔案：{len(local)}　交付檔案：{len(packed)}")
    print(f"交付缺少：{len(only_local)}　交付多出：{len(only_zip)}　內容不同：{len(differ)}")
    for label, lst in (("僅工作區有", only_local), ("僅交付包有", only_zip), ("內容不同", differ)):
        for f in lst[:20]:
            print(f"  {label}：{f}")
    pages = load_shell_pages(pkg / "src/adapters/admin_web/static/workspace/routes.json")
    print(f"shell 頁面：{len(pages)} 條")
    for p in problems:
        print(f"  ✗ {p}")
    ok = not (only_local or only_zip or differ or problems)
    print("結果：一致" if ok else "結果：不一致")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
