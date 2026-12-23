# -*- coding: utf-8 -*-
"""보고서 생성 — 문장 속 숫자까지 전부 results/macro_turning/*.json 에서 읽는다. python report.py <출력.html>"""
import json, os, sys, html
import pandas as pd
import data as D, controls as K
J = {k: json.load(open(os.path.join(D.OUT, k + ".json"), encoding="utf-8")) for k in ("turns", "rates", "rules", "stock_vp", "leadership", "overlay", "switch", "explore")}
f1 = lambda x: f"{x:.1f}".replace("-", "−"); f0 = lambda x: f"{x:.0f}".replace("-", "−"); sg = lambda x, n=1: f"{(round(x, n) or 0.0):+.{n}f}".replace("-", "−").replace("+0.0", "0.0") if n == 1 else f"{x:+.{n}f}".replace("-", "−"); pv = lambda p: "0.001 이하" if p <= .001 else f"{p:.3f}" if p < .1 else f"{p:.2f}"
RU = {(x["asset"], x["rule"]): x for x in J["rules"] if "off0" in x}; S = lambda r: RU[("SPXL", r)]["off0"]
KO = dict(ma200="200일선", gtt="실업률 추세 + 200일선", faber="10개월선 (Faber)", cross="골든/데드크로스 50·200일", claims="실업수당 청구 급증", vprofile="매물대 상단 돌파/하단 이탈", donch="52주 신고가/신저가", tsmom="12개월 모멘텀", voltarget="변동성 타기팅 15%", cfnai="시카고 연은 활동지수", vix_term="VIX 기간구조 역전", y10_surge="10년물 6개월 +1%p 급등", season="금융·실적 4계절 (우라가미)", sahm="삼의 법칙", nfci="금융여건지수 NFCI", resteep="장단기 역전 해소", curve="장단기 금리 역전", fed_tight="연준 6개월 +0.5%p 인상", credit="신용 스프레드 확대", cape="CAPE 상위 10%", netliq="순유동성 감소", cross_kr="5·20일 크로스", m2real="실질 M2 감소", distday="오닐 분산일", ndx_lead="나스닥 이탈 신호", erp="주식 위험프리미엄 하위 10%")
OK8 = [x["rule"] for x in sorted((x for x in J["rules"] if x["asset"] == "SPXL" and "off0" in x), key=lambda x: x["off0"]["p"]) if x["off0"]["pass"]]
N = sum((1 + len(x["off0"]["nb"])) * 2 for x in J["rules"] if "off0" in x); OV = J["overlay"]; npass = sum(d["pass"] for m in ("KR", "KR2017", "US") for k, d in OV[m]["rules"].items() if "regime" not in k); ncomb = sum("regime" not in k for m in ("KR", "KR2017", "US") for k in OV[m]["rules"])
PP = J["explore"]["post_pub"]; beat10 = sum(v["res"]["2010~"]["st"]["CAGR"] > v["res"]["2010~"]["const"]["CAGR"] and v["res"]["2010~"]["st"]["MDD"] > v["res"]["2010~"]["const"]["MDD"] for v in PP.values())
R1, L, SW, VP, EX = J["rates"], J["leadership"], J["switch"], J["stock_vp"], J["explore"]; B = R1["base"]; M = R1["machine"]; LS = J["turns"]["lead_summary"]; DV = J["turns"]["divergence"]["NDX_5"]; BEAR = J["turns"]["zigzag"]["SPX_20"]


def series():
    c, r = D.spx_long(); z = pd.read_parquet(os.path.join(D.CACHE, "sig_ma200.parquet")).z.reindex(r.index).ffill().fillna(0); x = pd.Series(K.apply(r.values, D.cash_daily(r.index).values, 1 - z.values, .001), r.index); o = []
    dd = [(e / e.cummax() - 1) * 100 for e in ((1 + r).cumprod(), (1 + x).cumprod())]; q = pd.DataFrame({"h": dd[0], "m": dd[1]}).resample("ME").min(); return [[d.year + (d.month - .5) / 12, round(a, 1), round(b, 1)] for d, a, b in q.itertuples()]


def tab(head, rows, cls=""):
    return f'<div class="scroll"><table class="{cls}"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>"


pair = lambda d: f'{f1(d["CAGR"])} / {f0(d["MDD"])}'
yes, no = '<b class="y">합격</b>', '<span class="n">탈락</span>'


def body():
    s, h = S("ma200"), S("ma200")["bh"]; g, cl = S("gtt"), M["첫 인상"]; k = OV["KR"]; u = OV["US"]; ax = L["KR"]["axis_금리"]; pk = SW["picks"]; n = R1["now"]; cr, cn = R1["cut_recession"], R1["cut_no_recession"]; kb, ks = EX["kr_breadth"]["40"], VP["KR"]["events"]; gap = SW["rate_gap"]; q = R1["quad"]; fed = list(n["fed"].items())
    P = []; w = P.append
    w(f'''<header class="band hero"><h1>추세·매크로 신호는 지수의 낙폭은 줄였지만, 우리 전략은 개선하지 못했다</h1>
<p class="lead">S&P500에서는 규칙 {len([1 for x in RU if x[0]=="SPXL"])}개 중 {len(OK8)}개가 사전에 정한 기준을 모두 넘었다. 낙폭을 가장 많이 줄인 200일선 규칙은 최대 낙폭을 {f0(h["MDD"])}%에서 {f0(s["st"]["MDD"])}%로 줄이고, 수익은 연 {f1(h["CAGR"])}%에서 {f1(s["st"]["CAGR"])}%로 낮췄다. 합격한 규칙은 거의 다 가격 추세를 보는 것이고, 경제지표만으로 합격한 것은 실업수당 청구 하나다. 그중 다섯 개를 실전 규칙 v1.9에 얹은 {ncomb}가지 조합은 합격이 {npass}개다.</p>
<figure><div class="key"><span><i style="background:var(--c0)"></i>S&P500 그대로 보유</span><span><i style="background:var(--c1)"></i>200일선 아래에서 현금</span></div><svg id="dd" role="img" aria-label="1954년 이후 S&P500 보유와 200일선 규칙의 고점 대비 하락폭"></svg><figcaption>고점 대비 하락폭(%), 월중 최저. 1954-01~2026-12-22, 배당 포함, 매매 비용 0.1%. 숫자는 아래 연표에도 있다.</figcaption></figure></header>''')
    w('<nav class="scroll">' + "".join(f'<a href="#{a}">{b}</a>' for a, b in (("do", "그래서 할 일"), ("now", "지금 위치"), ("lead", "나스닥 선행"), ("rate", "금리"), ("cross", "크로스·매물대"), ("regime", "국면별 주도주"), ("apply", "전략 적용"), ("cat", "기법 목록"), ("time", "하락장 연표"), ("limit", "한계와 반론"), ("next", "다음 단계"))) + "</nav>")
    w(f'''<section class="band" id="do"><h2>그래서 무엇을 하나</h2><div class="three">
<div><h3>v1.9에 매크로 비중 필터를 넣지 않는다</h3><p>실전 규칙은 그대로 둔다. 필터를 얹으면 수익만 줄거나, 비중을 늘 조금 낮춰 두는 것보다 나을 게 없었다.</p></div>
<div><h3>지수 투자에는 추세 규칙을 '보험'으로만 쓴다</h3><p>70년 전체로는 효과가 있지만, 2010년 이후만 보면 합격한 {len(PP)}개 중 {"같은 비중을 고정해 둔 것보다 나은 규칙이 하나도 없다" if beat10 == 0 else f"{beat10}개만 같은 비중을 고정해 둔 것보다 나았다"}. 큰 하락장이 없으면 보험료만 나간다.</p></div>
<div><h3>한국의 '금리 방향' 단서는 관찰만 한다</h3><p>금리가 내릴 때와 오를 때 강한 종목이 실제로 달랐다. 다만 26주로 잴 때만 통하고 13·39·52주로 바꾸면 사라져, 돈을 걸 근거로는 부족하다.</p></div></div></section>''')
    sig = lambda a: [KO[r] for r in OK8 if (a, r) in RU and RU[(a, r)]["off0"]["now"] >= .5]
    rg = L["KR"]["now"]; wk = k["regime"][rg]
    w(f'''<section class="band tint" id="now"><h2>지금 시장은 어디에 있나</h2><p>2026-12-22 종가 기준이며, 금리는 {n["asof"][5:]} 값이다.</p>''' + tab(["항목", "현재", "과거에 비춰 보면"], [
        ["기준금리", f'{fed[0][1]:.2f}% → {fed[-1][1]:.2f}% ({fed[-1][0]})', f'9월에 인상 재개. 과거 첫 인상 {cl["n"]}회 뒤 6개월 S&P500 평균은 {sg(cl["r6"])}%로, 평소 {sg(B["r6"]["mean"])}%보다 낮았다'],
        ["미국 10년물", f'{n["y10"]:.2f}%, 6개월 {sg(n["y10_6m"],2)}%p', "급등 기준(+1%p)에는 못 미친다"],
        ["장단기 금리차", f'10년−3개월 {sg(n["curve"],2)}%p', "역전이 풀린 상태"],
        ["신용 스프레드(Baa)", f'{n["baa"]:.2f}%p, 6개월 {sg(n["baa26"],2)}%p', "'악화'로 분류되지만 거의 제자리다"],
        ["S&P500 추세", f'합격한 {len(OK8)}개 중 {len(sig("SPXL"))}개가 축소', "축소: " + ", ".join(sig("SPXL"))],
        ["한국 시장 폭", f'40주선 위 종목 {f0(EX["kr_breadth_now"]["v"])}%', "시총 1,000억 원 이상 종목 기준. 40% 미만이면 약한 시장으로 본다"],
        ["한국 국면", rg.replace("·", ", "), f'이 국면 {wk["weeks"]}주 동안 v1.9는 연 {sg(wk["ann"])}%였다. 표본이 적어 통계로는 확실하지 않다(t {sg(wk["t"])})']], "stack") + '</section>')
    names = dict(NDX="나스닥", SOX="반도체(SOX)", RUT="러셀2000", KOSPI="코스피", KOSDAQ="코스닥", BTC="비트코인")
    rows = "".join(f'<div class="r"><span>{names[a]}</span><div class="seg" title="먼저 {v["first"]} · 같은 날 {v["same"]} · 나중 {v["later"]}">' + "".join(f'<i class="{c}" style="flex:{v[x]}">{v[x]}</i>' for x, c in (("first", "a"), ("same", "b"), ("later", "c")) if v[x]) + f'</div><em>p {pv(v["p"])}</em></div>' for a in ("NDX", "SOX", "RUT", "KOSPI", "KOSDAQ", "BTC") for v in [LS[a]["fair"]])
    nd = LS["NDX"]["fair"]
    w(f'''<section class="band" id="lead"><h2>나스닥이 먼저 꺾인다는 기억은 2000년에는 맞았지만, 늘 그렇지는 않다</h2><div class="two"><div><p>S&P500이 10% 이상 빠진 {nd["n"]}번을 대조하면 나스닥이 먼저 고점을 친 것은 {nd["first"]}번, 같은 날이 {nd["same"]}번, 더 늦은 것이 {nd["later"]}번이다. 2000년에는 나스닥이 3월 10일, S&P500이 3월 24일로 기억과 같다.</p>
<p>먼저 움직인 쪽은 <b>반도체와 비트코인</b>이다. 다만 반도체는 앞선 날이 중앙값 {f0(LS["SOX"]["fair"]["median"])}일뿐이고, 비트코인은 {f0(LS["BTC"]["fair"]["median"])}일이지만 사례가 {LS["BTC"]["fair"]["n"]}번뿐이다.</p>
<p>매매 신호로도 쓸 수 없었다. S&P500은 신고가인데 나스닥이 고점보다 5% 이상 아래였던 {DV["div"]["n"]}번 중, 6개월 안에 10% 넘게 빠진 비율은 {f0(DV["div"]["corr10"])}%다. 나스닥도 고점 부근이던 때의 {f0(DV["near"]["corr10"])}%보다 오히려 낮다.</p>
<p>한국은 전날 미국을 따라간다. 하루 상관은 코스피 {J["turns"]["corr"]["D"]["KOSPI"]["1"]:.2f}(전날) 대 {J["turns"]["corr"]["D"]["KOSPI"]["0"]:.2f}(당일)이다. 주·월 단위에서는 앞서거나 뒤서는 관계가 없었다.</p></div>
<figure><div class="key"><span><i class="a"></i>S&P500보다 먼저</span><span><i class="b"></i>같은 날</span><span><i class="c"></i>나중</span></div>{rows}<figcaption>S&P500 조정 때 각 지수가 고점을 찍은 순서(횟수). p는 '먼저'가 절반을 넘는 것이 우연일 확률. 사전등록한 방식은 이전 하락장의 고점을 잘못 잡아 '먼저'로 치우쳐서, 그 치우침을 없앤 값을 실었다(원래 방식으로는 나스닥 {LS["NDX"]["peak"]["first"]}:{LS["NDX"]["peak"]["later"]}).</figcaption></figure></div></section>''')
    ev = [("아무 달이나", dict(r6=B["r6"]["mean"], r12=B["r12"]["mean"], dd12=B["dd12"]["mean"], n=B["r12"]["n"]))] + [(a, M[a]) for a in ("첫 인상", "마지막 인상", "첫 인하")] + [("첫 인하 + 1년 안 침체", cr), ("첫 인하, 침체 없음", cn), ("장단기(10년−3개월) 역전", R1["10Y3M_역전"]), ("역전 해소", R1["10Y3M_해소"]), ("10년물 6개월 +1%p", R1["10년물 6개월 +1%p"])]
    lead = [x["months"] for x in R1["10Y3M_역전→고점"] if x["months"] is not None]; bad = q["금리↑·신용악화"]
    w(f'''<section class="band tint" id="rate"><h2>금리는 방향보다 '왜 움직였나'가 중요했다</h2><div class="two"><div>
<p><b>첫 인하는 그 자체로 호재도 악재도 아니다.</b> 1년 안에 침체가 온 {cr["n"]}번은 이후 최대 하락이 평균 {f1(cr["dd12"])}%, 침체가 없던 {cn["n"]}번은 {f1(cn["dd12"])}%였다. 침체 여부는 나중에야 알 수 있어, 이 구분을 매매 규칙으로 쓸 수는 없다.</p>
<p><b>첫 인상 뒤 6개월은 약했다.</b> 평균 {sg(cl["r6"])}%로, 무작위로 고른 같은 수의 달 중 하위 {f1(cl["r6_pct"])}%에 든다. 여러 사건을 함께 살핀 결과라 이 값 하나만으로 확정할 수는 없다.</p>
<p><b>장단기 역전은 시계로 쓸 수 없다.</b> 역전부터 다음 약세장 고점까지 {f0(min(lead))}개월에서 {f0(max(lead))}개월까지 걸렸다.</p>
<p><b>가장 나쁜 조합은 금리 상승 + 신용 악화다.</b> 이때 S&P500은 연 {sg(bad["ann"])}%, 나머지 세 조합은 연 11~15%였다. 다만 t값이 {sg(bad["t"])}이라 우연을 배제하지 못한다.</p></div>''' + tab(["사건", "횟수", "6개월 수익(%)", "12개월 수익(%)", "12개월 내 최대 하락(%)"], [[a, x["n"], sg(x["r6"]), sg(x["r12"]), f1(x["dd12"])] for a, x in ev], "num") + '</div></section>')
    c5, vp, dn = S("cross"), EX["vp_control"]["SPXL"], S("donch"); bo, br = ks["매물대 돌파"]["26"], ks["매물대 이탈"]["26"]; rgk = VP["KR"]["reg"]
    w(f'''<section class="band" id="cross"><h2>골든크로스와 매물대는 '추세 추종'의 다른 이름이었다</h2><div class="two"><div><h3>골든/데드크로스</h3><p>S&P500에서 50·200일 크로스는 연 {f1(c5["st"]["CAGR"])}%, 최대 낙폭 {f0(c5["st"]["MDD"])}%로 합격했다. {2026-1954+1}년 동안 {c5["switches"]}번만 바꿔 비용에도 강하다. 200일선 규칙은 {s["switches"]}번 바꾸므로 비용이 0.3%면 연 {f1(s["cost"]["0.003"]["CAGR"])}%까지 떨어진다.</p><p>5·20일 크로스는 S&P500에서 연 {f1(S("cross_kr")["st"]["CAGR"])}%로 크게 졌다. 나스닥과 코스닥에서는 합격했고, 코스닥에서 차이가 가장 컸다({pair(RU[("KOSDAQ","cross_kr")]["off0"]["st"])}, 보유 {pair(RU[("KOSDAQ","cross_kr")]["off0"]["bh"])}).</p></div>
<div><h3>매물대 돌파와 이탈</h3><p>지수에서는 합격했지만 거래량 덕은 아니었다. 거래량을 모두 1로 바꾼 가짜 매물대도 {pair(vp["equal"])}로 진짜({pair(vp["volume"])})와 같았다.</p><p>한국 종목 {VP["KR"]["n_syms"]:,}개로 보면 <b>돌파보다 이탈이 정보가 많았다.</b> 이탈 뒤 26주 초과수익은 {sg(br["datemean"])}%(t {sg(br["t"])}), 돌파 뒤는 {sg(bo["datemean"])}%(t {sg(bo["t"])})다. 그런데 '52주 고점까지의 거리'를 함께 넣으면 매물 부담의 불리함이 사라진다. 이미 쓰는 고점 대비 지표가 같은 일을 한다.</p><p>미국 종목은 돌파와 이탈 모두 뚜렷한 차이가 없었다.</p></div></div>
<p class="note">표기는 연 수익률(%) / 최대 낙폭(%)이다.</p></section>''')
    fx = ax["diff"]; order = sorted(fx, key=lambda c: fx[c]["off"] - fx[c]["on"], reverse=True); mx = max(abs(v[a]) for v in fx.values() for a in ("on", "off")); bar = lambda v, c: f'<div class="ax"><i class="{c}" style="width:{abs(v)/mx*50:.1f}%;{"left" if v>=0 else "right"}:50%"></i><b style="{"left" if v>=0 else "right"}:calc(50% + {abs(v)/mx*50:.1f}% + 5px)">{sg(v)}</b></div>'
    t8 = L["KR"]["test8"]; 
    w(f'''<section class="band tint" id="regime"><h2>국면마다 주도주는 달랐다. 한국에서만, 그리고 미리 고르기는 어려웠다</h2><div class="two"><div>
<p>금리·신용·추세로 시장을 8개 국면으로 나눠 팩터 10개의 초과수익을 쟀다. 한국(2001~)은 {round(t8["F_share"]*10)}개에서 국면 차이가 우연으로 보기 어려웠다. 미국 종목(2015~)은 {round(L["US"]["test8"]["F_share"]*10)}개, 미국 업종·스타일(1999~)은 11개 중 {round(L["ETF"]["test8"]["F_share"]*11)}개뿐이었다.</p>
<p>한국의 차이는 <b>미국 10년물 금리의 방향</b>에서 가장 뚜렷했다. 내릴 때는 이익이 좋아지는 기업이, 오를 때는 변동성이 낮고 싼 주식이 앞섰다.</p>
<p>하지만 채택 기준에는 못 미쳤다. 국면을 보고 고른 상위 3개 팩터는 국면을 무시했을 때보다 연 {sg(t8["gain"])}%p 나았고, 기준은 +2%p였다. 금리 하나로 좁히면 {sg(pk["26주·상위3"]["gain"])}%p지만, 금리를 재는 기간만 바꿔도 13주 {sg(pk["13주·상위3"]["gain"])}, 39주 {sg(pk["39주·상위3"]["gain"])}, 52주 {sg(pk["52주·상위3"]["gain"])}%p로 사라진다.</p></div>
<figure><div class="key"><span><i style="background:var(--c1)"></i>금리 하락기</span><span><i style="background:var(--c2)"></i>금리 상승기</span></div>{"".join(f'<div class="f"><span>{c}</span><div>{bar(fx[c]["off"],"dn")}{bar(fx[c]["on"],"up")}</div></div>' for c in order)}<figcaption>한국 팩터별 상위 20% 종목의 연 초과수익(%p, 유니버스 평균 대비, 비용 전). 금리는 26주 전과 비교한 미국 10년물. 매출성장·이익개선은 2005년, 저PER은 2013년, ROE는 2016년부터.</figcaption></figure></div></section>''')
    lv = lambda m, r, l="50": OV[m]["rules"][f"{r}|{l}"]; SG = ["ma200", "gtt", "faber", "cross", "claims"]; c26 = SW["cut"]["26주|50"]; sw26 = SW["swap"]["합성|26주"]
    w(f'''<section class="band" id="apply"><h2>실전 규칙 v1.9에 얹으면 하나도 합격하지 못했다</h2>
<p>신호가 나쁠 때 비중을 절반으로 줄인 결과다. 괄호 안은 같은 평균 비중을 늘 고정했을 때의 성적으로, 이보다 나아야 타이밍 능력이 있다고 본다. 70%·0%로 줄이거나 2017년부터 재도 결론은 같다.</p>''' + tab(["신호", f'한국 v1.9 (2010-05~)<br>원본 {pair(k["base"])}', f'미국에 같은 규칙 (2015-03~)<br>원본 {pair(u["base"])}', "판정"], [[KO[r]] + [f'{pair(lv(m,r)["st"])} <small>({pair(lv(m,r)["const"])})</small>' for m in ("KR", "US")] + [yes if lv("KR", r)["pass"] or lv("US", r)["pass"] else no] for r in SG], "stack") + f'''
<p>저장소에 있던 미국 전략 144개에도 얹어 봤다. 고정 비중보다 나아진 전략은 다섯 신호 모두 0개다. v1.9는 이미 고점 대비 −20% 손절과 지수 5주선 진입 차단을 갖고 있어, 느린 신호가 더할 몫이 적은 것으로 보인다.</p>
<h3>등록 밖에서 찾은 단서</h3><p>v1.9 수익은 금리 하락기에 연 {f1(gap["down"])}%, 상승기에 {f1(gap["up"])}%로 갈렸다. 이만한 차이가 우연히 나올 확률은 {f0(gap["p"]*100)}%다. 상승기에 비중을 반으로 줄이면 {pair(c26["st"])}로 원본 {pair(k["base"])}보다 낙폭이 얕지만 가짜 신호 검정에서 떨어졌고(p {pv(c26["p"])}), 상승기에 싸고 변동성 낮은 주식으로 갈아타면 {pair(sw26["st"])}다. 두 결과 모두 39주·52주로 재면 원본보다 나빠져 채택하지 않았다.</p><p class="note">연 수익률(%) / 최대 낙폭(%), 비용은 비중 변화의 0.3%.</p></section>''')
    rows = sorted((x for x in J["rules"] if x["asset"] == "SPXL" and "off0" in x), key=lambda x: (not x["off0"]["pass"], x["off0"]["p"]))
    oth = lambda r: ", ".join(names[a] for a in ("NDX", "SOX", "RUT", "KOSPI", "KOSDAQ", "BTC") if (a, r) in RU and RU[(a, r)]["off0"]["pass"]) or "없음"; ge = EX["gem"]
    w(f'''<section class="band tint" id="cat"><h2>비중 조절 기법 {len(rows)}가지를 같은 잣대로 쟀다</h2><p>S&P500, 신호가 나쁘면 전액 현금. 원 저자의 값이 있으면 그대로 썼다. 자료가 늦게 시작하는 지표는 그때부터 쟀으므로 '보유' 열과 같은 줄에서 비교해야 한다. p는 신호 날짜를 무작위로 민 가짜 1,000개가 이만큼 나올 비율이다.</p>''' + tab(["기법", "시작", "규칙", "보유", "같은 비중 고정", "p", "판정", "함께 합격한 지수"], [[KO[x["rule"]], d["start"][:4], pair(d["st"]), pair(d["bh"]), pair(d["const"]), pv(d["p"]), yes if d["pass"] else no, oth(x["rule"])] for x in rows for d in [x["off0"]]], "cat") + f'''
<h3>참고로 따로 본 것</h3><ul><li><b>듀얼 모멘텀(GEM)</b>은 2004년부터 {pair(ge["gem"])}, S&P500 ETF는 {pair(ge["spy"])}, 60/40은 {pair(ge["b6040"])}. 원 규칙은 1,225개 변형 중 중간 수준이라는 외부 검증이 있다.</li><li><b>한국 시장 폭</b>: 40주선 위 종목이 40% 미만이면 코스피를 비우는 규칙은 {pair(kb["st"])}, 보유는 {pair(kb["bh"])}(p {pv(kb["p"])}). 등록 밖 탐색이고, v1.9에 얹으면 합격하지 못했다.</li><li><b>재현하지 않은 것</b>: 리스크 패리티(레버리지와 채권 비중 가정에 좌우됨), 투자시계(물가·성장 전망치 필요), Zweig 폭 추력(NYSE 등락 종목 수 자료 없음), 외국인 수급(장기 자료 없음), ISM PMI(라이선스). 신용 스프레드와 순유동성처럼 자료가 짧은 지표는 결론도 그만큼 약하다.</li></ul></section>''')
    yn = lambda v, f: "-" if v is None else f(v)
    w(f'''<section class="band" id="time"><h2>1956년 이후 S&P500 약세장 {len(BEAR)}번의 출발점</h2><p>종가가 고점보다 20% 이상 내린 구간을 기계로 뽑았다. 고점 당시 연준이 6개월 전보다 금리를 올려 둔 경우가 {sum((b["fed6"] or 0)>.1 for b in BEAR)}번, 1년 안팎에 침체가 겹친 경우가 {sum(bool(b["recession"]) for b in BEAR)}번이다.</p>''' + tab(["고점", "저점", "하락(%)", "기준금리(%)", "6개월 변화(%p)", "물가(%)", "실업률(%)", "CAPE", "침체"], [[b["peak"], b["trough"], f0(b["dd"]), yn(b["fed"], f1), yn(b["fed6"], sg), yn(b["cpi"], f1), yn(b["unrate"], f1), yn(b["cape"], f0), "예" if b["recession"] else "아니오"] for b in BEAR], "num") + '</section>')
    of = OV["overfit"]
    w(f'''<section class="band tint" id="limit"><h2>이 결론을 의심해 볼 지점</h2><div class="two"><div><h3>연구의 한계</h3><ul><li>큰 하락장은 70년에 {len(BEAR)}번뿐이다. 1980~99년에는 합격한 규칙 대부분이 낙폭을 줄이지 못했다.</li><li>경제지표는 나중에 수정된 최종값이다. 당시 발표값을 썼다면 고용 지표의 성적은 더 나빴을 수 있다.</li><li>지수 규칙만 {N:,}가지를 계산했다. 합격 규칙끼리 1등을 고르면 다른 기간에 중간 이하로 밀릴 확률이 {f0(of["pbo"]["pbo"]*100)}%여서, '가장 좋은 하나'를 고르는 것은 의미가 없다.</li><li>미국 종목 자료는 2014년부터이고 상장폐지 종목이 빠져 있다. 미국에서 국면 효과가 없다는 결론은 약한 결론이다.</li><li>매물대는 분 단위가 아니라 일봉·주봉으로 근사했다.</li></ul></div><div><h3>전문가라면</h3><p>"추세 규칙은 1954년부터 다 알려진 구간에서 고른 것 아닌가." 맞다. 학계 검증도 갈린다. 추세 추종이 100년 넘게 위기에 버텼다는 연구와, 비용을 넣으면 초과수익이 과장됐다는 연구가 함께 있다. 팩터 수익과 거시 국면의 관계가 약하다는 한 세기 자료 연구도 이번 미국 결과와 맞는다.</p><h3>고객이라면</h3><p>"그래서 지금 팔라는 건가?" 이 연구는 그 답을 주지 못한다. 대신 비슷한 국면에서 과거에 무슨 일이 있었고, 그 신호가 얼마나 자주 틀렸는지는 보여 줄 수 있다.</p></div></div></section>''')
    w('''<section class="band" id="next"><h2>다음 단계</h2><div class="three"><div><h3>금리 방향 단서를 앞으로의 자료로 검증</h3><p>26주 정의를 고정하고 매주 기록만 남긴다. 국면이 적어도 두세 번 바뀐 뒤 판정한다. 과거 자료로는 더 맞춰 보지 않는다.</p></div><div><h3>필터 대신 종목 선정에서 국면을 쓸 여지</h3><p>비중 조절은 실패했지만 국면별로 강한 종목 유형은 달랐다. 한국 10년물, 원/달러, 수출처럼 한국 자료로 같은 결과가 나오는지가 다음 질문이다.</p></div><div><h3>제품으로는 '국면 지도'</h3><p>현재 국면, 과거 같은 국면의 성적, 신호가 틀린 비율을 함께 보여 주는 화면이다. 틀린 비율까지 공개하는 점이 차별점이 될 수 있다. 미국 지표가 중심이라 영어판으로 넓히기 쉽고, 기본 지도는 무료, 알림과 국면별 이력은 유료로 나눌 수 있다.</p></div></div>
<h3>읽은 자료</h3><p class="src">''' + " · ".join(f'<a href="{u}">{t}</a>' for t, u in (("Zakamulin, 이동평균 타이밍의 실제 성과", "https://link.springer.com/article/10.1057/jam.2014.25"), ("Zakamulin, 이동평균 전략 종합 검증", "https://papers.ssrn.com/abstract=2677212"), ("Hurst·Ooi·Pedersen, 추세 추종 100년", "https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing"), ("Huang 외, 시계열 모멘텀은 있는가", "https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:3:p:774-794"), ("Cederburg 외, 변동성 관리 포트폴리오", "https://econpapers.repec.org/RePEc:eee:jfinec:v:138:y:2020:i:1:p:95-117"), ("Ilmanen 외, 팩터 수익의 한 세기", "https://papers.ssrn.com/abstract=3400998"), ("Goyal·Welch·Zafirov, 주식 프리미엄 예측", "https://www.sfi.ch/en/publications/n-21-85-a-comprehensive-look-at-the-empirical-performance-of-equity-premium-prediction-ii"), ("Philosophical Economics, 실업률 추세", "https://www.philosophicaleconomics.com/?p=7644"), ("Newfound, 거시 타이밍과 추세", "https://blog.thinknewfound.com/2019/10/macro-timing-with-trend-following/"), ("GEM 변형 1,225개 검증", "https://files.advisorperspectives.com/articles/2019/05/06/global-equity-momentum-a-craftsmans-perspective"), ("Grinblatt·Han, 미실현 이익과 모멘텀", "https://ideas.repec.org/a/eee/jfinec/v78y2005i2p311-339.html"), ("McClellan, Zweig 폭 추력 점검", "https://stockcharts.com/articles/tac/2015/10/tom-mcclellan-zweig-breadth-thrust-signal.html"))) + '''</p><p class="note">논문은 초록과 요약으로 확인했고 전문을 모두 읽지는 않았다. 시세 Yahoo, 거시지표 FRED, CAPE·배당 Shiller, 종목 자료 Stock Studian 패널. 투자 권유가 아닌 연구 기록이다.</p></section>''')
    return "\n".join(P)


CSS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "report.css"), encoding="utf-8").read(); JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "report.js"), encoding="utf-8").read()
if __name__ == "__main__":
    b = body().replace("S&P", "S&amp;P")
    h = f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>매크로 변곡점 연구</title><meta name="claude:search" content="금리, 지수 선후관계, 골든크로스, 매물대, 전문가 비중 조절 기법과 국면별 주도주를 검증한 연구 보고서. 하락폭 차트와 합격·탈락 표, 약세장 연표가 있는 읽기용 페이지."><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/static/pretendard.min.css"><style>{CSS}</style></head><body>{b}<script>const DD={json.dumps(series())};{JS}</script></body></html>'''
    open(sys.argv[1], "w", encoding="utf-8").write(h); print(len(h), "합격", OK8, "시도", N, "전략", npass, "/", ncomb, "2010~", beat10)
