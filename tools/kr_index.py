"""한국 지수 일봉 **정본** — 네이버 증권 (2026-12-16).

왜 이 파일이 생겼나
  종합 탭·쇼츠·시황이 코스피를 **-1.78%** 라고 말한 날이 있다. 실제는 **+0.59%** 였다
  (12-16 종가 5,039.69). 종가는 맞았고 **전일 종가가 틀렸다**:

    Yahoo ^KS11 · ^KQ11 의 **2026-12-15 봉이 close=null** 이었다(두 지수 모두).
    `_series()` 가 `.dropna()` 로 그 구멍을 지우니 `iloc[-2]` 가 12-15 가 아니라
    **12-14** 가 되고, d1 = 5,039.69 / 5,131.24 - 1 = -1.78% 가 나온다.
    d5·m1·스파크라인·장중범위(prev = close/(1+d1/100))까지 전부 한 칸씩 밀렸다.

  `dropna()` 는 결손을 **없던 일로 만든다.** 행 수가 그럴듯해 보여서 아무도 모른다 —
  CLAUDE.md '데이터 사고 재발 방지' 가 2026-10-19 에 이미 같은 말을 적어 뒀다
  ("행 수가 정상이어도 구멍이 날 수 있다").

그래서 두 가지를 한다
  ① **정본을 네이버로.** 네이버는 12-15 를 갖고 있다(코스피 5,010.04 · 코스닥 740.52) —
     사용자가 확인해 준 실제 마감과 정확히 일치한다. Yahoo 는 폴백으로만 둔다.
  ② **구멍을 조용히 넘기지 않는다.** `check_gaps()` 가 직전 거래일 간격이 벌어진 자리를
     돌려준다. 부르는 쪽은 그걸 경고로 찍고, 등락률을 **만들지 않는다**
     ('없는 데이터를 있는 척하지 않는다').
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import requests

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                    '(KHTML, like Gecko) Chrome/126 Safari/537.36',
      'Referer': 'https://m.stock.naver.com/'}
KST = timezone(timedelta(hours=9))

#  Yahoo 심볼 → 네이버 지수 코드. 여기 없는 지수(미국·환율)는 Yahoo 그대로다.
NAVER_CODE = {'^KS11': 'KOSPI', '^KQ11': 'KOSDAQ'}
API = 'https://api.stock.naver.com/chart/domestic/index/{code}'


def fetch(code: str, count: int = 400, timeout: int = 20) -> list[tuple[str, float]]:
    """네이버 지수 일봉 → [(YYYY-MM-DD, 종가)], 오래된 날이 앞. 빈 값이면 빈 리스트."""
    r = requests.get(API.format(code=code), params=dict(periodType='dayCandle', count=count),
                     headers=UA, timeout=timeout)
    r.raise_for_status()
    out = []
    for x in (r.json() or {}).get('priceInfos') or []:
        d, c = str(x.get('localDate') or ''), x.get('closePrice')
        if len(d) == 8 and c:
            out.append((f'{d[:4]}-{d[4:6]}-{d[6:8]}', float(c)))
    out.sort()
    return out


def series(sym: str, count: int = 400):
    """Yahoo 심볼로 부르는 네이버 일봉 — `pd.Series`(DatetimeIndex). 대상이 아니면 None."""
    code = NAVER_CODE.get(sym)
    if not code:
        return None
    try:
        rows = fetch(code, count)
    except Exception as e:
        print(f'  [kr_index] {sym} 네이버 실패: {type(e).__name__}: {str(e)[:60]}')
        return None
    if len(rows) < 30:
        return None
    import pandas as pd
    return pd.Series([v for _, v in rows], index=pd.to_datetime([d for d, _ in rows]), name=sym)


#  네이버 지수 일봉은 200일이 안 된다(2026-12-22 실측 약 110일 — count 를 늘려도 그대로).
#  그 최고값을 '52주 고점' 이라 부르면 코스피 -43.24% 가 -28.98% 로 나간다. 12-20 에 시황 리포트만
#  고치고 단일 스냅샷은 그대로 둬서 같은 지수가 두 값이 됐다 — 그래서 계산을 여기 한 곳에 둔다.
MACRO_COL = {'^KS11': 'KOSPI', '^KQ11': 'KOSDAQ'}
YEAR_BARS = 252


def extend(s, sym: str):
    """한국 지수 일봉의 **앞 구간만** data/research/macro_long_px.parquet 로 잇는다. 최근은 네이버 그대로."""
    col = MACRO_COL.get(sym)
    if s is None or not len(s) or col is None or len(s) >= 260:
        return s
    try:
        import pandas as pd
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        m = pd.read_parquet(os.path.join(root, 'data', 'research', 'macro_long_px.parquet'))[col].dropna()
        m.index = pd.to_datetime(m.index)
        older = m[m.index < s.index.min()]
        return pd.concat([older, s]).sort_index() if len(older) else s
    except Exception as e:
        print(f'  [kr_index] {sym} 앞 구간 잇기 실패: {type(e).__name__}: {str(e)[:60]}')
        return s


def high_52w(s) -> tuple[float | None, str | None]:
    """직전 1년(252거래일) 일별 **종가** 최고와 그 날짜. 기간이 1년이 안 되면 (None, None) —
    짧은 기간의 최고를 52주 고점이라 부르지 않는다. (미국은 1년치가 250~252봉이라 날짜 폭으로 잰다)"""
    if s is None or not len(s) or (s.index[-1] - s.index[0]).days < 350:
        return None, None
    y = s.iloc[-YEAR_BARS:]
    return float(y.max()), str(y.idxmax().date())


#  구멍을 어떻게 아나 — **실제 거래일 달력**으로 안다.
#
#  처음엔 '주말 빼고 N 영업일 이상 비면 결손' 으로 했다. 그러면 공휴일마다 거짓 경보가 나고,
#  문턱을 올리면 **정작 12-15 한 칸짜리 구멍을 못 잡는다**(12-14 → 12-16 은 영업일로 2일).
#  추측 대신 사실을 쓴다: `results/kr_flow.json` 의 투자자 수급 날짜는 네이버가 준 **그날
#  장이 열렸다는 기록**이다. 그게 곧 거래일 달력이다. 공휴일은 애초에 거기 없다.
#  달력이 없으면(처음 돌리는 환경) 영업일 휴리스틱으로 떨어지되, 그때는 '모른다' 고 말한다.
_CAL: list | None = None


def trading_days(path: str | None = None) -> list[str]:
    """실제 거래일 목록(오름차순). 원천 = results/kr_flow.json 의 코스피 수급 날짜."""
    global _CAL
    if _CAL is not None:
        return _CAL
    p = path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             'results', 'kr_flow.json')
    try:
        import json
        rows = (json.load(open(p, encoding='utf-8')).get('investor') or {}).get('KOSPI') or []
        _CAL = sorted({str(r.get('date'))[:10] for r in rows if r.get('date')})
    except Exception:
        _CAL = []
    return _CAL


def _bizdays(a, b) -> int:
    """a 다음 날부터 b 까지의 영업일 수(주말 제외). 공휴일은 모른다 — 달력이 없을 때만 쓴다."""
    n, d = 0, a + timedelta(days=1)
    while d <= b:
        if d.weekday() < 5:
            n += 1
        d += timedelta(days=1)
    return n


def expected_prev(day: str, cal: list[str] | None = None) -> str | None:
    """거래일 달력에서 `day` **바로 앞 거래일**. 달력이 그 날을 모르면 None."""
    cal = cal if cal is not None else trading_days()
    if not cal or day not in cal:
        return None
    i = cal.index(day)
    return cal[i - 1] if i > 0 else None


def use_cal(sym: str) -> bool:
    """이 종목에 **한국 거래일 달력**을 들이대도 되나.

    ⚠️ 2026-12-16 — 달력의 원천은 코스피 수급 날짜다. 미국 지수에 그대로 들이대면
    추수감사절(11-26)이 '빠진 거래일' 로 잡혀 ^GSPC·^IXIC·^DJI 에 가짜 결손 경고가 뜨고,
    `prev_close` 가 멀쩡한 전일을 구멍으로 보아 **d1 을 통째로 버린다**(실측).
    빈 문자열은 '호출부가 한국이라고 말한 것' 으로 본다.
    """
    return (not sym) or sym in NAVER_CODE or sym.endswith(('.KS', '.KQ'))


def check_gaps(s, last_n: int = 30, sym: str = '') -> list[str]:
    """최근 구간에서 **거래일이 빠진 자리**를 돌려준다 — `['2026-12-16 (앞 2026-12-14, 2026-12-15 빠짐)']`.

    `dropna()` 뒤에는 구멍이 안 보인다. 거래일 달력과 맞대어 되짚는다.
    """
    if s is None or len(s) < 3:
        return []
    cal = trading_days() if use_cal(sym) else []
    idx = [str(x.date() if hasattr(x, 'date') else x) for x in s.index[-last_n:]]
    out = []
    for a, b in zip(idx, idx[1:]):
        if cal and a in cal and b in cal:
            miss = [d for d in cal if a < d < b]
            if miss:
                out.append(f"{b} (앞 {a}, {', '.join(miss[:3])} 빠짐)")
            continue
        #  달력 밖(오래된 날짜·달력 없음) — 영업일로만 어림한다
        ad = datetime.fromisoformat(a).date()
        bd = datetime.fromisoformat(b).date()
        if _bizdays(ad, bd) > 3:
            out.append(f'{b} (앞 {a}, 영업일 {_bizdays(ad, bd)}일)')
    return out


def prev_close(s, sym: str = '') -> tuple[float | None, str | None]:
    """직전 거래일 종가와 그 날짜. **구멍이 있으면 (None, None)** — 틀린 d1 을 만들지 않는다.

    거래일 달력이 '어제는 12-15 다' 라고 말하는데 시계열의 바로 앞이 12-14 면, 12-15 가
    빠진 것이다. 그 상태로 나누면 코스피 +0.59% 가 -1.78% 가 된다(2026-12-16 실물).
    """
    if s is None or len(s) < 2:
        return None, None
    d0 = str(s.index[-1].date() if hasattr(s.index[-1], 'date') else s.index[-1])
    d1 = str(s.index[-2].date() if hasattr(s.index[-2], 'date') else s.index[-2])
    want = expected_prev(d0) if use_cal(sym) else None
    if want and want != d1:
        print(f'  [kr_index] {sym} 전일 종가 구멍: 달력상 {d0} 앞은 {want} 인데 시계열은 {d1} '
              f'— d1 생략')
        return None, None
    if not want:
        #  달력이 그 날을 모른다(오늘 수급이 아직 없거나 달력 자체가 없다) → 영업일로 어림.
        ad, bd = datetime.fromisoformat(d1).date(), datetime.fromisoformat(d0).date()
        if _bizdays(ad, bd) > 3:
            print(f'  [kr_index] {sym} 전일 종가 구멍 의심: {d1} → {d0} (영업일 '
                  f'{_bizdays(ad, bd)}일, 거래일 달력 없음) — d1 생략')
            return None, None
    return float(s.iloc[-2]), d1


def last_friday(on=None) -> str:
    """`on`(기본 오늘, KST) **이전**의 가장 가까운 금요일 — 'YYYY-MM-DD'.

    금요일에 부르면 그날이 아니라 **일주일 전 금요일**이다: 주봉 확정은 그 주가 끝나야
    나오므로, 진행 중인 주의 금요일을 '확정' 이라고 부르면 안 된다(2026-12-16 #4).
    """
    d = on or datetime.now(KST).date()
    if isinstance(d, str):
        d = datetime.fromisoformat(d[:10]).date()
    back = (d.weekday() - 4) % 7 or 7          # 금=4. 금요일이면 7일 전
    return str(d - timedelta(days=back))


if __name__ == '__main__':   # 손으로 확인: python tools/kr_index.py
    print(f'거래일 달력 {len(trading_days())}일 (results/kr_flow.json)')
    for sym in NAVER_CODE:
        s = series(sym)
        if s is None:
            print(sym, '— 못 받음')
            continue
        pv, pd_ = prev_close(s, sym)
        d1 = None if pv is None else (float(s.iloc[-1]) / pv - 1) * 100
        print(f'{sym} {str(s.index[-1].date())} 종가 {float(s.iloc[-1]):,.2f} · '
              f'전일({pd_}) {pv if pv is None else f"{pv:,.2f}"} · '
              f'd1 {"-" if d1 is None else f"{d1:+.2f}%"} · 구멍 {check_gaps(s) or "없음"}')
    print('지난 금요일:', last_friday(), '| 2026-12-16 기준:', last_friday('2026-12-16'))
