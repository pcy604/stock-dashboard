#!/usr/bin/env bash
# 토요일 계획표(서버) — 원장이 서버에만 있으므로 보유 종목을 아는 계획표는 서버가 만든다(2026-12-14).
#   v1.9: live/plan.py → live/plan_latest.json · 리버모어: live/plan_livermore.py → live/plan_livermore_local.json(봇이 이것을 먼저 읽음)
set -uo pipefail
source ~/.botenv; cd ~/stock-dashboard; PY=~/venv/bin/python
git checkout -q HEAD -- live/public_perf.json live/plan_public.json 2>/dev/null
git pull -q --rebase --autostash origin main || echo "⚠️ git pull 실패 — 지난 데이터로"
$PY live/plan.py --send || echo "⚠️ v1.9 계획표 실패"
LV_LOCAL=1 $PY live/plan_livermore.py --send || echo "⚠️ 리버모어 계획표 실패"
