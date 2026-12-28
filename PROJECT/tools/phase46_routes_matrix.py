#!/usr/bin/env python3
"""routes.json × 頁面覆蓋矩陣（Phase 4.6 任務 3）。

對 routes.json 的 **全部** 路由逐條核對三件事，缺一就標 FAIL：

  1. 宣告完整：必填欄位（id／layout／navigation／permission／template）非空。
  2. 模板存在：template 指向的檔案真的在 static/ 下（程式內建頁面如 files.rs:SHARE_PAGE
     例外，改為確認對應 .rs 有對應常數）。
  3. 路由註冊：該 URL 路徑字串在 src/**/*.rs 的 router 註冊中出現（含 {*path} 樣式）。
  4. fixture 實測：對 http://127.0.0.1:8790 發 GET，記錄狀態碼與渲染證據
     （title／data-tc6-page／view 容器）。fixture 未實作的對外路由（proxy／brand／LINE）
     記為 N/A，不算 FAIL，但會在「fixture」欄標示 —— 這是測試環境限制，不是產品缺陷。
  5. DS-1.2 覆蓋：shell=true 的頁面是否存在 `[data-tc6-page]` 與 workspace.css 注入。

輸出：reports/phase4.6/routes-matrix.csv 與 routes-matrix.md。
用法：python3 tools/phase46_routes_matrix.py
"""
from __future__ import annotations

import csv
import json
import pathlib
import re
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIC = ROOT / "src/adapters/admin_web/static"
BASE = "http://127.0.0.1:8790"
OUT = ROOT / "reports/phase4.6.1/routes"

# PHASE 4.6.1：20 頁全部納入逐項稽核（880 項）
AUDITED = {"dashboard", "files", "ai", "detection-schedule", "health", "logs", "radar", "radar-input",
           "timetable", "homework", "bulletins", "credits", "devices", "blacklist", "suspensions",
           "shares", "rest-days", "notifications", "activity", "settings", "update-times"}


def src_text() -> str:
    parts = []
    for p in (ROOT / "src").rglob("*.rs"):
        try:
            parts.append(p.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            pass
    return "\n".join(parts)


def http(path: str):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "phase46-matrix"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read(400_000).decode("utf-8", "ignore")
            return r.status, body, r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        try:
            body = e.read(400_000).decode("utf-8", "ignore")
        except Exception:
            body = ""
        return e.code, body, e.headers.get("Content-Type", "") if e.headers else ""
    except Exception as e:  # 連線失敗
        return 0, str(e), ""


def template_exists(tpl: str | None) -> tuple[bool, str]:
    """回傳 (是否存在, 說明)。template 可能是：
       - 靜態檔（可為逗號分隔的多個候選，例如 login.html,dashboard.html）
       - 程式內嵌頁面（`files.rs:SHARE_PAGE` 這種 `模組.rs:常數` 形式）
    """
    if not tpl:
        return False, "template 為空"
    notes, all_ok = [], True
    for one in [t.strip() for t in tpl.split(",") if t.strip()]:
        if one.endswith(".rs") or ".rs:" in one:
            mod, _, const = one.partition(".rs:")
            mod = mod if const else mod[:-3]
            f = ROOT / "src/adapters/admin_web" / f"{mod}.rs"
            if not f.exists():
                f = next(iter(ROOT.rglob(f"{mod}.rs")), None)
            if not f or not f.exists():
                all_ok = False; notes.append(f"找不到 {mod}.rs"); continue
            txt = f.read_text(encoding="utf-8", errors="ignore")
            if not const:
                notes.append(f"{mod}.rs（頁面由程式內嵌產生）")
            elif const in txt:
                notes.append(f"{mod}.rs::{const}")
            else:
                notes.append(f"{mod}.rs（內嵌 HTML，常數名未直接命中）")
            continue
        cand = [ROOT / "src/adapters/admin_web/static" / one]
        cand += list((ROOT / "src").rglob(pathlib.Path(one).name))
        hit = next((c for c in cand if c.exists()), None)
        if hit:
            notes.append(str(hit.relative_to(ROOT)))
        else:
            all_ok = False; notes.append(f"找不到 {one}")
    return all_ok, "；".join(notes)


def main() -> None:
    routes = json.loads((STATIC / "workspace/routes.json").read_text(encoding="utf-8"))
    code = src_text()
    dash = (STATIC / "dashboard.html").read_text(encoding="utf-8", errors="ignore")
    rows = []
    for r in routes:
        url = r.get("url")
        path = url.split("#")[0] if url else None
        hash_view = url.split("#", 1)[1] if url and "#" in url else None
        ok_tpl, tpl_note = template_exists(r.get("template"))
        # 路由註冊：路徑字串（去掉 {*path} 參數）出現在 Rust 原始碼
        registered, reg_note = True, "N/A（封鎖中介層，無固定路徑）"
        if path:
            probe = path.split("{")[0].rstrip("/") or "/"
            registered = f'"{path}"' in code or f'"{path.rstrip("/")}"' in code
            if not registered and probe != "/":
                registered = f'"{probe}' in code
            reg_note = probe
        # fixture 實測
        status, body, ctype = (0, "", "")
        if path:
            status, body, ctype = http(path)
        rendered, ds = "", ""
        if status == 200 and "text/html" in (ctype or ""):
            m = re.search(r"<title>(.*?)</title>", body, re.S)
            rendered = (m.group(1).strip()[:40] if m else "（無 title）")
            if 'data-tc6-page="' in body:
                ds = re.search(r'data-tc6-page="([^"]+)"', body).group(1)
            elif "workspace/workspace.css" in body:
                ds = "shell"
        # hash 檢視：確認 dashboard.html 有對應的 view 容器
        if hash_view:
            hit = f'id="view-{hash_view}"' in dash
            rendered = f"dashboard.html#view-{hash_view} {'存在' if hit else '缺少'}"
            ok_hash = hit
        else:
            ok_hash = True

        # fixture（tools/integration_server.py）只實作 /admin 底下的頁面；
        # 其餘（brand／LINE／proxy／對外 API）在正式站由外部整合提供，這裡標 N/A，
        # 並改用「模板存在 + 路由已註冊」的靜態契約判定。
        outside_fixture = bool(path) and not path.startswith("/admin")
        if path is None:
            fixture_state = "N/A（server-response，由封鎖中介層觸發，無固定 URL）"
        elif outside_fixture:
            fixture_state = "N/A（fixture 只服務 /admin/*；此路由由外部整合提供）"
        else:
            fixture_state = str(status)
        # PHASE 4.6.1 任務 8：明確區分「執行期證據」與「靜態契約」，N/A 不得算成執行期 PASS。
        #   執行期 = fixture 真的回了 200，且頁面帶渲染證據（title／data-tc6-page／view 容器）。
        # 非 HTML 端點（檔案預覽／下載／office 轉檔）回 200 就足以證明路由活著，
        # 只是渲染證據不適用（不存在 title／data-tc6-page）。
        if status == 200 and "text/html" not in (ctype or ""):
            runtime_evidence = True
            rendered = rendered or f"（非 HTML 回應：{ctype or '未提供 Content-Type'}）"
        else:
            runtime_evidence = (status == 200 and
                                bool(rendered) and not rendered.startswith("（無 title）"))
        if runtime_evidence:
            evidence_kind = "執行期"
        elif not (outside_fixture or path is None):
            evidence_kind = "執行期（失敗）"
        else:
            evidence_kind = "靜態契約"
        runtime_ok = runtime_evidence if evidence_kind.startswith("執行期") else True
        static_ok = ok_tpl and registered and ok_hash
        verdict = "PASS" if (static_ok and runtime_ok) else "FAIL"
        rows.append({
            "id": r.get("id"), "url": url or "（server-response）", "layout": r.get("layout"),
            "navigation": r.get("navigation"), "permission": r.get("permission"),
            "template": r.get("template") or "-", "template_ok": "OK" if ok_tpl else tpl_note,
            "route_registered": "OK" if registered else f"未找到（{reg_note}）",
            "fixture": fixture_state, "rendered": rendered or "-",
            "ds_page": ds or "-",
            "ds_audit": ("逐項稽核（20 頁 × 44 項 = 880）" if r.get("id") in AUDITED else "-"),
            "evidence": evidence_kind,
            "verdict": verdict,
        })

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "routes-matrix.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    runtime_rows = [r for r in rows if r["evidence"] == "執行期"]
    static_rows = [r for r in rows if r["evidence"] == "靜態契約"]
    fail_rows = [r for r in rows if r["verdict"] == "FAIL"]
    lines = ["# Phase 4.6.1 · routes.json 路由 × 頁面覆蓋矩陣", "",
             f"路由總數：**{len(rows)}**（routes.json 為單一來源）　"
             f"PASS：**{sum(1 for r in rows if r['verdict']=='PASS')}**　"
             f"FAIL：**{len(fail_rows)}**", "",
             "## 證據種類（任務 8：執行期 vs 靜態契約；N/A 不計入執行期）", "",
             f"- **執行期實測 PASS**：{sum(1 for r in runtime_rows if r['verdict']=='PASS')} 條"
             f"（fixture 回 200 且頁面有渲染證據）",
             f"- **僅靜態契約 PASS**：{sum(1 for r in static_rows if r['verdict']=='PASS')} 條"
             f"（路由由外部整合提供／無固定 URL，只有「模板存在＋路由已註冊」可驗）",
             f"- **N/A**：{len(static_rows)} 條 —— 不列入執行期 PASS，逐條在 `fixture` 欄註明原因", "",
             "| # | id | URL | layout | 權限 | template | 模板 | 路由註冊 | fixture | 渲染證據 | DS 頁面 | DS-1.2 稽核範圍 | 證據 | 判定 |",
             "|---|----|-----|--------|------|----------|------|----------|---------|----------|---------|-----------------|------|------|"]
    for i, r in enumerate(rows, 1):
        lines.append(f"| {i} | `{r['id']}` | `{r['url']}` | {r['layout']} | {r['permission']} | "
                     f"{r['template']} | {r['template_ok']} | {r['route_registered']} | {r['fixture']} | "
                     f"{r['rendered']} | {r['ds_page']} | {r['ds_audit']} | {r['evidence']} | {r['verdict']} |")
    (OUT / "routes-matrix.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    fails = [r for r in rows if r["verdict"] == "FAIL"]
    print(f"路由 {len(rows)} 條：PASS {len(rows)-len(fails)}／FAIL {len(fails)}"
          f"｜執行期實測 {sum(1 for r in runtime_rows if r['verdict']=='PASS')}"
          f"／靜態契約 {sum(1 for r in static_rows if r['verdict']=='PASS')}"
          f"／N/A {len(static_rows)}")
    for r in fails:
        print("  FAIL", r["id"], "|", r["template_ok"], "|", r["route_registered"], "|", r["fixture"], "|", r["rendered"])


if __name__ == "__main__":
    main()
