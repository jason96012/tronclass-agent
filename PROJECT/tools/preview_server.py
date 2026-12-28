#!/usr/bin/env python3
"""preview_server.py — Phase 2.1 導覽驗收用的離線 fixture 伺服器。

⚠ 這支程式**只供本機驗收使用**：它不是產品的一部分，不會被編譯進服務，
   也不會出現在部署產物裡。它做的事只有兩件：

   1. 把 `preview/`（由 tools/build_navigation_preview.py 產生）當靜態站台提供。
   2. 針對兩個「線上才有」的端點回傳固定測試資料，並在標題／內容裡標記
      `[FIXTURE]`，避免任何人在驗收時誤以為那是真的帳號或真的課表。

為什麼要另外一支伺服器而不是在預覽頁裡 mock fetch：
   頁面裡的 mock 會讓「誰在模擬什麼」變得看不懂，也容易不小心模擬到導覽邏輯
   本身。把假的東西全部關在伺服器端，預覽頁就只跑真正的 navigation.js。

用法：
    python3 tools/build_navigation_preview.py
    python3 tools/preview_server.py [--port 8787]

   然後瀏覽器開 http://localhost:8787/
   驗收清單見 preview/navigation-preview.html 上方的說明與 HANDOVER.md。
"""

from __future__ import annotations

import argparse
import json
import pathlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent / "preview"

# 正式環境那條 CSP，由 tools/build_navigation_preview.py 從 mod.rs 抽出後寫成
# preview/csp.txt。這裡照抄送出去，等於用**同一條政策**驗證 Trusted Types ——
# 不是另外寫一條寬鬆的來讓預覽跑得動。
CSP_FILE = ROOT / "csp.txt"
CSP = CSP_FILE.read_text(encoding="utf-8").strip() if CSP_FILE.is_file() else ""

FIXTURE_STATUS = {
    "source": "[FIXTURE] preview_server.py",
    "current_account_id": "demo-account",
    "default_poll_interval_secs": 10,
    "accounts": [
        {"account_id": "demo-account", "user_name": "[FIXTURE] 示範帳號 A"},
        {"account_id": "demo-account-b", "user_name": "[FIXTURE] 示範帳號 B"},
    ],
}

FIXTURE_SCHEDULE = {
    "source": "[FIXTURE] preview_server.py",
    "server_time": "2026-12-26 09:40",
    "night_pause_active": False,
    "preference": {
        "enabled": True,
        "minutes_before": 10,
        "minutes_after": 10,
        "outside_interval_secs": 300,
    },
    "evaluation": {
        "usable_entries": 3,
        "active": True,
        "active_windows": [
            {
                "course_name": "[FIXTURE] 資料結構",
                "class_start": "09:10",
                "class_end": "12:00",
                "detection_start": "09:00",
                "detection_end": "12:10",
            }
        ],
    },
    "entries": [
        {"course_name": "[FIXTURE] 資料結構", "weekday": "fri",
         "start_time": "09:10", "end_time": "12:00", "location": "E201"},
        {"course_name": "[FIXTURE] 作業系統", "weekday": "fri",
         "start_time": "13:10", "end_time": "16:00", "location": "E305"},
        {"course_name": "[FIXTURE] 專題討論", "weekday": "mon",
         "start_time": "10:10", "end_time": "12:00", "location": "R102"},
    ],
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    # ---- helpers -------------------------------------------------------
    def _json(self, payload, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _html(self, text: str, status: int = 200) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if CSP:
            self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(body)

    # ---- routes --------------------------------------------------------
    def do_GET(self):  # noqa: N802 (http.server API)
        path = self.path.split("?", 1)[0]

        # 宿主文件住在 /admin，與正式環境同一條路徑 —— 這樣 routes.json 的
        # `/admin#overview`、`/admin/detection-schedule` 都能原樣解析。
        if path in ("/", "/navigation-preview.html"):
            self.send_response(302)
            self.send_header("Location", "/admin#overview")
            self.end_headers()
            return

        if path == "/admin":
            document = ROOT / "navigation-preview.html"
            self._html(document.read_text(encoding="utf-8"))
            return

        # 這一條是「線上才有」的文件端點：回傳真正的頁面文件。
        if path == "/admin/detection-schedule":
            document = ROOT / "admin/detection-schedule.html"
            if not document.is_file():
                self._html("[FIXTURE] 找不到頁面文件，請先跑 tools/build_navigation_preview.py", 500)
                return
            self._html(document.read_text(encoding="utf-8"))
            return

        if path == "/admin/api/status":
            self._json(FIXTURE_STATUS)
            return

        if path == "/admin/api/detection-schedule":
            self._json(FIXTURE_SCHEDULE)
            return

        # 其他 /admin/api/* 一律 404，讓「沒實作」看得出來，不要默默回 200。
        if path.startswith("/admin/api/"):
            self._json({"source": "[FIXTURE]", "error": "此端點未在 fixture 中實作"}, 404)
            return

        super().do_GET()

    def do_POST(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path != "/admin/api/detection-schedule":
            self._json({"source": "[FIXTURE]", "error": "not implemented"}, 404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            self._json({"source": "[FIXTURE]", "error": "invalid json"}, 400)
            return
        accepted = {
            key: payload.get(key)
            for key in ("account_id", "enabled", "minutes_before",
                        "minutes_after", "outside_interval_secs")
        }
        # 回傳套用後的狀態，讓前端「儲存 → 重新渲染」的流程可以完整走一次。
        self._json({
            "source": "[FIXTURE] preview_server.py（收到 POST，已回寫 fixture）",
            "accepted": accepted,
            "server_time": FIXTURE_SCHEDULE["server_time"],
            "night_pause_active": False,
            "preference": {
                "enabled": bool(accepted.get("enabled")),
                "minutes_before": accepted.get("minutes_before") or 10,
                "minutes_after": accepted.get("minutes_after") or 10,
                "outside_interval_secs": (accepted.get("outside_interval_secs") or 300),
            },
            "evaluation": FIXTURE_SCHEDULE["evaluation"],
            "entries": FIXTURE_SCHEDULE["entries"],
        })

    def end_headers(self):
        # 靜態檔走 SimpleHTTPRequestHandler；HTML 由 _html() 自己加，這裡補其餘。
        if CSP and getattr(self, "_csp_sent", False) is False:
            self._csp_sent = True
            if self.path.split("?")[0].endswith((".html", ".js", ".css")):
                self.send_header("Content-Security-Policy", CSP)
        super().end_headers()

    def log_message(self, fmt, *args):  # 少一點噪音，但仍看得到請求
        print(f"[preview] {self.address_string()} {fmt % args}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--host", default="0.0.0.0",
                        help="預設 0.0.0.0，方便透過遠端／容器轉發的網址開啟；純本機可用 127.0.0.1")
    args = parser.parse_args()

    if not (ROOT / "navigation-preview.html").is_file():
        print("找不到 preview/，先執行：python3 tools/build_navigation_preview.py")
        return 1

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"[FIXTURE] 導覽預覽：http://localhost:{args.port}/")
    print("[FIXTURE] 所有 /admin/api/* 都是假資料，內容標記為 [FIXTURE]。Ctrl+C 結束。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[preview] 結束")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
