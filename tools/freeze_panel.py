# -*- coding: utf-8 -*-
"""측정용 패널을 **판마다 얼린다** (2026-12-24 차니 — "빨리 정확하게").

왜 — 측정 한 바퀴가 38시간인데 패널은 **매주 토 04:41 UTC + 패널 코드 푸시마다**
다시 만들어진다. 4일짜리 일을 1~7일마다 흔들리는 바닥 위에서 돌리니 끝날 수가 없다.
그래서 3일에 판을 세 번 올렸다(p2→p3 12-22 · p3→p4 US 12-23 · p3→p5 KR 12-24).
12-26(토) 04:41 에 패널이 또 만들어지는데 p5 는 그날 08:00쯤 끝난다 — **끝나기 3시간 전에
무효가 될 참이었다.** `docs/현황.md` 가 12-23 에 이미 적어 둔 고침이다("안 고치면 토요일마다 되풀이된다").

어떻게 — 판이 처음 패널을 받을 때 그 사본을 `quant_panel_{시장}.{판}.parquet` 으로
릴리스에 **한 번** 올린다. 그 뒤로는 살아 있는 패널을 쳐다보지 않고 그 사본만 받는다.
→ 토요일 갱신은 **다음 판**부터 반영된다. 돌아가는 측정은 건드릴 수 없다.

얼린 사본은 **덮어쓰지 않는다**(같은 이름이 있으면 그대로 쓴다) — 덮어쓸 수 있으면 언 게 아니다.
판을 올리면 새 이름이 되므로 다음 판은 저절로 그날의 패널로 언다.

⚠️ `tools/panel_audit.py --freeze` 와 **다른 일이다** — 그쪽은 연도별 지문을 적어
   과거 값이 바뀌면 알려 주는 감시다. 이쪽은 패널 파일 자체를 못 바뀌게 한다. 둘 다 쓴다.
   측정을 시작하기 전에는 `backtest-audit` 스킬(1절)을 먼저 따른다 — 🔴 가 있으면 시작하지 않는다.

쓰기: python tools/freeze_panel.py            # 두 시장
      python tools/freeze_panel.py --market KR
      python tools/freeze_panel.py --dry-run  # 무엇을 받을지만 찍는다(내려받지 않는다)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, 'research'))

TAG = 'quant-panel'


def live_name(market: str) -> str:
    """살아 있는 패널(quant-panel 워크플로가 매주 덮어쓴다)."""
    return f'quant_panel_{market}.parquet'


def frozen_name(market: str, plan: str) -> str:
    """그 판 전용으로 언 사본 — 한 번 올리면 바뀌지 않는다."""
    return f'quant_panel_{market}.{plan}.parquet'


def pick(assets: dict, market: str, plan: str) -> tuple[str, bool]:
    """(받을 자산 이름, 이번에 얼려야 하나).

    얼린 사본이 있으면 그것. 없으면 살아 있는 패널을 받고 **이번 회차가 언다**.
    """
    fz = frozen_name(market, plan)
    if fz in assets:
        return fz, False
    lv = live_name(market)
    if lv in assets:
        return lv, True
    raise SystemExit(f'::error title=패널 없음::{fz} 도 {lv} 도 {TAG} 릴리스에 없다')


def _gh(*args: str, out: str | None = None) -> str:
    """gh api 호출. out 을 주면 그 파일로 바이트를 쏟는다."""
    cmd = ['gh', 'api', *args]
    if out:
        with open(out, 'wb') as fh:
            subprocess.run(cmd, check=True, stdout=fh)
        return ''
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def _repo() -> str:
    r = os.environ.get('GITHUB_REPOSITORY')
    if r:
        return r
    return 'pcy604/stock-dashboard'


def release(repo: str) -> dict:
    """릴리스 한 번만 읽는다 — {자산이름: id} 와 릴리스 id."""
    d = json.loads(_gh(f'repos/{repo}/releases/tags/{TAG}'))
    return {'id': d.get('id'), 'assets': {a['name']: a['id'] for a in (d.get('assets') or [])}}


def main() -> int:
    import exhaustive_search as X

    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='', help='KR 또는 US. 비우면 둘 다')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    repo = _repo()
    mks = [a.market.upper()] if a.market else list(X.MARKETS)
    rel = release(repo)
    os.makedirs(os.path.join(BASE, 'results'), exist_ok=True)
    rc = 0
    for m in mks:
        plan = X.plan_ver(m)
        name, freeze = pick(rel['assets'], m, plan)
        dst = os.path.join(BASE, 'results', live_name(m))
        print(f'{m} 판 {plan} → {name}' + ('  [이번 회차가 얼린다]' if freeze else '  [언 사본]'))
        if a.dry_run:
            continue
        _gh('-H', 'Accept: application/octet-stream',
            f"repos/{repo}/releases/assets/{rel['assets'][name]}", out=dst)
        size = os.path.getsize(dst)
        print(f'   {size / 1048576:.0f}MB')
        if size < 1_000_000:                      # 받다 만 파일로 측정하면 조용히 틀린다
            print(f'::error title=패널이 너무 작다::{m} {size}바이트'); rc = 1; continue
        if not freeze:
            continue
        # 얼리기 — 실패해도 측정은 계속한다(다음 회차가 다시 시도). 다만 **조용히** 넘어가지 않는다:
        #   영영 안 얼면 이 고침은 없는 것과 같고, 토요일마다 판을 버리게 된다.
        fz = frozen_name(m, plan)
        why = []
        for cmd in (['gh', 'release', 'upload', TAG, f'{dst}#{fz}', '--repo', repo],
                    ['gh', 'api', '--method', 'POST', '-H', 'Content-Type: application/octet-stream',
                     f"https://uploads.github.com/repos/{repo}/releases/{rel['id']}/assets?name={fz}",
                     '--input', dst]):
            try:
                subprocess.run(cmd, check=True, capture_output=True, text=True)
                break
            except (subprocess.CalledProcessError, FileNotFoundError) as e:
                why.append(f'{cmd[1]}: {(getattr(e, "stderr", "") or str(e))[:120]}')
        #   올렸다고 믿지 말고 **릴리스를 다시 읽어** 확인한다(2026-12-24 — 이 컨테이너에서는
        #   프록시가 바이너리 업로드를 막아 gh 가 성공처럼 보이고도 안 올라갔다).
        if fz in release(repo)['assets']:
            print(f'   ❄ {fz} 로 얼렸다 — 이 판은 앞으로 이것만 쓴다')
        else:
            print(f'::error title=패널을 못 얼렸다::{m} {plan} — 다음 회차가 다시 시도한다. '
                  f'계속 실패하면 토요일 패널 갱신이 측정을 무효로 만든다. {" · ".join(why)}')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
