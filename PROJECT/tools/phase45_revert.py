#!/usr/bin/env python3
"""把 Phase 4.5 對齊層拿掉、並還原被清掉的 DARK_MIRROR_V1 段落（只為產生 before 對照）。"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from phase45_align import MARK, CSSDIR, PAGES
BLOCKS = json.loads((pathlib.Path(__file__).parent / "phase45_mirror_blocks.json").read_text(encoding="utf-8"))
for page in PAGES:
    f = CSSDIR / f"{page}.css"
    txt = f.read_text(encoding="utf-8")
    if MARK in txt:
        txt = txt.split(MARK)[0].rstrip() + "\n"
        if page in BLOCKS:
            txt += "\n".join(BLOCKS[page]) + "\n"
        f.write_text(txt, encoding="utf-8")
        print(f"reverted {page}")
    else:
        print(f"skip {page} (no layer)")
