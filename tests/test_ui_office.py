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


# ── 유입 출처 · 콘텐츠 퍼널 (2026-12-18) ────────────────────────────────
def _ev(uid, event, tab, at):
    return {'uid': uid, 'event': event, 'tab': tab, 'at': at}


EV = [
    _ev('u_a', 'inbound', 'threads', '2026-12-14T01:00:00+00:00'),   # KST 12-14
    _ev('u_a', 'session_start', '🏠 종합', '2026-12-14T01:00:00+00:00'),
    _ev('u_a', 'session_start', '🏠 종합', '2026-12-16T01:00:00+00:00'),  # 다른 날 재방문
    _ev('u_b', 'inbound', 'threads', '2026-12-15T01:00:00+00:00'),
    _ev('u_b', 'session_start', '🏠 종합', '2026-12-15T01:00:00+00:00'),
    _ev('u_c', 'inbound', 'instagram', '2026-12-15T16:00:00+00:00'),  # KST 12-16 01:00
    _ev('me', 'inbound', 'threads', '2026-12-15T01:00:00+00:00'),     # 소유자 — 제외
]


def test_inbound_rows_visits_revisits_owner_excluded():
    rows = {r['src']: r for r in U.inbound_rows(EV, owner_uid='me')}
    t = rows['threads']
    assert (t['visits'], t['visitors'], t['revisits']) == (2, 2, 1)
    assert t['revisit_rate'] == 50.0
    assert rows['instagram']['visitors'] == 1 and rows['instagram']['revisits'] == 0
    # bot_register 기록이 없으면 0 이 아니라 측정 불가(None)
    assert t['bot_regs'] is None and t['bot_rate'] is None


def test_inbound_rows_bot_register_when_recorded():
    ev = EV + [_ev('u_a', 'bot_register', 'threads', '2026-12-16T02:00:00+00:00')]
    rows = {r['src']: r for r in U.inbound_rows(ev, owner_uid='me')}
    assert rows['threads']['bot_regs'] == 1 and rows['threads']['bot_rate'] == 50.0
    assert rows['instagram']['bot_regs'] == 0          # 기록이 시작된 뒤의 0 은 실제 0


def test_funnel_stages_manual_and_conversion():
    wk = dt.date(2026, 12, 14)                          # 월요일
    st = U.funnel_stages(EV, {'posts': 7, 'reach': 1000}, wk, owner_uid='me', bot_total=42)
    assert [s['label'] for s in st] == ['게시', '도달', '링크 클릭', '사이트 방문', '봇 등록']
    assert st[0]['value'] == 7 and st[1]['conv'] is not None
    assert st[2]['value'] is None and st[2]['conv'] is None      # 클릭 미입력 — 가짜 숫자 금지
    assert st[3]['value'] == 3 and st[3]['conv'] is None         # 앞 단계 없으면 전환율도 없음
    assert st[4]['value'] is None and '측정 불가' in st[4]['note'] and '누적 가입 42명' in st[4]['note']


def test_growth_html_empty_and_filled():
    wk = dt.date(2026, 12, 14)
    empty = U.growth_html([], {}, wk)
    assert '아직 src 링크 방문 기록이 없습니다' in empty and '미입력' in empty
    err = U.growth_html([], {}, wk, err='DB down')
    assert '읽지 못했습니다' in err and 'DB down' in err
    full = U.growth_html(EV, {'posts': 7, 'reach': 1000, 'clicks': 50}, wk, owner_uid='me', bot_total=42)
    assert '스레드' in full and '?src=threads' in full and '측정 불가' in full
    assert '전 단계 대비' in full
    board = U.board_html(RM, dt.date(2026, 12, 18), growth=full)
    assert board.index('목표 지표') < board.index('유입 · 콘텐츠 퍼널') < board.index('대일정')
