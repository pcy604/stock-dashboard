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
    'nav', 'nav_hist',          # 평가액 스냅샷 — 비공개 원장에만. 공개본엔 비율(ytd)만 나간다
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


def record_nav(led: dict, today: str | None = None, max_stale: int = 6) -> str:
    """원장에 **평가액 스냅샷**을 한 점 남긴다 — 비공개(`ledger.nav_hist`). YTD 의 원천.

    왜 지금 (2026-12-07 차니 — "마지막 페이지에 포트폴리오 YTD 수익률, 1월 1일부터")
      2027 YTD 의 기준점은 **2026-12-31 평가액**이다. 1월에 만들기 시작하면 그 기준점이 영영 없다.
      그래서 기록은 올해가 끝나기 전에 시작한다.

    기준일은 오늘이 아니라 `ledger.px_day`(last_px 가 실제로 어느 날 종가인가 · live/bot.mark_peaks).
    없거나 너무 오래됐으면 **아무것도 적지 않는다** — 옛 시세로 찍은 점은 YTD 를 조용히 틀리게 만든다.
    돌려주는 것은 로그에 찍을 사람 말 한 줄.
    """
    import datetime as _dt
    today = today or _dt.date.today().isoformat()
    day = str(led.get('px_day') or '')[:10]
    if len(day) != 10:
        return '평가액 스냅샷 건너뜀 — 원장에 시세 기준일(px_day)이 없다'
    try:
        gap = (_dt.date.fromisoformat(today) - _dt.date.fromisoformat(day)).days
    except ValueError:
        return f'평가액 스냅샷 건너뜀 — 시세 기준일이 날짜가 아니다({day})'
    if gap > max_stale or gap < 0:
        return f'평가액 스냅샷 건너뜀 — 시세 기준일 {day} 이 오늘({today})과 {gap}일 차이'
    out = []
    for sleeve in ('KR', 'US'):
        s = led.get(sleeve)
        if not isinstance(s, dict):
            continue
        pos = s.get('positions') or {}
        if not pos and not (s.get('deposits') or []):
            continue                                  # 쓰지 않는 슬리브는 기록도 하지 않는다
        nav = float(s.get('cash_krw') or 0)
        miss = []
        for sym, pp in pos.items():
            q, px = pp.get('shares'), pp.get('last_px')
            if not q or not px:
                miss.append(sym)
                continue
            nav += float(q) * float(px)
        if miss:
            out.append(f'{sleeve} 건너뜀 — 시세 없는 보유 {len(miss)}종({", ".join(miss[:3])})')
            continue                                  # 일부만 센 평가액은 YTD 를 부풀리거나 깎는다
        if nav <= 0:
            out.append(f'{sleeve} 건너뜀 — 평가액 0')
            continue
        hist = [h for h in (s.get('nav_hist') or []) if str((h or [''])[0])[:10] != day]
        hist.append([day, round(nav)])
        s['nav_hist'] = sorted(hist, key=lambda h: str(h[0])[:10])[-520:]   # 10년치면 충분
        out.append(f'{sleeve} {day} 기록(누적 {len(s["nav_hist"])}점)')
    return '평가액 스냅샷 — ' + (' · '.join(out) or '기록할 슬리브가 없다')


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
    # 올해 수익률 — 시간가중(입금 시점·크기와 무관). **비율만** 나간다(live/perf.nav_index).
    import sys
    sys.path.insert(0, str(ROOT))
    from live import perf as _PF
    for sleeve in ('KR', 'US'):
        s = led.get(sleeve) or {}
        y = _PF.ytd(_PF.nav_index(s.get('nav_hist'), s.get('deposits')))
        out['sleeves'][sleeve]['ytd'] = y or None
    act = [s for s in ('KR', 'US') if out['sleeves'][s].get('ytd')]
    # 슬리브가 둘이면 합산에 환율이 필요하다 — 섞어 평균하면 틀린 숫자가 조용히 나간다.
    out['ytd'] = out['sleeves'][act[0]]['ytd'] if len(act) == 1 else None
    out['ytd_note'] = ('슬리브가 둘 — 합산 수익률은 환율 반영이 필요해 아직 내지 않는다'
                       if len(act) > 1 else '')
    dn = [r for sl in out['sleeves'].values() for r in sl['positions'] if r['ret_pct'] is not None]
    out['avg_ret_pct'] = round(sum(r['ret_pct'] for r in dn) / len(dn), 2) if dn else None
    out['win_n'] = sum(1 for r in dn if r['ret_pct'] > 0)
    # 2026-12-25 — 수익률은 last_px 로 낸다. 기준일도 그 시세의 날짜여야 한다(휴장일 12-25 에 12-24 종가가 '12-25 기준'으로 나갔다).
    out['asof'] = str(led.get('px_day') or (led.get('toss') or {}).get('at') or '')[:10] or None
    return out


def build_plan(pl: dict | None = None) -> dict:
    """계획표 → 공개본. 규칙·지수 게이트·후보 종목은 공개, **수량·금액은 제거**."""
    pl = pl if pl is not None else _j(LIVE / 'plan_latest.json')
    keep_row = ('sym', 'name', 'why', 'rs', 'ref_px', 'gap50', 'add_trigger', 'stop')
    out = {k: pl.get(k) for k in ('made', 'price_basis', 'rs_basis', 'usdkrw', 'usdkrw_date')}
    if pl.get('paused'):
        out['paused'] = pl['paused']            # v1.9 신규·추가 매수 일시 중지(live/v19_pause.json) — 이유 글만
    out['rule'] = pl.get('rule') or {}          # 규칙 상수는 이미 설명서에 공개돼 있다
    out['index'] = {}
    for k, x in (pl.get('index') or {}).items():
        if isinstance(x, dict):
            # override(운영자의 이번 주 예외)는 공개하지 않는다 — dashboard._plan_public 과 같은 규칙
            out['index'][k] = {kk: x[kk] for kk in ('ok', 'last', 'ma200', 'lbl', 'date') if x.get(kk) is not None}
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
    # ① 평가액 스냅샷을 **비공개 원장에** 한 점 남긴다(YTD 의 원천). --check 는 아무것도 쓰지 않는다.
    #    ⚠️ 이 뒤에 `tools/state_store.py push` 가 와야 Supabase 에 올라간다(live-plan.yml 순서).
    led = _j(LIVE / 'ledger.json')
    if not led:
        # 2026-12-07 — 원장이 없으면 공개본이 **조용히 빈 채로** 나가고, 신선도 검사만
        #   '내부 날짜 필드 없음' 으로 빨개진다(12-05·12-07 live-plan 실패의 진짜 원인).
        #   원인을 여기서 이름으로 적는다 — KRX 사흘 사고와 같은 교훈이다.
        print('::warning::실전 원장을 읽지 못했다 — 공개 성과·올해 수익률이 빈 채로 나간다. '
              'Supabase 에 원장이 올라와 있는지(`python tools/state_store.py status`), '
              '노트북 봇이 push 하고 있는지 확인할 것')
    elif '--check' not in argv:
        print('  ' + record_nav(led))
        (LIVE / 'ledger.json').write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding='utf-8')
    perf, plan = build_perf(led or None), build_plan()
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
    # 2026-12-07 — **빈 공개본이 멀쩡한 공개본을 덮지 않게.** 원장·계획표 원본을 못 읽으면
    #   build_* 가 빈 껍데기를 돌려주는데, 그걸 그대로 쓰면 CI 가 그 빈 파일을 자동 커밋한다
    #   (Supabase pull 이 한 번 실패하는 날 사이트의 실전 성과·계획표가 통째로 사라진다).
    #   state_store.push 의 '크게 줄어든 파일은 멈춘다' 와 같은 안전장치다.
    kept = []
    for out, new_, filled in ((PERF_OUT, perf, sum(s['n'] for s in perf['sleeves'].values())),
                              (PLAN_OUT, plan, len(plan['index']))):
        if not filled and _j(out):
            old_ = _j(out)
            had = (sum(s.get('n') or 0 for s in (old_.get('sleeves') or {}).values())
                   if out is PERF_OUT else len(old_.get('index') or {}))
            if had:
                kept.append(out.name)
                continue        # 내용이 있던 파일을 빈 것으로 덮지 않는다
        out.write_text(json.dumps(new_, ensure_ascii=False, indent=1), encoding='utf-8')
    if kept:
        print(f'::warning::원본을 못 읽어 {" · ".join(kept)} 은(는) 그대로 두었다 '
              '— 빈 공개본이 멀쩡한 것을 덮지 않게. 원인을 먼저 고칠 것')
        # 아래 요약은 **디스크에 있는 것**을 읽어 찍는다 — 안 쓴 값을 쓴 척하지 않는다
        perf, plan = _j(PERF_OUT) or perf, _j(PLAN_OUT) or plan
    n = sum(s['n'] for s in perf['sleeves'].values())
    y = perf.get('ytd') or {}
    print(f'{PERF_OUT}  보유 {n}종 · 평균 {perf["avg_ret_pct"]}% · '
          + (f'{"올해" if y.get("basis") == "ytd" else "기록 시작 이후"} {y["pct"]:+.2f}%'
             f'({y["base_date"]}~{y["asof"]} · {y["points"]}점)' if y else '올해 수익률 아직 없음'))
    print(f'{PLAN_OUT}  지수 게이트 {len(plan["index"])}개')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
