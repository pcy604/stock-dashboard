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
REAL = os.path.join(ROOT, 'results', 'lab_real')  # 실제로 팔 수 있던 값으로 다시 잰 결과(2026-12-25 한국)
#   상장 시장별 성적(2026-12-29 차니 "한국 누르면 코스피 코스닥 나눠서 … 미국도 마찬가지") — 전 전략을 그 시장 종목만으로 다시 쟀다(research 브랜치 by_board/).
#   저장소에 두면 100MB 가 늘어 프리릴리스에 두고, 처음 고를 때 내려받는다. 자료를 바꾸면 BOARD_VER 를 고친다.
BOARD_VER = '2026-12-29'
BOARD = os.path.join(ROOT, 'results', 'lab_board', BOARD_VER)
BOARD_URL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_board_{b}_' + BOARD_VER + '.zip'
BOARDS = {'KR': {'KOSPI': '코스피', 'KOSDAQ': '코스닥'}, 'US': {'NYSE': 'NYSE', 'NASDAQ': '나스닥'}}


def _cron_every(wf: str, _mt: float | None = None) -> str | None:
    """워크플로의 `cron` 에서 **실행 주기**를 읽어 한국어로 돌려준다. 못 읽으면 `None`.

    🚨 2026-12-24 — 화면 열 곳 남짓이 "6시간마다"라고 적고 있었는데 실제는 **2시간마다**였다
       (롤포워드는 "3시간마다"라 적고 실제 2시간). 주기를 바꿀 때 워크플로만 고치고 화면 문구를
       안 고쳤기 때문이다. 사람이 두 곳을 맞추는 일은 반드시 어긋난다 → **원본에서 읽는다.**
       못 읽으면 주기를 **적지 않는다**(틀린 숫자를 적느니 안 적는 쪽이 정직하다 — CLAUDE.md
       '없는 데이터를 있는 척하지 않는다').
       yaml 모듈에 기대지 않는다. cron 한 줄을 읽는 데 파서가 필요하지 않고, 화면이
       선택적 의존성 때문에 죽으면 안 된다.
    """
    try:
        # 2026-12-29 — 일부러 꺼 둔 워크플로(tools/platform_watch.RETIRED)는 파일에 cron 이 남아 있어도 돌지 않는다.
        #   '6시간마다 자동 실행'이라 적으면 거짓이라 주기를 적지 않는다. 다시 켤 때 RETIRED 에서 빼면 문구가 돌아온다.
        import sys as _sys
        _sys.path.insert(0, os.path.join(ROOT, 'tools'))
        from platform_watch import RETIRED as _RETIRED
        if wf in _RETIRED:
            return None
    except Exception:
        pass
    try:
        path = os.path.join(ROOT, '.github', 'workflows', f'{wf}.yml')
        if _mt is None:
            return _cron_every(wf, os.path.getmtime(path))
        with open(path, encoding='utf-8') as f:   # io 를 쓰지 않는다 — 안 import 해 놓고
            return _cron_fmt(f.read())               # io.open 을 불러 조용히 None 이 됐었다
    except Exception:
        return None


def _cron_fmt(text: str) -> str | None:
    """cron 줄들에서 시(hour) 칸을 보고 주기 문구를 만든다. 화면과 떼어 놓아 테스트할 수 있게."""
    crons = re.findall(r"^\s*-\s*cron:\s*['\"]([^'\"]+)['\"]", text, re.M)
    hours = []
    for c in crons:
        f = c.split()
        if len(f) != 5:
            return None
        h = f[1]
        if h == '*':
            hours.append(1)
        elif h.startswith('*/') and h[2:].isdigit():
            hours.append(int(h[2:]))
        elif all(x.strip().isdigit() for x in h.split(',')):
            hours.append(-len(h.split(',')))         # 음수 = '하루 n번'(고정 시각)
        else:
            return None
    if not hours:
        return None
    if len(set(hours)) != 1:
        return None                                  # 섞여 있으면 한마디로 못 적는다
    n = hours[0]
    if n < 0:
        return '하루 1번' if n == -1 else f'하루 {-n}번'
    return '매시간' if n == 1 else f'{n}시간마다'


def _cad(wf: str) -> str:
    """출처 문구에 붙일 ` · 2시간마다`. 못 읽으면 빈 문자열 — 아무것도 적지 않는다."""
    e = _cron_every(wf)
    return f' · {e}' if e else ''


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
    return tuple(round(os.path.getmtime(p), 3) if os.path.exists(p) else 0.0 for p in ps)


def _shard_of(path: str, market: str) -> str:
    """`…/tried.jsonl` → `…/tried.KR.jsonl`."""
    head, ext = os.path.splitext(path)
    return f'{head}.{market}{ext}'


def _fmtimes() -> tuple:
    """정밀 격자(f1) 쪽 캐시 열쇠. 기존 장부와 **따로** 둔다 — f1 이 갱신될 때마다
    2만 줄짜리 tried.jsonl 을 다시 읽지 않게(파일도 판도 다르다)."""
    return tuple(round(os.path.getmtime(p), 3) if os.path.exists(p) else 0.0
                 for p in (FINE, FSUM, FBINS))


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
    return tuple(round(os.path.getmtime(q), 3) if os.path.exists(q) else 0.0
                 for q in (os.path.join(REAL, m + x) for m in ('KR', 'US') for x in ('.parquet', '.json')))


def _bd(m: str) -> str:
    """지금 이 화면에서 고른 상장 시장('KOSPI' …). 나라 전체를 보면 ''."""
    try:
        x = st.session_state.get('exh_bd')
    except Exception:
        return ''
    return x[1] if x and x[0] == m else ''


def _mn(m: str) -> str:
    """화면에 적는 시장 이름 — 코스피만 골랐으면 '🇰🇷 코스피'."""
    b = _bd(m)
    return f'{MK[m].split()[0]} {BOARDS[m][b]}' if b else MK.get(m, m)


_BLOCK = threading.Lock()


def _fetch_board(b: str) -> bool:
    """상장 시장별 결과를 내려받아 둔다(서버를 새로 띄운 뒤 한 번). 다 받은 뒤에만 제자리에 놓는다 — 끊겨도 반쪽 파일이 남지 않는다."""
    d = os.path.join(BOARD, b)
    if os.path.isdir(d):
        return True
    with _BLOCK:
        if os.path.isdir(d):
            return True
        import shutil
        import tempfile
        import urllib.request
        import zipfile
        os.makedirs(BOARD, exist_ok=True)
        t = tempfile.mkdtemp(dir=BOARD, prefix='.part_')
        try:
            z = os.path.join(t, 'z')
            with urllib.request.urlopen(BOARD_URL.format(b=b), timeout=60) as r, open(z, 'wb') as f:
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
            return False


def _rdir(b: str = '') -> str:
    return os.path.join(BOARD, b) if b else REAL


def _real_files(market: str, b: str = '') -> list:
    """본 파일 + 팩터 4·5·6개 조각(research/lab_real.py 가 나눠 둔 것)."""
    ps = [os.path.join(_rdir(b), market + x + '.parquet') for x in ('', '_2d', '_2e', '_2f')]
    return ps[:1] + [p for p in ps[1:] if os.path.exists(p)]


def _real(market: str, columns: list | None = None, b: str = '') -> tuple:
    """(표, 메타) — 실제로 팔 수 있던 값으로 다시 잰 결과(research/lab_real.py). 없거나 깨졌으면 (None, {}) = 옛 장부를 쓴다."""
    try:
        meta = json.load(open(os.path.join(_rdir(b), market + '.json'), encoding='utf-8'))
        return pd.concat([pd.read_parquet(p, columns=columns) for p in _real_files(market, b)], ignore_index=True), meta
    except Exception:
        return None, {}


def _has_real(market: str) -> bool:
    """새 결과가 있나 — 표를 읽지 않고 파일만 본다(표는 시장당 10MB 라 물어볼 때마다 읽으면 메모리가 튄다)."""
    return all(os.path.exists(os.path.join(REAL, market + x)) for x in ('.parquet', '.json'))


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


def _live_old_uids(D: dict) -> tuple[int, int]:
    """(살아 있는 판 칸, 이어 붙인 옛 판 칸).

    ⚠️ 2026-12-24 — `summary.json` 의 끝낸칸을 장부 전체와 그냥 맞대면 **옛 판을 이어 붙인
       동안 내내 오경보가 뜬다**(실측: 끝낸칸 91,936 ≠ 고유 칸 155,231 — 차이는 전부 한국
       옛 판 63,295칸이었다). 그 요약은 설계상 **살아 있는 판만** 담는다(판이 다르면 자료가
       달라 PBO 를 같이 계산할 수 없다). 그러니 맞댈 때는 **같은 것끼리** — 옛 판을 뺀 수로.
       옛 판 칸을 숨기는 게 아니라, 경고 문구에 따로 적는다.
    """
    T = D.get('tried')
    uid_n = int(D.get('uid_n') or 0)
    old_mk = set((D.get('old_plan') or {}).keys())
    if not old_mk or T is None or not len(T) or 'market' not in T:
        return uid_n, 0
    old_n = int(T.loc[T['market'].isin(old_mk), 'uid'].nunique())
    return uid_n - old_n, old_n


# ── 이름 옮기기 — `per[1/5]` → 'PER 하위 20%' ─────────────────────────
def _funit(key: str) -> str:
    """팩터 키 → **단위**. `quant_engine.FIELDS` 한 곳에서만 가져온다(없으면 빈 문자열).

    CLAUDE.md 2026-10-19 ③ — 칸 안에 단위를 쓰지 말고 머리행에 `열이름(단위)`.
    단위가 팩터마다 다른 열(기준값·제한값)은 머리행을 그 팩터의 단위로 만든다.
    """
    base, _, _prm = key.partition(':')
    hit = Q.FIELDS.get(key) or Q.FIELDS.get(base + ':n') or Q.FIELDS.get(base)
    u = (hit[1] if hit and len(hit) > 1 else '') or ''
    return '' if u in ('', '0/1') else u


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
        return json.load(open(os.path.join(REAL, market + '.json'), encoding='utf-8'))['years']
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
                meta, us, As = json.load(open(os.path.join(_rdir(b), m + '.json'), encoding='utf-8')), [], []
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
    'max_w':     ('📦 담기', '종목당 최대 비중', None, ''),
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
    'index_ma':  ('🚪 내보내기', '지수 n주선 아래면 비우기', '%s주선', '0 = 안 씀'),
    'ma_entry':  ('🚪 내보내기', 'n주선 위에서만 진입', '%s주선', '0 = 안 씀'),
    'board':     ('📦 담기', '코스피·코스닥만', None, '그 시장에 상장된 종목만 담습니다. 둘 다 고르면 나란히 비교합니다'),
    'months':    ('📦 담기', '운용월', None, '고르지 않은 달에는 전부 팔고 현금으로 쉽니다 · 주 단위'),
}
AXV = {'order': {'RS': 'RS 높은 순', '시총 큰': '시가총액 큰 순', '시총 작은': '시가총액 작은 순', 'PER 낮은': 'PER 낮은 순', 'PBR 낮은': 'PBR 낮은 순', 'ROE 높은': 'ROE 높은 순', '신고가': '52주 신고가 가까운 순'},
       'board': {'KOSPI': '코스피만', 'KOSDAQ': '코스닥만', '전체': '전체'},
       'weight': {'equal': '균등', 'inv_vol': '변동성 역수', 'mcap': '시가총액', 'rank': '순위'},
       'pyramid': {'없음': '안 함(한 번에 매수)', '+5·10%': '+5·10%에 추가', '+10·20%': '+10·20%에 추가', '+20·40%': '+20·40%에 추가'},
       'trim': {'target': '목표 비중까지 줄임', 'cap': '상한까지 줄임', 'none': '그대로 둠'}}


#   운용 규칙을 바꾸지 않은 전략이 실제로 쓴 값 — 이걸 알아야 '10종목' 을 골랐을 때 기본값 전략도 함께 나온다.
#   종목 수~지수 이평은 출발 규칙(exhaustive_search.base_spec)에서 읽고, 거기 없는 것은 엔진 기본값이다.
AX0 = {'weight': 'equal', 'trim': 'cap', 'max_new': '0', 'min_hold': '0', 'rank_out': '0', 'ma_entry': '0', 'max_hold': '0', 'stop': '0', 'pyramid': '+10·20%', 'rs_exit': '70', 'months': '전체', 'board': '전체', 'order': 'RS'}
#   앞의 네 개가 촘촘히 측정한 규칙이고 나머지는 일부 조합에서만 바꿔 봤다 — 그 순서로 보인다.
_AX_ORDER = ('board', 'order', 'max_pos', 'max_w', 'weight', 'pyramid', 'init', 'trim', 'max_new', 'max_hold', 'stop', 'trail', 'rs_exit', 'rebalance', 'min_hold', 'cooldown', 'rank_out', 'index_ma', 'ma_entry', 'months')
_AX_BUY = ('board', 'order', 'max_pos', 'max_w', 'weight', 'pyramid', 'init', 'trim', 'max_new', 'ma_entry', 'index_ma', 'months')      # 화면에서 '매수 규칙' 줄. 나머지는 '매도 규칙'
_F_FIRST = ('per', 'pbr', 'psr', 'opm', 'roe', 'rs', 'rsi', 'vol')
SIG = {'흑자전환': '흑자 전환', '이익가속': '이익 가속', '흑자전환QoQ': '흑자 전환 QoQ', '이익가속QoQ': '이익 가속 QoQ', '52주신고가': '52주 신고가', '정배열10-40': '이평 정배열(10·40주)',
       '5주선 위': '5주선 위', '20주선 위': '20주선 위', '거래량 1.5배': '거래량 1.5배', '13주 양수': '13주 수익률 플러스'}


@st.cache_data(ttl=3600, show_spinner=False)
def _ax_base(market: str) -> dict:
    out = dict(AX0)
    try:
        b = _ex_mod().base_spec(market, 'v19')
        out.update(max_pos=str(b['max_pos']), max_w=str(b['max_w']), rebalance=str(b['rebalance']), init=str(b['entry']['init']),
                   trail=str(b['exit']['trail'][0][1]), cooldown=str(b['exit']['cooldown']), index_ma=str(b['exposure']['ma']))
    except Exception:
        pass                                     # 못 읽은 규칙은 '바꿔 돌린 전략' 만 센다
    return out


def _uid_sigs(uid: str) -> set:
    """uid 의 예·아니오 신호. `…~20주선 위+13주 양수~trail=20` → {'20주선 위', '13주 양수'}."""
    return {x for seg in str(uid).split('~')[1:] if '=' not in seg for x in seg.split('+')}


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
        for k, v in _ax_base(m).items():
            if k in ax:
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
        for a in A:                                      # 처음부터 100% 사는 전략은 불타기가 없다 · 나눠 사는 비중을 바꾼 것도 기본 불타기와 다르다
            if 'init' in a and 'pyramid' not in a:
                a['pyramid'] = '없음' if float(a['init']) >= 1 else '+10·20%' if float(a['init']) == .5 else '다른 비중'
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
    rules = {k: sorted({x for d in vals for x in (d.get('ax') or {}).get(k, [])}, key=lambda x, _k=k: _ax_sort(_k, x)) for k in _AX_ORDER}
    import ui_steps
    for k, x in ui_steps.VALUES.items():                 # 미리 재지 않은 규칙 값도 고를 수 있다 — 고르면 그 자리에서 계산한다(2026-12-26)
        rules[k] = [v for v in x] + [v for v in rules[k] if v not in x]
    rules = {k: x for k, x in rules.items() if x and not (k == 'board' and ('KR' not in mkts or _bd('KR')))}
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
                   '규칙은 값을 골라야 적용되며, 고르지 않은 규칙은 최대 10종목, RS 높은 순, 고점 -20% 매도, RS 70 미만 매도, 지수 5주선 위에서만 매수로 계산합니다. 미리 측정하지 않은 조합도 그 자리에서 계산할 수 있습니다.')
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
    ui_steps.render(dict(EX=_ex_mod(), mkts=['KR'] if 'board' in rs else mkts, facs=out, sigs=[g for g in SIG if g in on('s')], rules=rs, rname=lambda k: AXES[k][1], rlab=_ax_label,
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


_RULE_ALL = ('max_pos', 'max_w', 'init', 'pyramid', 'order', 'rebalance', 'trail', 'rs_exit', 'index_ma')     # 바꾸지 않았어도 늘 적는 규칙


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
    """운용 규칙을 그 전략이 실제로 쓴 값 그대로 적는다. 바꾸지 않은 규칙도 '기본' 이라 부르지 않고 값으로 적는다(2026-12-29 차니 "우리는 기본 없는데")."""
    short = {'max_pos': '%s', 'max_w': '종목당 최대 %s', 'rebalance': '%s마다 교체', 'trail': '고점 %s 매도', 'rs_exit': '%s 매도', 'order': '%s',
             'init': '처음 %s 매수', 'pyramid': '%s 매수', 'index_ma': '지수 %s 위에서만 매수'}
    got = _uid_axes(uid)
    if 'init' in got and 'pyramid' not in got:           # 처음에 전부 사면 추가 매수가 없다
        got['pyramid'] = '없음' if float(got['init']) >= 1 else ''
    base = _ax_base(str(uid).split('|')[2] if str(uid).count('|') > 2 else 'KR')
    out = []
    for k in _RULE_ALL + tuple(x for x in got if x not in _RULE_ALL):
        val = got.get(k, base.get(k))
        if val in (None, '') or (k == 'pyramid' and val == '없음'):
            continue
        lab = _ax_label(k, val)
        off = val == '0' and AXES[k][3].startswith('0 = ')
        out.append((k, short[k] % lab if k in short and not off else f'{AXES[k][1]} {lab}'))
    return out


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
        meta = json.load(open(os.path.join(_rdir(_bd(m)), m + '.json'), encoding='utf-8'))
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


# ── 구역 0. 📋 연구 개요 — 이 화면이 무엇인지부터 (2026-12-24 차니) ──────────
#   🚨 차니 — "리포트는 연구실 탭에서 누구나 볼 수 있게. 단순히 백테스팅 결과에 대해서만
#      쓰지 말고, 왜 만들었고 · 어느 기간 데이터이며 · 필터를 바꿔도 바로 볼 수 있다고 어필.
#      전수는 아니지만 분해능을 촘촘히 해 최소 구간을 매우 디테일하게 검증했다고 피력."
#      그리고 "매주 숫자 자동갱신돼서 업데이트 되어야 함. 무조건".
#   → 숫자를 **손으로 적지 않는다.** 전부 manifest·장부·롤포워드 장부에서 읽는다.
#      tests/test_ui_exhaustive_brief.py 가 숫자 리터럴이 없는지 검사한다.
#   문체는 **운용보고서** — 명사형·전문 용어. 질문형·구어체·평가어를 쓰지 않는다
#      (CLAUDE.md 11-15 3차 '공개 문구 = 규칙 명세 문체'와 같은 방향).
def _brief_nums(D: dict, F: dict) -> dict:
    """리포트가 쓰는 숫자를 한곳에서 — 화면과 떼어 놓아 테스트할 수 있게."""
    T = D['tried']
    ms = int(getattr(_ex(), 'MIN_SELL', 30)) if _ex() else 30
    man = _manifest()
    by = {}
    if len(T):
        for (m, tg), n in T.groupby(['market', 'tag']).size().items():
            by.setdefault(m, {})[str(tg)] = int(n)
    fine = F.get('fine') if isinstance(F, dict) else None
    fk = {}
    if fine is not None and len(fine):
        fk = {str(k): int(v) for k, v in fine['kind'].value_counts().items()}
    return dict(man=man, by=by, fine_n=int(len(fine)) if fine is not None else 0, fine_kind=fk,
                valid=int(len(_valid(T, ms))) if len(T) else 0, min_sell=ms,
                fields=len(getattr(_ex(), 'FIELDS', []) or []) if _ex() else 0,
                rf=_rf(), runs=len((man.get('runs') or [])))


def _brief(D: dict, F: dict, tsrc):
    """📋 연구 개요 — 목적 · 측정 구간 · 분해능 · 조건 변경 · 해석상 한계.

    ⚠️ 붙이는 자리는 `render()` 안 **한 줄**이다(2026-12-24 차니 "위치는 젤 나중에 정해도 됨").
       탭으로 빼든 결과 지도 위로 올리든 그 줄만 옮긴다 — 이 함수는 어디에 붙어도 돈다.
    """
    N = _brief_nums(D, F)
    by = N['by']

    st.markdown('선별 조건과 포트폴리오 운용 규칙의 조합을 **사전 선별 없이 전수 측정**하여, '
                '유효 조합과 기각 조합을 동일 기준으로 기록합니다.')

    # ── 연구 목적
    st.markdown('##### 연구 목적')
    st.markdown(
        '- 재량적 조건 선택은 **사전 신념을 검증 대상에서 제외**합니다. 기계적 전수 측정은 그 제약을 받지 않습니다.\n'
        '- 기각된 조합을 삭제하지 않습니다 — **측정 조합의 대다수가 지수 수익률에 미달**했다는 사실이 '
        '본 연구의 주요 결과입니다.\n'
        '- 따라서 본 화면은 추천 목록이 아니라 **측정 기록**입니다. 실전 운용 규칙은 별도로 운영됩니다.')

    # ── 측정 분해능 — 차니가 요구한 '피력'
    st.markdown('##### 측정 분해능')
    st.markdown('전 조건의 전 조합을 측정한 것은 아닙니다. 다만 **설정한 범위 내에서는 누락 없이** 측정했습니다.')
    rows = []
    _T = {'1b': '단일 팩터 · 구간별', '1c': '단일 팩터 · 단측 임계',
          '2a': '2팩터 · 전 쌍 × 구간별', '2b': '3팩터 · 지수보다 수익이 높은 쌍 × 나머지 팩터', '2d': '4팩터 · 지수보다 수익이 높은 3팩터 × 나머지 팩터',
          '2e': '5팩터', '2f': '6팩터',
          '3': '이산 필터', '4a': '운용 규칙 · 단일 축', '4b': '운용 규칙 · 복합(표본)',
          '4c': '운용 규칙 · 4축 전수'}
    for tg, nm in _T.items():
        v = {m: by.get(m, {}).get(tg, 0) for m in ('KR', 'US')}
        if not any(v.values()):
            continue
        rows.append({'구분': nm, '🇰🇷 한국': v['KR'] or None, '🇺🇸 미국': v['US'] or None})
    if N['fine_n']:
        _K = {'q10': '10분위', 'q20': '20분위', 'abs': '절대값 구간', 'cap': '상한', 'flr': '하한'}
        rows.append({'구분': '정밀 격자 · ' + ' · '.join(_K[k] for k in _K if N['fine_kind'].get(k)),
                     '🇰🇷 한국': N['fine_n'] // 2 or None, '🇺🇸 미국': N['fine_n'] // 2 or None})
    if rows:
        tsrc(SRC + ' · 측정한 조합 수', asof=_asof(D))
        st.dataframe(pd.DataFrame(rows), hide_index=True, filters=False,
                     column_config={c0: _num(c0, '%d') for c0 in ('🇰🇷 한국', '🇺🇸 미국')})
    st.caption(f'팩터 {N["fields"]}개의 **전 쌍**을 구간별로 측정했습니다. 구간은 팩터마다 {_nbins()}입니다. '
               'PER·PBR·PSR·영업이익률·ROE·RS·RSI는 **실제 값**으로, 나머지는 그 주 종목 안의 순위(10%씩)로 나눕니다. '
               '측정되지 않은 구간은 전략 목록에 나타나지 않으며, 추정값으로 채우지 않습니다.')

    # ── 해석상 한계 — 접되 비우지 않는다
    st.markdown('##### 해석상 한계 — 본 측정이 증명하지 않는 것')
    with st.container():
        lim = ['**배당 포함** — 전략과 지수 모두 배당을 다시 투자한 것으로 계산합니다. 한국은 배당 지급일 대신 연간 배당수익률을 매주 고르게 나누어 반영한 근사이며, 세금은 제외하지 않았습니다.',
               '**단일 패널 측정** — 동일 데이터 패널 한 벌로 측정했습니다. '
               '최신 기준 재측정이 전 조합을 덮기 전까지 교차 검증은 부분적입니다.',
               '**고정 종료일** — 전 조합이 동일 종료일로 측정되어 상호 비교가 가능한 대신, '
               '최신 구간은 재측정 이후 반영됩니다.',
               '**생존편향** — 상장폐지 종목을 포함하나, 편향 규모는 부도율 가정에 따라 달라집니다.',
               '**시장별 구간 상이** — 미국 패널이 한국보다 짧아, 두 시장의 성과를 동일 선상에서 '
               '비교할 수 없습니다.']
        real = D.get('real') or {}
        for m in MK:
            lim.append(f'**{MK[m]} 체결 가정** — ' + (
                '하한가에 잠긴 날은 팔지 못하고 다음에 팔 수 있던 가격으로 계산했습니다.' if m in real and m == 'KR' else
                '주중에 손절가를 건너뛰어 급락한 경우도 손절가에 팔린 것으로 계산해 실제보다 높게 나올 수 있습니다.' if m in real else
                '손절가에 바로 팔린 것으로 계산합니다. 시가가 손절가보다 낮으면 시가에 판 것으로 봅니다.'))
        for x in lim:
            st.markdown(f'- {x}')
        st.caption('개별 조합에 대한 과적합 검증(PBO·DSR)은 「해석과 한계」에 단계 단위로 기록되어 '
                   '있습니다. 단계 단위 값은 개별 전략의 합격 여부를 뜻하지 않습니다.')


# ── 구역 1. 전체 현황 ───────────────────────────────────────────────
def _done_txt(D: dict, prog: dict, uid_n: int, total: int, left: int) -> str:
    """진행률 한 줄 — **'모두 끝냈다'는 진짜 다 끝났을 때만.**

    ⚠️ 2026-12-24 — `left == 0` 만 보고 "계획표를 모두 끝냈습니다"라고 적었다. 그 `left` 는
       요약의 `진행` 합이고, 요약은 **살아 있는 판만** 담는다. 한국 판이 p5 로 올라간 날
       `진행` 에 `US|*` 만 남아 left 가 0 이 됐고, 화면은 **한국이 64,000칸을 처음부터 다시
       재야 하는 중에 "모두 끝냈다"고 말했다.** 빠진 시장을 이름으로 적는다.
    """
    man = _manifest() or {}
    plans = man.get('plans') if isinstance(man.get('plans'), dict) else {}
    #   그 시장 진행이 **어느 판의 것인지**까지 본다. 판이 바뀐 시장은 옛 판 진행이 100% 라도
    #   새 판은 한 칸도 안 잰 것이다 — 그걸 완주로 적으면 또 거짓말이 된다(옛 판이 끝나는 순간).
    on = {}
    for k, v in (prog or {}).items():
        if isinstance(v, dict) and v.get('판'):
            on.setdefault(str(k).split('|')[0], set()).add(str(v['판']))
    waiting = [m for m, pl in plans.items()
               if m not in {str(k).split('|')[0] for k in (prog or {})}
               or (on.get(m) and str(pl) not in on[m])]
    if left:
        return f'진행률 {uid_n / total * 100:.1f}% · 남은 칸 {left:,}개. '
    if waiting:
        return ' '.join(f'{MK.get(m, m)}은 계획표 {plans.get(m)} 재측정 대기 — '
                        f'아직 한 칸도 재지 않았습니다.' for m in waiting) + ' '
    return '계획표를 모두 끝냈습니다. '


def _kpi_prog(D: dict, S: dict, prog: dict, tsrc):
    """단계별 진행표 — 카드가 아니라 '자세히' 안에서만 보인다(2026-12-21 중복 숫자 정리)."""
    if not prog:
        st.caption('단계별 진행 기록이 없습니다.')
        return
    #   ⚠️ 2026-12-24 — `판` 열은 **빼지 말 것.** 판을 올린 시장은 다른 자료로 잰 것이라
    #      다른 시장 줄과 나란히 비교할 수 없다. 섞어 보여 주되 섞인 사실을 열로 적는다.
    rows = [{'시장': MK.get(v.get('market'), v.get('market')),
             '판': v.get('판') or '-',
             '단계': STAGE_TXT.get(int(v.get('stage') or 0), str(v.get('stage'))),
             '끝낸 칸': int(v.get('done') or 0), '남은 칸': int(v.get('left') or 0),
             '진행(%)': round(100 * (v.get('done') or 0) / max(1, (v.get('done') or 0) + (v.get('left') or 0)), 1)}
            for v in prog.values() if isinstance(v, dict)]
    #   2026-12-23 — 판은 **시장마다** 다를 수 있다(미국 시총 수리로 US 만 p4 로 다시 잰다).
    _pls = S.get('plans') or ({'': S.get('plan')} if S.get('plan') else {})
    #   2026-12-24 — summary.json 에 `plans` 가 없으면 키가 '' 이라 '계획표  p3' 처럼 공백이 겹쳤다.
    tsrc(SRC + ' · 계획표 ' + (' · '.join((f'{k} {v}' if k else str(v))
                                       for k, v in _pls.items() if v) or '-'), asof=_asof(D))
    st.dataframe(pd.DataFrame(rows), filters=False, hide_index=True,
                 column_config={'진행(%)': _num('진행(%)', '%.1f')})


def _kpi(D: dict, tsrc):
    S, T = D['summary'], D['tried']
    prog = (S.get('진행') or {}) if isinstance(S.get('진행'), dict) else {}
    left = sum(int(v.get('left') or 0) for v in prog.values() if isinstance(v, dict))
    done_sum = S.get('끝낸칸')
    uid_n, row_n = D['uid_n'], D['row_n']
    total = (uid_n + left) or 1

    # ⚠️ 여덟 숫자는 **뜻이 다 다르다.** 섞어 쓰면 거짓말이 된다(차니 지시):
    #    실행 횟수(줄) ≠ 고유 조합(uid) ≠ 유효 전략(표본 두꺼운 칸) ≠ 지수 초과(검증 아님) ≠ 파레토(최전선).
    ms = int(getattr(_ex(), 'MIN_SELL', 30)) if _ex() else 30
    canon_n = D.get('canon_n') or uid_n
    vall = _valid(T, ms) if len(T) else T
    # 뜻이 다른 나머지 숫자(실행 ≠ 고유 ≠ 유효)와 단계별 진행표 — 카드 밖, 접어서
    st.markdown('##### 단계별 진행')
    with st.container():
        st.caption(f'**실행 {row_n:,}회**(장부 줄 — 같은 조합을 다시 돌린 줄 포함) · '
                   f'**고유 조합 {uid_n:,}개**'
                   + (f' (그중 순서만 다른 중복 {uid_n - canon_n:,}개)' if uid_n > canon_n else '')
                   + f' · **유효 {len(vall):,}개**(매도 {ms}건 미만 {uid_n - len(vall):,}개 제외). '
                   + _done_txt(D, prog, uid_n, total, left)
                   + '⚠️ 이 셋은 뜻이 다릅니다 — 섞어 쓰면 거짓말이 됩니다.')
        _kpi_prog(D, S, prog, tsrc)
    run_dt = _run_dt(S.get('run'))
    age_h = ((pd.Timestamp.utcnow().tz_localize(None) - run_dt).total_seconds() / 3600) if run_dt else None
    when = f'{run_dt:%Y-%m-%d %H:%M} UTC' if run_dt is not None else str(S.get('run') or '-')
    ago = f' ({age_h:.0f}시간 전)' if age_h is not None else ''
    for m, r in (D.get('real') or {}).items():
        st.caption(f"{MK.get(m, m)} {r['cells']:,}개는 {r['made']}에 한 번에 다시 측정한 결과이며 위 진행표와 별개입니다.")
    st.caption(f'마지막 실행 {when}{ago} · 한 번에 {_fmt(S.get("이번칸"), 0)}칸 · '
               f'{_fmt((S.get("elapsed_s") or 0) / 60, 0)}분'
               + (f' · {_cron_every("research-exhaustive") or ""} 자동 실행' if _cron_every('research-exhaustive') else '')
               + '. 단계는 앞 단계가 끝나야 열린다(관문).')

    # 불일치·손상·정지 경고 — 숨기지 않는다
    warn = []
    # ⚠️ 신선도는 **남은 칸이 있을 때만** 따진다. 계획표를 다 끝내면 summary.json 은 일부러
    #    다시 쓰이지 않으므로(research/exhaustive_search._write_if_changed 가 run·경과 줄을
    #    비교에서 뺀다 — 12-10 저장소 경량화), 완료 상태에 신선도 경보를 걸면 영구 오경보가 된다.
    #    그래서 data_freshness 레지스트리에는 올리지 않았다(그쪽은 '완료' 상태가 없다).
    if left > 0 and age_h is not None and age_h > 14:
        warn.append(f'남은 칸이 {left:,}개인데 마지막 실행이 {age_h:.0f}시간 전입니다 — '
                    f'research-exhaustive 워크플로가 멈췄을 수 있습니다'
                    + (f'({_cron_every("research-exhaustive")} 주기).' if _cron_every('research-exhaustive') else '.'))

    live_n, old_n = _live_old_uids(D)
    #   새로 다 잰 시장은 옛 장부 줄을 뺐으므로 요약의 끝낸칸과 맞을 수 없다 — 그 수는 비교하지 않는다
    if done_sum is not None and not D.get('real') and int(done_sum) != live_n:
        warn.append(f"summary.json 의 끝낸칸 {int(done_sum):,} ≠ 장부 실측 고유 칸 {live_n:,}"
                    + (f' (옛 판 {old_n:,}칸 제외)' if old_n else ''))
    if D['bad_tried'] or D['bad_cand']:
        warn.append(f"읽지 못한 줄 — tried {D['bad_tried']:,} · cand {D['bad_cand']:,} (해당 행은 집계에서 제외)")
    for w in warn:
        st.warning('⚠️ ' + w)


# ── 구역 1½. 핵심 발견 — 숫자가 아니라 **문장**으로 (PART 2-1) ──────
#   ⚠️ 증거가 얇으면 결론을 쓰지 않고 '판단 보류' 라고 적는다. 과거 성적은 주장이 아니다.
def _findings(D: dict, F: dict, min_sell: int) -> list[str]:
    """장부에서 바로 뽑아낸 문장들. 하드코딩한 결론이 아니라 매 실행 계산한다."""
    S, T = D['summary'], D['tried']
    out = []
    if not len(T):
        return ['장부가 비어 있어 말할 수 있는 것이 없습니다(확인 불가).']

    # ① 전체 분포 — 대부분의 칸이 지수를 못 넘는가
    for m in ('KR', 'US'):
        v = _valid(T[T['market'] == m], min_sell)
        bm = _baseline(D, m).get('BM_CAGR')
        if not len(v) or bm is None or not np.isfinite(float(bm)):
            continue
        med, bmv = float(v['CAGR'].median()), float(bm)
        n_over = int((v['CAGR'] > _bm(v, D, m)[0]).sum())
        out.append(f'**{MK[m]}** — 유효 {len(v):,}칸의 **중앙 CAGR {med:.2f}%** 로, 지수 {bmv:.2f}% 보다 '
                   f'{"낮습니다" if med < bmv else "높습니다"}. 지수를 넘은 칸은 {n_over:,}개'
                   f'({n_over / len(v) * 100:.1f}%)뿐입니다 — 즉 **조건을 임의로 설정하면 대개 지수를 하회**합니다.')

    # ② 과적합 지표 — 단계가 깊어질수록 나빠지나
    stages = ((S.get('검증') or {}).get('단계') or {})
    if stages:
        bad = [(k, (v.get('PBO') or {}).get('pbo'), (v.get('DSR') or {}).get('dsr')) for k, v in stages.items()]
        hi = [(k, p) for k, p, _d in bad if p is not None and float(p) >= 0.5]
        lo = [(k, d) for k, _p, d in bad if d is not None and float(d) < 0.5]
        if hi:
            out.append('**과적합 경보** — ' + ' · '.join(f'{k} PBO {float(p):.2f}' for k, p in hi) +
                       '. PBO 가 0.5 를 넘으면 "안에서 1등이던 칸이 밖에서는 절반 이하"라는 뜻이라 '
                       '**그 단계의 1등은 그대로 믿을 수 없습니다.**')
        if lo:
            out.append('**판단 보류** — ' + ' · '.join(f'{k} DSR {float(d):.2f}' for k, d in lo) +
                       '. 시도 수를 감안하면 그 단계의 최량 전략이 진짜 실력이라고 말할 수 없습니다(증거 부족).')
        slopes = [(k, (v.get('PBO') or {}).get('is_oos_slope')) for k, v in stages.items()]
        neg = [k for k, sl in slopes if sl is not None and float(sl) < 0]
        if len(neg) == len([1 for _k, sl in slopes if sl is not None]) and neg:
            out.append(f'**안에서 좋던 칸이 밖에서 더 나빴습니다** — IS→OOS 기울기가 {len(neg)}개 단계 '
                       '**전부 음수**입니다. 순위가 뒤집힌다는 뜻이라, 상위 칸을 그대로 쓰는 방식 자체가 위험합니다.')

    # ③ 정밀 격자에서 패턴이 뚜렷한 팩터 (단조 + 폭이 큰 것만)
    EX = _ex()
    good, dist, nf = [], collections.Counter(), 0
    if EX is not None and (F or {}).get('have'):
        for _g, f in list(getattr(EX, 'FIELDS', [])):
            for m in ('KR', 'US'):
                b = _qbins(D, F, f, m, 10)
                if len(b) < 8:
                    continue
                nf += 1
                pt = _pattern([x['CAGR'] for x in b])
                dist[pt['패턴']] += 1
                if pt['패턴'].startswith('단조') and (pt['폭(%p)'] or 0) >= 3:
                    good.append((f, m, pt))
    if good:
        txt = ' · '.join(f'{_fname(f)}({MK[m]}, {pt["패턴"]}, 폭 {pt["폭(%p)"]}%p)' for f, m, pt in good[:6])
        out.append(f'**10분위에서 계단이 한 방향인 팩터** — {txt}'
                   f'{f" 외 {len(good) - 6}건" if len(good) > 6 else ""}. '
                   '단조라는 것은 **단일 구간 선택이 아니라 방향성이 있다**는 뜻이라 그나마 덜 위태롭습니다 — '
                   '다만 이것도 탐색적 묘사이지 통계적 유의성 판정이 아닙니다.')
    elif nf:
        dtxt = ' · '.join(f'{k} {v}건' for k, v in dist.most_common())
        out.append(f'**판단 보류 — 10분위로 잘게 쪼갰더니 계단이 한 방향인 팩터가 {nf}건 중 0건**입니다({dtxt}). '
                   '어느 팩터도 "값이 클수록(작을수록) 낫다"고 단정할 근거가 없습니다. '
                   '가장 흔한 「역U자형」은 **가운데 구간의 성과가 높고 양 끝이 낮다**는 모양인데, '
                   '이것은 팩터의 힘이라기보다 **양 극단에 이상한 종목이 모인다**는 뜻일 수 있습니다 '
                   '(예: 극단적 저PER = 일회성 이익, 극단적 고PER = 적자 직전). '
                   '5분위에서 "한 방향"으로 보이던 팩터도 10·20분위에서는 그렇지 않습니다.')

    # ④ 아직 안 돈 것 — 없는 걸 있다고 하지 않는다
    n3 = int((T['stage'] == 3).sum()) if len(T) else 0
    if not n3:
        out.append('**3단계(이산 필터)는 아직 실행 전**입니다 — 「신고가 경신」 같은 예/아니오 조건의 성적은 '
                   '**확인 불가**입니다. 추정해서 채우지 않았습니다.')
    if (F or {}).get('have'):
        fs = (F.get('fsum') or {}).get('진행') or {}
        fl = sum(int((v or {}).get('남은칸') or 0) for v in fs.values() if isinstance(v, dict))
        if fl:
            out.append(f'**정밀 격자(10·20분위·절대값·상하한)는 진행 중**입니다 — 남은 칸 {fl:,}개. '
                       '아직 안 돈 칸은 화면에 「미실행」로 적혀 있습니다.')
    return out


def _findings_block(D: dict, F: dict, min_sell: int, cols: int = 2):
    """🔎 지금까지 읽어낸 것 — **보고 카드**로 (2026-12-21 차니 "줄줄이 나열한 설명은 지양하고,
    차라리 보고용 이미지카드를 형성할 것"). 문장은 그대로, 생김새만 바꾼다 —
    ⚠️ 문구를 줄이려고 한계·보류를 빼지 않는다(그게 이 화면의 값이다)."""
    f = _findings(D, F, min_sell)
    if not f:
        return
    st.markdown('#### 🔎 지금까지 읽어낸 것 (전체 기간)')
    cs = st.columns(cols)
    for i, x in enumerate(f):
        head, _, body = x.partition(' — ')
        if head.count('**') % 2:                 # 굵게 표시 안에서 갈라지면 '**' 가 그대로 보였다(2026-12-23)
            head, body = head + '**', body.replace('**', '', 1)
        with cs[i % cols].container(border=True):
            st.markdown(head if body else x)
            if body:
                st.caption(body)
    st.caption('이 카드들은 **매번 장부에서 다시 계산**합니다(사람이 적어 둔 결론이 아닙니다). '
               '전부 과거 성적이고, 개별 종목에 대한 매수·매도 권유가 아닙니다.')


# ── 구역 2. 시장별 집계 ─────────────────────────────────────────────
def _md(x) -> str:
    """마크다운 목록에 값을 그대로 넣을 때 쓴다.

    `2017~21 vs 22~26` 의 물결 두 개가 ``~~취소선~~`` 으로 렌더돼 글자에 줄이 그어졌다
    (2026-12-16 실측, 검증 방법 목록). 굵게(``**``)는 일부러 쓰는 곳이 있어 그대로 둔다.
    """
    return str(x).replace('~', '\\~')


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
    st.markdown('팩터 22개의 모든 구간, 팩터 2개의 모든 조합, 그중 지수보다 수익이 높은 조합에 팩터를 더한 3개 이상의 조합, 신호와 운용 규칙을 바꾼 조합을 과거 주가로 측정했습니다. '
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
    opt = [_mn(x['m']) for x in X if x['m'] == 'KR' and 'KR' not in real]
    st.caption('수익률은 연평균, 낙폭은 고점 대비 최대 하락폭입니다. 우수 = 수익률이 지수보다 높고 낙폭도 얕은 전략 · 종목 조건 없이 = 팩터와 신호를 고르지 않고 목록에 적힌 운용 규칙(10종목, 고점 -20% 매도 등)만 쓴 성적. '
               + '자료가 늦게 시작하는 팩터를 쓴 전략(한국 ROE·부채비율 2016년, 순이익 증가율 2009년 등)은 그해부터 계산해 **같은 기간의 지수**와 비교합니다. '
               + ('한국은 하한가에 잠긴 주식을 팔지 못하는 조건까지 반영했습니다. ' if 'KR' in real and 'KR' in mkts else '')
               + (f"{' · '.join(opt)}은 손절가에 바로 팔린 것으로 계산해 실제보다 높게 나올 수 있습니다. " if opt else '')
               + ('미국은 매출 자료를 고치기 전 결과라 매출을 쓰는 전략(매출 YoY·QoQ, PSR, 영업이익률)의 성적이 바뀔 수 있습니다. ' if 'US' in mkts and 'US' not in real else '')
               + ('미국은 주중에 손절가를 건너뛰어 급락한 경우도 손절가에 팔린 것으로 계산해 실제보다 높게 나올 수 있습니다. ' if 'US' in mkts and 'US' in real else '')
               + '과거 성적이며 앞으로의 수익을 보장하지 않습니다.')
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
    """팩터 1개(1b) 또는 2개(2a)만 조건으로 쓴 칸 — 운용 규칙은 전부 기본값. 돌려주는 열 = i(, j), CAGR, MDD, 매도."""
    t = T[(T['market'] == market) & (T['tag'] == ('1b' if len(fs) == 1 else '2a'))] if not sig else T[(T['market'] == market) & (T['tag'] == '3') & T['uid'].str.endswith('~' + sig)]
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
    st.caption(f'두 팩터만 조건으로 쓰고 운용 규칙은 모든 칸에 똑같이 적용한 성적입니다(최대 10종목, RS 높은 순, 고점 -20% 매도, RS 70 미만 매도, 지수 5주선 위에서만 매수). 같은 색의 짙은 칸이 **여러 개 붙어 있는 자리**가 경향이고, 홀로 짙은 칸은 우연일 수 있습니다. '
               f'빈칸은 매도 {min_sell}건 미만이거나 측정하지 않은 조합입니다.')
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


def _falls(v: pd.Series) -> pd.DataFrame:
    """자산(주 단위)이 고점 아래로 내려갔다가 그 고점을 되찾기까지를 한 줄씩. 깊은 순. 회복 = 빈칸이면 아직 되찾지 못했다."""
    d, r, i, n = (v / v.cummax() - 1).to_numpy() * 100, [], 0, len(v)
    while i < n:
        if d[i] >= 0:
            i += 1
            continue
        j = i
        while j < n and d[j] < 0:
            j += 1
        lo = i + int(d[i:j].argmin())
        r.append({'고점': v.index[i - 1], '저점': v.index[lo], '회복': v.index[j] if j < n else pd.NaT, '낙폭(%)': d[lo], '고점→저점(주)': lo - i + 1, '저점→회복(주)': j - lo if j < n else None, '고점→회복(주)': j - i + 1 if j < n else None, '지금까지(주)': n - i})
        i = j
    return pd.DataFrame(r, columns=['고점', '저점', '회복', '낙폭(%)', '고점→저점(주)', '저점→회복(주)', '고점→회복(주)', '지금까지(주)']).sort_values('낙폭(%)', kind='stable').reset_index(drop=True)


_DIP = ('#2563EB', '#DC2626', '#059669', '#D97706', '#7C3AED', '#DB2777', '#0891B2', '#65A30D', '#EA580C', '#4F46E5', '#0D9488', '#A16207')          # 종목 분석의 사이클 비교와 같은 색 순서
_LAY = ('지수 하락률', '현금 비중', '1위 종목 비중')


def _weights(H, idx) -> pd.DataFrame:
    """주마다의 현금 비중과 비중 1위 종목(%). 아무것도 들고 있지 않은 주는 현금 100."""
    h = H.assign(비중=H['비중'].astype(float))
    top = h.loc[h.groupby('주')['비중'].idxmax()].set_index('주')
    return pd.DataFrame({'현금': (100 - h.groupby('주')['비중'].sum()).clip(0, 100).reindex(idx).fillna(100.), '1위': top['비중'].reindex(idx).fillna(0.), '이름': top['종목'].astype(str).reindex(idx).fillna('보유 없음')})


def _dip_view(fig, t, key: str, tsrc, H=None):
    """자산 그래프 아래 = 낙폭과 고점 회복 기간(2027-01-02 차니 "종목 분석의 MDD·고점 회복 기능을 자산 그래프 아래에").
    같은 날 둘째 요청: 지수 하락률·현금 비중·1위 종목 비중을 버튼으로 겹치고, 종목 분석의 상승·하락 사이클(구간 판정 기준, 기간 추이·구간 비교)을 넣는다."""
    import cycle_compare as C
    v = {x.name.rsplit(' ', 1)[0]: pd.Series(x.y, index=pd.DatetimeIndex(x.x), dtype=float) for x in fig.data}
    e, b = v['이 전략'], v.get('지수')
    D = _falls(e)
    if not len(D):
        return
    wk = lambda n: f'{n:,.0f}주' + (f'({n / 52.18:.1f}년)' if n >= 52 else '')
    dd, top, done = (e / e.cummax() - 1) * 100, D.iloc[0], D[D['회복'].notna()]
    now = D[D['회복'].isna()]
    txt = [f"최대 낙폭 **{top['낙폭(%)']:.1f}%** ({top['고점']:%Y-%m-%d} → {top['저점']:%Y-%m-%d}), " + (f"고점 회복까지 **{wk(top['고점→회복(주)'])}**" if pd.notna(top['회복']) else '아직 회복하지 못함')]
    if len(done):
        x = done.loc[done['고점→회복(주)'].astype(float).idxmax()]
        txt.append(f"가장 오래 걸린 회복 **{wk(x['고점→회복(주)'])}** ({x['고점']:%Y-%m-%d} → {x['회복']:%Y-%m-%d})")
    txt.append(f"현재 고점 대비 **{dd.iloc[-1]:.1f}%**, {wk(now['지금까지(주)'].iloc[0])}째" if len(now) else '현재 **고점**')
    if b is not None:
        txt.append(f'같은 기간 지수 최대 낙폭 {((b / b.cummax() - 1) * 100).min():.1f}%')
    st.markdown('**낙폭과 회복 기간**')
    st.markdown(' · '.join(txt))
    c1, c2, c3 = st.columns([1.5, 1.2, 2], vertical_alignment='bottom', gap='medium')
    x = c1.slider('구간 판정 기준(%)', 10, 80, 30, 5, key=f'{key}_dipx', help='고점에서 이 비율 이상 하락하면 하락 구간, 저점에서 이 비율 이상 상승하면 상승 구간으로 나눕니다.')
    dated = (c2.segmented_control('그림', ['기간 추이', '구간 비교'], default='기간 추이', key=f'{key}_dipv', help='기간 추이는 날짜순, 구간 비교는 모든 구간을 같은 출발점에 맞춰 겹친 그림입니다.') or '기간 추이') == '기간 추이'
    lay = [k for k in _LAY if (k != '지수 하락률' or b is not None) and (k == '지수 하락률' or H is not None and len(H))]
    on = (c3.pills('겹쳐 보기', lay, selection_mode='multi', key=f'{key}_dipo') or []) if dated else []
    segs = [dict(s_, live='진행' in str(r['라벨'])) for r in C.swing_rows(e, float(x)).to_dict('records') if (s_ := C.build_segment(e, r['라벨'], r['시작일'], r['종료일']))]
    span = [e.index[0], e.index[-1]] if dated else [0, max([len(s_['series']) for s_ in segs] + [1])]
    for dirn in ('하락', '상승'):
        sub, up = [s_ for s_ in segs if s_['direction'] == dirn], dirn == '상승'
        past = [s_ for s_ in sub if not s_['live']]
        st.caption(f"{dirn} 구간({'저점 → 고점' if up else '고점 → 저점'}) · 완료 {len(past)}회" + (' · 진행 중 1회' if len(sub) > len(past) else '') + (f" · 중앙 {pd.Series([len(s_['series']) - 1 for s_ in past]).median():,.0f}주, {pd.Series([s_['ret'] for s_ in past]).median():+.1f}%" if past else '')
                   + (' · 세로 = 구간 시작을 100으로 맞춘 로그 눈금' if up else ' · 세로 = ' + ('고점 대비 %' if dated else '구간 시작 대비 %')) + (' · 가로 = 날짜' if dated else ' · 가로 = 경과 주'))
        if not sub and (up or not dated):
            st.caption(f'기준 {x}%에 해당하는 구간이 없습니다.')
            continue
        f = go.Figure()
        if dated and not up:
            f.add_trace(go.Scatter(x=dd.index, y=dd.values, mode='lines', fill='tozeroy', name='이 전략', line=dict(color='rgba(75,85,99,.55)', width=1), fillcolor='rgba(120,120,120,.12)', hovertemplate='이 전략 %{y:.1f}%<extra></extra>'))
            if '지수 하락률' in on:
                f.add_trace(go.Scatter(x=b.index, y=(b / b.cummax() - 1) * 100, mode='lines', name='지수 하락률', line=dict(color='#111827', width=1.3, dash='dot'), hovertemplate='지수 %{y:.1f}%<extra></extra>'))
            if len(on) > ('지수 하락률' in on):
                w = _weights(H, e.index)
                if '현금 비중' in on:
                    f.add_trace(go.Scatter(x=w.index, y=w['현금'], mode='lines', fill='tozeroy', name='현금 비중', line=dict(color='#0891B2', width=1, shape='hv'), fillcolor='rgba(8,145,178,.14)', hovertemplate='현금 %{y:.1f}%<extra></extra>'))
                if '1위 종목 비중' in on:
                    f.add_trace(go.Scatter(x=w.index, y=w['1위'], mode='lines', name='1위 종목 비중', line=dict(color='#B45309', width=1.5, shape='hv'), customdata=w['이름'], hovertemplate='1위 %{customdata} %{y:.1f}%<extra></extra>'))
        for i, s_ in enumerate(sub):
            z = s_['series']
            f.add_trace(go.Scatter(x=s_['dates'] if dated else list(range(len(z))), y=dd.reindex(pd.DatetimeIndex(s_['dates'])).values if dated and not up else 100 + z.values if up else z.values, mode='lines', customdata=z.values,
                                   name=f"{dirn} {i + 1} ({s_['start']}~{'진행 중' if s_['live'] else s_['end']})", line=dict(color='#111827' if s_['live'] else _DIP[i % len(_DIP)], width=3 if s_['live'] else 2),
                                   **(dict(hoverinfo='skip') if dated and not up else dict(hovertemplate=('%{x|%Y-%m-%d}' if dated else '%{x}주째') + ' %{customdata:+.1f}%<extra>' + f'{dirn} {i + 1}</extra>'))))
        if not dated and (mp := C.median_path(past)) is not None and len(mp) > 1:
            f.add_trace(go.Scatter(x=list(range(len(mp))), y=mp.values + (100 if up else 0), mode='lines', name='지난 구간 중앙', customdata=mp.values, line=dict(color='#6B7280', width=3, dash='dot'), hovertemplate='%{x}주째 중앙 %{customdata:+.1f}%<extra></extra>'))
        if dated:
            f.add_vline(x=t, line=dict(color='#111827', width=1.2, dash='dot'))
        y = dict(title=None, ticksuffix='%')
        if up:
            import ui_cycle
            y = ui_cycle._logaxis(100 + min(float(s_['series'].min()) for s_ in sub), 100 + max(float(s_['series'].max()) for s_ in sub))
        f.update_layout(height=300, showlegend=True, margin=dict(l=8, r=8, t=8, b=8), hovermode='x unified' if dated and not up else 'closest', legend=dict(orientation='h', y=-.14, yanchor='top', font=dict(size=11)), yaxis=y, xaxis=dict(range=span, **(dict(hoverformat='%Y-%m-%d') if dated else {})))
        st.plotly_chart(_axfit(f), use_container_width=True, key=f'{key}_dip{"u" if up else ""}')
    tsrc('자산 그래프의 주간 값으로 계산 · 단위 %, 주', asof=str(e.index[-1].date()))
    T = D[['낙폭(%)', '고점→회복(주)', '고점', '저점', '회복', '고점→저점(주)', '저점→회복(주)']].assign(**{c: D[c].dt.strftime('%Y-%m-%d').fillna('진행 중') for c in ('고점', '저점', '회복')})
    st.dataframe(T, hide_index=True, use_container_width=True, height=min(222, 40 + 35 * len(T)), key=f'{key}_dips', column_config={'낙폭(%)': _num('낙폭(%)', '%.1f')})
    st.caption('표는 고점을 되찾기까지를 한 번으로 세어 낙폭이 깊은 순으로 정리한 것입니다. 주 마지막 거래일 종가 기준이므로 주중 낙폭은 더 클 수 있습니다.')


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
    _dip_view(fig, t, key, tsrc, H)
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
        st.caption('미리 측정해 둔 결과에는 이 조합이 없어 아래 산점도와 전략 목록은 표시되지 않습니다. 위의 계산 결과를 보면 됩니다.'
                   + (' 보유 기간을 지정한 전략은 상단 「수시 편입」에서 확인할 수 있습니다.' if '보유 기간' in str(cond) else ''))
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
        if int(nf[0]) >= 3:
            st.caption('팩터 3개부터는 한 단계 앞에서 지수보다 수익률이 높았던 조합에만 하나씩 붙여 측정했습니다. 우수한 전략의 비율을 1개·2개와 그대로 비교할 수 없습니다.')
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
    """팩터를 늘리면 나아지나 — 개수별로 잰 수와 지수를 넘은 비율(2026-12-26). 3개부터는 고른 조합에만 붙여 쟀으므로 비율을 그대로 견주지 못하게 적는다."""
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
    tsrc(SRC_PUB + ' · 모든 전략에 같은 운용 규칙', asof=_asof(D))
    st.dataframe(pd.DataFrame(rows), hide_index=True, filters=False, column_config={'수익률 중앙값(%)': _num('수익률 중앙값(%)', '%.1f'), '비율(%)': _num('비율(%)', '%.1f')})
    st.caption('1개와 2개는 모든 구간의 모든 조합을 측정했습니다. 3개부터는 **한 단계 앞에서 같은 기간의 지수보다 수익률이 높았던 조합 전부**에 나머지 팩터를 하나씩 붙여 측정했습니다. '
               '이미 지수를 넘은 조합에서 출발하므로 3개부터의 비율은 그만큼 높게 나옵니다. 팩터를 늘리면 성적이 오른다는 뜻이 아닙니다. 팩터가 많을수록 과거에만 우연히 맞았을 가능성이 커집니다.')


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


def _on_phone() -> bool:
    try:
        ua = st.context.headers.get('User-Agent', '') or ''
    except Exception:
        return False
    return any(k in ua for k in ('Mobi', 'Android', 'iPhone', 'iPad'))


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
SRC_F = '팩터별 정밀 측정(10·20분위 · 실제 값 구간 · 상한과 하한)'      # research/factor_fine.py
_FF_CACHE: list = []


def _ff_mod():
    """factor_fine 모듈 — uid 문법의 정본. 화면에서 다시 해석하지 않는다(두 곳이 어긋나면 거짓말이 된다)."""
    if _FF_CACHE:
        return _FF_CACHE[0]
    try:
        sp = importlib.util.spec_from_file_location('_ff_ui', os.path.join(ROOT, 'research', 'factor_fine.py'))
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
    except Exception:
        m = None
    _FF_CACHE.append(m)
    return m


@st.cache_data(ttl=600, show_spinner=False)
def _load_fine(key: tuple) -> dict:
    """정밀 격자 장부. 없거나 깨져도 화면이 죽지 않는다 — 빈 틀을 돌려준다."""
    FF = _ff_mod()
    cols = ['uid', 'kind', 'market', 'field', 'bin', 'nb', 'lo', 'hi', 'cap',
            'CAGR', 'MDD', 'Sharpe', '승률', '매도', 'BM_CAGR', '장세_상승', '장세_횡보', '장세_하락', '오류']
    rows, bad = _readl(FINE)
    S: dict = {}
    if os.path.exists(FSUM):
        try:
            S = json.load(open(FSUM, encoding='utf-8'))
        except Exception:
            S = {}
    B: dict = {}
    if os.path.exists(FBINS):
        try:
            B = json.load(open(FBINS, encoding='utf-8'))
        except Exception:
            B = {}
    out = []
    for r in rows:
        m = FF.meta_of(r.get('uid', '')) if FF else {}
        if not m:
            continue
        g = r.get('장세3') or [None, None, None]
        out.append({'uid': r['uid'], 'kind': m.get('kind'), 'market': m.get('market'),
                    'field': m.get('필드'), 'bin': m.get('구간'), 'nb': m.get('구간수'),
                    'lo': m.get('절대하한'), 'hi': m.get('절대상한'), 'cap': m.get('제한'),
                    'CAGR': r.get('CAGR'), 'MDD': r.get('MDD'), 'Sharpe': r.get('Sharpe'),
                    '승률': r.get('승률'), '매도': r.get('매도'), 'BM_CAGR': r.get('BM_CAGR'),
                    '장세_상승': g[0], '장세_횡보': g[1], '장세_하락': g[2], '오류': r.get('오류')})
    F = pd.DataFrame(out, columns=cols) if out else pd.DataFrame({c: pd.Series(dtype='float64') for c in cols})
    return dict(fine=F, fsum=S, fbins=B, bad=bad, have=bool(len(F)))


def _fasof(F: dict) -> str:
    r = ((F or {}).get('fsum') or {}).get('run')
    return str(r) if r else '미상'


def _fsel(F: dict, kind: str, field: str | None = None, market: str | None = None) -> pd.DataFrame:
    d = F['fine']
    if not len(d):
        return d
    k = (d['kind'] == kind) & d['오류'].isna()
    if field is not None:
        k &= (d['field'] == field)
    if market is not None:
        k &= (d['market'] == market)
    return d[k]


# ── 패턴 분류 (PART 8) — 단조 판정 하나로 '안정성'을 말하지 않는다 ───
#   ⚠️ 이것은 **탐색적 묘사**이지 통계적 유의성 판정이 아니다. 화면에도 그렇게 적는다.
PATTERNS = ('단조 증가', '단조 감소', 'U자형', '역U자형', '구간 집중', '평탄', '불규칙', '판정 불가')


def _pattern(vals: list, min_n: int = 4) -> dict:
    """구간별 성적 곡선 → 패턴 이름과 **정량 지표**.

    지표
      폭(range)      최고−최저 (%p) — 구간을 바꿔서 얻을 수 있는 최대 차이
      이웃차(평균)    |인접 구간 차이| 의 평균 — 클수록 들쭉날쭉(한 칸 옆에서 성적이 뒤집힌다)
      방향일치(%)     인접 차이의 부호가 다수 방향과 같은 비율 — 100% 면 완전 단조
      꼭지 집중도     (최고 − 나머지 중앙) ÷ 폭 — 1에 가까우면 **한 칸만 솟은 것**(과적합 위험)
    판정 기준(고정)
      표본 < min_n                      → 판정 불가
      폭 < 2%p                          → 평탄
      방향일치 100%                      → 단조 증가/감소
      꼭지 집중도 ≥ 0.6 이고 꼭지가 양끝이 아님 → 구간 집중
      가운데가 양끝보다 낮다/높다(1%p↑)   → U자형 / 역U자형
      그 밖                              → 불규칙
    """
    v = [float(x) for x in vals if x is not None and np.isfinite(float(x))]
    n = len(v)
    out = {'패턴': '판정 불가', '표본': n, '폭(%p)': None, '이웃차(%p)': None,
           '방향일치(%)': None, '꼭지 집중도': None}
    if n < min_n:
        return out
    a = np.asarray(v, float)
    d = np.diff(a)
    rng = float(a.max() - a.min())
    nbr = float(np.abs(d).mean())
    up = int((d > 0).sum())
    agree = max(up, len(d) - up) / len(d) * 100
    top = int(np.argmax(a))
    rest = np.delete(a, top)
    peak = float((a[top] - np.median(rest)) / rng) if rng > 0 else 0.0
    out.update({'폭(%p)': round(rng, 2), '이웃차(%p)': round(nbr, 2),
                '방향일치(%)': round(agree, 0), '꼭지 집중도': round(peak, 2)})
    if rng < 2.0:
        out['패턴'] = '평탄'
    elif agree >= 99.9:
        out['패턴'] = '단조 증가' if up == len(d) else '단조 감소'
    elif peak >= 0.6 and 0 < top < n - 1:
        out['패턴'] = '구간 집중'
    else:
        mid = float(np.mean(a[n // 4: max(n // 4 + 1, n - n // 4)]))
        ends = float((a[0] + a[-1]) / 2)
        if mid < ends - 1.0:
            out['패턴'] = 'U자형'
        elif mid > ends + 1.0:
            out['패턴'] = '역U자형'
        else:
            out['패턴'] = '불규칙'
    return out


def _why(what: str, how: str, result: str, read: str, limit: str):
    """분석 구역마다 다섯 가지를 같은 자리에 적는다 — 무엇을/어떤 조건으로/결과/해석/한계."""
    with st.expander('이 분석은 무엇인가 · 어떻게 읽나 · 한계는', expanded=False):
        st.markdown(f'- **무엇을 분석하나** — {what}\n'
                    f'- **어떤 조건으로 실험했나** — {how}\n'
                    f'- **결과가 무엇인가** — {result}\n'
                    f'- **어떻게 해석하나** — {read}\n'
                    f'- **한계** — {limit}')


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
    lab = {}                                     # 칸 이름은 그 칸을 잰 판(p2·p3)의 눈금에서 — 2026-12-23
    for _, r in s.iterrows():
        k, _, c = str(r['uid']).split('|')[-1].rpartition(':')
        if k != key or not c.isdigit():
            continue
        lab = lab or _band_labels(key, nb, str(r['uid']).split('|')[0])
        out.append({'bin': int(c), '구간': lab.get(int(c)) or _cond_txt(c, nb),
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
    tail = f"최상위 구간은 **{best['구간']} CAGR {float(best['CAGR']):.1f}%**(매도 {int(best['매도']):,}건)"
    if bm is not None and np.isfinite(float(bm)):
        n_over = sum(1 for r in v if float(r['CAGR']) > float(bm))
        tail += (f' — 그래도 **지수 {float(bm):.1f}% 아래**입니다. 어느 구간도 지수를 넘지 못했습니다.'
                 if not n_over else
                 f' — 지수 {float(bm):.1f}% 를 넘은 구간은 {len(v)}개 중 {n_over}개입니다.')
    return f'**{mkt_txt}** — {desc}. {tail}'


# ── 정밀 격자 읽기 도구 — 분위 띠 · 절대값 · 한쪽 제한 ───────────────
def _ffacts(F: dict, market: str) -> dict:
    """fine_bins.json 의 그 시장 몫 — 구간별 실제 팩터 값 범위·주당 종목 수(백테스트 아님, 패널 집계)."""
    return ((F or {}).get('fbins') or {}).get(market) or {}


def _qbins(D: dict, F: dict, field: str, market: str, nb: int) -> list[dict]:
    """분위 띠 성적 — 5분위는 **기존 장부**(p2 1b), 10·20분위는 **정밀 격자**(f1).

    5분위를 쪼개서 10·20분위인 척하지 않는다 — 칸마다 따로 돌린 백테스트다(research/factor_fine.py).
    """
    out = []
    if nb == 5:
        d = _fx_rows(D, field)
        # 2026-12-23 — p3 는 팩터마다 칸 수가 다른데(PER 22칸 …) 전부 5칸으로 보고 ×20 을 해 '140~160%' 가 나왔다.
        for r in _bins_of(d, field, market, 5):
            out.append({'구간': r['bin'], '이름': r['구간'],
                        'CAGR': r['CAGR'], 'MDD': r['MDD'], 'Sharpe': None, '승률': None,
                        '매도': r['매도'], 'BM': None, '출처': 'p2'})
        s = d[(d['tag'] == '1b') & (d['market'] == market)] if len(d) else d
        for r in out:
            hit = s[s['uid'].str.endswith(f":{r['구간']}")] if len(s) else s
            if len(hit):
                h = hit.iloc[0]
                r['Sharpe'] = float(h['Sharpe']) if np.isfinite(h['Sharpe']) else None
                r['승률'] = float(h['승률']) if np.isfinite(h['승률']) else None
                r['BM'] = float(h['BM_CAGR']) if np.isfinite(h['BM_CAGR']) else None
        return out
    d = _fsel(F, f'q{nb}', field, market)
    if not len(d):
        return out
    for _, r in d.sort_values('bin').iterrows():
        if r['bin'] is None or not np.isfinite(float(r['bin'])):
            continue
        i = int(r['bin'])
        out.append({'구간': i, '이름': f'{int(i / nb * 100)}~{int((i + 1) / nb * 100)}%',
                    'CAGR': r['CAGR'], 'MDD': r['MDD'], 'Sharpe': r['Sharpe'], '승률': r['승률'],
                    '매도': r['매도'], 'BM': r['BM_CAGR'], '출처': 'f1'})
    return out


def _abs_rows(F: dict, field: str, market: str) -> list[dict]:
    """절대값 구간 — 경계는 [이상, 미만) 반열림(중복·누락 없음)."""
    out = []
    for _, r in _fsel(F, 'abs', field, market).iterrows():
        lo = None if r['lo'] is None or not np.isfinite(float(r['lo'])) else float(r['lo'])
        hi = None if r['hi'] is None or not np.isfinite(float(r['hi'])) else float(r['hi'])
        nm = (f'{_fmt(lo, 0)} 이상' if hi is None else
              (f'{_fmt(hi, 0)} 미만' if lo is None else f'{_fmt(lo, 0)}~{_fmt(hi, 0)}'))
        out.append({'구간': nm, 'lo': lo, 'hi': hi, 'CAGR': r['CAGR'], 'MDD': r['MDD'],
                    'Sharpe': r['Sharpe'], '승률': r['승률'], '매도': r['매도'], 'BM': r['BM_CAGR']})
    return sorted(out, key=lambda x: (x['lo'] if x['lo'] is not None else -1e18))


def _cap_rows(F: dict, field: str, market: str) -> tuple[list[dict], str]:
    """한쪽 제한 곡선 — 'X 이하'(cap) 또는 'X 이상'(flr). 팩터마다 뜻이 있는 쪽만 돈다."""
    for kind, op in (('cap', '이하'), ('flr', '이상')):
        d = _fsel(F, kind, field, market)
        if not len(d):
            continue
        out = [{'제한': (None if r['cap'] is None or not np.isfinite(float(r['cap'])) else float(r['cap'])),
                'CAGR': r['CAGR'], 'MDD': r['MDD'], 'Sharpe': r['Sharpe'], '승률': r['승률'],
                '매도': r['매도'], 'BM': r['BM_CAGR']} for _, r in d.iterrows()]
        lim = sorted([x for x in out if x['제한'] is not None], key=lambda x: x['제한'])
        return lim + [x for x in out if x['제한'] is None], op
    return [], ''


def _nocond(F: dict, market: str):
    """**조건을 하나도 걸지 않은** 칸의 CAGR — 이 연구의 진짜 출발점이다.

    ⚠️ 자리표(출발 규칙)와 다르다. 전수 탐색의 모든 칸은 출발 규칙의 **매매 방식**(진입 타이밍·청산·
    포트폴리오 규칙·시총 하한)만 남기고 **출발 규칙의 종목 선정 조건은 빼고** 거기에 조건 하나를 얹는다.
    그래서 한 칸의 성적은 출발 규칙(KR 18.0%)가 아니라 이 값(KR −9.2%, 2026-12-18 실측)과 견줘야 뜻이 산다.
    `cap|{f}<=` / `flr|{f}>=` (제한 없음) 칸이 전부 같은 값이라 아무거나 쓴다(실측 확인).
    """
    d = F['fine'] if F else None
    if d is None or not len(d):
        return None
    k = d['kind'].isin(['cap', 'flr']) & (d['market'] == market) & d['cap'].isna() & d['오류'].isna()
    v = d[k]['CAGR'].dropna()
    return round(float(v.iloc[0]), 2) if len(v) else None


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


def _refs(fig, D: dict, F: dict, mkts: list, base: dict, show_nocond: bool = True):
    """모든 분석 그래프에 **같은 기준선**을 같은 모양으로 — 지수(점선) · 조건 없음(긴 점선).

    기준선을 탭마다 다르게 그리면 눈금이 달라 보이지 않는 비교가 생긴다.
    """
    for m in mkts:
        bm = base.get(m, {}).get('BM_CAGR')
        if bm is not None and np.isfinite(float(bm)):
            fig.add_hline(y=float(bm), line=dict(color=COL[m], width=1, dash='dot'),
                          annotation_text=f'{MK[m]} 지수 {float(bm):.1f}%',
                          annotation_position='top left' if m == 'KR' else 'top right',
                          annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color=COL[m])))
        nc = _nocond(F, m) if show_nocond else None
        if nc is not None:
            # shape.Line 에는 opacity 가 없다 — 선 자체의 opacity 인자를 쓴다(plotly 5.24 실측)
            fig.add_hline(y=nc, line=dict(color=COL[m], width=1, dash='longdash'), opacity=0.5,
                          annotation_text=f'{MK[m]} 조건 없음 {nc:.1f}%',
                          annotation_position='bottom left' if m == 'KR' else 'bottom right',
                          annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color=COL[m])))


def _ref_caption(D: dict, F: dict, mkts: list, base: dict) -> str:
    """기준선 두 개 + 자리표를 한 줄로 — 숫자를 어디에 견줘야 하는지 늘 같은 자리에 적는다."""
    bits = []
    for m in mkts:
        b = base.get(m, {})
        nc = _nocond(F, m)
        bits.append(f'**{MK[m]}** 지수 {_fmt(b.get("BM_CAGR"), 1)}% · 조건 없음 {_fmt(nc, 1)}% · '
                    f'출발 규칙 {_fmt(b.get("CAGR"), 1)}%')
    return ('견주는 기준 세 가지 — ' + ' / '.join(bits) + '. '
            '**이 화면의 모든 칸은 「조건 없음」에서 출발합니다** — 출발 규칙의 매매 방식(진입·청산·포트폴리오·시총 하한)만 '
            '남기고 출발 규칙의 종목 선정 조건은 뺀 뒤, 그 자리에 이 조건 하나만 얹은 것입니다. '
            '그래서 한 칸의 성적을 **출발 규칙과 직접 비교하면 안 됩니다**(출발 규칙은 조건이 여러 개입니다).')


def _best(xs: list, k: str = 'CAGR'):
    return max([x for x in xs if x.get(k) is not None and np.isfinite(float(x[k]))],
               key=lambda x: float(x[k]), default=None)


def _overview(D: dict, F: dict, mkts: list, min_sell: int, tsrc, nb: int, fields: list, thin: dict):
    """① 22개 팩터 한눈에 — 고르기 전에 전체를 훑는다. 팩터마다 격자가 같아 비교가 성립한다."""
    base = {m: _baseline(D, m) for m in mkts}
    rows = []
    for g, f in fields:
        d = _fx_rows(D, f)
        for m in mkts:
            bm = _index_of(D, m, [f]).get('BM_CAGR')
            bmv = float(bm) if bm is not None and np.isfinite(float(bm)) else None
            b5 = _qbins(D, F, f, m, 5)
            b10 = _qbins(D, F, f, m, 10)
            b20 = _qbins(D, F, f, m, 20)
            cuts = _cuts_of(d, f, m)
            ab = _abs_rows(F, f, m)
            pat = _pattern([x['CAGR'] for x in (b10 or b5)])
            bb5, bb10, bb20, bc, ba = _best(b5), _best(b10), _best(b20), _best(cuts), _best(ab)
            cm = _valid(d[(d['market'] == m) & (d['stage'] == 2)], min_sell) if len(d) else d
            med = round(float(cm['CAGR'].median()), 2) if len(cm) else None
            over = int((cm['CAGR'] > _bm(cm, D, m)[0]).sum()) if len(cm) and bmv is not None else None
            side, _step = _shape(_bins_of(d, f, m, nb))
            rows.append({
                '시장': MK.get(m, m), '팩터': _fname(f), '분류': g,
                '유리한 쪽': side, '패턴': pat['패턴'],
                '기본 칸 최고': bb5['이름'] if bb5 else '-',
                '기본 칸 CAGR(%)': round(float(bb5['CAGR']), 2) if bb5 else None,
                '10분위 최고': bb10['이름'] if bb10 else '미실행',
                '10분위 CAGR(%)': round(float(bb10['CAGR']), 2) if bb10 else None,
                '20분위 최고': bb20['이름'] if bb20 else '미실행',
                '20분위 CAGR(%)': round(float(bb20['CAGR']), 2) if bb20 else None,
                '최고 상대임계': bc['이름'] if bc else '-',
                '상대임계 CAGR(%)': round(float(bc['CAGR']), 2) if bc else None,
                '최고 절대구간': ba['구간'] if ba else '미실행',
                '절대구간 CAGR(%)': round(float(ba['CAGR']), 2) if ba else None,
                '2단계 조합 중앙 CAGR(%)': med,
                '지수 CAGR(%)': round(bmv, 2) if bmv is not None else None,
                '조건 없음 CAGR(%)': _nocond(F, m),
                '지수 넘은 조합(개수)': over,
                '2단계 조합 칸(개수)': int(len(cm)),
                '꼭지 집중도': pat['꼭지 집중도'],
                '이웃차(%p)': pat['이웃차(%p)'],
                '커버리지 주의': thin.get(f, ''),
            })
    if not rows:
        st.caption('장부에 1단계 칸이 아직 없습니다(확인 불가).')
        return
    tsrc(SRC + ' + ' + SRC_F + f' · 유효 = 매도 {min_sell}건 이상 · 단위 %/%p/개', asof=_asof(D))
    df = pd.DataFrame(rows)
    st.caption(_ref_caption(D, F, mkts, base))
    st.dataframe(df, hide_index=True,
                 column_config={c: _num(c) for c in df.columns if c.endswith('(%)') or c.endswith('(%p)')})
    _why('22개 팩터를 **같은 격자**로 돌린 결과를 한 줄씩 늘어놓은 것입니다. 팩터끼리 그대로 비교됩니다.',
         f'출발 규칙의 **매매 방식**(진입·청산·포트폴리오·시총 하한)만 남기고 출발 규칙의 종목 선정 조건은 뺀 뒤, '
         f'그 자리에 **그 팩터 조건 하나만** 얹어 전 구간을 돌렸습니다 — 그래서 비교 기준은 출발 규칙이 아니라 '
         f'「조건 없음」입니다. 분위는 그 주 유니버스 안에서 매깁니다(시장·시간에 중립). '
         f'유효 = 매도 {min_sell}건 이상.',
         '팩터마다 가장 좋았던 분위 구간(5·10·20분위)·상대 임계·절대값 구간과, 2단계 조합의 중앙값입니다.',
         '**패턴**이 「단조」면 그 팩터가 성적과 관계가 있다는 뜻이고, 「구간 집중」·「불규칙」이면 단일 구간이 상위에 올라도 '
         '우연일 수 있습니다. **꼭지 집중도**가 1에 가까우면 한 칸만 솟은 것입니다. '
         '각 행의 **지수 CAGR** 과 반드시 대조해야 합니다 — 지수를 하회하면 최댓값이라도 의미가 없습니다.',
         '여기 「최고」는 **수천 칸 중 가장 높았던 한 칸**이라 운이 섞여 있습니다. 통계적 검증이 아닙니다 — '
         '🔎 해석과 신뢰도 점검의 PBO·DSR 을 병행 확인해야 합니다. 「미실행」은 그 격자를 아직 안 돌렸다는 뜻입니다(추정하지 않습니다).')


# ── 구역 4½-②. 고른 팩터 하나 파보기 — 분석 종류마다 탭을 나눈다 ─────
#   ⚠️ 종류가 다른 분석을 한 그래프에 섞지 않는다(모집단이 다르다):
#   분위 = '유니버스 안 상대 순위' · 절대값 = '실제 숫자' · 상대 임계 = '몇 % 를 살까' · 제한 = '한쪽만 걸러내기'.
def _f_summary(D, F, key, nm, mkts, base, min_sell, thin, tsrc):
    """📌 요약 — 이 팩터 한 장 정리."""
    rows = []
    for m in mkts:
        b5, b10, b20 = (_qbins(D, F, key, m, n) for n in (5, 10, 20))
        ab = _abs_rows(F, key, m)
        caps, op = _cap_rows(F, key, m)
        bm = base.get(m, {}).get('BM_CAGR')
        bmv = float(bm) if bm is not None and np.isfinite(float(bm)) else None
        p5, p10, p20 = (_pattern([x['CAGR'] for x in b]) for b in (b5, b10, b20))
        fx = (_ffacts(F, m).get('팩터') or {}).get(key) or {}
        rows.append({'시장': MK[m],
                     '커버리지(%)': fx.get('커버리지(%)'),
                     '5분위 패턴': p5['패턴'], '10분위 패턴': p10['패턴'], '20분위 패턴': p20['패턴'],
                     '폭(%p)': p10['폭(%p)'], '이웃차(%p)': p10['이웃차(%p)'],
                     '꼭지 집중도': p10['꼭지 집중도'],
                     '지수 CAGR(%)': round(bmv, 2) if bmv is not None else None,
                     '조건 없음 CAGR(%)': _nocond(F, m),
                     '10분위 최고 CAGR(%)': round(float(_best(b10)['CAGR']), 2) if _best(b10) else None,
                     '절대구간 최고 CAGR(%)': round(float(_best(ab)['CAGR']), 2) if _best(ab) else None,
                     '제한 곡선 칸(개수)': len(caps)})
    if rows:
        rdf = pd.DataFrame(rows)
        tsrc(SRC + ' + ' + SRC_F + ' · 10분위 기준 패턴 · 단위 %/%p/개', asof=_asof(D))
        st.dataframe(rdf, hide_index=True, filters=False,
                     column_config={c: _num(c) for c in rdf.columns
                                    if c.endswith('(%)') or c.endswith('(%p)') or c == '꼭지 집중도'})
    st.caption(_ref_caption(D, F, mkts, base))
    for m in mkts:
        st.markdown('- ' + _read_bins(_bins_of(_fx_rows(D, key), key, m, 5),
                                      base.get(m, {}).get('BM_CAGR'), nm, MK[m]))
    if thin.get(key):
        st.warning(f'⚠️ **{nm} 는 값이 있는 기간·종목이 얇습니다** — {thin[key]}. '
                   f'아래 숫자는 그 조건이 아니라 **그 기간·그 종목**을 고른 결과일 수 있습니다.')
    _why(f'{nm} 하나에 대해 지금까지 돌린 모든 실험을 한 장으로 줄인 것입니다.',
         '분위(5·10·20) · 상대 임계 · 절대값 구간 · 한쪽 제한을 각각 **따로** 백테스트했습니다. '
         '어느 칸이든 출발 규칙의 종목 선정 조건은 빼고 이 조건 하나만 얹은 것이라, 비교 기준은 「조건 없음」입니다. '
         '커버리지는 그 팩터 값이 있는 유니버스 칸의 비율입니다(백테스트가 아니라 패널 집계).',
         '시장마다 패턴·폭·최고 성적과 지수를 나란히 적었습니다.',
         '**폭**이 작으면 구간을 어떻게 나누어도 성과가 유사하다는 의미입니다(해당 팩터로는 선별 효과가 없습니다). '
         '**이웃차**가 크면 한 칸 옆에서 성적이 뒤집힙니다 — 그런 규칙은 실전에서 재현되지 않습니다.',
         '패턴 분류는 **탐색적 묘사**이지 통계적 유의성 판정이 아닙니다. '
         '표본이 얇은 구간이 포함될 수 있으므로 구간별 매도 건수를 병행 확인합니다.')


def _f_quantile(D, F, key, nm, mkts, base, tsrc):
    """📊 분위수 — 5·10·20 해상도 전환. 유니버스 안 **상대 순위**로 자른다."""
    c = st.columns([1.4, 2.0])
    nb = c[0].segmented_control('분위 해상도', [5, 10, 20], default=10, key='exh_fnb',
                                format_func=lambda v: f'{v}분위',
                                help='5분위는 기존 장부(p2), 10·20분위는 정밀 격자(f1)에서 **칸마다 따로 돌린** 결과입니다.') or 10
    met = c[1].segmented_control('지표', ['CAGR(%)', 'MDD(%)', 'Sharpe'], default='CAGR(%)',
                                 key='exh_fmet') or 'CAGR(%)'
    mkey = {'CAGR(%)': 'CAGR', 'MDD(%)': 'MDD', 'Sharpe': 'Sharpe'}[met]
    nb = int(nb)
    rows_by_m = {m: _qbins(D, F, key, m, nb) for m in mkts}
    if not any(rows_by_m.values()):
        st.info(f'**{nm} 의 {nb}분위 칸이 아직 없습니다**(확인 불가) — `research/factor_fine.py` 가 '
                f'그 칸까지 돌면 채워집니다. 5분위를 쪼개 만들지 않습니다.')
        return
    fig = go.Figure()
    for m in mkts:
        r = [x for x in rows_by_m[m] if x.get(mkey) is not None and np.isfinite(float(x[mkey]))]
        if not r:
            continue
        fig.add_trace(go.Bar(x=[x['이름'] for x in r], y=[x[mkey] for x in r], name=MK[m],
                             marker_color=COL[m], opacity=0.85,
                             customdata=[[x['매도']] for x in r],
                             hovertemplate='%{x}<br>' + met + ' %{y:.2f}<br>매도 %{customdata[0]:,.0f}건<extra></extra>'))
    if mkey == 'CAGR':
        _refs(fig, D, F, mkts, base)
    fig.update_layout(height=360, margin=dict(l=8, r=8, t=28, b=8), barmode='group',
                      yaxis=dict(title=met), xaxis=dict(title=f'{nm} 분위 (왼쪽 = 값이 작은 쪽)'),
                      legend=dict(orientation='h', y=1.12))
    st.plotly_chart(_axfit(fig), use_container_width=True)
    st.caption(_ref_caption(D, F, mkts, base))
    pr = [dict({'시장': MK[m]}, **_pattern([x['CAGR'] for x in rows_by_m[m]])) for m in mkts if rows_by_m[m]]
    if pr:
        pdf = pd.DataFrame(pr)
        tsrc((SRC_F if nb != 5 else SRC) + f' · {nb}분위 패턴 · 단위 %p/개',
             asof=_fasof(F) if nb != 5 else _asof(D))
        st.dataframe(pdf, hide_index=True, filters=False,
                     column_config={c2: _num(c2) for c2 in pdf.columns
                                    if c2.endswith('(%p)') or c2.endswith('(%)') or c2 == '꼭지 집중도'})
        st.caption('패턴 분류는 **탐색적 묘사**입니다 — 통계적 유의성 판정이 아닙니다.')
    bt = []
    for m in mkts:
        fk = ((_ffacts(F, m).get('팩터') or {}).get(key) or {}).get(f'q{nb}') or []
        fmap = {int(x['구간']): x for x in fk}
        for r in rows_by_m[m]:
            g = fmap.get(int(r['구간']), {})
            bt.append({'시장': MK[m], '구간': r['이름'],
                       '팩터값 범위': (f"{_fmt(g.get('값 하한(중앙)'), 1)}~{_fmt(g.get('값 상한(중앙)'), 1)}"
                                   if g else '-'),
                       '주당 종목(중앙)': g.get('주당 종목(중앙)'),
                       'CAGR(%)': r['CAGR'], 'MDD(%)': r['MDD'], 'Sharpe': r['Sharpe'],
                       '승률(%)': r['승률'], '매도(건)': r['매도'],
                       '지수대비(%p)': (round(float(r['CAGR']) - float(r['BM']), 2)
                                    if r.get('BM') is not None and r.get('CAGR') is not None
                                    and np.isfinite(float(r['BM'])) and np.isfinite(float(r['CAGR'])) else None)})
    if bt:
        bdf = pd.DataFrame(bt)
        tsrc((SRC_F if nb != 5 else SRC) + f' · {nb}분위 · 팩터값 범위는 주별 중앙값 · 단위 %/%p/건',
             asof=_fasof(F) if nb != 5 else _asof(D))
        st.dataframe(bdf, hide_index=True,
                     column_config={c2: _num(c2) for c2 in bdf.columns
                                    if c2.endswith('(%)') or c2.endswith('(%p)')
                                    or c2 in ('Sharpe', '주당 종목(중앙)')})
        thin_n = [r for r in bt if r['매도(건)'] is not None and np.isfinite(float(r['매도(건)']))
                  and float(r['매도(건)']) < 30]
        if thin_n:
            st.warning(f'⚠️ 매도 30건 미만인 구간이 {len(thin_n)}개 있습니다 — 그 칸의 성적은 우연일 수 있습니다. '
                       '구간을 잘게 나눌수록 한 구간의 종목 수가 줄어 이 일이 잦아집니다.')
    _why(f'{nm} 를 {nb}등분해 **그 구간에 드는 종목만** 샀다면 어땠는지입니다.',
         f'그 주 유니버스 안에서 {nm} 의 분위를 매겨 해당 띠만 남겼습니다. 출발 규칙의 **매매 방식**'
         f'(진입 타이밍·청산·포트폴리오 규칙·시총 하한)은 그대로지만 **출발 규칙의 종목 선정 조건은 뺐습니다** — '
         f'그래서 비교 기준은 출발 규칙이 아니라 「조건 없음」입니다. '
         f'{nb}분위 칸은 5분위를 쪼갠 것이 아니라 **칸마다 따로 백테스트**한 결과입니다.',
         '구간별 CAGR·MDD·Sharpe·승률·매도 건수와, 그 구간의 실제 팩터 값 범위·주당 종목 수입니다.',
         '계단이 한 방향이면 관계가 있다는 뜻입니다. 20분위에서 한 칸만 솟았다면 **해당 구간을 최적 조건으로 해석하지 않습니다** — '
         '구간을 잘게 나눌수록 우연히 높은 칸이 반드시 생깁니다.',
         '구간을 늘리면 **다중검정 문제가 커집니다**(같은 데이터에서 더 많이 고르면 최상위가 우연일 확률이 상승합니다). '
         '이 격자에서 늘어난 시도 수는 「해석과 한계」에 따로 적어 두었습니다.')


def _f_cuts(D, F, key, nm, mkts, base, tsrc):
    """✂️ 상대 임계 — '매주 상위·하위 몇 % 를 살 것인가'."""
    fig2, any_cut, tbl = go.Figure(), False, []
    for m in mkts:
        cs = _cuts_of(_fx_rows(D, key), key, m)
        for side, dash in (('하위(값이 작은 쪽)', 'solid'), ('상위(값이 큰 쪽)', 'dash')):
            xs = [c for c in cs if c['쪽'] == side]
            if not xs:
                continue
            any_cut = True
            fig2.add_trace(go.Scatter(x=[c['x'] for c in xs], y=[c['CAGR'] for c in xs], mode='lines+markers',
                                      name=f'{MK[m]} {side}', line=dict(color=COL[m], dash=dash, width=2)))
            for c in xs:
                tbl.append({'시장': MK[m], '쪽': side, '폭(%)': c['x'], 'CAGR(%)': c['CAGR'],
                            'MDD(%)': c['MDD'], '매도(건)': c['매도']})
    _refs(fig2, D, F, mkts, base)
    if not any_cut:
        st.caption('이 팩터의 단측 임계 칸이 아직 장부에 없습니다(확인 불가).')
        return
    fig2.update_layout(height=320, margin=dict(l=8, r=8, t=28, b=8),
                       xaxis=dict(title='자르는 폭 (%) — 예: 20 = 해당 측 20% 만 편입'),
                       yaxis=dict(title='연 수익률 CAGR (%)'), legend=dict(orientation='h', y=1.14))
    st.plotly_chart(_axfit(fig2), use_container_width=True)
    st.caption(_ref_caption(D, F, mkts, base))
    pats = []
    for m in mkts:
        for side in ('하위(값이 작은 쪽)', '상위(값이 큰 쪽)'):
            v = [r['CAGR(%)'] for r in tbl if r['시장'] == MK[m] and r['쪽'] == side]
            if len(v) >= 4:
                pats.append(dict({'시장': MK[m], '쪽': side}, **_pattern(v)))
    if pats:
        pdf = pd.DataFrame(pats)
        tsrc(SRC + ' · 1단계 단측 임계(p2 1c) 곡선 패턴 · 단위 %p/개', asof=_asof(D))
        st.dataframe(pdf, hide_index=True, filters=False,
                     column_config={c: _num(c) for c in pdf.columns
                                    if c.endswith('(%p)') or c.endswith('(%)') or c == '꼭지 집중도'})
    if tbl:
        tdf = pd.DataFrame(tbl)
        tsrc(SRC + ' · 1단계 단측 임계(p2 1c) · 단위 %/건', asof=_asof(D))
        st.dataframe(tdf, hide_index=True,
                     column_config={c: _num(c) for c in tdf.columns if c.endswith('(%)')})
    _why(f'매주 유니버스에서 {nm} **상위 또는 하위 몇 %** 만 사면 어땠는지입니다.',
         '그 주 유니버스 안의 분위로 한쪽만 자릅니다(예: 하위 20%). 출발 규칙의 매매 방식은 그대로지만 '
         '출발 규칙의 종목 선정 조건은 빼고 이 조건 하나만 겁니다 — 비교 기준은 「조건 없음」입니다.',
         '자르는 폭을 옮겨 가며 잰 성적 곡선입니다(장부의 임계 칸 전부).',
         '**선이 평평한 구간(고원)이 넓으면** 어디서 자르든 비슷하다는 뜻이라 믿을 만합니다. '
         '**한 점만 솟아 있으면** 그 숫자에 맞춘 것(과적합)일 가능성이 큽니다.',
         '이것은 "몇 % 를 살까" 에 대한 답이지 「PER 몇 배가 유효한가」 에 대한 답이 아닙니다 — 그건 💲 절대값 탭입니다. '
         '두 질문은 모집단이 달라 한 그래프에 섞지 않았습니다.')


def _f_abs(D, F, key, nm, mkts, base, tsrc):
    """💲 절대값 — 'PER 15배' 처럼 실제 숫자로 자른다."""
    rows_by_m = {m: _abs_rows(F, key, m) for m in mkts}
    pst_m = {m: (_ffacts(F, m).get('PER상태') or {}) for m in mkts} if key == 'per' else {}
    if not any(rows_by_m.values()):
        st.info(f'**{nm} 는 절대값 격자를 아직 돌리지 않았습니다**(확인 불가). '
                '절대값 구간은 팩터마다 눈금이 달라야 해서 눈금을 정의한 팩터만 돕니다 — '
                '`research/factor_fine.py` 의 `ABS` 에 눈금을 넣으면 다음 실행에서 채워집니다.')
    else:
        fig = go.Figure()
        for m in mkts:
            r = [x for x in rows_by_m[m] if x['CAGR'] is not None and np.isfinite(float(x['CAGR']))]
            if not r:
                continue
            fig.add_trace(go.Bar(x=[x['구간'] for x in r], y=[x['CAGR'] for x in r], name=MK[m],
                                 marker_color=COL[m], opacity=0.85,
                                 customdata=[[x['매도']] for x in r],
                                 hovertemplate='%{x}<br>CAGR %{y:.2f}%<br>매도 %{customdata[0]:,.0f}건<extra></extra>'))
        _refs(fig, D, F, mkts, base)
        fig.update_layout(height=360, margin=dict(l=8, r=8, t=28, b=8), barmode='group',
                          yaxis=dict(title='연 수익률 CAGR (%)'),
                          xaxis=dict(title=f'{nm} 실제 값 구간 — 경계는 [이상, 미만)'),
                          legend=dict(orientation='h', y=1.12))
        st.plotly_chart(_axfit(fig), use_container_width=True)
        st.caption(_ref_caption(D, F, mkts, base))
        tbl = []
        for m in mkts:
            fa = ((_ffacts(F, m).get('팩터') or {}).get(key) or {}).get('abs') or []
            fmap = {(x.get('하한'), x.get('상한')): x for x in fa}
            for r in rows_by_m[m]:
                g = fmap.get((r['lo'], r['hi']), {})
                tbl.append({'시장': MK[m], '구간': r['구간'], '주당 종목(중앙)': g.get('주당 종목(중앙)'),
                            'CAGR(%)': r['CAGR'], 'MDD(%)': r['MDD'], 'Sharpe': r['Sharpe'],
                            '승률(%)': r['승률'], '매도(건)': r['매도'],
                            '지수대비(%p)': (round(float(r['CAGR']) - float(r['BM']), 2)
                                         if r['BM'] is not None and r['CAGR'] is not None
                                         and np.isfinite(float(r['BM'])) and np.isfinite(float(r['CAGR']))
                                         else None)})
        if tbl:
            adf = pd.DataFrame(tbl)
            tsrc(SRC_F + ' · 절대값 구간 [이상, 미만) · 단위 %/%p/건', asof=_fasof(F))
            st.dataframe(adf, hide_index=True,
                         column_config={c: _num(c) for c in adf.columns
                                        if c.endswith('(%)') or c.endswith('(%p)')
                                        or c in ('Sharpe', '주당 종목(중앙)')})
    if any(pst_m.values()):
        st.markdown('##### PER 상태 분류 — 적자 기업은 저PER 그룹에서 제외')
        srow, yrow = [], []
        for m, pst in pst_m.items():
            n = int(pst.get('유니버스칸') or 0)
            if not n:
                continue
            srow.append({'시장': MK[m], '유니버스 칸(개수)': n,
                         '정상 PER(%)': round(pst.get('정상', 0) / n * 100, 1),
                         '적자·순이익 결측(%)': round(pst.get('적자·순이익결측', 0) / n * 100, 1),
                         '재무 없음(%)': round(pst.get('재무없음', 0) / n * 100, 1),
                         '음수·0 PER(개수)': int(pst.get('음수/0 PER', 0))})
            for y in (pst.get('연도별') or []):
                yrow.append(dict({'시장': MK[m]}, **y))
        if srow:
            sdf = pd.DataFrame(srow)
            tsrc(SRC_F + ' · PER 상태 분류(패널 집계) · 단위 %/개', asof=_fasof(F))
            st.dataframe(sdf, hide_index=True, filters=False,
                         column_config={c: _num(c) for c in sdf.columns if c.endswith('(%)')})
        if yrow:
            ydf = pd.DataFrame(yrow)
            tsrc(SRC_F + ' · PER 상태 연도별 · 단위 %/개', asof=_fasof(F))
            st.dataframe(ydf, hide_index=True,
                         column_config={c: _num(c) for c in ydf.columns if c.endswith('(%)')})
        st.caption('패널은 `PER = 시총 ÷ TTM 순이익` 을 **순이익이 양수일 때만** 적습니다. 그래서 '
                   '**음수 PER 은 구조적으로 생길 수 없고**(실측 0칸), 적자 기업이 저PER 그룹에 섞이지 않습니다. '
                   '빈칸은 「적자·순이익 결측」과 「재무 자체 없음」이 섞여 있어 매출(PSR)이 있는지로 갈랐습니다 — '
                   '순이익만 결측인 경우는 앞쪽에 섞입니다(그래서 이름을 「적자」로만 쓰지 않았습니다).')
    if not any(rows_by_m.values()):
        return
    _why(f'{nm} 가 **실제로 몇인지**로 잘랐을 때의 성적입니다. 분위(상대 순위)와 다른 질문입니다.',
         '경계는 **[이상, 미만)** 반열림이라 중복·누락이 없습니다(10 은 10~15 구간에 들어갑니다). '
         '엔진의 between 은 양끝을 포함해 경계가 겹치므로 쓰지 않고 `>=하한` 과 `<상한` 두 조건을 걸었습니다.',
         '구간별 CAGR·MDD·Sharpe·승률·매도와 주당 종목 수입니다.',
         '절대값은 사람이 쓰는 말과 같아 읽기 쉽지만 **시기를 고를 위험**이 있습니다 — '
         '시장 전체가 비싸진 해에는 "PER 15 이하" 가 특정 업종·특정 연도만 남길 수 있습니다.',
         '⚠️ 한국은 재무 데이터가 2017년 이후부터 쌓여 있어 초기 구간의 종목 수가 얇습니다(위 연도별 표). '
         '절대값 구간의 성적은 그 기간 구성의 영향을 받습니다 — 분위 분석과 **반드시 병행**하여 해석해야 합니다.')


def _f_cap(D, F, key, nm, mkts, base, tsrc):
    """📉 상·하한 민감도 — '이 값 이하(이상)로 제한하면'."""
    got = {m: _cap_rows(F, key, m) for m in mkts}
    if not any(v[0] for v in got.values()):
        st.info(f'**{nm} 는 한쪽 제한 곡선을 아직 돌리지 않았습니다**(확인 불가). '
                '`research/factor_fine.py` 의 `CAPS`(이하) · `FLRS`(이상) 에 값을 넣으면 채워집니다.')
        return
    op = next((v[1] for v in got.values() if v[1]), '제한')
    #   기준값 열의 단위는 팩터마다 다르다(PER·PBR·PSR = 배 · ROE·영업이익률 = %) →
    #   CLAUDE.md 2026-10-19 ③ 대로 **머리행**에 붙인다. 없으면 안 붙인다(억지로 만들지 않는다).
    _u = _funit(key)
    _cv = f'{nm} {op}' + (f'({_u})' if _u else '')
    fig, tbl = go.Figure(), []
    for m in mkts:
        rows, _op = got[m]
        lim = [x for x in rows if x['제한'] is not None and x['CAGR'] is not None and np.isfinite(float(x['CAGR']))]
        if lim:
            fig.add_trace(go.Scatter(x=[x['제한'] for x in lim], y=[x['CAGR'] for x in lim],
                                     mode='lines+markers', name=f'{MK[m]} {nm} {op}',
                                     line=dict(color=COL[m], width=2),
                                     customdata=[[x['매도'], x['MDD']] for x in lim],
                                     hovertemplate=f'{nm} {op} %{{x}}<br>CAGR %{{y:.2f}}%'
                                                   '<br>MDD %{customdata[1]:.1f}%'
                                                   '<br>매도 %{customdata[0]:,.0f}건<extra></extra>'))
        for x in rows:
            #   ⚠️ 2026-12-24 — 여기에 `_fmt(..., 1)` 로 **문자열**을 넣고 있었다('5.0'·'10.0').
            #      CLAUDE.md 2026-10-15: 숫자는 숫자로. 문자열이면 정렬이 사전순이 되어
            #      '10.0' 이 '5.0' 앞에 선다(기준값 표에서 제일 치명적). 색·필터도 같이 깨진다.
            #      「조건 없음」은 결측이 아니라 **뜻이 있는 줄**이므로 비고 열로 남긴다.
            tbl.append({'시장': MK[m],
                        _cv: (None if x['제한'] is None else float(x['제한'])),
                        '비고': ('조건 없음' if x['제한'] is None else ''),
                        'CAGR(%)': x['CAGR'], 'MDD(%)': x['MDD'], 'Sharpe': x['Sharpe'],
                        '승률(%)': x['승률'], '매도(건)': x['매도'],
                        '지수대비(%p)': (round(float(x['CAGR']) - float(x['BM']), 2)
                                     if x['BM'] is not None and x['CAGR'] is not None
                                     and np.isfinite(float(x['BM'])) and np.isfinite(float(x['CAGR'])) else None)})
    _refs(fig, D, F, mkts, base)
    fig.update_layout(height=360, margin=dict(l=8, r=8, t=28, b=8),
                      xaxis=dict(title=f'{nm} {op} 기준값' + (f' ({_u})' if _u else '')), yaxis=dict(title='연 수익률 CAGR (%)'),
                      legend=dict(orientation='h', y=1.14))
    st.plotly_chart(_axfit(fig), use_container_width=True)
    st.caption(_ref_caption(D, F, mkts, base))
    pats = []
    for m in mkts:
        lim = [x['CAGR'] for x in got[m][0] if x['제한'] is not None]
        if len(lim) >= 4:
            pats.append(dict({'시장': MK[m]}, **_pattern(lim)))
    if pats:
        pdf = pd.DataFrame(pats)
        tsrc(SRC_F + f' · {op} 곡선 패턴 · 단위 %p/개', asof=_fasof(F))
        st.dataframe(pdf, hide_index=True, filters=False,
                     column_config={c: _num(c) for c in pdf.columns
                                    if c.endswith('(%p)') or c.endswith('(%)') or c == '꼭지 집중도'})
    if tbl:
        cdf = pd.DataFrame(tbl)
        tsrc(SRC_F + f' · {op} 민감도 · 단위 %/%p/건', asof=_fasof(F))
        st.dataframe(cdf, hide_index=True,
                     column_config=dict(
                         {c: _num(c) for c in cdf.columns
                          if c.endswith('(%)') or c.endswith('(%p)') or c == 'Sharpe'},
                         #   기준값 열도 숫자다 — 포맷을 안 주면 '5' 와 '5.0' 이 섞여 보인다
                         **{_cv: _num(_cv, '%.1f')}))
    _why(f'{nm} 를 **어떤 값 {op}로 제한**하면 성적이 어떻게 변하는지입니다.',
         '기준값을 하나씩 바꿔 가며 각각 **따로** 전 구간을 백테스트했습니다. '
         '표의 「조건 없음」줄이 비교 기준입니다 — **출발 규칙이 아니라** 조건을 하나도 걸지 않은 상태입니다.',
         '기준값에 따른 CAGR 곡선과, 기준값마다의 MDD·Sharpe·매도 건수입니다.',
         '**넓은 구간에서 성적이 유지되면** 그 제한은 쓸 만합니다. '
         '**한 기준값에서만 튀면** 그 숫자에 맞춘 것입니다 — 옆 값에서 무너지는 규칙은 실전에서 재현되지 않습니다. '
         '제한을 강화할수록 매도 건수가 감소하는지도 병행 확인합니다 — 표본이 얇아지면 성과는 우연의 산물이 됩니다.',
         '한 팩터만 제한한 결과라, 다른 조건과 겹쳤을 때도 같은 효과가 나는지는 여기서 알 수 없습니다.')


def _factor(D: dict, F: dict, mkts: list, min_sell: int, tsrc):
    EX = _ex()
    T = D['tried']
    if EX is None or not len(T):
        st.info('팩터별 성적은 장부와 탐색기 모듈이 둘 다 있어야 합니다.')
        return
    nb = int(getattr(EX, 'NB', 5))
    fields = list(getattr(EX, 'FIELDS', []))
    thin = dict(getattr(EX, 'THIN', {}))
    if not fields:
        st.warning('⚠️ 팩터 목록을 읽지 못했습니다(확인 불가).')
        return

    st.markdown(f'#### 팩터 {len(fields)}개 비교')
    st.caption('팩터 **하나만** 써서 측정한 성적입니다(전체 기간). 여러 개를 함께 쓴 성적은 위 「조건 조합」에 있습니다.')
    _overview(D, F, mkts, min_sell, tsrc, nb, fields, thin)

    st.markdown('#### 팩터 하나 자세히')
    opts = [f for _, f in fields]
    lab = {f: f'{_fname(f)}  ·  {g}' for g, f in fields}
    pick = [f for f in opts if st.session_state.get(f'exh_v|f|{f}')]          # 위에서 고른 팩터부터 보여 준다
    if pick and st.session_state.get('_exh_fpick') != pick:
        st.session_state['exh_fkey'] = pick[-1]
    st.session_state['_exh_fpick'] = pick
    key = st.selectbox('팩터', opts, format_func=lambda f: lab.get(f, f), key='exh_fkey')
    nm = _fname(key)
    base = {m: dict(_baseline(D, m), **{k: v for k, v in _index_of(D, m, [key]).items() if k != 'y0'}) for m in mkts}      # 지수는 이 팩터의 자료가 있는 해부터
    tabs = st.tabs(['요약', '순위 구간', '상·하위 몇 %', '실제 값 구간', '한쪽 제한'])
    with tabs[0]:
        _f_summary(D, F, key, nm, mkts, base, min_sell, thin, tsrc)
    with tabs[1]:
        _f_quantile(D, F, key, nm, mkts, base, tsrc)
    with tabs[2]:
        _f_cuts(D, F, key, nm, mkts, base, tsrc)
    with tabs[3]:
        _f_abs(D, F, key, nm, mkts, base, tsrc)
    with tabs[4]:
        _f_cap(D, F, key, nm, mkts, base, tsrc)


# ── 구역 5. 팩터 탐색 범위 ──────────────────────────────────────────
def _spectrum(D: dict, tsrc):
    EX = _ex()
    if EX is None:
        st.warning('⚠️ `research/exhaustive_search.py` 를 읽지 못해 탐색 격자를 **확인 불가**로 둡니다(추측하지 않습니다).')
        return
    T = D['tried']
    cuts = [float(x) for x in getattr(EX, 'PCT_CUTS', [])]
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
    tsrc(SRC + ' · 팩터별 측정한 칸 수', asof=_asof(D))
    st.dataframe(pd.DataFrame(rows), hide_index=True, height=min(620, 60 + 30 * len(rows)))
    st.caption('“커버리지 주의” 가 적힌 팩터는 값이 있는 기간·종목이 얇아, 그 조건이 아니라 **그 기간·그 종목**을 고르게 될 수 있습니다. '
               '빼지 않고 돌리되 여기에 적어 둡니다.')

    grid = [
        {'단계': '1단계 ① 분위 띠', '방식': '전수',
         '격자': f'팩터마다 {_nbins()} 구간',
         '필드당 칸': None, '실측 칸': tag_n.get('1b', 0),
         '질문': '단일 팩터의 특정 구간만 편입합니다.'},
        {'단계': '1단계 ② 단측 임계', '방식': '전수',
         '격자': f'분위 {min(cuts) if cuts else "-"}~{max(cuts) if cuts else "-"} 를 {len(cuts)}점 × 상위·하위 양방향',
         '필드당 칸': len(cuts) * 2, '실측 칸': tag_n.get('1c', 0),
         '질문': '단일 팩터의 단측 임계 — 기준값 이상(이하)만 편입합니다.'},
        {'단계': '2단계 ⓐ 2팩터 격자', '방식': '전수',
         '격자': f'{len(fields)}개 팩터 전 쌍 × 구간별',
         '필드당 칸': None, '실측 칸': tag_n.get('2a', 0),
         '질문': '2팩터 교차 — 전 쌍을 구간별로 측정합니다.'},
        {'단계': '2단계 ⓑ 3팩터', '방식': '가지치기 (앞 단계 생존만)',
         #   2026-12-24 — '상위 N개'는 이제 사실과 다르다. N 은 폭주를 막는 **천장**이고,
         #   지금은 두 시장 다 그 아래라 지배 쌍이 **전부** 넘어간다(미국 233 · 한국 111).
         '격자': (f'자리표를 지배한 쌍 **전부** × 남은 팩터 × 구간별 '
                f'(천장 {getattr(EX, "S2_MAX_PAIRS_FOR_TRIPLE", "-")}쌍)'),
         '필드당 칸': None, '실측 칸': tag_n.get('2b', 0),
         '질문': '3팩터 확장 — 2팩터 단계의 지배 쌍에 잔여 팩터를 더해 측정합니다(전 조합은 측정 시간이 과도하여 지배 쌍으로 한정).'},
        {'단계': '3단계 이산 필터', '방식': '전수 (크기 1~3)',
         '격자': f'이산 조건 {len(getattr(EX, "DIGITAL", []))}개의 1~3개 조합 × 생존 전략 {getattr(EX, "S3_BASES", "-")}개',
         '필드당 칸': None, '실측 칸': tag_n.get('3', 0),
         '질문': '이산 필터 — 흑자전환·이익가속·신고가 등 0/1 조건을 추가합니다.'},
        {'단계': '4단계 포트폴리오 규칙', '방식': '축별 전수 + 난수 + 핵심 4축 전 조합',
         '격자': (f'축 {len(getattr(EX, "AX_ORDER", []))}개 하나씩 전수(민감도) + 움직인 축만 난수 '
                f'{getattr(EX, "S4_RANDOM", "-")}개 + ' + ' × '.join(getattr(EX, 'S4_GRID', [])) + ' 전 조합'),
         '필드당 칸': None, '실측 칸': tag_n.get('4a', 0) + tag_n.get('4b', 0) + tag_n.get('4c', 0),
         '질문': '포트폴리오 운용 규칙 — 동일 종목 선별 아래 손절·비중·재선정 주기를 변경하고, 네 축을 **동시에** 전수 측정합니다.'},
    ]
    # '질문' 은 표의 마지막 열로 두면 폭이 넘쳐 오른쪽이 잘렸다(2026-12-16 실측 1440px).
    #   숫자는 표에, 문장은 표 위 목록으로 나눈다.
    st.markdown('\n'.join(f"- **{_md(g['단계'])}** — {_md(g.pop('질문'))}" for g in grid))
    tsrc(SRC + ' · 단계별 측정한 칸 수', asof=_asof(D))
    gdf = pd.DataFrame(grid)
    gdf['필드당 칸'] = gdf['필드당 칸'].astype('Int64')   # None 이 섞여 5.0·18.0 으로 보였다(2026-12-16)
    st.dataframe(gdf, hide_index=True, filters=False)
    st.caption('**전수는 “모든 조합”이 아닙니다.** 15축 기본 후보만 전 조합 7,166만 개(≈3,200년)라, '
               '여기서 “전수”는 *단계를 나눠 한 단계의 결론으로 다음 단계의 격자를 좁히는 것*을 뜻합니다. '
               '계획표는 돌리기 **전에** 전부 열거되고 길이가 유한합니다.')

    with st.expander('이 화면과 헷갈리기 쉬운 다른 탐색 — 팩터 곡선(factor_curve)'):
        st.markdown(
            f'- **이 화면(전수 탐색)**: 팩터마다 {_nbins()} 구간 + 단측 임계 {len(cuts)}점 × 양방향. '
            '측정 질문은 「특정 **구간만** 편입」입니다.\n'
            '- **팩터 곡선** `research/factor_curve.py`: 분위 0.02~0.98 사이 **30점**을 조밀하게 찍어 '
            '곡선의 *모양*(고원폭·인접안정·톱니·단조성)을 확인합니다. 측정 질문은 「기준값 **이상**만 편입」입니다.\n'
            '- 둘은 **상이한 질문이자 상이한 산출물**입니다(`results/factor_curve_*.json`). 본 화면의 수치와 혼용하여 해석하면 오류가 발생합니다. '
            '임계값 곡선에서는 U자·비단조가 드러나지 않고, 띠에서는 고원의 폭이 드러나지 않습니다.')


# ── 구역 6. 신뢰도 점검 ─────────────────────────────────────────────
def _trust(D: dict, F: dict, min_sell: int, tsrc):
    S, T = D['summary'], D['tried']
    val = S.get('검증') or {}
    how, stages, finals = val.get('방법') or {}, val.get('단계') or {}, val.get('결선') or []

    # ── 세는 단위를 먼저 갈라 둔다 (PART 9) — 이 다섯 숫자는 서로 다른 것을 센다.
    st.markdown('#### 🔢 지표 정의 — 다섯 가지 수치의 구분')
    canon_n = D.get('canon_n') or D['uid_n']
    nN = sum(int(v.get('시도') or 0) for v in stages.values()) if stages else 0
    nS = sum(int(v.get('표본') or 0) for v in stages.values()) if stages else 0
    _fd = (F or {}).get('fine')
    fn = int(len(_fd)) if _fd is not None else 0      # DataFrame 에 `or []` 를 쓰면 진리값 판정에서 터진다
    cnt = [
        {'세는 것': '실행 횟수 (장부 줄)', '수': int(D['row_n']),
         '뜻': '돌린 백테스트 횟수. 동일 조합의 재측정 기록도 집계됩니다.'},
        {'세는 것': '고유 조합 (uid)', '수': int(D['uid_n']),
         '뜻': '서로 다른 전략 조합의 수.'},
        {'세는 것': '순서만 다른 중복', '수': int(D['uid_n'] - canon_n),
         '뜻': '`A+B` 와 `B+A` 처럼 뜻이 같은데 uid 가 다른 칸. 유효 전략 수에서 빼지 않았다(장부 그대로).'},
        {'세는 것': 'DSR 시도 N (단계 합)', '수': nN,
         '뜻': 'DSR 이 "운으로 기대되는 최대 샤프"를 계산할 때 쓰는 분모. 단계별로 집계됩니다.'},
        {'세는 것': 'PBO 표본 (단계 합)', '수': nS,
         '뜻': '월간 수익률 곡선을 남긴 칸의 수. CSCV 는 이 표본만으로 분할합니다.'},
        {'세는 것': '정밀 격자(f1) 칸', '수': int(fn),
         '뜻': '10·20분위·절대값·상하한 실험. **별도 장부·별도 계획**이므로 위 수치에 포함되지 않습니다.'},
    ]
    tsrc(SRC + ' + ' + SRC_F + ' · 단위 개', asof=_asof(D))
    st.dataframe(pd.DataFrame(cnt), filters=False, hide_index=True)
    if fn:
        st.warning(f'⚠️ **정밀 격자 {fn:,}칸은 지금 PBO·DSR 분모에 들어 있지 않습니다.** '
                   '같은 데이터에서 칸을 더 돌린 만큼 "운으로 1등이 나올 가능성"은 실제로 더 커졌는데, '
                   f'summary.json 의 시도 N({nN:,})은 그 전에 계산된 값입니다. '
                   '즉 **아래 DSR 은 지금 실제보다 너그러운 쪽**입니다 — 더 엄격해지지는 않습니다.')
    st.caption('**벤치마크 초과는 통계적 검증 통과와 다릅니다.** 개별 전략에 대한 검증은 아래 🥇 결선에 오른 칸만 받았고, '
               'PBO·DSR 은 **단계 단위 집계값**입니다 — 나머지 칸은 "검증 안 됨"이지 "검증 통과"가 아닙니다.')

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
                          yaxis=dict(title='PBO — 과적합 확률 (%)', tickformat='.0%', range=[0, 1]))
        st.plotly_chart(_axfit(fig), use_container_width=True)
        tsrc(SRC + ' · PBO = CSCV(16조각 · C(16,8)=12,870 분할) · 월간 수익률', asof=_asof(D))
        st.caption('0 에 가까울수록 양호합니다. **0.5 를 넘으면 그 단계에서 1등을 고르는 일 자체가 동전 던지기보다 못하다**는 의미입니다 — '
                   '해당 단계의 결과로는 전략을 선정할 수 없습니다. 같이 적은 `IS→OOS 기울기`가 음수면, '
                   '학습 구간에서 잘 고를수록 다른 구간의 성과가 더 낮았다는 의미입니다.')

        st.markdown('#### 📐 DSR — 시도 횟수를 보정한 샤프')
        drow = [{'시장·단계': k, '시도 N': stages[k].get('시도'),
                 '실제 샤프': (stages[k].get('DSR') or {}).get('sr'),
                 '운만으로 기대되는 최대 샤프': (stages[k].get('DSR') or {}).get('sr0'),
                 'DSR': (stages[k].get('DSR') or {}).get('dsr')} for k in ks]
        tsrc(SRC + ' · DSR = Bailey·López de Prado (2014)', asof=_asof(D))
        st.dataframe(pd.DataFrame(drow), filters=False, hide_index=True,
                     column_config={c: _num(c, '%.3f') for c in ('실제 샤프', '운만으로 기대되는 최대 샤프', 'DSR')})
        st.caption('“운만으로 기대되는 최대 샤프”가 **실제 샤프보다 크면** 최상위 조합의 성과는 시행 횟수로 설명되며, DSR 이 0 으로 수렴합니다. '
                   '측정 조합이 늘수록 이 기준선은 자동으로 상승하므로, 시행 장부를 삭제하지 않습니다.')

    st.markdown('#### 🧾 검증 방법 — 쓰는 것과 **쓰지 않는 것**')
    if how:
        # 표로 그렸더니 AgGrid 가 '내용'을 360px 에서 '…'로 잘라(2026-12-16 실측) 방법 설명이 읽히지 않았다.
        #   종목 목록이 아니라 방법 설명이므로 목록으로 적는다(값 안의 ** 도 굵게 살아난다).
        st.markdown('\n'.join(f'- **{k}** — {_md(re.sub(r' *— *차니.*', '', str(v))).replace('v1.9', '규칙')}' for k, v in how.items()))
        tsrc(SRC, asof=_asof(D))
    st.caption('단순 시계열 반분할은 사용하지 않습니다. 하락장이 몇 번 안 드는 짧은 표본을 둘로 쪼개면 '
               '뒷 토막은 “검증”이 아니라 **다른 한 장세**이고, 해당 구간은 사실상 단일 사건(N=1)입니다. '
               '대신 ① PBO ② DSR ③ 종목 해시 반분할(기간이 아니라 **종목**이 외표본) ④ 장세 3구간 전부에서의 초과수익을 확인합니다.')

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
                     '출발 규칙 지배': '✅' if f.get('v19지배') else '❌',
                     '지수 지배': '✅' if f.get('BM지배') else '❌',
                     '조합 키': f.get('이름') or '-'})   # 상위 전략 표와 같은 기계용 키(맨 오른쪽)
    df = pd.DataFrame(rows)
    npass = int((df['장세 전부 초과'] == '✅').sum())
    st.markdown(f'결선 {len(df)}건 · 장세 세 구간을 **전부** 넘은 전략 **{npass}건**')
    tsrc(SRC + ' · 결선 = 자리표 지배 · 파레토 앞면 중 개별 검증 대상 · 단위 %', asof=_asof(D))
    st.dataframe(df, hide_index=True, height=min(620, 60 + 30 * len(df)),
                 column_config={c: _num(c) for c in df.columns if c.endswith('(%)')})
    st.caption('반쪽 A·B = 종목 코드 해시로 유니버스를 둘로 가르고 동일 규칙을 양쪽에 적용한 결과입니다. '
               '한쪽에서만 성립하는 규칙은 해당 종목군에 과적합된 것입니다. '
               '⚠️ RS 백분위는 각 반쪽 **안에서 다시** 매겨지므로(분모가 반), 완전히 동일한 규칙이 아니라 「동일 취지의 규칙」입니다. '
               '「지배」는 CAGR 이 더 높으면서 MDD 도 더 얕다는 의미입니다. '
               '**결선 진출은 추가 검토 가치가 있다는 의미이며, 실전 적용 가능을 의미하지 않습니다** — '
               '실전 규칙 교체는 사전 등록(`research/*_prereg_*.md`) 이후 별도로 결정합니다.')


# ── 진입 ────────────────────────────────────────────────────────────
MANIFEST = os.path.join(DIR, 'manifest.json')   # p3 전용 — 보관본에는 없다(그 사실을 화면에 적는다)


def _end_fixed() -> bool:
    """지금 장부의 종료일이 manifest 에 고정돼 있나(p3~). 보관본·manifest 없음이면 False."""
    try:
        return ACTIVE != ARCH and bool(json.load(open(MANIFEST, encoding='utf-8')).get('end'))
    except Exception:
        return False


def _span_txt(m: dict) -> str:
    """측정 **구간**을 시장별로 적는다 — `한국 2004-08-16 ~ 2026-12-07 (22.3년)`.

    🚨 2026-12-24 차니 — "어느 기간의 데이터로 백테스팅한 결과이며"가 화면에 **없었다.**
       종료일만 적고 **시작일을 한 번도 적지 않았다**(`grep "m.get('start')"` → 0건).
       manifest 에는 처음부터 있었다: `start = {'KR': '2004-08-16', 'US': '2014-03-01'}`.
       미국이 한국보다 10년 짧다는 사실도 같이 보여야 한다 — 두 시장의 숫자를 나란히 놓고
       읽을 때 측정 구간이 다르다는 걸 모르면 미국 쪽을 과대평가한다.
       start 가 없으면 **'확인 불가'** 로 적는다(추측하지 않는다 — CLAUDE.md 데이터 원칙).
    """
    end = m.get('end')
    st0 = m.get('start')
    if not end:
        return '측정 구간 확인 불가'
    if not isinstance(st0, dict) or not st0:
        return f'측정 종료일 **{end}**(시작일 확인 불가)'
    out = []
    for k in ('KR', 'US'):
        s0 = st0.get(k)
        if not s0:
            continue
        try:
            yrs = (pd.Timestamp(end) - pd.Timestamp(s0)).days / 365.25
            span = f'({yrs:.1f}년)'
        except Exception:
            span = ''
        out.append(f'{MK.get(k, k)} **{s0} ~ {end}** {span}'.rstrip())
    for k, s0 in sorted(st0.items()):                 # 혹시 모르는 다른 시장도 빠뜨리지 않는다
        if k not in ('KR', 'US') and s0:
            out.append(f'{MK.get(k, k)} **{s0} ~ {end}**')
    return '측정 구간 ' + ' · '.join(out) if out else f'측정 종료일 **{end}**(시작일 확인 불가)'


def _conditions_banner():
    """측정 조건 한 줄 — 이 화면의 모든 숫자가 **같은 종료일·같은 데이터**에서 나왔다는 근거(12-20 p3).
    manifest 가 없으면 '확인 불가'로 적는다(추측하지 않는다)."""
    try:
        m = json.load(open(MANIFEST, encoding='utf-8'))
    except Exception:
        if ACTIVE == ARCH:
            st.caption('측정 조건: **고정되지 않은 장부입니다** — 이 보관본은 칸마다 종료일이 다릅니다'
                       '(실행 16회 · 12-10~12-17). 새 측정(p3)은 종료일·데이터 지문을 `manifest.json` 에 고정합니다.')
        else:
            st.caption('측정 조건: **고정 전** — 첫 실행이 종료일·데이터 지문을 `manifest.json` 에 적으면 여기 표시됩니다.')
        return
    runs = m.get('runs') or []
    bad = [r for r in runs if not r.get('ok')]
    #   2026-12-23 — 두 가지를 같이 보여 준다.
    #   ① 계획표는 **시장마다** 다를 수 있다(미국 시총 수리로 US 만 p4 로 다시 잰다).
    #   ② 지문이 한 번 바뀐 시장은 **그 사실을 숨기지 않는다.** 관문이 멈췄고, 사람이 규모를
    #      실측한 뒤 그 한 쌍만 통과시켰다(exhaustive_search.DATA_FP_OK · IX_FP_OK). 근거를 접어서 같이 둔다.
    _mpl = dict(m.get('plans') or {'': m.get('plan')})
    _mpl.update({k: '전체 재측정(' + {'KR': '하한가 잠김 반영', 'US': '매출 자료 수정 반영'}[k] + ')' for k in _mpl if k in MK and _has_real(k)})
    _plw = m.get('plan_was') or {}
    _was = m.get('data_was') or {}
    _ixl = m.get('index_log') or []
    st.caption(f"📏 **측정 조건 고정** — 계획표 "
               + ' · '.join(f"{k} {v}" + (f"(옛 {_plw[k]} 는 보관본)" if k in _plw and '재측정' not in str(v) else '')
                            for k, v in _mpl.items() if v)
               + f" · {_span_txt(m)} · 종료일은 전 조합 동일 · "
               f"데이터 지문 " + ' · '.join(
                   f'{k} `{v}`' + (f'(지문 {len(_was[k])}회 바뀜)' if k in _was else '')
                   for k, v in (m.get('data') or {}).items()) +
               (f" · 지수 `{m.get('index')}`" + (f'(지문 {len(_ixl)}회 바뀜)' if _ixl else '')
                if m.get('index') else '') +
               f" · 실행 {len(runs)}회" + (f" · ⛔ 조건 불일치로 거부 {len(bad)}회" if bad else '') +
               ' · 배당 포함(세금 제외 전)')
    #   2026-12-23 차니 — 판을 올린 시장은 새 판이 옛 판을 넘어설 때까지 **옛 판을 같이 보여 준다**
    #   (그래야 다시 재는 동안 그 시장이 화면에서 사라지지 않는다). 섞은 사실을 적는다.
    _op = _oldplan(_mtimes_plan())
    _op = {k: v for k, v in _op.items() if not _has_real(k)}      # 새로 다 잰 시장은 옛 판을 쓰지 않는다
    if _op:
        st.caption('🧱 ' + ' · '.join(
            f"**{MK.get(k, k)}은 아직 새 판({(m.get('plans') or {}).get(k, '?')})을 다시 재는 중**이라 "
            f"옛 판({v['plan']} · {v['n']:,}칸) 결과를 함께 보여 줍니다(새 판 {v['new']:,}칸)"
            for k, v in _op.items())
            + '. 새 판이 옛 판보다 많아지면 자동으로 옛 판은 빠집니다. 표의 `판` 열로 구분됩니다.')
    #   2026-12-23 — 고정 종료일 옆에 **최신 기준일**도 적는다. 둘이 같으면 아직 안 낡은 것이다.
    _rfm = _rf()
    if _rfm.get('end'):
        _cv = ' · '.join(f"{MK.get(k, k)} **{v['end']}** 기준 {v['n']:,}/{v['all']:,}칸({v['pct']}%)"
                         for k, v in (_rfm.get('cov') or {}).items() if v.get('all'))
        st.caption("🔄 **최신 기준으로 다시 재기** — 모든 칸을 그 시장 패널의 최신 종료일로 다시 잽니다"
                   f"(`research-rollforward`{_cad('research-rollforward')} · 중요한 칸부터). {_cv or '—'}."
                   + ('  지금은 고정 종료일과 같아 숫자가 같습니다.'
                      if _rfm['end'] == _rfm.get('frozen') else
                      f"  고정 {_rfm.get('frozen')} 과 다르므로 전략 목록에 `최신CAGR·최신MDD` 열이 붙습니다."
                      " 아직 다시 재지 않은 칸은 `-` 입니다(추정하지 않습니다)."))
    _chg = dict(_was)
    if _ixl:
        _chg['지수 시계열'] = _ixl
    if _chg:
        n = sum(len(v) for v in _chg.values())
        st.markdown(f"##### 측정 도중 데이터 지문이 바뀐 적이 있습니다 ({n}회)")
        with st.container():
            st.caption("관문은 그때마다 측정을 **멈췄습니다.** 아래는 담당자가 규모를 실측한 뒤 "
                       "속행을 승인한 기록입니다. 해당 승인이 없으면 측정은 정지 상태로 유지됩니다.")
            for k, lst in _chg.items():
                for e in lst:
                    st.markdown(f"**{k}** · `{e.get('old')}` → `{e.get('new')}` · 회차 `{e.get('run')}`")
                    st.caption(e.get('why') or '근거 없음 — 이건 기록 쪽 문제입니다')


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

    import ui_fill                               # 2027-01-01 차니 — 맨 위 = 수익률과 관계가 뚜렷했던 팩터, 그 아래 새 방식(빈자리마다 채우기) 결과
    U = sys.modules[__name__]
    B = ui_fill.bar(U, market)                   # 고르는 것은 모두 맨 위 한 줄에(2027-01-01 차니 "필터 둘 다 합치자")
    ui_fill.relation(U, tsrc, B)
    if B['way'] == '수시 편입':
        ui_fill.render(U, tsrc, B)
        return
    st.markdown('### 전략 성과')
    market = B['mkts'][0] if len(B['mkts']) == 1 else None
    _bind()                                      # p2 장부가 치워졌으면 보관본(archive_p2)으로
    old_run = (ACTIVE == ARCH)
    if old_run:
        # ⚠️ 보관본을 띄우는 이유와 그 한계를 **화면 맨 위에, 숫자보다 먼저** 적는다.
        #    12-20 차니 — "일단 띄워두자". 백지보다 낫지만, 이 숫자들은 서로 비교할 수 없다.
        #   2026-12-24 — 문구에 '12-26 빌드 이후'라는 **지난 날짜 약속**이 남아 있었다.
        #   언제 시작할지를 화면이 약속하지 않는다. 지금 상태만 적는다.
        st.warning('🗄️ **보관 장부(p2·f1 · ~12-19) 표시 중.** 해당 측정은 조합마다 백테스트 '
                   '**종료일이 상이하여**(측정 실행일이 곧 종료일) 상호 비교가 불가능합니다. '
                   '파레토 최전선·지수 초과·순위는 **유효하지 않습니다.** '
                   '동일 구간·동일 데이터 기준의 재측정(p3)이 한 건이라도 기록되면 '
                   '본 화면은 **자동으로 재측정 장부로 전환됩니다.**')
    if not os.path.exists(TRIED) and not os.path.exists(SUMMARY):
        st.info('🔁 **재측정 대기.** 이전 측정(p2·f1)은 조합마다 측정 종료일이 상이하여 상호 비교가 '
                '불가능하므로 보관 처리했습니다(`results/exhaustive/archive_p2/`). '
                '동일 구간·동일 데이터 기준으로 전 구간을 재측정합니다. 측정 조건은 과거 데이터 정비가 '
                '패널에 반영된 뒤 고정됩니다 — 측정 도중 데이터가 변경되면 전량 재측정이 필요하기 때문입니다.'
                + (f' 개시 후 {_cron_every("research-exhaustive")} 누적됩니다.'
                   if _cron_every('research-exhaustive') else ''))
        return
    try:
        D = _shared()
    except Exception as e:                       # 장부가 통째로 깨져도 화면 전체가 죽지 않게
        st.error(f'장부를 읽지 못했습니다 — {type(e).__name__}: {e}')
        return
    if not len(D['tried']) and not (D['summary'] or {}):
        st.info('읽을 수 있는 기록이 없습니다(빈 파일이거나 모든 줄이 손상).')
        return

    EX = _ex()
    MIN_SELL = int(getattr(EX, 'MIN_SELL', 30)) if EX else 30
    # 정밀 격자(f1)는 **다른 장부**다 — 없거나 깨져도 빈 틀을 받아 화면이 돌아간다.
    try:
        F = _load_fine(_fmtimes())
    except Exception:
        F = dict(fine=pd.DataFrame(), fsum={}, fbins={}, bad=0, have=False)

    top = st.container()                         # 결론과 비교표 — 아래 필터가 정해진 뒤 채운다

    # 컨트롤 — 차트는 표 안 필터가 닿지 않으므로 **구역 전체에 한 줄만** 둔다(CLAUDE.md: 표마다 위젯 금지)
    T = D['tried']
    have_m = [m for m in ('KR', 'US') if len(T) and (T['market'] == m).any()]
    bar = st.container(horizontal=True, vertical_alignment='bottom', gap='medium')
    msel = MK.get(market, '전체')                 # 시장은 맨 위 한 줄(ui_fill.bar)에서 고른다
    mkts = have_m if msel == '전체' else [m for m in have_m if MK[m] == msel]
    st.session_state['exh_bd'] = None
    D0 = D                                       # 나라 전체 — 팩터별 성적·해석·측정 방법은 늘 이것으로
    if len(mkts) == 1 and ACTIVE == DIR and _has_real(mkts[0]):
        m = mkts[0]
        b = bar.segmented_control('상장 시장', ['', *BOARDS[m]], default='', key=f'exh_board_{m}', width='content',
                                  format_func=lambda x: BOARDS[m].get(x, '전체')) or ''
        if b:
            try:
                with st.spinner(f'{BOARDS[m][b]} 성적을 불러오는 중입니다'):
                    if not _fetch_board(b):
                        raise OSError
                    D = _own(_load_board(tuple(os.path.getmtime(p) for p in _real_files(m, b)), m, b))
                    if not len(D['tried']):
                        raise OSError
                st.session_state['exh_bd'] = (m, b)
            except Exception:
                D = D0
                st.warning(f'{BOARDS[m][b]} 성적을 불러오지 못해 {MK[m]} 전체를 표시합니다. 잠시 뒤 다시 고르면 됩니다.')
    _per, DP, _info = (None, None), D, []
    if ACTIVE == DIR:    # 기간 — 비교표·산점도·목록이 모두 따른다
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
    #   팩터·신호·운용 규칙은 산점도 위 '조건 조합' 한곳에서 고르고, 그래프와 목록이 함께 따른다(2026-12-25).
    v = _charts(DP, mkts, int(mins), tsrc, period=_per)
    shown = _tops(DP, v, mkts, tsrc, period=_per)
    _exact_block(shown or [], _per)
    st.divider()
    more = st.pills('자세히 보기', ['보유 기간별 수익률', '팩터별 성적', '팩터 개수별 성적', '수익률 분포', '해석과 한계', '측정 방법', '측정 기록'], key='exh_more')
    if more == '보유 기간별 수익률':
        import ui_hold
        _whole_note(mkts)
        ui_hold.render(sys.modules[__name__], mkts, tsrc)
    elif more == '팩터별 성적':
        _whole_note(mkts)
        _factor(D0, F, mkts, int(mins), tsrc)
    elif more == '팩터 개수별 성적':
        _by_count(DP, mkts, int(mins), _per, tsrc)
    elif more == '수익률 분포' and v is not None and len(v):
        _spread(v, DP, mkts, int(mins), _per, tsrc)
    elif more == '해석과 한계':
        _whole_note(mkts)
        _findings_block(D0, F, MIN_SELL)
        _trust(D0, F, int(mins), tsrc)
    elif more == '측정 방법':
        _whole_note(mkts)
        _brief(D0, F, tsrc)
        st.divider()
        _spectrum(D0, tsrc)
    elif more == '측정 기록':
        _conditions_banner()
        _whole_note(mkts)
        _kpi(D0, tsrc)
        if os.path.exists(REPORT):
            st.download_button('누적 보고서 원문 받기', open(REPORT, 'rb').read(), 'REPORT.md', 'text/markdown', key='exh_report')
