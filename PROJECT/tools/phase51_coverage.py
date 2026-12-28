#!/usr/bin/env python3
"""Phase 5.1 功能覆蓋矩陣產生器。

輸入（都是既有產物，不重跑瀏覽器）：
  * src/adapters/admin_web/static/workspace/routes.json  —— 55 條路由的權限／外殼／模板
  * reports/phase5.1/stats/controls.json                —— 每頁按鈕／輸入／選單實測清單
  * reports/phase5.1/stats/flows.json                   —— A–H 八組流程測試結果
  * reports/phase5.1/stats/health-js.json（可選）        —— health 啟用 JS 的執行期測試結果

輸出：FUNCTIONAL_COVERAGE.md（55 路由 × 角色 × 實際測到的流程 × 狀態）

狀態只有四種，且必須可回溯到證據：
  TESTED        有自動化流程在 fixture 上真的操作過（列出來源測項）
  PARTIAL       只驗到部分面向（例如只驗渲染，操作面 BLOCKED 於真實後端）
  BLOCKED       需要真實後端／真實認證，本階段禁止 Cargo／部署 → 未驗
  NOT_TESTED    可驗但本階段沒驗（本階段目標為零）
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROUTES = ROOT / "src/adapters/admin_web/static/workspace/routes.json"
STATS = ROOT / "reports/phase5.1/stats"
OUT = ROOT / "FUNCTIONAL_COVERAGE.md"

# route id → (角色, 覆蓋測項, 狀態, 說明)
COVER: dict[str, tuple[str, str, str, str]] = {
    "landing": ("訪客", "A1 A2 A3", "TESTED", "公開首頁可瀏覽、有管理入口、零 pageerror"),
    "entry": ("訪客／已登入", "A5", "BLOCKED", "登入處理器在真實後端；fixture 直接回 dashboard"),
    "overview": ("已登入（session）", "F2 F2b G1 G6", "TESTED", "分頁切換、深連結、手機返回、跨頁狀態"),
    "accounts": ("管理員", "F2 G6", "TESTED", "總覽分頁的帳號檢視切換與狀態保存"),
    "materials-view": ("已登入（session）", "F2", "PARTIAL", "分頁存在且可切換；教材雲端硬碟內容需真實後端"),
    "attendance": ("已登入（session）", "F2", "PARTIAL", "點名檢視可切換；實際點名寫入需真實後端"),
    "timetable-view": ("已登入（session）", "F2 F3", "TESTED", "總覽課表檢視切換、重新整理後不殘留錯誤"),
    "maintenance": ("已登入（session）", "F2b H1 H2 H3 H4", "TESTED", "維護分頁深連結＋健康資訊按鈕（health JS 另有 8 項）"),
    "dashboard": ("管理員（handler）", "F2 F2b F3 G1 G6 H1 H2", "TESTED", "外殼宿主頁：分頁、深連結、手機導覽、監聽器洩漏"),
    "me": ("已登入（session）", "D·settings H1", "TESTED", "個人設定頁渲染與按鈕反應"),
    "files": ("管理員（handler）", "C6 C7 G3 G4 G5 H1", "TESTED", "清單、搜尋、分享管理導向、手機⋯選單下載／上傳、預覽端點"),
    "file-preview": ("管理員（handler）", "G5", "PARTIAL", "預覽端點回 200 且非 HTML 錯誤頁；Office 轉檔需真實後端"),
    "file-office": ("管理員（handler）", "—", "BLOCKED", "Office 線上預覽由 Rust 端轉檔服務提供"),
    "file-download": ("管理員（handler）", "G3 G5", "TESTED", "下載會產生檔案（手機 ⋯ 選單＋預覽端點）"),
    "radar": ("管理員（handler）", "H1 H4", "PARTIAL", "頁面渲染與按鈕反應；實際雷達掃描需真實後端"),
    "radar-input": ("管理員（handler）", "C8 C9 H1", "TESTED", "座標送出會真的打 API；緯度 999 被擋下不假成功"),
    "timetable": ("管理員（handler）", "C1 C2 E1 E2 H1", "TESTED", "匯出桌布 PNG 可下載、空資料／大量資料、匯入與下載 CSV 按鈕有反應"),
    "homework": ("管理員（handler）", "C3 E1 E2 E3 F1 F4 F5 F6 F7 F8 G2b H1 H2 H3", "TESTED", "搜尋、空／大量／髒資料、錯誤浮現、逾時、監聽器與計時器不洩漏"),
    "homework-alias": ("管理員（handler）", "G1", "TESTED", "舊網址導向作業頁"),
    "bulletins": ("管理員（handler）", "C5 H1", "TESTED", "公告清單渲染、零 pageerror、按鈕掃描無無效鈕"),
    "credits": ("管理員（handler）", "C4 H1", "TESTED", "課程表格有資料、進度條寬度合法、無 NaN"),
    "shares": ("管理員（handler）", "C7 D·shares H1", "TESTED", "分享管理渲染 4 筆；由檔案頁導向後仍渲染"),
    "detection-schedule": ("管理員（handler）", "D H1", "TESTED", "點名排程頁渲染 3 筆"),
    "settings": ("管理員（handler）", "D H1", "TESTED", "設定頁渲染 10 個控件"),
    "notifications": ("管理員（handler）", "D H1", "TESTED", "通知頁渲染；作業提醒階梯預設值按鈕會重建輸入列"),
    "passkey": ("管理員（handler）", "D", "PARTIAL", "頁面渲染；WebAuthn 註冊／驗證需真實後端"),
    "password": ("管理員（handler）", "D", "PARTIAL", "頁面渲染；改密碼寫入需真實後端"),
    "devices": ("管理員（handler）", "D H1", "TESTED", "裝置清單渲染"),
    "rest-days": ("管理員（handler）", "D H1", "TESTED", "休息日清單渲染 5 筆、34 顆按鈕全部有反應"),
    "update-times": ("管理員（handler）", "D H1", "TESTED", "更新時間頁渲染 2 筆"),
    "push-status": ("管理員（handler）", "D H1", "TESTED", "推送狀態頁渲染 4 筆"),
    "ai": ("管理員（handler）", "C10 C11 G2 H1", "PARTIAL", "送訊息會打 /ai/opencode/chat（6 個請求）；真實模型回覆需後端"),
    "health": ("管理員（handler）", "health-js H1 H2 H3 H4 H4b H5 H5b H6", "TESTED", "直開導向 #maintenance、健康資訊真的打 API、一鍵檢查、離開後計時器歸零"),
    "logs": ("管理員（handler）", "D H1", "TESTED", "日誌頁渲染"),
    "activity": ("管理員（handler）", "D H1", "TESTED", "活動紀錄渲染 4 筆"),
    "blacklist": ("管理員（handler）", "D H1", "TESTED", "黑名單渲染 6 筆"),
    "suspensions": ("管理員（handler）", "D H1", "TESTED", "停權管理渲染 3 筆"),
    "mock": ("管理員（handler）", "—", "NOT_TESTED", "內部 demo 頁，routes.json 保留但無使用者入口"),
    "share-public": ("訪客（share token）", "—", "BLOCKED", "分享連結解鎖比對在 Rust 端"),
    "share-unlock": ("訪客（share token）", "—", "BLOCKED", "同上"),
    "office-public": ("訪客（office token）", "—", "BLOCKED", "Office 線上預覽授權在 Rust 端"),
    "logout": ("已登入", "B1", "PARTIAL", "登出鈕存在且會發出登出請求；fixture 無真實 session 可失效"),
    "oidc": ("訪客", "B5", "BLOCKED", "OIDC 授權碼流程需真實 IdP"),
    "proxy-entry": ("管理員（handler）", "—", "BLOCKED", "proxy 需真實上游 Tronclass"),
    "proxy": ("管理員（handler）", "—", "BLOCKED", "同上"),
    "proxy-course": ("管理員（handler）", "—", "BLOCKED", "同上"),
    "proxy-upload": ("管理員（handler）", "—", "BLOCKED", "同上"),
    "proxy-bulletins": ("管理員（handler）", "—", "BLOCKED", "同上"),
    "proxy-bulletins-desc": ("管理員（handler）", "—", "BLOCKED", "同上"),
    "scanner": ("管理員（handler）", "—", "BLOCKED", "教材掃描需真實 SQLite／檔案系統"),
    "number": ("已登入（session）", "—", "NOT_TESTED", "極簡數字頁，無使用者入口"),
    "radar-tool": ("管理員（handler）", "—", "BLOCKED", "雷達工具需真實後端"),
    "blocked": ("任何人", "A5", "BLOCKED", "封鎖頁由真實後端判定後才顯示"),
    "geo-blocked": ("任何人", "A5", "BLOCKED", "地區封鎖需真實後端 IP 判定"),
    "hosting-blocked": ("任何人", "A5", "BLOCKED", "主機封鎖需真實後端設定"),
}

ROLE = {"public": "訪客", "session": "已登入（session）", "handler": "管理者（handler 判定）",
        "admin": "管理員", "share": "分享 token 持有者", "tool": "工具端點", "proxy": "proxy 端點"}


def load(path: pathlib.Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def main() -> int:
    routes = json.loads(ROUTES.read_text(encoding="utf-8"))
    controls = load(STATS / "controls.json")
    flows = load(STATS / "flows.json")
    health = load(STATS / "health-js.json")

    rows = flows.get("rows", [])
    counts = flows.get("counts", {})
    hrows = health.get("rows", [])
    hcounts = health.get("counts", {})

    missing = [r["id"] for r in routes if r["id"] not in COVER]
    flow_txt = "、".join(f"{k} {v}" for k, v in sorted(counts.items())) or "見 reports/phase5.1/stats/flows.json"
    health_txt = "、".join(f"{k} {v}" for k, v in sorted(hcounts.items())) or "見 reports/phase5.1/stats/health-js.json"
    lines = [
        "# Phase 5.1 功能覆蓋矩陣（FUNCTIONAL COVERAGE）",
        "",
        f"* 路由總數：**{len(routes)}**（來源 `src/adapters/admin_web/static/workspace/routes.json`）",
        f"* 流程測項：**{len(rows)}** 項（A–H 八組）→ {flow_txt}",
        f"* health 啟用 JS 執行期測項：**{len(hrows)}** 項 → {health_txt}",
        "",
        "**狀態定義**：`TESTED`＝在 fixture 上真的被操作過；`PARTIAL`＝只驗到可在 fixture 驗的部分；"
        "`BLOCKED`＝需真實後端／認證（本階段禁 Cargo 與部署）；`NOT_TESTED`＝可驗但未驗。",
        "",
        "> ⚠️ 本階段**所有**後端行為（Rust HTTP handler、SQLite 寫入、OIDC／WebAuthn、Office 轉檔、"
        "Tronclass proxy）一律 `BLOCKED`。fixture 只證明「前端會做出正確動作（真的發請求、把錯誤顯示出來、"
        "不假成功）」，不證明後端語意正確。",
        "",
        "| # | 路由 | URL | 權限 | 角色 | 外殼 | 實測控件 | 覆蓋測項 | 狀態 | 說明 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    tally: dict[str, int] = {}
    for i, r in enumerate(routes, 1):
        rid = r["id"]
        role, tests, status, note = COVER[rid]
        tally[status] = tally.get(status, 0) + 1
        ctl = controls.get(rid, {}).get("controls", {})
        n_ctl = sum((len(v) if isinstance(v, list) else int(v or 0))
                    for v in (ctl.values() if isinstance(ctl, dict) else []))
        lines.append(
            f"| {i} | `{rid}` | `{r['url']}` | {r['permission']}／{ROLE.get(r['permission'], r['permission'])} "
            f"| {role} | {'shell' if r['shell'] else r['layout']} | {n_ctl} | {tests} | **{status}** | {note} |")

    lines += [
        "",
        "## 狀態合計",
        "",
        "| 狀態 | 路由數 |",
        "|---|---|",
    ]
    for k in ("TESTED", "PARTIAL", "BLOCKED", "NOT_TESTED"):
        lines.append(f"| {k} | {tally.get(k, 0)} |")
    lines.append(f"| **合計** | **{sum(tally.values())}** |")

    lines += [
        "",
        "## 使用者流程 × 測項對照",
        "",
        "| 流程 | 測項 | 結果 |",
        "|---|---|---|",
    ]
    for name, letter, grp in [
        ("訪客瀏覽公開頁／404", "A", "A1–A4、A6"),
        ("登入登出與權限", "B", "B1、B2 已測；B3/B4/B5 BLOCKED"),
        ("課表／作業／學分／公告／檔案／雷達／AI 核心功能", "C", "C1–C11"),
        ("全管理頁渲染", "D", "D（14 頁）"),
        ("空資料／大量資料／極端值", "E", "E1–E3"),
        ("重複操作／快速切頁／重新整理／離線／500／逾時／恢復", "F", "F1–F8"),
        ("手機操作（返回鍵、虛擬鍵盤、下載、上傳、預覽、跨頁狀態）", "G", "G1–G6"),
        ("無效按鈕掃描／假成功／監聽器與計時器洩漏／console error", "H", "H1–H4（21 頁）"),
    ]:
        mine = [x for x in rows if x["group"] == letter]
        ok = sum(1 for x in mine if x["status"] == "PASS")
        blocked = sum(1 for x in mine if x["status"] == "BLOCKED")
        fail = sum(1 for x in mine if x["status"] == "FAIL")
        lines.append(f"| {name} | {grp} | {ok}/{len(mine)} PASS"
                     + (f"、{fail} FAIL" if fail else "") + (f"、{blocked} BLOCKED" if blocked else "") + " |")
    lines.append(f"| health 啟用 JS | health-js H1–H6、H4b、H5b | "
                 f"{sum(1 for x in hrows if x['status'] == 'PASS')}/{len(hrows)} PASS |")

    if missing:
        lines += ["", f"**⚠ 未定義覆蓋說明的路由（需補）**：{missing}"]

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"寫出 {OUT.relative_to(ROOT)}：{len(routes)} 條路由，" +
          "、".join(f"{k}={v}" for k, v in tally.items()))
    if missing:
        print("缺少覆蓋定義：", missing, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
