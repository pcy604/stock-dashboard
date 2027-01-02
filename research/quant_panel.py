# -*- coding: utf-8 -*-
"""🧮 퀀트 백테스트용 주봉 패널 — 미국·한국을 같은 열 이름으로 (2026-11-01, 차니 요구 7)

열(공통): sym, name, market, date(주 월요일), open, high, low, close, volume, marcap,
          per, pbr, psr, rev_yoy, op_yoy, op_turn(0/1), acc(이익가속 0/1, 미국만), sector
  · 재무는 그 주에 **알 수 있던 값만**: 미국 = SEC 공시일 기준(factor_weekly), 한국 = 분기말 +45일(4분기 +90일).
  · 기술 지표(이평·RSI·MACD·RS·신고가·캔들)는 엔진(quant_engine.py)이 OHLCV 로 계산한다 — 여기서 굳히지 않는다.
  · 종목 수: 그 주 시총 미국 $0.2B+ / 한국 500억+ 인 행만(보유 중 종목이 이 밑으로 떨어지면 가격이 끊긴다 → 엔진이 마지막 가격으로 정리).
결과: results/quant_panel_US.parquet · quant_panel_KR.parquet (git 이 아니라 GitHub Release 'quant-panel' 에 올린다 — 수십 MB)
"""
import os, sys, glob, json, sqlite3, subprocess
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "results")
COLS = ["sym", "name", "market", "date", "open", "high", "low", "close", "volume", "marcap",
        "per", "pbr", "psr", "rev_yoy", "op_yoy", "op_turn", "acc", "sector",
        "opm", "gpm", "rev_qoq", "roe", "debt", "oi_g",
        "ni_neg", "eq_neg"]                               # 2026-12-21 적자·자본잠식 플래그
#   ⚠️ 2026-11-22: oi_g(이익 개선폭)는 kr() 가 줄곧 계산했는데 COLS 에 없어 _f32 가 버렸다.
#      엔진 _BASE 에는 있어 화면에 지표는 뜨고 패널엔 열이 없어 조건이 전부 거짓 → 매매 0건.


def neg_flag(s):
    """적자·자본잠식 플래그: 1=0 이하 · 0=양수 · 빈칸=값 자체가 없음.

    ⚠️ '값이 없다'와 '적자다'를 절대 같은 값으로 뭉개지 않는다. 0 으로 채우면 재무가
       없는 종목이 전부 '흑자'가 되고, 1 로 채우면 전부 '적자'가 된다. 둘 다 거짓이다.
    """
    return np.where(pd.notna(s), np.asarray(s, dtype="float64") <= 0, np.nan)


#   걸러낸 무한대 칸 수 — main() 이 info 에 적는다. 조용히 지우지 않는다.
INF_SCRUBBED: dict = {}


def _f32(d):
    for c in ("open", "high", "low", "close", "volume", "marcap", "per", "pbr", "psr", "rev_yoy", "op_yoy",
              "opm", "gpm", "rev_qoq", "roe", "debt", "oi_g", "ni_neg", "eq_neg"):
        if c not in d:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("float32")
        #   2026-12-22 — ±inf 는 값이 아니라 '0 에 가까운 수로 나눴다'는 뜻이다. 즉 **모른다**.
        #   leaders_build.add_margins(12-21) 가 새로 쌓는 행은 애초에 NaN 을 내지만,
        #   장기판 `fw_v13y.parquet` 은 그 전에 만들어져 옛 inf 를 그대로 들고 있다
        #   (실측 2026-12-22: US opm 1,787칸·21종 등 **전부 2017-12-25 이전**).
        #   새 행과 같은 표현으로 맞춘다 — 섞여 있으면 '값이 있다'로 세어진다.
        _inf = np.isinf(d[c].to_numpy(dtype="float64", na_value=0.0))
        if _inf.any():
            INF_SCRUBBED[c] = INF_SCRUBBED.get(c, 0) + int(_inf.sum())
            _last = None
            if "date" in d:
                _dt = pd.to_datetime(d.loc[_inf, "date"], errors="coerce")
                _last = None if _dt.isna().all() else str(_dt.max().date())
            INF_SCRUBBED[c + "_last"] = max(filter(None, (INF_SCRUBBED.get(c + "_last"), _last)), default=None)
            d.loc[_inf, c] = np.nan
    for c in ("op_turn", "acc"):
        if c not in d:
            d[c] = 0
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0).astype("int8")
    #   2026-12-21 — COLS 에 있는데 이 판에 없는 열은 **빈칸으로 만들어 둔다**. 직전 릴리스
    #   패널을 이어 쓰는 경로(_us_carry)에는 그 뒤 생긴 열이 없어 d[COLS] 가 KeyError 로 터졌다.
    #   빈칸으로 두면 report_coverage 가 0% 를 보고 MUST 열이면 빌드를 실패시킨다 —
    #   '열이 없다'가 조용히 '값이 0'으로 둔갑하지 않는다.
    for c in COLS:
        if c not in d:
            d[c] = np.nan
    return d[COLS]


def _keep_once_in(d, floor):
    """2026-11-12 감사 — 시총 하한을 '그 주' 기준으로 자르면 ① 시총이 비는 주(상장 첫해·SEC 주식수 공백·회전율로 비운 칸)와
    ② 하한 아래로 떨어진 보유 종목의 가격이 통째로 사라져, 엔진이 '패널 이탈 = 마지막 종가에 정리'로 처리한다(급락 손실 누락).
    한 번이라도 하한을 넘은 종목은 그 뒤 행을 남긴다(시총 NaN 포함). 매수 필터(marcap ≥ 하한)는 엔진이 그대로 건다."""
    d = d.sort_values(["sym", "date"])
    hit = (d.marcap >= floor).astype(int).groupby(d.sym).cummax().astype(bool)
    return d[hit].copy()


# 2026-11-22 — 그 시장에서 **반드시 값이 있어야 하는** 열. 0% 면 빌드를 실패시킨다.
#   왜: oi_g 는 kr() 가 계산해 놓고도 COLS 에 없어 통째로 버려졌고, 미국 sector·KR rev_qoq 는
#   아무도 채우지 않았다. 셋 다 화면엔 지표로 떠 있어서 '조건을 걸면 매매 0건'으로만 보였다.
#   빠진 열은 조용히 NaN 이 되고, 조건이 전부 거짓이 되며, 백테스트는 오류 없이 0건을 낸다.
MUST = {
    "US": ("per", "psr", "rev_yoy", "op_yoy", "opm", "gpm", "rev_qoq", "oi_g", "sector",
           "pbr", "roe", "debt", "ni_neg", "eq_neg"),
    "KR": ("per", "pbr", "psr", "rev_yoy", "op_yoy", "opm", "rev_qoq", "oi_g", "roe", "debt", "sector",
           "ni_neg", "eq_neg"),
}
#   아직 소스가 없는 열(채우면 MUST 로 옮긴다):
#     KR gpm — kr_fundamentals_q 에 gross_profit 없음(DART 손익계산서 매출총이익 수집 필요)
#   2026-12-21 — US pbr·roe·debt 를 NOT_YET 에서 MUST 로 옮겼다. "SEC 자본총계 미수집" 은 더는
#     사실이 아니다(11-22 에 leaders_build 가 받기 시작했다). 실측 커버리지 pbr 84.4% · roe 85.1%
#     · debt 84.9%. NOT_YET 에 남겨 두면 수집이 통째로 끊겨도 경보가 울리지 않는다 —
#     바로 이 파일 위쪽 주석이 경고하는 사고다(oi_g 가 그렇게 통째로 버려졌다).
#   2026-12-21 — US ni_neg·eq_neg 를 MUST 에 넣었더니 빌드가 0% 로 실패했다(run 35). 원인은
#     원천이 아니라 **`us()` 가 아예 돌지 않은 것**이었다(market.db 축출 → 직전 릴리스 이월).
#     12-22 run 38 에서 진짜로 빌드하니 net_income 채움 99.45% · ni_neg 67.2% · eq_neg 73.8% 다.
#     → MUST 로 되돌렸다. 0% 면 다시 빌드를 실패시킨다(그게 이 목록의 일이다).
#     ⚠️ 단 US 플래그는 **2018 년부터**다(첫값 ni_neg 2018-03-05 · eq_neg 2018-01-01).
#        2014~2017 은 빈칸이다 — '적자가 아니다'가 아니라 '모른다'. 측정 쪽은
#        `exhaustive_search.missing_flags()` 가 시작일부터의 커버리지를 보고 막는다.
NOT_YET = {"US": (), "KR": ("gpm",)}


def long_high_per(d, top=200, thr=1000.0, keep=5):
    """시총 상위 `top` 안에서 `per > thr` 가 **연속된 최장 주차**를 종목별로 센다.

    왜 — 2026-12-21: 두산밥캣(241560)의 역산 TTM 순이익이 2024-03 부터 2026-11 까지
    3,256억 → 3.1억 으로 끊겨 PER 이 5,000~25,751 배로 찍혔다(실제 PER ~15, 11-16 에 스스로
    복구됐다). **2.7년간 대형주 하나가 '가장 비싼 칸'에 앉아 있었고 저PER 칸에서는 통째로
    빠졌다.** 절대 격자를 깔면 이런 한 종목이 칸 하나의 성적을 흔든다.

    'PER>1000 이 있나'로는 못 잡는다 — 손익분기 근처 해에는 정상으로 그렇게 된다
    (실측: 2017-06~ 주의 **70.2%** 에 상위 200 중 한 종목 이상이 걸린다). 구분은
    **얼마나 오래 붙어 있나**다. 실측 분포가 깨끗하게 갈린다:
        두산밥캣 139주 · 그다음 신풍제약 21주 · 나머지 42종 전부 21주 이하.
    진짜 손익분기 해는 TTM 4분기(≈52주) 안에 풀린다. 그보다 오래면 수집이 끊긴 것이다.
    """
    if not len(d) or 'per' not in d:
        return []
    x = d[['sym', 'name', 'date', 'marcap', 'per']].copy()
    cut = x.groupby('date').marcap.transform(lambda s: s.nlargest(top).min())
    x = x[x.marcap >= cut].sort_values(['sym', 'date'])
    x['hi'] = (x.per > thr).fillna(False)
    out = []
    for s, g in x.groupby('sym'):
        run = best = 0
        last = None
        for t, h in zip(g.date.values, g.hi.values):
            if h:
                run += 1
                if run >= best:
                    best, last = run, t
            else:
                run = 0
        if best:
            out.append(dict(sym=s, name=str(g.name.iloc[0]), weeks=int(best),
                            last=str(pd.Timestamp(last).date())))
    out.sort(key=lambda r: -r['weeks'])
    return out[:keep]


def report_coverage(d, m):
    """열별 값 있는 비율·첫 값 날짜를 찍고, MUST 열이 비면 SystemExit."""
    rows, dead = [], []
    for c in COLS:
        if c in ("sym", "name", "market", "date"):
            continue
        nn = int(d[c].notna().sum())
        p = nn / max(len(d), 1) * 100
        first = d.loc[d[c].notna(), "date"].min() if nn else None
        tag = "" if c in MUST.get(m, ()) else ("  (소스 없음)" if c in NOT_YET.get(m, ()) else "  (참고)")
        rows.append(f"    {c:9s} {p:6.2f}%  첫값 {str(first.date()) if nn else '-'}{tag}")
        if c in MUST.get(m, ()) and nn == 0:
            dead.append(c)
    print(f"[{m}] 열 커버리지\n" + "\n".join(rows), flush=True)
    if dead:
        #   ::error:: 를 같이 찍는다 — Actions 로그는 비공개 저장소에서 로그인이 필요해
        #   로그를 볼 수 없는 쪽에는 'exit code 1' 만 보인다(11-23 weekly-accel #33 교훈).
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::error title=패널 {m} 빈 열::값이 있어야 하는 열이 0%: {', '.join(dead)}", flush=True)
        raise SystemExit(f"[{m}] 반드시 값이 있어야 하는 열이 0%: {', '.join(dead)} — "
                         f"COLS 에 있는지 · 계산·merge 가 실제로 붙는지 확인하라")


def coverage(d, probes):
    """정답 점검용 — 종목별 첫 주. known_answers 가 읽는다."""
    out = {}
    for s_ in probes:
        x = d.loc[d.sym == s_, "date"]
        out[s_] = str(x.min().date()) if len(x) else None
    return out


# 2026-11-22 — 미국 시계열은 **통째로 쌓은 판을 앞에, 증분 판을 뒤에** 이어 붙인다.
#   v1(증분)은 과거 행을 고치지 않아 분할이 일어난 종목의 과거 가격이 분할 전 값으로 남는다.
#   실측: 겹침 959,977행 중 105,618행(11.0%)·252종이 일봉 원본과 0.5% 넘게 어긋났고,
#   v13y(통째)가 어긋난 종목은 0 이었다 — AAPL·BAC·AMGN·ADM·AEP 가 그 252종에 있다.
#   접합부(2017-12 → 2018-01) 주간 변동률은 중앙 1.018 · 99%분위 1.228 · ×5 초과 0종이라
#   이어 붙여도 가짜 손익이 생기지 않는다.
#   FACTOR_VER 로 하나만 지정하면 그것만 쓴다(기존 동작 유지).
US_VERS = ("v13y", "v1")


def _us_vers():
    """DB 에 있는 ver 만, US_VERS 우선순위로. FACTOR_VER 가 주어지면 그 하나만."""
    env = (os.environ.get("FACTOR_VER") or "").strip()
    c = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'market.db')}?mode=ro", uri=True)
    have = {r[0] for r in c.execute("SELECT DISTINCT factor_ver FROM factor_weekly")}
    c.close()
    if env:
        return (env,) if env in have else ()
    got = tuple(v for v in US_VERS if v in have)
    return got or (tuple(sorted(have))[:1] if have else ())


SEAM = {}          # us() 가 접합 상태를 남긴다 → main() 이 info.json 에 기록


def _seam_note(vers):
    """접합에 쓴 ver 별 기간·행수와 **통째 판이 얼마나 낡았나**를 기록한다.

    왜 기록하나: 통째 판(v13y)이 낡으면 그만큼 긴 구간을 증분 판(v1)이 메우고,
    증분 판은 분할을 과거로 전파하지 않으므로 **썩은 구간이 그만큼 늘어난다.**
    데이터는 최신이라 어떤 경보도 울리지 않는다 — 그래서 숫자로 남겨 둔다."""
    c = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'market.db')}?mode=ro", uri=True)
    rows = {v: c.execute("SELECT COUNT(*), MIN(as_of), MAX(as_of) FROM factor_weekly WHERE factor_ver=?",
                         (v,)).fetchone() for v in vers}
    c.close()
    out = dict(vers=list(vers),
               by_ver={v: dict(rows=int(n or 0), start=a, end=b) for v, (n, a, b) in rows.items()})
    if len(vers) > 1:
        base, inc = vers[0], vers[-1]
        be, ie = rows[base][2], rows[inc][2]
        if be and ie:
            gap = (pd.Timestamp(ie[:10]) - pd.Timestamp(be[:10])).days
            out["base_stale_days"] = int(gap)
            out["filled_by_incremental"] = f"{be} ~ {ie}"
            out["note"] = (f"통째 판 {base} 가 {gap}일 낡았다 — 그 구간({be}~{ie})은 증분 판 {inc} 이 메운다. "
                           f"증분 판은 분할을 과거로 전파하지 않으므로 이 구간에 분할이 있었던 종목의 "
                           f"가격은 틀릴 수 있다. {base} 를 다시 쌓으면(약 48분) 사라진다.")
            if gap > 56:
                print(f"[US] ⚠️ {out['note']}", flush=True)
        # 2026-11-23 — **통째 판에 필수 열이 비었는지**도 본다. 수집 항목을 늘려도 증분 적재는
        #   새 주차에만 값을 쓰므로, 통째 판을 다시 쌓기 전에는 겹침 구간이 통째로 빈다.
        #   그러면 커버리지가 0% 인데 **아무 경보도 울리지 않는다**(NOT_YET 에 적혀 있어서).
        #   실측 11-23: weekly-accel·quant-panel 을 둘 다 성공시켜도 미국 PBR·ROE·부채비율이
        #   0% 그대로였고, 이유를 아무도 말해 주지 않았다.
        try:
            sys.path.insert(0, ROOT)
            import leaders_build as _LB
            _c2 = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'market.db')}?mode=ro", uri=True)
            _need, _why = _LB.ver_needs_rebuild(_c2, base)
            _c2.close()
            out["base_rebuild_needed"], out["base_rebuild_why"] = bool(_need), _why
            if _need:
                msg = (f"통째 판 {base} 를 다시 쌓아야 한다 — {_why}. "
                       f"그 전까지 미국 PBR·ROE·부채비율은 0% 로 남는다"
                       f"(research-consensus 를 돌리면 재생성된다, 약 48분).")
                print(f"[US] ⚠️ {msg}", flush=True)
                if os.environ.get("GITHUB_ACTIONS"):
                    print(f"::warning title=패널 US 통째 판::{msg}", flush=True)
        except Exception as e:
            out["base_rebuild_why"] = f"판정 실패: {type(e).__name__}"
    return out


STALE_DAYS = 200      # 재무 유효 기간(마지막 공시 + 200일) — kr() 접합 참고
PREV_US = os.path.join(ROOT, "results", "prev", "quant_panel_US.parquet")   # 직전 릴리스(워크플로가 받는다)
_DB = os.path.join(ROOT, "data", "market.db")


def _us_carry():
    """market.db 가 없을 때 — 직전 릴리스 미국 패널을 **그대로** 이어 쓴다(12-20 캐시 축출).
    새 주가 안 붙을 뿐 과거는 바뀌지 않는다. 직전 패널도 없으면 실패(빈 패널을 올리지 않는다)."""
    if not os.path.exists(PREV_US):
        raise SystemExit("market.db 도 직전 미국 패널도 없다 — 미국 패널을 만들 수 없다")
    d = pd.read_parquet(PREV_US)
    d["date"] = pd.to_datetime(d["date"])
    SEAM.clear()
    SEAM.update(carried=True, note="market.db 없음 — 직전 릴리스 미국 패널을 그대로 이어 씀(새 주 없음)",
                end=str(d.date.max().date()))
    print(f"[US] ⚠️ {SEAM['note']} · ~{SEAM['end']}", flush=True)
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning title=패널 US 이월::{SEAM['note']} — weekly-accel backfill 로 market.db 를 다시 쌓을 것", flush=True)
    #   2026-12-21 — _f32 를 거친다. 직전 패널에는 그 뒤 생긴 열(ni_neg·eq_neg 등)이 없는데,
    #   report_coverage 는 COLS 를 전부 읽어 KeyError 로 터진다. _f32 가 없는 열을 빈칸으로 만든다
    #   ('열이 없다'가 '값이 0'으로 둔갑하지 않게 NaN 이다 — MUST 검사가 그걸 보고 실패시킨다).
    return _f32(d)


def _rebase(old, prev, new):
    """직전 패널의 과거 구간을 오늘 주가 기준으로 — 그 뒤 분할·배당이 나면 수정주가는 과거까지 바뀌는데
    이어 붙이는 구간은 옛 기준 그대로라 이음매에서 어긋난다(2026-12-22). 겹치는 첫 26주의 종가 비율 중앙값을 곱한다."""
    m = prev[["sym", "date", "close"]].merge(new[["sym", "date", "close"]], on=["sym", "date"], suffixes=("_p", "_n"))
    m = m.sort_values("date").groupby("sym").head(26)
    k = (m.close_n / m.close_p).groupby(m.sym).median()
    k = old.sym.map(k).fillna(1.0).astype(float)
    old = old.copy()
    for c in ("open", "high", "low", "close"):
        if c in old.columns:
            old[c] = old[c] * k
    big = np.abs(np.log(k)) > np.log(1.2)                 # 분할 크기의 변화만 거래량에 반대로(배당 조정은 거래량과 무관)
    if "volume" in old.columns:
        old["volume"] = np.where(big, old.volume / k, old.volume)
    n = int(old.sym[big].nunique())
    print(f"[US] 이음매 주가 기준 맞춤 — 분할 크기 {n}종 · 0.5% 넘게 {int(old.sym[np.abs(k - 1) > 0.005].nunique())}종", flush=True)
    return old


def _us_splice_prev(d):
    """통째 판(v13y)이 DB 에 없으면 증분 판(v1)은 2018~ 뿐이다 → 직전 패널의 **그 앞 구간**을 붙인다.
    그러지 않으면 미국 패널이 2014~ 에서 2018~ 로 줄어 과거가 바뀐다(12-20 v13y 캐시 소실)."""
    if not os.path.exists(PREV_US):
        return d
    p = pd.read_parquet(PREV_US)
    p["date"] = pd.to_datetime(p["date"])
    cut = d.date.min()
    old = p[p.date < cut]
    if old.empty:
        return d
    old = old[[c for c in d.columns if c in old.columns]]
    old = _rebase(old, p[p.date >= cut], d)
    import us_capfix
    # 과거 구간의 옛 시총도 새 계산으로(12-22). **전 기간을 이어서** 넣어야 한다 — 앞 구간만 떼어 넣으면 2018년 이후 배당을
    #   2017년 주가로 되돌려 과거 시총이 약 17% 부푼다(MSFT 2014-03 $369B, 실제 $314B).
    old = us_capfix.fix(pd.concat([old, d], ignore_index=True, sort=False), ratios=("per", "pbr", "psr"))
    old = old[old.date < cut].drop(columns=["_capfix", "_capbad"])
    out = pd.concat([old, d], ignore_index=True, sort=False)
    SEAM.update(prev_spliced=dict(rows=int(len(old)), start=str(old.date.min().date()), end=str(old.date.max().date())))
    print(f"[US] 통째 판 없음 → 직전 패널 {SEAM['prev_spliced']['start']}~{SEAM['prev_spliced']['end']} "
          f"{len(old):,}행을 앞에 붙였다", flush=True)
    return out


def us():
    if not os.path.exists(_DB):
        return _us_carry()
    vers = _us_vers()
    if not vers:
        raise SystemExit("factor_weekly 가 비어 있다 — 미국 패널을 만들 수 없다")
    SEAM.clear()
    SEAM.update(_seam_note(vers))
    ver = vers[0]
    os.environ["FACTOR_VER"] = ver
    import leaders_accel as A
    d = A.load(vers=vers)                                # ACC 계산 포함 · 여러 ver 접합
    c = sqlite3.connect(os.path.join(ROOT, "data", "market.db"))
    # 2026-11-22: roe·debt 추가(leaders_build 가 SEC 재무상태표를 받기 시작했다). 아직 안 받은 DB 도 돌게 열 존재를 확인한다.
    _fw = {x[1] for x in c.execute("PRAGMA table_info(factor_weekly)")}
    _opt = [x for x in ("roe", "debt") if x in _fw]
    _ph = ", ".join("?" * len(vers))
    #   2026-12-21 — equity 도 같이 받는다(자본잠식 플래그용). 값 자체는 패널에 남기지 않는다.
    if "equity" in _fw:
        _opt = _opt + ["equity"]
    extra = pd.read_sql(f"SELECT factor_ver, as_of, sym, sector, pbr, op_turn, op_income, rev_qoq"
                        f"{(', ' + ', '.join(_opt)) if _opt else ''} FROM factor_weekly "
                        f"WHERE factor_ver IN ({_ph})", c, params=vers)
    #   d 와 같은 우선순위로 중복을 걷어야 한다 — 안 그러면 merge 가 행을 불린다
    extra["_pri"] = extra.factor_ver.map({v: i for i, v in enumerate(vers)})
    extra = (extra.sort_values("_pri").drop_duplicates(["sym", "as_of"], keep="first")
                  .drop(columns=["_pri", "factor_ver"]))
    extra["as_of"] = pd.to_datetime(extra.as_of)
    d = d.merge(extra, on=["as_of", "sym"], how="left", suffixes=("", "_x"))
    px = pd.read_sql("SELECT sym, date, open, high, low, volume FROM prices WHERE market='US'", c)
    px["date"] = pd.to_datetime(px.date)
    d = d.rename(columns={"as_of": "date"}).merge(px, on=["sym", "date"], how="left")
    # 2026-11-08 시총 정합(us_capfix) — 분할 직후 주식수 기준 어긋남(TSLA 2022-08 $281B·GOOGL 2022-07 $73B·PER 1.0)·
    #   역분할 초소형주 부풀림(SLS 2017 $35.5B)·단위 ×1,000 오류·ADR 배수, 빈 시총 채움. PER·PBR·PSR 도 같은 배수.
    import us_capfix
    if us_capfix.load_events() is None:
        raise SystemExit("[US] 분할·배당 기록(data/hist/us_actions.parquet)이 없다 — 옛 방식으로 만들면 과거 시총이 다시 틀린다")
    d = us_capfix.fix(d, ratios=("per", "pbr", "psr"))
    print(f"[US] 시총 정합: 1.5배 넘게 고친 칸 {int((np.abs(np.log(d._capfix)) > np.log(1.5)).sum()):,} · "
          f"{d.loc[np.abs(np.log(d._capfix)) > np.log(1.5), 'sym'].nunique()}종 · 회전율로 비운 칸 {int(d._capbad.sum()):,}"
          f"({d.loc[d._capbad, 'sym'].nunique()}종)", flush=True)
    _chk = {("TSLA", "2022-08-29"): (5e11, 1.5e12), ("GOOGL", "2022-07-11"): (8e11, 2.5e12), ("NVDA", "2023-01-02"): (2e11, 6e11),
            ("AAPL", "2020-08-24"): (1.5e12, 2.8e12),
            # 2026-12-22 — 진짜 증자(PCG·TDOC·BYND) · 배당주(T·MO) · 특별배당(KDP) · 스핀오프(DD) · ADS(ONC)
            ("PCG", "2019-03-04"): (6e9, 1.5e10), ("TDOC", "2018-11-26"): (3e9, 6.5e9), ("BYND", "2020-08-03"): (5e9, 1.2e10),
            ("T", "2018-07-30"): (1.6e11, 2.8e11), ("MO", "2018-01-08"): (1e11, 1.7e11), ("KDP", "2018-06-25"): (1.5e10, 3e10),
            ("DD", "2018-07-02"): (1.1e11, 2e11), ("ONC", "2022-08-01"): (1e10, 3e10)}
    for (s_, dt), (lo, hi) in _chk.items():
        v = d.loc[(d.sym == s_) & (d.date == pd.Timestamp(dt)), "marcap"]
        if len(v) and not (lo <= float(v.iloc[0]) <= hi):
            _m = (f"시총 정답 점검 실패: {s_} {dt} = {float(v.iloc[0]) / 1e9:,.0f}B "
                  f"(기대 {lo / 1e9:,.0f}~{hi / 1e9:,.0f}B)")
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::error title=패널 US 시총::{_m}", flush=True)
            raise SystemExit(f"[US] {_m}")
    # 거래 없는 주(거래량 0 — 비상장 리츠 IVT 처럼 호가만 멈춰 있는 값)는 체결할 수 없다 → 뺀다
    d = d[~(d.volume == 0)]
    d = d.drop(columns=["_capfix", "_capbad"])
    d = _keep_once_in(d, 2e8)
    # 영업이익 YoY: 같은 종목 4분기 전 값(분기 패널에서)
    # 2026-11-22: 이익 개선폭(oi_g)도 같은 분기 패널에서 — 한국만 있던 지표(kr_oi_g)를 미국에도.
    #   정의·하한은 leaders_accel 과 같다(분기 매출 $10M 미만은 발산하므로 빈값), 단위는 %p 로 맞춘다.
    q = (d.dropna(subset=["period_end"]).drop_duplicates(["sym", "period_end"])
          [["sym", "period_end", "op_income", "revenue", "net_income"]].sort_values(["sym", "period_end"]))
    q["op4"] = q.groupby("sym").op_income.shift(4)
    q["op_yoy"] = np.where(q.op4 > 0, (q.op_income / q.op4 - 1) * 100, np.nan)
    _rev = q.revenue.where(q.revenue.abs() >= A.MIN_QREV)
    q["oi_g"] = ((q.op_income - q.op4) / _rev.abs() * 100).replace([np.inf, -np.inf], np.nan)
    # 2026-12-21 — 적자 플래그. per 와 **같은 바탕**(TTM 순이익 4분기 합)이어야 한다
    #   (leaders_build:1029 가 per 를 그렇게 만든다). 분기 한 개의 부호로는 per 의 적자와
    #   어긋난다. 4분기가 다 모이지 않으면 빈칸 — '적자'가 아니라 '모른다'다.
    _ni4 = q.groupby("sym").net_income.transform(lambda x: x.rolling(4, min_periods=4).sum())
    q["ni_neg"] = neg_flag(_ni4)
    #   2026-12-21 진단 — US 만 0% 로 나온 이유를 다음 회차가 말하게 한다(추측하지 않는다).
    print(f"[US] 적자 플래그 원천: factor_weekly.net_income 채움 "
          f"{q.net_income.notna().mean() * 100:.2f}%({int(q.net_income.notna().sum()):,}/{len(q):,} 분기) · "
          f"4분기합 {_ni4.notna().mean() * 100:.2f}% · 그중 0 이하 {int((_ni4 <= 0).sum()):,} · "
          f"equity 열 {'있음' if 'equity' in _fw else '없음(factor_weekly 스키마)'}", flush=True)
    d = d.merge(q[["sym", "period_end", "op_yoy", "oi_g", "ni_neg"]], on=["sym", "period_end"], how="left")
    #   자본잠식 플래그 — extra 로 받은 주차별 자본총계에서. 값은 _f32 가 COLS 로 걸러 버린다.
    d["eq_neg"] = neg_flag(d.equity) if "equity" in d.columns else np.nan
    d["market"] = "US"
    # 2026-11-22: 업종 — leaders_build 가 factor_weekly.sector 에 None 을 박아 미국 업종이 0% 였다.
    #   SEC SIC 설명(data/us_domicile.csv)을 쓴다. 대시보드·common_metrics 도 같은 파일을 본다.
    d = d.drop(columns=[c for c in ("sector", "sector_x") if c in d.columns])
    try:
        #   keep_default_na=False — 티커 'NA'(Nabors) 가 NaN 으로 읽혀 매핑에서 사라진다
        dom = pd.read_csv(os.path.join(ROOT, "data", "us_domicile.csv"), usecols=["sym", "sic_desc"],
                          keep_default_na=False, na_values=[""])
        dom = dom[dom.sic_desc.notna() & (dom.sic_desc.astype(str).str.strip() != "")]
        d["sector"] = d.sym.map(dict(zip(dom.sym.astype(str), dom.sic_desc.astype(str).str.strip())))
    except Exception as e:
        print(f"[US] 업종 매핑 실패({e}) — sector 빈 값", flush=True)
        d["sector"] = None
    d["acc"] = d["ACC"]
    for k in ("open", "high", "low"):
        d[k] = d[k].fillna(d["close"])
    # 2026-11-01 가격 정합 — 역분할 보정이 깨진 초소형주(MLMC·BQST·COSG 등)가 주간 ×20~×3,000 으로 튀어
    #   '시총 상위'로 잡히고 할로윈 예시가 ×3,061 이 됐다. ① $1 미만 행 제외 ② 주간 ×5 초과·÷5 미만 급변 행은
    #   그 종목을 통째로 뺀다.
    d = d[d.close >= 1].sort_values(["sym", "date"]).copy()
    r = d.groupby("sym").close.transform(lambda s: s / s.shift(1))
    bad = (r > 5) | (r < 0.2)
    #   급변 행만 비우면 앞뒤 가격 수준 차이(보정 실패)가 그대로 수익으로 잡힌다 → 그런 종목은 통째로 뺀다(수 종목, 영향 미미).
    bad_syms = sorted(d.loc[bad, "sym"].unique())
    d = d[~d.sym.isin(bad_syms)]
    print(f"[US] 주간 ×5↑·÷5↓ 급변 {int(bad.sum())}칸 → {len(bad_syms)}종 제외 {bad_syms[:20]} · $1 미만 행 제외")
    if "v13y" not in vers:
        d = _us_splice_prev(d)
    for (s_, dt), (lo, hi) in {("MSFT", "2014-03-03"): (2.9e11, 3.4e11), ("AAPL", "2014-03-03"): (4.4e11, 5.1e11),
                               ("JNJ", "2014-03-03"): (2.4e11, 2.9e11), ("KDP", "2016-05-23"): (1.4e10, 2e10)}.items():
        v = d.loc[(d.sym == s_) & (d.date == pd.Timestamp(dt)), "marcap"]
        if len(v) and not (lo <= float(v.iloc[0]) <= hi):
            raise SystemExit(f"[US] 이어 붙인 과거 구간 시총 점검 실패: {s_} {dt} = {float(v.iloc[0]) / 1e9:,.0f}B (기대 {lo / 1e9:,.0f}~{hi / 1e9:,.0f}B)")
    print(f"[US] {'+'.join(vers)} {d.date.min().date()}~{d.date.max().date()} · {d.sym.nunique():,}종 · {len(d):,}행")
    return _f32(d)


def _kr_names():
    nm = {}
    for f, a, b in (("results/quant_panel_KR.parquet", "sym", "name"), ("data/kr_universe.parquet", "sym", "name")):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            try:
                x = pd.read_parquet(p, columns=[a, b]).dropna().drop_duplicates(a, keep="last")
                nm.update(dict(zip(x[a].astype(str).str.zfill(6), x[b].astype(str))))
            except Exception:
                pass
    return nm


def _kr_px(start_y):
    """자체 KRX 일별 원본(tools/kr_bulk.py px → Release kr-bulk). 시작 연도~최근을 다 덮을 때만 쓴다."""
    fs = sorted(glob.glob(os.path.join(ROOT, "data", "kr_bulk", "px", "px-*.parquet")))
    fs = [f for f in fs if int(os.path.basename(f)[3:7]) >= start_y]
    if not fs:
        return None, "자체 원본 없음"
    d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    lo, hi = d.Date.min(), d.Date.max()
    if lo > pd.Timestamp(f"{start_y}-01-10") or hi < pd.Timestamp.today() - pd.Timedelta(days=10):
        return None, f"자체 원본이 덜 찼다({lo.date()}~{hi.date()})"
    nm = _kr_names()
    d["Name"] = d.Code.astype(str).str.zfill(6).map(nm).fillna(d.Code)
    return d, f"자체 KRX 원본 {lo.date()}~{hi.date()}"


def _kr_week(d):
    """한국 일봉(수정주가) → 주봉."""
    # 2027-01-02 차니 지적(동일산업 −57.6%) — 거래정지 날은 KRX 시가·고가·저가가 0 이다. 그대로 묶으면 주중에 정지된 주의 저가가 0 →
    #   빈칸이 되어 그 주의 매도선 이탈을 못 보고(한국 8,129주), 주중에 풀린 주는 시가가 비어 팔지 못했다. 거래된 날만으로 묶는다.
    px = ["Open", "High", "Low"]
    d = d.assign(**{k: d[k].where(d[k] > 0) for k in px})
    return d.groupby(["Code", "week"]).agg(name=("Name", "last"), open=("Open", "first"), high=("High", "max"), low=("Low", "min"),
                                        close=("Close", "last"), volume=("Volume", "sum"), marcap=("Marcap", "last"),
                                        mid=("MarketId", "last"), last_day=("Date", "last")).reset_index()


def kr():
    # 2026-12-15 — FinanceData/marcap 저장소가 사라졌다(전 연도 404 · API 응답 없음). 1순위를 자체 KRX 원본으로 바꾸고
    #   marcap 은 남아 있을 때만 쓰는 2순위로 둔다. 시작 연도는 KR_START(기본 2014 — 화면·실전 패널의 구간을 바꾸지 않는다).
    # 2026-12-20 차니 결정: 2000년~ (닷컴·2008 포함 · 모아 둔 1999~ 원본을 쓴다). 2000 = 52주 지표가 1999 시세로 첫 주부터 선다.
    start_y = int(os.environ.get("KR_START", "2000"))
    d, why = _kr_px(start_y)
    print(f"[KR] 가격 원천: {why}", flush=True)
    if d is None:
        dd = os.path.join(ROOT, "data", "research", "marcap")
        os.makedirs(dd, exist_ok=True)
        yr = pd.Timestamp.today().year
        for y in range(start_y, yr + 1):
            f = os.path.join(dd, f"marcap-{y}.parquet")
            if not os.path.exists(f):
                subprocess.run(["curl", "-sSfL", "-o", f,
                                f"https://raw.githubusercontent.com/FinanceData/marcap/master/data/marcap-{y}.parquet"], check=False)
        parts = []
        for f in sorted(glob.glob(os.path.join(dd, "marcap-*.parquet"))):
            x = pd.read_parquet(f, columns=["Code", "Name", "Date", "Open", "High", "Low", "Close", "Volume", "Marcap", "Stocks", "ChangesRatio", "MarketId"])
            parts.append(x[x.MarketId.isin(["STK", "KSQ"])])
        if not parts:
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::error title=패널 KR 가격::자체 원본({why})도 marcap 도 없다", flush=True)
            raise SystemExit("[KR] 가격 원천 없음")
        d = pd.concat(parts, ignore_index=True)
        print("[KR] 가격 원천: FinanceData/marcap(2순위)", flush=True)
    else:
        d = d[d.MarketId.isin(["STK", "KSQ"])][["Code", "Name", "Date", "Open", "High", "Low", "Close", "Volume",
                                                  "Marcap", "Stocks", "ChangesRatio", "MarketId"]]
    d["Date"] = pd.to_datetime(d.Date); d["Code"] = d.Code.astype(str).str.zfill(6)
    d = d[d.Close > 0].drop_duplicates(["Code", "Date"], keep="last").sort_values(["Code", "Date"])
    # 수정주가(2026-11-08 kr_adjust): 10-31 보정은 '같은 날 주식수 변화'만 잡아 무상증자(주식수 반영 지연)를 놓쳤다
    #   — 메가스터디 2018-06-18 원가격 −68.5%(KRX 등락률 −6.48%)가 '래칫 손절 −64.7%'로 기록되던 것. KRX 등락률 기준으로 바꾼다.
    import kr_adjust
    d = d.reset_index(drop=True)
    d["_f"] = kr_adjust.factor(d).values
    for k in ("Open", "High", "Low", "Close"):
        d[k] = d[k] / d["_f"]
    d["Volume"] = d["Volume"] * d["_f"]
    d["week"] = d.Date - pd.to_timedelta(d.Date.dt.weekday, unit="D")      # 월요일 라벨
    w = _kr_week(d)
    w = w.rename(columns={"Code": "sym", "week": "date"})
    w = _keep_once_in(w, 5e10)
    # 2026-11-08 정답 점검 — 수정주가가 깨지면 빌드 실패(메가스터디 무상증자·삼성 50:1 분할·에코프로 5:1 분할 주에 −30% 넘는 가짜 폭락이 없어야)
    for s_, a_, b_ in (("072870", "2018-06-11", "2018-06-18"), ("005930", "2018-04-23", "2018-05-07"), ("086520", "2024-04-15", "2024-04-29")):
        x_ = w[(w.sym == s_) & (w.date >= pd.Timestamp(a_)) & (w.date <= pd.Timestamp(b_))].sort_values("date")
        if len(x_) >= 2 and float(x_.close.iloc[-1] / x_.close.iloc[0]) < 0.7:
            raise SystemExit(f"[KR] 수정주가 정답 점검 실패: {s_} {a_}~{b_} {x_.close.iloc[0]:,.0f} → {x_.close.iloc[-1]:,.0f}")
    # 재무: 공시일 없음 → 분기말 + 45일(4분기 90일)에 알게 된 것으로
    # 2026-12-20 P6 — 재무 원천 = **통합 원장**(tools/kr_fund_unified.py: 현행 + DART 다중회사 2015~(상폐 포함) + 공시 원문 1999~).
    #   없으면 옛 파일(현행만 — 상장폐지 종목 재무가 비어 생존편향).
    _uni = os.path.join(ROOT, "data", "kr_fund_unified.parquet")
    q = pd.read_parquet(_uni if os.path.exists(_uni) else os.path.join(ROOT, "data", "kr_fundamentals_q.parquet"))
    print(f"[KR] 재무 원천: {'통합 원장' if os.path.exists(_uni) else '현행 파일만(통합 원장 없음)'} · {q.sym.nunique():,}종 · {len(q):,}행", flush=True)
    q["sym"] = q.sym.astype(str).str.zfill(6)
    q["end"] = pd.to_datetime(q.year.astype(int).astype(str) + "-" + (q.q.astype(int) * 3).astype(str) + "-01") + pd.offsets.MonthEnd(0)
    # 2026-11-05: 실제 DART 제출일(다음 날)부터 — 없으면 분기말 +45일(4분기 90일) 가정
    #   2026-12-20: 통합 원장의 접수일(known)이 있으면 그것이 먼저다(같은 '다음 날' 규칙)
    from tools.kr_filing_dates import known as _known
    #   2026-12-20 밤 정정 — 우선순위: ① kr_filing_dates 의 **최초 제출일**(실측) ② 통합 원장 접수일 ③ 가정(+45/90일).
    #   DART 다중회사 API 의 rcept_no 는 **정정공시 날짜**일 수 있다(096530 씨젠 2018Q4~2019Q3 이 전부 2019-11-15).
    #   그걸 먼저 쓰면 신호가 몇 달 늦게·뭉쳐서 나온다(v1.9 KR 이 17.65→21.7% 로 틀어진 원인).
    _k0 = pd.to_datetime(q["known"]) if "known" in q.columns else pd.Series(pd.NaT, index=q.index)
    _k1, _r1 = _known(q.sym, q.year, q.q)
    _k1 = pd.Series(pd.to_datetime(_k1), index=q.index)
    _r1 = pd.Series(np.asarray(_r1, dtype=bool), index=q.index)
    q["known"] = _k1.where(_r1, _k0.where(_k0.notna(), _k1))
    _real = (_r1 | _k0.notna()).values
    print(f"[KR] 재무 공시일: 실제 제출일 {_real.mean():.0%} · 가정 {1 - _real.mean():.0%}", flush=True)
    q = kr_quarterize(q)
    g = q.groupby("sym")
    for k in ("revenue", "op_income", "net_income"):
        q[f"ttm_{k}"] = g[k].transform(lambda s: s.rolling(4, min_periods=4).sum())
    q["rev_yoy"] = np.where(g.revenue.shift(4) > 0, (q.revenue / g.revenue.shift(4) - 1) * 100, np.nan)
    # 2026-11-22: 매출 QoQ — 열은 COLS 에 있었는데 한국은 계산을 안 해 0% 였다(미국만 91.5%).
    #   kr_quarterize 가 빠진 분기를 채워 둔 뒤라 shift(1) 이 '직전 분기'다(건너뛴 분기를 직전으로 오인하지 않는다).
    _r1 = g.revenue.shift(1)
    q["rev_qoq"] = np.where(_r1 > 0, (q.revenue / _r1 - 1) * 100, np.nan)
    o4 = g.op_income.shift(4)
    q["op_yoy"] = np.where(o4 > 0, (q.op_income / o4 - 1) * 100, np.nan)
    q["op_turn"] = ((q.op_income > 0) & (o4 <= 0)).astype(int)
    q["acc"] = kr_acc(q)                       # 2026-11-07: 한국도 이익가속(대시보드 leaders_accel 과 같은 정의)
    q["oi_g"] = kr_oi_g(q)                     # 2026-11-08: 이익 개선폭(%p of 매출) — 적자 축소·흑자전환·급증
    q["opm"] = (q.ttm_op_income / q.ttm_revenue * 100).where(q.ttm_revenue > 0)
    q["debt"] = (q.liabilities / q.equity * 100).where(q.equity > 0)
    q = q[q._orig & q.known.notna()]
    # 2026-12-20 — 같은 날 여러 분기가 알려지면(정정·일괄 제출) **가장 최근 분기**가 이긴다: (known, pi) 안정 정렬.
    #   전엔 known 만으로 정렬해 동점 순서가 임의였고, 옛 분기의 흑자전환=1 이 최신 분기를 덮었다(씨젠 2019-11).
    q = q.sort_values(["known", "pi"], kind="stable")
    q = q[["sym", "known", "ttm_revenue", "ttm_net_income", "equity", "rev_yoy", "rev_qoq", "op_yoy",
           "op_turn", "acc", "oi_g", "opm", "debt"]]
    w = w.sort_values("date")
    # 2026-12-20 — **낡은 재무를 영원히 끌고 가지 않는다**: 마지막 공시 뒤 200일(정기보고서 두 번 거름 ·
    #   정상 최장 간격 = 3분기 → 사업보고서 약 135일)이 지나면 빈칸. 전에는 2016Q3 한 분기만 있는 종목
    #   (003530 한화투자증권)의 흑자전환=1 이 249주(~2021) 동안 살아 있었고, v1.9 KR 이 17.65→20.86% 로 부풀었다.
    w = pd.merge_asof(w, q, left_on="date", right_on="known", by="sym", direction="backward",
                      tolerance=pd.Timedelta(days=STALE_DAYS))
    w["per"] = (w.marcap / w.ttm_net_income).where(w.ttm_net_income > 0)
    w["pbr"] = (w.marcap / w.equity).where(w.equity > 0)
    # 2026-12-21 — 적자·자본잠식 **플래그**(1=적자/잠식 · 0=흑자/정상 · 빈칸=재무 자체가 없음).
    #   왜 값이 아니라 플래그인가: per 를 음수로 만들면 per 로 순위를 매기는 코드가 '적자 PER -5'
    #   를 가장 싼 종목으로 읽는다. 차니 지시에도 "PER 이 음수인 기업을 저PER 그룹에 포함하지
    #   마라" 가 있다. 그래서 per·pbr 의 정의는 그대로 두고 부호만 따로 적는다.
    #   ⚠️ '재무가 없다'와 '적자다'를 같은 값으로 뭉개지 않는 것이 이 두 열의 전부다.
    #   영업이익률·ROE 적자는 opm·roe 의 부호로 이미 알 수 있어 열을 더 만들지 않는다(opm <= 0).
    #   실측(릴리스 패널 2014~): per 빈칸 KR 45.6% 중 25.3%p(376,628행)가 적자다 — 지금은
    #   그 25%를 '측정 불가'로 버리고 있고, 절대 눈금 격자의 '적자' 칸이 영원히 0칸이 된다.
    w["ni_neg"] = neg_flag(w.ttm_net_income)
    w["eq_neg"] = neg_flag(w.equity)
    # 2026-12-20 P6 — 대차(자본)는 DART 다중회사 2015~ 부터다. 그 전 PBR 은 KRX 주간 PBR(2000~, 그 주 공표값)로만 채운다.
    #   ROE·부채비율은 채우지 않는다(원천 없음 → 빈칸). 같은 칸에 자체 계산이 있으면 그쪽이 이긴다.
    _kf = os.path.join(ROOT, "data", "kr_bulk", "krx_fund.parquet")
    if os.path.exists(_kf):
        kf = pd.read_parquet(_kf, columns=["date", "sym", "pbr"])
        kf = kf[kf.pbr > 0].assign(sym=lambda x: x.sym.astype(str).str.zfill(6), date=lambda x: pd.to_datetime(x.date))
        kf = kf.sort_values("date").rename(columns={"date": "_kd", "pbr": "_kpbr"})
        w = pd.merge_asof(w.sort_values("date"), kf, left_on="date", right_on="_kd", by="sym", direction="backward",
                          tolerance=pd.Timedelta(days=14))
        _n0 = int(w.pbr.notna().sum())
        w["pbr"] = w.pbr.fillna(w.pop("_kpbr"))
        w = w.drop(columns=["_kd"])
        print(f"[KR] PBR: 자체 계산 {_n0:,}칸 + KRX 주간 PBR 로 채운 칸 {int(w.pbr.notna().sum()) - _n0:,}", flush=True)
    w["psr"] = (w.marcap / w.ttm_revenue).where(w.ttm_revenue > 0)
    w["roe"] = (w.ttm_net_income / w.equity * 100).where(w.equity > 0)
    # 2026-11-05: 'KR' 대신 그 주의 소속 시장 — 퀀트 엔진 지수 게이트를 실전 규칙처럼 소속 시장별로(코스닥 종목 = 코스닥 5주선)
    w["market"] = w.pop("mid").map({"STK": "KOSPI", "KSQ": "KOSDAQ"}).fillna("KR")
    w["acc"] = w["acc"].fillna(0).astype(int)
    try:
        sec = json.load(open(os.path.join(ROOT, "data", "sectors.json"), encoding="utf-8"))
    except Exception:
        sec = {}
    w["sector"] = w.sym.map(sec)
    print(f"[KR] {w.date.min().date()}~{w.date.max().date()} · {w.sym.nunique():,}종 · {len(w):,}행")
    return _f32(w)


def kr_quarterize(q: pd.DataFrame) -> pd.DataFrame:
    """2026-11-16 패널 정합 — 두 가지를 고친다(v1.9 한국 백테스트가 둘 다에 걸려 있었다).
    ① 파일의 q=4 는 **연간 합계**다(dashboard·leader_anatomy 는 변환하는데 패널만 안 했다) → 손익 3열을 연간 − (1~3Q) 로.
       1~3Q 가 하나라도 없으면 빈값. 잔액(자산·부채·자본)은 기말이라 그대로.
    ② shift(4)·rolling(4) 는 '행 4개 전'이라 분기가 빠진 종목은 엉뚱한 분기와 비교했다(행의 5~13%).
       → 종목마다 분기를 빈칸 없이 펼친 뒤 계산하고, 원래 없던 분기는 마지막에 빼도록 _real 표시."""
    q = q.copy()
    flow = [c for c in ("revenue", "op_income", "net_income") if c in q.columns]
    s3 = q[q.q < 4].groupby(["sym", "year"])[flow].agg(["sum", "count"])
    m = q.q == 4
    k = pd.MultiIndex.from_arrays([q.loc[m, "sym"], q.loc[m, "year"]])
    for c in flow:
        sm_, ct_ = s3[(c, "sum")].reindex(k).values, s3[(c, "count")].reindex(k).values
        q.loc[m, c] = np.where(ct_ == 3, q.loc[m, c].values - sm_, np.nan)
    q["pi"] = q.year.astype(int) * 4 + q.q.astype(int) - 1
    rng = q.groupby("sym").pi.agg(["min", "max"])
    full = pd.DataFrame([(s, p) for s, a, b in zip(rng.index, rng["min"], rng["max"]) for p in range(a, b + 1)], columns=["sym", "pi"])
    q = full.merge(q.assign(_orig=True), on=["sym", "pi"], how="left")
    q["_orig"] = q["_orig"].eq(True)
    return q.sort_values(["sym", "pi"]).reset_index(drop=True)


KR_MIN_QREV = 1e10    # 분기 매출 100억원 — 이 아래는 이익가속이 발산(미국 $10M 과 같은 취지)
MAX_OIA = 10.0


def kr_oi_g(q: pd.DataFrame) -> pd.Series:
    """이익 개선폭(%p) = (영업익 − 전년 같은 분기 영업익) ÷ |매출| × 100. 적자 축소·흑자전환·이익 증가가 모두 + 로 같은 자로 잰다
    (차니 2026-11-08: '적자 대폭 감소 · 이익 폭증 · 흑자전환' 셋 다 이익 개선). 분기 매출 100억원 미만은 빈값."""
    o4 = q.groupby("sym").op_income.shift(4)
    rev = q.revenue.where(q.revenue.abs() >= KR_MIN_QREV)
    return ((q.op_income - o4) / rev.abs() * 100).replace([np.inf, -np.inf], np.nan)


def kr_acc(q: pd.DataFrame) -> pd.Series:
    """한국 이익가속(0/1) — leaders_accel.py 와 같은 정의(2026-11-07, 실전 v1.8 후보 '이익가속 OR 흑자전환' 검증용).
    q: sym·분기 순으로 정렬된 분기표(revenue, op_income). 매출 성장률·이익 성장률(영업익 증가 ÷ |매출|)이 직전 분기보다 둘 다 빨라짐."""
    g = q.groupby("sym")
    r4, o4 = g.revenue.shift(4), g.op_income.shift(4)
    rv = pd.Series(np.where(r4 > 0, (q.revenue / r4 - 1) * 100, np.nan), index=q.index)
    rev = q.revenue.where(q.revenue.abs() >= KR_MIN_QREV)
    oi = ((q.op_income - o4) / rev.abs()).replace([np.inf, -np.inf], np.nan)
    rv_a = rv - rv.groupby(q.sym).shift(1)
    oi_a = oi - oi.groupby(q.sym).shift(1)
    return ((rv_a > 0) & (oi_a > 0) & (oi_a.abs() <= MAX_OIA)).astype(int)


def main(markets=("US", "KR")):
    info = {}
    for m, fn in (("US", us), ("KR", kr)):
        if m not in markets:
            continue
        try:
            d = fn()
            report_coverage(d, m)          # MUST 열이 0% 면 여기서 SystemExit — 빈 패널을 올리지 않는다
            d.to_parquet(os.path.join(OUT, f"quant_panel_{m}.parquet"), index=False, compression="zstd")
            # 2026-12-21 — 감시용 숫자를 패널과 같이 남긴다. 패널 자체는 Release 에 있어
            #   정답 점검(tools/known_answers.py)이 150MB 를 받지 않고는 못 본다. 그래서
            #   '반드시 참인 사실'을 여기서 세어 info 에 적는다(CLAUDE.md: 새 화면 숫자를
            #   만들면 그 숫자의 원자료 대조를 같이 넣는다).
            _rat = ("per", "pbr", "psr", "roe", "debt", "opm", "gpm", "rev_yoy", "rev_qoq", "op_yoy", "oi_g")
            info[m] = dict(rows=int(len(d)), syms=int(d.sym.nunique()), start=str(d.date.min().date()), end=str(d.date.max().date()),
                           cap_nan_rows=int(d.marcap.isna().sum()),
                           cover={c: round(float(d[c].notna().mean() * 100), 2) for c in COLS
                                  if c not in ("sym", "name", "market", "date")},
                           neg={c: int((d[c] == 1).sum()) for c in ("ni_neg", "eq_neg")},
                           inf_cells={c: int(np.isinf(d[c].to_numpy(dtype="float64", na_value=0.0)).sum())
                                      for c in _rat if c in d},
                           stuck_per=long_high_per(d),
                           inf_scrubbed=dict(INF_SCRUBBED),
                           #   꼬리는 '있나'가 아니라 '몇 종목에 퍼져 있나'로 본다 — 단위 오류는
                           #   넓게 퍼지고, 지주회사(SK스퀘어 opm 2,978%)·선박펀드·매출 전 바이오는
                           #   몇 종목에 몰린다(2026-12-21 실측 판정).
                           hi={"opm_over_1000": int((d["opm"] > 1000).sum()) if "opm" in d else None,
                               "psr_over_10000": int((d["psr"] > 10000).sum()) if "psr" in d else None,
                               "per_over_1000": int((d["per"] > 1000).sum()) if "per" in d else None,
                               "opm_syms": int(d.loc[d["opm"] > 1000, "sym"].nunique()) if "opm" in d else None,
                               "psr_syms": int(d.loc[d["psr"] > 10000, "sym"].nunique()) if "psr" in d else None,
                               "per_syms": int(d.loc[d["per"] > 1000, "sym"].nunique()) if "per" in d else None},
                           first_week=coverage(d, ("NVDA", "PLTR", "TSLA") if m == "US" else ("005930", "086520", "247540")))
            if m == "US" and SEAM:
                info[m]["seam"] = dict(SEAM)
        except Exception as e:
            info[m] = dict(error=f"{type(e).__name__}: {e}")
            print(f"[{m}] 실패: {e}")
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::error title=패널 {m} 빌드 실패::{type(e).__name__}: {str(e)[:500]}", flush=True)
    info["asof"] = str(pd.Timestamp.today().date())
    json.dump(info, open(os.path.join(OUT, "quant_panel_info.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(info)


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("US", "KR"))
