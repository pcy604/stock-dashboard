#!/bin/bash
# 실전 주문 봇 — Oracle 무료 서버판 (2026-12-15). 노트북 run_live_bot.bat 과 같은 일을 한다.
# cron(서버 시간대 Asia/Seoul): 평일 08:40 · 09:10. 08:31~08:58 = 시가 단일가 접수, 09:05~ = 체결 확인.
#
# 원칙: 서버는 저장소 파일을 고치지 않는다(git reset 으로 늘 main 과 같게). 비공개 원장은 Supabase 가 원본 —
#       실행 전 pull, 실행 후 push. 공개본 커밋은 CI(live-heartbeat 의 publish 잡)가 한다 → 서버에 GitHub 쓰기 권한 없음.
set -u
cd "$HOME/stock-dashboard" || exit 1
set -a; . /etc/buza/bot.env; set +a
export LIVE_TRADING=ON PYTHONIOENCODING=utf-8
PY="$HOME/venv/bin/python"
LOG="$HOME/bot.log"

tg() { [ -n "${TELEGRAM_TOKEN:-}" ] && curl -s -m 10 "https://api.telegram.org/bot${TELEGRAM_TOKEN}/sendMessage" \
        --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$1" >/dev/null; }

{ git fetch -q --depth 1 origin main && git reset -q --hard origin/main; } || tg "⛔ [서버] git 갱신 실패 — 옛 코드로 계속"

# 원장·계획표 받기 — 실패하면 빈 원장으로 돌다가 덮어쓰는 사고가 나므로 멈춘다.
if ! "$PY" tools/state_store.py pull >>"$LOG" 2>&1; then
    tg "⛔ [서버] 원장 내려받기 실패 — 오늘 실행 중단 (bot.log 확인)"
    exit 1
fi

"$PY" live/bot.py --send > live/bot_last.txt 2>&1
cat live/bot_last.txt >> "$LOG"

"$PY" tools/state_store.py push >>"$LOG" 2>&1 || tg "⚠️ [서버] 원장 올리기 실패 — 다음 실행에서 다시 시도"
# 화면용 계좌 자료(잔고·입출금 = 투자 원금) — 주문이 다 끝난 뒤, 조회만. 실패해도 매매와 무관.
timeout 300 "$PY" tools/toss_account.py >>"$LOG" 2>&1 || tg "⚠️ [서버] 토스 잔고·입출금 동기화 실패(매매와 무관) — bot.log 확인"

tail -n 3000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
