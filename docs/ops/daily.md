# 운영 일보 2026-12-31 (목)

작성 2026-12-31 19:06 KST · 자동 생성(`tools/ops_report.py`)

**미해결 지적 13건(중대 없음) · 신규 1 · 해소 3**

## 본부별 상태

| No. | 본부 | 판정 | 요지 |
|---|---|---|---|
| 1 | 운용본부 | 🟢 정상 | 주문 봇 12-31 정상 실행 · 보유 8종 · 기록 이후 -1.73%(12-30 종가) · 손절선 5%p 이내 아이씨티케이 |
| 2 | 미디어본부 | 🟡 주의 | 시황 한국 12-30 · 미국 12-30 · SNS 7일 발행 0건 · 승인 대기 초안 23건 |
| 3 | 제품본부 | 🟢 정상 | 화면 숫자 대조 22/22(12-31 16:19) · 고객 의견 미처리 0건 |
| 4 | 데이터센터 | 🟡 주의 | 기준값 점검 83/86(12-30) · 신선도 45/48 · 전 종목 대조 불일치 65건 · 자동 작업 실패 2개 |
| 5 | 리스크실 | 🟡 주의 | 외부 감사지 20261227 답안 대기 |

## 미해결 지적

| No. | 수준 | 소속 | 지적 사항 | 내용 | 경과(일) |
|---|---|---|---|---|---|
| 1 | 🟡 주의 | 미디어본부 | SNS 발행 최근 7일 0건(기준 5건) | 승인 대기 초안 23건 | 10 |
| 2 | 🟡 주의 | 미디어본부 | SNS 게시 실패 1건 | - | 8 |
| 3 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 실전 봇 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 주문 봇이 마지막 거래일에 실제로 돌았는가 | 10 |
| 4 | 🟡 주의 | 데이터센터 | [데이터 불일치 새로 발생 17건](https://github.com/pcy604/stock-dashboard/blob/main/results/data_verify.json) | HLB이노베이션, 이엘씨, 바이넥스, 이니텍 외 13(따로 받은 같은 값) | 6 |
| 5 | 🟡 주의 | 데이터센터 | [데이터 불일치 미해결](https://github.com/pcy604/stock-dashboard/blob/main/results/data_verify.json) | 두 화면의 시총이 서로 다른 주식 수로 계산됐다 26 / 한국 1~3분기 매출 합이 연간 매출의 1.5배를 넘는다 13 / 시총 상위 300위 안인데 최근 재무가 비어 있다 11 / 한국 분기 매출이 음수다 5 / 한국 한 분기 매출이 그 종목 평소의 100배↑ 또는 1/10 3 / 최근 4분기 매출이 음수이거나 영업이익이 매출보다 크다 3 / 한국 분기 매출이 공시와 네이버에서 2배 넘게  | 6 |
| 6 | 🟡 주의 | 데이터센터 | 자료 갱신 정지: data/krx_stock_flow.parquet | - | 4 |
| 7 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 익절 래칫 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 미국·한국 각각 승자100·대조100 표본이 있고, 승자 중앙 상승이 2배 이상인가 | 4 |
| 8 | 🟡 주의 | 데이터센터 | [자동 작업 실패: weekly-profile](https://github.com/pcy604/stock-dashboard/actions/runs/52474834130) | 12-29 18:29 · 실패 단계: KR 분기재무 실패 보고 · KR 분기재무 갱신 실패 — 위 'KR 분기재무 갱신' 로그 확인(네이버 구조 변경·차단·DART 대비 불일치) | 3 |
| 9 | 🟡 주의 | 데이터센터 | 자료 갱신 정지: results/index_valuation_long.json | - | 3 |
| 10 | 🟡 주의 | 데이터센터 | 자료 갱신 정지: results/krx_extra.json | - | 3 |
| 11 | 🟡 주의 | 데이터센터 | 자동 복구 반복 실패: index-valuation-long | 4회 재실행 | 3 |
| 12 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 지수 밸류에이션(나스닥) 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 나스닥 우리 합산 PER 이 10~80배이고 최근 2주 안 값인가 | 3 |
| 13 | 🟡 주의 | 리스크실 | [자동 작업 실패: platform-watch](https://github.com/pcy604/stock-dashboard/actions/runs/52881094799) | 12-31 10:48 · 실패 단계: L1 — 플랫폼 상태 · 워크플로 research-ratchet 실행되지 않음 (예정 워크플로인데 마지막 성공이 18일 전 (허용 17일)) — 멈추는 것: 그 워크플로의 산출물 전부 / 대체: 없음 — 직접 켜거나 수동 실행 | 1 |

**해소**

- 자동 작업 실패: research-ratchet
- 기준값 점검 실패: 기간 수익률 1건
- 12월 25일 날짜별 기록 없음

## 대표 확인 사항

- [제안] Buffer 커넥터 연결 (O7)
- [작업] 감사지 답안 붙여넣기 (외부 감사) — [바로가기](https://github.com/pcy604/stock-dashboard/issues/new?template=ext-audit.md)
