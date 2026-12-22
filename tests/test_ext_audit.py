"""외부 감사(tools/ext_audit.py) — 감사지에 답이 새지 않는지, 채점이 틀린 답을 잡는지. 네트워크 없음."""
import copy
import json
import os
import random
import sys

import pytest
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import ext_audit as E  # noqa: E402

POST = ('코스피 +2.7% 급등\n\n▸ 오늘의 시장\n코스피 +2.7% (5,290.34) · 코스닥 +1.6% (759.19)\n'
        '오른 종목 68%\n\n필터 종목·실전 기록 무료: https://x\n※ 기준 · 투자 권유 아님')
KEY = dict(id='20261226', planted=[dict(line='K03', code='N'), dict(line='K05', code='R')], numbers=[
    dict(no=1, kind='지수', q='코스피 종가', ours=5290.34, unit='포인트', tol=0.1),
    dict(no=2, kind='고점대비', q='코스피 고점 대비', ours=-41.96, unit='%', tol=1.0),
    dict(no=3, kind='영업이익', q='적자 회사', ours=-17.2, unit='억원', tol=1.0)])
SRC = 'https://finance.naver.com/sise'


def _ans(vals, src=SRC, name='A', text=()):
    return dict(id=KEY['id'], auditor=name, text=list(text),
                numbers=[dict(no=i, value=v, source=src) for i, v in enumerate(vals, 1)])


def _st(g):
    return [r['status'] for r in g['numbers']]


def test_plant_changes_number_and_adds_one_line():
    rows, bad = E.plant(random.Random(1), POST, 'K')
    assert sorted(b['code'] for b in bad)[0] in 'GN' and len(bad) == 2
    txt = '\n'.join(r['text'] for r in rows)
    assert '5,290.34' not in txt and '5,449.05' in txt      # 3% 올린 값
    assert '투자 권유 아님' not in txt and 'https' not in txt


def test_real_packet_does_not_leak_our_values(tmp_path, monkeypatch):
    monkeypatch.setattr(E, 'KEYDIR', tmp_path / 'k')
    monkeypatch.setattr(E, 'PACKET', tmp_path / 'p.md')
    pid = E.make()
    key = json.loads((tmp_path / 'k' / f'{pid}.json').read_text(encoding='utf-8'))
    part1 = (tmp_path / 'p.md').read_text(encoding='utf-8').split('## 1부')[1].split('## 2부')[0]
    assert len(key['numbers']) >= 15 and len(key['planted']) == 4
    for n in key['numbers']:
        row = next(s for s in part1.splitlines() if s.startswith(f"| {n['no']} |"))
        assert row == f"| {n['no']} | {n['q']} | {n['unit']} |"
    E.selftest(key)


def test_grade_match_and_mismatch():
    assert _st(E.grade(KEY, _ans([5290.34, 41.9, -17.2]))) == ['일치'] * 3      # 하락률 부호 차이는 허용
    assert _st(E.grade(KEY, _ans(['5,160.37', -27.37, 17.2]))) == ['불일치'] * 3   # 흑자/적자 부호는 불일치


def test_no_source_or_own_site_is_invalid():
    assert set(_st(E.grade(KEY, _ans([5290.34] * 3, src='')))) == {'무효'}
    assert set(_st(E.grade(KEY, _ans([5290.34] * 3, src='https://stockstudian.streamlit.app')))) == {'무효'}
    assert set(_st(E.grade(KEY, _ans([None, 'n/a', ''])))) == {'미확인'}


def test_two_auditors_agreeing_against_us_is_escalated():
    a = E.grade(KEY, _ans([5200.0, -41.9, -17.2]))
    b = E.grade(KEY, _ans([5200.5, -41.9, -17.2], name='B'), [a])
    assert _st(b)[0] == '불일치·교차확인'
    c = E.grade(KEY, _ans([4000.0, -41.9, -17.2], name='C'), [a])
    assert _st(c)[0] == '불일치'


def test_missed_canary_is_reported():
    g = E.grade(KEY, _ans([None] * 3, text=[dict(line='k03', code='N', why='x'), dict(line='K09', code='O', why='@all |x|')]))
    assert (g['caught'], g['missed']) == (1, ['K05'])
    r = E.report(g)
    assert '근거로 쓰지 않는다' in r and '@all' not in r


def test_grade_text_reads_wrapped_json_and_rejects_bad_id(tmp_path):
    (tmp_path / '20261226.json').write_text(json.dumps(KEY), encoding='utf-8')
    s = '결과입니다 {참고}\n```json\n' + json.dumps(_ans([5290.34, -42, -17.2], name='../../x')) + '\n```'
    E.grade_text(s, tmp_path)
    assert [p.name for p in tmp_path.glob('*__*')] == ['20261226__x.json']
    bad = copy.deepcopy(KEY)
    for pid in ('20990101', '../secret'):
        bad = _ans([1]); bad['id'] = pid
        with pytest.raises(ValueError):
            E.grade_text(json.dumps(bad), tmp_path)


def test_workflow_never_interpolates_issue_body_into_shell():
    y = open(os.path.join(ROOT, '.github', 'workflows', 'ext-audit.yml'), encoding='utf-8').read()
    assert 'github.event.issue.user.login == github.repository_owner' in y
    for job in yaml.safe_load(y)['jobs'].values():
        for step in job['steps']:
            assert 'issue.body' not in step.get('run', '') and 'issue.title' not in step.get('run', '')
