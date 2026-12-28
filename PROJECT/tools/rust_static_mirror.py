#!/usr/bin/env python3
"""rust_static_mirror.py — 把 Rust 的靜態資產層還原成 Python 可用的對照表。

為什麼需要它：正式的 `/admin/static/<name>` 不是單純的檔案映射。有些 URL 是
`pages.rs` 用 `concat!(include_str!(..), "\\n", ..)` 串起來的 bundle
（例如 `/admin/static/js/dashboard-ui.js`），有些是把 `static/css/*.css`、
`static/js/*.js` 攤平成扁平路徑。整合測試要用**真的**資產，就不能手抄一份清單。

做法：直接解析原始碼。

    mod.rs            .route("/admin/static/x", get(static_assets::h))
    static_assets.rs  async fn h() -> Response { admin_static_asset(.., pages::CONST) }
    pages.rs          pub(super) const CONST: &str = include_str!("..") | concat!(..)

三者串起來就得到 URL → 內容。Rust 那邊改了，這裡自動跟上。

註：本檔刻意不用反斜線寫正規表示式（改用字元集合與手寫掃描器），
避免跨工具的字串轉義把 `\\w` 之類的寫成字面上的兩個反斜線。
"""

from __future__ import annotations

import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parent.parent
WEB = REPO / "src/adapters/admin_web"
STATIC = WEB / "static"

BACKSLASH = chr(92)
NL = chr(10)

# pub(super) const NAME: &str = <expr>;
_CONST_DECL = re.compile(
    "pub[(]super[)] const ([A-Za-z0-9_]+): &str = (.+?);" + NL, re.S
)
_CONCAT = re.compile("concat![(](.*)[)][ \t]*$", re.S)
_SINGLE_INCLUDE = re.compile('include_str![(]"([^"]+)"[)][ \t]*$')
# async fn NAME(..) ..{ body }
_HANDLER = re.compile(
    "async fn ([A-Za-z0-9_]+)[(][^)]*[)][^{]*[{](.{0,600}?)[}]", re.S
)
# .route("/admin/static/x", get(static_assets::h))
_ROUTE = re.compile(
    '[.]route[(][ \t\n]*"(/admin/static/[^"]+)"[ \t\n]*,[ \t\n]*'
    'get[(]static_assets::([A-Za-z0-9_]+)[)]'
)


def unescape_rust_literal(text: str) -> str:
    """只處理 `"\\n"` 這類最簡單的轉義，足以覆蓋 concat! 的分隔字串。"""
    return (
        text.replace(BACKSLASH + "n", NL)
        .replace(BACKSLASH + "t", chr(9))
        .replace(BACKSLASH + '"', '"')
        .replace(BACKSLASH + BACKSLASH, BACKSLASH)
    )


def split_concat_args(body: str) -> list[tuple[str, str]]:
    """把 concat!( ... ) 的參數切成 [("file", 路徑) | ("lit", 文字)]。"""
    parts: list[tuple[str, str]] = []
    i, n = 0, len(body)
    marker = 'include_str!("'
    while i < n:
        if body.startswith(marker, i):
            end = body.index('"', i + len(marker))
            parts.append(("file", body[i + len(marker):end]))
            i = end + 1
            continue
        if body[i] == '"':
            j = i + 1
            buf: list[str] = []
            while j < n and body[j] != '"':
                if body[j] == BACKSLASH and j + 1 < n:
                    buf.append(body[j:j + 2])
                    j += 2
                else:
                    buf.append(body[j])
                    j += 1
            parts.append(("lit", "".join(buf)))
            i = j + 1
            continue
        i += 1
    return parts


def eval_const_expr(expr: str) -> str:
    expr = expr.strip()
    concat = _CONCAT.match(expr)
    if concat:
        out: list[str] = []
        for kind, value in split_concat_args(concat.group(1)):
            if kind == "file":
                # include_str! 的路徑相對於 pages.rs 所在目錄（admin_web/），
                # 不是相對於 static/。
                out.append((WEB / value).read_text(encoding="utf-8"))
            else:
                out.append(unescape_rust_literal(value))
        return "".join(out)
    single = _SINGLE_INCLUDE.match(expr)
    if single:
        return (WEB / single.group(1)).read_text(encoding="utf-8")
    raise ValueError("不認得的常數運算式：" + expr[:60])


def load_page_consts() -> dict[str, str]:
    source = (WEB / "pages.rs").read_text(encoding="utf-8")
    consts: dict[str, str] = {}
    for name, expr in _CONST_DECL.findall(source):
        try:
            consts[name] = eval_const_expr(expr)
        except (ValueError, OSError):
            continue
    return consts


def load_static_routes() -> dict[str, str]:
    """URL → 回應內容（只涵蓋回傳 `pages::CONST` 的 handler）。"""
    handlers: dict[str, str] = {}
    for name, body in _HANDLER.findall((WEB / "static_assets.rs").read_text(encoding="utf-8")):
        const = re.search("pages::([A-Za-z0-9_]+)", body)
        if const:
            handlers[name] = const.group(1)

    consts = load_page_consts()
    routes: dict[str, str] = {}
    for url, handler in _ROUTE.findall((WEB / "mod.rs").read_text(encoding="utf-8")):
        const = handlers.get(handler)
        if const and const in consts:
            routes[url] = consts[const]
    return routes


def build_index() -> dict[str, list[pathlib.Path]]:
    index: dict[str, list[pathlib.Path]] = {}
    for path in STATIC.rglob("*"):
        if path.is_file():
            index.setdefault(path.name, []).append(path)
    for paths in index.values():
        paths.sort(key=lambda q: (q.parent != STATIC,
                                  q.parent.name not in ("css", "js"),
                                  len(q.parts)))
    return index


def describe() -> str:
    routes = load_static_routes()
    return (f"pages.rs 常數 {len(load_page_consts())} 個、"
            f"由常數提供的靜態路由 {len(routes)} 條、實體檔名索引 {len(build_index())} 個")


if __name__ == "__main__":
    print(describe())
    routes = load_static_routes()
    for url in ("/admin/static/js/dashboard-ui.js",
                "/admin/static/dashboard-extras.css",
                "/admin/static/workspace/navigation.js"):
        print(f"  {url}: {len(routes.get(url, ''))} bytes")
