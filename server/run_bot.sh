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

# 두 실행이 같은 원장을 동시에 만지지 않게 — 장중 손절(touch)은 앞 실행이 돌고 있으면 이번 차례를 거른다.
exec 9>"$HOME/.bot.lock"
if [ "${1:-}" = "touch" ]; then
    # 장중 손절만(5분마다, 2026-12-23). live/switch.json 의 "touch_stop": true 일 때만. 코드는 그날 08:40·09:10 에 받은 것을 쓴다.
    grep -Eq '"touch_stop": *true' live/switch.json 2>/dev/null || exit 0
    flock -n 9 || exit 0
    "$PY" tools/state_store.py pull >>"$LOG" 2>&1 || { echo "장중 손절: 원장 받기 실패" >>"$LOG"; exit 1; }
    before=$(md5sum live/ledger.json)
    "$PY" live/bot.py --touch --send >>"$LOG" 2>&1 || tg "⛔ [서버] 장중 손절 확인 실패 (bot.log 확인)"
    [ "$before" = "$(md5sum live/ledger.json)" ] || "$PY" tools/state_store.py push >>"$LOG" 2>&1 || tg "⚠️ [서버] 원장 올리기 실패 — 장중 손절 뒤"
    exit 0
fi
flock -w 240 9 || { tg "⛔ [서버] 앞 실행이 끝나지 않아 오늘 실행을 건너뜀 (bot.log 확인)"; exit 1; }

{ git fetch -q --depth 1 origin main && git reset -q --hard origin/main; } || tg "⛔ [서버] git 갱신 실패 — 옛 코드로 계속"

# 원장·계획표 받기 — 실패하면 빈 원장으로 돌다가 덮어쓰는 사고가 나므로 멈춘다.
if ! "$PY" tools/state_store.py pull >>"$LOG" 2>&1; then
    tg "⛔ [서버] 원장 내려받기 실패 — 오늘 실행 중단 (bot.log 확인)"
    exit 1
fi

"$PY" live/bot.py --send > live/bot_last.txt 2>&1
cat live/bot_last.txt >> "$LOG"

"$PY" tools/state_store.py push >>"$LOG" 2>&1 || tg "⚠️ [서버] 원장 올리기 실패 — 다음 실행에서 다시 시도"
tail -n 3000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
