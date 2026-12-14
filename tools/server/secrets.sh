#!/usr/bin/env bash
# 비밀값 입력 → ~/.botenv (이 서버에만, 권한 600). 화면에 안 보이게 입력받는다.
set -euo pipefail
ask() { local v; read -r -s -p "$1: " v; echo; printf '%s' "$v"; }
TID=$(ask "토스 client_id (노트북 data\\.toss_client_id)")
TSEC=$(ask "토스 client_secret (노트북 data\\.toss_client_secret)")
TG=$(ask "텔레그램 봇 토큰 (노트북 data\\.telegram_token)")
read -r -p "텔레그램 chat id (숫자): " CHAT
SBU=$(ask "Supabase url (노트북 .streamlit\\secrets.toml [store] url)")
SBK=$(ask "Supabase key (같은 곳 [store] key)")
umask 077
cat > ~/.botenv <<EOT
export TOSS_CLIENT_ID='$TID'
export TOSS_CLIENT_SECRET='$TSEC'
export TELEGRAM_TOKEN='$TG'
export TELEGRAM_CHAT_ID='$CHAT'
export SUPABASE_URL='$SBU'
export SUPABASE_KEY='$SBK'
EOT
echo "✅ ~/.botenv 저장. 확인: bash ~/stock-dashboard/tools/server/run_bot.sh test"
