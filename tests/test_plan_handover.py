# -*- coding: utf-8 -*-
"""판 넘기기 — 다시 재는 동안 그 시장이 화면에서 사라지지 않는다.

2026-12-23 차니: "지금 꺼 끝에 다음꺼 시작 붙이면 깔끔하게 되는거 아냐?" 맞다.
판을 올리면 그 시장 장부는 0칸부터다(US p3→p4 는 7시간). 그 사이 화면에서 미국이
통째로 사라졌을 것이다. 그래서 **새 판이 옛 판을 넘어설 때까지 옛 판을 보여 주고**,
넘어서면 저절로 바뀐다. 한 시장에 **한 판만** 보인다(섞으면 같은 전략이 두 줄).
"""
import json
import os
import pathlib
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import ui_exhaustive as U                      # noqa: E402


def _sb(tmp_path, old_n: int, new_n: int) -> dict:
    """샌드박스 장부 — 한국 p3 5칸 · 미국 옛 판 old_n 칸 · 미국 새 판 new_n 칸."""
    d = tmp_path / 'ex'
    (d / 'archive_p3_US').mkdir(parents=True)

    def row(uid):
        return json.dumps(dict(uid=uid, CAGR=5.0, MDD=-30.0, Sharpe=0.3,
                               승률=40.0, 매도=300.0), ensure_ascii=False) + '\n'
    kr = [row(f'p3|2a|KR|x:{i}') for i in range(5)]
    oldus = [row(f'p3|2a|US|y:{i}') for i in range(old_n)]
    newus = [row(f'p4|2a|US|z:{i}') for i in range(new_n)]
    (d / 'tried.KR.jsonl').write_text(''.join(kr), encoding='utf-8')
    #   샤드는 그 시장 search job 이 돌기 전까지 **옛 판 줄을 그대로 들고 있다** — 2026-12-23
    #   사고의 두 번째 원인. 그래서 일부러 옛 판 줄을 샤드에 남겨 둔다(살아 있는 칸은
    #   통짜 tried.jsonl 의 현재 판 줄로만 세야 한다는 뜻).
    (d / 'tried.US.jsonl').write_text(''.join(oldus + newus), encoding='utf-8')
    (d / 'tried.jsonl').write_text(''.join(kr + newus), encoding='utf-8')
    #   ⚠️ 실물 보관본에는 **샤드 이름 파일만** 있다(2026-12-23 `archive_p3_US/` 실측:
    #      tried.US.jsonl · cand.US.jsonl · alias.US.jsonl — 통짜 `tried.jsonl` 은 없다).
    #      화면이 `tried.jsonl` 하나로만 찾는 바람에 못 찾아 **미국이 화면에서 사라졌다.**
    #      그러니 이 fixture 에 통짜 이름을 같이 두면 안 된다 — 두면 버그를 가려 준다.
    #      (통짜·샤드가 겹치는 경우의 중복 집계는 아래 '쓰는 쪽과 읽는 쪽' 테스트가 본다.)
    (d / 'archive_p3_US' / 'tried.US.jsonl').write_text(''.join(oldus), encoding='utf-8')
    (d / 'cand.jsonl').write_text('', encoding='utf-8')
    (d / 'manifest.json').write_text(json.dumps(
        dict(end='2026-12-07', plans={'KR': 'p3', 'US': 'p4'}, plan_was={'US': 'p3'},
             data={'KR': 'aa', 'US': 'bb'}, runs=[]), ensure_ascii=False), encoding='utf-8')
    return d


def _patch(d):
    #   `_mtimes()` 는 초 단위라 한 초 안에 도는 두 테스트가 **같은 캐시 열쇠**를 쓴다.
    #   앞 테스트의 값이 그대로 나와 거짓으로 실패한다(2026-12-23 실측). 그래서 비운다.
    for f in (U._oldplan, U._load, U._rollfwd):
        try:
            f.clear()
        except Exception:
            pass
    U.DIR = str(d)
    U.TRIED = str(d / 'tried.jsonl')
    U.CAND = str(d / 'cand.jsonl')
    U.SUMMARY = str(d / 'summary.json')
    U.MANIFEST = str(d / 'manifest.json')


def test_다시_재는_동안_그_시장이_사라지지_않는다(tmp_path, monkeypatch):
    keep = (U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST)
    try:
        _patch(_sb(tmp_path, old_n=40, new_n=3))
        op = U._oldplan.__wrapped__(())
        assert 'US' in op, '보관본을 못 찾았다 — 미국이 화면에서 사라진다'
        assert op['US']['plan'] == 'p3'
        assert op['US']['n'] == 40, f"통짜·샤드가 겹치는데 두 번 셌다({op['US']['n']})"
        assert op['US']['new'] == 3, f"살아 있는 칸을 샤드 줄 수로 셌다({op['US']['new']})"
        T = U._load.__wrapped__(())['tried']
        us = T[T['market'] == 'US']
        assert len(us) == 40, '미국이 화면에서 사라졌다 — 옛 판을 안 이어 붙였다'
        assert us['판'].nunique() == 1 and us['판'].iloc[0] == 'p3', '한 시장에 두 판이 섞였다'
        assert len(T[T['market'] == 'KR']) == 5, '한국까지 건드렸다'
    finally:
        U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST = keep


def test_새_판이_넘어서면_저절로_바뀐다(tmp_path):
    keep = (U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST)
    try:
        _patch(_sb(tmp_path, old_n=40, new_n=41))
        assert U._oldplan.__wrapped__(()) == {}, '넘어섰는데도 옛 판을 붙들고 있다'
        T = U._load.__wrapped__(())['tried']
        us = T[T['market'] == 'US']
        assert len(us) == 41 and us['판'].iloc[0] == 'p4'
    finally:
        U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST = keep


def test_판을_안_올린_저장소에서는_아무것도_안_한다(tmp_path):
    keep = (U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST)
    try:
        d = _sb(tmp_path, old_n=40, new_n=3)
        m = json.load(open(d / 'manifest.json', encoding='utf-8'))
        m.pop('plan_was')
        (d / 'manifest.json').write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
        _patch(d)
        assert U._oldplan.__wrapped__(()) == {}
    finally:
        U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST = keep


def test_화면이_섞은_사실을_띄운다():
    """조용히 옛 값을 보여 주면 거짓말이다 — 안내 문구와 `판` 열이 있어야 한다."""
    src = open(os.path.join(ROOT, 'ui_exhaustive.py'), encoding='utf-8').read()
    assert '_op = _oldplan(' in src, '배너가 옛 판을 읽지 않는다'
    assert '옛 판' in src and '새 판이 옛 판보다 많아지면' in src
    assert "d['판'] = p[0]" in src, '행마다 판을 적지 않는다'


def test_쓰는_쪽과_읽는_쪽이_같은_파일을_본다(tmp_path):
    """🚨 2026-12-23 사고의 본질 — `archive_market_plan`(쓰기)은 샤드 이름 그대로 베끼는데
    화면(`_oldplan`, 읽기)은 `tried.jsonl` 하나만 찾았다. 둘이 어긋나 **미국이 사라졌다.**
    그래서 파일명을 외워 적지 않고, **실제로 써 보고 실제로 읽어** 맞물리는지 본다.
    """
    import research.exhaustive_search as E

    keep_out = E.OUT
    keep = (U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST)
    try:
        out = tmp_path / 'ex'
        out.mkdir(parents=True)
        E.OUT = str(out)

        def row(uid):
            return json.dumps(dict(uid=uid, CAGR=5.0, MDD=-30.0, Sharpe=0.3,
                                   승률=40.0, 매도=300.0), ensure_ascii=False) + '\n'
        kr = [row(f'p3|2a|KR|x:{i}') for i in range(5)]
        oldus = [row(f'p3|2a|US|y:{i}') for i in range(40)]
        #   실물과 같은 꼴 — 통짜에도 샤드에도 옛 판 줄이 있다
        (out / 'tried.jsonl').write_text(''.join(kr + oldus), encoding='utf-8')
        (out / 'tried.US.jsonl').write_text(''.join(oldus), encoding='utf-8')
        (out / 'tried.KR.jsonl').write_text(''.join(kr), encoding='utf-8')

        moved = E.archive_market_plan('US', 'p3')          # ← 쓰는 쪽
        assert moved, '보관이 아무것도 베끼지 않았다'

        #   보관 뒤 통짜는 새 판만 남는 상태를 흉내 낸다(merge 가 done 에서 다시 쓴다)
        (out / 'tried.jsonl').write_text(''.join(kr + [row('p4|0|US|base')]), encoding='utf-8')
        (out / 'cand.jsonl').write_text('', encoding='utf-8')
        (out / 'manifest.json').write_text(json.dumps(
            dict(end='2026-12-07', plans={'KR': 'p3', 'US': 'p4'}, plan_was={'US': 'p3'},
                 data={'KR': 'aa'}, runs=[]), ensure_ascii=False), encoding='utf-8')
        _patch(out.parent / 'ex')

        op = U._oldplan.__wrapped__(())                     # ← 읽는 쪽
        assert 'US' in op, (f'쓰는 쪽이 만든 {sorted(os.listdir(out / "archive_p3_US"))} 를 '
                            '읽는 쪽이 못 찾았다')
        assert op['US']['n'] == 40 and op['US']['new'] == 1
        T = U._load.__wrapped__(())['tried']
        assert len(T[T['market'] == 'US']) == 40, '미국이 화면에서 사라졌다'
    finally:
        E.OUT = keep_out
        U.DIR, U.TRIED, U.CAND, U.SUMMARY, U.MANIFEST = keep


def test_새_판이_완주하면_칸_수가_적어도_옛_판이_빠진다(tmp_path):
    """🚨 2026-12-23 — 전환을 '새 판 칸 수 > 옛 판 칸 수'로만 뒀던 것이 결함이다.
    2b·3·4a 는 앞 단계 **생존자**에서 뽑히므로 목표 칸 수가 판마다 다르다
    (실측: US 2b 목표 p3 34,883 → p4 35,109 — 이번엔 늘었지만 줄 수도 있다).
    새 판이 더 적게 끝나면 옛 판이 영영 안 빠진다. 엔진의 완주 기록이 1순위여야 한다.
    """
    d = tmp_path / 'ex'
    d.mkdir(parents=True)
    (d / 'archive_p3_US').mkdir(parents=True)

    def row(uid):
        return json.dumps(dict(uid=uid, CAGR=5.0, MDD=-30.0, Sharpe=0.3,
                               승률=40.0, 매도=300.0), ensure_ascii=False) + '\n'
    kr = [row(f'p3|2a|KR|x:{i}') for i in range(5)]
    oldus = [row(f'p3|2a|US|y:{i}') for i in range(40)]
    newus = [row(f'p4|2a|US|z:{i}') for i in range(10)]        # 옛 판보다 **적게** 끝났다
    (d / 'archive_p3_US' / 'tried.US.jsonl').write_text(''.join(oldus), encoding='utf-8')
    (d / 'tried.jsonl').write_text(''.join(kr + newus), encoding='utf-8')
    (d / 'cand.jsonl').write_text('', encoding='utf-8')
    man = dict(end='2026-12-07', plans={'KR': 'p3', 'US': 'p4'}, plan_was={'US': 'p3'},
               data={'KR': 'aa'}, runs=[])

    #   완주 기록이 없으면 — 옛 판을 함께 보여 준다(아직 재는 중이니 맞다)
    (d / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False), encoding='utf-8')
    _patch(d)
    assert 'US' in U._oldplan.__wrapped__(()), '재는 중인데 옛 판을 뺐다'

    #   완주를 적으면 — 칸 수가 10 < 40 이어도 옛 판이 빠져야 한다
    man['plans_done'] = {'US': 'p4'}
    (d / 'manifest.json').write_text(json.dumps(man, ensure_ascii=False), encoding='utf-8')
    _patch(d)
    assert U._oldplan.__wrapped__(()) == {}, '완주했는데도 옛 판이 안 빠졌다'


def test_엔진이_완주를_장부에_적는다(tmp_path):
    """`mark_plan_done` — 엔진이 '다 끝냈다'고 아는 그 순간에만 적고, 다시 쓰지 않는다."""
    import research.exhaustive_search as E

    keep_out, keep_man = E.OUT, E.MANIFEST
    try:
        out = tmp_path / 'ex'
        out.mkdir(parents=True)
        E.OUT = str(out)
        E.MANIFEST = str(out / 'manifest.json')
        (out / 'manifest.json').write_text(json.dumps(dict(plans={'US': 'p4'})),
                                           encoding='utf-8')
        assert E.mark_plan_done('US') == 'p4'
        m = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
        assert m['plans_done'] == {'US': 'p4'}
        #   이미 적혀 있으면 그대로 — 회차마다 장부를 다시 쓰지 않는다
        before = (out / 'manifest.json').stat().st_mtime_ns
        assert E.mark_plan_done('US') == 'p4'
        assert (out / 'manifest.json').stat().st_mtime_ns == before, '이미 적힌 걸 또 썼다'
        #   한국은 건드리지 않는다
        assert 'KR' not in m['plans_done']
    finally:
        E.OUT, E.MANIFEST = keep_out, keep_man


def test_완주_지점에서_실제로_적는다():
    """🚨 `mark_plan_done` 이 있기만 하고 **불리지 않으면** 아무 일도 안 일어난다.
    2026-12-23: 엔진에서 그 한 줄을 지워 봤더니 어떤 테스트도 잡지 못했다 — 또 장식이었다.
    그래서 '다 끝냈다'를 찍는 바로 그 자리에서 부르는지 본문으로 확인한다.
    """
    src = (pathlib.Path(__file__).resolve().parent.parent
           / 'research' / 'exhaustive_search.py').read_text(encoding='utf-8')
    #   ⚠️ 같은 문구가 **주석에도** 있다(1024행 설명) — 주석을 잡으면 좋은 코드에서도 실패한다.
    #      그래서 실제 print 문을 찾는다.
    key = "print(f'\u2713 {mk} \uacc4\ud68d\ud45c\ub97c \ub2e4 \ub05d\ub0c8\ub2e4'"
    i = src.find(key)
    assert i > 0, "완주를 찍는 자리를 못 찾았다 — 문구가 바뀌었으면 이 테스트도 고칠 것"
    near = src[i:i + 200]
    assert 'mark_plan_done' in near, ('완주를 찍기만 하고 장부에 적지 않는다 — '
                                     '화면의 판 넘기기가 영영 안 끝난다')
    assert near.index('mark_plan_done') < near.index('break'), 'break 뒤에 적으면 안 불린다'


def test_계획표가_늘면_완주_기록을_지운다(tmp_path, monkeypatch):
    """🚨 2026-12-24 — 미국 p4 를 완주로 적은 **뒤에** 3팩터 상한을 150→400 으로 올려
    2b 목표가 19,250칸 늘었다. `mark_plan_done` 은 이미 적혀 있으면 다시 쓰지 않으므로
    장부가 계속 '완주'라고 **거짓말**을 했다. 할 일이 남으면 지워야 한다."""
    import research.exhaustive_search as E
    man = tmp_path / 'manifest.json'
    man.write_text(json.dumps({'plans': {'US': 'p4'}, 'plans_done': {'US': 'p4', 'KR': 'p3'}}),
                   encoding='utf-8')
    monkeypatch.setattr(E, 'MANIFEST', str(man))
    monkeypatch.setattr(E, 'plan_ver', lambda mk: {'US': 'p4', 'KR': 'p3'}[mk])
    assert E.unmark_plan_done('US') is True, '완주 기록을 안 지웠다'
    m = json.loads(man.read_text(encoding='utf-8'))
    assert 'US' not in m['plans_done'], '미국 완주 기록이 남아 있다'
    assert m['plans_done'].get('KR') == 'p3', '건드리면 안 되는 한국 기록까지 지웠다'
    assert E.unmark_plan_done('US') is False, '없는 기록을 또 지우려 한다'


def test_할_일이_남으면_실제로_지우는_자리에_있다():
    """장식 방지 — `unmark_plan_done` 이 **계획표를 받은 직후**에 불려야 한다.
    주석이 아니라 실제 호출문을 찾는다(2026-12-24 — 앞서 주석을 잡아 헛 실패한 적이 있다)."""
    import research.exhaustive_search as E
    src = pathlib.Path(E.__file__).read_text(encoding='utf-8')
    body = [ln for ln in src.splitlines() if not ln.lstrip().startswith('#')]
    i = [n for n, ln in enumerate(body) if 'units = plan(mk, P, done)' in ln]
    assert i, '계획표를 받는 줄을 못 찾았다 — 이 테스트를 고칠 것'
    near = '\n'.join(body[i[0]:i[0] + 12])
    assert 'unmark_plan_done(mk)' in near, (
        '계획표를 받은 뒤 완주 기록을 지우지 않는다 — 장부가 거짓말을 계속한다')


# ── 끝낸칸 경고 — 옛 판을 이어 붙인 동안 오경보를 내지 않는가 (2026-12-24) ──────────
def test_끝낸칸_경고는_같은_것끼리_맞댄다(tmp_path):
    """`summary.json` 은 **살아 있는 판만** 담는다. 장부 전체와 그냥 맞대면 옛 판을 붙인
    38시간 내내 '불일치' 경고가 뜬다(12-24 실측: 끝낸칸 91,936 ≠ 고유 칸 155,231,
    차이는 전부 한국 옛 판 63,295칸)."""
    d = _sb(tmp_path, old_n=12, new_n=3)        # 미국 새 판(3) < 옛 판(12) → 옛 판을 이어 붙인다
    _patch(d)
    D = U._load.__wrapped__(())
    assert 'US' in (D.get('old_plan') or {}), '이 fixture 가 옛 판을 안 붙였다 — 전제가 깨졌다'
    live, old = U._live_old_uids(D)
    assert old == 12, f'옛 판 칸을 {old} 로 셌다 — 12 여야 한다'
    assert live == D['uid_n'] - 12, '살아 있는 판 칸이 옛 판을 품고 있다'
    assert live == 5, f'한국 p3 5칸만 남아야 하는데 {live}'   # 미국은 통째로 옛 판 쪽


def test_옛_판이_없으면_칸_수를_그대로_쓴다(tmp_path):
    """장식 방지 — 옛 판이 없을 때까지 빼 버리면 경고가 영영 안 뜬다."""
    d = _sb(tmp_path, old_n=3, new_n=12)        # 새 판이 넘어섰다 → 옛 판은 빠진다
    _patch(d)
    D = U._load.__wrapped__(())
    assert not (D.get('old_plan') or {}), '넘어섰는데 옛 판을 붙들고 있다'
    live, old = U._live_old_uids(D)
    assert old == 0 and live == D['uid_n'], '옛 판이 없는데 칸을 뺐다'


def test_경고가_그_함수를_실제로_쓴다():
    """장식 방지 — 함수만 있고 경고는 여전히 장부 전체와 맞대면 아무 소용이 없다."""
    src = pathlib.Path(U.__file__).read_text(encoding='utf-8')
    body = [ln for ln in src.splitlines() if not ln.lstrip().startswith('#')]
    i = [n for n, ln in enumerate(body) if "summary.json 의 끝낸칸" in ln]
    assert i, '끝낸칸 경고 문구를 못 찾았다 — 이 테스트를 고칠 것'
    near = '\n'.join(body[max(0, i[0] - 6):i[0] + 1])
    assert '_live_old_uids(' in near, '경고가 여전히 장부 전체(uid_n)와 맞댄다'


# ── 진행 표·완주 문구 — 요약이 살아 있는 판만 담는다 (2026-12-24) ──────────────
def _sum(d, name, prog, **kw):
    (d / name).write_text(json.dumps(dict(진행=prog, **kw), ensure_ascii=False), encoding='utf-8')


def test_진행을_시장별_요약까지_합친다(tmp_path):
    """12-24 실측 — 통짜 요약의 `진행` 이 `US|*` 뿐이라 **한국 3단계가 진행 표에서 통째로
    빠졌고**, left 합이 0 이 되어 화면이 '계획표를 모두 끝냈습니다'라고 거짓말을 했다."""
    d = _sb(tmp_path, old_n=3, new_n=12)
    _patch(d)
    _sum(d, 'summary.json', {'US|2': {'market': 'US', 'stage': 2, 'done': 85520, 'left': 0}}, plan='p3')
    _sum(d, 'summary.KR.json', {'KR|4': {'market': 'KR', 'stage': 4, 'done': 4284, 'left': 1017}},
         plans={'KR': 'p3'})
    prog = U._merge_prog(json.loads((d / 'summary.json').read_text(encoding='utf-8')))
    assert 'KR|4' in prog, f'한국이 진행에서 빠졌다 — {sorted(prog)}'
    assert sum(int(v.get('left') or 0) for v in prog.values()) == 1017, '합친 남은 칸이 틀리다'
    #   판은 **그 줄을 만든 회차의 것** — manifest(KR p3) 가 아니라 그 요약이 적은 판
    assert prog['KR|4']['판'] == 'p3' and prog['US|2']['판'] == 'p4', (
        f"판을 잘못 박았다 — {prog['KR|4'].get('판')}/{prog['US|2'].get('판')}")
    #   ⚠️ 함수만 맞고 **화면이 그걸 안 쓰면** 소용이 없다 — 실제 경로(`_load`)로도 본다.
    D = U._load.__wrapped__(())
    assert 'KR|4' in (D['summary'].get('진행') or {}), '화면이 합친 진행을 안 쓴다'


def test_통짜의_낡은_plan_을_판으로_쓰지_않는다(tmp_path):
    """통짜 요약의 `plan` 은 낡아 있다(12-24 실측: 판이 US p4 인데 `plan: p3`).
    그걸 그대로 적으면 p4 로 잰 진행을 p3 라고 적는 거짓말이 된다."""
    d = _sb(tmp_path, old_n=3, new_n=12)
    _patch(d)
    _sum(d, 'summary.json', {'US|2': {'market': 'US', 'stage': 2, 'done': 1, 'left': 0}}, plan='p3')
    prog = U._merge_prog(json.loads((d / 'summary.json').read_text(encoding='utf-8')))
    assert prog['US|2']['판'] == 'p4', f"낡은 plan 을 그대로 썼다 — {prog['US|2'].get('판')}"


def test_한_시장이_빠지면_완주라고_적지_않는다(tmp_path):
    """장식 방지의 핵심 — 이게 없으면 12-24 의 거짓말이 그대로 돌아온다."""
    d = _sb(tmp_path, old_n=3, new_n=12)
    _patch(d)
    txt = U._done_txt({}, {'US|2': {'market': 'US', 'stage': 2, '판': 'p4', 'left': 0}}, 1, 1, 0)
    assert '모두 끝냈' not in txt, txt
    assert '한국' in txt and 'p3' in txt, txt        # `_sb` 의 manifest 는 KR 판이 p3 다


def test_옛_판으로만_끝난_시장도_완주가_아니다(tmp_path):
    """한국 p3 가 끝나는 순간 p5 는 한 칸도 안 잰 상태다 — 그걸 완주로 적으면 또 거짓말."""
    d = _sb(tmp_path, old_n=3, new_n=12)
    _patch(d)
    (d / 'manifest.json').write_text(json.dumps(
        dict(end='2026-12-07', plans={'KR': 'p5', 'US': 'p4'}, plan_was={'KR': 'p3'},
             data={'KR': 'aa', 'US': 'bb'}, runs=[]), ensure_ascii=False), encoding='utf-8')
    prog = {'US|2': {'market': 'US', 'stage': 2, '판': 'p4', 'left': 0},
            'KR|4': {'market': 'KR', 'stage': 4, '판': 'p3', 'left': 0}}
    txt = U._done_txt({}, prog, 1, 1, 0)
    assert '모두 끝냈' not in txt, txt
    assert '한국' in txt and 'p5' in txt, txt


def test_두_시장_다_제_판으로_끝나면_완주라고_적는다(tmp_path):
    """장식 방지 — 늘 '대기'로 적으면 완주를 영영 못 말한다."""
    d = _sb(tmp_path, old_n=3, new_n=12)
    _patch(d)
    (d / 'manifest.json').write_text(json.dumps(
        dict(end='2026-12-07', plans={'KR': 'p5', 'US': 'p4'},
             data={'KR': 'aa', 'US': 'bb'}, runs=[]), ensure_ascii=False), encoding='utf-8')
    prog = {'US|2': {'market': 'US', 'stage': 2, '판': 'p4', 'left': 0},
            'KR|4': {'market': 'KR', 'stage': 4, '판': 'p5', 'left': 0}}
    assert '모두 끝냈' in U._done_txt({}, prog, 1, 1, 0)


def test_검증은_합치지_않는다(tmp_path):
    """PBO·DSR·기준선은 판을 섞어 계산할 수 없다 — 합치면 없는 검증을 지어낸다."""
    d = _sb(tmp_path, old_n=3, new_n=12)
    _patch(d)
    _sum(d, 'summary.json', {'US|2': {'market': 'US', 'stage': 2, 'done': 1, 'left': 0}},
         plan='p4', 검증={'단계': {'US/2단계': {'PBO': {'pbo': 0.4}}}}, 끝낸칸=91936)
    _sum(d, 'summary.KR.json', {'KR|4': {'market': 'KR', 'stage': 4, 'done': 1, 'left': 5}},
         plans={'KR': 'p3'}, 검증={'단계': {'KR/4단계': {'PBO': {'pbo': 0.9}}}}, 끝낸칸=63295)
    D = U._load.__wrapped__(())
    assert 'KR|4' in (D['summary'].get('진행') or {}), '진행은 합쳐야 한다'
    st = ((D['summary'].get('검증') or {}).get('단계') or {})
    assert 'KR/4단계' not in st, '검증까지 합쳤다 — 판을 섞어 계산한 셈이다'
    assert int(D['summary'].get('끝낸칸') or 0) == 91936, '끝낸칸까지 합쳤다'


def test_캐시_열쇠가_샤드를_센다():
    """장식 방지 — 샤드만 바뀐 회차에 화면이 옛 값을 며칠씩 들고 있었다(클라우드 앱)."""
    src = pathlib.Path(U.__file__).read_text(encoding='utf-8')
    i = src.index('def _mtimes()')
    body = src[i:src.index('def _fmtimes()')]
    assert '_shard_sum(' in body and '_shard_of(' in body, '캐시 열쇠가 통짜 세 파일만 본다'
