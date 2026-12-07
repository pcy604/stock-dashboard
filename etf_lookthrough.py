# -*- coding: utf-8 -*-
"""🧺 ETF 룩스루 — ETF 를 '종목 바스켓' 으로 되돌려 우리 지표로 다시 읽는다 (2026-12-07 차니 요구)

왜: 야후 `funds_data` 가 주는 '펀드 PER·PBR' 은 발행사 기준 숫자고, **우리 화면이 종목을 볼 때
쓰는 언어(RS · 52주 고점 대비 · 매출/영업익 YoY · 신고가 비율)가 없다.** 그래서 "이 ETF 를 사면
뭘 사는 건가" 를 종목 발굴 표와 같은 말로 답할 수 없었다. 룩스루가 그걸 한다:

  "SOXX 를 사는 것은 **RS 72 · 영업익 YoY +31% · 구성 비중의 40% 가 52주 신고가 근처** 인 바스켓을
   사는 것" — 종목 하나를 볼 때와 똑같은 지표로.

⚠️ 정직성 두 가지. 둘 다 화면에 적는다.
 1. **상위 10종만 받는다**(야후 funds_data 의 한계). SPY 는 그게 전체의 ~35% 다.
    그러니 이 숫자는 'ETF 전체' 가 아니라 **'상위 비중 n종' 의 가중 평균**이다.
 2. 그 10종 중에서도 **우리 패널에 없는 종목**(해외 상장·우선주 등)이 있다. 맞춘 비중을 적고,
    가중 평균은 **맞춘 것만으로 다시 정규화**해 낸다(없는 걸 0 으로 치면 숫자가 내려간다).

화면 비의존 — 테스트가 이 함수를 직접 본다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# 가중 평균을 낼 공통 열 — common_metrics.COMMON 과 같은 정의를 쓴다(따로 계산하지 않는다)
MEAN_COLS = ['RS', '1개월(%)', '52주고점대비(%)', '매출YoY(%)', '영업익YoY(%)']
NEAR_HIGH = -5.0          # 52주 고점 대비 이 선 위면 '신고가 근처'(0 = 신고가)


def norm_sym(s: str) -> str:
    """야후 티커 → 우리 패널의 코드. 005930.KS → 005930 · BRK-B 는 그대로."""
    s = str(s or '').strip().upper()
    for suf in ('.KS', '.KQ', '.KRX'):
        if s.endswith(suf):
            s = s[:-len(suf)]
    if s.isdigit():
        s = s.zfill(6)
    return s


def lookthrough(holdings: list[dict], base: pd.DataFrame) -> dict:
    """holdings: [{'sym','name','w'}] (w = %). base: common_metrics.build() 의 표(index=코드).

    반환: 가중 평균 지표 · 포트폴리오 PER · 신고가 비중 · **커버리지**(얼마나 맞췄는지) · 행별 표.
    """
    rows = []
    for h in (holdings or []):
        w = float(h.get('w') or 0)
        if w <= 0:
            continue
        rows.append(dict(코드=norm_sym(h.get('sym')), 이름=str(h.get('name') or ''), 비중=w))
    if not rows:
        return dict(n=0, 받은비중=0.0, 맞춘비중=0.0, 맞춘종목=0, 지표={}, PER=None, 신고가비중=None, 표=pd.DataFrame())
    df = pd.DataFrame(rows)
    got = float(df.비중.sum())
    if base is None or len(base) == 0:
        return dict(n=len(df), 받은비중=round(got, 2), 맞춘비중=0.0, 맞춘종목=0,
                    지표={}, PER=None, 신고가비중=None, 표=df)

    idx = base.index.astype(str)
    hit = df.코드.isin(set(idx))
    df['패널'] = hit
    for c in MEAN_COLS + ['_ey']:
        if c in base.columns:
            df[c] = [base.at[s, c] if s in idx else np.nan for s in df.코드]
    df['종목'] = [base.at[s, '종목'] if s in idx and '종목' in base.columns else n
                 for s, n in zip(df.코드, df.이름)]

    m = df[df.패널]
    matched = float(m.비중.sum())
    out = dict(n=len(df), 받은비중=round(got, 2), 맞춘비중=round(matched, 2), 맞춘종목=int(len(m)))

    met = {}
    if matched > 0:
        for c in MEAN_COLS:
            if c not in m.columns:
                continue
            v = pd.to_numeric(m[c], errors='coerce')
            ok = v.notna()
            w = m.비중.where(ok)
            tot = float(w.sum())
            # 값이 없는 종목은 분모에서도 뺀다 — 0 으로 치면 평균이 거짓으로 내려간다
            met[c] = dict(값=(round(float((v[ok] * w[ok]).sum() / tot), 2) if tot > 0 else None),
                          비중=round(tot, 2))
    out['지표'] = met

    # 포트폴리오 PER = 1 ÷ Σ(비중 × 이익수익률). 적자 종목이 음수로 들어가 상쇄된다(common_metrics 주석과 같은 식)
    if '_ey' in m.columns:
        ey = pd.to_numeric(m['_ey'], errors='coerce')
        ok = ey.notna()
        tot = float(m.비중.where(ok).sum())
        if tot > 0:
            agg = float((ey[ok] * m.비중[ok]).sum() / tot)
            out['PER'] = round(1 / agg, 1) if agg > 0 else None
            out['PER_비중'] = round(tot, 2)

    if '52주고점대비(%)' in m.columns and matched > 0:
        d = pd.to_numeric(m['52주고점대비(%)'], errors='coerce')
        ok = d.notna()
        tot = float(m.비중.where(ok).sum())
        if tot > 0:
            out['신고가비중'] = round(float(m.비중[ok & (d >= NEAR_HIGH)].sum()) / tot * 100, 1)
            out['신고가종목'] = int((ok & (d >= NEAR_HIGH)).sum())

    cols = ['종목', '코드', '비중'] + [c for c in MEAN_COLS if c in df.columns]
    out['표'] = df[cols].sort_values('비중', ascending=False).reset_index(drop=True)
    return out


def caption(lt: dict, sym: str = '') -> str:
    """정직성 문구 — 이 숫자가 무엇의 평균인지 한 줄로."""
    if not lt.get('n'):
        return '구성 종목 자료가 없어 룩스루를 못 했습니다.'
    s = (f"상위 {lt['n']}종(합계 {lt['받은비중']:.1f}%) 중 **우리 패널에서 찾은 {lt['맞춘종목']}종 "
         f"· 비중 {lt['맞춘비중']:.1f}%** 만으로 다시 정규화한 가중 평균입니다. ")
    if lt['맞춘비중'] < lt['받은비중'] - 0.5:
        s += f"못 찾은 {lt['받은비중'] - lt['맞춘비중']:.1f}%p 는 분모에서 뺐습니다(0 으로 치면 평균이 거짓으로 내려갑니다). "
    s += "ETF 전체가 아니라 **상위 비중 구간**의 모습입니다 — 야후가 상위 10종까지만 줍니다."
    return s


# ── 그리기 — st 를 인자로 받는다(화면 비의존: 테스트가 가짜 st 로 직접 본다) ──────────
CELLS = [('RS', 'RS', '{:.0f}'), ('1개월(%)', '1개월', '{:+.1f}%'),
         ('52주고점대비(%)', '52주고점대비', '{:+.1f}%'),
         ('매출YoY(%)', '매출 YoY', '{:+.1f}%'), ('영업익YoY(%)', '영업익 YoY', '{:+.1f}%')]


def render(st, lt: dict, sym: str = '', src: str = '', asof: str = '', tsrc=None):
    if not lt.get('맞춘종목'):
        st.caption('🔬 **룩스루** — 구성 종목이 우리 패널에 없어 지표를 낼 수 없습니다'
                   '(해외 상장·채권·원자재 ETF 는 정상입니다).')
        return
    st.markdown('##### 🔬 룩스루 — 이 ETF 를 종목으로 되돌리면')
    g = lt.get('지표') or {}
    c = st.columns(6)
    for col, (k, lab, fmt) in zip(c, CELLS):
        v = (g.get(k) or {}).get('값')
        cov = (g.get(k) or {}).get('비중')
        col.metric(lab, '-' if v is None else fmt.format(v),
                   help=None if cov is None else f'이 값이 있는 구성 종목의 비중 합 {cov:.1f}%')
    c[5].metric('PER', '-' if lt.get('PER') is None else f"{lt['PER']:.1f}배",
                help='PER 의 평균이 아니라 **비중 가중 이익수익률의 역수**입니다 — 적자 종목이 음수로 들어가 '
                     '상쇄됩니다. 합계가 0 이하면 숫자를 만들지 않고 「-」 로 둡니다.')
    if lt.get('신고가비중') is not None:
        st.caption(f"🏔️ **52주 신고가 근처({NEAR_HIGH:+.0f}% 이내) 비중 {lt['신고가비중']:.0f}%** "
                   f"({lt.get('신고가종목', 0)}/{lt['맞춘종목']}종) — 종목 수가 아니라 비중 기준입니다.")
    df = lt.get('표')
    if df is not None and len(df):
        if tsrc is not None:
            tsrc(src, path='results/returns.json')
        cfg = {'비중': st.column_config.NumberColumn('비중(%)', format='%.2f'),
               'RS': st.column_config.NumberColumn('RS', format='%.0f')}
        for k in ('1개월(%)', '52주고점대비(%)', '매출YoY(%)', '영업익YoY(%)'):
            cfg[k] = st.column_config.NumberColumn(k, format='%.1f')
        st.dataframe(df, hide_index=True, filters=False, tkey=f'etf_lt_{sym}',
                     src=src, asof=asof, column_config=cfg)
    st.caption('⚠️ ' + caption(lt, sym))
