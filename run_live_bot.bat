@echo off
chcp 65001 >nul
rem 실전 시범 주문 봇 — 작업 스케줄러가 평일 00:40·01:10·08:40·09:10(노트북 현지 시각) 깨운다(2026-11-09).
rem 08:31~08:58 KST = 시가 단일가 주문(09:00 시가 체결) · 09:05~15:10 = 체결 확인·재시도 · 그 밖은 '건너뜀' 한 줄.
rem   한국: 08:40·09:10 · 폴란드(겨울): 00:40·01:10 = KST 08:40·09:10.
rem 실주문 조건: live\switch.json "live": true  그리고  아래 LIVE_TRADING=ON (둘 다). 2026-11-09 차니 결정으로 ON — 끄려면 switch.json live:false 한 줄
set PYTHON=C:\Users\lg\AppData\Local\Python\bin\python.exe
set DIR=C:\Users\lg\Desktop\stock_screener
set LIVE_TRADING=ON
cd /d %DIR%
rem 2026-11-11: 노트북의 다른 작업이 data\krx_listing_last.csv(.asof)를 고치고 CI 도 같은 파일을 커밋 → autostash 되돌리기 충돌로
rem   '병합 안 된 파일'이 남아 11-10~11 봇 결과가 커밋·푸시되지 못했다. 데이터 파일은 CI 가 주인 — 노트북 수정본은 버리고 시작한다.
git rebase --abort >nul 2>&1
git checkout HEAD -- data/krx_listing_last.csv data/krx_listing_last.csv.asof >nul 2>&1
git pull --rebase --autostash origin main || echo ⛔ git pull 실패 — 노트북 저장소 확인 필요(git status)
rem 2026-12-15: 주문 봇을 Oracle 서버로 옮기면 live\SERVER_ACTIVE.txt 가 커밋된다 — 그때부터 노트북은 돌지 않는다(두 곳 동시 실행 = 원장 충돌).
if exist live\SERVER_ACTIVE.txt ( echo 서버 운용 중 — 노트북 봇 건너뜀 & exit /b 0 )
rem 2026-12-20 H3(차니 승인) — 토요일 CI 가 만든 계획표는 Supabase 에만 있다(공개 저장소에 수량이 없게). 노트북이 그걸 못 받아
rem   지난 계획표로 주문할 뻔했다. **계획표만** 받는다 — 원장(ledger·trades)은 노트북이 주인이라 받지 않는다(덮어쓰면 기록이 사라진다).
rem   실패하면 주문하지 않는다(옛 계획표로 체결하는 것보다 하루 쉬는 게 낫다).
"%PYTHON%" tools\state_store.py pull --only live/plan_latest.json live/plan_latest.md
if errorlevel 1 ( echo ⛔ 계획표 받기 실패 — 오늘 주문 안 함 > live\bot_last.txt & type live\bot_last.txt >> data\live_bot.log & exit /b 1 )
"%PYTHON%" live\bot.py --send > live\bot_last.txt 2>&1
type live\bot_last.txt >> data\live_bot.log
rem bot_last.txt = 상시 점검(Claude)이 노트북이 돌았는지 확인하는 흔적
rem 2026-11-30: 원장(ledger/trades/bot_last)은 **공개 저장소에 커밋하지 않는다** — 현금·입금·수수료가
rem   들어 있다(계좌 규모). Supabase 로 올리고, 레포에는 금액 없는 공개본만 커밋한다.
rem   .gitignore 가 막고 있으니 실수로 git add 해도 안 들어가지만, 여기서도 올리지 않는다.
"%PYTHON%" tools\state_store.py push || echo ⚠️ 원장 업로드 실패 — 나중에 tools\state_store.py push 로 다시
for %%F in (live\public_perf.json live\plan_public.json) do if exist %%F git add %%F
git diff --cached --quiet || git commit -m "auto: 실전 원장 공개본 %date%"
rem 2026-11-09: CI 자동 커밋이 앞서면 push 가 거부됐다 → 올리기 전에 받고, 실패하면 한 번 더
git pull --rebase --autostash origin main
git push origin main || (git pull --rebase --autostash origin main && git push origin main)
