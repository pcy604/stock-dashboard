"""지표별 눈금(2026-12-21 차니 확정) — GRID.

왜 이 테스트가 있나: 눈금은 측정을 시작하면 바꿀 수 없다(바꾸면 처음부터 다시 재야 한다).
누가 몰래 칸 수를 바꾸면 여기서 깨져야 한다.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import research.exhaustive_search as E  # noqa: E402

#   차니가 확정한 칸 수. 바꾸려면 PLAN_VER·GRID_VER 를 같이 올리고 이 표도 같이 고쳐라.
WANT = {'per': 22, 'psr': 14, 'pbr': 22, 'opm': 21, 'roe': 12, 'rsi:14': 10, 'rs': 10}
TOTAL = 261


def test_grid_cell_counts_are_what_chani_decided():
    for f, n in WANT.items():
        assert len(E.bins_of(f)) == n, f'{f} 눈금이 {len(E.bins_of(f))}칸 (확정 {n}칸)'
    #   나머지는 전부 10분위
    for _g, f in E.FIELDS:
        if f not in WANT:
            assert E.bins_of(f) == E.P10, f'{f} 는 10분위여야 한다'
    assert sum(len(E.bins_of(f)) for _g, f in E.FIELDS) == TOTAL


def test_absolute_bins_do_not_overlap_at_the_boundary():
    """엔진의 `between` 은 양끝을 둘 다 포함한다 — 그래서 절대 칸은 [lo, hi) 로 쓴다.

    0~5 와 5~10 에 '정확히 5' 가 둘 다 들어가면 칸이 겹치고 점유율이 두 번 세어진다.
    """
    for f in ('per', 'psr', 'pbr', 'opm', 'roe', 'rsi:14', 'rs'):
        abs_bins = [b for b in E.bins_of(f) if b[0] == 'abs']
        for b in abs_bins:
            cs = E._cond_of(f, E.bins_of(f).index(b), 'p3')
            ops = [c['op'] for c in cs]
            assert '<=' not in ops, f'{f} {b} 가 <= 를 쓴다 — 경계가 겹친다'
            assert 'between' not in ops, f'{f} {b} 가 between 을 쓴다 — 양끝이 다 포함된다'
            if b[1] is not None:
                assert {'field': f, 'op': '>=', 'value': float(b[1])} in cs
            if b[2] is not None:
                assert {'field': f, 'op': '<', 'value': float(b[2])} in cs


def test_loss_bins_use_the_flag_not_a_negative_per():
    """적자·자본잠식은 플래그 열로 건다.

    per 를 음수로 만들면 per 로 순위를 매기는 코드가 적자를 '가장 싼 종목'으로 읽는다
    (차니: "PER 이 음수인 기업을 저PER 그룹에 포함하지 마라").
    """
    assert E._cond_of('per', 0, 'p3') == [{'field': 'ni_neg', 'op': '==', 'value': 1}]
    assert E._cond_of('pbr', 0, 'p3') == [{'field': 'eq_neg', 'op': '==', 'value': 1}]
    #   per 칸 어디에도 음수 경계가 없어야 한다
    for i in range(len(E.bins_of('per'))):
        for c in E._cond_of('per', i, 'p3'):
            if c['field'] == 'per':
                assert float(c['value']) >= 0, f'per:{i} 에 음수 경계가 있다'


def test_the_plan_decides_the_grid_so_the_archive_stays_readable():
    """⚠️ p2 의 `per:3` 은 5분위 중 4번째, p3 의 `per:3` 은 절대값 10~15 다.

    보관본(archive_p2)에 p3 눈금을 씌우면 없는 성적을 지어내게 된다.
    """
    assert len(E.bins_of('per', 'p2')) == E.NB == 5
    assert E.bins_of('per', 'p2') == [('pct', lo, hi) for lo, hi in E.PCT_BINS]
    assert E.bin_range('per', 3, 'p2') == '60~80%'
    assert E.bin_range('per', 3, 'p3') == '10~15'
    #   보관본 칸은 전부 분위다 — 절대값 조건이 섞이면 안 된다
    for i in range(5):
        assert E._cond_of('per', i, 'p2')[0]['op'] == 'pct_between'


def test_uid_round_trip_through_meta_and_spec():
    """uid → 뜻 → 조건. 명세를 저장하지 않으므로 이 왕복이 깨지면 장부를 못 읽는다."""
    m = E._uid_meta('p3|1b|KR|per:3')
    assert m['tag'] == '1b' and m['팩터'] == ['per'] and m['조건'] == [3]
    assert m['눈금'] == 'abs' and m['하한'] == 0 + 10 and m['상한'] == 15
    assert m['구간수'] == 22 and m['이름'] == 'per 10~15'
    #   플래그 칸은 하한·상한이 없다('0~0' 으로 적으면 거짓이다)
    m0 = E._uid_meta('p3|1b|KR|per:0')
    assert m0['플래그'] == 'ni_neg' and m0['하한'] is None and m0['상한'] is None
    #   팩터 키에 ':' 가 들어가도 쪼개진다(rpartition)
    assert E._uid_meta('p3|1b|KR|rsi:14:5')['팩터'] == ['rsi:14']
    assert E._uid_meta('p3|1b|KR|rsi:14:5')['이름'] == 'rsi:14 50~60'
    #   2팩터는 각자 자기 눈금
    m2 = E._uid_meta('p3|2a|US|per:3+psr:4')
    assert m2['이름'] == 'per 10~15+psr 2~4'


def test_plan_size_is_what_we_budgeted():
    """계획표 크기 — 측정 일수를 여기서 계산한다. 늘면 알아야 한다."""
    s1 = E._s1_uids('KR')
    assert sum(1 for u in s1 if '|1b|' in u) == TOTAL
    assert sum(1 for u in s1 if '|1c|' in u) == len(E.PCT_CUTS) * 2 * len(E.FIELDS) == 396
    #   2a = 전 쌍 × 각자의 칸 수. (Σn)² − Σn² 을 2로 나눈 것과 같아야 한다.
    n = [len(E.bins_of(f)) for _g, f in E.FIELDS]
    assert len(E._s2_pair_uids('KR')) == (sum(n) ** 2 - sum(x * x for x in n)) // 2 == 32336


def test_one_sided_cuts_stay_percentile():
    """1c 는 그대로 백분위다 — 절대 눈금과 백분위를 같은 판에서 둘 다 본다."""
    c = E._cond_of('per', 'pct<=0.3', 'p3')
    assert c == [{'field': 'per', 'op': 'pct<=', 'value': 0.3}]


def test_grid_share_skips_percentile_bins_and_measures_absolute_ones():
    """점유율은 절대값·플래그 칸만 잰다(분위 칸은 정의상 일정하다 — 그게 분위를 쓰는 이유다)."""
    import numpy as np
    import pandas as pd

    class P:                      # 아주 작은 가짜 패널
        dates = pd.DatetimeIndex(['2024-01-05', '2024-01-12', '2025-01-03'])
        syms = pd.Index(['A', 'B'])

        def get(self, k):
            if k == 'per':
                return pd.DataFrame([[3.0, 12.0], [3.0, 12.0], [40.0, np.nan]],
                                    index=self.dates, columns=self.syms)
            raise KeyError(k)

    num, den = E._bin_mask(P(), 'per', ('pct', 0.0, 0.2))
    assert num is None and den is not None          # 분위 칸은 재지 않는다
    num, den = E._bin_mask(P(), 'per', ('abs', 0, 5))
    assert num.sum().sum() == 2 and den.sum().sum() == 5
    #   패널에 없는 열(옛 판의 ni_neg)은 조용히 건너뛴다 — 터지지 않는다
    assert E._bin_mask(P(), 'per', ('flag', 'ni_neg')) == (None, None)


def test_플래그_열이_없으면_그_칸은_재지_않는다():
    """`ni_neg` 가 패널에 없으면 '적자' 칸은 **0 이 아니라 미측정**이어야 한다.

    2026-12-21 실측: 패널에 열이 없으면 조건이 아무 종목도 맞히지 못해
    CAGR 0.0 · 매도 없음으로 **조용히 기록**됐다. 그건 성적이 아니다.
    """
    import pandas as pd

    # 플래그를 쓰는 칸 / 안 쓰는 칸
    assert E._uid_flags('p3|1b|KR|per:0') == {'ni_neg'}
    assert E._uid_flags('p3|1b|KR|pbr:0') == {'eq_neg'}
    assert E._uid_flags('p3|1b|KR|per:3') == set()
    assert E._uid_flags('p3|2a|KR|per:0+psr:4') == {'ni_neg'}
    # 옛 판(p2)은 전부 분위라 플래그가 없다
    assert E._uid_flags('p2|1b|KR|per:0') == set()

    class _P:
        def __init__(self, cols):
            self._c = cols

        def get(self, f):
            if f not in self._c:
                raise KeyError(f'모르는 필드: {f}')
            return self._c[f]

    idx = pd.date_range('2020-01-03', periods=3, freq='W-FRI')
    full = pd.DataFrame(1.0, index=idx, columns=['A', 'B'])
    empty = pd.DataFrame(float('nan'), index=idx, columns=['A', 'B'])

    assert E.missing_flags(_P({})) == {'ni_neg', 'eq_neg'}                 # 열 자체가 없다
    assert E.missing_flags(_P({'ni_neg': empty, 'eq_neg': empty})) == {'ni_neg', 'eq_neg'}   # 통째로 빈칸
    assert E.missing_flags(_P({'ni_neg': full, 'eq_neg': empty})) == {'eq_neg'}
    assert E.missing_flags(_P({'ni_neg': full, 'eq_neg': full})) == set()

    # 측정 루프가 실제로 그 칸을 건너뛰는지 — 소스로 확인(엔진 전체를 돌릴 수 없어서)
    src = open(os.path.join(E.BASE if hasattr(E, 'BASE') else '.',
                            'research/exhaustive_search.py'), encoding='utf-8').read() \
        if os.path.exists('research/exhaustive_search.py') else open(E.__file__, encoding='utf-8').read()
    assert '_noflag = missing_flags(P, mk)' in src
    assert 'if _noflag and (_uid_flags(uid) & _noflag):' in src
    # done 에 넣지도, left 를 줄이지도 않고 continue 한다
    i = src.index('if _noflag and (_uid_flags(uid) & _noflag):')
    tail = src[i:i + 300]
    assert 'continue' in tail and 'left' not in tail.split('continue')[0]


def test_점유율은_백테스트하는_구간만_잰다():
    """`grid_share` 가 패널 전체를 재면 **한 번도 백테스트하지 않는 해**가 진폭을 부풀린다.

    2026-12-21 실측: KR pbr 0~0.5 의 진폭이 패널 전체(2002~)로는 44.26%p 였는데
    41~50% 는 전부 2002~2004 였다.

    ⚠️ 2026-12-22 정정 — 여기서 '2017-06-01' 을 측정 시작으로 못 박았던 건 틀렸다.
       그건 **장부가 없을 때의 폴백**이고, 실제 시작은 `UQ.fin_start` 다(KR 2004-08-16).
       그래서 이 검사는 '폴백보다 늦다'가 아니라 **'패널 맨 앞이 아니다'** 를 본다.
    없는 위험을 적지 않는다.
    """
    import pandas as pd

    assert E.bt_start('KR') >= '2004-01-01', '측정 시작이 패널 맨 앞(2002)으로 새고 있다'
    assert E.bt_start('US') >= '2014-03-01'

    class _P:
        def __init__(self, df):
            self.df = df
            self.dates = df.index

        def get(self, f):
            if f != 'pbr':
                raise KeyError(f)
            return self.df

    #   2010 년엔 전부 1 미만, 2020 년엔 전부 5 — 구간을 안 자르면 진폭 100%p 가 나온다
    idx = pd.to_datetime(['2010-01-08', '2010-01-15', '2020-01-10', '2020-01-17'])
    df = pd.DataFrame([[0.4, 0.4], [0.4, 0.4], [5.0, 5.0], [5.0, 5.0]],
                      index=idx, columns=['A', 'B'])
    sh = E.grid_share({'US': _P(df)})['US']['pbr']
    assert sh['시작'] == E.bt_start('US')
    b0 = next(b for b in sh['bins'] if b['i'] == 1)          # 0~0.5 칸
    assert set(b0['연도별']) == {2020}, b0['연도별']          # 2010 은 구간 밖이라 빠진다
    assert b0['진폭'] == 0.0


def test_옆_칸은_담는데_이_칸만_비면_못_쓰는_것으로_센다():
    """기준은 **절대치가 아니라 옆 지표와의 비교**다 (2026-12-22, 같은 날 두 번 정정).

    처음엔 '시작 1년 20% 미만이면 보류'로 했다가 틀린 걸 실측으로 알았다 —
      KR 시작 1년(2004-08): per 1.97% · psr 2.84% · roe 0.00% · **ni_neg 2.15%**
      US 시작 1년(2014-03): per 34.20% · psr 43.35% · roe 41.75% · **ni_neg 0.00%**
    KR 은 재무 열이 다 같이 얇다 — ni_neg 는 오히려 per 보다 낫다. 그런 판에서 적자 칸만
    막으면 같은 자료로 재는 per 칸에는 안 쓰는 잣대를 적자 칸에만 들이대는 셈이다.
    물음은 '옆 칸들은 담는데 이 칸만 비는가'여야 한다.
    """
    import pandas as pd

    st = pd.Timestamp(E.bt_start('US'))
    idx = pd.date_range(st, periods=260, freq='W-FRI')

    class _P:
        def __init__(self, **cols):
            self.cols = cols

        def get(self, f):
            if f not in self.cols:
                raise KeyError(f)
            return self.cols[f]

    full = pd.DataFrame(1.0, index=idx, columns=['A', 'B'])
    late = pd.DataFrame(float('nan'), index=idx, columns=['A', 'B'])
    late.iloc[160:] = 1.0                       # 3년 뒤부터만 값이 있다
    thin = pd.DataFrame(float('nan'), index=idx, columns=['A', 'B'])
    thin.iloc[:, 0] = 1.0                       # 한 종목만 — 얇지만 시작부터 있다

    #   ① 옆 지표(per·pbr)엔 값이 있는데 플래그만 늦게 시작 → 보류
    assert E.missing_flags(_P(ni_neg=late, eq_neg=late, per=full, pbr=full), 'US') == {'ni_neg', 'eq_neg'}

    #   ② 플래그도 옆 지표도 똑같이 얇다 → 판 전체의 한계지 이 칸 탓이 아니다 → 잰다
    assert E.missing_flags(_P(ni_neg=thin, eq_neg=thin, per=thin, pbr=thin), 'US') == set()

    #   ③ 옆 지표가 통째로 비면 비교 자체가 뜻이 없다 → 막지 않는다
    assert E.missing_flags(_P(ni_neg=thin, eq_neg=thin, per=late.iloc[:0], pbr=full), 'US') == set()

    #   ④ 플래그가 통째로 비면 옆과 무관하게 못 쓴다
    empty = pd.DataFrame(float('nan'), index=idx, columns=['A', 'B'])
    assert 'ni_neg' in E.missing_flags(_P(ni_neg=empty, eq_neg=full, per=full, pbr=full), 'US')


def test_점유율은_장부가_고정된_뒤에_잰다():
    """시작일이 장부에서 온다 (2026-12-22 — KR 2004-08-16, 폴백 2017-06-01 이 아니다).

    `ensure_grid_share` 를 `ensure_manifest` 보다 먼저 부르면 폴백 구간으로 재고,
    표에는 '백테스트 구간만' 이라고 적힌다. 지문에 시작일을 넣어 바뀌면 다시 재게 했다.
    """
    import inspect
    src = inspect.getsource(E.run)
    i_man, i_shr = src.index('ensure_manifest('), src.index('ensure_grid_share(')
    assert i_man < i_shr, 'ensure_grid_share 가 ensure_manifest 보다 먼저 불린다'
    assert "fp['_시작']" in inspect.getsource(E.ensure_grid_share), '지문에 시작일이 없다'


def test_계획표_짜기가_칸_수에_비례한다():
    """O(n²) 가 되면 2단계에서 36분이 날아간다 (2026-12-22 — run 38 이 그렇게 US 를 통째로 날렸다).

    보류 집합은 계획표당 **한 번** 구해야 한다. 내포 안에서 부르면 원소마다 돌아
    32,336칸 × 32,336칸 스캔 = 10억 번이 된다.
    """
    import inspect
    import time
    code = '\n'.join(ln for ln in inspect.getsource(E.plan).splitlines()
                     if not ln.strip().startswith('#'))      # 경고 주석에 그 문구가 들어 있다
    assert 'if u not in deferred_uids(' not in code, 'deferred_uids 를 내포 안에서 부른다 (O(n²))'

    class _S:
        def get(self, c):
            return None                      # 플래그가 없다 → 보류 집합이 비지 않는다

    done = {u: 1 for u in E._s1_uids('KR')}
    done[f'{E.plan_ver("KR")}|0|KR|base'] = 1
    t = time.time()
    left = E.plan('KR', _S(), done)
    dt = time.time() - t
    assert len(left) > 30000, f'2단계가 열리지 않았다({len(left)}칸)'
    assert dt < 10, f'2단계 계획표 짜기에 {dt:.1f}초 — 칸 수에 비례하지 않는다'
