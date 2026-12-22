# -*- coding: utf-8 -*-
"""토요일 매매 계획 직전 RS 점검 — results/returns.json 이 이번 주 마지막 거래일 시세로 계산됐는가.

  python tools/check_rs_fresh.py            # 낡았으면 exit 1
  python tools/check_rs_fresh.py --need     # 다시 계산해야 하면 'yes', 아니면 'no' 출력

'date'(실행일)만 보면 시세 수집이 실패해 옛 캐시로 계산한 파일도 새것으로 보인다. 그래서 시장별 가격 기준일(px)을 본다.
토요일 기준 수요일까지 허용한다 — 연휴로 금요일·목요일에 장이 쉰 주를 고장으로 보지 않기 위해서다.
"""
import json
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_LAG = 3        # 마지막 거래일이 실행일보다 며칠 앞까지 정상인가(토요일 기준 수요일)
MIN_PCT = 80.0     # 그 날짜까지 시세가 들어온 종목 비율


def problems(d: dict, today: date) -> list:
    out = []
    if not d.get('px'):
        return ['가격 기준일(px)이 없는 옛 형식']
    for m in ('KR', 'US'):
        x = d['px'].get(m)
        if not x:
            out.append(f'{m} 시세 없음'); continue
        lag = (today - date.fromisoformat(x['date'])).days
        if lag > MAX_LAG:
            out.append(f"{m} 가격 기준일 {x['date']} — {lag}일 전")
        if x['pct'] < MIN_PCT:
            out.append(f"{m} 최신 시세 {x['pct']}% (<{MIN_PCT:.0f}%)")
    return out


def main(argv):
    today = date.today()
    try:
        with open(os.path.join(ROOT, 'results', 'returns.json'), encoding='utf-8') as f:
            d = json.load(f)
    except Exception as e:
        d = {}
        print(f'returns.json 읽기 실패: {e}', file=sys.stderr)
    bad = problems(d, today)
    if '--need' in argv:
        print('yes' if bad or d.get('date') != str(today) else 'no')
        return 0
    if bad:
        print('::error title=RS 갱신 실패::' + ' · '.join(bad))
        return 1
    print(f"RS 정상 — 계산일 {d.get('date')} · 가격 기준 {d['px']}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
