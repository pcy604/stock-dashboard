## 지수보다 좋은 전략의 수

규칙을 모두 없앤 시험과 모두 섞은 시험에서 같은 기간의 지수보다 성적이 좋은 조합을 셈. 전 기간을 다 본 뒤에 센 수이므로 미리 고를 수 있었다는 뜻은 아님.

{tab 지수보다 성적이 좋은 조합의 수 | 출처: 규칙을 모두 없앤 시험(같은 금액)과 모두 섞은 시험. 지수는 코스피와 S&P 500}
| 시험과 범위 | 조합 | 중간 연수익률 | 지수보다 수익률이 높음 | 낙폭도 더 얕음 | 연 [[20%]] 이상, 낙폭 [[25%]] 이내 |
|---|---:|---:|---:|---:|---:|
| 규칙 없음, 한국 대형 | {{win.KR_0.n|,}}개 | {{win.KR_0.med|.1f}}% | {{win.KR_0.ret|,}}개 ({{win.KR_0.retp|.1f}}%) | {{win.KR_0.both|,}}개 ({{win.KR_0.bothp|.2f}}%) | {{win.KR_0.c20|,}}개 |
| 규칙 없음, 한국 소형 | {{win.KR_1.n|,}}개 | {{win.KR_1.med|.1f}}% | {{win.KR_1.ret|,}}개 ({{win.KR_1.retp|.1f}}%) | {{win.KR_1.both|,}}개 ({{win.KR_1.bothp|.2f}}%) | {{win.KR_1.c20|,}}개 |
| 규칙 없음, 미국 대형 | {{win.US_0.n|,}}개 | {{win.US_0.med|.1f}}% | {{win.US_0.ret|,}}개 ({{win.US_0.retp|.1f}}%) | {{win.US_0.both|,}}개 ({{win.US_0.bothp|.2f}}%) | {{win.US_0.c20|,}}개 |
| 규칙 없음, 미국 중소형 | {{win.US_1.n|,}}개 | {{win.US_1.med|.1f}}% | {{win.US_1.ret|,}}개 ({{win.US_1.retp|.1f}}%) | {{win.US_1.both|,}}개 ({{win.US_1.bothp|.2f}}%) | {{win.US_1.c20|,}}개 |
| 모두 섞음, 한국 | {{mix.KR.n|,}}개 | {{mix.KR.med|.1f}}% | {{mix.KR.ret|,}}개 ({{mix.KR.retp|.1f}}%) | {{mix.KR.both|,}}개 ({{mix.KR.bothp|.2f}}%) | {{mix.KR.c20|,}}개 |
| 모두 섞음, 미국 | {{mix.US.n|,}}개 | {{mix.US.med|.1f}}% | {{mix.US.ret|,}}개 ({{mix.US.retp|.1f}}%) | {{mix.US.both|,}}개 ({{mix.US.bothp|.2f}}%) | {{mix.US.c20|,}}개 |

지수보다 좋은 전략은 수만 개가 존재함. {% win.KR_1.retp > win.KR_0.retp && win.US_1.retp > win.US_0.retp %}두 나라 모두 시가총액이 작은 쪽에서 비율이 높음.{% end %} 다만 어느 것이 앞으로도 좋을지는 별개의 문제이며, 아래에서 과거 자료만으로 골라냈을 때의 성적을 확인함.

## 규칙을 모두 없앤 시험

손절, 이동평균 조건, 비중 상한 등 매매 규칙을 모두 뺀 상태에서 시험함. 조건에 맞는 종목을 전부 사거나, 종목이 많으면 시가총액 순으로 끊음. 매년 초 그 전해까지의 성적만으로 상위 [[20개]] 전략을 고르고 다음 [[1년]]의 성적을 이어 붙임.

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

{% blank.KR_1_0.cagr > blank.KR_1_0.k && blank.KR_0_0.cagr < blank.KR_0_0.k && blank.US_0_0.cagr < blank.US_0_0.k && blank.US_1_0.cagr < blank.US_1_0.k %}합격 기준을 충족한 범위는 한국 소형주뿐임.{% end %} 미국 [[3억 달러]] 미만 종목은 상장폐지된 회사가 자료에 없어 결과를 신뢰하지 않으며 표에서 제외함. 이 시험은 팩터 [[1·2개]] 조합까지이며, [[3개]] 이상은 모두 섞은 시험에서 확인함.

## 조건과 규칙을 모두 섞은 시험

종목 조건, 담는 방법, 매도, 시장, 시기를 한 번에 무작위로 뽑은 결과임. 어떤 값도 기본으로 두지 않음.

{tab 모두 섞은 시험의 결과 | 출처: research/redesign/mix.py, mix_judge.py. 매도 30건 이상인 조합만 집계}
| 시장 | 뽑은 조합 | 집계한 조합 | 중간 연수익률 | 지수 | 지수보다 수익률이 높음 | 낙폭도 얕음 |
|---|---:|---:|---:|---:|---:|---:|
| 한국 | {{mix.KR.total|,}}개 | {{mix.KR.n|,}}개 | {{mix.KR.med|.1f}}% | {{mix.KR.bm|.1f}}% | {{mix.KR.ret|,}}개 ({{mix.KR.retp|.1f}}%) | {{mix.KR.both|,}}개 ({{mix.KR.bothp|.1f}}%) |
| 미국 | {{mix.US.total|,}}개 | {{mix.US.n|,}}개 | {{mix.US.med|.1f}}% | {{mix.US.bm|.1f}}% | {{mix.US.ret|,}}개 ({{mix.US.retp|.1f}}%) | {{mix.US.both|,}}개 ({{mix.US.bothp|.1f}}%) |

무작위 조합의 중간 성적이 낮은 이유는 평균 투자 비중이 한국 {{mix.KR.inv|.0f}}%, 미국 {{mix.US.inv|.0f}}%에 그쳐 현금이 많이 남고, 매도 조건이 겹칠수록 거래 비용이 늘기 때문임. 매년 그 전해까지의 성적만 보고 상위 [[20개]]를 고르면 연수익률은 한국 {{mix.KR.wf.cagr|.1f}}%(지수 {{mix.KR.wf.k|.1f}}%, 재추출 {{mix.KR.wf.boot|.0f}}%), 미국 {{mix.US.wf.cagr|.1f}}%(지수 {{mix.US.wf.k|.1f}}%, 재추출 {{mix.US.wf.boot|.0f}}%)임. {% mix.KR.wf.boot >= 90 && mix.US.wf.boot < 90 && mix.KR.wf_big.boot < 90 %}한국은 합격 기준을 충족하고 미국은 충족하지 못함. 다만 한국의 성적은 소형주에서 나옴. 시가총액 [[1,000억 원]] 이상만 담는 조합으로 좁히면 연 {{mix.KR.wf_big.cagr|.1f}}%, 재추출 {{mix.KR.wf_big.boot|.0f}}%로 떨어짐.{% end %} {% mix.KR.wf.r5 < mix.KR.wf.k5 %}최근 [[5년]]도 연 {{mix.KR.wf.r5|.1f}}%로 지수({{mix.KR.wf.k5|.1f}}%)에 크게 뒤처짐.{% end %}

{tab 매도와 시장 조건별 성적 | 출처: 모두 섞은 시험. 그 조건이 들어간 조합 전체의 중간값과 지수보다 수익률이 높은 비율}
| 조건 | 한국 중간 수익률 | 한국 지수 초과 | 미국 중간 수익률 | 미국 지수 초과 |
|---|---:|---:|---:|---:|
| 매도 조건 없음 | {{axis.KR.none.c|.1f}}% | {{axis.KR.none.w|.1f}}% | {{axis.US.none.c|.1f}}% | {{axis.US.none.w|.1f}}% |
| 매수가 대비 하락 | {{axis.KR.stop.c|.1f}}% | {{axis.KR.stop.w|.1f}}% | {{axis.US.stop.c|.1f}}% | {{axis.US.stop.w|.1f}}% |
| 고점 대비 [[20%]] 이내 하락 | {{axis.KR.trail1.c|.1f}}% | {{axis.KR.trail1.w|.1f}}% | {{axis.US.trail1.c|.1f}}% | {{axis.US.trail1.w|.1f}}% |
| 고점 대비 [[20%]] 넘는 하락 | {{axis.KR.trail2.c|.1f}}% | {{axis.KR.trail2.w|.1f}}% | {{axis.US.trail2.c|.1f}}% | {{axis.US.trail2.w|.1f}}% |
| 목표 수익 | {{axis.KR.target.c|.1f}}% | {{axis.KR.target.w|.1f}}% | {{axis.US.target.c|.1f}}% | {{axis.US.target.w|.1f}}% |
| 보유 기간 | {{axis.KR.hold.c|.1f}}% | {{axis.KR.hold.w|.1f}}% | {{axis.US.hold.c|.1f}}% | {{axis.US.hold.w|.1f}}% |
| [[5일선]] 이탈 | {{axis.KR.d5.c|.1f}}% | {{axis.KR.d5.w|.1f}}% | {{axis.US.d5.c|.1f}}% | {{axis.US.d5.w|.1f}}% |
| [[20일선]] 이탈 | {{axis.KR.d20.c|.1f}}% | {{axis.KR.d20.w|.1f}}% | {{axis.US.d20.c|.1f}}% | {{axis.US.d20.w|.1f}}% |
| [[60일선]] 이탈 | {{axis.KR.d60.c|.1f}}% | {{axis.KR.d60.w|.1f}}% | {{axis.US.d60.c|.1f}}% | {{axis.US.d60.w|.1f}}% |
| [[5주선]] 이탈 | {{axis.KR.w5.c|.1f}}% | {{axis.KR.w5.w|.1f}}% | {{axis.US.w5.c|.1f}}% | {{axis.US.w5.w|.1f}}% |
| [[20주선]] 이탈 | {{axis.KR.w20.c|.1f}}% | {{axis.KR.w20.w|.1f}}% | {{axis.US.w20.c|.1f}}% | {{axis.US.w20.w|.1f}}% |
| [[40주선]] 이탈 | {{axis.KR.w40.c|.1f}}% | {{axis.KR.w40.w|.1f}}% | {{axis.US.w40.c|.1f}}% | {{axis.US.w40.w|.1f}}% |
| 상대강도 하락 | {{axis.KR.rs.c|.1f}}% | {{axis.KR.rs.w|.1f}}% | {{axis.US.rs.c|.1f}}% | {{axis.US.rs.w|.1f}}% |
| MACD 하락 전환 | {{axis.KR.macd.c|.1f}}% | {{axis.KR.macd.w|.1f}}% | {{axis.US.macd.c|.1f}}% | {{axis.US.macd.w|.1f}}% |
| RSI 과열 | {{axis.KR.rsi.c|.1f}}% | {{axis.KR.rsi.w|.1f}}% | {{axis.US.rsi.c|.1f}}% | {{axis.US.rsi.w|.1f}}% |
| [[52주]] 고점과의 거리 | {{axis.KR.hi.c|.1f}}% | {{axis.KR.hi.w|.1f}}% | {{axis.US.hi.c|.1f}}% | {{axis.US.hi.w|.1f}}% |
| 순위 이탈 | {{axis.KR.rank.c|.1f}}% | {{axis.KR.rank.w|.1f}}% | {{axis.US.rank.c|.1f}}% | {{axis.US.rank.w|.1f}}% |
| 매수 조건 이탈 | {{axis.KR.cond.c|.1f}}% | {{axis.KR.cond.w|.1f}}% | {{axis.US.cond.c|.1f}}% | {{axis.US.cond.w|.1f}}% |
| 시장 조건 없음 | {{axis.KR.mk0.c|.1f}}% | {{axis.KR.mk0.w|.1f}}% | {{axis.US.mk0.c|.1f}}% | {{axis.US.mk0.w|.1f}}% |
| 지수 이동평균 | {{axis.KR.mk_ma.c|.1f}}% | {{axis.KR.mk_ma.w|.1f}}% | {{axis.US.mk_ma.c|.1f}}% | {{axis.US.mk_ma.w|.1f}}% |
| 오르는 종목의 비율 | {{axis.KR.mk_br.c|.1f}}% | {{axis.KR.mk_br.w|.1f}}% | {{axis.US.mk_br.c|.1f}}% | {{axis.US.mk_br.w|.1f}}% |
| 시장 변동성 | {{axis.KR.mk_vol.c|.1f}}% | {{axis.KR.mk_vol.w|.1f}}% | {{axis.US.mk_vol.c|.1f}}% | {{axis.US.mk_vol.w|.1f}}% |
| 지수 상승률 | {{axis.KR.mk_mom.c|.1f}}% | {{axis.KR.mk_mom.w|.1f}}% | {{axis.US.mk_mom.c|.1f}}% | {{axis.US.mk_mom.w|.1f}}% |
| 지수 낙폭 | {{axis.KR.mk_dd.c|.1f}}% | {{axis.KR.mk_dd.w|.1f}}% | {{axis.US.mk_dd.c|.1f}}% | {{axis.US.mk_dd.w|.1f}}% |

{% axis.KR.d5.c < axis.KR.none.c && axis.US.d5.c < axis.US.none.c %}이동평균선은 짧을수록 성적이 나쁨. [[5일선]] 이탈로 파는 조합은 매매가 잦아 비용이 쌓이면서 두 시장 모두 가장 낮은 성적을 기록함.{% end %} 매도 조건을 하나도 두지 않은 조합의 중간 성적이 어떤 매도 조건을 넣은 조합보다 높음. 시장 조건은 한국에서 낙폭을 줄이는 데 도움이 되지만, 지수를 넘는 비율은 두 시장 모두 낮아짐. 한 조합에 여러 조건이 함께 들어가므로 이 표는 조건 하나만의 효과가 아니라 평균적인 경향임.

{tab 담는 방법과 시기별 성적 | 출처: 모두 섞은 시험}
| 조건 | 한국 중간 수익률 | 한국 지수 초과 | 미국 중간 수익률 | 미국 지수 초과 |
|---|---:|---:|---:|---:|
| 보유 [[5~10종목]] | {{axis.KR.n1.c|.1f}}% | {{axis.KR.n1.w|.1f}}% | {{axis.US.n1.c|.1f}}% | {{axis.US.n1.w|.1f}}% |
| 보유 [[11~20종목]] | {{axis.KR.n2.c|.1f}}% | {{axis.KR.n2.w|.1f}}% | {{axis.US.n2.c|.1f}}% | {{axis.US.n2.w|.1f}}% |
| 보유 [[21~35종목]] | {{axis.KR.n3.c|.1f}}% | {{axis.KR.n3.w|.1f}}% | {{axis.US.n3.c|.1f}}% | {{axis.US.n3.w|.1f}}% |
| 보유 [[36~50종목]] | {{axis.KR.n4.c|.1f}}% | {{axis.KR.n4.w|.1f}}% | {{axis.US.n4.c|.1f}}% | {{axis.US.n4.w|.1f}}% |
| 처음 비중 [[5%]] 이하 | {{axis.KR.w1.c|.1f}}% | {{axis.KR.w1.w|.1f}}% | {{axis.US.w1.c|.1f}}% | {{axis.US.w1.w|.1f}}% |
| 처음 비중 [[5~10%]] | {{axis.KR.w2.c|.1f}}% | {{axis.KR.w2.w|.1f}}% | {{axis.US.w2.c|.1f}}% | {{axis.US.w2.w|.1f}}% |
| 처음 비중 [[10%]] 초과 | {{axis.KR.w3.c|.1f}}% | {{axis.KR.w3.w|.1f}}% | {{axis.US.w3.c|.1f}}% | {{axis.US.w3.w|.1f}}% |
| 추가 매수 없음 | {{axis.KR.add0.c|.1f}}% | {{axis.KR.add0.w|.1f}}% | {{axis.US.add0.c|.1f}}% | {{axis.US.add0.w|.1f}}% |
| 추가 매수 있음 | {{axis.KR.add1.c|.1f}}% | {{axis.KR.add1.w|.1f}}% | {{axis.US.add1.c|.1f}}% | {{axis.US.add1.w|.1f}}% |
| [[1~4주]]마다 다시 고름 | {{axis.KR.R1.c|.1f}}% | {{axis.KR.R1.w|.1f}}% | {{axis.US.R1.c|.1f}}% | {{axis.US.R1.w|.1f}}% |
| [[5~12주]]마다 | {{axis.KR.R2.c|.1f}}% | {{axis.KR.R2.w|.1f}}% | {{axis.US.R2.c|.1f}}% | {{axis.US.R2.w|.1f}}% |
| [[13~26주]]마다 | {{axis.KR.R3.c|.1f}}% | {{axis.KR.R3.w|.1f}}% | {{axis.US.R3.c|.1f}}% | {{axis.US.R3.w|.1f}}% |
| [[27~52주]]마다 | {{axis.KR.R4.c|.1f}}% | {{axis.KR.R4.w|.1f}}% | {{axis.US.R4.c|.1f}}% | {{axis.US.R4.w|.1f}}% |
| [[12개월]] 모두 투자 | {{axis.KR.mo12.c|.1f}}% | {{axis.KR.mo12.w|.1f}}% | {{axis.US.mo12.c|.1f}}% | {{axis.US.mo12.w|.1f}}% |
| [[8~11개월]] 투자 | {{axis.KR.mo8.c|.1f}}% | {{axis.KR.mo8.w|.1f}}% | {{axis.US.mo8.c|.1f}}% | {{axis.US.mo8.w|.1f}}% |
| [[7개월]] 이하 투자 | {{axis.KR.mo7.c|.1f}}% | {{axis.KR.mo7.w|.1f}}% | {{axis.US.mo7.c|.1f}}% | {{axis.US.mo7.w|.1f}}% |

보유 종목 수와 추가 매수 여부는 중간 성적에 거의 영향을 주지 않음. 처음 비중이 크고, 다시 고르는 주기가 길고, 일 년 내내 투자할수록 성적이 나은 경향이 있음.

## 운용 후보의 재시험

[[12월 29일]]까지 쓰던 매매 규칙 한 벌로 측정한 성적에서 연수익률이 높고 낙폭이 얕은 전략을 골라, 조건을 조금씩 바꿔도 성적이 유지되는지 확인함.

{tab 미국 연 30% 전략의 재시험 | 출처: research/redesign/jan.py. 매출 증가율 상위 10%, MACD 30~40% 구간, 5주선 위}
| 바꾼 내용 | 연수익률 | 최대 낙폭 |
|---|---:|---:|
| 저장된 그대로: [[5종목]], 고점 대비 [[17%]] 하락 시 매도 | {{cand.old.base.c|.1f}}% | {{cand.old.base.mdd|.1f}}% |
| 매도 기준을 [[12%]]로 변경 | {{cand.old.t12.c|.1f}}% | {{cand.old.t12.mdd|.1f}}% |
| 매도 기준을 [[20%]]로 변경 | {{cand.old.t20.c|.1f}}% | {{cand.old.t20.mdd|.1f}}% |
| [[10종목]]에 [[10%]]씩 투자 | {{cand.old.n10.c|.1f}}% | {{cand.old.n10.mdd|.1f}}% |
| [[2010년]]부터 측정 | {{cand.old.y10.c|.1f}}% | {{cand.old.y10.mdd|.1f}}% |
| 순위를 시장 전체에서 매김 | {{cand.old.mkt.c|.1f}}% | {{cand.old.mkt.mdd|.1f}}% |

숫자만 보면 매우 우수한 전략임. 그러나 이웃한 구간 가운데 낮은 쪽은 연 {{cand.old.near|.1f}}%에 그치고, 화면 설명대로 순위를 다시 매기면 지수와 비슷해짐. 특정 설정에서만 좋은 성적이 나온 것으로 판단함.

같은 방식으로 한국과 미국의 상위 전략을 재시험한 결과, 한국은 [[1개]]가 남음. 미국은 조건을 충족한 전략이 없어 가장 덜 무너진 [[1개]]를 참고로 제시함. 저장 성적을 새 기준으로 다시 계산한 뒤 새로 상위에 오른 전략 [[9개]](한국 [[5개]], 미국 [[4개]])도 같은 방식으로 확인했으나, 모두 이웃한 구간이나 종목 수를 바꾸면 성적이 크게 낮아져 후보에 넣지 않음.

{tab 남은 후보의 조건 | 출처: research/redesign/jan2.py}
| 항목 | 한국 후보 | 미국 참고 전략 |
|---|---|---|
| 시가총액 | [[1,000억 원]] 이상 | [[3억 달러]] 이상 |
| 매수 조건 | RSI [[70~80]], 변동성 하위 [[10%]], [[20주선]] 위, [[13주]] 수익률 플러스 | 매출 증가율 상위 [[10%]], MACD [[40~50%]] 구간, [[5주선]] 위 |
| 순서 | 상대강도 높은 순 | 상대강도 높은 순 |
| 담는 방법 | 최대 [[10종목]]. 처음 [[5%]], [[10%]]와 [[20%]] 오를 때 추가 매수하여 최대 [[10%]] | 왼쪽과 같음 |
| 매도 | 고점 대비 [[20%]] 하락 또는 상대강도 [[70]] 미만 | 고점 대비 [[20%]] 하락 또는 상대강도 [[70]] 미만 |
| 시장 조건 | 지수가 [[5주선]] 위일 때만 새로 매수 | 지수가 [[5주선]] 위일 때만 새로 매수 |

{tab 후보의 성적과 재시험 결과 | 출처: research/redesign/jan2.py. 한국 2004년 8월~, 미국 2014년 3월~. 배당과 비용 반영}
| 항목 | 한국 후보 | 미국 참고 전략 |
|---|---:|---:|
| 연수익률 | {{cand.KR.c|.1f}}% | {{cand.US.c|.1f}}% |
| 최대 낙폭 | {{cand.KR.mdd|.1f}}% | {{cand.US.mdd|.1f}}% |
| 같은 기간 지수(코스피, S&P [[500]]) | {{cand.KR.bm|.1f}}% | {{cand.US.bm|.1f}}% |
| 지수의 최대 낙폭 | {{cand.KR.bmdd|.1f}}% | {{cand.US.bmdd|.1f}}% |
| 비용이 [[2배]]일 때 | {{cand.KR.cost2|.1f}}% | {{cand.US.cost2|.1f}}% |
| 비용이 [[3배]]일 때 | {{cand.KR.cost3|.1f}}% | {{cand.US.cost3|.1f}}% |
| 이웃한 구간으로 옮길 때 | {{cand.KR.nlo|.1f}}~{{cand.KR.nhi|.1f}}% | {{cand.US.nlo|.1f}}~{{cand.US.nhi|.1f}}% |
| 종목 수와 매도 기준을 바꿀 때 | {{cand.KR.rlo|.1f}}~{{cand.KR.rhi|.1f}}% | {{cand.US.rlo|.1f}}~{{cand.US.rhi|.1f}}% |
| 시작 연도를 바꿀 때 | {{cand.KR.slo|.1f}}~{{cand.KR.shi|.1f}}% | {{cand.US.slo|.1f}}~{{cand.US.shi|.1f}}% |
| 가장 많이 번 [[5종목]]을 뺄 때 | {{cand.KR.top5|.1f}}% | {{cand.US.top5|.1f}}% |
| 가장 많이 번 [[10종목]]을 뺄 때 | {{cand.KR.top10|.1f}}% | {{cand.US.top10|.1f}}% |
| 지수보다 높았던 해 | {{cand.KR.win}}/{{cand.KR.ny}} | {{cand.US.win}}/{{cand.US.ny}} |
| 평균 투자 비중 | {{cand.KR.expo|.0f}}% | {{cand.US.expo|.0f}}% |

{% cand.KR.cost3 > cand.KR.bm && cand.KR.slo > cand.KR.bm %}한국 후보는 비용을 [[3배]]로 늘리거나 시작 연도를 바꿔도 코스피의 전체 기간 성적을 상회함.{% end %} {% cand.KR.top5 < cand.KR.bm %}약점도 있음. 가장 많이 번 [[5종목]]을 빼면 코스피를 하회함.{% end %} {% cand.KR.nlo < cand.KR.bm %}RSI 구간을 [[60~70]]이나 [[80~90]]으로 옮겨도 코스피에 못 미쳐, RSI [[70~80]]에서만 강한 성적임.{% end %} 지수가 급등한 [[2009년]], [[2023년]], [[2025년]]에는 크게 뒤처졌음. {% cand.US.c < bench.QQQ.y14.c %}미국 참고 전략은 S&P [[500]]보다 높지만 나스닥 [[100]]({{bench.QQQ.y14.c|.1f}}%)에는 못 미침. 지수 상품을 보유하는 것보다 낫다는 근거가 부족함.{% end %}

두 전략은 앞선 매매 규칙으로 측정한 성적에서 고름. 규칙 없이 다시 측정한 성적으로는 아직 후보를 고르지 않음. 모두 수십만 개의 결과를 본 뒤에 고른 것임. 재시험은 우연히 좋았을 위험을 줄일 뿐 없애지 못함.

## 유의미한 팩터와 구간

조건에 맞는 종목을 전부 같은 금액으로 담았을 때, 이후 수익률이 같은 시기 시장 전 종목의 평균보다 높았는지 낮았는지를 구간마다 측정함. 몇 종목만 골라 담으면 고르는 순서가 결과를 바꾸므로 순서, 종목 수, 매도 규칙을 모두 뺌. 상대강도(RS) 조건은 제외함.

유의미한 구간의 기준은 결과를 보기 전에 정함. [[4주]], [[13주]], [[26주]], [[52주]] 뒤의 방향이 모두 같고, 네 기간 모두 통계 기준을 넘으며, 최근 [[5년]]과 [[3년]]도 방향이 같고, 같은 방향인 해가 절반을 넘어야 함. 통계 기준은 겹치는 기간과 여러 구간을 한꺼번에 시험한 점을 감안함.

- **한국**: {{corr.KR.n}}개 구간 중 {{corr.KR.ok}}개가 기준을 충족함. 시장 평균보다 좋은 구간 {{corr.KR.good}}개, 나쁜 구간 {{corr.KR.bad}}개임.
- **미국**: {{corr.US.n}}개 구간 중 {{corr.US.ok}}개만 충족함. 시가총액 {{corr.US.b.i266.bin}} 구간의 [[13주]] 뒤 수익률은 시장 평균과 {{corr.US.b.i266.x13|+.1f}}%포인트 차이로 크기가 작음. 자료 기간이 한국보다 짧고 상장폐지 종목이 빠져 있어, 관계가 없다고 단정할 수는 없음.

{tab 한국: 팩터의 순위와 [[13주]] 뒤 수익률 순위의 관계 (큰 순서) | 출처: research/lab_rules/corr.py(연구 브랜치). 2004년 8월~2026년 12월, 시가총액 1,000억 원 이상. 상관계수에 100을 곱한 값, 양수는 값이 높을수록 이후 수익률이 높았다는 뜻. 색은 시험한 전체 가운데 가장 높은 5%(빨강)와 가장 낮은 5%(파랑)}
| 팩터 | 상관 | t값 | 상관이 양수인 주의 비율 |
|---|---:|---:|---:|
| {{corr.KR.ic.turn4.name}} | {{corr.KR.ic.turn4.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.turn4.t|+.1f}} | {{corr.KR.ic.turn4.w|.0f}}% |
| {{corr.KR.ic.vol26.name}} | {{corr.KR.ic.vol26.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.vol26.t|+.1f}} | {{corr.KR.ic.vol26.w|.0f}}% |
| {{corr.KR.ic.dy.name}} | {{corr.KR.ic.dy.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.dy.t|+.1f}} | {{corr.KR.ic.dy.w|.0f}}% |
| {{corr.KR.ic.pbr.name}} | {{corr.KR.ic.pbr.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.pbr.t|+.1f}} | {{corr.KR.ic.pbr.w|.0f}}% |
| {{corr.KR.ic.maxw13.name}} | {{corr.KR.ic.maxw13.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.maxw13.t|+.1f}} | {{corr.KR.ic.maxw13.w|.0f}}% |
| {{corr.KR.ic.cb.name}} | {{corr.KR.ic.cb.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.cb.t|+.1f}} | {{corr.KR.ic.cb.w|.0f}}% |
| {{corr.KR.ic.psr.name}} | {{corr.KR.ic.psr.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.psr.t|+.1f}} | {{corr.KR.ic.psr.w|.0f}}% |
| {{corr.KR.ic.iss.name}} | {{corr.KR.ic.iss.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.iss.t|+.1f}} | {{corr.KR.ic.iss.w|.0f}}% |
| {{corr.KR.ic.roa.name}} | {{corr.KR.ic.roa.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.roa.t|+.1f}} | {{corr.KR.ic.roa.w|.0f}}% |
| {{corr.KR.ic.dist_hi52.name}} | {{corr.KR.ic.dist_hi52.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.dist_hi52.t|+.1f}} | {{corr.KR.ic.dist_hi52.w|.0f}}% |
| {{corr.KR.ic.roe.name}} | {{corr.KR.ic.roe.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.roe.t|+.1f}} | {{corr.KR.ic.roe.w|.0f}}% |
| {{corr.KR.ic.opm.name}} | {{corr.KR.ic.opm.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.opm.t|+.1f}} | {{corr.KR.ic.opm.w|.0f}}% |
| {{corr.KR.ic.streak.name}} | {{corr.KR.ic.streak.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.streak.t|+.1f}} | {{corr.KR.ic.streak.w|.0f}}% |
| {{corr.KR.ic.npm.name}} | {{corr.KR.ic.npm.ic|+.1f|corr.KR.cut.ic}} | {{corr.KR.ic.npm.t|+.1f}} | {{corr.KR.ic.npm.w|.0f}}% |

{tab 한국: 시장 평균보다 좋았던 구간 상위 [[10개]] | 출처: research/lab_rules/corr.py(연구 브랜치). 2004년 8월~2026년 12월, 시가총액 1,000억 원 이상. 기간별 값은 시장 전 종목 평균과의 수익률 차이(%포인트, 비용 반영 전), CAGR은 비용 반영. 색은 시험한 전체 가운데 가장 높은 5%(빨강)와 가장 낮은 5%(파랑)}
| 팩터와 구간 | [[13주]] | [[52주]] | 최근 [[5년]] ([[13주]]) | 같은 방향인 해 | 전 기간 CAGR / MDD | 최근 [[5년]] CAGR |
|---|---:|---:|---:|---:|---:|---:|
| {{corr.KR.b.i468.name}} {{corr.KR.b.i468.bin}} | {{corr.KR.b.i468.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i468.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i468.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i468.y}}/{{corr.KR.b.i468.yn}} | {{corr.KR.b.i468.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i468.mdd|.0f}} | {{corr.KR.b.i468.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i37.name}} {{corr.KR.b.i37.bin}} | {{corr.KR.b.i37.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i37.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i37.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i37.y}}/{{corr.KR.b.i37.yn}} | {{corr.KR.b.i37.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i37.mdd|.0f}} | {{corr.KR.b.i37.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i469.name}} {{corr.KR.b.i469.bin}} | {{corr.KR.b.i469.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i469.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i469.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i469.y}}/{{corr.KR.b.i469.yn}} | {{corr.KR.b.i469.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i469.mdd|.0f}} | {{corr.KR.b.i469.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i467.name}} {{corr.KR.b.i467.bin}} | {{corr.KR.b.i467.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i467.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i467.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i467.y}}/{{corr.KR.b.i467.yn}} | {{corr.KR.b.i467.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i467.mdd|.0f}} | {{corr.KR.b.i467.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i511.name}} {{corr.KR.b.i511.bin}} | {{corr.KR.b.i511.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i511.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i511.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i511.y}}/{{corr.KR.b.i511.yn}} | {{corr.KR.b.i511.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i511.mdd|.0f}} | {{corr.KR.b.i511.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i473.name}} {{corr.KR.b.i473.bin}} | {{corr.KR.b.i473.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i473.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i473.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i473.y}}/{{corr.KR.b.i473.yn}} | {{corr.KR.b.i473.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i473.mdd|.0f}} | {{corr.KR.b.i473.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i349.name}} {{corr.KR.b.i349.bin}} | {{corr.KR.b.i349.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i349.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i349.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i349.y}}/{{corr.KR.b.i349.yn}} | {{corr.KR.b.i349.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i349.mdd|.0f}} | {{corr.KR.b.i349.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i200.name}} {{corr.KR.b.i200.bin}} | {{corr.KR.b.i200.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i200.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i200.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i200.y}}/{{corr.KR.b.i200.yn}} | {{corr.KR.b.i200.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i200.mdd|.0f}} | {{corr.KR.b.i200.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i75.name}} {{corr.KR.b.i75.bin}} | {{corr.KR.b.i75.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i75.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i75.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i75.y}}/{{corr.KR.b.i75.yn}} | {{corr.KR.b.i75.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i75.mdd|.0f}} | {{corr.KR.b.i75.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i138.name}} {{corr.KR.b.i138.bin}} | {{corr.KR.b.i138.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i138.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i138.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i138.y}}/{{corr.KR.b.i138.yn}} | {{corr.KR.b.i138.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i138.mdd|.0f}} | {{corr.KR.b.i138.c5|.1f|corr.KR.cut.c5}} |

{tab 한국: 시장 평균보다 나빴던 구간 상위 [[10개]] | 출처: research/lab_rules/corr.py(연구 브랜치). 2004년 8월~2026년 12월, 시가총액 1,000억 원 이상. 기간별 값은 시장 전 종목 평균과의 수익률 차이(%포인트, 비용 반영 전), CAGR은 비용 반영. 색은 시험한 전체 가운데 가장 높은 5%(빨강)와 가장 낮은 5%(파랑)}
| 팩터와 구간 | [[13주]] | [[52주]] | 최근 [[5년]] ([[13주]]) | 같은 방향인 해 | 전 기간 CAGR / MDD | 최근 [[5년]] CAGR |
|---|---:|---:|---:|---:|---:|---:|
| {{corr.KR.b.i330.name}} {{corr.KR.b.i330.bin}} | {{corr.KR.b.i330.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i330.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i330.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i330.y}}/{{corr.KR.b.i330.yn}} | {{corr.KR.b.i330.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i330.mdd|.0f}} | {{corr.KR.b.i330.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i250.name}} {{corr.KR.b.i250.bin}} | {{corr.KR.b.i250.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i250.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i250.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i250.y}}/{{corr.KR.b.i250.yn}} | {{corr.KR.b.i250.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i250.mdd|.0f}} | {{corr.KR.b.i250.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i310.name}} {{corr.KR.b.i310.bin}} | {{corr.KR.b.i310.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i310.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i310.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i310.y}}/{{corr.KR.b.i310.yn}} | {{corr.KR.b.i310.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i310.mdd|.0f}} | {{corr.KR.b.i310.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i31.name}} {{corr.KR.b.i31.bin}} | {{corr.KR.b.i31.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i31.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i31.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i31.y}}/{{corr.KR.b.i31.yn}} | {{corr.KR.b.i31.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i31.mdd|.0f}} | {{corr.KR.b.i31.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i482.name}} {{corr.KR.b.i482.bin}} | {{corr.KR.b.i482.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i482.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i482.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i482.y}}/{{corr.KR.b.i482.yn}} | {{corr.KR.b.i482.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i482.mdd|.0f}} | {{corr.KR.b.i482.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i351.name}} {{corr.KR.b.i351.bin}} | {{corr.KR.b.i351.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i351.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i351.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i351.y}}/{{corr.KR.b.i351.yn}} | {{corr.KR.b.i351.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i351.mdd|.0f}} | {{corr.KR.b.i351.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i98.name}} {{corr.KR.b.i98.bin}} | {{corr.KR.b.i98.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i98.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i98.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i98.y}}/{{corr.KR.b.i98.yn}} | {{corr.KR.b.i98.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i98.mdd|.0f}} | {{corr.KR.b.i98.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i57.name}} {{corr.KR.b.i57.bin}} | {{corr.KR.b.i57.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i57.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i57.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i57.y}}/{{corr.KR.b.i57.yn}} | {{corr.KR.b.i57.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i57.mdd|.0f}} | {{corr.KR.b.i57.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i30.name}} {{corr.KR.b.i30.bin}} | {{corr.KR.b.i30.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i30.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i30.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i30.y}}/{{corr.KR.b.i30.yn}} | {{corr.KR.b.i30.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i30.mdd|.0f}} | {{corr.KR.b.i30.c5|.1f|corr.KR.cut.c5}} |
| {{corr.KR.b.i495.name}} {{corr.KR.b.i495.bin}} | {{corr.KR.b.i495.x13|+.1f|corr.KR.cut.x13}} | {{corr.KR.b.i495.x52|+.1f|corr.KR.cut.x52}} | {{corr.KR.b.i495.r5|+.1f|corr.KR.cut.r5}} | {{corr.KR.b.i495.y}}/{{corr.KR.b.i495.yn}} | {{corr.KR.b.i495.c|.1f|corr.KR.cut.c}} / {{corr.KR.b.i495.mdd|.0f}} | {{corr.KR.b.i495.c5|.1f|corr.KR.cut.c5}} |

비교 기준: 코스피 CAGR {{corr.KR.idx.c|.1f}}%, MDD {{corr.KR.idx.mdd|.0f}}%, 최근 [[5년]] CAGR {{corr.KR.idx.c5|.1f}}%. 시장 전 종목을 같은 금액으로 담으면 각각 {{corr.KR.all.c|.1f}}%, {{corr.KR.all.mdd|.0f}}%, {{corr.KR.all.c5|.1f}}%임. CAGR과 MDD는 교체 주기 [[5가지]]의 중앙값임.

{tab 한국: 기준을 충족한 구간 전체 | 출처: research/lab_rules/corr.py(연구 브랜치). 2004년 8월~2026년 12월, 시가총액 1,000억 원 이상. '순위'는 값이 가장 낮은 쪽을 0%, 가장 높은 쪽을 100%로 둔 위치}
| 팩터 | 시장 평균보다 좋은 구간 | 시장 평균보다 나쁜 구간 |
|---|---|---|
| {{corr.KR.f.per.name}} | {{corr.KR.f.per.good}} | {{corr.KR.f.per.bad}} |
| {{corr.KR.f.psr.name}} | {{corr.KR.f.psr.good}} | {{corr.KR.f.psr.bad}} |
| {{corr.KR.f.pbr.name}} | {{corr.KR.f.pbr.good}} | {{corr.KR.f.pbr.bad}} |
| {{corr.KR.f.rev_yoy.name}} | {{corr.KR.f.rev_yoy.good}} | {{corr.KR.f.rev_yoy.bad}} |
| {{corr.KR.f.op_yoy.name}} | {{corr.KR.f.op_yoy.good}} | {{corr.KR.f.op_yoy.bad}} |
| {{corr.KR.f.ni_yoy.name}} | {{corr.KR.f.ni_yoy.good}} | {{corr.KR.f.ni_yoy.bad}} |
| {{corr.KR.f.rev_qoq.name}} | {{corr.KR.f.rev_qoq.good}} | {{corr.KR.f.rev_qoq.bad}} |
| {{corr.KR.f.opm.name}} | {{corr.KR.f.opm.good}} | {{corr.KR.f.opm.bad}} |
| {{corr.KR.f.roe.name}} | {{corr.KR.f.roe.good}} | {{corr.KR.f.roe.bad}} |
| {{corr.KR.f.oi_g.name}} | {{corr.KR.f.oi_g.good}} | {{corr.KR.f.oi_g.bad}} |
| {{corr.KR.f.ma_gap5.name}} | {{corr.KR.f.ma_gap5.good}} | {{corr.KR.f.ma_gap5.bad}} |
| {{corr.KR.f.ma_gap20.name}} | {{corr.KR.f.ma_gap20.good}} | {{corr.KR.f.ma_gap20.bad}} |
| {{corr.KR.f.ma_x10-40.name}} | {{corr.KR.f.ma_x10-40.good}} | {{corr.KR.f.ma_x10-40.bad}} |
| {{corr.KR.f.dist_hi52.name}} | {{corr.KR.f.dist_hi52.good}} | {{corr.KR.f.dist_hi52.bad}} |
| {{corr.KR.f.ret13.name}} | {{corr.KR.f.ret13.good}} | {{corr.KR.f.ret13.bad}} |
| {{corr.KR.f.rsi14.name}} | {{corr.KR.f.rsi14.good}} | {{corr.KR.f.rsi14.bad}} |
| {{corr.KR.f.macd_hist.name}} | {{corr.KR.f.macd_hist.good}} | {{corr.KR.f.macd_hist.bad}} |
| {{corr.KR.f.vol_x4.name}} | {{corr.KR.f.vol_x4.good}} | {{corr.KR.f.vol_x4.bad}} |
| {{corr.KR.f.vol26.name}} | {{corr.KR.f.vol26.good}} | {{corr.KR.f.vol26.bad}} |
| {{corr.KR.f.mom12_1.name}} | {{corr.KR.f.mom12_1.good}} | {{corr.KR.f.mom12_1.bad}} |
| {{corr.KR.f.ret4.name}} | {{corr.KR.f.ret4.good}} | {{corr.KR.f.ret4.bad}} |
| {{corr.KR.f.maxw13.name}} | {{corr.KR.f.maxw13.good}} | {{corr.KR.f.maxw13.bad}} |
| {{corr.KR.f.illiq.name}} | {{corr.KR.f.illiq.good}} | {{corr.KR.f.illiq.bad}} |
| {{corr.KR.f.turn4.name}} | {{corr.KR.f.turn4.good}} | {{corr.KR.f.turn4.bad}} |
| {{corr.KR.f.op_qoq.name}} | {{corr.KR.f.op_qoq.good}} | {{corr.KR.f.op_qoq.bad}} |
| {{corr.KR.f.opm_chg.name}} | {{corr.KR.f.opm_chg.good}} | {{corr.KR.f.opm_chg.bad}} |
| {{corr.KR.f.roa.name}} | {{corr.KR.f.roa.good}} | {{corr.KR.f.roa.bad}} |
| {{corr.KR.f.ato.name}} | {{corr.KR.f.ato.good}} | {{corr.KR.f.ato.bad}} |
| {{corr.KR.f.ins4.name}} | {{corr.KR.f.ins4.good}} | {{corr.KR.f.ins4.bad}} |
| {{corr.KR.f.ins13.name}} | {{corr.KR.f.ins13.good}} | {{corr.KR.f.ins13.bad}} |
| {{corr.KR.f.npm.name}} | {{corr.KR.f.npm.good}} | {{corr.KR.f.npm.bad}} |
| {{corr.KR.f.dy.name}} | {{corr.KR.f.dy.good}} | {{corr.KR.f.dy.bad}} |
| {{corr.KR.f.dps_g.name}} | {{corr.KR.f.dps_g.good}} | {{corr.KR.f.dps_g.bad}} |
| {{corr.KR.f.iss.name}} | {{corr.KR.f.iss.good}} | {{corr.KR.f.iss.bad}} |
| {{corr.KR.f.streak.name}} | {{corr.KR.f.streak.good}} | {{corr.KR.f.streak.bad}} |
| {{corr.KR.f.sector.name}} | {{corr.KR.f.sector.good}} | {{corr.KR.f.sector.bad}} |
| {{corr.KR.f.신호.name}} | {{corr.KR.f.신호.good}} | {{corr.KR.f.신호.bad}} |
| {{corr.KR.f.board.name}} | {{corr.KR.f.board.good}} | {{corr.KR.f.board.bad}} |

{% corr.KR.b.i330.x13 < -3 && corr.KR.b.i250.x13 < -3 && corr.KR.b.i469.x13 < 3 %}피해야 할 구간의 차이가 골라야 할 구간의 차이보다 큼. 회전율과 변동성이 가장 높은 종목, 한 주에 급등한 적이 있는 종목, 주식 수가 크게 늘어난 종목이 가장 나빴음.{% end %} 좋은 쪽은 배당이 높고 배당금이 늘어난 종목, PBR이 낮은 종목, [[52주]] 고점에 가까운 종목, 이익률이 개선된 종목임. 변동성과 회전율은 가장 낮은 구간이 아니라 중간 구간이 기준을 충족함.

{% corr.KR.b.i469.c > corr.KR.idx.c && corr.KR.b.i469.c5 < corr.KR.idx.c5 && corr.KR.b.i37.c5 < corr.KR.idx.c5 && corr.KR.b.i200.c5 < corr.KR.idx.c5 %}시장 평균보다 좋다는 것과 코스피를 이긴다는 것은 다름. 배당과 저PBR, [[52주]] 고점 구간은 전 기간 CAGR이 코스피보다 높았으나 최근 [[5년]]은 코스피에 못 미침.{% end %} 서로 비슷한 종목을 가리키는 팩터가 많아, 충족한 구간의 수만큼 서로 다른 효과가 있다고 볼 수 없음.

## 조합 전략의 재시험과 낙폭 축소

조건을 [[두 개]]까지 조합한 전략을 **빈자리가 생기면 그 주의 조건에 맞는 종목으로 채우고, 종목마다 따로 매도하는 방식**으로 전부 다시 측정함. 한국 {{deep.KR.n|,}}개, 미국 {{deep.US.n|,}}개 조합임. 상대강도(RS)는 조건, 순서, 매도 규칙 어디에도 쓰지 않음.

정해진 주기에만 종목을 바꾸던 앞선 상위 전략의 성적은 폐기함. 교체 주가 언제인지에 따라 성적이 크게 달라졌고, 수익률 상위에는 교체 주가 우연히 맞은 전략이 올라와 있었음. 원인은 세 가지임.

- **빠르게 바뀌는 가격 조건**: 재무 조건은 다음 주에도 [[90%]] 넘게 유지되지만, [[5주선]] 대비 괴리는 [[19%]], [[4주]] 상승률은 [[22%]]만 유지됨.
- **교체 주 사이의 신호를 버림**: [[52주]]마다 바꾸면 나머지 [[51주]]의 신호를 쓰지 않음.
- **한 종목에 쏠림**: 시가총액 비율로 담아 한 종목의 비중이 [[90%]]를 넘기도 함.

모든 조합을 [[8가지]] 방법으로 먼저 측정하고, 상위 조합만 담는 방법 [[90가지]]와 첫 매수일 [[12가지]]로 다시 측정함. 수익은 첫 매수일이 가장 불리할 때의 CAGR, 낙폭은 지수보다 수익률이 높은 전략 가운데 MDD가 얕은 순, 종합은 CAGR을 MDD로 나눈 값으로 순위를 매김. 종합에는 전체 기간과 최근 [[5년]], [[3년]]의 수익률이 모두 지수보다 높은 전략만 넣음.

{tab 한국: 빈자리를 그 주의 신호로 채우는 방식의 상위 전략 | 출처: research/lab_rules/deep/w3~w6.py(연구 브랜치). 2026년 12월 11일까지, 매매 비용 반영. CAGR은 첫 매수일 12가지의 중앙값과 범위, MDD는 그중 가장 깊은 값. 유지는 조건에 맞은 종목이 다음 주에도 맞는 비율(시장 상태만 쓰면 –)}
| 순위 기준 | 전략 | 담는 순서, 종목 수, 매도 | 시작 | CAGR (범위) | MDD | 지수 CAGR | 유지 |
|---|---|---|---:|---:|---:|---:|---:|
| 수익 | {{deep.KR.h.r1.name}} | {{deep.KR.h.r1.way}} | {{deep.KR.h.r1.yr}} | {{deep.KR.h.r1.c|.1f}}% ({{deep.KR.h.r1.cl|.1f}}~{{deep.KR.h.r1.ch|.1f}}) | {{deep.KR.h.r1.dl|.0f}}% | {{deep.KR.h.r1.ic|.1f}}% | {{deep.KR.h.r1.keep}} |
|  | {{deep.KR.h.r2.name}} | {{deep.KR.h.r2.way}} | {{deep.KR.h.r2.yr}} | {{deep.KR.h.r2.c|.1f}}% ({{deep.KR.h.r2.cl|.1f}}~{{deep.KR.h.r2.ch|.1f}}) | {{deep.KR.h.r2.dl|.0f}}% | {{deep.KR.h.r2.ic|.1f}}% | {{deep.KR.h.r2.keep}} |
|  | {{deep.KR.h.r3.name}} | {{deep.KR.h.r3.way}} | {{deep.KR.h.r3.yr}} | {{deep.KR.h.r3.c|.1f}}% ({{deep.KR.h.r3.cl|.1f}}~{{deep.KR.h.r3.ch|.1f}}) | {{deep.KR.h.r3.dl|.0f}}% | {{deep.KR.h.r3.ic|.1f}}% | {{deep.KR.h.r3.keep}} |
|  | {{deep.KR.h.r4.name}} | {{deep.KR.h.r4.way}} | {{deep.KR.h.r4.yr}} | {{deep.KR.h.r4.c|.1f}}% ({{deep.KR.h.r4.cl|.1f}}~{{deep.KR.h.r4.ch|.1f}}) | {{deep.KR.h.r4.dl|.0f}}% | {{deep.KR.h.r4.ic|.1f}}% | {{deep.KR.h.r4.keep}} |
|  | {{deep.KR.h.r5.name}} | {{deep.KR.h.r5.way}} | {{deep.KR.h.r5.yr}} | {{deep.KR.h.r5.c|.1f}}% ({{deep.KR.h.r5.cl|.1f}}~{{deep.KR.h.r5.ch|.1f}}) | {{deep.KR.h.r5.dl|.0f}}% | {{deep.KR.h.r5.ic|.1f}}% | {{deep.KR.h.r5.keep}} |
| 낙폭 | {{deep.KR.h.d1.name}} | {{deep.KR.h.d1.way}} | {{deep.KR.h.d1.yr}} | {{deep.KR.h.d1.c|.1f}}% ({{deep.KR.h.d1.cl|.1f}}~{{deep.KR.h.d1.ch|.1f}}) | {{deep.KR.h.d1.dl|.0f}}% | {{deep.KR.h.d1.ic|.1f}}% | {{deep.KR.h.d1.keep}} |
|  | {{deep.KR.h.d2.name}} | {{deep.KR.h.d2.way}} | {{deep.KR.h.d2.yr}} | {{deep.KR.h.d2.c|.1f}}% ({{deep.KR.h.d2.cl|.1f}}~{{deep.KR.h.d2.ch|.1f}}) | {{deep.KR.h.d2.dl|.0f}}% | {{deep.KR.h.d2.ic|.1f}}% | {{deep.KR.h.d2.keep}} |
|  | {{deep.KR.h.d3.name}} | {{deep.KR.h.d3.way}} | {{deep.KR.h.d3.yr}} | {{deep.KR.h.d3.c|.1f}}% ({{deep.KR.h.d3.cl|.1f}}~{{deep.KR.h.d3.ch|.1f}}) | {{deep.KR.h.d3.dl|.0f}}% | {{deep.KR.h.d3.ic|.1f}}% | {{deep.KR.h.d3.keep}} |
|  | {{deep.KR.h.d4.name}} | {{deep.KR.h.d4.way}} | {{deep.KR.h.d4.yr}} | {{deep.KR.h.d4.c|.1f}}% ({{deep.KR.h.d4.cl|.1f}}~{{deep.KR.h.d4.ch|.1f}}) | {{deep.KR.h.d4.dl|.0f}}% | {{deep.KR.h.d4.ic|.1f}}% | {{deep.KR.h.d4.keep}} |
|  | {{deep.KR.h.d5.name}} | {{deep.KR.h.d5.way}} | {{deep.KR.h.d5.yr}} | {{deep.KR.h.d5.c|.1f}}% ({{deep.KR.h.d5.cl|.1f}}~{{deep.KR.h.d5.ch|.1f}}) | {{deep.KR.h.d5.dl|.0f}}% | {{deep.KR.h.d5.ic|.1f}}% | {{deep.KR.h.d5.keep}} |
| 종합 | {{deep.KR.h.t1.name}} | {{deep.KR.h.t1.way}} | {{deep.KR.h.t1.yr}} | {{deep.KR.h.t1.c|.1f}}% ({{deep.KR.h.t1.cl|.1f}}~{{deep.KR.h.t1.ch|.1f}}) | {{deep.KR.h.t1.dl|.0f}}% | {{deep.KR.h.t1.ic|.1f}}% | {{deep.KR.h.t1.keep}} |
|  | {{deep.KR.h.t2.name}} | {{deep.KR.h.t2.way}} | {{deep.KR.h.t2.yr}} | {{deep.KR.h.t2.c|.1f}}% ({{deep.KR.h.t2.cl|.1f}}~{{deep.KR.h.t2.ch|.1f}}) | {{deep.KR.h.t2.dl|.0f}}% | {{deep.KR.h.t2.ic|.1f}}% | {{deep.KR.h.t2.keep}} |
|  | {{deep.KR.h.t3.name}} | {{deep.KR.h.t3.way}} | {{deep.KR.h.t3.yr}} | {{deep.KR.h.t3.c|.1f}}% ({{deep.KR.h.t3.cl|.1f}}~{{deep.KR.h.t3.ch|.1f}}) | {{deep.KR.h.t3.dl|.0f}}% | {{deep.KR.h.t3.ic|.1f}}% | {{deep.KR.h.t3.keep}} |
|  | {{deep.KR.h.t4.name}} | {{deep.KR.h.t4.way}} | {{deep.KR.h.t4.yr}} | {{deep.KR.h.t4.c|.1f}}% ({{deep.KR.h.t4.cl|.1f}}~{{deep.KR.h.t4.ch|.1f}}) | {{deep.KR.h.t4.dl|.0f}}% | {{deep.KR.h.t4.ic|.1f}}% | {{deep.KR.h.t4.keep}} |
|  | {{deep.KR.h.t5.name}} | {{deep.KR.h.t5.way}} | {{deep.KR.h.t5.yr}} | {{deep.KR.h.t5.c|.1f}}% ({{deep.KR.h.t5.cl|.1f}}~{{deep.KR.h.t5.ch|.1f}}) | {{deep.KR.h.t5.dl|.0f}}% | {{deep.KR.h.t5.ic|.1f}}% | {{deep.KR.h.t5.keep}} |
| 종합([[2004년]]부터) | {{deep.KR.h.l1.name}} | {{deep.KR.h.l1.way}} | {{deep.KR.h.l1.yr}} | {{deep.KR.h.l1.c|.1f}}% ({{deep.KR.h.l1.cl|.1f}}~{{deep.KR.h.l1.ch|.1f}}) | {{deep.KR.h.l1.dl|.0f}}% | {{deep.KR.h.l1.ic|.1f}}% | {{deep.KR.h.l1.keep}} |
|  | {{deep.KR.h.l2.name}} | {{deep.KR.h.l2.way}} | {{deep.KR.h.l2.yr}} | {{deep.KR.h.l2.c|.1f}}% ({{deep.KR.h.l2.cl|.1f}}~{{deep.KR.h.l2.ch|.1f}}) | {{deep.KR.h.l2.dl|.0f}}% | {{deep.KR.h.l2.ic|.1f}}% | {{deep.KR.h.l2.keep}} |
|  | {{deep.KR.h.l3.name}} | {{deep.KR.h.l3.way}} | {{deep.KR.h.l3.yr}} | {{deep.KR.h.l3.c|.1f}}% ({{deep.KR.h.l3.cl|.1f}}~{{deep.KR.h.l3.ch|.1f}}) | {{deep.KR.h.l3.dl|.0f}}% | {{deep.KR.h.l3.ic|.1f}}% | {{deep.KR.h.l3.keep}} |
|  | {{deep.KR.h.l4.name}} | {{deep.KR.h.l4.way}} | {{deep.KR.h.l4.yr}} | {{deep.KR.h.l4.c|.1f}}% ({{deep.KR.h.l4.cl|.1f}}~{{deep.KR.h.l4.ch|.1f}}) | {{deep.KR.h.l4.dl|.0f}}% | {{deep.KR.h.l4.ic|.1f}}% | {{deep.KR.h.l4.keep}} |
|  | {{deep.KR.h.l5.name}} | {{deep.KR.h.l5.way}} | {{deep.KR.h.l5.yr}} | {{deep.KR.h.l5.c|.1f}}% ({{deep.KR.h.l5.cl|.1f}}~{{deep.KR.h.l5.ch|.1f}}) | {{deep.KR.h.l5.dl|.0f}}% | {{deep.KR.h.l5.ic|.1f}}% | {{deep.KR.h.l5.keep}} |

{tab 미국: 빈자리를 그 주의 신호로 채우는 방식의 상위 전략 | 출처: research/lab_rules/deep/w3~w6.py(연구 브랜치). 2026년 12월 11일까지, 매매 비용 반영. CAGR은 첫 매수일 12가지의 중앙값과 범위, MDD는 그중 가장 깊은 값. 유지는 조건에 맞은 종목이 다음 주에도 맞는 비율(시장 상태만 쓰면 –)}
| 순위 기준 | 전략 | 담는 순서, 종목 수, 매도 | 시작 | CAGR (범위) | MDD | 지수 CAGR | 유지 |
|---|---|---|---:|---:|---:|---:|---:|
| 수익 | {{deep.US.h.r1.name}} | {{deep.US.h.r1.way}} | {{deep.US.h.r1.yr}} | {{deep.US.h.r1.c|.1f}}% ({{deep.US.h.r1.cl|.1f}}~{{deep.US.h.r1.ch|.1f}}) | {{deep.US.h.r1.dl|.0f}}% | {{deep.US.h.r1.ic|.1f}}% | {{deep.US.h.r1.keep}} |
|  | {{deep.US.h.r2.name}} | {{deep.US.h.r2.way}} | {{deep.US.h.r2.yr}} | {{deep.US.h.r2.c|.1f}}% ({{deep.US.h.r2.cl|.1f}}~{{deep.US.h.r2.ch|.1f}}) | {{deep.US.h.r2.dl|.0f}}% | {{deep.US.h.r2.ic|.1f}}% | {{deep.US.h.r2.keep}} |
|  | {{deep.US.h.r3.name}} | {{deep.US.h.r3.way}} | {{deep.US.h.r3.yr}} | {{deep.US.h.r3.c|.1f}}% ({{deep.US.h.r3.cl|.1f}}~{{deep.US.h.r3.ch|.1f}}) | {{deep.US.h.r3.dl|.0f}}% | {{deep.US.h.r3.ic|.1f}}% | {{deep.US.h.r3.keep}} |
|  | {{deep.US.h.r4.name}} | {{deep.US.h.r4.way}} | {{deep.US.h.r4.yr}} | {{deep.US.h.r4.c|.1f}}% ({{deep.US.h.r4.cl|.1f}}~{{deep.US.h.r4.ch|.1f}}) | {{deep.US.h.r4.dl|.0f}}% | {{deep.US.h.r4.ic|.1f}}% | {{deep.US.h.r4.keep}} |
|  | {{deep.US.h.r5.name}} | {{deep.US.h.r5.way}} | {{deep.US.h.r5.yr}} | {{deep.US.h.r5.c|.1f}}% ({{deep.US.h.r5.cl|.1f}}~{{deep.US.h.r5.ch|.1f}}) | {{deep.US.h.r5.dl|.0f}}% | {{deep.US.h.r5.ic|.1f}}% | {{deep.US.h.r5.keep}} |
| 낙폭 | {{deep.US.h.d1.name}} | {{deep.US.h.d1.way}} | {{deep.US.h.d1.yr}} | {{deep.US.h.d1.c|.1f}}% ({{deep.US.h.d1.cl|.1f}}~{{deep.US.h.d1.ch|.1f}}) | {{deep.US.h.d1.dl|.0f}}% | {{deep.US.h.d1.ic|.1f}}% | {{deep.US.h.d1.keep}} |
|  | {{deep.US.h.d2.name}} | {{deep.US.h.d2.way}} | {{deep.US.h.d2.yr}} | {{deep.US.h.d2.c|.1f}}% ({{deep.US.h.d2.cl|.1f}}~{{deep.US.h.d2.ch|.1f}}) | {{deep.US.h.d2.dl|.0f}}% | {{deep.US.h.d2.ic|.1f}}% | {{deep.US.h.d2.keep}} |
|  | {{deep.US.h.d3.name}} | {{deep.US.h.d3.way}} | {{deep.US.h.d3.yr}} | {{deep.US.h.d3.c|.1f}}% ({{deep.US.h.d3.cl|.1f}}~{{deep.US.h.d3.ch|.1f}}) | {{deep.US.h.d3.dl|.0f}}% | {{deep.US.h.d3.ic|.1f}}% | {{deep.US.h.d3.keep}} |
|  | {{deep.US.h.d4.name}} | {{deep.US.h.d4.way}} | {{deep.US.h.d4.yr}} | {{deep.US.h.d4.c|.1f}}% ({{deep.US.h.d4.cl|.1f}}~{{deep.US.h.d4.ch|.1f}}) | {{deep.US.h.d4.dl|.0f}}% | {{deep.US.h.d4.ic|.1f}}% | {{deep.US.h.d4.keep}} |
|  | {{deep.US.h.d5.name}} | {{deep.US.h.d5.way}} | {{deep.US.h.d5.yr}} | {{deep.US.h.d5.c|.1f}}% ({{deep.US.h.d5.cl|.1f}}~{{deep.US.h.d5.ch|.1f}}) | {{deep.US.h.d5.dl|.0f}}% | {{deep.US.h.d5.ic|.1f}}% | {{deep.US.h.d5.keep}} |
| 종합 | {{deep.US.h.t1.name}} | {{deep.US.h.t1.way}} | {{deep.US.h.t1.yr}} | {{deep.US.h.t1.c|.1f}}% ({{deep.US.h.t1.cl|.1f}}~{{deep.US.h.t1.ch|.1f}}) | {{deep.US.h.t1.dl|.0f}}% | {{deep.US.h.t1.ic|.1f}}% | {{deep.US.h.t1.keep}} |
|  | {{deep.US.h.t2.name}} | {{deep.US.h.t2.way}} | {{deep.US.h.t2.yr}} | {{deep.US.h.t2.c|.1f}}% ({{deep.US.h.t2.cl|.1f}}~{{deep.US.h.t2.ch|.1f}}) | {{deep.US.h.t2.dl|.0f}}% | {{deep.US.h.t2.ic|.1f}}% | {{deep.US.h.t2.keep}} |
|  | {{deep.US.h.t3.name}} | {{deep.US.h.t3.way}} | {{deep.US.h.t3.yr}} | {{deep.US.h.t3.c|.1f}}% ({{deep.US.h.t3.cl|.1f}}~{{deep.US.h.t3.ch|.1f}}) | {{deep.US.h.t3.dl|.0f}}% | {{deep.US.h.t3.ic|.1f}}% | {{deep.US.h.t3.keep}} |
|  | {{deep.US.h.t4.name}} | {{deep.US.h.t4.way}} | {{deep.US.h.t4.yr}} | {{deep.US.h.t4.c|.1f}}% ({{deep.US.h.t4.cl|.1f}}~{{deep.US.h.t4.ch|.1f}}) | {{deep.US.h.t4.dl|.0f}}% | {{deep.US.h.t4.ic|.1f}}% | {{deep.US.h.t4.keep}} |
|  | {{deep.US.h.t5.name}} | {{deep.US.h.t5.way}} | {{deep.US.h.t5.yr}} | {{deep.US.h.t5.c|.1f}}% ({{deep.US.h.t5.cl|.1f}}~{{deep.US.h.t5.ch|.1f}}) | {{deep.US.h.t5.dl|.0f}}% | {{deep.US.h.t5.ic|.1f}}% | {{deep.US.h.t5.keep}} |

- 한국의 낙폭과 종합 상위는 모두 미국 실업률 신호를 함께 쓴 전략임. 공매도와 ROA 자료는 [[2016년]], 자산 증가율은 [[2017년]]부터라 측정 기간이 짧음.
- 미국의 낙폭 상위는 모두 미국 통화량 신호를 씀. 신호 하나에 성적이 달려 있음.
- '새로 사지 않음'은 보유 종목을 그대로 두고 빈자리만 채우지 않는 것임. '절반만'은 새로 사는 종목의 금액을 절반으로 줄이는 것임.
- 결과를 본 뒤에 고른 순위임. 미국은 상장폐지 종목이 빠져 실제보다 높게 나왔을 수 있음.

### 낙폭을 줄이는 항목

정해진 주기로 교체하는 방식에서 측정한 결과이며, 위의 방식으로는 아직 다시 측정하지 않음. 두 시장 모두 **전부 현금으로 바꾸는 것보다 절반만 줄이는 쪽**이 수익률을 지키면서 낙폭을 줄임.

{tab 수익이 높은 조합에 하나씩 더했을 때 낙폭을 거듭 줄인 항목 | 출처: research/lab_rules/deep/c1.py(연구 브랜치). 담는 방법 12가지의 중앙값. 효과가 있던 비율은 낙폭이 5%포인트 이상 얕아지면서 지수보다 수익률이 높게 남은 조합의 비율}
| 시장 | 더한 항목 | 효과가 있던 비율 | MDD 변화 | CAGR 변화 |
|---|---|---:|---:|---:|
| 한국 | {{deep.KR.cut.k1.name}} | {{deep.KR.cut.k1.share}}% | {{deep.KR.cut.k1.d|+d}}%p | {{deep.KR.cut.k1.c|+.1f}}%p |
| 한국 | {{deep.KR.cut.k2.name}} | {{deep.KR.cut.k2.share}}% | {{deep.KR.cut.k2.d|+d}}%p | {{deep.KR.cut.k2.c|+.1f}}%p |
| 한국 | {{deep.KR.cut.k3.name}} | {{deep.KR.cut.k3.share}}% | {{deep.KR.cut.k3.d|+d}}%p | {{deep.KR.cut.k3.c|+.1f}}%p |
| 한국 | {{deep.KR.cut.k4.name}} | {{deep.KR.cut.k4.share}}% | {{deep.KR.cut.k4.d|+d}}%p | {{deep.KR.cut.k4.c|+.1f}}%p |
| 한국 | {{deep.KR.cut.k5.name}} | {{deep.KR.cut.k5.share}}% | {{deep.KR.cut.k5.d|+d}}%p | {{deep.KR.cut.k5.c|+.1f}}%p |
| 한국 | {{deep.KR.cut.k6.name}} | {{deep.KR.cut.k6.share}}% | {{deep.KR.cut.k6.d|+d}}%p | {{deep.KR.cut.k6.c|+.1f}}%p |
| 미국 | {{deep.US.cut.k1.name}} | {{deep.US.cut.k1.share}}% | {{deep.US.cut.k1.d|+d}}%p | {{deep.US.cut.k1.c|+.1f}}%p |
| 미국 | {{deep.US.cut.k2.name}} | {{deep.US.cut.k2.share}}% | {{deep.US.cut.k2.d|+d}}%p | {{deep.US.cut.k2.c|+.1f}}%p |
| 미국 | {{deep.US.cut.k3.name}} | {{deep.US.cut.k3.share}}% | {{deep.US.cut.k3.d|+d}}%p | {{deep.US.cut.k3.c|+.1f}}%p |
| 미국 | {{deep.US.cut.k4.name}} | {{deep.US.cut.k4.share}}% | {{deep.US.cut.k4.d|+d}}%p | {{deep.US.cut.k4.c|+.1f}}%p |
| 미국 | {{deep.US.cut.k5.name}} | {{deep.US.cut.k5.share}}% | {{deep.US.cut.k5.d|+d}}%p | {{deep.US.cut.k5.c|+.1f}}%p |
| 미국 | {{deep.US.cut.k6.name}} | {{deep.US.cut.k6.share}}% | {{deep.US.cut.k6.d|+d}}%p | {{deep.US.cut.k6.c|+.1f}}%p |

## 조건 세 개 조합

조건을 [[세 개]]까지 늘린 조합을 같은 방식으로 모두 측정함. 한국 {{tri.KR.n|,}}개, 미국 {{tri.US.n|,}}개 조합을 [[8가지]] 방법으로 측정해 전략 수는 {{tri.tot|,}}개임. 대상은 한국 시가총액 [[1,000억 원]] 이상, 미국 [[3억 달러]] 이상 종목임.

수익률이 지수보다 높은 전략은 한국 {{tri.KR.win|.1f}}%, 미국 {{tri.US.win|.1f}}%이며, 낙폭까지 얕은 전략은 한국 {{tri.KR.both|.1f}}%, 미국 {{tri.US.both|.1f}}%임. [[8가지]] 방법 모두에서 수익률과 낙폭이 지수보다 좋았던 조합은 한국 {{tri.KR.all8|,}}개, 미국 {{tri.US.all8|,}}개임.

{tab 한국: 조건 세 개를 조합한 상위 전략 | 출처: research/lab_rules/tri/t3k.py(연구 브랜치). 2026년 12월 11일까지, 매매 비용 반영. CAGR은 첫 매수일 12가지의 중앙값과 범위, MDD는 그중 가장 깊은 값}
| 순위 기준 | 전략 | 담는 순서, 종목 수, 매도 | 시작 | CAGR (범위) | MDD | 지수 CAGR | 지수 MDD |
|---|---|---|---:|---:|---:|---:|---:|
| 수익 | {{tri.KR.h.r1.name}} | {{tri.KR.h.r1.way}} | {{tri.KR.h.r1.yr}} | {{tri.KR.h.r1.c|.1f}}% ({{tri.KR.h.r1.cl|.1f}}~{{tri.KR.h.r1.ch|.1f}}) | {{tri.KR.h.r1.dl|.0f}}% | {{tri.KR.h.r1.ic|.1f}}% | {{tri.KR.h.r1.id|.0f}}% |
|  | {{tri.KR.h.r2.name}} | {{tri.KR.h.r2.way}} | {{tri.KR.h.r2.yr}} | {{tri.KR.h.r2.c|.1f}}% ({{tri.KR.h.r2.cl|.1f}}~{{tri.KR.h.r2.ch|.1f}}) | {{tri.KR.h.r2.dl|.0f}}% | {{tri.KR.h.r2.ic|.1f}}% | {{tri.KR.h.r2.id|.0f}}% |
|  | {{tri.KR.h.r3.name}} | {{tri.KR.h.r3.way}} | {{tri.KR.h.r3.yr}} | {{tri.KR.h.r3.c|.1f}}% ({{tri.KR.h.r3.cl|.1f}}~{{tri.KR.h.r3.ch|.1f}}) | {{tri.KR.h.r3.dl|.0f}}% | {{tri.KR.h.r3.ic|.1f}}% | {{tri.KR.h.r3.id|.0f}}% |
| 낙폭 | {{tri.KR.h.d1.name}} | {{tri.KR.h.d1.way}} | {{tri.KR.h.d1.yr}} | {{tri.KR.h.d1.c|.1f}}% ({{tri.KR.h.d1.cl|.1f}}~{{tri.KR.h.d1.ch|.1f}}) | {{tri.KR.h.d1.dl|.0f}}% | {{tri.KR.h.d1.ic|.1f}}% | {{tri.KR.h.d1.id|.0f}}% |
|  | {{tri.KR.h.d2.name}} | {{tri.KR.h.d2.way}} | {{tri.KR.h.d2.yr}} | {{tri.KR.h.d2.c|.1f}}% ({{tri.KR.h.d2.cl|.1f}}~{{tri.KR.h.d2.ch|.1f}}) | {{tri.KR.h.d2.dl|.0f}}% | {{tri.KR.h.d2.ic|.1f}}% | {{tri.KR.h.d2.id|.0f}}% |
|  | {{tri.KR.h.d3.name}} | {{tri.KR.h.d3.way}} | {{tri.KR.h.d3.yr}} | {{tri.KR.h.d3.c|.1f}}% ({{tri.KR.h.d3.cl|.1f}}~{{tri.KR.h.d3.ch|.1f}}) | {{tri.KR.h.d3.dl|.0f}}% | {{tri.KR.h.d3.ic|.1f}}% | {{tri.KR.h.d3.id|.0f}}% |
| 종합 | {{tri.KR.h.t1.name}} | {{tri.KR.h.t1.way}} | {{tri.KR.h.t1.yr}} | {{tri.KR.h.t1.c|.1f}}% ({{tri.KR.h.t1.cl|.1f}}~{{tri.KR.h.t1.ch|.1f}}) | {{tri.KR.h.t1.dl|.0f}}% | {{tri.KR.h.t1.ic|.1f}}% | {{tri.KR.h.t1.id|.0f}}% |
|  | {{tri.KR.h.t2.name}} | {{tri.KR.h.t2.way}} | {{tri.KR.h.t2.yr}} | {{tri.KR.h.t2.c|.1f}}% ({{tri.KR.h.t2.cl|.1f}}~{{tri.KR.h.t2.ch|.1f}}) | {{tri.KR.h.t2.dl|.0f}}% | {{tri.KR.h.t2.ic|.1f}}% | {{tri.KR.h.t2.id|.0f}}% |
|  | {{tri.KR.h.t3.name}} | {{tri.KR.h.t3.way}} | {{tri.KR.h.t3.yr}} | {{tri.KR.h.t3.c|.1f}}% ({{tri.KR.h.t3.cl|.1f}}~{{tri.KR.h.t3.ch|.1f}}) | {{tri.KR.h.t3.dl|.0f}}% | {{tri.KR.h.t3.ic|.1f}}% | {{tri.KR.h.t3.id|.0f}}% |

{tab 미국: 조건 세 개를 조합한 상위 전략 | 출처: research/lab_rules/tri/t3k.py(연구 브랜치). 2026년 12월 11일까지, 매매 비용 반영. CAGR은 첫 매수일 12가지의 중앙값과 범위, MDD는 그중 가장 깊은 값}
| 순위 기준 | 전략 | 담는 순서, 종목 수, 매도 | 시작 | CAGR (범위) | MDD | 지수 CAGR | 지수 MDD |
|---|---|---|---:|---:|---:|---:|---:|
| 수익 | {{tri.US.h.r1.name}} | {{tri.US.h.r1.way}} | {{tri.US.h.r1.yr}} | {{tri.US.h.r1.c|.1f}}% ({{tri.US.h.r1.cl|.1f}}~{{tri.US.h.r1.ch|.1f}}) | {{tri.US.h.r1.dl|.0f}}% | {{tri.US.h.r1.ic|.1f}}% | {{tri.US.h.r1.id|.0f}}% |
|  | {{tri.US.h.r2.name}} | {{tri.US.h.r2.way}} | {{tri.US.h.r2.yr}} | {{tri.US.h.r2.c|.1f}}% ({{tri.US.h.r2.cl|.1f}}~{{tri.US.h.r2.ch|.1f}}) | {{tri.US.h.r2.dl|.0f}}% | {{tri.US.h.r2.ic|.1f}}% | {{tri.US.h.r2.id|.0f}}% |
|  | {{tri.US.h.r3.name}} | {{tri.US.h.r3.way}} | {{tri.US.h.r3.yr}} | {{tri.US.h.r3.c|.1f}}% ({{tri.US.h.r3.cl|.1f}}~{{tri.US.h.r3.ch|.1f}}) | {{tri.US.h.r3.dl|.0f}}% | {{tri.US.h.r3.ic|.1f}}% | {{tri.US.h.r3.id|.0f}}% |
| 낙폭 | {{tri.US.h.d1.name}} | {{tri.US.h.d1.way}} | {{tri.US.h.d1.yr}} | {{tri.US.h.d1.c|.1f}}% ({{tri.US.h.d1.cl|.1f}}~{{tri.US.h.d1.ch|.1f}}) | {{tri.US.h.d1.dl|.0f}}% | {{tri.US.h.d1.ic|.1f}}% | {{tri.US.h.d1.id|.0f}}% |
|  | {{tri.US.h.d2.name}} | {{tri.US.h.d2.way}} | {{tri.US.h.d2.yr}} | {{tri.US.h.d2.c|.1f}}% ({{tri.US.h.d2.cl|.1f}}~{{tri.US.h.d2.ch|.1f}}) | {{tri.US.h.d2.dl|.0f}}% | {{tri.US.h.d2.ic|.1f}}% | {{tri.US.h.d2.id|.0f}}% |
|  | {{tri.US.h.d3.name}} | {{tri.US.h.d3.way}} | {{tri.US.h.d3.yr}} | {{tri.US.h.d3.c|.1f}}% ({{tri.US.h.d3.cl|.1f}}~{{tri.US.h.d3.ch|.1f}}) | {{tri.US.h.d3.dl|.0f}}% | {{tri.US.h.d3.ic|.1f}}% | {{tri.US.h.d3.id|.0f}}% |
| 종합 | {{tri.US.h.t1.name}} | {{tri.US.h.t1.way}} | {{tri.US.h.t1.yr}} | {{tri.US.h.t1.c|.1f}}% ({{tri.US.h.t1.cl|.1f}}~{{tri.US.h.t1.ch|.1f}}) | {{tri.US.h.t1.dl|.0f}}% | {{tri.US.h.t1.ic|.1f}}% | {{tri.US.h.t1.id|.0f}}% |
|  | {{tri.US.h.t2.name}} | {{tri.US.h.t2.way}} | {{tri.US.h.t2.yr}} | {{tri.US.h.t2.c|.1f}}% ({{tri.US.h.t2.cl|.1f}}~{{tri.US.h.t2.ch|.1f}}) | {{tri.US.h.t2.dl|.0f}}% | {{tri.US.h.t2.ic|.1f}}% | {{tri.US.h.t2.id|.0f}}% |
|  | {{tri.US.h.t3.name}} | {{tri.US.h.t3.way}} | {{tri.US.h.t3.yr}} | {{tri.US.h.t3.c|.1f}}% ({{tri.US.h.t3.cl|.1f}}~{{tri.US.h.t3.ch|.1f}}) | {{tri.US.h.t3.dl|.0f}}% | {{tri.US.h.t3.ic|.1f}}% | {{tri.US.h.t3.id|.0f}}% |

- 순위를 매기는 기준과 상위 조합의 재측정 방법은 위의 두 개 조합과 같음.
- 백분율 구간은 시장 안 순위이며 [[0%]]가 가장 낮고 [[100%]]가 가장 높음. 배당수익률과 공매도 잔고 비율은 실제 값임.
- '또는'은 두 조건 중 하나만 맞아도 담는 전략이고, '+'는 모두 맞아야 담는 전략임.
- 시작 연도가 전략마다 다름. 자산 증가율은 [[2017년]], 공매도와 ROE, ROA는 [[2016년]], 미국 실적 발표 반응은 [[2018년]]부터 측정함. 지수 수치도 같은 기간으로 맞춤.
- 결과를 본 뒤에 고른 순위임. 미국은 상장폐지 종목이 빠져 실제보다 높게 나왔을 수 있음.

## 시가총액 구간별 결과

한국을 [[7개]], 미국을 [[5개]] 시가총액 구간으로 나누고 구간마다 조건 두 개까지의 조합을 다시 측정함. 종목의 구간은 매주 그때의 시가총액으로 정함. 두 시장을 합해 전략 {{tri.btot|,}}개임.

{tab 한국: 시가총액 구간별 결과와 종합 1위 전략 | 출처: research/lab_rules/band(연구 브랜치). 구간마다 조건 두 개까지의 조합을 모두 측정. 지수를 이긴 비율은 수익률이 높고 낙폭도 얕은 전략의 비율. 2026년 12월 11일까지, 매매 비용 반영}
| 시가총액 | 지수를 이긴 비율 | 종합 [[1위]] 전략 | 담는 순서, 종목 수, 매도 | 시작 | CAGR | MDD |
|---|---:|---|---|---:|---:|---:|
| [[500억 원 이하]] | {{tri.KR.b.b0.both|.1f}}% | {{tri.KR.b.b0.t.name}} | {{tri.KR.b.b0.t.way}} | {{tri.KR.b.b0.t.yr}} | {{tri.KR.b.b0.t.c|.1f}}% | {{tri.KR.b.b0.t.dl|.0f}}% |
| [[500억~1,000억 원]] | {{tri.KR.b.b1.both|.1f}}% | {{tri.KR.b.b1.t.name}} | {{tri.KR.b.b1.t.way}} | {{tri.KR.b.b1.t.yr}} | {{tri.KR.b.b1.t.c|.1f}}% | {{tri.KR.b.b1.t.dl|.0f}}% |
| [[1,000억~3,000억 원]] | {{tri.KR.b.b2.both|.1f}}% | {{tri.KR.b.b2.t.name}} | {{tri.KR.b.b2.t.way}} | {{tri.KR.b.b2.t.yr}} | {{tri.KR.b.b2.t.c|.1f}}% | {{tri.KR.b.b2.t.dl|.0f}}% |
| [[3,000억~6,000억 원]] | {{tri.KR.b.b3.both|.1f}}% | {{tri.KR.b.b3.t.name}} | {{tri.KR.b.b3.t.way}} | {{tri.KR.b.b3.t.yr}} | {{tri.KR.b.b3.t.c|.1f}}% | {{tri.KR.b.b3.t.dl|.0f}}% |
| [[6,000억~1조 원]] | {{tri.KR.b.b4.both|.1f}}% | {{tri.KR.b.b4.t.name}} | {{tri.KR.b.b4.t.way}} | {{tri.KR.b.b4.t.yr}} | {{tri.KR.b.b4.t.c|.1f}}% | {{tri.KR.b.b4.t.dl|.0f}}% |
| [[1조~10조 원]] | {{tri.KR.b.b5.both|.1f}}% | {{tri.KR.b.b5.t.name}} | {{tri.KR.b.b5.t.way}} | {{tri.KR.b.b5.t.yr}} | {{tri.KR.b.b5.t.c|.1f}}% | {{tri.KR.b.b5.t.dl|.0f}}% |
| [[10조 원 초과]] | {{tri.KR.b.b6.both|.1f}}% | {{tri.KR.b.b6.t.name}} | {{tri.KR.b.b6.t.way}} | {{tri.KR.b.b6.t.yr}} | {{tri.KR.b.b6.t.c|.1f}}% | {{tri.KR.b.b6.t.dl|.0f}}% |

{tab 미국: 시가총액 구간별 결과와 종합 1위 전략 | 출처: research/lab_rules/band(연구 브랜치). 구간마다 조건 두 개까지의 조합을 모두 측정. 지수를 이긴 비율은 수익률이 높고 낙폭도 얕은 전략의 비율. 2026년 12월 11일까지, 매매 비용 반영}
| 시가총액 | 지수를 이긴 비율 | 종합 [[1위]] 전략 | 담는 순서, 종목 수, 매도 | 시작 | CAGR | MDD |
|---|---:|---|---|---:|---:|---:|
| [[3억 달러 이하]] | {{tri.US.b.b0.both|.1f}}% | {{tri.US.b.b0.t.name}} | {{tri.US.b.b0.t.way}} | {{tri.US.b.b0.t.yr}} | {{tri.US.b.b0.t.c|.1f}}% | {{tri.US.b.b0.t.dl|.0f}}% |
| [[3억~10억 달러]] | {{tri.US.b.b1.both|.1f}}% | {{tri.US.b.b1.t.name}} | {{tri.US.b.b1.t.way}} | {{tri.US.b.b1.t.yr}} | {{tri.US.b.b1.t.c|.1f}}% | {{tri.US.b.b1.t.dl|.0f}}% |
| [[10억~30억 달러]] | {{tri.US.b.b2.both|.1f}}% | {{tri.US.b.b2.t.name}} | {{tri.US.b.b2.t.way}} | {{tri.US.b.b2.t.yr}} | {{tri.US.b.b2.t.c|.1f}}% | {{tri.US.b.b2.t.dl|.0f}}% |
| [[30억~100억 달러]] | {{tri.US.b.b3.both|.1f}}% | {{tri.US.b.b3.t.name}} | {{tri.US.b.b3.t.way}} | {{tri.US.b.b3.t.yr}} | {{tri.US.b.b3.t.c|.1f}}% | {{tri.US.b.b3.t.dl|.0f}}% |
| [[100억 달러 초과]] | {{tri.US.b.b4.both|.1f}}% | {{tri.US.b.b4.t.name}} | {{tri.US.b.b4.t.way}} | {{tri.US.b.b4.t.yr}} | {{tri.US.b.b4.t.c|.1f}}% | {{tri.US.b.b4.t.dl|.0f}}% |

- 한국은 가장 작은 구간의 비율이 가장 높고 가장 큰 구간이 가장 낮음. 작은 종목은 거래가 적어 실제 매매 비용이 가정한 값(편도 한국 [[0.5%]], 미국 [[0.3%]])보다 클 수 있음.
- 미국의 작은 구간은 상장폐지 종목이 빠진 영향을 크게 받아 실제보다 높게 나왔을 수 있음.

## 보유 기간에 따라 달라지는 팩터의 힘

매주 팩터의 순위와 이후 수익률의 순위가 얼마나 함께 움직였는지 계산함. [[0]]이면 관계가 없고, 음수이면 값이 낮을수록 이후 수익률이 높았다는 뜻임. 주식에서는 [[5]] 안팎도 의미 있는 크기로 봄. 괄호 안의 t값은 우연과 구별되는 정도이며 절댓값 [[2]] 이상을 기준으로 봄.

{tab 한국: 보유 기간별 팩터와 수익률의 관계 | 출처: research/redesign/factor_ic.py. 상관계수에 100을 곱한 값, 괄호는 t값. 2004~2026년}
| 팩터 | [[1주]] | [[1개월]] | [[3개월]] | [[6개월]] | [[1년]] | [[2년]] |
|---|---:|---:|---:|---:|---:|---:|
| 변동성 | {{ich.KR.vol:26.w1.ic|.1f}} ({{ich.KR.vol:26.w1.t|.1f}}) | {{ich.KR.vol:26.w4.ic|.1f}} ({{ich.KR.vol:26.w4.t|.1f}}) | {{ich.KR.vol:26.w13.ic|.1f}} ({{ich.KR.vol:26.w13.t|.1f}}) | {{ich.KR.vol:26.w26.ic|.1f}} ({{ich.KR.vol:26.w26.t|.1f}}) | {{ich.KR.vol:26.w52.ic|.1f}} ({{ich.KR.vol:26.w52.t|.1f}}) | {{ich.KR.vol:26.w104.ic|.1f}} ({{ich.KR.vol:26.w104.t|.1f}}) |
| PBR | {{ich.KR.pbr.w1.ic|.1f}} ({{ich.KR.pbr.w1.t|.1f}}) | {{ich.KR.pbr.w4.ic|.1f}} ({{ich.KR.pbr.w4.t|.1f}}) | {{ich.KR.pbr.w13.ic|.1f}} ({{ich.KR.pbr.w13.t|.1f}}) | {{ich.KR.pbr.w26.ic|.1f}} ({{ich.KR.pbr.w26.t|.1f}}) | {{ich.KR.pbr.w52.ic|.1f}} ({{ich.KR.pbr.w52.t|.1f}}) | {{ich.KR.pbr.w104.ic|.1f}} ({{ich.KR.pbr.w104.t|.1f}}) |
| PSR | {{ich.KR.psr.w1.ic|.1f}} ({{ich.KR.psr.w1.t|.1f}}) | {{ich.KR.psr.w4.ic|.1f}} ({{ich.KR.psr.w4.t|.1f}}) | {{ich.KR.psr.w13.ic|.1f}} ({{ich.KR.psr.w13.t|.1f}}) | {{ich.KR.psr.w26.ic|.1f}} ({{ich.KR.psr.w26.t|.1f}}) | {{ich.KR.psr.w52.ic|.1f}} ({{ich.KR.psr.w52.t|.1f}}) | {{ich.KR.psr.w104.ic|.1f}} ({{ich.KR.psr.w104.t|.1f}}) |
| [[52주]] 고점 대비 | {{ich.KR.dist_hi:52.w1.ic|.1f}} ({{ich.KR.dist_hi:52.w1.t|.1f}}) | {{ich.KR.dist_hi:52.w4.ic|.1f}} ({{ich.KR.dist_hi:52.w4.t|.1f}}) | {{ich.KR.dist_hi:52.w13.ic|.1f}} ({{ich.KR.dist_hi:52.w13.t|.1f}}) | {{ich.KR.dist_hi:52.w26.ic|.1f}} ({{ich.KR.dist_hi:52.w26.t|.1f}}) | {{ich.KR.dist_hi:52.w52.ic|.1f}} ({{ich.KR.dist_hi:52.w52.t|.1f}}) | {{ich.KR.dist_hi:52.w104.ic|.1f}} ({{ich.KR.dist_hi:52.w104.t|.1f}}) |
| PER | {{ich.KR.per.w1.ic|.1f}} ({{ich.KR.per.w1.t|.1f}}) | {{ich.KR.per.w4.ic|.1f}} ({{ich.KR.per.w4.t|.1f}}) | {{ich.KR.per.w13.ic|.1f}} ({{ich.KR.per.w13.t|.1f}}) | {{ich.KR.per.w26.ic|.1f}} ({{ich.KR.per.w26.t|.1f}}) | {{ich.KR.per.w52.ic|.1f}} ({{ich.KR.per.w52.t|.1f}}) | {{ich.KR.per.w104.ic|.1f}} ({{ich.KR.per.w104.t|.1f}}) |
| ROE | {{ich.KR.roe.w1.ic|.1f}} ({{ich.KR.roe.w1.t|.1f}}) | {{ich.KR.roe.w4.ic|.1f}} ({{ich.KR.roe.w4.t|.1f}}) | {{ich.KR.roe.w13.ic|.1f}} ({{ich.KR.roe.w13.t|.1f}}) | {{ich.KR.roe.w26.ic|.1f}} ({{ich.KR.roe.w26.t|.1f}}) | {{ich.KR.roe.w52.ic|.1f}} ({{ich.KR.roe.w52.t|.1f}}) | {{ich.KR.roe.w104.ic|.1f}} ({{ich.KR.roe.w104.t|.1f}}) |
| 영업이익률 | {{ich.KR.opm.w1.ic|.1f}} ({{ich.KR.opm.w1.t|.1f}}) | {{ich.KR.opm.w4.ic|.1f}} ({{ich.KR.opm.w4.t|.1f}}) | {{ich.KR.opm.w13.ic|.1f}} ({{ich.KR.opm.w13.t|.1f}}) | {{ich.KR.opm.w26.ic|.1f}} ({{ich.KR.opm.w26.t|.1f}}) | {{ich.KR.opm.w52.ic|.1f}} ({{ich.KR.opm.w52.t|.1f}}) | {{ich.KR.opm.w104.ic|.1f}} ({{ich.KR.opm.w104.t|.1f}}) |
| 영업이익 증가율 | {{ich.KR.op_yoy.w1.ic|.1f}} ({{ich.KR.op_yoy.w1.t|.1f}}) | {{ich.KR.op_yoy.w4.ic|.1f}} ({{ich.KR.op_yoy.w4.t|.1f}}) | {{ich.KR.op_yoy.w13.ic|.1f}} ({{ich.KR.op_yoy.w13.t|.1f}}) | {{ich.KR.op_yoy.w26.ic|.1f}} ({{ich.KR.op_yoy.w26.t|.1f}}) | {{ich.KR.op_yoy.w52.ic|.1f}} ({{ich.KR.op_yoy.w52.t|.1f}}) | {{ich.KR.op_yoy.w104.ic|.1f}} ({{ich.KR.op_yoy.w104.t|.1f}}) |
| 매출 증가율(전년) | {{ich.KR.rev_yoy.w1.ic|.1f}} ({{ich.KR.rev_yoy.w1.t|.1f}}) | {{ich.KR.rev_yoy.w4.ic|.1f}} ({{ich.KR.rev_yoy.w4.t|.1f}}) | {{ich.KR.rev_yoy.w13.ic|.1f}} ({{ich.KR.rev_yoy.w13.t|.1f}}) | {{ich.KR.rev_yoy.w26.ic|.1f}} ({{ich.KR.rev_yoy.w26.t|.1f}}) | {{ich.KR.rev_yoy.w52.ic|.1f}} ({{ich.KR.rev_yoy.w52.t|.1f}}) | {{ich.KR.rev_yoy.w104.ic|.1f}} ({{ich.KR.rev_yoy.w104.t|.1f}}) |
| 이익 개선폭 | {{ich.KR.oi_g.w1.ic|.1f}} ({{ich.KR.oi_g.w1.t|.1f}}) | {{ich.KR.oi_g.w4.ic|.1f}} ({{ich.KR.oi_g.w4.t|.1f}}) | {{ich.KR.oi_g.w13.ic|.1f}} ({{ich.KR.oi_g.w13.t|.1f}}) | {{ich.KR.oi_g.w26.ic|.1f}} ({{ich.KR.oi_g.w26.t|.1f}}) | {{ich.KR.oi_g.w52.ic|.1f}} ({{ich.KR.oi_g.w52.t|.1f}}) | {{ich.KR.oi_g.w104.ic|.1f}} ({{ich.KR.oi_g.w104.t|.1f}}) |
| [[5주선]] 대비 괴리 | {{ich.KR.ma_gap:5.w1.ic|.1f}} ({{ich.KR.ma_gap:5.w1.t|.1f}}) | {{ich.KR.ma_gap:5.w4.ic|.1f}} ({{ich.KR.ma_gap:5.w4.t|.1f}}) | {{ich.KR.ma_gap:5.w13.ic|.1f}} ({{ich.KR.ma_gap:5.w13.t|.1f}}) | {{ich.KR.ma_gap:5.w26.ic|.1f}} ({{ich.KR.ma_gap:5.w26.t|.1f}}) | {{ich.KR.ma_gap:5.w52.ic|.1f}} ({{ich.KR.ma_gap:5.w52.t|.1f}}) | {{ich.KR.ma_gap:5.w104.ic|.1f}} ({{ich.KR.ma_gap:5.w104.t|.1f}}) |
| MACD | {{ich.KR.macd_hist.w1.ic|.1f}} ({{ich.KR.macd_hist.w1.t|.1f}}) | {{ich.KR.macd_hist.w4.ic|.1f}} ({{ich.KR.macd_hist.w4.t|.1f}}) | {{ich.KR.macd_hist.w13.ic|.1f}} ({{ich.KR.macd_hist.w13.t|.1f}}) | {{ich.KR.macd_hist.w26.ic|.1f}} ({{ich.KR.macd_hist.w26.t|.1f}}) | {{ich.KR.macd_hist.w52.ic|.1f}} ({{ich.KR.macd_hist.w52.t|.1f}}) | {{ich.KR.macd_hist.w104.ic|.1f}} ({{ich.KR.macd_hist.w104.t|.1f}}) |
| [[13주]] 상승률 | {{ich.KR.ret:13.w1.ic|.1f}} ({{ich.KR.ret:13.w1.t|.1f}}) | {{ich.KR.ret:13.w4.ic|.1f}} ({{ich.KR.ret:13.w4.t|.1f}}) | {{ich.KR.ret:13.w13.ic|.1f}} ({{ich.KR.ret:13.w13.t|.1f}}) | {{ich.KR.ret:13.w26.ic|.1f}} ({{ich.KR.ret:13.w26.t|.1f}}) | {{ich.KR.ret:13.w52.ic|.1f}} ({{ich.KR.ret:13.w52.t|.1f}}) | {{ich.KR.ret:13.w104.ic|.1f}} ({{ich.KR.ret:13.w104.t|.1f}}) |

{% ich.KR.vol:26.w104.ic < ich.KR.vol:26.w1.ic && ich.KR.pbr.w104.ic < ich.KR.pbr.w1.ic %}한국은 변동성과 PBR이 낮은 종목의 수익률 순위가 모든 기간에서 높았고, 오래 보유할수록 관계가 강해짐.{% end %} {% ich.KR.ma_gap:5.w1.t < -2 && ich.KR.ma_gap:5.w52.ic > 0 %}주가 추세 지표는 기간에 따라 방향이 바뀜. 최근 많이 오른 종목은 [[1주]]에서 [[1개월]] 사이에는 순위가 낮았으나, [[1년]] 뒤에는 약하게 높아짐.{% end %} 영업이익 증가율과 이익 개선폭은 짧은 기간일수록 t값이 큼.

{tab 미국: 보유 기간별 팩터와 수익률의 관계 | 출처: research/redesign/factor_ic.py. 상관계수에 100을 곱한 값, 괄호는 t값. 2010~2026년, 시가총액 30억 달러 이상}
| 팩터 | [[1주]] | [[1개월]] | [[3개월]] | [[6개월]] | [[1년]] | [[2년]] |
|---|---:|---:|---:|---:|---:|---:|
| ROE | {{ich.US.roe.w1.ic|.1f}} ({{ich.US.roe.w1.t|.1f}}) | {{ich.US.roe.w4.ic|.1f}} ({{ich.US.roe.w4.t|.1f}}) | {{ich.US.roe.w13.ic|.1f}} ({{ich.US.roe.w13.t|.1f}}) | {{ich.US.roe.w26.ic|.1f}} ({{ich.US.roe.w26.t|.1f}}) | {{ich.US.roe.w52.ic|.1f}} ({{ich.US.roe.w52.t|.1f}}) | {{ich.US.roe.w104.ic|.1f}} ({{ich.US.roe.w104.t|.1f}}) |
| 이익 개선폭 | {{ich.US.oi_g.w1.ic|.1f}} ({{ich.US.oi_g.w1.t|.1f}}) | {{ich.US.oi_g.w4.ic|.1f}} ({{ich.US.oi_g.w4.t|.1f}}) | {{ich.US.oi_g.w13.ic|.1f}} ({{ich.US.oi_g.w13.t|.1f}}) | {{ich.US.oi_g.w26.ic|.1f}} ({{ich.US.oi_g.w26.t|.1f}}) | {{ich.US.oi_g.w52.ic|.1f}} ({{ich.US.oi_g.w52.t|.1f}}) | {{ich.US.oi_g.w104.ic|.1f}} ({{ich.US.oi_g.w104.t|.1f}}) |
| 영업이익 증가율 | {{ich.US.op_yoy.w1.ic|.1f}} ({{ich.US.op_yoy.w1.t|.1f}}) | {{ich.US.op_yoy.w4.ic|.1f}} ({{ich.US.op_yoy.w4.t|.1f}}) | {{ich.US.op_yoy.w13.ic|.1f}} ({{ich.US.op_yoy.w13.t|.1f}}) | {{ich.US.op_yoy.w26.ic|.1f}} ({{ich.US.op_yoy.w26.t|.1f}}) | {{ich.US.op_yoy.w52.ic|.1f}} ({{ich.US.op_yoy.w52.t|.1f}}) | {{ich.US.op_yoy.w104.ic|.1f}} ({{ich.US.op_yoy.w104.t|.1f}}) |
| 매출 증가율(전년) | {{ich.US.rev_yoy.w1.ic|.1f}} ({{ich.US.rev_yoy.w1.t|.1f}}) | {{ich.US.rev_yoy.w4.ic|.1f}} ({{ich.US.rev_yoy.w4.t|.1f}}) | {{ich.US.rev_yoy.w13.ic|.1f}} ({{ich.US.rev_yoy.w13.t|.1f}}) | {{ich.US.rev_yoy.w26.ic|.1f}} ({{ich.US.rev_yoy.w26.t|.1f}}) | {{ich.US.rev_yoy.w52.ic|.1f}} ({{ich.US.rev_yoy.w52.t|.1f}}) | {{ich.US.rev_yoy.w104.ic|.1f}} ({{ich.US.rev_yoy.w104.t|.1f}}) |
| 매출 증가율(전 분기) | {{ich.US.rev_qoq.w1.ic|.1f}} ({{ich.US.rev_qoq.w1.t|.1f}}) | {{ich.US.rev_qoq.w4.ic|.1f}} ({{ich.US.rev_qoq.w4.t|.1f}}) | {{ich.US.rev_qoq.w13.ic|.1f}} ({{ich.US.rev_qoq.w13.t|.1f}}) | {{ich.US.rev_qoq.w26.ic|.1f}} ({{ich.US.rev_qoq.w26.t|.1f}}) | {{ich.US.rev_qoq.w52.ic|.1f}} ({{ich.US.rev_qoq.w52.t|.1f}}) | {{ich.US.rev_qoq.w104.ic|.1f}} ({{ich.US.rev_qoq.w104.t|.1f}}) |
| 부채비율 | {{ich.US.debt.w1.ic|.1f}} ({{ich.US.debt.w1.t|.1f}}) | {{ich.US.debt.w4.ic|.1f}} ({{ich.US.debt.w4.t|.1f}}) | {{ich.US.debt.w13.ic|.1f}} ({{ich.US.debt.w13.t|.1f}}) | {{ich.US.debt.w26.ic|.1f}} ({{ich.US.debt.w26.t|.1f}}) | {{ich.US.debt.w52.ic|.1f}} ({{ich.US.debt.w52.t|.1f}}) | {{ich.US.debt.w104.ic|.1f}} ({{ich.US.debt.w104.t|.1f}}) |
| [[5주선]] 대비 괴리 | {{ich.US.ma_gap:5.w1.ic|.1f}} ({{ich.US.ma_gap:5.w1.t|.1f}}) | {{ich.US.ma_gap:5.w4.ic|.1f}} ({{ich.US.ma_gap:5.w4.t|.1f}}) | {{ich.US.ma_gap:5.w13.ic|.1f}} ({{ich.US.ma_gap:5.w13.t|.1f}}) | {{ich.US.ma_gap:5.w26.ic|.1f}} ({{ich.US.ma_gap:5.w26.t|.1f}}) | {{ich.US.ma_gap:5.w52.ic|.1f}} ({{ich.US.ma_gap:5.w52.t|.1f}}) | {{ich.US.ma_gap:5.w104.ic|.1f}} ({{ich.US.ma_gap:5.w104.t|.1f}}) |
| 영업이익률 | {{ich.US.opm.w1.ic|.1f}} ({{ich.US.opm.w1.t|.1f}}) | {{ich.US.opm.w4.ic|.1f}} ({{ich.US.opm.w4.t|.1f}}) | {{ich.US.opm.w13.ic|.1f}} ({{ich.US.opm.w13.t|.1f}}) | {{ich.US.opm.w26.ic|.1f}} ({{ich.US.opm.w26.t|.1f}}) | {{ich.US.opm.w52.ic|.1f}} ({{ich.US.opm.w52.t|.1f}}) | {{ich.US.opm.w104.ic|.1f}} ({{ich.US.opm.w104.t|.1f}}) |
| PBR | {{ich.US.pbr.w1.ic|.1f}} ({{ich.US.pbr.w1.t|.1f}}) | {{ich.US.pbr.w4.ic|.1f}} ({{ich.US.pbr.w4.t|.1f}}) | {{ich.US.pbr.w13.ic|.1f}} ({{ich.US.pbr.w13.t|.1f}}) | {{ich.US.pbr.w26.ic|.1f}} ({{ich.US.pbr.w26.t|.1f}}) | {{ich.US.pbr.w52.ic|.1f}} ({{ich.US.pbr.w52.t|.1f}}) | {{ich.US.pbr.w104.ic|.1f}} ({{ich.US.pbr.w104.t|.1f}}) |
| 변동성 | {{ich.US.vol:26.w1.ic|.1f}} ({{ich.US.vol:26.w1.t|.1f}}) | {{ich.US.vol:26.w4.ic|.1f}} ({{ich.US.vol:26.w4.t|.1f}}) | {{ich.US.vol:26.w13.ic|.1f}} ({{ich.US.vol:26.w13.t|.1f}}) | {{ich.US.vol:26.w26.ic|.1f}} ({{ich.US.vol:26.w26.t|.1f}}) | {{ich.US.vol:26.w52.ic|.1f}} ({{ich.US.vol:26.w52.t|.1f}}) | {{ich.US.vol:26.w104.ic|.1f}} ({{ich.US.vol:26.w104.t|.1f}}) |
| PER | {{ich.US.per.w1.ic|.1f}} ({{ich.US.per.w1.t|.1f}}) | {{ich.US.per.w4.ic|.1f}} ({{ich.US.per.w4.t|.1f}}) | {{ich.US.per.w13.ic|.1f}} ({{ich.US.per.w13.t|.1f}}) | {{ich.US.per.w26.ic|.1f}} ({{ich.US.per.w26.t|.1f}}) | {{ich.US.per.w52.ic|.1f}} ({{ich.US.per.w52.t|.1f}}) | {{ich.US.per.w104.ic|.1f}} ({{ich.US.per.w104.t|.1f}}) |

{% ich.US.roe.w1.t > 2 && ich.US.roe.w4.t > 2 && ich.US.roe.w52.t > 2 && ich.US.roe.w104.t > 2 %}미국은 ROE가 [[1주]], [[1개월]], [[1년]], [[2년]]에서 모두 기준을 넘어 가장 꾸준함.{% end %} {% ich.US.oi_g.w1.t > 2 && ich.US.op_yoy.w1.t > 2 && ich.US.oi_g.w26.t < 2 %}이익 개선폭과 영업이익 증가율은 [[1주]]에서 뚜렷하지만 [[6개월]]이 지나면 사라짐.{% end %} 매출 증가율(전 분기)은 [[3개월]]에서만 기준을 넘음. 따라서 미국에 뚜렷한 지표가 없다는 이전 판단은 [[3개월]]만 본 결과였으며 정정함. 다만 관계의 크기는 대체로 한국의 [[절반]] 이하이고, 여러 팩터와 기간을 함께 보면 일부는 우연히 기준을 넘을 수 있음.

상관이 크다고 지수를 이기는 것은 아님. 전 기간을 보고 계산한 값이며 비용을 반영하지 않음.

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

## 한국 소형주 전략

시가총액 하위 [[20%]] 종목을 대상으로 별도 시험한 결과임. 매년 과거 자료만으로 고른 [[1위]] 전략을 [[20종목]]으로 운용하고, 편도 비용 [[0.5%]]를 반영함.

{fig curve | [[2012년]]에 투자한 돈의 변화 | 출처: research/redesign/alloc.py. 세로축은 배수이며 한 칸이 약 세 배인 눈금}

성적이 좋은 만큼 위험과 한계도 큼.

- {% alloc.s.r5 < alloc.k.r5 %}**최근 부진**: 최근 [[5년]] 연수익률은 {{alloc.s.r5|.1f}}%로 KODEX [[200]]({{alloc.k.r5|.1f}}%)을 하회함.{% end %}
- **소수의 급등에 의존**: 한 주의 상승을 [[30%]]까지만 인정하면 연수익률이 [[10%]] 수준으로 낮아짐.
- **시작 시점의 영향**: 교체 주를 달리하면 연수익률이 {{alloc.offset.slo|.1f}}~{{alloc.offset.shi|.1f}}% 사이에서 달라짐.
- **거래 규모의 한계**: 고른 종목의 하루 거래대금 중간값이 약 [[0.7억 원]]으로, 큰 금액은 같은 가격에 사고팔기 어려움.
- **미확인**: 관리종목을 제외하지 않았고, 상장 유지 기준 강화의 영향을 확인하지 못함.

## 웹사이트에 저장된 전략의 성적

[[12월 29일]]까지의 저장 성적은 대부분 매매 규칙 한 벌(상대강도 높은 순, 최대 [[10종목]], 고점 대비 [[20%]] 하락 시 매도 등)로 측정한 값임. 규칙이 성적을 좌우하므로 [[12월 30일]]에 규칙 없이 전부 다시 측정하여 교체함. 종목 조합마다 담는 종목(전부, 시가총액 큰 순과 작은 순 [[10·20·50개]]), 비중(같은 금액, 시가총액, 시가총액에 모멘텀 점수를 곱한 값), 교체 주기([[1·4·13·26·52주]])를 바꾼 {{ways.KR.ways}}가지 방법을 모두 적용함. 어느 방법도 기준으로 두지 않음.

{tab 저장된 전략의 성적 | 출처: 규칙 없는 전수 측정(2026-12-30). 비율은 전 방법을 합친 값. 매도 30건 미만도 포함}
| 시장 | 방법마다 측정한 조합 | 지수 연수익률 | 지수보다 수익률이 높음 | 낙폭도 더 얕음 |
|---|---:|---:|---:|---:|
| 한국 전체 | {{ways.KR.cond|,}}개 | {{ways.KR.bm|.1f}}% | {{ways.KR.up|.1f}}% | {{ways.KR.win|.2f}}% |
| 코스피 | {{ways.KR_KOSPI.cond|,}}개 | {{ways.KR_KOSPI.bm|.1f}}% | {{ways.KR_KOSPI.up|.1f}}% | {{ways.KR_KOSPI.win|.2f}}% |
| 코스닥 | {{ways.KR_KOSDAQ.cond|,}}개 | {{ways.KR_KOSDAQ.bm|.1f}}% | {{ways.KR_KOSDAQ.up|.1f}}% | {{ways.KR_KOSDAQ.win|.2f}}% |
| 미국 전체 | {{ways.US.cond|,}}개 | {{ways.US.bm|.1f}}% | {{ways.US.up|.1f}}% | {{ways.US.win|.2f}}% |
| 뉴욕증권거래소 | {{ways.US_NYSE.cond|,}}개 | {{ways.US_NYSE.bm|.1f}}% | {{ways.US_NYSE.up|.1f}}% | {{ways.US_NYSE.win|.2f}}% |
| 나스닥 | {{ways.US_NASDAQ.cond|,}}개 | {{ways.US_NASDAQ.bm|.1f}}% | {{ways.US_NASDAQ.up|.1f}}% | {{ways.US_NASDAQ.win|.2f}}% |

{tab 조건별로 본 지수보다 수익률이 높은 전략의 비율 | 출처: 규칙 없는 전수 측정(2026-12-30). 해당 조건의 전 방법과 전 조합을 합친 값}
| 구분 | 한국 | 미국 |
|---|---:|---:|
| 교체 주기 [[1주]] | {{ways.KR.e.1|.1f}}% | {{ways.US.e.1|.1f}}% |
| 교체 주기 [[4주]] | {{ways.KR.e.4|.1f}}% | {{ways.US.e.4|.1f}}% |
| 교체 주기 [[13주]] | {{ways.KR.e.13|.1f}}% | {{ways.US.e.13|.1f}}% |
| 교체 주기 [[26주]] | {{ways.KR.e.26|.1f}}% | {{ways.US.e.26|.1f}}% |
| 교체 주기 [[52주]] | {{ways.KR.e.52|.1f}}% | {{ways.US.e.52|.1f}}% |
| 비중: 같은 금액 | {{ways.KR.w.equal|.1f}}% | {{ways.US.w.equal|.1f}}% |
| 비중: 시가총액 | {{ways.KR.w.mcap|.1f}}% | {{ways.US.w.mcap|.1f}}% |
| 비중: 시가총액과 모멘텀 점수 | {{ways.KR.w.score|.1f}}% | {{ways.US.w.score|.1f}}% |
| 팩터 [[1개]] | {{ways.KR.f.1|.1f}}% | {{ways.US.f.1|.1f}}% |
| 팩터 [[2개]] | {{ways.KR.f.2|.1f}}% | {{ways.US.f.2|.1f}}% |
| 팩터 [[3개]] | {{ways.KR.f.3|.1f}}% | {{ways.US.f.3|.1f}}% |
| 팩터 [[4개]] | {{ways.KR.f.4|.1f}}% | {{ways.US.f.4|.1f}}% |
| 팩터 [[5개]] | {{ways.KR.f.5|.1f}}% | {{ways.US.f.5|.1f}}% |
| 팩터 [[6개]] | {{ways.KR.f.6|.1f}}% | {{ways.US.f.6|.1f}}% |

- {% ways.KR.e.1 < ways.KR.e.13 && ways.KR.e.13 < ways.KR.e.52 && ways.US.e.1 < ways.US.e.13 && ways.US.e.13 < ways.US.e.52 %}**교체 주기**: 자주 바꿀수록 지수를 넘는 전략이 적음.{% end %} 매매 비용이 차지하는 몫은 따로 측정하지 않음.
- {% ways.KR.w.mcap > ways.KR.w.equal && ways.US.w.mcap > ways.US.w.equal %}**비중**: 시가총액 비중이 같은 금액보다 비율이 높으나 차이는 교체 주기보다 작음.{% end %}
- {% ways.KR.f.1 > ways.KR.f.6 && ways.US.f.1 > ways.US.f.6 %}**팩터 수**: 조건을 많이 겹칠수록 비율이 낮아짐.{% end %}
- {% ways.KR.gaphi < 0 && ways.US.gaphi < 0 %}**중간 성적**: 어느 방법에서도 중간에 있는 전략은 지수에 못 미침. 연수익률 차이는 가장 나은 방법에서도 한국 {{ways.KR.gaphi|.1f}}%포인트, 미국 {{ways.US.gaphi|.1f}}%포인트임.{% end %}

{tab 매년 초 과거 성적으로 상위 전략을 골라 1년씩 썼을 때의 연수익률 | 출처: 규칙 없는 전수 측정(2026-12-30). 5년 이상 성적이 쌓이고 매도 30건 이상인 전략에서 선정. 갈아타는 비용은 제외}
| 고르는 기준 | 한국 | 미국 |
|---|---:|---:|
| 기간 | {{ways.KR.walk.y0}}~{{ways.KR.walk.y1}}년 | {{ways.US.walk.y0}}~{{ways.US.walk.y1}}년 |
| 지수 | {{ways.KR.walk.idx|.1f}}% | {{ways.US.walk.idx|.1f}}% |
| 수익률 상위 [[1개]] | {{ways.KR.walk.r.cagr1|.1f}}% | {{ways.US.walk.r.cagr1|.1f}}% |
| 수익률 상위 [[10개]] | {{ways.KR.walk.r.cagr10|.1f}}% | {{ways.US.walk.r.cagr10|.1f}}% |
| 수익률 상위 [[100개]] | {{ways.KR.walk.r.cagr100|.1f}}% | {{ways.US.walk.r.cagr100|.1f}}% |
| 낙폭 대비 수익률 상위 [[1개]] | {{ways.KR.walk.r.calmar1|.1f}}% | {{ways.US.walk.r.calmar1|.1f}}% |
| 낙폭 대비 수익률 상위 [[10개]] | {{ways.KR.walk.r.calmar10|.1f}}% | {{ways.US.walk.r.calmar10|.1f}}% |
| 낙폭 대비 수익률 상위 [[100개]] | {{ways.KR.walk.r.calmar100|.1f}}% | {{ways.US.walk.r.calmar100|.1f}}% |

{% ways.KR.walk.hi < ways.KR.walk.idx && ways.US.walk.hi < ways.US.walk.idx %}두 시장 모두 어떤 기준으로 골라도 지수에 못 미침. 과거 성적이 좋았다는 사실만으로는 다음 해의 우수한 전략을 골라낼 수 없음.{% end %}

## 결론의 한계

- 가능한 모든 전략을 시험한 것이 아님. 시험하지 않은 조합에서 다른 결과가 나올 수 있음.
- 미국은 상장폐지 종목이 빠져 있어 실제보다 좋게 나왔을 수 있음.
- 한국 소형주는 대형주 결과를 본 뒤 범위를 넓힌 시험임. 처음부터 계획한 시험보다 우연의 가능성이 큼.
- 운용 후보는 결과를 본 뒤에 고름. 앞으로의 성적은 과거보다 낮을 가능성이 높음.
- 웹사이트 저장 성적은 평균 [[5종목]]이 되지 않는 조합과, 신호를 섞어 조건이 [[4개]] 이상인 조합을 측정하지 않음.
- 교체 주기가 [[26주]]나 [[52주]]인 방법은 시작하는 주 하나로만 측정함. 시작하는 주를 바꾸면 성적이 달라질 수 있음.
- 세금은 반영하지 않음.
