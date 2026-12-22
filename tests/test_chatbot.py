import chatbot as C


def test_find_syms_skips_common_words():
    assert [x['sym'] for x in C._find_syms('AI 반도체 중 AMD 는?')] == ['AMD']


def test_context_has_site_data_and_cap():
    c = C.context('삼성전자 어때')
    assert '005930' in c and len(c) <= 14000


def test_ask_without_keys_raises():
    try:
        C.ask('코스피?', gemini_key='', groq_key='')
    except RuntimeError:
        return
    assert False


def test_every_main_tab_is_in_the_tab_guide():
    """탭을 늘렸는데 [탭 안내]에 안 적으면 챗봇이 '사이트 자료에 없습니다'라고 답한다.

    2026-12-16 실제 사고 — '🔭 전수 탐색' 탭을 연 날, 챗봇은 그 탭을 모른 채
    '종목 발굴 탭을 참고하라'고 답했다(차니 제보). 탭 이름은 manual.CAPS 가 정본이고
    dashboard._MAIN_TABS 와 글자까지 같아야 한다.
    """
    import manual as M
    missing = [t for t, *_ in M.CAPS if t.split(' ', 1)[-1] not in C.TABS]
    assert not missing, f'[탭 안내]에 빠진 탭: {missing}'


def test_exhaustive_context_counts_match_the_screen():
    """챗봇이 말하는 전수 탐색 칸 수 = 화면이 말하는 칸 수.

    '남은칸' 키는 {'KR': {'이번단계': 320, '확정': 0}} 꼴이라 values() 를 더하면 0 이 된다.
    화면(ui_exhaustive)은 '진행'의 left 를 더한다 — 둘이 어긋나면 사용자가 다른 수를 듣는다.
    """
    import json
    import os
    p = os.path.join(C.BASE, 'results', 'exhaustive', 'summary.json')
    if not os.path.exists(p):
        return                                   # 장부가 없는 체크아웃에서는 건너뛴다
    S = json.load(open(p, encoding='utf-8'))
    prog = S.get('진행') or {}
    screen_left = sum(int(v.get('left') or 0) for v in prog.values() if isinstance(v, dict))
    got = json.loads(C._exhaustive_ctx())['🔬 연구실(연구 기록)']   # a5fbcaa 에서 탭 이름이 바뀌었다(2026-12-22 발견 — summary.json 이 없어 줄곧 건너뛰고 있었다)
    assert got['실행 칸(누적)'] == int(S.get('끝낸칸') or 0)
    assert got['남은 칸'] == screen_left
