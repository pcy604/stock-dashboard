# -*- coding: utf-8 -*-
"""🔭 전수 탐색 결과 — `research/exhaustive_search.py` 가 쌓아 둔 장부를 **읽기만** 하는 화면 (2026-12-16).

이 파일은 백테스트를 돌리지 않는다. 원천은 네 개뿐이고 전부 `results/exhaustive/` 에 있다.
  · `summary.json`  진행·단계별 PBO/DSR·결선(개별 검증을 받은 전략)
  · `tried.jsonl`   **전 칸**(얇은 줄 — uid + 숫자 10개). 집계·분포·파레토는 여기서 센다.
  · `cand.jsonl`    후보만(두꺼운 줄 — 레짐·장세 주수·종목 반분할). 상세 표가 여기서 나온다.
  · `REPORT.md`     사람이 읽는 누적 보고서(원문 링크용)

## 이 화면이 지켜야 하는 세 가지 구분 (섞으면 거짓말이 된다)

① **실행 횟수 ≠ 고유 전략 수 ≠ 유효 전략 수.**
   장부는 uid 를 열쇠로 덮어쓰므로 실행 횟수와 고유 칸 수가 같을 수 있다 — 같다고 가정하지 않고 **센다.**
   유효 = 매도 `MIN_SELL`(30)건 이상, **자리표(출발 v1.9) 제외**. 30건 미만은 성적이 아니라 우연이다.
② **단계 집계 ≠ 개별 전략 검증.**
   PBO·DSR 은 `(시장 × 단계)` 네 칸에만 있다. 개별 전략이 받은 검증은 **종목 반분할**뿐이고,
   그것도 결선에 오른 소수만 받았다. "이 전략은 검증을 통과했다" 라고 쓰지 않는다.
③ **DSR 의 N ≠ PBO 의 표본 수 ≠ 실행 횟수.**
   DSR 은 실제 시도 수(전 칸)를 N 으로 쓰고, PBO 는 월간 곡선을 남긴 무작위 표본(최대 400)으로 잰다.
   세 숫자를 나란히 적고, 같은 뜻으로 쓰지 않는다.

## 왜 '최고 CAGR' 을 최적 전략이라고 적지 않는가
탐색을 2만 번 하면 2만 번 중 1등은 운으로도 나온다. 그래서 줄 세우기는 **CAGR·MDD 두 축의 지배**이고,
1등 옆에는 항상 그 단계의 PBO 와 DSR 을 같이 적는다. 숫자가 좋아도 기준을 낮추지 않는다(CLAUDE.md).

규칙(표·컨트롤)은 CLAUDE.md 화면 표준을 따른다 — 표는 `st.dataframe`(table_ui 가 감쌈) · 표 위에 위젯을
새로 붙이지 않는다. 차트는 plotly 를 쓰므로 표 안 필터가 닿지 않아, **구역 전체에 한 줄짜리 컨트롤 하나**만 둔다.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import quant_engine as Q

ROOT = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(ROOT, 'results', 'exhaustive')
SUMMARY = os.path.join(DIR, 'summary.json')
TRIED = os.path.join(DIR, 'tried.jsonl')
CAND = os.path.join(DIR, 'cand.jsonl')
REPORT = os.path.join(DIR, 'REPORT.md')
SRC = 'research/exhaustive_search.py (GitHub Actions research-exhaustive · 6시간마다)'
MK = {'KR': '🇰🇷 한국', 'US': '🇺🇸 미국'}
STAGE_TXT = {0: '자리표', 1: '1단계 단일 팩터', 2: '2단계 팩터 조합', 3: '3단계 이산 필터', 4: '4단계 포트폴리오 규칙'}
COL = {'KR': '#2563EB', 'US': '#D9363E'}          # 시장 색 — 화면 전체에서 같다


# ── 원천 ────────────────────────────────────────────────────────────
_EX_CACHE: list = []


def _ex_mod():
    """세션에 기대지 않는 모듈 로더 — `@st.cache_data` 안에서도 부를 수 있다."""
    if not _EX_CACHE:
        try:
            sp = importlib.util.spec_from_file_location('_ex_ui', os.path.join(ROOT, 'research', 'exhaustive_search.py'))
            m = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(m)
            _EX_CACHE.append(m)
        except Exception:
            _EX_CACHE.append(None)
    return _EX_CACHE[0]


def _ex():
    """research/exhaustive_search.py 를 모듈로 읽는다(uid 해석·파레토·격자 상수를 그대로 쓰려고).

    같은 뜻을 두 파일이 따로 계산하면 화면과 보고서가 어긋난다 — 상수는 한 곳에서만 온다.
    streamlit·plotly 는 그쪽에서 늦게 import 하므로 여기서 불러도 무겁지 않다.
    """
    if '_EXM' not in st.session_state:
        st.session_state['_EXM'] = _ex_mod()
    return st.session_state['_EXM']


def _mtimes() -> tuple:
    """캐시 열쇠 — 파일이 갱신되면 화면도 갱신되게."""
    return tuple(round(os.path.getmtime(p), 3) if os.path.exists(p) else 0.0
                 for p in (SUMMARY, TRIED, CAND))


def _readl(path: str) -> tuple[list[dict], int]:
    """JSONL 을 한 줄씩 읽는다. **깨진 줄이 있어도 멈추지 않고 세어서 돌려준다**(그 수를 화면에 적는다)."""
    rows, bad = [], 0
    if not os.path.exists(path):
        return rows, bad
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                    if isinstance(o, dict) and o.get('uid'):
                        rows.append(o)
                    else:
                        bad += 1
                except Exception:
                    bad += 1
    except Exception:
        pass
    return rows, bad


@st.cache_data(ttl=600, show_spinner=False, max_entries=2)
def _load(_key: tuple) -> dict:
    """장부 → 표. `_key` 는 파일 수정시각(캐시 무효화용)이라 함수 안에서 쓰지 않는다."""
    S = {}
    if os.path.exists(SUMMARY):
        try:
            S = json.load(open(SUMMARY, encoding='utf-8')) or {}
        except Exception:
            S = {}
    tried, bad_t = _readl(TRIED)
    cand, bad_c = _readl(CAND)

    # 비어 있어도 **열은 있는** 표를 돌려준다 — 뒤 구역들이 `T['market']` 을 바로 읽기 때문에
    #   빈 DataFrame() 을 주면 KeyError 가 난다(2026-12-16 실측: summary.json 만 있고 장부가
    #   없는 상태에서 화면 전체가 죽었다. guard 가 잡아 주긴 하지만 그러면 탭이 백지가 된다).
    COLS = ['uid', 'market', 'tag', 'stage', 'CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수',
            'Calmar', 'BM_CAGR', '장세_상승', '장세_횡보', '장세_하락']

    def frame(rows: list[dict]) -> pd.DataFrame:
        if not rows:
            return pd.DataFrame({c: pd.Series(dtype='float64' if c not in ('uid', 'market', 'tag') else 'object')
                                 for c in COLS})
        d = pd.DataFrame(rows)
        p = d['uid'].str.split('|', expand=True)
        if p.shape[1] >= 4:
            d['market'] = d.get('market', p[2]).fillna(p[2]) if 'market' in d else p[2]
            d['tag'] = d.get('tag', p[1]).fillna(p[1]) if 'tag' in d else p[1]
        d['stage'] = d['tag'].map({'0': 0, '1b': 1, '1c': 1, '2a': 2, '2b': 2, '3': 3, '4a': 4, '4b': 4})
        for c in ('CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수', 'Calmar', 'BM_CAGR'):
            d[c] = pd.to_numeric(d[c], errors='coerce') if c in d else np.nan
        # 장세3 = [상승, 횡보, 하락] 벤치마크 대비 초과수익(%p). cand 는 dict(장세) 로 적는다.
        def _reg(r, i):
            v = r.get('장세3')
            if isinstance(v, (list, tuple)) and len(v) > i:
                return pd.to_numeric(v[i], errors='coerce')
            g = r.get('장세')
            if isinstance(g, dict):
                return pd.to_numeric(g.get(('상승', '횡보', '하락')[i]), errors='coerce')
            return np.nan
        for i, nm in enumerate(('상승', '횡보', '하락')):
            d['장세_' + nm] = [_reg(r, i) for r in rows]
        return d

    # 결선(summary.json) 은 uid 없이 '이름'만 적는다 → cand 장부에서 uid 를 되찾는다.
    #   없으면 되찾지 않고 '이름' 을 그대로 쓴다(추측하지 않는다).
    name2uid = {}
    for r in cand:
        n, u = r.get('이름'), r.get('uid')
        if n and u:
            name2uid.setdefault((r.get('market'), r.get('stage'), str(n)), u)
    # cand 에 없는 이름(2단계 '최량' 처럼 tried 에만 있는 칸)도 되찾는다.
    #   '이름'(`rs[5/5]+vol:26[1/5]+psr[1/5]`) 과 uid 몸통(`rs:4+vol:26:0+psr:0`) 은 표기가 다르므로
    #   되돌리는 규칙을 여기서 새로 쓰지 않고, 탐색기 자신의 `_uid_meta` 가 만든 이름으로 색인한다
    #   (20,536줄에 0.06초). 규칙을 두 번 쓰면 언젠가 어긋난다.
    body2uid = {}
    _M = _ex_mod()
    if _M is not None:
        for r in tried:
            u = r.get('uid')
            if not isinstance(u, str) or u.count('|') < 3:
                continue
            v = u.split('|')
            body2uid.setdefault((v[2], v[3]), u)
            try:
                nm2 = (_M._uid_meta(u) or {}).get('이름')
            except Exception:
                nm2 = None
            if nm2:
                body2uid.setdefault((v[2], str(nm2)), u)

    T, C = frame(tried), frame(cand)
    if len(T):
        T['canon'] = [_canon(u) for u in T['uid']]
    else:
        T['canon'] = pd.Series(dtype='object')
    return dict(summary=S, tried=T, cand=C, bad_tried=bad_t, bad_cand=bad_c,
                name2uid=name2uid, body2uid=body2uid,
                uid_n=int(T['uid'].nunique()) if len(T) else 0,
                canon_n=int(T['canon'].nunique()) if len(T) else 0, row_n=len(T))


# ── 이름 옮기기 — `per[1/5]` → 'PER 하위 20%' ─────────────────────────
def _fname(key: str) -> str:
    """팩터 키 → 사람이 읽는 이름. `quant_engine.FIELDS` 한 곳에서만 가져온다."""
    base, _, prm = key.partition(':')
    hit = Q.FIELDS.get(key) or Q.FIELDS.get(base + ':n') or Q.FIELDS.get(base)
    nm = hit[0] if hit else key
    if prm:
        nm = nm.replace('n주', f'{prm.split("-")[0]}주').replace('(n주 변화)', f'({prm}주 변화)')
        if 'n' in nm and prm not in nm:
            nm = nm.replace('n', prm, 1)
        if prm not in nm:
            nm = f'{nm}({prm}주)'
    return nm


def _human(meta: dict, nb: int = 5) -> str:
    """uid 메타 → '사람이 읽는 조건 문장'. 예: 'PSR 상위 40%~60% + 영업이익률 하위 20%'."""
    if not meta:
        return '-'
    if meta.get('종류') == '자리표':
        return '출발점 — 지금 실전 규칙 v1.9'
    out, fs, cond = [], meta.get('팩터') or [], meta.get('조건') or []
    for f, v in zip(fs, cond):
        if isinstance(v, int):
            lo, hi = int(round(v / nb * 100)), int(round((v + 1) / nb * 100))
            out.append(f'{_fname(f)} {lo}~{hi}분위')
        else:
            s = str(v)
            if s.startswith('pct<='):
                out.append(f'{_fname(f)} 하위 {int(float(s[5:]) * 100)}%')
            elif s.startswith('pct>='):
                out.append(f'{_fname(f)} 상위 {100 - int(float(s[5:]) * 100)}%')
            else:
                out.append(f'{_fname(f)} {s}')
    txt = ' + '.join(out) if out else (meta.get('이름') or '-')
    if meta.get('필터'):
        txt += ' + ' + ' + '.join(meta['필터'])
    if meta.get('축'):
        txt += f" · {meta['축']}={meta.get('값')}"
    elif meta.get('조합'):
        txt += ' · ' + ', '.join(f'{k}={v}' for k, v in meta['조합'].items())
    return txt


def _label(uid: str, EX) -> tuple[str, str]:
    """(짧은 이름, 사람이 읽는 문장). EX 가 없으면 uid 몸통만 — 추측하지 않는다."""
    if EX is None:
        return uid.split('|')[-1], '확인 불가 (uid 해석 모듈 없음)'
    try:
        m = EX._uid_meta(uid)
        return (m.get('이름') or uid.split('|')[-1]), _human(m, getattr(EX, 'NB', 5))
    except Exception:
        return uid.split('|')[-1], '확인 불가'


# ── 작은 도구 ───────────────────────────────────────────────────────
def _final_label(f: dict, D: dict, EX) -> str:
    """결선 한 줄 → 사람이 읽는 조건 문장.

    summary.json 의 결선 항목에는 **uid 가 없고 '이름'(몸통)만** 있다 — 그대로 쓰면
    상위 전략 표는 '52주 고점 대비 60~80분위 + RSI(14주) 60~80분위' 인데 결선 표만
    `dist_hi:52[4/5]+rsi:14[4/5]` 로 보였다(2026-12-16 실측, 같은 전략인데 두 표가 달랐다).
    cand 장부에서 (시장·단계·이름) 으로 uid 를 되찾아 같은 문장을 만든다.
    되찾지 못하면 **이름을 그대로 둔다 — 지어내지 않는다.**
    """
    nm = f.get('이름') or '-'
    if EX is None:
        return nm
    u = (f.get('uid')
         or (D.get('name2uid') or {}).get((f.get('market'), f.get('stage'), str(nm)))
         or (D.get('body2uid') or {}).get((f.get('market'), str(nm))))
    if not u:
        return nm
    try:
        return _human(EX._uid_meta(u), getattr(EX, 'NB', 5))
    except Exception:
        return nm


def _valid(d: pd.DataFrame, min_sell: int) -> pd.DataFrame:
    """'성적으로 세는' 칸 — 매도 n건 이상 · 자리표 제외 · CAGR/MDD 가 있는 것."""
    if not len(d):
        return d
    k = (d['매도'].fillna(0) >= min_sell) & (d['stage'].fillna(-1) > 0)
    k &= np.isfinite(d['CAGR'].to_numpy(float)) & np.isfinite(d['MDD'].to_numpy(float))
    return d[k]


def _pareto(d: pd.DataFrame) -> pd.DataFrame:
    """CAGR 높고 MDD 얕은 비지배 집합. 둘 다 '큰 쪽이 좋다'(MDD 는 음수라 그대로 최대화).

    `research/exhaustive_search.pareto` 와 **같은 정의**다 — 어떤 칸이 두 축 모두에서 `>=` 이고
    한 축에서 `>` 일 때만 지배당한다. 그래서 **동률(CAGR·MDD 가 완전히 같은 칸)은 둘 다 남는다.**
    ⚠️ 2026-12-16: 처음에 '보다 큰 MDD 만 남기는' 단순 쓸기로 짰더니 KR 앞면이 29 → 23 으로
       줄었다. 조건 순서만 다른 같은 조합(`dist_hi+vol+rs` 와 `rs+vol+dist_hi`)이 같은 숫자를
       내는데, 그중 하나를 임의로 버려 REPORT.md 와 화면이 어긋났다.
    원본은 O(n²) 이라 1만 칸이 넘는 이 화면에서는 못 쓴다. 지배 여부는 **(CAGR, MDD) 쌍**에만
    달려 있으므로(같은 쌍끼리는 서로를 지배하지 못한다), 고유 쌍에서 앞면을 구한 뒤 그 쌍을
    가진 행을 전부 돌려주면 정의가 같아진다.
    """
    if not len(d):
        return d
    x = d[np.isfinite(d['CAGR'].to_numpy(float)) & np.isfinite(d['MDD'].to_numpy(float))]
    if not len(x):
        return x
    pairs = (x[['CAGR', 'MDD']].drop_duplicates()
             .sort_values(['CAGR', 'MDD'], ascending=[False, False]))
    best, front = -np.inf, []
    for c, m in zip(pairs['CAGR'].to_numpy(float), pairs['MDD'].to_numpy(float)):
        if m > best:                       # 앞선 쌍은 모두 CAGR 이 같거나 높다 → MDD 가 더 얕아야 산다
            front.append((c, m))
            best = m
    keep = set(front)
    sel = [t in keep for t in zip(x['CAGR'].to_numpy(float), x['MDD'].to_numpy(float))]
    return x[sel].sort_values('CAGR', ascending=False)


def _pareto_mk(d: pd.DataFrame) -> pd.DataFrame:
    """**시장마다 따로** 구한 파레토 앞면의 합집합.

    한·미를 한 평면에 올려 한 번에 구하면 안 된다 — 벤치마크(코스피 8.7% vs S&P 13.2%)도
    통화도 다르다. 2026-12-16 실측: 합쳐 구하면 28개, 시장별로 구하면 52개로 KR 앞면이
    US 에 통째로 가려졌다. REPORT.md 도 시장별로 센다.
    """
    if not len(d):
        return d
    out = [_pareto(d[d['market'] == m]) for m in sorted(d['market'].dropna().unique())]
    out = [x for x in out if len(x)]
    return pd.concat(out) if out else d.iloc[0:0]


def _base_row(T: pd.DataFrame, market: str) -> dict:
    r = T[(T['market'] == market) & (T['stage'] == 0)]
    return r.iloc[0].to_dict() if len(r) else {}


def _canon(uid: str) -> str:
    """조건의 **순서를 지운** 열쇠. `rs+vol+dist_hi` 와 `dist_hi+vol+rs` 는 같은 전략이다.

    2026-12-16 발견: `_s2_triple_uids` 가 '자리표를 지배한 쌍' 에 세 번째 팩터를 붙일 때 순서를
    맞추지 않아, 같은 3팩터 조합이 최대 3번까지 따로 돌았다(실측 319칸 = 2단계의 1.6%).
    uid 로 세면 중복이 0 이라 '고유 전략 수' 가 부풀고, 파레토 앞면에 똑같은 행이 둘씩 뜬다.
    """
    p = uid.split('|')
    if len(p) < 4:
        return uid
    head, _, tail = p[3].partition('~')
    return '|'.join(p[:3] + ['+'.join(sorted(head.split('+'))) + ('~' + tail if tail else '')])


def _run_dt(stamp) -> pd.Timestamp | None:
    """'20261216T022650' (연구 스크립트의 실행 도장) → Timestamp. 해석 못 하면 None."""
    s = str(stamp or '')
    for f in ('%Y%m%dT%H%M%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            return pd.Timestamp(pd.to_datetime(s, format=f))
        except Exception:
            continue
    return None


def _asof(D: dict) -> str:
    """표 밑 '마지막 갱신' 에 넣을 문자열.

    `_tsrc(path=...)` 에 맡기지 않는 이유: dashboard._asof_of 는 **JSON 만** 읽는다.
    이 화면의 원천 대부분은 JSONL(tried·cand)이라 path 로 주면 전부 '갱신 미상' 이 된다.
    그래서 summary.json 의 실행 도장을 직접 넘긴다.
    """
    dt = _run_dt(((D or {}).get('summary') or {}).get('run'))
    return f'{dt:%Y-%m-%d %H:%M} UTC' if dt is not None else '미상'


def _baseline(D: dict, market: str) -> dict:
    """그 시장의 자리표(출발 v1.9)와 지수 수익률. 원천 우선순위: summary.검증.기준선 → cand → tried.

    세 곳에 나뉘어 있어서 탭마다 다른 걸 읽으면 같은 화면에 다른 v1.9 가 뜬다(한 곳으로 모은다).
    """
    b = ((D.get('summary') or {}).get('검증') or {}).get('기준선') or {}
    if b.get(market):
        return dict(b[market])
    for key in ('cand', 'tried'):
        r = _base_row(D.get(key) if isinstance(D.get(key), pd.DataFrame) else pd.DataFrame(), market)
        if r:
            return r
    return {}


def _num(c, fmt='%.2f'):
    return st.column_config.NumberColumn(c, format=fmt)


def _fmt(v, d=1, dash='-'):
    try:
        f = float(v)
        return dash if not math.isfinite(f) else f'{f:,.{d}f}'
    except Exception:
        return dash


# ── 구역 1. 전체 현황 ───────────────────────────────────────────────
def _kpi(D: dict, tsrc):
    S, T = D['summary'], D['tried']
    prog = (S.get('진행') or {}) if isinstance(S.get('진행'), dict) else {}
    left = sum(int(v.get('left') or 0) for v in prog.values() if isinstance(v, dict))
    done_sum = S.get('끝낸칸')
    uid_n, row_n = D['uid_n'], D['row_n']
    total = (uid_n + left) or 1

    c = st.columns(4)
    canon_n = D.get('canon_n') or uid_n
    c[0].metric('누적 실험 (고유 uid)', f'{uid_n:,}칸',
                (f'중복 {uid_n - canon_n:,}칸' if uid_n > canon_n else '중복 없음') if row_n else None,
                delta_color='off')
    for i, m in enumerate(('KR', 'US')):
        n = int((T['market'] == m).sum()) if len(T) else 0
        v = len(_valid(T[T['market'] == m], int(getattr(_ex(), 'MIN_SELL', 30)) if _ex() else 30)) if len(T) else 0
        c[i + 1].metric(f'{MK[m]} 실험', f'{n:,}칸', f'유효 {v:,}칸', delta_color='off')
    c[3].metric('남은 칸 · 완료율', f'{left:,}칸', f'{uid_n / total * 100:.1f}% 진행', delta_color='off')

    # 단계별 진행
    if prog:
        rows = [{'시장': MK.get(v.get('market'), v.get('market')),
                 '단계': STAGE_TXT.get(int(v.get('stage') or 0), str(v.get('stage'))),
                 '끝낸 칸': int(v.get('done') or 0), '남은 칸': int(v.get('left') or 0),
                 '진행(%)': round(100 * (v.get('done') or 0) / max(1, (v.get('done') or 0) + (v.get('left') or 0)), 1)}
                for v in prog.values() if isinstance(v, dict)]
        tsrc(SRC + ' · 계획표 ' + str(S.get('plan', '-')), asof=_asof(D))
        st.dataframe(pd.DataFrame(rows), filters=False, hide_index=True,
                     column_config={'진행(%)': _num('진행(%)', '%.1f')})
    run_dt = _run_dt(S.get('run'))
    age_h = ((pd.Timestamp.utcnow().tz_localize(None) - run_dt).total_seconds() / 3600) if run_dt else None
    when = f'{run_dt:%Y-%m-%d %H:%M} UTC' if run_dt is not None else str(S.get('run') or '-')
    ago = f' ({age_h:.0f}시간 전)' if age_h is not None else ''
    st.caption(f'마지막 실행 {when}{ago} · 한 번에 {_fmt(S.get("이번칸"), 0)}칸 · '
               f'{_fmt((S.get("elapsed_s") or 0) / 60, 0)}분 · 6시간마다 자동 실행. '
               f'단계는 앞 단계가 끝나야 열린다(관문).')

    # 불일치·손상·정지 경고 — 숨기지 않는다
    warn = []
    # ⚠️ 신선도는 **남은 칸이 있을 때만** 따진다. 계획표를 다 끝내면 summary.json 은 일부러
    #    다시 쓰이지 않으므로(research/exhaustive_search._write_if_changed 가 run·경과 줄을
    #    비교에서 뺀다 — 12-10 저장소 경량화), 완료 상태에 신선도 경보를 걸면 영구 오경보가 된다.
    #    그래서 data_freshness 레지스트리에는 올리지 않았다(그쪽은 '완료' 상태가 없다).
    if left > 0 and age_h is not None and age_h > 14:
        warn.append(f'남은 칸이 {left:,}개인데 마지막 실행이 {age_h:.0f}시간 전입니다 — '
                    f'research-exhaustive 워크플로가 멈췄을 수 있습니다(6시간 주기).')
    elif left == 0 and prog:
        st.success(f'✅ 계획표를 모두 끝냈습니다({uid_n:,}칸). 새 축을 열려면 `PLAN_VER` 를 올려야 하고, '
                   f'그러면 uid 가 바뀌어 처음부터 다시 돕니다.')

    if done_sum is not None and int(done_sum) != uid_n:
        warn.append(f"summary.json 의 끝낸칸 {int(done_sum):,} ≠ 장부 실측 고유 칸 {uid_n:,}")
    if D['bad_tried'] or D['bad_cand']:
        warn.append(f"읽지 못한 줄 — tried {D['bad_tried']:,} · cand {D['bad_cand']:,} (그 줄은 집계에서 빠졌다)")
    for w in warn:
        st.warning('⚠️ ' + w)


# ── 구역 2. 시장별 집계 ─────────────────────────────────────────────
def _md(x) -> str:
    """마크다운 목록에 값을 그대로 넣을 때 쓴다.

    `2017~21 vs 22~26` 의 물결 두 개가 ``~~취소선~~`` 으로 렌더돼 글자에 줄이 그어졌다
    (2026-12-16 실측, 검증 방법 목록). 굵게(``**``)는 일부러 쓰는 곳이 있어 그대로 둔다.
    """
    return str(x).replace('~', '\\~')


def _by_market(D: dict, min_sell: int, tsrc):
    S, T = D['summary'], D['tried']
    val = S.get('검증') or {}
    stages = val.get('단계') or {}
    rows = []
    for m in ('KR', 'US'):
        d = T[T['market'] == m] if len(T) else pd.DataFrame()
        v = _valid(d, min_sell)
        b = _baseline(D, m)
        bc, bmd, bm = b.get('CAGR'), b.get('MDD'), b.get('BM_CAGR')
        fin = lambda x: x is not None and np.isfinite(float(x))
        rows.append({
            '시장': MK[m],
            '유효 개수': int(len(v)),
            '중앙 CAGR(%)': round(float(v['CAGR'].median()), 2) if len(v) else None,
            '지수 CAGR(%)': round(float(bm), 2) if fin(bm) else None,
            '지수 지배 개수': int(((v['CAGR'] > float(bm)) & (v['MDD'] > float(bmd))).sum()) if len(v) and fin(bm) and fin(bmd) else None,
            'v1.9 지배 개수': int(((v['CAGR'] > float(bc)) & (v['MDD'] > float(bmd))).sum()) if len(v) and fin(bc) and fin(bmd) else None,
            '파레토 개수': int(len(_pareto(v))) if len(v) else None,
            '지수 초과 개수': int((v['CAGR'] > float(bm)).sum()) if len(v) and fin(bm) else None})
    tsrc(SRC + f' · 유효 = 매도 {min_sell}건 이상 · 자리표 제외 · 개수 = 칸 · 단위 %', asof=_asof(D))
    st.dataframe(pd.DataFrame(rows), filters=False, hide_index=True,
                 column_config={c: _num(c) for c in ('중앙 CAGR(%)', '지수 CAGR(%)')})
    bl = ' · '.join(f"{MK[m]} v1.9 {_fmt(_baseline(D, m).get('CAGR'), 1)}%/{_fmt(_baseline(D, m).get('MDD'), 1)}%"
                    for m in ('KR', 'US'))
    st.caption(f'출발점(자리표) — {bl}. '
               '“지배” = CAGR 이 더 높으면서 **MDD 도 더 얕은** 칸(한쪽만 좋은 칸은 세지 않는다). '
               '**지수 초과는 검증 통과가 아니다** — 2만 칸을 돌리면 그중 수백 칸은 운으로도 지수를 넘는다. '
               '그 칸이 진짜인지는 ⚠️ 신뢰도 점검의 PBO·DSR 로 본다. '
               '⚠️ “지수 지배”의 MDD 비교 상대는 **지수가 아니라 v1.9** 다 — 장부에 지수의 MDD 가 없다'
               '(`BM_CAGR` 만 적힌다). REPORT.md 의 ‘벤치마크 지배’ 와 같은 수이고, 같은 한계를 갖는다.')

    # 단계별 PBO·DSR — **단계 집계**임을 못 박는다
    if stages:
        srow = []
        for k, v in stages.items():
            p, ds = v.get('PBO') or {}, v.get('DSR') or {}
            mkt = k.split('/')[0]
            srow.append({'시장': MK.get(mkt, mkt), '단계': k.split('/')[-1],
                         '시도 N (DSR)': v.get('시도'), 'PBO 표본': v.get('표본'), '월 수': v.get('월'),
                         'PBO': p.get('pbo'), 'IS→OOS 기울기': p.get('is_oos_slope'),
                         'DSR': ds.get('dsr'), '샤프': ds.get('sr'), '기대 최대 샤프': ds.get('sr0'),
                         '최량(DSR 기준)': _final_label(
                             {'market': mkt, 'stage': {'1단계': 1, '2단계': 2, '3단계': 3, '4단계': 4}.get(k.split('/')[-1]),
                              '이름': v.get('DSR최량')}, D, _ex()) if v.get('DSR최량') else '-'})
        tsrc(SRC + ' · PBO = CSCV 16조각 월간수익률 · DSR = 시도 수 보정', asof=_asof(D))
        st.dataframe(pd.DataFrame(srow), filters=False, hide_index=True,
                     column_config={c: _num(c, '%.3f') for c in ('PBO', 'DSR', '샤프', '기대 최대 샤프', 'IS→OOS 기울기')})
        st.caption('이 표의 PBO·DSR 은 **그 (시장 × 단계) 전체에 대한 하나의 값**이다 — 개별 전략의 합격증이 아니다. '
                   '세 숫자가 다르다: `시도 N` = 실제로 돌린 칸(DSR 이 깎는 분모) · `PBO 표본` = 월간 곡선을 남긴 '
                   '무작위 표본 · `월 수` = CSCV 가 16조각으로 자른 달 수.')


# ── 구역 3. 성과 분포 (차트) ────────────────────────────────────────
def _charts(D: dict, mkts: list, stages: list, min_sell: int, tsrc):
    T = D['tried']
    if not len(T):
        st.info('아직 읽을 장부가 없습니다. `research/exhaustive_search.py` 가 한 번도 돌지 않았거나 결과가 비어 있습니다.')
        return
    v = _valid(T, min_sell)
    v = v[v['market'].isin(mkts)]
    if stages:
        v = v[v['stage'].isin(stages)]
    if not len(v):
        st.info('고른 조건에 해당하는 칸이 없습니다. 시장·단계·최소 매도 건수를 넓혀 보세요.')
        return

    EX = _ex()
    front = _pareto_mk(v)

    # ① CAGR × MDD 산점도
    fig = go.Figure()
    for m in mkts:
        s = v[v['market'] == m]
        if not len(s):
            continue
        txt = [f'{_label(u, EX)[0]}<br>CAGR {c:.1f}% · MDD {d:.1f}% · 매도 {int(sl) if np.isfinite(sl) else 0}건'
               for u, c, d, sl in zip(s['uid'], s['CAGR'], s['MDD'], s['매도'].fillna(0))]
        fig.add_trace(go.Scattergl(x=s['MDD'], y=s['CAGR'], mode='markers', name=MK[m],
                                   marker=dict(size=4, color=COL[m], opacity=0.35),
                                   text=txt, hovertemplate='%{text}<extra></extra>'))
    if len(front):
        fig.add_trace(go.Scattergl(x=front['MDD'], y=front['CAGR'], mode='markers', name='파레토 앞면',
                                   marker=dict(size=8, color='#F59E0B', line=dict(width=1, color='#92400E')),
                                   text=[_label(u, EX)[0] for u in front['uid']],
                                   hovertemplate='%{text}<br>CAGR %{y:.1f}% · MDD %{x:.1f}%<extra></extra>'))
    for m in mkts:                                      # 자리표(출발 v1.9) · 지수
        b = _baseline(D, m)
        if b.get('CAGR') is not None and b.get('MDD') is not None:
            fig.add_trace(go.Scattergl(x=[b.get('MDD')], y=[b.get('CAGR')], mode='markers+text',
                                       name=f'{MK[m]} 출발 v1.9', text=['v1.9'], textposition='top center',
                                       marker=dict(size=13, color=COL[m], symbol='star', line=dict(width=1, color='#111'))))
        bm = b.get('BM_CAGR')
        if bm is not None and np.isfinite(float(bm or np.nan)):
            fig.add_hline(y=float(bm), line=dict(color=COL[m], width=1, dash='dot'),
                          annotation_text=f'{MK[m]} 지수 {float(bm):.1f}%',
                          annotation_position='top left' if m == 'KR' else 'top right',
                          annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color=COL[m])))
    fig.update_layout(height=380, margin=dict(l=8, r=8, t=8, b=8),
                      legend=dict(orientation='h', y=1.12, x=0),
                      xaxis=dict(title='최대 낙폭 MDD (%) — 오른쪽일수록 덜 아프다'),
                      yaxis=dict(title='연 수익률 CAGR (%)'))
    st.markdown(f'**수익 × 낙폭** — 고른 칸 {len(v):,}개 · 파레토 앞면 {len(front):,}개')
    st.plotly_chart(fig, use_container_width=True)
    tsrc(SRC, asof=_asof(D))
    st.caption('오른쪽 위로 갈수록 좋다(수익 높고 낙폭 얕다). 점선 = 그 시장 지수의 같은 기간 연 수익률. '
               '★ = 출발점(실전 규칙 v1.9). 노란 점 = 두 축 모두에서 더 나은 칸이 없는 조합.')

    # ② CAGR 분포
    fig2 = go.Figure()
    for m in mkts:
        s = v[v['market'] == m]
        if len(s):
            fig2.add_trace(go.Histogram(x=s['CAGR'], name=MK[m], opacity=0.55, marker_color=COL[m], nbinsx=60))
    for m in mkts:
        bm = _baseline(D, m).get('BM_CAGR')
        if bm is not None and np.isfinite(float(bm or np.nan)):
            fig2.add_vline(x=float(bm), line=dict(color=COL[m], width=1.5, dash='dot'),
                           annotation_text=f'{MK[m]} 지수', annotation_position='top')
    fig2.update_layout(height=300, barmode='overlay', margin=dict(l=8, r=8, t=8, b=8),
                       legend=dict(orientation='h', y=1.12, x=0),
                       xaxis=dict(title='연 수익률 CAGR (%)'), yaxis=dict(title='칸 수'))
    med = {m: v[v['market'] == m]['CAGR'].median() for m in mkts if len(v[v['market'] == m])}
    st.markdown('**수익률 분포** — ' + ' · '.join(f'{MK[m]} 중앙 {x:.1f}%' for m, x in med.items()))
    st.plotly_chart(fig2, use_container_width=True)
    tsrc(SRC, asof=_asof(D))
    st.caption('분포의 **가운데**가 점선(지수)보다 왼쪽이면, 탐색된 전략 대부분은 그냥 지수를 사는 것보다 못했다는 뜻이다. '
               '오른쪽 꼬리(아주 좋은 칸)만 보고 판단하면 안 되는 이유가 이 그림에 있다.')

    # ③ 샤프 × 매도 건수
    fig3 = go.Figure()
    for m in mkts:
        s = v[v['market'] == m]
        if not len(s):
            continue
        fig3.add_trace(go.Scattergl(x=s['매도'], y=s['Sharpe'], mode='markers', name=MK[m],
                                    marker=dict(size=4, color=COL[m], opacity=0.3),
                                    text=[_label(u, EX)[0] for u in s['uid']],
                                    hovertemplate='%{text}<br>샤프 %{y:.2f} · 매도 %{x:,.0f}건<extra></extra>'))
    fig3.add_vline(x=min_sell, line=dict(color='#888', width=1, dash='dash'),
                   annotation_text=f'매도 {min_sell}건', annotation_position='top right')
    fig3.update_layout(height=280, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', y=1.14, x=0),
                       xaxis=dict(title='매도 건수 (표본 수)'), yaxis=dict(title='샤프'))
    st.markdown('**표본 수 × 샤프** — 왼쪽(거래가 적은 칸)의 높은 샤프는 우연일 가능성이 크다')
    st.plotly_chart(fig3, use_container_width=True)
    tsrc(SRC, asof=_asof(D))


# ── 구역 4. 상위 전략 표 ────────────────────────────────────────────
_TOPS = {'📈 수익률(CAGR) 최고': ('CAGR', False), '🛡️ 낙폭(MDD) 최저': ('MDD', False),
         '⚖️ 샤프 최고': ('Sharpe', False), '🎯 위험 대비 수익(CAGR÷|MDD|) 최고': ('_eff', False),
         '🏅 파레토 앞면': ('_front', False)}


def _tops(D: dict, mkts: list, stages: list, min_sell: int, tsrc):
    T, EX = D['tried'], _ex()
    v = _valid(T, min_sell)
    v = v[v['market'].isin(mkts)]
    if stages:
        v = v[v['stage'].isin(stages)]
    if not len(v):
        st.info('고른 조건에 해당하는 칸이 없습니다.')
        return
    kind = st.segmented_control('줄 세우는 기준', list(_TOPS), default='🏅 파레토 앞면',
                                key='exh_top_kind', label_visibility='collapsed') or '🏅 파레토 앞면'
    key, asc = _TOPS[kind]
    x = v.copy()
    if key == '_eff':
        x['_eff'] = x['CAGR'] / x['MDD'].abs().replace(0, np.nan)
        x = x.sort_values('_eff', ascending=asc)
    elif key == '_front':
        x = _pareto_mk(x).sort_values(['market', 'CAGR'], ascending=[True, False])
    else:
        x = x.sort_values(key, ascending=asc if key != 'MDD' else False)
        if key == 'MDD':
            x = x.sort_values('MDD', ascending=False)
    x = x.head(30)
    # 조건 순서만 다른 쌍둥이 표시 — 똑같아 보이는 행이 둘씩 뜨는 이유를 적어 둔다
    twin = set()
    if 'canon' in T:
        vc = T['canon'].value_counts()
        twin = set(vc[vc > 1].index)

    base = {m: _baseline(D, m) for m in mkts}
    bmc = {m: base[m].get('BM_CAGR') for m in mkts}
    rows = []
    for _, r in x.iterrows():
        m = r['market']
        short, human = _label(r['uid'], EX)
        bm = bmc.get(m)
        # 열 순서 = 왼쪽부터 '판단에 쓰는 것'. 14열이라 가로 스크롤이 생기므로, 맨 오른쪽에 두면 안 보인다
        #   (2026-12-16 실측: '쌍둥이'와 장세초과 3열이 화면 밖이었다 — 성적이 똑같은 행이 왜 둘인지 알 수 없었다).
        #   기계용 '조합 키'와 '단계'를 오른쪽 끝으로 민다.
        rows.append({
            '쌍둥이': '↔' if r.get('canon') in twin else '',
            '시장': MK.get(m, m), '전략 조건': human,
            'CAGR(%)': round(float(r['CAGR']), 2), 'MDD(%)': round(float(r['MDD']), 2),
            # 장세초과 3열을 CAGR·MDD 바로 뒤에 둔다 — 아래 캡션이 '세 칸 전부 플러스인지 보라'고 하는데
            #   오른쪽 끝에 두면 가로 스크롤 밖이라 안 보였다(2026-12-16 실측).
            '상승장초과(%p)': r['장세_상승'], '횡보장초과(%p)': r['장세_횡보'], '하락장초과(%p)': r['장세_하락'],
            '샤프': round(float(r['Sharpe']), 2) if np.isfinite(r['Sharpe']) else None,
            '승률(%)': round(float(r['승률']), 1) if np.isfinite(r['승률']) else None,
            '매도(건)': int(r['매도']) if np.isfinite(r['매도']) else None,
            '지수대비(%p)': round(float(r['CAGR']) - float(bm), 2) if bm is not None and np.isfinite(float(bm or np.nan)) else None,
            'v1.9대비(%p)': round(float(r['CAGR']) - float(base.get(m, {}).get('CAGR') or np.nan), 2)
                            if base.get(m, {}).get('CAGR') is not None else None,
            '단계': STAGE_TXT.get(int(r['stage']) if np.isfinite(r['stage']) else -1, '-'),
            '조합 키': short,
        })
    df = pd.DataFrame(rows)
    tsrc(SRC + ' · 상위 30칸 · 단위 %/%p/건', asof=_asof(D))
    st.dataframe(df, hide_index=True, height=min(640, 60 + 30 * len(df)),
                 column_config={c: _num(c) for c in df.columns if c.endswith('(%)') or c.endswith('(%p)')})
    if (df['쌍둥이'] == '↔').any():
        st.caption('↔ = 조건의 **순서만 다른 같은 전략**이 장부에 따로 있습니다(탐색기가 순서를 맞추지 않습니다). '
                   '성적이 똑같은 행이 둘씩 보이는 이유이고, 서로 다른 전략 두 개가 아닙니다.')
    st.caption('**CAGR 이 가장 높은 칸을 “최적 전략”이라고 읽지 마세요.** 이 표는 2만 칸 중 상위 30칸이고, '
               '표본을 2만 번 뒤지면 상위 몇십 칸은 실력 없이도 나옵니다. '
               '장세초과 세 칸(상승장·횡보장·하락장)이 **전부 플러스**가 아니면 특정 장세에만 통한 규칙입니다. '
               '이 중 개별 검증(종목 반분할)을 받은 전략은 아래 ⚠️ 신뢰도 점검의 결선 표에만 있습니다.')


# ── 구역 4½. 팩터별 보기 (2026-12-16 차니 — "PER 에 대해 뭘 확인하려면 어디서 보는지 감도 안 온다") ──
# 화면을 '실험 보고' 순서(몇 칸 돌렸나 → 분포 → 상위 전략)로만 짰더니, 사람이 실제로 던지는
# 질문("PER 은 어떤데?")으로 들어가는 문이 없었다. 장부 안에 답이 있는데 꺼낼 길이 없던 것이다.
#   ⚠️ 한 팩터만 손으로 만들지 말 것(차니) — 22개 팩터가 격자 커버리지가 **똑같다**
#   (1b 분위 5칸 · 1c 임계 18칸 · 2a 짝 525칸, 시장마다). 그래서 이 구역은 전부 팩터 일반이다.
#   ① 22개 한눈에(고르기 전에 먼저) → ② 하나 골라 파보기(분위·임계·짝 팩터·이산 필터·상위 칸).
def _parts(body: str) -> list[tuple[str, str]]:
    """uid 몸통 → [(팩터 키, 조건)]. 키 자체에 ':' 이 있다(`dist_hi:52`) — 뒤에서 한 번만 자른다."""
    out = []
    for layer in str(body).split('~')[0].split('+'):
        k, _, c = layer.rpartition(':')
        if k:
            out.append((k, c))
    return out


def _cond_txt(cond: str, nb: int = 5) -> str:
    """조건 한 조각 → 사람 말. `3` → '60~80분위' · `pct<=0.2` → '하위 20%'."""
    s = str(cond)
    if s.isdigit():
        b = int(s)
        return f'{int(round(b / nb * 100))}~{int(round((b + 1) / nb * 100))}분위'
    if s.startswith('pct<='):
        return f'하위 {int(round(float(s[5:]) * 100))}%'
    if s.startswith('pct>='):
        return f'상위 {100 - int(round(float(s[5:]) * 100))}%'
    return s


@st.cache_data(ttl=600, show_spinner=False)
def _fx_index(key: tuple, _uids: tuple) -> dict:
    """팩터 키 → 그 팩터가 들어간 행의 위치(행 번호). 2만 줄을 팩터마다 다시 훑지 않게 한 번만.

    `key`(파일 시각)만 해시한다 — 같은 파일이면 같은 uid 목록이다.
    """
    idx: dict[str, list[int]] = {}
    for i, u in enumerate(_uids):
        p = str(u).split('|')
        if len(p) < 4:
            continue
        for k in {k for k, _c in _parts(p[3])}:     # 한 칸에 같은 팩터가 두 겹이어도 행은 하나다
            idx.setdefault(k, []).append(i)
    return idx


def _fx_rows(D: dict, key: str) -> pd.DataFrame:
    T = D['tried']
    if not len(T):
        return T
    idx = _fx_index(_mtimes(), tuple(T['uid'].tolist()))
    pos = idx.get(key) or []
    return T.iloc[pos] if pos else T.iloc[[]]


def _bins_of(d: pd.DataFrame, key: str, m: str, nb: int) -> list[dict]:
    """1단계 ① 분위 띠 — 그 팩터 **단독** 칸(tag 1b)."""
    out = []
    if not len(d):
        return out
    s = d[(d['tag'] == '1b') & (d['market'] == m)]
    for _, r in s.iterrows():
        k, _, c = str(r['uid']).split('|')[-1].rpartition(':')
        if k != key or not c.isdigit():
            continue
        out.append({'bin': int(c), '구간': _cond_txt(c, nb),
                    'CAGR': r['CAGR'], 'MDD': r['MDD'], '매도': r['매도']})
    return sorted(out, key=lambda x: x['bin'])


def _cuts_of(d: pd.DataFrame, key: str, m: str) -> list[dict]:
    """1단계 ② 단측 임계 — '하위 X%' / '상위 X%'(tag 1c)."""
    out = []
    if not len(d):
        return out
    s = d[(d['tag'] == '1c') & (d['market'] == m)]
    for _, r in s.iterrows():
        k, _, c = str(r['uid']).split('|')[-1].rpartition(':')
        if k != key:
            continue
        if c.startswith('pct<='):
            out.append({'쪽': '하위(값이 작은 쪽)', 'x': int(round(float(c[5:]) * 100)),
                        'CAGR': r['CAGR'], 'MDD': r['MDD'], '매도': r['매도'], '이름': _cond_txt(c)})
        elif c.startswith('pct>='):
            out.append({'쪽': '상위(값이 큰 쪽)', 'x': 100 - int(round(float(c[5:]) * 100)),
                        'CAGR': r['CAGR'], 'MDD': r['MDD'], '매도': r['매도'], '이름': _cond_txt(c)})
    return sorted(out, key=lambda x: (x['쪽'], x['x']))


def _shape(rows: list[dict]) -> tuple[str, str]:
    """분위 띠 5칸의 모양 → (유리한 쪽, 계단). 판정이 아니라 **묘사**다.

    한 열에 길게 쓰면 표에서 '들쭉날쭉(작은…' 으로 잘린다(열 폭, 실측) — 그래서 두 열로 쪼갠다.
    둘 다 말이 몇 개뿐이라 머리글 깔때기로 걸러진다.
    """
    c = [float(r['CAGR']) for r in rows if r['CAGR'] is not None and np.isfinite(float(r['CAGR']))]
    if len(c) < 3:
        return '확인 불가', '-'
    up = sum(1 for i in range(len(c) - 1) if c[i + 1] > c[i])
    if up == len(c) - 1:
        return '큰 쪽', '한 방향'
    if up == 0:
        return '작은 쪽', '한 방향'
    lo, hi = float(np.mean(c[:2])), float(np.mean(c[-2:]))
    if abs(lo - hi) < 1.0:
        return '없음', '들쭉날쭉'
    return ('작은 쪽' if lo > hi else '큰 쪽'), '들쭉날쭉'


def _read_bins(rows: list[dict], bm, nm: str, mkt_txt: str) -> str:
    """띠 성적 → 사람이 읽는 한 문장."""
    v = [r for r in rows if r['CAGR'] is not None and np.isfinite(float(r['CAGR']))]
    if len(v) < 3:
        return f'**{mkt_txt}** — {nm} 단독 칸이 {len(v)}개뿐이라 모양을 말할 수 없습니다(확인 불가).'
    c = [float(r['CAGR']) for r in v]
    lo, hi = float(np.mean(c[:2])), float(np.mean(c[-2:]))
    side, step = _shape(v)
    if step == '한 방향':
        desc = f'{nm} 가 **{"클수록" if side == "큰 쪽" else "작을수록"}** 성적이 좋았습니다(계단이 한 방향)'
    elif side == '없음':
        desc = f'{nm} 의 크기와 성적이 **거의 관계가 없었습니다**(양 끝 평균 {lo:.1f}% vs {hi:.1f}%)'
    else:
        desc = (f'{nm} 는 **{side}이 나았지만 계단이 들쭉날쭉합니다**'
                f'(양 끝 평균 {lo:.1f}% vs {hi:.1f}%, 중간이 뒤집힘)')
    best = max(v, key=lambda r: float(r['CAGR']))
    tail = f"가장 좋은 구간은 **{best['구간']} CAGR {float(best['CAGR']):.1f}%**(매도 {int(best['매도']):,}건)"
    if bm is not None and np.isfinite(float(bm)):
        n_over = sum(1 for r in v if float(r['CAGR']) > float(bm))
        tail += (f' — 그래도 **지수 {float(bm):.1f}% 아래**입니다. 어느 구간도 지수를 넘지 못했습니다.'
                 if not n_over else
                 f' — 지수 {float(bm):.1f}% 를 넘은 구간은 {len(v)}개 중 {n_over}개입니다.')
    return f'**{mkt_txt}** — {desc}. {tail}'


def _overview(D: dict, mkts: list, min_sell: int, tsrc, nb: int, fields: list, thin: dict):
    """① 22개 팩터 한눈에 — 고르기 전에 전체를 훑는다. 팩터마다 격자가 같아 비교가 성립한다."""
    T = D['tried']
    base = {m: _baseline(D, m) for m in mkts}
    rows = []
    for g, f in fields:
        d = _fx_rows(D, f)
        for m in mkts:
            bm = base.get(m, {}).get('BM_CAGR')
            bmv = float(bm) if bm is not None and np.isfinite(float(bm)) else None
            bins = _bins_of(d, f, m, nb)
            cuts = _cuts_of(d, f, m)
            bb = max([x for x in bins if np.isfinite(float(x['CAGR']))], key=lambda x: float(x['CAGR']), default=None)
            bc = max([x for x in cuts if np.isfinite(float(x['CAGR']))], key=lambda x: float(x['CAGR']), default=None)
            cm = _valid(d[(d['market'] == m) & (d['stage'] == 2)], min_sell) if len(d) else d
            med = round(float(cm['CAGR'].median()), 2) if len(cm) else None
            over = int((cm['CAGR'] > bmv).sum()) if len(cm) and bmv is not None else None
            side, step = _shape(bins)
            rows.append({
                '시장': MK.get(m, m), '팩터': _fname(f), '분류': g,
                '유리한 쪽': side, '계단': step,
                '최고 분위 구간': bb['구간'] if bb else '-',
                '구간 CAGR(%)': round(float(bb['CAGR']), 2) if bb else None,
                '최고 임계': bc['이름'] if bc else '-',
                '임계 CAGR(%)': round(float(bc['CAGR']), 2) if bc else None,
                '2단계 조합 중앙 CAGR(%)': med,
                '지수 CAGR(%)': round(bmv, 2) if bmv is not None else None,
                '지수 넘은 조합(개수)': over,
                '2단계 조합 칸(개수)': int(len(cm)),
                '커버리지 주의': thin.get(f, ''),
            })
    if not rows:
        st.caption('장부에 1단계 칸이 아직 없습니다(확인 불가).')
        return
    tsrc(SRC + f' · 1단계 분위·임계 + 2단계 유효 칸(매도 {min_sell}건 이상) · 단위 %/개', asof=_asof(D))
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True,
                 column_config={c: _num(c) for c in df.columns if c.endswith('(%)')})
    st.caption('**유리한 쪽**은 분위를 나눴을 때 성적이 좋았던 쪽, **계단**은 그 성적이 한 방향으로 늘었는지입니다. '
               '「한 방향」이면 그 팩터가 성적과 관계가 있다는 뜻이고, 「들쭉날쭉」이면 구간 하나가 좋아 보여도 우연일 수 있습니다. '
               '**구간·임계 CAGR 은 22개 팩터 × 두 시장을 같은 격자로 돌린 값**이라 그대로 비교됩니다. '
               '**2단계 조합** 열은 그 팩터가 들어간 2·3팩터 칸을 모두 센 것입니다(짝 하나만 더한 비교는 아래 ⓒ). '
               '머리글을 눌러 정렬하고, 깔때기로 분류·시장을 걸러 보세요.')


def _factor(D: dict, mkts: list, min_sell: int, tsrc):
    EX = _ex()
    T = D['tried']
    if EX is None or not len(T):
        st.info('팩터별 보기는 장부와 탐색기 모듈이 둘 다 있어야 합니다.')
        return
    nb = int(getattr(EX, 'NB', 5))
    fields = list(getattr(EX, 'FIELDS', []))
    thin = dict(getattr(EX, 'THIN', {}))
    digital = list(getattr(EX, 'DIGITAL', []))
    if not fields:
        st.warning('⚠️ 팩터 목록을 읽지 못했습니다(확인 불가).')
        return

    st.markdown(f'### ① {len(fields)}개 팩터 한눈에')
    st.markdown('팩터마다 **같은 격자**(분위 5칸 · 단측 임계 18칸 · 2팩터 조합 525칸, 시장마다)로 돌렸습니다. '
                '그래서 아래 숫자는 팩터끼리 그대로 비교됩니다.')
    _overview(D, mkts, min_sell, tsrc, nb, fields, thin)

    st.divider()
    st.markdown('### ② 하나 골라 파보기')
    st.markdown('고른 팩터 하나를 **적용 방식별로** 봅니다 — ⓐ 구간을 나눠 샀다면 ⓑ 한쪽만 잘랐다면 '
                'ⓒ 다른 팩터를 하나 더 걸었다면 ⓓ 이산(예/아니오) 필터를 걸었다면.')
    opts = [f for _, f in fields]
    lab = {f: f'{_fname(f)}  ·  {g}' for g, f in fields}
    key = st.selectbox('팩터', opts, index=0, format_func=lambda f: lab.get(f, f), key='exh_fkey')
    nm = _fname(key)
    if thin.get(key):
        st.warning(f'⚠️ **{nm} 는 값이 있는 기간·종목이 얇습니다** — {thin[key]}. '
                   f'아래 숫자는 그 조건이 아니라 **그 기간·그 종목**을 고른 결과일 수 있습니다.')

    FD = _fx_rows(D, key)
    base = {m: _baseline(D, m) for m in mkts}

    # ⓐ 분위 띠 ────────────────────────────────────────────────
    st.markdown(f'#### ⓐ {nm} 를 {nb}구간으로 나눠 그 구간만 샀다면')
    rows_by_m = {m: _bins_of(FD, key, m, nb) for m in mkts}
    for m in mkts:
        st.markdown('- ' + _read_bins(rows_by_m[m], base.get(m, {}).get('BM_CAGR'), nm, MK[m]))
    fig = go.Figure()
    for m in mkts:
        r = rows_by_m[m]
        if not r:
            continue
        fig.add_trace(go.Bar(x=[x['구간'] for x in r], y=[x['CAGR'] for x in r], name=MK[m],
                             marker_color=COL[m], opacity=0.85,
                             text=[f"{float(x['CAGR']):.1f}%" for x in r], textposition='outside'))
        bm = base.get(m, {}).get('BM_CAGR')
        if bm is not None and np.isfinite(float(bm)):
            fig.add_hline(y=float(bm), line=dict(color=COL[m], width=1, dash='dot'),
                          annotation_text=f'{MK[m]} 지수 {float(bm):.1f}%',
                          annotation_position='top left' if m == 'KR' else 'top right',
                          annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color=COL[m])))
    if any(rows_by_m.values()):
        fig.update_layout(height=320, margin=dict(l=8, r=8, t=28, b=8), barmode='group',
                          yaxis=dict(title='연 수익률 CAGR (%)'),
                          xaxis=dict(title=f'{nm} 분위 구간 (왼쪽 = 값이 작은 쪽)'),
                          legend=dict(orientation='h', y=1.12))
        st.plotly_chart(fig, use_container_width=True)
    bt = [{'시장': MK[m], '구간': r['구간'], 'CAGR(%)': r['CAGR'], 'MDD(%)': r['MDD'],
           '매도(건)': int(r['매도']) if r['매도'] is not None and np.isfinite(float(r['매도'])) else None}
          for m in mkts for r in rows_by_m[m]]
    if bt:
        tsrc(SRC + f' · 1단계 ⓐ 분위 띠 · {nb}구간 · 단위 %/건', asof=_asof(D))
        st.dataframe(pd.DataFrame(bt), hide_index=True, filters=False,
                     column_config={c: _num(c) for c in ('CAGR(%)', 'MDD(%)')})
    st.caption('모든 칸은 실전 규칙 v1.9 의 매매 방식에서 **이 조건만 바꿔** 돌린 결과입니다. '
               '**중간이 뒤집히면**(예: 10% → 1% → 9% → 1%) 구간 하나가 좋아 보여도 우연일 수 있습니다 — '
               '다음 해에 같은 구간이 같은 성적을 낼 이유가 없기 때문입니다.')

    # ⓑ 임계 ───────────────────────────────────────────────────
    st.markdown(f'#### ⓑ {nm} 를 한쪽만 자른다면 — 어디서 잘라야 하나')
    fig2, any_cut = go.Figure(), False
    for m in mkts:
        cs = _cuts_of(FD, key, m)
        for side, dash in (('하위(값이 작은 쪽)', 'solid'), ('상위(값이 큰 쪽)', 'dash')):
            xs = [c for c in cs if c['쪽'] == side]
            if not xs:
                continue
            any_cut = True
            fig2.add_trace(go.Scatter(x=[c['x'] for c in xs], y=[c['CAGR'] for c in xs], mode='lines+markers',
                                      name=f'{MK[m]} {side}', line=dict(color=COL[m], dash=dash, width=2)))
        bm = base.get(m, {}).get('BM_CAGR')
        if bm is not None and np.isfinite(float(bm)):
            fig2.add_hline(y=float(bm), line=dict(color=COL[m], width=1, dash='dot'),
                           annotation_text=f'{MK[m]} 지수',
                           annotation_position='top left' if m == 'KR' else 'top right',
                           annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color=COL[m])))
    if any_cut:
        fig2.update_layout(height=320, margin=dict(l=8, r=8, t=28, b=8),
                           xaxis=dict(title='자르는 폭 (%) — 예: 20 = 그 쪽 20% 만 산다'),
                           yaxis=dict(title='연 수익률 CAGR (%)'), legend=dict(orientation='h', y=1.14))
        st.plotly_chart(fig2, use_container_width=True)
        tsrc(SRC + ' · 1단계 ⓑ 단측 임계 · 단위 %', asof=_asof(D))
        st.caption('**선이 평평한 구간(고원)이 넓으면** 어디서 자르든 비슷하다는 뜻이라 믿을 만합니다. '
                   '**한 점만 솟아 있으면** 그 숫자에 맞춘 것(과적합)일 가능성이 큽니다 — '
                   '옆 칸에서 성적이 뚝 떨어지는 규칙은 실전에서 그대로 나오지 않습니다.')
    else:
        st.caption('이 팩터의 단측 임계 칸이 아직 장부에 없습니다(확인 불가).')

    # ⓒ 짝 팩터 ────────────────────────────────────────────────
    #   ⚠️ 2단계는 2팩터(tag 2a)와 **3팩터**(2b)가 섞여 있다. 섞어서 '짝' 이라고 하면
    #   거짓말이 된다(12-16 실측: 'RS 상대강도' 줄의 최고 칸이 사실은 이익개선폭+RS+PER 3겹이었다).
    #   그래서 여기는 **2팩터 칸만** — 짝마다 25칸씩 고르게 들어가 짝끼리 그대로 비교된다.
    st.markdown(f'#### ⓒ {nm} 에 다른 팩터를 **하나만** 더 걸었다면 (2팩터 칸)')
    pair, n3 = [], 0
    for m in mkts:
        d2 = _valid(FD[(FD['market'] == m) & (FD['tag'] == '2a')], min_sell) if len(FD) else FD
        n3 += int(len(_valid(FD[(FD['market'] == m) & (FD['tag'] == '2b')], min_sell))) if len(FD) else 0
        if not len(d2):
            continue
        bm = base.get(m, {}).get('BM_CAGR')
        bmv = float(bm) if bm is not None and np.isfinite(float(bm)) else None
        buck: dict[str, list] = {}
        for _, r in d2.iterrows():
            for k2, _c in _parts(str(r['uid']).split('|')[-1]):
                if k2 != key:
                    buck.setdefault(k2, []).append(r)
        for k2, rs in buck.items():
            cg = np.array([float(x['CAGR']) for x in rs], float)
            bst = rs[int(np.argmax(cg))]
            pair.append({'시장': MK[m], '짝 팩터': _fname(k2),
                         '칸(개수)': len(rs),
                         '중앙 CAGR(%)': round(float(np.median(cg)), 2),
                         '최고 CAGR(%)': round(float(cg.max()), 2),
                         '최고 칸 MDD(%)': round(float(bst['MDD']), 2),
                         '지수 CAGR(%)': round(bmv, 2) if bmv is not None else None,
                         '지수 넘은 칸(개수)': int((cg > bmv).sum()) if bmv is not None else None,
                         '최고 칸 조건': _label(str(bst['uid']), EX)[1]})
    if pair:
        pf = pd.DataFrame(pair).sort_values(['시장', '중앙 CAGR(%)'], ascending=[True, False])
        tsrc(SRC + f' · 2단계 2팩터 칸(2a) 중 유효(매도 {min_sell}건 이상) · 단위 %/개', asof=_asof(D))
        st.dataframe(pf, hide_index=True,
                     column_config={c: _num(c) for c in pf.columns if c.endswith('(%)')})
        st.caption(f'{nm} **+ 그 팩터 하나**, 딱 두 겹인 칸만 모은 것입니다(짝마다 칸 수가 같아 짝끼리 비교됩니다). '
                   '중앙값은 그 짝이 평균적으로 어땠는지, 최고는 **가장 운 좋았던 한 칸**입니다 — '
                   '칸이 수십 개면 최고 한 칸은 우연으로도 나옵니다. 판단은 중앙값과 지수 CAGR 을 같이 보세요.'
                   + (f' 세 겹(3팩터) 칸 {n3:,}개는 여기서 빼고 아래 상위 목록에만 넣었습니다.' if n3 else ''))
    else:
        st.caption('2단계 2팩터 칸이 아직 없습니다(확인 불가).')

    # ⓓ 이산 필터 ──────────────────────────────────────────────
    st.markdown(f'#### ⓓ {nm} 에 이산(예/아니오) 필터를 걸었다면')
    dig_rows = []
    if len(FD):
        dd = _valid(FD[FD['stage'] == 3], min_sell)
        for _, r in dd.iterrows():
            flt = str(r['uid']).split('|')[-1]
            dig_rows.append({'시장': MK.get(r['market'], r['market']), '필터': flt,
                             'CAGR(%)': round(float(r['CAGR']), 2), 'MDD(%)': round(float(r['MDD']), 2),
                             '매도(건)': int(r['매도']) if np.isfinite(r['매도']) else None})
    if dig_rows:
        tsrc(SRC + ' · 3단계 이산 필터 · 단위 %/건', asof=_asof(D))
        st.dataframe(pd.DataFrame(dig_rows), hide_index=True,
                     column_config={c: _num(c) for c in ('CAGR(%)', 'MDD(%)')})
    else:
        st.info(f'**3단계(이산 필터)는 아직 돌지 않았습니다.** 장부에 3단계 칸이 0개입니다 — '
                f'{nm} 에 아래 필터를 걸었을 때의 성적은 **아직 확인 불가**입니다. '
                '1·2단계가 끝나면(아래 「다음 방향」의 남은 칸) 여기 숫자가 채워집니다.')
        if digital:
            st.markdown('계획된 이산 필터 ' + f'{len(digital)}개 — ' +
                        ' · '.join(_md(str(x[0])) for x in digital))

    # ⓔ 상위 칸 ────────────────────────────────────────────────
    with st.expander(f'{nm} 가 들어간 칸 중 성적 상위 15개'):
        d = _valid(FD[FD['market'].isin(mkts)], min_sell) if len(FD) else FD
        if not len(d):
            st.caption('해당하는 칸이 없습니다.')
        else:
            d = d.sort_values('CAGR', ascending=False).head(15)
            rr = [{'시장': MK.get(r['market'], r['market']), '전략 조건': _label(str(r['uid']), EX)[1],
                   'CAGR(%)': round(float(r['CAGR']), 2), 'MDD(%)': round(float(r['MDD']), 2),
                   '매도(건)': int(r['매도']) if np.isfinite(r['매도']) else None,
                   '상승장초과(%p)': r['장세_상승'], '횡보장초과(%p)': r['장세_횡보'], '하락장초과(%p)': r['장세_하락']}
                  for _, r in d.iterrows()]
            rf = pd.DataFrame(rr)
            tsrc(SRC + ' · 상위 15칸 · 단위 %/%p/건', asof=_asof(D))
            st.dataframe(rf, hide_index=True, filters=False,
                         column_config={c: _num(c) for c in rf.columns if c.endswith('(%)') or c.endswith('(%p)')})
            st.caption('**이 목록은 매수 후보가 아닙니다.** 2만 칸 중 상위만 모은 것이라, 운으로 올라온 칸이 섞여 있습니다. '
                       '그 칸이 진짜인지는 ⚠️ 신뢰도 점검의 PBO·DSR 로 봅니다.')


# ── 구역 5. 팩터 탐색 범위 ──────────────────────────────────────────
def _spectrum(D: dict, tsrc):
    EX = _ex()
    if EX is None:
        st.warning('⚠️ `research/exhaustive_search.py` 를 읽지 못해 탐색 격자를 **확인 불가**로 둡니다(추측하지 않습니다).')
        return
    T = D['tried']
    nb = getattr(EX, 'NB', 5)
    bins, cuts = list(getattr(EX, 'PCT_BINS', [])), [float(x) for x in getattr(EX, 'PCT_CUTS', [])]
    fields, thin = list(getattr(EX, 'FIELDS', [])), dict(getattr(EX, 'THIN', {}))
    tag_n = T['tag'].value_counts().to_dict() if len(T) else {}

    st.markdown('**임계값은 절대값이 아니라 그 주 유니버스 안의 분위수로 자릅니다.** '
                'PER 1분위가 1.45배·99분위가 650배라, 값으로 균등하게 자르면 30점 중 29점이 사실상 같은 조건이 됩니다. '
                '절대값으로 자르면 종목이 아니라 **시기**를 고르게 됩니다.')

    rows = []
    for g, f in fields:
        n_b = int(sum(1 for t in (T['uid'] if len(T) else []) if f'|1b|' in t and t.split('|')[-1].rsplit(':', 1)[0] == f))
        n_c = int(sum(1 for t in (T['uid'] if len(T) else []) if f'|1c|' in t and t.split('|')[-1].rsplit(':', 1)[0] == f))
        rows.append({'묶음': g, '팩터': _fname(f), '키': f,
                     '띠 칸': n_b, '단측 임계 칸': n_c,
                     '커버리지 주의': thin.get(f, '')})
    tsrc('research/exhaustive_search.FIELDS · THIN · 실측 칸 수는 tried.jsonl', asof=_asof(D))
    st.dataframe(pd.DataFrame(rows), hide_index=True, height=min(620, 60 + 30 * len(rows)))
    st.caption('“커버리지 주의” 가 적힌 팩터는 값이 있는 기간·종목이 얇아, 그 조건이 아니라 **그 기간·그 종목**을 고르게 될 수 있습니다. '
               '빼지 않고 돌리되 여기에 적어 둡니다.')

    grid = [
        {'단계': '1단계 ① 분위 띠', '방식': '전수',
         '격자': f'{nb}분위 띠 — ' + ' · '.join(f'{int(a*100)}~{int(b*100)}%' for a, b in bins),
         '필드당 칸': len(bins), '실측 칸': tag_n.get('1b', 0),
         '질문': '이 구간만 사면? (1분위와 3분위를 따로 본다 — 단조인지 U자인지)'},
        {'단계': '1단계 ② 단측 임계', '방식': '전수',
         '격자': f'분위 {min(cuts) if cuts else "-"}~{max(cuts) if cuts else "-"} 를 {len(cuts)}점 × 상위·하위 양방향',
         '필드당 칸': len(cuts) * 2, '실측 칸': tag_n.get('1c', 0),
         '질문': '이 값 이상(이하)을 사면?'},
        {'단계': '2단계 ⓐ 2팩터 격자', '방식': '전수',
         '격자': f'{len(fields)}개 팩터 전 쌍 × {nb}×{nb} 구간',
         '필드당 칸': nb * nb, '실측 칸': tag_n.get('2a', 0),
         '질문': '두 팩터를 조밀하게 교차하면?'},
        {'단계': '2단계 ⓑ 3팩터', '방식': '가지치기 (앞 단계 생존만)',
         '격자': f'자리표를 지배한 쌍 상위 {getattr(EX, "S2_MAX_PAIRS_FOR_TRIPLE", "-")}개 × 남은 팩터 × {nb} 구간',
         '필드당 칸': nb, '실측 칸': tag_n.get('2b', 0),
         '질문': '세 번째를 얹으면 나아지나? (전 조합은 192,500칸 = 73시간이라 못 돈다)'},
        {'단계': '3단계 이산 필터', '방식': '전수 (크기 1~3)',
         '격자': f'이산 조건 {len(getattr(EX, "DIGITAL", []))}개의 1~3개 조합 × 생존 전략 {getattr(EX, "S3_BASES", "-")}개',
         '필드당 칸': None, '실측 칸': tag_n.get('3', 0),
         '질문': '흑자전환·이익가속·신고가 같은 0/1 조건을 더하면?'},
        {'단계': '4단계 포트폴리오 규칙', '방식': '축별 전수 + 난수 표본',
         '격자': f'축 {len(getattr(EX, "AX_ORDER", []))}개 하나씩 전수(민감도) + 움직인 축만 난수 {getattr(EX, "S4_RANDOM", "-")}개',
         '필드당 칸': None, '실측 칸': tag_n.get('4a', 0) + tag_n.get('4b', 0),
         '질문': '같은 종목을 골라도 손절·비중·리밸런싱을 바꾸면?'},
    ]
    # '질문' 은 표의 마지막 열로 두면 폭이 넘쳐 오른쪽이 잘렸다(2026-12-16 실측 1440px).
    #   숫자는 표에, 문장은 표 위 목록으로 나눈다.
    st.markdown('\n'.join(f"- **{_md(g['단계'])}** — {_md(g.pop('질문'))}" for g in grid))
    tsrc('research/exhaustive_search.py 계획표(plan) · 실측 칸은 tried.jsonl', asof=_asof(D))
    gdf = pd.DataFrame(grid)
    gdf['필드당 칸'] = gdf['필드당 칸'].astype('Int64')   # None 이 섞여 5.0·18.0 으로 보였다(2026-12-16)
    st.dataframe(gdf, hide_index=True, filters=False)
    st.caption('**전수는 “모든 조합”이 아닙니다.** 15축 기본 후보만 전 조합 7,166만 개(≈3,200년)라, '
               '여기서 “전수”는 *단계를 나눠 한 단계의 결론으로 다음 단계의 격자를 좁히는 것*을 뜻합니다. '
               '계획표는 돌리기 **전에** 전부 열거되고 길이가 유한합니다.')

    with st.expander('이 화면과 헷갈리기 쉬운 다른 탐색 — 팩터 곡선(factor_curve)'):
        st.markdown(
            f'- **이 화면(전수 탐색)**: 분위 {nb}띠 + 단측 임계 {len(cuts)}점 × 양방향 = 팩터당 {len(bins) + len(cuts) * 2}칸. '
            '질문은 “이 **구간만** 사면?”\n'
            '- **팩터 곡선** `research/factor_curve.py`: 분위 0.02~0.98 사이 **30점**을 조밀하게 찍어 '
            '곡선의 *모양*(고원폭·인접안정·톱니·단조성)을 본다. 질문은 “이 값 **이상**을 사면?”\n'
            '- 둘은 **다른 질문이고 다른 산출물**이다(`results/factor_curve_*.json`). 이 화면의 숫자와 섞어 읽으면 틀린다. '
            '임계값 곡선에서는 U자·비단조가 안 보이고, 띠에서는 고원의 폭이 안 보인다.')


# ── 구역 6. 신뢰도 점검 ─────────────────────────────────────────────
def _trust(D: dict, min_sell: int, tsrc):
    S, T = D['summary'], D['tried']
    val = S.get('검증') or {}
    how, stages, finals = val.get('방법') or {}, val.get('단계') or {}, val.get('결선') or []

    st.markdown('#### 🎲 PBO — 고른 전략이 다른 기간에서 평균 이하로 떨어질 확률')
    if stages:
        fig = go.Figure()
        ks = list(stages)
        fig.add_trace(go.Bar(x=ks, y=[(stages[k].get('PBO') or {}).get('pbo') for k in ks],
                             marker_color=['#16A34A' if ((stages[k].get('PBO') or {}).get('pbo') or 1) < 0.3
                                           else '#F59E0B' if ((stages[k].get('PBO') or {}).get('pbo') or 1) < 0.5
                                           else '#DC2626' for k in ks],
                             text=[f"{(stages[k].get('PBO') or {}).get('pbo', 0):.1%}" for k in ks],
                             textposition='outside', name='PBO'))
        # annotation_position='right' 은 글자가 그림 밖으로 나가 **잘렸다**(2026-12-16 실측 1440px).
        #   'top left' 로 안쪽에 둔다.
        fig.add_hline(y=0.5, line=dict(color='#DC2626', width=1, dash='dash'),
                      annotation_text='50% = 동전 던지기', annotation_position='top left',
                      annotation=dict(font=dict(size=11, color='#DC2626')))
        fig.update_layout(height=280, margin=dict(l=8, r=8, t=8, b=8), showlegend=False,
                          yaxis=dict(title='PBO', tickformat='.0%', range=[0, 1]))
        st.plotly_chart(fig, use_container_width=True)
        tsrc(SRC + ' · PBO = CSCV(16조각 · C(16,8)=12,870 분할) · 월간 수익률', asof=_asof(D))
        st.caption('0 에 가까울수록 좋다. **0.5 를 넘으면 그 단계에서 1등을 고르는 일 자체가 동전 던지기보다 못하다**는 뜻이다 — '
                   '그 단계 결과로는 전략을 고르면 안 된다. 같이 적은 `IS→OOS 기울기`가 음수면, '
                   '학습 구간에서 잘 고를수록 다른 구간에서 더 나빴다는 뜻이다.')

        st.markdown('#### 📐 DSR — 시도 횟수를 보정한 샤프')
        drow = [{'시장·단계': k, '시도 N': stages[k].get('시도'),
                 '실제 샤프': (stages[k].get('DSR') or {}).get('sr'),
                 '운만으로 기대되는 최대 샤프': (stages[k].get('DSR') or {}).get('sr0'),
                 'DSR': (stages[k].get('DSR') or {}).get('dsr')} for k in ks]
        tsrc(SRC + ' · DSR = Bailey·López de Prado (2014)', asof=_asof(D))
        st.dataframe(pd.DataFrame(drow), filters=False, hide_index=True,
                     column_config={c: _num(c, '%.3f') for c in ('실제 샤프', '운만으로 기대되는 최대 샤프', 'DSR')})
        st.caption('“운만으로 기대되는 최대 샤프”가 **실제 샤프보다 크면** 1등의 성적은 시도 횟수로 설명된다 — DSR 이 0 쪽으로 떨어진다. '
                   '칸을 더 많이 돌릴수록 이 기준은 저절로 높아진다. 그래서 시도 장부를 지우지 않는다.')

    st.markdown('#### 🧾 검증 방법 — 쓰는 것과 **쓰지 않는 것**')
    if how:
        # 표로 그렸더니 AgGrid 가 '내용'을 360px 에서 '…'로 잘라(2026-12-16 실측) 방법 설명이 읽히지 않았다.
        #   종목 목록이 아니라 방법 설명이므로 목록으로 적는다(값 안의 ** 도 굵게 살아난다).
        st.markdown('\n'.join(f'- **{k}** — {_md(v)}' for k, v in how.items()))
        tsrc(SRC, asof=_asof(D))
    st.caption('단순 시계열 반분할(2017~21 vs 22~26)은 쓰지 않는다. 하락장이 몇 번 안 드는 짧은 표본을 둘로 쪼개면 '
               '뒷 토막은 “검증”이 아니라 **다른 한 장세**이고, 그 구간은 사실상 사건 하나(N=1)다. '
               '대신 ① PBO ② DSR ③ 종목 해시 반분할(기간이 아니라 **종목**이 외표본) ④ 장세 3구간 전부에서의 초과수익을 본다.')

    # 결선 — 개별 검증을 실제로 받은 전략
    st.markdown('#### 🥇 결선 — 개별 검증(종목 반분할·장세)을 **실제로 받은** 전략')
    if not finals:
        st.info('아직 결선에 오른 전략이 없습니다. 단계가 끝나야 결선이 열립니다.')
        return
    EX = _ex()
    rows = []
    for f in finals:
        h = f.get('반분할') or {}
        a, b = h.get('A') or {}, h.get('B') or {}
        rows.append({'시장': MK.get(f.get('market'), f.get('market')),
                     '전략 조건': _final_label(f, D, EX),
                     '단계': STAGE_TXT.get(int(f.get('stage') or 0), '-'),
                     'CAGR(%)': f.get('CAGR'), 'MDD(%)': f.get('MDD'), '샤프': f.get('Sharpe'),
                     '승률(%)': round(float(f['승률']), 1) if f.get('승률') is not None else None,
                     '장세 전부 초과': '✅' if f.get('장세합격') else '❌',
                     'A반쪽 CAGR(%)': a.get('CAGR'), 'B반쪽 CAGR(%)': b.get('CAGR'),
                     '반쪽 둘 다 +': ('✅' if h.get('둘다양수') else '❌') if h else '-',
                     'v1.9 지배': '✅' if f.get('v19지배') else '❌',
                     '지수 지배': '✅' if f.get('BM지배') else '❌',
                     '조합 키': f.get('이름') or '-'})   # 상위 전략 표와 같은 기계용 키(맨 오른쪽)
    df = pd.DataFrame(rows)
    npass = int((df['장세 전부 초과'] == '✅').sum())
    st.markdown(f'결선 {len(df)}건 · 장세 세 구간을 **전부** 넘은 전략 **{npass}건**')
    tsrc(SRC + ' · 결선 = 자리표 지배 · 파레토 앞면 중 개별 검증 대상 · 단위 %', asof=_asof(D))
    st.dataframe(df, hide_index=True, height=min(620, 60 + 30 * len(df)),
                 column_config={c: _num(c) for c in df.columns if c.endswith('(%)')})
    st.caption('반쪽 A·B = 종목 코드 해시로 유니버스를 둘로 가르고 같은 규칙을 양쪽에 돌린 결과다. '
               '한쪽에서만 되는 규칙은 그 종목들에 맞춘 것이다. '
               '⚠️ RS 백분위는 각 반쪽 **안에서 다시** 매겨지므로(분모가 반), 완전히 같은 규칙이 아니라 "같은 뜻의 규칙"이다. '
               '“지배”는 CAGR 이 더 높으면서 MDD 도 더 얕다는 뜻이다. '
               '**결선에 올랐다는 것은 더 볼 가치가 있다는 뜻이지, 실전에 쓸 수 있다는 뜻이 아니다** — '
               '실전 규칙 교체는 사전 등록(`research/*_prereg_*.md`) 뒤 따로 결정한다.')


# ── 구역 7. 다음 탐색 방향 ──────────────────────────────────────────
def _next(D: dict, min_sell: int):
    S, T = D['summary'], D['tried']
    prog = (S.get('진행') or {}) if isinstance(S.get('진행'), dict) else {}
    stages = (S.get('검증') or {}).get('단계') or {}
    out = []
    for v in prog.values():
        if isinstance(v, dict) and (v.get('left') or 0) > 0:
            out.append(f"**{MK.get(v.get('market'), v.get('market'))} {STAGE_TXT.get(int(v.get('stage') or 0), '')}** — "
                       f"남은 {int(v['left']):,}칸을 마저 돌린다(계획표는 유한하고 끝나면 멈춘다).")
    for k, v in stages.items():
        p = (v.get('PBO') or {}).get('pbo')
        if p is not None and p >= 0.5:
            out.append(f"**{k}** — PBO {p:.0%}. 이 단계 결과로는 전략을 고르지 않는다. "
                       f"다음 단계로 넘길 생존자를 이 단계에서 뽑는 것 자체를 재검토해야 한다.")
        d = (v.get('DSR') or {}).get('dsr')
        if d is not None and d < 0.1:
            out.append(f"**{k}** — DSR {d:.3f}. 1등의 샤프가 시도 횟수({v.get('시도'):,}번)로 설명된다. "
                       f"칸을 더 늘리면 기준만 높아진다 — 팩터를 **더 넓게** 말고 **다르게** 봐야 한다.")
    for m in ('KR', 'US'):
        d = _valid(T[T['market'] == m], min_sell) if len(T) else pd.DataFrame()
        bm = _baseline(D, m).get('BM_CAGR')
        if len(d) and bm is not None and np.isfinite(float(bm or np.nan)) and float(d['CAGR'].median()) < float(bm):
            out.append(f"**{MK[m]}** — 유효 {len(d):,}칸의 **중앙** CAGR {float(d['CAGR'].median()):.1f}% < 지수 {float(bm):.1f}%. "
                       f"분포의 가운데가 지수 아래면, 상위 칸이 좋아 보이는 것은 꼬리를 고른 결과일 수 있다.")
    if not out:
        out.append('계획표가 비었고 경고 지표도 없습니다. 새 축을 열려면 `PLAN_VER` 를 올려야 하고, '
                   '그러면 uid 가 바뀌어 처음부터 다시 돕니다.')
    for s in out:
        st.markdown('- ' + s)
    st.caption('이 목록은 장부와 검증 지표에서 **기계적으로** 뽑은 것이고, 어느 전략을 사라는 뜻이 아닙니다. '
               '다음에 무엇을 더 재 볼지에 대한 제안입니다.')


# ── 진입 ────────────────────────────────────────────────────────────
def render(tsrc, market: str | None = None):
    """전수 탐색 결과 화면. `tsrc(label, path=)` = 표 위에 '출처 · 마지막 갱신' 을 다는 콜백."""
    st.caption('🔭 **전수 탐색 결과** — 규칙 조합을 기계적으로 돌려 본 **연구 기록**입니다. '
               '여기 있는 수치는 전부 과거 성적이고, 실전에 쓰는 규칙이 아닙니다. '
               '개별 종목에 대한 매수·매도 권유가 아닙니다.')

    if not os.path.exists(TRIED) and not os.path.exists(SUMMARY):
        st.info('아직 탐색 결과가 없습니다. `results/exhaustive/` 가 비어 있습니다 — '
                '`research/exhaustive_search.py` 가 한 번 돌면 이 화면이 채워집니다.')
        return
    try:
        D = _load(_mtimes())
    except Exception as e:                       # 장부가 통째로 깨져도 화면 전체가 죽지 않게
        st.error(f'장부를 읽지 못했습니다 — {type(e).__name__}: {e}')
        return
    if not len(D['tried']) and not (D['summary'] or {}):
        st.info('읽을 수 있는 기록이 없습니다(빈 파일이거나 모든 줄이 손상).')
        return

    EX = _ex()
    MIN_SELL = int(getattr(EX, 'MIN_SELL', 30)) if EX else 30

    _kpi(D, tsrc)
    st.divider()

    # 컨트롤 — 차트는 표 안 필터가 닿지 않으므로 **구역 전체에 한 줄만** 둔다(CLAUDE.md: 표마다 위젯 금지)
    T = D['tried']
    have_m = [m for m in ('KR', 'US') if len(T) and (T['market'] == m).any()]
    have_s = sorted({int(s) for s in T['stage'].dropna().unique() if s > 0}) if len(T) else []
    c = st.columns([1.3, 1.6, 2.1])      # 칩이 잘리지 않는 폭(실측) — 최소 매도 건수는 칩 5개라 넓다
    # 기본값은 사이트 상단 시장 선택(_GMKT)을 따른다 — 탭을 옮길 때 보던 시장이 바뀌지 않게.
    #   (CLAUDE.md '시장 선택은 _GMKT 하나'. 이 탭은 그 줄이 보이지 않는 자리라 칩을 두되 씨앗은 _GMKT 다.)
    _opt = ['전체'] + [MK[m] for m in have_m]
    _dflt = MK.get(market, '전체') if market in MK else '전체'
    msel = c[0].segmented_control('시장', _opt, default=_dflt if _dflt in _opt else '전체', key='exh_mkt') or '전체'
    ssel = c[1].pills('단계', [STAGE_TXT[s] for s in have_s], selection_mode='multi', default=None, key='exh_stage') or []
    # 택1 = segmented_control (사이트 공통 컨트롤 표준 — selectbox 는 항목 10개+ 일 때만)
    mins = c[2].segmented_control('최소 매도 건수(건)', [MIN_SELL, 50, 100, 200, 500], default=MIN_SELL,
                                  key='exh_minsell', format_func=lambda v: f'{v:,}',
                                  help=f'매도 {MIN_SELL}건 미만은 성적으로 세지 않습니다(우연입니다). 더 올리면 표본이 두꺼운 칸만 남습니다.') or MIN_SELL
    mkts = have_m if msel == '전체' else [m for m in have_m if MK[m] == msel]
    stages = [s for s in have_s if STAGE_TXT[s] in ssel]

    _by_market(D, int(mins), tsrc)
    st.divider()

    # 맨 앞은 **팩터별 보기** — 사람이 던지는 질문('PER 은 어떤데?')이 먼저고, 실험 보고는 그 다음이다(12-16 차니)
    t0, t1, t2, t3, t4, t5 = st.tabs(['🧩 팩터별 보기', '📊 성과 분포', '🏆 상위 전략',
                                      '🧬 팩터 탐색 범위', '⚠️ 신뢰도 점검', '🧭 다음 방향'])
    with t0:
        _factor(D, mkts, int(mins), tsrc)
    with t1:
        _charts(D, mkts, stages, int(mins), tsrc)
    with t2:
        _tops(D, mkts, stages, int(mins), tsrc)
    with t3:
        _spectrum(D, tsrc)
    with t4:
        _trust(D, int(mins), tsrc)
    with t5:
        _next(D, int(mins))

    if os.path.exists(REPORT):
        with st.expander('📄 누적 보고서 원문 (REPORT.md)'):
            try:
                st.markdown(open(REPORT, encoding='utf-8').read()[:60000])
            except Exception as e:
                st.caption(f'보고서를 읽지 못했습니다 — {type(e).__name__}')
