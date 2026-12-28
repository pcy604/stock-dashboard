## 웹사이트에 저장된 전략의 성적

정해진 매매 규칙 한 벌로 측정한 결과임. 매도가 [[30건]] 미만인 전략은 제외함.

{tab 저장된 전략의 성적 | 출처: 연구실 장부. 지수보다 우수함은 수익률이 높고 낙폭도 얕은 경우}
| 항목 | 한국 | 미국 |
|---|---:|---:|
| 집계한 전략 | {{ledger.KR.n|,}}개 | {{ledger.US.n|,}}개 |
| 전략의 연수익률 중간값 | {{ledger.KR.med|.1f}}% | {{ledger.US.med|.1f}}% |
| 지수의 연수익률 | {{ledger.KR.bm|.1f}}% | {{ledger.US.bm|.1f}}% |
| 지수보다 우수한 전략 | {{ledger.KR.beat|,}}개 ({{ledger.KR.beatp|.1f}}%) | {{ledger.US.beat|,}}개 ({{ledger.US.beatp|.1f}}%) |

지수보다 우수한 전략도 지난 뒤에 확인한 것이므로 앞으로의 성적을 뜻하지 않음. 이 낮은 성적의 일부는 매매 규칙에서 비롯됨. {% idle.KR_0.off.med > idle.KR_0.on.med && idle.US_0.off.med > idle.US_0.on.med %}조건 표본에서 규칙을 모두 끄면 중간 연수익률이 한국 대형주는 {{idle.KR_0.on.med|.1f}}%에서 {{idle.KR_0.off.med|.1f}}%로, 미국 대형주는 {{idle.US_0.on.med|.1f}}%에서 {{idle.US_0.off.med|.1f}}%로 높아짐.{% end %} 평균 투자 비중이 규칙을 켰을 때 [[30%대]]에 그친 영향이 큼. 그래도 지수({{ledger.KR.bm|.1f}}%, {{ledger.US.bm|.1f}}%)에는 못 미침.

## 규칙을 모두 없앤 시험

위 문제를 없애기 위해 손절, 이동평균 조건, 비중 상한 등 매매 규칙을 모두 뺀 상태에서 다시 시험함. 조건에 맞는 종목을 전부 사거나, 종목이 많으면 시가총액 순으로 끊음. 매년 초 그 전해까지의 성적만으로 상위 [[20개]] 전략을 고르고 다음 [[1년]]의 성적을 이어 붙임.

{fig blank | 과거 자료만으로 고른 전략과 지수의 연수익률 | 출처: 규칙을 모두 없앤 시험, 같은 금액으로 매수. 한국 [[2012~2026년]], 미국 [[2015~2026년]]. 비용과 배당 반영}

{tab 규칙을 모두 없앤 시험의 결과 | 출처: docs/research/2026-12-28_매매규칙_전면시험.md. 합격 기준은 지수보다 연 1%포인트 초과, 이긴 해 절반 초과, 재추출 90% 이상}
| 범위와 매수 비중 | 연수익률 | 지수 | 최근 [[5년]] | 지수 최근 [[5년]] | 이긴 해 | 재추출 |
|---|---:|---:|---:|---:|---:|---:|
| 한국 대형, 같은 금액 | {{blank.KR_0_0.cagr|.1f}}% | {{blank.KR_0_0.k|.1f}}% | {{blank.KR_0_0.r5|.1f}}% | {{blank.KR_0_0.k5|.1f}}% | {{blank.KR_0_0.win}}/{{blank.KR_0_0.ny}} | {{blank.KR_0_0.boot|.0f}}% |
| 한국 대형, 시총 비중 | {{blank.KR_0_m0.cagr|.1f}}% | {{blank.KR_0_m0.k|.1f}}% | {{blank.KR_0_m0.r5|.1f}}% | {{blank.KR_0_m0.k5|.1f}}% | {{blank.KR_0_m0.win}}/{{blank.KR_0_m0.ny}} | {{blank.KR_0_m0.boot|.0f}}% |
| 한국 소형, 같은 금액 | {{blank.KR_1_0.cagr|.1f}}% | {{blank.KR_1_0.k|.1f}}% | {{blank.KR_1_0.r5|.1f}}% | {{blank.KR_1_0.k5|.1f}}% | {{blank.KR_1_0.win}}/{{blank.KR_1_0.ny}} | {{blank.KR_1_0.boot|.0f}}% |
| 한국 소형, 시총 비중 | {{blank.KR_1_m0.cagr|.1f}}% | {{blank.KR_1_m0.k|.1f}}% | {{blank.KR_1_m0.r5|.1f}}% | {{blank.KR_1_m0.k5|.1f}}% | {{blank.KR_1_m0.win}}/{{blank.KR_1_m0.ny}} | {{blank.KR_1_m0.boot|.0f}}% |
| 미국 대형, 같은 금액 | {{blank.US_0_0.cagr|.1f}}% | {{blank.US_0_0.k|.1f}}% | {{blank.US_0_0.r5|.1f}}% | {{blank.US_0_0.k5|.1f}}% | {{blank.US_0_0.win}}/{{blank.US_0_0.ny}} | {{blank.US_0_0.boot|.0f}}% |
| 미국 대형, 시총 비중 | {{blank.US_0_m0.cagr|.1f}}% | {{blank.US_0_m0.k|.1f}}% | {{blank.US_0_m0.r5|.1f}}% | {{blank.US_0_m0.k5|.1f}}% | {{blank.US_0_m0.win}}/{{blank.US_0_m0.ny}} | {{blank.US_0_m0.boot|.0f}}% |
| 미국 중소형, 같은 금액 | {{blank.US_1_0.cagr|.1f}}% | {{blank.US_1_0.k|.1f}}% | {{blank.US_1_0.r5|.1f}}% | {{blank.US_1_0.k5|.1f}}% | {{blank.US_1_0.win}}/{{blank.US_1_0.ny}} | {{blank.US_1_0.boot|.0f}}% |

{% blank.KR_1_0.cagr > blank.KR_1_0.k && blank.KR_0_0.cagr < blank.KR_0_0.k && blank.US_0_0.cagr < blank.US_0_0.k && blank.US_1_0.cagr < blank.US_1_0.k %}합격 기준을 충족한 범위는 한국 소형주뿐임.{% end %} 미국 [[3억 달러]] 미만 종목은 상장폐지된 회사가 자료에 없어 결과를 신뢰하지 않으며 표에서 제외함. 이 시험은 팩터 [[1·2개]] 조합까지이며, [[3개]] 이상은 아직 규칙 없이 시험하지 않음.

## 보유 기간별 수익률

매주 조건에 맞는 종목을 전부 사서 정해진 기간 뒤에 판 결과임. 평균은 모든 주의 결과를 더해 나눈 값이고, 중앙값은 줄 세웠을 때 가운데 값임.

{tab 지수와 전 종목의 보유 기간별 수익률 | 출처: 보유 기간별 수익률 지도. 매매 비용 반영 전, 같은 금액으로 매수}
| 시장과 보유 기간 | 지수 평균 | 지수 중앙값 | 전 종목 평균 | 전 종목 중앙값 | 평균으로 지수를 이긴 구간 | 중앙값으로 이긴 구간 |
|---|---:|---:|---:|---:|---:|---:|
| 한국 [[3개월]] | {{hold.KR.m3.idx|.1f}}% | {{hold.KR.m3.idxm|.1f}}% | {{hold.KR.m3.all|.1f}}% | {{hold.KR.m3.allm|.1f}}% | {{hold.KR.m3.win}}/{{hold.KR.m3.n}} | {{hold.KR.m3.winm}}/{{hold.KR.m3.n}} |
| 한국 [[1년]] | {{hold.KR.y1.idx|.1f}}% | {{hold.KR.y1.idxm|.1f}}% | {{hold.KR.y1.all|.1f}}% | {{hold.KR.y1.allm|.1f}}% | {{hold.KR.y1.win}}/{{hold.KR.y1.n}} | {{hold.KR.y1.winm}}/{{hold.KR.y1.n}} |
| 한국 [[2년]] | {{hold.KR.y2.idx|.1f}}% | {{hold.KR.y2.idxm|.1f}}% | {{hold.KR.y2.all|.1f}}% | {{hold.KR.y2.allm|.1f}}% | {{hold.KR.y2.win}}/{{hold.KR.y2.n}} | {{hold.KR.y2.winm}}/{{hold.KR.y2.n}} |
| 미국 [[3개월]] | {{hold.US.m3.idx|.1f}}% | {{hold.US.m3.idxm|.1f}}% | {{hold.US.m3.all|.1f}}% | {{hold.US.m3.allm|.1f}}% | {{hold.US.m3.win}}/{{hold.US.m3.n}} | {{hold.US.m3.winm}}/{{hold.US.m3.n}} |
| 미국 [[1년]] | {{hold.US.y1.idx|.1f}}% | {{hold.US.y1.idxm|.1f}}% | {{hold.US.y1.all|.1f}}% | {{hold.US.y1.allm|.1f}}% | {{hold.US.y1.win}}/{{hold.US.y1.n}} | {{hold.US.y1.winm}}/{{hold.US.y1.n}} |
| 미국 [[2년]] | {{hold.US.y2.idx|.1f}}% | {{hold.US.y2.idxm|.1f}}% | {{hold.US.y2.all|.1f}}% | {{hold.US.y2.allm|.1f}}% | {{hold.US.y2.win}}/{{hold.US.y2.n}} | {{hold.US.y2.winm}}/{{hold.US.y2.n}} |

{% hold.KR.y1.idx > hold.KR.y1.idxm %}한국은 평균이 중앙값보다 크게 높음. 일부 시기의 급등이 평균을 끌어올린 것으로, 평균만큼의 수익을 보통의 결과로 기대하기 어려움.{% end %} 보유 중 최대 낙폭은 [[1년]] 평균 기준 코스피 {{hold.KR.y1.imdd|.1f}}%, 한국 전 종목 {{hold.KR.y1.mdd|.1f}}%, 변동성 하위 [[10%]] {{hold.KR.vol.mdd|.1f}}%임.

## 수익률과 관계가 큰 팩터

매주 팩터의 순위와 이후 [[3개월]] 수익률의 순위가 얼마나 함께 움직였는지 계산함. [[0]]이면 관계가 없고, 음수이면 값이 낮을수록 이후 수익률이 높았다는 뜻임. 주식에서는 [[5]] 안팎도 의미 있는 크기로 봄.

{tab 팩터 순위와 3개월 수익률 순위의 상관 | 출처: research/redesign/factor_ic.py. 상관계수에 100을 곱한 값. t값은 우연과 구별되는 정도로 절댓값 2 이상을 기준으로 봄}
| 팩터 | 한국 상관 | 한국 t값 | 한국 같은 방향인 해 | 미국 상관 | 미국 t값 |
|---|---:|---:|---:|---:|---:|
| 변동성 | {{ic.KR.vol:26.ic|.1f}} | {{ic.KR.vol:26.t|.1f}} | {{ic.KR.vol:26.ok}}/{{ic.KR.vol:26.ny}} | {{ic.US.vol:26.ic|.1f}} | {{ic.US.vol:26.t|.1f}} |
| PBR | {{ic.KR.pbr.ic|.1f}} | {{ic.KR.pbr.t|.1f}} | {{ic.KR.pbr.ok}}/{{ic.KR.pbr.ny}} | {{ic.US.pbr.ic|.1f}} | {{ic.US.pbr.t|.1f}} |
| PSR | {{ic.KR.psr.ic|.1f}} | {{ic.KR.psr.t|.1f}} | {{ic.KR.psr.ok}}/{{ic.KR.psr.ny}} | {{ic.US.psr.ic|.1f}} | {{ic.US.psr.t|.1f}} |
| [[52주]] 고점 대비 | {{ic.KR.dist_hi:52.ic|.1f}} | {{ic.KR.dist_hi:52.t|.1f}} | {{ic.KR.dist_hi:52.ok}}/{{ic.KR.dist_hi:52.ny}} | {{ic.US.dist_hi:52.ic|.1f}} | {{ic.US.dist_hi:52.t|.1f}} |
| PER | {{ic.KR.per.ic|.1f}} | {{ic.KR.per.t|.1f}} | {{ic.KR.per.ok}}/{{ic.KR.per.ny}} | {{ic.US.per.ic|.1f}} | {{ic.US.per.t|.1f}} |
| ROE | {{ic.KR.roe.ic|.1f}} | {{ic.KR.roe.t|.1f}} | {{ic.KR.roe.ok}}/{{ic.KR.roe.ny}} | {{ic.US.roe.ic|.1f}} | {{ic.US.roe.t|.1f}} |
| 영업이익률 | {{ic.KR.opm.ic|.1f}} | {{ic.KR.opm.t|.1f}} | {{ic.KR.opm.ok}}/{{ic.KR.opm.ny}} | {{ic.US.opm.ic|.1f}} | {{ic.US.opm.t|.1f}} |
| 영업이익 증가율 | {{ic.KR.op_yoy.ic|.1f}} | {{ic.KR.op_yoy.t|.1f}} | {{ic.KR.op_yoy.ok}}/{{ic.KR.op_yoy.ny}} | {{ic.US.op_yoy.ic|.1f}} | {{ic.US.op_yoy.t|.1f}} |
| 매출 증가율(전 분기) | {{ic.KR.rev_qoq.ic|.1f}} | {{ic.KR.rev_qoq.t|.1f}} | {{ic.KR.rev_qoq.ok}}/{{ic.KR.rev_qoq.ny}} | {{ic.US.rev_qoq.ic|.1f}} | {{ic.US.rev_qoq.t|.1f}} |

한국의 관계는 강하고 여러 해에 걸쳐 방향이 같음. 다만 상관이 크다고 지수를 이기는 것은 아님. 전 기간을 보고 계산한 값이며 비용을 반영하지 않음. 미국은 매출 증가율만 기준을 약간 넘으나, [[22개]]를 함께 보면 하나쯤은 우연히 나올 수 있는 수준임.

## 한국 소형주 전략

시가총액 하위 [[20%]] 종목을 대상으로 별도 시험한 결과임. 매년 과거 자료만으로 고른 [[1위]] 전략을 [[20종목]]으로 운용하고, 편도 비용 [[0.5%]]를 반영함.

{fig curve | [[2012년]]에 투자한 돈의 변화 | 출처: research/redesign/alloc.py. 세로축은 배수이며 한 칸이 약 세 배인 눈금}

성적이 좋은 만큼 위험과 한계도 큼.

- {% alloc.s.r5 < alloc.k.r5 %}**최근 부진**: 최근 [[5년]] 연수익률은 {{alloc.s.r5|.1f}}%로 KODEX [[200]]({{alloc.k.r5|.1f}}%)을 하회함.{% end %}
- **소수의 급등에 의존**: 한 주의 상승을 [[30%]]까지만 인정하면 연수익률이 [[10%]] 수준으로 낮아짐.
- **시작 시점의 영향**: 교체 주를 달리하면 연수익률이 {{alloc.offset.slo|.1f}}~{{alloc.offset.shi|.1f}}% 사이에서 달라짐.
- **거래 규모의 한계**: 고른 종목의 하루 거래대금 중간값이 약 [[0.7억 원]]으로, 큰 금액은 같은 가격에 사고팔기 어려움.
- **미확인**: 관리종목을 제외하지 않았고, 상장 유지 기준 강화의 영향을 확인하지 못함.

## 검토 중인 운용안

{tab 자산 배분별 성적 | 출처: research/redesign/alloc.py. 2012~2026년, 12주마다 비중 조정, 현금 이자 없음, 미국 지수는 원화 기준}
| 구성 | 연수익률 | 최대 낙폭 | 최근 [[5년]] 연수익률 |
|---|---:|---:|---:|
| 소형주 전략·KODEX [[200]]·S&P [[500]]·현금 각 [[25%]] | {{alloc.m25.cagr|.1f}}% | {{alloc.m25.mdd|.1f}}% | {{alloc.m25.r5|.1f}}% |
| 소형주 전략·KODEX [[200]]·S&P [[500]] 각 [[33%]] | {{alloc.no.cagr|.1f}}% | {{alloc.no.mdd|.1f}}% | {{alloc.no.r5|.1f}}% |
| KODEX [[200]] [[35%]]·S&P [[500]] [[35%]]·현금 [[30%]] | {{alloc.idx.cagr|.1f}}% | {{alloc.idx.mdd|.1f}}% | {{alloc.idx.r5|.1f}}% |
| KODEX [[200]]만 | {{alloc.k.cagr|.1f}}% | {{alloc.k.mdd|.1f}}% | {{alloc.k.r5|.1f}}% |
| S&P [[500]]만 | {{alloc.u.cagr|.1f}}% | {{alloc.u.mdd|.1f}}% | {{alloc.u.r5|.1f}}% |

[[25%]]씩 나누는 안은 성적이 가장 좋아서가 아니라 구성이 단순하고 낙폭이 얕아 검토함. S&P [[500]]만 보유한 성적과 차이가 크지 않으며, 최근 [[5년]]은 오히려 낮음. 운용 여부와 비중은 확정되지 않음.

## 결론의 한계

- 가능한 모든 전략을 시험한 것이 아님. 시험하지 않은 조합에서 다른 결과가 나올 수 있음.
- 미국은 상장폐지 종목이 빠져 있어 실제보다 좋게 나왔을 수 있음.
- 한국 소형주는 대형주 결과를 본 뒤 범위를 넓힌 시험임. 처음부터 계획한 시험보다 우연의 가능성이 큼.
- 세금은 반영하지 않음.
