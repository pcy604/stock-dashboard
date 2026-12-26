# -*- coding: utf-8 -*-
"""팩터 3~5개 — 고른 조합을 그 자리에서 계산한다(2026-12-26 차니 승인).

왜: 미리 잰 결과는 팩터 3개까지이고 4·5개는 하나도 없다(5개 × 10구간 = 묶음마다 10만 칸이라 다 잴 수 없다).
  ① 단계별: 조건을 하나씩 더할 때마다 성적이 어떻게 바뀌나 — 빼도 되는 조건이 드러난다.
  ② 하나씩 바꾸기: 나머지는 두고 한 팩터의 구간만 옮겨 본다 — 고른 구간만 홀로 높으면 우연일 수 있다.
메모리: 시장 하나만, 단추를 눌렀을 때만, 한 번에 한 사람씩 계산하고 숫자 몇 개만 남긴다(2026-12-26 한도 초과).
"""
import copy
import json
import os
import threading
import time

import numpy as np
import plotly.graph_objects as go
import streamlit as st

MAX = 5
# 2026-12-26 — 배포 서버가 이 계산 도중 멈췄다(503). 주가표를 열 때 메모리가 튀던 것을 줄이고, 여유가 없으면 계산하지 않는다.
#   서버 한도는 밖에서 볼 수 없다. 멈췄을 때와 같은 조작을 로컬에서 재니 1,149MB, 멈추지 않은 화면은 791MB 였다 → 그 사이에서 막는다.
LIMIT_MB = 1000
NEED_MB = {'US': 300, 'KR': 480}  # 주가표를 새로 열 때 더 드는 최고치(실측 270·471)
_HELD = {'m': None}               # 이 화면이 마지막으로 연 시장 — 시장을 바꾸면 앞의 주가표를 내려놓는다
KR_APP_START = '2015-01-01'       # 배포 서버는 한국 주가를 2013년부터만 싣는다 — 지표 준비 기간을 두고 2015년부터
_LOCK = threading.Lock()


def conds(EX, f: str, band, plan) -> list | None:
    """(첫 칸, 끝 칸) → 엔진 조건 목록. 이어 붙일 수 없으면(적자 칸을 숫자 칸과 함께 고름) None."""
    a, b = band
    x, y = EX._cond_of(f, a, plan), EX._cond_of(f, b, plan)
    if a == b:
        return x
    if EX.bins_of(f, plan)[a][0] == 'flag':
        return None
    if x[0]['op'] == 'pct_between':
        return [dict(x[0], value=[x[0]['value'][0], y[0]['value'][1]])]
    return [c for c in x if c['op'] == '>='] + [c for c in y if c['op'] == '<']


def spec(EX, market: str, cs: list, rules: dict, start: str, end: str) -> dict:
    """조건 목록 + 운용 규칙 → 명세. 미리 잰 결과(`spec_of`)와 같은 뼈대를 쓴다."""
    b = EX.base_spec(market, 'v19', start=start, end=end)
    s = dict(copy.deepcopy(b), filters=EX._mod('factor_search')._liq_filter(b) + list(cs), logic='')
    if rules:
        S = EX._mod('sweep')
        s = EX._uq()[1].apply(s, {k: next((x for x in S.SENS.get(k, []) if str(x) == str(v)), v) for k, v in rules.items()})
    return s


def rss_mb() -> int:
    try:
        with open('/proc/self/statm') as f:
            return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') // 2 ** 20
    except (OSError, ValueError):
        return 0


def room(market: str) -> bool:
    """이 시장을 계산할 메모리 여유가 있나. 주가표가 이미 올라와 있으면 계산 몫만 본다."""
    return rss_mb() + (100 if _HELD['m'] == market else NEED_MB[market]) <= LIMIT_MB


def _hold(UQ, market: str):
    """시장을 바꾸면 앞서 연 주가표를 내려놓고 빈 메모리를 돌려준다."""
    if _HELD['m'] not in (None, market):
        import mem_trim
        UQ._panel.clear()
        _HELD['m'] = None
        mem_trim.trim(time.monotonic() + mem_trim.GAP)      # 방금 했더라도 한 번 더
    if not room(market):
        raise MemoryError('지금은 서버 메모리가 부족해 계산하지 않았습니다. 잠시 뒤 다시 눌러 주세요')
    P = UQ._panel(market)
    _HELD['m'] = market
    return P


def window(market: str, period: tuple, in_app: bool) -> tuple:
    lo = {'KR': KR_APP_START if in_app else '2004-08-16', 'US': '2014-03-01'}[market]
    y0, y1 = period
    return max(lo, f'{y0}-01-01') if y0 else lo, f'{y1}-12-31' if y1 else None


@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=400)
def _calc(market: str, sj: str, ver: str) -> dict:
    """명세 하나 → 숫자 다섯 개. 주가표·거래내역은 남기지 않는다. 실패는 예외로 — 캐시에 남지 않게."""
    import ui_quant as UQ
    with _LOCK:
        q = UQ.run_raw(market, json.loads(sj), _hold(UQ, market))['stats']
    n = lambda k: None if q.get(k) is None or not np.isfinite(float(q[k])) else float(q[k])
    return dict(CAGR=n('CAGR'), MDD=n('MDD'), 매도=int(n('매도건수') or 0), BM_CAGR=n('BM_CAGR'), BM_MDD=n('BM_MDD'))


def run(EX, market, cs, rules, win, end) -> dict:
    try:
        return _calc(market, json.dumps(spec(EX, market, cs, rules, win[0], min(win[1] or end, end)), ensure_ascii=False, sort_keys=True), end)
    except Exception as e:
        return {'오류': str(e) if isinstance(e, MemoryError) else f'{type(e).__name__}: {e}'[:160]}


def steps_fig(rows: list, c: str, color: str, min_sell: int):
    """rows = [(이름, 결과)] 위에서 아래로. 막대 끝에 값과 앞 단계 대비 변화를 적는다."""
    b, v = rows[-1][1].get('BM_' + c), [r[c] for _, r in rows]
    txt = [f'<b>{x:.1f}</b>' + (f' ({x - v[i - 1]:+.1f})' if i else '') for i, x in enumerate(v)]
    fig = go.Figure(go.Bar(
        y=list(range(len(rows))), x=v, orientation='h', width=.62, text=txt, textposition='outside', cliponaxis=False, textfont=dict(size=12, color='#111827'),
        marker=dict(color=[color if b is not None and x > b else '#B8C0CC' for x in v], opacity=[1 if r['매도'] >= min_sell else .35 for _, r in rows], cornerradius=3),
        customdata=[[n, r['매도']] for n, r in rows], hovertemplate='%{customdata[0]}<br>%{x:.1f}% · 매도 %{customdata[1]:,}건<extra></extra>'))
    if b is not None:
        fig.add_vline(x=b, line=dict(color='#111827', width=1.5, dash='dot'), annotation_text=f'지수 {b:.1f}%', annotation_position='top',
                      annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color='#111827')))
    lo, hi = min(v + [b or 0, 0]), max(v + [b or 0, 0])
    pad = max(hi - lo, 1) * .34                                       # 막대 밖 글자 자리
    fig.update_layout(height=70 + 44 * len(rows), margin=dict(l=8, r=8, t=24, b=8), showlegend=False,
                      xaxis=dict(range=[lo - (pad if lo < 0 else 0), hi + (pad if hi > 0 else 0)], zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1),
                      yaxis=dict(tickmode='array', tickvals=list(range(len(rows))), ticktext=[n for n, _ in rows], autorange='reversed', showgrid=False))
    return fig


def verdict(rows: list, min_sell: int) -> str:
    """단계 결과를 한 줄로 — 숫자만 옮긴다."""
    a = [(n, r['CAGR'] - p['CAGR'], r['MDD'] - p['MDD'], r) for (_, p), (n, r) in zip(rows, rows[1:])]
    worse = [n for n, c, d, r in a if c <= 0 and d <= 0]
    out = [f"더했을 때 수익률과 낙폭이 모두 나아지지 않은 조건: **{', '.join(worse)}**" if worse else '모든 조건이 수익률이나 낙폭 중 하나 이상을 개선했습니다']
    if rows[-1][1]['매도'] < min_sell:
        out.append(f"⚠️ **표본 부족** — 마지막 단계의 매도가 {rows[-1][1]['매도']:,}건({min_sell}건 미만)입니다")
    return ' · '.join(out).replace('~', '\\~').replace('+ ', '')


def render(X: dict):
    """X = 화면(ui_exhaustive)이 넘기는 것: EX · mkts · facs[(키,이름,칸)] · sigs · rules · logic · period · min_sell · plan · MK · COL · short · axis · fit · tsrc · asof"""
    EX, F, MK = X['EX'], X['facs'], X['MK']
    st.markdown('#### 조건을 하나씩 더했을 때')
    if len(F) > MAX:
        return st.info(f'팩터는 {MAX}개까지 함께 계산합니다. 지금 {len(F)}개를 골랐습니다.')
    if X['logic'] != 'AND':
        return st.info("'모두 만족'으로 묶었을 때 계산합니다.")
    wide = [n for _, n, b in F if b is None]
    if wide:
        return st.info(f"**{', '.join(wide)}** 의 구간이 전체로 되어 있어 조건이 되지 않습니다. 위 '조건 조합'에서 구간을 좁혀야 계산할 수 있습니다. "
                       '조건이 많을수록 남는 종목이 줄어드니 구간을 넓게 잡는 편이 안정적입니다.')
    cs = [(k, n, b, conds(EX, k, b, X['plan'])) for k, n, b in F]
    bad = [n for _, n, _, c in cs if c is None]
    if bad:
        return st.info(f"**{', '.join(bad)}** 은(는) 적자·자본잠식 구간을 숫자 구간과 함께 고를 수 없습니다. 둘 중 한쪽만 골라야 합니다.")
    many = [k for k, v in X['rules'].items() if len(v) > 1]
    rules = {k: v[0] for k, v in X['rules'].items() if len(v) == 1}
    mk = X['mkts'][0] if len(X['mkts']) == 1 else st.segmented_control(
        '계산할 시장', X['mkts'], default=X['mkts'][0], format_func=MK.get, key='exh_step_mkt', label_visibility='collapsed') or X['mkts'][0]
    import ui_quant as UQ
    end = str(EX._manifest_end())
    win = window(mk, X['period'], UQ._in_app())
    D = {d[0]: d for d in EX.DIGITAL}
    seg = lambda k, b: X['short'](k, b[0], X['plan']) if b[0] == b[1] else f"{X['short'](k, b[0], X['plan']).split('~')[0]}~{X['short'](k, b[1], X['plan']).split('~')[-1]}"
    names = ['조건 없음'] + [f'+ {n} {seg(k, b)}' for k, n, b, _ in cs] + [f"+ {X['SIG'].get(g, g)}" for g in X['sigs'] if g in D]
    parts = [c for *_, c in cs] + [[dict(field=D[g][1], op=D[g][2], value=D[g][3])] for g in X['sigs'] if g in D]
    sig = json.dumps([mk, names, rules, win, end], ensure_ascii=False)
    slot = st.empty()
    if st.session_state.get('exh_step_on') != sig:
        with slot.container():
            go_ = st.button(f'계산하기 — {len(names)}번 계산, ' + ('약 10~30초' if mk == 'KR' else '약 5~15초'), key='exh_step_go')
            st.caption('이 조합은 미리 측정해 둔 결과가 없어 누르면 바로 계산합니다. 조건을 바꾸면 다시 눌러야 합니다.')
        if not go_:
            return
        st.session_state['exh_step_on'] = sig
        slot.empty()
    rows = []
    with st.spinner('계산하는 중…'):
        for i, n in enumerate(names):
            rows.append((n, run(EX, mk, [c for p in parts[:i] for c in p], rules, win, end)))
            if rows[-1][1].get('오류'):
                break
    err = [r['오류'] for _, r in rows if r.get('오류')] or [n for n, r in rows if r.get('CAGR') is None or r.get('MDD') is None]
    if err:
        st.session_state.pop('exh_step_on', None)              # 다시 누를 수 있게
        return st.error(f'계산하지 못했습니다 — {err[0]}')
    for box, c, t in zip(st.columns(2, gap='small'), ('CAGR', 'MDD'), ('연 수익률', '최대 낙폭')):
        with box:
            st.markdown(f'**{MK[mk]} {t} (%)** — 괄호는 앞 단계 대비 변화')
            st.plotly_chart(X['fit'](steps_fig(rows, c, X['COL'][mk], X['min_sell'])), use_container_width=True, key=f'exh_step_{c}')
    st.markdown('- ' + verdict(rows, X['min_sell']))
    st.markdown('- 매도 건수: ' + ' → '.join(f"{r['매도']:,}" for _, r in rows))
    note = f"{win[0][:7]}부터 {min(win[1] or end, end)[:7]}까지 새로 시작한 성적입니다. "
    note += '서버 용량 때문에 한국은 2015년 이후만 계산합니다. 하한가에 잠겨 팔지 못하는 경우는 반영하지 않아 실제보다 높게 나올 수 있습니다. ' if mk == 'KR' else '주중에 손절가를 건너뛰어 급락한 경우도 손절가에 팔린 것으로 계산해 실제보다 높게 나올 수 있습니다. '
    note += '더하는 순서를 바꾸면 각 조건의 변화 폭도 달라집니다. 색 막대는 지수보다 나은 단계, 흐린 막대는 매도 ' + f"{X['min_sell']}건 미만입니다."
    st.caption(note + (' 값을 여러 개 고른 운용 규칙은 기본값으로 계산했습니다.' if many else ''))
    X['tsrc'](X['src'] + ' · 단위 % · 이 화면에서 계산', asof=X['asof'])

    # ② 한 팩터만 바꿔 보기
    st.markdown('#### 한 팩터만 바꿔 보기')
    pick = st.pills('바꿔 볼 팩터', [k for k, *_ in cs], format_func={k: n for k, n, *_ in cs}.get, key='exh_step_vary', label_visibility='collapsed')
    if not pick:
        return st.caption('팩터를 하나 누르면 나머지 조건은 그대로 두고 그 팩터의 구간만 옮겨 가며 계산합니다(미국 약 10초, 한국 약 30초~1분).')
    band = next(b for k, _, b, _ in cs if k == pick)
    name = next(n for k, n, *_ in cs if k == pick)
    at = [k for k, *_ in cs].index(pick)
    B, bar, got = EX.bins_of(pick, X['plan']), st.progress(0.0, '계산하는 중…'), []
    for i in range(len(B)):
        p = list(parts)
        p[at] = EX._cond_of(pick, i, X['plan'])
        got.append(run(EX, mk, [c for q in p for c in q], rules, win, end))
        bar.progress((i + 1) / len(B), f'계산하는 중… {i + 1}/{len(B)}')
    bar.empty()
    bad = next((r['오류'] for r in got if r.get('오류')), None)
    if bad:                                              # 조용히 빈 칸으로 두지 않는다
        st.error(f'일부 구간을 계산하지 못했습니다 — {bad}')
    for box, c, t in zip(st.columns(2, gap='small'), ('CAGR', 'MDD'), ('연 수익률', '최대 낙폭')):
        with box:
            st.markdown(f'**{name}만 바꿨을 때 {t} (%)**')
            st.plotly_chart(X['fit'](vary_fig(got, c, X['COL'][mk], X['min_sell'], band, X['axis'](pick, X['plan']),
                                              [X['short'](pick, i, X['plan']) for i in range(len(B))], name)), use_container_width=True, key=f'exh_vary_{c}')
    st.caption(f"배경이 칠해진 자리가 지금 고른 구간입니다. 양옆 구간까지 함께 높아야 경향이고, 고른 구간만 홀로 높으면 우연일 수 있습니다. 매도 {X['min_sell']}건 미만인 구간은 흐리게 표시하고, 거래가 없는 구간은 비워 둡니다.")


def vary_fig(got: list, c: str, color: str, min_sell: int, band: tuple, axis: dict, labels: list, name: str):
    ok = [(i, r) for i, r in enumerate(got) if r.get(c) is not None and r.get('매도')]
    b = next((r['BM_' + c] for r in got if r.get('BM_' + c) is not None), None)
    fig = go.Figure(go.Bar(x=[i for i, _ in ok], y=[r[c] for _, r in ok], width=.78,
                           marker=dict(color=[color if b is not None and r[c] > b else '#B8C0CC' for _, r in ok], opacity=[1 if r['매도'] >= min_sell else .35 for _, r in ok], cornerradius=3),
                           customdata=[[labels[i], r['매도']] for i, r in ok], hovertemplate=f'{name} %{{customdata[0]}}<br>%{{y:.1f}}% · 매도 %{{customdata[1]:,}}건<extra></extra>'))
    fig.add_vrect(x0=band[0] - .5, x1=band[1] + .5, fillcolor='#F59E0B', opacity=.16, line_width=0, layer='below')
    if b is not None:
        fig.add_hline(y=b, line=dict(color='#111827', width=1.5, dash='dot'), annotation_text=f'지수 {b:.1f}%', annotation_position='top right' if c == 'CAGR' else 'bottom right',
                      annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color='#111827')))
    fig.update_layout(height=260, margin=dict(l=8, r=8, t=14, b=8), showlegend=False, xaxis=axis, yaxis=dict(zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1))
    return fig
