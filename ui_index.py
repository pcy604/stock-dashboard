"""지수 화면 (?idx=…) — 종합 '글로벌 마켓' 14칸이 여는 **그 지수 자체의** 차트·밸류에이션·구성 (2026-12-22 · 12-23 차니).

전에는 '코스피'를 누르면 KODEX 200 ETF 종목 분석이 열렸고, 비트코인·VIX·원/달러·달러인덱스·하이일드 스프레드는 링크가 없었다.
2026-12-23 — '지수/종목 분석' 탭 안에서 그린다. 자료는 부르는 쪽이 src 로 넘긴다(없는 지수는 '-', 추정하지 않는다)."""
import datetime as dt

import pandas as pd
import streamlit as st

import index_val as IV

VERSION = '2026-12-23a'

# 키 → (화면 이름 = ui_home._CARD_ORDER, 원천 코드, 대표 ETF, 색 중립 여부, 설명)
SPEC = {
    'SPX': ('S&P500', '^GSPC', 'SPY', False, '미국 대형주 500종 · 시총가중'),
    'NASDAQ': ('나스닥', '^IXIC', 'QQQ', False, '나스닥 종합 · 나스닥 상장 전 종목 · 시총가중'),
    'DOW': ('다우', '^DJI', 'DIA', False, '미국 대표주 30종 · 주가가중'),
    'KOSPI': ('코스피', '^KS11', '069500', False, '유가증권시장 전 종목 · 시총가중'),
    'KOSDAQ': ('코스닥', '^KQ11', '229200', False, '코스닥시장 전 종목 · 시총가중'),
    'SOX': ('필라델피아 반도체', '^SOX', 'SOXX', False, '미국 상장 반도체 30종'),
    'BTC': ('비트코인', 'BTC-USD', None, False, '달러 기준 · 24시간 거래(일봉 마감 09:00 KST)'),
    'VIX': ('VIX', '^VIX', None, True, 'S&P500 옵션 내재변동성(30일)'),
    'US10Y': ('미국 10년물(%)', '^TNX', 'IEF', True, '미국 국채 10년 수익률'),
    'USDKRW': ('원/달러', 'KRW=X', None, True, '1달러당 원'),
    'DXY': ('달러인덱스', 'DX-Y.NYB', None, True, '주요 6개 통화 대비 달러 가치'),
    'GOLD': ('금', 'GC=F', 'GLD', False, '금 선물 근월물 · 온스당 달러'),
    'WTI': ('WTI 유가', 'CL=F', 'USO', True, 'WTI 선물 근월물 · 배럴당 달러'),
    'HY': ('하이일드 스프레드', 'BAMLH0A0HYM2', None, True, '미국 투기등급 회사채와 국채의 금리 차(ICE BofA US High Yield OAS)'),
}
BY_NAME = {v[0]: k for k, v in SPEC.items()}
BARS = {'일봉': (None, [(50, '50일선'), (200, '200일선')]), '주봉': ('W-FRI', [(5, '5주선'), (40, '40주선')]),
        '월봉': ('ME', [(10, '10개월선')])}
UP, DOWN, MA_COL = '#15803D', '#DC2626', ['#2453C8', '#B45309']


def parse_chart(j: dict) -> tuple[pd.DataFrame, bool]:
    """Yahoo chart JSON → (일봉 OHLC, 마지막 봉이 진행 중인가). 날짜는 그 시장 현지 날짜."""
    r = j['chart']['result'][0]
    m, q = r.get('meta') or {}, r['indicators']['quote'][0]
    off = int(m.get('gmtoffset') or 0)
    ix = (pd.to_datetime(r['timestamp'], unit='s') + pd.Timedelta(seconds=off)).normalize()
    d = pd.DataFrame({k.title(): q[k] for k in ('open', 'high', 'low', 'close')}, index=ix).dropna(subset=['Close'])
    d = d[~d.index.duplicated(keep='last')].sort_index()
    for k in ('Open', 'High', 'Low'):
        d[k] = d[k].fillna(d['Close'])
    d['High'], d['Low'] = d[['Open', 'High', 'Close']].max(axis=1), d[['Open', 'Low', 'Close']].min(axis=1)
    reg = (m.get('currentTradingPeriod') or {}).get('regular') or {}
    start, end, seen = reg.get('start') or 0, reg.get('end'), m.get('regularMarketTime')
    live = bool(end and seen and start <= seen < end and len(d)      # 개장 전이면 seen 은 어제 마감 시각이다
                and (pd.Timestamp(seen + off, unit='s').normalize() == d.index[-1]))
    return d, live


def load(code: str) -> tuple[pd.DataFrame, bool]:
    """Yahoo 일봉 전체. 실패하면 예외(빈 결과를 캐시하지 않게)."""
    import requests
    err = None
    for h in ('query1', 'query2'):
        try:
            r = requests.get(f'https://{h}.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(code)}',
                             params=dict(period1=0, period2=int(dt.datetime.now().timestamp()) + 86400, interval='1d'),
                             headers={'User-Agent': 'Mozilla/5.0'}, timeout=12)
            r.raise_for_status()
            d, live = parse_chart(r.json())
            if len(d) > 30:
                return d, live
            err = RuntimeError(f'{len(d)}행')
        except Exception as e:
            err = e
    raise RuntimeError(f'{type(err).__name__}: {str(err)[:80]}')


@st.cache_data(ttl=1800, max_entries=16, show_spinner=False)
def _load(code: str, ver: str):
    return load(code)


def bars(d: pd.DataFrame, bar: str) -> pd.DataFrame:
    """일봉 → 주봉·월봉. 마지막 칸 이름은 달력 끝이 아니라 **실제 마지막 거래일**(아직 안 온 금요일을 쓰지 않는다)."""
    rule = BARS[bar][0]
    if not rule:
        return d
    w = d.resample(rule).agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna(subset=['Close'])
    if len(w) and w.index[-1] > d.index[-1]:
        w.index = w.index[:-1].append(pd.DatetimeIndex([d.index[-1]]))
    return w


def stats(d: pd.DataFrame, bp: bool = False) -> list[tuple]:
    """[(이름, 값, 단위)] — 등락률(%, 종가 기준). 스프레드는 bp 차이. 자료가 모자라면 None."""
    c = d['Close']
    last = float(c.iloc[-1])
    ch = lambda p: None if p is None else ((last - p) * 100 if bp else (last / p - 1) * 100)
    n = lambda k: float(c.iloc[-1 - k]) if len(c) > k else None
    y0 = c[c.index < pd.Timestamp(c.index[-1].year, 1, 1)]
    u = 'bp' if bp else '%'
    out = [('1일', ch(n(1)), u), ('5일', ch(n(5)), u), ('1개월', ch(n(21)), u), ('3개월', ch(n(63)), u),
           ('올해', ch(float(y0.iloc[-1]) if len(y0) else None), u), ('1년', ch(n(252)), u)]
    y = c.tail(252)                                         # 종가 기준 — 종합 카드·리포트의 '고점'과 같은 정의
    out.append(('52주 저점 대비', ch(float(y.min())), u) if bp else ('52주 고점 대비', ch(float(y.max())), u))
    ma = c.rolling(200).mean().iloc[-1]
    out.append(('200일선 대비', None if pd.isna(ma) else ch(float(ma)), u))
    return out


def figure(d: pd.DataFrame, bar: str, start, end, name: str, line: bool = False, log: bool = False):
    import plotly.graph_objects as go
    full = bars(d, bar)
    v = full[(full.index >= pd.Timestamp(start)) & (full.index <= pd.Timestamp(end))]
    fig = go.Figure()
    if line:
        fig.add_trace(go.Scatter(x=v.index, y=v['Close'], mode='lines', name=name, line=dict(color='#111827', width=1.6), showlegend=False))
    else:
        fig.add_trace(go.Candlestick(x=v.index, open=v['Open'], high=v['High'], low=v['Low'], close=v['Close'], name=name, showlegend=False,
                                     increasing_line_color=UP, increasing_fillcolor=UP, decreasing_line_color=DOWN, decreasing_fillcolor=DOWN))
    for (n, lab), col in zip(BARS[bar][1], MA_COL):
        s = full['Close'].rolling(n).mean().reindex(v.index)
        if s.notna().any():
            fig.add_trace(go.Scatter(x=v.index, y=s, mode='lines', name=lab, line=dict(color=col, width=1.6)))
    if bar == '일봉' and len(v) < 800:                      # 휴장일 빈칸 제거(주말)
        if not (v.index.dayofweek >= 5).any():
            fig.update_xaxes(rangebreaks=[dict(bounds=['sat', 'mon'])])
    fig.update_yaxes(type='log' if log else 'linear', side='right', tickformat=',', gridcolor='rgba(17,24,39,.07)')
    fig.update_xaxes(gridcolor='rgba(17,24,39,.05)')
    fig.update_layout(height=520, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=dict(color='#4B5563', size=12),
                      xaxis_rangeslider_visible=False, margin=dict(l=0, r=0, t=34, b=0), hovermode='x unified',
                      legend=dict(orientation='h', y=1.06, x=0))
    return fig


def _fmt(v, u, neutral) -> str:
    if v is None:
        return "<b class='z'>-</b>"
    c = 'z' if neutral or not v else ('p' if v > 0 else 'n')
    return f"<b class='{c}'>{v:+,.0f}bp</b>" if u == 'bp' else f"<b class='{c}'>{v:+,.1f}%</b>"


CARD_CSS = """<style>.hm-vs{display:grid;gap:8px;grid-template-columns:repeat(4,minmax(0,1fr));margin:4px 0 8px}
.hm-v{border:1px solid var(--line);border-radius:10px;background:var(--surface);padding:9px 12px;font-size:12px;color:var(--ink-3);line-height:1.5}
.hm-v b{display:block;font-size:21px;color:var(--ink);font-variant-numeric:tabular-nums;line-height:1.35}
.hm-v .tr{position:relative;height:5px;border-radius:3px;background:#E2E8F0;margin:7px 0 5px}
.hm-v .tr i{position:absolute;top:-3px;width:11px;height:11px;margin-left:-5px;border-radius:50%;background:#2453C8;border:2px solid #fff;box-sizing:border-box}
.hm-w{display:grid;grid-template-columns:minmax(0,132px) 1fr 48px;gap:8px;align-items:center;font-size:12.5px;padding:2.5px 0;color:var(--ink-2)}
.hm-w a{color:inherit;text-decoration:none;overflow-wrap:anywhere}.hm-w a:hover{text-decoration:underline}
.hm-w s{display:block;height:9px;border-radius:3px;background:#93B4F5}.hm-v .hm-w b{display:inline;font-size:12.5px;line-height:1.5;text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.hm-ud{display:flex;height:12px;border-radius:4px;overflow:hidden;margin:7px 0 4px}
@media(max-width:760px){.hm-vs{grid-template-columns:repeat(2,minmax(0,1fr))}.hm-v b{font-size:18px}}</style>"""
UNIT = {'per': ('PER', '배', 1), 'pbr': ('PBR', '배', 2), 'cape': ('CAPE', '배', 1), 'div': ('배당수익률', '%', 2)}
HAS = {'KOSPI': ('per', 'pbr', 'div'), 'KOSDAQ': ('per', 'pbr', 'div'), 'SPX': ('per', 'cape', 'pbr'), 'NASDAQ': ('per', 'pbr')}
MARKET = {'KOSPI': ('KR', '코스피'), 'KOSDAQ': ('KR', '코스닥'), 'SPX': ('US', 'S&P500'), 'NASDAQ': ('US', '나스닥')}


def _place(p) -> str:
    """백분위 → '낮은 쪽 7%' / '높은 쪽 12%' — 0 은 '가장 낮음'이 되게."""
    return f'낮은 쪽 {max(p, 1):.0f}%' if p <= 50 else f'높은 쪽 {max(100 - p, 1):.0f}%'


def _card(label, value, pct=None, note='') -> str:
    tr = f"<div class='tr'><i style='left:{min(max(pct, 1), 99):.0f}%'></i></div>" if pct is not None else ''
    return f"<div class='hm-v'>{label}<b>{value}</b>{tr}{note}</div>"


def valuations(key: str, src: dict) -> dict:
    """{지표: index_val.read 결과}. 배당은 거래소 자료(krx_extra)."""
    L, ix = src.get('long') or {}, src.get('ours') or {}
    ln, on = IV.NAMES[key]
    dv = ((src.get('krx') or {}).get('dividend') or {}).get(ln)
    return {k: IV.read({ln: {'div': dv}}, {}, ln, None, 'div') if k == 'div' else IV.read(L, ix, ln, on, k) for k in HAS[key]}


def price_place(d: pd.DataFrame) -> list[tuple]:
    """[(기간, 최저, 최고, 지금 위치 0~100)] — 종가 기준. 이력이 그 기간에 못 미치면 뺀다."""
    c, out = d['Close'], []
    for lab, yr in (('1년', 1), ('5년', 5), ('10년', 10)):
        t0 = c.index[-1] - pd.DateOffset(years=yr)
        if c.index[0] > t0 + pd.Timedelta(days=10):
            continue
        x = c[c.index >= t0]
        lo, hi = float(x.min()), float(x.max())
        if hi > lo:
            out.append((lab, lo, hi, (float(c.iloc[-1]) - lo) / (hi - lo) * 100))
    return out


def _valuation(key: str, home, src: dict) -> None:
    vs = valuations(key, src)
    cards = []
    for k, r in vs.items():
        lab, u, dg = UNIT[k]
        if r['cur'] is None:
            cards.append(_card(lab, '-', note='자료 없음'))
            continue
        basis = ('Shiller' if key == 'SPX' else '거래소') if r['official'] else '우리 합산'
        cards.append(_card(f"{lab} <span style='float:right'>{basis} · {r['asof']:%y.%m}</span>", f"{r['cur']:.{dg}f}{u}", r['pct'],
                           f"{r['since']}년 이후 {_place(r['pct'])} · 평균 {r['mean']:.{dg}f}{u}" if r['pct'] is not None else '과거 값은 없음(지금 상장 종목으로만 계산)'))
    fo = IV.ser(((src.get('krx') or {}).get('foreign') or {}).get({'KOSPI': 'KOSPI', 'KOSDAQ': 'KOSDAQ'}.get(key)))
    if len(fo):
        y = fo[fo.index <= fo.index[-1] - pd.DateOffset(years=1)]
        cards.append(_card(f"외국인 보유 비중 <span style='float:right'>{fo.index[-1]:%y.%m}</span>", f'{fo.iloc[-1]:.1f}%', float((fo <= fo.iloc[-1]).mean() * 100),
                           f'{fo.index[0].year}년 이후 {_place(float((fo <= fo.iloc[-1]).mean() * 100))}' + (f' · 1년 전보다 {fo.iloc[-1] - y.iloc[-1]:+.1f}%p' if len(y) else '')))
    home._html(home.CSS + CARD_CSS + f"<div class='hm'><div class='hm-sec'><b>밸류에이션</b></div><div class='hm-vs'>{''.join(cards)}</div></div>")
    opts = {UNIT[k][0]: k for k, r in vs.items() if r['pct'] is not None}
    if opts:
        c1, c2 = st.columns([1, 1.6])
        a = c1.segmented_control('지표', list(opts), default=list(opts)[0], key=f'idxv_{key}', label_visibility='collapsed') or list(opts)[0]
        y = c2.segmented_control('기간', ['10년', '30년', '전체'], default='전체', key=f'idxy_{key}', label_visibility='collapsed') or '전체'
        k, yr = opts[a], None if y == '전체' else int(y[:2])
        ln, on = IV.NAMES[key]
        dv = ((src.get('krx') or {}).get('dividend') or {}).get(ln)
        r = IV.read({ln: {'div': dv}}, {}, ln, None, 'div', yr) if k == 'div' else IV.read(src.get('long') or {}, src.get('ours') or {}, ln, on, k, yr)
        if r['pct'] is not None:
            st.plotly_chart(IV.figure(r, 260, UNIT[k][1], UNIT[k][2]), use_container_width=True, config={'displayModeBar': False}, key=f'idxvf_{key}')
    st.caption({'SPX': '출처: Shiller 월별 자료(PER = 지수 ÷ 최근 12개월 이익 · CAPE = 지수 ÷ 10년 평균 실질 이익) · PBR = 시총 상위 500종 우리 합산(공식 구성 아님)',
                'NASDAQ': '출처: 나스닥 상장 종목 시총 합 ÷ 최근 4분기 순이익 합(적자 포함) — 공식 지수 값이 아닌 우리 계산'}.get(
                    key, '출처: 한국거래소 월말 자료(직전 사업연도 이익 기준) · 우리 합산 = 최근 4분기 이익 기준이라 조금 다르다')
               + f" · 마지막 갱신: {src.get('made') or '-'} · 회색 띠 = 평균 ±1 표준편차. 이익이 정점일 때 PER 은 가장 낮게 나온다 — 낮은 PER 이 곧 싸다는 뜻은 아니다.")


def _members(key: str, home, f: dict) -> None:
    """오른/내린 종목 · 신고가 · 상위 10종 비중."""
    if not f:
        st.caption('구성 종목 자료를 지금 받지 못했습니다.')
        return
    n = max(f['up'] + f['down'] + f['flat'], 1)
    top, w10 = f.get('top') or [], sum(x[2] for x in f.get('top') or [])
    mx = max([x[2] for x in top] or [1])
    rows = ''.join(f"<div class='hm-w'><a href='{home.LINK_BASE}?sym={home._e(s)}' target='_blank' rel='noopener'>{home._e(nm)}</a>"
                   f"<s style='width:{w / mx * 100:.0f}%'></s><b>{w:.1f}%</b></div>" for s, nm, w in top)
    home._html(home.CSS + CARD_CSS + f"""<div class='hm'><div class='hm-sec'><b>구성 종목</b></div><div class='hm-vs' style='grid-template-columns:repeat(auto-fit,minmax(270px,1fr))'>
<div class='hm-v'>오른 종목 · 내린 종목<b><span style='color:#15803D'>{f['up']:,}</span> · <span style='color:#DC2626'>{f['down']:,}</span></b>
<div class='hm-ud'><i style='width:{f['up'] / n * 100:.1f}%;background:#22A35A'></i><i style='width:{f['flat'] / n * 100:.1f}%;background:#CBD5E1'></i><i style='flex:1;background:#E5564B'></i></div>
{f['up'] / n * 100:.0f}%가 상승 · 보합 {f['flat']:,}
<div style='margin-top:10px'>52주 신고가 · 신저가</div><b>{f['hi']:,} · {f['lo']:,}</b>종가 기준</div>
<div class='hm-v' style='grid-column:span 1'>상위 10종목이 시가총액의<b>{w10:.1f}%</b>{rows}</div></div></div>""")
    st.caption(f"기준: {f['asof']} 확정 종가 · 우리가 매일 받는 {f['n']:,}종 · 비중 = 전체 시가총액 기준(유동주식 비율을 쓰는 공식 지수 비중과 다를 수 있음)")


def _etf(key: str, home, etf: str, get) -> None:
    v = (get(etf) or {}) if get else {}
    val = v.get('val') or {}
    cards = [_card(f'{lab} <span style="float:right">{etf} 기준</span>', f'{val[k]:.{dg}f}배' if val.get(k) else '-', note='과거 값은 없음' if val.get(k) else '지금 받지 못함')
             for k, lab, dg in (('Price/Earnings', 'PER', 1), ('Price/Book', 'PBR', 2), ('Price/Sales', 'PSR', 2))]
    w = sum(x['w'] for x in v.get('top') or [])
    cards.append(_card(f'상위 10종목 비중 <span style="float:right">{etf} 기준</span>', f'{w:.1f}%' if w else '-', note=home._e(', '.join(x['sym'] for x in (v.get('top') or [])[:5]))))
    home._html(home.CSS + CARD_CSS + f"<div class='hm'><div class='hm-sec'><b>밸류에이션 — 대표 ETF 로 대신 봄</b></div><div class='hm-vs'>{''.join(cards)}</div></div>")
    st.caption(f'출처: Yahoo Finance 펀드 자료({etf}) · 이 지수 자체의 PER 은 공개 원천이 없어 지수를 따라가는 ETF 값을 쓴다.')


def _range(d: pd.DataFrame, home, unit: str) -> None:
    cards = [_card(f'{lab} 범위에서 지금', f'{p:.0f}%', p, f'최저 {lo:,.2f}{unit} · 최고 {hi:,.2f}{unit}') for lab, lo, hi, p in price_place(d)]
    if cards:
        home._html(home.CSS + CARD_CSS + f"<div class='hm'><div class='hm-sec'><b>과거 범위에서 지금 위치</b></div><div class='hm-vs' style='grid-template-columns:repeat(auto-fit,minmax(200px,1fr))'>{''.join(cards)}</div></div>")
        st.caption('0% = 그 기간 최저 종가, 100% = 최고 종가. 이익이 없는 자산이라 PER·PBR 은 없다.')


def details(key: str, d: pd.DataFrame, home, src: dict) -> None:
    """차트 아래 — 지수 종류마다 있는 자료만."""
    if key in HAS:
        _valuation(key, home, src)
        mk, g = MARKET[key]
        _members(key, home, src['facts'](mk, g) if src.get('facts') else {})
        if mk == 'KR' and src.get('sectors'):
            with st.expander(f'{g} 업종별 PER·PBR·배당 — 10년 안에서 어디쯤인가', expanded=False):
                src['sectors'](g)
    elif key in ('DOW', 'SOX'):
        _etf(key, home, SPEC[key][2], src.get('etf'))
    else:
        _range(d, home, '%' if key in ('US10Y', 'HY') else '')


def render(key: str, home, fred=None, picker=None, src: dict | None = None, head=None) -> str:
    """차트 + 아래 상세. home = ui_home · fred(series, limit) = [(날짜, 값)] · picker = date_picker.period_range · head = 지수 고르는 칸 자리.
    → 지금 고른 지수 키."""
    key = key if key in SPEC else 'KOSPI'
    names = [v[0] for v in SPEC.values()]
    c1, c2 = st.columns([1, 3.2], vertical_alignment='center')
    if st.session_state.get('idx_pick') not in names:
        st.session_state['idx_pick'] = SPEC[key][0]
    nm = (head or st).selectbox('지수', names, key='idx_pick', label_visibility='collapsed', width=280)
    key = BY_NAME[nm]
    _, code, etf, neutral, desc = SPEC[key]
    if st.query_params.get('idx') != key:
        st.query_params['idx'] = key
    bp = key == 'HY'
    bar = c1.segmented_control('봉', list(BARS), default='일봉', key='idx_bar', label_visibility='collapsed') or '일봉'

    try:
        if bp:
            obs = (fred(code, 8000) if fred else None) or []
            if not obs:
                raise RuntimeError('FRED 응답 없음')
            s = pd.Series({pd.Timestamp(a): float(b) for a, b in obs}).sort_index()
            d, live = pd.DataFrame({k: s for k in ('Open', 'High', 'Low', 'Close')}), False
        else:
            with st.spinner('차트를 불러오는 중…'):
                d, live = _load(code, VERSION)
    except Exception as e:
        st.warning('지금은 이 지수의 시세를 받지 못했습니다 — 잠시 뒤 다시 열어 주세요.')
        st.caption(f'`{type(e).__name__}: {str(e)[:120]}`')
        return key
    last, day = float(d['Close'].iloc[-1]), d.index[-1]
    px = f'{last:.2f}%' if (bp or key == 'US10Y') else f'{last:,.2f}'
    cells = ''.join(f"<div class='hm-ix'><span>{a}</span>{_fmt(b, u, neutral)}</div>" for a, b, u in stats(d, bp))
    home._html(home.CSS + "<style>.hm-ixs{display:grid;gap:6px;grid-template-columns:repeat(8,minmax(0,1fr));margin-top:8px}"
               ".hm-ix{border:1px solid var(--line);border-radius:9px;background:var(--surface);padding:6px 10px;font-size:11.5px;color:var(--ink-3)}"
               ".hm-ix b{display:block;font-size:15px;font-variant-numeric:tabular-nums}@media(max-width:760px){.hm-ixs{grid-template-columns:repeat(4,minmax(0,1fr))}.hm-ix{padding:5px 7px}.hm-ix b{font-size:13px}}</style>"
               f"<div class='hm'><div style='display:flex;flex-wrap:wrap;align-items:baseline;gap:0 12px'><b style='font-size:20px'>{home._e(nm)}</b>"
               f"<b style='font-size:26px;font-variant-numeric:tabular-nums'>{px}</b>"
               f"<span style='font-size:12.5px;color:var(--ink-3)'>{day:%Y-%m-%d}{' 장중' if live else ' 종가'} · {home._e(desc)}</span></div>"
               f"<div class='hm-ixs'>{cells}</div></div>")
    lo, hi = d.index[0].date(), day.date()
    if picker:
        s0, e0 = picker('기간', {'3개월': 92, '1년': 365, '3년': 1096, '10년': 3653, '전체': None}, key=f'idx_{key}_{bar}', lo=lo, hi=hi,
                        default={'일봉': '1년', '주봉': '3년', '월봉': '10년'}[bar], where=c2, compact=True)
    else:
        s0, e0 = max(lo, hi - dt.timedelta(days=365)), hi
    long = (e0 - s0).days > 3700 and float(d['Low'].min()) > 0 and not neutral
    st.plotly_chart(figure(d, bar, s0, e0, nm, line=bp, log=long), use_container_width=True, key=f'idx_fig_{key}_{bar}')
    tail = f" · [대표 ETF {etf} 분석 ↗](?sym={etf})" if etf else ''
    st.caption(f"자료: {'FRED' if bp else 'Yahoo Finance'} · {lo} ~ {hi}{' · 세로축 로그' if long else ''}{' · 30분마다 새로 받음' if not bp else ''}{tail}")
    if src is not None:
        details(key, d, home, src)
    st.caption('정보 도구이며 투자 권유가 아닙니다. 시세는 지연되거나 틀릴 수 있습니다.')
    return key
