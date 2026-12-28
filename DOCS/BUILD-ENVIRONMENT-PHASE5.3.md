# 開發環境與編譯結論（Phase 5.3 前期量測，供接手者參考）

這份文件記錄「上一個環境」實際量到的數字與失敗原因。**沒有**任何編譯成功的紀錄，
因為當時的工具鏈與 lockfile 不相容，且後續被要求停止。

## 1. 環境基準

| 項目 | 上一個環境的實測值 |
|---|---|
| OS / 架構 | Linux x86_64，容器，2 vCPU（Intel Xeon @2.60GHz） |
| 記憶體 | 總 1982 MB，可用約 235–600 MB（無 swap，無 root 可加） |
| 磁碟 | `/home/user` = JuiceFS（網路檔案系統，19 GB 可用）；`/var/tmp` = 本機 `/dev/root`（19 GB 可用，寫入 697 MB/s） |
| 預設工具鏈 | `cargo 1.85.1` / `rustc 1.85.1`（由原始碼 tarball 建置，無 rustup） |
| Cargo.lock | 623 個 crate |

## 2. 失敗原因（可重現）

```
$ cargo check --no-default-features
error: rustc 1.85.1 is not supported by the following packages:
  addr2line@0.27.1 requires rustc 1.88
  backtrace@0.3.77 requires rustc 1.88.0
  config@0.15.27 requires rustc 1.88.0
  icu_*@2.4.0 (13 個) requires rustc 1.88
  image@0.25.10 requires rustc 1.88.0
  time@0.3.55 / time-core / time-macros requires rustc 1.88.0
  uuid@1.30.0 requires rustc 1.89.0     ← 決定 MSRV 的就是這一個
Either upgrade rustc or select compatible dependency versions with
`cargo update <name>@<current-ver> --precise <compatible-ver>`
```

→ **本專案的實際 MSRV 是 1.89**，但 repo 沒有宣告（`Cargo.toml` 無 `rust-version`），
而 `ptero-start.sh` 又會主動刪除 `rust-toolchain(.toml)`（避免 rustup 寫入唯讀的
`RUSTUP_HOME`）。結果就是：**用哪個 rustc 編譯完全取決於容器映像**。

**建議**（尚未執行，屬 Phase 5.3 任務 1）：
* 在 `Cargo.toml` 加 `rust-version = "1.89"`（讓不相容的工具鏈在解析階段就給出明確錯誤）。
* 確認 Pterodactyl 映像的 rustc ≥ 1.89；否則線上會以「解析失敗」形式啟動失敗。

## 3. 當時採取的處置（可複製）

不需要 rustup，官方 tarball 解壓即用：

```bash
curl -sSfL -o rust-1.89.0.tar.gz \
  https://static.rust-lang.org/dist/rust-1.89.0-x86_64-unknown-linux-gnu.tar.gz
tar xzf rust-1.89.0.tar.gz && cd rust-1.89.0-x86_64-unknown-linux-gnu
./install.sh --prefix=/path/to/rust189 \
  --components=rustc,cargo,rust-std-x86_64-unknown-linux-gnu,clippy-preview,rustfmt-preview \
  --disable-ldconfig
export PATH=/path/to/rust189/bin:$PATH
rustc --version   # 1.89.0
```

編譯環境變數（低記憶體 + 慢速網路檔案系統的組合）：

```bash
export CARGO_BUILD_JOBS=1          # 使用者指定：並行數 = 1
export CARGO_PROFILE_DEV_DEBUG=0   # 大幅降低 rustc 記憶體與 target 體積
export CARGO_PROFILE_TEST_DEBUG=0
export TMPDIR=/var/tmp             # 不要放 JuiceFS（/tmp 是 tmpfs，只有 ~260 MB）
export CARGO_TARGET_DIR=/var/tmp/t53-target   # target 放本機磁碟
# 依賴已在 CARGO_HOME 快取時可加 --offline，避免慢速索引同步
cargo check --offline --no-default-features
```

## 4. 效能觀察（同環境、非本專案基準）

| 觀察 | 數字 |
|---|---|
| 空 `rustc -O` hello world（cwd 在 JuiceFS） | real 3.86 s／CPU 0.09 s → 幾乎全在等 I/O |
| 同上，raw 寫入吞吐 | JuiceFS 132 MB/s vs 本機 697 MB/s |
| 依賴 crate 編譯速度（`-j1`，target 在 JuiceFS） | 約 2–3 分鐘／crate → 623 個 crate 不可行 |
| 把 target/TMPDIR 移到本機磁碟後 | 未完成量測（Phase 5.3 被中止） |

**結論**：`target/`、`TMPDIR`、`CARGO_HOME` 一律放本機磁碟；`-j1` 是記憶體限制下的必要設定，
但若可用記憶體 ≥ 2 GB，可考慮 `-j2` 以縮短編譯時間（單一 rustc 峰值約 0.3–1 GB）。

## 5. 這次沒有做的事

* 沒有完成 `cargo check`／`build`／`test`／`clippy`（因此 `30e6c98` 的 Rust 改動未經驗證）。
* 沒有啟動真實後端，因此 `BACKEND_PENDING_TESTS.md` 的 35 項全部仍是 `BLOCKED`。
* 沒有做 `cargo audit`（需要網路抓 advisory）。
