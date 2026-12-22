"""한국 장 **단일 스냅샷**(Single Source of Truth) — results/kr_snapshot.json (2026-12-16).

왜 생겼나
  2026-12-16 하루에 같은 사실이 화면마다 다른 숫자로 나갔다.

    지수        대시보드·쇼츠·시황 모두 코스피 **-1.78%** (실제 **+0.59%**)
    수급        대시보드 -8,617억 / 시황 -9,385억 / 쇼츠 -8,617억·+2,157억(둘을 섞음)
    상승 비율   대시보드 '상승 34%' / 시황 '하락 64%' (34+64=98 — 분모가 다르다)

  어느 것도 '계산이 틀려서' 가 아니다. **같은 원천을 저마다 다른 시각에 읽어 저마다
  캐시했기 때문**이다. kr_flow.json 은 12:58 KST(장중), market_report.json 은 16:32,
  쇼츠는 그 둘을 섞어 읽었다. 숫자가 셋이면 보는 사람은 셋 다 믿지 않는다.

무엇을 하나
  **거래일마다 한 번, 마감 뒤에 굳힌 사실 한 벌**을 만든다. 파생값(등락률·비율·라벨)은
  전부 여기서 **한 번만** 계산한다. 대시보드·쇼츠·시황은 이 파일을 읽는다 — 저마다
  나누지 않는다. 그게 이 파일의 전부다.

무엇을 하지 않나
  원천을 새로 수집하지 않는다(그건 market_report.py · tools/kr_flow.py · perf_run.py 의 일).
  수급만은 예외로 **마감 뒤 값을 직접 한 번 더 읽는다** — 그게 장중 값과 갈리는 유일한 자리다.
  모르는 것은 `None` 으로 두고 `warnings` 에 적는다. 지어내지 않는다.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

#  `tools/kr_index.py`(한국 지수 일봉 정본)를 이름만으로 import 할 수 있게.
#  market_report 는 제 쪽에서 이 경로를 깔지만, 이 모듈은 혼자서도 돌아야 한다.
_TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools')
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'results', 'kr_snapshot.json')
KST = timezone(timedelta(hours=9))
CLOSE_HM = (15, 35)          # 마감 15:30 + 단일가 5분. market_report._SESSION · kr_flow.CLOSE_HM 과 같은 값
VERSION = 1

_DOW = '월화수목금토일'


def _r(v, n=2):
    return None if v is None or v != v else round(float(v), n)


def _j(path):
    try:
        return json.load(open(os.path.join(BASE, path), encoding='utf-8'))
    except Exception:
        return {}


def dow(d: str | None) -> str:
    """'2026-12-14' → '월'. 못 읽으면 빈 문자열."""
    try:
        return _DOW[datetime.fromisoformat(str(d)[:10]).weekday()]
    except Exception:
        return ''


def last_friday(on=None) -> str:
    """`on`(기본 오늘·KST) **이전**의 가장 가까운 금요일. 금요일에 부르면 일주일 전 금요일이다.

    진행 중인 주의 금요일은 아직 '확정' 이 아니다 — 그걸 확정이라 부른 게 2026-12-16 #4 다.
    """
    d = on or datetime.now(KST).date()
    if isinstance(d, str):
        d = datetime.fromisoformat(d[:10]).date()
    return str(d - timedelta(days=((d.weekday() - 4) % 7 or 7)))


# ─────────────────────────────── 조각별 ───────────────────────────────

def _indices(mr_facts: dict, warn: list, fetch: bool = True) -> dict:
    """지수 — **네이버 일봉에서 직접** 센다(`tools/kr_index`). 리포트는 보조다.

    ⚠️ 2026-12-16 — 처음엔 `market_report.latest_kr` 이 넣어 준 값을 그대로 베꼈다.
    그런데 그 칸은 **마지막으로 돌린 한국 리포트**의 것이다. 그날 돌아간 것이 미국
    리포트(`daily`)면 한국 칸은 어제 것, 그것도 **옛 코드로 만든 값**이 그대로 실린다
    — 실제로 CI 가 성공했는데 스냅샷에는 d1 -1.78% 가 또 들어갔다(prev_close 는 비어
    있으면서). 정본이 캐시를 베끼면 정본이 아니다. 그래서 여기서 직접 센다.

    못 가져오면(네트워크) 리포트 값으로 물러서되 그렇게 적는다.
    """
    rep = {x.get('sym'): x for x in (mr_facts.get('indices') or [])}
    out = {}
    for sym, nm in (('^KS11', '코스피'), ('^KQ11', '코스닥')):
        x = None
        if fetch:
            try:
                import kr_index as _KI
                ser = _KI.series(sym)
                if ser is not None and len(ser) >= 6:
                    pv, pvd = _KI.prev_close(ser, sym)
                    gaps = _KI.check_gaps(ser, sym=sym)
                    c = float(ser.iloc[-1])
                    #  2026-12-22 — 네이버 일봉(약 110일)의 최고를 52주 고점이라 불러 -43.24% 가
                    #  -28.98% 로 저장됐다. 시황 리포트와 같은 함수로 1년을 채워 잰다.
                    hi, hid = _KI.high_52w(_KI.extend(ser, sym))
                    if hi is None:
                        warn.append(f'{nm} 일봉이 1년이 안 돼 52주 고점 대비를 비웠다')
                    x = dict(sym=sym, date=str(ser.index[-1].date()), close=round(c, 2),
                             prev_close=round(pv, 2) if pv else None, prev_date=pvd,
                             d1=round((c / pv - 1) * 100, 2) if pv else None,
                             d5=round((c / float(ser.iloc[-6]) - 1) * 100, 2),
                             d5_from=str(ser.index[-6].date()),
                             from_52w_high=round((c / hi - 1) * 100, 2) if hi else None,
                             high_52w=_r(hi), high_52w_date=hid,
                             src='naver', gaps=gaps or None)
            except Exception as e:
                warn.append(f'{nm} 일봉을 직접 못 읽음({type(e).__name__}) — 리포트 값으로')
        if x is None:
            r = rep.get(sym)
            if not r:
                continue
            x = {k: r.get(k) for k in
                 ('sym', 'date', 'close', 'prev_close', 'prev_date', 'd1', 'd5', 'd5_from',
                  'from_52w_high', 'hi_pct', 'lo_pct', 'gaps')}
            x['src'] = 'market_report'
            #  리포트가 전일을 못 찾았는데 등락률만 남아 있으면 **그 등락률은 버린다**
            #  — '무엇 대비' 를 모르는 숫자다(12-16 실제로 이 꼴이 저장됐다).
            if x.get('d1') is not None and not x.get('prev_close'):
                warn.append(f'{nm} 리포트에 전일 종가 없이 d1 만 있어 버렸다 ({x["d1"]}%)')
                x['d1'] = None
        out[nm] = x
        if x.get('gaps'):
            warn.append(f"{nm} 일봉 결손 {len(x['gaps'])}곳: {', '.join(x['gaps'][-2:])}")
        if x.get('d1') is None:
            warn.append(f'{nm} 전일 종가를 못 찾아 등락률 없음')
    if not out:
        warn.append('지수 재료가 비어 있다')
    return out


def _flow(asof: str, warn: list, fetch: bool = True) -> dict:
    """수급 — **마감 뒤에 직접 한 번 더 읽는다.** 이게 이 파일이 수집을 하는 유일한 자리다.

    kr_flow.json 의 마지막 행은 그 워크플로가 **몇 시에 돌았느냐**에 달려 있다(12-16 은
    12:58 = 장중). 그 장중 값이 대시보드에 '확정' 인 양 떴다. 그래서 여기서 다시 읽고,
    못 읽으면 kr_flow.json 으로 떨어지되 `prov`(잠정) 표시를 그대로 달고 간다.
    """
    out = {}
    if fetch:
        try:
            import sys as _s
            _s.path.insert(0, os.path.join(BASE, 'tools'))
            import kr_flow
            for mk in ('KOSPI', 'KOSDAQ'):
                r = kr_flow.investor_day(mk, asof.replace('-', ''))
                if r and r.get('date') == asof:
                    out[mk] = dict(r, src='naver:live')
        except Exception as e:
            warn.append(f'수급 직접 읽기 실패: {type(e).__name__}')
    for mk in ('KOSPI', 'KOSDAQ'):
        if mk in out:
            continue
        rows = (_j('results/kr_flow.json').get('investor') or {}).get(mk) or []
        r = next((x for x in reversed(rows) if x.get('date') == asof), None)
        if r:
            out[mk] = dict(r, src='kr_flow.json')
        else:
            warn.append(f'{mk} 수급에 {asof} 행이 없다')
    if any(v.get('prov') for v in out.values()):
        warn.append('수급이 장중 잠정치다 — 마감 뒤 다시 만들어야 확정이 된다')
    #  합계는 여기서 한 번만 더한다. 화면마다 더하면 화면마다 다른 값이 나온다.
    if len(out) == 2:
        out['합계'] = {k: (None if any(out[m].get(k) is None for m in ('KOSPI', 'KOSDAQ'))
                         else sum(out[m][k] for m in ('KOSPI', 'KOSDAQ')))
                     for k in ('개인', '외국인', '기관', '기타')}
        out['합계']['date'] = asof
    return out


def _breadth(ik: dict, warn: list) -> dict:
    """시장 폭 — **분모는 전 종목 하나, 보합은 보합으로 센다.**

    ⚠️ 2026-12-16 #5 — 하락 비율을 `100 - 상승%` 로 빼던 자리가 있었다
    (market_narrate.breadth). 그러면 **보합이 통째로 하락에 들어간다**:
    상승 445 · 하락 800 · 보합 46 · 전체 1,291 에서
      올바른 값   상승 34.5% · 하락 62.0% · 보합 3.6%  (합 100)
      빼서 만든 값 상승 34%  · 하락 66%              (보합 46종이 하락으로 둔갑)
    화면에서는 34% 와 64% 가 나란히 떠 둘을 더하면 98 이 됐다.
    세 비율을 **여기서 한 번만** 내고, 더해서 만들지 않는다.
    """
    b = ik.get('breadth_all') or {}
    up, dn, fl = b.get('up'), b.get('down'), b.get('flat')
    if up is None or dn is None:
        warn.append('시장 폭 재료가 비어 있다')
        return {}
    fl = fl or 0
    uni = ik.get('universe') or (up + dn + fl)
    if up + dn + fl != uni:
        #  개수와 분모가 다른 집합이면 비율이 100 을 넘는다(2026-12-17: 101.4%).
        #  틀린 비율을 봉인하느니 개수의 합을 분모로 삼는다 — 경고는 남긴다.
        warn.append(f'시장 폭 합({up + dn + fl})이 전체({uni})와 다르다 — 합을 분모로 쓴다')
        uni = up + dn + fl
    p = lambda v: _r(v / uni * 100, 1) if uni else None
    return dict(up=up, down=dn, flat=fl, universe=uni,
                up_pct=p(up), down_pct=p(dn), flat_pct=p(fl),
                basis=ik.get('basis'), asof=ik.get('asof'), since=ik.get('since'),
                denom='universe', denom_txt=f'{uni:,}종 전체(보합 포함)')


def _hilo(ik: dict, perf: dict, warn: list) -> dict:
    """52주 신고가 — **일간과 주간은 다른 질문이다.** 이름으로 갈라 놓는다.

    2026-12-16 #3 — 쇼츠 2컷은 '주간 신고가 28', 5컷은 '52주 신고가 9' 였다. 둘 다
    '신고가' 라 같은 것의 다른 값으로 보였는데, 사실은
      · 일간(daily)  = **오늘 장중 고가가 52주 최고가에 닿은 종목**(market_report.kr_movers)
      · 주간(weekly) = **그 주 고가가 직전 52주 고가를 넘은 종목 수**(perf_run 주봉)
    세는 대상도 기간도 다르다. 라벨에 그렇게 적는다.
    """
    nh, nl = ik.get('new_high_52w') or {}, ik.get('new_low_52w') or {}
    daily = dict(n=nh.get('n'), n_intraday=nh.get('n_intraday'), n_reversed=nh.get('n_reversed'),
                 low_n=nl.get('n'), universe=nh.get('universe'),
                 asof=ik.get('asof'), top=nh.get('top') or [],
                 reversed_top=nh.get('reversed_top') or [],
                 label='오늘 종가 52주 신고가',
                 rule='오늘 종가가 52주 최고가 이상인 종목(n). 장중 고가만 닿고 종가가 '
                      '밀린 종목은 신고가로 세지 않고 n_reversed 로 따로 적는다')
    #  주간 — perf_latest 의 nh/nl 을 주차별로 센다. dashboard._hilo_weekly 와 같은 계산.
    cnt: dict = {}
    for x in (perf or {}).get('stocks') or []:
        if x.get('market') != 'KR':
            continue
        for d in x.get('nh') or []:
            cnt.setdefault(d[0] if isinstance(d, (list, tuple)) else d, [0, 0])[0] += 1
        for d in x.get('nl') or []:
            cnt.setdefault(d[0] if isinstance(d, (list, tuple)) else d, [0, 0])[1] += 1
    weekly = {}
    if cnt:
        perf_date = str((perf or {}).get('date') or '')[:10]
        weeks = sorted(cnt)
        #  ⚠️ 주 라벨은 그 주의 **금요일**이다. 진행 중인 주는 그게 미래 날짜라
        #  '2026-12-18 주 신고가 28종' 처럼 아직 오지 않은 날짜를 확정인 양 찍는다.
        #  확정된 마지막 주 = perf 날짜 **이전**의 금요일.
        done = last_friday(perf_date) if perf_date else None
        last = weeks[-1]
        prog = bool(done and last > done)
        wk = last if not prog else (done if done in cnt else None)
        weekly = dict(week=wk, nh=(cnt.get(wk) or [None, None])[0], nl=(cnt.get(wk) or [None, None])[1],
                      asof=perf_date, label='주간 52주 신고가(주봉 확정)',
                      rule='그 주 고가 > 직전 52주 고가. 라벨은 그 주 금요일 날짜',
                      in_progress_week=last if prog else None,
                      in_progress=dict(week=last, nh=cnt[last][0], nl=cnt[last][1]) if prog else None,
                      series=[(w, cnt[w][0], cnt[w][1]) for w in weeks if not (prog and w == last)][-26:])
        if prog:
            warn.append(f'주간 신고가: {last} 주는 아직 진행 중 — 확정은 {wk}')
    else:
        warn.append('주간 신고가 재료(perf_latest)가 비어 있다')
    return dict(daily=daily, weekly=weekly)


def _basis(warn: list) -> dict:
    """규칙 판정 기준일 — 계획표가 **어느 날 종가**로 만들어졌나, 그 날이 **무슨 요일**인가.

    ⚠️ 2026-12-16 #4 — 쇼츠 6컷이 '2026-12-14 금요일 종가 확정' 이라고 나갔다. 12-14 는
    **월요일**이다. 라벨이 '금요일' 을 글자 그대로 박아 놓고, 실제 요일은 보지 않았다.
    규칙이 금요일 종가로 판정하는 건 맞지만, **계획표가 늘 금요일 종가로 만들어지지는
    않는다**(이번엔 12-15 화요일에 12-14 월요일 종가로 만들어졌다). 요일을 여기서 읽어
    넘기고, 금요일이 아니면 `is_friday=False` 로 알린다 — 화면은 그때 '금요일' 이라고
    쓰지 않는다.
    """
    plan = _j('live/plan_public.json') or _j('live/plan_latest.json')
    pb = plan.get('price_basis') or plan.get('made')
    out = dict(price_basis=pb, price_basis_dow=dow(pb), made=plan.get('made'),
               made_dow=dow(plan.get('made')), last_friday=last_friday(pb) if pb else last_friday(),   # 12-20 기준일 직전 금요일(오늘 기준이면 기준일보다 뒤 날짜가 나왔다)
               is_friday=(dow(pb) == '금'))
    if pb and not out['is_friday']:
        warn.append(f"계획표 기준일 {pb}({out['price_basis_dow']})이 금요일이 아니다 "
                    f"— 직전 금요일은 {out['last_friday']}")
    if not pb:
        warn.append('계획표에 기준일(price_basis)이 없다')
    return out


# ─────────────────────────────── 조립 ───────────────────────────────

def build(fetch_flow: bool = True, now=None) -> dict:
    """산출물을 모아 스냅샷 한 벌로. 원천 수집은 수급 한 자리뿐."""
    now = now or datetime.now(KST)
    mr = _j('results/market_report.json')
    f = ((mr.get('latest_kr') or {}).get('facts')) or {}
    #  ⚠️ 2026-12-17 — 재료는 **internals_kr** 다. stocks.KR 을 먼저 집으면
    #  breadth_all 은 전 종목(2,653종) 개수인데 universe 는 시총 1,000억+ 필터
    #  (1,303종)라 up_pct 가 101.4% 로 봉인되고, new_high_52w 가 없어 hilo 일간이
    #  통째로 비었다. internals_kr 은 개수·분모·신고가가 한 집합(시총 1,000억+)이다.
    ik = f.get('internals_kr') or (f.get('stocks') or {}).get('KR') or {}
    warn: list = []

    ix = _indices(f, warn, fetch=fetch_flow)
    asof = next((v.get('date') for v in ix.values() if v.get('date')), None) or ik.get('asof') \
        or str(now.date())
    sealed = bool(asof < str(now.date()) or (now.hour, now.minute) >= CLOSE_HM)
    if not sealed:
        warn.append(f'마감 전({now:%H:%M} KST)에 만든 스냅샷 — 잠정치다')

    #  ⚠️ 2026-12-16 — 지수는 여기서 직접 세지만 **시장 폭·52주 신고가는 저장된 한국
    #  리포트**에서 온다. 그 리포트가 어제 것이면 한 스냅샷 안에서 **지수는 오늘, 폭은
    #  어제**가 된다 — 사용자가 짚은 사고가 바로 이 꼴이었다. 조용히 섞지 말고 적는다.
    ik_asof = str(ik.get('asof') or '')[:10]
    if ik_asof and ik_asof != asof:
        warn.append(f'시장 폭·52주 신고가는 {ik_asof} 자료다 — 지수({asof})보다 묵었다. '
                    f'한국 시황 리포트(market_report.py kr)가 아직 안 돌았다')
    elif not ik_asof:
        warn.append('시장 폭·52주 신고가 재료가 비어 있다')
    #  옛 리포트에는 종가/장중 구분(n_intraday)이 없다 — 그 수를 '종가 신고가' 로 읽으면
    #  12-16 처럼 급락주가 섞인 수가 그대로 나간다. 모르면 모른다고 적는다.
    nh_old = bool((ik.get('new_high_52w') or {}).get('n') is not None
                  and (ik.get('new_high_52w') or {}).get('n_intraday') is None)
    if nh_old:
        warn.append('52주 신고가가 옛 형식이다(종가/장중 구분 없음) — 한국 리포트를 다시 돌릴 것')

    snap = dict(version=VERSION, asof=asof, sealed=sealed,
                built_at=now.strftime('%Y-%m-%d %H:%M KST'),
                internals_asof=ik_asof or None, internals_stale=bool(ik_asof and ik_asof != asof),
                indices=ix, flow=_flow(asof, warn, fetch=fetch_flow),
                breadth=_breadth(ik, warn), hilo=_hilo(ik, _j('results/perf_latest.json'), warn),
                basis=_basis(warn))
    if nh_old:
        snap['hilo']['daily']['label'] = '오늘 52주 신고가(종가/장중 구분 없는 옛 형식)'
    snap['warnings'] = warn
    return snap


def save(snap: dict | None = None, path: str = OUT) -> dict:
    snap = snap or build()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fp:
        json.dump(snap, fp, ensure_ascii=False, indent=1)
    return snap


def load(path: str = OUT) -> dict:
    """화면·쇼츠가 부르는 쪽. 없으면 빈 dict — 부르는 쪽은 옛 경로로 떨어진다."""
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return {}


if __name__ == '__main__':
    s = save()
    print(f"asof {s['asof']} · 확정 {s['sealed']} · {s['built_at']}")
    for nm, v in (s.get('indices') or {}).items():
        print(f"  {nm} {v.get('close')} ({v.get('d1')}%) ← 전일 {v.get('prev_date')} {v.get('prev_close')}")
    fl = (s.get('flow') or {}).get('KOSPI') or {}
    print(f"  수급 코스피 외국인 {fl.get('외국인')} · 기관 {fl.get('기관')} · 기타(잔차) {fl.get('기타')}"
          f" · 출처 {fl.get('src')} · 잠정 {fl.get('prov')}")
    b = s.get('breadth') or {}
    print(f"  시장 폭 상승 {b.get('up_pct')}% · 하락 {b.get('down_pct')}% · 보합 {b.get('flat_pct')}% / {b.get('denom_txt')}")
    h = s.get('hilo') or {}
    print(f"  신고가 일간 {h.get('daily', {}).get('n')}종 · 주간 {h.get('weekly', {}).get('week')} "
          f"{h.get('weekly', {}).get('nh')}종 (진행 중 {h.get('weekly', {}).get('in_progress')})")
    print(f"  기준일 {s['basis'].get('price_basis')}({s['basis'].get('price_basis_dow')}) "
          f"· 금요일? {s['basis'].get('is_friday')} · 직전 금요일 {s['basis'].get('last_friday')}")
    for w in s['warnings']:
        print('  ⚠️', w)
