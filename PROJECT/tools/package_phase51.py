#!/usr/bin/env python3
"""package_phase51.py — 產生 Phase 5.1 交付目錄與 ZIP，並自我驗證檔數／SHA-256。

沿用 Phase 4.6.1 的交付結構（docs／diffs／tests／evidence／stats／source ＋ MANIFEST＋SHA256SUMS）。
ZIP 內不含自己的 SHA-256（避免自我引用），ZIP 的 SHA-256 寫在包外的 `ZIP-SHA256.txt`。

用法：python3 tools/package_phase51.py
"""
from __future__ import annotations

import hashlib
import pathlib
import shutil
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
REP = ROOT / "reports/phase5.1"
OUT = HOME / "deliverables/phase5.1"
STAGE = HOME / "deliverables/_stage51"
ZIP = HOME / "tronclass-v6-phase5.1-deliverables.zip"

DOCS = ["PHASE5.1-ACCEPTANCE.md", "FUNCTIONAL_COVERAGE.md", "DEFECTS.md", "HANDOVER.md"]
TESTS = ["reports/phase5.1/tests/flows.log", "reports/phase5.1/tests/health-js.log"]
EVIDENCE = ["reports/phase5.1/evidence/probes.log"]
STATS = ["reports/phase5.1/stats/flows.json", "reports/phase5.1/stats/health-js.json",
         "reports/phase5.1/stats/controls.json"]
SOURCE = [
    # 本階段改動的產品程式碼
    "src/adapters/admin_web/static/dashboard.html",
    "src/adapters/admin_web/static/workspace/pages/homework.js",
    # 測試替身與測試工具
    "tools/integration_server.py",
    "tools/verify_shell_page.py",
    "tools/phase51_flows.py",
    "tools/phase51_health_js.py",
    "tools/phase51_inventory.py",
    "tools/phase51_coverage.py",
    "tools/phase51_probes.py",
    "tools/package_phase51.py",
    # 被測資料來源
    "src/adapters/admin_web/static/workspace/routes.json",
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
    OUT.parent.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True)          # OUT 最後才由 STAGE 改名，避免變成 OUT/_stage51
    for sub in ("docs", "diffs", "tests", "evidence", "stats", "source"):
        (STAGE / sub).mkdir()

    copied: list[str] = []
    for name in DOCS:
        src = ROOT / name
        if src.exists():
            shutil.copy2(src, STAGE / "docs" / name)
            copied.append(f"docs/{name}")
    for rel in TESTS:
        src = ROOT / rel
        if src.exists():
            shutil.copy2(src, STAGE / "tests" / pathlib.Path(rel).name)
            copied.append(f"tests/{pathlib.Path(rel).name}")
    for rel in EVIDENCE:
        src = ROOT / rel
        if src.exists():
            shutil.copy2(src, STAGE / "evidence" / pathlib.Path(rel).name)
            copied.append(f"evidence/{pathlib.Path(rel).name}")
    for rel in STATS:
        src = ROOT / rel
        if src.exists():
            shutil.copy2(src, STAGE / "stats" / pathlib.Path(rel).name)
            copied.append(f"stats/{pathlib.Path(rel).name}")
    for rel in SOURCE:
        src = ROOT / rel
        if src.exists():
            shutil.copy2(src, STAGE / "source" / pathlib.Path(rel).name)
            copied.append(f"source/{pathlib.Path(rel).name}")
    for diff in sorted((REP / "diff").glob("*.diff")):
        shutil.copy2(diff, STAGE / "diffs" / diff.name)
        copied.append(f"diffs/{diff.name}")

    payload = sorted(p for p in STAGE.rglob("*") if p.is_file())
    total = sum(p.stat().st_size for p in payload)
    manifest = [
        "Phase 5.1 全站功能與使用者情境驗收 — 交付清單（MANIFEST）",
        "",
        "西安裝／執行：見 docs/PHASE5.1-ACCEPTANCE.md §1（測試環境與可重跑指令）。",
        "",
        f"檔案數：{len(payload) + 2}（含 MANIFEST.txt 與 SHA256SUMS）；原始大小：{total / 1024:.1f} KB",
        "",
        "目錄：",
        "  docs/      驗收報告、功能覆蓋矩陣、缺陷紀錄、HANDOVER",
        "  diffs/     本階段對 src／tools 的 git diff",
        "  tests/     A–H 八組流程測試與 health 執行期測試的原始紀錄",
        "  evidence/  個案探針輸出（P1–P5）",
        "  stats/     測項統計、控件盤點",
        "  source/    本階段改動／新增的程式碼原檔",
        "",
        "逐檔：",
        "",
    ]
    for p in payload:
        manifest.append(f"{p.relative_to(STAGE)}  ({p.stat().st_size} bytes)")
    (STAGE / "MANIFEST.txt").write_text("\n".join(manifest) + "\n", encoding="utf-8")

    sums = []
    for p in sorted(STAGE.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS":
            sums.append(f"{sha(p)}  {p.relative_to(STAGE)}")
    (STAGE / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")

    shutil.move(str(STAGE), str(OUT))
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, f"phase5.1/{p.relative_to(OUT)}")
    (HOME / "ZIP-SHA256.txt").write_text(
        f"{sha(ZIP)}  {ZIP.name}\n檔案數：{len([p for p in OUT.rglob('*') if p.is_file()])}\n"
        f"ZIP 大小：{ZIP.stat().st_size / 1024:.1f} KB\n", encoding="utf-8")
    print(f"交付目錄：{OUT}")
    print(f"ZIP：{ZIP}（{ZIP.stat().st_size / 1024:.1f} KB）")
    print(f"檔案數：{len(payload) + 2}（含 MANIFEST.txt／SHA256SUMS）")


if __name__ == "__main__":
    main()
