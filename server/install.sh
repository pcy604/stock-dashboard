#!/bin/bash
# Oracle 무료 서버 설치 (2026-12-15) — cloud-init 이 root 로 한 번 부른다. 다시 불러도 안전(멱등).
#   전제: /etc/buza/bot.env 에 키 6개(cloud-init 이 써 둔다). 사람이 SSH 로 들어올 필요 없다.
set -eux
U=ubuntu; H=/home/$U
timedatectl set-timezone Asia/Seoul || true
echo Asia/Seoul > /etc/timezone || true   # 12-21: 24.04 는 /etc/timezone 을 안 고쳐 점검이 UTC 로 보였다

# 1GB 메모리 기종 — pip 설치 중 메모리 부족 방지용 스왑 2GB
if [ ! -f /swapfile ]; then fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile \
   && echo '/swapfile none swap sw 0 0' >> /etc/fstab; fi

apt-get update -y && apt-get install -y git python3-venv curl
chown root:$U /etc/buza/bot.env && chmod 640 /etc/buza/bot.env

sudo -u $U -H bash -s <<'EOS'
set -eux
cd ~
if [ ! -d stock-dashboard ]; then
  git clone --depth 1 --filter=blob:none --sparse https://github.com/pcy604/stock-dashboard
fi
cd stock-dashboard
git sparse-checkout set --no-cone '/live/' '/tools/' '/executor/' '/server/' '/*.py' '/data/krx_listing_last.csv'
git pull -q --depth 1 origin main || true
[ -d ~/venv ] || python3 -m venv ~/venv
~/venv/bin/pip install -q --upgrade pip
~/venv/bin/pip install -q requests pandas numpy yfinance
chmod +x server/run_bot.sh
( crontab -l 2>/dev/null | grep -v 'stock-dashboard/server' || true   # 12-21: 새 서버엔 예약이 없어 grep 이 1 → set -e 가 echo 전에 죽여 빈 예약표가 등록됐다
  echo '40 8 * * 1-5 bash $HOME/stock-dashboard/server/run_bot.sh'
  echo '10 9 * * 1-5 bash $HOME/stock-dashboard/server/run_bot.sh'
  echo '*/5 9-15 * * 1-5 bash $HOME/stock-dashboard/server/run_bot.sh touch'
  echo '*/30 * * * * bash -c "set -a; . /etc/buza/bot.env; set +a; cd ~/stock-dashboard && ~/venv/bin/python server/check.py" >> ~/check.log 2>&1'
) | crontab -
sudo systemctl restart cron || true      # 12-16 — 시간대 바꾼 뒤 cron 을 다시 띄워야 KST 로 돈다
bash -c "set -a; . /etc/buza/bot.env; set +a; ~/venv/bin/python server/check.py --first" >> ~/check.log 2>&1 || true
EOS
