#!/usr/bin/env python3
"""package_phase45.py — 產生 Phase 4.5 交付目錄與 ZIP，並自我驗證檔數／SHA-256。

沿用 Phase 4.2.1 的交付結構（docs／diffs／shots／tests／preview／source ＋ MANIFEST＋SHA256SUMS），
ZIP 內不放自己的 SHA-256（避免自我引用），ZIP 的 SHA-256 寫在包外的 `ZIP-SHA256.txt`。

用法：
    python3 tools/package_phase45.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
OUT = HOME / "deliverables/phase4.5"
STAGE = HOME / "deliverables/_stage45"
ZIP = HOME / "tronclass-v6-phase4.5-deliverables.zip"
PHASE = "4.5"

DOCS = ["HANDOVER.md", "DESIGN_SYSTEM.md", "PHASE4.5-ACCEPTANCE.md"]
SOURCE = [
    "src/adapters/admin_web/static/workspace/pages/shares.css",
    "src/adapters/admin_web/static/workspace/pages/detection-schedule.css",
    "src/adapters/admin_web/static/workspace/pages/settings.css",
    "src/adapters/admin_web/static/workspace/pages/notifications.css",
    "src/adapters/admin_web/static/workspace/pages/devices.css",
    "src/adapters/admin_web/static/workspace/pages/rest-days.css",
    "src/adapters/admin_web/static/workspace/pages/update-times.css",
    "src/adapters/admin_web/static/workspace/pages/health.css",
    "src/adapters/admin_web/static/workspace/pages/logs.css",
    "src/adapters/admin_web/static/workspace/pages/activity.css",
    "src/adapters/admin_web/static/workspace/pages/blacklist.css",
    "src/adapters/admin_web/static/workspace/pages/suspensions.css",
    "tools/integration_server.py",
    "tools/phase45_layer.tpl.css",
    "tools/phase45_align.py",
    "tools/phase45_trim.py",
    "tools/phase45_revert.py",
    "tools/phase45_classes.py",
    "tools/phase45_classes.json",
    "tools/phase45_mirror_blocks.json",
    "tools/phase45_dump.py",
    "tools/phase45_audit.py",
    "tools/phase45_preview.py",
    "tools/phase45_shots.py",
]


def sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_tree() -> None:
    """交付目錄本身就是素材來源（截圖、日誌、diff 都在裡面），
    所以先組到暫存目錄，最後才換掉正式目錄，避免自己刪掉輸入。"""
    if STAGE.exists():
        shutil.rmtree(STAGE)
    for sub in ("docs", "diffs", "shots", "tests", "preview", "source"):
        (STAGE / sub).mkdir(parents=True, exist_ok=True)

    for doc in DOCS:
        shutil.copy2(ROOT / doc, STAGE / "docs" / doc)
    for sub, pattern in (("diffs", "*.diff"), ("shots", "*.png"), ("tests", "*.log"), ("preview", "*.html")):
        for f in sorted((OUT / sub).glob(pattern)):
            shutil.copy2(f, STAGE / sub / f.name)
    for rel in SOURCE:
        shutil.copy2(ROOT / rel, STAGE / "source" / pathlib.Path(rel).name)


def main() -> int:
    build_tree()

    files = sorted(f for f in STAGE.rglob("*") if f.is_file())
    total = sum(f.stat().st_size for f in files)
    sums = [(f.relative_to(STAGE).as_posix(), sha256(f)) for f in files]
    (STAGE / "SHA256SUMS").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in sums), encoding="utf-8")

    lines = [f"V6 App Shell — Phase {PHASE} 交付包 MANIFEST", "=" * 46, "",
             f"檔案數：{len(files) + 2}（含 MANIFEST.txt 與 SHA256SUMS）；原始大小：{(total + 2048) / 1048576:.1f} MB", "",
             "內容：", "  docs/    HANDOVER.md、DESIGN_SYSTEM.md、PHASE4.5-ACCEPTANCE.md",
             "  diffs/   12 份頁面 CSS unified diff ＋ 對齊層模板",
             "  shots/   before／after 截圖（12 頁 × 桌機/手機 × 淺色/深色 = 96 張）",
             "  tests/   修正後 12 頁的 verify_shell_page／visual_parity 原始輸出 ＋ phase45-audit.log ＋ before(基線) log",
             "  preview/ phase4.5-preview.html（互動前後比較，自帶 base64 圖）",
             "  source/  本輪實際修改／新增的原始檔", "",
             "排除項目：版本控制、憑證、資料庫、環境變數、快取、建置產物。", ""]
    for f in files:
        lines.append(f"{f.relative_to(STAGE).as_posix():<62} {f.stat().st_size:>9} bytes  sha256:{sha256(f)[:16]}")
    (STAGE / "MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in sorted(STAGE.rglob("*")):
            zf.write(f, f.relative_to(STAGE).as_posix())

    # ── 自我驗證：ZIP 內容 vs 目錄 ──
    with zipfile.ZipFile(ZIP) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        dirs = [n for n in zf.namelist() if n.endswith("/")]
        bad = zf.testzip()
    checksum_ok = True
    with zipfile.ZipFile(ZIP) as zf:
        for entry in zf.read("SHA256SUMS").decode("utf-8").splitlines():
            digest, name = entry.split("  ", 1)
            got = hashlib.sha256(zf.read(name)).hexdigest()
            if got != digest:
                checksum_ok = False
                print(f"SHA 不一致：{name}")

    # 換掉正式目錄（暫存 → 正式）
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.move(str(STAGE), str(OUT))

    zip_sha = sha256(ZIP)
    (OUT / "ZIP-SHA256.txt").write_text(
        f"{zip_sha}  {ZIP.name}\n\n"
        f"檔案數（ZIP 內非目錄項）：{len(names)}\n目錄項：{len(dirs)}\n總條目：{len(names) + len(dirs)}\n"
        f"ZIP 大小：{ZIP.stat().st_size / 1048576:.2f} MB\n", encoding="utf-8")

    print(json.dumps({
        "zip": str(ZIP),
        "files": len(names),
        "dirs": len(dirs),
        "entries": len(names) + len(dirs),
        "size_mb": round(ZIP.stat().st_size / 1048576, 2),
        "zip_sha256": zip_sha,
        "checksum_in_zip_ok": checksum_ok,
        "zip_testzip": bad,
    }, ensure_ascii=False, indent=2))
    return 0 if checksum_ok and bad is None else 1


if __name__ == "__main__":
    sys.exit(main())
