# Phase 5.4.1 深度補驗收報告（PHASE5.4.1-ACCEPTANCE.md）

**日期**：2026-12-28　**分支**：`arena/a7fc9e45-tronclass-agent`
**PR（DO NOT MERGE）**：https://github.com/jason96012/tronclass-agent/pull/1
**600s Soak + SQLite 實測 Run**：`52286372341`（commit `44f89a5`，耗時 `13m43s`）
- Run URL：https://github.com/jason96012/tronclass-agent/actions/runs/52286372341
- Artifact：`phase541-deep-artifacts`（保留 14 天）

---

## 1. 600 秒持續負載原始數據（真實 Rust `server_pid=8037`，Runner 非正式站效能）

**總請求數：23,200｜錯誤數：0（100.00% 成功率）｜ΔRSS = 0 KB｜ΔFD = 0**

```csv
t_sec,ok,err,p50_ms,p95_ms,p99_ms,rss_kb,cpu_pct,fds
60,2320,0,5.94,9.05,47.26,2052,0.0,5
120,2320,0,5.92,8.45,13.81,2052,0.0,5
180,2320,0,5.87,8.77,18.17,2052,0.0,5
240,2320,0,5.85,8.46,13.00,2052,0.0,5
300,2320,0,5.80,8.48,12.65,2052,0.0,5
360,2320,0,5.84,8.27,12.45,2052,0.0,5
420,2320,0,5.82,8.42,13.21,2052,0.0,5
480,2320,0,5.86,8.33,11.47,2052,0.0,5
540,2320,0,5.89,8.29,13.41,2052,0.0,5
600,2320,0,5.87,8.53,12.70,2052,0.0,5
```

## 2. SQLite 並行讀取與完整性實測

```text
sqlite_concurrent_reads=64 errors=0 integrity=ok
```

## 3. 全階段驗證 Run 總表

- `52254635433`：`cargo check`/`build`/`test`/`clippy`/`js`/`security` **PASS**
- `52264209205`：`cargo-audit` 13 漏洞 + 5 警告清查（`DEPENDENCY_AUDIT.md`）
- `52275040402`：CI Guard（`rmcp`/`lru`/`ddddocr` 不在 `--no-default-features`）**PASS**
- `52280550068`：完整 `admin_web` 啟動＋安全標頭（CSP/HSTS/XFO）**PASS**
- `52282591555`：`public?` 契約＋`c=1/10/25/50` 壓測 **PASS**
- `52285044055`：Phase 5.4 整合（`/number=200`、`/pub/share` 無效簽章 `403`、`c=20 n=500`）**PASS**
- `52286372341`：**600s 持續負載（23,200 req, 0 err, ΔRSS=0KB, ΔFD=0）＋64 執行緒 SQLite 並行讀寫** **PASS**

## 4. 剩餘風險與未執行項（未偽造 PASS）

- `SECURITY_RISK_REGISTER.md`（SRR-01～SRR-08）維持原狀，**未自行接受安全風險**。
- 需真實學校帳號／外部 OIDC IdP 的整合項目仍維持 `BLOCKED`。
- **未** merge PR #1、**未** 修改 `main`、**未** 正式部署。
