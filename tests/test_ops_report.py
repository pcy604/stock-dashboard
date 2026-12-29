"""운영 일보·주간 경영 보고 — 못 읽은 것을 정상으로 세지 않는지, 금액이 새지 않는지, 지적이 며칠째인지 (2026-12-22)."""
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import ops_report as R      # noqa: E402
import telegram_notifier as T   # noqa: E402
import ui_office as U       # noqa: E402

TUE = dt.date(2026, 12, 22)
NOW = dt.datetime(2026, 12, 22, 19, 40, tzinfo=R.KST)
BOT = ('🔴 실전 주문 봇 2026-12-22 · 🇰🇷 · 시가 단일가 창\n'
       '  🔴 매수 대한광통신(010170) 3주 ≈ 44,790원 — 불타기 2차: 종가 14,930\n'
       '  🔵 매도 와이솔(122990) 5주 ≈ 30,000원 — 주도주 탈락\n  슬리브 자산 ≈ 2,000,000원\n')
SRV = '점검 2026-12-22 19:30 KST · 호스트 x\nSupabase: ✅ 연결\n토스: ✅ 연결 (계좌 1개)'
LED = {'KR': {'positions': {}}, 'pending': {}}


def keys(iss):
    return {x['key'] for x in iss}


def at(*a):
    return dt.datetime(*a, tzinfo=R.KST)


def test_낼_날짜():
    assert R.daily_target(at(2026, 12, 22, 18, 29)) is None          # 아직 이르다
    assert R.daily_target(at(2026, 12, 22, 18, 30)) == TUE
    assert R.daily_target(at(2026, 12, 23, 4, 0)) == TUE             # 예약이 밤새 밀려도 그날 판이 나간다
    assert R.daily_target(at(2026, 12, 27, 20, 0)) is None           # 일요일은 주간 보고
    assert R.weekly_target(at(2026, 12, 27, 9, 10)) == dt.date(2026, 12, 21)
    assert R.weekly_target(at(2026, 12, 28, 2, 0)) == dt.date(2026, 12, 21)
    assert R.weekly_target(at(2026, 12, 26, 20, 0)) is None


def test_봇_정상():
    bits, iss = R.judge_bot(TUE, BOT, LED, SRV, {}, NOW)
    assert iss == [] and '매수 접수 1종 · 매도 접수 1종' in ' '.join(bits)
    assert R.leaks({'t': bits}) == []                                # 로그의 금액·수량이 따라오지 않는다


def test_봇_이상을_각각_잡는다():
    f = lambda **k: keys(R.judge_bot(TUE, **{**dict(bot_text=BOT, ledger=LED, server_text=SRV, switch={}, now=NOW), **k})[1])
    assert f(bot_text=BOT.replace('12-22', '12-21')) == {'bot:norun'}
    assert f(bot_text=BOT.replace('🔴 실전', '🧪 모의')) == {'bot:mode'}
    assert f(bot_text=BOT + '⛔ 원장≠토스') == {'bot:stop'}
    assert f(ledger={**LED, 'pending': {'a': {'at': '2026-12-22', 'o': {'name': '엑스게이트'}}}}) == {'bot:unsettled'}
    assert f(switch={'gate_override_until': '2026-12-25'}) == {'plan:override'}
    assert f(server_text=SRV.replace('19:30', '09:00')) == {'server:quiet'}
    assert f(server_text=SRV.replace('토스: ✅', '토스: ❌')) == {'server:toss'}
    assert f(server_text='') == {'server:quiet'}


def test_토요일에는_금요일_실행을_본다():
    sat = dt.date(2026, 12, 26)
    now = at(2026, 12, 26, 19, 0)
    srv = SRV.replace('2026-12-22 19:30', '2026-12-26 18:50')
    assert keys(R.judge_bot(sat, BOT.replace('12-22', '12-25'), LED, srv, {}, now)[1]) == set()
    assert keys(R.judge_bot(sat, BOT.replace('12-22', '12-24'), LED, srv, {}, now)[1]) == {'bot:norun'}


def test_주중_계획표를_잡는다():
    plan = {'made': '2026-12-22', 'index': {'KR': {'date': '2026-12-25'}, 'US': {'date': '2026-12-18'}}}
    assert keys(R.judge_plan(TUE, plan, {})[1]) == {'plan:basis'}
    plan = {'made': '2026-12-26', 'index': {'KR': {'date': '2026-12-25'}}}
    assert R.judge_plan(dt.date(2026, 12, 26), plan, {})[1] == []


def test_발행_집계는_한국_날짜로():
    posts = [dict(platform='threads', status='published', created_at='2026-12-20T01:00:00+00:00', published_at='2026-12-21T16:00:00+00:00'),
             dict(platform='youtube', status='draft', created_at='2026-12-22T06:55:21.735697+00:00', published_at=None)]
    s = R.post_stats(posts, TUE, TUE)                                # 12-21 16:00 UTC = 12-22 01:00 KST
    assert (s['pub'], s['draft'], s['by']) == (1, 1, {'threads': 1})


def test_화면_불일치_수준():
    site = lambda *bad: dict(at='2026-12-22T10:00:00Z', results=[dict(item=b, ok=False, why='x') for b in bad] + [dict(item='a', ok=True, why='')])
    assert R.judge_site(NOW, site('주봉 기준 주'), {})[1][0]['level'] == '주의'
    assert R.judge_site(NOW, site('판정 문구'), {})[1][0]['level'] == '중대'
    assert R.judge_site(NOW, site('카나리(점검기 자체)'), {})[1][0]['level'] == '중대'
    assert R.judge_site(NOW, site(), {'checks': [{'page': '종합', 'ok': False}]})[1][0]['key'] == 'site:down'


def test_자동작업은_최신_실행만():
    run = lambda n, c, d: dict(name=n, conclusion=c, at=f'2026-12-{d}T03:00:00Z', url='https://x', why='', contract=[])
    _, iss = R.judge_ci(NOW, [run('daily-refresh', 'failure', 22), run('smoke', 'success', 22), run('site-check', 'failure', 22),
                              run('diag-accel', 'failure', '01'), run('live-plan', 'failure', 20)])
    assert keys(iss) == {'ci:daily-refresh', 'ci:live-plan'}
    assert {x['key']: x['dept'] for x in iss}['ci:live-plan'] == '운용본부'


def test_지적_대장_경과일_해소_확인불가():
    a, b = R.issue('ci', 'ci:a', '데이터센터', '주의', 'A'), R.issue('bot', 'bot:norun', '운용본부', '중대', 'B')
    book, new, solved = R.merge_issues({}, [a, b], set(), TUE)
    assert new == ['ci:a', 'bot:norun'] and solved == [] and list(book)[0] == 'bot:norun'
    book, new, solved = R.merge_issues(book, [a], {'bot'}, TUE + dt.timedelta(days=2))
    assert new == [] and solved == []                                # 못 읽은 출처의 지적은 '해소'가 아니다
    assert book['ci:a']['days'] == 3 and book['bot:norun']['unread']
    assert R.dept_state('제품본부', book, {'제품본부'}) == '확인 불가'
    _, _, solved = R.merge_issues(book, [a], set(), TUE + dt.timedelta(days=3))
    assert solved == ['B']


def test_대표_확인은_현황_표에서도():
    md = '| O2 | 규칙 검증 — 설명 | Claude → 차니 | 대기 |\n| O5 | 법률 검토를 2분기 초로 당기기 | 차니 | 제안 |\n| O6 | 이미 정한 것 | 차니 | 2027-04 |\n| O8 | 끝난 것 | 차니 | ✅ 완료 |\n| P1 | x | 차니 | y |'
    rm = {'decisions': [dict(id='D9', title='결정', status='대기', due='2026-12-31'), dict(id='D8', title='끝', status='승인')],
          'wbs': [dict(id=11, owner='차니', status='대기', task='OAuth', due='2027-01-10'), dict(id=3, owner='차니', status='진행', task='가까움', due='2026-12-24')]}
    assert [x['id'] for x in R.owner_items(TUE, rm, md)] == ['D9', 'WBS 3', 'O5']


def test_무사고_연속_주():
    mon = dt.date(2026, 12, 21)
    day = lambda i, *inc: dict(date=str(mon + dt.timedelta(days=i)), incidents=list(inc))
    full = [day(i) for i in range(5)]
    assert R.week_ops(full, mon, mon + dt.timedelta(days=6), 2)['streak'] == 3
    assert R.week_ops(full[:4] + [day(4, 'bot:norun')], mon, mon + dt.timedelta(days=6), 2)['streak'] == 0
    assert R.week_ops(full[:2], mon, mon + dt.timedelta(days=6), 2)['streak'] == 2      # 기록이 모자라면 늘리지 않는다


def test_매매_내역에_가격_수량이_없다():
    t = [dict(day='2026-12-22', sym='010170', name='대한광통신', side='BUY', qty=3, px=14820.0, fee=6, why='불타기 2차: 종가 14,930 ≥ 첫 매수가')]
    w = R.week_trades(t, TUE, TUE)
    assert w == [dict(day='2026-12-22', name='대한광통신', sym='010170', side='매수', why='불타기 2차')]


def test_금액이_섞이면_막는다():
    assert R.leaks({'a': '대한광통신 3주 ≈ 44,790원'}) and R.leaks({'cash_krw': 1}) and not R.leaks({'a': '수익률 +0.33%'})


def _rep():
    book, new, _ = R.merge_issues({}, [R.issue('ci', 'ci:a', '데이터센터', '주의', '<b>실패|x', 'd', 'https://x')], set(), TUE)
    r = dict(date='2026-12-22', generated='2026-12-22 19:40', depts=[dict(name=d, state='정상', text='a') for d in R.DEPTS],
             issues=list(book.values()), new=new, solved=['z'], unread={'bot': 'X'}, owner=[dict(kind='결정', id='D9', title='t', due='2026-12-31')])
    r['headline'] = R.headline(r)
    return r


def test_출력_세_가지():
    r = _rep()
    assert '확인 불가 1개 출처' in r['headline']
    md, tg = R.md_daily(r), R.tg_daily(r)
    assert '실패/x' in md and '## 확인 불가' in md
    assert '&lt;b&gt;실패' in tg and len(tg) < 4000
    h = U.ops_html({'daily': r, 'asof': '2026-12-22'}, TUE)
    assert '&lt;b&gt;실패' in h and '<b>실패' not in h and '일 전 자료' not in h
    assert '4일 전 자료' in U.ops_html({'daily': r, 'asof': '2026-12-22'}, TUE + dt.timedelta(days=4))
    assert '아직 발행된' in U.ops_html({}, TUE)


def test_운영_경보는_바로_보내지_않는다(monkeypatch):
    sent = []
    monkeypatch.setattr(T, 'send_message', lambda *a: sent.append(a) or True)
    monkeypatch.delenv('OPS_ALERT_NOW', raising=False)
    assert T.send_ops('t', 'c', 'x') and sent == []
    monkeypatch.setenv('OPS_ALERT_NOW', '1')
    T.send_ops('t', 'c', 'x')
    assert len(sent) == 1


def test_즉시_알림_세_가지는_그대로():
    """자금(주문 봇·서버) · 공개 숫자(실사이트 대조·원천 대조)는 바로 나간다 — 일보로 옮기지 않는다."""
    for f in ('tools/live_heartbeat.py', 'tools/reconcile_kr.py', 'live/bot.py'):
        assert 'send_message' in (ROOT / f).read_text(encoding='utf-8'), f
    for f in ('site-check', 'keepalive', 'ops-report'):
        assert 'sendMessage' in (ROOT / f'.github/workflows/{f}.yml').read_text(encoding='utf-8'), f


def test_기준값_점검은_영역별_한_줄():
    k = dict(generated='2026-12-22 00:23', passed=1, total=3,
             checks=[dict(area='패널', question='무한대가 없는가 (2026-12-21 — 사고)', ok=False, detail='x'),
                     dict(area='패널', question='적자가 있는가 — 설명', ok=False, detail='y'), dict(area='z', question='q', ok=True)])
    bits, iss = R.judge_data(TUE, k, {'freshness': {'bad': [], 'total': 47}}, {'escalate': ['live-plan'], 'runs': {'live-plan': {'date': '2026-12-22'}}})
    assert [(x['title'], x['detail']) for x in iss] == [('기준값 점검 실패: 패널 2건', '무한대가 없는가 / 적자가 있는가')]


def test_매매계획_입력_작업의_실패는_바로_알린다():
    """일보(18:37~)는 토요일 매매계획(18:23)보다 늦다 — 계획의 입력이 깨진 것을 일보로 미루면 틀린 계획이 먼저 나간다."""
    import yaml
    for w in ('rs-refresh', 'weekly-accel'):
        jobs = yaml.safe_load((ROOT / f'.github/workflows/{w}.yml').read_text(encoding='utf-8'))['jobs']
        st = [s for j in jobs.values() for s in j['steps'] if 'notify_ci_failure' in str(s.get('run'))]
        assert st and all(s['env'].get('OPS_ALERT_NOW') == '1' for s in st), w


def test_정시_깨우기는_그날_보고가_없을_때만():
    """예약이 밤새 밀려 12-23 저녁 일보가 비었다 — 19시·일요일 09시에 한 번 깨우고, 이미 냈으면 조용히 끝난다."""
    import datetime as dt
    import ops_wake as W
    t = lambda *a: dt.datetime(2026, 12, *a)                   # noqa: E731
    old = {'daily': {'date': '2026-12-22'}, 'weekly': {'week': '2026-12-14'}}
    assert W.due(t(23, 19, 5), old) == 'daily'
    assert W.due(t(23, 19, 5), {}) == 'daily'
    assert W.due(t(23, 19, 5), {'daily': {'date': '2026-12-23'}}) is None
    assert W.due(t(23, 18, 50), old) is None and W.due(t(23, 19, 35), old) is None
    assert W.due(t(27, 9, 5), old) == 'weekly' and W.due(t(27, 19, 5), old) is None
    assert W.due(t(27, 9, 5), {'weekly': {'week': '2026-12-21'}}) is None


def test_차니_조치_행은_상태가_날짜여도_일보에_나온다():
    """12-23 실측 — 주문 봇 정지(차니 서버 명령 필요)가 상태 칸이 '12-24 …확인'이라 대표 확인에서 빠졌다."""
    md = '| O11 | **서버 주문 봇 정지** — 원인 | 차니(서버 명령) · Claude | 12-24 08:40 확인 |\n| O5 | 법률 검토 | 차니 | 2027-04 |'
    assert [(x['kind'], x['id']) for x in R.owner_items(__import__('datetime').date(2026, 12, 23), {}, md)] == [('조치', 'O11')]


def test_날짜별_기록은_날마다_남고_빠지면_지적한다():
    import datetime as dt
    rm = {'wbs': [dict(task='t', plain='쉬운 말', owner='차니', due='2027-01-10', status='대기'), dict(task='끝', owner='차니', due='2027-01-01', status='완료')]}
    rep = dict(date='2026-12-26', generated='2026-12-26 19:05', issues=[dict(level='중대', title='x'), dict(level='주의', title='y')])
    r = R.day_record(rep, rm, [dict(name='가', side='매수', why='w', sym='1', day='2026-12-26')])
    assert [x['t'] for x in r['left']] == ['쉬운 말'] and r['grave'] == ['x'] and r['minor'] == 1
    assert r['trades'] == [dict(name='가', side='매수')] and R.leaks(r) == []
    assert R.day_record(rep, rm, None)['trades'] is None
    log = '- 2026-12-22 · a\n- 2026-12-24 — b\n- 2026-12-26 · c\n'
    miss = lambda have: R.diary_missing(dt.date(2026, 12, 26), log, have)      # noqa: E731
    assert miss(set()) == [dt.date(2026, 12, 24)] and miss({'2026-12-24'}) == []   # 12-22 는 시작 전 · 26 은 아직 기다린다


def test_주간_수익률은_평가액_기록으로_잰다():
    """12-27 첫 주간 보고 — 이관 종목 매도가 음수 보유로 잡혀 −29.82% 가 나갔다."""
    import pandas as pd
    led = {'KR': {'nav_hist': [['2026-12-07', 1000], ['2026-12-21', 1050], ['2026-12-24', 1520]],
                  'deposits': [['2026-11-03', 300], ['2026-12-07', 700], ['2026-12-22', 550]]}}
    b = pd.Series([100.0, 110.0, 99.0], index=pd.to_datetime(['2026-12-07', '2026-12-21', '2026-12-24']))
    r = R.lab_perf(led, b)
    # 1.05 × 1520/(1050+550) = 0.9975 → −0.25% · 낙폭 0.95−1 = −5%
    assert (r['twr'], r['bench'], r['mdd'], r['points']) == (-0.25, -1.0, -5.0, 3)
    assert r['excess'] == 0.75


def test_산_기록_없는_매도는_계산을_멈춘다():
    import pandas as pd
    import pytest
    from live import perf as P
    ix = pd.to_datetime(['2026-12-07', '2026-12-08'])
    t = [dict(day='2026-12-07', sym='327260', side='SELL', qty=50, px=27450, fee=0)]
    with pytest.raises(ValueError):
        P.build([('2026-12-07', 100)], t, pd.DataFrame(index=ix), pd.Series([1.0, 1.0], index=ix))


def test_휴장일_주문_거절은_사고가_아니다():
    fri = dt.date(2026, 12, 25)
    now = dt.datetime(2026, 12, 25, 19, 5, tzinfo=dt.timezone(dt.timedelta(hours=9)))
    log = ('🔴 실전 주문 봇 2026-12-25 · 🇰🇷 · 정규장\n'
           '  🔵 매도 엑스게이트(356680) 4주 — 손절 ⛔ 실패 주문 SELL 356680 실패 HTTP 422 {"code":"order-hours-closed"}\n')
    srv = '점검 2026-12-25 19:00 KST\n토스: ✅ 연결'
    bits, iss = R.judge_bot(fri, log, {'KR': {}}, srv, {}, now, holiday=True)
    assert [x['key'] for x in iss] == ['bot:holiday'] and not any('접수' in b for b in bits)
    _, iss = R.judge_bot(fri, log, {'KR': {}}, srv, {}, now)
    assert [x['key'] for x in iss] == ['bot:stop']                # 거래일에 거절되면 그대로 중대


def test_마지막_거래일():
    days = [dt.date(2026, 12, 23), dt.date(2026, 12, 24)]
    assert R.last_session(dt.date(2026, 12, 24), days) == dt.date(2026, 12, 24)
    assert R.last_session(dt.date(2026, 12, 27), days + [dt.date(2026, 12, 25)]) == dt.date(2026, 12, 25)
