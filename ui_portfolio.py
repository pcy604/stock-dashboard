# -*- coding: utf-8 -*-
"""🛡️ 내 포트폴리오 — 증권사 '자산 내역'처럼 한눈에 (2026-12-23 차니: 원금 대비 수익률 · MDD · 촘촘한 화면).

숫자의 정의 (화면 문구와 같아야 한다)
  총자산        보유 평가금액 + 현금
  ⭐ 대표 수익률은 증권사 앱과 같은 기준이다 (2026-12-25 차니): 평가금액 ÷ 투자원금(보유 종목 매입금액) − 1.
  투자원금      지금 보유한 종목을 산 금액(평균단가 × 수량). 평균단가가 있는 종목만
  평가손익·수익률 평가금액 − 투자원금 · 그 비율. 현금과 이미 판 종목은 들어가지 않는다
  계좌에 넣은 돈 입금 − 출금 (+ 옮겨 온 주식)
  계좌 전체 손익 총자산(평가금액 + 현금) − 계좌에 넣은 돈. 판 종목까지 포함 — 대표 숫자는 아니지만 지우지 않는다
  판 종목 손익 등 계좌 전체 손익 − 평가손익 (이미 판 종목의 손익·배당·수수료·환차 — 따로 받지 않으므로 나머지로 낸다)
  MDD(보유 종목) 지금 보유한 종목을 매수일에 평균단가로 샀다고 보고 일별 종가로 이은 곡선의 최대 낙폭.
                판 종목·현금은 들어가지 않는다. 매수일이나 평균단가가 없는 종목은 빠지고 몇 종목이 들어갔는지 표시한다.
  MDD(계좌 기록) 이 화면을 연 날마다 남긴 총자산에서 입출금을 뺀 곡선. 과거는 알 수 없어 기록 시작일부터만.
달러 종목은 현재 환율 하나로 환산한다(환율 변동 효과는 평가손익·MDD 에 들어가지 않는다).
"""
import html
import math

import pandas as pd

VERSION = 1
HIST_MAX = 1500          # 하루 한 줄 · 약 4년치
HIST_MIN = 5             # 이보다 짧은 기록의 MDD 는 보이지 않는다


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _day(x):
    t = pd.to_datetime(str(x or '').strip() or None, errors='coerce')
    return None if t is None or pd.isna(t) else t.normalize()


def summary(pos: list, cash: float, principal: float, n_miss: int = 0) -> dict:
    """pos = [{value, cost|None, prev_value|None}] (원화). 못 내는 값은 None.
    n_miss = 가격을 못 받은 종목 수 — 있으면 총자산이 모자라므로 원금 대비 값은 내지 않는다(틀린 손실이 보인다)."""
    ev = sum(p['value'] for p in pos)
    known = [p for p in pos if p.get('cost')]
    cost = sum(p['cost'] for p in known)
    unreal = sum(p['value'] for p in known) - cost if known else None
    cash = max(_num(cash) or 0.0, 0.0)
    principal = _num(principal) or 0.0
    tot = ev + cash
    pnl = tot - principal if principal > 0 and not n_miss else None
    dk = [p for p in pos if p.get('prev_value')]
    day = sum(p['value'] - p['prev_value'] for p in dk) if dk else None
    base = sum(p['prev_value'] for p in dk)
    return dict(total=tot, ev=ev, cash=cash, cash_pct=cash / tot * 100 if tot else None, principal=principal or None,
                pnl=pnl, pnl_pct=pnl / principal * 100 if pnl is not None else None,
                cost=cost or None, unreal=unreal, unreal_pct=unreal / cost * 100 if known else None,
                other=pnl - unreal if pnl is not None and known and len(known) == len(pos) else None,
                day=day, day_pct=day / base * 100 if dk else None, n=len(pos), n_cost=len(known), n_miss=n_miss)


def drawdown(idx: pd.Series) -> dict:
    """지수 곡선(시작점 포함) → 최대 낙폭·현재 낙폭(%)·최대 낙폭이 난 날."""
    dd = (idx / idx.cummax() - 1) * 100
    return dict(mdd=float(dd.min()), now=float(dd.iloc[-1]), at=dd.idxmin(), dd=dd)


def holdings_curve(pos: list, px: dict):
    """보유 종목 곡선 → (지수 Series(시작 1.0)|None, 그날의 평가수익률(%) Series, 들어간 종목 코드).
    지수는 낙폭 계산용, 평가수익률은 그림용(마지막 값 = 화면의 평가손익 %).

    종목이 도중에 추가돼도 수익률이 튀지 않게 하루 수익률을 이어 붙인다:
      하루 수익률 = Σ(오늘 값) ÷ (Σ 어제부터 있던 종목의 어제 값 + Σ 오늘 산 종목의 매입금액) − 1"""
    use, ser = [], {}
    for i, p in enumerate(pos):
        b, a, q, s = _day(p.get('buy_date')), _num(p.get('avg')), _num(p.get('qty')), px.get(p['sym'])
        if b is None or not a or not q or s is None:
            continue
        s = s.dropna()
        s = s[s.index >= b]
        if len(s):
            ser[i] = s * q * (p.get('fx') or 1.0)
            use.append((i, a * q * (p.get('fx') or 1.0)))
    if not use:
        return None, None, []
    df = pd.DataFrame(ser).sort_index().ffill()
    start = df.apply(lambda c: c.first_valid_index())
    lv, out, ret = 1.0, {df.index[0] - pd.Timedelta(days=1): 1.0}, {df.index[0] - pd.Timedelta(days=1): 0.0}
    prev = None
    for d, row in df.iterrows():
        base = sum(c if start[i] == d else float(prev[i]) for i, c in use if start[i] <= d)
        lv *= float(row.sum()) / base if base else 1.0
        out[d] = lv
        ret[d] = (float(row.sum()) / sum(c for i, c in use if start[i] <= d) - 1) * 100
        prev = row
    return pd.Series(out), pd.Series(ret), [pos[i]['sym'] for i, _ in use]


# ── 계좌 기록 ──────────────────────────────────────────

def record(hist: list, day: str, total: float, principal: float) -> list:
    """하루 한 줄 [날짜, 총자산, 원금]. 같은 날은 마지막 값으로 바꾼다."""
    h = [r for r in (hist or []) if r[0] != day] + [[day, round(total), round(principal or 0)]]
    return sorted(h, key=lambda r: r[0])[-HIST_MAX:]


def history_curve(hist: list):
    """입출금(원금 변화)을 뺀 곡선. 원금이 비어 있던 날은 입출금을 알 수 없어 그 뒤부터 잇는다."""
    h = [r for r in (hist or []) if r[1] and r[2]]
    if len(h) < HIST_MIN:
        return None
    lv, out = 1.0, {pd.Timestamp(h[0][0]): 1.0}
    for (_, t0, p0), (d, t1, p1) in zip(h, h[1:]):
        lv *= max((t1 - (p1 - p0)) / t0, 0.0)
        out[pd.Timestamp(d)] = lv
    return pd.Series(out)


# ── 그리기 ─────────────────────────────────────────────

CSS = """<style>
.pf-w{border:1px solid var(--line);border-radius:10px;background:var(--surface);display:grid;grid-template-columns:minmax(230px,1fr) 3fr;
  font-variant-numeric:tabular-nums;overflow:hidden}
.pf-h{padding:10px 14px;border-right:1px solid var(--line);display:flex;flex-direction:column;justify-content:center;gap:1px}
.pf-h .l,.pf-c .l{font-size:11.5px;color:var(--ink-3);font-weight:600}
.pf-h .v{font-size:25px;font-weight:780;letter-spacing:-.02em;color:var(--ink);line-height:1.2;white-space:nowrap}
.pf-h .s{font-size:12.5px;font-weight:650}
.pf-g{display:grid;grid-template-columns:repeat(5,minmax(0,1fr))}
.pf-c{padding:7px 12px;border-bottom:1px solid var(--line);border-right:1px solid var(--line);margin:0 -1px -1px 0;min-width:0}
.pf-c .v{font-size:15.5px;font-weight:720;color:var(--ink);line-height:1.3}
.pf-c .s{font-size:11px;color:var(--ink-3);line-height:1.3;word-break:keep-all}
.pf-w .p,.pf-b .p{color:var(--pos)}.pf-w .n,.pf-b .n{color:var(--neg)}
.pf-b{border:1px solid var(--line);border-radius:10px;background:var(--surface);padding:8px 12px;font-size:12px;font-variant-numeric:tabular-nums}
.pf-b h6{margin:0 0 4px!important;padding:0!important;font-size:12.5px!important;font-weight:750!important;color:var(--ink)!important}
.pf-r{display:grid;grid-template-columns:minmax(0,7em) 1fr 3.6em;gap:8px;align-items:center;line-height:1.65;color:var(--ink-2)}
.pf-r span:first-child{overflow-wrap:anywhere;line-height:1.3}
.pf-r i{display:block;height:7px;border-radius:4px;background:var(--accent,#0e5a6b);min-width:2px}
.pf-r i.c{background:#9ca3af}.pf-r b{text-align:right;font-weight:650}
.pf-v{line-height:1.6;color:var(--ink-2)}.pf-v b{font-weight:700}
@media(max-width:1000px){.pf-w{grid-template-columns:1fr}.pf-h{border-right:0;border-bottom:1px solid var(--line)}}
@media(max-width:640px){.pf-g{grid-template-columns:repeat(2,minmax(0,1fr))}.pf-c{padding:6px 10px}.pf-c .v{font-size:14.5px}}
</style>"""


def won(v, sign=False) -> str:
    return '-' if v is None else f"{v:{'+' if sign else ''},.0f}원"


def pct(v, sign=True, nd=2) -> str:
    return '-' if v is None else f"{v:{'+' if sign else ''}.{nd}f}%"


def _tone(v) -> str:
    return '' if not v else ('p' if v > 0 else 'n')


def _cell(l, v, s='', tone='') -> str:
    return (f'<div class="pf-c"><div class="l">{html.escape(l)}</div><div class="v {tone}">{html.escape(v)}</div>'
            f'<div class="s">{html.escape(s)}</div></div>')


def head_html(s: dict, dd: dict | None, n_dd: int, hist_dd: dict | None, hist_from: str, per: tuple, rule: tuple) -> str:
    miss = s['n'] - s['n_cost']
    if hist_dd:
        mdd = (pct(hist_dd['mdd'], nd=1), f'계좌 기록 {hist_from}부터' + (f" · 보유 종목 {pct(dd['mdd'], nd=1)}" if dd else ''), _tone(hist_dd['mdd']))
        now = hist_dd['now']
    elif dd:
        mdd = (pct(dd['mdd'], nd=1), f"보유 {n_dd}/{s['n']}종목 · 매수일부터", _tone(dd['mdd']))
        now = dd['now']
    else:
        mdd, now = ('-', '매수일·평균단가 입력 시 계산', ''), None
    cells = [
        _cell('투자원금', won(s['cost']), f"평균단가 없는 {miss}종목 제외" if miss else f"보유 {s['n']}종목을 산 금액"),
        _cell('평가손익', won(s['unreal'], True), '평가금액 − 투자원금', _tone(s['unreal'])),
        _cell('수익률', pct(s['unreal_pct']), '투자원금 대비', _tone(s['unreal_pct'])),
        _cell('MDD', *mdd),
        _cell('현재 낙폭', pct(now, nd=1), '고점에서 지금까지', _tone(now)),
        _cell('계좌에 넣은 돈', won(s['principal']), f"가격 없는 {s['n_miss']}종목 때문에 손익 보류" if s['n_miss'] else s.get('prin_note') or '입금 − 출금' if s['principal'] else '아래 입력란에 적으면 계산'),
        _cell('계좌 전체 손익', won(s['pnl'], True), (pct(s['pnl_pct']) + ' · ' if s['pnl'] is not None else '') + '판 종목·현금 포함', _tone(s['pnl'])),
        _cell('판 종목 손익 등', won(s['other'], True), '수수료·세금 포함', _tone(s['other'])),
        _cell('포트폴리오 PER', *per),
        _cell('원칙 점검', *rule),
    ]
    day = f"전일 대비 {won(s['day'], True)} ({pct(s['day_pct'])})" if s['day'] is not None else '전일 대비 -'
    return (CSS + f'<div class="pf-w"><div class="pf-h"><div class="l">{"총자산" if not s["n_miss"] else "총자산 (가격 없는 종목 제외)"}</div><div class="v">{won(s["total"])}</div>'
            f'<div class="s {_tone(s["day"])}">{day}</div>'
            f'<div class="s {_tone(s["unreal"])}">평가손익 {won(s["unreal"], True)} ({pct(s["unreal_pct"])})</div>'
            f'<div class="l">평가금액 {won(s["ev"])}</div><div class="l">현금 {won(s["cash"])} ({pct(s["cash_pct"], False, 1)})</div></div>'
            f'<div class="pf-g">{"".join(cells)}</div></div>')


def alloc_html(pos: list, s: dict, top: int = 7) -> str:
    """자산 구성 — 현금까지 합쳐 100%."""
    rows = sorted(((p.get('name') or p['sym'], p['value'], '') for p in pos), key=lambda r: -r[1])
    if len(rows) > top + 1:
        rows = rows[:top] + [(f'그 외 {len(rows) - top}종목', sum(r[1] for r in rows[top:]), '')]
    if s['cash']:
        rows.append(('현금', s['cash'], 'c'))
    mx = max(r[1] for r in rows)
    return CSS + '<div class="pf-b"><h6>자산 구성</h6>' + ''.join(
        f'<div class="pf-r"><span>{html.escape(str(n))}</span><i class="{c}" style="width:{v / mx * 100:.0f}%"></i><b>{v / s["total"] * 100:.1f}%</b></div>'
        for n, v, c in rows) + '</div>'


def issues_html(vi: list) -> str:
    if not vi:
        return CSS + '<div class="pf-b"><b class="p">원칙 위반 없음</b></div>'
    return CSS + f'<div class="pf-b"><h6>조치가 필요한 항목 {len(vi)}건</h6>' + ''.join(
        f'<div class="pf-v"><b class="{"n" if v.get("sev") == "🔴" else ""}">{html.escape(str(v.get("rule")))}</b> — {html.escape(str(v.get("msg")))}</div>'
        for v in vi) + '</div>'


def curve_fig(ret: pd.Series, dd: pd.Series, title: str):
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    f = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.66, .34], vertical_spacing=.06)
    x = pd.DatetimeIndex(ret.index)
    f.add_trace(go.Scatter(x=x, y=ret.to_numpy(), mode='lines', line=dict(color='#0e5a6b', width=1.8), name='수익률',
                           hovertemplate='%{x|%Y-%m-%d} · %{y:+.1f}%<extra>수익률</extra>'), 1, 1)
    f.add_trace(go.Scatter(x=x, y=dd.to_numpy(), mode='lines', fill='tozeroy', line=dict(color='#DC2626', width=1), name='낙폭',
                           hovertemplate='%{x|%Y-%m-%d} · %{y:.1f}%<extra>낙폭</extra>'), 2, 1)
    f.update_yaxes(ticksuffix='%', nticks=4)
    f.update_xaxes(tickformat='%Y-%m-%d', nticks=5, row=2, col=1)
    f.update_layout(height=236, margin=dict(l=6, r=6, t=26, b=4), showlegend=False, title=dict(text=title, font=dict(size=12.5), x=0.01, y=0.98))
    return f


def table(holds: list, s: dict) -> pd.DataFrame:
    """보유 종목 표 — guardrail.evaluate 의 holdings 를 증권사 잔고 순서로."""
    r = lambda v, n: None if v is None else round(v, n)      # noqa: E731
    return pd.DataFrame([{
        '종목': h.get('name') or h['sym'], '코드': h['sym'],
        '평가금액(원)': round(h['value']),
        '평가손익(원)': round(h['value'] - h['cost']) if h.get('cost') else None,
        '수익률(%)': r(h.get('pnl_pct'), 2), '전일대비(%)': r(h.get('day_pct'), 2),
        '비중(%)': round(h['value'] / s['total'] * 100, 1),
        '수량': h.get('qty'), '평균단가(현지)': h.get('avg') or None, '현재가(현지)': h.get('cur_price'),
        '고점대비(%)': r((h['cur_price'] / h['peak_price'] - 1) * 100, 1) if h.get('peak_price') and h.get('cur_price') else None,
        '신고가 경과(주)': h.get('weeks_since_high'),
    } for h in holds])
