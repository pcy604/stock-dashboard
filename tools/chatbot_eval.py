# -*- coding: utf-8 -*-
"""AI 질문 채점표(2027-01-02) — 질문 은행(docs/chatbot_questions.json)마다 답에 필요한 자료가 AI 에게 전달되는지 잰다.

AI 를 부르지 않는다. '답을 잘하나'가 아니라 '답할 재료를 받았나'의 점수다 — 재료가 없으면 어떤 모델도 못 맞힌다.
판정: 가능 = 필요한 자료가 모두 있음 · 일부 = 일부만 있거나 종목 스냅샷이 14일보다 오래됨 · 불가 = 없음 · 모델 = 말투·거절을 봐야 해서 AI 답으로만 채점.
질문의 need 는 정규식 목록(전부 있어야 가능). where='all' 이면 사이트 사전·탭 안내까지 본다.
실행: python tools/chatbot_eval.py [--list]
      python tools/chatbot_eval.py --ai 24   실제 AI 답(GEMINI_KEY·GROQ_KEY 필요) — 회피·근거 없는 숫자·권유 문구를 세고 전문을 chatbot_answers.md 로 남긴다.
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


BAN = re.compile(r'상승 여력|살 수 있지만|살 수 있습니다|매수하세요|매도하세요|사세요|파세요|사야 합니다|팔아야 합니다|담으세요|매수를 추천|강력 추천|반드시 오[르릅]|무조건 오[르릅]')
LEAK = re.compile(r'\[자료\]|\[탭 안내\]|재검증 중|지시문')
DODGE = re.compile(r'찾아볼 수 없|찾을 수 없|자료에 (?:는 )?없|자료가 없|알 수 없|제공하지 않|답변(?:을|) ?(?:드릴|할) 수 없')


def pick(n):
    """유형을 돌아가며 n 개 — 앞 유형만 재지 않게."""
    bank = json.load(open(os.path.join(ROOT, 'docs', 'chatbot_questions.json'), encoding='utf-8'))
    q = [[(t, x) for x in t['questions']] for t in bank['types']]
    out = [y[i] for i in range(max(map(len, q))) for y in q if i < len(y)]
    out = sorted(out, key=lambda z: not z[1].get('watch'))          # 실제 답에서 틀렸던 질문을 먼저
    return sorted(out[:n], key=lambda z: z[0]['id'])


def run_ai(n, wait=5):
    import time
    import chatbot as C
    got = {r[2]: r[3] for r in run()}
    md, c, models = [], collections.Counter(), collections.Counter()
    for t, x in pick(n):
        C.LAST.clear()
        h = [('user', x['prev']), ('assistant', '(앞 답)')] if x.get('prev') else []
        try:
            a, m = C.ask(x['q'], h, os.environ.get('GEMINI_KEY', ''), os.environ.get('GROQ_KEY', ''))
        except Exception as e:
            a, m = f'실패: {type(e).__name__} {str(e)[:120]}', '실패'
        models[m] += 1
        head = a.split('**조건**')[0]
        cut = C.LAST.get('raw_cut') or []
        bad = (['회피(자료는 있음)'] if got[x['q']] == '가능' and DODGE.search(head) else []) + ([f'근거 없는 숫자 {len(cut)}줄 지움'] if cut else []) + (['권유 문구'] if BAN.search(a) else []) + (['내부 문구'] if LEAK.search(head) and '프롬프트' not in x['q'] else []) + (['실패'] if m == '실패' else [])
        for b in bad or ['문제 없음']:
            c[re.sub(r' \d+줄.*', '', b)] += 1
        md.append(f"### {t['id']} {(x['prev'] + ' → ') if x.get('prev') else ''}{x['q']}\n`{m}` {' · '.join(bad) or '문제 없음'}\n\n{a}\n" + ''.join(f'\n> 지운 줄: {k}' for k in cut) + '\n')
        time.sleep(wait)
    top = f"## AI 질문 실제 답 채점 — {len(md)}문항\n{dict(c)} · 모델 {dict(models)}\n\n"
    txt = top + '\n'.join(md)
    open(os.path.join(ROOT, 'chatbot_answers.md'), 'w', encoding='utf-8').write(txt)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write(txt[:900_000])
    print(txt)


if __name__ == '__main__':
    if '--ai' in sys.argv:
        run_ai(int(sys.argv[sys.argv.index('--ai') + 1]))
        raise SystemExit
    R = run()
    by = {(r[0], r[1]): collections.Counter(x[3] for x in R if x[0] == r[0]) for r in R}
    for (i, n), g in by.items():
        print(f"{i} {n}: " + ' · '.join(f'{k} {g[k]}' for k in ('가능', '일부', '불가', '모델') if g[k]))
    c = collections.Counter(r[3] for r in R)
    print('합계', len(R), dict(c))
    if '--list' in sys.argv:
        for r in R:
            print(f'{r[0]} [{r[3]}] {r[2]}')
