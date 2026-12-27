# -*- coding: utf-8 -*-
"""크게 오르고 내린 구간에 무슨 일이 있었나.

legs(close)  : 지그재그 30% 구간(종목 화면 '상승·하락 사이클'과 같은 함수 cycle_compare). 새 구간 계산식을 만들지 않는다.
facts(...)   : 구간마다 항상 나오는 숫자 — 주가·이익·매출·지수 변화, 그리고 가장 크게 움직인 주.
news(...)    : 가장 크게 움직인 주의 기사 제목·날짜·링크(구글 뉴스 RSS). 구간 전체를 훑으면 관계없는 기사가 섞여(옛 방식은 73%가 '이유 미확인') 주 단위로 좁힌다.
이유는 여기서 쓰지 않는다. 사람이 원문을 읽고 data/report_events/{종목}.json 에 출처와 함께 적은 것만 화면에 나온다."""
from __future__ import annotations

import json
import math
import os
import re

import pandas as pd

PCT, TOP, LAG = 30.0, 6, 45          # LAG = 분기가 끝나고 실적이 알려지기까지로 보는 날수
ROOT = os.path.dirname(os.path.abspath(__file__))


def legs(close: pd.Series) -> list:
    import cycle_compare as C
    close = close.dropna()
    out = []
    for r in C.swing_rows(close, PCT).to_dict('records'):
        s = C.build_segment(close, r['라벨'], r['시작일'], r['종료일'])
        if s:
            w = close.loc[pd.Timestamp(s['start']):pd.Timestamp(s['end'])]
            out.append({'hi': float(w.max()), 'lo': float(w.min()), 'dir': 'up' if s['direction'] == '상승' else 'down', 'start': str(s['start']), 'end': str(s['end']), 'days': s['days'], 'ret': s['ret'],
                        'recover': s['recover'], 'live': '진행' in r['라벨'], 'p0': float(close.loc[pd.Timestamp(s['start'])]), 'p1': float(close.loc[pd.Timestamp(s['end'])])})
    return out


def _at(s, d):
    s = s[s.index <= pd.Timestamp(d)]
    return float(s.iloc[-1]) if len(s) else None


def facts(lg: list, close: pd.Series, index: pd.Series, q: list) -> list:
    """구간에 그동안의 이익·매출·지수 변화를 붙인다. 실적은 그 날짜에 이미 알려졌을 것만."""
    t = pd.DataFrame(q)
    ttm = {}
    if len(t):
        t.index = pd.to_datetime(t['end']) + pd.Timedelta(days=LAG)
        ttm = {k: pd.to_numeric(t[k], errors='coerce').rolling(4).sum().dropna() for k in ('net_income', 'revenue') if k in t}
    wk = close.resample('W-FRI').last().dropna().pct_change()
    for g in lg:
        i0, i1 = (_at(index, g[k]) if len(index) and index.index[0] <= pd.Timestamp(g[k]) else None for k in ('start', 'end'))
        g['index'] = (i1 / i0 - 1) * 100 if i0 and i1 else None
        for k, s in ttm.items():
            a, b = _at(s, g['start']), _at(s, g['end'])
            g[k] = [a, b]
        w = wk[(wk.index > pd.Timestamp(g['start'])) & (wk.index <= pd.Timestamp(g['end']) + pd.Timedelta(days=6))].sort_values(ascending=g['dir'] == 'down')
        g['weeks'] = [[d.strftime('%Y-%m-%d'), float(v) * 100] for d, v in w.head(2).items() if (v > 0) == (g['dir'] == 'up')]
    return lg


def biggest(lg: list, n=TOP) -> list:
    """차트에 번호를 달 구간 — 하락·상승에서 큰 것을 절반씩(한쪽만 뽑히면 대하락이나 대시세가 빠진다), 지금 구간과 바로 앞 구간은 꼭 넣는다. 시간순."""
    size = lambda g: abs(math.log(max(1e-6, 1 + g['ret'] / 100)))
    out = lg[-2:]
    for k in ('down', 'up'):
        have = sum(g['dir'] == k for g in out)
        out += sorted((g for g in lg if g['dir'] == k and g not in out), key=size, reverse=True)[:n // 2 - have]
    return sorted(out, key=lambda g: g['start'])


def news(name: str, kr: bool, lg: list, limit=8) -> dict:
    import urllib.parse
    import xml.etree.ElementTree as ET
    import requests
    nm = name if kr else re.sub(r'(?i)[,.]?\s+(corp(oration)?|inc|co|ltd|plc|holdings?|company)\.?$', '', name).strip()
    out = {}
    for g in lg:
        for d, _ in g.get('weeks') or []:
            t = pd.Timestamp(d)
            q = urllib.parse.quote(f'"{nm}" {"주가" if kr else "stock"} after:{(t - pd.Timedelta(days=7)).date()} before:{(t + pd.Timedelta(days=2)).date()}')
            try:
                r = requests.get(f"https://news.google.com/rss/search?q={q}&{'hl=ko&gl=KR&ceid=KR:ko' if kr else 'hl=en-US&gl=US&ceid=US:en'}", headers={'User-Agent': 'Mozilla/5.0'}, timeout=12)
                out[d] = [{'t': (i.findtext('title') or '').strip(), 'd': (i.findtext('pubDate') or '')[:16], 'u': i.findtext('link')} for i in ET.fromstring(r.content).findall('.//item')[:limit]]
            except Exception as e:
                out[d] = [{'err': type(e).__name__}]
    return out


def stats(lg: list) -> dict:
    """끝난 구간만으로 낸 횟수·중간값과 지금 구간."""
    out = {'live': next((g for g in lg if g['live']), None)}
    for k in ('down', 'up'):
        x = [g for g in lg if g['dir'] == k and not g['live']]
        r = pd.Series([g['ret'] for g in x], dtype=float)
        rc = pd.Series([g['recover'] for g in x if g['recover'] is not None], dtype=float)
        out[k] = {'n': len(x), 'med': float(r.median()) if len(x) else None, 'max': float(r.max() if k == 'up' else r.min()) if len(x) else None,
                  'days': float(pd.Series([g['days'] for g in x], dtype=float).median()) if len(x) else None,
                  'recover': float(rc.median()) if len(rc) else None, 'recover_n': len(rc)}
    return out


def written(sym: str) -> dict:
    try:
        with open(os.path.join(ROOT, 'data', 'report_events', f'{sym}.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}
