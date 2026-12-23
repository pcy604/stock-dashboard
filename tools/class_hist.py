"""분류 변경 기록 — 한국 테마·업종(네이버) · 미국 업종(야후) → data/class_hist.json (2026-12-22 차니: '과거 날짜면 테마·업종도 그때 것이어야').

data/sector_detail.json 은 매주 덮어써서 '그때의 분류'가 없었다. 여기에 **바뀐 것만** 날짜와 함께 쌓는다.
· 시작 = 2026-10-27(sector_detail 을 모으기 시작한 날). 그 전 분류는 어디에도 없다 — 지어내지 않고, 화면은 첫 기록을 쓰며 그렇게 적는다.
· 수집 실패를 변경으로 적지 않는다: 매주 테마 몇 개가 통째로 빠졌다 돌아왔다(11-24 철도 40종·모바일게임 36종).
  테마가 통째로(또는 30%·5종 넘게) 빠지면 두 번 연속일 때만 사라진 것으로 본다. 종목이 아예 안 보이면 앞 기록을 잇는다.

모양: {'dates': [...], 'wait': {테마: 처음 빠진 날}, 'kr': {코드: [[날짜, 업종, [테마]], ...]}, 'us': {티커: [[날짜, 산업, 섹터], ...]}}
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data', 'sector_detail.json')
OUT = os.path.join(ROOT, 'data', 'class_hist.json')


def _members(kr: dict) -> dict:
    m = {}
    for s, r in kr.items():
        for t in r.get('themes') or []:
            m.setdefault(t, set()).add(s)
    return m


def add(h: dict, snap: dict) -> dict:
    """기록 h 에 수집본 snap 을 더한다(h 를 고쳐 돌려준다). 이미 넣은 날짜거나 더 옛날이면 그대로."""
    d = str(snap.get('asof') or '')[:10]
    h = h or {'dates': [], 'wait': {}, 'kr': {}, 'us': {}}
    if not d or not snap.get('kr') or (h['dates'] and d <= h['dates'][-1]):
        return h
    cur = {s: v[-1] for s, v in h['kr'].items()}
    old, new = _members({s: dict(themes=v[2]) for s, v in cur.items()}), _members(snap['kr'])
    keep, wait = set(), {}
    for t, a in old.items():
        lost = len(a - new.get(t, set()))
        if t not in new or (lost >= 5 and lost > .3 * len(a)):
            if t not in h['wait']:                          # 처음 빠졌다 — 수집 실패일 수 있으니 앞 구성을 잇는다
                keep.add(t)
                wait[t] = d
    for s, r in snap['kr'].items():
        p = cur.get(s)
        th = set(r.get('themes') or []) | ({t for t in p[2] if t in keep} if p else set())
        up = r.get('upjong') or (p[1] if p else None)
        if p is None or p[1] != up or set(p[2]) != th:
            h['kr'].setdefault(s, []).append([d, up, sorted(th)])
    for s, r in (snap.get('us') or {}).items():
        v = h['us'].get(s)
        if r and r.get('industry') and (not v or v[-1][1:] != [r['industry'], r.get('sector')]):
            h['us'].setdefault(s, []).append([d, r['industry'], r.get('sector')])
    h['wait'] = wait
    h['dates'].append(d)
    return h


def at(rows: list, day: str):
    """그날 유효하던 기록. 첫 기록보다 앞이면 첫 기록."""
    return next((r for r in reversed(rows) if r[0] <= day), rows[0]) if rows else None


def save(h: dict, path: str = OUT) -> None:
    with open(path, 'w', encoding='utf-8') as f:            # 종목마다 한 줄 — 매주 바뀐 줄만 커밋된다
        f.write('{"dates":%s,\n"wait":%s,\n' % (json.dumps(h['dates']), json.dumps(h['wait'], ensure_ascii=False)))
        for k in ('kr', 'us'):
            f.write('"%s":{\n%s\n}%s\n' % (k, ',\n'.join(f'{json.dumps(s)}:{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}'
                                                        for s, v in sorted(h[k].items())), ',' if k == 'kr' else '}'))


if __name__ == '__main__':
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else None
    n0 = len((old or {}).get('dates') or [])
    for p in sys.argv[1:] or [SRC]:                          # 처음 한 번은 git 이력의 옛 수집본들을 차례로 넘긴다
        old = add(old, json.load(open(p, encoding='utf-8')))
    if len(old['dates']) > n0:
        save(old)
    print(f"분류 기록 {old['dates'][0]} ~ {old['dates'][-1]} · {len(old['dates'])}회 · 한국 바뀐 종목 {sum(len(v) > 1 for v in old['kr'].values())}"
          f" · 미국 바뀐 종목 {sum(len(v) > 1 for v in old['us'].values())} · 확인 대기 테마 {len(old['wait'])}")
