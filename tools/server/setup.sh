#!/usr/bin/env bash
# Oracle Cloud 무료 서버(Ubuntu 24.04) 1회 설치 — 2026-12-14 (노트북 → 고정 IP 서버 이전, 차니 결정)
# 사용: curl -fsSL https://raw.githubusercontent.com/pcy604/stock-dashboard/main/tools/server/setup.sh | bash
set -euo pipefail
echo "== 1/5 시간대 KST · 스왑 2GB (메모리 1GB 서버에서 pandas 설치·실행 여유)"
sudo timedatectl set-timezone Asia/Seoul
if [ ! -f /swapfile ]; then sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile \
  && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null; fi
echo "== 2/5 패키지"
sudo apt-get update -qq && sudo apt-get install -y -qq git python3-venv python3-pip >/dev/null
echo "== 3/5 저장소"
cd ~ && { [ -d stock-dashboard ] || git clone -q https://github.com/pcy604/stock-dashboard.git; }
cd ~/stock-dashboard && git pull -q --rebase origin main
echo "== 4/5 파이썬 (봇에 필요한 것만)"
python3 -m venv ~/venv && ~/venv/bin/pip install -q --upgrade pip && ~/venv/bin/pip install -q requests pandas numpy pyarrow yfinance
chmod +x tools/server/*.sh
echo "== 5/5 예약 실행 (평일 08:40·09:10 주문 · 토 19:45 계획표)"
( crontab -l 2>/dev/null | grep -vE "run_bot.sh|run_plan.sh" || true
  echo "40 8 * * 1-5 $HOME/stock-dashboard/tools/server/run_bot.sh >> $HOME/bot_cron.log 2>&1"
  echo "10 9 * * 1-5 $HOME/stock-dashboard/tools/server/run_bot.sh >> $HOME/bot_cron.log 2>&1"
  echo "45 19 * * 6 $HOME/stock-dashboard/tools/server/run_plan.sh >> $HOME/bot_cron.log 2>&1" ) | crontab -
echo; echo "✅ 설치 끝. 이 서버의 공인 IP: $(curl -s ifconfig.me)  ← 토스 허용 IP 에 등록"
echo "다음: bash ~/stock-dashboard/tools/server/secrets.sh"
