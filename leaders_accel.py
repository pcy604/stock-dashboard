# -*- coding: utf-8 -*-
"""
이익 가속 신호 — 매출과 영업이익의 **성장률이 동시에 빨라지는** 분기에 주가가 급등한 주.

왜 이 규칙인가 (2026-08-23)
  L/S 규칙(+20% 급등 · 거래량<1.5 · 재무)은 시대의 주도주를 못 잡았다.
  8년간 TSLA 0회 · NVDA 0회 · WDC 0회 · PLTR 1회 · MU 2회.
  대박 시작점을 역산해보니 원인이 나왔다 — 시작점은 '급등한 주'가 아니었다.
    TSLA 2019-08-26  주간 +6.7% · 고점대비 −38.3% · 거래량 20주평균비 0.59
    NVDA 2022-10-10  주간 −7.0% · 고점대비 −65.9%
    PLTR 2024-07-29  주간 −9.0% · 고점대비 −13.4%
  실적도 공통점이 없어 보였다 — TSLA 적자, NVDA 흑자지만 급락 중, AXTI 매출 역성장.

  공통점은 **수준이 아니라 기울기의 변화**에 있었다. 분기 궤적을 그리자 보였다:
    NVDA GPM  43.5 → 53.6 → 63.3 → 64.6 → 70.1   (매출은 그동안 −16.5/−20.8/−13.2% 역성장)
    AXTI GPM  −6.4 →  8.0 → 22.3 → 29.6 → 44.9
    TSLA OPM  −11.5 → −2.6 → 4.1 → 4.9          (ΔOPM −17.2 → +8.9, Δ² +26.1)
  매출이 아니라 마진·이익이 먼저 돌고, 매출은 나중에 따라온다.

  학술 근거: He & Narayanamoorthy (2020, Journal of Accounting and Economics)
    "Earnings Acceleration and Stock Returns" — 이익 가속(성장률의 분기 대비 변화)은
    월 1.8% 초과수익을 내며 book-to-market·PEAD·gross profitability 와 맞먹는다.
    시장이 '계절적 랜덤워크'를 가정해 가속의 함의(2~3분기 뒤 성장률)를 못 읽는 데서 온다.
  실무 근거: Minervini SEPA — 대박 종목의 90% 이상이 대상승 전·중에 이익 가속을 동반.
    단 그의 '매출 20%↑' 같은 **수준 조건은 여기서 독이다**(알파 −23.3%). NVDA 는
    대상승 시작 시점 매출 YoY 가 +3.0% 였고 이후 1년 내내 역성장했다.

정의
  매출 성장률   rv = rev_yoy                                  (전년 동기 대비, %)
  이익 성장률   oi = (영업익_t − 영업익_{t−4}) / |매출_t|        (적자에서도 정의되게 매출로 스케일)
  가속          Δrv = rv_t − rv_{t−1분기} ,  Δoi = oi_t − oi_{t−1분기}
  신호          Δrv > 0  AND  Δoi > 0  AND  주간 종가 상승 ≥ +10%
                AND 일평균 거래대금 $5M+  AND 시총 $0.3B+  AND 분기매출 $10M+
                AND |이익가속| ≤ 10 (지표가 무의미해지는 회사 제외)
  ⚠️ 문턱은 '> 0' 뿐이다. 얼마나 빨라졌는지는 안 본다.
  ⚠️ 재무는 그 주차에 공시로 알 수 있던 분기만 쓴다(look-ahead 차단).

측정 (2018-06~2026-08 · 최종 신호 7,551건 · 377주에 신호 · 이번 주 19종)
  ※ 아래 표는 매출하한·이익가속상한을 넣기 전(8,303건) 숫자다. 두 안전장치를 넣은 뒤는
    평균 32.2% · 알파평균 12.6% · 2배+ 13.5% · 4배+ 1.9% ·
    10배+ 0.24% 로 거의 변화가 없다(발산 종목만 빠졌다).
  ⚠️ 이 분포는 U자다. **중앙값으로 판정하면 안 된다** — 등가중으로 담으면 받는 건 평균이다.
                              표본     평균   알파평균  상위10%  상위1%   2배+   4배+  10배+
    기저(전체)             598,279   14.1%   −2.2%     67%    227%   5.1%  0.5%  0.03%
    가속 + 급등10%           6,461   31.8%  +12.5%    127%    462%  13.7%  2.1%  0.28%
      (대조) 급등10% 만      29,995   29.8%   +9.3%    123%    396%  13.4%  1.9%  0.16%
    가속 + 급등25%             810   59.9%  +36.8%    213%    745%  24.0%  5.1%  0.74%
      (대조) 급등25% 만       3,758   52.5%  +27.1%    188%    548%  23.7%  4.0%  0.37%
  가속 조건은 대조군을 전 항목에서 이긴다. 10배 확률은 정확히 2배씩 벌어진다.
  문턱을 조일수록 모든 지표가 좋아지지만(급등25% 알파평균 +36.8%) 주도주를 놓친다:
    급등 +10%  NVDA 13 · TSLA 21 · PLTR 10 · MU 22 · BE 15 · WDC 11 회
    급등 +20%  NVDA  1 · TSLA  8 · PLTR  4 · MU  3 · BE  7 · WDC  2 회
  **+10% 를 택한 이유는 포착이다** — 포트폴리오 운용은 사람이 하고, 이 화면의 일은
  주도주가 신호에 걸리게 하는 것이다(2026-08-23 사용자 결정).

불타기(신호 반복)에 대해 — 실측이 가설을 반만 지지한다 (2026-08-24)
  회차     표본    평균   알파   중앙값   2배+   10배+  (10배 실건수)
   1회    1,279   35.9%  +12.6%  +17.0%  13.4%  0.08%   1건
   2회    1,009   36.7%  +14.0%  +13.0%  14.3%  0.10%   1건
   3회      783   36.7%  +15.8%  +15.0%  14.7%  0.13%   1건
   4-5회  1,101   29.2%  +11.9%   +3.6%  12.2%  0.27%   3건
   6-9회  1,103   29.6%  +14.2%   −0.0%  14.1%  0.63%   7건
  10-19회   598   22.3%   +5.0%   −2.5%  12.5%  0.17%   1건
   20회+     35   13.8%   −4.7%   −1.8%  11.4%  0.00%   0건
  · **회차가 늘수록 평균이 좋아지지 않는다.** 오히려 10회부터 알파가 꺾이고
    20회+ 는 음수다. "계속 뜨니까 계속 담는다"를 성과가 그대로 지지하진 않는다.
  · 지지하는 건 하나뿐 — **10배 확률이 6-9회차에서 1회차의 8배**(0.08→0.63%)다.
    중앙값은 그 구간에서 0 으로 내려간다. 대부분 실패하고 가끔 초대박인 구조,
    즉 수익금 플레이에는 맞는 모양이다.
  · ⚠️ 그런데 그 0.63% 는 **7건**이다. 7건으로 판정하고 있다는 걸 잊으면 안 된다.
  · 종목 단위로 보면 신호가 많이 뜬 종목이 압도적이다
    (총 1회 종목 알파 −12.5% · 8-15회 +23.3% · 16회+ +34.3%, 2배+ 종목 2.6%→25.0%).
    **단 이건 사후 정보다** — 지금 이 종목이 앞으로 몇 번 신호를 낼지 모른다.
  · 실무 결론: 반복 신호를 계속 띄우되 **10회를 넘어가면 경고**한다. 상한을 코드로
    강제하진 않는다(비중은 사람이 준다). 화면에 회차를 찍는 이유가 이것이다.

워크포워드 검증 (2026-09-07 · leaders_accel_wf.py)
  앞 2년으로 급등 문턱을 고르고 뒤 1년에 그대로 적용했다. 뒤 1년은 규칙을 만들 때
  보지 않은 구간이다. '대조'는 문턱을 고르지 않고 항상 +10%(채택값)를 쓴 경우다.
    검증 구간          고른 문턱   그 문턱 알파   대조(+10%) 알파   대조 평균
    2020-06~2021-06     +25%        +69.0%          +13.9%        +36.9%
    2021-06~2022-06     +25%         +1.6%           −4.3%        −13.8%
    2022-06~2023-06     +25%        −10.9%           −8.6%         +8.3%
    2023-06~2024-06      +5%         −9.2%           −6.5%        +17.2%
    2024-06~2025-06     +25%        +22.0%          +16.8%        +36.0%
  · **채택 규칙(+10%)은 5분할 중 2개에서만 시장을 이겼다.**
    2021-06~2024-06 은 3년 연속 마이너스다. 인샘플 알파 +12.8% 는 사실상
    2020-21 과 2024-25 두 구간이 만든다. **회복장 전용 규칙으로 읽어야 한다.**
  · **모든 분할에서 중앙값이 시장에 진다**(−2.6 ~ −32.0%p). 평균이 양수인 건
    소수 대박이 끌어올리기 때문이다. 이 규칙을 쓴다는 건 대부분의 신호가 시장에
    지는 것을 받아들이고 꼬리를 기다린다는 뜻이다.
  · 문턱을 앞 구간 성적으로 고르면 5번 중 4번 +25% 를 고르고, 대조군을 3/5 로
    이긴다. 그런데 +25% 로 올리면 신호가 1,393건 → 139건으로 줄고 주도주를 놓친다
    (NVDA 13→1회 · TSLA 21→8회). 포착을 택한 것이 +10% 다.
  · 이전 L/S 규칙은 같은 잣대에서 1/5 였다. 이 규칙이 낫지만 2/5 를 '검증됐다'고
    부를 수는 없다. **화면에 성적을 그대로 띄우고 규칙은 유지한다**(2026-09-07 결정).
  ⚠️ 이 검증도 완전한 아웃오브샘플이 아니다. 가속의 정의(영업익을 매출로 스케일)와
     안전장치(매출 $10M · |가속| ≤ 10)는 전 구간을 보고 정했다. 그 선택은 워크포워드
     밖에 있다. 상장폐지 종목이 없는 것도 TRAIN·TEST 양쪽에 같은 낙관 편향을 준다.

⚠️ 알아야 할 한계
  · 이 규칙을 6칸·등가중 포트폴리오로 돌리면 CAGR 12.7% 로 SPY(15.1%)에 진다.
    평균 74종을 들게 되어 한 종목 비중이 1.4% 라, 802% 대박이 나도 전체엔 11% 기여다.
    **신호 목록이지 포트폴리오 규칙이 아니다.**
  · 상위 5% 거래가 전체 수익의 94% 를 만든다. 꼬리에 전적으로 의존한다.
  · 연도별 편차가 극심하다(2020 알파 +13.5% · 2023 −25.3% · 2024 −22.2%).
  · 유니버스에 상장폐지 종목이 없다 — 모든 숫자가 낙관 쪽으로 편향돼 있다.
  · 영업이익을 매출로 스케일한 것은 학술 논문(총자산 기준)과 다른 임의 선택이다.

CLI
  python leaders_accel.py            # 신호 발행
"""
import json
import os
import sqlite3
import sys

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "data", "market.db")
OUT = os.path.join(BASE, "results", "leaders_accel.json")
# ⚠️ 2026-09-14 — 백테스트용 장기판(v13y, 2014~)을 나란히 쌓았다.
#    운영 화면은 v1 그대로, 연구는 FACTOR_VER=v13y 로 돌린다.
VER = os.environ.get("FACTOR_VER", "v1")
SURGE = 10.0          # 주간 상승률 문턱 (%)
MIN_ADV = 5e6         # 일평균 거래대금 $5M
MIN_MC = 3e8          # 시총 $0.3B
MIN_QREV = 1e7        # 분기 매출 $10M — 이 아래는 이익가속이 발산한다(2026-08-23)
MAX_OIA = 10.0        # 이익가속 절대값 상한. 매출이 사업 규모를 대표 못 하는 회사
                      # (MSTR: 분기매출 $100M 인데 OPM −11,641% — 비트코인 손상차손)
                      # 에서 지표가 무의미해진다. 분포상 95%가 5.83 이라 상위 3% 만 잘린다.
                      # 측정: 상한을 걸어도 평균 32.6% · 알파 13.1% 로 변화 없다.


#   2026-11-22 — factor_weekly 의 ver 을 **여러 개 이어 붙일 수 있게** 했다.
#   왜: v1 은 증분 적재라 과거 행을 한 번 쓰고 고치지 않는다. 그 뒤 분할이 일어난 종목은
#   과거 가격이 분할 전 기준으로 남는다(prices 일봉은 수정주가로 과거까지 보정되는데
#   factor_weekly 의 과거 행은 그대로). 실측(겹침 2018-01~2026-08, 959,977행):
#     · v1 이 일봉 원본과 0.5% 넘게 어긋난 행 105,618 (11.0%) · 252종 — AAPL·BAC·AMGN·ADM·AEP 포함
#     · v13y 가 어긋난 종목 0 — 2026-08 에 2014-02-24 부터 통째로 다시 쌓아 전 구간이 일관된다
#     · 접합부(2017-12 v13y → 2018-01 v1) 주간 변동률 중앙 1.018 · 99%분위 1.228 · ×5 초과 0종
#   → 통째로 쌓은 ver 을 **앞에** 두고, 그게 끝난 뒤 구간만 증분 ver 으로 메운다.
#   ⚠️ 이건 증상 완화다. 뿌리는 '증분 적재가 분할을 과거로 전파하지 않는다'이고,
#      통째로 쌓은 판(v13y)이 낡으면 썩은 구간이 다시 늘어난다 → split_rot() 로 감시한다.
def load(vers=None):
    """vers: ('v13y','v1') 처럼 **우선순위 순**. 같은 (sym, as_of)는 앞 ver 이 이긴다.
    기본은 환경변수로 정해진 VER 하나 — 기존 호출부(대시보드·발행)는 동작이 바뀌지 않는다."""
    vers = tuple(vers or (VER,))
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    sql = """SELECT as_of,sym,name,close,marcap,adv_20d,ret_1w,dist_52w,
                    ret_ytd,hi_52w,low_52w_dist,days_since_hi52,
                    mdd_52w,rs_4w,rs_13w,vol_x_20w,per,psr,net_income,
                    period_end,
                    revenue,op_income,gross_profit,rev_yoy,gpm,opm,opm_qoq
             FROM factor_weekly WHERE factor_ver=?"""
    parts = [pd.read_sql(sql, c, params=(v,)) for v in vers]
    c.close()
    parts = [p for p in parts if len(p)]
    if not parts:
        raise SystemExit(f"factor_weekly 에 {vers} 가 없다")
    if len(parts) > 1:
        n0 = [len(p) for p in parts]
        d = pd.concat(parts, ignore_index=True).drop_duplicates(["sym", "as_of"], keep="first")
        print(f"[접합] {' + '.join(f'{v}({n:,}행)' for v, n in zip(vers, n0))} → {len(d):,}행 "
              f"(앞 ver 우선, 겹침 {sum(n0) - len(d):,}행은 앞 ver 값을 썼다)", flush=True)
    else:
        d = parts[0]
    d["as_of"] = pd.to_datetime(d.as_of)

    # 분기 패널에서 가속을 만든다 — period_end 기준이라 그 주차에 알 수 있던 값만 쓴다
    q = (d.dropna(subset=["period_end"]).drop_duplicates(["sym", "period_end"])
           [["sym", "period_end", "revenue", "op_income", "gross_profit",
             "net_income", "rev_yoy", "gpm", "opm"]].sort_values(["sym", "period_end"]))
    g = q.groupby("sym")
    # ⚠️ 매출로 나누므로 매출이 0에 가까우면 발산한다. 2026-08-23 최초 발행에서
    #    분기매출 $0M 종목(AMLX·JOBY 등)의 이익가속이 inf 로 나와 조건을 그냥 통과했다.
    #    분기매출 $10M 하한을 둔다 — 성과는 거의 그대로이고(평균 31.8→32.7%,
    #    알파 12.5→13.2%) 발산만 사라진다.
    q.loc[q.revenue.abs() < MIN_QREV, "revenue"] = np.nan
    q["oi_g"] = (q.op_income - g.op_income.shift(4)) / q.revenue.abs()
    q["oi_g"] = q.oi_g.replace([np.inf, -np.inf], np.nan)
    q["rv_g"] = q.rev_yoy
    q["oi_a"] = q.oi_g - g["oi_g"].shift(1)      # 이익 가속 (%p)
    q["rv_a"] = q.rv_g - g["rv_g"].shift(1)      # 매출 가속 (%p)
    # 순이익 YoY(%) — PEG 의 분모. 전년 동기가 적자면 성장률이 정의되지 않는다.
    _ni4 = g.net_income.shift(4)
    q["ni_yoy"] = np.where(_ni4 > 0, (q.net_income - _ni4) / _ni4 * 100, np.nan)
    q["dgpm"] = q.gpm - g.gpm.shift(1)
    q["dopm"] = q.opm - g.opm.shift(1)
    q["ACC"] = ((q.rv_a > 0) & (q.oi_a > 0) & (q.oi_a.abs() <= MAX_OIA)).astype(int)
    return d.merge(q[["sym", "period_end", "oi_a", "rv_a", "dgpm", "dopm", "ni_yoy", "ACC"]],
                   on=["sym", "period_end"], how="left")


def split_rot(ver=None, since=None, tol=0.005):
    """**분할 썩음 측정** — 증분 ver 의 주봉 종가가 일봉 원본(prices)과 얼마나 어긋났나 (2026-11-22).

    왜 필요한가: 증분 적재는 새 주차만 붙이고 과거 행을 고치지 않는다. 분할이 일어나면
    `prices` 는 수정주가로 **과거까지** 보정되는데 factor_weekly 의 과거 행은 분할 전 값으로 남는다.
    그 차이는 조용하다 — 오류도, 결측도 없이 그냥 틀린 가격으로 백테스트가 돌아간다.
    실측(2026-11-22): v1 의 겹침 구간 959,977행 중 105,618행(11.0%)·252종이 그 상태였다.

    반환 dict(rows, rot_rows, rot_syms, pct, syms) — 감시·테스트가 읽는다.
    ⚠️ 비교는 '그 주에 거래가 있던 주차'만 한다(일봉이 없으면 판정하지 않는다 — 결측을 썩음으로 세면 안 된다).
    """
    ver = ver or VER
    since = since or "2018-01-01"
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    d = pd.read_sql("""
        SELECT f.sym, f.as_of, f.close,
               (SELECT p.close FROM prices p
                WHERE p.sym = f.sym AND p.market = 'US'
                  AND p.date >= f.as_of AND p.date < date(f.as_of, '+7 day')
                ORDER BY p.date DESC LIMIT 1) AS real
        FROM factor_weekly f
        WHERE f.factor_ver = ? AND f.as_of >= ?""", c, params=(ver, since))
    c.close()
    d = d[d.real.notna() & (d.real > 0) & d.close.notna()]
    if not len(d):
        return dict(rows=0, rot_rows=0, rot_syms=0, pct=0.0, syms=[], by_sym={})
    rel = (d.close - d.real).abs() / d.real.abs()
    rot = d[rel > tol]
    #   by_sym: 종목 → 어긋난 행 수. **영향이 큰 것부터** 고치려면 이 순서가 필요하다
    by_sym = rot.sym.value_counts().to_dict()
    return dict(rows=int(len(d)), rot_rows=int(len(rot)), rot_syms=int(rot.sym.nunique()),
                pct=float(len(rot) / len(d)),
                syms=[s for s, _ in sorted(by_sym.items(), key=lambda kv: (-kv[1], kv[0]))],
                by_sym={k: int(v) for k, v in by_sym.items()})


def matrices(d, cols):
    px = d.pivot_table(index="as_of", columns="sym", values="close").sort_index()
    return {k: d.pivot_table(index="as_of", columns="sym", values=k)
                .reindex(index=px.index, columns=px.columns) for k in cols}


def gate_of(M):
    return ((M["adv_20d"] >= MIN_ADV) & (M["marcap"] >= MIN_MC)
            & (M["ACC"] == 1) & (M["ret_1w"] >= SURGE)).fillna(False)


def _r(v, n=2):
    if v is None or v != v:
        return None
    return round(float(v), n)


def _peg(M, tt, s):
    """PEG = PER ÷ 순이익 YoY 성장률(%).

    ⚠️ 정식 PEG 는 EPS 성장률을 쓴다. 이 DB 에 EPS 시계열이 없어 **순이익**으로 대신한다
       (주식 수 변동을 무시한다는 뜻 — 대규모 증자·자사주 소각이 있으면 어긋난다).
    ⚠️ 적자(PER<0)이거나 전년 동기가 적자면 성장률이 정의되지 않으므로 None 을 낸다.
       억지로 숫자를 만들면 '싸 보이는 적자 기업'이 만들어진다.
    ⚠️ 분모가 0 에 가까우면 발산하므로 성장률 1% 미만은 버린다."""
    per = M["per"].loc[tt].get(s)
    g = M["ni_yoy"].loc[tt].get(s)
    if per is None or g is None or per != per or g != g:
        return None
    if per <= 0 or g < 1:
        return None
    return round(float(per) / float(g), 2)


def _spy(index):
    """SPY 주봉 종가. **2026-12-21 — 여기가 미국 쪽 8일 정지의 원인이었다.**

    2026-10-10 에 벤치마크 원천을 `px_SPY.csv` → `market.db prices` 로 옮기면서
    `leaders_build.bench()` 만 고치고 **이 호출부를 빠뜨렸다.** 캐시에 남아 있던 옛 CSV 로
    1년 넘게 조용히 돌다가, 캐시가 축출되는 순간 `FileNotFoundError` 로 신호 발행이 죽었다
    (weekly-accel run 48~55 전부 실패). 그 바람에 market.db 릴리스 백업도 만들어지지 못해
    미국 패널이 2026-12-07 에서 멈춘 채 8일을 갔다. 원천을 옮길 때는 **호출부를 전부** 옮긴다.

    원천은 prices 하나다. 옛 CSV 는 있으면 쓰되, 없다고 죽지 않는다.
    """
    try:
        import price_store
        d = price_store.get("SPY", "US")
        if d is not None and len(d):
            return d["Close"].reindex(index).ffill()
    except Exception as e:
        print(f"[spy] prices 조회 실패: {type(e).__name__}: {e}", flush=True)
    p = os.path.join(BASE, "data", "leaders_cache", "px_SPY.csv")
    if os.path.exists(p):
        print("[spy] prices 에 SPY 가 없다 — 옛 px_SPY.csv 를 쓴다", flush=True)
        return pd.read_csv(p, index_col=0, parse_dates=True).Close.reindex(index).ffill()
    try:
        import leaders_build
        print("[spy] prices·CSV 둘 다 없다 — leaders_build.bench() 로 받아 온다", flush=True)
        return leaders_build.bench().reindex(index).ffill()
    except Exception as e:
        raise RuntimeError(
            f"SPY 주봉을 얻지 못했다 — 벤치마크 없이는 알파를 못 낸다 ({type(e).__name__}: {e}). "
            "`python leaders_build.py update` 로 prices 에 SPY 를 채울 것") from e


def build():
    d = load()
    COLS = ["close", "marcap", "adv_20d", "ret_1w", "dist_52w", "mdd_52w", "rs_4w",
            "ret_ytd", "hi_52w", "low_52w_dist", "days_since_hi52",
            "rs_13w", "vol_x_20w", "per", "psr", "ni_yoy",
            "revenue", "op_income", "rev_yoy",
            "gpm", "opm", "oi_a", "rv_a", "dgpm", "dopm", "ACC"]
    M = matrices(d, COLS)
    px = M["close"]
    g = gate_of(M)
    # 52주 고가·저가 — 주봉 종가 기준 롤링. 화면의 고점대비·저점대비와 같은 잣대다.
    # ⚠️ 장중 고저가 아니다. 증권사 앱의 '52주 최고'와는 조금 다를 수 있다.
    hi52p = px.rolling(52, min_periods=13).max()
    lo52p = px.rolling(52, min_periods=13).min()

    ordn = g.cumsum().where(g)                    # 종목별 신호 회차 (전 구간 누적)
    # 연도 안에서 다시 세는 회차 (2026-09-10 형 요청)
    #   전 구간 누적은 2020년 신호까지 끌고 와서 센다. SMCI 25회차 같은 숫자는
    #   "6년치 합계"라 지금 판단에 쓰기엔 무디다. 같은 해 안에서 몇 번째인지가
    #   불타기 판단에는 더 가깝다.
    #   ⚠️ 대신 12월 신호와 1월 신호가 끊긴다 — 연말연시에 연속 진입한 건이
    #   1회차로 리셋된다. 그래서 누적(n)을 없애지 않고 **둘 다** 싣는다.
    _yr = pd.Series(g.index.year, index=g.index)
    ordy = g.groupby(_yr).cumsum().where(g)
    fwd = {h: (px.shift(-h) / px - 1) for h in (1, 4, 13, 26, 52, 104)}

    spy = _spy(px.index)
    sfw = {h: (spy.shift(-h) / spy - 1) for h in (13, 52)}

    nm = d.drop_duplicates("sym").set_index("sym")["name"].to_dict()
    last = px.index.max()

    # ── 신호 성적표 (꼬리 기준. 중앙값은 참고로만) ──────────────────
    f52 = fwd[52].where(g).stack().dropna()
    a52 = (fwd[52].where(g).sub(sfw[52], axis=0)).stack().dropna()
    base_f = fwd[52].where((M["adv_20d"] >= MIN_ADV) & (M["marcap"] >= MIN_MC)).stack().dropna()
    perf = dict(
        n=int(g.sum().sum()), n_scored=int(len(f52)),
        mean=_r(f52.mean() * 100, 1), median=_r(f52.median() * 100, 1),
        alpha_mean=_r(a52.mean() * 100, 1), alpha_median=_r(a52.median() * 100, 1),
        p90=_r(f52.quantile(.90) * 100, 0), p99=_r(f52.quantile(.99) * 100, 0),
        mx=_r(f52.max() * 100, 0),
        w2=_r((f52 >= 1).mean() * 100, 1), w4=_r((f52 >= 3).mean() * 100, 1),
        w10=_r((f52 >= 9).mean() * 100, 2),
        base_n=int(len(base_f)),
        base_mean=_r(base_f.mean() * 100, 1), base_w2=_r((base_f >= 1).mean() * 100, 1),
        base_w4=_r((base_f >= 3).mean() * 100, 1), base_w10=_r((base_f >= 9).mean() * 100, 2))
    by_year = {}
    t = pd.DataFrame({"f": f52, "a": a52}).dropna().reset_index()
    for y, gg in t.groupby(t["as_of"].dt.year):
        by_year[int(y)] = dict(n=len(gg), mean=_r(gg.f.mean() * 100, 1),
                               alpha=_r(gg.a.mean() * 100, 1),
                               w2=_r((gg.f >= 1).mean() * 100, 1),
                               w4=_r((gg.f >= 3).mean() * 100, 1))


    # ── 월별 성적 (2026-09-10) ───────────────────────────────────
    # 연 단위는 12개월을 뭉개서 그 해 안에서 언제가 좋았는지가 안 보인다.
    # ⚠️ 한 달 표본은 평균 60건 안팎이다. 한두 종목이 평균을 흔든다.
    by_month, by_moy = [], []
    tm = t.copy()
    tm["ym"] = tm["as_of"].dt.strftime("%Y-%m")
    for ym, gg in tm.groupby("ym"):
        by_month.append(dict(ym=ym, n=len(gg), mean=_r(gg.f.mean() * 100, 1),
                             alpha=_r(gg.a.mean() * 100, 1),
                             med=_r(gg.f.median() * 100, 1),
                             w2=_r((gg.f >= 1).mean() * 100, 1)))
    tm["moy"] = tm["as_of"].dt.month
    for mo, gg in tm.groupby("moy"):
        by_moy.append(dict(mo=int(mo), n=len(gg), mean=_r(gg.f.mean() * 100, 1),
                           alpha=_r(gg.a.mean() * 100, 1),
                           w2=_r((gg.f >= 1).mean() * 100, 1)))

    # ── 신호 회차별 성과 (불타기 판단 근거) ──────────────────────
    # ⚠️ 이 표가 말하는 건 "회차가 늘수록 좋다"가 **아니다**. 평균 알파는 오히려
    #    떨어진다. 올라가는 건 10배 확률뿐이고, 그 확률의 표본은 한 자릿수 건수다.
    st = pd.DataFrame({"k": ordn.stack(), "f": fwd[52].where(g).stack(),
                       "a": (fwd[52].where(g).sub(sfw[52], axis=0)).stack()}).dropna()
    # 연도 안에서 다시 센 회차로도 같은 표를 만든다(형 요청) — 두 관점을 비교한다
    sty = pd.DataFrame({"k": ordy.stack(), "f": fwd[52].where(g).stack(),
                        "a": (fwd[52].where(g).sub(sfw[52], axis=0)).stack()}).dropna()
    sty = pd.DataFrame({"k": ordy.stack(), "f": fwd[52].where(g).stack(),
                        "a": (fwd[52].where(g).sub(sfw[52], axis=0)).stack()}).dropna()
    by_step = []
    for lo, hi, lbl in [(1, 1, "1회"), (2, 2, "2회"), (3, 3, "3회"), (4, 5, "4-5회"),
                        (6, 9, "6-9회"), (10, 19, "10-19회"), (20, 999, "20회+")]:
        x = st[(st.k >= lo) & (st.k <= hi)]
        if len(x) < 30:
            continue
        by_step.append(dict(
            lbl=lbl, n=len(x), mean=_r(x.f.mean() * 100, 1),
            alpha=_r(x.a.mean() * 100, 1), median=_r(x.f.median() * 100, 1),
            w2=_r((x.f >= 1).mean() * 100, 1), w4=_r((x.f >= 3).mean() * 100, 1),
            w10=_r((x.f >= 9).mean() * 100, 2),
            n10=int((x.f >= 9).sum()), n4=int((x.f >= 3).sum())))

    # 같은 표를 '연도 안에서 다시 센 회차'로 한 번 더
    by_step_y = []
    for lo, hi, lbl in [(1, 1, "1회"), (2, 2, "2회"), (3, 3, "3회"), (4, 5, "4-5회"),
                        (6, 9, "6-9회"), (10, 999, "10회+")]:
        x = sty[(sty.k >= lo) & (sty.k <= hi)]
        if len(x) < 30:
            continue
        by_step_y.append(dict(
            lbl=lbl, n=len(x), mean=_r(x.f.mean() * 100, 1),
            alpha=_r(x.a.mean() * 100, 1), median=_r(x.f.median() * 100, 1),
            w2=_r((x.f >= 1).mean() * 100, 1), w4=_r((x.f >= 3).mean() * 100, 1),
            w10=_r((x.f >= 9).mean() * 100, 2),
            n10=int((x.f >= 9).sum()), n4=int((x.f >= 3).sum())))


    # ── 주차별 신호 이력 ──────────────────────────────────────────
    weeks = {}
    for tt in g.index:
        hit = g.loc[tt]
        syms = list(hit[hit].index)
        if not syms:
            continue
        rows = []
        for s in syms:
            rows.append(dict(
                sym=s, name=(nm.get(s) or s)[:24],
                n=int(ordy.loc[tt].get(s) or 0),        # 그 해 몇 번째 신호인가
                n_all=int(ordn.loc[tt].get(s) or 0),    # 전 구간 누적(화면엔 안 쓴다)
                close=_r(px.loc[tt].get(s)), up=_r(M["ret_1w"].loc[tt].get(s), 1),
                mc=_r((M["marcap"].loc[tt].get(s) or np.nan) / 1e9, 2),
                dd=_r(M["dist_52w"].loc[tt].get(s), 1),
                ytd=_r(M["ret_ytd"].loc[tt].get(s), 1),
                hi52=_r(hi52p.loc[tt].get(s)),          # 52주 최고가 (주봉 종가)
                lo52=_r(lo52p.loc[tt].get(s)),          # 52주 최저가
                lo_d=_r(M["low_52w_dist"].loc[tt].get(s), 1),
                hi_ago=_r(M["days_since_hi52"].loc[tt].get(s), 0),
                rva=_r(M["rv_a"].loc[tt].get(s), 1),
                oia=_r((M["oi_a"].loc[tt].get(s) or np.nan) * 100, 2),
                revy=_r(M["rev_yoy"].loc[tt].get(s), 1),
                gpm=_r(M["gpm"].loc[tt].get(s), 1), opm=_r(M["opm"].loc[tt].get(s), 1),
                dgpm=_r(M["dgpm"].loc[tt].get(s), 1), dopm=_r(M["dopm"].loc[tt].get(s), 1),
                oi=_r((M["op_income"].loc[tt].get(s) or np.nan) / 1e6, 0),
                rs4=_r(M["rs_4w"].loc[tt].get(s)), rs13=_r(M["rs_13w"].loc[tt].get(s)),
                per=_r(M["per"].loc[tt].get(s), 1), psr=_r(M["psr"].loc[tt].get(s), 2),
                peg=_peg(M, tt, s),
                **{f"f{h}": _r((fwd[h].loc[tt].get(s) or np.nan) * 100, 1)
                   for h in (1, 4, 13, 26, 52, 104)}))
        rows.sort(key=lambda x: -(x["up"] or 0))
        weeks[str(tt.date())] = rows

    # ── 가격 곡선 (심층조회 차트용) ────────────────────────────────
    # 가격 곡선은 **여기서 만들지 않는다.** L/S 심층조회와 같은 곡선을 각자 저장해
    # 674종이 중복됐다(2026-08-25). 신호 구간만 싣고 곡선은 curves_build.py 가
    # results/price_curves.json 으로 합쳐 만든다.
    # ⚠️ curves_build.py 는 반드시 이 스크립트 **뒤에** 돌아야 한다.
    dt_ix = {t: i for i, t in enumerate(px.index)}
    spans = {}
    for tt in g.index:
        hit = g.loc[tt]
        for s in hit[hit].index:
            lo, hi = spans.get(s, (10**9, -1))
            spans[s] = (min(lo, dt_ix[tt]), max(hi, dt_ix[tt]))

    # ── 종목별 요약 (기간별 조회용) ──────────────────────────────
    # "이번 달·분기에 신호 난 종목이 지금 어떻게 됐나"를 한 줄로 답한다.
    # 신호 시점 가격과 **최신 종가**를 같이 실어 화면에서 경과를 바로 계산한다.
    last_px = px.loc[last]
    roster = {}
    for tt in g.index:
        hit = g.loc[tt]
        for sym in hit[hit].index:
            e = roster.setdefault(sym, dict(
                sym=sym, name=(nm.get(sym) or sym)[:24], first=None, last=None,
                n=0, n_y=0, first_px=None, best=None, worst=None))
            e["n"] += 1
            if e["first"] is None:
                e["first"] = str(tt.date())
                e["first_px"] = _r(px.loc[tt].get(sym))
            e["last"] = str(tt.date())
            e["last_n_y"] = int(ordy.loc[tt].get(sym) or 0)
    for sym, e in roster.items():
        e["cur"] = _r(last_px.get(sym))
        # 첫 신호 이후 지금까지 — 최고·최저를 같이 준다(들고 있었다면 겪었을 폭)
        try:
            ser = px[sym].loc[e["first"]:].dropna()
            if len(ser):
                e["best"] = _r((ser.max() / ser.iloc[0] - 1) * 100, 1)
                e["worst"] = _r((ser.min() / ser.iloc[0] - 1) * 100, 1)
                e["ret"] = _r((ser.iloc[-1] / ser.iloc[0] - 1) * 100, 1)
        except Exception:
            pass

    # ── 주차별 깔때기 (2026-10-19) ─────────────────────────────────
    # 09-14 이후 신호 0종이 6주 이어졌는데 '진짜 없음'인지 '데이터 고장'인지
    # 화면에서 가를 수 없었다. 조건을 하나씩 통과한 종목 수를 주차별로 싣는다.
    # 재무 커버리지(acc_known)가 무너지면 그건 시장이 아니라 파이프라인 문제다.
    liq = (M["adv_20d"] >= MIN_ADV) & (M["marcap"] >= MIN_MC)
    funnel = {}
    for tt in px.index[-26:]:
        L = liq.loc[tt]
        funnel[str(tt.date())] = dict(
            universe=int(px.loc[tt].notna().sum()),
            liquid=int(L.sum()),
            # ACC 는 int 라 결측이 0 으로 숨는다. 실제로 계산 가능했는지는 oi_a·rv_a 로 본다.
            acc_known=int((L & M["oi_a"].loc[tt].notna() & M["rv_a"].loc[tt].notna()).sum()),
            acc=int((L & (M["ACC"].loc[tt] == 1)).sum()),
            surge=int((L & (M["ret_1w"].loc[tt] >= SURGE)).sum()),
            final=int(g.loc[tt].sum()))

    cands = weeks.get(str(last.date()), [])
    # 2026-10-23 — 🚀 주도주(교집합) 화면용: 이번 주 이익가속(ACC==1, 유동성 통과) 전 종목.
    #   candidates 는 '급등' 까지 통과한 종목만이라 교집합의 분모로 못 쓴다.
    _L = liq.loc[last] & (M["ACC"].loc[last] == 1)
    acc_now = [dict(sym=s_, oia=_r(M["oi_a"].loc[last, s_] * 100, 1), rva=_r(M["rv_a"].loc[last, s_], 1))
               for s_ in _L[_L].index]
    out = dict(funnel=funnel, generated=str(pd.Timestamp.today().date()),
               signal_week=str(last.date()),
               universe=int(px.loc[last].notna().sum()),
               rule=dict(surge=SURGE, min_adv=MIN_ADV, min_mc=MIN_MC,
                         text=f"매출·영업이익 성장률이 **동시에 빨라진** 분기 · "
                              f"그 주 종가 +{SURGE:g}%↑ · 거래대금 $5M+ · 시총 $0.3B+"),
               dates=[str(t.date()) for t in px.index], spans=spans,
               perf=perf, by_year=by_year, by_month=by_month, by_moy=by_moy,
               by_step=by_step, by_step_y=by_step_y,
               roster=list(roster.values()),
               candidates=cands, acc_now=acc_now, weeks=weeks)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"신호 {perf['n']:,}건 · 주차 {len(weeks)} · 이번 주 {len(cands)}종")
    print(f"평균 {perf['mean']}% · 알파평균 {perf['alpha_mean']}% · "
          f"2배+ {perf['w2']}% · 4배+ {perf['w4']}% · 10배+ {perf['w10']}%")
    print(f"→ {OUT}  ({os.path.getsize(OUT)/1e6:.2f} MB · 신호구간 {len(spans)}종)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    build()
