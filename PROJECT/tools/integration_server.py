#!/usr/bin/env python3
"""integration_server.py — Phase 2.3 整合測試用的 fixture 伺服器。

和 Phase 2.1／2.2 的 `preview_server.py` 不同：那一個用的是「縮小版宿主」，
這一個用的是**正式的 dashboard.html**（3,883 行）、正式的 `switchView()`、正式的
`navigation.js` 與正式的靜態資產，只把後端 API 換成假資料。

做法
----
* `/admin`、`/admin/dashboard`：直接讀 `src/adapters/admin_web/static/dashboard.html`，
  套用與 `pages.rs::inject_theme()` **等價的子集**注入（見 `server_inject()`），
  並依 `html_page_response()` 的規則，用實際送出的 HTML 內容算出 inline
  script／style 的 sha256，組成同一條正式 CSP。
* `/admin/detection-schedule`：同上，來源是 `static/detection_schedule.html`。
* `/admin/static/**`：直接映射到真實的 `src/adapters/admin_web/static/**`。
* `/admin/api/**`：假資料。**每個回應都帶 `"_fixture": true`**，並在伺服器端 log
  一次「哪些端點被呼叫」，方便確認測試沒有偷偷依賴真實後端。
* 其他 `/admin/<page>`：回一個標記頁（`#standalone-page`），用來斷言
  「這個連結**離開**了 App Shell，走的是整頁流程」。

用法：
    python3 tools/integration_server.py --port 8790
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright/browsers \
      python3 tools/integration_acceptance.py
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
from urllib.parse import parse_qs, urlparse
import mimetypes
import pathlib
import re
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

REPO = pathlib.Path(__file__).resolve().parent.parent
STATIC = REPO / "src/adapters/admin_web/static"
MOD_RS = REPO / "src/adapters/admin_web/mod.rs"

# ── 正式 CSP（與 mod.rs::format_csp 同一條；只把 {script_extra} 換成實際 hash）────

CSP_TEMPLATE = None
_match = re.search(r'"(default-src \'self\'; [^"]*)"', MOD_RS.read_text(encoding="utf-8"))
if _match:
    CSP_TEMPLATE = _match.group(1)


def csp_for(html: str) -> str:
    """照 html_page_response() 的規則，為實際送出的 HTML 算 inline sha256。"""
    assert CSP_TEMPLATE, "找不到正式 CSP 字串"
    script_hashes = [
        "'sha256-" + base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode() + "'"
        for body in re.findall(r"<script\b(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    ]
    style_hashes = [
        "'sha256-" + base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode() + "'"
        for body in re.findall(r"<style\b[^>]*>(.*?)</style>", html, re.S)
    ]
    return (
        CSP_TEMPLATE
        .replace("{script_extra}", (" " + " ".join(script_hashes)) if script_hashes else "")
        .replace("{style_extra}", (" " + " ".join(style_hashes)) if style_hashes else "")
        .replace("{style_attr}", "'unsafe-inline'")
    )


# ── 伺服器端注入（pages.rs::inject_theme 的等價子集）─────────────────────────
#
# 只注入「外殼正確運作所必需」的資產；其餘（web-push／live-events／client-log…）
# 由 dashboard.html 自己的 <script src> 載入，仍然是真的檔案。
# 為了避免 TT 在 default policy 建立前就被觸發，trusted-types-init.js 排最前面。

HEAD_INJECT = (
    '<link rel="stylesheet" href="/admin/static/theme.css">'
    '<script src="/admin/static/js/dompurify.min.js"></script>'
    '<script src="/admin/static/js/trusted-types-init.js"></script>'
    '<script src="/admin/static/app-settings.js"></script>'
)
TAIL_INJECT = (
    '<link rel="stylesheet" href="/admin/static/workspace/workspace.css">'
    '<script defer src="/admin/static/workspace/navigation.js"></script>'
)


LEGACY_TT_RE = re.compile(
    r"<!-- DASHBOARD_TIMETABLE_STANDALONE_REDIRECT_MOBILE_FIX_V1_START -->.*?"
    r"<!-- DASHBOARD_TIMETABLE_STANDALONE_REDIRECT_MOBILE_FIX_V1_END -->",
    re.S,
)


def server_inject(html: str, *, route_id: str | None, legacy_off: bool = False) -> str:
    """模擬 pages.rs 的伺服器端注入（auth_attrs + inject_theme）。

    `legacy_off=True` 會把 dashboard 內嵌的課表 legacy capture handler
    （`dashboardTimetableStandaloneRedirectMobileFixV1`）整段抽掉，其他資產
    完全相同。這是**事件順序**的判別測試：這顆 handler 在 `<head>` 內以 inline
    script 註冊，永遠比 defer 的 navigation.js / timetable.js 先跑；把它抽掉就等於
    「換另一個 owner 先跑」，用來驗證課表分頁的結果不取決於誰先註冊。

    （先前用 `nav=first` 把 navigation.js 改成 head 內同步載入，是錯的做法：
    控制器在 `document.body` 還不存在的時候 boot，catalog 永遠是空的，
    整個模式其實是「控制器沒啟動」，比較出來的差異沒有意義。）
    """
    # 正式站由 pages.rs::auth_attrs 在 <html> 注入 tron-auth-ok／dash-auth-ok；
    # fixture 站必須一致，否則 legacy 頁的 visibility 閘門會讓內容整頁隱形（4.5 發現）。
    attrs = 'class="tron-auth-ok dash-auth-ok" data-auth="ok" data-admin="1" data-tc6-shell'
    if route_id:
        attrs += f' data-workspace-route="{route_id}"'
    html = re.sub(r"<html\b[^>]*>", f"<html lang=\"zh-Hant\" {attrs}>", html, count=1)
    html = html.replace("tron-auth-pending", "tron-auth-ok dash-auth-ok")

    if "/admin/static/js/trusted-types-init.js" not in html:
        html = html.replace("<head>", "<head>" + HEAD_INJECT, 1)

    # SHELL_LEGACY_TT_OFF_V1：必須是 <head> 的第一個 script（dashboard 的 legacy handler
    # 就在 <head> 內，插在 </head> 前會太晚）。
    if "/admin/static/workspace/navigation-boot.js" not in html:
        html = html.replace("<head>",
                            '<head><script src="/admin/static/workspace/navigation-boot.js"></script>', 1)

    if "/admin/static/workspace/workspace.css" not in html:
        html = html.replace("</head>", TAIL_INJECT + "</head>", 1)

    if legacy_off:
        html = LEGACY_TT_RE.sub("", html, count=1)
    return html


# ── 假資料 ────────────────────────────────────────────────────────────────

AI_ABORTED = {"flag": False}
# PHASE4.3：讓 /chat/status 能走到「完成」狀態（原本永遠 running，測不到正常完成）。
# 前 2 次輪詢回 running（可測串流與停止），第 3 次起回 done＋一份含 Markdown、
# 清單、行內程式與圍籬程式碼的制式回覆。
AI_POLLS = {"n": 0}
# 0＝永遠 running（其他測試腳本依賴這個預設：取消一定發生在生成中）。
# 由 /__fixture/ai-done?after=N 打開，讓 Phase 4.3 稽核能測到「正常完成」。
AI_DONE = {"after": 0}

# PHASE4.4：壓力情境（滿資料／空資料）。由 /__fixture/stress?page=&mode= 切換，
# 預設關閉，不影響其他階段的測試。
STRESS = {"page": "", "mode": ""}
LONG_COURSE = ("[FIXTURE] 跨領域專題：資料驅動的校園永續治理與智慧能源管理實務（含企業實習與成果發表）")


def _stress_timetable(mode: str):
    base = {"ok": True, "week": {"start": 1767139200, "days": 5}, "templates": [],
            "settings": {"periods": 8}}
    if mode == "empty":
        base["entries"] = []
        return base
    names = ["[FIXTURE] 演算法", "[FIXTURE] 資料庫系統", LONG_COURSE, "[FIXTURE] 作業系統",
             "[FIXTURE] 計算機網路", "[FIXTURE] 專題實作", "[FIXTURE] 線性代數",
             "[FIXTURE] 通識：邏輯與思辨"]
    entries, n = [], 0
    for day in range(1, 6):
        for period in range(1, 9, 2):
            if (day + period) % 7 == 0:
                continue
            n += 1
            entries.append({"id": f"s{n}", "course_code": f"CS{200 + n}",
                            "course_name": names[n % len(names)],
                            "weekday": day, "period_start": period, "period_end": period + 1,
                            "start_time": f"{8 + period:02d}:10", "end_time": f"{9 + period:02d}:00",
                            "classroom": f"{(chr(65 + n % 5))}{100 + n}", "teacher": f"[FIXTURE] 教師{n % 4}"})
    base["entries"] = entries
    return base


def _stress_homework(mode: str):
    import datetime as _dt
    now = 1798387794
    if mode == "empty":
        return {"_fixture": True, "account_id": "demo-account", "user_name": "[FIXTURE] 示範帳號 A",
                "iclass_base": "https://iclass.example.edu", "stale": False, "fetched_at": now,
                "user_completed": [], "items": []}
    items = []
    titles = ["[FIXTURE] 作業：二元樹走訪與复杂度分析", "[FIXTURE] 小考：圖論複雜度",
              "[FIXTURE] 期末專題提案：資料驅動的校園永續治理與智慧能源管理（含企業實習計畫書）",
              "[FIXTURE] 作業：SQL 查詢優化", "[FIXTURE] 閱讀心得：分散式系統"]
    for i in range(24):
        due = now + (i - 6) * 86400 * 2
        iso = _dt.datetime.fromtimestamp(due, _dt.timezone(_dt.timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M:%S+08:00")
        items.append({"id": f"hw-s{i}", "item_type": "homework" if i % 3 else "quiz",
                      "title": titles[i % len(titles)], "course_name": f"[FIXTURE] 課程{i % 6}",
                      "course_code": f"CS{300 + i % 6}", "due_at": iso, "deadline": iso, "end_time": iso,
                      "name": titles[i % len(titles)], "submitted": i % 4 == 0,
                      "url": f"https://iclass.example.edu/hw-s{i}"})
    return {"_fixture": True, "account_id": "demo-account", "user_name": "[FIXTURE] 示範帳號 A",
            "iclass_base": "https://iclass.example.edu", "stale": False, "fetched_at": now,
            "user_completed": ["hw-s0", "hw-s4"], "items": items}


def _stress_bulletins(mode: str):
    if mode == "empty":
        return {"is_admin": True, "items": []}
    long_paras = "".join(
        f"<p>[FIXTURE] 第 {i + 1} 段：本學期期末考週的注意事項包含考試時間、地點、攜帶物品、"
        f"遲到與補考規定，以及與課程相關的實作成果繳交方式。請務必於期限內完成。</p>" for i in range(12))
    items = []
    for i in range(10):
        items.append({"id": f"bl-s{i}",
                      "title": ("[FIXTURE] 期末考週公告（含各系所考試時程、教室異動、防疫措施與補考申請流程說明）"
                                if i == 0 else f"[FIXTURE] 公告 {i + 1}"),
                      "course_name": f"[FIXTURE] 課程{i % 5}",
                      "publish_time": 1767139200 - i * 86400,
                      "content": long_paras if i == 0 else "<p>[FIXTURE] 一般公告內容。</p>",
                      "read": i % 3 == 0, "pinned": i == 0, "attachments": []})
    return {"is_admin": True, "items": items}


def _stress_credits(mode: str):
    if mode == "empty":
        return {"account_id": "demo-account", "fetched_at": 1767225600,
                "report": {"student": {"dept": "資訊工程學系", "name": "[FIXTURE] 示範帳號 A", "student_id": "F0000000"},
                           "graduation": {"audit_year": 114, "required_total": 128, "elective_total": 32,
                                          "ge_total": 32, "pe_total": 4, "defense_total": 0},
                           "earned_total": 0, "required_courses": [], "ge_domains": [],
                           "courses": [], "gpa": None, "semesters": []}}
    courses = []
    for i in range(30):
        courses.append({"course_code": f"CS{100 + i}", "name": f"[FIXTURE] 課程{i + 1}（含實作）",
                        "credits": 3 if i % 4 else 2, "yr": "113" if i < 20 else "114",
                        "sem": "1" if i % 2 else "2", "grade_value": 70 + (i * 3) % 30,
                        "passed": i % 7 != 0, "category": ["必修", "本系選修", "自由選修", "通識"][i % 4]})
    return {"account_id": "demo-account", "fetched_at": 1767225600,
            "report": {"student": {"dept": "資訊工程學系", "name": "[FIXTURE] 示範帳號 A", "student_id": "F0000000"},
                       "graduation": {"audit_year": 114, "required_total": 128, "elective_total": 32,
                                      "ge_total": 32, "pe_total": 4, "defense_total": 0},
                       "earned_total": 96, "required_courses": [
                           {"course_code": f"CS{100 + i}", "name": f"[FIXTURE] 必修課程{i + 1}",
                            "credits": 3, "category": "必修", "passed": i % 2 == 0} for i in range(8)],
                       "ge_domains": [{"name": n, "need": 2, "done": d}
                                      for n, d in (("人文", 2), ("社會", 1), ("自然", 0), ("藝術", 2))],
                       "courses": courses, "gpa": 3.62, "semesters": ["113-1", "113-2", "114-1"]}}


STRESS_BUILDERS = {"timetable": _stress_timetable, "homework": _stress_homework,
                   "bulletins": _stress_bulletins, "credits": _stress_credits}
FIXTURE_AI_REPLY = (
    "## 摘要\n"
    "這是 fixture 的完成回覆，用來驗證 **Markdown**、`inline code` 與清單排版。\n\n"
    "1. 先確認外框高度與輸入框位置\n"
    "2. 再檢查程式碼區塊在長文字下的換行\n\n"
    "```js\nconsole.log('phase4.3');\n```\n\n"
    "> 提醒：這段文字由 integration_server fixture 提供。"
)

FIXTURE_STATUS = {
    "_fixture": True,
    "current_account_id": "demo-account",
    "default_poll_interval_secs": 10,
    "accounts": [
        {"account_id": "demo-account", "user_name": "[FIXTURE] 示範帳號 A",
         "display_name": "[FIXTURE] 示範帳號 A", "school": "示範大學"},
        {"account_id": "demo-account-b", "user_name": "[FIXTURE] 示範帳號 B",
         "display_name": "[FIXTURE] 示範帳號 B", "school": "示範大學"},
    ],
    "attendance": [],
    "history": [],
    "health": {"ok": True, "message": "[FIXTURE]"},
    # 個人設定／通知設定／裝置管理的管理員卡片靠這個旗標顯示
    "is_admin": True,
    "settings": {"pen_test_whitelist": ["[FIXTURE] 10.0.0.1"]},
}

FIXTURE_CREDITS = {
    "account_id": "demo-account",
    "fetched_at": 1767225600,
    "report": {
        "student": {"dept": "資訊工程學系", "name": "[FIXTURE] 示範帳號 A", "student_id": "F0000000"},
        "graduation": {
            "audit_year": 114,
            "required_total": 128,
            "elective_total": 32,
            "ge_total": 32,
            "pe_total": 4,
            "defense_total": 0,
        },
        "earned_total": 61,
        "required_courses": [
            {"course_code": "CS101", "name": "[FIXTURE] 程式設計", "credits": 3, "category": "必修"},
            {"course_code": "CS201", "name": "[FIXTURE] 資料結構", "credits": 3, "category": "必修", "passed": True},
        ],
        "ge_domains": [
            {"name": "人文", "need": 2, "done": 1},
            {"name": "社會", "need": 2, "done": 0},
        ],
        "courses": [
            {"course_code": "CS101", "name": "[FIXTURE] 程式設計", "credits": 3, "yr": "113", "sem": "1",
             "grade_value": 88, "passed": True, "category": "必修"},
            {"course_code": "CS201", "name": "[FIXTURE] 資料結構", "credits": 3, "yr": "113", "sem": "2",
             "grade_value": 76, "passed": True, "category": "必修"},
            {"course_code": "GE101", "name": "[FIXTURE] 人文通識", "credits": 2, "yr": "114", "sem": "1",
             "grade_value": 91, "passed": True, "category": "通識"},
            {"course_code": "CS301", "name": "[FIXTURE] 演算法", "credits": 3, "yr": "114", "sem": "1",
             "grade_value": None, "passed": False, "category": "必修"},
        ],
    },
}

# ── Phase 4.2.1：雷達 fixture 補齊（欄位形狀與 radar.js／radar-input.js 的渲染一致）──
# 之前只有 id／username／at／event，缺 providers、config 的座標與精度欄位、summary、
# accounts[].last、history[].timestamp／rollcall_id… → 學校選單空白、送出者空白、
# 手機紀錄列出現 #undefined。這裡只補測試資料，不動任何業務邏輯。
FIXTURE_RADAR = {
    "_fixture": True,
    "ok": True,
    "monitoring": True,
    "providers": ["[FIXTURE] 台灣科技大學", "[FIXTURE] 台北商業大學"],
    "provider": "[FIXTURE] 台灣科技大學",
    "summary": {
        "total": 12, "success": 9, "failed": 3, "days": 90,
        "last_success_at": 1767223800,
        "scanned": 40, "scanned_since": 1764545400,
    },
    "accounts": [
        {"account_id": "demo-account-a", "status": "ok",
         "last": {"user_name": "[FIXTURE] 王小明", "success": True,
                  "course_name": "[FIXTURE] 演算法", "timestamp": 1767223800,
                  "result": "座標 (25.037300, 121.431500)"}},
        {"account_id": "demo-account-b", "status": "ok",
         "last": {"user_name": "[FIXTURE] 陳美玲", "success": False,
                  "course_name": "[FIXTURE] 資料結構", "timestamp": 1767222000,
                  "result": "所有座標均失敗（嘗試 3 個座標，最後距離 42.17m）"}},
        {"account_id": "demo-account-c", "status": "ok", "last": None},
    ],
    "history": [
        {"timestamp": 1767223800, "course_name": "[FIXTURE] 演算法",
         "user_name": "[FIXTURE] 王小明", "account_id": "demo-account-a",
         "rollcall_id": 4821, "success": True,
         "result": "座標 (25.037300, 121.431500)"},
        {"timestamp": 1767222000, "course_name": "[FIXTURE] 資料結構",
         "user_name": "[FIXTURE] 陳美玲", "account_id": "demo-account-b",
         "rollcall_id": 4820, "success": False,
         "result": "所有座標均失敗（嘗試 3 個座標，最後距離 42.17m）"},
        {"timestamp": 1767139200, "course_name": "[FIXTURE] 作業系統",
         "user_name": "[FIXTURE] 王小明", "account_id": "demo-account-a",
         "rollcall_id": 4815, "success": True,
         "result": "座標 (25.033000, 121.565400)"},
    ],
    "auto_recover": {"enabled": True, "last_run": 1767139000},
    "config": {
        "lat": 25.0330, "lon": 121.5654, "radius": 120,
        "coords": [[25.0373, 121.4315], [25.0330, 121.5654]],
        "effective_coords": [[25.0373, 121.4315], [25.0330, 121.5654]],
        "source": "panel", "accuracy": 30, "altitude": 12, "max_coords": 20,
        "device_location": [25.0330, 121.5654], "device_label": "[FIXTURE] 手機定位",
        "use_device_location": False, "updated_at": 1767220000,
    },
}
FIXTURE_RADAR_INPUT = {
    "_fixture": True,
    "ok": True,
    "provider": "[FIXTURE] 台灣科技大學",
    "providers": ["[FIXTURE] 台灣科技大學", "[FIXTURE] 台北商業大學"],
    "lat": 25.0373, "lon": 121.4315,
    "source": "config.toml",
    "known_coords": [[25.0373, 121.4315]],
    "effective_coords": [[25.0373, 121.4315]],
    "live": [
        {"rollcall_id": 4821, "course_name": "[FIXTURE] 演算法",
         "pending_count": 3, "total_count": 48, "completed_count": 45,
         "expires_in_secs": 96,
         "submitted_point": {"latitude": 25.0373, "longitude": 121.4315,
                             "from_device": False},
         "last_error": None},
        {"rollcall_id": 4822, "course_name": "[FIXTURE] 資料結構",
         "pending_count": 1, "total_count": 55, "completed_count": 54,
         "expires_in_secs": 42,
         "submitted_point": None,
         "last_error": "上一次送出逾時：等待回應 12 秒"},
    ],
    "history": [
        {"timestamp": 1767223800, "course_name": "[FIXTURE] 演算法",
         "rollcall_id": 4821, "latitude": 25.0373, "longitude": 121.4315,
         "from_device": False, "delivered_count": 3, "added_to_panel": True,
         "note": "[FIXTURE] 3 個帳號已送出"},
        {"timestamp": 1767220000, "course_name": "[FIXTURE] 作業系統",
         "rollcall_id": 4815, "latitude": 25.0330, "longitude": 121.5654,
         "from_device": True, "delivered_count": 2, "added_to_panel": False,
         "note": None},
    ],
}
# ── Phase 4.3：AI 助理 fixture ────────────────────────────────────────────
# 讓 /admin/ai 有「模型清單＋對話歷史＋含 Markdown／程式碼區塊的回覆」可看，
# 這樣視覺驗收與「歷史紀錄載入」都能在 fixture 上跑。只補測試資料，不動 API 契約。
FIXTURE_AI_MODELS = ["nvidia/nemotron-3-super-120b-a12b", "nvidia/llama-3.3-70b-instruct", "nvidia/deepseek-r1"]
FIXTURE_AI_SESSIONS = [
    {"id": "sess-fixture-1", "title": "[FIXTURE] 重構 radar.js 的輪詢", "updated": 1767223800},
    {"id": "sess-fixture-2", "title": "[FIXTURE] 為什麼手機版輸入框會被遮住", "updated": 1767210000},
    {"id": "sess-fixture-3", "title": "[FIXTURE] 產生 Phase 4.3 驗收清單", "updated": 1767139200},
]
FIXTURE_AI_MESSAGES = [
    {"role": "user", "content": "幫我看一下 radar 頁的輪詢為什麼會讓清單閃爍，順便給我要改的 CSS。"},
    {"role": "assistant", "content": """## 原因

宿主 `theme.css` 對 `.card`／`.stat`／`.item` 套了進場動畫：

```css
.view.active,.panel,.stat,.card,.item{
  animation:v47-fadeUp .35s cubic-bezier(.4,0,.2,1) both
}
```

頁面每 60 秒輪詢重繪時會重建節點，等於每次重繪都重播一次淡入，看起來就是閃爍。

## 建議修法

1. 只讓「卡片」保留進場，清單項目改為靜態。
2. 不要在輪詢時重建整份 DOM，改成原地更新文字。

```css
[data-tc6-page="radar"] .item,
[data-tc6-page="radar"] .stat{ animation:none }
```

> 提醒：`prefers-reduced-motion` 下本來就會停用動畫，這個修法只是把同一件事套用到一般情況。

需要的話，我可以接著把 `radar-input` 的即時倒數也一起收拾。"""},
]

FIXTURE_TIMETABLE = {
    "account_id": "demo-account",
    "entries": [
        {"course_code": "CS301", "course_name": "[FIXTURE] 演算法",
         "weekday": 1, "start_time": "09:10", "end_time": "12:00"},
    ],
}

FIXTURE_UPDATE_TIMES = {
    "_fixture": True,
    "is_admin": True,
    "is_viewer": False,
    "server_time": 1767225600,
    "started_at": 1767139200,
    "poll_pause_reason": None,
    "schedulers": [
        {"key": "poll", "label": "[FIXTURE] 自動輪詢", "interval_secs": 600, "last_ok_at": 1767225000,
         "last_error": None, "hint": "已暫停：休息日"},
        {"key": "homework", "label": "[FIXTURE] 作業清單", "interval_secs": 1800, "last_ok_at": 1767222000},
        {"key": "timetable", "label": "[FIXTURE] 課表同步", "interval_secs": 3600, "last_ok_at": 1767218400},
    ],
    "accounts": [
        {"account_id": "demo-account", "label": "[FIXTURE] 示範帳號 A",
         "schedulers": [{"key": "poll", "interval_secs": 600, "last_ok_at": 1767225000}]},
    ],
}

FIXTURE_REST_DAYS = {
    "_fixture": True,
    "today": "2026-12-26",
    "can_edit": True,
    "next_working_day": "2026-12-28",
    "days": [["2026-12-25", "holiday", "行憲紀念日"]],
    "breaks": [{"name": "[FIXTURE] 寒假", "start": "2027-01-19", "end": "2027-02-20", "days": 33}],
    "holidays": [{"date": "2026-12-25", "name": "行憲紀念日"}],
    "overrides": {"workdays": [], "extra": []},
    "server_time": "2026-12-26T09:00:00+08:00",
}

FIXTURE_DEVICES = {
    "_fixture": True,
    "server": {"now": 1767225600},
    "sessions": [
        {"id": "sess-1", "current": True, "browser": "[FIXTURE] Chrome", "os": "macOS",
         "ip": "203.0.113.10", "created_at": 1767139200, "last_seen_at": 1767225000,
         "refresh_expires_at": 1767829800, "access_expired": False, "is_viewer": False},
        {"id": "sess-2", "current": False, "browser": "[FIXTURE] Safari", "os": "iPadOS",
         "ip": "203.0.113.11", "created_at": 1767052800, "last_seen_at": 1767200000,
         "refresh_expires_at": 1767743400, "access_expired": False, "is_viewer": False},
    ],
}

FIXTURE_NOTIFY_PREFS = {
    "_fixture": True,
    "account_id": "demo-account",
    "channels": {
        "discord": {"available": True, "preferences": [
            {"key": "assignment", "label": "作業新發布", "enabled": True},
            {"key": "bulletin", "label": "學校公告", "enabled": False},
        ]},
        "push": {"available": True, "preferences": [
            {"key": "assignment", "label": "作業新發布", "enabled": True},
        ]},
    },
}

FIXTURE_BULLETINS = {
    "is_admin": True,
    "items": [
        {"id": "bl-1", "title": "[FIXTURE] 期末考週公告", "course_name": "[FIXTURE] 資料結構",
         "publish_time": 1767139200, "content": "<p>[FIXTURE] 期末考週注意事項。</p>",
         "read": False, "pinned": True, "attachments": []},
        {"id": "bl-2", "title": "[FIXTURE] 作業延期通知", "course_name": "[FIXTURE] 演算法",
         "publish_time": 1767052800, "content": "<p>[FIXTURE] 作業延期一週。</p>",
         "read": True, "pinned": False,
         "attachments": [{"id": "att-1", "name": "[FIXTURE]通知.pdf", "size": 12345}]},
    ],
}


FIXTURE_ACTIVITY = {
    "login": {"events": [
        {"ts": 1767139200, "account_id": "demo-account", "ok": True, "ip": "203.0.113.7",
         "ua": "[FIXTURE] Chrome", "reason": ""},
        {"ts": 1767052800, "account_id": "demo-account", "ok": False, "ip": "198.51.100.9",
         "ua": "[FIXTURE] Firefox", "reason": "token expired"},
    ], "total": 2},
    "files": {"events": [
        {"ts": 1767139200, "account_id": "demo-account", "action": "download",
         "name": "[FIXTURE] 講義.pdf", "size": 2048},
        {"ts": 1767052800, "account_id": "demo-account", "action": "upload",
         "name": "[FIXTURE] 作業.zip", "size": 4096},
    ], "total": 2},
    "logs": {"events": [
        {"ts": 1767139200, "level": "INFO", "message": "[FIXTURE] 排程已套用"},
        {"ts": 1767052800, "level": "WARN", "message": "[FIXTURE] 登入失敗一次"},
        {"ts": 1766976000, "level": "ERROR", "message": "[FIXTURE] 上游逾時"},
    ], "total": 3},
}


FIXTURE_SHARES = {"items": [
    {"path": "/講義.pdf", "exp": 1767225600, "sid": "sid-1", "revoked": False,
     "has_password": True, "access_total": 3, "last_access": 1767139200},
    {"path": "/[FIXTURE]/作業.zip", "exp": 1767312000, "sid": "sid-2", "revoked": False,
     "has_password": False, "access_total": 0, "last_access": 0},
]}


FIXTURE_BLACKLIST_ID = "198.51.100.23"
FIXTURE_BLACKLIST = {
    "enabled": True,
    "items": [
        {"ip": FIXTURE_BLACKLIST_ID, "reason": "[FIXTURE] 多次登入失敗",
         "until": 1798761600, "hits": 5, "created": 1767000000},
        {"ip": "203.0.113.44", "reason": "[FIXTURE] 手動封鎖", "until": 0, "hits": 1,
         "created": 1766900000},
    ],
    "recent": [],
    "fingerprints": [],
    "requests": [],
    "muted": False,
    "home_countries": ["TW"],
}
FIXTURE_GEO = {"enabled": False, "items": [], "muted": False, "home_countries": ["TW"]}
FIXTURE_HOSTING = {"enabled": False, "items": []}


FIXTURE_SUSPENSIONS = {"self_account_id": "demo-account-a", "accounts": [
    {"id": "demo-account-a", "username": "demo-a", "provider": "[FIXTURE]"},
    {"id": "demo-account-b", "username": "demo-b", "provider": "[FIXTURE]"},
], "is_admin": True, "suspensions": [
    {"account_id": "demo-account-b", "until": 1798761600,
     "reason": "[FIXTURE] 連續違規", "created": 1767000000},
], "suspended": True}
# PHASE51_HEALTH_CONTRACT_V1：健康摘要（對齊 maintenance-implementation.js 的 renderHealth 讀法）
FIXTURE_HEALTH = {
    "ok": True,
    "uptime_secs": 7325,
    "accounts": {"total": 3, "running": 3, "paused": 0, "detected": 0, "total_failures": 0},
    "memory": {"mem_used": 512_000_000, "mem_total": 2_048_000_000,
               "swap_used": 0, "swap_total": 1_024_000_000, "rss_bytes": 96_000_000},
    "database": {"ok": True, "path": "[FIXTURE] data/app.db", "size_bytes": 1_048_576},
    "commands": {
        "systemctl": "active",
        "disk": "Filesystem Size Used Avail Use% Mounted\n/dev/vda1 40G 16G 22G 42% /",
        "watchdog": {"services": [{"id": "dashboard", "label": "Dashboard", "alive": True},
                                  {"id": "worker", "label": "Worker", "alive": True}]},
        "cloudflare": {"fatal_error": False, "restart_loop": False, "recent_error": False},
    },
    "latency": {"p50": 42, "p95": 180},
}

# 一鍵檢查（renderCheck 讀 checks[].{name,ok|level,message}）
FIXTURE_HEALTH_CHECK = {
    "ok": True,
    "checks": [
        {"name": "SQLite", "ok": True, "message": "可讀寫（3 ms）"},
        {"name": "教材目錄", "ok": True, "message": "可寫入"},
        {"name": "磁碟", "ok": True, "message": "使用率 42%"},
        {"name": "RAM", "ok": True, "message": "使用率 25%"},
        {"name": "Cloudflare Tunnel", "level": "warn", "message": "[FIXTURE] 最近一次連線重試 1 次"},
        {"name": "最近錯誤", "ok": True, "message": "近 24 小時 0 筆"},
    ],
}

# 24 小時趨勢（renderHistory 讀 samples[].{ts,running,total,mem_pct,rss_bytes,poll_avg_ms,poll_max_ms,poll_errors,poll_count,failures}）
FIXTURE_HEALTH_HISTORY = {
    "started_at": 1767132000,
    "samples": [
        {"ts": 1767132000 + i * 60, "running": 3, "total": 3, "mem_pct": 24.0 + i * 0.1,
         "rss_bytes": 96_000_000, "poll_avg_ms": 380 + i, "poll_max_ms": 900 + i * 3,
         "poll_errors": 0, "poll_count": 12, "failures": 0}
        for i in range(10)
    ],
}


FIXTURE_FILES = {
    "is_admin": True,
    "max_total_size_mb": 500,
    "truncated": False,
    "path": "/[FIXTURE]",
    "files": [
        {"path": "/講義.txt", "name": "講義.txt", "size": 12,
         "extension": "txt", "modified": "2026-01-01 09:00", "folder": ""},
        {"path": "/講義.pdf", "name": "講義.pdf", "size": 2048,
         "extension": "pdf", "modified": "2026-01-02 10:30", "folder": ""},
        {"path": "/報告.docx", "name": "報告.docx", "size": 4096,
         "extension": "docx", "modified": "2026-01-03 11:45", "folder": ""},
    ],
    "folders": ["/[FIXTURE]", "/[FIXTURE]/ch01"],
}


FIXTURE_TIMETABLE = {
    "ok": True,
    "week": {"start": 1767139200, "days": 5},
    "entries": [
        # PHASE4.4：欄位要對齊 timetable.js 的 normalize()（weekday/start_time/end_time）
        {"id": "e1", "course_code": "CS301", "course_name": "[FIXTURE] 演算法",
         "weekday": 1, "period_start": 2, "period_end": 4, "start_time": "09:10", "end_time": "12:00",
         "classroom": "A101", "teacher": "[FIXTURE] 王老師"},
        {"id": "e2", "course_code": "CS305", "course_name": "[FIXTURE] 資料庫系統",
         "weekday": 2, "period_start": 6, "period_end": 7, "start_time": "13:10", "end_time": "15:00",
         "classroom": "B202", "teacher": "[FIXTURE] 李老師"},
        {"id": "e3", "course_code": "GE201", "course_name": "[FIXTURE] 通識：邏輯與思辨",
         "weekday": 3, "period_start": 3, "period_end": 4, "start_time": "10:10", "end_time": "12:00",
         "classroom": "C305", "teacher": "[FIXTURE] 陳老師"},
        {"id": "e4", "course_code": "CS401", "course_name": "[FIXTURE] 專題實作",
         "weekday": 4, "period_start": 8, "period_end": 9, "start_time": "15:10", "end_time": "18:00",
         "classroom": "D108", "teacher": "[FIXTURE] 林老師"},
        {"id": "e5", "course_code": "CS210", "course_name": "[FIXTURE] 作業系統",
         "weekday": 5, "period_start": 2, "period_end": 4, "start_time": "09:10", "end_time": "12:00",
         "classroom": "A203", "teacher": "[FIXTURE] 張老師"},
    ],
    "templates": [],
    "settings": {"periods": 8},
}


def _iso_from_now(hours: float) -> str:
    """固定測試資料用相對時間，避免到期後測試自己壞掉。"""
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S+00:00")


def _iso_tw_from_now(hours: float) -> str:
    """同上，但輸出成台灣時區（+08:00）——後端真實回傳的格式就是這種。

    FIXTURE_HOMEWORK_RELATIVE_V1：作業 fixture 先前把 due_at／deadline 寫死成
    2099 或 2026-01，跑到今天（2026-12-26）就變成「全部過期／全部遠期」，
    倒數與 24 小時緊急狀態的驗收因此失效。改成相對時間後，測資永遠代表
    「一件 30 分鐘內到期、一件 9 天後到期、一件 3 天前已過期」。
    """
    tz = timezone(timedelta(hours=8))
    return (datetime.now(tz) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S+08:00")


FIXTURE_HOMEWORK_FACTORY_V2 = True
def fixture_homework() -> dict:
    """Phase 5.1：每次請求都重算相對時間。

    原本是在 import 時算一次，伺服器開著超過 30 分鐘後「30 分鐘內到期」那筆
    就變成已逾期，homework 的倒數（E6）與 24h 緊急篩選（E7a）會自己壞掉，
    必須手動重啟 fixture 才會恢復。改成每次請求重算後，測試可重複執行、
    不依賴重啟（時間漂移修正）。
    """
    return {
        "_fixture": True,
        "account_id": "demo-account",
        "user_name": "[FIXTURE] 示範帳號 A",
        "iclass_base": "https://iclass.example.edu",
        "stale": False,
        "fetched_at": int(datetime.now(timezone.utc).timestamp()),
        "user_completed": ["hw-3"],
        # 三件作業分別是「30 分鐘內到期（24 小時緊急）」「9 天後到期」「3 天前已過期」，
        # 全部用相對現在的時間產生（due_at／deadline／end_time 同值）：
        # 測資不會因為「今天是哪一天」而變成全部過期或全部遠期。
        "items": [
            {"id": "hw-1", "item_type": "homework", "title": "[FIXTURE] 作業一：二元樹走訪",
             "course_name": "[FIXTURE] 資料結構", "course_code": "CS201",
             "due_at": _iso_tw_from_now(0.5), "deadline": _iso_tw_from_now(0.5),
             "end_time": _iso_tw_from_now(0.5), "name": "[FIXTURE] 作業一：二元樹走訪",
             "submitted": False, "url": "https://iclass.example.edu/hw-1"},
            {"id": "hw-2", "item_type": "quiz", "title": "[FIXTURE] 小考：圖論複雜度",
             "course_name": "[FIXTURE] 演算法", "course_code": "CS301",
             "due_at": _iso_tw_from_now(24 * 9), "deadline": _iso_tw_from_now(24 * 9),
             "end_time": _iso_tw_from_now(24 * 9), "name": "[FIXTURE] 小考：圖論複雜度",
             "submitted": False, "url": "https://iclass.example.edu/hw-2"},
            {"id": "hw-3", "item_type": "homework", "title": "[FIXTURE] 作業零：環境設定",
             "course_name": "[FIXTURE] 資料結構", "course_code": "CS201",
             "due_at": _iso_tw_from_now(-72), "deadline": _iso_tw_from_now(-72),
             "end_time": _iso_tw_from_now(-72), "name": "[FIXTURE] 作業零：環境設定",
             "submitted": True, "url": "https://iclass.example.edu/hw-3"},
        ],
    }

FIXTURE_SCHEDULE = {
    "_fixture": True,
    "server_time": "2026-12-26 09:40",
    "night_pause_active": False,
    "preference": {"enabled": True, "minutes_before": 10,
                   "minutes_after": 10, "outside_interval_secs": 300},
    "evaluation": {
        "usable_entries": 2, "active": True,
        "active_windows": [{"course_name": "[FIXTURE] 資料結構",
                            "class_start": "09:10", "class_end": "12:00",
                            "detection_start": "09:00", "detection_end": "12:10"}],
    },
    "entries": [
        {"course_name": "[FIXTURE] 資料結構", "weekday": "fri",
         "start_time": "09:10", "end_time": "12:00", "location": "E201"},
        {"course_name": "[FIXTURE] 作業系統", "weekday": "fri",
         "start_time": "13:10", "end_time": "16:00", "location": "E305"},
    ],
}

# ── 靜態資產：直接複刻 Rust 的解析結果 ────────────────────────────────────
#
# `/admin/static/js/dashboard-ui.js` 這種 URL 不是單一檔案，而是 pages.rs 用
# `concat!(include_str!(..))` 串起來的 bundle。解析邏輯放在 rust_static_mirror.py，
# 這裡只負責套用（同一份邏輯也給自我測試用）。

sys.path.insert(0, str(REPO / "tools"))
import rust_static_mirror  # noqa: E402

STATIC_INDEX = rust_static_mirror.build_index()
STATIC_ROUTES = rust_static_mirror.load_static_routes()
MISSING_STATIC: list[str] = []

# FRESH_BUNDLE_V1：bundle（`concat!(include_str!)`）在 import 時就展開成字串，
# 改了來源檔卻沒重啟伺服器就會 serve 到舊內容——這種「改了但沒生效」已經浪費過
# 兩次除錯時間。這裡每次請求前比對 static/ 底下最新的 mtime，變了就重建。
_STATIC_STAMP = 0.0


def refresh_static_if_stale() -> None:
    global STATIC_INDEX, STATIC_ROUTES, _STATIC_STAMP
    newest = 0.0
    for path in STATIC.rglob("*"):
        try:
            if path.is_file():
                newest = max(newest, path.stat().st_mtime)
        except OSError:
            continue
    if newest <= _STATIC_STAMP:
        return
    STATIC_INDEX = rust_static_mirror.build_index()
    STATIC_ROUTES = rust_static_mirror.load_static_routes()
    _STATIC_STAMP = newest

# ── /admin/static/<file> → 真實檔案 ───────────────────────────────────────
#
# 正式服務把 `static/css/*.css`、`static/js/*.js` 攤平成 `/admin/static/<name>`
# （見 static_assets.rs 的 handler 與 mod.rs 的路由表），所以不能用單純的目錄映射。
# 這裡在建置索引時就依「原目錄 → css/ → js/ → 其他子目錄」的優先序解析，
# 解析不到就回 404 並記錄，避免測試默默跑在半殘的站台上。

def build_static_index() -> dict[str, list[pathlib.Path]]:
    index: dict[str, list[pathlib.Path]] = {}
    for path in STATIC.rglob("*"):
        if path.is_file():
            index.setdefault(path.name, []).append(path)
    for paths in index.values():
        paths.sort(key=lambda q: (q.parent != STATIC, q.parent.name not in ("css", "js"), len(q.parts)))
    return index


STATIC_INDEX = build_static_index()
MISSING_STATIC: list[str] = []
FAIL_PREFIXES: list[str] = []   # FAIL_INJECTION_V1


def resolve_static(rel: str) -> pathlib.Path | None:
    """實體檔案（支援 static/css、static/js 被攤平成扁平 URL）。"""
    direct = (STATIC / rel).resolve()
    if str(direct).startswith(str(STATIC.resolve())) and direct.is_file():
        return direct
    candidates = rust_static_mirror.build_index().get(rel.rsplit("/", 1)[-1])
    return candidates[0] if candidates else None


def served_static(rel: str) -> tuple[bytes, str] | None:
    """依序：pages.rs bundle 常數 → 實體檔案 → 404（並記錄，避免默默跑半殘站台）。"""
    refresh_static_if_stale()
    url = "/admin/static/" + rel
    if url in STATIC_ROUTES:
        ctype = mimetypes.guess_type(url)[0] or "application/octet-stream"
        return STATIC_ROUTES[url].encode("utf-8"), ctype
    target = resolve_static(rel)
    if target is None:
        MISSING_STATIC.append(rel)
        return None
    ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    return target.read_bytes(), ctype


STANDALONE_PAGE = """<!doctype html><html lang="zh-Hant" data-auth="ok"><head><meta charset="utf-8">
<title>[FIXTURE] 獨立頁面</title></head><body>
<h1 id="standalone-page">[FIXTURE] 這是獨立整頁（不在 App Shell 內）</h1>
<p id="standalone-path"></p>
<script id="fixtureStandalone">document.getElementById('standalone-path').textContent = location.pathname + location.hash + location.search;</script>
</body></html>"""


class Handler(SimpleHTTPRequestHandler):
    api_calls: dict[str, int] = {}
    api_lock = threading.Lock()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    # ---- helpers -------------------------------------------------------
    def _send(self, body: bytes, *, status: int = 200, ctype: str,
              csp_html: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if csp_html is not None:
            self.send_header("Content-Security-Policy", csp_html)
            self.send_header("X-Fixture", "integration")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _html(self, html: str, status: int = 200) -> None:
        self._send(html.encode("utf-8"), status=status,
                   ctype="text/html; charset=utf-8", csp_html=csp_for(html))

    def _json(self, payload, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(body, status=status, ctype="application/json; charset=utf-8")

    def _note_api(self, key: str) -> None:
        with Handler.api_lock:
            Handler.api_calls[key] = Handler.api_calls.get(key, 0) + 1

    # ---- routing -------------------------------------------------------
    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0]

        legacy_off = "legacy=off" in self.path

        # PHASE51_PUBLIC_ROUTES_V1：`/` 是公開介紹頁（landing.html），不是 dashboard。
        # 舊 fixture 把 `/` 也回 dashboard，導致「訪客首頁」永遠量不到真正的公開頁。
        if path == "/" and (STATIC / "landing.html").exists():
            self._html((STATIC / "landing.html").read_text(encoding="utf-8"))
            return
        if path in ("/admin", "/admin/dashboard", "/admin/"):
            html = server_inject(
                (STATIC / "dashboard.html").read_text(encoding="utf-8"),
                route_id="overview",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/homework":
            html = server_inject(
                (STATIC / "homework.html").read_text(encoding="utf-8"),
                route_id="homework",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/bulletins":
            html = server_inject(
                (STATIC / "bulletins.html").read_text(encoding="utf-8"),
                route_id="bulletins",
            )
            self._html(html)
            return

        if path == "/admin/update-times":
            html = server_inject(
                (STATIC / "update_times.html").read_text(encoding="utf-8"),
                route_id="update-times",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/rest-days":
            html = server_inject(
                (STATIC / "rest_days.html").read_text(encoding="utf-8"),
                route_id="rest-days",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/devices":
            html = server_inject(
                (STATIC / "devices.html").read_text(encoding="utf-8"),
                route_id="devices",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/notifications":
            html = server_inject(
                (STATIC / "notifications.html").read_text(encoding="utf-8"),
                route_id="notifications",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/radar/input":
            html = server_inject(
                (STATIC / "radar_input.html").read_text(encoding="utf-8"),
                route_id="radar-input",
            )
            self._html(html)
            return

        if path == "/admin/radar":
            html = server_inject(
                (STATIC / "radar.html").read_text(encoding="utf-8"),
                route_id="radar",
            )
            self._html(html)
            return

        if path == "/admin/ai":
            html = server_inject(
                (STATIC / "ai.html").read_text(encoding="utf-8"),
                route_id="ai",
            )
            self._html(html)
            return

        if path == "/admin/files":
            html = server_inject(
                (STATIC / "files.html").read_text(encoding="utf-8"),
                route_id="files",
            )
            self._html(html)
            return

        if path == "/admin/timetable":
            html = server_inject(
                (STATIC / "timetable.html").read_text(encoding="utf-8"),
                route_id="timetable",
            )
            self._html(html)
            return

        if path == "/admin/suspensions":
            html = server_inject(
                (STATIC / "suspensions.html").read_text(encoding="utf-8"),
                route_id="suspensions",
            )
            self._html(html)
            return

        if path == "/admin/logs":
            html = server_inject(
                (STATIC / "logs.html").read_text(encoding="utf-8"),
                route_id="logs",
            )
            self._html(html)
            return

        if path == "/admin/health":
            html = server_inject(
                (STATIC / "health.html").read_text(encoding="utf-8"),
                route_id="health",
            )
            self._html(html)
            return

        if path == "/admin/blacklist":
            html = server_inject(
                (STATIC / "blacklist.html").read_text(encoding="utf-8"),
                route_id="blacklist",
            )
            self._html(html)
            return

        if path == "/admin/shares":
            html = server_inject(
                (STATIC / "shares.html").read_text(encoding="utf-8"),
                route_id="shares",
            )
            self._html(html)
            return

        if path == "/admin/activity":
            html = server_inject(
                (STATIC / "activity.html").read_text(encoding="utf-8"),
                route_id="activity",
            )
            self._html(html)
            return

        if path == "/admin/settings":
            html = server_inject(
                (STATIC / "settings.html").read_text(encoding="utf-8"),
                route_id="settings",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/credits":
            html = server_inject(
                (STATIC / "credits.html").read_text(encoding="utf-8"),
                route_id="credits",
                legacy_off=legacy_off,
            )
            self._html(html)
            return

        if path == "/admin/detection-schedule":
            html = server_inject(
                (STATIC / "detection_schedule.html").read_text(encoding="utf-8"),
                route_id=None,
            )
            self._html(html)
            return

        if path.startswith("/__fixture/fail"):
            """FAIL_INJECTION_V1：讓指定前綴的「寫入」請求回 500，
            用來驗證儲存失敗時頁面要顯示錯誤、且不會把未儲存變更當成已存好。"""
            query = parse_qs(urlparse(self.path).query)
            prefix = (query.get("prefix") or [""])[0]
            FAIL_PREFIXES.clear()
            if prefix:
                FAIL_PREFIXES.append(prefix)
            self._json({"_fixture": True, "failing": list(FAIL_PREFIXES)})
            return

        if path.startswith("/__fixture/ai-done"):
            """PHASE4.3：設定第幾次輪詢後回 done（0＝永遠 running）。"""
            query = parse_qs(urlparse(self.path).query)
            AI_DONE["after"] = int((query.get("after") or ["0"])[0] or 0)
            AI_POLLS["n"] = 0
            self._json({"_fixture": True, "after": AI_DONE["after"]})
            return

        if path.startswith("/__fixture/stress"):
            """PHASE4.4：切換壓力情境（page=mode 之外一律回 default）。"""
            query = parse_qs(urlparse(self.path).query)
            page = (query.get("page") or [""])[0]
            mode = (query.get("mode") or [""])[0]
            STRESS["page"] = page if mode in ("full", "empty") else ""
            STRESS["mode"] = mode if mode in ("full", "empty") else ""
            self._json({"_fixture": True, "page": STRESS["page"], "mode": STRESS["mode"]})
            return

        if path == "/__fixture/api-calls":
            self._json(Handler.api_calls)
            return

        if path == "/__fixture/missing-static":
            self._json(sorted(set(MISSING_STATIC)))
            return

        if path.startswith("/admin/api/"):
            self._note_api(path)
            # FAIL_INJECTION_V2：GET 也要能注入失敗。原本只有 do_POST 吃 FAIL_PREFIXES，
            # 於是「後端 500 時前端會不會把錯誤顯示出來」這種測試根本沒被觸發（假 PASS）。
            if any(path.startswith(pre) for pre in FAIL_PREFIXES):
                self._json({"_fixture": True, "error": "測試注入的讀取失敗"}, status=500)
                return
            return self._api_get(path)

        if path.startswith("/admin/static/"):
            rel = path[len("/admin/static/"):]
            served = served_static(rel)
            if served is None:
                self._send(b"not found", status=404, ctype="text/plain")
                return
            body, ctype = served
            self._send(body, ctype=ctype)
            return

        if path.startswith("/admin/"):
            # PHASE51_GENERIC_PAGES_V1：fixture 原本只服務少數頁面，其餘一律回「標記頁」，
            # 導致 push-status／passkey／password 這類真的存在的頁面在測試裡永遠是空殼。
            # 改成：static 下有對應 .html 就直接服務（- 換成 _），找不到才回標記頁。
            name = path[len("/admin/"):].strip("/").replace("-", "_")
            if name and "/" not in name and not name.endswith(".html"):
                cand = STATIC / f"{name}.html"
                if cand.exists():
                    self._html(server_inject(cand.read_text(encoding="utf-8"), route_id=name.replace("_", "-")))
                    return
            self._html(STANDALONE_PAGE)
            return

        # PHASE51_404_V1：未知路徑要回真正的 404.html（原本回純文字 "not found"，等於白畫面）
        page404 = STATIC / "404.html"
        if page404.exists():
            self._html(page404.read_text(encoding="utf-8"), status=404)
        else:
            self._send(b"not found", status=404, ctype="text/plain")

    def do_POST(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        self._note_api("POST " + path)
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}") if length else {}
        except Exception:
            payload = {}
        if any(path.startswith(pre) for pre in FAIL_PREFIXES):
            self._json({"_fixture": True, "error": "測試注入的儲存失敗"}, status=500)
            return
        # AI（opencode）的寫入端點：POST /chat 回 202＋job_id（不是 SSE），
        # POST /abort 回 ok。GET 那邊的對應分支負責 state／sessions／chat/status。
        if path.startswith("/admin/api/ai/opencode/chat") and not path.endswith("/chat/status"):
            AI_ABORTED["flag"] = False          # 新的送出＝新的 job
            AI_POLLS["n"] = 0
            self._json({"_fixture": True, "job_id": "job-fixture-1",
                        "thread_id": payload.get("thread_id") or "thread-fixture-1"}, status=202)
            return
        if path.startswith("/admin/api/ai/opencode/abort"):
            AI_ABORTED["flag"] = True
            self._json({"_fixture": True, "ok": True, "aborted": True})
            return
        if path.startswith("/admin/api/ai/opencode/sessions"):
            action = payload.get("action")
            if action == "messages":
                self._json({"_fixture": True, "ok": True,
                            "session_id": payload.get("session_id"),
                            "messages": FIXTURE_AI_MESSAGES})
            elif action == "rename":
                self._json({"_fixture": True, "ok": True,
                            "session_id": payload.get("session_id"), "title": payload.get("title")})
            elif action == "delete":
                self._json({"_fixture": True, "ok": True, "deleted": payload.get("session_id")})
            else:
                self._json({"_fixture": True, "ok": True})
            return
        if path.startswith("/admin/api/ai/opencode/"):
            self._json({"_fixture": True, "ok": True})
            return
        if path.startswith("/admin/api/suspensions/"):
            self._json({"_fixture": True, "ok": True, "items": []})
            return
        if path.startswith("/admin/api/blacklist/") or path.startswith("/admin/api/geo-restrict/") \
                or path.startswith("/admin/api/hosting-restrict/"):
            self._json({"_fixture": True, "ok": True, "items": [], "enabled": True,
                        "cleared": 1})
            return
        if path == "/admin/api/shares/revoke":
            self._json({"revoked": True, "path": payload.get("path")})
            return
        if path == "/admin/api/detection-schedule":
            accepted = {k: payload.get(k) for k in (
                "account_id", "enabled", "minutes_before",
                "minutes_after", "outside_interval_secs")}
            FIXTURE_SCHEDULE["preference"].update({
                "enabled": bool(accepted.get("enabled")),
                "minutes_before": accepted.get("minutes_before") or 10,
                "minutes_after": accepted.get("minutes_after") or 10,
                "outside_interval_secs": accepted.get("outside_interval_secs") or 300,
            })
            self._json({
                "_fixture": True, "accepted": accepted,
                "server_time": FIXTURE_SCHEDULE["server_time"],
                "night_pause_active": False,
                "preference": {
                    "enabled": bool(accepted.get("enabled")),
                    "minutes_before": accepted.get("minutes_before") or 10,
                    "minutes_after": accepted.get("minutes_after") or 10,
                    "outside_interval_secs": accepted.get("outside_interval_secs") or 300,
                },
                "evaluation": FIXTURE_SCHEDULE["evaluation"],
                "entries": FIXTURE_SCHEDULE["entries"],
            })
            return
        self._json({"_fixture": True, "ok": True})

    def _api_get(self, path: str) -> None:
        if STRESS["page"] and path.startswith("/admin/api/" + STRESS["page"]):
            payload = STRESS_BUILDERS[STRESS["page"]](STRESS["mode"])
            if payload is not None:
                self._json(payload)
                return
        if path.startswith("/admin/api/radar/input"):
            self._json(FIXTURE_RADAR_INPUT)
            return
        if path.startswith("/admin/api/radar"):
            self._json(FIXTURE_RADAR)
            return
        if path.startswith("/admin/api/timetable"):
            self._json(FIXTURE_TIMETABLE)
            return
        if path.startswith("/admin/api/suspensions"):
            self._json(FIXTURE_SUSPENSIONS)
            return
        if path.startswith("/admin/api/health"):
            # PHASE51_HEALTH_CONTRACT_V1：真實後端的契約是三條不同的端點——
            #   GET /admin/api/health         → 健康摘要（accounts／memory／database／commands…，**沒有** checks）
            #   GET /admin/api/health/check   → {checks:[…]}
            #   GET /admin/api/health/history → {samples:[…], started_at}
            # 舊 fixture 讓三條都回同一份含 checks 的 JSON，維護面板的
            # `if(h.checks) renderCheck(h) else renderHealth(h)` 會走錯分支，
            # 摘要永遠停在「尚未讀取」——看起來像前端壞掉，其實是測試替身不夠真。
            if path.startswith("/admin/api/health/history"):
                self._json(FIXTURE_HEALTH_HISTORY)
            elif path.startswith("/admin/api/health/check"):
                self._json(FIXTURE_HEALTH_CHECK)
            else:
                self._json(FIXTURE_HEALTH)
            return
        if path.startswith("/admin/api/geo-restrict"):
            self._json(FIXTURE_GEO)
            return
        if path.startswith("/admin/api/hosting-restrict"):
            self._json(FIXTURE_HOSTING)
            return
        if path.startswith("/admin/api/blacklist"):
            self._json(FIXTURE_BLACKLIST)
            return
        if path.startswith("/admin/api/shares"):
            self._json(FIXTURE_SHARES)
            return
        if path.startswith("/admin/api/activity/login"):
            self._json(FIXTURE_ACTIVITY["login"])
            return
        if path.startswith("/admin/api/ai/opencode/chat/status"):
            # 未取消前一直 running（真實使用者的「取消」就是在這種狀態下按的）；
            # 按下取消後轉為 failed/aborted —— 前端才會停止輪詢並回到可用狀態。
            if AI_ABORTED["flag"]:
                self._json({"_fixture": True, "state": "failed", "text": "",
                            "model": "fixture-model", "error": "已取消", "code": "aborted"})
                return
            AI_POLLS["n"] += 1
            if AI_DONE["after"] and AI_POLLS["n"] >= AI_DONE["after"]:
                self._json({"_fixture": True, "state": "done", "text": FIXTURE_AI_REPLY,
                            "model": "fixture-model", "error": None, "code": None})
                return
            if True:
                self._json({"_fixture": True, "state": "running", "text": "[FIXTURE] 產生中…",
                            "partial": "[FIXTURE] 產生中…",
                            "model": "fixture-model", "error": None, "code": None})
            else:
                self._json({"_fixture": True, "state": "done", "text": FIXTURE_AI_REPLY,
                            "model": "fixture-model", "error": None, "code": None})
            return
        if path.startswith("/admin/api/ai/opencode/chat") and self.command != "GET":
            # 生產端回 202（不是 SSE）：先拿 job_id，再輪詢 /chat/status。
            self._json({"_fixture": True, "job_id": "job-fixture-1",
                        "thread_id": "thread-fixture-1"}, status=202)
            return
        if path.startswith("/admin/api/ai/opencode/abort"):
            self._json({"_fixture": True, "ok": True, "aborted": True})
            return
        if path.startswith("/admin/api/ai/opencode/sessions"):
            self._json({"_fixture": True, "ok": True,
                        "sessions": FIXTURE_AI_SESSIONS, "messages": FIXTURE_AI_MESSAGES})
            return
        if path.startswith("/admin/api/ai/opencode/state"):
            # 欄位名稱要對齊 js/opencode.js 的 refreshState()：
            #   models／model（預設模型）／healthy（sidecar 健康）／can_manage／custom／allowed
            self._json({"_fixture": True, "ok": True, "enabled": True, "config_enabled": True,
                        "allowed": True, "healthy": True, "can_manage": True,
                        "models": FIXTURE_AI_MODELS, "model": FIXTURE_AI_MODELS[0],
                        "custom": {"enabled": False, "name": "", "base_url": "", "models": [],
                                   "has_key": False},
                        "access": [], "has_api_key": True, "has_custom_key": False,
                        "base_url": "http://127.0.0.1:0", "status": "ok"})
            return
        if path.startswith("/admin/api/ai/opencode/"):
            self._json({"_fixture": True, "ok": True})
            return
        if path.startswith("/admin/api/files/list"):
            self._json(FIXTURE_FILES)
            return
        if path.startswith("/admin/api/files/share-link2"):
            self._json({"_fixture": True, "url": "https://example.invalid/s/fixture", "sid": "sid-fixture"})
            return
        if path.startswith("/admin/api/files/download"):
            body = b"[FIXTURE] download"
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/admin/api/files/preview"):
            body = "[FIXTURE] 這是預覽內容".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/admin/api/files/"):
            self._json({"_fixture": True, "ok": True, "items": []})
            return
        if path.startswith("/admin/api/files/history"):
            self._json(FIXTURE_ACTIVITY["files"])
            return
        if path.startswith("/admin/api/logs"):
            self._json(FIXTURE_ACTIVITY["logs"])
            return
        if path == "/admin/api/update-times":
            self._json(FIXTURE_UPDATE_TIMES)
            return
        if path == "/admin/api/rest-days":
            self._json(FIXTURE_REST_DAYS)
            return
        if path == "/admin/api/devices":
            self._json(FIXTURE_DEVICES)
            return
        if path == "/admin/api/notifications/preferences":
            self._json(FIXTURE_NOTIFY_PREFS)
            return
        if path == "/admin/api/class_reminder":
            self._json({"_fixture": True, "account_id": "demo-account", "enabled": True,
                        "minutes_before": 15, "presets": [10, 15, 30]})
            return
        if path == "/admin/api/homework/ladder":
            self._json({"_fixture": True, "account_id": "demo-account",
                        "rows": [{"hours_before": 24, "enabled": True}]})
            return
        if path == "/admin/api/digest/preference":
            self._json({"_fixture": True, "account_id": "demo-account", "enabled": True,
                        "time": "07:30"})
            return
        if path == "/admin/api/status":
            self._json(FIXTURE_STATUS)
            return
        if path == "/admin/api/detection-schedule":
            self._json(FIXTURE_SCHEDULE)
            return
        if path == "/admin/api/homework":
            self._json(fixture_homework())
            return
        if path == "/admin/api/bulletins":
            self._json(FIXTURE_BULLETINS)
            return
        if path == "/admin/api/credits":
            self._json(FIXTURE_CREDITS)
            return
        if path == "/admin/api/timetable":
            self._json(FIXTURE_TIMETABLE)
            return
        if path == "/admin/api/session/refresh":
            self._json({"_fixture": True, "ok": True})
            return
        if path == "/admin/api/homework/detail":
            self._json({"_fixture": True, "item": fixture_homework()["items"][0],
                        "description": "[FIXTURE] 作業說明", "attachments": []})
            return
        if path in ("/admin/api/events", "/admin/api/live", "/admin/api/stream") or path.endswith("/events"):
            # SSE：送一行註解就關閉，客戶端會自己退避重連（測試不需要長連線）。
            self._send(b": fixture\n\n", ctype="text/event-stream")
            return
        # 未知端點一律回空物件：dashboard 的次要模組可能因此顯示空資料，
        # 但不會擋住導覽；呼叫紀錄在 /__fixture/api-calls 可查。
        self._json({"_fixture": True})

    def log_message(self, fmt, *args):
        if "/admin/api/" in (args[0] if args else ""):
            return  # API 雜訊太多，收斂
        print(f"[fixture] {fmt % args}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()

    if not (STATIC / "dashboard.html").is_file():
        print("找不到正式的 dashboard.html")
        return 1

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"[FIXTURE] 整合測試站台：http://localhost:{args.port}/admin")
    print("[FIXTURE] 使用正式 dashboard.html／switchView／navigation.js，只把 API 換成假資料。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[fixture] 結束")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
