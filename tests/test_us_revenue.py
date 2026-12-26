"""미국 매출 고르기 (2026-12-24) — 일부 매출을 총매출로 쓰던 오류가 다시 생기지 않게. 숫자는 SEC 공시 원문($M)."""
import os
import sqlite3
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
import edgar_client as E  # noqa: E402
import leaders_build as B  # noqa: E402
import sec_fsds as F  # noqa: E402
import us_revenue as U  # noqa: E402

T, P, K = U.TOTAL, U.PART, U.BANK
GROSS = 'RevenueFromContractWithCustomerIncludingAssessedTax'


def test_총매출이_고객계약_매출을_이긴다():
    assert U.choose({P: 41, T: 1008}) == T                    # 크라운캐슬 2026Q2
    assert U.choose({P: 43762, T: 48026}) == T                # GM — 금융 매출 포함
    assert U.choose({T: 568.3, GROSS: 607.8}) == T            # 보스턴비어 — 주세 포함이 아니라 순매출
    assert U.choose({P: 3407, T: 1967}) == T                  # 에너지 회사 헤지 손실은 총매출이 작아도 정상


def test_총매출_이름이_일부에_붙은_경우와_은행():
    assert U.choose({P: 100, T: 10}) == P
    assert U.choose({P: 13.6, K: 237.9}, F.REV) == K          # 은행 수수료만 잡히던 MCHB
    assert U.choose({P: 100, K: 5}, F.REV) == P
    assert U.choose({P: 0.7}) == P and U.choose({}) is None   # 매출이 원래 작은 회사(IE)는 그대로


def test_4분기는_같은_항목끼리_빼고_음수는_비운다():
    assert U.q4_value(1110, [300, 300, 233], [1, 2, 3]) == 277
    assert U.q4_value(100, [300, 300, 233], []) is None       # 매각 뒤 다시 적은 연간
    assert U.q4_value(4000, [], [40, 41, 41]) is None         # 항목이 섞임
    assert U.q4_value(410, [], [100, 100, 100]) == 110


FILED = {'20250331': '20250424', '20250630': '20250724', '20250930': '20251023'}
DATES = ['20250331', '20250630', '20250930', '20251231']


def _long():
    r = []
    for d, p, t in zip(DATES, [49, 60, 60, 222], [1061, 1060, 1072, 4264]):
        q, filed = (4, '20260220') if d == '20251231' else (1, FILED[d])
        r += [('1', d, q, tag, float(v), filed) for tag, v in ((P, p), (T, t))]
        r.append(('1', d, q, 'CostsAndExpenses', 500.0 * q, filed))
    return pd.DataFrame(r, columns=['cik', 'ddate', 'qtrs', 'tag', 'value', 'filed'])


def test_SEC_일괄_원천():
    s = F.standard(_long())
    assert s.revenue.tolist() == [1061, 1060, 1072, 4264 - 1061 - 1060 - 1072]
    assert (s.opinc.dropna() > 0).all() and s.opinc.notna().sum() == 3, '일부 매출에서 총비용을 빼 가짜 적자가 나던 것'


def test_나중에_고쳐_적은_총매출은_그때_알던_값이_아니다():
    d = _long()
    d.loc[(d.tag == T) & (d.ddate == '20250331'), 'filed'] = '20260501'
    assert F.standard(d).revenue.iloc[0] == 49


def _facts():
    def u(rows):
        return {'units': {'USD': [dict(start=s, end=e, val=v, filed=f, form=k) for s, e, v, f, k in rows]}}
    q = [('2025-01-01', '2025-03-31', '2025-04-24', '10-Q'), ('2025-04-01', '2025-06-30', '2025-07-24', '10-Q'),
         ('2025-07-01', '2025-09-30', '2025-10-23', '10-Q'), ('2025-01-01', '2025-12-31', '2026-02-20', '10-K')]
    mk = lambda vs: u([(s, e, v, f, k) for (s, e, f, k), v in zip(q, vs)])
    return {'facts': {'us-gaap': {P: mk([49, 60, 60, 222]), T: mk([1061, 1060, 1072, 4264])}}}


def test_회사별_원천과_화면도_같은_값():
    assert [v for _, (v, _f) in sorted(B.rev_series(_facts()).items())] == [1061, 1060, 1072, 1071]
    g = _facts()['facts']['us-gaap']
    assert U.merge({t: E._series(g.get(t), 'annual') for t in E._REV}, E._REV) == {'2025': 4264}


def test_4분기를_못_구하면_줄은_남기고_빈칸():
    f = _facts()
    f['facts']['us-gaap'][T]['units']['USD'][3]['val'] = 300
    assert B.rev_series(f)['2025-12-31'][0] is None, '줄이 빠지면 전년 같은 분기 비교가 한 칸 밀린다'


def test_과거_행을_고치고_다른_칸은_그대로(tmp_path, monkeypatch):
    monkeypatch.setattr(B, 'CACHE', str(tmp_path))
    pe = [str(d.date()) for d in pd.date_range('2024-03-31', periods=8, freq='QE')]
    pd.DataFrame(dict(period_end=pe, filed_at=pe, revenue=[1000.0] * 4 + [1100.0] * 4, gross=None,
                      opinc=200.0, netinc=100.0)).to_csv(tmp_path / 'fq_CCI.csv', index=False)
    c = sqlite3.connect(':memory:')
    c.executescript(open(os.path.join(ROOT, 'leaders_schema.sql'), encoding='utf-8').read())
    ins = 'INSERT INTO factor_weekly (as_of,sym,factor_ver,close,marcap,net_income,period_end,revenue) VALUES (?,?,?,?,?,?,?,?)'
    c.executemany(ins, [('2026-01-05', 'CCI', 'v1', 90, 42000, 77, pe[7], 41), ('2025-10-06', 'CCI', 'v1', 90, 42000, 77, pe[6], 41),
                        ('2026-01-05', 'ETC', 'v1', 5, 100, 1, pe[7], 9)])
    assert B.fix_revenue(c, 'v1') == (1, 2)
    r = c.execute("SELECT revenue, rev_yoy, psr, net_income, marcap, close FROM factor_weekly WHERE sym='CCI' AND as_of='2026-01-05'").fetchone()
    assert r[0] == 1100 and round(r[1], 6) == 10 and round(r[2], 4) == round(42000 / 4400, 4) and r[3:] == (77, 42000, 90)
    assert c.execute("SELECT revenue FROM factor_weekly WHERE sym='ETC'").fetchone()[0] == 9
    assert B.fix_revenue(c, 'v1') == (0, 0), '두 번 돌려도 같다'


def test_부문_주석의_총매출은_매출이_아니다():
    """RSG 2026Q3 — 손익계산서 45.59억, 부문 주석(내부거래 제거 전) 52.05억. 주석을 읽으면 전년비가 +8% 대신 +24% 가 된다."""
    f = _facts()
    f['cik'] = 1060391
    assert [v for _, (v, _f) in sorted(B.rev_series(f).items())] == [49, 60, 60, 222 - 49 - 60 - 60]
    assert T not in U.tags_for('0001060391') and T in U.tags_for('0001051470') and T in U.tags_for(None)


def test_화면_재무표도_같은_회사를_뺀다(monkeypatch):
    monkeypatch.setattr(E, 'cik_map', lambda *a, **k: {'RSG': '0001060391', 'CCI': '0001051470'})
    monkeypatch.setattr(E, '_companyfacts', lambda cik: _facts())
    assert E.statements('RSG', 'annual', 1)[0]['revenue'] == 222
    assert E.statements('CCI', 'annual', 1)[0]['revenue'] == 4264


def test_정답_점검은_두_방향을_다_잡는다():
    import known_answers as KA
    ok = {k: float(v) for k, v in KA.US_REV_2025.items()}
    assert KA.judge_us_rev(ok)[0]
    assert not KA.judge_us_rev({**ok, 'CCI': 222.0})[0], '일부 매출을 집은 경우'
    assert not KA.judge_us_rev({**ok, 'RSG': 19027.0})[0], '부문 주석을 집은 경우'
    assert '확인 불가' in KA.judge_us_rev({k: None for k in ok})[1]
