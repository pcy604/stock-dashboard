@echo off
chcp 65001 >nul
rem 비공개 원장을 Supabase 로 올린다 — 이전할 때 한 번만(2026-12-16).
rem   공개 저장소에 두면 안 되는 파일들(live\\ledger.json 등)의 보관소가 Supabase 다.
rem   자격은 .streamlit\\secrets.toml 의 [store] 에서 읽는다 — 이 PC 에 이미 있다.
rem   Claude 는 이 PC 에 접속하지 못하고 Supabase 자격도 갖고 있지 않다. 그래서 이것만 사람이 한다.
setlocal
set PYTHON=C:\\Users\\lg\\AppData\\Local\\Python\\bin\\python.exe
set DIR=C:\\Users\\lg\\Desktop\\stock_screener
cd /d %DIR%

echo.
echo ===== 1/4  최신 코드 받기 =====
git pull --rebase --autostash origin main
if errorlevel 1 (
    echo [중단] 원격 동기화 실패 - git status 로 확인하고 Claude 에게 그대로 보여줄 것
    pause
    exit /b 1
)

echo.
echo ===== 2/4  올리기 전 원격 상태 =====
echo   O = 원격에 없음  /  * = 있음   (내용은 찍지 않는다)
%PYTHON% tools\\state_store.py status
if errorlevel 1 (
    echo [중단] status 실패 - 위 메시지를 Claude 에게 그대로 보여줄 것
    pause
    exit /b 1
)

echo.
echo ===== 3/4  올리기 =====
%PYTHON% tools\\state_store.py seed
if errorlevel 1 (
    echo [중단] seed 실패 - 위 메시지를 Claude 에게 그대로 보여줄 것
    pause
    exit /b 1
)

echo.
echo ===== 4/4  올린 뒤 원격 상태 =====
echo   전부 * 로 바뀌었으면 성공이다.
%PYTHON% tools\\state_store.py status

echo.
echo ===== 끝 ===== 이 창의 내용을 Claude 에게 그대로 보여주면 된다.
pause
