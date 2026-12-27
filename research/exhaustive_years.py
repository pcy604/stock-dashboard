# -*- coding: utf-8 -*-
"""전수 백테스트 칸마다 **연도별 조각** — 연구실 '구간' 필터의 원천 (2026-12-23 차니: 시작연도 필터).

왜: 장부(tried.jsonl)에는 전체 기간 성적 한 쌍뿐이고 월간 곡선은 후보 몇 %에만 있다. 그 후보도 **전체 기간**이 좋은 것
    위주라, 전체로는 평범해도 최근이 좋은 전략은 구간 필터에 아예 안 보였다.
무엇: 칸 하나를 다시 돌려(장부와 같은 명세·패널·종료일) 연도마다 다섯 값을 남긴다.
      r = 그해 수익 · hi/lo = 그해 최고/최저(직전 연말 대비) · dd = 그해 안의 최대 낙폭 · n = 매도 건수
      앞 네 개는 로그 ×10,000 정수다. 이 다섯이면 **어느 연속 구간이든** CAGR 과 주간 MDD 가 정확히 나온다(period()).
검증: 전체 구간을 합친 값이 장부의 CAGR·MDD 와 0.02%p 안에서 같아야 저장한다. 하나라도 다르면 멈춘다.
전체 기간 매도가 MIN_SELL 미만인 칸은 뺀다 — 구간 매도는 그보다 많을 수 없어 어떤 구간에서도 성적으로 세지 않는다.

  python research/exhaustive_years.py --market KR --work <임시 이어하기 파일> [--budget 초] [--jobs 4]
      → results/exhaustive_years/KR.parquet · KR.json   (끊기면 이어서. 이미 잰 칸은 다시 안 돌린다)
⚠️ results/exhaustive/ 밖에 둔다 — 그 폴더는 research-exhaustive 워크플로가 통째로 커밋한다.
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'results', 'exhaustive_years')
COLS = ('r', 'hi', 'lo', 'dd', 'n')
K = 1e4


def slices(eq: pd.Series, sells=None) -> dict:
    """평가액 곡선 → {연도: (r, hi, lo, dd, n)}. 그해의 기준점 = 직전 해 마지막 값(첫해는 첫 값)."""
    v = eq.to_numpy(float); y = eq.index.year.to_numpy(); out = {}
    cnt = {} if sells is None else pd.Series(pd.DatetimeIndex(sells).year).value_counts().to_dict()
    L = np.log(np.maximum(v / v[0], 1e-9))
    for yy in np.unique(y):
        i = np.flatnonzero(y == yy); a = max(i[0] - 1, 0)
        p = L[a:i[-1] + 1]; b = round(L[a] * K)            # 맨 처음부터 잰 로그를 반올림하고 뺀다 — 해마다 따로 반올림하면
        q = [round(x * K) - b for x in (p[-1], p.max(), p.min())]      # 오차가 20여 년치 쌓여 전체 구간이 장부와 0.02%p 넘게 어긋났다
        q.append(round((p - np.maximum.accumulate(p)).min() * K))
        out[int(yy)] = tuple(int(np.clip(x, -32000, 32000)) for x in q) + (int(cnt.get(yy, 0)),)
    return out


def period(A: dict, years: list, y0: int, y1: int, days: float) -> tuple:
    """연도별 조각을 이어 [y0, y1] 의 (CAGR %, MDD %, 매도). A = {'r': (칸 × 연도) 배열, …}, days = 그 구간의 날수."""
    ix = [i for i, y in enumerate(years) if y0 <= y <= y1]
    m = len(A['r']); cum = np.zeros(m); peak = np.zeros(m); dd = np.zeros(m); n = np.zeros(m, int)
    for i in ix:
        dd = np.minimum(dd, np.minimum(A['dd'][:, i] / K, cum + A['lo'][:, i] / K - peak))
        peak = np.maximum(peak, cum + A['hi'][:, i] / K); cum = cum + A['r'][:, i] / K; n = n + A['n'][:, i]
    return np.expm1(cum * 365.25 / days) * 100, np.expm1(dd) * 100, n


def span_days(meta: dict, y0: int, y1: int) -> float:
    return (pd.Timestamp(meta['last'][str(y1)]) - pd.Timestamp(meta['base'][str(y0)])).days


def same_data(man: dict, mk: str) -> set:
    """이어 써도 되는 자료 지문 = 장부의 지금 지문 + 사람이 '같다'고 판정해 장부 data_was 에 적은 옛 지문."""
    return {man['data'][mk]} | {w['old'] for w in (man.get('data_was') or {}).get(mk, [])}


def still_shown(man: dict, mk: str, uids) -> bool:
    """저장된 조각이 **옛 판** 것이고 새 판이 아직 완주 전인가 — 그동안 화면은 옛 판 결과를 보여 준다(ui_exhaustive._oldplan).

    2026-12-25 차니 "한국은 왜 기간 적용이 안 돼?" — 판을 올리자마자 옛 조각을 지워, 화면의 한국 결과는 옛 판인데
    기간 필터만 사라졌다. 지운 조각 37,880칸은 그 결과와 전부 일치했다. 칸 이름에 판이 들어 있어 새 판과 섞이지 않는다.
    """
    new = (man.get('plans') or {}).get(mk)
    return bool(new) and len(uids) > 0 and not any(u.startswith(new + '|') for u in uids) \
        and (man.get('plans_done') or {}).get(mk) != new


def _job(uid):
    spec = G['X'].spec_of(uid, G['base'])
    r = G['UQ'].run_raw(G['mk'], spec, G['P']); t = r['trades']
    s = slices(r['equity'], t.loc[t['구분'] == '매도', '날짜'] if len(t) else [])
    return uid, s, (len(r['equity']), str(r['equity'].index[0])[:10], str(r['equity'].index[-1])[:10])


G = {}


def main():
    a = argparse.ArgumentParser(); a.add_argument('--market', required=True); a.add_argument('--work', required=True)
    a.add_argument('--budget', type=float, default=1e9); a.add_argument('--jobs', type=int, default=4); a.add_argument('--limit', type=int, default=0)
    a = a.parse_args(); t0 = time.time(); mk = a.market
    os.chdir(ROOT); sys.path[:0] = [ROOT, os.path.join(ROOT, 'research')]
    import exhaustive_search as X
    UQ, _ = X._uq(); P = UQ._panel(mk); man = json.load(open(X.MANIFEST, encoding='utf-8')); base = X.base_spec(mk, 'v19')
    if X.data_fp(P, man['end']) != man['data'][mk]:
        sys.exit('패널 지문이 장부와 다르다 — 잰 조건이 달라 저장하지 않는다')
    led = {u: r for u, r in X.load().items() if r.get('market') == mk and r.get('CAGR') is not None
           and ((r.get('매도') or 0) >= X.MIN_SELL or r.get('stage') == 0)}
    done = {}
    if os.path.exists(a.work):
        for ln in open(a.work, encoding='utf-8'):
            try:
                o = json.loads(ln); done[o['uid']] = o['y']
            except ValueError:
                pass                                         # 끊긴 마지막 줄
    stale = False
    if os.path.exists(os.path.join(OUT, f'{mk}.json')):       # 이미 저장된 칸도 다시 안 돌린다(같은 패널·종료일일 때만)
        m0 = json.load(open(os.path.join(OUT, f'{mk}.json'), encoding='utf-8'))
        stale = not (m0['data'] in same_data(man, mk) and m0['end'] == man['end'])
        if stale and still_shown(man, mk, pd.read_parquet(os.path.join(OUT, f'{mk}.parquet'), columns=['uid'])['uid']):
            print(f'{mk} 새 판이 완주 전 — 화면이 옛 판을 보여 주는 동안 옛 판 조각을 그대로 둔다'); return
        if not stale:
            d0 = pd.read_parquet(os.path.join(OUT, f'{mk}.parquet'))
            V = d0[[f'{c}{y}' for y in m0['years'] for c in COLS]].to_numpy().reshape(len(d0), len(m0['years']), len(COLS)).tolist()
            for u, v in zip(d0['uid'], V):
                done.setdefault(u, {str(y): x for y, x in zip(m0['years'], v)})
    todo = [u for u in led if u not in done]; todo = todo[:a.limit] if a.limit else todo
    print(f'{mk} 대상 {len(led):,} · 끝냄 {len(set(led) & set(done)):,} · 이번 {len(todo):,}', flush=True)
    if not todo and not os.path.exists(a.work):
        if stale:
            #   2026-12-24 — 판을 올린 직후(KR p3→p5)는 새 판 칸이 0개라 여기서 끝났고, **옛 자료로 잰
            #   조각 파일이 그대로 남아** 장부와 다른 자료를 화면이 들고 있었다(test_period_view 실패).
            #   옛 자료 조각은 지운다 — 화면은 '연도별 자료가 아직 없다'로 보인다. 새 칸이 생기면 다시 만든다.
            for x in ('.json', '.parquet'):
                if os.path.exists(os.path.join(OUT, mk + x)):
                    os.remove(os.path.join(OUT, mk + x))
            print(f'{mk} 저장된 조각이 장부와 다른 자료(판 전환) — 지웠다. 새 판 칸이 쌓이면 다시 만든다')
            return
        print('새 칸 없음 — 파일을 다시 쓰지 않는다'); return
    b = UQ.run_raw(mk, dict(base), P); e, bm = b['equity'], b['bench'].dropna()      # 달력·지수, 그리고 자식이 나눠 쓸 지표 캐시
    ys = sorted({int(y) for y in e.index.year}); axis = (len(e), str(e.index[0])[:10], str(e.index[-1])[:10])
    G.update(X=X, UQ=UQ, P=P, base=base, mk=mk)
    if todo:
        with mp.get_context('fork').Pool(a.jobs) as pool, open(a.work, 'a', encoding='utf-8') as f:
            for i, (u, s, ax) in enumerate(pool.imap_unordered(_job, todo, chunksize=2), 1):
                if ax != axis:
                    sys.exit(f'{u} 달력이 다르다 {ax} != {axis}')
                done[u] = {str(k): v for k, v in s.items()}
                f.write(json.dumps(dict(uid=u, y=done[u]), ensure_ascii=False) + '\n'); f.flush()
                if i % 200 == 0:
                    print(f'  {i:,}/{len(todo):,} · {time.time() - t0:.0f}s', flush=True)
                if time.time() - t0 > a.budget:
                    pool.terminate(); break
    uids = [u for u in led if u in done]
    A = {c: np.array([[done[u][str(y)][j] for y in ys] for u in uids], dtype='int16') for j, c in enumerate(COLS)}
    meta = dict(market=mk, end=man['end'], data=man['data'][mk], plan=man['plan'], years=ys, cells=len(uids), of=len(led), made=time.strftime('%Y-%m-%d'),
                base={str(y): str((e.index[e.index.year < y][-1:].append(e.index[:1]))[0])[:10] for y in ys},
                last={str(y): str(e.index[e.index.year == y][-1])[:10] for y in ys},
                bench={str(y): v[:4] for y, v in slices(bm.reindex(e.index).ffill().bfill()).items()})
    c, d, n = period(A, ys, ys[0], ys[-1], span_days(meta, ys[0], ys[-1]))
    bad = [(u, led[u]['CAGR'], round(float(c[i]), 2), led[u]['MDD'], round(float(d[i]), 2)) for i, u in enumerate(uids)
           if abs(c[i] - led[u]['CAGR']) > .02 or abs(d[i] - led[u]['MDD']) > .02]
    if bad:
        sys.exit(f'장부와 다른 칸 {len(bad)}개 — 저장하지 않는다. 예: {bad[:5]}')
    os.makedirs(OUT, exist_ok=True)
    df = pd.DataFrame({'uid': uids, **{f'{k}{y}': A[k][:, i] for k in COLS for i, y in enumerate(ys)}})
    df.to_parquet(os.path.join(OUT, f'{mk}.parquet'), index=False, compression='zstd')
    json.dump(meta, open(os.path.join(OUT, f'{mk}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'저장 {len(uids):,}칸 · 장부와 전부 일치 · {os.path.getsize(os.path.join(OUT, mk + ".parquet")) / 1e6:.1f}MB', flush=True)


if __name__ == '__main__':
    main()
