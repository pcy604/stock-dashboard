# 주문 봇 Oracle 무료 서버 이전 — 차니 작업 안내 (2026-12-15)

노트북 대신 Oracle 무료 서버가 평일 08:40·09:10(한국 시각)에 주문 봇을 돌린다.
SSH 접속·명령어 입력 없음 — 인스턴스를 만들 때 설정 한 덩어리를 붙여 넣으면 서버가 알아서 설치하고 텔레그램으로 알린다.
총 40분 정도. 1·2단계는 폰으로도 된다. 3단계(긴 키 붙여 넣기)는 PC가 편하다.

## 0. 미리 모아 둘 값 6개 (메모장에)
| 이름 | 어디서 |
|---|---|
| TOSS_CLIENT_ID · TOSS_CLIENT_SECRET | 노트북 `C:\Users\lg\Desktop\stock_screener\data\.toss_client_id` · `.toss_client_secret` (메모장으로 열기 — 인터넷 없어도 열림). 또는 토스증권 PC 웹 Open API 설정에서 재발급(재발급하면 노트북 키는 못 쓴다 — 서버로 옮길 거라 상관없음) |
| SUPABASE_KEY | https://supabase.com/dashboard/project/hkmfcdfhkxxqwssanrkk/settings/api-keys → Secret keys → Reveal (`sb_secret_…`). 노트북 `.streamlit\secrets.toml` 의 `[store] key` 와 같은 값 |
| TELEGRAM_TOKEN | 텔레그램 @BotFather → `/mybots` → @buza_alarm_bot → API Token |
| TELEGRAM_CHAT_ID | Claude 에게 물어보기(buza-bot 가입자 표에 있음) 또는 노트북 `data\.telegram_chat`. ⚠️ '@userinfobot' 류 외부 봇은 가짜가 많아 쓰지 않는다 |
| SUPABASE_URL | 이미 채워 둠 |

## 1. 가입 (10분, 폰 가능)
1. https://signup.cloud.oracle.com
2. 국가 = South Korea, **홈 리전 = South Korea Central (Seoul)** — 나중에 못 바꾼다
3. 카드 인증(소액 승인 후 취소). Always Free 범위 안에서는 청구되지 않는다.

## 2. 유료 계정(Pay As You Go)으로 전환 — 권장
무료(Always Free) 계정은 **7일간 거의 놀고 있는 서버를 회수**할 수 있다. 우리 봇은 하루 두 번 몇 초만 일한다 → 회수 대상.
전환해도 무료 범위(아래 3단계의 Micro 1대)만 쓰면 0원이다.
- 콘솔 오른쪽 위 프로필 → **Upgrade and Manage Payment** → Upgrade to Pay As You Go
- (선택) 예산 알림: ☰ → Billing & Cost Management → Budgets → 월 1,000원 초과 시 메일

## 3. 서버 만들기 (15분, PC 권장)
1. ☰ → **Compute → Instances → Create instance**
2. Name: `buza-bot`
3. **Image and shape** → Edit
   - Image: **Canonical Ubuntu 24.04**
   - Shape: **VM.Standard.E2.1.Micro** (Always Free-eligible 표시 확인)
4. Networking: 기본값 그대로(새 VCN · **Assign a public IPv4 address = 예**)
5. Add SSH keys: 기본값(키 쌍 자동 생성) → **Save private key** 눌러 저장만 해 둔다(문제 생길 때 Claude 가 쓴다)
6. 아래 **Show advanced options → Management → Initialization script → Paste cloud-init script**
   → https://github.com/pcy604/stock-dashboard/blob/main/server/cloud-init.yaml 내용을 붙여 넣고 `여기에_…` 5곳을 0번 값으로 바꾼다
7. **Create** → 상태가 RUNNING 이 되면 끝. ⚠️ 이후 **Stop 을 누르지 말 것** — 공인 IP 가 바뀐다

## 4. 텔레그램 확인 → 토스 허용 IP 등록 (5분)
1. 5~10분 뒤 @buza_alarm_bot 에서 `🖥️ [서버] 설치 완료 — 토스 연결 대기 · 공인 IP: x.x.x.x` 가 온다
2. 토스증권 PC 웹 → 설정 → Open API → **허용 IP** 에 그 IP 추가
3. 30분 안에 `🖥️ [서버] 준비 끝` 이 오면 완료 → Claude 에게 "서버 준비 끝" 한 줄
   - Claude 가 `live/SERVER_ACTIVE.txt` 를 커밋 → 노트북 봇은 다음 실행부터 스스로 건너뛴다(동시 실행 방지)
   - `live/pause.json` 삭제 → 실행 확인 감시 재개

## 안 될 때
- 10분 넘게 텔레그램이 없다 → 0번 값 중 TELEGRAM 두 개가 틀렸을 가능성. 인스턴스 화면 스크린샷을 Claude 에게
- `Supabase: ❌` → SUPABASE_KEY 확인 · `토스: ❌ 401` → 토스 키 확인
- 값을 고쳐야 하면: 인스턴스 Terminate(부트 볼륨 삭제) 후 3단계를 다시 — 5분이면 된다

## 서버가 하는 일 (참고)
`server/install.sh` 설치 → cron 평일 08:40·09:10 `server/run_bot.sh`:
git 최신화 → Supabase 원장 받기(실패하면 중단·알림) → `live/bot.py --send`(v1.9 + 리버모어) → 원장 올리기.
서버는 저장소에 쓰지 않는다. 공개본 커밋은 GitHub Actions `live-heartbeat` 의 publish 잡이 한다.
