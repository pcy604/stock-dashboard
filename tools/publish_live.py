# -*- coding: utf-8 -*-
"""실전 원장 → **공개본** 만들기 (2026-11-30)

왜 두 벌인가
  2026-11-22 차니 결정: "실전 원장 성과를 전부 공개한다. 정직성이 이 제품의 차별화다."
  그런데 원장 원본에는 성과와 **계좌 규모**가 같이 들어 있다 — 현금 183,967원, 입금 30만원,
  체결 수수료. 공개 저장소(이 레포)에 그대로 두면 '얼마로 하는지'까지 공개된다.

  → 성과는 공개하고 금액은 뺀다.
     공개(이 파일이 만든다)   live/public_perf.json · live/plan_public.json  ← 레포에 커밋
     비공개(Supabase)          live/ledger.json · trades.jsonl · plan_latest.*  ← tools/state_store.py

무엇이 공개인가 — **비율과 이름만. 원화 금액은 한 글자도 넣지 않는다.**
  · 종목명·코드, 보유 여부, 매수 후 수익률 %, 오늘 수익률 %, 고점 대비 %
  · 규칙 상태(매수 가능/중지/부분 허용), 5주선 이격 %, 보유 종목 수, 첫 매수일
  · 계획표의 규칙 상수·지수 게이트·후보 종목(수량·금액 제외)
  ✗ 현금·평가금·입금·목표금액·주문 수량·수수료·토스 스냅샷

  판단이 애매하면 **빼는 쪽**이다. 한 번 공개하면 되돌릴 수 없다(히스토리에 남는다).

  python tools/publish_live.py          # 두 공개본 다시 만들기
  python tools/publish_live.py --check  # 금액이 섞여 들어갔는지 검사만(CI·테스트용)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / 'live'
PERF_OUT = LIVE / 'public_perf.json'
PLAN_OUT = LIVE / 'plan_public.json'

# 공개본에 **절대** 들어가면 안 되는 키 — 이름으로 거른 뒤 _check 가 한 번 더 본다
MONEY_KEYS = {
    'cash_krw', 'cash_after_krw', 'equity_krw', 'target_krw', 'krw', 'amount_local',
    'deposits', 'deposit', 'fee', 'qty', 'shares', 'avg', 'first_px', 'last_px', 'px',
    'toss', 'cost', 'value', 'eval', 'pnl', 'balance', 'amount',
}


def _j(p, d=None):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception:
        return {} if d is None else d


def _pct(a, b):
    """b 대비 a 의 변화율 %. 금액 두 개로 **비율만** 만든다 — 금액 자체는 내보내지 않는다."""
    try:
        return round((float(a) / float(b) - 1) * 100, 2) if b else None
    except Exception:
        return None


def build_perf(led: dict | None = None) -> dict:
    """원장 → 공개 성과. 금액 없음."""
    led = led if led is not None else _j(LIVE / 'ledger.json')
    out = {'asof': None, 'sleeves': {}, 'note': '금액은 공개하지 않는다 — 비율과 종목만'}
    for sleeve in ('KR', 'US'):
        s = led.get(sleeve) or {}
        pos = s.get('positions') or {}
        rows = []
        for sym, p in pos.items():
            avg, last, peak = p.get('avg'), p.get('last_px'), p.get('peak')
            rows.append({
                'sym': sym, 'name': p.get('name'),
                'ret_pct': _pct(last, avg),                 # 매수 후 수익률
                'from_peak_pct': _pct(last, peak),          # 보유 중 고점 대비(손절 기준과 같은 축)
                'opened': p.get('opened'),
                'adds': int(p.get('adds') or 0),
                'added': bool(p.get('added')),
            })
        rows.sort(key=lambda r: (r['ret_pct'] is None, -(r['ret_pct'] or 0)))
        deps = s.get('deposits') or []
        out['sleeves'][sleeve] = {
            'n': len(rows),
            'since': str(deps[0][0]) if deps and isinstance(deps[0], (list, tuple)) and deps[0] else None,
            'positions': rows,
        }
    dn = [r for sl in out['sleeves'].values() for r in sl['positions'] if r['ret_pct'] is not None]
    out['avg_ret_pct'] = round(sum(r['ret_pct'] for r in dn) / len(dn), 2) if dn else None
    out['win_n'] = sum(1 for r in dn if r['ret_pct'] > 0)
    out['asof'] = (led.get('toss') or {}).get('at', '')[:10] or None
    return out


def build_plan(pl: dict | None = None) -> dict:
    """계획표 → 공개본. 규칙·지수 게이트·후보 종목은 공개, **수량·금액은 제거**."""
    pl = pl if pl is not None else _j(LIVE / 'plan_latest.json')
    keep_row = ('sym', 'name', 'why', 'rs', 'ref_px', 'gap50', 'add_trigger', 'stop')
    out = {k: pl.get(k) for k in ('made', 'price_basis', 'rs_basis', 'usdkrw', 'usdkrw_date')}
    out['rule'] = pl.get('rule') or {}          # 규칙 상수는 이미 설명서에 공개돼 있다
    out['index'] = {}
    for k, x in (pl.get('index') or {}).items():
        if isinstance(x, dict):
            # override(운영자의 이번 주 예외)는 공개하지 않는다 — dashboard._plan_public 과 같은 규칙
            out['index'][k] = {kk: x.get(kk) for kk in ('ok', 'last', 'ma200', 'lbl', 'date')}
    out['sleeves'] = {}
    for sl, s in (pl.get('sleeves') or {}).items():
        if not isinstance(s, dict):
            continue
        out['sleeves'][sl] = {
            lst: [{k: r.get(k) for k in keep_row if k in r} for r in (s.get(lst) or []) if isinstance(r, dict)]
            for lst in ('buys', 'adds', 'stops', 'trims', 'exits', 'candidates_top')
        }
        out['sleeves'][sl]['skipped_n'] = len(s.get('skipped') or [])
    out['note'] = '수량·금액은 공개하지 않는다 — 규칙·종목·가격 기준만'
    return out


def _check(obj, where='') -> list:
    """공개본에 금액 키나 원화 금액 문자열이 남아 있나. 빈 목록이면 통과."""
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in MONEY_KEYS:
                bad.append(f'{where}.{k} — 금액 키가 남아 있다')
            bad += _check(v, f'{where}.{k}')
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:200]):
            bad += _check(v, f'{where}[{i}]')
    elif isinstance(obj, str) and re.search(r'\d{1,3}(,\d{3})+\s*원|\d+\s*만\s*원|입금', obj):
        bad.append(f'{where} — 금액 문구가 남아 있다: {obj[:40]}')
    return bad


def main(argv) -> int:
    perf, plan = build_perf(), build_plan()
    bad = _check(perf, 'public_perf') + _check(plan, 'plan_public')
    if bad:
        print('::error::공개본에 금액이 섞였다 — 쓰지 않았다')
        for b in bad:
            print('  ✗', b)
        return 1
    if '--check' in argv:
        print('✅ 공개본 검사 통과(금액 없음)')
        return 0
    LIVE.mkdir(parents=True, exist_ok=True)
    PERF_OUT.write_text(json.dumps(perf, ensure_ascii=False, indent=1), encoding='utf-8')
    PLAN_OUT.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding='utf-8')
    n = sum(s['n'] for s in perf['sleeves'].values())
    print(f'{PERF_OUT}  보유 {n}종 · 평균 {perf["avg_ret_pct"]}%')
    print(f'{PLAN_OUT}  지수 게이트 {len(plan["index"])}개')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
