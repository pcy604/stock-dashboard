"""종목 발굴 표 표준 — 공통 열 사전 + 공통 지표 (2026-10-26).

문제(2026-10-26 전수조사): 표 28개가 각자 열을 골라 같은 뜻이 다른 이름·다른 정의로 나왔다.
  · RS 가 세 가지 뜻(가중 백분위 · 12개월 백분위 · 시장 대비 배수) — 교집합은 백테스트와 다른 공식
  · 매출%/매출YoY(%)/매출성장%, 고점대비%/고점대비(%) … 같은 종목이 탭마다 다른 숫자
  · PER 이 어떤 탭엔 있고 어떤 탭엔 없음
해법: **종목 목록 표는 전부 같은 뼈대**를 쓴다.

  [고정 좌측] No. · 종목 · 코드 · (시장) · 시총 · 업종
  [공통]      RS · 1개월(%) · 52주고점대비(%) · 매출YoY(%) · 영업익YoY(%) · PER(배)
  [목록 고유] 이 목록이 왜 이 종목을 골랐는지 — 맨 오른쪽, 최대 5열

공통 열은 여기 한 곳에서만 계산한다. 탭은 `frame(rows, specific=[...])` 로 감싸기만 한다.

2026-12-06 차니 — **고유 열을 가운데에서 맨 오른쪽으로 옮겼다.** 그 전에는 목록마다 고유 열 수가
달라(2~5개) 공통 블록이 시작하는 자리가 목록마다 어긋났다. 7개 목록을 나란히 놓으면 'RS 가 어디
있는지'를 매번 다시 찾아야 했다(실화면). 이제 **왼쪽 11열은 어느 목록에서나 같은 자리**이고,
목록마다 다른 것은 오른쪽 꼬리뿐이다. 그 꼬리는 화면에서 머리글이 옅은 파랑으로 구분된다
(table_ui.render_grid 의 spec 인자).

RS 정의 — 백테스트(research/rs_accel_bt.rs_rank)와 같은 IBD 식 가중:
  0.4 × 3개월 + 0.2 × 6개월 + 0.2 × 9개월 + 0.2 × 12개월 수익률 → **그 시장 안** 백분위(0~99).
  144조합 강건성(robust_rs.json) 중앙 CAGR: 가중 17.9% · 12-1개월 16.8% · 13주 12.8% → 가중을 표준으로.
"""
from __future__ import annotations

import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))

# ── 열 사전: 이름(단위) · 정의 · 출처 — 화면의 help 와 테스트가 이걸 쓴다 ──────────────
COLS = {
    '종목': ('', '종목명', 'KRX 상장목록 · SEC'),
    '코드': ('', '한국 6자리 · 미국 티커. 누르면 🔍 종목 분석', ''),
    '시장': ('', 'KR / US (시장 선택이 전체일 때만)', ''),
    '시총': ('억원 · $B', '한국 = 억원, 미국 = $B. 섞인 표는 머리행에 두 단위', 'returns.json'),
    '업종': ('', '한국 표준산업분류 · 미국 SEC SIC', 'sectors.json · us_domicile.csv'),
    'RS': ('백분위', '0.4×3개월+0.2×6개월+0.2×9개월+0.2×12개월 수익률의 그 시장 안 백분위(99=최상위) — 백테스트와 같은 식',
           'returns.json'),
    '1개월(%)': ('%', '최근 21거래일 주가 수익률', 'returns.json'),
    '52주고점대비(%)': ('%', '현재가 ÷ 52주 최고가(장중 고가 포함) − 1 (0 = 신고가)', 'perf_latest.json'),
    '매출YoY(%)': ('%', '최근 분기 매출 ÷ 전년 같은 분기 − 1 (전년이 0 이하면 -)', 'fund_snapshot.json'),
    '영업익YoY(%)': ('%', '최근 분기 영업이익 ÷ 전년 같은 분기 − 1 (전년이 적자면 - · 흑자전환은 흑자전환 탭)',
                    'fund_snapshot.json'),
    'PER(배)': ('배', '지금 시총 ÷ 최근 4분기 순이익 합(TTM). 적자면 -', 'fund_snapshot.json · returns.json'),
}
LEFT = ['종목', '코드', '시장', '시총', '업종']
COMMON = ['RS', '1개월(%)', '52주고점대비(%)', '매출YoY(%)', '영업익YoY(%)', 'PER(배)']
MAX_SPECIFIC = 5
SECTOR_MAX = 14            # 한국 업종명은 40자가 넘는 것도 있다 — 칸을 먹지 않게 자른다


def _j(path):
    try:
        with open(os.path.join(ROOT, path), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def rs_scores(ret: pd.DataFrame) -> tuple[pd.Series, bool]:
    """sym 인덱스 · ret_3m/6m/9m/12m 열 → (RS 백분위, 정식 여부).
    9개월 수익률이 아직 없는 옛 returns.json 이면 3·6·12개월로 근사하고 False 를 돌려준다(화면에 표시)."""
    need = ['ret_3m', 'ret_6m', 'ret_12m']
    ok = ret[need].notna().all(axis=1)
    exact = 'ret_9m' in ret and ret['ret_9m'].notna().mean() > 0.5
    if exact:
        ok &= ret['ret_9m'].notna()
        s = 0.4 * ret.ret_3m + 0.2 * ret.ret_6m + 0.2 * ret.ret_9m + 0.2 * ret.ret_12m
    else:
        s = 0.4 * ret.ret_3m + 0.3 * ret.ret_6m + 0.3 * ret.ret_12m
    s = s.where(ok)
    rs = (s.groupby(ret.market).rank(pct=True) * 99).round(0)
    return rs, exact


def _sector_map():
    out = {}
    out.update(_j('data/sectors.json'))
    try:
        d = pd.read_csv(os.path.join(ROOT, 'data', 'us_domicile.csv'), usecols=['sym', 'sic_desc'])
        out.update({str(a): b for a, b in zip(d.sym, d.sic_desc) if isinstance(b, str)})
    except Exception:
        pass
    return out


def build(usdkrw: float) -> tuple[pd.DataFrame, dict]:
    """공통 지표 표(index=코드) 와 메타(기준일·RS 정식 여부)."""
    rj = _j('results/returns.json')
    ret = pd.DataFrame(rj.get('stocks') or [])
    if ret.empty:
        return pd.DataFrame(), {}
    ret['sym'] = ret.sym.astype(str)
    ret = ret.drop_duplicates('sym').set_index('sym')
    rs, exact = rs_scores(ret)
    out = pd.DataFrame(index=ret.index)
    out['종목'] = ret['name']
    out['시장'] = ret['market']
    mc = pd.to_numeric(ret['marcap'], errors='coerce')
    out['_mc_usd'] = mc.where(ret.market == 'US', mc / usdkrw)
    out['_mc_local'] = mc
    out['RS'] = rs
    out['1개월(%)'] = ret.get('ret_1m')

    pj = _j('results/perf_latest.json')
    perf = {str(r['sym']): r for r in (pj.get('stocks') or [])}
    # 2026-11-01: 옛 산출물은 직전 52주 고가로 재서 신고가 종목이 + 로 나왔다 — 정의상 0 이하(다음 갱신부터 원천 수정)
    out['52주고점대비(%)'] = [(lambda v: min(0.0, v) if isinstance(v, (int, float)) else v)((perf.get(s) or {}).get('dist52'))
                            for s in out.index]

    fj = _j('results/fund_snapshot.json')
    fs = fj.get('stocks') or {}
    out['매출YoY(%)'] = [(fs.get(s) or {}).get('rev_yoy') for s in out.index]
    out['영업익YoY(%)'] = [(fs.get(s) or {}).get('op_yoy') for s in out.index]
    ni = pd.Series([(fs.get(s) or {}).get('ttm_ni') for s in out.index], index=out.index, dtype=float)
    out['PER(배)'] = (mc / ni).where(ni > 0).round(1)
    out['_ey'] = (ni / mc).where(mc > 0)     # 이익수익률(적자면 음수) — 포트폴리오 PER = 1 ÷ Σ비중×이익수익률 (2026-11-01)

    sec = _sector_map()
    out['업종'] = [(sec.get(s) or None) for s in out.index]
    out['_업종full'] = out['업종']                     # 잘리기 전 이름 — 업종 내 순위(peer_rank)가 쓴다
    out['업종'] = out['업종'].map(lambda x: x if not isinstance(x, str) or len(x) <= SECTOR_MAX
                                else x[:SECTOR_MAX - 1] + '…')
    meta = dict(ret_date=rj.get('date'), perf_date=pj.get('date'), fund_date=fj.get('date'),
                rs_exact=exact, n_fund_kr=fj.get('n_kr'), n_fund_us=fj.get('n_us'))
    return out, meta


# 업종 내 순위 — 높을수록 좋은 열 / 낮을수록 '싼' 열(PER). 시총은 업종 내 덩치 순서.
PEER_METRICS = [('시총', False), ('RS', False), ('1개월(%)', False), ('52주고점대비(%)', False),
                ('매출YoY(%)', False), ('영업익YoY(%)', False), ('PER(배)', True)]


def peer_rank(base: pd.DataFrame, sym: str, codes=None, label: str | None = None) -> dict | None:
    """같은 시장 · 같은 업종(잘리기 전 이름) 안에서 이 종목의 지표별 순위.

    반환: {'sector', 'market', 'n', 'rows': [{'지표', '값', '순위', '비교수', '상위(%)', '업종중앙'}], 'peers': [코드…(시총순)]}
    값이 없는 종목은 그 지표의 분모에서 뺀다(비교수가 지표마다 다를 수 있다). PER 은 낮은 순(싼 순)."""
    if base is None or base.empty or sym not in base.index:
        return None
    me = base.loc[sym]
    sec = me.get('_업종full') if '_업종full' in base.columns else me.get('업종')
    if (not isinstance(sec, str) or not sec) and codes is None:
        return None
    col = '_업종full' if '_업종full' in base.columns else '업종'
    if codes is not None:                  # 세부 업종(테마·야후 산업) — 그룹 구성은 호출자가 준다
        idx = [c for c in dict.fromkeys(map(str, codes)) if c in base.index] + ([] if sym in set(map(str, codes)) else [sym])
        g = base.loc[idx]
        g = g[g['시장'] == me['시장']].copy()
        sec = label or sec
    else:
        g = base[(base[col] == sec) & (base['시장'] == me['시장'])].copy()
    g['시총'] = g['_mc_usd']
    rows = []
    for c, asc in PEER_METRICS:
        v = pd.to_numeric(g[c], errors='coerce').dropna()
        mv = pd.to_numeric(pd.Series([g.loc[sym, c]]), errors='coerce').iloc[0]
        if pd.isna(mv) or len(v) < 2:
            rows.append({'지표': c, '값': None if pd.isna(mv) else float(mv), '순위': None, '비교수': int(len(v)),
                         '상위(%)': None, '업종중앙': float(v.median()) if len(v) else None})
            continue
        rk = int((v < mv).sum() + 1) if asc else int((v > mv).sum() + 1)
        rows.append({'지표': c, '값': float(mv), '순위': rk, '비교수': int(len(v)),
                     '상위(%)': round(rk / len(v) * 100), '업종중앙': float(v.median())})
    peers = g.sort_values('시총', ascending=False, na_position='last').index.astype(str).tolist()
    return {'sector': sec, 'market': me['시장'], 'n': int(len(g)), 'rows': rows, 'peers': peers}


def frame(rows: pd.DataFrame, base: pd.DataFrame, specific: list[str], market: str = '전체',
          sort_by: str | None = None, ascending: bool = False) -> pd.DataFrame:
    """탭의 표(최소 '코드' 열 + 탭 고유 열)를 표준 뼈대로 감싼다.

    · 공통 열은 base(build 결과)에서만 가져온다 — 탭이 같은 이름의 열을 줘도 공통 값으로 덮지 않고 버린다.
    · 시총: 한국만 → 시총(억원), 미국만 → 시총($B), 섞이면 → 시총($B) 로 넘겨 table_ui 가 행마다 단위를 바꾸고
      머리행을 '시총(억원·$B)' 로 단다. 기본 순서는 달러 환산 시총(정렬 키가 필요할 때).
    · 열 순서(2026-12-06): 뼈대 → 공통 → **목록 고유(맨 오른쪽)**. 고유 열 이름은 `df.attrs['spec']` 에도 담아
      화면이 그 블록만 따로 표시할 수 있게 한다.
    """
    if rows is None or rows.empty:
        return pd.DataFrame()
    spec = [c for c in specific if c in rows.columns][:MAX_SPECIFIC]
    r = rows[['코드'] + spec].copy()
    r['코드'] = r['코드'].astype(str)
    b = base.reindex(r['코드'])
    b.index = r.index
    df = pd.DataFrame(index=r.index)
    df['종목'] = rows['종목'] if '종목' in rows.columns else b['종목']
    df['종목'] = df['종목'].fillna(b['종목'])
    df['코드'] = r['코드']
    mkt = b['시장'].fillna(r['코드'].map(lambda c: 'KR' if c[:5].isdigit() and len(c) == 6 else 'US'))
    df['시장'] = mkt
    usd_b = (b['_mc_usd'] / 1e9)
    if (mkt == 'KR').all():
        df['시총(억원)'] = (b['_mc_local'] / 1e8).round(0)
    elif (mkt == 'US').all():
        df['시총($B)'] = usd_b.round(1)
    else:
        df['시총($B)'] = usd_b               # table_ui.normalize 가 한국 행만 억원으로 바꾼다
    df['업종'] = b['업종']
    for c in COMMON:
        df[c] = b[c]
    for c in spec:                 # 목록 고유 열은 맨 오른쪽(2026-12-06) — 왼쪽 뼈대를 목록마다 같게
        df[c] = r[c]
    df['_sort_usd'] = b['_mc_usd']
    if market != '전체' or df['시장'].nunique() <= 1:
        df = df.drop(columns=['시장'])
    if sort_by:
        key = '_sort_usd' if sort_by == '시총' else sort_by
        if key in df.columns:
            df = df.sort_values(key, ascending=ascending, na_position='last')
    out = df.drop(columns=['_sort_usd']).reset_index(drop=True)
    out.attrs['spec'] = list(spec)
    return out


def help_config(st, df: pd.DataFrame) -> dict:
    """공통 열의 정의를 머리글 도움말로 — 표마다 설명 캡션을 따로 달지 않게."""
    cfg = {}
    for c in df.columns:
        if c in COLS and c not in ('종목', '코드', '시장'):
            unit, desc, _src = COLS[c]
            if c == 'RS':
                cfg['RS'] = st.column_config.NumberColumn('RS', format='%d', help=desc)
            elif c in ('업종',):
                cfg[c] = st.column_config.TextColumn(c, help=desc)
            else:
                fmt = '%+.1f' if '(%)' in c else '%,.1f'
                cfg[c] = st.column_config.NumberColumn(c, format=fmt, help=desc)
    return cfg


def source_label(meta: dict) -> str:
    return (f"공통 열: 수익률·RS returns.json({meta.get('ret_date', '-')}) · 52주고점 perf_latest.json({meta.get('perf_date', '-')}) "
            f"· 매출·영업익·PER fund_snapshot.json({meta.get('fund_date', '-')}, DART·네이버·SEC EDGAR)")


# ── 세부 업종 기본값 (2026-10-27) ──────────────────────────────────────────
# 네이버 테마 261개는 '업종형(밸류체인)'과 '화제형(HBM·뉴로모픽·밸류업…)'이 섞여 있다. 좁은 순·업종 일치율로 고르면
# 주성엔지니어링 → 'LED장비', 삼성전자 → '뉴로모픽 반도체'가 됐다. → 업종형 테마를 사람이 골라 우선순위로 둔다(앞이 우선).
INDUSTRY_THEMES = [
    '반도체 대표주(생산)', '반도체 장비', '반도체 재료/부품', '반도체 기판(FC-BGA/PCB/MLB 등)',
    '2차전지(생산)', '2차전지(장비)', '2차전지(소재/부품)',
    'PCB(FPCB 등)', 'MLCC(적층세라믹콘덴서)', '카메라모듈/부품', '통신장비', 'LED장비',
    '조선', '조선기자재', '자동차 대표주', '자동차부품', '타이어', '방위산업/전쟁 및 테러', '항공기부품',
    '원자력발전', '전력설비', '전선', '건설기계', '공작기계', '건설 대표주', '건설 중소형', '시멘트/레미콘',
    '철강 주요종목', '철강 중소형', '강관업체(Steel pipe)', '비철금속', '석유화학', '정유', '화학섬유', '페인트', '윤활유',
    '제약업체', '바이오시밀러(복제 바이오의약품)', '의료기기', '화장품', '음식료업종', '주류업(주정, 에탄올 등)',
    '패션/의류', '게임', '엔터테인먼트', '영상콘텐츠', '미디어(방송/신문)', '광고',
    '증권', '생명보험', '손해보험', '창투사', '해운', '항공/저가 항공사(LCC)', '종합 물류',
    '통신', '인터넷 대표주', 'SI(시스템통합)', '보안주(정보)', '제지', '골판지 제조',
    '소매유통', '백화점', '편의점', '홈쇼핑', '카지노', '호텔/리조트', '여행', '도시가스', '폐기물처리',
    '비료', '사료', '수산', '육계', '피팅(관이음쇠)/밸브', '리츠(REITs)',
]


def kr_peer_groups(sym: str, sd: dict, universe: set) -> list[tuple[str, list]]:
    """KR 종목의 '비교할 무리' 후보(앞이 기본값). sd = 대시보드 _sector_detail() 역색인.
    순서: 업종형 테마(INDUSTRY_THEMES 순) → 나머지 테마(명단 안 종목 수 적은 순) → 네이버 업종. 명단 안 3종 미만은 뺀다."""
    mine = (sd.get('kr') or {}).get(sym) or {}
    cnt = lambda cs: sum(1 for c in cs if c in universe)
    ths = [(t, (sd.get('theme') or {}).get(t, [])) for t in mine.get('themes') or []]
    ths = [(t, cs) for t, cs in ths if cnt(cs) >= 3]
    pri = {t: i for i, t in enumerate(INDUSTRY_THEMES)}
    ths.sort(key=lambda x: (pri.get(x[0], 999), cnt(x[1])))
    out = [(f"테마 · {t} ({cnt(cs)}종)", cs) for t, cs in ths]
    if mine.get('upjong'):
        cs = (sd.get('upjong') or {}).get(mine['upjong'], [])
        nu = (f"네이버 업종 · {mine['upjong']} ({cnt(cs)}종)", cs)
        # 업종형 테마가 하나도 없으면 네이버 업종(WICS 비슷)이 화제형 테마보다 낫다
        out = out[:1] + [nu] + out[1:] if (out and ths[0][0] in pri) else [nu] + out
    return out
