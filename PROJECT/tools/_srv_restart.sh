#!/usr/bin/env bash
# 重啟 integration server（port 8790）。
# 注意：不要在外面直接寫 pgrep/awk 比對 "integration_server.py"，那會連自己
# 這一行 bash 命令列都比對到，然後把自己 kill 掉（已踩過兩次）。統一用這支腳本。
set -u
cd "$(dirname "$0")/.." || exit 1

# 用監聽中的 socket 找 pid（比對命令列安全）
PIDS="$(ss -tlnp 2>/dev/null | awk '/:8790 /{print $NF}' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u)"
if [ -z "${PIDS}" ]; then
  PIDS="$(fuser 8790/tcp 2>/dev/null || true)"
fi
for p in ${PIDS}; do kill -9 "${p}" 2>/dev/null || true; done
sleep 1

nohup python3 tools/integration_server.py --port 8790 > /tmp/srv.log 2>&1 &
sleep 4
tail -2 /tmp/srv.log
curl -s -o /dev/null -w "health %{http_code}\n" http://127.0.0.1:8790/admin
