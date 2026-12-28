#!/usr/bin/env python3
"""package_delivery.py — 產生 Phase 交付 ZIP（單一來源＝工作區，排除雜物）。

設計原則（Phase 3.3 的教訓）：
  * `source/` 一律由工作區即時複製，不沿用舊快照，避免「ZIP 內有兩份 routes.json 且新舊不同」。
  * 排除版本控制、憑證、資料庫、環境變數、快取與建置產物。
  * 打包後呼叫 `tools/verify_delivery_consistency.py --zip` 自我驗證，不一致就不算完成。

用法：
    python3 tools/package_delivery.py --phase 3.3
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import shutil
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME = ROOT.parent

EXCLUDE_DIRS = {".git", "target", "node_modules", "__pycache__", ".pytest_cache",
                ".mypy_cache", ".ruff_cache", ".venv", "venv", "build", "dist",
                ".next", ".cache", ".local", ".arena", "coverage", ".turbo"}
EXCLUDE_NAME_PREFIX = (".env",)
EXCLUDE_SUFFIX = (".db", ".sqlite", ".sqlite3", ".mdb", ".pyc", ".log", ".tmp", ".swp",
                  ".pem", ".key", ".p12", ".pfx", ".keystore", ".jks")
EXCLUDE_NAMES = {".DS_Store", ".netrc", ".git-credentials", ".gitignore_global",
                 "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials.json"}


def want(path: pathlib.Path) -> bool:
    name = path.name
    if name in EXCLUDE_NAMES or name.startswith(EXCLUDE_NAME_PREFIX):
        return False
    if path.suffix.lower() in EXCLUDE_SUFFIX:
        return False
    return not any(part in EXCLUDE_DIRS for part in path.parts)


def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", default="3.3")
    args = ap.parse_args()

    out = HOME / f"deliverables/phase{args.phase}"
    zip_path = HOME / f"tronclass-v6-phase{args.phase}-deliverables.zip"

    for sub in ("docs", "diffs", "shots", "source", "prior-reviews"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    # 1) 文件：直接引用工作區根目錄的正式文件
    for doc in ("HANDOVER.md", "DESIGN_SYSTEM.md", "NAVIGATION_INVENTORY.md", "NAVIGATION_ARCHITECTURE.md",
                "PHASE3.1-ACCEPTANCE.md", "PHASE3.2-ACCEPTANCE.md",
                f"PHASE{args.phase}-ACCEPTANCE.md"):
        src = HOME / doc
        if src.exists():
            shutil.copy2(src, out / "docs" / doc)
        elif (ROOT / doc).exists():
            shutil.copy2(ROOT / doc, out / "docs" / doc)

    # 2) 原始碼：從工作區即時複製（套用排除規則）
    target = out / "source/tronclass_panel"
    if target.exists():
        shutil.rmtree(target)
    copied = 0
    for f in ROOT.rglob("*"):
        rel = f.relative_to(ROOT)
        if not f.is_file() or not want(rel):
            continue
        dst = target / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
        copied += 1
    print(f"source/ 檔案數：{copied}")

    # 3) MANIFEST
    files = [f for f in out.rglob("*") if f.is_file() and f.name != "MANIFEST.txt"]
    total = sum(f.stat().st_size for f in files)
    lines = [f"V6 App Shell — Phase {args.phase} 交付包 MANIFEST", "=" * 46, "",
             f"檔案數：{len(files)}；原始大小：{total / 1048576:.1f} MB", "",
             "排除項目（版本控制／憑證／資料庫／環境變數／快取／建置產物）：",
             "  " + ", ".join(sorted(EXCLUDE_DIRS | EXCLUDE_NAMES)),
             "  以及 " + ", ".join(EXCLUDE_SUFFIX) + " 與 .env*", ""]
    for f in sorted(files):
        lines.append(f"{f.relative_to(out).as_posix():<70} {f.stat().st_size:>10} bytes  sha256:{sha256(f)[:16]}")
    (out / "MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 4) 壓縮
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in sorted(out.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(out).as_posix())
    print(f"ZIP：{zip_path}（{zip_path.stat().st_size / 1048576:.1f} MB）")

    # 5) 自我驗證
    r = subprocess.run([sys.executable, str(ROOT / "tools/verify_delivery_consistency.py"),
                        "--zip", str(zip_path)], capture_output=True, text=True)
    print(r.stdout.strip())
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
