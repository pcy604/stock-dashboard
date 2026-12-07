# -*- coding: utf-8 -*-
"""🤖 대량 조합 탐색 — 화면 밖(오프라인)에서 전 조합을 돌리고, **시도한 것을 전부 적는다** (2026-12-07, 차니 요구 6)

차니: "그냥 이 숫자 저 숫자 요 조합 저 조합 다 해 보면서, 과적합인 전략이라도 괜찮은 전략을 찾을 수 있으면 좋겠어."

그래서 **탐색은 막지 않는다.** 대신 거짓말을 막는다. 조합을 많이 돌릴수록 '운으로 1등'이 나오기 쉬우므로,
몇 번 시도했는지를 알아야 그 1등이 진짜인지 판정할 수 있다(DSR 의 N). 화면(`quant_search.search`)은
`MAX_COMBOS=120` 으로 막혀 있는데 그건 **클라우드 화면이 4분 안에 끝나야 해서**이지 통계적 이유가 아니다.
여기서는 그 뚜껑을 열되, 대신 세 가지를 지킨다:

  ① **시도 장부** `results/sweep_trials.jsonl` — 한 조합 = 한 줄(append only). 지운 적 없다.
     같은 (시장·출발 전략·분할일) 가족에서 **지금까지 시도한 전부**가 DSR 의 N 이 된다.
     어제 500개를 돌려 놓고 오늘 1개만 돌린 척하면 안 되기 때문이다.
  ② **판정은 결과를 보기 전에 고정** — `quant_search.judge` 의 ①~④ 를 그대로 쓴다(화면과 같은 기준).
  ③ **DSR·PBO 를 두 벌** 낸다 — 이번 실행만(run) / 가족 누적(family). 둘이 갈리면 누적을 믿는다.

합격해도 '실전 후보'일 뿐이다. 실전 규칙 교체는 사전 등록(`research/*_prereg_*.md`) 뒤 따로 결정한다.

실행:
  python research/sweep.py --market KR --preset v19 --split 2023-01-01 \
      --axes max_pos,trail,rs_min,rs_exit --tag v19_core
  python research/sweep.py --list                      # 쓸 수 있는 축·출발 전략
  python research/sweep.py --audit --market KR         # 장부만 다시 읽어 누적 DSR/PBO

결과: results/sweep_<tag>.json (요약·상위표·판정) · results/sweep_trials.jsonl (장부, 누적)
패널: results/quant_panel_<시장>.parquet 이 없으면 릴리스에서 내려받는다(ui_quant 와 같은 경로).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

LEDGER = os.path.join(ROOT, 'results', 'sweep_trials.jsonl')

# 출발 전략 — ui_quant.PRESETS 의 키를 짧은 이름으로 (화면과 같은 명세를 쓴다, 베끼지 않는다)
PRESET_ALIAS = {
    'v19': '🟢 지금 실전 규칙 (v1.9 · 교집합 10종목)',
    'blank': '🌱 빈 전략 — 처음부터 직접 조합',
    'rs': 'RS 상위 회전 (모멘텀)',
}


def _mods():
    import quant_search as QS
    import ui_quant as UQ
    return QS, UQ


def _spec_id(spec: dict) -> str:
    return hashlib.sha1(json.dumps(spec, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:12]


def _wk(eq) -> pd.Series:
    return eq.pct_change().dropna() if eq is not None and len(eq) > 1 else pd.Series(dtype=float)


def _fam(market: str, preset: str, split: str, axes: dict) -> str:
    """가족 = 같은 시장·출발 전략. 축 구성도, **검증을 어떻게 쪼갰는지도** 가족을 나누지 않는다.

    2026-12-07 수정: 전에는 분할일(split)까지 열쇠에 넣었다. 그래서 검증 방식을 단일 분할에서
    CSCV 로 바꾸자마자 S3 의 329점이 **새 가족**으로 떨어져 N 이 1,884 → 329 로 리셋됐고,
    합격선이 저절로 내려갔다. 장부의 존재 이유를 스스로 깬 것이다. 같은 시장·같은 출발 전략을
    두드린 시도는 평가 방식이 무엇이든 한 가족이다. (옛 줄도 접두사로 같이 읽는다 → N 은 늘기만 한다)
    """
    return f'{market}|{preset}'


# ── 장부 ────────────────────────────────────────────────────────────
def ledger_append(rows: list[dict]):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, 'a', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=float) + '\n')


def ledger_read(fam: str | None = None) -> list[dict]:
    if not os.path.exists(LEDGER):
        return []
    out = []
    with open(LEDGER, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue                      # 깨진 줄 하나가 장부 전체를 못 읽게 하지 않는다
            f = d.get('fam') or ''
            if fam is None or f == fam or f.startswith(fam + '|'):
                out.append(d)       # 옛 줄 'KR|v19|2023-01-01' 도 'KR|v19' 가족으로 읽는다
    return out


def _overfit():
    import importlib.util
    p = os.path.join(ROOT, 'research', 'overfit.py')
    sp = importlib.util.spec_from_file_location('_overfit', p)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def family_dsr(fam: str, r_selected) -> dict:
    """가족 누적 DSR — 고른 전략의 주간 수익률 + **이 가족에서 지금까지 시도한 전부**의 샤프(N).

    overfit.dsr(r_selected, sr_trials) 와 같은 함수를 쓰되, sr_trials 를 이번 실행이 아니라 장부에서 읽는다.
    시도 수가 늘수록 '운으로 나오는 최대 샤프'(sr0)가 올라가므로 합격선이 저절로 높아진다 — 그게 요점이다.
    """
    rows = ledger_read(fam)
    # 같은 조합을 다시 돌린 것은 '시도' 가 아니다 — 서명(spec_id)으로 한 건으로 센다.
    # 안 그러면 재실행만으로 N 이 늘어 합격선이 거짓으로 올라간다(또는 같은 샤프가 분산을 줄여 내려간다).
    seen, uniq = set(), []
    dups = 0
    for r in rows:
        v = r.get('sharpe')
        if not (isinstance(v, (int, float)) and np.isfinite(v)):
            continue
        sid = r.get('spec_id')
        if sid is not None:
            if sid in seen:
                dups += 1
                continue
            seen.add(sid)
        uniq.append(float(v))
    sh = np.array(uniq, float)
    r_selected = np.asarray(r_selected, float)
    if len(sh) < 2 or len(r_selected) < 8:
        return dict(n=int(len(sh)), rows=len(rows), dup=dups, dsr=None)
    O = _overfit()
    d = O.dsr(r_selected, sh)
    return dict(n=int(len(sh)), rows=len(rows), dup=dups,
                dsr=d.get('dsr'), sr0=d.get('sr0'), psr0=d.get('psr0'))


# ── 준비 (민감도·격자 공용) ──────────────────────────────────────────
def _prep(market, preset, split, start, end, n_units):
    """출발 전략·패널·진행률 찍는 run() 을 한 번에. n_units = 돌릴 '조합 수'(1조합 = 학습+검증 2회)."""
    QS, UQ = _mods()
    if preset not in PRESET_ALIAS:
        raise SystemExit(f'출발 전략 이름이 틀렸습니다: {preset} — 쓸 수 있는 것 {list(PRESET_ALIAS)}')
    base = UQ._fill(UQ.PRESETS[PRESET_ALIAS[preset]], market)
    base = dict(base, start=start or ('2017-06-01' if market == 'KR' else '2014-03-01'),
                end=end or pd.Timestamp.today().strftime('%Y-%m-%d'))
    idx = (UQ._IDX[market][0] if hasattr(UQ, '_IDX') else '')
    P = UQ._panel(market)                     # 한 번만 읽고 전부에 돌려 쓴다(54MB parquet)
    t0 = time.time()
    done = {'i': 0}
    tot = 2 * int(n_units)

    def run(spec):
        done['i'] += 1
        if done['i'] % 20 == 0:
            el = time.time() - t0
            print(f"  … {done['i']}/{tot} 실행 {el:.0f}s (남은 예상 {max(0, el / done['i'] * (tot - done['i'])):.0f}s)", flush=True)
        return UQ.run_raw(market, spec, P)

    return base, idx, P, run, t0, tot


# ── S1 축별 민감도 ───────────────────────────────────────────────────
# "다 돌렸다" 는 거짓이다(12-07 차니 지적). 15축 기본 후보만 해도 전 조합 7,166만 개 —
# 전수는 3,200년 걸린다. 그러니 먼저 **한 축씩만 촘촘히** 흔들어 어느 축이 성적을 움직이는지 본다.
# 안 움직이는 축을 격자에 넣으면 조합 수(= DSR 의 N)만 늘어 합격선을 혼자 올린다.
SENS = {
    'max_pos':   [3, 5, 7, 10, 15, 20, 30, 40],
    'trail':     [0, 10, 12, 15, 17, 20, 22, 25, 30, 35, 40],
    'rs_min':    [0, 50, 60, 65, 70, 75, 80, 85, 90, 95],
    'rs_exit':   [0, 30, 40, 50, 60, 70, 80],
    'rebalance': [1, 2, 3, 4, 6, 8, 13],
    'min_hold':  [0, 2, 4, 6, 8, 13, 26],
    'init':      [0.25, 0.34, 0.5, 0.75, 1.0],
    'index_ma':  [0, 3, 5, 8, 10, 13, 20, 40],
    'cooldown':  [0, 1, 2, 4, 6, 8, 13],
    'max_new':   [0, 1, 2, 3, 5, 8],
    'max_w':     [0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 1.0],
    'weight':    ['equal', 'rank', 'mcap', 'inv_vol'],
    'trim':      ['cap', 'target', 'none'],
    'rank_out':  [0, 10, 20, 40, 60, 80, 120],
    'ma_entry':  [0, 3, 5, 8, 10, 13, 20, 40],
}


def run_sens(market: str, preset: str, split: str, tag: str = 'sens',
             start: str | None = None, end: str | None = None, only: list[str] | None = None) -> dict:
    """한 축씩만 흔든다. 축마다 (검증 CAGR 최소~최대 · 학습과 검증이 같은 방향인가)를 낸다.

    이것도 **시도다** — 여기서 어느 축을 격자에 넣을지 고르므로, 장부에 전부 적어 N 에 센다.
    """
    QS, UQ = _mods()
    base, idx, P, run, t0, n_total = _prep(market, preset, split, start, end,
                                           sum(len(v) for k, v in SENS.items() if not only or k in only))
    fam = _fam(market, preset, split, {})
    run_id = time.strftime('%Y%m%dT%H%M%S')
    pre = (pd.Timestamp(split) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    O = QS._overfit()

    def both(spec):
        tr = run(dict(copy.deepcopy(spec), start=base['start'], end=pre))
        te = run(dict(copy.deepcopy(spec), start=split, end=base['end']))
        return tr, te

    b_tr, b_te = both(base)
    out_axes, rows = {}, []
    for k, vals in SENS.items():
        if only and k not in only:
            continue
        pts = []
        for v in vals:
            spec = QS.apply(base, {k: v}, idx)
            tr, te = both(spec)
            a, b = QS._row(tr.get('stats')), QS._row(te.get('stats'))
            eq = pd.concat([QS._wk(tr.get('equity')), QS._wk(te.get('equity'))])
            sh = float(O.sharpe(np.asarray(eq, float))) if len(eq) > 2 else None
            pts.append(dict(값=_py(v), 학습_CAGR=_py(a['CAGR']), 검증_CAGR=_py(b['CAGR']),
                            검증_MDD=_py(b['MDD']), 검증_Calmar=_py(b['Calmar'])))
            rows.append(dict(fam=fam, run=run_id, tag=f'{tag}:{k}', market=market, preset=preset, split=split,
                             combo={k: _py(v)}, spec_id=_spec_id(spec), sharpe=sh,
                             학습_CAGR=_py(a['CAGR']), 검증_CAGR=_py(b['CAGR']), 검증_MDD=_py(b['MDD'])))
        te_v = [p['검증_CAGR'] for p in pts if p['검증_CAGR'] is not None]
        tr_v = [p['학습_CAGR'] for p in pts if p['학습_CAGR'] is not None]
        # 같은 방향인가 — 학습에서 좋았던 값이 검증에서도 좋은가(순위 상관). 음수면 이 축은 뒤집힌다.
        rho = None
        if len(te_v) == len(tr_v) >= 3:
            # 순위로 바꾼 뒤 피어슨 = 스피어만. pandas 의 method='spearman' 은 scipy 를 부르는데
            # 이 환경(과 Streamlit Cloud)에는 scipy 가 없다.
            rho = pd.Series(tr_v).rank().corr(pd.Series(te_v).rank())
            rho = None if rho is None or not np.isfinite(rho) else float(rho)
        out_axes[k] = dict(이름=QS.AXES[k][0], 점=pts,
                           검증_폭=round(max(te_v) - min(te_v), 2) if te_v else None,
                           검증_최고=dict(값=max(pts, key=lambda p: (p['검증_CAGR'] or -1e9))['값'],
                                     CAGR=round(max(te_v), 2)) if te_v else None,
                           학습검증_순위상관=None if rho is None or not np.isfinite(rho) else round(rho, 3))
    ledger_append(rows)
    out = dict(run=run_id, tag=tag, market=market, preset=preset, split=split, kind='sens',
               base_tr=b_tr and QS._row(b_tr.get('stats')), base_te=QS._row(b_te.get('stats')),
               n_points=len(rows), axes=out_axes, elapsed_s=round(time.time() - t0, 1))
    p = os.path.join(ROOT, 'results', f'sweep_{tag}.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=_py)
    print(f'→ {p}')
    return out


def report_sens(out: dict):
    b = out['base_te']
    print(f"\n[{out['tag']}] {out['market']} · {out['preset']} · 축별 민감도 {out['n_points']}점 · {out['elapsed_s']}s")
    print(f"  출발 전략 검증 CAGR {b['CAGR']:.1f}% (낙폭 {b['MDD']:.1f}%)\n")
    print(f"  {'축':<11}{'검증 폭':>8}{'최고 값':>10}{'최고 CAGR':>11}{'학습↔검증':>10}   판정")
    for k, a in sorted(out['axes'].items(), key=lambda kv: -(kv[1]['검증_폭'] or 0)):
        w, best, rho = a['검증_폭'], a['검증_최고'], a['학습검증_순위상관']
        # 폭이 좁으면 격자에 넣어 봐야 N 만 는다. 순위상관이 음수면 학습에서 고른 값이 검증에서 뒤집힌다.
        if w is None:
            v = '— 측정 실패'
        elif w < 5:
            v = '❌ 안 움직인다 — 격자에서 뺀다'
        elif rho is not None and rho < 0:
            v = '⚠️ 뒤집힌다 — 학습으로 못 고른다'
        else:
            v = '✅ 격자 후보'
        print(f"  {k:<11}{w if w is None else f'{w:>7.1f}p'}{str(best['값']) if best else '-':>10}"
              f"{(best['CAGR'] if best else 0):>10.1f}%{('-' if rho is None else f'{rho:+.2f}'):>10}   {v}")
    print("\n  검증 폭 = 그 축만 흔들었을 때 검증 CAGR 의 최대−최소 · 학습↔검증 = 순위상관(음수면 학습 성적이 검증을 뒤집어 예측)")
    print("  ⚠️ 한 축씩 본 것이라 축끼리의 상호작용은 안 보인다. 여기서 고른 축으로 격자를 돌리는 것이 다음 단계다.")


# ── 탐색 ────────────────────────────────────────────────────────────
def run_sweep(market: str, preset: str, split: str, axis_keys: list[str], tag: str,
              start: str | None = None, end: str | None = None, limit: int = 2000,
              axis_values: dict | None = None) -> dict:
    QS, UQ = _mods()
    axes = {k: list((axis_values or {}).get(k) or QS.AXES[k][1]) for k in axis_keys}
    n = int(np.prod([len(v) for v in axes.values()]))
    if n > limit:
        raise SystemExit(f'조합 {n:,}개 — 상한 {limit:,}. --limit 를 올리거나 축을 줄이십시오(1조합 ≈ 4초).')
    base, idx, P, run, t0, _ = _prep(market, preset, split, start, end, n)

    # 화면의 120개 뚜껑은 '클라우드가 4분 안에 끝나야 한다'는 제약이다 — 오프라인에는 해당 없음.
    _cap, QS.MAX_COMBOS = QS.MAX_COMBOS, max(QS.MAX_COMBOS, n)
    try:
        res = QS.search(base, axes, run, split, idx)
    finally:
        QS.MAX_COMBOS = _cap

    df, rets = res['df'], res['rets']
    fam = _fam(market, preset, split, axes)
    run_id = time.strftime('%Y%m%dT%H%M%S')
    rows = []
    for i in range(len(df)):
        r = df.iloc[i]
        sh = float(QS._overfit().sharpe(np.asarray(rets[i], float))) if len(rets.get(i, [])) > 2 else None
        rows.append(dict(fam=fam, run=run_id, tag=tag, market=market, preset=preset, split=split,
                         combo={k: _py(r[k]) for k in axes}, spec_id=_spec_id(QS.apply(base, {k: _py(r[k]) for k in axes}, idx)),
                         sharpe=sh, **{k: _py(r[k]) for k in df.columns if k not in axes}))
    ledger_append(rows)

    v = res['verdict']
    sel = df.iloc[v['pick']]
    fam_n = family_dsr(fam, np.asarray(rets[v['pick']], float))
    out = dict(run=run_id, tag=tag, market=market, preset=preset, split=split,
               axes={k: list(map(_py, vv)) for k, vv in axes.items()}, n_combos=int(len(df)),
               base_tr=res['base_tr'], base_te=res['base_te'],
               pick={k: _py(sel[k]) for k in df.columns},
               verdict=dict(passed=bool(v['passed']), crit=[[c[0], bool(c[1]), c[2]] for c in v['crit']],
                            dsr_run=v.get('dsr'), pbo_run=v.get('pbo'),
                            dsr_family=fam_n.get('dsr'), n_family=fam_n.get('n'), sr0_family=fam_n.get('sr0'),
                            rows_family=fam_n.get('rows'), dup_family=fam_n.get('dup')),
               top=[{k: _py(r[k]) for k in df.columns} for _, r in df.nlargest(20, '학습_Calmar').iterrows()],
               elapsed_s=round(time.time() - t0, 1))
    p = os.path.join(ROOT, 'results', f'sweep_{tag}.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=_py)
    print(f'→ {p}')
    return out


def _py(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, float) and not np.isfinite(x):
        return None
    return x


def report(out: dict):
    v = out['verdict']
    print(f"\n[{out['tag']}] {out['market']} · {out['preset']} · 분할 {out['split']} · 조합 {out['n_combos']:,}개 "
          f"· {out['elapsed_s']}s")
    print(f"  출발 전략  학습 {out['base_tr']['CAGR']:.1f}% / 검증 {out['base_te']['CAGR']:.1f}% "
          f"(낙폭 {out['base_te']['MDD']:.1f}%)")
    pk = out['pick']
    print(f"  고른 조합  {({k: pk[k] for k in out['axes']})}")
    print(f"             학습 {pk['학습_CAGR']:.1f}% / 검증 {pk['검증_CAGR']:.1f}% (낙폭 {pk['검증_MDD']:.1f}%)")
    for name, ok, why in v['crit']:
        print(f"   {'✅' if ok else '❌'} {name} — {why}")
    _nt = (v['dsr_run'] or {}).get('n_trials') if isinstance(v['dsr_run'], dict) else None
    print(f"   과적합 참고: DSR(이번 N={_nt}) {_f(v['dsr_run'], 'dsr')} · PBO(이번) {_f(v['pbo_run'], 'pbo')}"
          f" · DSR(가족 누적 N={v['n_family']}) {_f(v['dsr_family'])}")
    if v.get('dup_family'):
        print(f"     (장부 {v['rows_family']:,}건 중 중복 조합 {v['dup_family']:,}건은 N 에서 뺐다 — 재실행은 새 시도가 아니다)")
    print("     DSR = 이만큼 시도했을 때 운이 아닐 확률(높을수록 좋다, 0.95+ 를 본다) · "
          "PBO = 학습 1등이 검증에서 중앙 이하일 확률(낮을수록 좋다, 0.5 는 동전)")
    print(f"  판정: {'🟢 실전 후보 (사전 등록 후 결정)' if v['passed'] else '🟡 관찰 — 기준을 낮추지 않는다'}")


def _f(x, key=None):
    """overfit.dsr()·pbo() 는 dict 를 돌려준다(sr·sr0·n_trials…) — 보고 줄에는 핵심 숫자 하나만."""
    if isinstance(x, dict):
        x = x.get(key) if key else (x.get('dsr') if 'dsr' in x else x.get('pbo'))
    try:
        return '-' if x is None else f'{float(x):.3f}'
    except (TypeError, ValueError):
        return '-'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR', choices=['KR', 'US'])
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--split', default='2023-01-01')
    ap.add_argument('--axes', default='max_pos,trail,rs_min,rs_exit')
    ap.add_argument('--tag', default=None)
    ap.add_argument('--start', default=None)
    ap.add_argument('--end', default=None)
    ap.add_argument('--limit', type=int, default=2000)
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--audit', action='store_true')
    ap.add_argument('--sens', action='store_true',
                    help='S1 축별 민감도 — 한 축씩만 촘촘히 흔들어 어느 축이 성적을 움직이는지 본다(격자보다 먼저)')
    ap.add_argument('--only', default=None, help='--sens 에서 볼 축만 쉼표로(기본 전부)')
    ap.add_argument('--values', default=None,
                    help="축별 후보값 직접 지정 — 'max_pos=5,7,10,15;ma_entry=0,3,5,10' (안 준 축은 AXES 기본값)")
    a = ap.parse_args()
    if a.list:
        QS, _ = _mods()
        print('축:')
        for k, (nm, vals, _fn) in QS.AXES.items():
            print(f'  {k:<10} {nm} — 기본 후보 {vals}')
        print('출발 전략:', ', '.join(PRESET_ALIAS))
        return
    if a.audit:
        fam = _fam(a.market, a.preset, a.split, {})
        rows = ledger_read(fam)
        uniq = {r.get('spec_id') for r in rows if r.get('spec_id')}
        print(f'가족 {fam} — 장부 {len(rows):,}건 · 서로 다른 조합 {len(uniq):,}개(= DSR 의 N)')
        if rows:
            best = max(rows, key=lambda r: (r.get('검증_CAGR') or -1e9))
            print('  검증 CAGR 최고:', best.get('combo'), round(best.get('검증_CAGR') or 0, 2), '%')
            for t in sorted({r.get('tag') for r in rows}):
                n = sum(1 for r in rows if r.get('tag') == t)
                print(f'  실행 {t}: {n:,}건')
            print('  누적 DSR 은 수익률 시계열이 필요해 탐색 실행 때 함께 낸다.')
        return
    if a.sens:
        only = [x.strip() for x in a.only.split(',')] if a.only else None
        report_sens(run_sens(a.market, a.preset, a.split, a.tag or f'sens_{a.market}_{a.preset}',
                             start=a.start, end=a.end, only=only))
        return
    av = {}
    for part in (a.values or '').split(';'):
        if '=' not in part:
            continue
        k, _, vs = part.partition('=')
        out = []
        for x in vs.split(','):
            x = x.strip()
            try:
                f = float(x)
                out.append(int(f) if f.is_integer() and k.strip() not in ('init', 'max_w') else f)
            except ValueError:
                out.append(x)                       # 글자 축(weight·trim)
        av[k.strip()] = out
    tag = a.tag or f"{a.market}_{a.preset}_{a.axes.replace(',', '-')}"
    report(run_sweep(a.market, a.preset, a.split, a.axes.split(','), tag,
                     start=a.start, end=a.end, limit=a.limit, axis_values=av or None))


if __name__ == '__main__':
    main()
