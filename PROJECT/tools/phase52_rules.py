#!/usr/bin/env python3
"""Phase 5.2 規則式靜態掃描（OWASP 對照）。

只讀原始碼與靜態資產，不執行、不連網、不編譯。
輸出 reports/phase5.2/stats/rules.json，供 SECURITY_FINDINGS.md 逐條引用。

規則（每條都對應一個 OWASP Top 10 類別）：
  R1  未受保護的管理路由（A01 Broken Access Control）
  R2  對外 HTTP client 是否跟隨轉址（A10 SSRF）
  R3  日誌是否直接印出 token／密碼／密鑰（A09 Security Logging）
  R4  SQL 以字串拼接且未經識別字檢查（A03 Injection）
  R5  前端 innerHTML / insertAdjacentHTML / document.write 插值（A03 XSS）
  R6  eval / new Function（A03 XSS）
  R7  inline 事件屬性（onclick=…）與 javascript: 連結（CSP/XSS）
  R8  CSP 是否含 unsafe-inline／unsafe-eval（A05 設定）
  R9  高風險端點缺少速率限制（A04 Insecure Design / A07 認證失敗）
  R10 明文敏感資料落盤／硬編碼密鑰（A02 加密失敗）
  R11 以 query string 傳遞 session token 的呼叫點（A01/A09）
  R12 權限提升面：is_admin 檢查被註解或簡化（A01）

用法：python3 tools/phase52_rules.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
STATIC = SRC / "adapters/admin_web/static"
OUT = ROOT / "reports/phase5.2/stats"


def rs_files() -> list[pathlib.Path]:
    return sorted(SRC.rglob("*.rs"))


def js_files() -> list[pathlib.Path]:
    return sorted(p for p in STATIC.rglob("*.js") if "min.js" not in p.name)


def html_files() -> list[pathlib.Path]:
    return sorted(list(STATIC.glob("*.html")) + list(STATIC.rglob("workspace/*.html")))


def hits(files: list[pathlib.Path], pattern: str, flags: int = 0, limit: int = 200) -> list[dict]:
    rx = re.compile(pattern, flags)
    out: list[dict] = []
    for f in files:
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if rx.search(line):
                out.append({"file": str(f.relative_to(ROOT)), "line": i, "text": line.strip()[:220]})
                if len(out) >= limit:
                    return out
    return out


def main() -> int:
    routes = json.loads((OUT / "routes.json").read_text(encoding="utf-8"))["routes"]
    results: dict[str, dict] = {}

    # R1：分類為 public? 的路由（需要人工判定）＝ 沒有找到任何 session 檢查
    unguarded = [{"path": r["path"], "method": r["method"], "handler": r["handler"], "file": r["file"]}
                 for r in routes if r["auth"] == "public?"]
    results["R1_unguarded_admin_routes"] = {
        "owasp": "A01 Broken Access Control",
        "count": len(unguarded),
        "items": unguarded,
    }

    # R2：reqwest client 的 redirect 政策
    results["R2_http_client_redirects"] = {
        "owasp": "A10 SSRF",
        "items": hits(rs_files(), r"Client::builder\(|redirect\(", limit=60),
    }

    # R3：日誌直接輸出敏感值
    results["R3_sensitive_logs"] = {
        "owasp": "A09 Logging Failures",
        "items": [h for h in hits(rs_files(), r"tracing::(?:info|warn|error|debug|trace)!\(.{0,200}(?:password|secret|access_token|refresh_token)", limit=80)
                  if "redact" not in h["text"] and "<redacted>" not in h["text"]],
    }

    # R4：SQL 字串拼接
    sql_hits = hits(rs_files(), r'format!\(\s*"(?:SELECT|INSERT|UPDATE|DELETE|ALTER|CREATE)[^"]*\{', limit=80)
    results["R4_sql_format"] = {
        "owasp": "A03 Injection",
        "items": sql_hits,
        "notes": "需人工確認每個插值點都先過 check_sql_identifier 或不是使用者輸入",
    }

    # R5：前端 HTML 注入匯點
    results["R5_html_sinks"] = {
        "owasp": "A03 XSS",
        "items": hits(js_files() + html_files(),
                      r"\.innerHTML\s*=.*\$\{|insertAdjacentHTML\(|document\.write\(|outerHTML\s*=", limit=150),
    }

    # R6：eval / new Function
    results["R6_dynamic_code"] = {
        "owasp": "A03 XSS",
        "items": hits(js_files() + html_files(), r"\beval\s*\(|new\s+Function\s*\(", limit=50),
    }

    # R7：inline 事件屬性 / javascript: URL
    results["R7_inline_handlers"] = {
        "owasp": "A03 XSS / A05 Security Misconfiguration",
        "items": hits(html_files(), r"\son[a-z]+\s*=|\"javascript:", limit=80),
    }

    # R8：CSP 是否放寬
    csp_lines = hits(rs_files(), r"unsafe-inline|unsafe-eval", limit=40)
    results["R8_csp_unsafe"] = {
        "owasp": "A05 Security Misconfiguration",
        "items": csp_lines,
    }

    # R9：認證／憑證端點的速率限制
    auth_endpoints = [r for r in routes if re.search(r"login|passkey|unlock|token|verify|otp|refresh", r["path"])]
    for r in auth_endpoints:
        f = ROOT / r["file"]
        body = ""
        if r["file"] and f.exists():
            text = f.read_text(encoding="utf-8", errors="ignore")
            m = re.search(rf"\bfn {re.escape(r['handler'].split('::')[-1])}\b", text)
            if m:
                body = text[m.start():m.start() + 6000]
        r["rate_limited"] = ("rate_limiter" in body) or ("check_limit" in body) or ("IP_RATE_LIMIT" in body)
    results["R9_auth_rate_limit"] = {
        "owasp": "A07 Identification and Authentication Failures",
        "items": [{"path": r["path"], "method": r["method"], "handler": r["handler"],
                   "rate_limited": r["rate_limited"]} for r in auth_endpoints],
    }

    # R10：硬編碼密鑰 / 明文本機密
    results["R10_hardcoded_secrets"] = {
        "owasp": "A02 Cryptographic Failures",
        "items": hits(rs_files(), r'(?:secret|password|api_key|apikey|token)\s*[:=]\s*"[A-Za-z0-9/+_\-]{16,}"', limit=40)
                 + hits(js_files() + html_files(), r'(?:secret|password|api_key|token)\s*[:=]\s*["\'][A-Za-z0-9/+_\-]{20,}["\']', limit=40),
    }

    # R11：query string 傳 token 的前端呼叫點
    results["R11_token_in_query"] = {
        "owasp": "A01 Broken Access Control / A09",
        "items": hits(js_files() + html_files(), r"[?&]token=|\bwithToken\(|searchParams\.set\(['\"]token", limit=100),
    }

    # R12：is_admin 相關的可疑簡化
    results["R12_admin_check_surface"] = {
        "owasp": "A01 Broken Access Control",
        "items": hits(rs_files(), r"is_admin\s*=\s*true|//\s*.*is_admin|/\*\s*is_admin", limit=40),
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rules.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in results.items():
        n = v.get("count", len(v.get("items", [])))
        print(f"{k:32} {n:4d}  {v['owasp']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
