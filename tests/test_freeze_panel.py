# -*- coding: utf-8 -*-
"""측정용 패널 얼리기 (2026-12-24 차니 — p5 가 토요일에 무효가 될 참이었다).

⚠️ 이번 작업에서 장식 테스트가 7회 나왔다. 아래는 전부 **되돌리면 실패**하는 것만 둔다.
"""
import importlib
import os
import sys

import pytest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (BASE, os.path.join(BASE, 'tools'), os.path.join(BASE, 'research')):
    if p not in sys.path:
        sys.path.insert(0, p)

F = importlib.import_module('freeze_panel')
X = importlib.import_module('exhaustive_search')


def test_언_사본이_있으면_살아있는_패널을_안_본다():
    """핵심 — 토요일에 덮어써지는 쪽을 쳐다보면 얼린 게 아니다."""
    assets = {'quant_panel_KR.parquet': 1, 'quant_panel_KR.p5.parquet': 2}
    name, freeze = F.pick(assets, 'KR', 'p5')
    assert name == 'quant_panel_KR.p5.parquet'
    assert freeze is False, '이미 언 것을 또 얼리면 덮어써진다 — 언 게 아니다'


def test_언_사본이_없으면_받아서_이번에_언다():
    assets = {'quant_panel_KR.parquet': 1}
    name, freeze = F.pick(assets, 'KR', 'p5')
    assert name == 'quant_panel_KR.parquet'
    assert freeze is True, '첫 회차가 얼리지 않으면 영영 안 언다'


def test_판마다_이름이_다르다():
    """판을 올리면 새 이름 → 다음 판은 저절로 그날의 패널로 언다."""
    a = F.frozen_name('KR', 'p3')
    b = F.frozen_name('KR', 'p5')
    assert a != b and 'p3' in a and 'p5' in b
    assert F.frozen_name('KR', 'p5') != F.frozen_name('US', 'p5'), '시장이 섞이면 안 된다'


def test_다른_판의_언_사본은_안_쓴다():
    """p3 사본이 남아 있어도 p5 는 그걸 쓰면 안 된다 — 수리 전 자료다."""
    assets = {'quant_panel_KR.parquet': 1, 'quant_panel_KR.p3.parquet': 2}
    name, freeze = F.pick(assets, 'KR', 'p5')
    assert name == 'quant_panel_KR.parquet', 'p3 사본을 p5 에 쓰면 고친 자료가 안 들어간다'
    assert freeze is True


def test_둘_다_없으면_조용히_넘어가지_않는다():
    """0건을 ✅ 로 찍지 말 것 — 패널 없이 측정하면 전부 빈 결과다."""
    with pytest.raises(SystemExit) as e:
        F.pick({}, 'KR', 'p5')
    assert '패널 없음' in str(e.value)


def test_받는_파일_이름은_엔진이_읽는_그_이름이다():
    """얼린 사본을 받아도 엔진(ui_quant._panel)은 results/quant_panel_KR.parquet 를 읽는다."""
    import inspect
    src = inspect.getsource(F.main)
    assert 'live_name(m)' in src, '언 사본 이름 그대로 저장하면 엔진이 못 찾는다'
    uq = open(os.path.join(BASE, 'ui_quant.py'), encoding='utf-8').read()
    assert "results/quant_panel_{m}.parquet" in uq, 'ui_quant 가 읽는 경로가 바뀌었다 — 같이 고칠 것'


def test_판_이름은_엔진과_같은_곳에서_온다():
    """워크플로가 판을 따로 적으면 엔진과 어긋난다 — 어긋난 채로 38시간을 버린다."""
    import inspect
    src = inspect.getsource(F.main)
    assert 'X.plan_ver(m)' in src and 'X.MARKETS' in src


def test_워크플로가_이_도구를_쓴다():
    """코드만 만들고 워크플로가 옛날 줄을 그대로 쓰면 아무것도 안 바뀐다."""
    wf = open(os.path.join(BASE, '.github/workflows/research-exhaustive.yml'), encoding='utf-8').read()
    #   ⚠️ 그냥 'tools/freeze_panel.py' in wf 는 **주석에도 걸려** 장식이 된다(실측 — 되돌려도 통과했다).
    #      실제로 **도는 줄**(run:)인지 본다. 측정 잡·merge 잡 둘 다.
    runs = [ln for ln in wf.splitlines()
            if ln.strip().startswith('run:') and 'tools/freeze_panel.py' in ln]
    assert len(runs) >= 2, f'얼린 패널을 받는 run: 줄이 {len(runs)}개 — 측정 잡과 merge 잡 둘 다 받아야 한다'
    #   살아 있는 패널을 직접 받는 옛 줄이 남아 있으면 얼린 게 무력화된다.
    assert 'select(.name==\\"quant_panel_$m.parquet\\")' not in wf, '옛 내려받기 줄이 남아 있다'


def test_받다_만_파일을_거른다():
    import inspect
    src = inspect.getsource(F.main)
    assert '1_000_000' in src, '빈 파일로 측정하면 조용히 전부 틀린다'
