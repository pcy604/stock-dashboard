import datetime as dt
import json
import os
import re

from tools import chatbot_eval as E


def test_질문은행이_온전하다():
    b = json.load(open(os.path.join(E.ROOT, 'docs', 'chatbot_questions.json'), encoding='utf-8'))
    qs = [x for t in b['types'] for x in t['questions']]
    assert len(qs) >= 67 and len({x['q'] for x in qs}) == len(qs)
    [re.compile(n) for x in qs for n in x.get('need') or []]


def test_판정():
    d = dt.date(2027, 1, 2)
    assert E.grade(None, '', d) == '모델'
    assert E.grade(['가', '나'], '가나', d) == '가능'
    assert E.grade(['가', '나'], '가', d) == '일부'
    assert E.grade(['가'], '', d) == '불가'
    assert E.grade(['가'], '가 "스냅샷": {"기준일": "2026-11-13"', d) == '일부'      # 오래된 스냅샷
