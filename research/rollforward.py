# -*- coding: utf-8 -*-
"""살아남은 칸을 **매주 최신 종료일로 다시 잰다** (2026-12-23 차니 지시).

왜 필요한가 — 전수 탐색은 측정 조건을 고정한다(`manifest.end`, 지금 2026-12-07).
그래야 88,000칸을 **서로 비교**할 수 있다. 그런데 고정은 곧 낡음이다: 주차가 지나도
화면 숫자는 12-07 기준에 머문다. 차니: "끝나는 순간부터 낡는 연구는 제품이 아니다."

해법 — **두 층으로 나눈다. 고정 장부는 건드리지 않는다.**
  ① 고정 장부(`tried.*.jsonl`) = 조합을 **찾는** 자료. 종료일 고정. 그대로 둔다.
  ② 롤포워드(`rollfwd.*.jsonl`) = 찾은 조합이 **지금도 되는가**. 매주 최신 종료일로 다시 잰다.
전수 88,000칸을 다시 재면 한국만 26시간이다. 그런데 **살아남은 칸은 100여 개**뿐이고,
그것만 다시 재면 몇 분이다. 화면이 보여 주는 숫자가 바로 그 칸들이다.

고르는 기준(전부 고정 장부에서 · 단일 점수로 줄 세우지 않는다)
  · 출발 v1.9 (언제나 — 비교의 자리표)
  · 파레토 앞면 (CAGR·MDD 두 축 다 더 나은 칸이 없는 칸)
  · CAGR 상위 · Calmar(CAGR/|MDD|) 상위 각각 조금
`--cap` 으로 상한을 둔다(기본 150). 상한에 걸리면 **무엇이 잘렸는지 찍는다.**

종료일은 엔진과 **같은 규칙**으로 뽑는다(패널 마지막 주에서 2주 앞 — 마지막 주는 늦게 고쳐진다).
같은 (uid, 종료일) 은 다시 재지 않는다 → 회차마다 돌려도 종료일이 안 바뀌면 **0칸**이다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import research.exhaustive_search as E       # noqa: E402

RF_MANIFEST = os.path.join(E.OUT, 'rollfwd_manifest.json')


def rf_path(market: str) -> str:
    return os.path.join(E.OUT, f'rollfwd.{market}.jsonl')


def end_of(P) -> str:
    """엔진과 같은 규칙 — 패널 마지막 주에서 2주 앞."""
    d = list(P.dates)
    return str(pd.Timestamp(d[-3] if len(d) >= 3 else d[-1]).date())


def pick(done: dict, market: str, cap: int) -> tuple[list[str], dict]:
    """다시 잴 칸. (uid 목록, 왜 골랐는지)"""
    rows = [r for r in done.values() if r.get('market') == market and r.get('uid')]
    base_uid = f'{E.plan_ver(market)}|0|{market}|base'
    why: dict = {}
    out: list[str] = [base_uid] if base_uid in done else []
    why['출발 v1.9'] = len(out)

    front = E.pareto(rows)
    for r in front:
        if r['uid'] not in out:
            out.append(r['uid'])
    why['파레토 앞면'] = len(front)

    ok = [r for r in rows if isinstance(r.get('CAGR'), (int, float))
          and isinstance(r.get('MDD'), (int, float)) and (r.get('매도') or 0) >= E.MIN_SELL]
    #   상한이 크면 상위 목록도 같이 넓힌다 — 한 회차 예산(900초)이 알아서 멈추므로
    #   상한을 키워도 **추가 비용이 없다.** 중요한 칸부터 재고, 못 다 재면 다음 회차가 잇는다.
    wide = max(25, cap // 4)
    for key, label in ((lambda r: -r['CAGR'], 'CAGR 상위'),
                       (lambda r: -(r['CAGR'] / abs(r['MDD'])) if r['MDD'] else 0, 'Calmar 상위')):
        n = 0
        for r in sorted(ok, key=key)[:wide]:
            if r['uid'] not in out:
                out.append(r['uid'])
                n += 1
        why[label] = n

    if len(out) > cap:
        why['상한에 잘림'] = len(out) - cap
        out = out[:cap]
    why['합계'] = len(out)
    return out, why


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='')
    ap.add_argument('--cap', type=int, default=150)
    ap.add_argument('--budget', type=int, default=900, help='초. 넘으면 다음 회차에 이어 한다')
    a = ap.parse_args()

    mks = [a.market] if a.market else list(E.MARKETS)
    t0 = time.time()
    man = {}
    if os.path.exists(RF_MANIFEST):
        try:
            man = json.load(open(RF_MANIFEST, encoding='utf-8'))
        except Exception:
            man = {}
    total_new = 0
    for mk in mks:
        E.use_shard(mk)
        done = E.load()
        if not done:
            print(f'::warning title=롤포워드::{mk} 고정 장부가 비었다 — 건너뛴다', flush=True)
            continue
        P = E._uq()[0]._panel(mk)
        end = end_of(P)
        frozen = (E._manifest() or {}).get('end')
        uids, why = pick(done, mk, a.cap)
        seen = {(o.get('uid'), o.get('end')) for o in E._readl(rf_path(mk))}
        todo = [u for u in uids if (u, end) not in seen]
        print(f'🔄 {mk} 롤포워드 — 종료일 {end}(고정 {frozen}) · 고른 칸 {len(uids)} '
              f'{why} · 다시 잴 칸 {len(todo)}', flush=True)
        if not todo:
            man[mk] = dict(end=end, frozen=frozen, cells=len(uids), asof=man.get(mk, {}).get('asof'))
            continue
        st = (E._manifest().get('start') or {}).get(mk)
        base = E.base_spec(mk, 'v19', start=st, end=end)
        new = []
        for u in todo:
            if time.time() - t0 > a.budget:
                print(f'   ⏳ 예산 {a.budget}초 — {len(new)}칸에서 멈춘다(다음 회차에 이어 한다)', flush=True)
                break
            try:
                r = E.evaluate(mk, u, E.spec_of(u, base), P)
            except Exception as ex:
                print(f'   ⚠️ {u} 실패: {repr(ex)[:90]}', flush=True)
                continue
            new.append({k: r.get(k) for k in ('CAGR', 'MDD', 'Sharpe', '승률', '매도')}
                       | dict(uid=u, end=end, market=mk, start=st, asof=pd.Timestamp.utcnow().strftime('%F %T')))
        if new:
            with open(rf_path(mk), 'a', encoding='utf-8') as f:
                for o in new:
                    f.write(json.dumps(o, ensure_ascii=False, default=float) + '\n')
            total_new += len(new)
        man[mk] = dict(end=end, frozen=frozen, cells=len(uids), 잰칸=len(seen) + len(new),
                       asof=pd.Timestamp.utcnow().strftime('%F %T'))
        print(f'   → {os.path.basename(rf_path(mk))} 에 {len(new)}칸 추가', flush=True)
    E.use_shard('')
    json.dump(man, open(RF_MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'::notice title=롤포워드::새로 잰 칸 {total_new} · {json.dumps(man, ensure_ascii=False)}', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
