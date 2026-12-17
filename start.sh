#!/usr/bin/env bash
set -u
cd "$(dirname "$0")"

if [ -n "${LABOR_AGENT_PYTHON:-}" ]; then
  exec "$LABOR_AGENT_PYTHON" run.py "$@"
fi

for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    exec "$candidate" run.py "$@"
  fi
done

echo "未找到 Python 3。请先安装任意 Python 3：https://www.python.org/downloads/"
exit 1
