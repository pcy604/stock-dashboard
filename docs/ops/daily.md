# 운영 일보 2026-12-30 (수)

작성 2026-12-30 19:12 KST · 자동 생성(`tools/ops_report.py`)

**미해결 지적 15건(중대 없음) · 신규 0 · 해소 4**

## 본부별 상태

| No. | 본부 | 판정 | 요지 |
|---|---|---|---|
| 1 | 운용본부 | 🟡 주의 | 주문 봇 12-30 정상 실행 · 보유 8종 · 기록 이후 -1.90%(12-29 종가) · 손절선 5%p 이내 아이씨티케이 |
| 2 | 미디어본부 | 🟡 주의 | 시황 한국 12-30 · 미국 12-29 · SNS 7일 발행 1건 · 승인 대기 초안 24건 |
| 3 | 제품본부 | 🟢 정상 | 화면 숫자 대조 22/22(12-30 18:53) · 고객 의견 미처리 0건 |
| 4 | 데이터센터 | 🟡 주의 | 기준값 점검 82/86(12-30) · 신선도 45/48 · 전 종목 대조 불일치 141건 · 자동 작업 실패 2개 |
| 5 | 리스크실 | 🟡 주의 | 외부 감사지 20261227 답안 대기 |

## 미해결 지적

| No. | 수준 | 소속 | 지적 사항 | 내용 | 경과(일) |
|---|---|---|---|---|---|
| 1 | 🟡 주의 | 운용본부 | [자동 작업 실패: research-ratchet](https://github.com/pcy604/stock-dashboard/actions/runs/51932944567) | 12-26 19:13 · 실패 단계: 일봉 표본(🎮 매매 실험실) | 9 |
| 2 | 🟡 주의 | 미디어본부 | SNS 발행 최근 7일 1건(기준 5건) | 승인 대기 초안 24건 | 9 |
| 3 | 🟡 주의 | 미디어본부 | SNS 게시 실패 3건 | - | 7 |
| 4 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 실전 봇 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 주문 봇이 마지막 거래일에 실제로 돌았는가 | 9 |
| 5 | 🟡 주의 | 데이터센터 | [데이터 불일치 새로 발생 99건](https://github.com/pcy604/stock-dashboard/blob/main/results/data_verify.json) | DI동일, 고려제강, 동운아나텍, 코윈로보틱스(기준 시각) / American Bitcoin Corp., Advasa Holdings, Inc., Aehr Test Systems, Astera Labs 외 41(묵은 값) / 삼천당제약, 코오롱, 고려제강, 삼성SDI 외 45(따로 받은 같은 값) / FEDEX CORP(구멍) | 5 |
| 6 | 🟡 주의 | 데이터센터 | [데이터 불일치 미해결](https://github.com/pcy604/stock-dashboard/blob/main/results/data_verify.json) | 두 화면의 시총이 서로 다른 주식 수로 계산됐다 51 / 미국 시총에 쓴 주가가 화면 현재가와 다르다 47 / 한국 1~3분기 매출 합이 연간 매출의 1.5배를 넘는다 13 / 시총 상위 300위 안인데 최근 재무가 비어 있다 11 / 한국 분기 매출이 음수다 5 / 한국 화면 현재가가 거래소 정규장 종가와 다르다 4 / 한국 한 분기 매출이 그 종목 평소의 100배↑ 또는 1/10 3 /  | 5 |
| 7 | 🟡 주의 | 데이터센터 | 자료 갱신 정지: data/krx_stock_flow.parquet | - | 3 |
| 8 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 기간 수익률 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 한국 종목 가격이 거래소 정규장 종가와 같은가 | 3 |
| 9 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 익절 래칫 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 미국·한국 각각 승자100·대조100 표본이 있고, 승자 중앙 상승이 2배 이상인가 | 3 |
| 10 | 🟡 주의 | 데이터센터 | [자동 작업 실패: weekly-profile](https://github.com/pcy604/stock-dashboard/actions/runs/52474834130) | 12-29 18:29 · 실패 단계: KR 분기재무 실패 보고 · KR 분기재무 갱신 실패 — 위 'KR 분기재무 갱신' 로그 확인(네이버 구조 변경·차단·DART 대비 불일치) | 2 |
| 11 | 🟡 주의 | 데이터센터 | 자료 갱신 정지: results/index_valuation_long.json | - | 2 |
| 12 | 🟡 주의 | 데이터센터 | 자료 갱신 정지: results/krx_extra.json | - | 2 |
| 13 | 🟡 주의 | 데이터센터 | 자동 복구 반복 실패: index-valuation-long | 3회 재실행 | 2 |
| 14 | 🟡 주의 | 데이터센터 | [기준값 점검 실패: 지수 밸류에이션(나스닥) 1건](https://github.com/pcy604/stock-dashboard/blob/main/results/known_answers.json) | 나스닥 우리 합산 PER 이 10~80배이고 최근 2주 안 값인가 | 2 |
| 15 | 🟡 주의 | 리스크실 | 12월 25일 날짜별 기록 없음 | 변경 이력은 있으나 쉬운 말 기록이 없음 — docs/diary 에 작성 | 3 |

**해소**

- 기준값 점검 실패: 퀀트 패널 1건
- 기준값 점검 실패: 가격 곡선 1건
- 기준값 점검 실패: 미국 시총 1건
- 기준값 점검 실패: 주도주 1건

## 대표 확인 사항

- [제안] Buffer 커넥터 연결 (O7)
- [작업] 감사지 답안 붙여넣기 (외부 감사) — [바로가기](https://github.com/pcy604/stock-dashboard/issues/new?template=ext-audit.md)
