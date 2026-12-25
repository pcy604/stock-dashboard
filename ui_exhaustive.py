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

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import quant_engine as Q

ROOT = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(ROOT, 'results', 'exhaustive')
ARCH = os.path.join(DIR, 'archive_p2')            # 2026-12-20 폐기·보관된 p2·f1 장부
ACTIVE = DIR                                      # 지금 읽고 있는 폴더(_bind 가 정한다)
SUMMARY = os.path.join(DIR, 'summary.json')
TRIED = os.path.join(DIR, 'tried.jsonl')
CAND = os.path.join(DIR, 'cand.jsonl')
REPORT = os.path.join(DIR, 'REPORT.md')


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


SRC = f'research/exhaustive_search.py (GitHub Actions research-exhaustive{_cad("research-exhaustive")})'
SRC_PUB = 'STOCK STUDIAN 자체 백테스트'      # 결론·그래프·목록 — 파일 경로는 측정 기록에만 적는다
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
    ps = [SUMMARY, TRIED, CAND]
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


@st.cache_data(ttl=600, show_spinner=False, max_entries=2)
def _load(key: tuple) -> dict:
    """장부 → 표. `key` 는 파일 수정시각(캐시 무효화용)이라 함수 안에서 쓰지 않는다."""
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
    tried, bad_t = _readl(TRIED)
    cand, bad_c = _readl(CAND)
    #   ── 옛 판을 이어 붙인다 (2026-12-23 차니: "지금 꺼 끝에 다음꺼 시작 붙이면 깔끔하게 되는거 아냐?") ──
    #   판을 올린 시장은 장부가 0칸부터 다시 쌓인다. 그 사이 화면에서 그 시장이 **통째로 사라진다**
    #   (12-23 US p3→p4 가 바로 그 경우 — 다시 재는 데 7시간이 걸린다).
    #   그래서 **새 판이 옛 판을 넘어설 때까지 옛 판 보관본을 같이 읽는다.** 넘어서면 저절로 빠진다.
    #   ⚠️ 섞은 사실을 숨기지 않는다 — 행마다 `판` 을 적고, 화면이 어느 시장이 옛 판인지 띄운다.
    old_plan = _oldplan(_mtimes_plan())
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

    # 비어 있어도 **열은 있는** 표를 돌려준다 — 뒤 구역들이 `T['market']` 을 바로 읽기 때문에
    #   빈 DataFrame() 을 주면 KeyError 가 난다(2026-12-16 실측: summary.json 만 있고 장부가
    #   없는 상태에서 화면 전체가 죽었다. guard 가 잡아 주긴 하지만 그러면 탭이 백지가 된다).
    COLS = ['uid', 'market', 'tag', '판', 'stage', 'CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수',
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
        d['stage'] = d['tag'].map({'0': 0, '1b': 1, '1c': 1, '2a': 2, '2b': 2, '3': 3,
                                   '4a': 4, '4b': 4, '4c': 4})
        d['판'] = p[0] if p.shape[1] >= 4 else None      # 옛 판을 이어 붙였을 때 행마다 구분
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
        T['facs'] = [_uid_facs(u) for u in T['uid']]          # 2026-12-18 산점도 팩터 강조용
    else:
        T['canon'] = pd.Series(dtype='object')
        T['facs'] = pd.Series(dtype='object')
    return dict(summary=S, tried=T, cand=C, bad_tried=bad_t, bad_cand=bad_c,
                old_plan=old_plan,               # 옛 판을 이어 붙인 시장 — 화면이 그 사실을 띄운다
                name2uid=name2uid, body2uid=body2uid,
                uid_n=int(T['uid'].nunique()) if len(T) else 0,
                canon_n=int(T['canon'].nunique()) if len(T) else 0, row_n=len(T))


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


# ── 정밀 격자(f1) 칸을 산점도에서 쓰기 위한 다리 ──────────────────────
#   2026-12-21 차니 — "이거 왜 5분위만 돼있음? 내가 직접 per 고르는거는?"
#   원인은 장부가 아니라 **화면**이었다. 산점도가 p2 장부(5분위 밴드)만 읽고 있었고,
#   10·20분위와 **실제 숫자 구간**은 같은 폴더의 다른 장부(f1 · research/factor_fine.py)에
#   실제로 들어 있었다(실측: 10분위 440칸 · 20분위 880 · 절대값 128 · 상한 80 · 하한 62).
#   ⚠️ 두 장부를 **섞어 그리지 않는다** — p2 의 `per:3` 은 5분위 중 4번째, f1 의 `per:3` 은
#      10·20분위 중 4번째다. 눈금을 고르면 그 장부 **하나만** 그린다(칸 수도 따로 센다).
def _nnum(x):
    """NaN·None → None. 그 밖에는 float. (pandas 가 None 을 NaN 으로 바꿔 놓기 때문)"""
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return f if np.isfinite(f) else None


def _nfmt(x) -> str:
    """12.0 → '12' · 0.5 → '0.5'. 단위는 붙이지 않는다(팩터마다 다르고 장부에 안 적혀 있다)."""
    f = _nnum(x)
    if f is None:
        return '-'
    return ('%d' % f) if abs(f - round(f)) < 1e-9 else ('%g' % f)


def _f1_rng(r) -> tuple:
    """그 칸이 덮는 **실제 값 범위** (하한, 상한). None = 제한 없음. 분위 칸은 (None, None)."""
    k = r.get('kind')
    if k == 'abs':
        return (_nnum(r.get('lo')), _nnum(r.get('hi')))
    if k == 'cap':
        return (None, _nnum(r.get('cap')))
    if k == 'flr':
        return (_nnum(r.get('cap')), None)
    return (None, None)


def _f1_name(r) -> str:
    """f1 칸 한 줄 → 사람 말. `PER 10~15` · `PER 15 이하` · `ROE 10 이상` · `PER 35~40%`."""
    nm = _fname(str(r.get('field') or ''))
    k, (a, b) = r.get('kind'), _f1_rng(r)
    if k in ('abs', 'cap', 'flr'):
        if a is not None and b is not None:
            return '%s %s~%s' % (nm, _nfmt(a), _nfmt(b))
        if a is not None:
            return '%s %s 이상' % (nm, _nfmt(a))
        if b is not None:
            return '%s %s 이하' % (nm, _nfmt(b))
        return '%s 제한 없음' % nm
    nb, bn = _nnum(r.get('nb')), _nnum(r.get('bin'))
    if nb and bn is not None:
        st1 = 100.0 / nb
        return '%s %s' % (nm, _band_txt(int(round(bn * st1)), int(round((bn + 1) * st1))))
    return nm


def _f1_scatter(F: dict, kind: str) -> pd.DataFrame:
    """f1 장부에서 한 눈금(q10·q20·num=절대값+상/하한)을 산점도가 쓰는 모양으로. 없으면 빈 틀.

    ⚠️ 성적을 여기서 다시 계산하지 않는다 — fine.jsonl 에 적힌 값을 모양만 바꿔 넘긴다.
    """
    cols = ['uid', 'market', 'kind', 'field', 'bin', 'nb', 'lo', 'hi', 'cap', 'tag', 'stage',
            'CAGR', 'MDD', 'Sharpe', '승률', '매도', 'BM_CAGR', '장세_상승', '장세_횡보', '장세_하락',
            'facs', 'name']
    d = (F or {}).get('fine')
    want = ['abs', 'cap', 'flr'] if kind == 'num' else [kind]
    if d is None or not len(d):
        return pd.DataFrame({c: pd.Series(dtype='object' if c in (
            'uid', 'market', 'kind', 'field', 'tag', 'facs', 'name') else 'float64') for c in cols})
    x = d[d['kind'].isin(want) & d['오류'].isna()].copy()
    if not len(x):
        return x.reindex(columns=cols)
    x['tag'] = 'f1|' + x['kind'].astype(str)
    x['stage'] = 1.0            # _valid 는 '자리표(0) 제외' 로 stage 를 쓴다 — f1 자리표는 kind='0' 이라 여기 없다
    x['facs'] = [(f,) if isinstance(f, str) and f else () for f in x['field']]
    x['name'] = [_f1_name(r) for _i, r in x.iterrows()]
    return x


def _f1_edges(d: pd.DataFrame, field: str) -> list:
    """그 팩터의 **장부 눈금** — 절대값 칸들의 경계값을 작은 수부터. 없으면 빈 목록."""
    x = d[(d['field'] == field) & (d['kind'] == 'abs')]
    e = set()
    for _i, r in x.iterrows():
        a, b = _f1_rng(r)
        for q in (a, b):
            if q is not None:
                e.add(q)
    return sorted(e)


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
P_QUICK = {'전체 기간': 0, '최근 10년': 10, '최근 5년': 5, '최근 3년': 3, '직접': -1}


def _yr_mod():
    sp = importlib.util.spec_from_file_location('_yr_ui', os.path.join(ROOT, 'research', 'exhaustive_years.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _ykey() -> tuple:
    fs = [os.path.join(YDIR, m + x) for m in ('KR', 'US') for x in ('.parquet', '.json')]
    return tuple(round(os.path.getmtime(p), 3) if os.path.exists(p) else 0.0 for p in fs)


@st.cache_resource(ttl=3600 * 6, max_entries=1, show_spinner=False)
def _years(key: tuple) -> dict:                      # ⚠️ 이름이 _ 로 시작하면 streamlit 캐시가 무시해 새 파일이 6시간 안 보인다
    """{시장: dict(uid=Index, A={'r': 칸×연도, …}, meta=…)}. 파일이 없거나 깨진 시장은 빠진다."""
    out = {}
    for m in ('KR', 'US'):
        try:
            meta = json.load(open(os.path.join(YDIR, m + '.json'), encoding='utf-8'))
            d = pd.read_parquet(os.path.join(YDIR, m + '.parquet'))
            A = {c: d[[f'{c}{y}' for y in meta['years']]].to_numpy() for c in ('r', 'hi', 'lo', 'dd', 'n')}
            out[m] = dict(uid=pd.Index(d['uid']), A=A, meta=meta)
        except Exception:
            continue
    return out


def _period_pick(Y: dict, mkts: list) -> tuple:
    """기간 한 줄. 돌려주는 것 = (y0, y1) 또는 (None, None) = 전체 기간."""
    ys = sorted({y for m in mkts if m in Y for y in Y[m]['meta']['years']})
    if len(ys) < 3:
        st.caption(f"📅 기간 필터 — {' · '.join(MK[m] for m in mkts)}은(는) 연도별 자료가 아직 없어 전체 기간만 봅니다.")
        return None, None
    c = st.columns([2.4, 2.6], vertical_alignment='center')
    q = c[0].segmented_control('기간', list(P_QUICK), default='전체 기간', key='exh_per',
                               help='고른 기간만 떼어 요약 표·산점도·전략 목록을 모두 다시 계산합니다. '
                                    '연도는 달력 기준이고 올해도 한 해로 셉니다.') or '전체 기간'
    n = P_QUICK[q]
    if n == 0:
        return None, None
    if n > 0:
        y0 = max(ys[0], ys[-1] - n + 1)
        c[1].caption(f'**{y0} ~ {ys[-1]}년**')
        return y0, ys[-1]
    a, b = c[1].columns(2)
    y0 = a.selectbox('시작 연도', ys, index=max(0, len(ys) - 5), key='exh_per_y0')
    y1 = b.selectbox('끝 연도', [y for y in ys if y >= y0], index=len([y for y in ys if y >= y0]) - 1, key='exh_per_y1')
    return y0, y1


def _apply_period(D: dict, Y: dict, y0: int, y1: int) -> tuple:
    """장부 D 를 [y0, y1] 성적으로 바꾼 사본 + 시장별 안내. 아래 화면은 이 사본을 그대로 읽는다.

    구간 값을 다시 만들 수 없는 것(샤프·승률·장세 초과)과 연도별 자료가 없는 칸은 **빈칸**이다(전체 기간 값을 섞지 않는다).
    """
    YR, T, base, info = _yr_mod(), D['tried'].copy(), {}, []
    T['전체CAGR'], T['전체MDD'] = T['CAGR'], T['MDD']
    new = {c: np.full(len(T), np.nan) for c in ('CAGR', 'MDD', '매도')}
    mk, uid = T['market'].to_numpy(), T['uid'].to_numpy()
    for m, y in Y.items():
        meta, ys = y['meta'], y['meta']['years']
        a, b = max(y0, ys[0]), min(y1, ys[-1])
        if a > b:
            continue
        days = YR.span_days(meta, a, b)
        cg, md, n = YR.period(y['A'], ys, a, b, days)
        at = np.flatnonzero(mk == m)
        ix = y['uid'].get_indexer(uid[at])
        ok = ix >= 0
        for c, val in (('CAGR', cg), ('MDD', md), ('매도', n)):
            new[c][at[ok]] = np.round(val[ix[ok]], 2)
        k = y['uid'].get_indexer([u for u, s in zip(uid[at], T['stage'].to_numpy()[at]) if s == 0])
        bb = {c: np.array([[meta['bench'][str(v)][j] for v in ys]]) for j, c in enumerate(('r', 'hi', 'lo', 'dd'))}
        bc, bd, _ = YR.period(dict(bb, n=np.zeros((1, len(ys)), int)), ys, a, b, days)
        base[m] = {'BM_CAGR': round(float(bc[0]), 2), 'BM_MDD': round(float(bd[0]), 2)}
        if len(k) and k[0] >= 0:
            base[m].update(CAGR=round(float(cg[k[0]]), 2), MDD=round(float(md[k[0]]), 2))
        info.append(dict(market=m, 시작=meta['base'][str(a)], 끝=meta['last'][str(b)], 있음=int(ok.sum()), 전체=len(at),
                         얇음=int((np.nan_to_num(T['매도'].to_numpy(float)[at[~ok]]) < 30).sum()), **base[m]))
    for c, val in new.items():
        T[c] = val
    for c in ('Sharpe', '승률', '장세_상승', '장세_횡보', '장세_하락', '점수', 'Calmar', 'BM_CAGR'):
        if c in T:
            T[c] = np.nan
    S = dict(D['summary'] or {})
    S['검증'] = dict(S.get('검증') or {}, 기준선=base)
    S['기간'] = [y0, y1]
    C = D.get('cand')                            # 자료가 없는 시장의 기준선을 후보 장부(전체 기간)에서 되찾지 않게
    C = C[C['stage'] != 0] if isinstance(C, pd.DataFrame) and 'stage' in C else C
    return dict(D, tried=T, cand=C, summary=S), info


def _period_note(info: list, mkts: list):
    """기간을 골랐을 때 한 번만 보이는 설명 — 실제로 잰 날짜, 지수, 빠진 칸."""
    for x in info:
        miss = x['전체'] - x['있음'] - x['얇음']
        st.caption(f"📅 **{MK[x['market']]} {x['시작']} ~ {x['끝']}** · 지수 연 {_fmt(x['BM_CAGR'], 1)}%, 낙폭 {_fmt(x['BM_MDD'], 1)}% · "
                   f"출발 규칙 연 {_fmt(x.get('CAGR'), 1)}%, 낙폭 {_fmt(x.get('MDD'), 1)}% · {x['있음']:,}칸 계산"
                   + (f' · **아직 계산 안 된 칸 {miss:,}개는 빠져 있습니다**' if miss > 0 else ''))
    none = [MK[m] for m in mkts if m not in {x['market'] for x in info}]
    if none:
        st.caption(f"⚠️ {' · '.join(none)}은(는) 이 기간의 연도별 자료가 없어 아래 화면에서 빠집니다.")
    st.caption('전체 기간을 계속 돌리던 중 **그 기간만 떼어 낸** 성적입니다. 해당 시점에 신규 개시한 경우의 성과는 목록 하단 「정확히 다시 재기」에 있습니다. '
               '샤프·승률·장세별 초과는 기간별 자료가 없어 비웁니다. '
               '손절은 정한 가격에 바로 팔린 것으로 계산해, 종가로 판정하는 실제 매매보다 좋게 나올 수 있습니다. '
               '⚠️ 기간을 골라 가며 1등을 찾으면 **우연히 그 기간에만 맞은 전략**이 올라오기 쉽습니다 — 전체 기간 성과를 병행 확인해야 합니다.')


AXES = {
    'max_pos':   ('📦 담기', '최대 보유 종목 수', '%s종목', ''),
    'max_w':     ('📦 담기', '종목당 최대 비중', None, ''),
    'weight':    ('📦 담기', '비중 정하는 법', None, ''),
    'max_new':   ('📦 담기', '한 주에 새로 담는 최대 종목', '%s종목', '0 = 제한 없음'),
    'init':      ('📦 담기', '처음 투입 비중', None, ''),
    'trim':      ('📦 담기', '비중이 넘치면', None, ''),
    'rebalance': ('🔁 주기', '다시 고르는 주기', '%s주', '1주 = 매주 · 4주 ≈ 한 달 · 13주 ≈ 한 분기'),
    'trail':     ('🚪 내보내기', '고점 대비 트레일 손절', '-%s%%', '0 = 안 씀'),
    'min_hold':  ('🚪 내보내기', '최소 보유', '%s주', '0 = 제한 없음'),
    'cooldown':  ('🚪 내보내기', '판 뒤 재매수 금지', '%s주', '0 = 바로 가능'),
    'rank_out':  ('🚪 내보내기', '순위 밖이면 매도', '%s위 밖', '0 = 안 씀'),
    'index_ma':  ('🚪 내보내기', '지수 n주선 아래면 비우기', '%s주선', '0 = 안 씀'),
    'ma_entry':  ('🚪 내보내기', 'n주선 위에서만 진입', '%s주선', '0 = 안 씀'),
}
AXV = {'weight': {'equal': '균등', 'inv_vol': '변동성 역수', 'mcap': '시가총액', 'rank': '순위'},
       'trim': {'target': '목표 비중까지 줄임', 'cap': '상한까지 줄임', 'none': '그대로 둠'}}


@st.cache_data(ttl=3600, show_spinner=False)
def _arch_axis_count() -> int:
    """보관본(archive_p2)에 **실제로 있는** 포트폴리오 규칙 칸 수. 파일에서 센다 — 외우지 않는다."""
    f = os.path.join(DIR, 'archive_p2', 'tried.jsonl')
    if not os.path.exists(f):
        return 0
    n = 0
    try:
        with open(f, encoding='utf-8') as fh:
            for line in fh:
                i = line.find('"uid"')
                if i < 0:
                    continue
                j = line.find('|', i)
                if j > 0 and line[j + 1:j + 2] == '4':
                    n += 1
    except Exception:
        return 0
    return n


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
    """운용 규칙을 짧은 말로 — `max_pos=3,trail=35` → '3종목 · 고점 -35% 매도'. 바꾼 축이 없으면 '기본'."""
    short = {'max_pos': '%s', 'max_w': '종목당 %s', 'rebalance': '%s마다 교체', 'trail': '고점 %s 매도'}
    out = []
    for k, val in _uid_axes(uid).items():
        lab = _ax_label(k, val)
        off = val == '0' and AXES[k][3].startswith('0 = ')
        out.append(short[k] % lab if k in short and not off else f'{AXES[k][1]} {lab}')
    return ' · '.join(out) or '기본'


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
    """측정 구간의 지수 최대 낙폭(주말 종가). 미국은 배당 포함 지수 — 엔진의 비교 지수와 같다(−31.7% 일치 확인)."""
    try:
        c = {'KR': 'KOSPI', 'US': 'SPXTR'}[market]
        x = pd.read_parquet(os.path.join(ROOT, 'data', 'research', 'macro_long_px.parquet'), columns=[c])[c].dropna()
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
    man, by = N['man'], N['by']

    st.markdown('선별 조건과 포트폴리오 운용 규칙의 조합을 **사전 선별 없이 전수 측정**하여, '
                '유효 조합과 기각 조합을 동일 기준으로 기록합니다.')

    # ── 지표 카드 3장 — `_kpi` 와 겹치지 않는 세 가지
    c = st.columns(3)
    end = man.get('end')
    sp = man.get('start') if isinstance(man.get('start'), dict) else {}
    yrs = []
    for k in ('KR', 'US'):
        if sp.get(k) and end:
            try:
                yrs.append(f"{MK[k]} {(pd.Timestamp(end) - pd.Timestamp(sp[k])).days / 365.25:.1f}년")
            except Exception:
                pass
    c[0].metric('측정 구간', f'~ {end}' if end else '확인 불가',
                ' · '.join(yrs) or '시작일 확인 불가', delta_color='off',
                help='시장별 측정 시작일이 다릅니다 — 미국 패널이 한국보다 짧습니다. '
                     '두 시장의 성과를 나란히 비교할 때 이 차이를 고려해야 합니다.')
    tot = {m: sum(v.values()) for m, v in by.items()}
    c[1].metric('측정 조합', f"{sum(tot.values()):,}", 
                ' · '.join(f'{MK.get(m, m)} {n:,}' for m, n in sorted(tot.items())) or '-',
                delta_color='off', help='장부에 기록된 고유 조합 수. 표본이 얇은 조합을 포함한 전체입니다.')
    cov = (N['rf'].get('cov') or {})
    #   2026-12-24 — 처음엔 `pcts.split()[-1]` 로 마지막 시장의 비율을 큰 숫자에 썼다.
    #   시장이 둘이면 **한쪽 비율을 전체인 양** 적는 셈이라 거짓말이 된다 → 합계로 낸다.
    _cn = sum(int(v.get('n') or 0) for v in cov.values())
    _ca = sum(int(v.get('all') or 0) for v in cov.values())
    pcts = ' · '.join(f"{MK.get(k, k)} {v.get('pct')}%" for k, v in sorted(cov.items()) if v.get('all'))
    c[2].metric('최신 기준 재측정', f'{_cn / _ca * 100:.1f}%' if _ca else '대기',
                pcts or '아직 재측정된 조합 없음', delta_color='off',
                help='고정 종료일로 측정한 조합을 그 시장 패널의 최신 종료일로 다시 측정한 비율입니다. '
                     '주 단위로 누적되며, 재측정된 조합은 전략 목록에 최신 성과 열이 붙습니다.')
    tsrc(SRC, asof=_asof(D))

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
    _T = {'1b': '단일 팩터 · 5분위', '1c': '단일 팩터 · 단측 임계',
          '2a': '2팩터 · 전 쌍 × 5×5 구간', '2b': '3팩터 · 지배 쌍 × 잔여 팩터',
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
        tsrc(SRC + ' · 측정 조합 수(고유 uid)', asof=_asof(D))
        st.dataframe(pd.DataFrame(rows), hide_index=True, filters=False,
                     column_config={c0: _num(c0, '%d') for c0 in ('🇰🇷 한국', '🇺🇸 미국')})
    st.caption(f'팩터 {N["fields"]}개의 **전 쌍**을 5×5 구간으로 측정했습니다. '
               '밸류에이션 지표는 분위뿐 아니라 **실제 값 구간**(PER·PBR·PSR 등)으로도 나누어 측정합니다 — '
               '분위는 "유니버스 내 순위", 절대값은 "실제 배수"로 질문이 다르기 때문입니다. '
               '측정되지 않은 구간은 전략 목록에 나타나지 않으며, 추정값으로 채우지 않습니다.')

    # ── 조건 변경 — 차니가 요구한 '필터를 바꿔도 바로 본다'
    st.markdown('##### 조건 변경')
    st.caption('장부는 조회 전용이 아닙니다. 아래 세 경로로 조건을 바꾸어 결과를 즉시 재산출할 수 있습니다.')
    b = st.columns(3)
    for col, (lab, sec, txt) in zip(b, (
            ('🗺️ 결과 지도', '🗺️ 결과 지도', '측정 구간·시장·단계·최소 매도 건수 변경 시 해당 조건 기준으로 재산출'),
            ('🧩 팩터별 보기', '🧩 팩터별 보기', '단일 팩터의 분위·절대값·상하한·2·3팩터 조합 상세'),
            ('🧪 직접 돌리기', '🧪 직접 돌리기', '장부 미수록 조건의 즉시 측정 — 범위·결합식·운용 규칙 지정'))):
        if col.button(lab, key=f'exh_brief_go_{sec}', width='stretch'):
            st.session_state['lab_sec'] = sec
            st.rerun()
        col.caption(txt)

    # ── 해석상 한계 — 접되 비우지 않는다
    st.markdown('##### 해석상 한계 — 본 측정이 증명하지 않는 것')
    with st.container():
        lim = ['**배당 미반영** — 가격 수익률 기준입니다.',
               '**단일 패널 측정** — 동일 데이터 패널 한 벌로 측정했습니다. '
               '최신 기준 재측정이 전 조합을 덮기 전까지 교차 검증은 부분적입니다.',
               '**고정 종료일** — 전 조합이 동일 종료일로 측정되어 상호 비교가 가능한 대신, '
               '최신 구간은 재측정 이후 반영됩니다.',
               '**생존편향** — 상장폐지 종목을 포함하나, 편향 규모는 부도율 가정에 따라 달라집니다.',
               '**시장별 구간 상이** — 미국 패널이 한국보다 짧아, 두 시장의 성과를 동일 선상에서 '
               '비교할 수 없습니다.']
        if (man.get('plans') or {}) and (man.get('plan_was') or {}):
            lim.append('**재측정 진행 중인 시장** — 계획표가 갱신된 시장은 옛 판 결과를 함께 표시합니다. '
                       '표의 `판` 열로 구분되며, 판이 다른 조합은 상호 비교 대상이 아닙니다.')
        for x in lim:
            st.markdown(f'- {x}')
        st.caption('개별 조합에 대한 과적합 검증(PBO·DSR)은 **🔎 해석과 신뢰도 점검**에 단계 단위로 기록되어 '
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
    over, par = 0, 0
    for m in ('KR', 'US'):
        vm = _valid(T[T['market'] == m], ms) if len(T) else T
        bm = _baseline(D, m).get('BM_CAGR')
        if len(vm) and bm is not None and np.isfinite(float(bm)):
            over += int((vm['CAGR'] > float(bm)).sum())
        if len(vm):
            par += int(len(_pareto(vm)))

    # 2026-12-21 차니 — "쓸데없는 중복 숫자 모두 삭제". 실측 중복: 실행 30,534 = 고유 30,534(같은 수) ·
    #   한국 8,375 + 미국 22,159 = 또 30,534 · 유효 30,162 가 세 번 · 진행률 100% = 남은 0개.
    #   → 카드는 **서로 다른 뜻 세 개**만. 다만 '실행 ≠ 고유 ≠ 유효' 구분은 지우지 않고(그 셋을 같은 뜻으로
    #     취급하지 말라는 것도 차니 지시다) 아래 '자세히' 로 내린다 — 카드에서 안 겹치게, 뜻은 남게.
    kr_v = len(_valid(T[T['market'] == 'KR'], ms)) if len(T) else 0
    us_v = len(_valid(T[T['market'] == 'US'], ms)) if len(T) else 0
    c = st.columns(3)
    c[0].metric(f'돌린 전략 (매도 {ms}건 이상)', f'{len(vall):,}개', f'🇰🇷 {kr_v:,} · 🇺🇸 {us_v:,}', delta_color='off',
                help='표본이 얇아 성적을 말할 수 없는 칸과 자리표를 뺀 수. 아래 화면의 모든 수치는 이 조합들에서 산출됩니다.')
    c[1].metric('지수를 넘은 칸', f'{over:,}개', f'{over / max(1, len(vall)) * 100:.1f}% — 검증 통과가 아닙니다',
                delta_color='off',
                help='벤치마크 초과는 **통계적 검증 통과가 아닙니다.** 시행 횟수가 많아지면 우연으로 초과하는 조합이 발생합니다.')
    c[2].metric('파레토 최전선', f'{par:,}개', 'CAGR·MDD 동시 비교', delta_color='off',
                help='우월한 조합이 존재하지 않는 조합(수익률이 더 높으면서 낙폭도 더 얕은 조합이 없음). 시장별로 집계한 뒤 합산한 값입니다.')

    # 뜻이 다른 나머지 숫자(실행 ≠ 고유 ≠ 유효)와 단계별 진행표 — 카드 밖, 접어서
    st.markdown('##### 실행 · 고유 조합 · 단계별 진행')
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
    if done_sum is not None and int(done_sum) != live_n:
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
        n_over = int((v['CAGR'] > bmv).sum())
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
        out.append(dict(m=m, n=int(len(v)), med=float(v['CAGR'].median()) if len(v) else None, bm=c, bd=d,
                        over=int((v['CAGR'] > c).sum()) if c is not None else None,
                        win=int(((v['CAGR'] > c) & (v['MDD'] > d)).sum()) if c is not None and d is not None else None))
    return out


def _headline(D: dict, mkts: list, min_sell: int, info: list, tsrc):
    """맨 위 = 결론 한 문장 + 시장별 비교표(2026-12-25 차니 — "이게 증권사 리포트 양식이야"). 작업 기록은 화면 맨 아래."""
    X = _market_facts(D, mkts, min_sell)
    n = sum(x['n'] for x in X)
    known = [x for x in X if x['win'] is not None and x['n']]
    if known:
        k, w = sum(x['n'] for x in known), sum(x['win'] for x in known)
        st.markdown(f'### 전략 {k:,}개 중 지수보다 많이 벌고 덜 잃은 전략은 {w:,}개 ({w / k * 100:.1f}%)')
    else:
        st.markdown(f'### 전략 {n:,}개 측정 — 지수 비교값 확인 불가')
    st.markdown('종목 선정 조건과 운용 규칙을 바꿔 가며 과거 주가로 측정한 결과입니다. '
                '**지수 초과는 검증 통과가 아닙니다** — 수만 개를 측정하면 우연히 넘는 전략도 나옵니다.')
    man, span = _manifest(), {x['market']: (x['시작'], x['끝']) for x in info}
    f1 = lambda v: '확인 불가' if v is None else f'{v:.1f}%'
    rows = []
    for x in X:
        a, b = span.get(x['m']) or ((man.get('start') or {}).get(x['m']), man.get('end'))
        win = '확인 불가' if x['win'] is None else f"<b>{x['win']:,}개</b> ({x['win'] / max(1, x['n']) * 100:.1f}%)"
        rows.append((MK[x['m']], f'{str(a)[:7]} – {str(b)[:7]}' if a and b else '확인 불가',
                     f1(x['bm']), f1(x['bd']), f1(x['med']), f"{x['n']:,}개", win))
    head = ('시장', '측정 기간', '지수 연 수익률', '지수 최대 낙폭', '전략 중앙값(연)', '측정한 전략', '지수보다 우수한 전략')
    td = lambda v, i, tag: (f"<{tag} style='padding:9px 12px;text-align:{'left' if i < 2 else 'right'};white-space:nowrap;"
                            + ("font-weight:600;color:#6B7280;font-size:12px;border-bottom:1px solid #CBD5E1" if tag == 'th'
                               else "border-bottom:1px solid #EEF1F5") + f"'>{v}</{tag}>")
    st.html("<div style='overflow-x:auto;background:#fff;border-radius:12px;padding:4px 8px'>"
            "<table style='width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums'>"
            f"<tr>{''.join(td(h, i, 'th') for i, h in enumerate(head))}</tr>"
            + ''.join(f"<tr>{''.join(td(v, i, 'td') for i, v in enumerate(r))}</tr>" for r in rows) + '</table></div>')
    old = [MK.get(k, k) for k in _oldplan(_mtimes_plan())]
    st.caption('우수 = 지수보다 수익률이 높고 낙폭도 얕은 전략 · 과거 성적이며 앞으로의 수익을 보장하지 않습니다.'
               + (f" · {' · '.join(old)}은 새 자료로 재측정 중이며 끝날 때까지 이전 측정 결과를 표시합니다." if old else ''))
    tsrc(SRC_PUB, asof=_asof(D))


def _stage_pbo(D: dict, tsrc):
    """단계별 PBO·DSR 표 — 2026-12-21 `_by_market` 에서 떼어 ⚠️ 신뢰도 접기 안으로 옮겼다.
    요약 테이블과 산점도 사이에 표가 하나 더 끼어 산점도가 화면 밖으로 밀렸기 때문이다
    (차니: 요약 테이블 **바로 아래**에 표 · 산점도는 무조건 있어야 한다)."""
    stages = ((D['summary'].get('검증') or {}).get('단계') or {}) if isinstance(D['summary'].get('검증'), dict) else {}
    if not stages:
        st.caption('단계별 PBO·DSR 기록이 없습니다.')
        return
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
    st.caption('이 표의 PBO·DSR 은 **해당 (시장 × 단계) 전체에 대한 단일 값**이며, 개별 전략의 합격 증명이 아닙니다. '
               '세 숫자가 다르다: `시도 N` = 실제로 돌린 칸(DSR 이 깎는 분모) · `PBO 표본` = 월간 곡선을 남긴 '
               '무작위 표본 · `월 수` = CSCV 가 16조각으로 자른 달 수.')


def _picked(ev, D: dict, EX, tsrc, src: pd.DataFrame | None = None, fasof: str = '미상'):
    """산점도에서 **누른 점** 하나를 아래에 펼친다(2026-12-18).

    `src` 를 주면 그 표에서 찾는다 — 정밀 격자(f1) 눈금으로 그릴 때 쓴다(uid 가 p2 장부에 없다).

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
    T = D['tried'] if src is None else src
    r = T[T['uid'] == uid]
    if not len(r):
        st.caption(f'`{uid}` — 장부에서 찾지 못했습니다.')
        return
    r = r.iloc[0]
    m = r['market']
    _f1 = isinstance(uid, str) and uid.startswith('f1|')
    short, human = (str(r.get('name') or uid), str(r.get('name') or uid)) if _f1 else _label(uid, EX)
    st.markdown('---')
    # ⚠️ `~` 를 그대로 쓰면 markdown(GFM)이 **취소선**으로 먹는다 — '60~80분위 + PBR 80~100분위' 가
    #    화면에서 '6080분위 … 80100분위' 로 나왔다(2026-12-18 실측). 제목에서는 escape 한다.
    st.markdown(f"### 🔎 {MK.get(m, m)} · {human.replace('~', chr(92) + '~')}")
    st.code(uid, language=None)
    b = _baseline(D, m)
    bm = b.get('BM_CAGR')
    c = st.columns(6)
    c[0].metric('CAGR', f"{_fmt(r['CAGR'], 2)}%")
    c[1].metric('MDD', f"{_fmt(r['MDD'], 2)}%")
    c[2].metric('샤프', _fmt(r['Sharpe'], 2))
    c[3].metric('매도', f"{int(r['매도']):,}건" if np.isfinite(r['매도']) else '-')
    c[4].metric('승률', f"{_fmt(r['승률'], 1)}%")
    c[5].metric('지수대비', f"{_fmt(float(r['CAGR']) - float(bm), 2)}%p"
                if bm is not None and np.isfinite(float(bm or np.nan)) and np.isfinite(r['CAGR']) else '-')
    g = st.columns(3)
    for i, nm in enumerate(('상승', '횡보', '하락')):
        g[i].metric(f'{nm}장 초과', f"{_fmt(r['장세_' + nm], 2)}%p")
    # 파레토 여부 — 산점도와 같은 정의(시장별)로 다시 묻는다
    try:
        _vm = _valid(T, 0)
        inf = uid in set(_pareto_mk(_vm[_vm['market'] == m])['uid'])
    except Exception:
        inf = None
    if _f1:                                  # 정밀 격자 칸 — 단계·PBO 는 p2 계획표의 것이라 여기에 없다
        st.caption(('🏅 **파레토 앞면** — 해당 시장 내에서 두 축 모두 우월한 조합이 없습니다. ' if inf else '')
                   + '정밀 격자(f1) 조합입니다 — 팩터 **하나**만 적용하여 측정한 조합이므로 p2 계획표의 단계·PBO 가 없습니다. '
                   + '백테스트 끝날이 돌린 날이라 칸마다 측정창이 다르다(R1).')
        tsrc(SRC_F, asof=fasof)
        return
    # 측정일 — tried.jsonl 은 run 을 적지 않는다(R1). cand.jsonl 에 같은 uid 가 있으면 거기서 가져온다.
    when = None
    C = D.get('cand')
    if C is not None and len(C) and 'run' in C.columns:
        q = C[C['uid'] == uid]
        if len(q):
            when = str(q.iloc[0].get('run') or '') or None
    st.caption(
        ('🏅 **파레토 앞면** — 해당 시장 내에서 두 축 모두 우월한 조합이 없습니다. ' if inf else '')
        + f"단계 {STAGE_TXT.get(int(r['stage']) if np.isfinite(r['stage']) else -1, '-')} · "
        + (f'측정일 {_run_dt(when).strftime("%Y-%m-%d %H:%M") if _run_dt(when) is not None else when}'
           if when else '**측정일 기록 없음** — `tried.jsonl` 에는 측정 일자가 기록되지 않습니다')
        + '. 백테스트 끝날이 돌린 날이라 칸마다 측정창이 다르다(R1).')
    S = (D.get('summary') or {})
    sk = (S.get('검증') or {}).get('단계') or {}
    _sn = int(r['stage']) if np.isfinite(r['stage']) else -1
    key = f'{m}/{_sn}단계'                               # summary.json 의 열쇠 = 'KR/1단계'(짧은 쪽)
    sv = sk.get(key) or {}
    if sv:
        pb = (sv.get('PBO') or {}).get('pbo')
        ds = (sv.get('DSR') or {}).get('dsr')
        st.caption(f'이 칸이 속한 **{MK.get(m, m)} {key.split("/")[-1]} 전체**의 PBO {_fmt(pb, 3)} · DSR {_fmt(ds, 3)} — '
                   '**개별 전략 하나의 합격 증명이 아닙니다.** 개별 검증(종목 반분할)을 받은 전략은 '
                   '🔎 해석과 신뢰도 점검의 결선 표에만 있습니다.')
    tsrc(SRC, asof=_asof(D))


# ── 구역 3. 성과 분포 (차트) ────────────────────────────────────────
def _ptxt(period: tuple) -> str:
    return f' · {period[0]}\\~{period[1]}년' if period and period[0] else ''


def _charts(D: dict, mkts: list, stages: list, min_sell: int, tsrc, F: dict | None = None,
            period: tuple = (None, None)):
    T = D['tried']
    if not len(T):
        st.info('아직 읽을 장부가 없습니다. `research/exhaustive_search.py` 가 한 번도 돌지 않았거나 결과가 비어 있습니다.')
        return
    v = _valid(T, min_sell)
    v = v[v['market'].isin(mkts)]
    if stages:
        v = v[v['stage'].isin(stages)]
    if not len(v):
        st.info('고른 조건에 해당하는 칸이 없습니다. 시장·단계·최소 매도 건수 조건의 완화가 필요합니다.')
        return

    EX = _ex()
    # (파레토 앞면은 눈금·필터가 정해진 뒤 아래에서 구한다 — 여기서 미리 구하면 f1 눈금에서 어긋난다)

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
    fcnt = collections.Counter()
    if 'facs' in v.columns:
        for t in v['facs']:
            for f in (t or ()):
                fcnt[f] += 1
    # 2026-12-21 차니 — "필터가 너무 안 이뻐 · or 이랑 and 조건으로 걸기 너무 불편한 구조야 ·
    #                     괄호 안에 숫자 빼고 콤팩트하게"
    #   ① 팩터를 **여러 개** 고르고 **AND/OR** 로 묶는다(전에는 한 개만 골라졌다).
    #   ② 고르는 칸의 라벨에서 '(4,367칸)' 을 뺐다 — 칸 수는 아래 제목·설명에 한 번만 적는다.
    #   ③ 고른 게 없으면 한 줄 전체가 팩터 칸이다(오른쪽 흰 공백을 없앴다). 구간은 접은 칸 안으로.
    #   ⚠️ **임의의 n1·n2 는 둘 수 없다** — 장부에는 실제로 돌린 칸만 있고, 'PER 12~17배' 처럼
    #      돌리지 않은 구간의 성적은 없다. 지어내면 안 된다. 이 장부(p2)에 있는 건 **5분위 밴드**와
    #      단측 임계 18종뿐이고, 22개 팩터가 **전부 같은 격자**다(실측: 조건 모양 1종).
    #      실제 숫자 구간(PER 10~15배)은 **다른 판**(f1 정밀 격자, 8개 팩터)에 있고
    #      🧩 팩터별 보기 → 💲 절대값 에서 본다.
    _fopts = [f for f, _n in sorted(fcnt.items(), key=lambda kv: (-kv[1], kv[0]))]
    # 2026-12-21 차니 — "필터는 첫번째 이미지처럼 각 항목에 대해 **체크박스** 형태로".
    #   드롭다운(multiselect)은 펼치면 목록이 그래프를 덮는다(12-20 폰·12-21 PC 실측).
    #   🔬 연구실 '➕ 지표 고르기'(ui_quant._filter_bar)와 **같은 모양**: popover 안에 관점별 체크박스.
    #   체크 상태는 session_state 에 있으니 위젯을 만들기 전에 읽어 한 줄의 칸 수를 먼저 정한다.
    _grp = _fgroups(_fopts)
    _ck = lambda k: 'exh_sc_ck|%s' % k
    fsel = [f for f in _fopts if st.session_state.get(_ck(f))]
    # 2026-12-21 차니 — "이거 왜 5분위만 돼있음? 내가 직접 per 고르는거는?"
    #   **눈금을 고르게 한다.** 5분위 = p2 장부, 10·20분위 / 숫자(실제 값) = f1 정밀 격자 장부.
    #   위젯을 만들기 **전에** session_state 에서 읽는다 — 한 줄의 칸 수가 눈금에 따라 달라진다.
    _HAVE = {'10분위': 'q10', '20분위': 'q20', '숫자(실제 값)': 'num'}
    _gopt = ['5분위'] + [g for g, k in _HAVE.items() if len(_f1_scatter(F, k))]
    gran = st.session_state.get('exh_sc_gran') or '5분위'
    if gran not in _gopt:
        gran = '5분위'
    _p2 = (gran == '5분위')
    # 포트폴리오 규칙 축 — 장부 4단계에 실제로 있는 축·값만(2026-12-21 차니).
    _axv = collections.defaultdict(collections.Counter)
    if _p2:
        for _u in v['uid']:
            for _k, _val in _uid_axes(_u).items():
                _axv[_k][_val] += 1
    _akey = lambda k: 'exh_sc_ax|%s' % k
    asel = {k: [x for x in (st.session_state.get(_akey(k)) or []) if x in _axv[k]]
            for k in _axv if st.session_state.get(_akey(k))}
    asel = {k: x for k, x in asel.items() if x}
    anysel = bool(fsel) or bool(asel)
    _cw = [3.4]
    if _p2:                                   # ⚠️ 2026-12-22 차니 — "연구실 필터에 포트폴리오 팩터 빠져있던데"
        _cw.append(2.8)                       #   빠진 이유는 코드가 아니라 **장부**다(아래 _axv 빈 경우 참조).
                                              #   4단계 칸이 없어도 칸은 **그대로 두고** 왜 비었는지 적는다.
    if len(_gopt) > 1:
        _cw.append(2.3)
    if _p2 and (len(fsel) + len(asel)) >= 2:
        _cw.append(1.3)
    if _p2 and anysel:
        _cw.append(1.4)
    if len(_cw) == 1:
        _cw = [8.0]
    _cs = st.columns(_cw, vertical_alignment='center')
    _ci = 1                                      # 다음에 쓸 칸 번호 — 칸 수가 상황마다 달라서 손으로 세지 않는다
    with _cs[0]:
        _pl = ' · '.join(_fname(f) for f in fsel[:3]) + (' 외 %d' % (len(fsel) - 3) if len(fsel) > 3 else '')
        with st.popover('🧩 팩터 고르기' if not fsel else '🧩 팩터 %d개 — %s' % (len(fsel), _pl),
                        use_container_width=True):
            st.caption('고른 팩터를 **쓴 칸**만 남깁니다. 여러 개 고르면 AND/OR 로 묶입니다.')
            _gc = st.columns(len(_grp))
            for _col, (_g, _ks) in zip(_gc, _grp.items()):
                _col.markdown('**%s**' % _g)
                for _k in _ks:
                    _col.checkbox(_fname(_k), key=_ck(_k))
            if fsel and st.button('전체 해제', key='exh_sc_clr'):
                for _k in fsel:
                    st.session_state[_ck(_k)] = False
                st.rerun()
    if _p2:
        with _cs[_ci]:
            _ap = ' · '.join('%s %s' % (AXES[k][1], '/'.join(_ax_label(k, x) for x in xs))
                             for k, xs in list(asel.items())[:2])
            with st.popover('⚙️ 포트폴리오 규칙' if not asel else '⚙️ %s%s' % (
                    _ap[:38], ' 외 %d' % (len(asel) - 2) if len(asel) > 2 else ''),
                    use_container_width=True):
                st.caption('장부 **4단계**에서 규칙 하나씩 바꿔 돌려 본 칸입니다 — 담는 법(종목 수·비중)과 '
                           '**다시 고르는 주기**, **자동 매도** 조건. 여기 보이는 값이 **실제로 돌려 본 값 전부**입니다.')
                if not _axv:
                    #   2026-12-22 — 이 칸이 **사라졌던** 자리다. 원인은 코드가 아니라 장부:
                    #   측정이 p2 → p3 로 바뀌었고 p3 는 아직 2단계(팩터 조합)를 돌고 있어
                    #   4단계 칸이 0개다(실측 p3 태그: 0·1b·1c·2a·2b). 전에는 칸 자체를 안 그려서
                    #   "기능이 없어진 것" 처럼 보였다 — 이제 칸은 두고 이유를 적는다.
                    _n4 = _arch_axis_count()
                    st.info('⏳ **이번 측정(p3)은 아직 4단계까지 오지 않았습니다.** 지금은 2단계(팩터 조합)를 '
                            '돌고 있고, 포트폴리오 규칙은 그 다음입니다. 고를 값이 생기면 이 자리에 **실제로 '
                            '돌려 본 값만** 나옵니다.'
                            + (f'\n\n이전 측정(p2)에는 규칙 칸이 **{_n4:,}개** 있습니다. 측정 구간·패널이 지금과 '
                               '달라(KR 2017-07~ · US 2014-04~, 패널도 과거 데이터 통합 전) **같은 표에 섞지 '
                               '않습니다** — 보관본은 `results/exhaustive/archive_p2/` 에 있습니다.' if _n4 else ''))
                _gk = {}
                for _k in _axv:
                    _gk.setdefault(AXES[_k][0], []).append(_k)
                for _g in ('📦 담기', '🔁 주기', '🚪 내보내기'):
                    if _g not in _gk:
                        continue
                    st.markdown('**%s**' % _g)
                    for _k in sorted(_gk[_g], key=lambda x: -sum(_axv[x].values())):
                        _ov = sorted(_axv[_k], key=lambda x, _kk=_k: _ax_sort(_kk, x))
                        _hint = AXES[_k][3]
                        st.pills(AXES[_k][1] + (' — %s' % _hint if _hint else ''), _ov,
                                 selection_mode='multi', key=_akey(_k),
                                 format_func=lambda x, _kk=_k: _ax_label(_kk, x))
                if asel and st.button('규칙 전체 해제', key='exh_sc_axclr'):
                    for _k in list(asel):
                        st.session_state[_akey(_k)] = []
                    st.rerun()
        _ci += 1
    if len(_gopt) > 1:
        with _cs[_ci]:
            gran = st.segmented_control('눈금', _gopt, default='5분위', key='exh_sc_gran',
                                        label_visibility='collapsed',
                                        help='5분위 = 계획표(p2) 장부 · 10·20분위와 숫자(실제 값) = 정밀 격자(f1) 장부. '
                                             '두 장부는 섞지 않습니다 — 고른 눈금의 칸만 그립니다.') or '5분위'
            _p2 = (gran == '5분위')
        _ci += 1
    logic = 'AND'
    if _p2 and (len(fsel) + len(asel)) >= 2 and _ci < len(_cs):
        with _cs[_ci]:
            logic = st.segmented_control('묶기', ['AND', 'OR'], default='AND',
                                         key='exh_sc_logic', label_visibility='collapsed') or 'AND'
        _ci += 1
    mode = '강조'
    if _p2 and anysel:
        with _cs[-1]:
            mode = st.segmented_control('보기', ['강조', '이것만'], default='강조',
                                        key='exh_sc_mode', label_visibility='collapsed') or '강조'
    # ── 눈금이 5분위가 아니면 **f1 장부로 갈아탄다**(섞지 않는다) ──────────
    _fkind = _HAVE.get(gran)
    if not _p2:
        v = _valid(_f1_scatter(F, _fkind), min_sell)
        v = v[v['market'].isin(mkts)]
    _tot = len(v)                                # 거르기 전 전체 — 아래 설명문의 분모
    _ffld = sorted(set(v['field'].dropna())) if ('field' in v.columns and len(v)) else []
    _miss = [f for f in fsel if f not in _ffld] if not _p2 else []

    # 2026-12-21 — **팩터마다 눈금이 다르다**(p3 GRID: PER 22칸 절대값 · 부채비율 10분위 …).
    #   전에는 22개가 전부 같은 5분위라 하나(`fsel[0]`)만 보고 전부에 썼다. 이제는 팩터별로 본다.
    #   판(plan)도 장부에서 읽는다 — p2 보관본에 p3 눈금을 씌우면 없는 성적을 지어내게 된다.
    _plan = None
    if len(v) and 'uid' in v.columns:
        _u0 = str(v['uid'].dropna().iloc[0]) if v['uid'].notna().any() else ''
        _plan = _u0.split('|')[0] or None
    _EXM = _ex()
    _shrt = getattr(_EXM, 'bin_short', None) if _EXM else None
    _BL = {_f: _band_labels(_f, plan=_plan) for _f in fsel} if (_p2 and fsel) else {}
    _FULL = {_f: (min(b), max(b)) for _f, b in _BL.items() if b}
    _OPT = {_f: ([_shrt(_f, i, _plan) for i in range(len(b))] if _shrt
                 else ['%d~%d%%' % (i * (100 // max(len(b), 1)), (i + 1) * (100 // max(len(b), 1)))
                       for i in range(len(b))])
            for _f, b in _BL.items() if b}
    _full = next(iter(_FULL.values()), None)     # 단일 눈금이던 시절의 자리 — 아래에서 팩터별로 쓴다
    _st1 = 100 // max(len(next(iter(_BL.values()), [1])), 1) if _BL else 20
    bands, nums = {}, {}
    if _p2 and fsel and _BL:
        # 슬라이더 눈금은 **폭이 같은 짧은 라벨**로 둔다 — '하위 20%'/'상위 20%' 는 양 끝에서
        # 두 줄로 접히면서 손잡이 값과 겹쳤다(실측 1440px). 사람 말(하위/상위)은 제목 줄에서 쓴다.
        _anyabs = any(len(set(x[0] for x in (getattr(_EXM, 'bins_of', lambda *_a: [])(_f, _plan) or [])) - {'pct'})
                      for _f in fsel) if _EXM else False
        with st.expander('구간 좁히기 (기본값: 전체)', expanded=False):
            st.caption(('팩터마다 **눈금이 다릅니다** — PER·PSR·PBR·영업이익률·ROE·RSI·RS 는 '
                        '**실제 숫자**, 나머지는 그 시장 안 **백분위**(`0~10%` = 값이 낮은 쪽 10%).'
                        if _anyabs else
                        '숫자는 **그 시장 안에서의 백분위**입니다 — `0~20%` = 값이 낮은 쪽 20%. '
                        '더 잘게(10·20분위) 보거나 **PER 10~15배처럼 실제 숫자**로 고르려면 '
                        '위의 **눈금**을 바꾸세요.'))
            _bc = st.columns(min(len(fsel), 3))
            for _i, _f in enumerate(fsel):
                _eo = _OPT.get(_f) or []
                if not _eo:
                    continue
                _inv = {lab: j for j, lab in enumerate(_eo)}
                _k = 'exh_sc_band_%s' % _f
                _sv = st.session_state.get(_k)
                if _sv is not None and not all(x in _eo for x in (_sv if isinstance(_sv, (list, tuple)) else [_sv])):
                    del st.session_state[_k]     # 옛 눈금 이름이 세션에 남아 있으면 버린다(예외 방지)
                with _bc[_i % len(_bc)]:
                    _r = st.select_slider(_fname(_f), options=_eo, value=(_eo[0], _eo[-1]), key=_k)
                bands[_f] = tuple(sorted((_inv[_r[0]], _inv[_r[1]])))
    elif not _p2 and fsel and _fkind != 'num':
        # 10·20분위 — 띠 번호로 좁히기. 칸 수는 장부가 적어 둔 `nb` 를 따른다(여기서 쪼개지 않는다).
        _nbv = v[v['field'].isin(fsel)]['nb'].dropna()
        _nb = int(_nbv.iloc[0]) if len(_nbv) else (10 if _fkind == 'q10' else 20)
        _s2 = 100.0 / _nb
        _eo = ['%d~%d%%' % (round(i * _s2), round((i + 1) * _s2)) for i in range(_nb)]
        _inv = {lab: i for i, lab in enumerate(_eo)}
        _full = (0, _nb - 1)                     # 전체 범위면 제목에 '하위 100%' 를 적지 않는다
        with st.expander(f'구간 좁히기 — 시장 안 백분위 {_nb}칸 (기본값: 전체)', expanded=False):
            st.caption(f'정밀 격자(f1) 장부에는 이 팩터를 **{_nb}칸**으로 쪼개 돌린 칸이 있습니다. '
                       '5분위를 쪼개서 흉내 낸 게 아니라 칸마다 따로 돌린 백테스트입니다.')
            _bc = st.columns(min(len(fsel), 3))
            for _i, _f in enumerate(fsel):
                _k = 'exh_sc_qb_%s_%s' % (_fkind, _f)
                _sv = st.session_state.get(_k)
                if _sv is not None and not all(x in _eo for x in (_sv if isinstance(_sv, (list, tuple)) else [_sv])):
                    del st.session_state[_k]
                with _bc[_i % len(_bc)]:
                    _r = st.select_slider(_fname(_f), options=_eo, value=(_eo[0], _eo[-1]), key=_k)
                bands[_f] = tuple(sorted((_inv[_r[0]], _inv[_r[1]])))
    elif not _p2:
        # 숫자(실제 값) — **직접 넣는다**. 2026-12-21 차니 요청의 핵심.
        #   ⚠️ 아무 숫자나 넣을 수는 있어도 **돌린 적 없는 구간의 성적은 없다.** 지어내지 않는다 —
        #      해당하는 칸이 없으면 "그렇게 돌린 적 없음" 이라고 말하고 🧪 직접 돌리기로 보낸다.
        with st.expander('구간 좁히기 — **실제 숫자로** (기본값: 전체)', expanded=bool(fsel)):
            st.caption('빈칸 = 제한 없음. 장부에 **그 구간을 통째로 포함하는 칸**만 남깁니다 — '
                       '예: `이상 10 · 이하 20` → `PER 10~15`·`PER 15~20` 칸. '
                       '단위는 그 팩터의 원래 단위입니다(PER·PBR·PSR = 배 · ROE·영업이익률·증감률 = % · 부채비율 = %).')
            _tg = [f for f in (fsel or _ffld)]
            _bc = st.columns(min(max(len(_tg), 1), 3))
            for _i, _f in enumerate(_tg):
                _e = _f1_edges(v, _f)
                with _bc[_i % len(_bc)]:
                    if not _e:
                        st.caption('**%s** — 숫자 칸 없음(확인 불가)' % _fname(_f))
                        continue
                    _n1, _n2 = st.columns(2)
                    _lo = _n1.number_input('%s 이상' % _fname(_f), value=None, step=1.0,
                                           key='exh_sc_nlo_%s' % _f, placeholder='제한 없음')
                    _hi = _n2.number_input('%s 이하' % _fname(_f), value=None, step=1.0,
                                           key='exh_sc_nhi_%s' % _f, placeholder='제한 없음')
                    if _lo is not None or _hi is not None:
                        nums[_f] = (_nnum(_lo), _nnum(_hi))
                    st.caption('장부 눈금: ' + ' · '.join(_nfmt(x) for x in _e))

    hit = None
    if _p2 and anysel:                           # 조건마다 '쓴 칸' 판정 → AND/OR 로 묶는다
        _parts = []
        for _k, _xs in asel.items():             # 포트폴리오 규칙 — 그 축을 **그 값으로** 돌린 칸
            _parts.append(v['uid'].map(lambda u, _kk=_k, _ss=set(_xs): _uid_axes(u).get(_kk) in _ss))
        for _f in fsel:
            _m = v['facs'].map(lambda t, _k=_f: _k in (t or ()))
            _b = bands.get(_f)
            if _b and _FULL.get(_f) and _b != _FULL[_f]:   # 좁히기 — 그 팩터 **자기 눈금**의 전체범위와 비교
                _m = _m & v['uid'].map(
                    lambda u, _k=_f, _l=_b[0], _h=_b[1]: any(_l <= x <= _h for x in _uid_bands(u, _k)))
            _parts.append(_m)
        hit = _parts[0]
        for _m in _parts[1:]:
            hit = (hit & _m) if logic == 'AND' else (hit | _m)
    elif not _p2:
        # f1 칸은 **팩터를 하나만** 쓴다 → AND 는 뜻이 없다(여러 개 고르면 자동으로 OR).
        if fsel:
            v = v[v['field'].isin(fsel)]
        for _f, _b in bands.items():             # 10·20분위 띠 좁히기
            _bn = pd.to_numeric(v['bin'], errors='coerce')
            v = v[(v['field'] != _f) | _bn.between(_b[0], _b[1])]
        for _f, (_ulo, _uhi) in nums.items():    # 숫자 좁히기 — 칸의 범위가 요청 범위 **안에** 들어야 한다
            _keep = []
            for _ix, _r in v.iterrows():
                if _r.get('field') != _f:
                    _keep.append(True)
                    continue
                _a, _b2 = _f1_rng(_r)
                _keep.append(bool((_ulo is None or (_a is not None and _a >= _ulo))
                                  and (_uhi is None or (_b2 is not None and _b2 <= _uhi))))
            v = v[pd.Series(_keep, index=v.index)]
        hit = pd.Series(True, index=v.index) if fsel else None

    def _cond_txt():
        """고른 조건을 사람 말로. `**PER** 상위 20% AND **PSR** 하위 20%` · `**PER** 10\\~20`."""
        _nb2 = 0
        if not _p2 and len(v) and v['nb'].notna().any():
            _nb2 = int(pd.to_numeric(v['nb'], errors='coerce').dropna().iloc[0])
        out = []
        for _f in fsel:
            t = '**%s**' % _fname(_f)
            _b, _n = bands.get(_f), nums.get(_f)
            if _p2 and _b is not None and _BL.get(_f) and _b != _FULL.get(_f):
                #   팩터 자기 눈금의 이름을 그대로 쓴다(여기서 백분위로 환산하지 않는다).
                _lab = _BL[_f]
                t += ' ' + (_lab.get(_b[0], '') if _b[0] == _b[1]
                            else '%s~%s' % (_lab.get(_b[0], ''), _lab.get(_b[1], ''))).replace('~', '\\~')
                out.append(t)
                continue
            if _b is not None and _full and _b != _full:
                _w = _st1 if _p2 else (100.0 / _nb2 if _nb2 else 0)
                if _w:
                    # ⚠️ '20~60%' 의 `~` 두 개가 만나면 GFM 이 **취소선**으로 먹는다(실측) — escape 한다.
                    t += ' ' + _band_txt(round(_b[0] * _w), round((_b[1] + 1) * _w)).replace('~', '\\~')
            if _n:
                t += ' ' + (('%s\\~%s' % (_nfmt(_n[0]), _nfmt(_n[1]))) if _n[0] is not None and _n[1] is not None
                            else ('%s 이상' % _nfmt(_n[0]) if _n[0] is not None else '%s 이하' % _nfmt(_n[1])))
            out.append(t)
        for _k, _xs in (asel.items() if _p2 else ()):
            out.append('**%s** %s' % (AXES[_k][1],
                                      ' 또는 '.join(_ax_label(_k, x) for x in _xs)))
        return (' %s ' % (logic if _p2 else 'OR')).join(out)

    only = (bool(anysel) if _p2 else bool(fsel)) and (mode == '이것만' or not _p2)
    _nf_all = collections.Counter(len(t or ()) for t in v['facs']) if 'facs' in v.columns else {}
    _nhit = int(hit.sum()) if hit is not None else 0
    if (anysel if _p2 else fsel) and not _nhit:
        # ⚠️ '해당 칸 0개' 는 **성적이 나쁘다**가 아니라 **그렇게 돌린 적이 없다**는 뜻이다. 지어내지 않는다.
        if _p2:
            st.info('선택한 조건에 해당하는 조합이 없습니다 — 해당 조건으로 **측정한 이력이 없다**는 뜻입니다(성과 부진을 의미하지 않습니다). '
                    + ('한 칸은 팩터를 **최대 3개**까지 씁니다 — AND 로 %d개를 묶으면 해당하는 칸이 없습니다. '
                       % len(fsel) if logic == 'AND' and len(fsel) > 3 else '')
                    + ('포트폴리오 규칙은 한 칸이 **1~3개**만 바꿔 돌렸습니다 — 여러 축을 AND 로 묶으면 해당하는 칸이 '
                       '거의 없습니다. **OR** 결합으로의 전환이 필요합니다. ' if asel and logic == 'AND' and (len(fsel) + len(asel)) > 1 else '')
                    + '구간 확대, 조건 수 축소, 또는 **OR**(택일) 결합으로의 전환이 필요합니다.')
            if not only:                         # 강조 모드면 전체를 회색으로라도 계속 그린다
                hit = v['uid'].map(lambda _u: False)
        else:
            _hintf = (fsel or _ffld)[:1]
            _he = _f1_edges(_valid(_f1_scatter(F, _fkind), 0), _hintf[0]) if _hintf else []
            st.info('고른 숫자 구간으로 **돌린 적이 없습니다**(성과 부진을 의미하지 않습니다). '
                    + ('이 장부의 눈금은 ' + ' · '.join(_nfmt(x) for x in _he) + ' 입니다 — 그 사이를 통째로 덮는 칸만 있습니다. '
                       if _he else '')
                    + ('고른 팩터 중 ' + ' · '.join(_fname(f) for f in _miss) + ' 은(는) 이 눈금에 칸이 없습니다. '
                       if _miss else '')
                    + '눈금에 맞춰 넓히거나, **🧪 직접 돌리기**에서 원하는 숫자를 넣어 그 자리에서 재세요 — 거기는 제한이 없습니다.')
        if only:
            return
    if only and _p2:                             # 거르기 — 고른 칸만 남긴다
        v = v[hit]
        hit = hit[hit]
    front = _pareto_mk(v)                        # 파레토는 **남은 칸 안에서** 다시 센다
    if _p2:
        # ⚠️ 목록의 칸 수는 **서로 겹친다** — 한 칸이 팩터를 1~3개 쓰기 때문이다. 더하면 전체보다 커진다.
        _nf = _nf_all
        _help = (f'목록의 칸 수는 **서로 겹칩니다** — 한 칸이 팩터를 1~3개 쓰기 때문입니다'
                   f'(1개 {_nf.get(1, 0):,} · 2개 {_nf.get(2, 0):,} · 3개 {_nf.get(3, 0):,}칸). '
                   f'모두 더하면 {sum(fcnt.values()):,}으로 전체 {_tot:,}칸보다 큽니다. '
                   '**강조** = 고른 칸만 색이 남고 나머지는 회색으로 남습니다(어디에 몰려 있는지 보려고). '
                   '**이것만** = 나머지를 빼고 그 칸들로만 다시 그립니다(파레토도 그 안에서 다시 셉니다). '
                   '팩터를 둘 이상 고르면 **AND**(모두 쓴 칸) · **OR**(하나라도 쓴 칸)로 묶입니다 — '
                   '한 칸이 쓰는 팩터는 **최대 3개**라 AND 로 4개 이상을 묶으면 해당하는 칸이 없습니다. '
                   '여기 눈금은 **시장 안 백분위 5칸**입니다 — 계획표(p2) 장부가 그렇게 돌렸기 때문입니다. '
                   '더 잘게(10·20분위) 보거나 **PER 10~15배처럼 실제 숫자**로 고르려면 위의 **눈금**을 바꾸세요.')
    else:
        _help = ('지금 보는 것은 **정밀 격자(f1) 장부**입니다 — 계획표(p2)와 **다른 판**이라 칸 수도 따로 셉니다'
                   f'(이 눈금 전체 {_tot:,}칸). 여기 한 칸은 팩터를 **하나만** 걸고 돌린 칸이라 '
                   'AND(여러 팩터를 동시에)는 이 눈금에 없습니다 — 여러 개를 고르면 **각각의 칸**이 함께 보입니다. '
                   '여러 팩터를 동시에 거는 조건은 **5분위** 눈금(p2)이나 **🧪 직접 돌리기**에 있습니다. '
                   + ('고른 팩터 중 ' + ' · '.join(_fname(f) for f in _miss) + ' 은(는) 이 눈금에 칸이 없습니다. '
                      if _miss else ''))

    def _nm(d):
        """점 이름 — p2 는 uid 해석기, f1 은 장부가 적어 둔 `name`. 두 문법을 섞어 읽지 않는다."""
        if 'name' in d.columns:
            return [str(x) for x in d['name']]
        return [_label(u, EX)[0] for u in d['uid']]

    def _txt(s):
        return [f'{n}<br>CAGR {c:.1f}% · MDD {d:.1f}% · 매도 {int(sl) if np.isfinite(sl) else 0}건'
                for n, c, d, sl in zip(_nm(s), s['CAGR'], s['MDD'], s['매도'].fillna(0))]

    fig = go.Figure()
    if hit is not None:                                 # 고르지 않은 칸은 회색으로 깔아 둔다
        rest = v[~hit]
        if len(rest):
            fig.add_trace(go.Scattergl(x=rest['CAGR'], y=rest['MDD'], mode='markers',
                                       name=f'나머지 {len(rest):,}', hoverinfo='skip',
                                       marker=dict(size=3, color='#C7CDD6', opacity=0.22)))
    for m in mkts:
        s = v[(v['market'] == m) & hit] if hit is not None else v[v['market'] == m]
        if not len(s):
            continue
        fig.add_trace(go.Scattergl(x=s['CAGR'], y=s['MDD'], mode='markers',
                                   name=f'{MK[m]} {len(s):,}' if hit is not None else MK[m],
                                   marker=dict(size=6 if hit is not None else 4, color=COL[m],
                                               opacity=0.75 if hit is not None else 0.35),
                                   customdata=s['uid'], text=_txt(s),
                                   hovertemplate='%{text}<extra></extra>'))
    if len(front):
        # 점 크기 = 매도 건수. 맨 위(MDD 0 근처)의 '거의 거래 안 해서 안 깨진 칸' 이 작게 보이게 한다.
        #   ⚠️ 파레토의 **정의는 건드리지 않는다** — research/exhaustive_search.pareto 와 같아야 한다.
        _sl = front['매도'].fillna(0).to_numpy(float)
        _mx = max(float(np.nanmax(_sl)) if len(_sl) else 0.0, 1.0)
        _sz = 5.0 + 11.0 * np.sqrt(np.clip(_sl, 0.0, None) / _mx)
        fig.add_trace(go.Scattergl(x=front['CAGR'], y=front['MDD'], mode='markers', name='최상위 전략',
                                   marker=dict(size=_sz, color='#F59E0B', line=dict(width=1, color='#92400E')),
                                   customdata=front['uid'],
                                   text=[f'{n}<br>매도 {int(x) if np.isfinite(x) else 0}건'
                                         for n, x in zip(_nm(front), front['매도'].fillna(0))],
                                   hovertemplate='%{text}<br>CAGR %{x:.1f}% · MDD %{y:.1f}%<extra></extra>'))
    for m in mkts:                                      # 자리표(출발 규칙) · 지수
        b = _baseline(D, m)
        if b.get('CAGR') is not None and b.get('MDD') is not None:
            # showlegend=False — 점 옆에 '출발 규칙' 글자가 이미 붙어 있다. 모바일(320px)에서 범례가
            #   다섯 줄로 접히며 그림 위를 덮었다(12-20 실측). 범례를 셋으로 줄이면 한 줄에 들어간다.
            fig.add_trace(go.Scattergl(x=[b.get('CAGR')], y=[b.get('MDD')], mode='markers+text',
                                       name=f'{MK[m]} 출발 규칙', showlegend=False,
                                       text=['출발점'], textposition='top center',
                                       hovertemplate=f'{MK[m]} 출발 규칙<br>CAGR %{{x:.1f}}% · MDD %{{y:.1f}}%<extra></extra>',
                                       marker=dict(size=13, color=COL[m], symbol='star', line=dict(width=1, color='#111'))))
        bm = b.get('BM_CAGR')
        if bm is not None and np.isfinite(float(bm or np.nan)):
            fig.add_vline(x=float(bm), line=dict(color=COL[m], width=1, dash='dot'),
                          annotation_text=f'{MK[m]} 지수 {float(bm):.1f}%',
                          annotation_position='top left' if m == 'KR' else 'top right',
                          annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color=COL[m])))
    # 범례는 **그림 아래**로 (2026-12-20). 위에 두면 320px 폭에서 항목 4~5개가 세로로 접히며
    #   지수 점선 주석과 데이터 위를 덮었다(실측). 아래로 내리면 어느 폭에서도 그림을 가리지 않는다.
    #   바로 아래 두 차트(분포·샤프)는 항목이 2개뿐이라 한 줄에 들어가므로 그대로 둔다.
    fig.update_layout(height=420, margin=dict(l=8, r=8, t=28, b=8),
                      legend=dict(orientation='h', yanchor='top', y=-0.18, x=0),
                      xaxis=dict(title='연 수익률 (%)',
                                 zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1),
                      yaxis=dict(title='최대 낙폭 (%)'))
    _bt = _cond_txt() if (anysel if _p2 else fsel) else ''
    st.markdown(f'#### 수익과 낙폭{_ptxt(period)}')
    st.caption('점 하나가 전략 하나입니다. **오른쪽 위**일수록 많이 벌고 덜 잃은 전략, 점선은 지수 수익률입니다. '
               '**주황색**은 수익과 낙폭 모두에서 앞서는 다른 전략이 없는 최상위 전략입니다. 점을 누르면 조건이 아래에 표시됩니다.')
    st.markdown(f'전략 {len(v):,}개 · 최상위 {len(front):,}개'
                + (f' · {_bt} 만 남김(전체 {_tot:,}칸 중)' if only
                   else (f' · 강조 {_bt} {_nhit:,}개' if _bt else '')))
    _ev = st.plotly_chart(_axfit(fig), use_container_width=True, on_select='rerun',
                          selection_mode='points', key='exh_scatter')
    _fas = _fasof(F) if (F and not _p2) else '미상'
    tsrc(SRC_PUB, asof=_asof(D) if _p2 else _fas)
    _picked(_ev, D, EX, tsrc, src=None if _p2 else v, fasof=_fas)

    with st.expander('📊 분포와 표본 수 — 전략 대다수의 위치 · 그래프 읽는 법'):
        st.caption('주황색 점의 크기 = 매도 건수입니다. 맨 위(낙폭 0 근처)의 작은 점은 거래가 거의 없어 손실도 없던 전략이며, '
                   '성과가 우수한 전략이 아닙니다. ★ = 출발점. ' + _help)
        _spread(v, D, mkts, min_sell, period, _nm, _p2, _fas, tsrc)


def _spread(v, D, mkts, min_sell, period, _nm, _p2, _fas, tsrc):
    """수익률 분포 · 표본 수 × 샤프 — 그래프 아래 접는 상자 안."""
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
    st.plotly_chart(_axfit(fig2), use_container_width=True)
    tsrc(SRC_PUB, asof=_asof(D) if _p2 else _fas)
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
        fig3.add_trace(go.Scattergl(x=s['매도'], y=s['Sharpe'], mode='markers', name=MK[m],
                                    marker=dict(size=4, color=COL[m], opacity=0.3),
                                    text=_nm(s),
                                    hovertemplate='%{text}<br>샤프 %{y:.2f} · 매도 %{x:,.0f}건<extra></extra>'))
    fig3.add_vline(x=min_sell, line=dict(color='#888', width=1, dash='dash'),
                   annotation_text=f'매도 {min_sell}건', annotation_position='top right')
    fig3.update_layout(height=280, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', y=1.14, x=0),
                       xaxis=dict(title='매도 건수 (표본 수)'), yaxis=dict(title='샤프'))
    st.markdown('**표본 수 × 샤프** — 왼쪽(거래가 적은 칸)의 높은 샤프는 우연일 가능성이 큽니다')
    st.plotly_chart(_axfit(fig3), use_container_width=True)
    tsrc(SRC_PUB, asof=_asof(D) if _p2 else _fas)


# ── 구역 4. 상위 전략 표 ────────────────────────────────────────────
_TOPS = {'🏅 최상위 전략': ('_front', False), '🎯 낙폭 대비 수익': ('_eff', False), '📈 수익률': ('CAGR', False),
         '🛡️ 낙폭 최저': ('MDD', False), '⚖️ 샤프': ('Sharpe', False)}


def _tops(D: dict, mkts: list, stages: list, min_sell: int, tsrc, F: dict | None = None,
          period: tuple = (None, None)):
    """산점도 **바로 아래** 전략 목록. 위에서 고른 **눈금**(5분위 / 10·20분위 / 숫자)을 따라간다 —
    그림과 표가 다른 장부를 보여 주면 거짓말이 된다(2026-12-21).

    `period=(y0, y1)` 이면 D 는 이미 그 기간 성적이다(_apply_period). 전체 기간 두 열을 옆에 붙인다 —
    둘을 나란히 봐야 '이 기간에만 좋았던 것' 이 보인다.
    돌려주는 것 = 표에 실제로 실린 (uid, 보이는 이름) 목록 — 아래 '정확히 다시 재기' 가 쓴다.
    """
    T, EX = D['tried'], _ex()
    _gr = st.session_state.get('exh_sc_gran') or '5분위'
    _p2 = (_gr == '5분위')
    if not _p2:
        T = _f1_scatter(F, {'10분위': 'q10', '20분위': 'q20'}.get(_gr, 'num'))
    v = _valid(T, min_sell)
    v = v[v['market'].isin(mkts)]
    if stages and _p2:
        v = v[v['stage'].isin(stages)]
    if not len(v):
        st.info('고른 조건에 해당하는 칸이 없습니다.')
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
    # 결과가 완전히 같은 줄(조건 순서만 다르거나, 바꾼 값이 결과에 영향이 없던 것)은 한 줄로 — 몇 개인지는 열에 적는다
    _same = ['market', 'CAGR', 'MDD', '매도']
    dup = x.groupby(_same, dropna=False)['uid'].transform('size')
    x = x.assign(_dup=dup).drop_duplicates(_same)
    if key == '_front' and len(mkts) > 1:        # 시장을 섞어 볼 때 한쪽 시장이 30줄을 다 차지하지 않게
        x = x.groupby('market', sort=True).head(max(1, 30 // len(mkts)))
    x = x.head(30)

    base = {m: _baseline(D, m) for m in mkts}
    bmc = {m: base[m].get('BM_CAGR') for m in mkts}
    rows, shown = [], []
    for _, r in x.iterrows():
        m = r['market']
        short, human = ((str(r.get('name') or r['uid']), str(r.get('name') or r['uid']))
                        if not _p2 else _label(r['uid'], EX))
        bm = bmc.get(m)
        # 열 순서 = 왼쪽부터 '판단에 쓰는 것'. 14열이라 가로 스크롤이 생기므로, 맨 오른쪽에 두면 안 보인다
        #   (2026-12-16 실측: '쌍둥이'와 장세초과 3열이 화면 밖이었다 — 성적이 똑같은 행이 왜 둘인지 알 수 없었다).
        #   기계용 '조합 키'와 '단계'를 오른쪽 끝으로 민다.
        _mdd = abs(float(r['MDD']))
        rows.append({
            '시장': MK.get(m, m), '종목 조건': human.split(' · ')[0] if _p2 else human,
            **({'운용 규칙': _rule_txt(str(r['uid']))} if _p2 else {}),
            'CAGR(%)': round(float(r['CAGR']), 1), 'MDD(%)': round(float(r['MDD']), 1),
            '지수대비(%p)': round(float(r['CAGR']) - float(bm), 1) if bm is not None and np.isfinite(float(bm or np.nan)) else None,
            '수익÷낙폭': round(float(r['CAGR']) / _mdd, 2) if _mdd else None,
            '승률(%)': round(float(r['승률']), 1) if np.isfinite(r['승률']) else None,
            '매도(건)': int(r['매도']) if np.isfinite(r['매도']) else None,
            '샤프': round(float(r['Sharpe']), 2) if np.isfinite(r['Sharpe']) else None,
            '상승장초과(%p)': r['장세_상승'], '횡보장초과(%p)': r['장세_횡보'], '하락장초과(%p)': r['장세_하락'],
            '같은 결과(개)': int(r['_dup']),
            '단계': (STAGE_TXT.get(int(r['stage']) if np.isfinite(r['stage']) else -1, '-') if _p2
                    else {'abs': '숫자 구간', 'cap': '상한', 'flr': '하한',
                          'q10': '10분위', 'q20': '20분위'}.get(str(r.get('kind')), '정밀 격자')),
        })
        shown.append((str(r['uid']), human, str(r['market'])))
        if _y0:                                  # 기간 성적 바로 옆에 전체 기간 — 없는 값(샤프·승률·장세)은 열째 뺀다
            o = {k: x for k, x in rows[-1].items() if '장초과' not in k and k not in ('샤프', '승률(%)', '매도(건)')}
            head = {k: o.pop(k) for k in ('시장', '종목 조건', '운용 규칙', 'CAGR(%)', 'MDD(%)') if k in o}
            rows[-1] = {**head, '전체기간 CAGR(%)': round(float(r['전체CAGR']), 2), '전체기간 MDD(%)': round(float(r['전체MDD']), 2),
                        '매도(건)': int(r['매도']), **o}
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
    tsrc(SRC_PUB + ' · 상위 30개' + (f' · {_y0}~{_y1}년' if _y0 else '') + ' · 단위 %/%p/건',
         asof=_asof(D) if _p2 else (_fasof(F) if F else '미상'))
    st.dataframe(df, hide_index=True, height=min(640, 60 + 30 * len(df)),
                 column_config={**{c: _num(c, '%.1f') for c in df.columns if c.endswith('(%)') or c.endswith('(%p)')},
                                '종목 조건': st.column_config.TextColumn('종목 조건', width=480),
                                '운용 규칙': st.column_config.TextColumn('운용 규칙', width=365)})
    if '최신CAGR(%)' in df.columns:
        _cv2 = ' · '.join(f"{MK.get(k, k)} {v['pct']}%" for k, v in (_RF.get('cov') or {}).items())
        st.caption(f"**최신CAGR·최신MDD = {_RF['end']} 까지** 다시 잰 값입니다"
                   f"(고정 측정은 {_RF.get('frozen')} 까지). 전수 장부는 모든 칸을 **같은 종료일**로 재야 "
                   "서로 비교할 수 있어서 종료일을 고정합니다. 그래서 다시 재는 일은 따로 돌립니다 — "
                   f"지금까지 {_cv2 or '—'} 덮었습니다. `-` 는 아직 다시 재지 않은 칸이고, 추정값이 아닙니다.")
    st.caption('**CAGR 최상위 조합을 「최적 전략」으로 해석하지 않습니다.** 수만 개를 측정하면 상위 수십 개는 우연으로도 나옵니다. '
               + ('전체 기간 성과가 부진하면 선택 구간에만 유효한 규칙일 수 있습니다. ' if _y0 else
                  '장세초과 세 칸(상승장·횡보장·하락장)이 **전부 플러스**가 아니면 특정 장세에만 통한 규칙입니다. ')
               + '이 중 개별 검증(종목 반분할)을 받은 전략은 아래 🔎 해석과 신뢰도 점검의 결선 표에만 있습니다.')
    return shown


#   ── 정확히 다시 재기 (2026-12-22) ──────────────────────────────────────────
#   목록은 장부 값이다. 여기서는 **고른 한 전략만** 다시 돌려 '떼어내기' 와 '새로 시작' 을 나란히 본다 —
#   `spec_of(uid, base)` 가 uid 에서 명세를 되살리므로 장부에 명세를 적어 둘 필요가 없다.
#   실측 속도: KR 1.3초 · US 0.3초.
#   ⚠️ 배포 앱의 한국 패널은 **2013년부터**만 올라온다(P6-4 · 상주 메모리 381MB). 그보다 앞을
#     고르면 엔진이 패널 첫 주에서 시작하므로, **요청한 구간과 실제 구간이 다르면 그대로 적는다.**
@st.cache_data(ttl=1800, show_spinner=False)
def _rerun_exact(uid: str, market: str, y0, y1) -> dict:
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
        base = EX.base_spec(market, 'v19')
        spec = EX.spec_of(uid, base)
        if not spec:
            return {'오류': f'이 칸의 명세를 되살리지 못했습니다(uid={uid}) — 정밀 격자(f1) 칸일 수 있습니다'}
        P = UQ._panel(market)
        r = UQ.run_raw(market, json.loads(json.dumps(spec)), P)
        eq = r.get('equity')
        if eq is None or len(eq) < 8:
            return {'오류': '주가 자료가 모자라 돌릴 수 없습니다'}
        out = {'매도': (r.get('stats') or {}).get('매도건수'),
               'Sharpe': (r.get('stats') or {}).get('Sharpe'), '전체': _stat(eq)}
        if y0 and y1:
            sl = eq[(eq.index >= f'{y0}-01-01') & (eq.index <= f'{y1}-12-31')]
            if len(sl) < 8:
                return {'오류': f'{y0}~{y1} 에 해당하는 주가 자료가 이 화면의 패널에 없습니다'}
            out['떼어내기'] = _stat(sl)
            sp2 = json.loads(json.dumps(spec))
            sp2['start'], sp2['end'] = f'{y0}-01-01', f'{y1}-12-31'
            r2 = UQ.run_raw(market, sp2, P)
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
    with st.expander('🎯 정확히 다시 재기 — 고른 전략을 **실제로 다시 돌립니다**'
                     + (f' ({y0}~{y1})' if y0 and y1 else ' (전체 구간)')):
        st.caption('그 전략을 이 자리에서 다시 돌려, 위 표의 값(①)과 **그 기간에 새로 시작했을 때**(②)를 나란히 봅니다'
                   '(한국 1~3초 · 미국 약 0.3초). 장부는 고치지 않습니다.')
        _nm = {f'{n}  ·  {MK.get(m, m)}': (u, m) for u, n, m in shown}
        pick = st.selectbox('전략', list(_nm), key='exh_exact_pick')
        if not st.button('▶ 다시 돌리기', key='exh_exact_go'):
            return
        uid, mk = _nm[pick]
        with st.spinner('돌리는 중…'):
            got = _rerun_exact(uid, mk, y0, y1)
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
        if y0 and y1 and got.get('떼어내기') and not got['떼어내기']['시작'].startswith(str(y0)):
            st.warning(f"⚠️ **요청한 {y0}-01-01 보다 늦은 {got['떼어내기']['시작']} 부터 시작했습니다** — "
                       '이 화면의 패널이 거기서부터만 올라와 있기 때문입니다(배포 앱은 한국 패널을 2013년부터 '
                       '읽습니다 · 연구용 전 구간은 CI 에서 돕니다). 위 숫자는 **실제로 돌린 구간**의 값입니다.')


# ── 정밀 격자(f1) 장부 — 10·20분위 · 절대값 · 상/하한 ────────────────
#   기존 장부(tried.jsonl, 계획표 p2)와 **다른 파일·다른 판**이다. 섞어 세지 않는다:
#   p2 의 `per:3` 은 5분위 중 4번째고, f1 의 `per:3` 은 10 또는 20분위 중 4번째다.
FINE = os.path.join(DIR, 'fine.jsonl')
FSUM = os.path.join(DIR, 'fine_summary.json')
FBINS = os.path.join(DIR, 'fine_bins.json')
SRC_F = 'research/factor_fine.py (정밀 격자 f1 · 10·20분위 · 절대값 · 상/하한)'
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
            bm = base.get(m, {}).get('BM_CAGR')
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
            over = int((cm['CAGR'] > bmv).sum()) if len(cm) and bmv is not None else None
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
    df = pd.DataFrame(rows)
    #   첫 화면은 여섯 열만(2026-12-25) — 23열짜리 표는 아래 접은 상자에 그대로 둔다.
    lead = pd.DataFrame({'시장': df['시장'], '팩터': df['팩터'], '분류': df['분류'], '최고 구간': df['10분위 최고'],
                         '연 수익률(%)': pd.to_numeric(df['10분위 CAGR(%)'], errors='coerce'),
                         '지수와의 차이(%p)': pd.to_numeric(df['10분위 CAGR(%)'], errors='coerce') - pd.to_numeric(df['지수 CAGR(%)'], errors='coerce'),
                         '유리한 쪽': df['유리한 쪽'], '구간별 모양': df['패턴']})
    bits = []
    for m in mkts:
        g = lead.loc[lead['시장'] == MK.get(m, m), '지수와의 차이(%p)'].dropna()
        bits.append(f"{MK.get(m, m)[3:]} {int((g > 0).sum())}개" if len(g) else f"{MK.get(m, m)[3:]} 확인 불가")
    st.markdown(f"### 팩터 {len(fields)}개 중 최고 구간이 지수를 넘은 것은 {' · '.join(bits)}")
    st.markdown('조건 하나만 걸고 그 조건의 순위를 10칸으로 나눠 측정한 결과입니다. '
                '**열 칸 중 수익률이 가장 높은 칸**이라 우연이 섞여 있습니다. 한 칸만 높은 팩터보다 한쪽으로 갈수록 고르게 높아지는 팩터가 더 믿을 만합니다.')
    tsrc(SRC_PUB + f' · 매도 {min_sell}건 이상만', asof=_asof(D))
    st.dataframe(lead.sort_values('지수와의 차이(%p)', ascending=False, na_position='last'), hide_index=True,
                 column_config={c: _num(c, '%.1f') for c in ('연 수익률(%)', '지수와의 차이(%p)')})
    with st.expander('전체 측정값 — 5·10·20분위 · 임계값 · 절대값 구간'):
        st.caption(_ref_caption(D, F, mkts, base))
        tsrc(SRC_PUB + f' · 매도 {min_sell}건 이상만 · 단위 %/%p/개', asof=_asof(D))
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
        tsrc(SRC_PUB + ' · 10분위 기준 패턴 · 단위 %/%p/개', asof=_asof(D))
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
         '이 격자에서 늘어난 시도 수는 결과 지도의 신뢰도 점검에 따로 적어 두었습니다.')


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
        tsrc(SRC_PUB + ' · 1단계 단측 임계(p2 1c) 곡선 패턴 · 단위 %p/개', asof=_asof(D))
        st.dataframe(pdf, hide_index=True, filters=False,
                     column_config={c: _num(c) for c in pdf.columns
                                    if c.endswith('(%p)') or c.endswith('(%)') or c == '꼭지 집중도'})
    if tbl:
        tdf = pd.DataFrame(tbl)
        tsrc(SRC_PUB + ' · 1단계 단측 임계(p2 1c) · 단위 %/건', asof=_asof(D))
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
            tsrc(SRC_PUB + ' · 절대값 구간 [이상, 미만) · 단위 %/%p/건', asof=_fasof(F))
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
            tsrc(SRC_PUB + ' · PER 상태 분류(패널 집계) · 단위 %/개', asof=_fasof(F))
            st.dataframe(sdf, hide_index=True, filters=False,
                         column_config={c: _num(c) for c in sdf.columns if c.endswith('(%)')})
        if yrow:
            ydf = pd.DataFrame(yrow)
            tsrc(SRC_PUB + ' · PER 상태 연도별 · 단위 %/개', asof=_fasof(F))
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
        tsrc(SRC_PUB + f' · {op} 곡선 패턴 · 단위 %p/개', asof=_fasof(F))
        st.dataframe(pdf, hide_index=True, filters=False,
                     column_config={c: _num(c) for c in pdf.columns
                                    if c.endswith('(%p)') or c.endswith('(%)') or c == '꼭지 집중도'})
    if tbl:
        cdf = pd.DataFrame(tbl)
        tsrc(SRC_PUB + f' · {op} 민감도 · 단위 %/%p/건', asof=_fasof(F))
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


def _combo(FD, key, m, tag, min_sell, EX):
    """그 팩터가 들어간 조합 칸 → 짝(또는 두 짝)별 집계. tag 2a = 정확히 2팩터 · 2b = 정확히 3팩터."""
    d = _valid(FD[(FD['market'] == m) & (FD['tag'] == tag)], min_sell) if len(FD) else FD
    buck: dict[tuple, list] = {}
    for _, r in d.iterrows():
        ks = tuple(sorted({k for k, _c in _parts(str(r['uid']).split('|')[-1]) if k != key}))
        if ks:
            buck.setdefault(ks, []).append(r)
    return d, buck


def _f_pair(D, F, key, nm, mkts, base, min_sell, tsrc, EX):
    """➕ 2팩터 — **정확히 두 겹**인 칸만. 3팩터와 섞으면 '짝' 이라는 말이 거짓이 된다."""
    FD = _fx_rows(D, key)
    pair = []
    for m in mkts:
        bm = base.get(m, {}).get('BM_CAGR')
        bmv = float(bm) if bm is not None and np.isfinite(float(bm)) else None
        _d, buck = _combo(FD, key, m, '2a', min_sell, EX)
        for ks, rs in buck.items():
            cg = np.array([float(x['CAGR']) for x in rs], float)
            bst = rs[int(np.argmax(cg))]
            pair.append({'시장': MK[m], '짝 팩터': _fname(ks[0]),
                         '칸(개수)': len(rs),
                         '중앙 CAGR(%)': round(float(np.median(cg)), 2),
                         '최고 CAGR(%)': round(float(cg.max()), 2),
                         '최고 칸 MDD(%)': round(float(bst['MDD']), 2),
                         '지수 CAGR(%)': round(bmv, 2) if bmv is not None else None,
                         '지수 넘은 칸(개수)': int((cg > bmv).sum()) if bmv is not None else None,
                         '최고 칸 조건': _label(str(bst['uid']), EX)[1]})
    if not pair:
        st.caption('2단계 2팩터 칸이 아직 없습니다(확인 불가).')
        return
    pf = pd.DataFrame(pair).sort_values(['시장', '중앙 CAGR(%)'], ascending=[True, False])
    tsrc(SRC_PUB + f' · 2단계 2팩터 칸(2a) 중 유효(매도 {min_sell}건 이상) · 단위 %/개', asof=_asof(D))
    st.dataframe(pf, hide_index=True,
                 column_config={c: _num(c) for c in pf.columns if c.endswith('(%)')})
    _why(f'{nm} **+ 다른 팩터 하나**, 딱 두 겹인 칸만 모은 것입니다.',
         '짝마다 칸 수가 같은 격자(짝당 25칸)라 짝끼리 그대로 비교됩니다. '
         '세 겹(3팩터) 칸은 여기서 빼고 ➕➕ 3팩터 탭에만 넣었습니다.',
         '짝별 칸 수·중앙 CAGR·최고 CAGR·지수를 넘은 칸 수입니다.',
         '중앙값은 그 짝이 **평균적으로** 어땠는지, 최고는 **가장 운 좋았던 한 칸**입니다 — '
         '칸이 수십 개면 최고 한 칸은 우연으로도 나옵니다. 판단 근거는 중앙값과 지수 CAGR 입니다.',
         '본 표에서 상위에 오른 짝이 통계적으로 검증된 것은 아닙니다 — PBO·DSR 은 **단계 단위** 집계값입니다.')


def _f_triple(D, F, key, nm, mkts, base, min_sell, tsrc, EX):
    """➕➕ 3팩터 — 정확히 세 겹. 2팩터 결과에 섞지 않는다(격자 크기가 시장마다 다르다)."""
    FD = _fx_rows(D, key)
    rows, counts = [], {}
    for m in mkts:
        bm = base.get(m, {}).get('BM_CAGR')
        bmv = float(bm) if bm is not None and np.isfinite(float(bm)) else None
        d3, buck = _combo(FD, key, m, '2b', min_sell, EX)
        counts[m] = len(d3)
        for ks, rs in buck.items():
            cg = np.array([float(x['CAGR']) for x in rs], float)
            bst = rs[int(np.argmax(cg))]
            rows.append({'시장': MK[m], '더한 두 팩터': ' + '.join(_fname(k) for k in ks),
                         '칸(개수)': len(rs),
                         '중앙 CAGR(%)': round(float(np.median(cg)), 2),
                         '최고 CAGR(%)': round(float(cg.max()), 2),
                         '최고 칸 MDD(%)': round(float(bst['MDD']), 2),
                         '지수 CAGR(%)': round(bmv, 2) if bmv is not None else None,
                         '지수 넘은 칸(개수)': int((cg > bmv).sum()) if bmv is not None else None,
                         '최고 칸 조건': _label(str(bst['uid']), EX)[1]})
    if not rows:
        st.info(f'**{nm} 가 들어간 3팩터 칸이 아직 없습니다**(확인 불가). '
                '3팩터 격자는 2팩터에서 성적이 좋았던 짝만 이어 받아 돌기 때문에 팩터마다 칸 수가 다릅니다.')
        return
    st.caption('⚠️ 3팩터 격자는 **2팩터에서 살아남은 짝만** 이어 받습니다 — 짝마다 칸 수가 달라 '
               '여기 중앙값은 팩터끼리 그대로 비교되지 않습니다(2팩터 탭과 다른 점).'
               + ''.join(f' {MK[m]} {n:,}칸.' for m, n in counts.items() if n))
    tf = pd.DataFrame(rows).sort_values(['시장', '중앙 CAGR(%)'], ascending=[True, False])
    tsrc(SRC_PUB + f' · 2단계 3팩터 칸(2b) 중 유효(매도 {min_sell}건 이상) · 단위 %/개', asof=_asof(D))
    st.dataframe(tf, hide_index=True,
                 column_config={c: _num(c) for c in tf.columns if c.endswith('(%)')})
    # 팩터를 더하면 좋아지나 — 1 → 2 → 3 겹 중앙값 (칸 수가 다르므로 '경향'으로만 읽는다)
    step = []
    for m in mkts:
        bm = base.get(m, {}).get('BM_CAGR')
        d1 = _valid(FD[(FD['market'] == m) & (FD['stage'] == 1)], min_sell) if len(FD) else FD
        d2 = _valid(FD[(FD['market'] == m) & (FD['tag'] == '2a')], min_sell) if len(FD) else FD
        d3 = _valid(FD[(FD['market'] == m) & (FD['tag'] == '2b')], min_sell) if len(FD) else FD
        for lab, dd in (('1팩터(단독)', d1), ('2팩터', d2), ('3팩터', d3)):
            if not len(dd):
                continue
            step.append({'시장': MK[m], '겹': lab, '칸(개수)': int(len(dd)),
                         '중앙 CAGR(%)': round(float(dd['CAGR'].median()), 2),
                         '상위 10% CAGR(%)': round(float(dd['CAGR'].quantile(0.9)), 2),
                         '최고 CAGR(%)': round(float(dd['CAGR'].max()), 2),
                         '지수 CAGR(%)': round(float(bm), 2) if bm is not None and np.isfinite(float(bm)) else None,
                         '지수 넘은 칸(개수)': (int((dd['CAGR'] > float(bm)).sum())
                                        if bm is not None and np.isfinite(float(bm)) else None)})
    if step:
        sdf = pd.DataFrame(step)
        st.markdown(f'##### 팩터 추가의 한계효용 — {nm} 가 들어간 칸의 겹별 성적')
        tsrc(SRC_PUB + f' · 겹별 유효 칸(매도 {min_sell}건 이상) · 단위 %/개', asof=_asof(D))
        st.dataframe(sdf, hide_index=True, filters=False,
                     column_config={c: _num(c) for c in sdf.columns if c.endswith('(%)')})
        st.caption('겹마다 **칸 수가 다릅니다**(1팩터 23칸 vs 2팩터 수백 칸). 칸이 많을수록 최고값은 저절로 올라가므로, '
                   '최댓값 간 비교는 성립하지 않으며, **중앙값과 「지수 상회 비율」** 로 판단합니다.')
    _why(f'{nm} 에 팩터를 **둘 더** 걸었을 때(세 겹) 어땠는지입니다.',
         '2단계 격자 중 조건이 정확히 세 개인 칸만 모았습니다. 3팩터 격자는 2팩터에서 성적이 좋았던 짝을 '
         '이어 받아 넓히기 때문에 팩터·시장마다 칸 수가 다릅니다.',
         '두 짝 조합별 칸 수·중앙/최고 CAGR 과, 겹을 늘렸을 때의 중앙값 변화입니다.',
         '겹을 늘렸는데 **중앙값이 안 오르면** 그 팩터들은 서로 같은 얘기를 하고 있을 가능성이 큽니다. '
         '중앙값은 그대로인데 최고만 올랐다면 그건 **칸이 늘어난 효과**(운)입니다.',
         '겹이 늘수록 매주 살 수 있는 종목이 줄어 매도 건수가 얇아집니다 — 표본이 얇은 칸의 성적은 우연입니다. '
         '여기 숫자는 통계적 검증이 아닙니다.')


def _f_digital(D, key, nm, mkts, min_sell, tsrc, digital):
    """🔘 이산 필터 — 아직 안 돌았다면 **안 돌았다고** 적는다(만들어내지 않는다)."""
    FD = _fx_rows(D, key)
    rows = []
    if len(FD):
        for _, r in _valid(FD[(FD['stage'] == 3) & (FD['market'].isin(mkts))], min_sell).iterrows():
            rows.append({'시장': MK.get(r['market'], r['market']), '필터': _md(str(r['uid']).split('|')[-1]),
                         'CAGR(%)': round(float(r['CAGR']), 2), 'MDD(%)': round(float(r['MDD']), 2),
                         '매도(건)': int(r['매도']) if np.isfinite(r['매도']) else None})
    if rows:
        rdf = pd.DataFrame(rows)
        tsrc(SRC_PUB + ' · 3단계 이산 필터 · 단위 %/건', asof=_asof(D))
        st.dataframe(rdf, hide_index=True,
                     column_config={c: _num(c) for c in ('CAGR(%)', 'MDD(%)')})
    else:
        T = D['tried']
        n3 = int((T['stage'] == 3).sum()) if len(T) else 0
        st.info(f'**3단계(이산 필터)는 아직 돌지 않았습니다.** 장부 전체의 3단계 칸이 {n3}개입니다 — '
                f'{nm} 에 아래 필터를 걸었을 때의 성적은 **아직 확인 불가**입니다. '
                '1·2단계가 끝나면(🧭 다음 방향의 남은 칸) 여기 숫자가 채워집니다.')
    if digital:
        st.markdown(f'**계획된 이산 필터 {len(digital)}개** — ' + ' · '.join(_md(str(x[0])) for x in digital))
    st.markdown('**계획된 결합 방식** — 이산 필터는 참/거짓이라 조건을 묶는 방식이 따로 필요합니다: '
                '`AND`(모두 참) · `OR`(하나라도 참) · `NOT`(해당 조건 제외). '
                '현재 탐색기는 **단일 필터(AND 한 겹)만** 계획에 넣었습니다 — OR·NOT 조합은 미계획입니다.')
    _why(f'{nm} 에 예/아니오로 답하는 조건(이산 필터)을 걸면 어떻게 되는지입니다.',
         '분위·절대값과 달리 눈금이 없는 조건입니다(예: 「신고가 경신」·「거래량 급증」). '
         '지금은 계획만 있고 **실행 전**입니다.',
         '실행된 칸이 없으므로 결과가 없습니다 — 빈 상태를 그대로 표시합니다.',
         '1·2단계가 끝난 뒤 채워집니다. 그 전까지 이 칸의 성적을 추정하지 않습니다.',
         'AND·OR·NOT 중 지금 계획된 것은 AND 한 겹뿐이라, 「A 이거나 B」 같은 규칙은 아직 탐색 범위 밖입니다.')


def _f_top(D, key, nm, mkts, min_sell, tsrc, EX):
    """🏆 상위 전략 — 매수 후보가 아니라 **운이 섞인 상위 칸**."""
    FD = _fx_rows(D, key)
    d = _valid(FD[FD['market'].isin(mkts)], min_sell) if len(FD) else FD
    if not len(d):
        st.caption('해당하는 칸이 없습니다.')
        return
    d = d.sort_values('CAGR', ascending=False).head(20)
    rr = [{'시장': MK.get(r['market'], r['market']), '전략 조건': _label(str(r['uid']), EX)[1],
           '겹': {'1b': '1팩터', '1c': '1팩터', '2a': '2팩터', '2b': '3팩터'}.get(str(r['tag']), str(r['tag'])),
           'CAGR(%)': round(float(r['CAGR']), 2), 'MDD(%)': round(float(r['MDD']), 2),
           '매도(건)': int(r['매도']) if np.isfinite(r['매도']) else None,
           '상승장초과(%p)': r['장세_상승'], '횡보장초과(%p)': r['장세_횡보'], '하락장초과(%p)': r['장세_하락']}
          for _, r in d.iterrows()]
    rf = pd.DataFrame(rr)
    tsrc(SRC_PUB + ' · 상위 20칸 · 단위 %/%p/건', asof=_asof(D))
    st.dataframe(rf, hide_index=True,
                 column_config={c: _num(c) for c in rf.columns if c.endswith('(%)') or c.endswith('(%p)')})
    _why(f'{nm} 가 들어간 칸 중 CAGR 이 높았던 상위 20개입니다.',
         f'유효 칸(매도 {min_sell}건 이상)만 줄을 세웠습니다. 1·2단계가 섞여 있어 「겹」 열로 구분했습니다.',
         '전략 조건과 성적, 장세별 지수 초과폭입니다.',
         '**이 목록은 매수 후보가 아닙니다.** 2만 칸 중 상위만 모은 것이라 운으로 올라온 칸이 섞여 있습니다. '
         '장세 세 칸이 모두 양수인 칸이 그나마 덜 위태롭습니다.',
         '**벤치마크 초과는 통계적 검증 통과와 다릅니다.** 개별 칸에 대한 검증 결과는 없습니다 — '
         'PBO·DSR 은 단계 단위 집계값입니다(결과 지도 → 신뢰도 점검).')


def _factor(D: dict, F: dict, mkts: list, min_sell: int, tsrc):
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

    _overview(D, F, mkts, min_sell, tsrc, nb, fields, thin)

    st.divider()
    st.markdown('### 팩터 하나 자세히 보기')
    opts = [f for _, f in fields]
    lab = {f: f'{_fname(f)}  ·  {g}' for g, f in fields}
    key = st.selectbox('팩터', opts, index=0, format_func=lambda f: lab.get(f, f), key='exh_fkey')
    nm = _fname(key)
    base = {m: _baseline(D, m) for m in mkts}
    st.caption('분위수 = 전 종목 안에서 몇 등인가 · 상대 임계 = 상위 몇 %를 살까 · 절대값 = 실제 숫자가 얼마인가 · 상·하한 = 한쪽만 걸러내면 어떤가')

    tabs = st.tabs(['요약', '분위수', '상대 임계', '절대값', '상·하한',
                    '2팩터', '3팩터', '이산 필터', '상위 전략'])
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
    with tabs[5]:
        _f_pair(D, F, key, nm, mkts, base, min_sell, tsrc, EX)
    with tabs[6]:
        _f_triple(D, F, key, nm, mkts, base, min_sell, tsrc, EX)
    with tabs[7]:
        _f_digital(D, key, nm, mkts, min_sell, tsrc, digital)
    with tabs[8]:
        _f_top(D, key, nm, mkts, min_sell, tsrc, EX)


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
         '질문': '단일 팩터의 특정 분위 구간만 편입 — 1분위·3분위를 분리 측정하여 단조성 여부를 판별합니다.'},
        {'단계': '1단계 ② 단측 임계', '방식': '전수',
         '격자': f'분위 {min(cuts) if cuts else "-"}~{max(cuts) if cuts else "-"} 를 {len(cuts)}점 × 상위·하위 양방향',
         '필드당 칸': len(cuts) * 2, '실측 칸': tag_n.get('1c', 0),
         '질문': '단일 팩터의 단측 임계 — 기준값 이상(이하)만 편입합니다.'},
        {'단계': '2단계 ⓐ 2팩터 격자', '방식': '전수',
         '격자': f'{len(fields)}개 팩터 전 쌍 × {nb}×{nb} 구간',
         '필드당 칸': nb * nb, '실측 칸': tag_n.get('2a', 0),
         '질문': '2팩터 교차 — 전 쌍을 5×5 구간으로 측정합니다.'},
        {'단계': '2단계 ⓑ 3팩터', '방식': '가지치기 (앞 단계 생존만)',
         #   2026-12-24 — '상위 N개'는 이제 사실과 다르다. N 은 폭주를 막는 **천장**이고,
         #   지금은 두 시장 다 그 아래라 지배 쌍이 **전부** 넘어간다(미국 233 · 한국 111).
         '격자': (f'자리표를 지배한 쌍 **전부** × 남은 팩터 × {nb} 구간 '
                f'(천장 {getattr(EX, "S2_MAX_PAIRS_FOR_TRIPLE", "-")}쌍)'),
         '필드당 칸': nb, '실측 칸': tag_n.get('2b', 0),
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
        st.markdown('\n'.join(f'- **{k}** — {_md(v).replace('v1.9', '규칙')}' for k, v in how.items()))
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


# ── 구역 7. 다음 탐색 방향 ──────────────────────────────────────────
def _next(D: dict, min_sell: int):
    S, T = D['summary'], D['tried']
    prog = (S.get('진행') or {}) if isinstance(S.get('진행'), dict) else {}
    stages = (S.get('검증') or {}).get('단계') or {}
    out = []
    for v in prog.values():
        if isinstance(v, dict) and (v.get('left') or 0) > 0:
            out.append(f"**{MK.get(v.get('market'), v.get('market'))} {STAGE_TXT.get(int(v.get('stage') or 0), '')}** — "
                       f"남은 {int(v['left']):,}조합을 마저 측정합니다(계획표는 유한하며 완료 시 정지합니다).")
    for k, v in stages.items():
        p = (v.get('PBO') or {}).get('pbo')
        if p is not None and p >= 0.5:
            out.append(f"**{k}** — PBO {p:.0%}. 본 단계의 결과로는 전략을 선정하지 않습니다. "
                       f"다음 단계로 넘길 생존자를 본 단계에서 선별하는 방식 자체를 재검토해야 합니다.")
        d = (v.get('DSR') or {}).get('dsr')
        if d is not None and d < 0.1:
            out.append(f"**{k}** — DSR {d:.3f}. 1등의 샤프가 시도 횟수({v.get('시도'):,}번)로 설명됩니다. "
                       f"조합 수를 늘리면 기준선만 상승합니다 — 팩터를 **더 넓게** 가 아니라 **다르게** 보아야 합니다.")
    for m in ('KR', 'US'):
        d = _valid(T[T['market'] == m], min_sell) if len(T) else pd.DataFrame()
        bm = _baseline(D, m).get('BM_CAGR')
        if len(d) and bm is not None and np.isfinite(float(bm or np.nan)) and float(d['CAGR'].median()) < float(bm):
            out.append(f"**{MK[m]}** — 유효 {len(d):,}칸의 **중앙** CAGR {float(d['CAGR'].median()):.1f}% < 지수 {float(bm):.1f}%. "
                       f"분포의 가운데가 지수 아래면, 상위 조합이 높게 보이는 것은 꼬리를 선택한 결과일 수 있습니다.")
    if not out:
        out.append('계획표가 비었고 경고 지표도 없습니다. 새 축을 열려면 `PLAN_VER` 를 올려야 하고, '
                   '그러면 uid 가 바뀌어 처음부터 다시 돕니다.')
    for s in out:
        st.markdown('- ' + s)
    st.caption('이 목록은 장부와 검증 지표에서 **기계적으로** 뽑은 것이고, 어느 전략을 사라는 뜻이 아닙니다. '
               '다음에 무엇을 더 재 볼지에 대한 제안입니다.')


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
    _mpl = m.get('plans') or {'': m.get('plan')}
    _plw = m.get('plan_was') or {}
    _was = m.get('data_was') or {}
    _ixl = m.get('index_log') or []
    st.caption(f"📏 **측정 조건 고정** — 계획표 "
               + ' · '.join(f"{k} {v}" + (f"(옛 {_plw[k]} 는 보관본)" if k in _plw else '')
                            for k, v in _mpl.items() if v)
               + f" · {_span_txt(m)} · 종료일은 전 조합 동일 · "
               f"데이터 지문 " + ' · '.join(
                   f'{k} `{v}`' + (f'(지문 {len(_was[k])}회 바뀜)' if k in _was else '')
                   for k, v in (m.get('data') or {}).items()) +
               (f" · 지수 `{m.get('index')}`" + (f'(지문 {len(_ixl)}회 바뀜)' if _ixl else '')
                if m.get('index') else '') +
               f" · 실행 {len(runs)}회" + (f" · ⛔ 조건 불일치로 거부 {len(bad)}회" if bad else '') +
               ' · 배당 미반영(가격 수익률)')
    #   2026-12-23 차니 — 판을 올린 시장은 새 판이 옛 판을 넘어설 때까지 **옛 판을 같이 보여 준다**
    #   (그래야 다시 재는 동안 그 시장이 화면에서 사라지지 않는다). 섞은 사실을 적는다.
    _op = _oldplan(_mtimes_plan())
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


def render(tsrc, market: str | None = None, section: str = 'map'):
    """전수 탐색(= 🔬 연구실의 카탈로그) 화면. `tsrc(label, path=)` = 표 위에 '출처 · 마지막 갱신' 콜백.

    2026-12-21 차니 — 🔭 전수 탐색과 🔬 연구실을 **'연구실' 하나로** 합치면서 이 모듈을 두 쪽으로 나눈다.
      `section='map'`    🗺️ 결과 지도 — 요약 카드 → 시장별 표 → **산점도 → 바로 아래 전략 목록 표** → 보고 카드.
      `section='factor'` 🧩 팩터별 보기 — 팩터 한 개를 파고든다 + 탐색 범위(같은 주제라 합쳤다).
    ⚠️ 장부 읽기·경고·컨트롤은 **두 쪽이 똑같이** 쓴다 — 같은 필터를 두 번 적지 않는다.
    """
    # ⚠️ 2026-12-21 — '연구 기록 · 과거 성적 · 권유 아님' 캡션은 **바깥 🔬 연구실 탭이 한 번** 적는다.
    #   여기서 또 적으면 같은 문장이 두 줄 연속으로 나온다(차니: 중복되는 내용 모두 합칠 것).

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
        D = _load(_mtimes())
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
    have_s = sorted({int(s) for s in T['stage'].dropna().unique() if s > 0}) if len(T) else []
    c = st.columns([1.5, 3.6, 1.2], vertical_alignment='bottom')
    more = c[2].popover('상세 조건', use_container_width=True)
    # 기본값은 사이트 상단 시장 선택(_GMKT)을 따른다 — 탭을 옮길 때 보던 시장이 바뀌지 않게.
    #   (CLAUDE.md '시장 선택은 _GMKT 하나'. 이 탭은 그 줄이 보이지 않는 자리라 칩을 두되 씨앗은 _GMKT 다.)
    _opt = ['전체'] + [MK[m] for m in have_m]
    _dflt = MK.get(market, '전체') if market in MK else '전체'
    msel = c[0].segmented_control('시장', _opt, default=_dflt if _dflt in _opt else '전체', key='exh_mkt') or '전체'
    ssel = more.pills('측정 단계', [STAGE_TXT[s] for s in have_s], selection_mode='multi', default=None, key='exh_stage') or []
    # 택1 = segmented_control (사이트 공통 컨트롤 표준 — selectbox 는 항목 10개+ 일 때만)
    mins = more.segmented_control('최소 매도 건수(건)', [MIN_SELL, 50, 100, 200, 500], default=MIN_SELL,
                                  key='exh_minsell', format_func=lambda v: f'{v:,}',
                                  help=f'매도 {MIN_SELL}건 미만은 성적으로 세지 않습니다(우연입니다). 더 올리면 표본이 두꺼운 칸만 남습니다.') or MIN_SELL
    mkts = have_m if msel == '전체' else [m for m in have_m if MK[m] == msel]
    stages = [s for s in have_s if STAGE_TXT[s] in ssel]

    _per, DP, _info = (None, None), D, []
    if section != 'factor' and ACTIVE == DIR:    # 기간 — 요약 표·산점도·목록이 모두 따른다
        Y = _years(_ykey())
        with c[1]:
            _per = _period_pick(Y, mkts)
        if _per[0] and (st.session_state.get('exh_sc_gran') or '5분위') != '5분위':
            st.info('기간 필터는 **5분위** 눈금에서만 됩니다. 지금 눈금(정밀 격자)은 전체 기간 성적뿐이라 전체 기간으로 보여 드립니다.')
            _per = (None, None)
        if _per[0]:
            DP, _info = _apply_period(D, Y, *_per)
            _period_note([x for x in _info if x['market'] in mkts], mkts)

    if section == 'factor':                      # 🧩 팩터별 보기 — 팩터 한 개를 파고드는 쪽
        _factor(D, F, mkts, int(mins), tsrc)
        #   '무엇을 어디까지 돌려 봤나'(격자·내부 키)와 자료 기준은 접는다 — 팩터 표가 먼저다
        with st.expander('🗂️ 측정 기록 — 자료 기준 · 측정 범위'):
            _spectrum(D, tsrc)
            st.divider()
            _conditions_banner()
        return

    with top:
        _headline(DP, mkts, int(mins), [x for x in _info if x['market'] in mkts], tsrc)   # ① 결론 · 비교표

    # 2026-12-21 차니 — 안쪽 탭 6개를 없앴다("쓸데없는 탭 비치가 너무 많음").
    #   같은 장부를 여섯 번 나눠 설명하던 것을 **한 줄 흐름**으로 세운다:
    #   ② 산점도(전체를 한눈에 — "산점도 무조건 있어야 된다") → ③ 바로 아래 전략 목록 표
    #   → ④ 읽어낸 것·신뢰도·다음 방향은 접은 보고 카드. 팩터별 보기는 옆 탭(section='factor').
    _charts(DP, mkts, stages, int(mins), tsrc, F, period=_per)  # ② 산점도 — F = 정밀 격자(10·20분위·숫자 눈금)
    st.divider()
    shown = _tops(DP, mkts, stages, int(mins), tsrc, F, period=_per)  # ③ 전략 목록 표
    _exact_block(shown or [], _per)               # ③-b 고른 전략을 그 구간으로 정확히 다시 재기
    st.divider()
    # ④ 아래는 전부 접는다 — 결론·그래프·목록만으로 읽히고, 근거와 작업 기록은 필요한 사람이 편다(2026-12-25)
    with st.expander('🔎 해석과 신뢰도 점검 — 이 숫자의 한계'):
        _findings_block(D, F, MIN_SELL)
        st.divider()
        _stage_pbo(D, tsrc)                      # 단계별 PBO·DSR
        st.divider()
        _trust(D, F, int(mins), tsrc)
    with st.expander('📋 연구 개요 — 목적 · 측정 범위 · 한계'):
        _brief(D, F, tsrc)
    with st.expander('🗂️ 측정 기록 — 자료 기준 · 진행 · 변경 이력'):
        _conditions_banner()
        st.divider()
        _kpi(D, tsrc)
        st.divider()
        _next(D, int(mins))

    if os.path.exists(REPORT):
        with st.expander('📄 누적 보고서 원문 (REPORT.md)'):
            try:
                st.markdown(open(REPORT, encoding='utf-8').read()[:60000])
            except Exception as e:
                st.caption(f'보고서를 읽지 못했습니다 — {type(e).__name__}')
