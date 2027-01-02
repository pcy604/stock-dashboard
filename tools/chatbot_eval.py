# -*- coding: utf-8 -*-
"""AI 질문 채점표(2027-01-02) — 질문 은행(docs/chatbot_questions.json)마다 답에 필요한 자료가 AI 에게 전달되는지 잰다.

AI 를 부르지 않는다. '답을 잘하나'가 아니라 '답할 재료를 받았나'의 점수다 — 재료가 없으면 어떤 모델도 못 맞힌다.
판정: 가능 = 필요한 자료가 모두 있음 · 일부 = 일부만 있거나 종목 스냅샷이 14일보다 오래됨 · 불가 = 없음 · 모델 = 말투·거절을 봐야 해서 AI 답으로만 채점.
질문의 need 는 정규식 목록(전부 있어야 가능). where='all' 이면 사이트 사전·탭 안내까지 본다.
실행: python tools/chatbot_eval.py [--list]
"""
import collections
import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
STALE_DAYS = 14


def grade(need, text, today):
    if not need:
        return '모델'
    hit = sum(bool(re.search(n, text)) for n in need)
    if hit < len(need):
        return '일부' if hit else '불가'
    old = [d for d in re.findall(r'"스냅샷": \{"기준일": "(\d{4}-\d\d-\d\d)', text)
           if (today - dt.date.fromisoformat(d)).days > STALE_DAYS]
    return '일부' if old else '가능'


def run(today=None):
    import chatbot as C
    today = today or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    bank = json.load(open(os.path.join(ROOT, 'docs', 'chatbot_questions.json'), encoding='utf-8'))
    base = C.TABS + C.glossary()
    rows = []
    for t in bank['types']:
        for x in t['questions']:
            text = C.context(x['q']) + (base if t.get('where') == 'all' else '')
            rows.append((t['id'], t['name'], x['q'], grade(x.get('need'), text, today)))
    return rows


if __name__ == '__main__':
    R = run()
    by = {(r[0], r[1]): collections.Counter(x[3] for x in R if x[0] == r[0]) for r in R}
    for (i, n), g in by.items():
        print(f"{i} {n}: " + ' · '.join(f'{k} {g[k]}' for k in ('가능', '일부', '불가', '모델') if g[k]))
    c = collections.Counter(r[3] for r in R)
    print('합계', len(R), dict(c))
    if '--list' in sys.argv:
        for r in R:
            print(f'{r[0]} [{r[3]}] {r[2]}')
