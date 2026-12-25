# -*- coding: utf-8 -*-
"""실사이트 값 검증 (2026-12-21) — **배포된 사이트가 화면에 그린 숫자**를 거래소 원자료와 직접 맞춘다.

왜 만들었나
  12-21 아침, 저장소·Supabase 의 계획표는 12-18 주봉(신규 매수 가능)인데 폰 화면은 12-11 주봉(부분 허용)이었다.
  서버 메모리에 옛 계획표가 붙어 있었다(live_data._MEM). 그때까지의 검증(테스트·정답 점검·keepalive)은
  '파일'과 '예외 박스'만 봤고 **돌고 있는 서버가 보여 주는 값**은 아무도 안 봤다.

무엇을 하나
  ① 실제 사이트(Cloud)를 브라우저로 열어 종합 탭 글자를 읽는다(keepalive 와 같은 방식).
  ② 정답은 **우리 파일이 아니라 지금 거래소 원자료를 두 곳에서 직접** 받는다(네이버 일봉 · 야후 차트).
     두 출처끼리 먼저 맞아야(0.3%) 정답으로 쓴다 — 우리 파이프라인과 같은 코드를 거치지 않는다.
  ③ 화면 ↔ 정답: 주봉 기준 주 · 판정 문구 · 코스피/코스닥 주봉 종가·5주선 · 일간 종가 · 52주 고점 대비.
  ④ **카나리**: 매번 일부러 틀린 화면 값(종가 +5%, 주 −7일)을 비교기에 넣어 '불일치'가 나오는지 본다.
     안 나오면 점검기 고장 → 실패. 조용함이 '문제없음'이 아니라 '점검기 죽음'일 수 있어서.
  ⑤ **구글 로그인**(2026-12-23): 로그인 단추를 실제로 눌러 구글 계정 입력 화면이 뜨는지, 로그인 뒤 돌아올 주소가
     지금 사이트 주소인지 본다. 12-22 사이트 주소를 바꾼 뒤 로그인이 막혔는데 화면 숫자 점검은 계속 통과였다.
     계정 정보는 넣지 않는다 — 구글의 계정 입력 화면까지만 간다.
  읽지 못한 칸은 통과가 아니라 **실패**다.

결과: results/site_check.json (워크플로가 app-health 브랜치로) · 실패면 exit 1 → 텔레그램.
실행: python tools/site_check.py [URL]   ·  비교기만: python tools/site_check.py --selftest
"""
import datetime as dt
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, urlsplit

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'results', 'site_check.json')
URL = 'https://stockstudian.streamlit.app/'
KST = 'Asia/Seoul'
TOL_CLOSE = 0.05    # % — 화면 종가 vs 원자료(소수 둘째 자리 반올림만 허용 · 12-18 장중값 5,160.40 vs 종가 5,150.48 = 0.19% 를 잡아야 한다)
TOL_MA = 0.1        # % — 5주선(평균이라 반올림 차)
TOL_DD = 1.0        # %p — 52주 고점 대비
SRC_AGREE = 0.1     # % — 두 출처가 이만큼 안에서 같아야 정답으로 쓴다
IDX = {'코스피': ('KOSPI', '%5EKS11'), '코스닥': ('KOSDAQ', '%5EKQ11')}


# ── 정답: 거래소 원자료 두 곳 ───────────────────────────────────────────
def _naver(sym: str) -> pd.Series:
    import requests
    r = requests.get('https://fchart.stock.naver.com/sise.nhn',
                     params={'symbol': sym, 'timeframe': 'day', 'count': 400, 'requestType': 0},
                     headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
    r.raise_for_status()
    return parse_naver(r.text)


def parse_naver(xml: str) -> pd.Series:
    rows = []
    for it in ET.fromstring(xml).iter('item'):
        f = (it.get('data') or '').split('|')
        if len(f) >= 5 and f[4] not in ('', 'null'):
            rows.append((pd.Timestamp(f[0]), float(f[4])))
    return pd.Series(dict(rows)).sort_index()


def _yahoo(code: str) -> pd.Series:
    import requests
    r = requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{code}',
                     params={'range': '2y', 'interval': '1d'}, headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
    r.raise_for_status()
    return parse_yahoo(r.json())


def parse_yahoo(j: dict) -> pd.Series:
    res = j['chart']['result'][0]
    ts = pd.to_datetime(res['timestamp'], unit='s', utc=True).tz_convert(KST).tz_localize(None).normalize()
    c = res['indicators']['quote'][0]['close']
    s = pd.Series(c, index=ts, dtype=float).dropna()
    return s[~s.index.duplicated(keep='last')].sort_index()


def truth(now: pd.Timestamp, fetch=None) -> dict:
    """{'코스피': {'daily': Series, 'src': ..., 'agree': ...}} — 두 출처 교차 확인 뒤 네이버 일봉을 쓴다.
    장중이면 오늘 칸은 뺀다(종가가 아니다)."""
    fetch = fetch or {'naver': _naver, 'yahoo': _yahoo}
    out = {}
    for lab, (nsym, ycode) in IDX.items():
        got, errs = {}, []
        for name, fn in fetch.items():
            try:
                got[name] = fn(nsym if name == 'naver' else ycode)
            except Exception as e:
                errs.append(f'{name}: {type(e).__name__} {str(e)[:60]}')
        if not got:
            out[lab] = {'error': '; '.join(errs)}
            continue
        # 장중이면 오늘 칸은 두 출처 모두에서 뺀다 — 장중 값은 조회 시각마다 달라 교차 비교가 거짓 실패한다(12-21 15:17 0.24%).
        if (now.hour, now.minute) < (15, 45):
            got = {k: v.drop(now.normalize()) if now.normalize() in v.index else v for k, v in got.items()}
        base = got.get('naver') if 'naver' in got else next(iter(got.values()))
        agree = None
        if len(got) == 2:
            a, b = got['naver'], got['yahoo']
            common = a.index.intersection(b.index)[-20:]
            if len(common):
                agree = round(float(((a[common] / b[common] - 1).abs() * 100).max()), 3)
        out[lab] = {'daily': base, 'src': '+'.join(got), 'agree_max_pct': agree, 'errors': errs}
    return out


# ── 화면 읽기 ──────────────────────────────────────────────────────────
_N = r'([\d,]+(?:\.\d+)?)'


def _f(x):
    return float(x.replace(',', '')) if x else None


def buy_paused() -> bool:
    """주문 봇이 매수를 멈췄나(live/v19_pause.json) — 화면 문구가 봇 상태와 같은지 비교하는 기준."""
    try:
        d = json.load(open(os.path.join(ROOT, 'live', 'v19_pause.json'), encoding='utf-8'))
        return d.get('paused') is not False
    except FileNotFoundError:
        return False
    except Exception:
        return True


def parse_screen(txt: str) -> dict:
    s = {}
    m = re.search(r'이번 주 시장 신호[^\n]*?(\d{4}-\d{2}-\d{2}) 주봉 기준', txt)
    s['week'] = m.group(1) if m else None
    i = txt.find('주봉 기준')                       # 상단 상태줄이 아니라 종합 카드의 판정 문구
    m = re.search(r'(자동매매 매수 중지|신규 매수 가능|부분 허용|신규 매수 중지)[^\n]*(?:\n+[^\n]+)?', txt[i:] if i >= 0 else txt)
    s['head'] = re.sub(r'\s*\n+\s*', ' — ', m.group(0).strip()) if m else None
    s['rows'], s['now'] = {}, {}
    for lab in IDX:                               # 2026-12-22 두 칸: '코스피 5,173.41 / 이번 주 5주선보다 +0.8% / 확정 12-18 주봉 5,150.48 · 5주선 … (위)'
        m = re.search(lab + r'\s+' + _N + r'\s*\n(?:\s*이번 주 5주선보다[^\n]*\n+)?\s*(?:확정|진행 중) [\d-]+ 주봉 ' + _N + r' · 5주선 ' + _N + r' \((위|아래)\)', txt)
        if m:
            s['now'][lab] = _f(m.group(1))
            s['rows'][lab] = {'close': _f(m.group(2)), 'ma': _f(m.group(3)), 'above': m.group(4) == '위'}
    s['cards'] = {}
    for lab in IDX:
        m = re.search(lab + r' [↗↘→]?\s*\n\s*' + _N + r'\s*\n[^\n]*\n[^\n]*\n\s*고점 (-?[\d.]+)%', txt)
        if m:
            s['cards'][lab] = {'close': _f(m.group(1)), 'dd': float(m.group(2))}
    m = re.search(r'한국 (\d{2}-\d{2}) · 미국 \d{2}-\d{2} 종가 기준', txt)
    s['kr_date'] = m.group(1) if m else None
    m = re.search(r'상승 ([\d,]+) · 보합 [\d,]+ · 하락 ([\d,]+)', txt)   # 한국·전체·일간(기본 화면)
    s['updn'] = [int(x.replace(',', '')) for x in m.groups()] if m else None
    return s


# ── 비교 ───────────────────────────────────────────────────────────────
def _fri(t: pd.Timestamp) -> pd.Timestamp:
    return (t - pd.Timedelta(days=(t.weekday() - 4) % 7)).normalize()


def allowed_weeks(now: pd.Timestamp) -> list:
    """화면 주봉 기준 주(W-FRI 라벨)로 허용되는 값. 계획표는 토 18:23 KST 에 나온다(+지연 여유 4시간30분).
    금 15:30 전 → 지난주 확정이 맞다. 금 15:30 ~ 토 23:00 → 계획표가 아직 옛것일 수 있어 두 주 다 허용."""
    f = _fri(now)
    if now < f + pd.Timedelta(hours=15, minutes=30):
        f = f - pd.Timedelta(days=7)
    if now < f + pd.Timedelta(days=1, hours=23):
        return [f, f - pd.Timedelta(days=7)]
    return [f]


def _pct(a, b):
    return abs(a / b - 1) * 100


def compare(screen: dict, tr: dict, now: pd.Timestamp) -> list:
    """[(항목, ok, 설명)] — 화면에서 못 읽은 칸은 실패."""
    res = []
    add = lambda k, ok, why: res.append({'item': k, 'ok': bool(ok), 'why': why})   # noqa: E731
    wk = screen.get('week')
    if not wk:
        add('주봉 기준 주', False, '화면에서 못 읽음')
        return res
    wlab = _fri(pd.Timestamp(wk))
    al = allowed_weeks(now)
    add('주봉 기준 주', wlab in al, f"화면 {wk} · 허용 {', '.join(str(x.date()) for x in al)}")
    flags = {}
    for lab in IDX:
        t, row = tr.get(lab) or {}, (screen.get('rows') or {}).get(lab)
        if 'daily' not in t:
            add(f'{lab} 원자료', False, t.get('error') or '원자료 없음')
            continue
        if t.get('agree_max_pct') is not None and t['agree_max_pct'] > SRC_AGREE:
            add(f'{lab} 출처 교차', False, f"네이버·야후 최근 20일 최대 차 {t['agree_max_pct']}%")
        w = t['daily'].resample('W-FRI').last().dropna()
        ma = w.rolling(5).mean()
        if not row:
            add(f'{lab} 주봉 줄', False, '화면에서 못 읽음')
            continue
        if wlab not in w.index:
            add(f'{lab} 주봉', False, f'원자료에 {wlab.date()} 주가 없음')
            continue
        tc, tm = float(w[wlab]), float(ma[wlab])
        flags[lab] = tc > tm
        add(f'{lab} 주봉 종가', _pct(row['close'], tc) <= TOL_CLOSE, f"화면 {row['close']:,.2f} · 원자료 {tc:,.2f}")
        add(f'{lab} 5주선', _pct(row['ma'], tm) <= TOL_MA, f"화면 {row['ma']:,.2f} · 원자료 {tm:,.2f}")
        add(f'{lab} 위/아래', row['above'] == (tc > tm), f"화면 {'위' if row['above'] else '아래'} · 원자료 {'위' if tc > tm else '아래'}")
        card = (screen.get('cards') or {}).get(lab)
        d = t['daily']
        if not card:
            add(f'{lab} 지수 카드', False, '화면에서 못 읽음')
        else:
            last2 = [float(x) for x in d.iloc[-2:]]
            add(f'{lab} 일간 종가', min(_pct(card['close'], x) for x in last2) <= TOL_CLOSE,
                f"화면 {card['close']:,.2f} · 원자료 최근 {d.index[-1].date()} {last2[-1]:,.2f}")
            nw = (screen.get('now') or {}).get(lab)      # 신호 카드의 큰 숫자 — 같은 화면의 지수 카드와도 같아야 한다
            add(f'{lab} 신호 카드 일간 종가', nw is not None and min(_pct(nw, x) for x in last2) <= TOL_CLOSE and _pct(nw, card['close']) <= TOL_CLOSE,
                f"화면 {nw if nw is None else format(nw, ',.2f')} · 지수 카드 {card['close']:,.2f} · 원자료 {last2[-1]:,.2f}")
            dd = (float(d.iloc[-1]) / float(d.iloc[-252:].max()) - 1) * 100
            dd2 = (float(d.iloc[-2]) / float(d.iloc[-253:-1].max()) - 1) * 100
            add(f'{lab} 52주 고점 대비', min(abs(card['dd'] - dd), abs(card['dd'] - dd2)) <= TOL_DD,
                f"화면 {card['dd']:+.1f}% · 원자료 {dd:+.1f}%")
    if len(flags) == 2:
        n = sum(flags.values())
        exp = '자동매매 매수 중지' if buy_paused() else '신규 매수 가능' if n == 2 else '신규 매수 중지' if n == 0 else '부분 허용'
        h = screen.get('head') or ''
        add('판정 문구', h.startswith(exp), f"화면 '{h[:30]}' · 원자료 기준 '{exp}'")
    return res


def compare_updn(screen: dict, v: dict | None, kr_last: str | None) -> list:
    """상승·하락 종목 수 = 확정 종가 파일(Release price-panel)과 같은가. 확정판이 아직 그날 것이 아니면 비교하지 않는다(2026-12-22)."""
    name = '상승·하락 종목 수(확정 종가)'
    if not v:
        return [{'item': name, 'ok': False, 'why': '확정 종가 파일을 못 읽음'}]
    if kr_last and v['asof'] < kr_last:
        return [{'item': name, 'ok': True, 'why': f"{kr_last} 확정판 전 — 비교 안 함(파일 {v['asof']})"}]
    b, u = v['d1']['m']['breadth_all'], screen.get('updn')
    return [{'item': name, 'ok': u == [b['up'], b['down']], 'why': f"화면 {u} · 확정 {[b['up'], b['down']]}({v['asof']})"}]


IDX_KEYS = (('per', 'PER'), ('pbr', 'PBR'))


def parse_index(txt: str) -> dict:
    """지수 화면(?idx=KOSPI)의 밸류 카드 → {'per': 7.1, 'pbr': 1.27} (2026-12-23)."""
    out, i = {}, txt.find('밸류에이션')
    for k, lab in IDX_KEYS:
        m = re.search(rf'(?:^|\n)\s*{lab}\s+거래소 · [\d.]+\s*\n?\s*([\d.]+)배', txt[i:]) if i >= 0 else None
        out[k] = float(m.group(1)) if m else None
    return out


def compare_index(screen: dict, long: dict) -> list:
    """지수 화면의 코스피 PER·PBR = 거래소 자료(results/index_valuation_long.json)의 마지막 값인가."""
    res = []
    for k, lab in IDX_KEYS:
        t, s = float(long['indices']['코스피'][k][-1][1]), screen.get(k)
        res.append({'item': f'지수 화면 코스피 {lab}', 'ok': s is not None and abs(s - t) <= (.051 if k == 'per' else .0051),
                    'why': f'화면 {s} · 원자료 {t}'})
    return res


def canary_index(screen: dict, long: dict) -> list:
    """10% 틀린 값을 넣으면 잡는가."""
    r = compare_index({k: v * 1.1 if v else v for k, v in screen.items()}, long)
    return [x['item'] + ' +10%' for x in r if x['ok']]


# ── 구글 로그인 ────────────────────────────────────────────────────────
def parse_login(urls: list) -> dict:
    """로그인 단추를 누른 뒤 지나간 주소들 → {'callback': 앱이 구글에 보낸 복귀 주소, 'page': 마지막 구글 화면}.
    client_id·state 같은 나머지 값은 결과에 남기지 않는다(결과 파일은 공개 브랜치에 있다)."""
    out = {'callback': None, 'page': None}
    for u in urls:
        p = urlsplit(u)
        if p.hostname != 'accounts.google.com':
            continue
        if p.path.startswith('/o/oauth2/') and out['callback'] is None:
            out['callback'] = (parse_qs(p.query).get('redirect_uri') or [None])[0]
        out['page'] = p.path
    return out


def compare_login(login: dict, url: str) -> list:
    """kind='login' — 화면 숫자와 무관한 항목이라 방문자용 '숫자 확인 중' 표시에서는 뺀다(dashboard._site_check_word)."""
    want = url.rstrip('/') + '/oauth2callback'
    cb, page = login.get('callback'), login.get('page') or ''
    why = login.get('error') or ''
    if '/oauth/error' in page:
        why = '구글이 거부함 — 구글 콘솔의 승인된 리디렉션 URI 와 클라이언트를 확인'
    return [{'item': '구글 로그인 복귀 주소', 'kind': 'login', 'ok': cb == want, 'why': f"앱이 보낸 주소 {cb} · 사이트 {want}"},
            {'item': '구글 로그인 화면', 'kind': 'login', 'ok': '/signin/identifier' in page, 'why': why or f"구글 화면 {page or '못 읽음'}"}]


def canary_login(url: str) -> list:
    """12-23 에 실제로 난 두 고장(옛 주소로 복귀 · 구글이 거부)을 넣으면 잡는가."""
    a = compare_login({'callback': 'https://old-address.streamlit.app/oauth2callback', 'page': '/v3/signin/identifier'}, url)
    b = compare_login({'callback': url.rstrip('/') + '/oauth2callback', 'page': '/signin/oauth/error'}, url)
    return (['로그인 옛 주소'] if a[0]['ok'] else []) + (['로그인 구글 거부'] if b[1]['ok'] else [])


async def _read_login(b, url: str) -> dict:
    """새 창에서 화면 오른쪽 위 로그인 단추를 누른다. 계정 입력 화면이 뜨면 멈춘다."""
    ctx = await b.new_context(viewport={'width': 1400, 'height': 1000}, locale='ko-KR')
    urls = []
    try:
        pg = await ctx.new_page()
        pg.on('request', lambda r: urls.append(r.url) if r.is_navigation_request() and r.frame == pg.main_frame else None)
        await pg.goto(url.rstrip('/') + '/~/+/', timeout=120000)
        await pg.get_by_role('button', name='구글로 로그인').first.click(timeout=120000)
        await pg.wait_for_url(re.compile(r'^https://accounts\.google\.com/.*(/signin/identifier|/oauth/error)'), timeout=60000)
        return parse_login(urls + [pg.url])
    except Exception as e:
        return dict(parse_login(urls), error=f'{type(e).__name__}: {str(e).splitlines()[0][:120]}')
    finally:
        await ctx.close()


def parse_eight(txt: str) -> dict:
    """종목 화면(?sym=005930) 8칸 아래 줄 '1년 비교 주가: 2025-12-26 46,350원 → 2026-12-23 153,500원' (2026-12-23)."""
    m = re.search(r'1년 비교 주가: (\d{4}-\d\d-\d\d) ([\d,]+)원 → (\d{4}-\d\d-\d\d) ([\d,]+)원', txt or '')
    return {'d0': m[1], 'p0': _f(m[2].replace(',', '')), 'd1': m[3], 'p1': _f(m[4].replace(',', ''))} if m else {}


def compare_eight(screen: dict, px: pd.Series) -> list:
    """8칸이 쓴 1년 전·지금 주가 = 야후 일봉의 그 날짜 정규장 종가인가(0.3%). 네이버 일봉은 정규장 뒤 거래까지 들어가 1% 안팎 다르다(2026-12-23 실측 180,800 vs 182,300). 1년 전 값은 주봉이라 그 주 마지막 거래일. 장중이면 지금 값은 5%까지."""
    def ref(d):
        s = px[(px.index <= pd.Timestamp(d)) & (px.index > pd.Timestamp(d) - pd.Timedelta(days=7))]
        return float(s.iloc[-1]) if len(s) else None
    res = []
    for k, lab, tol in (('0', '1년 전 주가', .3), ('1', '지금 주가', .3 if screen.get('d1') and pd.Timestamp(screen['d1']) < px.index[-1] else 5)):
        s, t = screen.get('p' + k), ref(screen['d' + k]) if screen else None
        res.append({'item': f'종목 화면 8칸 삼성전자 {lab}', 'ok': bool(s and t and abs(s / t - 1) * 100 <= tol), 'why': f"화면 {s} · 야후 {t} ({screen.get('d' + k)})"})
    return res


def canary_eight(screen: dict, px: pd.Series) -> list:
    """10% 틀린 값을 넣으면 잡는가."""
    if not screen:
        return []
    return [x['item'] + ' +10%' for x in compare_eight(dict(screen, p0=screen['p0'] * 1.1, p1=screen['p1'] * 1.1), px) if x['ok']]


def canary(screen: dict, tr: dict, now: pd.Timestamp) -> list:
    """일부러 틀린 화면을 넣어 비교기가 잡는지. 잡지 못한 변조 목록(비어 있어야 정상)."""
    import copy
    missed = []
    tests = []
    s1 = copy.deepcopy(screen)
    for r in (s1.get('rows') or {}).values():
        r['close'] *= 1.05
    tests.append(('주봉 종가 +5%', s1, '주봉 종가'))
    s2 = copy.deepcopy(screen)
    if s2.get('week'):
        s2['week'] = str((pd.Timestamp(s2['week']) - pd.Timedelta(days=21)).date())
    tests.append(('주 −21일', s2, '주봉 기준 주'))
    s3 = copy.deepcopy(screen)
    for c in (s3.get('cards') or {}).values():
        c['dd'] += 12
    tests.append(('고점 대비 +12%p', s3, '52주 고점 대비'))
    s4 = copy.deepcopy(screen)
    s4['now'] = {k: v * 1.05 for k, v in (s4.get('now') or {}).items()}
    tests.append(('신호 카드 일간 종가 +5%', s4, '신호 카드 일간 종가'))
    for name, s, key in tests:
        r = compare(s, tr, now)
        if not any((key in x['item']) and not x['ok'] for x in r):
            missed.append(name)
    return missed


# ── 실행 ───────────────────────────────────────────────────────────────
def screen_ready(txt: str) -> bool:
    """점검할 칸이 화면에 다 나왔나(값이 맞는지는 compare 가 본다)."""
    s = parse_screen(txt)
    return bool(s['week'] and s['head'] and s['updn'] and all(k in s[g] for g in ('rows', 'now', 'cards') for k in IDX))


async def _read_main(pg, limit: int = 180) -> tuple[str, float]:
    """첫 화면 글자. **점검할 칸이 다 나오고 로딩 표시도 없을 때** 읽는다.
    2026-12-24: 전에는 로딩 표시가 없으면 다 그린 것으로 봤다. 서버가 식어 있으면 첫 화면이 35초쯤 걸리는데 접속 직후에는
    그 표시도 아직 없어서, 빈 화면을 읽고 '못 읽음'으로 실패했다. limit 초까지 안 나오면 있는 그대로 돌려준다(→ 실패)."""
    import time
    t0 = time.monotonic()
    while True:
        await pg.wait_for_timeout(2000)
        busy = await pg.locator('[data-testid="stStatusWidget"]').count()
        txt = await pg.locator('[data-testid="stMain"], body').first.inner_text(timeout=20000)
        sec = time.monotonic() - t0
        if (not busy and screen_ready(txt)) or sec > limit:
            return txt, sec


def read_site(url: str) -> tuple[str, dict, str, dict, str]:
    import asyncio
    sys.path.insert(0, ROOT)          # build_info.py 는 저장소 루트에 있다
    import build_info

    async def go():
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            b = await p.chromium.launch()
            pg = await b.new_page(viewport={'width': 1400, 'height': 1000})
            await pg.goto(url, timeout=120000)
            await pg.wait_for_timeout(8000)
            btn = pg.get_by_role('button', name='Yes, get this app back up!')
            if await btn.count():
                await btn.first.click()
                await pg.wait_for_timeout(60000)
            await pg.goto(url.rstrip('/') + '/~/+/', timeout=120000)
            txt, sec = await _read_main(pg)
            print(f'  첫 화면 {len(txt):,}자 · {sec:.0f}초' + ('' if screen_ready(txt) else ' · 점검할 칸이 끝내 다 나오지 않음'))
            raw = await pg.locator('body').first.text_content(timeout=20000)
            idx = ''
            try:                                            # 지수 화면 — 여기서 실패해도 첫 화면 비교는 한다
                await pg.goto(url.rstrip('/') + '/~/+/?idx=KOSPI', timeout=120000)
                await pg.get_by_text('밸류에이션', exact=True).first.wait_for(timeout=90000)
                await pg.wait_for_timeout(2000)
                idx = await pg.locator('[data-testid="stMain"], body').first.inner_text(timeout=20000)
            except Exception as e:
                print('  지수 화면 읽기 실패:', type(e).__name__, str(e)[:120])
            eig = ''
            try:                                            # 종목 화면의 8칸 — 여기서 실패해도 나머지 비교는 한다
                await pg.goto(url.rstrip('/') + '/~/+/?sym=005930', timeout=120000)
                await pg.get_by_text('1년 비교 주가:').first.wait_for(timeout=300000)
                eig = await pg.locator('[data-testid="stMain"], body').first.inner_text(timeout=20000)
            except Exception as e:
                print('  종목 화면 8칸 읽기 실패:', type(e).__name__, str(e)[:120])
            login = await _read_login(b, url)
            if not all(r['ok'] for r in compare_login(login, url)):      # 일시 지연으로 울리지 않게 한 번 더
                print('  로그인 점검 다시 시도:', login)
                login = await _read_login(b, url)
            await b.close()
            return txt, build_info.parse_stamp(raw or ''), idx, login, eig
    return asyncio.run(go())


def main(argv):
    if '--selftest' in argv:
        return 0
    url = next((a for a in argv[1:] if a.startswith('http')), URL)
    now = pd.Timestamp.now(tz=KST).tz_localize(None)
    out = {'at': dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'), 'now_kst': str(now)[:16], 'url': url}
    try:
        txt, build, idx_txt, login, eig_txt = read_site(url)
        out['build'] = build
    except Exception as e:
        txt = idx_txt = eig_txt = ''
        out['read_error'] = f'{type(e).__name__}: {str(e)[:200]}'
    screen = parse_screen(txt)
    tr = truth(now)
    res = compare(screen, tr, now) if txt else [{'item': '사이트 읽기', 'ok': False, 'why': out.get('read_error', '')}]
    miss = canary(screen, tr, now) if txt else ['읽기 실패로 카나리 못 함']
    if txt:
        with open(os.path.join(ROOT, 'results/index_valuation_long.json'), encoding='utf-8') as f:
            long = json.load(f)
        si = parse_index(idx_txt)
        res += compare_index(si, long)
        miss += canary_index(si, long)
        res += compare_login(login, url)
        miss += canary_login(url)
        with open(os.path.join(ROOT, 'data/report_eight/_config.json'), encoding='utf-8') as f:
            on = json.load(f)
        if on['show'] and on['open']:                       # 설정에서 끄거나 접어 두면 화면에 글자가 없다
            se = parse_eight(eig_txt)
            try:
                px = _yahoo('005930.KS')
            except Exception as e:
                res.append({'item': '종목 화면 8칸 삼성전자', 'ok': False, 'why': f'야후 일봉 못 받음: {type(e).__name__}'})
            else:
                res += compare_eight(se, px)
                miss += canary_eight(se, px)
    if txt:
        try:
            import requests
            v = requests.get('https://github.com/pcy604/stock-dashboard/releases/download/price-panel/view_KR.json', timeout=20).json()
        except Exception:
            v = None
        d = (tr.get('코스피') or {}).get('daily')
        kr_last = str(d.index[-1].date()) if d is not None else None
        res += compare_updn(screen, v, kr_last)
        if v and v['asof'] >= (kr_last or '') and compare_updn(dict(screen, updn=[(screen.get('updn') or [0])[0] + 1, 0]), v, kr_last)[0]['ok']:
            miss.append('상승 종목 수 +1')
    res.append({'item': '카나리(점검기 자체)', 'ok': not miss, 'why': '일부러 틀린 값 모두 잡음' if not miss else f'못 잡음: {miss}'})
    out.update(screen={k: v for k, v in screen.items()}, results=res,
               sources={k: {'src': v.get('src'), 'agree_max_pct': v.get('agree_max_pct'), 'last': (str(v['daily'].index[-1].date()) if 'daily' in v else None)} for k, v in tr.items()},
               ok=all(r['ok'] for r in res))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in res:
        print(('✅' if r['ok'] else '❌'), r['item'], '—', r['why'])
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main(sys.argv))
