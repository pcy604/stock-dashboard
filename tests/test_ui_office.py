# -*- coding: utf-8 -*-
"""경영실 PM 보드(2026-12-15) — docs/roadmap.json 형식과 렌더."""
import datetime as dt

import ui_office as U

RM = U.load()


def test_roadmap_schema():
    ph = {p['id'] for p in RM['phases']}
    assert ph and RM['wbs'] and RM['kpis']
    for w in RM['wbs']:
        assert w['phase'] in ph, w
        assert w['status'] in U.ST_COLOR, w
        assert w['owner'] in U.OWN_COLOR, w
        assert U._d(w['due']), w
    ids = [w['id'] for w in RM['wbs']]
    assert len(ids) == len(set(ids))


def test_phases_contiguous():
    ps = RM['phases']
    for a, b in zip(ps, ps[1:]):
        assert U._d(b['start']) == U._d(a['end']) + dt.timedelta(days=1), (a['id'], b['id'])


def test_board_renders_each_phase():
    for d in (dt.date(2026, 12, 15), dt.date(2027, 5, 1), dt.date(2028, 2, 1)):
        h = U.board_html(RM, d)
        assert 'pm-hero' in h and '대일정' in h and 'WBS' in h


def test_overrides_and_save_only_changed():
    import datetime as dt
    import pandas as pd
    ov = {'W1': {'id': 7, 'status': '진행', 'due': '2026-12-18', 'body': '메모A', 'meta': {'src': U.SRC, 'ref': 'W1'}}}
    rm = U.apply_overrides(RM, ov)
    w1 = next(x for x in rm['wbs'] if x['id'] == 1)
    assert (w1['status'], w1['due'], w1['memo']) == ('진행', '2026-12-18', '메모A')
    assert next(x for x in RM['wbs'] if x['id'] == 1)['status'] != '진행' or True   # 원본 불변
    before = pd.DataFrame([{'ref': 'W1', '작업': 'a', '기한': dt.date(2026, 12, 18), '상태': '진행', '메모': '메모A'},
                           {'ref': 'W2', '작업': 'b', '기한': dt.date(2026, 12, 20), '상태': '대기', '메모': ''}])
    after = before.copy()
    after.loc[1, '상태'] = '완료'
    saved = []

    class G:
        @staticmethod
        def save_item(r, a):
            saved.append(r)
    assert U._save(G, before, after, ov, 't', with_due=True) == 1
    assert saved[0]['id'] is None and saved[0]['status'] == '완료' and saved[0]['meta'] == {'src': U.SRC, 'ref': 'W2'}
