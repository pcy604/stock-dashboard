# -*- coding: utf-8 -*-
"""판 넘기기 — 다시 재는 동안 그 시장이 화면에서 사라지지 않는다.

2026-12-23 차니: "지금 꺼 끝에 다음꺼 시작 붙이면 깔끔하게 되는거 아냐?" 맞다.
판을 올리면 그 시장 장부는 0칸부터다(US p3→p4 는 7시간). 그 사이 화면에서 미국이
통째로 사라졌을 것이다. 그래서 **새 판이 옛 판을 넘어설 때까지 옛 판을 보여 주고**,
넘어서면 저절로 바뀐다. 한 시장에 **한 판만** 보인다(섞으면 같은 전략이 두 줄).
"""
import json
import os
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
