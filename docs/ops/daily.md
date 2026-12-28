# 운영 일보 2026-12-28 (월)

작성 2026-12-28 19:06 KST · 자동 생성(`tools/ops_report.py`)

**미해결 지적 12건(중대 없음) · 신규 5 · 해소 4**

## 본부별 상태

| No. | 본부 | 판정 | 요지 |
|---|---|---|---|
| 1 | 운용본부 | 🟡 주의 | 주문 봇 12-28 정상 실행 · 보유 8종 · 기록 이후 -1.68%(12-24 종가) |
| 2 | 미디어본부 | 🟡 주의 | 시황 한국 12-28 · 미국 12-24 · SNS 7일 발행 2건 · 승인 대기 초안 26건 |
| 3 | 제품본부 | 🟢 정상 | 화면 숫자 대조 22/22(12-28 12:18) · 고객 의견 미처리 0건 |
| 4 | 데이터센터 | 🟡 주의 | 기준값 점검 82/86(12-28) · 신선도 47/48 · 전 종목 대조 불일치 68건 · 자동 작업 실패 2개 |
| 5 | 리스크실 | 🟡 주의 | 외부 감사지 20261227 답안 대기 |

## 미해결 지적

| No. | 수준 | 소속 | 지적 사항 | 내용 | 경과(일) |
|---|---|---|---|---|---|
| 1 | 🟡 주의 | 운용본부 | [자동 작업 실패: research-ratchet](https://github.com/pcy604/stock-dashboard/actions/runs/51932944567) | 12-26 19:13 · 실패 단계: 일봉 표본(🎮 매매 실험실) | 7 |
| 2 | 🟡 주의 | 미디어본부 | SNS 발행 최근 7일 2건(기준 5건) | 승인 대기 초안 26건 | 7 |
| 3 | 🟡 주의 | 미디어본부 | SNS 게시 실패 4건 | - | 5 |
| 4 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 실전 봇 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 주문 봇이 마지막 거래일에 실제로 돌았는가 | 7 |
| 5 | 🟡 주의 | 데이터센터 | [데이터 불일치 새로 발생 7건](https://github.com/pcy604/stock-dashboard/blob/main/results/data_verify.json) | Quince Therapeutics, Inc.(묵은 값) / Aterian, Inc., Eos Energy Enterprises, Inc., Eve Holding, Inc., Fold Holdings, Inc. 외 2(따로 받은 같은 값) | 3 |
| 6 | 🟡 주의 | 데이터센터 | [데이터 불일치 미해결](https://github.com/pcy604/stock-dashboard/blob/main/results/data_verify.json) | 미국 시총에 쓴 주가가 화면 현재가와 다르다 16 / 시총 상위 300위 안인데 최근 재무가 비어 있다 16 / 한국 1~3분기 매출 합이 연간 매출의 1.5배를 넘는다 13 / 두 화면의 시총이 서로 다른 주식 수로 계산됐다 6 / 한국 분기 매출이 음수다 5 / 한국 분기 매출이 공시와 네이버에서 2배 넘게 다르다 4 / 한국 한 분기 매출이 그 종목 평소의 100배↑ 또는 1/10 3  | 3 |
| 7 | 🟡 주의 | 데이터센터 | 자료 갱신 정지: data/krx_stock_flow.parquet | - | 1 |
| 8 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 기간 수익률 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 한국 종목 가격이 거래소 정규장 종가와 같은가 | 1 |
| 9 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 익절 래칫 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 미국·한국 각각 승자100·대조100 표본이 있고, 승자 중앙 상승이 2배 이상인가 | 1 |
| 10 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 퀀트 패널 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | market.db 백업이 Release 에 있는가 | 1 |
| 11 | 🟡 주의 | 리스크실 | [자동 작업 실패: platform-watch](https://github.com/pcy604/stock-dashboard/actions/runs/52201762308) | 12-28 10:23 · 실패 단계: L1 — 플랫폼 상태 · 워크플로 research-exhaustive 실행되지 않음 (state=disabled_manually) — 멈추는 것: 그 워크플로의 산출물 전부 / 대체: 없음 — 직접 켜거나 수동 실행 | 4 |
| 12 | 🟡 주의 | 리스크실 | 12월 25일 날짜별 기록 없음 | 변경 이력은 있으나 쉬운 말 기록이 없음 — docs/diary 에 작성 | 1 |

**해소**

- 휴장일 주문 거절 1건
- 자동 작업 실패: swing-stations
- 기준값 점검 실패: 전수 백테스트 1건
- 자동 작업 실패: daily-refresh

## 대표 확인 사항

- [제안] Buffer 커넥터 연결 (O7)
- [작업] 감사지 답안 붙여넣기 (외부 감사) — [바로가기](https://github.com/pcy604/stock-dashboard/issues/new?template=ext-audit.md)
