# -*- coding: utf-8 -*-
"""고객처럼 연구실 '조건 조합' 을 무작위로 골라 '계산하기' 까지 누른다(2026-12-26).

왜: 선택지를 하나씩만 바꿔 본 시험(85가지)은 통과했는데, 섞어 고르면 되는지는 아무도 몰랐다. "다 됩니다" 라고 하기 전에 이것을 돌린다.
화면 함수(ui_exhaustive.render)를 그대로 띄우고 진짜 계산을 한다 — 흉내 값이 없다. 실패 = 예외 · 빨간 오류 상자 · 눌러도 결과도 '거래 없음' 안내도 없음.
  python tools/lab_fuzz.py KR 40 1        시장(KR·US·전체) · 횟수 · 씨앗      실패가 있으면 종료 코드 1
"""
import json
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


WAY = os.environ.get('LAB_WAY', '')                        # 'big20-mcap-13' 처럼 적으면 그 방법만 본다


def app():
    import os
    import sys
    sys.path[:0] = [os.getcwd(), os.path.join(os.getcwd(), 'research')]
    import ui_exhaustive as U
    U.render(lambda *a, **k: None, None)


def draw(rng, U, X, mk, plan):
    """한 사람이 고를 만한 조합 하나 → (세션 값, 읽을 수 있는 설명)."""
    facs = sorted({f for _, f in U._ex_mod().FIELDS})
    s, d = {'exh_mkt': U.MK[mk] if rng.random() < .8 else '전체'}, []
    if s['exh_mkt'] == '전체':
        d.append('(시장 전체)')
    for k, o in (('hold', U.HOLD), ('wt', U.WT), ('every', U.EVERY)):        # 방법 — 화면에서 꼭 골라야 하는 셋
        s[f'exh_way_{k}'] = x = rng.choice(list(o)) if not WAY else dict(zip(('hold', 'wt', 'every'), WAY.split('-')))[k]
        d.append(o[x])
    n = rng.choice([0, 1, 1, 2, 2, 2, 2, 3, 3, 4, 6])
    for f in rng.sample(facs, n):
        s[f'exh_v|f|{f}'] = True
        o = U._opts(f, plan)
        if rng.random() < .75:
            a = sorted(rng.sample(range(len(o)), 2)) if rng.random() < .8 else [rng.randrange(len(o))] * 2
            s[f'exh_band|{f}'] = (o[a[0]], o[a[1]])
            d.append(f"{U._fname(f)} {o[a[0]]}~{o[a[1]]}")
        else:
            d.append(f"{U._fname(f)} 전체")
    for g in rng.sample(list(U.SIG), rng.choice([0, 0, 0, 1, 1, 2])):
        s[f'exh_v|s|{g}'] = True
        d.append(g)
    V = dict(X.VALUES)
    if s['exh_way_hold'] == 'all':
        V.pop('order'), V.pop('max_pos')
    if mk != 'KR':
        V.pop('board', None)
    for k in rng.sample(sorted(V), rng.choice([0, 0, 1, 1, 2, 3]) if n else rng.choice([1, 2])):
        v = rng.sample(list(V[k]), min(len(V[k]), rng.choice([3, 6, 11]) if k == 'months' else rng.choice([1, 1, 1, 2])))
        s[f'exh_v|r|{k}'], s[f'exh_rule|{k}'] = True, v
        d.append(f"{U.AXES[k][1]}={'/'.join(map(str, v))}")
    if rng.random() < .2:
        s['exh_logic'] = '하나라도 만족'
        d.append('[하나라도]')
    if rng.random() < .3:                                            # 산점도를 팩터 개수로 나눠 보기
        s['exh_nf'] = f'{rng.randint(1, 6)}개'
        d.append(f"[팩터 {s['exh_nf']}]")
    if rng.random() < .2:
        ys = list(range(U.LS.BASE[mk], 2027))
        s['exh_per'] = tuple(sorted(rng.sample(ys, 2)))
        d.append('%d~%d년' % s['exh_per'])
    if s['exh_mkt'] != '전체' and rng.random() < .5:                # 상장 시장 하나로 좁혀 계산
        s[f'exh_board_{mk}'] = b = rng.choice(list(U.BOARDS[mk]))
        d.append(f'({U.BOARDS[mk][b]}만)')
    return s, ' + '.join(d)


def main(mk, n, seed):
    os.chdir(ROOT)
    sys.path[:0] = [ROOT, os.path.join(ROOT, 'research')]
    import mem_trim
    mem_trim.tune()                                      # 사이트(dashboard.py)와 같은 메모리 설정
    from streamlit.testing.v1 import AppTest
    import ui_exhaustive as U
    import ui_steps as X
    U.WAY_URL = os.environ.get('LAB_ZIP', U.WAY_URL)           # 배포 전에 이 컴퓨터의 묶음으로 볼 때: file:///…/lab_way_{tag}_{way}.zip
    rng, bad, kind, t0 = random.Random(seed), [], {}, time.time()
    for i in range(n):
        s, d = draw(rng, U, X, mk, {'KR': 'p3', 'US': 'p4'}[mk])
        why, t = '', time.time()
        try:
            at = AppTest.from_function(app, default_timeout=400)
            for k, v in s.items():
                at.session_state[k] = v
            at.run()
            why = '예외(열 때): ' + at.exception[0].message[:200] if at.exception else ''
            go = [b for b in at.button if b.key == 'exh_step_go']
            if not why and go:
                go[0].click().run()
                txt = ' '.join([m.value for m in at.markdown] + [m.value for m in at.info] + [m.value for m in at.caption])
                why = '예외(계산): ' + at.exception[0].message[:200] if at.exception else '오류 상자: ' + at.error[0].value[:200] if at.error else ''
                none = '거래가 없습니다' in txt
                if not why and not none and '매도 건수' not in txt and '양옆 구간까지' not in txt:
                    why = '눌렀는데 결과가 없다'
                k = '거래 없음 안내' if none else '계산됨'
            else:
                k = '저장된 결과'
                if not why and at.error:
                    why = '오류 상자: ' + at.error[0].value[:200]
                if not why and s.keys() - {'exh_mkt'} and not go and len(at.get('plotly_chart')) == 0:
                    why = '아무 그림도 단추도 없다'
        except Exception as e:
            why, k = f'{type(e).__name__}: {str(e)[:200]}', '실패'
        at = go = None
        mem_trim.trim()
        k = '실패' if why else k
        kind[k] = kind.get(k, 0) + 1
        if why:
            bad.append((d, why))
        print(mk, i + 1, k, round(time.time() - t, 1), '초', X.rss_mb(), 'MB |', d, ('→ ' + why) if why else '', flush=True)
    print(json.dumps(dict(시장=mk, 횟수=n, 씨앗=seed, 결과=kind, 초=round(time.time() - t0)), ensure_ascii=False))
    return len(bad)


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3])) else 0)
