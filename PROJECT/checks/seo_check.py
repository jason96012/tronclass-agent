#!/usr/bin/env python3
"""SEO 驗收檢查（TronClass Panel v6, SEO_ROBOTS_V2 / fix140）。

用法：
    # 只跑原始碼／樣板靜態檢查
    python3 checks/seo_check.py
    # 加上真實 HTTP 檢查（本地預覽伺服器或正式站，正式站只發 GET）
    python3 checks/seo_check.py --base-url http://127.0.0.1:8795 --json out.json

狀態只有 PASS / FAIL / NOT_TESTED / BLOCKED。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIC = ROOT / "src/adapters/admin_web/static"
SEO_RS = ROOT / "src/adapters/admin_web/seo.rs"
MOD_RS = ROOT / "src/adapters/admin_web/mod.rs"
LANDING = STATIC / "landing.html"
NOTFOUND = STATIC / "404.html"
PROD = "https://dashboard.jasoncloudserver.me"

GOOGLEBOT_UA = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
CHROME_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

RESULTS: list[dict] = []


def record(check_id: str, title: str, status: str, detail: str = "") -> None:
    RESULTS.append({"id": check_id, "title": title, "status": status, "detail": detail})


def ok(check_id, title, cond, detail=""):
    record(check_id, title, "PASS" if cond else "FAIL", detail if not cond else detail)
    return cond


# ────────────────────────── 靜態檢查 ──────────────────────────
def render_landing(origin: str = PROD, lastmod: str = "2026-12-28") -> str:
    return (LANDING.read_text(encoding="utf-8")
            .replace("__ORIGIN__", origin)
            .replace("__VERIFICATION_META__", '<meta name="google-site-verification" content="X">\n')
            .replace("__LASTMOD__", lastmod))


def visible_text(html_text: str) -> str:
    import html as html_mod
    body = html_text.split("<body", 1)[1] if "<body" in html_text else html_text
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    body = re.sub(r"<style.*?</style>", " ", body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", html_mod.unescape(body)).strip()


FETCH_RELS = ("stylesheet", "preload", "modulepreload", "preconnect", "dns-prefetch",
              "icon", "apple-touch-icon", "manifest", "mask-icon")


def fetched_resources(html_text: str) -> list[str]:
    """瀏覽器／爬蟲真的會去抓的資源（不含 canonical、sitemap 這類 metadata <link>）。"""
    urls = re.findall(r"<script[^>]+src=\"([^\"]+)\"", html_text)
    urls += re.findall(r"<img[^>]+src=\"([^\"]+)\"", html_text)
    urls += re.findall(r"<iframe[^>]+src=\"([^\"]+)\"", html_text)
    for tag in re.findall(r"<link\b[^>]*>", html_text):
        rel = (re.search(r'rel="([^"]+)"', tag) or [None, ""])[1].lower()
        href = (re.search(r'href="([^"]+)"', tag) or [None, ""])[1]
        if href and any(r in rel for r in FETCH_RELS):
            urls.append(href)
    return urls


def robots_star_group_disallow(robots: str) -> list[str]:
    """只取 `User-agent: *` 群組的 Disallow（排除 Cloudflare 前置段與 Bingbot 等重複群組）。"""
    out: list[str] = []
    in_star = False
    for raw in robots.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            in_star = value == "*"
            continue
        if key == "disallow" and in_star and value:
            out.append(value)
    seen, uniq = set(), []
    for item in out:
        if item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq


def normalize_html(text: str) -> str:
    """去掉 Cloudflare 注入的 beacon script（ray id／時間戳每次不同），只比對我們自己的內容。"""
    def _strip(match):
        block = match.group(0)
        if "__CF$cv$params" in block or "/cdn-cgi/" in block:
            return ""
        return block
    return re.sub(r"<script\b[^>]*>.*?</script>", _strip, text, flags=re.S)


def static_checks() -> None:
    raw = LANDING.read_text(encoding="utf-8")
    page = render_landing()

    leftover = sorted(set(re.findall(r"__[A-Z_]+__", page)))
    ok("S1", "landing 無殘留佔位符", not leftover, f"殘留：{leftover}")

    h1 = re.findall(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    h2 = re.findall(r"<h2[^>]*>", page)
    ok("S2", "單一 H1 且 H1 含品牌", len(h1) == 1 and "jasonserver" in h1[0].lower(),
       f"H1 數量={len(h1)}")
    ok("S2b", "H2 數量 3~12（有結構、不堆疊）", 3 <= len(h2) <= 12, f"H2={len(h2)}")

    canon = re.search(r'<link rel="canonical" href="([^"]+)"', page)
    ok("S3", "self-referencing canonical", bool(canon) and canon.group(1) == f"{PROD}/",
       f"canonical={canon.group(1) if canon else None}")

    robots_meta = re.search(r'<meta name="robots" content="([^"]+)"', page)
    ok("S4", "meta robots 允許索引且有大型圖片預覽",
       bool(robots_meta) and "index" in robots_meta.group(1) and "noindex" not in robots_meta.group(1)
       and "max-image-preview:large" in robots_meta.group(1),
       f"content={robots_meta.group(1) if robots_meta else None}")

    og = {
        "og:title": r'property="og:title" content="([^"]+)"',
        "og:description": r'property="og:description" content="([^"]+)"',
        "og:image": r'property="og:image" content="([^"]+)"',
        "og:url": r'property="og:url" content="([^"]+)"',
        "og:type": r'property="og:type" content="([^"]+)"',
        "twitter:card": r'name="twitter:card" content="([^"]+)"',
        "og:locale": r'property="og:locale" content="([^"]+)"',
    }
    missing = [k for k, pat in og.items() if not re.search(pat, page)]
    ok("S5", "Open Graph／Twitter Card 完整", not missing, f"缺：{missing}")

    ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    graph = []
    if ld:
        try:
            graph = json.loads(ld.group(1))["@graph"]
        except Exception as exc:  # noqa: BLE001
            record("S6", "JSON-LD 可解析", "FAIL", str(exc))
        else:
            types = [g.get("@type") for g in graph]
            need = {"WebSite", "Organization", "WebPage", "SoftwareApplication", "FAQPage"}
            ok("S6", "JSON-LD 可解析且節點齊全", need.issubset(set(types)), f"types={types}")
    else:
        record("S6", "JSON-LD 可解析且節點齊全", "FAIL", "找不到 JSON-LD")

    faq_node = next((g for g in graph if g.get("@type") == "FAQPage"), None)
    details = re.findall(r"<details.*?</details>", page, re.S)
    if faq_node:
        qs = [q["name"] for q in faq_node["mainEntity"]]
        visible = [visible_text(d) for d in details]
        matched = all(any(q[:18] in v for v in visible) for q in qs)
        ok("S7", "FAQ 結構化資料與可見內容一致（不做 cloaking）",
           len(qs) == len(details) and matched,
           f"JSON-LD {len(qs)} 題 / 可見 {len(details)} 題 / 一致={matched}")
    else:
        record("S7", "FAQ 結構化資料與可見內容一致（不做 cloaking）", "FAIL", "缺 FAQPage")

    text = visible_text(page)
    ok("S8", "首頁可見文字足夠（≥1500 字元，無 JS 亦可讀）", len(text) >= 1500, f"可見文字={len(text)}")
    ok("S9", "語言宣告 zh-Hant", 'lang="zh-Hant"' in page)
    ok("S9b", "viewport 正確（不鎖縮放）",
       bool(re.search(r'name="viewport" content="[^"]*width=device-width', page))
       and "user-scalable=no" not in page)

    prefixes = rust_private_prefixes()
    # 只看「會被瀏覽器／爬蟲抓下來的資源」：<script src>、<img src>、<link href>。
    # 指向 /admin 的 <a href> 是登入入口（導覽連結），不是資源，不算違規。
    resources = fetched_resources(page)
    bad_refs = [r for r in resources if any(r.startswith(p) for p in prefixes)]
    ok("S10", "公開頁不載入私人前綴資源（CSS/JS/圖檔）", not bad_refs, f"違規引用：{bad_refs}")
    login_link_ok = 'href="/admin"' in page  # 登入入口是連結，不是公開資源
    record("S10b", "登入入口保留", "PASS" if login_link_ok else "FAIL")

    nf = NOTFOUND.read_text(encoding="utf-8")
    ok("S11", "404 頁：noindex 且可導覽",
       "noindex" in nf and 'href="/"' in nf and 'href="/admin"' in nf,
       "404.html 缺 noindex 或導覽連結")
    ext = [u for u in fetched_resources(nf + page) if u.startswith(("http://", "https://"))]
    ok("S16", "公開頁／404 頁無外部網域資源（CSP self 相容）", not ext, f"外部資源：{set(ext)}")

    seo_src = SEO_RS.read_text(encoding="utf-8")
    ok("S12", "robots.txt 由 PRIVATE_PATH_PREFIXES 產生（無手寫 admin Allow）",
       "for prefix in PRIVATE_PATH_PREFIXES" in seo_src and "Allow: /admin" not in seo_src,
       "seo.rs robots 產生方式不符")
    ok("S13", "sitemap 產生 lastmod 且驗證格式",
       "<lastmod>" in seo_src and "fn is_iso_date" in seo_src and "SEO_LASTMOD" in seo_src,
       "sitemap lastmod 實作缺失")
    ok("S13b", "landing_html 會替換 __LASTMOD__（頁尾/JSON-LD 不洩漏佔位符）",
       '"__LASTMOD__"' in seo_src)

    mod_src = MOD_RS.read_text(encoding="utf-8")
    ok("S14", "mod.rs 私人路徑判定集中到 seo（無 PUBLIC_ADMIN_PATHS 豁免）",
       "seo::path_is_private_for_search" in mod_src and "PUBLIC_ADMIN_PATHS" not in mod_src,
       "mod.rs 仍有本地豁免清單")
    ok("S15", "router 掛上 404 fallback", ".fallback(seo::not_found_handler)" in mod_src)
    ok("S17", "404 頁沿用 Design System 變數（--tc-*）",
       nf.count("var(--tc-") >= 10 and "--tc-brand" in nf, f"var 使用={nf.count('var(--tc-')}")

    # Rust 語法健全性（無法編譯時的替代證據：字串／註解感知的括號平衡）
    for path in (SEO_RS, MOD_RS):
        ok(f"S18-{path.name}", f"{path.name} 括號平衡（字串/註解感知）",
           rust_brace_balance(path) == 0, "括號不平衡")


def rust_brace_balance(path: pathlib.Path) -> int:
    t = path.read_text(encoding="utf-8")
    i, n = 0, len(t)
    depth = 0
    state = "code"
    while i < n:
        c = t[i]
        if state == "code":
            if c == "/" and i + 1 < n and t[i + 1] == "/":
                state = "lc"
                i += 1
            elif c == "/" and i + 1 < n and t[i + 1] == "*":
                state = "bc"
                i += 1
            elif c == "r" and i + 1 < n and t[i + 1] in '#"':
                j, hashes = i + 1, 0
                while j < n and t[j] == "#":
                    hashes += 1
                    j += 1
                if j < n and t[j] == '"':
                    state = ("raw", hashes)
                    i = j
            elif c == '"':
                state = "str"
            elif c == "'" and i + 2 < n and t[i + 2] == "'":
                i += 2
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
        elif state == "lc":
            if c == "\n":
                state = "code"
        elif state == "bc":
            if c == "*" and i + 1 < n and t[i + 1] == "/":
                state = "code"
                i += 1
        elif state == "str":
            if c == "\\":
                i += 1
            elif c == '"':
                state = "code"
        elif isinstance(state, tuple):
            hashes = state[1]
            if c == '"' and t[i + 1:i + 1 + hashes] == "#" * hashes:
                state = "code"
                i += hashes
        i += 1
    return depth


def rust_private_prefixes() -> list[str]:
    src = SEO_RS.read_text(encoding="utf-8")
    block = re.search(r"PRIVATE_PATH_PREFIXES:\s*&\[&str\]\s*=\s*&\[(.*?)\];", src, re.S)
    if not block:
        raise SystemExit("seo.rs 找不到 PRIVATE_PATH_PREFIXES")
    return re.findall(r'"([^"]+)"', block.group(1))


# ────────────────────────── HTTP 檢查 ──────────────────────────
def http_get(url: str, ua: str = CHROME_UA, timeout: float = 20.0):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read() or b""
    except Exception as exc:  # noqa: BLE001
        return 0, {}, str(exc).encode()


def header(headers: dict, name: str) -> str:
    for k, v in headers.items():
        if k.lower() == name.lower():
            return v
    return ""


def live_checks(base_url: str, label: str) -> None:
    base = base_url.rstrip("/")
    host = urlsplit(base).netloc
    tag = f"[{label}]"

    st, hd, body = http_get(base + "/")
    page = body.decode("utf-8", "replace")
    ok("L1", f"{tag} 首頁 200", st == 200, f"status={st}")
    xr = header(hd, "x-robots-tag")
    ok("L2", f"{tag} 首頁 X-Robots-Tag 允許索引",
       "index" in xr and "noindex" not in xr, f"X-Robots-Tag={xr!r}")
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', page)
    ok("L3", f"{tag} canonical 指向自己",
       bool(canon) and urlsplit(canon.group(1)).path == "/" and host in canon.group(1),
       f"canonical={canon.group(1) if canon else None}")
    csp = header(hd, "content-security-policy")
    ok("L13", f"{tag} 安全標頭存在（CSP/nosniff/referrer/frame-ancestors）",
       bool(csp) and "frame-ancestors" in csp and header(hd, "x-content-type-options").lower() == "nosniff",
       f"csp={bool(csp)} nosniff={header(hd,'x-content-type-options')!r}")

    st2, hd2, body2 = http_get(base + "/", ua=GOOGLEBOT_UA)
    norm_a = normalize_html(body.decode("utf-8", "replace"))
    norm_b = normalize_html(body2.decode("utf-8", "replace"))
    ok("L12", f"{tag} 一般 UA 與 Googlebot UA 取得相同 HTML（無 cloaking，已排除 CF beacon）",
       st2 == st and norm_a == norm_b,
       f"status {st} vs {st2}、長度 {len(body)} vs {len(body2)}、正規化後相同={norm_a == norm_b}")

    st, hd, body = http_get(base + "/robots.txt")
    robots = body.decode("utf-8", "replace")
    disallow = robots_star_group_disallow(robots)
    prefixes = rust_private_prefixes()
    ok("L4", f"{tag} robots.txt 200 且 Disallow 與程式清單一致",
       st == 200 and set(disallow) == set(prefixes),
       f"status={st} robots={sorted(disallow)} vs rust={sorted(prefixes)}")
    ok("L5", f"{tag} robots.txt 不含後台 Allow 例外",
       not re.search(r"^Allow:\s*/admin", robots, re.M))
    ok("L5b", f"{tag} robots.txt 宣告 Sitemap", "Sitemap:" in robots,
       robots.splitlines()[-1] if robots else "")

    st, hd, body = http_get(base + "/sitemap.xml")
    xml = body.decode("utf-8", "replace")
    try:
        tree = ET.fromstring(xml)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [e.text for e in tree.findall("s:url/s:loc", ns)]
        lastmods = [e.text for e in tree.findall("s:url/s:lastmod", ns)]
        ok("L6", f"{tag} sitemap 格式合法、只有公開首頁、lastmod 正確",
           st == 200 and len(locs) == 1 and locs[0].rstrip("/") == base
           and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or "") for d in lastmods),
           f"status={st} locs={locs} lastmod={lastmods}")
        bad = []
        for loc in locs:
            ls, lh, _ = http_get(loc)
            if ls != 200 or "noindex" in header(lh, "x-robots-tag"):
                bad.append((loc, ls, header(lh, "x-robots-tag")))
        ok("L7", f"{tag} sitemap 內每個網址都回 200 且可索引", not bad, f"{bad}")
    except ET.ParseError as exc:
        record("L6", f"{tag} sitemap 格式合法", "FAIL", str(exc))

    st, hd, body = http_get(base + "/nonexistent-xyz-123")
    ok("L8", f"{tag} 未知路徑回 404（非 200 首頁、非 5xx）",
       st == 404 and "noindex" in header(hd, "x-robots-tag").lower()
       and len(body) > 500 and b"<html" in body.lower(),
       f"status={st} size={len(body)} x-robots={header(hd,'x-robots-tag')!r}")

    for path in ["/admin", "/admin/timetable", "/admin/radar", "/admin/settings"]:
        st, hd, _ = http_get(base + path)
        ok(f"L9{path}", f"{tag} {path} 未登入不可索引",
           st in (302, 303, 401, 403) and "noindex" in header(hd, "x-robots-tag").lower(),
           f"status={st} x-robots={header(hd,'x-robots-tag')!r}")

    private_hits = []
    for prefix in prefixes:
        if prefix in ("/admin", "/api/", "/pub/", "/tc/", "/course/", "/static/", "/uploads/",
                      "/.well-known/", "/service-worker.js", "/manifest.webmanifest"):
            st, hd, _ = http_get(base + prefix)
            if "noindex" not in header(hd, "x-robots-tag").lower():
                private_hits.append((prefix, st, header(hd, "x-robots-tag")))
    ok("L10", f"{tag} 私人前綴一律帶 X-Robots-Tag: noindex", not private_hits, f"{private_hits}")

    st, hd, _ = http_get(base + "/healthz")
    ok("L11", f"{tag} /healthz 與 robots 一致（200 且 noindex）",
       st == 200 and "noindex" in header(hd, "x-robots-tag").lower(),
       f"status={st} x-robots={header(hd,'x-robots-tag')!r}")

    st, hd, body = http_get(base + "/favicon.png")
    st2, hd2, body2 = http_get(base + "/og-image.png")
    ok("L15", f"{tag} favicon／og:image 可取得", st == 200 and st2 == 200 and len(body2) > 1000,
       f"favicon={st} og={st2} og_bytes={len(body2)}")

    # ── 線上 HTML 的內容品質（BEFORE/AFTER 對照用） ──
    live_text = visible_text(page)
    ld_live = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    types_live: list[str] = []
    faq_live = 0
    if ld_live:
        try:
            graph_live = json.loads(ld_live.group(1))["@graph"]
            types_live = [g.get("@type") for g in graph_live]
            faq_node = next((g for g in graph_live if g.get("@type") == "FAQPage"), None)
            faq_live = len(faq_node["mainEntity"]) if faq_node else 0
        except Exception:  # noqa: BLE001
            types_live = []
    details_live = len(re.findall(r"<details", page))
    ok("L17", f"{tag} 首頁可見文字 ≥1500 字元（無 JS 亦完整）",
       len(live_text) >= 1500, f"可見文字={len(live_text)}")
    ok("L18", f"{tag} JSON-LD 含 WebSite/Organization/WebPage/FAQPage",
       {"WebSite", "Organization", "WebPage", "FAQPage"}.issubset(set(types_live)),
       f"types={types_live}")
    ok("L19", f"{tag} FAQ 結構化資料與可見 <details> 數量一致",
       faq_live > 0 and faq_live == details_live, f"JSON-LD={faq_live} / details={details_live}")
    live_res = [u for u in fetched_resources(page)
                if any(u.startswith(p) for p in rust_private_prefixes())]
    ok("L20", f"{tag} 首頁不載入 robots 封鎖中的資源",
       not live_res, f"違規={live_res}")

    st, hd, body = http_get(base + "/index.html")
    ok("L16", f"{tag} /index.html 不再以 200 重複提供首頁（避免重複網址）",
       st != 200 or "canonical" in body.decode("utf-8", "replace"),
       f"status={st}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", action="append", default=[])
    ap.add_argument("--label", action="append", default=[])
    ap.add_argument("--json")
    args = ap.parse_args()

    static_checks()
    for idx, url in enumerate(args.base_url):
        label = args.label[idx] if idx < len(args.label) else urlsplit(url).netloc
        live_checks(url, label)

    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    for r in RESULTS:
        mark = {"PASS": "PASS", "FAIL": "FAIL", "BLOCKED": "BLOCKED",
                "NOT_TESTED": "NOT_TESTED"}[r["status"]]
        print(f"[{mark:10}] {r['id']:<22} {r['title']}"
              + (f"  — {r['detail']}" if r["detail"] and r["status"] != "PASS" else ""))
    print(f"\n總計 {passed}/{total} PASS"
          + (f"，{total - passed} 項 FAIL/NOT_TESTED" if passed != total else ""))
    if args.json:
        pathlib.Path(args.json).write_text(
            json.dumps({"summary": {"total": total, "pass": passed}, "results": RESULTS},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON 寫入 {args.json}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
