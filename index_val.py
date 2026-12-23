"""지수 밸류에이션 — 매크로 탭과 지수 화면이 **같은 함수**로 읽고 그린다 (2026-12-23).

원천  장기 = results/index_valuation_long.json(한국거래소 월말 · Shiller) · 우리 합산 = results/index_valuation.json(주간)."""
import pandas as pd

VERSION = '2026-12-23a'
# 지수 화면 키 → (장기 원천 이름, 우리 합산 이름)
NAMES = {'KOSPI': ('코스피', '코스피'), 'KOSDAQ': ('코스닥', '코스닥'), 'SPX': ('S&P500', '미국 대형 500'), 'NASDAQ': (None, '나스닥')}


def ser(pts) -> pd.Series:
    d = {pd.Timestamp(a): float(v) for a, v in pts or [] if v is not None}
    return pd.Series(list(d.values()), index=pd.DatetimeIndex(list(d)), dtype=float).sort_index()


def ours(ix: dict, name, key: str) -> pd.Series:
    """우리 합산(주간). 못 구한 주는 뺀다."""
    return ser([(x['date'], x[key]) for x in ((ix.get(name) or {}).get('series') or []) if x.get(key)])


def read(L: dict, ix: dict, long_name, our_name, key: str, years: int | None = None) -> dict:
    """지표 하나 → {main, ours, fper, official, cur, asof, mean, sd, pct, since}. 역사가 20칸 미만이면 pct 는 None."""
    lg, our = ser((L.get(long_name) or {}).get(key)), ours(ix, our_name, key)
    main = lg if len(lg) else our
    if years and len(main):
        main = main[main.index >= main.index[-1] - pd.DateOffset(years=years)]
    out = dict(main=main, official=bool(len(lg)), fper=ser((L.get(long_name) or {}).get('fper')) if key == 'per' else ser([]),
               ours=our[our.index >= main.index[0]] if len(lg) and key in ('per', 'pbr') else ser([]), cur=None, asof=None, pct=None)
    if len(main):
        out.update(cur=float(main.iloc[-1]), asof=main.index[-1], since=main.index[0].year)
    if len(main) >= 20:
        out.update(mean=float(main.mean()), sd=float(main.std()), pct=float((main <= main.iloc[-1]).mean() * 100))
    return out


def figure(r: dict, height: int = 230, unit: str = '배', digits: int = 1):
    """장기 흐름 + 평균 ±1σ 띠 (+ 선행 PER · 우리 합산)."""
    import plotly.graph_objects as go
    main, m, sd = r['main'], r['mean'], r['sd']
    idx, f = pd.DatetimeIndex(main.index), f':.{digits}f'
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=idx, y=[m + sd] * len(idx), line=dict(width=0), showlegend=False, hoverinfo='skip'))
    fig.add_trace(go.Scatter(x=idx, y=[m - sd] * len(idx), line=dict(width=0), fill='tonexty',
                             fillcolor='rgba(148,163,184,.18)', showlegend=False, hoverinfo='skip'))
    fig.add_trace(go.Scatter(x=idx, y=[m] * len(idx), line=dict(color='#94A3B8', dash='dot', width=1), showlegend=False,
                             hovertemplate=f'평균 {m:.{digits}f}<extra></extra>'))
    fig.add_trace(go.Scatter(x=idx, y=main.values, name='장기(공식)' if r['official'] else '우리 합산', line=dict(color='#2563EB', width=1.6),
                             hovertemplate='%{x|%Y-%m} %{y' + f + '}' + unit + '<extra></extra>'))
    fp = r['fper'][r['fper'].index >= idx[0]]
    if len(fp):
        fig.add_trace(go.Scatter(x=pd.DatetimeIndex(fp.index), y=fp.values, name='선행 PER(추정 이익)',
                                 line=dict(color='#DC2626', width=1.2, dash='dash'), hovertemplate='%{x|%Y-%m} 선행 %{y:.1f}배<extra></extra>'))
    if len(r['ours']):                                      # 방법이 달라 색을 나눈다
        o = r['ours']
        fig.add_trace(go.Scatter(x=pd.DatetimeIndex(o.index), y=o.values, name='우리 합산(적자 포함)',
                                 line=dict(color='#F59E0B', width=1.2), hovertemplate='%{x|%Y-%m-%d} %{y:.1f}배<extra></extra>'))
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', y=-0.15, font=dict(size=10)),
                      showlegend=bool(len(r['ours']) or len(fp)))
    return fig
