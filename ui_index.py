"""지수 화면 (?idx=…) — 종합 '글로벌 마켓' 14칸이 여는 **그 지수 자체의** 차트 (2026-12-22 차니).

전에는 '코스피'를 누르면 KODEX 200 ETF 종목 분석이 열렸고, 비트코인·VIX·원/달러·달러인덱스·하이일드 스프레드는 링크가 없었다.
가벼운 한 장이라 dashboard.py 앞부분에서 그리고 끝낸다(다른 탭을 계산하지 않는다)."""
import datetime as dt

import pandas as pd
import streamlit as st

VERSION = '2026-12-22a'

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


def render(key: str, home, fred=None, picker=None) -> None:
    """한 장 전체. home = ui_home · fred(series, limit) = [(날짜, 값)] · picker = date_picker.period_range."""
    key = key if key in SPEC else 'KOSPI'
    names = [v[0] for v in SPEC.values()]
    st.markdown("<a href='?home=KR' target='_self' style='display:inline-block;margin-top:14px;font-size:13px;color:#2453C8;text-decoration:none'>← 종합</a>", unsafe_allow_html=True)
    c0, c1, c2 = st.columns([1.4, 1, 3.2], vertical_alignment='center')
    nm = c0.selectbox('지수', names, index=names.index(SPEC[key][0]), key='idx_pick', label_visibility='collapsed')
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
        return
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
    st.caption('정보 도구이며 투자 권유가 아닙니다. 시세는 지연되거나 틀릴 수 있습니다.')
