# -*- coding: utf-8 -*-
"""research/exhaustive_search.py — 1~4단계 **무인** 전수 탐색 (2026-12-10 차니 지시)

사람이 지켜보지 않아도 6시간마다 깨어나 **정해진 계획표를 한 칸씩** 돌리고,
누적 결과를 `results/exhaustive/REPORT.md` · `summary.json` 에 다시 쓰고 커밋한다.

## 왜 '계획표' 인가 — 전수는 불가능하다

15축 기본 후보만 전 조합 7,166만 개(= 3,200년, research/sweep.py 주석). 그래서 '전수' 는
**단계를 나눠 한 단계의 결론으로 다음 단계의 격자를 좁히는 것**을 뜻한다. 계획표는 돌리기
**전에** 전부 열거되고(`plan()`), 길이가 유한하다. 끝나면 더 돌지 않는다 —
무한히 도는 작업은 저장소를 불린다(CLAUDE.md 2026-11-16 경량화).

1단계 단일 팩터 **분위 구간**별 성적 (구간 5개 × 필드 22개 × 2시장)
   ⚠️ 임계값 스윕(research/factor_curve.py)과 다른 질문이다. 저기는 "이 값 이상을 사면",
   여기는 "**이 구간만** 사면" — 1분위(가장 싼 PER)와 3분위를 따로 본다. 단조인지 U자인지가
   임계값 곡선에서는 안 보인다.
2단계 2개 이상 팩터 조합 — 1단계 상위 필드의 최량 구간을 격자(쌍 전부)로, 3개는 난수 표본
3단계 이산 필터(거래량·정배열·이익가속·신고가) 조합 — 크기 1~3 전부
4단계 포트폴리오 규칙 — 축 하나씩 전수(민감도) + 움직인 축만 난수 조합

## 검증 — 단순 시계열 반분할은 **쓰지 않는다**

차니 지시(2026-12-10): "2017~2021 vs 2022~2026 같은 단순 시계열 반분할은 절대 쓰지 말 것."
하락장이 몇 번 안 드는 짧은 표본을 둘로 쪼개면, 뒷 토막은 '검증' 이 아니라 **다른 한 장세**다.
대신 네 가지를 쓴다.

① PBO (CSCV) — 기간을 16조각으로 잘라 C(16,8)=12,870가지 조합/검증 짝. 고른 전략이
   검증 쪽에서 중앙값 아래로 떨어질 확률. research/overfit.pbo. **월간** 수익률로 잰다
   (주간을 전부 들고 있으면 저장소가 불어난다 — 조각 16개면 월 115개로 충분하다).
② DSR — 시도 수로 깎은 샤프의 유의성. research/overfit.dsr.
③ **종목 반분할** — 종목 코드 해시로 유니버스를 A/B 로 가르고 같은 규칙을 양쪽에 돌린다.
   기간이 아니라 **종목**이 외표본이다. 한쪽에서만 되는 규칙은 그 종목들에 맞춘 것이다.
   ⚠️ RS 백분위는 각 반쪽 안에서 다시 매겨진다(분모가 반이다) — 완전한 '같은 규칙' 이
   아니라 '같은 뜻의 규칙' 이다. 보고서에 적는다.
④ **장세별 초과수익** — 벤치마크 13주 수익률로 주를 상승(+5%↑)·횡보·하락(-5%↓)으로
   이름 붙이고(연속 구간이 아니다 — 시계열 분할이 아니라는 뜻), 장세마다 벤치마크 대비
   초과수익을 잰다. 세 장세 **전부**에서 초과가 아니면 합격이 아니다.

## 실행

    python research/exhaustive_search.py                  # 기본 18분, 두 시장
    python research/exhaustive_search.py --budget 300 --market KR
    python research/exhaustive_search.py --report-only     # 돌리지 않고 보고서만 다시 쓴다
    python research/exhaustive_search.py --restart         # 계획표를 처음부터(장부는 보존)

산출물(전부 `results/exhaustive/`): tried.jsonl(전 칸 · 얇은 줄) · cand.jsonl(후보 · 월간곡선) ·
           summary.json · REPORT.md · trials.jsonl(p1 동결 장부, 읽기만)
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import importlib.util
import json
import math
import os
import shutil
import random
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'results', 'exhaustive')
TRIALS = os.path.join(OUT, 'trials.jsonl')      # p1 장부(동결) — p2 는 아래 둘로 나눈다
TRIED = os.path.join(OUT, 'tried.jsonl')        # 전 칸, 얇은 줄(uid + 숫자만, 95B)
#   2026-12-21 — **덧붙임 저널**. tried.jsonl 은 save_all() 이 맨 끝에 통째로 다시 쓴다.
#   그래서 전엔 타임아웃·크래시 한 번에 **그 회차 측정이 전부 날아갔다**(예산 30분 = 1,900칸).
#   예산을 키우려면 먼저 이걸 고쳐야 한다 — 칸을 끝낼 때마다 한 줄씩 덧붙이고,
#   다음 실행의 load() 가 같이 읽는다. save_all() 이 성공하면 지운다.
JOURNAL = os.path.join(OUT, 'tried.part.jsonl')
CAND = os.path.join(OUT, 'cand.jsonl')          # 후보만, 두꺼운 줄(월간곡선·레짐·반분할)
SUMMARY = os.path.join(OUT, 'summary.json')
REPORT = os.path.join(OUT, 'REPORT.md')

#   ── 시장별 샤드 (2026-12-22, 차니 지시 "KR/US 병렬") ─────────────────────────
#   KR 과 US 를 **동시에** 돌리면 시간이 반이 된다(시장은 서로 완전히 독립이다).
#   그런데 `save_all()` 은 tried.jsonl 을 **통째로 다시 쓴다** — 두 job 이 같은 파일을
#   각자 다시 쓰면 나중 push 가 이긴다. 워크플로 재시도 줄이 `git pull --rebase -X theirs`
#   라서 **에러도 없이 한쪽이 사라진다.** 그래서 파일을 가른다:
#     쓰기 = tried.KR.jsonl / tried.US.jsonl …  (두 job 이 같은 파일을 안 건드린다)
#     읽기 = 옛 tried.jsonl + 모든 샤드를 uid 로 합친다 (기존 p3 결과가 그대로 살아 있다)
#     합치기 = research/exhaustive_merge.py 가 샤드를 읽어 tried.jsonl·REPORT 를 만든다
#            (화면·정답 점검은 지금처럼 tried.jsonl 만 보면 된다 — 파생물이 됐을 뿐)
SHARD = (os.environ.get('EX_SHARD') or '').strip().upper() or None


def _shard_path(path: str, shard: str = None) -> str:
    """results/exhaustive/tried.jsonl → tried.KR.jsonl (샤드가 없으면 그대로)."""
    sh = shard or SHARD
    if not sh:
        return path
    d, n = os.path.split(path)
    stem, _, ext = n.partition('.')
    return os.path.join(d, f'{stem}.{sh}.{("." + ext) if ext else ""}'.replace('..', '.'))


def _unshard(path: str) -> str:
    """tried.KR.jsonl → tried.jsonl. 샤드가 아니면 그대로."""
    d, n = os.path.split(path)
    for mk in MARKETS:
        n = n.replace(f'.{mk}.', '.')
    return os.path.join(d, n)


def shard_paths(path: str) -> list[str]:
    """그 파일의 **읽을 것 전부** — 옛 통짜 파일 + 시장별 샤드. 없는 건 빠진다.

    ⚠️ 인자로 받은 경로를 기준으로 삼는다. OUT 에서 다시 만들면 시험이 갈아끼운
       TRIED 를 무시하고 진짜 저장소 파일을 읽는다(2026-12-22 테스트가 잡았다).
    """
    base = _unshard(path)
    out = [base] + [_shard_path(base, mk) for mk in MARKETS]
    return [p for p in out if os.path.exists(p)]


def use_shard(market: str = None) -> None:
    """이 실행이 쓸 샤드를 정한다. 한 시장만 돌릴 때만 — 'both' 면 통짜로 쓴다."""
    global SHARD, TRIED, JOURNAL, CAND, SUMMARY, REPORT, ALIAS
    SHARD = (market or '').strip().upper() or None
    if SHARD not in MARKETS:
        SHARD = None
    TRIED = _shard_path(os.path.join(OUT, 'tried.jsonl'))
    JOURNAL = _shard_path(os.path.join(OUT, 'tried.part.jsonl'))
    CAND = _shard_path(os.path.join(OUT, 'cand.jsonl'))
    SUMMARY = _shard_path(os.path.join(OUT, 'summary.json'))
    REPORT = _shard_path(os.path.join(OUT, 'REPORT.md'))
    ALIAS = _shard_path(os.path.join(OUT, 'alias.jsonl'))

PLAN_VER = 'p3'          # 기본 판. 계획표를 바꾸면 올린다 — uid 가 달라져 처음부터 다시 돈다
#   ── 시장별 판 (2026-12-23 차니 결정) ──────────────────────────────────────
#   판을 통째로 올리면 uid 가 전부 바뀌어 **자료가 멀쩡한 시장의 장부까지 버려진다.**
#   12-22 미국 시총 수리로 US 패널 과거값만 바뀌었는데, p4 로 통째 올리면 한국 19,969칸이
#   같이 날아간다("기존 p3 결과는 절대 버리지 말라" — 차니 12-22). 그래서 시장마다 판을 둔다.
#   uid 첫 칸이 이미 판이라 p3·p4 가 한 저장소에 섞여도 읽힌다(_uid_meta 가 plan=p[0] 을 읽는다).
PLAN_MARKET = {'US': 'p4',
               'KR': 'p5'}   # 2026-12-24 차니 승인 — 한국 재무 단위 가드(#16: 두산밥캣 달러 분기·에프알텍 천 배·
                             #   증권사 주석 번호 813칸)로 KR 패널 과거값이 바뀌었다. 한국만 다시 잰다(미국 p4 그대로).
#   눈금이 p3 와 **같은** 판들. p4 는 미국 패널만 다시 재는 판이라 눈금은 건드리지 않았다.
#   ⚠️ 여기에 안 넣으면 bins_of 가 p2 의 5분위 눈금을 씌워 **없는 성적을 지어낸다.**
PLAN_SAME_GRID = ('p3', 'p4', 'p5')   # p5 = 한국 재무 수리판, 눈금은 p3 그대로


def plan_ver(market: str | None = None) -> str:
    """그 시장의 지금 판. 시장을 안 주면 기본 판."""
    return PLAN_MARKET.get((market or '').strip().upper(), PLAN_VER)


def plan_live(uid: str) -> bool:
    """이 uid 가 **그 시장의 지금 판**인가 — 옛 판 줄은 장부에서 뺀다(섞지 않는다)."""
    p = uid.split('|')
    return len(p) >= 4 and p[0] == plan_ver(p[2])
# 2026-12-20 p3 — 측정 조건을 한 번 고정하고 다시 잰다(차니: "한 번 하고 진짜 안 한다").
#   p2·f1 은 ① 종료일 = 실행일(8개 측정창 혼합) ② 데이터 버전 미기록 ③ 같은 명세가 다른 uid 로 중복(11.6%)
#   ④ 2b uid 팩터 순서 미정규화 ⑤ f1 칸이 DSR 시도 N 밖 — 이었다. p2 장부는 archive_p2/ 에 보존(읽기 전용).
#   p3 규칙: 종료일·데이터 지문은 manifest.json 에 **첫 실행이 한 번** 적고, 이후 실행은 지문이 다르면 돌지 않는다.
MANIFEST = os.path.join(OUT, 'manifest.json')
ALIAS = os.path.join(OUT, 'alias.jsonl')        # 같은 명세의 다른 uid → 원래 uid (다시 돌리지 않고 세지도 않는다)
FROZEN: dict = {}        # ensure_manifest() 가 채운다 — end · 데이터 지문
MARKETS = ('KR', 'US')
NB = 5                   # 1단계 분위 구간 수
MIN_SELL = 30            # 매도 n건 미만은 '성적' 으로 세지 않는다(우연이다)
# p2 저장 설계 — 계획표가 시장당 22,158칸이라 칸마다 1.6KB 를 적으면 71MB 가 된다(저장소 폭발).
#   ① 전 칸은 **얇은 줄**(uid + 숫자 10개, 95B) → 4.2MB. 명세는 적지 않는다 — uid 로 다시 만든다.
#   ② 후보(자리표 지배 · 파레토 앞면 · PBO 표본)만 **두꺼운 줄**(월간곡선·레짐·장세 주수·반분할).
#   ③ PBO 는 ②의 **무작위 표본**으로 잰다. 표본은 치우치지 않으니 PBO 추정이 정직하다.
#      단 DSR 의 N 은 **실제 시도 수**(①의 전 칸)를 쓴다 — 표본 수를 N 으로 쓰면 합격선이 거짓으로 낮아진다.
PBO_SAMPLE = 400         # 단계·시장마다 월간곡선을 남길 무작위 표본
_SLIM = ('CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수', 'run', 'sig')   # 12-20 run = manifest 실행 기록 열쇠 · sig = 명세 지문

# ── 1단계 필드 ───────────────────────────────────────────────────────
#   factor_curve.FIELDS 와 같은 집합(같은 팩터를 두 파일이 다르게 보면 비교가 안 된다).
FIELDS = [
    ('가치', 'per'), ('가치', 'psr'), ('가치', 'pbr'),
    ('성장', 'rev_yoy'), ('성장', 'op_yoy'), ('성장', 'ni_yoy'), ('성장', 'rev_qoq'),
    ('질', 'opm'), ('질', 'roe'), ('전환', 'oi_g'),
    ('모멘텀', 'rs'), ('모멘텀', 'rs_chg:13'), ('모멘텀', 'ma_gap:5'), ('모멘텀', 'ma_gap:20'),
    ('모멘텀', 'ma_x:10-40'), ('모멘텀', 'dist_hi:52'), ('모멘텀', 'ret:13'),
    ('모멘텀', 'rsi:14'), ('모멘텀', 'macd_hist'),
    ('거래량', 'vol_x:4'), ('위험', 'vol:26'), ('위험', 'debt'),
]
# 커버리지가 얇아 '그 조건' 이 아니라 '그 기간·그 종목' 을 고르게 되는 필드 — 돌리되 표에 적는다.
THIN = {'pbr': '한국 2021-04~ (전 구간 커버리지 16%)', 'roe': '한국 2021-04~ (15%)',
        'debt': '한국 2021-04~ (16%)', 'ni_yoy': 'PER 역산이라 적자면 공백 (32%)',
        'per': '적자면 공백 (44%)'}
# ── 3단계 이산 필터 ──────────────────────────────────────────────────
DIGITAL = [
    ('흑자전환', 'op_turn', '==', 1), ('이익가속', 'acc', '==', 1), ('52주신고가', 'nh:52', '==', 1),
    ('정배열10-40', 'ma_x:10-40', '>', 0), ('5주선 위', 'ma_gap:5', '>', 0),
    ('20주선 위', 'ma_gap:20', '>', 0), ('거래량 1.5배', 'vol_x:4', '>=', 1.5),
    ('13주 양수', 'ret:13', '>=', 0),
    ('흑자전환QoQ', 'op_turn_q', '==', 1), ('이익가속QoQ', 'acc_q', '==', 1),      # 직전 분기와 비교(2026-12-29 차니). 연구실 주가표에만 있다
]
# ── 4단계 포트폴리오 축 ─────────────────────────────────────────────
#   값은 research/sweep.SENS 와 같다(두 파일이 다른 격자를 쓰면 결과를 못 합친다).
AX_ORDER = ['max_pos', 'max_w', 'trail', 'cooldown', 'min_hold', 'rebalance',
            'init', 'index_ma', 'max_new', 'weight', 'trim', 'rank_out', 'ma_entry']
S4_RANDOM = 150          # 민감도에서 움직인 축만 난수 조합
# 4c — 실전에서 **동시에** 정해야 하는 축들의 전수 격자 (2026-12-21 차니).
#   4a 는 한 축씩, 4b 는 난수라 "종목 40개 + 종목당 15% + 월간 리밸런싱 + 트레일 -20%" 처럼
#   **쓰려는 조합 그대로**는 장부에 없었다(실측: max_pos=40 AND rebalance=4 → 0칸).
#   ⚠️ 여기에 축을 더 넣으면 칸 수가 **곱으로** 뛴다. 측정 속도 하루 4,362칸 기준:
#        4축  4,928 × 2시장 = 9,856칸 → 2.3일   ← 지금 이것
#        5축(+index_ma) 78,848칸 → 18일 · 6축(+weight) 315,392칸 → 72일
#        13축 전 조합 389억 × 2 = 778억칸 → **48,900년**.
#   그러니 '전수' 는 **여기 고른 축 안에서만** 참이다. 화면·보고서에 그렇게 적는다.
S4_GRID = ['max_pos', 'max_w', 'rebalance', 'trail']


# ── 모듈 적재 ────────────────────────────────────────────────────────
_CACHE: dict = {}


def _mod(name: str):
    if name in _CACHE:
        return _CACHE[name]
    sp = importlib.util.spec_from_file_location(f'_{name}_ex', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    _CACHE[name] = m
    return m


def _uq():
    if 'UQ' not in _CACHE:
        import ui_quant as UQ          # plotly·streamlit 을 끌고 온다 — 테스트가 import 만 할 때는 부르지 않게 늦게
        import quant_search as QS
        _CACHE['UQ'], _CACHE['QS'] = UQ, QS
    return _CACHE['UQ'], _CACHE['QS']


# ── 성적 조각 ────────────────────────────────────────────────────────
def regime_labels(bench: pd.Series, win: int = 13, band: float = 0.05) -> pd.Series:
    """벤치마크 13주 수익률로 주마다 상승/횡보/하락 이름표.

    **연속 구간이 아니다** — 2018년 어느 주와 2024년 어느 주가 같은 '하락' 에 들어간다.
    그래서 이것은 시계열 반분할이 아니다(차니 지시: 단순 반분할 금지).
    """
    b = pd.Series(bench).astype(float)
    r = b.pct_change(win)
    lab = pd.Series('횡보', index=b.index, dtype=object)
    lab[r >= band] = '상승'
    lab[r <= -band] = '하락'
    lab[~np.isfinite(r.to_numpy(float))] = ''
    return lab


def regime_excess(eq: pd.Series, bench: pd.Series) -> dict:
    """장세별 **벤치마크 대비 초과수익**(연율 %p 근사 = 주간 평균차 × 52)."""
    if eq is None or bench is None or len(eq) < 30:
        return {}
    e = pd.Series(eq).astype(float).pct_change()
    b = pd.Series(bench).astype(float).pct_change()
    lab = regime_labels(bench)
    out = {}
    for nm in ('상승', '횡보', '하락'):
        k = np.array((lab == nm).reindex(e.index, fill_value=False).to_numpy(bool), copy=True)
        k &= np.isfinite(e.to_numpy(float)) & np.isfinite(b.to_numpy(float))
        if k.sum() < 8:
            out[nm] = None
            continue
        out[nm] = round(float((e.to_numpy(float)[k] - b.to_numpy(float)[k]).mean() * 52 * 100), 2)
    out['주수'] = {nm: int((lab == nm).sum()) for nm in ('상승', '횡보', '하락')}
    return out


def monthly(eq: pd.Series) -> tuple[str, list[int]]:
    """월간 수익률(첫 달, **bp 정수**). PBO·DSR 용.

    주간을 다 들고 있으면 저장소가 불어난다(CLAUDE.md 경량화) — 조각 16개면 월 113개로 충분하다.
    bp 정수로 적는 이유도 같다: `0.012345` 8자 → `123` 3자, 파일이 절반이 된다.
    """
    if eq is None or len(eq) < 8:
        return '', []
    e = pd.Series(eq).astype(float)
    mo = e.resample('ME').last().dropna()
    r = mo.pct_change().dropna()
    if not len(r):
        return '', []
    return r.index[0].strftime('%Y-%m'), [int(round(float(x) * 1e4)) for x in r.to_numpy(float)]


def _matrix(rows: list[dict]) -> tuple[np.ndarray, list[int]]:
    """시도들의 월간 수익률을 **공통 달력**에 맞춘 (T × N) 행렬. 없는 달은 0(현금)."""
    keep = [i for i, r in enumerate(rows) if r.get('m')]
    if len(keep) < 4:
        return np.zeros((0, 0)), []
    idx = pd.period_range(min(pd.Period(rows[i]['m_from'], 'M') for i in keep),
                          max(pd.Period(rows[i]['m_from'], 'M') + len(rows[i]['m']) - 1 for i in keep), freq='M')
    M = np.zeros((len(idx), len(keep)))
    for j, i in enumerate(keep):
        s = pd.Period(rows[i]['m_from'], 'M')
        a = idx.get_loc(s)
        v = np.asarray(rows[i]['m'], float)
        if rows[i].get('mu') == 'bp':            # bp 정수로 적힌 줄(2026-12-10~) — 옛 줄은 소수 그대로
            v = v / 1e4
        M[a:a + len(v), j] = v
    return M, keep


# ── 종목 반분할 ─────────────────────────────────────────────────────
def half_mask(syms) -> np.ndarray:
    """종목 코드 해시 → A(0)/B(1). 코드만 보고 가르므로 **매번 같은 분할**이다."""
    return np.array([int(hashlib.md5(str(s).encode()).hexdigest()[:8], 16) % 2 for s in syms])


def subset_panel(P, keep: list):
    """패널의 **열(종목)만** 잘라낸 얕은 복사. 가격·재무 행렬을 다시 읽지 않는다."""
    Q = copy.copy(P)
    k = pd.Index(keep)
    Q.syms = k
    getattr(P, 'full', lambda: P)()          # 파일에서 만든 패널은 열을 쓸 때 연다(2026-12-26)
    Q._base = {c: df.reindex(columns=k) for c, df in P._base.items()}
    Q._m = {}
    try:
        Q._sector = P._sector.reindex(k).fillna('')
    except Exception:
        pass
    sm = getattr(P, 'sym_market', None)
    if sm is not None:
        Q.sym_market = sm[sm['sym'].isin(set(keep))]
    return Q


def halves(market: str, P):
    if ('half', market) not in _CACHE:
        h = half_mask(P.syms)
        _CACHE[('half', market)] = (subset_panel(P, list(np.asarray(P.syms)[h == 0])),
                                    subset_panel(P, list(np.asarray(P.syms)[h == 1])))
    return _CACHE[('half', market)]


def half_check(market: str, spec: dict, P) -> dict:
    """같은 규칙을 종목 반쪽 A·B 에 각각 돌린다 — 기간이 아니라 종목이 외표본."""
    UQ, _QS = _uq()
    A, B = halves(market, P)
    out = {}
    for nm, pp in (('A', A), ('B', B)):
        try:
            r = UQ.run_raw(market, copy.deepcopy(spec), pp)
            st = r.get('stats') or {}
            out[nm] = dict(CAGR=_f(st.get('CAGR')), MDD=_f(st.get('MDD')),
                           Sharpe=_f(st.get('Sharpe')), 매도=_f(st.get('매도건수')))
        except Exception as e:                       # 반쪽에 종목이 없어 못 돌 수도 있다 — 조용히 죽지 않게 이유를 남긴다
            out[nm] = dict(오류=f'{type(e).__name__}: {e}'[:120])
    a, b = out.get('A', {}).get('CAGR'), out.get('B', {}).get('CAGR')
    out['둘다양수'] = bool(a is not None and b is not None and a > 0 and b > 0)
    out['차이'] = round(abs(a - b), 2) if (a is not None and b is not None) else None
    out['주의'] = 'RS 백분위는 각 반쪽 안에서 다시 매겨진다(분모가 반)'
    return out


def _f(x):
    try:
        v = float(x)
        return None if not np.isfinite(v) else round(v, 4)
    except Exception:
        return None


# ── 한 시도 ─────────────────────────────────────────────────────────
def evaluate(market: str, name: str, spec: dict, P, meta: dict | None = None) -> dict:
    """한 명세를 **전 구간 한 번** 돌리고 전체·레짐·장세·월간곡선을 적는다."""
    UQ, _QS = _uq()
    FS = _mod('factor_search')
    r = UQ.run_raw(market, copy.deepcopy(spec), P)
    eq, bm = r.get('equity'), r.get('bench')
    st = r.get('stats') or {}
    whole = FS._seg(eq)
    regs = {nm: FS._seg(eq, a, b) for nm, a, b in FS.REGIMES.get(market, FS.REGIMES['KR'])}
    cals = [g['Calmar'] for g in regs.values() if g.get('Calmar') is not None]
    m_from, m = monthly(eq)
    return dict(이름=name, **(meta or {}),
                CAGR=_f(whole.get('CAGR')), MDD=_f(whole.get('MDD')), Calmar=_f(whole.get('Calmar')),
                Sharpe=_f(st.get('Sharpe')), 승률=_f(st.get('승률')), 손익비=_f(st.get('손익비')),
                BM_CAGR=_f(st.get('BM_CAGR')), 매도=_f(st.get('매도건수')),
                레짐={nm: {k: _f(v) for k, v in g.items()} for nm, g in regs.items()},
                점수=(round(min(cals), 3) if len(cals) == len(regs) and cals else None),
                장세=regime_excess(eq, bm), m_from=m_from, m=m, mu='bp')


def scored(r: dict) -> float | None:
    """선택에 쓰는 점수 — 최소 레짐 Calmar. 매도가 적으면 성적이 아니다."""
    if (r.get('매도') or 0) < MIN_SELL:
        return None
    s = r.get('점수')
    return s if isinstance(s, (int, float)) and np.isfinite(s) else None


# ── 계획표 p2 ───────────────────────────────────────────────────────
#   p1 의 두 가지 잘못을 고친다(2026-12-10 차니 지적 "진짜 모든 조건에서 다 해봤냐").
#   ① 2단계가 전수가 아니었다 — 상위 8필드의 **최량 구간 하나씩**만 짝지어 131칸을 돌렸다.
#      22필드 전 쌍 × 5×5 구간 = 5,775칸이 진짜 격자다(2.3% 만 본 것).
#   ② 구간을 **전 기간 풀의 절대값**으로 잘랐다. 'PER 6.6~11.2' 는 2018년과 2026년에 다른
#      자리라, 조건이 아니라 **시기**를 고른다(12-07: 고정값 PSR 23.65% → 분위로 9.45%).
#      엔진의 `pct_between`(그 주 유니버스 내 분위)을 쓴다 — 시장·시간에 중립.
#      ⚠️ 2026-12-21(p3) — 이 결정을 **부분적으로 뒤집었다.** 위 근거는 여전히 맞지만,
#      '하위 20%' 로만 답할 수 있는 연구는 "PER 15 이하가 되느냐"는 질문에 답하지 못한다.
#      p3 는 지표별 눈금(GRID)을 쓴다 — 자세한 근거와 남는 위험은 GRID 위 주석에.
#   ③ 선별 기준에서 단일 점수(최소 레짐 Calmar)를 뺐다. 그 점수는 저변동만 고른다.
#      대신 **지배**(자리표보다 CAGR 도 높고 MDD 도 얕다)로 추린다 — 어느 한쪽을 깎아
#      다른 쪽을 올린 칸은 통과하지 못한다.
PCT_BINS = [(round(i / NB, 3), round((i + 1) / NB, 3)) for i in range(NB)]   # 5분위 띠 — **p2 판의 눈금**
PCT_CUTS = [round(x, 2) for x in np.arange(0.1, 0.95, 0.1)]                  # 단측 임계 9점

# ── 지표별 눈금 (2026-12-21 차니 확정) ──────────────────────────────────────
#   왜 지표마다 다른가: 22개 팩터를 전부 5분위 균일로 썰고 있었다. 지표마다 성질이 다르다 —
#   RSI 는 정의상 0~100 인데 백분위로 자르고, PER 은 무한대인데 5칸으로 잘랐다.
#
#   ⚠️⚠️ 이 파일은 12-07 에 **절대값으로 자르지 말라**고 적었다. 그 근거는 진짜다:
#      'PSR 1.681 이하' 는 2018년과 2026년에 유니버스의 다른 자리라, 조건이 아니라 **시기**를
#      고른다(실측: 고정값 PSR 23.65% → 분위로 9.45%). 그런데도 절대 눈금을 쓰는 이유:
#      ① 사람은 절대값으로 투자한다. "PER 15 이하"를 묻는데 "하위 20%"로만 답할 수 있으면
#         연구가 질문에 답하지 못한다. 그게 차니가 같은 요청을 세 번 한 이유다.
#      ② 경계가 있는 지표(RSI·RS·영업이익률·ROE)는 애초에 표류하지 않는다. 오히려 백분위로
#         썰면 뜻이 사라진다.
#      ③ 밸류에이션(PER·PSR·PBR)은 표류한다 — 그래서 좁은 창이 아니라 **전 구간을 덮게**
#         잘랐다(PER 0~100 을 5단위로 20칸). 특정 구간을 고르는 게 아니라 전 구간의 지도다.
#      그래도 한 칸이 '시기'를 고를 수 있다는 사실은 남는다. 숨기지 않고 **잰다** —
#      grid_share() 가 칸마다 연도별 유니버스 점유율을 내고, 출렁이면 화면에 적는다.
#      1c(단측 임계)는 **그대로 백분위**다 — 절대 눈금과 백분위를 같은 판에서 둘 다 본다.
#
#   칸의 모양:
#     ('pct', lo, hi)   그 주 유니버스 내 백분위 구간 [lo, hi]  (엔진 pct_between)
#     ('abs', lo, hi)   절대값 [lo, hi) — **위끝은 열려 있다**(경계값이 두 칸에 겹치지 않게).
#                       lo=None 이면 하한 없음 · hi=None 이면 상한 없음.
#     ('flag', col)     플래그 열 == 1 (적자 ni_neg · 자본잠식 eq_neg — 2026-12-21 패널 수리)
GRID_VER = 'g1'          # 눈금을 바꾸면 올린다(PLAN_VER 도 같이 올려야 장부가 섞이지 않는다)


def _steps(lo, hi, step):
    """[lo, hi) 를 step 간격 절대값 칸으로. 위끝이 열려 있어 경계값이 두 칸에 안 들어간다."""
    n = int(round((hi - lo) / step))
    return [('abs', round(lo + i * step, 6), round(lo + (i + 1) * step, 6)) for i in range(n)]


P10 = [('pct', round(i / 10, 3), round((i + 1) / 10, 3)) for i in range(10)]   # 기본 10분위

GRID = {
    # 가치 — 절대값. 사람이 쓰는 단위다. 상단은 한 칸으로 묶는다(차니 확정 22칸).
    #   ⚠️ PER 100 이상은 쓰레기가 아니다 — KR 6.88% · US 6.15% 가 거기 있고 대부분 진짜
    #      고성장주다. 진짜 쓰레기는 1,000 초과(KR 0.66% · US 0.54%)뿐이라 한 칸에 같이 둔다.
    #      섞이는 게 싫어지면 상단을 쪼개면 된다(100~150·150~200·200~300·300~500·500~1000·1000+ = 27칸).
    'per': [('flag', 'ni_neg')] + _steps(0, 100, 5) + [('abs', 100, None)],          # 22
    #   PSR 은 **0~2 만 0.5 단위**다(2026-12-21 차니 — PBR 에 이어 같은 이유).
    #   2단위 균일일 때 KR 의 0~2 한 칸이 유니버스의 64.71~76.06% 를 먹었다(한 번도 64% 밑으로
    #   안 내려갔다 — PBR 0~2 의 59~77% 보다 무뎠다). 2 위로는 2단위 그대로: 거기는 얇다.
    'psr': _steps(0, 2, 0.5) + _steps(2, 20, 2) + [('abs', 20, None)],              # 14
    #   PBR 만 0.5 단위다(2026-12-21 차니 — grid_share 실측 뒤 재결정).
    #   2단위였을 때 KR 의 0~2 한 칸이 유니버스의 59.40~92.82% 를 먹었다(진폭 33.42%p) — 그 칸은
    #   필터가 아니라 '시장 전체'였고, 나머지 5칸이 10~40% 를 나눠 가졌다(KR PBR p5~p95 = 0.30~6.7).
    'pbr': [('flag', 'eq_neg')] + _steps(0, 10, 0.5) + [('abs', 10, None)],         # 22
    # 질 — 0 미만은 한 칸(적자). 정확히 0(손익분기)은 첫 양수 칸에 들어간다.
    'opm': [('abs', None, 0)] + _steps(0, 100, 5),                                   # 21
    'roe': [('abs', None, 0)] + _steps(0, 100, 10) + [('abs', 100, None)],           # 12
    # 정의상 0~100 인 지표 — 백분위로 썰면 뜻이 사라진다.
    'rsi:14': _steps(0, 100, 10),                                                    # 10
    'rs': _steps(0, 100, 10),                                                        # 10  (이미 시장 내 백분위다)
}
#   나머지 15개(증감률 5종 · 모멘텀/거래량/위험 9종 · 부채비율)는 10분위.
#   부채비율은 상한이 없다(실측 p95 KR 325% · US 1,018%) — 절대 눈금을 주면 꼬리가 한 칸을 먹는다.
#   52주 고점 대비도 10분위다(차니: "우선 10분위로 하자").


def bins_of(field: str, plan: str | None = None) -> list[tuple]:
    """그 판(PLAN_VER)의 그 팩터 눈금.

    ⚠️ 판마다 다르다. p2 의 `per:3` 은 5분위 중 4번째, p3 의 `per:3` 은 절대값 10~15 다.
       보관본(archive_p2)을 읽을 때 p3 눈금을 씌우면 **없는 성적을 지어내게 된다.**
       그래서 uid 의 첫 조각으로 판을 보고 눈금을 고른다.
    """
    if (plan or PLAN_VER) not in PLAN_SAME_GRID:
        return [('pct', lo, hi) for lo, hi in PCT_BINS]
    return GRID.get(field) or P10


_FLAG_NAME = {'ni_neg': '적자', 'eq_neg': '자본잠식'}


def _num(x):
    """12.0 -> '12' · 0.5 -> '0.5' (칸 이름에 '.0' 을 달지 않는다)"""
    f = float(x)
    return str(int(f)) if f == int(f) else f'{f:g}'


def bin_range(field: str, i: int, plan: str | None = None) -> str:
    """칸 번호 → 구간만(팩터 이름 없이). 화면이 제 이름(`_fname`)을 앞에 붙여 쓴다.

    ⚠️ 화면과 보고서가 **이 함수 하나**를 쓴다. 두 곳에 눈금을 적으면 반드시 어긋난다
       (12-16 실측: 같은 전략인데 상위 전략 표와 결선 표가 다르게 보였다).
    """
    bs = bins_of(field, plan)
    if not (0 <= i < len(bs)):
        return f'[{i + 1}/{len(bs)}]'
    b = bs[i]
    if b[0] == 'flag':
        return _FLAG_NAME.get(b[1], b[1])
    lo, hi = b[1], b[2]
    if b[0] == 'abs':
        if lo is None:
            return f'{_num(hi)} 미만'
        if hi is None:
            return f'{_num(lo)} 이상'
        return f'{_num(lo)}~{_num(hi)}'
    a, z = int(round(lo * 100)), int(round(hi * 100))
    if a <= 0:
        return f'하위 {z}%'
    if z >= 100:
        return f'상위 {100 - a}%'
    return f'{a}~{z}%'


def bin_short(field: str, i: int, plan: str | None = None) -> str:
    """구간을 **폭이 같은 짧은 라벨**로. 슬라이더 눈금용.

    '하위 10%'·'상위 10%' 는 양 끝에서 두 줄로 접히며 손잡이 값과 겹친다(1440px 실측).
    그래서 슬라이더는 이 함수를, 제목 줄은 bin_range 를 쓴다.
    """
    bs = bins_of(field, plan)
    if not (0 <= i < len(bs)):
        return f'{i + 1}'
    b = bs[i]
    if b[0] == 'pct':
        return f'{int(round(b[1] * 100))}~{int(round(b[2] * 100))}%'
    return bin_range(field, i, plan)


def bin_label(field: str, i: int, plan: str | None = None) -> str:
    """칸 번호 → '팩터 구간'. 보고서·uid 이름용(팩터 키를 그대로 쓴다)."""
    return f'{field} {bin_range(field, i, plan)}'
#   3팩터로 넘길 생존 쌍의 **안전 상한**. 고르는 기준이 아니라 폭주를 막는 천장이다.
#   🚨 2026-12-24 차니 승인 — 150 이던 때 **미국은 지배 쌍 233개 중 83개가 잘렸다**(한국은
#      111개라 전부 갔다). 함수 설명은 "단일 점수가 아니라 지배로 거른다"고 해 놓고,
#      지배한 것들 사이의 컷은 **CAGR 순 하나**였다 — MDD 가 얕아 Calmar 가 좋은 쌍이
#      CAGR 때문에 떨어졌다. 차니가 줄곧 말한 "CAGR 최고를 최적으로 단정하지 마라"와 어긋난다.
#      → 400 으로 올려 **두 시장 모두 지배 쌍을 전부** 넘긴다(미국 +83쌍 ≈ +19,400칸 ≈ +2.7시간).
#      이미 잰 2b 칸은 그대로 쓰인다 — 새 목표가 옛 목표의 **상위집합**이라 이어붙는다.
S2_MAX_PAIRS_FOR_TRIPLE = 400
S3_BASES = 5                      # 이산 필터·포트폴리오를 얹을 생존 전략 수


def _pct_spec(base: dict, conds: list[tuple]) -> dict:
    """시총 하한만 남기고 분위 조건으로 **갈아치운다**. conds = [(field, op, value), ...]"""
    FS = _mod('factor_search')
    s = copy.deepcopy(base)
    s['filters'] = FS._liq_filter(base) + [dict(field=f, op=op, value=v) for f, op, v in conds]
    s['logic'] = ''
    return s


def _spec_add(base: dict, conds: list[dict]) -> dict:
    s = copy.deepcopy(base)
    s['filters'] = list(base.get('filters') or []) + list(conds)
    s['logic'] = ''
    return s


def base_spec(market: str, preset: str = 'v19', start=None, end=None) -> dict:
    UQ, _QS = _uq()
    S = _mod('sweep')
    b = UQ._fill(UQ.PRESETS[S.PRESET_ALIAS[preset]], market)
    # 12-20: 종료일은 **고정값**(manifest)이다. 실행일(today)을 쓰면 같은 칸이 날마다 다른 창에서 재진다.
    end = end or FROZEN.get('end') or _manifest_end()
    if not end:
        raise RuntimeError('측정 종료일이 고정되지 않았다 — ensure_manifest() 를 먼저 부를 것(실행일 사용 금지)')
    # 12-20 시작일도 manifest 에서 — 한국은 패널에서 잰 재무 시작(fin_start, 통합 원장 2000~). 모든 칸이 같은 창이어야
    #   재무 조건이 있는 칸만 시작이 밀리는(run_raw 보정) 일이 없다.
    st0 = start or (FROZEN.get('start') or (_manifest().get('start') or {})).get(market) \
        or ('2017-06-01' if market == 'KR' else '2014-03-01')
    return dict(b, start=st0, end=end)


# ── 측정 조건 고정(manifest) ─────────────────────────────────────────
def _manifest() -> dict:
    try:
        return json.load(open(MANIFEST, encoding='utf-8'))
    except Exception:
        return {}


def mark_plan_done(market: str) -> str:
    """그 시장이 **지금 판의 계획표를 다 끝냈다**고 장부에 적는다 → `plans_done[시장] = 판`.

    🚨 2026-12-23 — 판 넘기기(화면이 옛 판을 함께 보여 주는 장치)의 전환 조건을
       '새 판 칸 수 > 옛 판 칸 수'로 뒀는데, **그게 성립하지 않을 수 있다.**
       2b·3·4a 는 앞 단계 생존자에서 뽑히므로 목표 칸 수가 판마다 다르다
       (실측: US 2b 목표 p3 34,883 → p4 35,109 — 이번엔 늘었지만 줄 수도 있다).
       새 판이 옛 판보다 적게 끝나면 옛 판이 **영영 안 빠진다.**
       그래서 칸 수로 넘겨짚지 않고, 엔진이 '다 끝냈다'고 아는 그 순간에 적는다.
       화면은 이 값이 현재 판과 같으면 옛 판을 뺀다(칸 수 비교는 보조로 남긴다).
    """
    m = _manifest()
    want = plan_ver(market)
    cur = (m.get('plans_done') or {}).get(market)
    if cur == want:
        return want                      # 이미 적혀 있다 — 회차마다 다시 쓰지 않는다
    m.setdefault('plans_done', {})[market] = want
    json.dump(m, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'🏁 {market} 판 {want} 완주를 장부에 적었다(plans_done)', flush=True)
    return want


def unmark_plan_done(market: str) -> bool:
    """계획표가 **다시 늘었으면** 그 시장의 완주 기록을 지운다 → `plans_done` 에서 뺀다.

    🚨 2026-12-24 — 미국 p4 를 완주로 적은 **뒤에** 3팩터 상한을 150→400 으로 올려
       2b 목표가 35,151 → 54,083 으로 늘었다(19,250칸 추가). 그런데 `mark_plan_done` 은
       이미 적혀 있으면 다시 쓰지 않으므로, 장부는 계속 '완주'라고 **거짓말**을 한다.
       측정 루프는 plans_done 을 안 보니 측정은 멈추지 않지만, 화면·보고는 이 값을 믿는다.
       판 번호를 올리지 않고 계획표를 넓히는 일은 앞으로도 있다(상한·구간·필드).
       그러니 할 일이 남아 있는 한 '완주'는 사실이 아니다 — 지운다.
    """
    m = _manifest()
    if (m.get('plans_done') or {}).get(market) != plan_ver(market):
        return False                     # 적혀 있지 않다 — 건드릴 것 없다
    m['plans_done'].pop(market, None)
    json.dump(m, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'↩ {market} 계획표가 다시 늘었다 — 완주 기록을 지운다(plans_done)', flush=True)
    return True


def _manifest_end() -> str | None:
    m = _manifest()
    return m.get('end') if m.get('plan') == PLAN_VER else None


def _git_sha() -> str:
    try:
        import subprocess
        return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip()[:12] or '?'
    except Exception:
        return '?'


def _env() -> dict:
    import platform
    return {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__}


def data_fp(P, end: str, extra: dict | None = None) -> str:
    """패널(과 지수 시계열)의 **종료일까지** 값의 지문. 끝에 새 주가 붙는 것은 지문을 바꾸지 않고,
    과거 값이 바뀌면(재빌드·소급 수집) 바뀐다 — 그때는 같은 계획표로 이어 돌리면 안 된다."""
    h = hashlib.sha256()
    e = pd.Timestamp(end)
    keep = np.asarray(P.dates <= e)
    h.update(','.join(map(str, P.syms)).encode())
    h.update(str(P.dates[keep][-1] if keep.any() else '').encode())
    getattr(P, 'full', lambda: P)()
    for c in sorted(P._base):
        a = np.ascontiguousarray(P._base[c].to_numpy()[keep], dtype='float32')
        h.update(c.encode()); h.update(np.nan_to_num(a, nan=-9.87e30).tobytes())
    for k, ser in sorted((extra or {}).items()):
        v = ser[ser.index <= e]
        h.update(k.encode()); h.update(np.nan_to_num(v.to_numpy('float64'), nan=-9.87e30).tobytes())
        h.update(','.join(v.index.strftime('%Y-%m-%d')).encode())
    return h.hexdigest()[:16]


#   ── 지문으로 감시할 지수 열 (2026-12-22) ────────────────────────────────────
#   🚨 run 42 KR 이 여기서 멈췄다: `지수 시계열 f2d4ab64→693659b5 — 종료일 2026-12-07
#      이전 데이터가 바뀌었다`. 멈춘 것 자체는 **맞는 동작**이다. 그런데 무엇이 바뀌었는지
#      실측해 보니 macro_long_px.parquet 17열 중 **TLT·IEF·HYG 세 열**뿐이었다
#      (각각 과거 5,450 · 5,426 · 4,448일의 값이 달라졌다). KOSPI·KOSDAQ·SPX·VIX·USDKRW 는
#      **바이트 단위로 같았다.**
#      셋은 전부 **배당을 주는 채권·하이일드 ETF** 다 — 분배금이 나올 때마다 수정종가가
#      과거까지 통째로 재조정된다. 매달 어긋난다는 뜻이고, 그때마다 계획표가 멈춘다.
#   그런데 측정은 이 세 열을 **읽지 않는다.** 명세가 지수를 쓰는 곳은 `exposure.index`
#      (v19 는 'MKT' = KOSPI+KOSDAQ) · `cash.index` · 벤치마크뿐이고, ui_quant 가
#      그걸 `_index('KOSPI')`·`_index('KOSDAQ')`·`_index(bm)` 로 읽는다. TLT·IEF·HYG 는
#      strategy·live·research 어디에서도 참조되지 않는다(전수 grep).
#   → 지문은 **측정이 읽을 수 있는 열만** 본다. 기준을 낮추는 게 아니라 **과녁을 맞히는 것**이다:
#      쓰는 열이 바뀌면 여전히 멈추고, 안 쓰는 열의 수정종가 재조정에는 안 멈춘다.
#      실측 증거 — 이 열들로만 재면 old·new 둘 다 be6eac5ceb4c4754 로 **같다.**
#      즉 이미 잰 53,382칸과 앞으로 잴 칸이 같은 지수 자료를 본다.
#   ⚠️ 새 명세가 여기 없는 지수 열을 쓰기 시작하면 **여기에 먼저 추가할 것.**
#      그러지 않으면 그 열이 바뀌어도 장부가 안 멈춘다(tests/test_index_watch.py 가 검사한다).
IX_WATCH = ('KOSPI', 'KOSDAQ', 'SPX', 'SPXTR', 'NDX', 'VIX', 'VIX3M', 'USDKRW')
#   지문의 **정의**가 바뀔 때마다 올린다(열 목록이든 계산법이든) — 장부가 한 번만 다시 적는다.
IX_VER = 3


def ix_fp(end: str, ix: dict | None, start: str | dict | None = None) -> str:
    """지수 시계열만의 지문 — **패널(시장)과 무관하다.** 과녁은 **측정이 읽는 구간뿐**이다.

    🚨 2026-12-24 — 측정 전체가 **1928년 S&P 한 점 때문에 멈췄다.** 두 번째다.
       12-23 은 SPX 가 1928-01-16 을 잃었고, 12-24 는 1928-01-17 을 잃었다 —
       `macro-long` 이 매일 커밋하며 **가장 오래된 하루를 계속 깎는다.** 허용표에 한 쌍씩
       넣는 방식으로는 **매일 멈춘다**(차니 "결국은 다해야지"가 매일 끊긴다).
       실측(12-23판 23e9d5b vs 12-24판 2970ec2): 감시 8열의 **종료일 이전 값은 0개가
       달랐고**, 유일한 변화가 그 1928년 한 행이었다. 측정 구간은 KR 2004-08-16 ·
       US 2014-03-01 부터라 1928년은 **어떤 칸도 읽을 수 없다.**
    → 과녁을 `시작일 − 2년 ~ 종료일` 로 좁힌다. 2년은 가장 긴 되돌아보기(52주)와
      레짐 계산에 넉넉한 여유다. 좁히면 **거짓 경보는 사라지고, 결과를 바꿀 수 있는
      변화는 그대로 잡힌다** — 관문이 약해지는 게 아니라 정확해진다.
      정의가 바뀌었으니 `IX_VER` 를 올린다 → ensure_manifest 가 한 번만 다시 고정하고
      `index_was`·`ix_note` 에 남긴다(자료가 바뀐 게 아니라 **자**가 바뀐 것이다).

    🚨 2026-12-22 2차 사고 — 전에는 `data_fp(패널, end, ix)` 로 쟀다. 그런데 data_fp 는
       패널의 종목·날짜·열도 같이 해싱하므로 **같은 지수 자료라도 KR 패널로 재면 be6eac5c,
       US 패널로 재면 c9c18bf8** 이 나온다. 원래 코드는 그걸 알고 '장부의 첫 시장 패널로 잴
       때만 비교' 하는 단서를 달아 두었는데(= US job 에서는 지수를 **아예 검사하지 않았다**),
       내가 감시 열을 좁히며 넣은 이주 코드에는 그 단서를 안 달았다. 그래서
       **US job 이 자기 패널로 잰 값(c9c18bf8)을 장부에 덮어썼고, 다음 KR job 이 그 값과
       안 맞아 또 멈췄다**(run 45·46 KR 실패).
    → 지수 지문은 **지수 자료만** 해싱한다. 그러면 두 시장 job 이 같은 값을 얻고,
      '첫 시장일 때만' 같은 단서가 필요 없어진다 — US 에서도 비로소 검사가 돈다(구멍 메움).
    """
    h = hashlib.sha256()
    e = pd.Timestamp(end)
    #   시작일 — dict 면 가장 이른 시장을 쓴다(지수 지문은 시장 무관이어야 한다).
    s0 = None
    if isinstance(start, dict):
        vals = [v for v in start.values() if v]
        s0 = min(vals) if vals else None
    elif start:
        s0 = start
    b = (pd.Timestamp(s0) - pd.DateOffset(years=2)) if s0 else None
    for k, ser in sorted((ix or {}).items()):
        v = ser[ser.index <= e]
        if b is not None:
            v = v[v.index >= b]
        h.update(k.encode())
        h.update(np.nan_to_num(v.to_numpy('float64'), nan=-9.87e30).tobytes())
        h.update(','.join(v.index.strftime('%Y-%m-%d')).encode())
    return h.hexdigest()[:16]


def _index_series() -> dict:
    """측정이 읽을 수 있는 지수 시계열만(벤치마크·현금·지수 게이트). 같은 파일이 매일 끝에 붙는다."""
    try:
        df = pd.read_parquet(os.path.join(ROOT, 'data', 'research', 'macro_long_px.parquet'))
        df.index = pd.to_datetime(df.index)
        return {c: df[c].dropna() for c in df.columns if c in IX_WATCH}
    except Exception:
        return {}


GATE = os.path.join(OUT, 'start_gate.json')


def _gate_or_exit():
    """측정 조건을 **처음 고정하기 전에** 데이터가 최종인지 확인한다(12-20).

    한 번 고정한 뒤 패널 과거값이 바뀌면 지문이 어긋나 계획표가 멈춘다(맞는 동작이다). 그러니
    과거 데이터 작업(단위 오류 정리 반영 · P6 과거 데이터 통합)이 끝나기 전에 고정하면 다시 재야 한다.
    `start_gate.json` 의 조건 — data_final=true 이고, 패널 asof 가 panel_asof_min 이상 — 을 다 채워야 시작한다."""
    try:
        g = json.load(open(GATE, encoding='utf-8'))
    except Exception:
        g = {}
    try:
        info = json.load(open(os.path.join(ROOT, 'results', 'quant_panel_info.json'), encoding='utf-8'))
    except Exception:
        info = {}
    why = []
    if not g.get('data_final'):
        why.append('data_final=false (과거 데이터 통합 대기)')
    if g.get('panel_asof_min') and str(info.get('asof') or '') < g['panel_asof_min']:
        why.append(f"패널 asof {info.get('asof')} < {g['panel_asof_min']}")
    if why:
        print('::notice title=측정 조건 고정 대기::' + ' · '.join(why) +
              ' — results/exhaustive/start_gate.json 을 채우면 그다음 실행이 시작한다', flush=True)
        raise SystemExit(0)


#   ── 지문이 바뀌어도 이어 가도 된다고 **사람이 판정한** 한 쌍 (2026-12-23 차니 결정) ─────────
#   관문은 그대로 둔다. 여기 **정확히 적힌 (시장, 옛 지문, 새 지문)** 세 쌍만 통과한다 —
#   와일드카드도, '차이가 작으면' 같은 자동 판정도 없다. 모르는 변화는 전과 같이 멈춘다.
#   통과시킬 때는 조용히 넘기지 않는다: 장부 `data_was` 에 옛 지문·근거·회차를 적고, 화면
#   '측정 조건 고정' 줄에도 띄운다(ui_exhaustive). 측정이 섞였다는 사실을 숨기지 않기 위해서다.
#   ⚠️ 새 쌍을 넣을 때는 **규모를 먼저 실측한다** — 이미 측정한 칸을 새 자료로 다시 재서
#      몇 칸이 얼마나 달라지는지. 그 숫자 없이 넣으면 그냥 관문을 끄는 것이다.
DATA_FP_OK = {
    ('KR', 'aa33adcd580c12f0', '3c707d2304ae8639'):
        '2026-12-23 — 미국 시총 수리(7f91250)가 research/quant_panel.py 를 고쳐 quant-panel 이 다시 '
        '돌았고, 그 워크플로가 **두 시장 패널을 같이** 만들기 때문에 한국 패널도 교체됐다(미국만 '
        '고쳤는데 한국이 멈췄다). 규모 실측: 한국 쪽 빌드 출력은 run 39·40 이 바이트 단위로 같고'
        '(3,681종 · 2,453,343행 · 열 커버리지 22항목 동일), 12-19 이후 새 권리락 0종. 이미 측정한 '
        '150칸을 새 패널로 다시 재니 **149칸 완전 동일**, 1칸만 MDD 0.01%p'
        '(p3|2a|KR|per:4+ma_x:10-40:5 · -40.52→-40.53 · CAGR 1.13 동일 · 매도 1,644 동일). '
        'data_fp 가 float32 로 해싱해 마지막 자릿수 한 비트도 지문을 바꾼다. '
        '근거 docs/research/2026-12-23_한국패널_지문변화.md',
}


#   지수 시계열도 같은 방식으로, 같은 조건(정확한 한 쌍 + 실측 근거)에서만 연다.
IX_FP_OK = {
    ('24d258bb4f510276', 'e6abacaf4e4d6d79'):
        '2026-12-23 — 매일 붙는 data/research/macro_long_px.parquet 의 12-22판(bd16e29)과 '
        '12-23판(23e9d5b)을 직접 대조했다. 감시 8열(KOSPI·KOSDAQ·SPX·SPXTR·NDX·VIX·VIX3M·USDKRW)의 '
        '**종료일 2026-12-07 이전 값은 0개가 달랐다**(최대 |차| 0.0000%). 유일한 변화는 '
        'SPX 가 **1928-01-16 하루를 잃은 것**(24,841→24,840일). 측정 구간은 KR 2004-08-16 · '
        'US 2014-03-01 부터이고 가장 긴 되돌아보기가 52주라, 1928년 값은 **어떤 칸도 읽을 수 없다.** '
        'ix_fp 가 날짜 목록까지 해싱해서 지문만 움직였다. '
        '근거 docs/research/2026-12-23_한국패널_지문변화.md',
}
def archive_market_plan(market: str, old: str) -> dict:
    """그 시장의 **옛 판** 줄을 보관본으로 **베껴 둔다**(원본은 건드리지 않는다). 파일별 줄 수.

    🚨 2026-12-23 — 이게 없으면 판을 올린 시장의 장부가 **조용히 사라진다.**
       `save_all()` 은 장부를 `done` 에서 통째로 다시 쓰는데, `load()` 가 옛 판 줄을 거르면
       다음 회차가 그 줄들을 원본에 안 적는다. p2 보관은 사람이 손으로 옮겼기에 이 구멍이
       드러나지 않았다. 보관을 코드가 하게 해서 두 번 다시 손에 맡기지 않는다.

    ⚠️ **원본에서 지우지 않는다 — 지울 필요가 없고, 지우면 위험하다.**
       ① 지울 필요 없음: `save_all()` 이 샤드를, `exhaustive_merge` 가 통짜 파일을 각각
          `done` 에서 다시 쓰므로 옛 판 줄은 저절로 빠진다.
       ② 지우면 위험: 통짜 `tried.jsonl` 에는 **다른 시장 줄도 들어 있다.** 시장 job 이
          그 파일을 고치면 워크플로의 `git pull --rebase -X theirs` 때문에
          **에러도 없이 한쪽이 사라진다**(exhaustive_merge 머리말의 바로 그 사고).
       그래서 읽기만 하고, 새로 만드는 `archive_{판}_{시장}/` 에만 쓴다.

    보관본에 **없는 줄만 덧붙인다**(uid 로 거른다) — 회차마다 돌아도 줄이 겹쳐 쌓이지 않는다.

    🚨 2026-12-24 — 전에는 `보관본이 있으면 건너뛴다` 였다. 그러면 **보관을 뜬 뒤에 쌓인
       옛 판 줄이 통째로 사라진다**: 보관 다음 회차의 `save_all()` 이 `done` 에서 장부를 다시
       쓰면서 옛 판 줄을 빼는데, 보관본은 '이미 있다'고 건너뛰어 그 줄을 받지 못한다.
       실측 — 한국 보관 10:37(53,673칸) 뒤 12:30 까지 **9,622칸**이 더 쌓여 있었다.
       차니 상시 지시: "기존 p3 결과는 절대 버리지 말고 이어서 진행해 줘"(12-22).
    """
    dst = os.path.join(OUT, f'archive_{old}_{market}')
    moved: dict = {}
    for nm in ('tried.jsonl', 'tried.part.jsonl', 'cand.jsonl', 'alias.jsonl'):
        for src in shard_paths(os.path.join(OUT, nm)):
            out = os.path.join(dst, os.path.basename(src))
            have = set()
            if os.path.exists(out):          # 이미 보관한 줄은 다시 쓰지 않는다
                for line in open(out, encoding='utf-8'):
                    try:
                        have.add(json.loads(line).get('uid', ''))
                    except Exception:
                        continue
            gone = []
            for line in open(src, encoding='utf-8'):
                try:
                    u = json.loads(line).get('uid', '')
                except Exception:
                    continue
                q = u.split('|')
                if len(q) >= 4 and q[0] == old and q[2] == market and u not in have:
                    gone.append(line)
                    have.add(u)
            if not gone:
                continue
            os.makedirs(dst, exist_ok=True)
            tmp = out + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                if os.path.exists(out):      # 있던 보관본을 먼저 그대로 옮겨 적는다
                    with open(out, encoding='utf-8') as g:
                        shutil.copyfileobj(g, f)
                f.writelines(gone)
            os.replace(tmp, out)             # 통째로 바꾼다 — 반쯤 쓴 보관본을 남기지 않는다
            moved[os.path.basename(src)] = len(gone)
    return moved


def ensure_manifest(panels: dict, run_id: str) -> dict:
    """첫 실행: 종료일 = 두 패널 공통 마지막 주에서 2주 앞(마지막 주는 늦게 고쳐지는 일이 있다) · 지문 기록.
    이후 실행: 지문을 다시 재서 다르면 **돌지 않는다**(측정 조건이 섞인 장부를 다시 만들지 않는다)."""
    m = _manifest()
    ix = _index_series()
    if m.get('plan') != PLAN_VER:
        _gate_or_exit()
        last = min(P.dates[-1] for P in panels.values())
        common = sorted(set.intersection(*[set(P.dates[P.dates <= last]) for P in panels.values()]))
        end = pd.Timestamp(common[-3] if len(common) >= 3 else common[-1]).strftime('%Y-%m-%d')
        UQ, _QS = _uq()
        start = {mk: (UQ.fin_start(P, mk) if mk == 'KR' else '2014-03-01') for mk, P in panels.items()}
        m = dict(plan=PLAN_VER, plans={mk: plan_ver(mk) for mk in panels},
                 end=end, start=start, created=run_id, git=_git_sha(), env=_env(),
                 data={mk: data_fp(P, end) for mk, P in panels.items()},
                 index=ix_fp(end, ix, start) if ix else None, ix_ver=IX_VER, ix_cols=list(IX_WATCH),
                 note='종료일·데이터 지문은 첫 실행이 한 번 정한다. 바꾸려면 PLAN_VER 를 올린다.', runs=[])
    FROZEN['end'] = m['end']
    for mk, P in panels.items():                 # 나중에 붙는 시장(첫 실행이 한 시장만 실은 경우)도 시작일을 한 번만 적는다
        if mk not in (m.get('start') or {}):
            UQ, _QS = _uq()
            m.setdefault('start', {})[mk] = UQ.fin_start(P, mk) if mk == 'KR' else '2014-03-01'
    FROZEN['start'] = dict(m.get('start') or {})
    #   ── 시장별 판 (2026-12-23) ───────────────────────────────────────────
    #   한 시장만 판을 올리면 **그 시장만** 처음부터 다시 잰다. 다른 시장의 장부·지문·
    #   시작일은 손대지 않는다. 옛 판 줄은 먼저 보관본으로 옮긴다(안 옮기면 save_all 이 지운다).
    #   판을 올리는 것은 되돌릴 수 없으니, 처음 고정할 때와 **같은 관문**(data_final)을 지난다.
    plans = dict(m.get('plans') or {})
    for mk in panels:
        was, want = plans.get(mk, m.get('plan')), plan_ver(mk)
        if was == want:
            plans.setdefault(mk, want)
            continue
        _gate_or_exit()
        mv = archive_market_plan(mk, was)   # 베끼기만 — save_all·merge 가 원본에서 빼 준다
        m.setdefault('data', {}).pop(mk, None)    # 그 시장 지문만 지운다 → 아래에서 새로 적힌다
        m.setdefault('plan_was', {})[mk] = was
        plans[mk] = want
        print(f'🧭 {mk} 판 {was}→{want} — 그 시장만 처음부터 다시 잰다 · 옛 장부 보관 {mv}', flush=True)
    m['plans'] = plans
    bad = []
    for mk, P in panels.items():
        want = (m.get('data') or {}).get(mk)
        got = data_fp(P, m['end'])
        if want and got != want:
            why = DATA_FP_OK.get((mk, want, got))
            if why:                      # 사람이 판정한 그 한 쌍만 — 아래 else 로 떨어지면 전과 같이 멈춘다
                m.setdefault('data_was', {}).setdefault(mk, []).append(
                    dict(old=want, new=got, run=run_id, why=why))
                m.setdefault('data', {})[mk] = got
                print(f'🧭 {mk} 패널 지문 {want}→{got} — 사람이 판정해 이어 간다(장부 data_was 에 남김)',
                      flush=True)
                print(f'   {why}', flush=True)
            else:
                bad.append(f'{mk} 패널 {want}→{got}')
        elif not want:
            m.setdefault('data', {})[mk] = got
    if ix and m.get('index'):
        got_ix = ix_fp(m['end'], ix, m.get('start'))
        #   지문의 **정의**가 바뀌면(감시 열·계산법) 한 번만 다시 적고 그 사실을 장부에 남긴다
        #   — 조용히 덮지 않는다. 자료가 바뀐 게 아니다.
        #   ix_ver 1 → 2 (2026-12-22): 감시 열을 측정이 읽는 8열로 좁히고, 계산을 패널과
        #   떼어냈다. 근거와 사고 경위는 IX_WATCH · ix_fp 주석.
        if m.get('ix_ver') != IX_VER:
            m['index_was'] = m.get('index')
            m['index'] = got_ix
            m['ix_ver'] = IX_VER
            m['ix_cols'] = list(IX_WATCH)
            m['ix_note'] = ('2026-12-24 — 과녁을 **측정 구간(시작일 −2년 ~ 종료일)** 으로 좁혔다. '
                            '그 전에는 시계열 처음부터 해싱해서, macro-long 이 매일 깎는 '
                            '**1928년 S&P 한 점**에 측정 전체가 멈췄다(12-23 1928-01-16 · '
                            '12-24 1928-01-17 — 이틀 연속). 실측상 종료일 이전 값은 0개가 달랐다. '
                            ' / 2026-12-22 — ① 감시 열을 측정이 읽는 8열로 좁혔다(TLT·IEF·HYG 는 '
                            '배당 ETF 라 분배금마다 수정종가가 과거까지 재조정되는데 어떤 명세도 '
                            '읽지 않는다 · 좁힌 열로는 12-20 판과 12-22 판의 지문이 같다). '
                            '② 지문을 패널과 떼어냈다 — 전에는 시장마다 다른 값이 나와 US job 이 '
                            '덮어쓴 값에 KR 이 멈췄다(run 45·46).')
            print(f"🧭 지수 지문 정의 변경(ix_ver→{IX_VER}) — {m['index_was']} → {got_ix} "
                  f"(감시 열 {len(IX_WATCH)}개 · 패널 무관)", flush=True)
        elif got_ix != m['index']:
            why_ix = IX_FP_OK.get((m['index'], got_ix))
            if why_ix:                   # 정확한 한 쌍만 — 모르는 변화는 아래 else 로 떨어져 멈춘다
                m.setdefault('index_log', []).append(
                    dict(old=m['index'], new=got_ix, run=run_id, why=why_ix))
                m['index'] = got_ix
                print(f"🧭 지수 지문 {m['index_log'][-1]['old']}→{got_ix} — 사람이 판정해 이어 간다"
                      f"(장부 index_log 에 남김)", flush=True)
                print(f'   {why_ix}', flush=True)
            else:
                bad.append(f"지수 시계열 {m['index']}→{got_ix}")
    m.setdefault('runs', []).append(dict(run=run_id, git=_git_sha(), env=_env(), ok=not bad, 불일치=bad or None))
    m['runs'] = m['runs'][-400:]
    json.dump(m, open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if bad:
        raise SystemExit('::error title=측정 조건 불일치::' + ' · '.join(bad) +
                         f' — 종료일 {m["end"]} 이전 데이터가 바뀌었다. 같은 계획표로 섞지 않는다'
                         ' — 그 시장만 PLAN_MARKET 에서 판을 올릴 것(다른 시장 장부는 그대로 둔다).')
    return m


def spec_sig(spec: dict) -> str:
    """명세의 정체성 — uid 가 달라도 명세가 같으면 같은 전략이다(p2 에서 11.6% 가 중복이었다)."""
    return hashlib.sha1(json.dumps(spec, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def load_alias() -> dict:
    out = {}
    for src in shard_paths(ALIAS):         # 통짜 + 시장별 샤드
        for o in _readl(src):
            if o.get('uid') and o.get('같은'):
                out[o['uid']] = o['같은']
    return out


def baseline(done: dict, market: str) -> dict | None:
    """0단계 출발 v1.9 — 장세 합격선이자 **지배 판정의 자리표**."""
    return done.get(f'{plan_ver(market)}|0|{market}|base')


def regime_pass(r: dict, base: dict | None) -> bool | None:
    """세 장세 **전부**에서 출발 v1.9 만큼은 되는가(벤치마크 0 이 아니라 v1.9 기준).

    자리표가 없으면 판정하지 않는다 — None 은 '모른다' 지 '실패' 가 아니다.
    """
    g, b = r.get('장세') or {}, (base or {}).get('장세') or {}
    if not b:
        return None
    for k in ('상승', '횡보', '하락'):
        if g.get(k) is None or b.get(k) is None:
            return None
        if g[k] < b[k]:
            return False
    return True


def dominates(r: dict, cagr: float | None, mdd: float | None) -> bool:
    """CAGR 은 더 높고 MDD 는 더 얕은가(MDD 는 음수라 '크다' = 얕다).

    한쪽만 좋은 칸을 통과시키면 '수익을 2배로 올리고 낙폭도 2배'를 개선으로 세게 된다.
    """
    if cagr is None or mdd is None:
        return False
    if (r.get('매도') or 0) < MIN_SELL:
        return False
    c, m = r.get('CAGR'), r.get('MDD')
    return c is not None and m is not None and c > cagr and m > mdd


def beats_v19(done: dict, market: str) -> list[dict]:
    """자리표(v1.9)를 지배하는 칸 — 단계 불문. 선별은 전부 이걸로 한다."""
    b = baseline(done, market) or {}
    return [r for r in done.values()
            if r.get('market') == market and r.get('stage') and dominates(r, b.get('CAGR'), b.get('MDD'))]


def pareto(rows: list[dict], keys=('CAGR', 'MDD')) -> list[dict]:
    """파레토 앞면 — 두 축 다 더 나은 칸이 없는 칸들. 단일 점수로 줄 세우지 않는다."""
    ok = [r for r in rows if all(isinstance(r.get(k), (int, float)) for k in keys)
          and (r.get('매도') or 0) >= MIN_SELL]
    out = []
    for r in ok:
        if not any(o is not r and all(o[k] >= r[k] for k in keys) and any(o[k] > r[k] for k in keys)
                   for o in ok):
            out.append(r)
    return sorted(out, key=lambda r: -r['CAGR'])


def _s1_uids(market: str) -> list[str]:
    """1단계 — 필드마다 ① **지표별 눈금** 띠(GRID · 7~22칸) ② 단측 임계 18칸(양방향 9점).

    띠는 지표마다 칸 수가 다르다(Σ243). 임계는 **그대로 백분위**다 —
    절대 눈금과 백분위를 같은 판에서 둘 다 본다(어느 쪽이 맞는지는 결과가 말한다).
    """
    out = []
    for _g, f in FIELDS:
        out += [f'{plan_ver(market)}|1b|{market}|{f}:{i}' for i in range(len(bins_of(f)))]
        out += [f'{plan_ver(market)}|1c|{market}|{f}:{op}{c}' for c in PCT_CUTS for op in ('pct<=', 'pct>=')]
    return out


def _s2_pair_uids(market: str) -> list[str]:
    """2단계 a — **22필드 전 쌍 × 5×5 구간 = 5,775칸.** 이게 '조밀한 2팩터 격자'다.

    p1 은 상위 8필드의 최량 구간만 짝지어 131칸(2.3%)을 돌리고 '전수' 라고 적었다.
    """
    fs = [f for _g, f in FIELDS]
    return [f'{plan_ver(market)}|2a|{market}|{a}:{i}+{b}:{j}'
            for a, b in itertools.combinations(fs, 2)
            for i in range(len(bins_of(a))) for j in range(len(bins_of(b)))]


def _s2_triple_uids(market: str, done: dict) -> list[str]:
    """2단계 b — 3팩터. 2단계 a 에서 **자리표를 지배한 쌍**에만 세 번째를 붙인다.

    전 조합은 C(22,3)×125 = 192,500칸(KR 73시간)이라 못 한다. 그래서 '좋은 쌍' 기준을
    단일 점수가 아니라 **지배**(CAGR 도 높고 MDD 도 얕다)로 둔다 — 한쪽만 좋은 쌍은 안 넘긴다.
    """
    b0 = baseline(done, market) or {}
    win = [r for r in done.values()
           if r.get('market') == market and r.get('tag') == '2a'
           and dominates(r, b0.get('CAGR'), b0.get('MDD'))]
    if not win:
        return []
    #   천장에 걸릴 때의 컷 — **CAGR 하나로 자르지 않는다**(2026-12-24).
    #   CAGR 순위와 Calmar(CAGR/|MDD|) 순위의 합으로 줄 세운다. 한쪽만 좋은 쌍은 이미
    #   `dominates` 에서 걸러졌으니, 여기서는 '둘 다 어느 정도 좋은' 순서를 쓴다.
    #   지금은 두 시장 다 천장 미만이라 **실제로 자르지 않는다** — 미래를 위한 규칙이다.
    if len(win) > S2_MAX_PAIRS_FOR_TRIPLE:
        def _calmar(r):
            md = abs(float(r.get('MDD') or 0.0))
            return (float(r.get('CAGR') or -999) / md) if md > 1e-9 else -999.0
        rc = {r['uid']: i for i, r in
              enumerate(sorted(win, key=lambda r: (-(r.get('CAGR') or -999), r['uid'])))}
        rk = {r['uid']: i for i, r in
              enumerate(sorted(win, key=lambda r: (-_calmar(r), r['uid'])))}
        #   ⚠️ 자르는 것은 **여기서** 끝낸다. 아래에서 다시 자르면 순위합이 CAGR 로 덮인다.
        win = sorted(win, key=lambda r: (rc[r['uid']] + rk[r['uid']], r['uid']))[:S2_MAX_PAIRS_FOR_TRIPLE]
    #   출력 순서만 CAGR 내림차순으로 고정한다(측정 순서가 회차마다 같게) — 더 자르지 않는다.
    win = sorted(win, key=lambda r: (-(r.get('CAGR') or -999), r['uid']))
    fs = [f for _g, f in FIELDS]
    # 12-20: 팩터 순서를 정규화한다(필드 이름순) — 전에는 'a+b+c' 와 'a+c+b' 가 따로 돌았다(319칸 중복).
    out = []
    for r in win:
        for c in fs:
            if c in (r.get('팩터') or []):
                continue
            for k in range(len(bins_of(c))):
                parts = sorted(r['몸통'].split('+') + [f'{c}:{k}'], key=lambda x: x.split(':')[0])
                out.append(f'{plan_ver(market)}|2b|{market}|' + '+'.join(parts))
    return list(dict.fromkeys(out))


def survivors(done: dict, market: str, tags: tuple, n: int) -> list[dict]:
    """다음 단계를 얹을 전략 — 자리표를 지배한 칸의 **파레토 앞면 상위 n**.
    하나만 고르면 그 하나가 틀렸을 때 뒤 단계가 전부 헛돈다(p1 이 그랬다)."""
    b0 = baseline(done, market) or {}
    rows = [r for r in done.values() if r.get('market') == market and r.get('tag') in tags
            and dominates(r, b0.get('CAGR'), b0.get('MDD'))]
    if not rows:                                  # 지배가 없으면 CAGR 순으로라도 — 빈손으로 멈추지 않게
        rows = [r for r in done.values() if r.get('market') == market and r.get('tag') in tags
                and (r.get('매도') or 0) >= MIN_SELL and r.get('CAGR') is not None]
    front = pareto(rows) or sorted(rows, key=lambda r: (-(r.get('CAGR') or -999), r.get('uid', '')))
    return front[:n]


def _s3_uids(market: str, done: dict) -> list[str]:
    """3단계 — 이산 필터 1~3개 조합을 **생존 전략 5개 각각** 위에 얹는다."""
    names = [d[0] for d in DIGITAL if not d[1].endswith('_q')]          # QoQ 신호는 연구실 주가표에만 있어 이 계획표에 넣지 않는다
    sets = [(a,) for a in names]
    sets += list(itertools.combinations(names, 2)) + list(itertools.combinations(names, 3))
    base = survivors(done, market, ('2a', '2b'), S3_BASES)
    if not base:
        b0 = baseline(done, market)
        if not b0:
            return []
        base = [b0]
    return [f'{plan_ver(market)}|3|{market}|{r.get("몸통") or "base"}~{"+".join(s)}' for r in base for s in sets]


def _s4_uids(market: str, done: dict, rng) -> list[str]:
    """4단계 — 포트폴리오 규칙. 축 하나씩 전수(생존 3개 위에) + 움직인 축만 난수."""
    _UQ, QS = _uq()
    S = _mod('sweep')
    base = survivors(done, market, ('3',), 3) or survivors(done, market, ('2a', '2b'), 3)
    if not base:
        return []
    out = [f'{plan_ver(market)}|4a|{market}|{r["몸통"]}~{k}={v}'
           for r in base for k in AX_ORDER if k in QS.AXES for v in S.SENS.get(k, [])]
    #   🚨 2026-12-23 — 관문은 **alias 도 같이 빼야** 한다. 안 그러면 4b·4c 가 **영영 안 열린다.**
    #     축 값이 바탕의 기본값과 같으면 명세가 바탕과 똑같아져 그 칸은 alias 로 적힌다
    #     (실측: US 4a 267칸 중 **23칸** — max_pos=10·max_w=0.3·cooldown=2·rebalance=1·init=0.5·
    #      index_ma=5·rank_out=0·ma_entry=0 이 그렇다. results/exhaustive/alias.US.jsonl 23줄).
    #     그 23칸은 영원히 `done` 에 안 들어가므로, alias 를 모르는 관문은 매 회차 "4a 가 아직
    #     안 끝났다"고 보고 4a 만 돌려준다. 그런데 plan() 은 `u not in al` 로 그 23칸을 걸러내
    #     **0칸**을 받는다 → "✓ US 계획표를 다 끝냈다" 를 찍고 끝난다. run 45~48 이 그랬다.
    al4 = load_alias()
    if [u for u in out if u not in done and u not in al4]:   # 4a 가 다 끝나야 4b 를 짠다(계획표 폭주 방지)
        return out
    body = base[0]['몸통']
    moved = moved_axes(done, market)
    b4 = []
    for _n in range(S4_RANDOM):
        if len(moved) < 2:
            break
        ks = rng.sample(moved, rng.randint(2, min(4, len(moved))))
        combo = {k: rng.choice(S.SENS[k]) for k in ks}
        b4.append(f'{plan_ver(market)}|4b|{market}|{body}~'
                  + ','.join(f'{k}={combo[k]}' for k in sorted(combo)))
    out += b4
    if [u for u in b4 if u not in done and u not in al4]:    # 4b 가 다 끝나야 4c 를 연다(같은 관문·같은 병)
        return out
    # 4c — S4_GRID 축을 **동시에** 건 전수. 키를 정렬해 적는다(_uid_meta 가 그대로 되읽는다).
    ax = [k for k in S4_GRID if k in QS.AXES and S.SENS.get(k)]
    for vals in itertools.product(*[S.SENS[k] for k in ax]):
        c = dict(zip(ax, vals))
        out.append(f'{plan_ver(market)}|4c|{market}|{body}~'
                   + ','.join(f'{k}={c[k]}' for k in sorted(c)))
    return out


def moved_axes(done: dict, market: str) -> list[str]:
    """4a 민감도에서 **CAGR 을 1%p 넘게 움직인** 축만 4b 난수 조합에 넣는다.
    안 움직이는 축을 넣으면 시도 수(= DSR 의 N)만 늘어 합격선을 혼자 올린다.
    AX_ORDER 순서로 돌려준다(dict 순서가 아니다) — 장부 순서에 계획표가 좌우되지 않게."""
    by: dict[str, list[float]] = {}
    for r in done.values():
        if r.get('tag') == '4a' and r.get('market') == market and r.get('축'):
            c = r.get('CAGR')
            if c is not None and (r.get('매도') or 0) >= MIN_SELL:
                by.setdefault(r['축'], []).append(float(c))
    S = _mod('sweep')
    return [k for k in AX_ORDER
            if k in by and len(by[k]) > 2 and (max(by[k]) - min(by[k])) > 1.0 and k in S.SENS]


_DEFER_MEMO: dict = {}


def deferred_uids(market: str, P, uids) -> set:
    """지금은 **잴 수 없는** 칸 — 패널에 없는 플래그 열을 쓰는 칸.

    🚨 2026-12-22 — 이걸 빼먹어서 **계획표가 2칸에서 멈췄다.** 측정 루프에서 그냥 `continue`
       했더니 그 칸이 `done` 에 들어가지 않고, `plan()` 은 "앞 단계가 끝나야 다음 단계를 연다"
       이므로 **1단계가 영영 안 끝나 2~4단계가 한 번도 열리지 않았다**(run 37: 1,312칸 재고
       1,171초 만에 할 일 없음, 남은 칸 2).
       그 2칸이 적자·자본잠식 칸이다. 그래서 계획표에서도 같이 빼 준다.

    파일로 남기지 않는다 — 패널에 열이 생기면 `missing_flags` 가 빈 집합을 주고 그 순간
    자동으로 다시 계획표에 들어온다. 보류 상태를 따로 적어 두면 그걸 지우는 걸 또 잊는다.
    """
    nf = _DEFER_MEMO.get((market, id(P)))
    if nf is None:
        nf = missing_flags(P, market)
        _DEFER_MEMO.clear()
        _DEFER_MEMO[(market, id(P))] = nf
    if not nf:
        return set()
    return {u for u in uids if _uid_flags(u) & nf}


def plan(market: str, P, done: dict) -> list[str]:
    """이 시장에서 **아직 안 돌린** uid 들. 단계는 앞 단계가 끝나야 열린다(관문).
    명세는 돌릴 때 `spec_of(uid, base)` 로 만든다 — 계획표는 uid 목록일 뿐이다."""
    rng = random.Random(f'{plan_ver(market)}|{market}')
    u0 = f'{plan_ver(market)}|0|{market}|base'
    if u0 not in done:
        return [u0]
    for maker in (lambda: _s1_uids(market),
                  lambda: _s2_pair_uids(market),
                  lambda: _s2_triple_uids(market, done),
                  lambda: _s3_uids(market, done),
                  lambda: _s4_uids(market, done, rng)):
        al = load_alias()
        cand = [u for u in maker() if u not in done and u not in al]
        #   🚨 2026-12-22 — 이 두 줄을 한 줄로 쓰면 **36분이 날아간다.** 처음에
        #     `[u for u in cand if u not in deferred_uids(market, P, cand)]` 라고 썼는데,
        #     내포 안의 호출은 **원소마다 한 번씩** 돈다. 2단계 32,336칸 × 32,336칸 스캔 =
        #     10억 번. run 38 이 1단계를 끝내고 2단계 계획표를 짜는 데 36분을 썼고,
        #     그 바람에 예산이 바닥나 US 는 한 칸도 못 쟀다. 반드시 **밖에서 한 번** 부른다.
        dfr = deferred_uids(market, P, cand)
        left = [u for u in cand if u not in dfr]
        if left:
            return left
    return []


# ── 장부 — 얇은 줄(전 칸) + 두꺼운 줄(후보) ──────────────────────────
def _uid_meta(uid: str) -> dict:
    """uid 하나로 그 칸이 무엇인지 되살린다 — 명세·분류를 파일에 적지 않아도 되게.

    uid 가 **유일한 열쇠**다. 꼴은 `{판}|{꼬리표}|{시장}|{몸통}` 이고, 몸통은 `~` 로 이어진 겹이다.
      1b  per:0                               (per 1분위 띠)
      1c  per:pct<=0.1                        (per 하위 10%)
      2a  per:0+psr:3                         (2팩터 격자)
      2b  per:0+psr:3+rs:4                    (3팩터) · 2d = 4팩터 · 2e = 5팩터 · 2f = 6팩터(2026-12-26)
      3   per:0+psr:3~흑자전환+이익가속        (이산 필터를 그 위에)
      4a  per:0+psr:3~흑자전환+이익가속~max_pos=15
      4b  per:0+psr:3~흑자전환+이익가속~cooldown=4,max_w=0.3
    겹을 그대로 적으니 **명세를 저장하지 않고도** 어느 칸이든 다시 만들 수 있다(spec_of).
    """
    p = uid.split('|')
    if len(p) < 4:
        return {}
    tag, mk, body = p[1], p[2], '|'.join(p[3:])
    st = {'0': 0, '1b': 1, '1c': 1, '2a': 2, '2b': 2, '2d': 2, '2e': 2, '2f': 2, '3': 3, '4a': 4, '4b': 4, '4c': 4}.get(tag)
    out = dict(uid=uid, market=mk, stage=st, tag=tag, 몸통=body)
    if tag == '0' and '~' not in body:
        return dict(out, 종류='자리표', 이름='출발 v1.9')
    plan = p[0]                      # ⚠️ 판마다 눈금이 다르다 — 보관본에 p3 눈금을 씌우지 않는다
    layers = body.split('~')
    fs, bins, nm = [], [], []
    for x in layers[0].split('+') if layers[0] not in ('', 'base') else []:      # 팩터 없이 신호만 쓰거나 조건이 아예 없는 전략(2026-12-30)
        f, _, v = x.rpartition(':')
        fs.append(f)
        if v.isdigit():
            bins.append(int(v))
            nm.append(bin_label(f, int(v), plan))
        else:
            op = 'pct<=' if v.startswith('pct<=') else 'pct>='
            c = float(v[len(op):])
            bins.append(v)
            nm.append(f'{f} ' + (f'하위 {int(c * 100)}%' if op == 'pct<=' else f'상위 {100 - int(c * 100)}%'))
            out.update(방향=op, 임계=c)
    # 조건 = spec_of 가 쓰는 **원값**(띠는 int, 임계는 'pct<=0.1' 꼴). 구간은 보고서용이라
    # 1c 에서 None 으로 덮인다 — 둘을 한 열쇠로 쓰면 임계 칸의 명세가 깨진다(12-10 실측 396칸 전멸).
    out.update(필드=fs[0] if fs else '', 팩터=fs, 조건=bins, 구간=bins, 이름='+'.join(nm))
    if tag == '1b':
        _bs = bins_of(fs[0], plan)
        _b = _bs[bins[0]] if 0 <= bins[0] < len(_bs) else ('pct', None, None)
        out.update(종류='띠', 구간=bins[0], 구간수=len(_bs), 눈금=_b[0],
                   하한=(_b[1] if _b[0] != 'flag' else None),
                   상한=(_b[2] if _b[0] != 'flag' else None),
                   플래그=(_b[1] if _b[0] == 'flag' else None))
    elif tag == '1c':
        out.update(종류='임계', 구간=None)
    elif tag == '2a':
        out['종류'] = '2팩터격자'
    elif tag in ('2b', '2d', '2e', '2f'):
        out['종류'] = f'{len(fs)}팩터'
    if len(layers) > 1:
        out.update(종류='이산', 필터=[x for x in layers[1].split('+') if x], 바탕=layers[0],
                   이름=' + '.join(x for x in (out['이름'], layers[1]) if x) or '조건 없음')
    if len(layers) > 2:
        out.update(종류='규칙', 바탕='~'.join(layers[:2]), 이름=out['이름'] + ' · ' + layers[2])
        if tag == '4a':
            k, _, v = layers[2].partition('=')
            out.update(축=k, 값=v)
        else:
            out['조합'] = dict(kv.split('=', 1) for kv in layers[2].split(','))
    return out


def _uid_flags(uid: str) -> set:
    """이 칸이 **플래그 열**(ni_neg·eq_neg)을 필요로 하면 그 열 이름들."""
    m = _uid_meta(uid)
    if not m:
        return set()
    plan_ = uid.split('|')[0]
    out = set()
    for f, v in zip(m.get('팩터') or [], m.get('조건') or []):
        if isinstance(v, int):
            bs = bins_of(f, plan_)
            if 0 <= v < len(bs) and bs[v][0] == 'flag':
                out.add(bs[v][1])
    return out


def missing_flags(P, market: str = None) -> set:
    """그 시장에서 **아직 못 쓰는** 플래그 열. 통째로 빈칸이거나, 측정 시작 구간이 비면 센다.

    ⚠️ 왜 필요한가: `ni_neg` 가 없으면 '적자' 칸의 조건이 아무 종목도 맞히지 못해
       **CAGR 0.0 · 매도 없음**으로 조용히 기록된다. 실측으로 확인했다(2026-12-21).
       그건 '성적이 0'이 아니라 '아직 못 쟀다'다. 0 을 성적으로 적으면 장부가 거짓이 된다
       (CLAUDE.md: 0건 저장을 ✅ 로 찍지 말 것 · 없는 데이터를 있는 척하지 않는다).
       그래서 못 재는 칸은 **계획표에 남겨 둔다** — 패널이 갱신되면 그때 잰다.

    ⚠️ 2026-12-22 — '어딘가에 값이 있다'로는 부족하다. US 플래그는 **2018 년부터**다
       (ni_neg 첫값 2018-03-05 · 2014~2017 은 0%). 측정 구간은 2014-03-01 부터이므로,
       그대로 재면 **첫 4년을 보유 0 으로 깔고** 성적을 낸다 — 조건이 나빠서가 아니라
       자료가 없어서 비는 건데 숫자는 '성적'으로 남는다.

    ⚠️ 같은 날, 두 번째 정정 — **절대 기준(시작 1년 20%)은 틀렸다.** 실측:
         KR 시작 1년(2004-08) per 1.97% · psr 2.84% · roe 0.00% · **ni_neg 2.15%**
         US 시작 1년(2014-03) per 34.20% · psr 43.35% · roe 41.75% · **ni_neg 0.00%**
       KR 은 **모든 재무 열이 다 같이 얇다** — ni_neg(2.15%)는 오히려 per(1.97%)보다 낫다.
       그런 판에서 적자 칸만 막으면, 같은 자료로 재는 per 칸들에는 적용하지 않는 잣대를
       적자 칸에만 들이대는 셈이다. US 는 다르다 — 옆 열에는 값이 있는데 플래그만 0% 다.
       → 기준을 **그 칸이 속한 지표와의 비교**로 바꾼다. 적자는 `per` 격자의 0번 칸이고
         자본잠식은 `pbr` 의 0번 칸이다. 물음은 하나다: **옆 칸들은 종목을 담는데
         이 칸만 비는가?** 같이 얇으면 그건 판 전체의 한계지 이 칸의 문제가 아니다.
    """
    bad = set()
    st = pd.Timestamp(bt_start(market)) if market else None

    def _head(col):
        """측정 시작 1년의 채움 비율. 잴 수 없으면 None."""
        try:
            M = P.get(col)
        except Exception:
            return None
        if M is None:
            return None
        if st is None:
            try:
                return float(pd.notna(np.asarray(M, dtype='float64')).mean())
            except Exception:
                return None
        try:
            h = M.loc[(M.index >= st) & (M.index < st + pd.Timedelta(weeks=52))]
            return float(h.notna().to_numpy().mean()) if len(h) else 0.0
        except Exception:
            return None

    #   플래그 → 그 플래그가 0번 칸으로 들어가 있는 지표(GRID 에서 거꾸로 찾는다)
    owner = {}
    for f, bs in GRID.items():
        for b in bs:
            if b[0] == 'flag':
                owner.setdefault(b[1], f)

    for c in ('ni_neg', 'eq_neg'):
        try:
            M = P.get(c)
        except Exception:
            bad.add(c)
            continue
        if M is None:
            bad.add(c)
            continue
        try:                        # 주차×종목 판이 아닐 수도 있다(시험용 가짜 등)
            if not bool(pd.notna(np.asarray(M, dtype='float64')).any()):
                bad.add(c)
                continue
        except Exception:
            continue
        mine = _head(c)
        ref = _head(owner.get(c) or 'per')
        if mine is None or ref is None:
            continue                # 잴 수 없으면 막지 않는다(막는 쪽이 기본이 아니다)
        if ref < 0.01:
            continue                # 옆 칸들도 비어 있다 — 판 전체의 한계지 이 칸 탓이 아니다
        if mine < ref * 0.5:
            bad.add(c)              # 옆 칸은 담는데 이 칸만 빈다 — 0 을 성적으로 적게 된다
    return bad


SHARE = os.path.join(OUT, 'grid_share.json')     # 칸마다 연도별 유니버스 점유율


def _bin_mask(P, field: str, b: tuple):
    """칸 하나의 마스크와 모수(그 칸이 적용될 수 있는 종목). 둘 다 (주 × 종목) bool."""
    #   패널에 없는 열이면 KeyError 다(옛 판에는 ni_neg·eq_neg 이 없다) — 재지 않고 넘어간다.
    try:
        M = P.get(b[1] if b[0] == 'flag' else field)
    except KeyError:
        return None, None
    if M is None:
        return None, None
    if b[0] == 'flag':
        den = M.notna()
        return (M == 1) & den, den
    den = M.notna()
    if b[0] == 'pct':
        return None, den                       # 분위 칸은 정의상 점유율이 일정하다 — 재지 않는다
    lo, hi = b[1], b[2]
    num = den.copy()
    if lo is not None:
        num &= (M >= float(lo))
    if hi is not None:
        num &= (M < float(hi))
    return num, den


def bt_start(market: str) -> str:
    """그 시장의 **백테스트 시작일**. grid_share 는 이 뒤만 재야 한다.

    2026-12-21 — 처음엔 패널 전체(KR 2002~)를 쟀는데, 그러면 **한 번도 백테스트하지 않는 해**가
    진폭을 부풀린다. 실측: KR pbr 0~0.5 의 진폭이 패널 전체로는 44.26%p 인데 그 중 41~50% 는
    전부 2002~2004 이고, 실제 측정 구간(2017-06-01~)에서는 9~29% 다. 없는 위험을 적지 않는다.
    """
    return (FROZEN.get('start') or (_manifest().get('start') or {})).get(market) \
        or ('2017-06-01' if market == 'KR' else '2014-03-01')


def grid_share(panels: dict) -> dict:
    """칸마다 **연도별 유니버스 점유율**을 잰다.

    왜: 절대값 칸은 해마다 유니버스를 다른 비율로 집을 수 있다. 'PER 10~15' 가 2018년엔
    유니버스의 12%, 2026년엔 2% 라면 그 칸의 성적은 조건이 아니라 **시기**를 고른 결과다
    (12-07 함정). 숨기지 않고 재서 적는다 — 화면이 이 숫자를 보고 경고를 붙인다.
    분위 칸은 정의상 일정하므로 재지 않는다(그게 분위를 쓰는 이유다).

    결과: {market: {field: {'bins': [{'i', '이름', '연도별': {년: 점유율%}, '최소', '최대', '진폭'}]}}}
    진폭(최대 − 최소, %p)이 크면 그 칸은 시기를 고른다.
    """
    out: dict = {}
    for mk, P in sorted(panels.items()):
        fm = {}
        _st0 = pd.Timestamp(bt_start(mk))      # 백테스트하지 않는 해는 빼고 잰다
        for _g, f in FIELDS:
            bs = bins_of(f)
            rows = []
            for i, b in enumerate(bs):
                num, den = _bin_mask(P, f, b)
                if num is None:
                    continue
                num, den = num.loc[num.index >= _st0], den.loc[den.index >= _st0]
                yr = pd.Series(num.index.year, index=num.index)
                n_ = num.sum(axis=1).groupby(yr).sum()
                d_ = den.sum(axis=1).groupby(yr).sum()
                sh = (n_ / d_.where(d_ > 0) * 100).dropna()
                if sh.empty:
                    continue
                rows.append(dict(i=i, 이름=bin_label(f, i),
                                 연도별={int(k): round(float(v), 2) for k, v in sh.items()},
                                 최소=round(float(sh.min()), 2), 최대=round(float(sh.max()), 2),
                                 진폭=round(float(sh.max() - sh.min()), 2)))
            if rows:
                fm[f] = dict(눈금=bs[0][0] if len(set(x[0] for x in bs)) == 1 else '혼합',
                             시작=str(_st0.date()), bins=rows)
        if fm:
            out[mk] = fm
    return out


def ensure_grid_share(panels: dict) -> None:
    """패널 지문이 같으면 다시 재지 않는다(한 번 재면 바뀌지 않는 값이다).

    ⚠️ 2026-12-22 — **장부(manifest)가 고정된 뒤에 불러야 한다.** 시작일이 거기서 오는데
       (KR 2004-08-16 = `UQ.fin_start`), 전에는 장부보다 먼저 불려서 폴백 2017-06-01 로
       쟀다. 그래서 시작일을 지문에 함께 넣는다 — 시작일이 달라지면 다시 잰다.
    """
    try:
        fp = {mk: data_fp(P, str(P.dates[-1].date())) for mk, P in sorted(panels.items())}
        fp['_시작'] = {mk: bt_start(mk) for mk in sorted(panels)}
    except Exception:
        return
    try:
        old = json.load(open(SHARE, encoding='utf-8'))
        if old.get('지문') == fp and old.get('눈금판') == GRID_VER:
            return
    except Exception:
        pass
    try:
        d = dict(눈금판=GRID_VER, 지문=fp, asof=time.strftime('%Y-%m-%d %H:%M'),
                 왜='절대값 칸이 해마다 유니버스를 다른 비율로 집으면 그 칸은 조건이 아니라 시기를 고른다(12-07 함정).',
                 시장=grid_share(panels))
        os.makedirs(OUT, exist_ok=True)
        #   'asof' 한 줄만 바뀐 파일을 매번 커밋하지 않는다(CLAUDE.md 경량화)
        _write_if_changed(SHARE, json.dumps(d, ensure_ascii=False, indent=1),
                          lambda ln: ln.strip().startswith('"asof"'))
        worst = sorted(((b['진폭'], f'{mk} {b["이름"]}')
                        for mk, fm in d['시장'].items() for _f, x in fm.items() for b in x['bins']),
                       reverse=True)[:5]
        print('📐 칸별 연도 점유율 진폭 상위: ' + ' · '.join(f'{n} {v:.1f}%p' for v, n in worst), flush=True)
    except Exception as e:
        print(f'⚠️ 점유율 측정 실패({type(e).__name__}: {e}) — 계속 간다', flush=True)


def _cond_of(f: str, v, plan: str | None = None) -> list[dict]:
    """몸통의 한 조각 → 조건 **목록**(절대값 칸은 하한·상한 두 조건이 된다).

    ⚠️ 왜 `between` 한 개가 아닌가: 엔진의 `between` 은 양끝을 **둘 다 포함**한다
       (quant_engine._cond). 그러면 0~5 와 5~10 에 '정확히 5' 가 둘 다 들어가 칸이 겹친다.
       `>= lo` 와 `< hi` 두 조건으로 쪼개면 겹치지 않는다. 조건은 전부 AND 라(logic='')
       개수가 늘어도 뜻은 같고, 값 조건은 분위 조건의 모수로 먼저 풀린다(엔진 428행).
    """
    if isinstance(v, int):
        bs = bins_of(f, plan)
        if not (0 <= v < len(bs)):
            raise ValueError(f'{f}:{v} — 이 판({plan or PLAN_VER})의 눈금은 {len(bs)}칸이다')
        b = bs[v]
        if b[0] == 'flag':
            return [dict(field=b[1], op='==', value=1)]
        lo, hi = b[1], b[2]
        if b[0] == 'pct':
            return [dict(field=f, op='pct_between', value=[lo, hi])]
        out = []
        if lo is not None:
            out.append(dict(field=f, op='>=', value=float(lo)))
        if hi is not None:
            out.append(dict(field=f, op='<', value=float(hi)))
        if not out:
            raise ValueError(f'{f}:{v} — 위아래가 둘 다 없는 절대값 칸은 조건이 아니다')
        return out
    op = 'pct<=' if str(v).startswith('pct<=') else 'pct>='
    return [dict(field=f, op=op, value=float(str(v)[len(op):]))]


HOLD = {'all': (100000, True), **{f'{k}{n}': (n, k == 'big') for k in ('big', 'small') for n in (10, 20, 50)}}      # 담을 종목: 전부 · 시총 큰 순 n · 작은 순 n
WT = ('equal', 'mcap', 'score')                  # 비중: 같은 금액 · 시가총액 · 시가총액 × 모멘텀 점수
EVERY = (1, 4, 13, 26, 52)                       # 교체 주기(주)
FREE_COST = {'KR': 0.005, 'US': 0.003}           # 편도 비용 — 보유 기간별 수익률 표와 같은 값(왕복 1.0% · 0.6%)


def free_spec(s: dict, market: str, hold: str, wt: str, every) -> dict:
    """조건을 깔지 않은 운용(2026-12-30 차니 "디폴트로 조건 단 하나도 두지 말고") — 교체하는 주마다 조건에 맞는 종목으로 다시 짜고 비중을 맞춘다.
    손절·상대강도 매도·지수 조건·불타기·종목당 상한은 없다. 직접 고르면 그 위에 얹는다."""
    n, big = HOLD[hold]
    return dict(s, full=True, max_pos=n, max_w=1.0, trim='none', weight=wt, rebalance=int(every), cost=FREE_COST[market], rank=dict(field='marcap', desc=big),
                entry=dict(init=1.0, pyramid=[]), exposure=dict(index=''), exit=dict(stop=0, trail=[], cooldown=0, signals=[]))


def way_of(uid: str) -> dict:
    """uid 끝의 `hold=big20,wt=mcap,every=13` → {'hold': …}. 조건 없이 잰 전략이 아니면 빈 dict."""
    x = uid.split('~')[2] if uid.count('~') >= 2 else ''
    d = dict(kv.split('=', 1) for kv in x.split(',') if '=' in kv)
    return {k: d[k] for k in ('hold', 'wt', 'every')} if {'hold', 'wt', 'every'} <= set(d) else {}


def spec_of(uid: str, base: dict):
    """uid → 명세. 파일에 명세를 적지 않는 대신 **언제든 다시 만든다**(겹을 차례로 쌓는다)."""
    m = _uid_meta(uid)
    if not m:
        return None
    if m['tag'] == '0' and not way_of(uid):
        return copy.deepcopy(base)
    FS = _mod('factor_search')
    s = copy.deepcopy(base)
    s['filters'] = FS._liq_filter(base) + [c
                                           for f, v in zip(m['팩터'], m['조건'])
                                           for c in _cond_of(f, v, uid.split('|')[0])]
    s['logic'] = ''
    if m.get('필터'):
        D = {d[0]: d for d in DIGITAL}
        s['filters'] = list(s['filters']) + [dict(field=D[n][1], op=D[n][2], value=D[n][3])
                                             for n in m['필터'] if n in D]
    if m.get('축') or m.get('조합'):
        _UQ, QS = _uq()
        S = _mod('sweep')
        combo = m.get('조합') or {m['축']: m['값']}
        fix = {}
        for k, v in combo.items():
            cand = [x for x in S.SENS.get(k, []) if str(x) == str(v)]
            fix[k] = cand[0] if cand else v        # 글자로 적힌 값을 원래 자료형으로
        w = way_of(uid)
        if w:                                      # 규칙을 하나도 깔지 않은 자리에서 시작해, 적힌 규칙만 얹는다
            s = free_spec(s, m['market'], w['hold'], w['wt'], w['every'])
        s = QS.apply(s, {k: v for k, v in fix.items() if k not in ('hold', 'wt', 'every')})
    if any(f['op'] in _uq()[0].Q.PCT_OPS for f in s['filters']):
        s['pct_base'] = [0]          # 백분율 순위는 시장 전체에서(2026-12-28 차니 승인). 전에는 다른 조건을 통과한 종목 안의 순위였다
    return s


def _slim(r: dict) -> dict:
    """얇은 줄 — uid + 숫자. 명세·월간곡선·레짐은 넣지 않는다(95B)."""
    g = r.get('장세') or {}
    o = {'uid': r['uid']}
    for k in _SLIM:
        v = r.get(k)
        if v is not None:
            o[k] = v
    if r.get('오류'):
        o['오류'] = r['오류']
    if any(g.get(k) is not None for k in ('상승', '횡보', '하락')):
        o['장세3'] = [g.get('상승'), g.get('횡보'), g.get('하락')]
    return o


def _unslim(o: dict) -> dict:
    """얇은 줄 → 계획표·보고서가 쓰는 꼴(uid 로 분류를 되살린다)."""
    r = dict(_uid_meta(o['uid']), **{k: v for k, v in o.items() if k != 'uid'})
    g = r.pop('장세3', None)
    if g:
        r['장세'] = dict(zip(('상승', '횡보', '하락'), g))
    return r


def _readl(path: str) -> list[dict]:
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding='utf-8') as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                out.append(json.loads(ln))
            except Exception:
                continue
    return out


def load() -> dict:
    """얇은 줄로 전 칸을 싣고, 두꺼운 줄(후보)이 있으면 그 위에 덮는다.
    p1 장부(trials.jsonl)는 읽기만 한다 — PLAN_VER 가 달라 계획표에는 안 쓰이고, 보고서에서 뺀다."""
    done: dict[str, dict] = {}
    #   2026-12-22 — **통짜 파일 + 시장별 샤드를 전부** 읽는다(uid 가 열쇠라 겹쳐도 안전하다).
    #   병렬로 갈라 쓰기 전의 tried.jsonl(KR 1단계 657칸)이 여기서 그대로 살아난다.
    for src in shard_paths(TRIED):
        for o in _readl(src):
            if plan_live(o.get('uid', '')):   # 12-20: 다른 판의 줄은 절대 섞지 않는다
                done[o['uid']] = _unslim(o)
    for src in shard_paths(JOURNAL):                 # 저널 — 못 끝낸 회차의 칸
        for o in _readl(src):
            if plan_live(o.get('uid', '')):
                done.setdefault(o['uid'], _unslim(o))
    for src in shard_paths(CAND):          # 두꺼운 줄이 이긴다(월간곡선·반분할)
        for r in _readl(src):
            if plan_live(r.get('uid', '')):
                done[r['uid']] = dict(done.get(r['uid']) or {}, **r)
    return done


def _is_cand(r: dict, b0: dict, keep: set) -> bool:
    return (r['uid'] in keep or r.get('stage') == 0
            or dominates(r, (b0 or {}).get('CAGR'), (b0 or {}).get('MDD')))


def save_all(done: dict):
    """얇은 줄은 전 칸, 두꺼운 줄은 후보 + 단계·시장마다 무작위 표본 PBO_SAMPLE 개."""
    os.makedirs(OUT, exist_ok=True)
    keep: set = set()
    for mk in MARKETS:
        b0 = baseline(done, mk)
        for st in (0, 1, 2, 3, 4):
            rows = [r for r in done.values() if r.get('market') == mk and r.get('stage') == st]
            if not rows:
                continue
            # ① 파레토 앞면 ② CAGR 상위 40 ③ 무작위 표본(PBO 가 '고른 것들' 로만 재지 않게)
            keep |= {r['uid'] for r in pareto(rows)}
            keep |= {r['uid'] for r in sorted(rows, key=lambda r: -(r.get('CAGR') or -999))[:40]}
            have = [r for r in rows if r.get('m')]
            rng = random.Random(f'pbo|{mk}|{st}')
            keep |= {r['uid'] for r in rng.sample(have, min(PBO_SAMPLE, len(have)))}
            keep |= {r['uid'] for r in rows if dominates(r, (b0 or {}).get('CAGR'), (b0 or {}).get('MDD'))}
    rows = sorted(done.values(), key=lambda x: (x.get('stage') or 0, x.get('market', ''), x.get('uid', '')))
    if SHARD:
        #   샤드로 돌 때는 **내 시장 줄만** 쓴다. 남의 시장 줄까지 쓰면 두 job 이 서로의
        #   파일을 덮어쓰진 않아도 같은 칸을 두 샤드에 적어 저장소만 불린다.
        rows = [r for r in rows if r.get('market') == SHARD]
    tmp = TRIED + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(_slim(r), ensure_ascii=False, default=float) + '\n')
    os.replace(tmp, TRIED)
    tmp = CAND + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for r in rows:
            if r['uid'] in keep:
                f.write(json.dumps({k: v for k, v in r.items() if k != 'spec'},
                                   ensure_ascii=False, default=float) + '\n')
    os.replace(tmp, CAND)
    #   정본이 온전히 쓰였다 → 저널은 할 일을 다 했다. 지운다(저장소를 불리지 않는다).
    try:
        if os.path.exists(JOURNAL):
            os.remove(JOURNAL)
    except OSError:
        pass


def compact(done: dict) -> int:
    """p2 는 명세를 아예 저장하지 않으므로 할 일이 없다 — 메모리의 spec 만 떼어 둔다."""
    n = 0
    for r in done.values():
        if r.pop('spec', None) is not None:
            n += 1
    return n


def _dsr_true(OV, r_sel, sr, n_true: int) -> dict:
    """DSR 의 다중시도 보정은 '표본 수' 가 아니라 **진짜 시도 수**로 해야 한다.
    월간곡선은 PBO 표본(PBO_SAMPLE 칸)만 들고 있으므로, 그 수로 보정하면
    시도를 400번만 한 셈이 되어 DSR 이 부풀어 보인다(p2 는 단계마다 수천~1만 칸)."""
    d = OV.dsr(r_sel, sr)
    n = max(int(n_true or 0), len(sr))
    if n > len(sr) >= 2:
        v = float(np.var(np.asarray(sr, float), ddof=1))
        z1 = OV._N.inv_cdf(1 - 1.0 / n)
        z2 = OV._N.inv_cdf(1 - 1.0 / (n * math.e))
        sr0 = float(math.sqrt(v) * ((1 - OV.EULER) * z1 + OV.EULER * z2))
        d.update(sr0=round(sr0, 4), n_trials=n, dsr=round(OV.psr(r_sel, sr0), 4))
    return d


# ── 검증 ────────────────────────────────────────────────────────────
def _fine_n(mk: str) -> int:
    """정밀격자(f1, research/factor_fine.py) 중 이 판의 고유 칸 수 — DSR 분모에 넣는다."""
    pre = f'{plan_ver(mk)}f|'
    return sum(1 for o in _readl(os.path.join(OUT, 'fine.jsonl'))
               if o.get('uid', '').startswith(pre) and f'|{mk}|' in o['uid'] and not o.get('오류'))


def validate(done: dict, panels: dict) -> dict:
    """PBO · DSR · 종목 반분할 · 장세별 초과수익. 단순 시계열 반분할은 쓰지 않는다."""
    OV = _mod('overfit')
    out: dict = {'방법': {'PBO': 'CSCV 16조각 · 월간 수익률', 'DSR': '시도 수 보정 샤프',
                        '종목반분할': '종목 코드 해시 A/B',
                        '장세': '벤치마크 13주 수익률 ±5% · 합격선은 0 이 아니라 **출발 v1.9**',
                        '안 쓰는 것': '단순 시계열 반분할(2017~21 vs 22~26) — 차니 금지 2026-12-10'},
                 '단계': {}}
    for mk in MARKETS:
        for st in (1, 2, 3, 4):
            rows = [r for r in done.values() if r.get('stage') == st and r.get('market') == mk and r.get('m')]
            if len(rows) < 6:
                continue
            M, keep = _matrix(rows)
            key = f'{mk}/{st}단계'
            # 12-20: DSR 의 시도 N = 그 시장에서 **이 판으로 돌린 고유 명세 전부**(모든 단계 + 정밀격자 f1).
            #   단계 안 칸만 세면 같은 데이터에서 더 고른 만큼의 다중검정이 빠져 DSR 이 너그러워진다.
            n_stage = sum(1 for r in done.values() if r.get('stage') == st
                          and r.get('market') == mk and not r.get('오류'))
            n_all = sum(1 for r in done.values() if r.get('market') == mk and not r.get('오류')) + _fine_n(mk)
            d: dict = {'시도': n_all, '단계칸': n_stage, '표본': len(rows), '월': int(M.shape[0]) if M.size else 0}
            try:
                if M.shape[0] >= 32 and M.shape[1] >= 4:
                    d['PBO'] = OV.pbo(M, s=16)
            except Exception as e:
                d['PBO오류'] = f'{type(e).__name__}: {e}'[:120]
            try:
                if M.size:
                    sr = np.asarray([OV.sharpe(M[:, j]) for j in range(M.shape[1])], float)
                    j = int(np.nanargmax(sr))
                    d['DSR'] = _dsr_true(OV, M[:, j], sr, n_all)
                    d['DSR최량'] = rows[keep[j]].get('이름')
            except Exception as e:
                d['DSR오류'] = f'{type(e).__name__}: {e}'[:120]
            out['단계'][key] = d
    # 결선 — 단계마다 상위 5개에만 종목 반분할(한 건에 백테스트 2회라 비싸다)
    fin = []
    for mk in MARKETS:
        P = panels.get(mk)
        for st in (1, 2, 3, 4):
            rows = [r for r in done.values()
                    if r.get('stage') == st and r.get('market') == mk
                    and (r.get('매도') or 0) >= MIN_SELL and r.get('CAGR') is not None]
            b0 = baseline(done, mk) or {}
            # 결선 = **파레토 앞면**(CAGR·MDD 두 축) 상위 5. 단일 점수로 줄 세우지 않는다.
            for r in (pareto(rows) or sorted(rows, key=lambda r: -r['CAGR']))[:5]:
                e = dict(market=mk, stage=st, 이름=r.get('이름'), 점수=scored(r),
                         v19지배=dominates(r, b0.get('CAGR'), b0.get('MDD')),
                         BM지배=dominates(r, b0.get('BM_CAGR'), b0.get('MDD')),
                         CAGR=r.get('CAGR'), MDD=r.get('MDD'), 승률=r.get('승률'),
                         Sharpe=r.get('Sharpe'), 장세=r.get('장세'),
                         장세합격=regime_pass(r, baseline(done, mk)))
                if P is not None:
                    sp = r.get('spec') or spec_of(r['uid'], base_spec(mk))
                    e['반분할'] = r.setdefault('반분할', half_check(mk, sp, P)) if sp else None
                else:
                    e['반분할'] = r.get('반분할')
                fin.append(e)
    out['결선'] = fin
    out['기준선'] = {mk: {k: (baseline(done, mk) or {}).get(k)
                       for k in ('CAGR', 'MDD', 'Sharpe', '승률', '점수', 'BM_CAGR', '장세')}
                  for mk in MARKETS if baseline(done, mk)}
    return out


# ── 보고서 ──────────────────────────────────────────────────────────
def _n(x, d='-'):
    return d if x is None else (f'{x:,.2f}' if isinstance(x, float) else str(x))


def _i(x, d='-'):
    """매도 건수는 정수다 — '335.00' 으로 찍으면 표에서 수치가 아니라 소음이 된다."""
    return d if x is None else f'{int(round(float(x))):,}'


def _mark(v) -> str:
    """합격 표시. None 은 '모른다' 이지 '실패' 가 아니다 - ❌ 로 찍으면 거짓 보고가 된다."""
    return {True: '✅', False: '❌'}.get(v, '-')


def report(done: dict, val: dict, prog: dict) -> str:
    L: list[str] = []
    A = L.append
    A('# 무인 전수 백테스트 — 누적 보고서')
    A('')
    A(f"마지막 갱신 {time.strftime('%Y-%m-%d %H:%M')} UTC · "
      f"계획표 {' · '.join(f'{mk} {plan_ver(mk)}' for mk in MARKETS)} · "
      f"누적 시도 {len(done):,}건 · 원천 `results/exhaustive/tried.jsonl`(전 칸) · "
      f"`cand.jsonl`(후보·월간곡선)")
    A('')
    A('> 줄 세우는 기준은 **CAGR·MDD 두 축의 지배**다(단일 점수 아님 — 12-10 차니 지적). 매도 '
      f'{MIN_SELL}건 미만은 성적으로 세지 않는다. '
      f'**눈금은 지표마다 다르다**({GRID_VER} · Σ{sum(len(bins_of(f)) for _g, f in FIELDS)}칸/시장) — '
      'PER·PSR·PBR·영업이익률·ROE·RSI·RS 는 **절대값**(사람이 쓰는 단위), 나머지 15개는 **10분위**, '
      '1c 단측 임계는 전부 분위다. ⚠️ 절대값 칸은 해마다 유니버스를 다른 비율로 집을 수 있다 — '
      '그러면 조건이 아니라 **시기**를 고른 것이다(12-07 함정). 그래서 칸마다 연도별 점유율을 같이 잰다. '
      '1·2단계는 시총 하한만 남기고 그 조건으로 **갈아치운** 성적이고, 3·4단계는 앞 단계 생존자 위에 '
      '**더한** 성적이다 — 섞어 읽으면 틀린다.')
    A('')
    for mk, b in sorted((val.get('기준선') or {}).items()):
        g = b.get('장세') or {}
        A(f"**자리표 {mk} 출발 v1.9** — CAGR {_n(b.get('CAGR'))}% · MDD {_n(b.get('MDD'))}% · "
          f"승률 {_n(b.get('승률'))}% · 점수 {_n(b.get('점수'))} · "
          f"장세초과 {_n(g.get('상승'))}/{_n(g.get('횡보'))}/{_n(g.get('하락'))}%p")
        A('')
    A('## 진행')
    A('')
    A('| 시장 | 단계 | 끝낸 칸 | 남은 칸 |')
    A('|---|---|---|---|')
    for k, v in sorted(prog.items()):
        A(f"| {v['market']} | {v['stage']}단계 | {v['done']:,} | {v['left']:,} |")
    A('')

    # 1단계
    A('## 자리표·벤치마크를 **지배**한 칸 (CAGR 더 높고 MDD 더 얕다)')
    A('')
    A('> 2026-12-10 차니 지적으로 넣었다. p1 은 최소 레짐 Calmar 1등만 보고해서 '
      "'이기는 전략이 없다'고 적었는데, 같은 장부를 CAGR·MDD 두 축으로 보면 "
      '벤치마크를 양쪽 다 앞선 칸이 수백 개였다. 단일 점수로 줄 세우면 보고가 거짓이 된다.')
    A('')
    A('| 시장 | 매도 30건+ 칸 | v1.9 지배 | 벤치마크 지배 | 파레토 앞면 |')
    A('|---|---|---|---|---|')
    for mk in MARKETS:
        rs = [r for r in done.values() if r.get('market') == mk and r.get('stage')
              and (r.get('매도') or 0) >= MIN_SELL and r.get('CAGR') is not None]
        if not rs:
            continue
        b0 = (val.get('기준선') or {}).get(mk) or {}
        A(f"| {mk} | {len(rs):,} | {sum(1 for r in rs if dominates(r, b0.get('CAGR'), b0.get('MDD'))):,} | "
          f"{sum(1 for r in rs if dominates(r, b0.get('BM_CAGR'), b0.get('MDD'))):,} | "
          f"{len(pareto(rs)):,} |")
    A('')
    for mk in MARKETS:
        rs = [r for r in done.values() if r.get('market') == mk and r.get('stage')
              and (r.get('매도') or 0) >= MIN_SELL and r.get('CAGR') is not None]
        fr = pareto(rs)[:10]
        if not fr:
            continue
        A(f'### {mk} 파레토 앞면 상위 10')
        A('')
        A('| 조합 | 단계 | CAGR(%) | MDD(%) | 승률(%) | Sharpe | 매도 | 장세초과 상승/횡보/하락(%p) |')
        A('|---|---|---|---|---|---|---|---|')
        for r in fr:
            g = r.get('장세') or {}
            A(f"| {r.get('이름')} | {r.get('stage')} | {_n(r.get('CAGR'))} | {_n(r.get('MDD'))} | "
              f"{_n(r.get('승률'))} | {_n(r.get('Sharpe'))} | {_i(r.get('매도'))} | "
              f"{_n(g.get('상승'))} / {_n(g.get('횡보'))} / {_n(g.get('하락'))} |")
        A('')
    A('## 1단계 — 단일 팩터 분위 구간별')
    A('')
    for mk in MARKETS:
        rows = [r for r in done.values() if r.get('stage') == 1 and r.get('market') == mk]
        if not rows:
            continue
        A(f'### {mk}')
        A('')
        b0 = (val.get('기준선') or {}).get(mk) or {}
        A('| 필드 | 조건 | CAGR(%) | MDD(%) | 승률(%) | Sharpe | 매도 | v1.9지배 | 비고 |')
        A('|---|---|---|---|---|---|---|---|---|')
        for f in [x[1] for x in FIELDS]:
            fr = [r for r in rows if r.get('필드') == f]
            fr = sorted(fr, key=lambda r: (r.get('종류', ''), r.get('구간', 0), r.get('방향', ''),
                                           r.get('임계', 0)))
            for r in fr:
                cond = (f"{r.get('구간', 0) + 1}/{r.get('구간수')}분위" if r.get('종류') == '띠'
                        else f"{r.get('방향', '')}{r.get('임계')}")
                A(f"| {f} | {cond} | {_n(r.get('CAGR'))} | {_n(r.get('MDD'))} | "
                  f"{_n(r.get('승률'))} | {_n(r.get('Sharpe'))} | {_i(r.get('매도'))} | "
                  f"{_mark(dominates(r, b0.get('CAGR'), b0.get('MDD')))} | {THIN.get(f, '')} |")
        A('')

    # 2~4단계 상위
    for st, title in ((2, '2단계 — 팩터 조합'), (3, '3단계 — 이산 필터 조합'), (4, '4단계 — 포트폴리오 규칙')):
        A(f'## {title}')
        A('')
        for mk in MARKETS:
            rows = [r for r in done.values() if r.get('stage') == st and r.get('market') == mk]
            if not rows:
                continue
            b0 = (val.get('기준선') or {}).get(mk) or {}
            rows = [r for r in rows if (r.get('매도') or 0) >= MIN_SELL and r.get('CAGR') is not None]
            rows = sorted(rows, key=lambda r: -r['CAGR'])[:15]
            A(f'### {mk} (상위 15 · 전체 {len([1 for r in done.values() if r.get("stage") == st and r.get("market") == mk]):,}건)')
            A('')
            A('| 조합 | CAGR(%) | MDD(%) | 승률(%) | Sharpe | 매도 | v1.9지배 | BM지배 | 장세초과 상승/횡보/하락(%p) |')
            A('|---|---|---|---|---|---|---|---|---|')
            for r in rows:
                g = r.get('장세') or {}
                A(f"| {r.get('이름')} | {_n(r.get('CAGR'))} | {_n(r.get('MDD'))} | "
                  f"{_n(r.get('승률'))} | {_n(r.get('Sharpe'))} | {_i(r.get('매도'))} | "
                  f"{_mark(dominates(r, b0.get('CAGR'), b0.get('MDD')))} | "
                  f"{_mark(dominates(r, b0.get('BM_CAGR'), b0.get('MDD')))} | "
                  f"{_n(g.get('상승'))} / {_n(g.get('횡보'))} / {_n(g.get('하락'))} |")
            A('')

    # 검증
    A('## 검증')
    A('')
    A('단순 시계열 반분할(2017~21 vs 22~26)은 **쓰지 않는다**(차니 2026-12-10) — '
      '짧은 표본의 뒷 토막은 검증이 아니라 다른 한 장세다. 대신 PBO·DSR·종목 반분할·장세별 초과수익.')
    A('')
    A('| 단계 | 시도 | 월 | PBO | DSR | SR | 보정 SR0 |')
    A('|---|---|---|---|---|---|---|')
    for k, d in sorted(val.get('단계', {}).items()):
        p, s = d.get('PBO') or {}, d.get('DSR') or {}
        A(f"| {k} | {d.get('시도')} | {d.get('월')} | {_n(p.get('pbo'))} | {_n(s.get('dsr'))} | "
          f"{_n(s.get('sr'))} | {_n(s.get('sr0'))} |")
    A('')
    A('### 결선 — 종목 반분할 · 장세별')
    A('')
    A('| 시장 | 단계 | 조합 | 점수 | 반쪽A CAGR | 반쪽B CAGR | 둘다양수 | 장세 3개 전부 v1.9 이상 |')
    A('|---|---|---|---|---|---|---|---|')
    for e in val.get('결선', []):
        h = e.get('반분할') or {}
        A(f"| {e['market']} | {e['stage']} | {e.get('이름')} | {_n(e.get('점수'))} | "
          f"{_n((h.get('A') or {}).get('CAGR'))} | {_n((h.get('B') or {}).get('CAGR'))} | "
          f"{'✅' if h.get('둘다양수') else '❌'} | "
          f"{_mark(e.get('장세합격'))} |")
    A('')
    A('> 장세 합격선은 **출발 v1.9** 이다(벤치마크 0 이 아니다) — 상승장에서는 10종목+현금이 '
      '지수를 못 이기니(v1.9 자신도 -37%p) 0 을 선으로 쓰면 아무것도 통과하지 못한다. 12-10 실측.')
    A('')
    A('> 반분할 주의: RS 백분위는 각 반쪽 안에서 다시 매겨진다(분모가 반) — '
      "'같은 규칙' 이 아니라 '같은 뜻의 규칙' 이다.")
    A('')
    return '\n'.join(L)


def _write_if_changed(path: str, text: str, drop) -> bool:
    """내용이 같으면 쓰지 않는다 — 시각만 바뀐 파일을 매번 커밋하면 저장소가 불어난다
    (CLAUDE.md 2026-11-16). 12-10 실측: 계획표를 다 끝낸 실행이 '마지막 갱신' 한 줄 때문에
    6시간마다 커밋을 하나씩 남겼다. `drop` 은 비교에서 뺄 줄을 고르는 함수다."""
    old = ''
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            old = f.read()
    keep = lambda t: '\n'.join(ln for ln in t.splitlines() if not drop(ln))
    if old and keep(old) == keep(text):
        return False
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return True


# ── 실행 ────────────────────────────────────────────────────────────
def run(budget: float = 1080, markets=MARKETS, preset: str = 'v19', report_only: bool = False,
        retry_errors: bool = False) -> dict:
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    done = load()
    if retry_errors:          # 버그를 고친 뒤 '오류' 로 적힌 칸만 계획표에 돌려놓는다
        bad = [u for u, r in done.items() if r.get('오류')]
        for u in bad:
            done.pop(u)
        print(f'↻ 오류 {len(bad)}칸을 계획표에 돌려놓는다', flush=True)
    n0 = len(done)
    panels: dict = {}
    prog: dict = {}
    times: list[float] = []
    S = _mod('sweep')
    run_id = time.strftime('%Y%m%dT%H%M%S')
    led: list[dict] = []
    fresh: dict[str, list] = {}       # 이번 실행에 돌린 칸(시장|단계) — 공용 장부 요약용

    for mk in ([] if report_only else list(markets)):
        left_budget = budget - (time.time() - t0)
        if left_budget < 25:
            print(f'⏱  {mk}: 남은 시간 {left_budget:.0f}s — 건너뜀', flush=True)
            break
        share = left_budget / max(1, len(markets) - list(markets).index(mk))
        try:
            UQ, _QS = _uq()
            panels[mk] = UQ._panel(mk)
        except Exception as e:
            print(f'⚠️  {mk} 패널을 못 읽었다: {type(e).__name__}: {e}', flush=True)
            continue
        P = panels[mk]
        if 'end' not in FROZEN or mk not in ((_manifest().get('data') or {})):
            ensure_manifest({k: v for k, v in panels.items()}, run_id)
        #   ⚠️ 점유율은 **장부가 고정된 뒤** 잰다 — 시작일이 장부에서 온다(KR 2004-08-16).
        #      순서를 거꾸로 뒀다가 KR 을 폴백 2017-06-01 로 쟀다(2026-12-22).
        ensure_grid_share(panels)           # 지문이 같으면 즉시 반환 — 한 번만 잰다
        sigs = {r.get('sig'): u for u, r in done.items() if r.get('sig') and r.get('market') == mk}
        #   패널에 아직 없는 플래그 열을 쓰는 칸은 **돌리지 않는다**(0 을 성적으로 적지 않는다).
        _noflag = missing_flags(P, mk)
        if _noflag:
            _nd = len(deferred_uids(mk, P, _s1_uids(mk) + _s2_pair_uids(mk)))
            print(f"⏭  {mk}: 패널에 {'·'.join(sorted(_noflag))} 이(가) 없다 — 그 열을 쓰는 "
                  f'{_nd}칸을 **보류**한다(0 을 성적으로 적지 않고, 계획표도 막지 않는다). '
                  f'패널에 열이 생기면 그 회차에 저절로 다시 들어온다.', flush=True)
            if os.environ.get('GITHUB_ACTIONS'):
                print(f"::warning title=플래그 열 없음::{mk} {'·'.join(sorted(_noflag))} — "
                      f'적자·자본잠식 칸을 아직 못 잰다(quant-panel 재빌드 필요)', flush=True)
        t_mk = time.time()
        # 한 단계가 예산 중간에 끝나면 **다시 계획표를 받아** 다음 단계를 이어 돌린다.
        #   2026-12-10 첫 CI 실행: US 0단계(자리표 1칸)만 22초에 끝내고 18분 예산을 버렸다 —
        #   관문에 걸릴 때마다 한 번의 실행이 통째로 날아간다(6시간마다니 하루 4번).
        while True:
            left = min(share - (time.time() - t_mk), budget - (time.time() - t0))
            est = float(np.median(times)) if len(times) >= 3 else 3.0
            if left < est:
                break
            units = plan(mk, P, done)
            if not units:
                print(f'✓ {mk} 계획표를 다 끝냈다', flush=True)
                mark_plan_done(mk)
                break
            #   할 일이 남아 있는데 '완주'라 적혀 있으면 그건 거짓말이다 — 지운다.
            #   판 번호를 올리지 않고 계획표를 넓히면(상한·구간·필드) 이 일이 생긴다.
            unmark_plan_done(mk)
            st_now = (_uid_meta(units[0]).get('stage') or 0)
            k = f'{mk}|{st_now}'
            prog.setdefault(k, dict(market=mk, stage=st_now, done=0, left=len(units)))
            prog[k]['left'] = len(units)
            print(f'▶ {mk} {st_now}단계 · 할 일 {len(units):,}칸 · 남은 예산 {left:.0f}s', flush=True)
            base_spec_mk = base_spec(mk, preset)
            for uid in units:
                est = float(np.median(times)) if len(times) >= 3 else 3.0
                if time.time() - t_mk + est > share or time.time() - t0 + est > budget:
                    break
                t1 = time.time()
                m = _uid_meta(uid)
                if _noflag and (_uid_flags(uid) & _noflag):
                    continue        # 못 재는 칸 — done 에 넣지도, 남은 칸을 줄이지도 않는다
                spec = None
                try:
                    spec = spec_of(uid, base_spec_mk)      # 명세는 저장하지 않고 uid 로 다시 만든다
                    sg = spec_sig(spec)
                    if sg in sigs and sigs[sg] != uid:      # 12-20: 같은 명세 = 같은 전략 → 다시 돌리지도 세지도 않는다
                        with open(ALIAS, 'a', encoding='utf-8') as fh:
                            fh.write(json.dumps({'uid': uid, '같은': sigs[sg]}, ensure_ascii=False) + '\n')
                        prog[k]['left'] -= 1
                        continue
                    r = evaluate(mk, m.get('이름') or uid, spec, P,
                                 {kk: v for kk, v in m.items() if kk != '이름'})
                    r['run'] = run_id
                    r['sig'] = sg
                    sigs[sg] = uid
                except Exception as e:               # 한 칸이 죽어도 계획표는 계속 간다 — 이유를 장부에 남긴다
                    r = dict(m, 오류=f'{type(e).__name__}: {e}'[:200], run=run_id)
                times.append(time.time() - t1)
                r['uid'] = uid
                done[uid] = r
                try:                              # 저널 — 여기서 죽어도 이 칸은 살아남는다
                    with open(JOURNAL, 'a', encoding='utf-8') as _jf:
                        _jf.write(json.dumps(_slim(r), ensure_ascii=False, default=float) + '\n')
                except OSError as _je:
                    print(f'  ⚠️ 저널 기록 실패({_je}) — 계속 간다', flush=True)
                prog[k]['done'] += 1
                prog[k]['left'] -= 1
                fresh.setdefault(k, []).append(r)
                if prog[k]['done'] % 25 == 0:
                    print(f"  … {prog[k]['done']}/{len(units)} · {time.time() - t_mk:.0f}s · "
                          f"한 칸 {np.median(times):.2f}s", flush=True)
            if prog[k]['left'] > 0:                  # 예산이 떨어져 멈춘 것 — 다음 실행이 이어 돌린다
                break
        print(f"✓ {mk} {sum(v['done'] for v in prog.values() if v['market'] == mk)}칸 · "
              f"{time.time() - t_mk:.0f}s", flush=True)

    # 공용 장부(results/sweep_trials.jsonl)에는 **한 줄에 한 칸**이 아니라 **실행·단계마다 한 줄**만 남긴다.
    #   p2 는 칸이 44,000개다 — 칸마다 적으면 추적 중인 3MB 파일이 13MB 불어나는데,
    #   정작 원천은 tried.jsonl 이라 쓸 데가 없다(CLAUDE.md 2026-11-16 경량화).
    for k, rs in sorted(fresh.items()):
        mk, st = k.split('|')
        ok = [r for r in rs if r.get('CAGR') is not None and (r.get('매도') or 0) >= MIN_SELL]
        top = max(ok, key=lambda r: r['CAGR']) if ok else {}
        led.append(dict(fam=S._fam(mk, preset, 'none(CSCV)+종목반분할', {}), run=run_id,
                        tag=f'exhaustive:{st}', market=mk, preset=preset,
                        split='none(CSCV)+종목반분할',
                        combo={'칸': len(rs), '오류': sum(1 for r in rs if r.get('오류')),
                               '최량': top.get('이름'), 'uid': top.get('uid')},
                        spec_id=None, CAGR=top.get('CAGR'), MDD=top.get('MDD'),
                        Calmar=top.get('Calmar'), 최소레짐_Calmar=top.get('점수'),
                        매도=top.get('매도')))
    if led:
        S.ledger_append(led)
    nc = compact(done)
    val = validate(done, panels)
    save_all(done)
    summary = dict(run=run_id, plan=PLAN_VER,
                   plans={mk: plan_ver(mk) for mk in MARKETS}, 끝낸칸=len(done), 이번칸=len(done) - n0,
                   압축=nc, elapsed_s=round(time.time() - t0, 1), 진행=prog, 검증=val,
                   남은칸={mk: {'이번단계': len(plan(mk, panels[mk], done)),
                               '확정': sum(1 for u in [f'{plan_ver(mk)}|0|{mk}|base']
                                         + _s1_uids(mk) + _s2_pair_uids(mk) if u not in done)}
                        for mk in panels} if panels else {})
    # '남은칸' 은 두 가지다 — 이번 단계의 남은 칸과, **확정 계획표**(0·1·2a = 시장마다 6,282칸)의 남은 칸.
    # 2b·3·4 는 앞 단계 생존자에 달려 있어 미리 셀 수 없다(세는 척하면 거짓 보고가 된다).
    # 실행마다 달라지는 줄(run·경과·시각)은 비교에서 뺀다 — 그것만 다르면 파일을 건드리지 않는다
    _sum_skip = ('"run":', '"elapsed_s":', '"이번칸":', '"압축":')
    w1 = _write_if_changed(SUMMARY, json.dumps(summary, ensure_ascii=False, indent=1, default=float),
                           lambda ln: ln.strip().startswith(_sum_skip))
    w2 = _write_if_changed(REPORT, report(done, val, prog),
                           lambda ln: ln.startswith('마지막 갱신'))
    print(f"→ {REPORT}{'' if w2 else '(그대로)'} · {SUMMARY}{'' if w1 else '(그대로)'} · "
          f"이번 {summary['이번칸']}칸 · 누적 {len(done):,}칸 · {summary['elapsed_s']}s", flush=True)
    return summary


def main():
    ap = argparse.ArgumentParser(description='1~4단계 무인 전수 백테스트')
    ap.add_argument('--budget', type=float, default=float(os.environ.get('EX_BUDGET', 1080)),
                    help='이번 실행에 쓸 초(기본 1080 = 18분)')
    ap.add_argument('--market', default='both', choices=['both', 'KR', 'US'])
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--report-only', action='store_true', help='돌리지 않고 보고서만 다시 쓴다')
    ap.add_argument('--retry-errors', action='store_true',
                    help="'오류' 로 적힌 칸만 다시 돌린다(버그를 고친 뒤)")
    ap.add_argument('--restart', action='store_true', help='계획표를 처음부터(tried/cand.jsonl 을 .bak 으로 치운다)')
    a = ap.parse_args()
    #   한 시장만 돌리면 **그 시장의 샤드에 쓴다**(KR/US 병렬 — 두 job 이 같은 파일을 안 건드린다).
    #   'both' 면 지금까지처럼 통짜 파일에 쓴다. 읽기는 어느 쪽이든 통짜+샤드를 다 읽는다.
    if a.market in MARKETS:
        use_shard(a.market)
        print(f'🧩 샤드 {a.market} — 쓰기: {os.path.basename(TRIED)} · {os.path.basename(JOURNAL)}', flush=True)
    if a.restart:
        st = time.strftime('%Y%m%dT%H%M%S')
        for f in (TRIED, CAND, JOURNAL):
            if os.path.exists(f):
                os.replace(f, f'{f}.{st}.bak')
        print('계획표를 처음부터 — 옛 장부는 .bak 으로(p1 trials.jsonl 은 건드리지 않는다)')
    mks = MARKETS if a.market == 'both' else (a.market,)
    run(a.budget, mks, a.preset, a.report_only, a.retry_errors)


if __name__ == '__main__':
    main()
