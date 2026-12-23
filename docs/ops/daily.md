# 운영 일보 2026-12-23 (수)

작성 2026-12-23 22:02 KST · 자동 생성(`tools/ops_report.py`)

**미해결 지적 12건(중대 2건) · 신규 3 · 해소 1**

## 본부별 상태

| No. | 본부 | 판정 | 요지 |
|---|---|---|---|
| 1 | 운용본부 | 🔴 중대 | 보유 10종 · 기록 이후 +0.33%(12-21 종가) |
| 2 | 미디어본부 | 🟡 주의 | 시황 한국 12-23 · 미국 12-22 · SNS 7일 발행 0건 · 승인 대기 초안 40건 |
| 3 | 제품본부 | 🔴 중대 | 화면 숫자 대조 20/20(12-23 20:09) · 고객 의견 미처리 0건 |
| 4 | 데이터센터 | 🟡 주의 | 기준값 점검 74/79(12-22) · 신선도 48/48 · 자동 작업 실패 3개 |
| 5 | 리스크실 | 🟢 정상 | 외부 감사 12-22 답안 1건 · 불일치 2건 |

## 미해결 지적

| No. | 수준 | 소속 | 지적 사항 | 내용 | 경과(일) |
|---|---|---|---|---|---|
| 1 | 🔴 중대 | 운용본부 | 주문 봇 실행 기록 없음 | 기대 2026-12-23 · 마지막 2026-12-22 · 휴장일이면 정상 | 1 |
| 2 | 🔴 중대 | 제품본부 | [사이트 화면 점검 실패 2건](https://github.com/pcy604/stock-dashboard/blob/app-health/results/app_health.json) | 배포 빌드 = main / 🛡️ 내 포트폴리오 | 1 |
| 3 | 🟡 주의 | 운용본부 | 체결 확인 미완료 4건 | 대성하이텍, 대한광통신, 세종텔레콤, 엑스게이트 | 2 |
| 4 | 🟡 주의 | 운용본부 | [자동 작업 실패: research-exhaustive](https://github.com/pcy604/stock-dashboard/actions/runs/51263349024) | 12-23 20:50 · 실패 단계: 전수 탐색(US · 예산 내 한 칸씩) · US 패널 148de5c7b31900d8→0e049d5e142be006 — 종료일 2026-12-07 이전 데이터가 바뀌었다. 같은 계획표로 섞지 않는다(PLAN_VER 를 올릴 것). | 2 |
| 5 | 🟡 주의 | 운용본부 | [자동 작업 실패: research-ratchet](https://github.com/pcy604/stock-dashboard/actions/runs/50470155939) | 12-19 18:21 · 실패 단계: 종목별 래칫 백테스트 | 2 |
| 6 | 🟡 주의 | 운용본부 | 매매계획이 확정되지 않은 주봉으로 작성됨 | 작성 2026-12-22 · 지수 기준 주 2026-12-25 | 2 |
| 7 | 🟡 주의 | 미디어본부 | SNS 발행 최근 7일 0건(기준 5건) | 승인 대기 초안 40건 | 2 |
| 8 | 🟡 주의 | 데이터센터 | [자동 작업 실패: swing-stations](https://github.com/pcy604/stock-dashboard/actions/runs/50608168827) | 12-20 18:34 · 실패 단계: 역 지도 계산 · data/longcache 비어 있음 — 캐시 복원 실패 | 2 |
| 9 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 단일 스냅샷 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 종가 52주 신고가 종목이 전부 오른 종목인가 | 2 |
| 10 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 실전 봇 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 주문 봇이 마지막 거래일에 실제로 돌았는가 | 2 |
| 11 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 퀀트 패널 2건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | market.db 백업이 Release 에 있는가 / 대형주 PER 이 1년 넘게 1,000배에 고착돼 있지 않은가 | 2 |
| 12 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 전수 백테스트 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 계획표가 깨지지 않았는가 | 1 |

**해소**

- 화면 숫자 불일치 5건

## 대표 확인 사항

- [제안] Buffer 커넥터 연결 (O7)
