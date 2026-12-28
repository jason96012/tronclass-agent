#!/usr/bin/env python3
"""package_phase46.py — 產生 Phase 4.6 交付目錄與 ZIP，並自我驗證檔數／SHA-256。

沿用 Phase 4.5 的交付結構（docs／diffs／shots／tests／stats／preview／source ＋ MANIFEST＋SHA256SUMS）。
ZIP 內不含自己的 SHA-256（避免自我引用），ZIP 的 SHA-256 寫在包外的 `ZIP-SHA256.txt`。

用法：python3 tools/package_phase46.py
"""
from __future__ import annotations

import hashlib
import pathlib
import shutil
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
REP = ROOT / "reports/phase4.6"
OUT = HOME / "deliverables/phase4.6"
STAGE = HOME / "deliverables/_stage46"
ZIP = HOME / "tronclass-v6-phase4.6-deliverables.zip"
PHASE = "4.6"

DOCS = ["PHASE4.6-ACCEPTANCE.md", "HANDOVER.md", "DESIGN_SYSTEM.md"]
PAGES = ["settings", "blacklist", "update-times", "detection-schedule", "activity", "logs", "devices",
         "notifications", "rest-days", "shares", "suspensions", "health"]
SOURCE = [f"src/adapters/admin_web/static/workspace/pages/{p}.css" for p in PAGES] + [
    "src/adapters/admin_web/static/workspace/workspace.css",
    "src/adapters/admin_web/static/health.html",
    "src/adapters/admin_web/static/theme.css",
    "src/adapters/admin_web/static/css/mobile-navigation.css",
    "tools/phase45_audit.py",
    "tools/phase46_routes_matrix.py",
    "tools/phase46_shots.py",
    "tools/phase46_preview.py",
    "tools/package_phase46.py",
]


def sha(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    for d in (OUT, STAGE):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
    (STAGE / "docs").mkdir()
    (STAGE / "diffs").mkdir()
    (STAGE / "shots").mkdir()
    (STAGE / "tests").mkdir()
    (STAGE / "stats").mkdir()
    (STAGE / "preview").mkdir()
    (STAGE / "source").mkdir()

    for f in DOCS:
        shutil.copy2(ROOT / f, STAGE / "docs" / f)
    for f in sorted((REP / "diff").glob("*.diff")):
        shutil.copy2(f, STAGE / "diffs" / f.name)
    for sub in ("before", "after"):
        (STAGE / "shots" / sub).mkdir()
        for p in sorted((REP / "screenshots" / sub).glob("*.png")):
            shutil.copy2(p, STAGE / "shots" / sub / p.name)
    for p in sorted((REP / "tests").iterdir()):
        if p.is_file():
            shutil.copy2(p, STAGE / "tests" / p.name)
    for p in sorted((REP / "stats").iterdir()):
        if p.is_file():
            shutil.copy2(p, STAGE / "stats" / p.name)
    for f in ["phase4.6-preview.html", "preview-top.png", "preview-health.png"]:
        src = REP / "preview" / f
        if src.exists():
            shutil.copy2(src, STAGE / "preview" / f)
    shutil.copy2(REP / "routes-matrix.md", STAGE / "tests" / "routes-matrix.md")
    shutil.copy2(REP / "routes-matrix.csv", STAGE / "tests" / "routes-matrix.csv")
    for rel in SOURCE:
        src = ROOT / rel
        if not src.exists():
            raise SystemExit(f"缺檔：{rel}")
        dst = STAGE / "source" / src.name
        if dst.exists():
            dst = STAGE / "source" / f"{src.parent.name}__{src.name}"
        shutil.copy2(src, dst)

    payload = sorted(p for p in STAGE.rglob("*") if p.is_file())   # 不含 MANIFEST／SHA256SUMS
    total = sum(p.stat().st_size for p in payload)
    lines = [f"V6 App Shell — Phase {PHASE} 交付包 MANIFEST",
             "=" * 46, "",
             f"檔案數：{len(payload) + 2}（含 MANIFEST.txt 與 SHA256SUMS）；原始大小：{total/1e6:.1f} MB", "",
             "內容：",
             "  docs/    PHASE4.6-ACCEPTANCE.md、HANDOVER.md、DESIGN_SYSTEM.md",
             "  diffs/   Phase 4.6 實際原始碼 diff（頁面 CSS／health／共用樣式表／工具）",
             "  shots/   before（Phase 4.5 交付畫面）與 after（Phase 4.6）截圖，12 頁 × 桌機/手機 × 淺/深",
             "  tests/   稽核 before／after 原始輸出、visual_parity、路由矩陣（md/csv）",
             "  stats/   CSS 清理統計（12 頁逐檔＋共用樣式表）",
             "  preview/ 互動預覽（單一 HTML，圖片內嵌，離線可看）",
             "  source/  本輪實際修改／新增的原始檔", "",
             "排除項目：版本控制、憑證、資料庫、環境變數、快取、建置產物。", ""]
    for p in payload:
        lines.append(f"{str(p.relative_to(STAGE)):<58} {p.stat().st_size:>9} bytes  sha256:{sha(p)[:16]}")
    (STAGE / "MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sums = [f"{sha(p)}  {p.relative_to(STAGE)}" for p in sorted(STAGE.rglob("*")) if p.is_file()]
    (STAGE / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")

    files = sorted(p for p in STAGE.rglob("*") if p.is_file())
    assert len(files) == len(payload) + 2, (len(files), len(payload))
    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in files:
            z.write(p, pathlib.Path(f"phase4.6/{p.relative_to(STAGE)}"))
    zip_sha = sha(ZIP)
    (HOME / "tronclass-v6-phase4.6-ZIP-SHA256.txt").write_text(
        f"{zip_sha}  {ZIP.name}\n檔案數（含 MANIFEST/SHA256SUMS）：{len(files)}\n"
        f"原始大小：{sum(p.stat().st_size for p in files)/1e6:.2f} MB\n", encoding="utf-8")
    shutil.copytree(STAGE, OUT, dirs_exist_ok=True)

    # 自我驗證：重新計算 SHA256SUMS 是否一致
    bad = 0
    for line in (STAGE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        h, rel = line.split("  ", 1)
        if sha(STAGE / rel) != h:
            bad += 1
    print(f"檔案數 {len(files)}（含 MANIFEST/SHA256SUMS）；原始 {sum(p.stat().st_size for p in files)/1e6:.2f} MB")
    print(f"ZIP：{ZIP}  {ZIP.stat().st_size/1e6:.2f} MB")
    print(f"ZIP SHA-256：{zip_sha}")
    print(f"SHA256SUMS 驗證：{'全部一致' if bad == 0 else f'{bad} 筆不一致'}")


if __name__ == "__main__":
    main()
