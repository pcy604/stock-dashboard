# -*- coding: utf-8 -*-
"""팩터 정밀 격자 — 10·20분위 · 절대값 구간 · 상·하한 민감도 (2026-12-17).

**왜 따로 만드나.** `exhaustive_search.py` 의 계획표 p2 는 uid 몸통에 띠 번호를 `per:3` 처럼
적고, 그 번호를 **전역 NB=5** 로 푼다(`PCT_BINS[v]`). 같은 파일에 10분위를 넣으면 `per:3` 이
두 가지 뜻이 되어 **2만 칸 장부 전체가 애매해진다.** 그래서 판(VER)·파일·요약을 전부 나눈다.
  - 기존 장부 `results/exhaustive/tried.jsonl` 은 **읽지도 쓰지도 않는다.**
  - 이 파일의 산출물은 `results/exhaustive/fine.jsonl` · `fine_summary.json` · `fine_bins.json`.

**무엇을 답하나.** 분석마다 묻는 질문이 다르다 — 화면에서도 섞지 않는다.
  q10·q20  그 주 유니버스 안에서 팩터 분포의 **어느 구간**이 좋았나 (5분위보다 잘게)
  abs      PER 15배처럼 **실제 숫자**의 어느 범위가 좋았나
  cap/flr  특정 값 **이하(이상)로 제한**하면 성적이 어떻게 변하나 (한 점이 아니라 곡선)

**지키는 것.**
  ① 5분위 결과를 쪼개서 10·20분위인 척하지 않는다 — 칸마다 **실제로 백테스트를 돌린다.**
  ② 구간 경계는 **[lo, hi)** 반열림이다. 10 은 `10~15` 에 들어간다(중복·누락 없음).
     엔진의 `between` 은 양끝 포함이라 쓰지 않고 `>=lo` 와 `<hi` 두 조건을 건다.
  ③ 절대값 구간은 팩터마다 다르게 정의한다(ABS). PER 의 눈금을 ROE 에 강요하지 않는다.
  ④ 자리표(v1.9)와 벤치마크를 이 장부에도 같이 적는다 — 다른 파일을 봐야 해석되는 숫자를 남기지 않는다.
  ⑤ 돌린 칸은 uid 로 건너뛴다(이어 돌리기). 기존 줄은 **덮어쓰지 않는다**.

**다중검정.** 이 격자는 시도 수를 크게 늘린다(실제 1,592칸). 그래서 요약에 시도 수를
따로 적고, 화면이 '기존 장부 + 신규 N' 을 합쳐 DSR 문턱을 다시 보도록 한다.
최고 수익률 한 칸을 최적 조건이라고 부르지 않는다.
⚠️ 2026-12-18 현재 `summary.json` 의 DSR 시도 N 에는 이 칸들이 **아직 안 들어 있다**
(화면 ⚠️ 신뢰도 점검이 그렇게 경고한다). 넣을지는 미결 — `docs/현황.md`.

**돌리는 법.** 워크플로에 걸지 않았다 — **손으로** 돌린다. 산출물(특히 `fine_bins.json` 204KB)은
패널이 바뀌면 내용이 달라져, 매일 돌리면 저장소가 그만큼 불어난다(CLAUDE.md 저장소 경량화).
    python3 research/factor_fine.py --estimate            # 칸 수·예상 시간만
    python3 research/factor_fine.py --budget 5400         # 그 초만큼 돌리고 멈춘다(이어 돌리기)
    python3 research/factor_fine.py --markets KR
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

OUT = os.path.join(ROOT, 'results', 'exhaustive')
FINE = os.path.join(OUT, 'fine.jsonl')
FSUM = os.path.join(OUT, 'fine_summary.json')
FBINS = os.path.join(OUT, 'fine_bins.json')

VER = 'p3f'                # 판 — 12-20: 주 탐색 p3 와 같은 측정 조건(manifest 종료일·데이터 지문)에서만 돈다. f1 은 archive_p2/
#   uid 머리 'p3f|' 는 exhaustive_search._fine_n 이 DSR 시도 N 에 넣는 열쇠다 — 바꾸면 거기도 같이.
MARKETS = ('KR', 'US')
NBS = (10, 20)             # 정밀 분위. 5분위는 기존 장부(tried.jsonl 1b)를 그대로 쓴다 — 중복 계산 금지
MIN_SELL = 30              # 매도 n건 미만은 '성적' 이 아니다(기존 장부와 같은 기준)

# ── 절대값 구간 — 팩터마다 눈금이 다르다 ────────────────────────────
#   [lo, hi) 반열림. hi=None 은 상한 없음.
#   PER 10~50 은 차니 지시대로 **5배 단위**. 그 바깥은 꼬리라 넓게 묶는다(칸이 비면 성적이 아니다).
ABS: dict[str, list] = {
    'per':     [(0, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 35), (35, 40),
                (40, 45), (45, 50), (50, 75), (75, 100), (100, 200), (200, 500), (500, None)],
    'pbr':     [(0, 0.5), (0.5, 1), (1, 1.5), (1.5, 2), (2, 3), (3, 5), (5, 10), (10, None)],
    'psr':     [(0, 0.5), (0.5, 1), (1, 2), (2, 3), (3, 5), (5, 10), (10, 20), (20, None)],
    'roe':     [(None, 0), (0, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, None)],
    'opm':     [(None, 0), (0, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, None)],
    'rev_yoy': [(None, 0), (0, 10), (10, 20), (20, 30), (30, 50), (50, 100), (100, None)],
    'op_yoy':  [(None, 0), (0, 20), (20, 50), (50, 100), (100, 200), (200, None)],
    'debt':    [(0, 30), (30, 60), (60, 100), (100, 150), (150, 200), (200, None)],
}
# ── 한쪽 제한 민감도 ────────────────────────────────────────────────
#   cap = '이 값 이하만 산다'(싼 것·안전한 것), flr = '이 값 이상만 산다'(좋은 것·빠른 것).
#   팩터의 뜻에 맞는 쪽만 돌린다 — PER 에 하한, ROE 에 상한은 묻는 사람이 없다.
#   None = 제한 없음(비교용 기준선).
CAPS: dict[str, list] = {
    'per': [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 75, 100, 150, 200, None],
    'pbr': [0.5, 0.8, 1, 1.5, 2, 3, 5, 10, None],
    'psr': [0.5, 1, 1.5, 2, 3, 5, 10, 20, None],
    'debt': [30, 50, 80, 100, 150, 200, None],
}
FLRS: dict[str, list] = {
    'roe':     [0, 5, 10, 15, 20, 25, 30, None],
    'opm':     [0, 5, 10, 15, 20, 25, 30, None],
    'rev_yoy': [0, 5, 10, 20, 30, 50, 100, None],
    'op_yoy':  [0, 10, 20, 50, 100, 200, None],
}
_SLIM = ('CAGR', 'MDD', 'Sharpe', '승률', '매도', 'BM_CAGR')


# ── 탐색기 재사용 — 엔진·자리표·장세 계산을 다시 만들지 않는다 ────────
def _ex():
    sp = importlib.util.spec_from_file_location('_ex_fine', os.path.join(ROOT, 'research', 'exhaustive_search.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _num(x):
    try:
        f = float(x)
        return None if not np.isfinite(f) else round(f, 4)
    except Exception:
        return None


# ── uid 문법 ────────────────────────────────────────────────────────
#   {VER}|{kind}|{market}|{body}
#     0     base                      자리표(지금 실전 규칙 v1.9)
#     q10   per:3                     10분위 중 4번째 띠(0부터)
#     q20   per:17                    20분위 중 18번째 띠
#     abs   per:10~15 · per:500~ · roe:~0     [lo, hi) 반열림. 빈쪽은 제한 없음
#     cap   per<=15 · per<=            '이하만 산다'. 값이 없으면 제한 없음
#     flr   roe>=10 · roe>=            '이상만 산다'
def uid_of(kind: str, market: str, body: str) -> str:
    return f'{VER}|{kind}|{market}|{body}'


def _abs_body(f: str, lo, hi) -> str:
    return f'{f}:{"" if lo is None else lo}~{"" if hi is None else hi}'


def meta_of(uid: str) -> dict:
    """uid → 그 칸이 무엇인지. 명세를 파일에 적지 않고 **언제든 다시 만든다**(기존 장부와 같은 방식)."""
    p = str(uid).split('|')
    if len(p) < 4:
        return {}
    ver, kind, mk, body = p[0], p[1], p[2], '|'.join(p[3:])
    o = dict(uid=uid, ver=ver, kind=kind, market=mk, 몸통=body)
    if kind == '0':
        return dict(o, 필드=None, 이름='출발 v1.9', 종류='자리표')
    if kind in ('q10', 'q20'):
        f, _, b = body.rpartition(':')
        nb = int(kind[1:])
        i = int(b)
        return dict(o, 필드=f, 구간=i, 구간수=nb, 종류=f'{nb}분위 띠',
                    하한=round(i / nb, 4), 상한=round((i + 1) / nb, 4),
                    이름=f'{f} {int(i / nb * 100)}~{int((i + 1) / nb * 100)}분위')
    if kind == 'abs':
        f, _, b = body.rpartition(':')
        lo, _, hi = b.partition('~')
        lo = float(lo) if lo else None
        hi = float(hi) if hi else None
        return dict(o, 필드=f, 종류='절대값 구간', 절대하한=lo, 절대상한=hi,
                    이름=f'{f} {"" if lo is None else lo}~{"" if hi is None else hi}')
    if kind in ('cap', 'flr'):
        op = '<=' if kind == 'cap' else '>='
        f, _, v = body.partition(op)
        val = float(v) if v else None
        return dict(o, 필드=f, 종류=('상한 민감도' if kind == 'cap' else '하한 민감도'),
                    제한=val, 이름=(f'{f} 제한 없음' if val is None else f'{f} {op} {val}'))
    return o


def spec_of(uid: str, base: dict, EX):
    """uid → 백테스트 명세. 자리표 위에 **조건 한 겹만** 얹는다(기존 장부와 같은 base·유동성 필터)."""
    m = meta_of(uid)
    if not m:
        return None
    s = copy.deepcopy(base)
    if m['kind'] == '0':
        return s
    FS = EX._mod('factor_search')
    f = m['필드']
    conds: list[dict] = []
    if m['kind'] in ('q10', 'q20'):
        conds = [dict(field=f, op='pct_between', value=[m['하한'], m['상한']])]
    elif m['kind'] == 'abs':
        # 엔진의 between 은 양끝 포함이라 경계가 겹친다 → >=lo 와 <hi 로 **반열림**을 만든다
        if m['절대하한'] is not None:
            conds.append(dict(field=f, op='>=', value=m['절대하한']))
        if m['절대상한'] is not None:
            conds.append(dict(field=f, op='<', value=m['절대상한']))
    elif m['kind'] == 'cap':
        if m['제한'] is not None:
            conds = [dict(field=f, op='<=', value=m['제한'])]
    elif m['kind'] == 'flr':
        if m['제한'] is not None:
            conds = [dict(field=f, op='>=', value=m['제한'])]
    s['filters'] = FS._liq_filter(base) + conds
    s['logic'] = ''
    return s


# ── 계획표 ──────────────────────────────────────────────────────────
def plan(market: str) -> list[str]:
    """돌 칸 전부. 순서 = 싼 것·답이 급한 것 먼저(중간에 멈춰도 쓸 수 있게)."""
    EX = None
    out = [uid_of('0', market, 'base')]
    # ① PER 절대값·상한 — 차니가 가장 구체적으로 물은 것
    for lo, hi in ABS['per']:
        out.append(uid_of('abs', market, _abs_body('per', lo, hi)))
    for v in CAPS['per']:
        out.append(uid_of('cap', market, f'per<={"" if v is None else v}'))
    # ② 나머지 팩터의 절대값·한쪽 제한
    for f, bins in ABS.items():
        if f == 'per':
            continue
        for lo, hi in bins:
            out.append(uid_of('abs', market, _abs_body(f, lo, hi)))
    for f, vals in CAPS.items():
        if f == 'per':
            continue
        for v in vals:
            out.append(uid_of('cap', market, f'{f}<={"" if v is None else v}'))
    for f, vals in FLRS.items():
        for v in vals:
            out.append(uid_of('flr', market, f'{f}>={"" if v is None else v}'))
    # ③ 22개 팩터 10·20분위 — 분량이 가장 크다. 10분위 먼저(쓸모가 크다)
    EX = EX or _ex()
    for nb in NBS:
        for _g, f in EX.FIELDS:
            for i in range(nb):
                out.append(uid_of(f'q{nb}', market, f'{f}:{i}'))
    seen, uniq = set(), []
    for u in out:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return uniq


# ── 구간 실태 — 백테스트가 아니라 **패널에서 세는** 숫자 ─────────────
def bin_facts(P, f: str, market: str) -> dict:
    """팩터별 구간 실태: 실제 값 범위 · 주당 평균 종목 수 · 커버리지.

    성적(백테스트)과 섞지 않는다 — '표본이 충분한가' 를 따로 답하기 위한 숫자다.
    유니버스 = 그 주 시총 하한을 넘은 종목(엔진 RS 분모와 같다).
    """
    try:
        M = P.get(f) if f not in ('per', 'pbr', 'psr', 'roe', 'opm', 'rev_yoy', 'op_yoy', 'debt') else P.base(f)
    except Exception:
        return {}
    univ = (P.base('marcap') >= P.univ_floor).to_numpy()
    X = M.to_numpy(float).copy()
    X[~univ] = np.nan
    fin = np.isfinite(X)
    out: dict = {'주': int(len(P.dates)), '유니버스칸': int(univ.sum()),
                 '값있는칸': int(fin.sum()),
                 '커버리지(%)': round(float(fin.sum()) / max(1, int(univ.sum())) * 100, 1)}
    # 분위 띠 — 주마다 분위를 매긴 뒤 띠별 종목 수와 값 범위(기간 중앙값)
    R = pd.DataFrame(X, index=M.index, columns=M.columns).rank(axis=1, pct=True, na_option='keep').to_numpy(float)
    for nb in (5,) + tuple(NBS):
        rows = []
        for i in range(nb):
            k = fin & (R > i / nb) & (R <= (i + 1) / nb) if i else fin & (R <= 1 / nb)
            per_week = k.sum(axis=1)
            vals = X[k]
            rows.append({'구간': i,
                         '주당 종목(중앙)': float(np.median(per_week[per_week > 0])) if (per_week > 0).any() else 0.0,
                         '값 하한(중앙)': _num(np.nanpercentile(vals, 1)) if vals.size else None,
                         '값 상한(중앙)': _num(np.nanpercentile(vals, 99)) if vals.size else None,
                         '칸': int(k.sum())})
        out[f'q{nb}'] = rows
    if f in ABS:
        rows = []
        for lo, hi in ABS[f]:
            k = fin.copy()
            if lo is not None:
                k &= X >= lo
            if hi is not None:
                k &= X < hi
            per_week = k.sum(axis=1)
            rows.append({'하한': lo, '상한': hi, '칸': int(k.sum()),
                         '주당 종목(중앙)': float(np.median(per_week[per_week > 0])) if (per_week > 0).any() else 0.0})
        out['abs'] = rows
    return out


def per_states(P) -> dict:
    """PER 상태 분류 — 정상 · 적자(순이익 양수 아님) · 재무 없음.

    패널은 `per = 시총 ÷ TTM순이익` 을 **순이익 > 0 일 때만** 적는다(quant_panel). 그래서 빈칸은
    '적자' 와 '재무가 아예 없음' 이 섞여 있다. 둘을 **PSR(매출 기준)의 유무**로 가른다 —
    매출은 아는데 PER 이 없으면 순이익이 양수가 아닌 것이고, 둘 다 없으면 재무 자체가 없다.
    ⚠️ 순이익만 결측인 경우는 ②에 섞인다. 그래서 ②의 이름을 '적자' 가 아니라 '적자·순이익 결측' 으로 둔다.
    음수 PER 은 패널 설계상 생길 수 없다(실측 0건) — 저PER 그룹에 적자가 섞일 염려는 없다.
    """
    univ = (P.base('marcap') >= P.univ_floor).to_numpy()
    per = np.isfinite(P.base('per').to_numpy(float))
    psr = np.isfinite(P.base('psr').to_numpy(float))
    n = int(univ.sum()) or 1
    yrs = pd.Index(P.dates).year
    by_year = []
    for y in sorted(set(yrs)):
        k = (yrs == y)
        u = int(univ[k].sum())
        if not u:
            continue
        by_year.append({'연도': int(y), '유니버스칸': u,
                        '정상(%)': round(float((univ[k] & per[k]).sum()) / u * 100, 1),
                        '적자·순이익결측(%)': round(float((univ[k] & ~per[k] & psr[k]).sum()) / u * 100, 1),
                        '재무없음(%)': round(float((univ[k] & ~per[k] & ~psr[k]).sum()) / u * 100, 1)})
    return {'유니버스칸': int(univ.sum()),
            '정상': int((univ & per).sum()),
            '적자·순이익결측': int((univ & ~per & psr).sum()),
            '재무없음': int((univ & ~per & ~psr).sum()),
            '음수/0 PER': int((univ & (P.base('per').to_numpy(float) <= 0)).sum()),
            '연도별': by_year}


# ── 실행 ────────────────────────────────────────────────────────────
def done_uids() -> set:
    out = set()
    if not os.path.exists(FINE):
        return out
    with open(FINE, encoding='utf-8') as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                out.add(json.loads(ln)['uid'])
            except Exception:
                continue
    return out


def read_rows() -> tuple[list[dict], int]:
    rows, bad = [], 0
    if not os.path.exists(FINE):
        return rows, bad
    with open(FINE, encoding='utf-8') as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rows.append(json.loads(ln))
            except Exception:
                bad += 1
    return rows, bad


def estimate(markets=MARKETS) -> dict:
    """실행 전 **예상 계산량** — 차니 지시(PART 11)."""
    done = done_uids()
    out = {}
    for mk in markets:
        p = plan(mk)
        left = [u for u in p if u not in done]
        out[mk] = {'계획': len(p), '끝낸칸': len(p) - len(left), '남은칸': len(left)}
    tot = sum(v['남은칸'] for v in out.values())
    out['합계'] = {'남은칸': tot, '예상(분, 1.3초/칸)': round(tot * 1.3 / 60, 1)}
    return out


def run(budget_s: float = 3600, markets=MARKETS, verbose: bool = True) -> dict:
    """계획표를 budget 안에서 이어 돌린다. 끝낸 칸은 건너뛴다(기존 줄을 덮어쓰지 않는다)."""
    EX = _ex()
    UQ, _QS = EX._uq()
    t0 = time.time()
    done = done_uids()
    n_new = 0
    os.makedirs(OUT, exist_ok=True)
    facts: dict = {}
    if os.path.exists(FBINS):
        try:
            facts = json.load(open(FBINS, encoding='utf-8'))
        except Exception:
            facts = {}
    for mk in markets:
        if time.time() - t0 > budget_s:
            break
        P = UQ._panel(mk)
        EX.ensure_manifest({mk: P}, time.strftime('%Y%m%dT%H%M%S'))   # 12-20: 종료일 고정·지문 불일치면 멈춘다
        base = EX.base_spec(mk)
        if mk not in facts:
            facts[mk] = {'PER상태': per_states(P), '팩터': {}}
        for _g, f in EX.FIELDS:
            if f not in facts[mk]['팩터']:
                facts[mk]['팩터'][f] = bin_facts(P, f, mk)
        json.dump(facts, open(FBINS, 'w', encoding='utf-8'), ensure_ascii=False)
        todo = [u for u in plan(mk) if u not in done]
        if verbose:
            print(f'[{mk}] 남은 칸 {len(todo):,}', flush=True)
        with open(FINE, 'a', encoding='utf-8') as fh:
            for i, u in enumerate(todo):
                if time.time() - t0 > budget_s:
                    break
                m = meta_of(u)
                try:
                    s = spec_of(u, base, EX)
                    r = EX.evaluate(mk, m['이름'], s, P, meta=None)
                    o = {'uid': u, 'end': base['end']}
                    for k in _SLIM:
                        v = _num(r.get(k))
                        if v is not None:
                            o[k] = v
                    g = r.get('장세') or {}
                    if any(g.get(k) is not None for k in ('상승', '횡보', '하락')):
                        o['장세3'] = [g.get('상승'), g.get('횡보'), g.get('하락')]
                except Exception as e:                       # 한 칸이 죽어도 장부는 이어진다
                    o = {'uid': u, '오류': str(e)[:160]}
                fh.write(json.dumps(o, ensure_ascii=False) + '\n')
                fh.flush()
                done.add(u)
                n_new += 1
                if verbose and (i + 1) % 100 == 0:
                    print(f'  {mk} {i + 1:,}/{len(todo):,} · {time.time() - t0:.0f}s', flush=True)
    return summarize(elapsed=time.time() - t0, n_new=n_new)


def summarize(elapsed: float | None = None, n_new: int | None = None) -> dict:
    """요약 — 화면이 이 한 파일만 읽어도 '얼마나 돌았나'를 말할 수 있게."""
    rows, bad = read_rows()
    byk: dict = {}
    for r in rows:
        m = meta_of(r['uid'])
        k = (m.get('kind'), m.get('market'))
        d = byk.setdefault(f'{k[0]}/{k[1]}', {'칸': 0, '유효': 0, '오류': 0})
        d['칸'] += 1
        if r.get('오류'):
            d['오류'] += 1
        elif (r.get('매도') or 0) >= MIN_SELL:
            d['유효'] += 1
    prog = {}
    for mk in MARKETS:
        p = plan(mk)
        have = {r['uid'] for r in rows}
        prog[mk] = {'계획': len(p), '끝낸칸': sum(1 for u in p if u in have),
                    '남은칸': sum(1 for u in p if u not in have)}
    out = {'ver': VER, 'run': pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M UTC'),
           '줄수': len(rows), '깨진줄': bad, '고유uid': len({r['uid'] for r in rows}),
           '종류별': byk, '진행': prog, 'MIN_SELL': MIN_SELL,
           '분위': list(NBS), '절대값팩터': sorted(ABS), '상한팩터': sorted(CAPS), '하한팩터': sorted(FLRS)}
    if elapsed is not None:
        out['이번실행'] = {'초': round(elapsed, 1), '새칸': n_new}
    json.dump(out, open(FSUM, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget', type=float, default=3600, help='초 단위 예산')
    ap.add_argument('--markets', default=','.join(MARKETS))
    ap.add_argument('--estimate', action='store_true', help='돌리지 않고 계산량만 보고')
    a = ap.parse_args()
    mks = tuple(x for x in a.markets.split(',') if x)
    if a.estimate:
        print(json.dumps(estimate(mks), ensure_ascii=False, indent=1))
        return
    s = run(budget_s=a.budget, markets=mks)
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
