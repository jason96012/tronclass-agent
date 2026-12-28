> ⚠️ **已過時（SUPERSEDED）**：logs／health 的手機入口已在 Phase 3.4 完成
> （`MOBILE_MORE_ENTRIES_V1`，驗收 logs 41/41、health 45/45）。
> 正式狀態見 `PHASE3.4-ACCEPTANCE.md`。

# logs / health 未完成項目（已全部解決，保留作為維修紀錄）

> **狀態：已結案（Phase 3.3 完成）。** 下列三個缺陷都在後續回合修掉，六頁全部通過：
> 1. verifier 的 JS SyntaxError —— 是 `cards:` 的 `querySelectorAll` 選擇器被改寫成
>    `Math.max(...)` 時留下未閉合括號（E10 fwd_state／E12 recovered 兩處）。已改回單一聯集選擇器，
>    並加上「把所有 `page.evaluate` 的 JS 抽出來跑 `node --check`」的自我檢查。
> 2. logs 的 `#toast` 撞名 —— `PAGE_HTML_POST_FN["logs"]`（`_logs_prepare`）改名為 `#logsToast`；
>    CSS 用的是 `.toast` 類別，不需同步；JS 完全沒有引用該節點（死節點，改名後仍無引用）。
> 3. health 的 E6 —— 依原頁實際用途改驗「引導卡片＋標題／說明文字＋`#go` 的 href 與實際點擊導覽」，
>    不再以文字長度當判準。另外修掉兩個真正的缺陷：`visibility:hidden` 讓頁面在 shell 內隱形
>    （`HEALTH_AUTH_GATE_CSS_V1`），以及 `<main>` 收合標籤錯寫成 `</div>` 導致內容被吞
>    （`CONTENT_ROOT_CLOSE_V1`）。
>
> 現況與數據見 `PHASE3.3-ACCEPTANCE.md`。
