# -*- coding: utf-8 -*-
"""보관본은 **보관 뒤에 쌓인 옛 판 줄도 받는다** (2026-12-24).

🚨 사고: 판을 올린 시장의 측정 결과가 조용히 사라진다.

  `archive_market_plan` 은 '보관본이 이미 있으면 건너뛴다' 였다. 그런데 장부는 보관을 뜬
  **뒤에도** 계속 쌓인다(판 전환이 코드에 들어가도, 이미 떠 있는 회차는 옛 판으로 끝까지 돈다).
  다음 회차의 `save_all()` 이 `done` 에서 장부를 다시 쓰면서 옛 판 줄을 빼는데,
  보관본은 '이미 있다'고 건너뛰어 그 줄을 받지 못한다 → **그 사이 결과가 사라진다.**

  실측(2026-12-24): 한국 보관 10:37 에 53,673칸 · 12:30 장부에 63,295칸 → **9,622칸**이
  보관본 밖에 있었다. 2.76초/칸이므로 약 7.4시간치다.

차니 상시 지시 — "기존 `p3` 결과(`tried.jsonl`·`cand.jsonl`의 KR 1단계 657칸)는
**절대 버리지 말고** 이어서 진행해 줘"(12-22).

⚠️ 네트워크·실제 장부 없이 돈다. 임시 폴더에 작은 장부를 만들어 검사한다.
"""
import io
import json
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'research'))


def _row(plan, tag, market, body):
    return json.dumps({'uid': f'{plan}|{tag}|{market}|{body}', 'CAGR': 1.0},
                      ensure_ascii=False) + '\n'


def _setup(tmp, live, archived=None):
    os.makedirs(os.path.join(tmp, 'archive_p3_KR'), exist_ok=True)
    io.open(os.path.join(tmp, 'tried.KR.jsonl'), 'w', encoding='utf-8').writelines(live)
    if archived is not None:
        io.open(os.path.join(tmp, 'archive_p3_KR', 'tried.KR.jsonl'),
                'w', encoding='utf-8').writelines(archived)


def _archive_uids(tmp):
    p = os.path.join(tmp, 'archive_p3_KR', 'tried.KR.jsonl')
    if not os.path.exists(p):
        return []
    return [json.loads(x)['uid'] for x in io.open(p, encoding='utf-8') if x.strip()]


def test_보관_뒤에_쌓인_줄도_보관본에_들어간다():
    import exhaustive_search as E
    with tempfile.TemporaryDirectory() as tmp:
        early = [_row('p3', '2a', 'KR', f'a{i}') for i in range(3)]
        late = [_row('p3', '4c', 'KR', f'b{i}') for i in range(4)]
        _setup(tmp, early + late, archived=early)       # 보관본은 앞 3줄만 떠 둔 상태
        E.OUT = tmp
        moved = E.archive_market_plan('KR', 'p3')
        got = _archive_uids(tmp)
        assert len(got) == 7, f'보관본이 {len(got)}줄 — 뒤에 쌓인 4줄을 잃었다'
        assert len(set(got)) == 7, '같은 줄이 겹쳐 쌓였다'
        assert moved.get('tried.KR.jsonl') == 4, moved


def test_두_번_돌려도_겹쳐_쌓이지_않는다():
    """옛 동작의 장점(먼저 쓴 것이 이긴다)을 잃지 않았는지."""
    import exhaustive_search as E
    with tempfile.TemporaryDirectory() as tmp:
        live = [_row('p3', '2a', 'KR', f'a{i}') for i in range(5)]
        _setup(tmp, live)
        E.OUT = tmp
        E.archive_market_plan('KR', 'p3')
        n1 = len(_archive_uids(tmp))
        moved2 = E.archive_market_plan('KR', 'p3')
        assert len(_archive_uids(tmp)) == n1 == 5
        assert not moved2, f'두 번째 실행이 또 적었다: {moved2}'


def test_다른_판_다른_시장은_건드리지_않는다():
    """통짜 파일에는 다른 시장 줄도 들어 있다 — 섞어 담으면 장부가 오염된다."""
    import exhaustive_search as E
    with tempfile.TemporaryDirectory() as tmp:
        live = ([_row('p3', '2a', 'KR', 'keep')] +
                [_row('p4', '2a', 'KR', 'newplan')] +      # 새 판 — 보관 대상 아님
                [_row('p3', '2a', 'US', 'other')])         # 다른 시장 — 보관 대상 아님
        _setup(tmp, live)
        E.OUT = tmp
        E.archive_market_plan('KR', 'p3')
        got = _archive_uids(tmp)
        assert got == ['p3|2a|KR|keep'], got


def test_원본_장부는_건드리지_않는다():
    """보관은 **베끼기만** 한다 — 통짜 파일을 고치면 워크플로 rebase 로 한쪽이 사라진다."""
    import exhaustive_search as E
    with tempfile.TemporaryDirectory() as tmp:
        live = [_row('p3', '2a', 'KR', f'a{i}') for i in range(4)]
        _setup(tmp, live)
        E.OUT = tmp
        before = io.open(os.path.join(tmp, 'tried.KR.jsonl'), encoding='utf-8').read()
        E.archive_market_plan('KR', 'p3')
        after = io.open(os.path.join(tmp, 'tried.KR.jsonl'), encoding='utf-8').read()
        assert before == after, '원본 장부를 고쳤다'


def test_반쯤_쓴_보관본을_남기지_않는다():
    """임시 파일에 다 쓴 뒤 통째로 바꾼다 — 중간에 죽어도 보관본이 깨지지 않게."""
    import exhaustive_search as E
    with tempfile.TemporaryDirectory() as tmp:
        _setup(tmp, [_row('p3', '2a', 'KR', 'a')])
        E.OUT = tmp
        E.archive_market_plan('KR', 'p3')
        left = [f for f in os.listdir(os.path.join(tmp, 'archive_p3_KR')) if f.endswith('.tmp')]
        assert not left, f'.tmp 가 남았다: {left}'
