#!/usr/bin/env bash
# TronClass Panel V6 — Phase 5.3.1 一鍵編譯與驗收腳本（Kali / WSL / Linux）
# 用法：bash scripts/run_phase531_verify.sh [PROJECT_DIR]
set -euo pipefail

PROJECT_DIR="${1:-$(cd "$(dirname "$0")/.." && pwd)/PROJECT}"
LOG_DIR="${PWD}/reports/phase5.3.1"
mkdir -p "${LOG_DIR}"

echo "=== [1/6] 環境與資源檢查 ==="
nproc | tee "${LOG_DIR}/env.log"
free -h | tee -a "${LOG_DIR}/env.log"
df -h / /var/tmp | tee -a "${LOG_DIR}/env.log"

export CARGO_BUILD_JOBS=1
export CARGO_PROFILE_DEV_DEBUG=0
export CARGO_PROFILE_TEST_DEBUG=0
export TMPDIR=/var/tmp
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-/var/tmp/tronclass-p531-target}"

echo "=== [2/6] Rust 工具鏈確認（需 >= 1.89.0）==="
if ! command -v rustc >/dev/null 2>&1; then
  echo "未偵測到 rustc，嘗試透過 rustup 安裝 1.89.0 ..."
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain 1.89.0 --profile minimal
  # shellcheck disable=SC1091
  source "${HOME}/.cargo/env"
fi
rustc --version | tee "${LOG_DIR}/toolchain.log"
cargo --version | tee -a "${LOG_DIR}/toolchain.log"

cd "${PROJECT_DIR}"

echo "=== [3/6] cargo check / build（CARGO_BUILD_JOBS=1）==="
cargo check --no-default-features 2>&1 | tee "${LOG_DIR}/cargo-check.log"
cargo build 2>&1 | tee "${LOG_DIR}/cargo-build.log"

echo "=== [4/6] cargo test / clippy ==="
cargo test 2>&1 | tee "${LOG_DIR}/cargo-test.log"
if rustup component list --installed 2>/dev/null | grep -q clippy; then
  cargo clippy --all-targets 2>&1 | tee "${LOG_DIR}/cargo-clippy.log" || true
fi

echo "=== [5/6] cargo audit（若已安裝）==="
if command -v cargo-audit >/dev/null 2>&1; then
  cargo audit 2>&1 | tee "${LOG_DIR}/cargo-audit.log" || true
else
  echo "未安裝 cargo-audit，略過 CVE 掃描。" | tee "${LOG_DIR}/cargo-audit.log"
fi

echo "=== [6/6] 後端驗收腳本說明 ==="
echo "隔離本機後端啟動後，可執行："
echo "  TRONCLASS_ALLOW_INSECURE_LOCAL_HTTP=1 python3 ${PROJECT_DIR}/tools/phase53_backend_tests.py"
echo "全部日誌已寫入：${LOG_DIR}"
