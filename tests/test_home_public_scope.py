"""종합 탭 공개 범위 (2026-12-22 차니) — 매크로 국면·시황 리포트·바로가기·일정은 소유자만, 이용 안내는 전원."""
import ast
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / 'dashboard.py').read_text(encoding='utf-8')
TREE = ast.parse(SRC)
OWNER = '\n'.join(ast.get_source_segment(SRC, n) for n in TREE.body
                  if isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == '_IS_LAB')


def _rest():
    return '\n'.join(ast.get_source_segment(SRC, n) or '' for n in TREE.body
                     if not isinstance(n, (ast.FunctionDef, ast.ClassDef))
                     and not (isinstance(n, ast.If) and isinstance(n.test, ast.Name) and n.test.id == '_IS_LAB'))


def test_unfinished_sections_are_owner_only():
    for k in ('_home_macro(_VERDICT)', '_UH.report_card(', "key='home_go_macro'", '_home_events()', '나만 보임'):
        assert k in OWNER, f'{k} 가 소유자 구역에 없다'
        assert k not in _rest(), f'{k} 가 공개 구역에도 있다'


def test_disclaimer_stays_public():
    assert '이용 안내' in _rest() and '투자 권유가 아닙니다' in _rest()


def test_check_detail_is_behind_the_owner_gate():
    fn = {n.name: ast.get_source_segment(SRC, n) for n in TREE.body if isinstance(n, ast.FunctionDef)}
    pub, _, own = fn['_site_check_line'].partition('if not _IS_LAB:')
    assert '불일치' in own and "r['item']" not in pub
    assert '숫자 확인 중' in fn['_site_check_word'] and "r['item']" not in fn['_site_check_word']
