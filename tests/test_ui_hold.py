"""보유 기간별 수익률 지도 — 기본은 전체 표시, 지수 비교는 선택 사항(2026-12-28 차니)."""
import json
import re

import ui_exhaustive as U
import ui_hold as H

D = json.load(open(H.PATH, encoding='utf-8'))


def test_두_시장_팩터_22개와_여덟_기간이_모두_있다():
    for m in ('KR', 'US'):
        assert len(D[m]['f']) == 22 and len(D[m]['avg']) == len(D[m]['idx']) == len(D['weeks']) == 8
        assert all(U._fname(f) != f for f in D[m]['f'] if f not in ('per', 'psr', 'pbr', 'roe', 'rs'))
    assert set(D['weeks']) == set(H.SPAN)


def test_모든_구간이_보이거나_빠진_이유가_있다():
    """PER 0~5 다음 줄이 바로 100 이상이라 사이 구간이 없는 것처럼 보였다."""
    for m, p in (('KR', 'p3'), ('US', 'p4')):
        R = H.rows(U, m, D[m])
        for f in D[m]['f']:
            r = [x for x in R if x[0] == U._fname(f)]
            lab = list(U._band_labels(f, plan=p).values())
            assert sum(x[2] < 2 for x in r) == len(D[m]['f'][f])
            assert (len(r) == len(lab)) or any(x[2] == 2 for x in r), (m, f)
    k = [x[1] for x in H.rows(U, 'KR', D['KR']) if x[0] == 'PER']
    assert k[:3] == ['적자', '0~5', '5~10'] and k[-2:] == ['60~100', '100 이상']


def test_동일가중과_시총_비중을_바꿔_볼_수_있다():
    for m in ('KR', 'US'):
        g = D[m]['f']['pbr']['1' if m == 'KR' else '21']
        assert len(g) == 12 and g[0] != g[2] and len(g[2]) == 8
        assert abs(D[m]['avg_w'][6] - D[m]['idx'][6]) < 1.5      # 전 종목을 시총 비중으로 사면 지수와 비슷해야 한다
    assert 'm:0,w:0' in H.JS and [x in H.HTML for x in ('동일가중', '시총 비중')] == [True, True]


def test_수익률과_MDD를_바꿔_볼_수_있다():
    for m in ('KR', 'US'):
        for f, bins in D[m]['f'].items():
            for g in bins.values():
                assert len(g) == 12
                for v in (g[3], g[5], g[9], g[11]):                        # 낙폭은 0 이하이고 오래 들수록 깊어진다
                    x = [a for a in v if a is not None]
                    assert max(x) <= 0 and x[-1] < x[0], (m, f)
        assert max(D[m]['idx_mdd']) < 0
    assert 'd:0' in H.JS and '>MDD</button>' in H.HTML


def test_평균과_중앙값을_바꿔_볼_수_있다():
    k = D['KR']
    assert k['idx'][6] > k['idx_med'][0][6] + 3                  # 코스피 1년: 평균이 중앙값보다 크게 높다
    assert 'a:0' in H.JS and '>중앙값</button>' in H.HTML


def test_강조와_부호는_기본이_아니다():
    assert 'beat:false' in H.JS and 'checked' not in H.HTML
    assert '>${Math.abs(v).toFixed(1)}</button>' in H.JS          # 칸에는 숫자만
    assert re.findall(r'</i>(.)', H.HTML) == ['+', '−']


def test_비용은_왕복이고_화면에_적힌다():
    assert H.COST == {'KR': 1.0, 'US': .6}                    # 편도 0.5% · 0.3%
    p = H.payload(U, ['KR', 'US'], D)
    assert [m['cost'] for m in p['m']] == [1.0, .6] and [len(H.payload(U, [m], D)['m']) for m in ('KR', 'US')] == [1, 1]


def test_펀더멘털_밸류에이션_기술적_지표로_묶는다():
    for m in ('KR', 'US'):
        g = [H.group(f) for f in D[m]['f']]
        assert [g.count(x) for x in H.GROUP] == [8, 3, 11]
        R = [H.payload(U, [m], D)['m'][0]['group'][x[0]] for x in H.rows(U, m, D[m])]
        assert R == sorted(R, key=[*H.GROUP, '신호'].index)          # 묶음이 섞이지 않는다


def test_MDD는_매일_종가로_재서_한_주도_0이_아니다():
    """주 첫 거래일 시가만 보면 1주 보유는 산 날과 판 날 두 점뿐이라 중앙값이 0 이었다(2026-12-29 차니)."""
    for m in ('KR', 'US'):
        assert max(D[m]['med'][2][0], D[m]['med'][3][0], D[m]['idx_med'][1][0]) < -.5
        assert all(g[k][0] < -.1 for b in D[m]['f'].values() for g in b.values() for k in (3, 5, 9, 11) if g[k][0] is not None)


def test_이분법_신호도_해당과_해당_안_함으로_나온다():
    """52주 신고가를 골라도 보유 기간별 수익률이 없었다(2026-12-29 차니)."""
    for m in ('KR', 'US'):
        assert set(D[m]['s']) == set(U.SIG)
        R = [r for r in H.rows(U, m, D[m]) if r[0] in U.SIG.values()]
        assert [r[1] for r in R] == list(H.YN) * len(U.SIG) and all(len(r) == 15 and None not in r[3] for r in R)
        for g in D[m]['s'].values():                              # 비교 지수는 전체와 거의 같다(해당 종목이 0개인 주만 빠진다)
            assert all(abs(x - y) < .5 for b in '01' for x, y in zip(g[b][1], D[m]['idx'])) and all(max(g[b][k]) <= 0 for b in '01' for k in (3, 5, 9, 11))


def test_고른_팩터와_신호만_표에_남는다():
    p = H.payload(U, ['KR', 'US'], D, ['pbr', '52주신고가'])
    assert [{r[0] for r in x['rows']} for x in p['m']] == [{'PBR', '52주 신고가'}] * 2 and p['one'] and p['open'] == ['PBR']
    p = H.payload(U, ['KR'], D, ['거래량 1.5배'])
    assert [r[:2] for r in p['m'][0]['rows']] == [['거래량 1.5배', '해당'], ['거래량 1.5배', '해당 안 함']] and p['open'] == []
    assert not H.payload(U, ['KR'], D)['one']
