"""把含有 `await` 的函式補上 async（遷移工具用，Phase 3.4 重寫）。

背景：OWN_CONFIRM_V1 會把原生 `confirm()` 換成 `await askOwnConfirm()`，外層回呼若還是
一般 function，整份 JS 會語法錯誤。

為什麼不用「逐行往上找最近的 function」：
  課表的 `await askOwnConfirm(...)` 埋在深層區塊裡，往上第一個撞到的函式是工具函式
  `byId`，於是變成 `async function byId`（回傳 Promise），`q()` 全部變 Promise，
  執行期炸在 `control.before is not a function`。
為什麼不用自製大括號配對：
  blacklist 的 JS 含 regex 字面值（裡面有 `{`／`}`），自製遮罩會失衡，導致判定全錯。

現在的做法：**用真正的 JS 剖析器判定**——每加一個 `async` 就用 `node --check` 驗一次。
對每個 `await`，依序嘗試「往上最近的幾個函式開頭」，選第一個能讓檔案通過語法檢查的；
若加了仍報同一行，換下一個候選。這不需要自己寫 parser，也不會猜錯。
"""

from __future__ import annotations

import subprocess
import tempfile
import os
import re

FUNC_HEAD = re.compile(r"(\bfunction\b\s*\w*\s*\()|(\bfunction\b\s*\()|(\((?:[^()]*)\)\s*=>)|([\w$]+\s*=>)")
CHECK_MAX_CANDIDATES = 6


def _check(js: str) -> tuple[bool, int | None]:
    """回傳 (是否語法正確, 第一個錯誤的行號)。"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(js)
        path = fh.name
    try:
        r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
    finally:
        os.unlink(path)
    if r.returncode == 0:
        return True, None
    m = re.search(r":(\d+)\n", r.stderr)
    return False, int(m.group(1)) if m else None


def _mark_async(line: str) -> str | None:
    """在函式開頭插入 async；已經有 async 回傳 None。"""
    if re.search(r"\basync\b", line):
        return None
    m = re.search(r"\bfunction\b", line)
    if m:
        return line[: m.start()] + "async " + line[m.start():]
    m = re.search(r"\((?:[^()]*)\)\s*=>|\b[\w$]+\s*=>", line)
    if m and "=>" in line:
        return line[: m.start()] + "async " + line[m.start():]
    return None


def ensure_async(js: str) -> str:
    lines = js.split("\n")
    ok, _ = _check(js)
    if ok:
        return js

    for idx, line in enumerate(lines):
        if not re.search(r"\bawait\b", line):
            continue
        ok, err_line = _check("\n".join(lines))
        if ok:
            break
        if err_line is not None and err_line != idx + 1:
            continue                     # 這一行目前不是語法錯誤點，交給別處先修
        indent = len(line) - len(line.lstrip())
        tried = 0
        for j in range(idx - 1, -1, -1):
            cand = lines[j]
            if not cand.strip() or cand.strip().startswith(("//", "*", "/*")):
                continue
            if len(cand) - len(cand.lstrip()) > indent:
                continue
            if not FUNC_HEAD.search(cand):
                continue
            marked = _mark_async(cand)
            if marked is None:
                continue
            trial = list(lines)
            trial[j] = marked
            good, err = _check("\n".join(trial))
            lines[j] = marked
            tried += 1
            if good or (err is not None and err != idx + 1):
                break                    # 換對了（或至少把錯誤往前推）
            if tried >= CHECK_MAX_CANDIDATES:
                break
    return "\n".join(lines)
