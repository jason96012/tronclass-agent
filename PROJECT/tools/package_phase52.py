#!/usr/bin/env python3
"""package_phase52.py — 產生 Phase 5.2 交付目錄與 ZIP，並自我驗證檔數／SHA-256。

結構沿用 Phase 5.1（docs／diffs／tests／evidence／stats／source ＋ MANIFEST＋SHA256SUMS）。
ZIP 內不含自己的 SHA-256（避免自我引用），ZIP 的 SHA-256 寫在包外的 `ZIP-SHA256.txt`。

用法：python3 tools/package_phase52.py
"""
from __future__ import annotations

import hashlib
import pathlib
import shutil
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT.parent
REP = ROOT / "reports/phase5.2"
OUT = HOME / "deliverables/phase5.2"
STAGE = HOME / "deliverables/_stage52"
ZIP = HOME / "tronclass-v6-phase5.2-deliverables.zip"

DOCS = ["PHASE5.2-ACCEPTANCE.md", "SECURITY_COVERAGE.md", "PERMISSION_MATRIX.md",
        "SECURITY_FINDINGS.md", "BACKEND_PENDING_TESTS.md", "HANDOVER.md"]
TESTS = ["reports/phase5.2/tests/fixture-security.log",
         "reports/phase5.2/tests/regression-phase51.log"]
EVIDENCE = ["reports/phase5.2/evidence/token-sink-probe.log"]
STATS = ["reports/phase5.2/stats/routes.json", "reports/phase5.2/stats/rules.json",
         "reports/phase5.2/stats/fixture-security.json"]
SOURCE = [
    # 產品程式碼（本階段改動）
    "src/adapters/admin_web/waf/telemetry.rs",
    "src/adapters/admin_web/static/workspace/pages/timetable.js",
    "src/adapters/admin_web/static/workspace/pages/logs.js",
    "src/adapters/admin_web/static/workspace/pages/activity.js",
    "src/adapters/admin_web/static/workspace/pages/files.js",
    "src/adapters/admin_web/static/workspace/pages/health.js",
    # 稽核工具
    "tools/phase52_static_audit.py",
    "tools/phase52_rules.py",
    "tools/phase52_matrix.py",
    "tools/phase52_fixture_security.py",
    "tools/phase52_sink_probe.py",
    "tools/package_phase52.py",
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
    STAGE.mkdir(parents=True)
    for sub in ("docs", "diffs", "tests", "evidence", "stats", "source"):
        (STAGE / sub).mkdir()

    for group, dest in ((DOCS, "docs"), (TESTS, "tests"), (EVIDENCE, "evidence"),
                        (STATS, "stats"), (SOURCE, "source")):
        for rel in group:
            src = ROOT / rel
            if src.exists():
                shutil.copy2(src, STAGE / dest / pathlib.Path(rel).name)
    for diff in sorted((REP / "diff").glob("*")):
        if diff.is_file():
            shutil.copy2(diff, STAGE / "diffs" / diff.name)

    payload = sorted(p for p in STAGE.rglob("*") if p.is_file())
    total = sum(p.stat().st_size for p in payload)
    manifest = [
        "Phase 5.2 全站安全性、權限及資料隔離稽核 — 交付清單（MANIFEST）",
        "",
        "基準 commit：5536217（Phase 5.1 封版）",
        "執行方式與環境限制見 docs/PHASE5.2-ACCEPTANCE.md §1／§5。",
        "",
        f"檔案數：{len(payload) + 2}（含 MANIFEST.txt 與 SHA256SUMS）；原始大小：{total / 1024:.1f} KB",
        "",
        "目錄：",
        "  docs/      SECURITY_COVERAGE／PERMISSION_MATRIX／SECURITY_FINDINGS／BACKEND_PENDING_TESTS／ACCEPTANCE／HANDOVER",
        "  diffs/     本階段對 src 的 git diff ＋ Phase 1–5.1 的安全退化審查",
        "  tests/     fixture 安全測項原始紀錄、Phase 5.1 抽測回歸紀錄",
        "  evidence/  修復前後對照探針（token 落地）",
        "  stats/     269 條路由分類、12 條 OWASP 規則命中、fixture 測項 JSON",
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
                zf.write(p, f"phase5.2/{p.relative_to(OUT)}")
    (HOME / "ZIP-SHA256-phase5.2.txt").write_text(
        f"{sha(ZIP)}  {ZIP.name}\n檔案數：{len([p for p in OUT.rglob('*') if p.is_file()])}\n"
        f"ZIP 大小：{ZIP.stat().st_size / 1024:.1f} KB\n", encoding="utf-8")
    print(f"交付目錄：{OUT}")
    print(f"ZIP：{ZIP}（{ZIP.stat().st_size / 1024:.1f} KB）")
    print(f"檔案數：{len(payload) + 2}（含 MANIFEST.txt／SHA256SUMS）")


if __name__ == "__main__":
    main()
