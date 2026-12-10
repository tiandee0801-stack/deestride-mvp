#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")/.."

for command in python3.12 node npm curl; do
  if ! command -v "$command" > /dev/null; then
    printf '请先安装 %s。\n' "$command" >&2
    exit 1
  fi
done
node -e '
  const [major, minor] = process.versions.node.split(".").map(Number)
  if (major < 22 || (major === 22 && minor < 12)) {
    console.error("请使用 Node.js 22.12 或更新版本。")
    process.exit(1)
  }
'

web_port=${DEESTRIDE_DEMO_WEB_PORT:-3000}
api_port=${DEESTRIDE_DEMO_API_PORT:-8000}
python3.12 - "$web_port" "$api_port" <<'PY'
from contextlib import ExitStack
import socket
import sys

with ExitStack() as stack:
    for raw_port in sys.argv[1:]:
        try:
            port = int(raw_port)
            if not 1024 <= port <= 65535:
                raise ValueError
            listener = stack.enter_context(socket.socket())
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", port))
            listener.listen()
        except (ValueError, OSError):
            raise SystemExit(f"本机端口 {raw_port} 无效或已被占用。请调整演示端口。")
PY

if [[ ! -x backend/.venv/bin/python ]]; then
  python3.12 -m venv backend/.venv
fi
backend/.venv/bin/python -m pip install --disable-pip-version-check --quiet -r backend/requirements.txt
if [[ ! -x frontend/node_modules/.bin/vite ]]; then
  npm --prefix frontend ci --no-fund --no-audit
fi

umask 077
demo_dir=$(mktemp -d "${TMPDIR:-/tmp}/deestride-demo.XXXXXX")
backend_pid=''
frontend_pid=''

cleanup() {
  for pid in "$frontend_pid" "$backend_pid"; do
    if [[ -n "$pid" ]]; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
  rm -rf -- "$demo_dir"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

web_origin="http://127.0.0.1:$web_port"
api_origin="http://127.0.0.1:$api_port"
demo_db="$demo_dir/demo.db"
export DATABASE_URL="sqlite:///$demo_db"
export DEESTRIDE_MEDIA_ROOT="$demo_dir/media"
export CORS_ORIGINS="$web_origin"
export APP_ENV=development LLM_PROVIDER=template

backend/.venv/bin/python -m backend.scripts.init_db
backend/.venv/bin/python -m backend.scripts.seed_faq
backend/.venv/bin/python -m backend.scripts.seed_risk_rules
backend/.venv/bin/python -m backend.scripts.seed_delivery_demo
backend/.venv/bin/python -m backend.scripts.seed_demo_evidence --database "$demo_db"

backend/.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port "$api_port" &
backend_pid=$!
(
  cd frontend
  export VITE_API_BASE_URL=/api
  export DEESTRIDE_API_PROXY_TARGET="$api_origin"
  exec ./node_modules/.bin/vite --host 127.0.0.1 --port "$web_port" --strictPort
) &
frontend_pid=$!

ready=false
for ((attempt=0; attempt<30; attempt++)); do
  if ! kill -0 "$backend_pid" "$frontend_pid" 2>/dev/null; then
    break
  fi
  if curl --noproxy '*' --silent --fail --max-time 2 --output /dev/null "$web_origin/api/system/health"; then
    ready=true
    break
  fi
  sleep 1
done
if [[ "$ready" != true ]]; then
  printf '演示启动失败。请查看上方的服务输出。\n' >&2
  exit 1
fi

printf '\n三营预览  %s/camps/preview\n学员登录  %s/login\n教练登录  %s/coach/login\n\n' "$web_origin" "$web_origin" "$web_origin"
backend/.venv/bin/python -m backend.scripts.seed_review_demo
printf '\n这些账号只在本次本机演示有效。按 Ctrl+C 停止并清理本次演示数据。\n\n'

while kill -0 "$backend_pid" "$frontend_pid" 2>/dev/null; do
  sleep 1
done
printf '演示服务已停止。\n' >&2
exit 1
