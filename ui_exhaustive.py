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
   유효 = 매도 `MIN_SELL`(30)건 이상, **자리표(출발 규칙) 제외**. 30건 미만은 성적이 아니라 우연이다.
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

import collections
import importlib.util
import glob
import json
import math
import os
import re
import sys
import threading

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import lab_start as LS

import quant_engine as Q

ROOT = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(ROOT, 'results', 'exhaustive')
ARCH = os.path.join(DIR, 'archive_p2')            # 2026-12-20 폐기·보관된 p2·f1 장부
ACTIVE = DIR                                      # 지금 읽고 있는 폴더(_bind 가 정한다)
SUMMARY = os.path.join(DIR, 'summary.json')
TRIED = os.path.join(DIR, 'tried.jsonl')
CAND = os.path.join(DIR, 'cand.jsonl')
REPORT = os.path.join(DIR, 'REPORT.md')
#   상장 시장별 성적(2026-12-29 차니 "한국 누르면 코스피 코스닥 나눠서 … 미국도 마찬가지") — 전 전략을 그 시장 종목만으로 다시 쟀다(research 브랜치 by_board/).
#   저장소에 두면 100MB 가 늘어 프리릴리스에 두고, 처음 고를 때 내려받는다.
#   2026-12-30 차니 "RS 순 없이 다시 재서 교체하자" — 담는 종목 7 × 비중 3 × 교체 주기 5 = 105가지 방법마다 따로 잰 결과(research/lab_ways, 워크플로 lab-ways).
#   정해 둔 방법은 없다. 화면에서 고른 방법의 결과만 읽는다. 옛 결과(최대 10종목 · RS 높은 순 · 손절 …)는 results/lab_real 에 그대로 보관하고 화면에서는 쓰지 않는다.
WAY_VER = 'lab-ways-20261230'
WAYS = os.path.join(ROOT, 'results', 'lab_ways', WAY_VER)
WAY_URL = 'https://github.com/pcy604/stock-dashboard/releases/download/' + WAY_VER + '/lab_way_{tag}_{way}.zip'
WAY_SUM = os.path.join(ROOT, 'data', 'research', 'lab_ways.json')
HOLD = {'all': '조건에 맞는 종목 전부', 'big10': '시총 큰 순 10종목', 'big20': '시총 큰 순 20종목', 'big50': '시총 큰 순 50종목', 'small10': '시총 작은 순 10종목', 'small20': '시총 작은 순 20종목', 'small50': '시총 작은 순 50종목'}
WT = {'equal': '같은 금액', 'mcap': '시가총액 비중', 'score': '시가총액 × 모멘텀 점수'}
EVERY = {'1': '매주', '4': '4주', '13': '13주', '26': '26주', '52': '52주'}
BOARDS = {'KR': {'KOSPI': '코스피', 'KOSDAQ': '코스닥'}, 'US': {'NYSE': 'NYSE', 'NASDAQ': '나스닥'}}


SRC = SRC_PUB = 'STOCK STUDIAN 자체 백테스트'      # 파일 이름은 화면에 적지 않는다(2026-12-29 차니). 만드는 곳 = research/exhaustive_search.py
MK = {'KR': '🇰🇷 한국', 'US': '🇺🇸 미국'}
STAGE_TXT = {0: '자리표', 1: '1단계 단일 팩터', 2: '2단계 팩터 조합', 3: '3단계 이산 필터', 4: '4단계 포트폴리오 규칙'}
_STAGE = {'0': 0, '1b': 1, '1c': 1, '2a': 2, '2b': 2, '2d': 2, '2e': 2, '2f': 2, '3': 3, '4a': 4, '4b': 4, '4c': 4}   # 2b·2d·2e·2f = 팩터 3·4·5·6개
#   부호 색 — 한국은 빨강이 +, 미국은 초록이 +(2026-12-28 차니). COL(지수보다 나은 칸·시장 색)도 그 시장의 + 색이다
COL = {'KR': '#C8323A', 'US': '#1F9D63'}
NEG = {'KR': '#2563EB', 'US': '#C8323A'}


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


def _active_dir() -> str:
    """읽을 장부가 있는 폴더.

    2026-12-20 — p3(측정 조건 고정) 로 넘어가면서 p2·f1 장부가 `archive_p2/` 로 치워졌다.
    그런데 화면은 `results/exhaustive/` 만 보고 있어서 **탭 전체가 백지**가 됐다
    (산점도·팩터별 보기 9탭이 통째로 사라졌다 — 12-20 실측).
    새 측정이 끝나는 12-26 까지 아무것도 안 보이느니, 보관된 옛 측정을
    **'비교 불가'라고 크게 붙여서** 띄운다. 숨기는 쪽이 더 나쁘다.
    p3 가 한 줄이라도 쓰기 시작하면 이 함수는 **자동으로 새 폴더로 돌아간다**.
    """
    if os.path.exists(os.path.join(DIR, 'tried.jsonl')) or os.path.exists(os.path.join(DIR, 'summary.json')):
        return DIR
    if os.path.exists(os.path.join(ARCH, 'tried.jsonl')) or os.path.exists(os.path.join(ARCH, 'summary.json')):
        return ARCH
    return DIR


def _bind(d: str | None = None) -> str:
    """장부 경로를 한 폴더로 다시 묶는다. `render()` 가 그릴 때마다 부른다 —
    모듈이 클라우드 메모리에 남아 있어도 p3 가 시작되면 그 판으로 바로 옮겨 가게."""
    global ACTIVE, SUMMARY, TRIED, CAND, REPORT, FINE, FSUM, FBINS
    ACTIVE = d or _active_dir()
    SUMMARY = os.path.join(ACTIVE, 'summary.json')
    TRIED = os.path.join(ACTIVE, 'tried.jsonl')
    CAND = os.path.join(ACTIVE, 'cand.jsonl')
    REPORT = os.path.join(ACTIVE, 'REPORT.md')
    FINE = os.path.join(ACTIVE, 'fine.jsonl')
    FSUM = os.path.join(ACTIVE, 'fine_summary.json')
    FBINS = os.path.join(ACTIVE, 'fine_bins.json')
    return ACTIVE


def _mtimes() -> tuple:
    """캐시 열쇠 — 파일이 갱신되면 화면도 갱신되게.

    ⚠️ 2026-12-24 — **시장별 샤드도 센다.** 통짜 세 파일만 보면, 한 시장 job 만 돈 회차
       (샤드만 바뀐다)에 화면이 옛 값을 최대 10분이 아니라 **다음 통짜 갱신 때까지** 들고 있다.
       클라우드 앱은 며칠씩 안 내려간다(CLAUDE.md).
    """
    ps = [SUMMARY, TRIED, CAND] + [p for m in MK for p in _real_files(m)]
    for m in MK:
        ps += [_shard_sum(m), _shard_of(TRIED, m), _shard_of(CAND, m)]
    return (_way(), *(round(os.path.getmtime(p), 3) if os.path.exists(p) else 0.0 for p in ps))


def _shard_of(path: str, market: str) -> str:
    """`…/tried.jsonl` → `…/tried.KR.jsonl`."""
    head, ext = os.path.splitext(path)
    return f'{head}.{market}{ext}'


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


@st.cache_data(ttl=600, show_spinner=False)
def _rollfwd(key: tuple) -> dict:
    """롤포워드 — **살아남은 칸을 최신 종료일로 다시 잰** 값(2026-12-23 차니 지시).

    왜 따로 있나: 전수 장부는 종료일을 고정한다(그래야 88,000칸을 서로 비교할 수 있다).
    고정은 곧 낡음이라, 살아남은 칸만 매주 최신 종료일로 다시 재서 여기 쌓는다
    (`research/rollforward.py` · 고정 장부는 건드리지 않는다).

    돌려주는 것 — `end`(최신 기준일) · `frozen`(고정 종료일) · `rows`{(시장, uid): 행} · `n`.
    **종료일이 고정과 같으면 보여 줄 게 없다**(숫자가 같다) — 화면은 그때 열을 띄우지 않는다.
    """
    out = dict(end=None, frozen=None, rows={}, n=0, cov={})
    #   장부는 **시장마다** 따로다(두 job 이 같은 파일을 고치면 한쪽이 사라진다).
    #   옛 통짜 이름도 같이 읽는다 — 12-23 merge 잡이 만든 것이 남아 있을 수 있다.
    man: dict = {}
    for f in sorted(os.listdir(DIR)) if os.path.isdir(DIR) else []:
        if not (f.startswith('rollfwd_manifest') and f.endswith('.json')):
            continue
        try:
            man.update(json.load(open(os.path.join(DIR, f), encoding='utf-8')) or {})
        except Exception:
            continue                          # 한 시장 장부가 깨져도 나머지는 보여 준다
    if not man:
        return out
    ends = {v.get('end') for v in man.values() if isinstance(v, dict) and v.get('end')}
    out['end'] = sorted(ends)[-1] if ends else None
    fz = {v.get('frozen') for v in man.values() if isinstance(v, dict) and v.get('frozen')}
    out['frozen'] = sorted(fz)[-1] if fz else None
    for mk in man:
        f = os.path.join(DIR, f'rollfwd.{mk}.jsonl')
        if not os.path.exists(f):
            continue
        for line in open(f, encoding='utf-8'):
            try:
                o = json.loads(line)
            except Exception:
                continue                     # 한 줄이 깨져도 화면은 뜬다
            if o.get('uid') and o.get('end') == out['end']:
                out['rows'][(o.get('market'), o['uid'])] = o
    out['n'] = len(out['rows'])
    #   덮음 = 그 시장에서 **몇 칸 중 몇 칸을** 최신 종료일로 다시 쟀나. 부분만 덮었으면
    #   표에 `-` 가 섞인다 — 그 이유를 숫자로 적어야 거짓말이 안 된다.
    #   종료일은 **시장마다** 다를 수 있다(US 패널이 KR 보다 한 주 짧다 — 2026-12-23 실측).
    #   그래서 시장별 기준일을 같이 담고, 화면이 그대로 적는다. 날짜를 뭉개지 않는다.
    out['cov'] = {k: dict(n=v.get('잰칸'), all=v.get('cells'), pct=v.get('덮음'), end=v.get('end'))
                  for k, v in man.items() if isinstance(v, dict) and v.get('cells')}
    return out


def _rf() -> dict:
    """캐시 열쇠 = 장부 수정시각. 구름 서버가 옛 값을 며칠씩 들고 있지 않게."""
    try:
        k = tuple(round(os.path.getmtime(os.path.join(DIR, f)), 0)
                  for f in sorted(os.listdir(DIR)) if f.startswith('rollfwd'))
    except Exception:
        k = ()
    return _rollfwd(k)


def _mtimes_plan() -> tuple:
    """옛 판 탐지 전용 캐시 열쇠 — 장부(TRIED)만 보면 **보관본·샤드가 자라도 안 바뀐다.**
    새 판이 옛 판을 넘어선 순간을 늦게 알게 되므로, 그 파일들의 수정시각도 같이 센다."""
    ps = [MANIFEST]
    try:
        ps += [os.path.join(DIR, f) for f in sorted(os.listdir(DIR)) if f.startswith('tried.')]
        ps += [os.path.join(DIR, d, 'tried.jsonl') for d in sorted(os.listdir(DIR))
               if d.startswith('archive_')]
    except Exception:
        pass
    return tuple(round(os.path.getmtime(x), 3) if os.path.exists(x) else 0.0 for x in ps)


_UID_RE = re.compile(r'"uid"\s*:\s*"([^"]+)"')


def _plan_mk(path: str) -> dict:
    """그 파일의 (판, 시장)별 줄 수. uid 만 뽑아 센다 — 줄마다 JSON 을 다 풀지 않는다."""
    out: dict = {}
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                m = _UID_RE.search(line)
                if not m:
                    continue
                q = m.group(1).split('|')
                if len(q) >= 4:
                    out[(q[0], q[2])] = out.get((q[0], q[2]), 0) + 1
    except Exception:
        pass
    return out


@st.cache_data(ttl=600, show_spinner=False)
def _oldplan(key: tuple) -> dict:
    """판을 올렸지만 **새 판이 아직 옛 판보다 얇은** 시장 → 옛 판 보관본을 같이 읽는다.

    2026-12-23 차니 — "지금 꺼 끝에 다음꺼 시작 붙이면 깔끔하게 되는거 아냐?" 맞다.
    판을 올리면 그 시장 장부는 0칸부터다. 그 사이 화면에서 그 시장이 통째로 사라진다
    (US p3→p4 는 다시 재는 데 7시간). 그래서 넘어설 때까지 옛 판을 같이 보여 주고,
    넘어서면 **저절로** 빠진다. 섞은 사실은 숨기지 않는다(행마다 `판` 열 · 화면 안내).

    🚨 2026-12-23 두 번째 판 — 첫 판에 버그가 둘 있었고 **실제로 미국이 화면에서 사라졌다.**
       ① 보관본을 `archive_p3_US/tried.jsonl` 로 찾았는데, `archive_market_plan` 은
          **샤드 이름 그대로** 베낀다(실제 파일은 `tried.US.jsonl`). 그래서 못 찾았다.
       ② 살아 있는 칸 수를 `tried.{시장}.jsonl` 의 **줄 수**로 셌는데, 그 샤드는 그 시장
          search job 이 돌기 전까지 **옛 판 줄을 그대로 들고 있다**(US 는 p3 68,102줄).
          그래서 '새 판이 이미 68,102칸'으로 읽혀 보관본을 안 띄웠다.
       → 이제 ⓐ 보관 폴더의 `tried*.jsonl` 을 **전부** 읽고 ⓑ 살아 있는 칸은 화면이 실제로
         읽는 통짜 `tried.jsonl` 에서 **그 시장의 현재 판 줄만** 센다.
    """
    out: dict = {}
    try:
        m = json.load(open(MANIFEST, encoding='utf-8')) or {}
    except Exception:
        return out
    was_all = m.get('plan_was') or {}
    if not was_all:
        return out
    plans = m.get('plans') or {}
    #   🏁 엔진이 '그 시장 계획표를 다 끝냈다'고 적어 둔 값 — **이게 1순위 신호**다.
    #      칸 수 비교만 쓰면, 새 판이 옛 판보다 **적게** 끝났을 때 옛 판이 영영 안 빠진다
    #      (2b·3·4a 목표는 앞 단계 생존자에서 뽑혀 판마다 다르다 — 실측 US 2b 34,883→35,109).
    done_plans = m.get('plans_done') or {}
    live = _plan_mk(TRIED)                        # 화면이 실제로 읽는 파일에서 센다
    for mk, was in was_all.items():
        if done_plans.get(mk) and done_plans.get(mk) == plans.get(mk):
            continue                              # 새 판 완주 — 옛 판은 뺀다
        d = os.path.join(DIR, f'archive_{was}_{mk}')
        if not os.path.isdir(d):
            continue
        files = sorted(os.path.join(d, f) for f in os.listdir(d)
                       if f.startswith('tried') and f.endswith('.jsonl'))
        n, seen = 0, set()
        for f in files:                           # 통짜·샤드가 겹칠 수 있으니 uid 로 센다
            try:
                for line in open(f, encoding='utf-8'):
                    g = _UID_RE.search(line)
                    if not g:
                        continue
                    q = g.group(1).split('|')
                    if len(q) >= 4 and q[0] == was and q[2] == mk and g.group(1) not in seen:
                        seen.add(g.group(1))
                        n += 1
            except Exception:
                continue
        if n and n > live.get((plans.get(mk, ''), mk), 0):
            out[mk] = dict(plan=was, n=n, new=live.get((plans.get(mk, ''), mk), 0), files=files)
    return out


def _manifest() -> dict:
    """측정 조건 장부(`manifest.json`). 못 읽으면 빈 dict — 화면을 멈추지 않는다."""
    try:
        with open(MANIFEST, encoding='utf-8') as f:
            return json.load(f) or {}
    except Exception:
        return {}


def _shard_sum(market: str) -> str:
    """`…/summary.json` → `…/summary.KR.json`."""
    head, ext = os.path.splitext(SUMMARY)
    return f'{head}.{market}{ext}'


def _merge_prog(S: dict) -> dict:
    """단계별 진행을 **시장별 요약까지 합쳐** 돌려준다.

    키가 `KR|2`·`US|2` 라 시장끼리 겹치지 않는다. 통짜에 있는 시장은 통짜 값이 이긴다
    (합친 회차가 가장 나중이다). 통짜에서 빠진 시장만 그 시장 요약에서 가져온다.

    ⚠️ 줄마다 **그 줄을 만든 회차의 판**(`판`)을 박는다. `manifest.plans` 를 쓰면 안 된다 —
       한국 진행은 아직 p3 회차의 것인데 매니페스트는 벌써 p5 라, 그대로 붙이면 **p3 로 잰 진행을
       p5 라고 적는 거짓말**이 된다(2026-12-24 실측).
    """
    #   통짜 요약의 `plan` 은 **낡은 값**이다(2026-12-24 실측: 판이 US p4·KR p5 인데 `plan: p3`).
    #   통짜에 남은 줄은 정의상 살아 있는 판이므로 거기서는 `manifest.plans` 가 맞다.
    live = (_manifest().get('plans') or {}) if isinstance(_manifest().get('plans'), dict) else {}

    def _stamp(g: dict, mk: str | None = None, fb: dict | None = None) -> dict:
        pl = g.get('plans') if isinstance(g.get('plans'), dict) else {}
        got = {}
        for k, v in (g.get('진행') or {}).items():
            if not isinstance(v, dict):
                continue
            m0 = str(k).split('|')[0]
            if mk and m0 != mk:
                continue
            got[k] = dict(v, 판=pl.get(m0) or (fb or {}).get(m0) or g.get('plan'))
        return got

    out = _stamp(S, fb=live)
    have = {str(k).split('|')[0] for k in out}
    for m in MK:
        if m in have:
            continue
        p = _shard_sum(m)
        if not os.path.exists(p):
            continue
        try:
            g = json.load(open(p, encoding='utf-8')) or {}
        except Exception:
            continue
        out.update(_stamp(g, m))
    return out


def _real_key() -> tuple:
    return (_way(),) + tuple(round(os.path.getmtime(q), 3) if os.path.exists(q) else 0.0
                 for q in (os.path.join(_rdir(m), m + x) for m in ('KR', 'US') for x in ('.parquet', '.json')))


def _bd(m: str) -> str:
    """지금 이 화면에서 고른 상장 시장('KOSPI' …). 나라 전체를 보면 ''."""
    try:
        x = st.session_state.get('exh_bd')
    except Exception:
        return ''
    return x[1] if x and x[0] == m else ''


def _way_txt(w: str = '') -> str:
    d = _way_dict(w)
    return f"{HOLD[d['hold']]} · {WT[d['wt']]} · {EVERY[d['every']]}{' 교체' if d['every'] == '1' else '마다 교체'}" if d else '아직 고르지 않음'


@st.cache_data(ttl=3600, show_spinner=False)
def _way_rows(at: float) -> list:
    """방법 105가지 × 시장마다 요약 한 줄(research/lab_ways/pack.py 가 센 것)."""
    try:
        return json.load(open(WAY_SUM, encoding='utf-8'))
    except Exception:
        return []


_WAYV = {'지수보다 수익이 높은 전략의 비율': lambda q: q['up'] / max(q['n'], 1) * 100, '전략 수익률 중앙값과 지수의 차이': lambda q: q['gap'], '낙폭 중앙값': lambda q: q['mdd']}


def _ways_view(mkts: list, tsrc):
    """방법끼리 견주는 표 — 어느 방법도 미리 고르지 않는다. 숫자는 그 방법으로 잰 전략 전체를 센 값이다."""
    R = _way_rows(os.path.getmtime(WAY_SUM) if os.path.exists(WAY_SUM) else 0.0)
    if not R:
        return st.info('방법별 요약 자료를 읽지 못했습니다.')
    what = st.segmented_control('보는 값', list(_WAYV), default=list(_WAYV)[0], key='exh_way_what', label_visibility='collapsed') or list(_WAYV)[0]
    fn, now = _WAYV[what], _way_dict()
    hs, es = list(HOLD)[::-1], list(EVERY)
    for m in mkts:
        tag = m + (f'_{_bd(m)}' if _bd(m) else '')
        G = {(q['hold'], q['wt'], str(q['every'])): q for q in R if q['tag'] == tag}
        if not G:
            continue
        Z = {k: fn(q) for k, q in G.items()}
        one = next(iter(G.values()))
        top = max(abs(x) for x in Z.values())
        st.markdown(f"**{_mn(m)}** {what} ({'%p' if '차이' in what else '%'}) · 방법마다 전략 약 {round(one['all'], -3):,}개 · 지수 수익률 {one['base'][2]:.1f}%, 낙폭 {one['base'][3]:.1f}%"
                    + (_sign_key(m) if '차이' in what else ''), unsafe_allow_html=True)
        for box, w in zip(st.columns(3, gap='small'), WT):
            z = [[Z.get((h, w, e), np.nan) for e in es] for h in hs]
            cd = [[[HOLD[h], EVERY[e], q['n'], q['up'] / max(q['n'], 1) * 100, q['win'] / max(q['n'], 1) * 100, q['med'], q['mdd']] if (q := G.get((h, w, e))) else [''] * 7 for e in es] for h in hs]
            sc = dict(colorscale=_sign_scale(m), zmin=-top, zmax=top) if '차이' in what else dict(colorscale=[[i / 3, c] for i, c in enumerate(_RAMP[COL[m]] if '비율' in what else _RAMP[NEG[m]][::-1])], zmin=min(Z.values()), zmax=max(Z.values()))
            fig = go.Figure(go.Heatmap(z=z, x=[EVERY[e] for e in es], y=[HOLD[h].replace('조건에 맞는 종목 ', '') for h in hs], xgap=2, ygap=2, showscale=False, customdata=cd,
                                       text=[[f'{abs(x):.0f}' if '낙폭' in what and abs(x) >= 10 else f'{abs(x):.1f}' for x in q] for q in z], texttemplate='%{text}', textfont=dict(size=12),
                                       hovertemplate='%{customdata[0]} · %{customdata[1]}<br>지수보다 수익이 높은 전략 %{customdata[3]:.1f}%<br>낙폭까지 얕은 전략 %{customdata[4]:.1f}%'
                                                     '<br>수익률 중앙값 %{customdata[5]:.1f}% · 낙폭 중앙값 %{customdata[6]:.1f}%<br>매도 30건 이상 %{customdata[2]:,}개<extra></extra>', **sc))
            if now.get('wt') == w:
                i, j = es.index(now['every']), hs.index(now['hold'])
                fig.add_shape(type='rect', x0=i - .5, x1=i + .5, y0=j - .5, y1=j + .5, line=dict(color='#F59E0B', width=3))
            fig.update_layout(height=290, margin=dict(l=8, r=8, t=8, b=8), plot_bgcolor='#F6F7F9', xaxis=dict(type='category'), yaxis=dict(type='category'))
            with box:
                st.markdown(WT[w])
                st.plotly_chart(_axfit(fig), use_container_width=True, key=f'exh_way_{m}_{w}')
    st.caption('가로는 교체 주기, 세로는 담을 종목입니다. 조건에 맞는 종목이 정한 수보다 적으면 있는 만큼만 담습니다. 교체하는 주마다 조건에 맞는 종목으로 다시 짜고 비중을 맞춥니다. '
               '모멘텀 점수는 최근 1년에서 마지막 한 달을 뺀 수익률을 변동성으로 나눈 값이며, S&P 모멘텀 지수의 계산식을 따릅니다. '
               + ('주황 테두리가 지금 고른 방법입니다. ' if now else '') + '과거 성적이며 앞으로의 수익을 보장하지 않습니다.')
    tsrc(SRC_PUB + ' · 매도 30건 이상인 전략', asof=max(q.get('made', '') for q in R) or '미상')


def _mn(m: str) -> str:
    """화면에 적는 시장 이름 — 코스피만 골랐으면 '🇰🇷 코스피'."""
    b = _bd(m)
    return f'{MK[m].split()[0]} {BOARDS[m][b]}' if b else MK.get(m, m)


def _way() -> str:
    """지금 화면에서 고른 방법('big20-mcap-13'). 셋 중 하나라도 고르지 않았으면 ''."""
    try:
        x = [st.session_state.get(k) for k in ('exh_way_hold', 'exh_way_wt', 'exh_way_every')]
    except Exception:
        return ''
    return '-'.join(x) if x[0] in HOLD and x[1] in WT and x[2] in EVERY else ''


def _way_dict(w: str = '') -> dict:
    """{'hold': 'big20', 'wt': 'mcap', 'every': '13'} — 바로 계산도 같은 방법으로 한다."""
    return dict(zip(('hold', 'wt', 'every'), (w or _way()).split('-'))) if (w or _way()) else {}


_BLOCK = threading.Lock()


def _fetch(market: str, b: str = '', w: str = '') -> bool:
    """고른 방법의 결과를 내려받아 둔다(서버를 새로 띄운 뒤 방법마다 한 번). 다 받은 뒤에만 제자리에 놓는다 — 끊겨도 반쪽 파일이 남지 않는다."""
    w = w or _way()
    d = os.path.join(WAYS, w, b or market)
    if not w:
        return False
    if os.path.isdir(d):
        return True
    with _BLOCK:
        if os.path.isdir(d):
            return True
        import shutil
        old = sorted((q for q in glob.glob(os.path.join(WAYS, '*')) if os.path.basename(q) != w), key=os.path.getmtime)
        for q in old[:-15]:                              # 방법 하나가 약 40MB — 먼저 받은 것부터 지워 서버 디스크를 아낀다(다시 고르면 다시 받는다)
            shutil.rmtree(q, ignore_errors=True)
        import tempfile
        import urllib.request
        import zipfile
        os.makedirs(os.path.dirname(d), exist_ok=True)
        t = tempfile.mkdtemp(dir=os.path.dirname(d), prefix='.part_')
        try:
            z = os.path.join(t, 'z')
            with urllib.request.urlopen(WAY_URL.format(tag=market + (f'_{b}' if b else ''), way=w), timeout=60) as r, open(z, 'wb') as f:
                shutil.copyfileobj(r, f, 1 << 20)
            with zipfile.ZipFile(z) as q:
                for n in q.namelist():
                    if os.path.basename(n) == n:
                        q.extract(n, t)
            os.remove(z)
            os.rename(t, d)
            return True
        except Exception:
            shutil.rmtree(t, ignore_errors=True)
            return os.path.isdir(d)                       # 다른 실행이 먼저 받아 놓았으면 그것을 쓴다


def _rdir(market: str, b: str = '') -> str:
    return os.path.join(WAYS, _way() or '-', b or market)


def _real_files(market: str, b: str = '') -> list:
    """본 파일 + 팩터 4·5·6개 조각(research/lab_real.py 가 나눠 둔 것)."""
    ps = [os.path.join(_rdir(market, b), market + x + '.parquet') for x in ('', '_2d', '_2e', '_2f')]
    return ps[:1] + [p for p in ps[1:] if os.path.exists(p)]


def _real(market: str, columns: list | None = None, b: str = '') -> tuple:
    """(표, 메타) — 실제로 팔 수 있던 값으로 다시 잰 결과(research/lab_real.py). 없거나 깨졌으면 (None, {}) = 옛 장부를 쓴다."""
    try:
        meta = json.load(open(os.path.join(_rdir(market, b), market + '.json'), encoding='utf-8'))
        return pd.concat([pd.read_parquet(p, columns=columns) for p in _real_files(market, b)], ignore_index=True), meta
    except Exception:
        return None, {}


def _has_real(market: str) -> bool:
    """새 결과가 있나 — 표를 읽지 않고 파일만 본다(표는 시장당 10MB 라 물어볼 때마다 읽으면 메모리가 튄다)."""
    return all(os.path.exists(os.path.join(_rdir(market), market + x)) for x in ('.parquet', '.json'))


def _key(u) -> np.ndarray:
    """uid 글자 → 64비트 정수. 연도별 자료를 표에 맞춰 붙일 때만 쓴다."""
    return pd.util.hash_array(np.asarray(u, dtype=object), categorize=False)


def _drop_thin(d: pd.DataFrame) -> tuple:
    """(남긴 표, {tag: 뺀 수}) — 팩터 3개 이상인데 매도 30건이 안 되는 조합은 어느 화면에도 성적으로 나오지 않는다.
    메모리에 들고 있지 않고 **개수만** 센다(2026-12-26 — 3~6팩터가 60만 줄로 늘었다). 그 조합을 고르면 그 자리에서 계산한다."""
    tag = d['uid'].str.extract(r'^[^|]*\|([^|]*)\|', expand=False)
    out = tag.map(_NF).fillna(0).ge(3) & d['매도'].fillna(0).lt(30)
    small = {c: 'float32' for c in ('Sharpe', '승률', '점수', '장세_상승', '장세_횡보', '장세_하락') if c in d}
    return d[~out].astype(small), tag[out].value_counts().to_dict()


def _use_real(tried: list, cand: list, S: dict, old_plan: dict, only: tuple = ()) -> tuple:
    """새 결과가 있는 시장은 옛 장부 줄을 **전부 빼고** 새 줄만 쓴다 — 체결 가정이 다른 두 결과를 섞지 않는다."""
    real, new = {}, []
    for m, b in [only] if only else [(m, '') for m in MK]:
        d, meta = _real(m, ['uid', 'CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수', '장세_상승', '장세_횡보', '장세_하락', 'y0', 'BM_CAGR', 'BM_MDD'], b)
        if d is None or ACTIVE != DIR:
            continue
        mk_of = lambda r: (str(r.get('uid') or '').split('|') + ['', '', ''])[2]
        tried, cand = [r for r in tried if mk_of(r) != m], [r for r in cand if mk_of(r) != m]
        d, thin = _drop_thin(d)
        thin = {k: thin.get(k, 0) + (meta.get('thin') or {}).get(k, 0) for k in {*thin, *(meta.get('thin') or {})}}      # 파일에 개수만 남긴 것까지
        new.append(d.assign(market=m))               # 줄마다 dict 로 풀지 않는다 — 15만 줄이면 그것만 350MB 다(2026-12-26 메모리 초과)
        old_plan = {k: v for k, v in old_plan.items() if k != m}
        b = next(iter(d[d['uid'].str.split('|').str[1] == '0'].to_dict('records')), {})
        val = dict(S.get('검증') or {})
        #   단계별 PBO·DSR·결선은 옛 체결로 잰 값이라 새 결과 옆에 두지 않는다
        val['단계'] = {k: v for k, v in (val.get('단계') or {}).items() if not k.startswith(m)}
        val['결선'] = [f for f in (val.get('결선') or []) if f.get('market') != m]
        val['기준선'] = dict(val.get('기준선') or {}, **{m: {k: b.get(k) for k in ('CAGR', 'MDD', 'Sharpe')} | {
            'BM_CAGR': meta.get('BM_CAGR'), 'BM_MDD': meta.get('BM_MDD')}})
        S = dict(S, 검증=val, 진행={k: v for k, v in (S.get('진행') or {}).items() if not str(k).startswith(m)})
        real[m] = {k: meta.get(k) for k in ('made', 'cells', 'start', 'end')} | {'thin': thin}
    return tried, cand, S, old_plan, real, new


@st.cache_resource(ttl=6 * 3600, show_spinner=False, max_entries=1)
def _load(key: tuple) -> dict:
    """장부 → 표. `key` 는 파일 수정시각(캐시 무효화용)이라 함수 안에서 쓰지 않는다.

    ⚠️ 2026-12-26 — 접속자 **모두가 같은 표 하나**를 본다(cache_resource). 전에는 사람마다 사본을 떠서 넷이 함께 열면 1.8GB 까지 튀었다.
       그래서 돌려받은 표에 값을 써넣으면 안 된다 — 화면은 `_shared()` 로 받는다.
    """
    return _read_all()


@st.cache_resource(ttl=6 * 3600, show_spinner=False, max_entries=1)
def _load_board(key: tuple, market: str, b: str) -> dict:
    """상장 시장 하나의 장부. 나라 전체 표와 따로 둔다 — 한 사람이 코스피를 눌렀다고 모두의 표가 비워지지 않게."""
    return _read_all((market, b))


def _read_all(only: tuple = ()) -> dict:
    S = {}
    if os.path.exists(SUMMARY):
        try:
            S = json.load(open(SUMMARY, encoding='utf-8')) or {}
        except Exception:
            S = {}
    #   ⚠️ 2026-12-24 — 통짜 요약 하나만 읽다가 **진행 표에서 한국이 통째로 빠졌고**, `left` 가 0 이
    #      되어 화면이 "계획표를 모두 끝냈습니다"라고 **거짓말**을 했다(한국은 p5 로 64,000칸을
    #      처음부터 다시 재야 하는 중이었다). 통짜 요약은 `save_all()` 이 **살아 있는 판만** 다시
    #      쓰므로 판을 갓 올린 시장이 거기서 사라지는 게 정상이다 → 시장별 요약의 `진행` 을 합친다.
    #      ⚠️ **합치는 것은 `진행` 뿐이다.** `검증`(PBO·DSR·기준선)·`끝낸칸` 은 통짜 값을 그대로 둔다 —
    #      판이 다르면 자료가 달라 PBO 를 같이 계산할 수 없다(섞으면 없는 검증을 지어낸다).
    S['진행'] = _merge_prog(S)
    allreal = bool(only) or ACTIVE == DIR and all(_has_real(m) for m in MK)      # 두 시장 다 새 결과면 옛 장부(수십 MB)는 읽지 않는다
    tried, bad_t = ([], 0) if allreal else _readl(TRIED)
    cand, bad_c = ([], 0) if allreal else _readl(CAND)
    #   ── 옛 판을 이어 붙인다 (2026-12-23 차니: "지금 꺼 끝에 다음꺼 시작 붙이면 깔끔하게 되는거 아냐?") ──
    #   판을 올린 시장은 장부가 0칸부터 다시 쌓인다. 그 사이 화면에서 그 시장이 **통째로 사라진다**
    #   (12-23 US p3→p4 가 바로 그 경우 — 다시 재는 데 7시간이 걸린다).
    #   그래서 **새 판이 옛 판을 넘어설 때까지 옛 판 보관본을 같이 읽는다.** 넘어서면 저절로 빠진다.
    #   ⚠️ 섞은 사실을 숨기지 않는다 — 행마다 `판` 을 적고, 화면이 어느 시장이 옛 판인지 띄운다.
    old_plan = {} if allreal else _oldplan(_mtimes_plan())
    if old_plan:
        #   한 시장에 **한 판만** 보인다 — 섞으면 같은 전략이 두 줄로 보이고(옛 판·새 판),
        #   새 판 몇 칸은 통계로 뜻이 없다. 넘어서는 순간 통째로 바뀐다(차니: "깔끔하게").
        def _mk_of(r) -> str:
            q = str(r.get('uid') or '').split('|')
            return q[2] if len(q) >= 4 else ''
        tried = [r for r in tried if _mk_of(r) not in old_plan]
        for mk, v in old_plan.items():
            seen = set()
            for f in v['files']:                  # 통짜·샤드가 겹칠 수 있다 — uid 로 한 번만
                rows, _bad = _readl(f)
                for r in rows:
                    u = str(r.get('uid') or '')
                    q = u.split('|')
                    if len(q) >= 4 and q[0] == v['plan'] and q[2] == mk and u not in seen:
                        seen.add(u)
                        tried.append(r)

    tried, cand, S, old_plan, real, new = _use_real(tried, cand, S, old_plan, only)

    # 비어 있어도 **열은 있는** 표를 돌려준다 — 뒤 구역들이 `T['market']` 을 바로 읽기 때문에
    #   빈 DataFrame() 을 주면 KeyError 가 난다(2026-12-16 실측: summary.json 만 있고 장부가
    #   없는 상태에서 화면 전체가 죽었다. guard 가 잡아 주긴 하지만 그러면 탭이 백지가 된다).
    COLS = ['uid', 'market', 'tag', '판', 'stage', 'CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수',
            'Calmar', 'BM_CAGR', 'BM_MDD', 'y0', '장세_상승', '장세_횡보', '장세_하락']

    def frame(rows: list[dict]) -> pd.DataFrame:
        if not rows:
            return pd.DataFrame({c: pd.Series(dtype='float64' if c not in ('uid', 'market', 'tag') else 'object')
                                 for c in COLS})
        d = pd.DataFrame(rows)
        p = d['uid'].str.split('|', expand=True)
        if p.shape[1] >= 4:
            d['market'] = d.get('market', p[2]).fillna(p[2]) if 'market' in d else p[2]
            d['tag'] = d.get('tag', p[1]).fillna(p[1]) if 'tag' in d else p[1]
        d['stage'] = d['tag'].map(_STAGE)
        d['판'] = p[0] if p.shape[1] >= 4 else None      # 옛 판을 이어 붙였을 때 행마다 구분
        for c in ('CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수', 'Calmar', 'BM_CAGR', 'BM_MDD', 'y0'):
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
    if new:
        N = pd.concat(new, ignore_index=True)
        q = N['uid'].str.extract(r'^([^|]*)\|([^|]*)\|')
        N['tag'], N['판'] = q[1].map({t: t for t in q[1].unique()}), q[0].map({t: t for t in q[0].unique()})
        N['stage'] = N['tag'].map(_STAGE)
        N['Calmar'] = np.float32(np.nan)
        T = pd.concat([T, N[COLS]], ignore_index=True) if len(T) else N[COLS]
        del N, q, new
    canon_n = 0
    if len(T):
        canon_n = len({hash(_canon(u)) for u in T['uid']})      # 개수만 쓴다 — 글자 열로 들고 있으면 33만 줄에 30MB(2026-12-26)
        same = {}
        T['facs'] = [same.setdefault(f, f) for f in map(_uid_facs, T['uid'])]          # 2026-12-18 산점도 팩터 강조용 · 같은 묶음은 하나를 나눠 쓴다
    else:
        T['facs'] = pd.Series(dtype='object')
    thin_n = sum(n for r in real.values() for n in r['thin'].values())      # 메모리에 안 둔 줄도 센 수에는 들어간다
    _give_back()
    return dict(summary=S, tried=T, cand=C, bad_tried=bad_t, bad_cand=bad_c,
                real=real, vals=_rule_values(T),
                old_plan=old_plan,               # 옛 판을 이어 붙인 시장 — 화면이 그 사실을 띄운다
                name2uid=name2uid, body2uid=body2uid,
                uid_n=(int(T['uid'].nunique()) if len(T) else 0) + thin_n,
                canon_n=canon_n + thin_n, row_n=len(T) + thin_n)


def _give_back():
    """표를 읽느라 잠깐 쓴 메모리를 서버에 돌려준다(2026-12-26 — 33만 줄을 읽으면 80MB 가 남아 있었다)."""
    try:
        import pyarrow as pa
        import mem_trim
        pa.default_memory_pool().release_unused()
        mem_trim._state['at'] = 0.0               # 배포 직후에는 서버가 옛 mem_trim 을 쥐고 있다 — 새 인자를 쓰지 않는다
        mem_trim.trim()
    except Exception:
        pass


def _shared() -> dict:
    """`_load` 의 표를 화면이 쓸 모양으로 — 겉만 새로 만들어, 열을 덧붙여도 다른 사람이 보는 표는 그대로다."""
    return _own(_load(_mtimes()))


def _own(D: dict) -> dict:
    return dict(D, tried=D['tried'].copy(deep=False), cand=D['cand'].copy(deep=False))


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


def _fgroups(keys: list) -> dict:
    """팩터를 관점별(밸류에이션·펀더멘털·시장)로 묶는다 — 체크박스 고르기 판에 쓴다.
    ⚠️ 분류 목록은 `ui_quant._GROUPS` **한 곳**에서만 가져온다(화면 두 곳에 같은 분류를 적지 않는다).
       못 읽으면 한 덩어리로 보여 준다 — 틀린 분류를 지어내지 않는다.
    """
    _b = lambda k: k.split(':')[0]
    try:
        import ui_quant as _uq
        G = _uq._GROUPS
    except Exception:
        return {'📊 팩터': list(keys)}
    out, seen = {}, set()
    for g, bs in G.items():
        v = [k for k in keys if _b(k) in bs]
        seen |= set(v)
        if v:
            out[g] = v
    rest = [k for k in keys if k not in seen]
    if rest:
        out.setdefault('📈 시장 (가격·수급·업종)', []).extend(rest)
    return out


def _human(meta: dict, nb: int = 5) -> str:
    """uid 메타 → '사람이 읽는 조건 문장'. 예: 'PSR 상위 40%~60% + 영업이익률 하위 20%'."""
    if not meta:
        return '-'
    if meta.get('종류') == '자리표':
        return '출발점'
    out, fs, cond = [], meta.get('팩터') or [], meta.get('조건') or []
    #   2026-12-21 — 눈금이 지표마다 다르고 **판마다도 다르다**(p2 의 per:3 은 5분위 중
    #   4번째 · p3 는 절대값 10~15). 그래서 번호를 여기서 백분위로 환산하지 않고
    #   탐색기의 bin_range 에 묻는다. 없으면(옛 배포) 예전처럼 균일 분위로 적는다.
    _EXM, _plan = _ex(), str(meta.get('uid') or '').split('|')[0] or None
    _rng = getattr(_EXM, 'bin_range', None) if _EXM else None
    for f, v in zip(fs, cond):
        if isinstance(v, int):
            if _rng:
                out.append(f'{_fname(f)} {_rng(f, v, _plan)}')
            else:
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


def _n_facs(v: pd.DataFrame) -> pd.Series:
    """전략마다 쓴 팩터 개수(신호와 운용 규칙은 세지 않는다)."""
    return v['facs'].map(lambda t: len(t or ()))


def _uid_facs(uid: str) -> tuple:
    """그 칸이 **어떤 팩터를 썼나** 만 뽑는다. `p2|2a|KR|per:0+psr:3~흑자전환` → `('per','psr')`.

    `_uid_meta` 를 3만 줄에 부르면 느리고, 여기서는 팩터 이름만 있으면 된다.
    ⚠️ 팩터 열쇠 자체에 ':' 가 들어간다(`vol:26`) — 반드시 `rpartition` 으로 자른다.
       `partition` 으로 자르면 `vol` 과 `vol:26` 이 다른 팩터가 되어 강조가 어긋난다.
    이산 필터·규칙 겹(`~` 뒤)은 팩터가 아니므로 뺀다. 자리표(`base`)는 빈 튜플.
    """
    p = uid.split('|') if isinstance(uid, str) else []
    if len(p) < 4:
        return ()
    out = []
    for x in '|'.join(p[3:]).split('~')[0].split('+'):
        f, _, _v = x.rpartition(':')
        if f:
            out.append(f)
    return tuple(out)


def _uid_bands(uid: str, key: str) -> list:
    """그 칸에서 `key` 팩터가 **몇 번째 분위 밴드**였나. `per:3` → [3]. 밴드가 아니면(단측 임계) 뺀다.

    ⚠️ 팩터 열쇠에 ':' 가 들어가므로(`vol:26`) rpartition 으로 자른다.
    """
    p = uid.split('|') if isinstance(uid, str) else []
    if len(p) < 4:
        return []
    out = []
    for x in '|'.join(p[3:]).split('~')[0].split('+'):
        f, _, val = x.rpartition(':')
        if f == key and val.isdigit():
            out.append(int(val))
    return out


def _band_labels(_key: str, nb: int = 5, plan: str | None = None) -> dict:
    """밴드 번호 → 사람 말.

    ⚠️ 2026-12-21 — **팩터마다 눈금이 다르다**(p3 GRID: PER 22칸 절대값 · 부채비율 10분위 …).
       전에는 22개가 전부 같은 격자라 팩터를 안 봤는데, 이제는 봐야 한다. 숫자는
       탐색기 한 곳(`bins_of`·`bin_range`)에서만 가져온다 — 두 곳에 적으면 어긋난다.
       판(p2 보관본 vs p3)도 따라간다.
    """
    EX = _ex()
    bo, br = (getattr(EX, 'bins_of', None), getattr(EX, 'bin_range', None)) if EX else (None, None)
    if bo and br:
        try:
            return {i: br(_key, i, plan) for i in range(len(bo(_key, plan)))}
        except Exception:
            pass
    n = int(getattr(EX, 'NB', nb) or nb) if EX else nb
    step = 100 // n
    return {i: _band_txt(i * step, (i + 1) * step) for i in range(n)}


def _band_txt(lo: int, hi: int) -> str:
    """백분위 구간 두 끝 → 사람 말. (0,20)='하위 20%' · (80,100)='상위 20%' · (20,60)='20~60%'."""
    if lo <= 0:
        return '하위 %d%%' % hi
    if hi >= 100:
        return '상위 %d%%' % (100 - lo)
    return '%d~%d%%' % (lo, hi)


def _run_dt(stamp) -> pd.Timestamp | None:
    """'20261216T022650' (연구 스크립트의 실행 도장) → Timestamp. 해석 못 하면 None."""
    s = str(stamp or '')
    for f in ('%Y%m%dT%H%M%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            t = pd.Timestamp(pd.to_datetime(s, format=f))
        except Exception:
            continue
        #   ⚠️ 2026-12-22 — pd.to_datetime 은 **예외 없이 NaT 를 주기도 한다**(빈 문자열 등).
        #     NaT 는 None 이 아니라서 `is not None` 검사를 통과하고, 그 다음 줄의
        #     f'{run_dt:%Y-%m-%d}' 가 'NaTType does not support strftime' 로 터졌다.
        #     화면 전체가 ⚠️ 상자로 바뀌었다(test_smoke 가 잡았다).
        if pd.notna(t):
            return t
    return None


# ── 포트폴리오 규칙 축 (2026-12-21 차니) ────────────────────────────
#   "여기에 포트폴리오 축도 추가해 — 종목 최대 비중 · 최대 편입 종목 수 · 매수 단위 ·
#    월·분기 단위 리밸런싱 · 자동매도 조건"
#   장부(p2 4단계)에 **이미 돌려 둔 축**이다(실측 834칸). uid 꼬리에 `~max_pos=10,trail=20` 처럼 적힌다.
#   ⚠️ 여기 값은 **장부에 실제로 있는 값만** 보여 준다 — 없는 값을 칸으로 만들어 주지 않는다.
#      리밸런싱 주기는 **주 단위**다(4주 ≈ 한 달 · 13주 ≈ 한 분기).
# ── 기간 필터 (2026-12-23 차니 — "연구실 필터에 시작연도 필터") ──────────────
#   원천 = results/exhaustive_years/<시장>.parquet · .json (research/exhaustive_years.py). 칸마다 연도별 조각 다섯 값이라
#   어느 연속 구간이든 CAGR 과 **주간 MDD** 가 그대로 나온다. 전체 구간을 합치면 장부와 같은 것을 만들 때 확인한다.
#   12-22 판은 후보(cand.jsonl) 월간 곡선을 썼다 — 전체 칸의 4% 뿐이고 전체 기간 성적순으로 남긴 것이라 '최근에만 좋은' 칸이
#   안 보였고, MDD 도 월말이라 최대 13.5%p 얕았다. 그래서 바꿨다.
YDIR = os.path.join(ROOT, 'results', 'exhaustive_years')


def _yr_mod():
    sp = importlib.util.spec_from_file_location('_yr_ui', os.path.join(ROOT, 'research', 'exhaustive_years.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _ykey() -> tuple:
    fs = [os.path.join(YDIR, m + x) for m in ('KR', 'US') for x in ('.parquet', '.json')]
    return tuple(round(os.path.getmtime(p), 3) if os.path.exists(p) else 0.0 for p in fs) + _real_key()


def _real_years(market: str) -> list:
    try:
        return json.load(open(os.path.join(_rdir(market), market + '.json'), encoding='utf-8'))['years']
    except Exception:
        return []


def _year_span() -> dict:
    """{시장: 연도별 자료가 있는 해} — 표는 읽지 않는다."""
    out = {}
    for m in ('KR', 'US'):
        ys = _real_years(m) if _has_real(m) else []
        if not ys:
            try:
                ys = json.load(open(os.path.join(YDIR, m + '.json'), encoding='utf-8'))['years']
            except Exception:
                continue
        out[m] = ys
    return out


@st.cache_resource(ttl=3600 * 6, max_entries=1, show_spinner=False)
def _years(key: tuple, y0=None, y1=None, only: tuple = ()) -> dict:                      # ⚠️ 이름이 _ 로 시작하면 streamlit 캐시가 무시해 새 파일이 6시간 안 보인다
    """{시장: dict(uid=Index, A={'r': 칸×연도, …}, meta=…)}. 파일이 없거나 깨진 시장은 빠진다. 고른 해만 읽는다 — 33만 줄 × 23년을 늘 들고 있으면 150MB 다(2026-12-26)."""
    out = {}
    pick = lambda ys: [y for y in ys if (y0 or y) <= y <= (y1 or y)]
    cols = lambda ys: [f'{c}{y}' for c in LS.COLS for y in ys]
    for m, b in [only] if only else [('KR', ''), ('US', '')]:
        try:
            ys = pick(_real_years(m) or []) if _has_real(m) else []
            if ys:
                meta, us, As = json.load(open(os.path.join(_rdir(m, b), m + '.json'), encoding='utf-8')), [], []
                for p in _real_files(m, b):                      # 조각씩 읽고 바로 정수로 — 50만 줄을 한 번에 펴면 300MB 가 튄다(2026-12-26)
                    d = pd.read_parquet(p, columns=['uid', 'has_y'] + cols(ys))
                    d = d[d['has_y']]
                    us.append(_key(d['uid']))
                    As.append({c: d[[f'{c}{y}' for y in ys]].to_numpy() for c in LS.COLS})
                    del d
                out[m] = dict(uid=pd.Index(np.concatenate(us)), A={c: np.concatenate([a[c] for a in As]) for c in LS.COLS}, meta=dict(meta, years=ys))
                del us, As
                continue
            else:
                meta = json.load(open(os.path.join(YDIR, m + '.json'), encoding='utf-8'))
                ys = pick(meta['years'])
                d = pd.read_parquet(os.path.join(YDIR, m + '.parquet'), columns=['uid'] + cols(ys))
            if not ys:
                continue
            A = {c: d[[f'{c}{y}' for y in ys]].to_numpy() for c in LS.COLS}
            out[m] = dict(uid=pd.Index(d['uid']), A=A, meta=dict(meta, years=ys))
        except Exception:
            continue
    _give_back()
    return out


def _period_pick(ysp: dict, mkts: list) -> tuple:
    """기간 고르기. 돌려주는 것 = (y0, y1) 또는 (None, None) = 전체 기간. 고른 연도는 맨 위 비교표에 나온다."""
    ys = sorted({y for m in mkts for y in ysp.get(m, [])})
    if len(ys) < 3:
        st.caption(f"기간 필터 — {' · '.join(MK[m] for m in mkts)}은(는) 연도별 자료가 아직 없어 전체 기간만 봅니다.")
        return None, None
    #   2026-12-29 차니 — 버튼(전체·10년·5년·3년)을 없애고 가로 게이지의 양 끝을 끌어 연도를 고른다. 양 끝까지 벌리면 전체 기간.
    #   시장마다 자료가 있는 해가 달라 게이지도 따로 둔다(key 에 범위) — 같은 key 로 범위만 바꾸면 고른 해가 범위 밖이 되어 멈춘다.
    k = f'exh_per_{ys[0]}_{ys[-1]}'
    a, b = st.session_state.get('exh_per') or (ys[0], ys[-1])          # 시장을 바꿔도 고른 해를 이어 쓴다(자료가 있는 해까지만)
    a, b = (max(a, ys[0]), min(b, ys[-1])) if a <= ys[-1] and b >= ys[0] else (ys[0], ys[-1])
    y0, y1 = st.slider('기간', ys[0], ys[-1], (a, b), 1, format='%d년', key=k, width=360,
                       help='양쪽 끝을 끌어 시작 연도와 끝 연도를 정합니다. 전체 기간을 계속 돌리던 중 고른 기간만 떼어 낸 성적이며, 표·그래프·목록이 모두 바뀝니다. '
                            '연도는 달력 기준이고 올해도 한 해로 셉니다.')
    whole = (y0, y1) == (ys[0], ys[-1])
    st.session_state['exh_per'] = None if whole else (y0, y1)
    return (None, None) if whole else (y0, y1)


def _apply_period(D: dict, Y: dict, y0: int, y1: int) -> tuple:
    """장부 D 를 [y0, y1] 성적으로 바꾼 사본 + 시장별 안내. 아래 화면은 이 사본을 그대로 읽는다.

    구간 값을 다시 만들 수 없는 것(샤프·승률·장세 초과)과 연도별 자료가 없는 칸은 **빈칸**이다(전체 기간 값을 섞지 않는다).
    """
    YR, T, base, info = _yr_mod(), D['tried'].copy(deep=False), {}, []      # 바꾸는 열만 새로 만든다 — 나머지는 모두가 보는 표를 나눠 쓴다
    T['전체CAGR'], T['전체MDD'] = T['CAGR'], T['MDD']
    new = {c: np.full(len(T), np.nan, 'float64' if c in ('CAGR', 'MDD') else 'float32') for c in ('CAGR', 'MDD', '매도', 'BM_CAGR', 'BM_MDD')}
    mk, uid = T['market'].to_numpy(), T['uid'].to_numpy()
    for m, y in Y.items():
        meta, ys = y['meta'], y['meta']['years']
        a, b = max(y0, ys[0]), min(y1, ys[-1])
        if a > b:
            continue
        at = np.flatnonzero(mk == m)
        ix = pd.Index(y['uid'].to_numpy(), copy=False).get_indexer(_key(uid[at]) if y['uid'].dtype != object else uid[at])
        ok = ix >= 0
        got = LS.cut(YR, {c: q[ix[ok]] for c, q in y['A'].items()}, meta, [LS.of_uid(u) for u in uid[at[ok]]], a, b)      # 자료가 늦게 시작하는 팩터는 그해부터, 지수도 같은 해부터
        for c, val in zip(('CAGR', 'MDD', '매도', 'BM_CAGR', 'BM_MDD'), got):
            new[c][at[ok]] = np.round(val, 2)
        a = max(a, LS.BASE[m])
        if a > b:
            continue
        k = [j for j in at[ok] if T['stage'].iat[j] == 0][:1]
        base[m] = dict(zip(('BM_CAGR', 'BM_MDD'), (round(x, 2) for x in LS.index(YR, meta, a, b))))
        if k:
            base[m].update(CAGR=float(new['CAGR'][k[0]]), MDD=float(new['MDD'][k[0]]))
        info.append(dict(market=m, 시작=meta['base'][str(a)], 끝=meta['last'][str(b)], 있음=int(ok.sum()), 전체=len(at),
                         얇음=int((np.nan_to_num(T['매도'].to_numpy(float)[at[~ok]]) < 30).sum()), **base[m]))
    for c, val in new.items():
        T[c] = val
    for c in ('Sharpe', '승률', '장세_상승', '장세_횡보', '장세_하락', '점수', 'Calmar'):
        if c in T:
            T[c] = np.float32(np.nan)
    S = dict(D['summary'] or {})
    S['검증'] = dict(S.get('검증') or {}, 기준선=base)
    S['기간'] = [y0, y1]
    C = D.get('cand')                            # 자료가 없는 시장의 기준선을 후보 장부(전체 기간)에서 되찾지 않게
    C = C[C['stage'] != 0] if isinstance(C, pd.DataFrame) and 'stage' in C else C
    return dict(D, tried=T, cand=C, summary=S), info


def _period_note(info: list, mkts: list):
    """기간을 골랐을 때만 나오는 주의 한 줄 — 숫자는 비교표에 있으니 여기서 되풀이하지 않는다."""
    none = [_mn(m) for m in mkts if m not in {x['market'] for x in info}]
    st.caption((f"⚠️ {' · '.join(none)}은(는) 이 기간의 연도별 자료가 없어 빠집니다. " if none else '')
               + '⚠️ 기간을 골라 가며 1등을 찾으면 **우연히 그 기간에만 맞은 전략**이 올라오기 쉽습니다. 목록의 전체 기간 성적을 함께 확인해야 합니다.')


AXES = {
    'max_pos':   ('📦 담기', '최대 보유 종목 수', '%s종목', ''),
    'order':     ('📦 담기', '고르는 순서', None, '조건에 맞는 종목이 최대 보유 종목 수보다 많을 때 무엇부터 담을지 정합니다. 그 값이 없는 종목(적자 기업의 PER 등)은 담지 않습니다'),
    'max_w':     ('📦 담기', '종목당 최대 비중', None, '넘치는 몫은 현금으로 둡니다'),
    'weight':    ('📦 담기', '비중 정하는 법', None, ''),
    'max_new':   ('📦 담기', '한 주에 새로 담는 최대 종목', '%s종목', '0 = 제한 없음'),
    'init':      ('📦 담기', '처음 투입 비중', None, ''),
    'trim':      ('📦 담기', '비중이 넘치면', None, ''),
    'rebalance': ('🔁 주기', '다시 고르는 주기', '%s주', '1주 = 매주 · 4주 ≈ 한 달 · 13주 ≈ 한 분기'),
    'pyramid':   ('📦 담기', '불타기', None, '오른 종목을 더 삽니다'),
    'max_hold':  ('🚪 내보내기', '매수 후 보유 기간', '%s주', '0 = 제한 없음'),
    'stop':      ('🚪 내보내기', '매수가 대비 손절', '-%s%%', '0 = 안 씀'),
    'trail':     ('🚪 내보내기', '고점 대비 손절', '-%s%%', '0 = 안 씀'),
    'rs_exit':   ('🚪 내보내기', '상대강도(RS) 이탈 매도', 'RS %s 미만', '0 = 안 씀'),
    'min_hold':  ('🚪 내보내기', '최소 보유', '%s주', '0 = 제한 없음'),
    'cooldown':  ('🚪 내보내기', '판 뒤 재매수 금지', '%s주', '0 = 바로 가능'),
    'rank_out':  ('🚪 내보내기', '순위 밖이면 매도', '%s위 밖', '0 = 안 씀'),
    'index_ma':  ('🚪 내보내기', '지수 n주선 아래면 새로 사지 않기', '%s주선', '0 = 안 씀'),
    'ma_entry':  ('🚪 내보내기', 'n주선 위에서만 진입', '%s주선', '0 = 안 씀'),
    'board':     ('📦 담기', '코스피·코스닥만', None, '그 시장에 상장된 종목만 담습니다. 둘 다 고르면 나란히 비교합니다'),
    'months':    ('📦 담기', '운용월', None, '고르지 않은 달에는 전부 팔고 현금으로 쉽니다 · 주 단위'),
}
AXV = {'order': {'RS': 'RS 높은 순', '시총 큰': '시가총액 큰 순', '시총 작은': '시가총액 작은 순', 'PER 낮은': 'PER 낮은 순', 'PBR 낮은': 'PBR 낮은 순', 'ROE 높은': 'ROE 높은 순', '신고가': '52주 신고가 가까운 순'},
       'board': {'KOSPI': '코스피만', 'KOSDAQ': '코스닥만', '전체': '전체'},
       'weight': {'equal': '균등', 'inv_vol': '변동성 역수', 'mcap': '시가총액', 'rank': '순위'},
       'pyramid': {'없음': '안 함(한 번에 매수)', '+5·10%': '+5·10%에 추가', '+10·20%': '+10·20%에 추가', '+20·40%': '+20·40%에 추가'},
       'trim': {'target': '목표 비중까지 줄임', 'cap': '상한까지 줄임', 'none': '그대로 둠'}}


#   아무것도 고르지 않으면 이 규칙들은 하나도 적용되지 않는다(2026-12-30 차니 "디폴트로 조건 단 하나도 두지 말고"). 값 = '안 씀'.
AX0 = {'max_w': '1.0', 'trail': '0', 'cooldown': '0', 'index_ma': '0', 'ma_entry': '0', 'max_hold': '0', 'stop': '0', 'pyramid': '없음', 'rs_exit': '0', 'months': '전체', 'board': '전체'}
#   앞의 네 개가 촘촘히 측정한 규칙이고 나머지는 일부 조합에서만 바꿔 봤다 — 그 순서로 보인다.
_AX_ORDER = ('board', 'order', 'max_pos', 'max_w', 'weight', 'pyramid', 'init', 'trim', 'max_new', 'max_hold', 'stop', 'trail', 'rs_exit', 'rebalance', 'min_hold', 'cooldown', 'rank_out', 'index_ma', 'ma_entry', 'months')
_AX_BUY = ('board', 'order', 'max_pos', 'max_w', 'weight', 'rebalance', 'pyramid', 'init', 'trim', 'max_new', 'ma_entry', 'index_ma', 'months')      # 화면에서 '매수 규칙' 줄. 나머지는 '매도 규칙'
_F_FIRST = ('per', 'pbr', 'psr', 'opm', 'roe', 'rs', 'rsi', 'vol')
SIG = {'흑자전환': '흑자 전환', '이익가속': '이익 가속', '흑자전환QoQ': '흑자 전환 QoQ', '이익가속QoQ': '이익 가속 QoQ', '52주신고가': '52주 신고가', '정배열10-40': '이평 정배열(10·40주)',
       '5주선 위': '5주선 위', '20주선 위': '20주선 위', '거래량 1.5배': '거래량 1.5배', '13주 양수': '13주 수익률 플러스'}


def _ax_base(market: str) -> dict:
    return dict(AX0)


def _uid_sigs(uid: str) -> set:
    """uid 의 예·아니오 신호. `…~20주선 위+13주 양수~trail=20` → {'20주선 위', '13주 양수'}."""
    return {x for seg in str(uid).split('~')[1:] if '=' not in seg for x in seg.split('+') if x}


def _rule_values(T: pd.DataFrame) -> dict:
    """장부에 실제로 있는 신호와 규칙 값 — {시장: {'sig': [...], 'ax': {규칙: [값]}}}. 없는 값은 고를 수 없다."""
    out = {}
    if not len(T):
        return out
    t = T[T['uid'].str.contains('~', regex=False)]
    for m, g in t.groupby('market'):
        sig, ax = set(), collections.defaultdict(set)
        for tail in {u.split('~', 1)[1] for u in g['uid']}:
            sig |= _uid_sigs('~' + tail)
            for k, v in _uid_axes('a|b|c|~' + tail).items():
                ax[k].add(v)
        out[m] = dict(sig=sorted(sig), ax={k: sorted(v, key=lambda x, _k=k: _ax_sort(_k, x)) for k, v in ax.items()})
    return out


def _match(v: pd.DataFrame, facs: dict, sigs: list, rules: dict, logic: str = 'AND') -> pd.Series:
    """고른 변수들을 만족하는 전략. facs={팩터: (첫 칸, 끝 칸) 또는 None} · rules={규칙: [값]}(빈 목록 = 조건 없음)."""
    parts = []
    for f, b in facs.items():
        parts.append(np.array([f in (t or ()) and (b is None or any(b[0] <= x <= b[1] for x in _uid_bands(u, f)))
                               for u, t in zip(v['uid'], v['facs'])], bool))
    if sigs or rules:
        S = [_uid_sigs(u) for u in v['uid']] if sigs else []
        parts += [np.array([g in x for x in S], bool) for g in sigs]
        A = [_uid_axes(u) for u in v['uid']] if any(rules.values()) else []
        base = {m: _ax_base(m) for m in set(v['market'])}
        for k, xs in rules.items():
            if xs:
                parts.append(np.array([a.get(k, base[m].get(k)) in xs for a, m in zip(A, v['market'])], bool))
    if not parts:
        return pd.Series(True, index=v.index)
    return pd.Series((np.logical_and if logic == 'AND' else np.logical_or).reduce(parts), index=v.index)


def _clear():
    """고른 조건을 전부 푼다. 값을 지우기만 하면 화면의 체크 표시가 그대로 남아(2026-12-29) 체크박스는 False 로 적는다."""
    for k in [k for k in st.session_state if str(k).startswith(('exh_v|', 'exh_band|', 'exh_rule|'))]:
        if k.startswith('exh_v|'):
            st.session_state[k] = False
        else:
            del st.session_state[k]


def _combo_ui(D: dict, v: pd.DataFrame, mkts: list) -> tuple:
    """조건 조합 — 팩터·신호·운용 규칙이 전부 **같은 변수**다(2026-12-25 차니 "팩터 고르기 안에 포트폴리오 규칙도 같이 넣어서 변수 조합").

    왼쪽에서 변수를 고르면 바로 아래에 그 변수의 값 고르기가 생긴다. 돌려주는 것 = (맞는 전략 또는 None, 조건 문장).
    """
    cnt = collections.Counter(f for t in v['facs'] for f in (t or ()))
    fields = sorted(cnt, key=lambda f: (f.split(':')[0] not in _F_FIRST, _fname(f)))
    vals = [D.get('vals', {}).get(m) or {} for m in mkts]
    sigs = [x for x in SIG if any(x in (d.get('sig') or []) for d in vals)]
    import ui_steps                                      # 규칙은 미리 재지 않았다 — 고르면 고른 방법 위에 얹어 그 자리에서 계산한다
    rules = {k: list(ui_steps.VALUES[k]) for k in _AX_ORDER if k in ui_steps.VALUES}
    rules = {k: x for k, x in rules.items() if x and not (k == 'board' and ('KR' not in mkts or _bd('KR'))) and not (k in ('order', 'max_pos') and _way().startswith('all'))}
    ck = lambda kind, k: f'exh_v|{kind}|{k}'
    on = lambda kind, ks: [k for k in ks if st.session_state.get(ck(kind, k))]
    fsel, gsel, rsel = on('f', fields), on('s', sigs), on('r', rules)
    n = len(fsel) + len(gsel) + len(rsel)
    with st.expander('**조건 조합** — 팩터 · 신호 · 운용 규칙을 함께 고릅니다', expanded=False, key='exh_combo'):
        #   분류마다 한 줄 — 체크박스가 옆으로 흐른다(세로로 세우면 PC 는 빈칸, 폰은 두 화면이 넘었다)
        rows = [(g.split(' ', 1)[-1].split(' (')[0], 'f', [(k, _fname(k)) for k in ks]) for g, ks in _fgroups(fields).items()]
        rows += [('신호', 's', [(k, SIG[k]) for k in sigs]), ('매수 규칙', 'r', [(k, AXES[k][1]) for k in rules if k in _AX_BUY]), ('매도 규칙', 'r', [(k, AXES[k][1]) for k in rules if k not in _AX_BUY])]
        for title, kind, items in rows:
            a, b = st.columns([1, 9], gap='small')
            a.markdown(f'**{title}**')
            with b.container(horizontal=True, gap='small', key=f'exh_flow_{title}'.replace(' ', '_')):
                for k, nm in items:
                    st.checkbox(nm, key=ck(kind, k), width='content')
                if not items:
                    st.caption('이 시장에는 측정된 값이 없습니다.')
        bands, picks, logic = {}, {}, 'AND'
        plan = {str(u).split('|')[0] for u in v['uid'].head(1)} | {str(u).split('|')[0] for u in v['uid'].tail(1)}
        plan = sorted(plan)[0] if plan else None
        lab = {f: _band_labels(f, plan=plan) for f in fsel}
        if fsel or rsel:
            st.divider()
            c = st.columns(3, gap='medium')
            for i, f in enumerate(fsel):
                o = _opts(f, plan)
                k = f'exh_band|{f}'
                w = st.session_state.get(k)
                if w is not None and not all(x in o for x in (w if isinstance(w, (list, tuple)) else [w])):
                    del st.session_state[k]
                with c[i % 3]:
                    if len(o) > 1:
                        a, b = st.select_slider(_fname(f), options=o, value=(o[0], o[-1]), key=k)
                        a, b = sorted((o.index(a), o.index(b)))
                        bands[f] = None if (a, b) == (0, len(o) - 1) else (a, b)
            for i, k in enumerate(rsel, len(fsel)):
                with c[i % 3]:
                    picks[k] = st.pills(AXES[k][1], rules[k], selection_mode='multi', key=f'exh_rule|{k}', default=rules[k] if k == 'months' and f'exh_rule|{k}' not in st.session_state else None,
                                        format_func=lambda x, _k=k: _ax_label(_k, x), help=AXES[k][3] or None) or []
                    if k == 'months':
                        picks[k] = [x for x in [ui_steps.months(picks[k])] if x]
        if n:
            with st.container(horizontal=True, vertical_alignment='center'):
                if n > 1:
                    logic = {'모두 만족': 'AND', '하나라도 만족': 'OR'}[
                        st.segmented_control('묶는 방법', ['모두 만족', '하나라도 만족'], default='모두 만족', key='exh_logic',
                                             label_visibility='collapsed', width='content') or '모두 만족']
                st.button('전체 해제', key='exh_clear', type='tertiary', on_click=_clear)
        st.caption('고른 변수를 쓴 전략만 그래프와 목록에 남습니다. 백분율 눈금은 시장 안 순위(0~10% = 값이 낮은 쪽), 나머지는 실제 값입니다. '
                   '신호와 규칙을 하나도 고르지 않으면 아무것도 적용하지 않습니다. 미리 측정하지 않은 조합도 그 자리에서 계산합니다.')
    rules_on = {k: x for k, x in picks.items() if x}
    if not (fsel or gsel or rules_on):
        return None, ''
    out = []
    for f in fsel:
        b = bands.get(f)
        t = '' if b is None else (lab[f][b[0]] if b[0] == b[1] else f'{_short(f, b[0], plan)} ~ {_short(f, b[1], plan)}')
        out.append(f'**{_fname(f)}** {t}'.strip())
    out += [f'**{SIG[g]}**' for g in gsel]
    out += [f'**{AXES[k][1]}** ' + '/'.join(_ax_label(k, x) for x in xs) for k, xs in rules_on.items()]
    txt = (' + ' if logic == 'AND' else ' 또는 ').join(out).replace('~', '\\~')
    return _match(v, {f: bands.get(f) for f in fsel}, gsel, rules_on, logic), txt


def _opts(f: str, plan) -> list:
    """구간 고르기 눈금 — 글자가 두 줄로 접히지 않게 짧게."""
    return [_short(f, j, plan).replace(' 이상', '+').replace('0 미만', '음수') for j in range(len(_band_labels(f, plan=plan)))]


def _rules_on(keys: list) -> dict:
    """체크한 규칙 중 값을 고른 것. 운용월은 고른 달 전체가 값 하나다."""
    from ui_steps import months
    got = {k: list(st.session_state.get(f'exh_rule|{k}') or []) for k in keys}
    if 'months' in got:
        got['months'] = [x for x in [months(got['months'])] if x]
    return {k: x for k, x in got.items() if x}


def _narrow(fs: list, v: pd.DataFrame) -> bool:
    """고른 팩터 가운데 구간을 '전체' 보다 좁힌 것이 있나."""
    plan = str(v['uid'].iloc[0]).split('|')[0]
    for f in fs:
        o, w = _opts(f, plan), st.session_state.get(f'exh_band|{f}')
        if isinstance(w, (list, tuple)) and len(w) == 2 and all(x in o for x in w) and sorted(o.index(x) for x in w) != [0, len(o) - 1]:
            return True
    return False


def _steps(D: dict, fs: list, v: pd.DataFrame, mkts: list, min_sell: int, tsrc, period: tuple):
    """고른 조합을 그 자리에서 계산한다(ui_steps) — 신호·운용 규칙을 붙였거나 팩터가 3개 이상일 때."""
    import ui_steps
    plan = str(v['uid'].iloc[0]).split('|')[0]
    S, out = st.session_state, []
    for f in fs:
        o = _opts(f, plan)
        w = S.get(f'exh_band|{f}')
        a = sorted(o.index(x) for x in w) if isinstance(w, (list, tuple)) and len(w) == 2 and all(x in o for x in w) else [0, len(o) - 1]
        out.append((f, _fname(f), None if a == [0, len(o) - 1] else tuple(a)))
    on = lambda kind: [str(k).split('|', 2)[2] for k in S if str(k).startswith(f'exh_v|{kind}|') and S[k]]
    rs = _rules_on(on('r'))
    if 'KR' not in mkts or _bd('KR'):                   # 위에서 코스피·코스닥을 골랐으면 그것이 이긴다
        rs.pop('board', None)
    ui_steps.render(dict(way=_way(), way_txt=_way_txt(), EX=_ex_mod(), mkts=['KR'] if 'board' in rs else mkts, facs=out, sigs=[g for g in SIG if g in on('s')], rules=rs, rname=lambda k: AXES[k][1], rlab=_ax_label,
                         logic='OR' if S.get('exh_logic') == '하나라도 만족' else 'AND', period=period, min_sell=min_sell, plan=plan, MK={m: _mn(m) for m in MK}, board=_bd(mkts[0]) if len(mkts) == 1 else '', COL=COL, SIG=SIG,
                         short=_short, axis=_edge_axis, fit=_axfit, tsrc=tsrc, src=SRC_PUB, asof=_asof(D), high=_sign_scale, lim=_lim, neg=NEG, sign_key=_sign_key, grid=lambda ab, m: _grid(D['tried'], ab, m)))


def _short(f: str, i: int, plan) -> str:
    fn = getattr(_ex(), 'bin_short', None) if _ex() else None
    return fn(f, i, plan) if fn else str(_band_labels(f, plan=plan).get(i, i))


def _uid_axes(uid: str) -> dict:
    """uid 꼬리의 포트폴리오 축. `p2|4b|US|…~5주선 위~rank_out=40,rebalance=4` → {'rank_out':'40', 'rebalance':'4'}.

    ⚠️ 꼬리에는 이산 필터 조각(`5주선 위`)도 섞여 있다 — `=` 가 있는 조각만 축이다.
    """
    p = uid.split('|') if isinstance(uid, str) else []
    if len(p) < 4:
        return {}
    out = {}
    for seg in '|'.join(p[3:]).split('~')[1:]:
        if '=' not in seg:
            continue
        for kv in seg.split(','):
            k, _, val = kv.partition('=')
            if k in AXES:
                out[k] = val
    return out


def _ax_label(k: str, val: str) -> str:
    """축 값 → 사람 말. 장부에 적힌 값만 옮긴다(없는 값을 만들지 않는다)."""
    _h = AXES.get(k, (None, None, None, ''))[3]
    if val == '0' and _h.startswith('0 = '):
        return _h[4:]                            # '-0%'·'0주선' 이 아니라 '안 씀'·'제한 없음' 으로
    if k in AXV:
        return AXV[k].get(val, val)
    if k == 'months' and val[:1].isdigit():
        m = [int(x) for x in val.split(',')]
        if len(m) > 6:
            return '·'.join(str(i) for i in range(1, 13) if i not in m) + '월 제외'
        a = next((i for i in m if (i - 2) % 12 + 1 not in m), m[0])          # 이어진 달은 시작 달부터 — 11·12·1·2·3·4월
        return '·'.join(map(str, sorted(m, key=lambda i: (i - a) % 12))) + '월'
    if k == 'max_w':
        try:
            return '%g%%' % (float(val) * 100)
        except ValueError:
            return val
    if k == 'init':
        try:
            return '%g%%' % (float(val) * 100)
        except ValueError:
            return val
    fmt = AXES.get(k, (None, None, None, ''))[2]
    return (fmt % val) if fmt else val


def _rule_txt(uid: str) -> str:
    return ' · '.join(t for _, t in _rule_parts(uid))


def _cond_groups(uid: str) -> dict:
    """종목 조건을 밸류에이션·펀더멘털·시장·신호로 나눈다(2026-12-29 차니). 분류는 조건 고르기 판과 같은 _fgroups 한 곳에서 가져온다."""
    out = {'밸류에이션': [], '펀더멘털': [], '시장': [], '신호': [SIG.get(x, x) for x in sorted(_uid_sigs(uid), key=lambda x: (list(SIG).index(x) if x in SIG else 99, x))]}
    EX = _ex()
    meta = EX._uid_meta(uid) if EX is not None else {}
    for f, v in zip(meta.get('팩터') or [], meta.get('조건') or []):
        g = next(iter(_fgroups([f])))
        out[next((k for k in ('밸류에이션', '펀더멘털') if k in g), '시장')].append(_human(dict(uid=uid, 팩터=[f], 조건=[v]), getattr(EX, 'NB', 5)))
    return out


def _rule_parts(uid: str) -> list:
    """운용 방법을 그 전략이 실제로 쓴 값 그대로 적는다. 적용하지 않은 규칙은 적지 않는다."""
    EX = _ex_mod()
    w = EX.way_of(uid) if EX is not None else {}
    out = [('order', HOLD[w['hold']]), ('weight', WT[w['wt']]), ('rebalance', EVERY[w['every']] + (' 교체' if w['every'] == '1' else '마다 교체'))] if w else []
    return out + [(k, f'{AXES[k][1]} {_ax_label(k, v)}') for k, v in _uid_axes(uid).items()]


def _ax_sort(k: str, val: str):
    try:
        return (0, float(val))
    except ValueError:
        return (1, val)

def _asof(D: dict) -> str:
    """표 밑 '마지막 갱신' 에 넣을 문자열.

    `_tsrc(path=...)` 에 맡기지 않는 이유: dashboard._asof_of 는 **JSON 만** 읽는다.
    이 화면의 원천 대부분은 JSONL(tried·cand)이라 path 로 주면 전부 '갱신 미상' 이 된다.
    그래서 summary.json 의 실행 도장을 직접 넘긴다.
    """
    r = (D or {}).get('real') or {}
    if r and set((D.get('tried') if D.get('tried') is not None else pd.DataFrame({'market': []}))['market']) <= set(r):
        return ' · '.join(str(x.get('made')) for x in r.values())
    dt = _run_dt(((D or {}).get('summary') or {}).get('run'))
    return f'{dt:%Y-%m-%d %H:%M} UTC' if dt is not None else '미상'


def _with_index(o: dict, market: str) -> dict:
    """전체 기간 지수 값을 채운다. 합본 summary.json 의 BM_CAGR 이 비는 일이 있다(2026-12-25 실측: 한국 null —
    그래서 '지수를 넘은 칸' 이 미국만 센 수였다). 엔진이 낸 값은 시장별 summary 에 남아 있다. 없으면 비워 둔다."""
    def ok(x):
        return x is not None and np.isfinite(float(x))
    if not ok(o.get('BM_CAGR')):
        try:
            S = json.load(open(_shard_sum(market), encoding='utf-8'))
            v = (((S.get('검증') or {}).get('기준선') or {}).get(market) or {}).get('BM_CAGR')
            if ok(v):
                o['BM_CAGR'] = v
        except Exception:
            pass
    if not ok(o.get('BM_MDD')):
        v = _index_mdd(market, _manifest().get('end'), (_manifest().get('start') or {}).get(market))
        if v is not None:
            o['BM_MDD'] = v
    return o


@st.cache_data(ttl=3600 * 6, show_spinner=False)
def _index_mdd(market: str, end, start):
    """측정 구간의 지수 최대 낙폭(주말 종가). 두 시장 모두 배당 포함 지수 — 엔진의 비교 지수와 같다."""
    try:
        c, f = {'KR': ('KOSPITR', 'kr_tr'), 'US': ('SPXTR', 'macro_long_px')}[market]
        x = pd.read_parquet(os.path.join(ROOT, 'data', 'research', f + '.parquet'), columns=[c])[c].dropna()
        w = x[(x.index >= pd.Timestamp(start)) & (x.index <= pd.Timestamp(end))].resample('W').last().dropna()
        return round(float((w / w.cummax() - 1).min() * 100), 2) if len(w) else None
    except Exception:
        return None


def _baseline(D: dict, market: str) -> dict:
    """그 시장의 자리표(출발 규칙)와 지수 수익률. 원천 우선순위: summary.검증.기준선 → cand → tried.

    세 곳에 나뉘어 있어서 탭마다 다른 걸 읽으면 같은 화면에 다른 출발 규칙이 뜬다(한 곳으로 모은다).
    """
    b = ((D.get('summary') or {}).get('검증') or {}).get('기준선') or {}
    if b.get(market):
        o = dict(b[market])
        return o if (D.get('summary') or {}).get('기간') else _with_index(o, market)
    for key in ('cand', 'tried'):
        r = _base_row(D.get(key) if isinstance(D.get(key), pd.DataFrame) else pd.DataFrame(), market)
        if r:
            return r
    return {}


def _bm(d: pd.DataFrame, D: dict, m: str) -> tuple:
    """줄마다 견줄 지수 (수익률, 낙폭) — 자료가 늦게 시작하는 팩터는 그해부터의 지수다(lab_start). 적혀 있지 않으면 시장 기준값."""
    b = _baseline(D, m)
    f = lambda c: pd.to_numeric(d[c], errors='coerce') if c in d else pd.Series(np.nan, index=d.index)
    g = lambda c: float(b[c]) if b.get(c) is not None and np.isfinite(float(b[c])) else np.nan
    return tuple(f(c).fillna(g(c)) for c in ('BM_CAGR', 'BM_MDD'))


def _index_of(D: dict, m: str, parts: list, period: tuple = (None, None)) -> dict:
    """이 팩터들의 자료가 있는 해부터의 지수 {BM_CAGR, BM_MDD, y0}. 새 결과가 없으면 시장 기준값."""
    y = max(LS.year(m, parts), period[0] or 0)
    try:
        meta = json.load(open(os.path.join(_rdir(m, _bd(m)), m + '.json'), encoding='utf-8'))
        c, d = LS.index(_yr_mod(), meta, y, period[1])
        if np.isfinite(c) and m in (D.get('real') or {}):
            return dict(BM_CAGR=c, BM_MDD=d, y0=y)
    except Exception:
        pass
    return dict(_baseline(D, m), y0=None)


def _since(m: str, y) -> str:
    """그 시장의 다른 전략보다 늦게 시작할 때만 'YYYY년부터'"""
    return f'{int(y)}년부터' if y is not None and np.isfinite(float(y)) and int(y) > LS.BASE[m] else ''


def _num(c, fmt='%.2f'):
    return st.column_config.NumberColumn(c, format=fmt)


def _fmt(v, d=1, dash='-'):
    try:
        f = float(v)
        return dash if not math.isfinite(f) else f'{f:,.{d}f}'
    except Exception:
        return dash


def _market_facts(D: dict, mkts: list, min_sell: int) -> list[dict]:
    """시장별 한 줄 — 지수와 전략을 같은 기간으로 나란히. '우수' = 지수보다 수익률이 높고 낙폭도 얕은 전략."""
    T, out = D['tried'], []
    for m in mkts:
        v = _valid(T[T['market'] == m], min_sell) if len(T) else T
        b = _baseline(D, m)
        c, d = (float(x) if x is not None and np.isfinite(float(x)) else None for x in (b.get('BM_CAGR'), b.get('BM_MDD')))
        x, y = _bm(v, D, m)
        out.append(dict(m=m, base=(b.get('CAGR'), b.get('MDD')), n=int(len(v)), med=float(v['CAGR'].median()) if len(v) else None, bm=c, bd=d,
                        over=int((v['CAGR'] > x).sum()) if c is not None else None,
                        win=int(((v['CAGR'] > x) & (v['MDD'] > y)).sum()) if c is not None and d is not None else None))
    return out


def _headline(D: dict, mkts: list, min_sell: int, info: list, tsrc):
    """맨 위 = 결론 한 문장 + 시장별 비교표(2026-12-25 차니 — "이게 증권사 리포트 양식이야"). 작업 기록은 화면 맨 아래."""
    X = _market_facts(D, mkts, min_sell)
    n = sum(x['n'] for x in X)
    known = [x for x in X if x['win'] is not None and x['n']]
    if known:
        k, w = sum(x['n'] for x in known), sum(x['win'] for x in known)
        st.markdown(f'### 전략 {k:,}개를 측정해 지수보다 많이 벌고 덜 잃은 {w:,}개를 찾았습니다')
    else:
        st.markdown(f'### 전략 {n:,}개 측정 — 지수 비교값 확인 불가')
    st.markdown(f'고른 방법은 **{_way_txt()}**입니다. 손절, 상대강도 매도, 지수 조건은 적용하지 않았습니다. 평균 5종목 이상 담기는 조합을 성적과 상관없이 전부 측정했습니다(팩터 1\\~6개, 신호를 섞으면 조건 3개까지). '
                '**측정하지 않은 조합도 아래에서 고르면 바로 계산됩니다.** '
                '**지수 초과는 검증 통과가 아닙니다** — 수만 개를 측정하면 우연히 넘는 전략도 나옵니다.')
    gap = sum(max(0, x['전체'] - x['있음'] - x['얇음']) for x in info)
    if gap:
        st.markdown(f'⚠️ 이 기간의 성적이 아직 없는 전략 **{gap:,}개**는 위 숫자에서 빠졌습니다.')
    man, span = _manifest(), {x['market']: (x['시작'], x['끝']) for x in info}
    f1 = lambda v: '확인 불가' if v is None or not np.isfinite(float(v)) else f'{v:.1f}%'
    two = lambda c, d: f'{f1(c)} / {f1(d)}'
    real = D.get('real') or {}
    rows = []
    for x in X:
        r = real.get(x['m']) or {}
        a, b = span.get(x['m']) or (r.get('start') or (man.get('start') or {}).get(x['m']), r.get('end') or man.get('end'))
        win = '확인 불가' if x['win'] is None else f"<b>{x['win']:,}개</b> ({x['win'] / max(1, x['n']) * 100:.1f}%)"
        rows.append((_mn(x['m']), f'{str(a)[:7]} – {str(b)[:7]}' if a and b else '확인 불가',
                     two(x['bm'], x['bd']), two(*x['base']), f1(x['med']), f"{x['n']:,}개", win))
    head = ('시장', '측정 기간', '지수 수익률 / 낙폭', '종목 조건 없이 / 낙폭', '전략 중앙값', '측정한 전략', '지수보다 우수한 전략')
    td = lambda v, i, tag: (f"<{tag} style='padding:9px 12px;text-align:{'left' if i < 2 else 'right'};white-space:nowrap;"
                            + ("font-weight:600;color:#6B7280;font-size:12px;border-bottom:1px solid #CBD5E1" if tag == 'th'
                               else "border-bottom:1px solid #EEF1F5") + f"'>{v}</{tag}>")
    st.html("<div style='overflow-x:auto;background:#fff;border-radius:12px;padding:4px 8px'>"
            "<table style='width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums'>"
            f"<tr>{''.join(td(h, i, 'th') for i, h in enumerate(head))}</tr>"
            + ''.join(f"<tr>{''.join(td(v, i, 'td') for i, v in enumerate(r))}</tr>" for r in rows) + '</table></div>')
    st.caption('수익률은 연평균, 낙폭은 고점 대비 최대 하락폭입니다. 우수 = 수익률이 지수보다 높고 낙폭도 얕은 전략 · 종목 조건 없이 = 팩터와 신호를 고르지 않고 시장 전체에서 같은 방법으로 담은 성적. '
               '자료가 늦게 시작하는 팩터를 쓴 전략(한국 ROE·부채비율 2016년, 순이익 증가율 2009년 등)은 그해부터 계산해 **같은 기간의 지수**와 비교합니다. '
               '금요일 종가로 정하고 다음 주 첫 시가에 사고팝니다. 사고팔 때마다 한국 0.5%, 미국 0.3%를 비용으로 뺐습니다. 거래가 정지된 종목은 거래가 풀린 주의 시가에 팝니다. '
               '과거 성적이며 앞으로의 수익을 보장하지 않습니다.')
    tsrc(SRC_PUB, asof=_asof(D))


def _detail_html(r, m: str, bc: float, bd: float, g: dict, rules: list) -> str:
    """고른 전략의 성적 한 칸 — 지수와 나란히(2026-12-29 차니 "공백도 너무 많고, 코딩처럼 보임"). 없는 값은 적지 않는다."""
    import html
    ok = lambda x: x is not None and np.isfinite(float(x))

    def pair(t, a, b):
        if not ok(a):
            return ''
        top = max(abs(a), abs(b) if ok(b) else 0, 1e-9)
        line = lambda n, x, c, w: (f"<div style='display:grid;grid-template-columns:62px 1fr 64px;gap:8px;align-items:center;font-weight:{w}'><span>{n}</span>"
                                   f"<i style='display:block;height:14px;border-radius:3px;background:{c};width:{max(abs(x) / top * 100, 1):.0f}%'></i><span style='text-align:right'>{x:.1f}%</span></div>")
        d = f" <span style='font-weight:400;color:#4B5563'>지수보다 {abs(a - b):.1f}%p {('높음' if a > b else '낮음') if t == '연 수익률' else ('얕음' if a > b else '깊음')}</span>" if ok(b) and abs(a - b) >= .05 else ''
        return f"<div style='flex:1 1 280px'><div style='font-weight:700;margin-bottom:3px'>{t}{d}</div>{line('이 전략', a, COL[m], 700)}{line('지수', b, '#8B94A3', 400) if ok(b) else ''}</div>"
    fact = [(n, v) for n, v, k in (('매도', f"{r['매도']:,.0f}건" if ok(r['매도']) else '', 1), ('이익 거래', f"{r['승률']:.0f}%" if ok(r['승률']) else '', 1), ('샤프', f"{r['Sharpe']:.2f}" if ok(r['Sharpe']) else '', 1),
                                 *((f'{x}장', f"지수보다 {abs(r['장세_' + x]):.1f}%p {'높음' if r['장세_' + x] > 0 else '낮음'}" if ok(r['장세_' + x]) else '', 1) for x in ('상승', '횡보', '하락'))) if v]
    B = lambda xs: ' · '.join(html.escape(x) for x in xs)
    rows = [(k, B(v)) for k, v in g.items() if v] + [('매수 규칙', B([t for k, t in rules if k in _AX_BUY])), ('매도 규칙', B([t for k, t in rules if k not in _AX_BUY]))]
    sep = "border-top:1px solid #E5E8EE;margin-top:10px;padding-top:8px"
    return ("<div style='background:#fff;border:1px solid #E5E8EE;border-radius:12px;padding:14px 18px;font-size:14.5px;line-height:1.6;color:#111827;word-break:keep-all'>"
            f"<div style='display:flex;flex-wrap:wrap;gap:12px 36px'>{pair('연 수익률', r['CAGR'], bc)}{pair('최대 낙폭', r['MDD'], bd)}</div>"
            f"<div style='display:flex;flex-wrap:wrap;gap:2px 22px;{sep}'>" + ''.join(f"<span><span style='color:#4B5563'>{n}</span> <b>{v}</b></span>" for n, v in fact) + '</div>'
            f"<div style='{sep}'>" + ''.join(f"<div style='display:grid;grid-template-columns:78px 1fr;gap:8px'><span style='color:#4B5563'>{'시장 지표' if k == '시장' else k}</span><span>{v}</span></div>" for k, v in rows if v) + '</div></div>')


def _picked(ev, D: dict, EX, tsrc, period: tuple = (None, None)):
    """산점도에서 **누른 점** 하나를 아래에 펼친다(2026-12-18).

    전에는 점을 눌러도 아무 일이 없어서, 구름 속 한 칸이 무슨 조건인지 보려면
    hover 로 읽고 '🏆 상위 전략' 표에서 손으로 찾아야 했다.
    ⚠️ 여기서 성적을 **다시 계산하지 않는다** — 장부(tried.jsonl)에 적힌 값을 그대로 보여 준다.
    """
    try:
        pts = ((ev or {}).get('selection') or {}).get('points') or []
    except Exception:
        pts = []
    uid = None
    for q in pts:
        cd = (q or {}).get('customdata')
        if isinstance(cd, (list, tuple)):
            cd = cd[0] if cd else None
        if isinstance(cd, str) and cd.count('|') >= 3:
            uid = cd
            break
    if not uid:
        return
    T = D['tried']
    r = T[T['uid'] == uid]
    if not len(r):
        st.caption(f'`{uid}` — 장부에서 찾지 못했습니다.')
        return
    r = r.iloc[0]
    m = r['market']
    st.markdown('---')
    # ⚠️ `~` 를 그대로 쓰면 markdown(GFM)이 **취소선**으로 먹는다 — 제목에서는 escape 한다(2026-12-18 실측).
    g = _cond_groups(uid)
    st.markdown(f"### 🔎 {_mn(m)} · {' + '.join(x for v in g.values() for x in v).replace('~', chr(92) + '~')}")
    st.markdown(_detail_html(r, m, *(float(x.iloc[0]) for x in _bm(T[T['uid'] == uid], D, m)), g, _rule_parts(uid)), unsafe_allow_html=True)
    if _since(m, r['y0']) and r['y0'] > (period[0] or 0):
        st.caption(f"{_since(m, r['y0'])} 계산한 성적입니다. 그 전에는 이 팩터의 자료가 없습니다. 지수도 같은 해부터입니다.")
    # 파레토 여부 — 산점도와 같은 정의(시장별)로 다시 묻는다
    try:
        _vm = _valid(T, 0)
        inf = uid in set(_pareto_mk(_vm[_vm['market'] == m])['uid'])
    except Exception:
        inf = None
    # 측정일 — tried.jsonl 은 run 을 적지 않는다(R1). cand.jsonl 에 같은 uid 가 있으면 거기서 가져온다.
    when = None
    C = D.get('cand')
    if C is not None and len(C) and 'run' in C.columns:
        q = C[C['uid'] == uid]
        if len(q):
            when = str(q.iloc[0].get('run') or '') or None
    made = D['real'][m]['made'] if m in (D.get('real') or {}) else (f"{_run_dt(when):%Y-%m-%d}" if _run_dt(when) is not None else when)
    if t := ' · '.join(x for x in ('🏅 최상위 전략 — 이 시장에서 더 많이 벌면서 덜 잃은 전략이 없습니다' if inf else '', f'측정일 {str(made)[:10]}' if made else '') if x):
        st.caption(t)
    S = (D.get('summary') or {})
    sk = (S.get('검증') or {}).get('단계') or {}
    _sn = int(r['stage']) if np.isfinite(r['stage']) else -1
    key = f'{m}/{_sn}단계'                               # summary.json 의 열쇠 = 'KR/1단계'(짧은 쪽)
    sv = sk.get(key) or {}
    if sv:
        pb = (sv.get('PBO') or {}).get('pbo')
        ds = (sv.get('DSR') or {}).get('dsr')
        st.caption(f'이 칸이 속한 **{_mn(m)} {key.split("/")[-1]} 전체**의 PBO {_fmt(pb, 3)} · DSR {_fmt(ds, 3)} — '
                   '**개별 전략 하나의 합격 증명이 아닙니다.** 개별 검증(종목 반분할)을 받은 전략은 '
                   '아래 「해석과 한계」의 결선 표에만 있습니다.')
    tsrc(SRC, asof=_asof(D))
    _deals(uid, m, EX, tsrc, period, f'dot_{m}')
    return uid


# ── 구역 3. 성과 분포 (차트) ────────────────────────────────────────
def _period_name(period: tuple) -> str:
    """고른 기간의 이름 — '2018~2022년'."""
    return f'{period[0]}~{period[1]}년' if period[0] != period[1] else f'{period[0]}년'


def _ptxt(period: tuple) -> str:
    return f' · {period[0]}\\~{period[1]}년' if period and period[0] else ''


_RAMP = {'#C8323A': ['#FCEDEE', '#EFA3A7', '#D4545B', '#7A1218'], '#2563EB': ['#EDF3FE', '#A3C1F8', '#4F83EE', '#133A94'], '#1F9D63': ['#EAF7F0', '#93D5B3', '#37A873', '#0B5230']}


def _sign_scale(m: str) -> list:
    """가운데(0)가 흰색인 부호 색 — 아래쪽은 − 색, 위쪽은 + 색. 눈금 범위는 0 을 가운데 두고 양쪽이 같아야 한다."""
    n, p = _RAMP[NEG[m]], _RAMP[COL[m]]
    return [[0, n[3]], [.15, n[2]], [.33, n[1]], [.5, '#FFFFFF'], [.67, p[1]], [.85, p[2]], [1, p[3]]]


def _lim(v) -> float:
    return max(float(np.nanquantile(np.abs(np.asarray(v, float)), .98)), 1.0)


def _sign_key(m: str, up: bool = True) -> str:
    i = lambda c, t: f"<i style='display:inline-block;width:16px;height:11px;border-radius:3px;background:{c};margin:0 4px 0 10px'></i>{t}"
    return "<span style='white-space:nowrap;font-weight:700'>" + (i(COL[m], '+') if up else '') + i(NEG[m], '−') + '</span>'


def _grid(T: pd.DataFrame, fs: list, market: str, sig: str = '') -> pd.DataFrame:
    """팩터 1개(1b) 또는 2개(2a)만 조건으로 쓴 칸. 돌려주는 열 = i(, j), CAGR, MDD, 매도."""
    t = T[(T['market'] == market) & (T['tag'] == ('1b' if len(fs) == 1 else '2a'))] if not sig else T[(T['market'] == market) & (T['tag'] == '3') & (T['uid'].str.split('~').str[1] == sig)]
    out = []
    for u, c, d, n, *b in zip(t['uid'], t['CAGR'], t['MDD'], t['매도'], *(t[c] if c in t else [np.nan] * len(t) for c in ('BM_CAGR', 'BM_MDD'))):
        k = dict((x.rpartition(':')[0], x.rpartition(':')[2]) for x in str(u).split('|')[-1].split('~')[0].split('+'))
        if set(k) == set(fs) and all(x.isdigit() for x in k.values()) and np.isfinite(c) and np.isfinite(d):
            out.append((*(int(k[f]) for f in fs), float(c), float(d), int(n) if np.isfinite(n) else 0, *map(float, b)))
    return pd.DataFrame(out, columns=['i', 'j'][:len(fs)] + ['CAGR', 'MDD', '매도', 'BM_CAGR', 'BM_MDD'])


def _edge_axis(f: str, plan) -> dict:
    """가로·세로축 눈금 — 구간 이름 대신 **경계값만** 적는다(2026-12-26 차니: 0~5 · 5~10 이면 5 를 두 번 쓴다).

    구간 i 는 i 자리에 그리고 경계는 i−0.5 · i+0.5 다. '적자' 처럼 숫자가 아닌 구간만 이름을 칸 가운데에 적는다.
    경계가 많으면 숫자는 하나 걸러 적고 눈금은 그대로 둔다.
    """
    EX = _ex()
    B = list(EX.bins_of(f, plan)) if EX is not None and hasattr(EX, 'bins_of') else []
    num = lambda v, k: f'{v * 100:.0f}' if k == 'pct' else f'{v:g}'
    at, names = {}, []
    for i, b in enumerate(B):
        if b[0] == 'flag':
            names.append((i, _short(f, i, plan)))
            continue
        for v, pos in ((b[1], i - .5), (b[2], i + .5)):
            if v is not None:
                at[pos] = num(v, b[0])
    e = sorted(at.items())
    step = 2 if len(e) > 15 else 1
    e = [(x, t if n % step == 0 and not (names and n == 0) else '') for n, (x, t) in enumerate(e)]      # '적자' 바로 옆의 0 은 글자가 겹쳐 눈금만
    v = sorted(names + e)
    return dict(tickmode='array', tickvals=[x for x, _ in v], ticktext=[t for _, t in v], range=[-.5, len(B) - .5], ticks='outside', ticklen=4,
                tickangle=0, showgrid=False, zeroline=False,
                title=_fname(f) + (' 순위 (%, 왼쪽이 낮은 값)' if B and B[-1][0] == 'pct' else ''))


def _trend(D: dict, fs: list, mkts: list, min_sell: int, tsrc, period: tuple = (None, None), key: str = 'map', sig: str = ''):
    """팩터 2개의 구간별 경향 = 색 지도 두 장(수익률·낙폭). 1개짜리는 보유 기간별 수익률 표가 대신한다(2026-12-28 차니)."""
    T, plan = D['tried'], None
    G = {m: _grid(T, fs, m, sig) for m in mkts}
    G = {m: g for m, g in G.items() if len(g)}
    if not G:
        return st.info('이 조합을 미리 측정한 결과가 없습니다.') if sig else None
    for m in G:
        plan = plan or str(T.loc[T['market'] == m, 'uid'].iloc[0]).split('|')[0]
    lab = [[_short(f, i, plan) for i in range(len(_band_labels(f, plan=plan)))] for f in fs]
    nm = [_fname(f) for f in fs]
    ok = lambda x: x is not None and np.isfinite(float(x))
    bm = {m: _index_of(D, m, fs, period) for m in G}
    st.markdown(f"#### {' × '.join(nm)} 구간별 수익률과 낙폭{_ptxt(period)}")
    x, y = (0, 1) if len(lab[0]) <= len(lab[1]) else (1, 0)          # 칸이 많은 팩터를 세로로 — 가로 글자가 겹치지 않게
    cx, cy = 'ij'[x], 'ij'[y]
    show = len(lab[x]) <= 10
    for m, g in G.items():
        h = g[g['매도'] >= min_sell]
        if not len(h):
            st.caption(f'{_mn(m)} — 매도 {min_sell}건 이상인 칸이 없습니다.')
            continue
        q = {c: h.pivot(index=cy, columns=cx, values=c).reindex(index=range(len(lab[y])), columns=range(len(lab[x]))) for c in ('CAGR', 'MDD', '매도')}
        b = bm[m].get('BM_CAGR')
        mid = float(b) if ok(b) else 0.0
        up = np.where(q['CAGR'].to_numpy() > h.pivot(index=cy, columns=cx, values='BM_CAGR').reindex(index=range(len(lab[y])), columns=range(len(lab[x]))).fillna(mid).to_numpy(), '▲', '')
        for box, c, ttl, o in zip(st.columns(2, gap='small'), ('CAGR', 'MDD'),
                                  (f'연 수익률 (%) · ▲ = 지수({mid:.1f}%) 초과', '최대 낙폭 (%) · 짙을수록 깊음'),
                                  (dict(colorscale=_sign_scale(m), zmin=-_lim(h['CAGR']), zmax=_lim(h['CAGR']), text=up),
                                   dict(colorscale=[[k / 3, c] for k, c in enumerate(reversed(_RAMP[NEG[m]]))], zmin=float(h['MDD'].quantile(.02)), zmax=float(h['MDD'].quantile(.98))))):
            fig = go.Figure(go.Heatmap(z=q[c].to_numpy(), x=list(range(len(lab[x]))), y=list(range(len(lab[y]))), xgap=2, ygap=2, hoverongaps=False,
                                       customdata=np.dstack([q['CAGR'], q['MDD'], q['매도'], *np.meshgrid(np.array(lab[x], object), np.array(lab[y], object))]),
                                       texttemplate=('%{z:.0f}' if show else '') + ('%{text}' if c == 'CAGR' else ''), textfont=dict(size=11),
                                       colorbar=dict(thickness=10, len=0.9, outlinewidth=0),
                                       hovertemplate=f'{nm[x]} %{{customdata[3]}}<br>{nm[y]} %{{customdata[4]}}<br>수익률 %{{customdata[0]:.1f}}% · 낙폭 %{{customdata[1]:.1f}}%'
                                                     '<br>매도 %{customdata[2]:,.0f}건<extra></extra>', **o))
            fig.update_layout(height=max(320, 18 * len(lab[y]) + 110), margin=dict(l=8, r=8, t=8, b=8), plot_bgcolor='#F6F7F9',
                              xaxis=_edge_axis(fs[x], plan), yaxis={**_edge_axis(fs[y], plan), 'title': nm[y]})
            with box:
                st.markdown(f"**{_mn(m)}** {ttl}{' · ' + _since(m, bm[m]['y0']) if _since(m, bm[m]['y0']) else ''}{_sign_key(m, c == 'CAGR')}", unsafe_allow_html=True)
                st.plotly_chart(_axfit(fig), use_container_width=True, key=f'exh_heat_{key}_{m}_{c}')
        a = h.loc[h['CAGR'].idxmax()]
        near = h[((h['i'] - a['i']).abs() <= 1) & ((h['j'] - a['j']).abs() <= 1) & (h.index != a.name)]['CAGR']
        st.markdown(f"- **{_mn(m)}** 수익률 최고 **{nm[0]} {lab[0][int(a['i'])]} · {nm[1]} {lab[1][int(a['j'])]}** ({a['CAGR']:.1f}% · 낙폭 {a['MDD']:.1f}%)".replace('~', '\\~')
                    + (f" · 바로 옆 칸들의 평균 수익률 {near.mean():.1f}%" if len(near) else '')
                    + f" · 지수 초과 {int((h['CAGR'] > mid).sum()):,}칸 / {len(h):,}칸")
    st.caption(f'두 팩터만 조건으로 쓰고 모든 칸을 위에서 고른 방법({_way_txt()})으로 계산한 성적입니다. 같은 색의 짙은 칸이 여러 개 붙어 있어야 경향이고, 한 칸만 홀로 짙으면 우연일 수 있습니다. '
               f'빈칸은 매도 {min_sell}건 미만이거나 평균 5종목이 되지 않아 측정하지 않은 조합입니다.')
    tsrc(SRC_PUB + ' · 단위 %', asof=_asof(D))


#   한 가지 색의 옅음 → 진함. 가운데 값은 '골랐지만 지수에 못 미친 점' 에도 쓴다.
_SHADE = {m: [[0, _RAMP[c][1]], [.45, _RAMP[c][2]], [1, _RAMP[c][3]]] for m, c in COL.items()}


def _curve(eq, bm, m: str, period: tuple = (None, None)):
    """전략과 지수의 자산곡선(로그). 고른 기간이 있으면 그 기간만, 바로 앞 주를 100 으로 — 성적(CAGR)을 재는 출발점과 같다."""
    y0, y1 = period
    if y0 and eq is not None:
        at = max(int((eq.index.year < y0).sum()) - 1, 0)
        k = eq.index[at:][eq.index[at:].year <= y1]
        eq, bm = eq.reindex(k), bm.reindex(k) if bm is not None else None
    if eq is None or len(eq) < 2:
        return None
    fig, ends = go.Figure(), []
    for s, nm, c, w in ((bm, '지수', '#6B7280', 1.6), (eq, '이 전략', COL[m], 2.2)):
        if s is None or not float(s.iloc[0]) > 0:
            continue
        v = s / float(s.iloc[0]) * 100
        ends.append(v)
        fig.add_trace(go.Scatter(x=v.index, y=v.values, mode='lines', name=f'{nm} {v.iloc[-1]:,.0f}', line=dict(color=c, width=w), hovertemplate=nm + ' %{y:,.0f}<extra></extra>'))
    lo, hi = min(float(v.min()) for v in ends), max(float(v.max()) for v in ends)
    tv = [a * 10 ** n for n in range(-2, 9) for a in (1, 2, 5) if lo * .8 <= a * 10 ** n <= hi * 1.25]
    fig.add_hline(y=100, line=dict(color='#9AA2AE', width=1))
    fig.update_layout(height=420, margin=dict(l=8, r=8, t=8, b=8), hovermode='x unified', legend=dict(orientation='h', yanchor='bottom', y=1.02, x=0),
                      yaxis=dict(type='log', title='시작 = 100 (로그)', tickvals=tv, ticktext=[f'{t:,g}' for t in tv]), xaxis=dict(hoverformat='%Y-%m-%d'))
    return fig


#   점 고르기(2026-12-29 차니 제보) — 더블클릭의 두 번째 클릭이 방금 고른 점을 취소했고, 폰의 첫 탭은 점 위에 있다는 것을 몰라 무시됐다.
#   점 위의 두 번째 클릭은 버리고, 탭하면 그 자리에 먼저 마우스를 올린 것으로 알린다. 빈 곳의 더블클릭(확대 되돌리기)은 그대로다.
_DOT_JS = """<script>(function(){const w=window.parent,d=w.document;if(w.__exhDot)return;w.__exhDot=1;
const pl=e=>e.target.closest&&e.target.closest('[class*="st-key-exh_scatter_"] .js-plotly-plot');let t0=-1e9,x0=0,y0=0;
const again=(e,x,y)=>{const r=e.timeStamp-t0<500&&Math.abs(x-x0)<8&&Math.abs(y-y0)<8;t0=e.timeStamp;x0=x;y0=y;return r};
const stop=e=>{e.stopPropagation();e.preventDefault()};
d.addEventListener('mousedown',e=>{const g=pl(e);if(g&&e.button===0&&again(e,e.clientX,e.clientY)&&(g._hoverdata||[]).some(p=>p.customdata))stop(e)},true);
d.addEventListener('touchstart',e=>{const g=pl(e),t=e.touches[0];if(!g||e.touches.length>1)return;
if(again(e,t.clientX,t.clientY)&&(g._hoverdata||[]).some(p=>p.customdata))return stop(e);
e.target.dispatchEvent(new w.MouseEvent('mousemove',{bubbles:true,clientX:t.clientX,clientY:t.clientY,view:w}))},{capture:true,passive:false});
})()</script>"""
_GO_JS = "<script>/*%s*/const e=window.parent.document.querySelector('.st-key-exh_pick_%s');if(e)e.scrollIntoView({behavior:'smooth',block:'start'})</script>"


def _held_at(H, week) -> pd.DataFrame:
    """그 주 종가 기준 보유 종목 — 비중 큰 순서. 마지막 줄 = 현금(빚은 쓰지 않으므로 나머지 전부)."""
    h = H[H['주'] == week].sort_values('비중', ascending=False) if H is not None and len(H) else pd.DataFrame(columns=['종목', '코드', '비중', '수익률', '산 주'])
    out = pd.DataFrame({'종목': h['종목'].astype(str), '코드': h['코드'].astype(str), '비중(%)': h['비중'].astype(float).round(1), '매수가 대비(%)': h['수익률'].astype(float).round(1),
                        '처음 산 주': pd.to_datetime(h['산 주']).dt.strftime('%Y-%m-%d')})
    cash = pd.DataFrame([{'종목': '현금', '코드': None, '비중(%)': max(round(100 - float(h['비중'].sum()), 1), 0.), '매수가 대비(%)': None, '처음 산 주': None}])
    return pd.concat([out, cash], ignore_index=True) if len(out) else cash


@st.fragment
def _time_view(eq, bm, H, m: str, period: tuple, uid: str, key: str, tsrc=lambda *a, **k: None):
    """자산 그래프 + 날짜 게이지 + 그 주의 구성(2026-12-29 차니). 날짜를 옮겨도 이 부분만 다시 그린다."""
    fig = _curve(eq, bm, m, period)
    weeks = [pd.Timestamp(x).date() for x in fig.data[-1].x]
    ks, kd = f'{key}_wk', f'{key}_day'
    if st.session_state.get(f'{key}_uid') != (uid, weeks[0], weeks[-1]):            # 다른 전략·기간을 고르면 마지막 주부터
        st.session_state.update({f'{key}_uid': (uid, weeks[0], weeks[-1]), ks: weeks[-1], kd: weeks[-1]})
    elif ks not in st.session_state:
        st.session_state[ks] = weeks[-1]

    def snap():                                       # 달력에서 고른 날이 든 주(그날이거나 바로 앞에 시작한 주)
        d = st.session_state[kd]
        st.session_state[ks] = max((w for w in weeks if d and w <= d), default=weeks[0])

    def follow():
        st.session_state[kd] = st.session_state[ks]
    st.markdown('**자산 그래프**')
    top = st.empty()
    a, b = st.columns([5, 1.3], vertical_alignment='bottom')
    w = a.select_slider('이 날짜의 구성 종목', weeks, key=ks, on_change=follow, format_func=lambda d: f'{d:%Y.%m.%d}')
    b.date_input('날짜 직접 고르기', key=kd, min_value=weeks[0], max_value=weeks[-1] + pd.Timedelta(days=6).to_pytimedelta(), on_change=snap)
    t = pd.Timestamp(w)
    fig.add_vline(x=t, line=dict(color='#111827', width=1.2, dash='dot'))
    top.plotly_chart(_axfit(fig), use_container_width=True, key=f'{key}_curve')
    v = {x.name.rsplit(' ', 1)[0]: float(pd.Series(x.y, index=pd.DatetimeIndex(x.x))[t]) for x in fig.data}
    st.markdown(f"**{w:%Y-%m-%d} 주의 구성** · 시작 100 → 이 전략 {v['이 전략']:,.0f}" + (f", 지수 {v['지수']:,.0f}" if '지수' in v else ''))
    if H is None:                                     # 기록이 없는 것을 '현금 100%' 로 보이면 거짓말이다
        return st.caption('이 전략의 보유 종목 기록을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.')
    h = _held_at(H, t)
    tsrc(SRC + ' · 단위 %', asof=str(weeks[-1]))
    st.dataframe(h, hide_index=True, use_container_width=True, height=min(420, 40 + 35 * len(h)), key=f'{key}_held',
                 column_config={c: _num(c, '%.1f') for c in ('비중(%)', '매수가 대비(%)')})
    st.caption('비중은 그 주 마지막 거래일 종가 기준입니다. 날짜는 그 주의 월요일입니다. 그래프는 시작을 100으로 맞춘 로그 눈금이며 배당과 거래 비용을 포함합니다. 그래프 위 이름을 누르면 선을 끄고 켤 수 있습니다.')


def _deals(uid: str, m: str, EX, tsrc, period: tuple, key: str):
    """고른 전략의 백테스트 매매 내역 — 누르면 그 자리에서 다시 돌린다(차니 2026-12-26). 두 번 누르기는 폰에서 안 돼 한 번으로 한다."""
    import ui_quant as UQ
    import ui_steps
    X = _ex_mod()
    try:
        with st.spinner('그래프와 매매 내역을 계산하는 중입니다'):
            T, eq, bm, H = ui_steps.trades(X, uid, m, _bd(m))
    except Exception as e:
        return st.warning(str(e) if isinstance(e, (MemoryError, ValueError)) else f'매매 내역을 계산하지 못했습니다 — {type(e).__name__}')
    y0, y1 = period
    if y0 and len(T):
        y = pd.to_datetime(T['날짜']).dt.year
        T = T[(y >= y0) & (y <= y1)]
    if _curve(eq, bm, m, period) is not None:
        _time_view(eq, bm, H, m, period, uid, key, tsrc)
    st.markdown('**백테스트 매매 내역**')
    if not len(T):
        return st.caption('이 기간에는 매매가 없습니다.')
    UQ._trades(T, eq, m, tsrc, key=key)


def _charts(D: dict, mkts: list, min_sell: int, tsrc, period: tuple = (None, None)):
    """조건 조합 + 산점도. 돌려주는 것 = 조건에 맞는 전략 표(목록과 분포가 이어받는다)."""
    T = D['tried']
    if not len(T):
        st.info('아직 읽을 장부가 없습니다. `research/exhaustive_search.py` 가 한 번도 돌지 않았거나 결과가 비어 있습니다.')
        return
    pool = lambda: _valid(T if set(T['market'].unique()) <= set(mkts) else T[T['market'].isin(mkts)], min_sell)
    v = pool()
    if not len(v):
        st.info('해당하는 전략이 없습니다. 시장·기간·최소 매도 건수 조건의 완화가 필요합니다.')
        return

    EX = _ex()

    # ── ① 수익 × 낙폭 산점도 ──────────────────────────────────────────
    # 2026-12-18 차니 — 축을 뒤집었다. 전에는 x=MDD 라 축 제목에 '오른쪽일수록 덜 아프다' 를
    #   적어 줘야 했다. 어느 쪽이 좋은지 **문장으로 변명해야 하는 축**은 좋은 축이 아니다.
    #   이제 x=CAGR(오른쪽 = 많이 벎) · y=MDD(아래 = 많이 깨짐)이라 설명이 필요 없고,
    #   바로 밑 히스토그램과 CAGR 의 축이 같아졌다(전에는 한 화면 안에서 x↔y 가 엇갈렸다).
    #   MDD 는 **음수 그대로** 둔다 — 절대값으로 바꾸면 '위로 갈수록 나쁨' 이 되어 다시 설명이 필요하다.
    # 측정창 경고 — 백테스트 끝날이 '돌린 날' 이라 칸마다 기간이 다르다(R1).
    #   고치려면 계획표에 end 를 박고 장부에 적어야 하는데, 이미 쌓인 3만 칸은 다시 돌려야 한다.
    #   고치기 전까지는 **화면에 적어 둔다** — 모르고 비교하는 것보다 알고 비교하는 게 낫다.
    _C = D.get('cand')
    _runs = sorted({str(x) for x in _C['run'].dropna()}) if (_C is not None and len(_C) and 'run' in _C.columns) else []
    _rd = [d for d in (_run_dt(x) for x in _runs) if d is not None]
    _no_run = 'run' not in T.columns or not T['run'].notna().any() if hasattr(T, 'columns') else True
    # 2026-12-21 — 화면 맨 위 '폐기·보관본' 경고가 **같은 말**(칸마다 종료일이 다르다)을 이미 한다.
    #   노란 상자를 두 개 띄우면 둘 다 안 읽힌다(차니: 중복되는 내용 모두 합칠 것).
    #   보관본일 때는 한 줄 캡션으로 줄이고, 고정 측정(p3)으로 바뀌면 원래대로 경고를 띄운다.
    # 2026-12-23 — p3 는 종료일이 고정이라 이 경고가 화면 맨 위 '측정 종료일(모든 칸 동일)'과 어긋났다. 고정이면 띄우지 않는다.
    if (_runs or _no_run) and not _end_fixed():
        _span = (f'{min(_rd):%m-%d}~{max(_rd):%m-%d}' if len(_rd) >= 2 else (f'{_rd[0]:%m-%d}' if _rd else '미상'))
        _msg = (f'백테스트 끝날이 그 칸을 돌린 날이라, 실행 {len(_runs) or "?"}회({_span})에 걸쳐 쌓인 칸들의 창이 '
                '며칠씩 어긋나 있습니다. '
                + ('게다가 산점도의 칸들이 나온 `tried.jsonl` 에는 **돌린 날짜가 적혀 있지 않아** 어느 창인지 알 수 없습니다. '
                   if _no_run else '')
                + '소수점 둘째 자리의 차이(예: CAGR 18.00 vs 17.96)는 전략의 차이가 아닐 수 있습니다.')
        if ACTIVE == ARCH:
            st.caption('↳ 위 경고를 숫자로: ' + _msg)
        else:
            st.warning('⚠️ **칸마다 측정 기간이 다릅니다.** ' + _msg)
    hit, cond = _combo_ui(D, v, mkts)
    fs = [k.split('|', 2)[2] for k in st.session_state if str(k).startswith('exh_v|f|') and st.session_state[k]]
    on = lambda kind: [str(k).split('|', 2)[2] for k in st.session_state if str(k).startswith(f'exh_v|{kind}|') and st.session_state[k]]
    fs, gs = sorted(fs, key=lambda f: (f.split(':')[0] not in _F_FIRST, _fname(f))), on('s')
    ruled = bool(_rules_on(on('r')))
    if len(fs) == 1 or gs:                       # 신호(52주 신고가 등)도 팩터처럼 보유 기간별로(2026-12-29 차니)
        import ui_hold
        _whole_note(mkts)
        ui_hold.render(sys.modules[__name__], mkts, tsrc, (fs if len(fs) == 1 else []) + gs)
    if len(fs) == 2:
        _trend(D, fs, mkts, min_sell, tsrc, period)
    none = hit is not None and not hit.any()
    #   구간을 좁히면 칸마다 잰 값만으로는 '그 구간을 합친 성적' 을 알 수 없다 — 역시 그 자리에서 계산하게 한다(2026-12-26)
    if gs or ruled or len(fs) > 2 or none or _narrow(fs, v):               # 2026-12-26 차니 "무조건 돼야 해" — 재 둔 것이 있든 없든 고른 그대로 계산할 수 있다
        v0, v = v.iloc[:1].copy(), None                       # 계산하는 동안 산점도용 표(80MB)를 들고 있지 않는다 — 끝나면 다시 만든다(2026-12-26)
        _steps(D, fs, v0, mkts, min_sell, tsrc, period)
        v = pool()
    if none:
        #   0개는 성적이 나쁘다는 뜻이 아니라 미리 재 두지 않았다는 뜻이다. 지어내지 않는다.
        st.caption('미리 측정해 둔 결과에는 이 조합이 없어 아래 산점도와 전략 목록은 표시되지 않습니다. 위의 계산 결과를 보면 됩니다.')
        return v[hit]
    #   팩터 개수별로 나눠 보기(2026-12-29 차니) — 고르면 산점도와 아래 목록이 함께 따른다
    st.markdown(f'#### 수익과 낙폭{_ptxt(period)}')
    nf = st.segmented_control('전략에 쓴 팩터 개수', ['전체', *(f'{i}개' for i in range(1, 7))], default='전체', key='exh_nf', width='content') or '전체'
    byn = hit is None and nf != '전체'             # 개수만 골랐으면 색은 전체를 볼 때와 같게, 눈금은 전체에 맞춰 고정한다 — 개수를 바꿔 가며 견줄 수 있다
    if nf != '전체':
        k = _n_facs(v) == int(nf[0])
        hit = k if hit is None else hit & k
        cond = ' + '.join(x for x in (cond, f'**팩터 {nf}**') if x)
        if not hit.any():
            st.info(f'{cond}에 맞는 전략이 미리 측정한 결과에 없습니다.')
            return v[hit]
    pick = v if hit is None else v[hit]
    front = _pareto_mk(pick)                     # 최상위는 **고른 전략 안에서** 다시 센다

    def _nm(d):
        return [_label(u, EX)[0] for u in d['uid']]

    def _txt(q):
        w = lambda m, y, b: f'<br>{t} · 같은 기간 지수 {b:.1f}%' if (t := _since(m, max(y, period[0] or 0) if np.isfinite(y) and y > (period[0] or 0) else None)) else ''
        return [f'{n}<br>CAGR {c:.1f}% · MDD {d:.1f}% · 매도 {int(sl) if np.isfinite(sl) else 0}건{w(m, y, b)}'
                for n, c, d, sl, m, y, b in zip(_nm(q), q['CAGR'], q['MDD'], q['매도'].fillna(0), q['market'], q['y0'], q['BM_CAGR'])]

    # 2026-12-26 차니 "눈에 확 들어오지 않는다" — 전에는 지수에 못 미친 97.5% 가 가장 진한 색이었고 미국 점이 한국 점을 덮었다.
    #   시장별로 한 장씩 나누고, 색은 **지수보다 많이 벌고 덜 잃은 전략**에만 쓴다. 나머지는 회색으로 남긴다(빼지 않는다).
    bms = {m: _baseline(D, m) for m in mkts}
    num = lambda x: float(x) if x is not None and np.isfinite(float(x)) else None
    show = v if byn else pd.concat([pick, front]) if len(front) else pick
    xr = [min(float(show['CAGR'].quantile(.002)), -2.0) - 1, max([float(show['CAGR'].max())] + [num(b.get('BM_CAGR')) or 0 for b in bms.values()]) + 2]
    #   세로축은 **보이는 점까지만**(2026-12-26 차니) — 늘 -100 까지 그리면 아래 절반이 비고 점이 뭉친다. 두 시장은 같은 눈금.
    lows = [show.loc[show['CAGR'] >= xr[0], 'MDD'].min()] + [num(b.get(q)) for b in bms.values() for q in ('BM_MDD', 'MDD')]
    ylo = max(-103., np.floor(min([float(q) for q in lows if q is not None and np.isfinite(q)] or [-100.]) / 10) * 10 - 3)
    st.markdown((f'{cond} · ' if cond else '') + f'전략 {len(pick):,}개 · 점 하나가 전략 하나이며, 색칠한 영역이 지수보다 많이 벌고 덜 잃은 자리입니다.')
    #   고른 팩터가 있으면 점의 진하기 = 그 팩터의 구간(2026-12-26 차니 — 고른 전략이 어디 있는지, 값이 커질수록 어떤지 안 보였다)
    cf = None
    if fs and hit is not None:
        cf = fs[0] if len(fs) == 1 else st.segmented_control('점 색 기준', fs, default=fs[0], format_func=_fname, key='exh_dot_color') or fs[0]
    #   회색 점은 화면에서 서로 겹친다 — 같은 자리(점 하나 크기)에는 하나만 보낸다. 접속마다 20MB 넘게 보내던 것을 줄인다(2026-12-26).
    one = lambda d: d[~pd.DataFrame({'x': (d['CAGR'] / ((xr[1] - xr[0]) / 260)).round(), 'y': (d['MDD'] / .55).round(), 'c': d['_b'] if '_b' in d else 0}).duplicated().to_numpy()]
    evs = []
    for box, m in zip(st.columns(len(mkts), gap='small'), mkts):
        b, s = bms[m], pick[pick['market'] == m]
        bc, bd = num(b.get('BM_CAGR')), num(b.get('BM_MDD'))
        x, y = _bm(s, D, m)
        win = (s['CAGR'] > x) & (s['MDD'] > y) if bc is not None and bd is not None else pd.Series(False, index=s.index)
        fig = go.Figure()
        if bc is not None and bd is not None:
            fig.add_shape(type='rect', x0=bc, x1=xr[1], y0=bd, y1=2, fillcolor=COL[m], opacity=.07, line_width=0, layer='below')
        rest = one(v.loc[~hit & (v['market'] == m) if hit is not None and not byn else slice(0, 0), ['CAGR', 'MDD']])      # 두 열만 — 표를 통째로 복사하면 계산 직후 화면에서 80MB 가 튀었다(2026-12-28)
        if len(rest):                                   # 고르지 않은 전략은 더 옅게 깔아 둔다
            fig.add_trace(go.Scattergl(x=rest['CAGR'], y=rest['MDD'], mode='markers', name='고르지 않은 전략', hoverinfo='skip',
                                       marker=dict(size=3, color='#D5DAE2', opacity=.35)))
        if cf and len(s):
            pl = str(s['uid'].iloc[0]).split('|')[0]
            d = one(s.assign(_b=[(_uid_bands(u, cf) or [np.nan])[0] for u in s['uid']]).dropna(subset=['_b'])).sample(frac=1, random_state=0)   # 뒤섞어 그린다 — 순서대로면 큰 값이 작은 값을 덮는다
            used = sorted(d['_b'].astype(int).unique())
            if used:
                tk = sorted({used[round(i * (len(used) - 1) / 4)] for i in range(5)})
                fig.add_trace(go.Scattergl(x=d['CAGR'], y=d['MDD'], mode='markers', name=f'고른 전략 {len(s):,}개', customdata=d['uid'], text=_txt(d), hovertemplate='%{text}<extra></extra>',
                                           marker=dict(size=5, opacity=.8, color=d['_b'], cmin=used[0], cmax=max(used[-1], used[0] + 1), colorscale=_SHADE[m],
                                                       colorbar=dict(title=dict(text=_fname(cf), font=dict(size=11)), thickness=10, len=.8, x=1.01, tickvals=tk, ticktext=[_short(cf, i, pl) for i in tk], tickfont=dict(size=10)))))
        for d, nm, mk in () if cf else ((s[~win], '그 외', dict(size=4, color=_SHADE[m][1][1] if hit is not None and not byn else '#A3ABB8', opacity=.7 if hit is not None and not byn else .45)),
                                        (s[win], '지수보다 우수', dict(size=6, color=COL[m], opacity=.75))):
            if len(d):
                nm, d = f'{nm} {len(d):,}개', one(d) if nm == '그 외' else d
                fig.add_trace(go.Scattergl(x=d['CAGR'], y=d['MDD'], mode='markers', name=nm, marker=mk,
                                           customdata=d['uid'], text=_txt(d), hovertemplate='%{text}<extra></extra>'))
        f = front[front['market'] == m] if len(front) else front
        if len(f):
            # 최상위의 **정의는 건드리지 않는다** — research/exhaustive_search.pareto 와 같아야 한다.
            f = f.sort_values('CAGR')
            fig.add_trace(go.Scattergl(x=f['CAGR'], y=f['MDD'], mode='markers', name=f'최상위 {len(f):,}개',
                                       marker=dict(size=9, color='#F59E0B', symbol='circle-open', line=dict(width=2)) if cf else dict(size=8, color='#F59E0B', line=dict(width=1, color='#FFFFFF')),
                                       customdata=f['uid'], text=_txt(f), hovertemplate='%{text}<extra></extra>'))
        for x, y, t, sym, up in ((bc, bd, '지수', 'diamond', 1), (num(b.get('CAGR')), num(b.get('MDD')), '종목 조건 없이', 'star', -1)):
            if x is None or y is None:
                continue
            fig.add_trace(go.Scattergl(x=[x], y=[y], mode='markers', showlegend=False, name=t,         # gl — 일반 점은 gl 점 밑에 깔려 안 보인다
                                     hovertemplate=f'{_mn(m)} {t}<br>CAGR %{{x:.1f}}% · MDD %{{y:.1f}}%<extra></extra>',
                                     marker=dict(size=13, color='#111827', symbol=sym, line=dict(width=2, color='#FFFFFF'))))
            fig.add_annotation(x=x, y=y, text=f'{t} {x:.1f} / {y:.0f}%' if up > 0 else t, showarrow=False, xanchor=('left' if x < xr[0] + .55 * (xr[1] - xr[0]) else 'right') if up > 0 else 'center',
                               xshift=(10 if x < xr[0] + .55 * (xr[1] - xr[0]) else -10) if up > 0 else 0, yshift=-14 if up > 0 else 16, bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color='#111827'))
        fig.update_layout(height=430, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', yanchor='top', y=-0.16, x=0, itemsizing='constant'),
                          xaxis=dict(title='연 수익률 (%)', range=xr, zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1),
                          yaxis=dict(title='최대 낙폭 (%)', range=[ylo, 3]))
        with box:
            st.markdown(f'**{_mn(m)}** — 지수보다 우수한 전략 **{int(win.sum()):,}개** ({win.mean() * 100:.1f}%)' if len(s) and bc is not None and bd is not None
                        else f'**{_mn(m)}** — ' + ('지수 비교값 확인 불가' if len(s) else '해당하는 전략이 없습니다'))
            evs.append(st.plotly_chart(_axfit(fig), use_container_width=True, on_select='rerun', selection_mode='points', key=f'exh_scatter_{m}'))
    low = int((pick['CAGR'] < xr[0]).sum())
    st.caption('오른쪽 위일수록 많이 벌고 덜 잃은 전략' + (f' · 진할수록 {_fname(cf)} 높음' if cf else '') + ' · 주황 = 최상위 · 점을 누르면 매매 내역' + (f' · 그림 왼쪽 밖 {low:,}개' if low else ''))
    import streamlit.components.v1 as components
    components.html(_DOT_JS, height=0)
    for e, m in zip(evs, mkts):
        with st.container(key=f'exh_pick_{m}'):
            u = _picked(e, D, EX, tsrc, period)
        if u and u != st.session_state.get(f'exh_pick_last_{m}'):      # 새로 고른 점일 때만 그 자리로 내려간다
            components.html(_GO_JS % (u.replace('*', ''), m), height=0)
        st.session_state[f'exh_pick_last_{m}'] = u
    return pick


_NF = {'1b': 1, '2a': 2, '2b': 3, '2d': 4, '2e': 5, '2f': 6}


def _by_count(D: dict, mkts: list, min_sell: int, period: tuple, tsrc):
    """팩터를 늘리면 나아지나 — 개수별로 잰 수와 지수를 넘은 비율(2026-12-26). 2026-12-30 부터는 모든 개수를 성적과 상관없이 전부 잰다(평균 5종목 이상)."""
    T, rows = D['tried'], []
    v = _valid(T[T['tag'].isin(list(_NF))], min_sell)
    for m in mkts:
        a = T[T['market'] == m]['tag'].map(_NF).value_counts().to_dict()
        for t, n in (((D.get('real') or {}).get(m) or {}).get('thin') or {}).items():      # 매도 30건 미만이라 표에서 뺀 조합도 측정한 수에 넣는다
            a[_NF[t]] = a.get(_NF[t], 0) + n
        for n, g in v[v['market'] == m].groupby(v['tag'].map(_NF)):
            x, y = _bm(g, D, m)
            up, both = g['CAGR'] > x, (g['CAGR'] > x) & (g['MDD'] > y)
            rows.append({'시장': _mn(m), '팩터 수': f'{int(n)}개', '측정한 조합': int(a.get(n, 0)), f'매도 {min_sell}건 이상': len(g), '수익률 중앙값(%)': float(g['CAGR'].median()),
                         '지수보다 수익이 높은 조합': int(up.sum()), '비율(%)': float(up.mean() * 100), '낙폭까지 얕은 조합': int(both.sum())})
    st.markdown(f'#### 팩터 개수별 성적{_ptxt(period)}')
    if not rows:
        return st.info('팩터만으로 고른 전략의 측정값이 없습니다.')
    tsrc(SRC_PUB + ' · 모든 전략에 같은 방법', asof=_asof(D))
    st.dataframe(pd.DataFrame(rows), hide_index=True, filters=False, column_config={'수익률 중앙값(%)': _num('수익률 중앙값(%)', '%.1f'), '비율(%)': _num('비율(%)', '%.1f')})
    st.caption('개수마다 평균 5종목 이상 담기는 조합을 성적과 상관없이 전부 측정했습니다. 팩터가 많을수록 담는 종목이 줄어 결과가 크게 흔들립니다. '
               '팩터가 많을수록 과거에만 우연히 맞았을 가능성이 커집니다.')


def _spread(v, D, mkts, min_sell, period, tsrc):
    """수익률 분포 · 표본 수 × 샤프 — 위에서 고른 조건을 그대로 따른다."""
    EX = _ex()
    _nm = lambda d: [_label(u, EX)[0] for u in d['uid']]
    # ② CAGR 분포
    fig2 = go.Figure()
    for m in mkts:
        s = v[v['market'] == m]
        if len(s):
            fig2.add_trace(go.Histogram(x=s['CAGR'], name=_mn(m), opacity=0.55, marker_color=COL[m], nbinsx=60))
    for m in mkts:
        bm = _baseline(D, m).get('BM_CAGR')
        if bm is not None and np.isfinite(float(bm or np.nan)):
            fig2.add_vline(x=float(bm), line=dict(color=COL[m], width=1.5, dash='dot'),
                           annotation_text=f'{_mn(m)} 지수', annotation_position='top')
    fig2.update_layout(height=300, barmode='overlay', margin=dict(l=8, r=8, t=8, b=8),
                       legend=dict(orientation='h', y=1.12, x=0),
                       xaxis=dict(title='연 수익률 CAGR (%)'), yaxis=dict(title='전략 수'))
    med = {m: v[v['market'] == m]['CAGR'].median() for m in mkts if len(v[v['market'] == m])}
    st.markdown('**수익률 분포** — ' + ' · '.join(f'{_mn(m)} 중앙 {x:.1f}%' for m, x in med.items()))
    st.plotly_chart(_axfit(fig2), use_container_width=True)
    tsrc(SRC_PUB, asof=_asof(D))
    st.caption('분포의 **중앙값**이 점선(지수) 좌측이면, 측정된 조합의 대다수가 지수 보유를 하회했다는 의미입니다. '
               '우측 꼬리(최상위 조합)만으로 판단해서는 안 되는 근거가 본 분포에 있습니다.')

    if period[0]:                                       # 기간별 샤프는 자료가 없다 — 빈 그림을 그리지 않는다
        return
    # ③ 샤프 × 매도 건수
    fig3 = go.Figure()
    for m in mkts:
        s = v[v['market'] == m]
        if not len(s):
            continue
        fig3.add_trace(go.Scattergl(x=s['매도'], y=s['Sharpe'], mode='markers', name=_mn(m),
                                    marker=dict(size=4, color=COL[m], opacity=0.3),
                                    text=_nm(s),
                                    hovertemplate='%{text}<br>샤프 %{y:.2f} · 매도 %{x:,.0f}건<extra></extra>'))
    fig3.add_vline(x=min_sell, line=dict(color='#888', width=1, dash='dash'),
                   annotation_text=f'매도 {min_sell}건', annotation_position='top right')
    fig3.update_layout(height=280, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', y=1.14, x=0),
                       xaxis=dict(title='매도 건수 (표본 수)'), yaxis=dict(title='샤프'))
    st.markdown('**표본 수 × 샤프** — 왼쪽(거래가 적은 칸)의 높은 샤프는 우연일 가능성이 큽니다')
    st.plotly_chart(_axfit(fig3), use_container_width=True)
    tsrc(SRC_PUB, asof=_asof(D))


# ── 구역 4. 상위 전략 표 ────────────────────────────────────────────
_TOPS = {'🏅 최상위 전략': ('_front', False), '🎯 낙폭 대비 수익': ('_eff', False), '📈 수익률': ('CAGR', False),
         '🛡️ 낙폭 최저': ('MDD', False), '⚖️ 샤프': ('Sharpe', False)}


_SPLIT_W = {'조건': None, '밸류에이션': 170, '펀더멘털': 230, '시장 지표': 380, '신호': 190, '규칙': None, '매수 규칙': 560, '매도 규칙': 330}


def _split_cols(uid: str) -> dict:
    """목록 한 줄의 조건과 규칙을 종류별 칸으로 — 칸 이름·순서는 _SPLIT_W. 한 줄에 다 늘어놓으면 몇 개인지, 어떤 종류인지 안 보인다."""
    g, r = _cond_groups(uid), _rule_parts(uid)
    j = lambda x, s: s.join(x) or '-'
    return dict(zip(_SPLIT_W, (sum(map(len, g.values())), *(j(g[k], ' + ') for k in ('밸류에이션', '펀더멘털', '시장', '신호')), len(r),
                               j([t for k, t in r if k in _AX_BUY], ' · '), j([t for k, t in r if k not in _AX_BUY], ' · '))))


_COL_HELP = {'조건': '종목을 고르는 조건의 개수', '규칙': '사고파는 규칙의 개수'}


def _colw(df: pd.DataFrame, c: str) -> int:
    """칸 폭(px) = 머리글과 내용 중 긴 쪽에 딱 맞게, 긴 글은 _SPLIT_W 까지만(2026-12-29 차니 "가로 길이 줄일 수 있는 것들은 좀 줄이면서")."""
    px = lambda t: sum(13 if ord(ch) > 0x2E80 else 7.5 for ch in t)
    return int(min(max([px(c)] + [px(f'{x:.1f}' if isinstance(x, float) else str(x)) for x in df[c].dropna()]) + 20, _SPLIT_W.get(c) or 400))


def _tops(D: dict, v: pd.DataFrame, mkts: list, tsrc, period: tuple = (None, None)):
    """산점도 **바로 아래** 전략 목록. `v` = 그래프에 남은 전략 — 그림과 표가 다른 것을 보여 주면 거짓말이 된다.

    `period=(y0, y1)` 이면 D 는 이미 그 기간 성적이다(_apply_period). 전체 기간 두 열을 옆에 붙인다 —
    둘을 나란히 봐야 '이 기간에만 좋았던 것' 이 보인다.
    돌려주는 것 = 표에 실제로 실린 (uid, 보이는 이름) 목록 — 아래 '정확히 다시 재기' 가 쓴다.
    """
    EX = _ex()
    if v is None or not len(v):
        return
    _y0, _y1 = period
    st.markdown('#### 상위 전략 30개')
    kind = st.segmented_control('줄 세우는 기준', [k for k in _TOPS if not (_y0 and _TOPS[k][0] == 'Sharpe')], default='🏅 최상위 전략',
                                key='exh_top_kind', label_visibility='collapsed') or '🏅 최상위 전략'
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
    # 결과가 완전히 같은 줄(조건 순서만 다르거나, 바꾼 값이 결과에 영향이 없던 것)은 한 줄로 (2026-12-29 차니: 몇 개인지 적던 열은 뺐다)
    _same = ['market', 'CAGR', 'MDD', '매도']
    x = x.drop_duplicates(_same)
    if key == '_front' and len(mkts) > 1:        # 시장을 섞어 볼 때 한쪽 시장이 30줄을 다 차지하지 않게
        x = x.groupby('market', sort=True).head(max(1, 30 // len(mkts)))
    x = x.head(30)

    x['_bm'] = pd.concat([_bm(g, D, m)[0] for m, g in x.groupby('market')]).reindex(x.index)
    rows, shown = [], []
    for _, r in x.iterrows():
        m = r['market']
        human = _label(r['uid'], EX)[1]
        bm = r['_bm']
        # 열 순서 = 왼쪽부터 '판단에 쓰는 것'. 14열이라 가로 스크롤이 생기므로, 맨 오른쪽에 두면 안 보인다
        #   (2026-12-16 실측: '쌍둥이'와 장세초과 3열이 화면 밖이었다 — 성적이 똑같은 행이 왜 둘인지 알 수 없었다).
        #   기계용 '조합 키'와 '단계'를 오른쪽 끝으로 민다.
        _mdd = abs(float(r['MDD']))
        rows.append({
            # 2026-12-26 — 성적을 조건보다 앞에. 폰에서는 조건 글자가 화면을 다 차지해 CAGR·MDD 가 안 보였다.
            '시장': BOARDS[m][_bd(m)] if _bd(m) else m,
            'CAGR(%)': round(float(r['CAGR']), 1), 'MDD(%)': round(float(r['MDD']), 1),
            **_split_cols(str(r['uid'])),
            '지수대비(%p)': round(float(r['CAGR']) - float(bm), 1) if bm is not None and np.isfinite(float(bm or np.nan)) else None,
            '측정 시작': str(int(max(r['y0'], _y0 or 0))) + '년' if np.isfinite(r['y0']) else None,
            '수익÷낙폭': round(float(r['CAGR']) / _mdd, 2) if _mdd else None,
            '승률(%)': round(float(r['승률']), 1) if np.isfinite(r['승률']) else None,
            '매도(건)': int(r['매도']) if np.isfinite(r['매도']) else None,
            '샤프': round(float(r['Sharpe']), 2) if np.isfinite(r['Sharpe']) else None,
            '상승장초과(%p)': r['장세_상승'], '횡보장초과(%p)': r['장세_횡보'], '하락장초과(%p)': r['장세_하락'],
            '단계': STAGE_TXT.get(int(r['stage']) if np.isfinite(r['stage']) else -1, '-'),
        })
        shown.append((str(r['uid']), human.split(' · ')[0] + ' · ' + _rule_txt(str(r['uid'])), str(r['market'])))
        if _y0:                                  # 기간 성적 바로 옆에 전체 기간 — 없는 값(샤프·승률·장세)은 열째 뺀다
            o = {k: x for k, x in rows[-1].items() if '장초과' not in k and k not in ('샤프', '승률(%)', '매도(건)')}
            head = {k: o.pop(k) for k in ('시장', 'CAGR(%)', 'MDD(%)') if k in o}
            rows[-1] = {**head, '전체기간 CAGR(%)': round(float(r['전체CAGR']), 2), '전체기간 MDD(%)': round(float(r['전체MDD']), 2),
                        **{k: o.pop(k) for k in _SPLIT_W}, '매도(건)': int(r['매도']), **o}
    df = pd.DataFrame(rows)
    #   2026-12-23 차니 지시 — 고정 장부는 종료일이 못박혀 있다. 살아남은 칸만 최신 종료일로
    #   다시 잰 값(rollfwd)이 있으면 **CAGR·MDD 바로 뒤에** 나란히 붙인다. '이 조합이 지금도 되나'.
    #   ⚠️ 고정 종료일과 **같으면 붙이지 않는다** — 숫자가 똑같아 열만 두 개 늘고 뜻이 없다.
    #      안 잰 칸은 `-`(NaN). 추정해서 채우지 않는다.
    _RF = _rf()
    if _RF.get('end') and _RF['end'] != _RF.get('frozen') and len(df):
        _m = {v: k for k, v in MK.items()}
        _c, _d = [], []
        for _, r in x.head(30).iterrows():
            o = _RF['rows'].get((r['market'], str(r['uid'])))
            _c.append(round(float(o['CAGR']), 2) if o and o.get('CAGR') is not None else None)
            _d.append(round(float(o['MDD']), 2) if o and o.get('MDD') is not None else None)
        if any(v is not None for v in _c):
            _at = list(df.columns).index('MDD(%)') + 1
            df.insert(_at, f"최신MDD(%)", _d)
            df.insert(_at, f"최신CAGR(%)", _c)
    if _y0:                                      # 어느 기간의 성적인지 열 이름에 적는다(2026-12-26 차니 — 'CAGR' 만으로는 전체기간과 헷갈렸다)
        _pn = _period_name(period)
        df = df.rename(columns={c: f'{_pn} {c}' for c in ('CAGR(%)', 'MDD(%)')})
    tsrc(SRC_PUB + ' · 상위 30개' + (f' · {_y0}~{_y1}년' if _y0 else '') + ' · 단위 %/%p/건',
         asof=_asof(D))
    st.caption('줄을 누르면 매매 내역이 표 아래에 열립니다')
    ev = st.dataframe(df, hide_index=True, height=min(640, 60 + 30 * len(df)), on_select='rerun', selection_mode='single-row', key=f'exh_top_{key}',
                 column_config={c: st.column_config.NumberColumn(c, format='%.1f', width=_colw(df, c)) if c.endswith(('(%)', '(%p)')) else
                                st.column_config.Column(c, width=_colw(df, c), help=_COL_HELP.get(c)) for c in df.columns})
    if (_at := list(getattr(getattr(ev, 'selection', None), 'rows', None) or [])) and _at[0] < len(shown):
        _u, _n, _m = shown[_at[0]]
        st.markdown(f"#### {_mn(_m)} · {_n}".replace('~', chr(92) + '~'))
        _deals(_u, _m, EX, tsrc, period, 'top')
    if '최신CAGR(%)' in df.columns:
        _cv2 = ' · '.join(f"{MK.get(k, k)} {v['pct']}%" for k, v in (_RF.get('cov') or {}).items())
        st.caption(f"**최신CAGR·최신MDD = {_RF['end']} 까지** 다시 잰 값입니다"
                   f"(고정 측정은 {_RF.get('frozen')} 까지). 전수 장부는 모든 칸을 **같은 종료일**로 재야 "
                   "서로 비교할 수 있어서 종료일을 고정합니다. 그래서 다시 재는 일은 따로 돌립니다 — "
                   f"지금까지 {_cv2 or '—'} 덮었습니다. `-` 는 아직 다시 재지 않은 칸이고, 추정값이 아닙니다.")
    st.caption('**CAGR 최상위 조합을 「최적 전략」으로 해석하지 않습니다.** 수만 개를 측정하면 상위 수십 개는 우연으로도 나옵니다. '
               + ('전체 기간 성과가 부진하면 선택 구간에만 유효한 규칙일 수 있습니다. ' if _y0 else
                  '장세초과 세 칸(상승장·횡보장·하락장)이 **전부 플러스**가 아니면 특정 장세에만 통한 규칙입니다. ')
               )
    return shown


#   ── 정확히 다시 재기 (2026-12-22) ──────────────────────────────────────────
#   목록은 장부 값이다. 여기서는 **고른 한 전략만** 다시 돌려 '떼어내기' 와 '새로 시작' 을 나란히 본다 —
#   `spec_of(uid, base)` 가 uid 에서 명세를 되살리므로 장부에 명세를 적어 둘 필요가 없다.
#   실측 속도: KR 1.3초 · US 0.3초.
@st.cache_data(ttl=1800, show_spinner=False)
def _rerun_exact(uid: str, market: str, y0, y1, board: str = '') -> dict:
    """그 칸을 **정확히** 다시 돌린다. 돌려주는 값은 전부 실제 계산 결과다(추정 없음).

    ⚠️ 2026-12-22 실측으로 알게 된 것 — **구간 성적에는 서로 다른 질문 두 개가 있다.**
      ① 떼어내기: 전체 구간을 계속 돌리던 중 그 구간이 어땠나 (US 2020~2023 → CAGR 16.62%)
      ② 새로 시작: 그 구간에 처음 들어갔다면 어땠나        (같은 칸 → CAGR 17.43%)
    둘은 0.8%p 다르다. 들고 있던 종목·현금이 다르기 때문이다. 목록 표는 ①이다. 질문이 다르므로 ②는 따로 적는다.
    """
    EX = _ex_mod()
    if EX is None:
        return {'오류': '탐색기 모듈을 읽지 못했습니다'}

    def _stat(eq):
        v = np.asarray(eq, dtype='float64')
        yrs = max((eq.index[-1] - eq.index[0]).days / 365.25, 1e-9)
        return {'CAGR': round((float(v[-1] / v[0]) ** (1 / yrs) - 1) * 100, 2),
                'MDD': round(float((v / np.maximum.accumulate(v) - 1).min()) * 100, 2),
                '시작': str(eq.index[0].date()), '끝': str(eq.index[-1].date()), '주수': int(len(eq))}

    try:
        import ui_quant as UQ
        import ui_steps
        base = EX.base_spec(market, 'v19', start=ui_steps.START[market])          # 전 조합을 잴 때와 같은 시작일
        spec = EX.spec_of(uid, base)
        if not spec:
            return {'오류': f'이 칸의 명세를 되살리지 못했습니다(uid={uid}) — 정밀 격자(f1) 칸일 수 있습니다'}
        spec = ui_steps.boarded(spec, board)
        with ui_steps.turn(lambda t: None):
            P = ui_steps._open(UQ, market)
            r = UQ.run_raw(market, json.loads(json.dumps(spec)), P)
        eq, a = r.get('equity'), LS.of_uid(uid)
        cut = lambda y, z: eq[max(int((eq.index.year < y).sum()) - 1, 0):int((eq.index.year <= z).sum())]        # 그해의 기준점 = 직전 해 마지막 값
        if eq is None or len(eq) < 8:
            return {'오류': '주가 자료가 모자라 돌릴 수 없습니다'}
        out = {'매도': (r.get('stats') or {}).get('매도건수'),
               'Sharpe': (r.get('stats') or {}).get('Sharpe'), '전체': _stat(cut(a, 9999))}
        if y0 and y1:
            sl = cut(max(y0, a), y1)
            if len(sl) < 8:
                return {'오류': f'{y0}~{y1} 에 해당하는 자료가 없습니다'}
            out['떼어내기'] = _stat(sl)
            sp2 = json.loads(json.dumps(spec))
            sp2['start'], sp2['end'] = f'{y0}-01-01', f'{y1}-12-31'
            with ui_steps.turn(lambda t: None):
                r2 = UQ.run_raw(market, sp2, ui_steps._open(UQ, market))
            e2 = r2.get('equity')
            if e2 is not None and len(e2) >= 8:
                out['새로시작'] = _stat(e2)
                out['새로시작_매도'] = (r2.get('stats') or {}).get('매도건수')
        return out
    except Exception as e:                       # guard() 가 예외를 삼키므로 여기서 잡아 화면에 적는다
        return {'오류': f'{type(e).__name__}: {e}'}


def _exact_block(shown: list, period: tuple):
    """전략 하나를 골라 **그 구간으로** 다시 재는 칸 — 떼어내기와 새로 시작을 나란히 보여 준다."""
    if not shown:
        return
    y0, y1 = period
    with st.container():
        _nm = {f'{n}  ·  {_mn(m)}': (u, m) for u, n, m in shown}
        c = st.columns([5, 1.3], vertical_alignment='bottom')
        pick = c[0].selectbox('전략 하나를 다시 계산' + (f' — {y0}년에 새로 시작했을 때와 비교' if y0 else ''), list(_nm), key='exh_exact_pick',
                              help='고른 전략을 이 자리에서 다시 돌립니다(한국 1~3초 · 미국 약 0.3초). 장부는 고치지 않습니다.')
        if not c[1].button('다시 계산', key='exh_exact_go', width='stretch'):
            return
        uid, mk = _nm[pick]
        with st.spinner('돌리는 중…'):
            got = _rerun_exact(uid, mk, y0, y1, _bd(mk))
        if got.get('오류'):
            st.error(f"다시 돌리지 못했습니다 — {got['오류']}")
            return
        rows = []
        if got.get('떼어내기'):
            g = got['떼어내기']
            rows.append({'보는 법': f'① {y0}~{y1} 만 떼어내기 (전체를 계속 돌리던 중 그 구간)',
                         'CAGR(%)': g['CAGR'], 'MDD(%)': g['MDD'],
                         '실제 구간': f"{g['시작']} ~ {g['끝']}", '주수': g['주수']})
        if got.get('새로시작'):
            g = got['새로시작']
            rows.append({'보는 법': f'② {y0}~{y1} 에 **새로 시작**했다면 (다른 질문)',
                         'CAGR(%)': g['CAGR'], 'MDD(%)': g['MDD'],
                         '실제 구간': f"{g['시작']} ~ {g['끝']}", '주수': g['주수']})
        g = got['전체']
        rows.append({'보는 법': '③ 전체 구간 (장부에 실린 값)', 'CAGR(%)': g['CAGR'], 'MDD(%)': g['MDD'],
                     '실제 구간': f"{g['시작']} ~ {g['끝']}", '주수': g['주수']})
        st.dataframe(pd.DataFrame(rows), hide_index=True, filters=False,
                     src='quant_engine (이 화면에서 방금 다시 돌린 값)',
                     asof=pd.Timestamp.now().strftime('%Y-%m-%d %H:%M'),
                     column_config={'CAGR(%)': _num('CAGR(%)'), 'MDD(%)': _num('MDD(%)')})
        if got.get('새로시작') and got.get('떼어내기'):
            st.caption('①과 ②가 다른 이유 — ①은 그 구간 **시작 시점에 이미 들고 있던 종목**에서 출발하고, '
                       '②는 현금에서 출발합니다. 정밀도 차이가 아니라 **질문이 다릅니다.** '
                       '"이 전략이 그때 어땠나" 는 ①, "그때 내가 들어갔다면" 은 ② 입니다.')
        if y0 and LS.of_uid(uid) > y0:
            st.caption(f'이 전략에 쓰는 팩터는 {LS.of_uid(uid)}년부터 자료가 있어 그해부터 계산했습니다.')


# ── 정밀 격자(f1) 장부 — 10·20분위 · 절대값 · 상/하한 ────────────────
#   기존 장부(tried.jsonl, 계획표 p2)와 **다른 파일·다른 판**이다. 섞어 세지 않는다:
#   p2 의 `per:3` 은 5분위 중 4번째고, f1 의 `per:3` 은 10 또는 20분위 중 4번째다.
FINE = os.path.join(DIR, 'fine.jsonl')
FSUM = os.path.join(DIR, 'fine_summary.json')
FBINS = os.path.join(DIR, 'fine_bins.json')
_FF_CACHE: list = []


def _nbins() -> str:
    """팩터 하나를 몇 구간으로 나눴나 — 탐색기의 눈금에서 센다(손으로 적은 '5×5' 가 눈금이 바뀐 뒤에도 남아 있었다)."""
    EX = _ex()
    n = [len(EX.bins_of(f)) for _, f in EX.FIELDS] if EX else []
    return f'{min(n)}~{max(n)}개' if n else '따로 정한'


def _axfit(fig):
    """축 제목·눈금이 잘리지 않게 — **그리기 직전에 반드시 통과**시킨다.

    ⚠️ 2026-12-24 실측(PNG) — 연구실 차트는 `margin=dict(l=8, r=8, t=28, b=8)` 로 여백을 좁혀
       두었는데, 축 제목을 붙이면 plotly 가 여백을 늘려 주지 않아 **y축 눈금과 제목이 왼쪽으로
       잘려 나가고 x축 제목이 눈금 위에 겹쳤다.** `automargin` 은 필요한 만큼만 여백을 늘린다.
       (전/후 PNG 로 눈으로 확인 — CLAUDE.md '레이아웃을 바꾸면 PNG 를 떠서 본다'.)
    """
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


# ── 진입 ────────────────────────────────────────────────────────────
MANIFEST = os.path.join(DIR, 'manifest.json')   # p3 전용 — 보관본에는 없다(그 사실을 화면에 적는다)


def _end_fixed() -> bool:
    """지금 장부의 종료일이 manifest 에 고정돼 있나(p3~). 보관본·manifest 없음이면 False."""
    try:
        return ACTIVE != ARCH and bool(json.load(open(MANIFEST, encoding='utf-8')).get('end'))
    except Exception:
        return False


# ── 자세히 보기 — 팩터별 성적 · 해석과 한계 · 측정 방법 (2026-12-30 규칙을 깔지 않은 측정에 맞춰 새로 씀) ──
def _factor_view(D: dict, mkts: list, min_sell: int, tsrc):
    """팩터 하나만 조건으로 썼을 때 — 구간마다의 성적과, 팩터끼리의 비교."""
    import ui_steps
    fields = list(getattr(_ex(), 'FIELDS', []) or [])
    if not fields:
        return st.info('팩터 목록을 읽지 못했습니다.')
    pick = [f for _, f in fields if st.session_state.get(f'exh_v|f|{f}')]          # 위에서 고른 팩터부터 보여 준다
    if pick and st.session_state.get('_exh_fpick') != pick:
        st.session_state['exh_fkey'] = pick[-1]
    st.session_state['_exh_fpick'] = pick
    key = st.selectbox('팩터', [f for _, f in fields], format_func=_fname, key='exh_fkey')
    T = D['tried']
    one = T[T['tag'] == '1b']
    of = {f: one[one['uid'].str.contains('|' + f + ':', regex=False)] for _, f in fields}
    for m in mkts:
        g, plan = of[key][of[key]['market'] == m], {'KR': 'p3', 'US': 'p4'}[m]
        n = len(_ex().bins_of(key, plan))
        at = {_uid_bands(r['uid'], key)[0]: dict(CAGR=float(r['CAGR']), MDD=float(r['MDD']), 매도=int(r['매도']), BM_CAGR=float(r['BM_CAGR']), BM_MDD=float(r['BM_MDD'])) for r in g.to_dict('records')}
        got = [at.get(i, {}) for i in range(n)]
        for box, c, t in zip(st.columns(2, gap='small'), ('CAGR', 'MDD'), ('연 수익률', '최대 낙폭')):
            with box:
                st.markdown(f'**{_mn(m)} {_fname(key)} 구간별 {t} (%)**')
                st.plotly_chart(_axfit(ui_steps.vary_fig(got, c, COL[m], min_sell, (), _edge_axis(key, plan), [_short(key, i, plan) for i in range(n)], _fname(key))), use_container_width=True, key=f'exh_fv_{m}_{c}')
    st.caption(f'그 팩터 하나만 조건으로 쓰고 고른 방법({_way_txt()})으로 계산한 성적입니다. 색 막대는 지수보다 나은 구간, 흐린 막대는 매도 {min_sell}건 미만입니다. 양옆 구간까지 함께 높아야 경향이고, 한 구간만 홀로 높으면 우연일 수 있습니다.')
    rows = []
    two = _valid(T[T['tag'] == '2a'], min_sell)
    for g, f in fields:
        q = two[[f in (t or ()) for t in two['facs']]]
        for m in mkts:
            v, w = _valid(of[f][of[f]['market'] == m], min_sell), q[q['market'] == m]
            if len(v):
                b = v.loc[v['CAGR'].idxmax()]
                rows.append({'시장': _mn(m), '분류': g, '팩터': _fname(f), '구간 수': len(v), '지수보다 수익이 높은 구간': int((v['CAGR'] > v['BM_CAGR']).sum()),
                             '수익이 가장 높은 구간': _short(f, _uid_bands(b['uid'], f)[0], {'KR': 'p3', 'US': 'p4'}[m]), '그 구간 CAGR(%)': float(b['CAGR']), '그 구간 MDD(%)': float(b['MDD']), '지수 CAGR(%)': float(b['BM_CAGR']),
                             '팩터 2개 조합 중앙값(%)': float(w['CAGR'].median()) if len(w) else None, '2개 조합 중 지수보다 높은 비율(%)': float((w['CAGR'] > w['BM_CAGR']).mean() * 100) if len(w) else None})
    st.markdown('#### 팩터 비교')
    tsrc(SRC_PUB + f' · 매도 {min_sell}건 이상 · 단위 %/개', asof=_asof(D))
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, height=min(620, 60 + 30 * len(df)), column_config={c: st.column_config.NumberColumn(c, format='%.1f') for c in df.columns if c.endswith('(%)')})


def _limits(D: dict, mkts: list, min_sell: int, tsrc):
    """해석과 한계 — 과거 1등을 골라 썼을 때와, 이 측정이 말하지 못하는 것."""
    try:
        W = json.load(open(WAY_SUM.replace('.json', '_walk.json'), encoding='utf-8'))
    except Exception:
        W = {}
    st.markdown('#### 과거 성적 상위 전략을 골라 썼을 때')
    rows = [{'시장': MK[m], '기간': f"{W[m]['y0']}~{W[m]['y1']}년", '매년 초에 고르는 기준': nm + '이 가장 높은 순', '고른 수': k, '연 수익률(%)': c, '지수(%)': W[m]['idx'], '지수보다 나은 해': f'{a}/{n}'} for m in mkts if m in W for nm, k, c, a, n in W[m]['rows']]
    if rows:
        st.markdown('매년 초, 그때까지의 성적만 보고 105가지 방법의 모든 전략 가운데 상위 전략을 골라 1년씩 썼을 때의 결과입니다. **어느 기준으로 골라도 지수보다 낮았습니다.**'
                    if all(r['연 수익률(%)'] < r['지수(%)'] for r in rows) else '매년 초, 그때까지의 성적만 보고 105가지 방법의 모든 전략 가운데 상위 전략을 골라 1년씩 썼을 때의 결과입니다.')
        tsrc(SRC_PUB + ' · 5년 이상 성적이 쌓이고 매도 30건 이상인 전략 중에서 선정 · 단위 %', asof=_asof(D))
        st.dataframe(pd.DataFrame(rows), hide_index=True, column_config={c: st.column_config.NumberColumn(c, format='%.1f') for c in ('연 수익률(%)', '지수(%)')})
        st.caption('여러 전략을 고르면 같은 금액씩 나눕니다. 해가 바뀔 때 전략을 갈아타는 비용은 넣지 않았습니다.')
    st.markdown('#### 이 측정이 말하지 못하는 것')
    n = sum(len(T) for T in [D['tried'][D['tried']['market'] == m] for m in mkts])
    for x in (f'**우연** — 방법 하나에 전략 {n:,}개를 측정했습니다. 이만큼 측정하면 우연히 지수를 넘는 전략이 나옵니다. 목록 상위에 있다는 것은 검증 통과가 아닙니다.',
              '**측정 기록** — 이 화면은 추천 목록이 아니라 측정 기록입니다.',
              '**빠진 조합** — 평균 5종목이 되지 않는 조합은 측정하지 않았습니다. 신호를 섞은 조합은 조건 3개까지만 측정했습니다. 화면에서 고르면 그 자리에서 계산합니다.',
              '**생존편향** — 한국은 상장폐지 종목을 포함합니다. 미국은 상장폐지 종목이 빠져 있어 성적이 실제보다 높게 나올 수 있고, 시가총액 작은 순일수록 영향이 큽니다.',
              '**체결** — 다음 주 첫 시가에 원하는 만큼 사고판 것으로 계산합니다. 거래가 적은 작은 종목은 실제로 그 값에 사지 못할 수 있습니다.',
              '**배당과 세금** — 전략과 지수 모두 배당을 다시 투자한 것으로 계산하며 세금은 빼지 않았습니다. 한국 배당은 연간 배당수익률을 매주 고르게 나눈 근사값입니다.',
              '**기간** — 미국 자료는 한국보다 짧아 두 시장의 성적을 나란히 비교할 수 없습니다.'):
        st.markdown('- ' + x)


def _method(D: dict, mkts: list, tsrc):
    """측정 방법 — 무엇을, 어떻게, 얼마나."""
    T = D['tried']
    st.markdown('#### 순서')
    st.markdown('1. 금요일 종가로 조건에 맞는 종목을 고릅니다. 한국은 시가총액 1,000억 원 이상, 미국은 3억 달러 이상이 대상입니다.\n'
                '2. 고른 방법대로 담을 종목과 비중을 정하고, 다음 주 첫 시가에 사고팝니다. 사고팔 때마다 한국 0.5%, 미국 0.3%를 비용으로 뺍니다.\n'
                '3. 교체 주기가 돌아올 때마다 조건에 맞는 종목으로 다시 짜고 비중을 맞춥니다. 그 사이에는 사고팔지 않습니다.\n'
                '4. 손절, 상대강도 매도, 지수 조건, 종목당 최대 비중은 적용하지 않습니다. 조건 조합에서 직접 고를 때만 적용됩니다.')
    st.markdown('#### 측정한 조합')
    nm = {'1b': '팩터 1개', '2a': '팩터 2개', '2b': '팩터 3개', '2d': '팩터 4개', '2e': '팩터 5개', '2f': '팩터 6개', '3': '신호가 든 조합'}
    c = T.groupby(['tag', 'market']).size()
    df = pd.DataFrame([{'조합': t, **{_mn(m): int(c.get((k, m), 0)) for m in mkts}} for k, t in nm.items()])
    tsrc(SRC_PUB + ' · 단위 개', asof=_asof(D))
    st.dataframe(df, hide_index=True, column_config={_mn(m): st.column_config.NumberColumn(_mn(m), format='localized') for m in mkts})
    st.caption(f'방법 하나에서 측정한 조합 수이며, 같은 조합을 105가지 방법으로 모두 측정했습니다. 평균 5종목 이상 담기는 조합은 성적과 상관없이 전부 넣었습니다. 구간은 팩터마다 {_nbins()}입니다. '
               'PER·PBR·PSR·영업이익률·ROE·RS·RSI는 실제 값으로, 나머지는 그 주 종목 안의 순위(10%씩)로 나눕니다.')
    st.markdown('#### 바뀐 점')
    st.markdown('2026년 12월 29일까지의 결과는 95%가 넘는 전략에 같은 규칙(최대 10종목, 상대강도 높은 순, 고점 대비 -20% 손절, 상대강도 70 미만 매도, 지수 5주선)을 붙여 측정한 값이었습니다. '
                '규칙이 성적을 좌우할 수 있어 12월 30일에 규칙 없이 전부 다시 측정해 바꿨습니다. 앞선 결과는 따로 보관합니다.')


_KRT = '{0}에 상장된 종목만 산 성적입니다. 백분율 순위도 {0} 안에서 매깁니다. 비교 지수는 {0}(배당 포함)입니다.'
_UST = '지금 {0}에 상장된 종목만 산 성적입니다(과거에 거래소를 옮긴 종목도 지금 거래소로 봅니다). 백분율 순위도 {0} 안에서 매깁니다. 비교 지수는 S&P 500(배당 포함)입니다.'
BOARD_TXT = {b: (_KRT if m == 'KR' else _UST).format(n) for m, x in BOARDS.items() for b, n in x.items()}


def _whole_note(mkts: list):
    """나라 전체로만 잰 화면이라는 표시 — 코스피를 고른 채 보면 코스피 값으로 읽힌다."""
    if len(mkts) == 1 and _bd(mkts[0]):
        st.caption(f'아래는 {BOARDS[mkts[0]][_bd(mkts[0])]}만이 아니라 {MK[mkts[0]]} 전체 기준입니다.')


def render(tsrc, market: str | None = None):
    """전수 탐색(= 🔬 연구실의 카탈로그) 화면. `tsrc(label, path=)` = 표 위에 '출처 · 마지막 갱신' 콜백.

    2026-12-25 차니 — 결과 지도와 팩터별 보기를 **백테스트 결과** 한 화면으로 합쳤다. 팩터 하나를 파고드는 것은 아래 단추 '팩터별 성적'.
    """
    # ⚠️ 2026-12-21 — '연구 기록 · 과거 성적 · 권유 아님' 캡션은 **바깥 🔬 연구실 탭이 한 번** 적는다.
    #   여기서 또 적으면 같은 문장이 두 줄 연속으로 나온다(차니: 중복되는 내용 모두 합칠 것).

    _bind()
    EX = _ex()
    MIN_SELL = int(getattr(EX, 'MIN_SELL', 30)) if EX else 30

    #   ① 시장 → ② 방법. 어느 방법도 미리 골라 두지 않는다(차니 "디폴트로 조건 단 하나도 두지 말고"). 셋을 다 고르면 그 방법의 결과가 열린다.
    have_m = ['KR', 'US']
    top = st.container()                         # 결론과 비교표 — 아래 필터가 정해진 뒤 채운다
    bar = st.container(horizontal=True, vertical_alignment='bottom', gap='medium')
    _opt = ['전체'] + [MK[m] for m in have_m]
    _dflt = MK.get(market, '전체') if market in MK else '전체'
    msel = bar.segmented_control('시장', _opt, default=_dflt, key='exh_mkt', width='content') or '전체'
    mkts = have_m if msel == '전체' else [m for m in have_m if MK[m] == msel]
    st.session_state['exh_bd'] = None
    b = ''
    if len(mkts) == 1:
        m = mkts[0]
        b = bar.segmented_control('상장 시장', ['', *BOARDS[m]], default='', key=f'exh_board_{m}', width='content', format_func=lambda x: BOARDS[m].get(x, '전체')) or ''
        st.session_state['exh_bd'] = (m, b) if b else None
    pick = st.container(horizontal=True, vertical_alignment='bottom', gap='medium', key='exh_ways')
    for t, k, o in (('담을 종목', 'hold', HOLD), ('비중', 'wt', WT), ('교체 주기', 'every', EVERY)):
        pick.pills(t, list(o), key=f'exh_way_{k}', format_func=lambda x, _o=o: _o[x].replace('조건에 맞는 종목 ', ''), width='content')
    if not _way():
        with top:
            R = [q for q in _way_rows(os.path.getmtime(WAY_SUM) if os.path.exists(WAY_SUM) else 0.0) if q['tag'] in ('KR', 'US')]
            if R:
                n = sum(q['all'] for q in R)
                st.markdown(f"### 전략 {n // 10000:,}만 개를 다시 측정했습니다")
                st.markdown(f"종목을 고르는 조합 {sum({q['tag']: q['all'] for q in R}.values()):,}개를 담는 종목, 비중, 교체 주기를 바꾼 105가지 방법으로 각각 측정했습니다. "
                            '손절, 상대강도 순서, 지수 조건처럼 미리 정해 둔 규칙은 없습니다. **담을 종목, 비중, 교체 주기를 하나씩 고르면 그 방법의 전략이 모두 열립니다.** '
                            '지수 초과는 검증 통과가 아닙니다. 많이 측정하면 우연히 넘는 전략도 나옵니다.')
        _ways_view(mkts, tsrc)
        return
    try:
        with st.spinner(f'{_way_txt()} 성적을 불러오는 중입니다'):
            if not all([_fetch(m) for m in have_m]) or (b and not _fetch(mkts[0], b)):
                raise OSError('결과 파일을 내려받지 못했습니다')
            D = _shared()
    except Exception as e:                       # 화면 전체가 죽지 않게
        st.error(f'이 방법의 성적을 불러오지 못했습니다 — {type(e).__name__}: {e}. 잠시 뒤 다시 고르면 됩니다.')
        return _ways_view(mkts, tsrc)
    if b:
        m = mkts[0]
        D = _own(_load_board((_way(), *(os.path.getmtime(p) for p in _real_files(m, b))), m, b))
    with st.expander('**방법 105가지 비교**', key='exh_way_all'):
        _ways_view(mkts, tsrc)
    _per, DP, _info = (None, None), D, []
    if True:    # 기간 — 비교표·산점도·목록이 모두 따른다
        with bar:
            _per = _period_pick(_year_span(), mkts)
    mins = bar.slider('최소 매도 건수', MIN_SELL, 500, MIN_SELL, 10, format='%d건', key='exh_minsell', width=360,
                      help=f'매도 {MIN_SELL}건 미만은 성적으로 세지 않습니다(우연입니다). 더 올리면 표본이 두꺼운 전략만 남습니다.')
    if _per[0]:
        _b = _bd(mkts[0]) if len(mkts) == 1 else ''
        DP, _info = _apply_period(D, _years(_ykey(), *_per, *([(mkts[0], _b)] if _b else [])), *_per)
        _period_note([x for x in _info if x['market'] in mkts], mkts)

    if len(mkts) == 1 and _bd(mkts[0]):
        st.caption(BOARD_TXT[_bd(mkts[0])])
    with top:
        _headline(DP, mkts, int(mins), [x for x in _info if x['market'] in mkts], tsrc)   # ① 결론 · 비교표

    #   ② 산점도 → ③ 바로 아래 전략 목록 → ④ 근거는 단추 한 줄에서 필요한 것만 편다.
    #   팩터·신호·규칙은 산점도 위 '조건 조합' 한곳에서 고르고, 그래프와 목록이 함께 따른다(2026-12-25).
    v = _charts(DP, mkts, int(mins), tsrc, period=_per)
    shown = _tops(DP, v, mkts, tsrc, period=_per)
    _exact_block(shown or [], _per)
    st.divider()
    more = st.pills('자세히 보기', ['보유 기간별 수익률', '팩터별 성적', '팩터 개수별 성적', '수익률 분포', '해석과 한계', '측정 방법'], key='exh_more')
    if more == '보유 기간별 수익률':
        import ui_hold
        _whole_note(mkts)
        ui_hold.render(sys.modules[__name__], mkts, tsrc)
    elif more == '팩터별 성적':
        _factor_view(DP, mkts, int(mins), tsrc)
    elif more == '팩터 개수별 성적':
        _by_count(DP, mkts, int(mins), _per, tsrc)
    elif more == '수익률 분포' and v is not None and len(v):
        _spread(v, DP, mkts, int(mins), _per, tsrc)
    elif more == '해석과 한계':
        _limits(D, mkts, int(mins), tsrc)
    elif more == '측정 방법':
        _method(D, mkts, tsrc)
