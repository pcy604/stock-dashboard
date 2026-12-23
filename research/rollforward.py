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

def rf_manifest(market: str = '') -> str:
    """장부 경로. **시장마다 따로** 둔다 — 두 시장 job 이 같은 파일을 고치면
    워크플로의 `git pull --rebase -X theirs` 때문에 에러도 없이 한쪽이 사라진다
    (exhaustive_merge 머리말의 그 사고). 시장을 안 주면 옛 통짜 이름(읽기용)."""
    return os.path.join(E.OUT, f'rollfwd_manifest.{market}.json' if market
                        else 'rollfwd_manifest.json')


def rf_path(market: str) -> str:
    return os.path.join(E.OUT, f'rollfwd.{market}.jsonl')


def end_of(panels: dict, market: str = '') -> str:
    """그 시장의 새 종료일 — 패널 마지막 주에서 2주 앞(마지막 주는 늦게 고쳐진다).

    🚨 2026-12-23 — 처음엔 엔진처럼 **두 패널의 공통 주**에서 뽑았다. 비교 가능성 때문이었다.
       그런데 실측해 보니 **US 패널이 KR 보다 한 주 짧다**(US 2026-12-14 · KR 2026-12-21).
       공통으로 뽑으면 2026-11-30 — 고정 종료일 2026-12-07 보다 **뒤로** 간다. 즉 미국이
       한 주 늦는 한 롤포워드가 **영영 한 칸도 못 잰다.** 기능이 죽는다.
       → 그래서 **시장마다** 뽑는다. 대신 ① 고정보다 앞서면 돌지 않고(`main` 의 관문)
         ② 장부와 화면에 **시장별 기준일**을 적는다. 섞인 날짜를 숨기지 않는다.
       한 시장 안에서는 모든 칸이 같은 종료일이라 **그 시장 안의 비교는 그대로 성립**한다.
       두 시장을 가로질러 비교할 때는 옆에 있는 고정 열(공통 종료일)을 쓰면 된다.
    """
    ds = [panels[market].dates] if market and market in panels else [P.dates for P in panels.values()]
    last = min(d[-1] for d in ds)
    common = sorted(set.intersection(*[set(d[d <= last]) for d in ds]))
    return str(pd.Timestamp(common[-3] if len(common) >= 3 else common[-1]).date())


def pick(done: dict, market: str, cap: int) -> tuple[list[str], dict]:
    """다시 잴 칸을 **중요한 순서로** 줄 세운다. `cap=0` 이면 전부.

    2026-12-23 차니 — "왜 600개만 해. 결국은 다해야지." 맞다. 끝 상태는 **전부**다
    (KR 37,200칸 26.4시간 · US 68,102칸 9.5시간 · 공개 저장소라 Actions 분은 무료).
    그래도 **순서는 둔다.** 한 회차 예산에 끊기면 그다음 회차가 잇는데, 그 사이에도
    화면이 실제로 보여 주는 칸(상위 30칸)은 이미 덮여 있어야 하기 때문이다.

    순서 — ① 출발 v1.9(비교의 자리표) ② 파레토 앞면 ③ CAGR 상위 ④ Calmar 상위
           ⑤ 나머지 쓸 수 있는 칸(CAGR 내림차순) ⑥ 쓸 수 없는 칸(매도 부족·결측)
    ⑥까지 넣는 이유: '쓸 수 없다'도 그 종료일 기준의 사실이다. 종료일이 바뀌면
    매도 건수가 30을 넘어 쓸 수 있게 되는 칸이 생긴다 — 빼 두면 영영 안 들어온다.
    """
    rows = [r for r in done.values() if r.get('market') == market and r.get('uid')]
    base_uid = f'{E.plan_ver(market)}|0|{market}|base'
    why: dict = {}
    out: list[str] = [base_uid] if base_uid in done else []
    seen = set(out)
    why['출발 v1.9'] = len(out)

    def add(it, label):
        n = 0
        for u in it:
            if u not in seen:
                seen.add(u)
                out.append(u)
                n += 1
        why[label] = n

    add([r['uid'] for r in E.pareto(rows)], '파레토 앞면')

    ok = [r for r in rows if isinstance(r.get('CAGR'), (int, float))
          and isinstance(r.get('MDD'), (int, float)) and (r.get('매도') or 0) >= E.MIN_SELL]
    #   상한이 있으면 상위 목록도 그에 맞춰 넓힌다. 상한 0(전부)이면 어차피 ⑤가 다 담는다.
    wide = max(25, (cap // 4) if cap else 25)
    add([r['uid'] for r in sorted(ok, key=lambda r: -r['CAGR'])[:wide]], 'CAGR 상위')
    add([r['uid'] for r in sorted(
        ok, key=lambda r: -(r['CAGR'] / abs(r['MDD'])) if r['MDD'] else 0)[:wide]], 'Calmar 상위')

    if not cap:                                  # 전부 — 나머지를 뒤에 붙인다
        add([r['uid'] for r in sorted(ok, key=lambda r: -r['CAGR'])], '나머지(쓸 수 있는 칸)')
        add([r['uid'] for r in rows], '쓸 수 없던 칸(매도 부족·결측)')
    elif len(out) > cap:
        why['상한에 잘림'] = len(out) - cap
        out = out[:cap]
    why['합계'] = len(out)
    return out, why


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='')
    ap.add_argument('--cap', type=int, default=0,
                    help='0 = 전부(기본). 숫자를 주면 중요한 순서로 그만큼만')
    ap.add_argument('--budget', type=int, default=900, help='초. 넘으면 다음 회차에 이어 한다')
    a = ap.parse_args()

    mks = [a.market] if a.market else list(E.MARKETS)
    t0 = time.time()
    total_new = 0
    #   종료일은 **받은 패널 전부의 공통 주**에서 뽑는다(엔진과 같은 식). 그래서 한 시장만
    #   재는 회차에도 다른 시장 패널을 같이 싣는다 — 안 그러면 시장마다 종료일이 달라진다.
    UQ = E._uq()[0]
    panels = {}
    for mk in E.MARKETS:
        try:
            panels[mk] = UQ._panel(mk)
        except Exception as ex:
            print(f'::warning title=패널 없음::{mk} 패널을 못 읽었다 — {repr(ex)[:80]}', flush=True)
    if not panels:
        print('::error title=롤포워드::패널이 하나도 없다', flush=True)
        return 1
    print(f'🧭 롤포워드 — 받은 패널 {sorted(panels)} · 종료일은 **시장마다** 그 패널의 '
          f'마지막 주에서 2주 앞: ' + ' · '.join(f'{k} {end_of(panels, k)}' for k in sorted(panels)),
          flush=True)
    for mk in [x for x in mks if x in panels]:
        E.use_shard(mk)
        done = E.load()
        if not done:
            print(f'::warning title=롤포워드::{mk} 고정 장부가 비었다 — 건너뛴다', flush=True)
            continue
        P = panels[mk]
        end = end_of(panels, mk)
        m0 = E._manifest() or {}
        frozen = m0.get('end')
        #   ⛔ **뒤로 가지 않는다.** 받은 패널이 고정 때보다 짧으면(릴리스가 덜 올라왔거나
        #      한 시장만 받은 회차) 종료일이 과거로 간다 — 그건 '최신'이 아니라 딴 측정이다.
        if frozen and end < frozen:
            print(f'::warning title=롤포워드 {mk}::새 종료일 {end} 이 고정 {frozen} 보다 앞이라 '
                  f'돌지 않는다(그 시장 패널이 덜 올라왔다)', flush=True)
            continue
        uids, why = pick(done, mk, a.cap)
        seen = {(o.get('uid'), o.get('end')) for o in E._readl(rf_path(mk))}
        todo = [u for u in uids if (u, end) not in seen]
        got = sum(1 for u in uids if (u, end) in seen)
        print(f'🔄 {mk} 롤포워드 — 종료일 {end}(고정 {frozen}) · 재야 할 칸 {len(uids):,} · '
              f'이미 잰 칸 {got:,} · 남은 칸 {len(todo):,} · {why}', flush=True)
        st = (m0.get('start') or {}).get(mk)
        new = []
        if todo:
            base = E.base_spec(mk, 'v19', start=st, end=end)
            for u in todo:
                if time.time() - t0 > a.budget:
                    print(f'   ⏳ 예산 {a.budget}초 — {len(new):,}칸에서 멈춘다'
                          f'(다음 회차가 잇는다)', flush=True)
                    break
                try:
                    r = E.evaluate(mk, u, E.spec_of(u, base), P)
                except Exception as ex:
                    print(f'   ⚠️ {u} 실패: {repr(ex)[:90]}', flush=True)
                    continue
                new.append({k: r.get(k) for k in ('CAGR', 'MDD', 'Sharpe', '승률', '매도')}
                           | dict(uid=u, end=end, market=mk, start=st,
                                  asof=pd.Timestamp.utcnow().strftime('%F %T')))
            if new:
                with open(rf_path(mk), 'a', encoding='utf-8') as f:
                    for o in new:
                        f.write(json.dumps(o, ensure_ascii=False, default=float) + '\n')
                total_new += len(new)
        n_done = got + len(new)
        #   `data` 는 **롤포워드가 쓴 패널의 지문**이다(고정 장부의 지문과 다를 수 있다 —
        #   그게 요점이다: 최신 자료로 다시 잰다). 적어 두지 않으면 무엇으로 쟀는지 모른다.
        man = {mk: dict(end=end, frozen=frozen, cells=len(uids), 잰칸=n_done,
                        덮음=round(100.0 * n_done / max(1, len(uids)), 1),
                        data=E.data_fp(P, end), asof=pd.Timestamp.utcnow().strftime('%F %T'))}
        json.dump(man, open(rf_manifest(mk), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'   → {os.path.basename(rf_path(mk))} 에 {len(new):,}칸 추가 · '
              f'덮음 {man[mk]["덮음"]}% ({n_done:,}/{len(uids):,})', flush=True)
        print(f'::notice title=롤포워드 {mk}::{json.dumps(man[mk], ensure_ascii=False)}', flush=True)
    E.use_shard('')
    print(f'::notice title=롤포워드::새로 잰 칸 {total_new:,}', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
