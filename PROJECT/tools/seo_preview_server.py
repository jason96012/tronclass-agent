#!/usr/bin/env python3
"""SEO 本地預覽伺服器（Phase SEO 驗收用）。

用途：在**不建置 Rust**（本沙箱 rustc 1.85.1 低於 Cargo.lock 需求、記憶體 1 GB 無法編譯）
的前提下，把 v6 的 SEO 路由用同一份「原料」在本地跑起來，讓 HTTP 狀態碼、標頭、
robots.txt、sitemap.xml、404 頁與 HTML 內容都能被真實請求驗證。

**與 Rust 的關係**：本檔不重寫規則，而是直接從 `src/adapters/admin_web/seo.rs`
解析 `PRIVATE_PATH_PREFIXES`，再用與 Rust 相同的格式組 robots.txt／sitemap.xml。
`checks/seo_check.py` 會比對「Rust 原始碼宣告」與「本伺服器輸出」，兩者若漂移就 FAIL。

跑法：
    python3 tools/seo_preview_server.py --port 8795 [--origin https://dashboard.jasoncloudserver.me]
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import pathlib
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIC = ROOT / "src/adapters/admin_web/static"
SEO_RS = ROOT / "src/adapters/admin_web/seo.rs"

DEFAULT_ORIGIN = "https://dashboard.jasoncloudserver.me"


def rust_private_prefixes() -> list[str]:
    """從 seo.rs 的 PRIVATE_PATH_PREFIXES 取出前綴清單（單一事實來源）。"""
    src = SEO_RS.read_text(encoding="utf-8")
    block = re.search(r"PRIVATE_PATH_PREFIXES:\s*&\[&str\]\s*=\s*&\[(.*?)\];", src, re.S)
    if not block:
        raise SystemExit("seo.rs 找不到 PRIVATE_PATH_PREFIXES")
    return re.findall(r'"([^"]+)"', block.group(1))


PREFIXES = rust_private_prefixes()


def is_private(path: str) -> bool:
    return any(path.startswith(p) for p in PREFIXES)


def lastmod() -> str:
    import os
    env = os.environ.get("SEO_LASTMOD", "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", env):
        return env
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def landing_html(origin: str) -> str:
    raw = (STATIC / "landing.html").read_text(encoding="utf-8")
    verify = '<meta name="google-site-verification" content="PREVIEW_VERIFY_TOKEN">\n'
    return (raw.replace("__ORIGIN__", origin)
               .replace("__VERIFICATION_META__", verify)
               .replace("__LASTMOD__", lastmod()))


def robots_txt(origin: str) -> str:
    out = ["# jasonserver — 公開介紹頁允許檢索；後台、API、教材與代理路徑不允許爬取。",
           "# 私人路徑同時以 X-Robots-Tag: noindex 標示：robots.txt 只擋爬取，",
           "# noindex 才是要求「不要收錄」，兩件事分開做才不會互相抵銷。",
           "User-agent: *", "Allow: /"]
    out += [f"Disallow: {p}" for p in PREFIXES]
    out += ["", f"Sitemap: {origin}/sitemap.xml"]
    return "\n".join(out) + "\n"


def sitemap_xml(origin: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            '  <url>\n'
            f'    <loc>{origin}/</loc>\n'
            f'    <lastmod>{lastmod()}</lastmod>\n'
            '  </url>\n'
            '</urlset>\n')


def csp_for(html_text: str) -> str:
    """與 Rust `collect_inline_csp_hashes` 相同：對每個 inline <style> 內容算 sha256。"""
    hashes = []
    for m in re.finditer(r"<style[^>]*>(.*?)</style>", html_text, re.S):
        digest = hashlib.sha256(m.group(1).encode("utf-8")).digest()
        hashes.append("'sha256-" + base64.b64encode(digest).decode() + "'")
    style_src = " ".join(["'self'"] + hashes)
    return ("default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; "
            "object-src 'none'; script-src 'self'; script-src-attr 'none'; "
            f"style-src {style_src}; style-src-attr 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; font-src 'self' data:; "
            "manifest-src 'self'; block-all-mixed-content")


ASSETS = {
    "/favicon.png": STATIC / "pwa" / "apple-touch-icon.png",
    "/apple-touch-icon.png": STATIC / "pwa" / "apple-touch-icon.png",
    "/og-image.png": STATIC / "pwa" / "og-image.png",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "seo-preview/1.0"
    origin = DEFAULT_ORIGIN

    def log_message(self, fmt, *args):  # 安靜一點，測試只在意結果
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def _send(self, status, body, ctype, extra_headers=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _html(self, status, body, xrobots="index, follow, max-image-preview:large, max-snippet:-1",
              cache="public, max-age=3600, stale-while-revalidate=86400"):
        self._send(status, body, "text/html; charset=utf-8", {
            "X-Robots-Tag": xrobots,
            "Cache-Control": cache,
            "Content-Security-Policy": csp_for(body),
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "strict-origin-when-cross-origin",
        })

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = urlsplit(self.path).path
        headers = getattr(self, "headers", None)
        origin = ("http://" + (headers.get("Host") if headers else "127.0.0.1")) \
            if headers and headers.get("Host") else self.origin

        if path in ("/", ""):
            return self._html(200, landing_html(origin))
        if path == "/robots.txt":
            return self._send(200, robots_txt(origin), "text/plain; charset=utf-8",
                              {"Cache-Control": "public, max-age=3600"})
        if path == "/sitemap.xml":
            return self._send(200, sitemap_xml(origin), "application/xml; charset=utf-8",
                              {"Cache-Control": "public, max-age=3600"})
        if path in ASSETS:
            return self._send(200, ASSETS[path].read_bytes(), "image/png",
                              {"Cache-Control": "public, max-age=604800, immutable"})
        if path == "/healthz":
            return self._send(200, '{"ok":true}', "application/json",
                              {"X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store"})
        if path.startswith("/api/") or path.startswith("/admin/api/") \
                or path.startswith("/tc/") or path.startswith("/pub/"):
            return self._send(404, "Not Found", "text/plain; charset=utf-8",
                              {"X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store"})
        if is_private(path):
            # 正式站對未登入的私人路徑回 403 JSON 並帶 noindex（實測見 evidence/live-http-probe.txt）
            return self._send(403, '{"ok":false,"error":"forbidden"}', "application/json",
                              {"X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store"})
        # 其餘 → 自訂 404 頁
        body = (STATIC / "404.html").read_text(encoding="utf-8")
        return self._html(404, body, xrobots="noindex, nofollow", cache="no-store")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8795)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--origin", default=DEFAULT_ORIGIN)
    args = ap.parse_args()
    Handler.origin = args.origin
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(json.dumps({"listening": f"http://{args.host}:{args.port}",
                      "prefixes": PREFIXES, "lastmod": lastmod()}, ensure_ascii=False))
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
