#!/usr/bin/env bash
# 서버 봇 1회 실행 — cron 이 평일 08:40·09:10 KST 에 부른다. (노트북 run_live_bot.bat 과 같은 순서)
#   ① 코드 최신 ② 원장 내려받기(Supabase 가 설정됐을 때만 — 없으면 서버 디스크가 원본) — 실패하면 **봇을 돌리지 않는다**(빈 원장으로 주문하는 사고 방지)
#   ③ live/bot.py --send (v1.9 → 이어서 리버모어 랩) ④ 원장 올리기
# 시험: run_bot.sh test  → 장 밖이어도 돌리되 **모의**(LIVE_TRADING 끔), 원장은 올리지 않는다.
set -uo pipefail
source ~/.botenv
cd ~/stock-dashboard
PY=~/venv/bin/python
say() { echo "$1"; curl -s "https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage" -d chat_id="$TELEGRAM_CHAT_ID" --data-urlencode text="$1" >/dev/null; }
git checkout -q HEAD -- live/public_perf.json live/plan_public.json 2>/dev/null   # 봇이 실행마다 다시 쓰는 공개본 — 고친 채로 두면 pull 이 거절된다
git pull -q --rebase --autostash origin main || say "⚠️ 서버 봇: 최신 코드 받기 실패 — 지난 코드($(git log -1 --format='%h %cd' --date=format:'%m-%d %H:%M'))로 진행"
if [ -n "${SUPABASE_URL:-}" ]; then $PY tools/state_store.py pull; rc=$?; else rc=0; fi   # Supabase 없으면 서버 디스크가 원장 원본
if [ $rc -ne 0 ]; then
  msg="⛔ 서버 봇: 원장 내려받기 실패(rc=$rc) — 이번 실행 중단"
  echo "$msg"; curl -s "https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage" -d chat_id="$TELEGRAM_CHAT_ID" --data-urlencode text="$msg" >/dev/null
  exit 1
fi
if [ ! -s live/ledger.json ]; then
  msg="⛔ 서버 봇: v1.9 원장(live/ledger.json)이 Supabase 에 없다 — 노트북 live\\ledger.json 을 서버로 복사(scp) 먼저. 중단"
  echo "$msg"; curl -s "https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage" -d chat_id="$TELEGRAM_CHAT_ID" --data-urlencode text="$msg" >/dev/null
  exit 1
fi
if [ "${1:-}" = "test" ]; then
  unset LIVE_TRADING; $PY live/bot.py --force; exit 0
fi
export LIVE_TRADING=ON
[ -n "${SUPABASE_URL:-}" ] && { mkdir -p .state_base; touch .state_base/UNSENT; }   # 올리기까지 끝나면 지워진다 — 남아 있으면 다음 pull 이 먼저 올린다
$PY live/bot.py --send > live/bot_last.txt 2>&1; cat live/bot_last.txt
[ -n "${SUPABASE_URL:-}" ] && { $PY tools/state_store.py push || echo "⚠️ 원장 업로드 실패 — 다음 실행에서 다시"; }
cp -f live/ledger.json ~/backup_ledger_$(date +%u).json 2>/dev/null; cp -f live/ledger_livermore.json ~/backup_ledger_livermore_$(date +%u).json 2>/dev/null   # 요일별 7개 백업
exit 0
