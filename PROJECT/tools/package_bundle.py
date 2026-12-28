#!/usr/bin/env python3
"""把指定的 Phase 交付目錄合成一個 ZIP（含索引與逐檔 SHA-256）。

用法：
    python3 tools/package_bundle.py --phases 4.3 4.4
輸出：
    /home/user/tronclass-v6-phase4.3-4.4-bundle.zip
    /home/user/deliverables/BUNDLE-4.3-4.4-SHA256.txt（ZIP 自身的 SHA-256，放在包外）
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent


def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phases", nargs="+", default=["4.3", "4.4"])
    args = ap.parse_args()

    tag = "-".join(args.phases)
    zip_path = HOME / f"tronclass-v6-phase{tag}-bundle.zip"
    sources = [(f"phase{p}", HOME / f"deliverables/phase{p}") for p in args.phases]
    for name, path in sources:
        if not path.exists():
            raise SystemExit(f"缺少交付目錄：{path}")

    entries: list[tuple[str, pathlib.Path]] = []
    for name, path in sources:
        for f in sorted(path.rglob("*")):
            if f.is_file():
                entries.append((f"{name}/{f.relative_to(path).as_posix()}", f))

    # 索引 + 逐檔 SHA-256
    index = [f"V6 App Shell — Phase {tag} 合併交付包", "=" * 52, ""]
    for name, path in sources:
        n = sum(1 for k, _ in entries if k.startswith(name + "/"))
        size = sum(f.stat().st_size for k, f in entries if k.startswith(name + "/"))
        index.append(f"{name}: {n} 個檔案 / {size / 1048576:.2f} MB")
    index += ["", "內容：", "  phase4.3/  /admin/ai 視覺優化（含補驗：虛擬鍵盤、後端取消）",
              "  phase4.4/  課表、作業截止倒數、學分狀態、學校公告",
              "  各階段目錄內另有 docs／diffs／shots／tests／preview／source 與該階段 MANIFEST、SHA256SUMS。",
              "", "逐檔 SHA-256（相對於本包根目錄）：", ""]
    sums = []
    for arc, f in entries:
        digest = sha256(f)
        sums.append(f"{digest}  {arc}")
        index.append(f"{digest}  {arc}")
    index_name = "INDEX.txt"
    sums_name = "SHA256SUMS"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for arc, f in entries:
            zf.write(f, arc)
        zf.writestr(index_name, "\n".join(index) + "\n")
        zf.writestr(sums_name, "\n".join(sums) + "\n")

    with zipfile.ZipFile(zip_path) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        dirs = [n for n in zf.namelist() if n.endswith("/")]
        bad = zf.testzip()
        ok = True
        for line in zf.read(sums_name).decode("utf-8").splitlines():
            d, n = line.split("  ", 1)
            if hashlib.sha256(zf.read(n)).hexdigest() != d:
                ok = False
                print("SHA 不一致：", n)

    digest = sha256(zip_path)
    out = HOME / f"deliverables/BUNDLE-{tag}-SHA256.txt"
    out.write_text(
        f"{digest}  {zip_path.name}\n\n檔案數（非目錄項）：{len(names)}\n目錄項：{len(dirs)}\n"
        f"總條目：{len(names) + len(dirs)}\n大小：{zip_path.stat().st_size / 1048576:.2f} MB\n"
        f"逐檔驗證：{'全部 OK' if ok else '有誤'}\n", encoding="utf-8")
    print(f"ZIP      : {zip_path}")
    print(f"大小     : {zip_path.stat().st_size / 1048576:.2f} MB")
    print(f"檔案數   : {len(names)}（目錄項 {len(dirs)}，總條目 {len(names) + len(dirs)}）")
    print(f"逐檔驗證 : {'全部 OK' if ok else '有誤'}")
    print(f"ZIP SHA  : {digest}")
    print(f"紀錄檔   : {out}")
    return 0 if ok and bad is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
