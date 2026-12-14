#!/usr/bin/env bash
# 리버모어 랩 원장 만들기 + 실전 켜기 (서버에서 1회). 사용: bash lab_init.sh 3000000
set -euo pipefail
source ~/.botenv; cd ~/stock-dashboard; PY=~/venv/bin/python
[ -n "${SUPABASE_URL:-}" ] && $PY tools/state_store.py pull
$PY live/bot_livermore.py --init "$1"
$PY live/bot_livermore.py --live on
[ -n "${SUPABASE_URL:-}" ] && $PY tools/state_store.py push || true
echo "✅ 리버모어 랩 원금 $1 원 · 실전 켬 "
