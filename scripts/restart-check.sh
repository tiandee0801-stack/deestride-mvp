#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec backend/.venv/bin/python scripts/stage_2_1_restart.py "$@"
