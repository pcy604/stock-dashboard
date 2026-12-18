# -*- coding: utf-8 -*-
"""시황 게시글 5절 구조 회귀 (2026-12-18) — 쇼츠와 제목·순서 통일, 중복 제거,
분모·확정 주 통일, 미국 글 한국 재료 제거, 원인 한 줄 가드, 플랫폼별 길이."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import market_post as P
import market_report as M

PP = dict(asof="2026-12-08", avg_ret_pct=7.4, win_n=5, sleeves={
    "KR": dict(n=10, since="2026-11-03", positions=[
        dict(sym="356680", name="엑스게이트", ret_pct=74.4, from_peak_pct=0.0),
        dict(sym="396300", name="HT로보틱스", ret_pct=-7.7, from_peak_pct=-14.6)]),
    "US": dict(n=0, since=None, positions=[])})

KR = dict(kind="kr", generated="2026-12-17 15:45",
          indices=[dict(sym="^KS11", name="코스피", date="2026-12-17", close=5153.66, d1=2.3, d5=-3.7, m1=1.7,
                        from_52w_high=-31.1, gate5w=dict(on=False, live_gap=2.1)),
                   dict(sym="^KQ11", name="코스닥", date="2026-12-17", close=743.46, d1=1.5,
                        gate5w=dict(on=True, live_gap=5.7)),
                   dict(sym="KRW=X", name="원/달러", date="2026-12-17", close=1345.8, d1=0.4)],
          stocks={"KR": dict(universe=1303, turnover_tn={"코스피": 11.8, "코스닥": 6.9},
                             breadth_all=dict(up=1321, down=1186, flat=146, limit_up=6, limit_down=0),
                             megacaps=[dict(name="삼성전자", sym="005930", ret=2.9),
                                       dict(name="SK하이닉스", sym="000660", ret=4.0),
                                       dict(name="삼성생명", sym="032830", ret=6.7)],
                             sectors=[dict(name="보험", ret=7.0, lead="삼성생명"),
                                      dict(name="육상 여객 운송", ret=6.8, lead="천일고속"),
                                      dict(name="컴퓨터 프로그래밍", ret=6.8, lead="삼성에스디에스"),
                                      dict(name="영화", ret=-4.2, lead="스튜디오드래곤"),
                                      dict(name="항공 여객 운송", ret=-2.9, lead="대한항공")],
                             themes_top=[dict(name="보안주", ret=6.3, lead=[dict(name="윈스테크넷", ret=28.2),
                                                                           dict(name="안랩", ret=25.7)])],
                             top=[dict(name="자화전자", sym="033240", ret=29.8),
                                  dict(name="윈스테크넷", sym="136540", ret=28.2),
                                  dict(name="0091L0", sym="0091L0", ret=23.7),
                                  dict(name="안랩", sym="053800", ret=25.7)],
                             bottom=[dict(name="퓨쳐켐", sym="220260", ret=-15.6),
                                     dict(name="펄어비스", sym="263750", ret=-14.7)],
                             turnover_top=[dict(name="SK하이닉스", sym="000660", ret=4.0, amt_b=26221)],
                             featured=[])},
          internals_kr=dict(new_high_52w=dict(n=10, universe=1295, top=[dict(name="안랩", ret=25.7),
                                                                        dict(name="윈스테크넷", ret=28.2)]),
                            new_low_52w=dict(n=18)),
          ctx=dict(breadth=dict(today=56, down=40, flat=4, up_n=727, universe=1295, avg=50, n=30, rank=12),
                   hilo=dict(week="2026-12-11", nh=34, nl=23, prev_nh=28, prev_nl=13, nl_over_nh_weeks=0),
                   flow=dict(today={"KOSPI": dict(외국인=-4825, 기관=8375, 개인=-3765),
                                    "KOSDAQ": dict(외국인=326, 기관=891, 개인=-1320)},
                             foreign_cum={"KOSPI": dict(date="2026-12-16", d5=-79051, d20=-75886)},
                             credit=dict(date="2026-12-14", tn=24.8, chg20=-4.0, from_peak=-26.7, peak_date="2026-10-12")),
                   events=[], ledger={}, public_perf=PP))

US = dict(kind="daily", generated="2026-12-17 06:11",
          indices=[dict(sym="^KS11", name="코스피", date="2026-12-16", close=5039.69, d1=0.6,
                        gate5w=dict(on=False, live_gap=0.3)),
                   dict(sym="^GSPC", name="S&P500", date="2026-12-16", close=6974.08, d1=1.2),
                   dict(sym="^IXIC", name="나스닥", date="2026-12-16", close=23448.5, d1=1.5),
                   dict(sym="^SOX", name="필라델피아 반도체", date="2026-12-16", close=9369.93, d1=6.0),
                   dict(sym="^VIX", name="VIX", date="2026-12-16", close=23.46, d1=-7.6)],
          stocks={}, verdict=dict(core_gap_200d=-6.4),
          us=dict(assets=[dict(name="달러인덱스", d1=0.8), dict(name="금", d1=-1.7), dict(name="WTI 유가", d1=3.7)],
                  megacaps=[dict(name="엔비디아", sym="NVDA", d1=3.4), dict(name="애플", sym="AAPL", d1=-0.3)]),
          internals_us=dict(universe=2539, sectors=[dict(name="컴퓨터 하드웨어", ret=8.5, lead="ANET"),
                                                    dict(name="반도체 장비·소재", ret=6.7, lead="AMAT"),
                                                    dict(name="사무기기", ret=-3.2, lead="CXT")],
                            top=[dict(name="ALKS", sym="ALKS", ret=27.2), dict(name="ARAY", sym="ARAY", ret=26.1)],
                            bottom=[dict(name="ANNX", sym="ANNX", ret=-44.4)],
                            featured=[dict(name="MU", sym="MU", ret=7.9)],
                            new_high_52w=dict(n=16, universe=2539, top=[dict(name="LSCC", ret=8.5)]),
                            new_low_52w=dict(n=277)),
          ctx=dict(breadth=dict(today=57, down=42, flat=1, up_n=1448, universe=2539, avg=45, n=30, rank=8),
                   hilo=dict(week="2026-12-11", nh=112, nl=235, prev_nh=192, prev_nl=82, nl_over_nh_weeks=1),
                   events=[], public_perf=PP))

for f, name in ((KR, "한국"), (US, "미국")):
    posts = P.platform_posts(f)
    for plat, (long, lo, hi) in P.PLATFORMS.items():
        t = posts[plat]
        assert lo <= len(t) <= hi, (name, plat, len(t), t)
        assert f"?src={plat}" in t, (name, plat)
        # 쇼츠 5페이지 제목·순서 그대로
        pos = [t.index(s) for s in P.SECTIONS]
        assert pos == sorted(pos), (name, plat, pos)
        assert "해설" not in t and "## 숫자" not in t and "v1.9" not in t and "0091L0" not in t, (name, plat, t)
    site = posts["site"]
    assert site.count("※") == 1
    print(f"✅ {name} 5절·플랫폼 길이", {p: len(t) for p, t in posts.items()})

kr = P.post(KR, "site")
# 분모 하나(시총 1,000억+ 1,295종) · 확정 주 · 기준일 명시
assert "시총 1,000억+ 1,295종 중 727종" in kr and "확정 주 12-11" in kr, kr
assert "주간 52주 신고가 34 · 신저가 23" in kr
assert "우리 필터 종목 평균 +7.4% (2026-12-08 기준 · 10종" in kr
assert "전략 포트폴리오 2026-11-03 → 2026-12-08 · 보유 10종 · 고점 대비 최대 -14.6%" in kr
# 중복 제거 — 수급·필터 평균은 한 번만
assert kr.count("-4,825억") == 1 and kr.count("+7.4%") == 1, kr
# 쉬운 말 병기
assert "5주선(최근 5주 평균 가격)" in kr
print("✅ 한국 분모·확정 주·기준일·중복 제거")

us = P.post(US, "site")
assert "코스피" not in us and "코스닥" not in us and "5주선" not in us and "실전 규칙" not in us, us
assert "시총 $3억+ 2,539종 중 1,448종" in us and "200일선은 최근 200거래일 평균 가격" in us
print("✅ 미국 글 한국 지수·규칙 제거")

# 원인 한 줄 가드 — 정본에 없는 숫자·금액은 생략, 있는 숫자는 유지
bad = dict(KR, explain="애플과 마이크론의 85억 달러 계약에 반도체가 올랐다 [1].")
assert P.cause_line(bad) == "", P.cause_line(bad)
bad2 = dict(KR, explain="코스피가 9.9% 급등했다 [1].")
assert P.cause_line(bad2) == ""
good = dict(KR, explain="반도체 대형주가 지수를 끌어올렸다 [1].")
assert "끌어올렸다" in P.cause_line(good)
print("✅ 원인 한 줄 가드")

# hilo_weekly — 진행 중인 주(12-18 라벨)를 확정으로 쓰지 않는다
perf = dict(date="2026-12-16", stocks=[
    dict(market="KR", nh=[["2026-12-04"], ["2026-12-11"]], nl=[["2026-12-11"]]),
    dict(market="KR", nh=[["2026-12-11"], ["2026-12-18"]], nl=[["2026-12-18"], ["2026-12-04"]]),
    dict(market="KR", nh=[["2026-11-27"]], nl=[["2026-11-27"]])])
old_j, M._j = M._j, (lambda p: perf)
try:
    h = M.hilo_weekly("KR")
finally:
    M._j = old_j
assert h["week"] == "2026-12-11" and h["nh"] == 2 and h["nl"] == 1, h
assert h["in_progress"] == dict(week="2026-12-18", nh=1, nl=1), h
print("✅ 주간 신고가 확정 주 통일")
print("ALL PASS")
