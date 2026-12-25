# -*- coding: utf-8 -*-
"""시황 게시글 — 쇼츠 5페이지와 같은 제목·순서로 쓴다 (2026-12-18 게시글 개선).

전에는 해설 섹션과 숫자 섹션이 같은 숫자를 두 번 썼고(한국 2,814자·미국 3,329자),
쇼츠(오늘의 시장 → 시장 체력 → 업종과 종목 → 신고가와 필터 종목 → 내 규칙과 내일)와
제목·순서가 달라 같은 날 재료를 오가며 헷갈렸다. 이제 글도 같은 5절이다.
절마다 핵심 박스(숫자) 한 벌 + 설명 한두 줄. 숫자는 facts(정본 스냅샷 재료)만 쓴다.

- 분모는 하나: 한국 시총 1,000억+ 종목 수, 미국 시총 $3억+ 종목 수. 전 종목 수는
  긴 버전에서 참고 한 줄로만, 분모와 섞지 않는다.
- 주간 52주 신고가는 확정 주 기준(ctx.hilo — market_report.hilo_weekly 가 확정 주만 준다).
- 원인 한 줄(explain)은 가드를 통과한 것만: 숫자·날짜가 정본 facts 에 없으면 통째로 생략.
  (쇼츠 원인 한 줄 가드와 같은 원칙 — 방향 검사는 explain_move 단계에서 이미 한다.)
- 종목코드만 있는 종목(0091L0 등 이름 없는 코드)은 빼고 쓴다.
- 미국 글에는 한국 지수·한국 규칙을 넣지 않는다.
- 플랫폼별 길이: Threads·Instagram 500~900자, Naver·사이트 900~1,500자.
  CTA 링크에 ?src= 를 붙여 어느 플랫폼에서 왔는지 추적한다.
"""
import re

SITE_URL = "https://stockstudian.streamlit.app/"
SECTIONS = ("오늘의 시장", "시장 체력", "업종과 종목", "신고가와 필터 종목", "내 규칙과 내일")
# 플랫폼 → (긴 버전인가, 길이 하한, 길이 상한)
PLATFORMS = {"threads": (False, 500, 900), "instagram": (False, 500, 900),
             "naver": (True, 900, 1500), "site": (True, 900, 1500)}


def _p(v, d=1):
    if v is None:
        return "-"
    s = f"{v:+.{d}f}%"
    return s[1:] if s.lstrip("+-").strip("0.%") == "" else s


def _eok(v):
    if v is None:
        return "-"
    return f"{v / 1e4:+,.1f}조" if abs(v) >= 1e4 else f"{v:+,.0f}억"


def _idx(f, sym):
    return next((x for x in f.get("indices") or [] if x.get("sym") == sym and x.get("d1") is not None), None)


def _named(rows):
    """이름 없이 종목코드만 있는 행 제외 — '0091L0 +23.7%' 가 그대로 나갔던 자리."""
    out = []
    for r in rows or []:
        nm = str(r.get("name") or "").strip()
        if not nm or nm == str(r.get("sym") or "") and re.fullmatch(r"\d{4}[0-9A-Z]{2}", nm):
            continue
        if re.fullmatch(r"\d{4}[0-9A-Z]{2}", nm):
            continue
        out.append(r)
    return out


def _join(rows, key="ret", n=3):
    return " · ".join(f"{r['name']} {_p(r.get(key))}" for r in _named(rows)[:n])


# ── 원인 한 줄 가드 ──────────────────────────────────────────────────────────
def _fact_pool(x, acc=None):
    """정본 facts 안의 숫자 집합. 원인 문장·뉴스 제목은 재료가 아니라 검사 대상이라 뺀다."""
    acc = set() if acc is None else acc
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("explain", "why", "explain_src", "explain_en", "why_en", "narrative", "narrative_en", "posts"):
                continue
            _fact_pool(v, acc)
    elif isinstance(x, (list, tuple)):
        for v in x:
            _fact_pool(v, acc)
    elif isinstance(x, bool):
        pass
    elif isinstance(x, (int, float)):
        acc.add(round(abs(float(x)), 1))
    elif isinstance(x, str):
        for m in re.findall(r"\d+(?:\.\d+)?", x):
            acc.add(round(float(m), 1))
    return acc


def cause_line(f):
    """재료 해설 한 줄 — 숫자·날짜가 정본에 없거나 금지 표현이 있으면 생략한다(지어내지 않는다)."""
    txt = re.sub(r"\[\d+\]", "", f.get("explain") or "").strip()
    txt = re.sub(r"\s+\.", ".", " ".join(txt.split()))
    if not txt or len(txt) > 300:
        return ""
    try:
        import market_narrate as _N
        if any(w in txt for w in _N.BANNED):
            return ""
    except Exception:
        pass
    pool = _fact_pool(f)
    for m in re.findall(r"\d+(?:\.\d+)?", txt):
        v = round(float(m), 1)
        if not any(abs(v - h) <= 0.05 for h in pool):
            return ""
    # 금액은 단위까지 정본에 있어야 한다 — '85억 달러'(기사 숫자)가 facts 어딘가의 85.0 과
    # 우연히 맞아 통과하면 안 된다.
    import json as _json
    dump = _json.dumps({k: v for k, v in f.items()
                        if k not in ("explain", "why", "explain_src", "explain_en", "why_en",
                                     "narrative", "narrative_en", "posts")}, ensure_ascii=False, default=str)
    for num, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(억|조|달러|원)", txt):
        if not re.search(r"(?<![\d,])" + re.escape(num) + r"\s?" + unit, dump):
            return ""
    return txt


# ── 제목 ────────────────────────────────────────────────────────────────────
def _driver(f):
    """지수를 끈 쪽 한 단어 — 반도체 대형주 동행이면 '반도체', 아니면 강세 업종·테마."""
    kind = f.get("kind")
    lead = _idx(f, "^KS11" if kind == "kr" else "^GSPC")
    if not lead:
        return ""
    up = lead["d1"] >= 0
    if kind == "kr":
        mega = {r["name"]: r.get("ret") for r in ((f.get("stocks") or {}).get("KR") or {}).get("megacaps") or []}
        semi = [mega.get(n) for n in ("삼성전자", "SK하이닉스")]
        if all(v is not None and (v >= 0) == up and abs(v) >= 1 for v in semi):
            return "반도체"
        kr = (f.get("stocks") or {}).get("KR") or {}
        sc = [r for r in kr.get("sectors") or [] if (r["ret"] >= 0) == up and abs(r["ret"]) >= 2]
        if sc:
            return (sc[0] if up else sc[-1])["name"]
        th = kr.get("themes_top") or []
        return th[0]["name"] + " 테마" if th and up else ""
    sox = _idx(f, "^SOX")
    if sox and abs(sox["d1"]) >= 2 and (sox["d1"] >= 0) == up:
        return "반도체"
    sc = ((f.get("internals_us") or (f.get("internals") or {}).get("US") or {}).get("sectors") or [])
    sc = [r for r in sc if (r["ret"] >= 0) == up and abs(r["ret"]) >= 2]
    return (sc[0] if up else sc[-1])["name"] if sc else ""


def headline(f):
    kind = f.get("kind")
    bc = (f.get("ctx") or {}).get("breadth") or {}
    drv = _driver(f)
    if kind == "kr":
        ks = _idx(f, "^KS11")
        if not ks:
            return "한국 증시 마감"
        verb = "급등" if ks["d1"] >= 2 else "상승" if ks["d1"] > 0.2 else "급락" if ks["d1"] <= -2 else "하락" if ks["d1"] < -0.2 else "보합"
        h = f"코스피 {_p(ks['d1'])} {verb}"
        if bc:
            h += f", 오른 종목은 {bc['today']}%"
        tail = []
        if drv:
            tail.append(f"{drv}가 {'끌었고' if ks['d1'] >= 0 else '눌렀고'}")
        fl = (((f.get("ctx") or {}).get("flow") or {}).get("today") or {}).get("KOSPI") or {}
        act = [(k, fl[k]) for k in ("외국인", "기관") if fl.get(k) is not None]
        if act:
            k, v = max(act, key=lambda x: abs(x[1]))
            if (v >= 0) == (ks["d1"] >= 0) and abs(v) >= 1000:
                tail.append(f"{k}이 {'샀습니다' if v >= 0 else '팔았습니다'}")
        return h + (" — " + " ".join(tail) if tail else "")
    sp, nq = _idx(f, "^GSPC"), _idx(f, "^IXIC")
    if not sp:
        return "미국 증시 마감"
    h = f"S&P500 {_p(sp['d1'])}" + (f", 나스닥 {_p(nq['d1'])}" if nq else "")
    tail = []
    if drv:
        tail.append(f"{drv}가 {'끌었고' if sp['d1'] >= 0 else '눌렀고'}")
    if bc:
        tail.append(f"오른 종목은 {bc['today']}%")
    return h + (" — " + " ".join(tail) if tail else "")


# ── 절 재료 ─────────────────────────────────────────────────────────────────
def _kr(f):
    return (f.get("stocks") or {}).get("KR") or {}


def _us(f):
    return f.get("internals_us") or (f.get("internals") or {}).get("US") or {}


def _perf(f):
    """public_perf — 한국 글은 KR 슬리브, 미국 글은 US 슬리브. 비어 있으면 빈 dict."""
    pp = (f.get("ctx") or {}).get("public_perf") or {}
    sl = (pp.get("sleeves") or {}).get("KR" if f.get("kind") == "kr" else "US") or {}
    if not sl.get("n"):
        return {}
    pos = _named(sl.get("positions") or [])
    return dict(asof=pp.get("asof"), n=sl["n"], since=sl.get("since"),
                avg=pp.get("avg_ret_pct") if f.get("kind") == "kr" else sl.get("avg_ret_pct"),
                win_n=pp.get("win_n") if f.get("kind") == "kr" else sl.get("win_n"),
                worst_peak=min((p["from_peak_pct"] for p in pos if p.get("from_peak_pct") is not None), default=None),
                best=max(pos, key=lambda p: p.get("ret_pct") or -999, default=None))


def _sections(f, long, checkpoints=None):
    """[(제목, 박스 줄들, 설명 줄들, 선택 줄들)] — 선택 줄은 길이 조절용(긴 버전 우선)."""
    kind = f.get("kind")
    kr_mode = kind == "kr"
    ctx = f.get("ctx") or {}
    bc = ctx.get("breadth") or {}
    hilo = ctx.get("hilo") or {}
    drv = _driver(f)
    S = []

    # ① 오늘의 시장
    box, desc, opt = [], [], []
    if kr_mode:
        ks, kq, fx = _idx(f, "^KS11"), _idx(f, "^KQ11"), _idx(f, "KRW=X")
        if ks:
            box.append(f"코스피 {_p(ks['d1'])} ({ks['close']:,.2f})"
                       + (f" · 코스닥 {_p(kq['d1'])} ({kq['close']:,.2f})" if kq else "")
                       + (f" · 원/달러 {fx['close']:,.0f}원 {_p(fx['d1'])}" if fx and long else ""))
        tv = _kr(f).get("turnover_tn") or {}
        if tv:
            box.append("거래대금 " + " · ".join(f"{k} {v:,.1f}조" for k, v in tv.items()))
        mega = _join(_kr(f).get("megacaps"), n=3 if long else 2)
        if mega:
            box.append("시총 상위 " + mega)
        if ks and ks.get("d5") is not None:
            opt.append(f"코스피 5일 {_p(ks['d5'])} · 1개월 {_p(ks.get('m1'))} · 52주 고점 대비 {_p(ks.get('from_52w_high'))}")
        lead = ks
    else:
        sp, nq, dj, sox = (_idx(f, s) for s in ("^GSPC", "^IXIC", "^DJI", "^SOX"))
        if sp:
            box.append(f"S&P500 {_p(sp['d1'])} ({sp['close']:,.0f})"
                       + (f" · 나스닥 {_p(nq['d1'])} ({nq['close']:,.0f})" if nq else "")
                       + (f" · 다우 {_p(dj['d1'])}" if dj and long else ""))
        if sox:
            box.append(f"필라델피아 반도체 {_p(sox['d1'])}"
                       + (f" · VIX {_idx(f, '^VIX')['close']:,.1f} {_p(_idx(f, '^VIX')['d1'])}" if _idx(f, "^VIX") else ""))
        mega = _join((f.get("us") or {}).get("megacaps"), key="d1", n=3 if long else 2)
        if mega:
            box.append("대장주 " + mega)
        ec = []
        try:
            import market_narrate as _N
            ec = _N.econ_lines(f)
        except Exception:
            pass
        opt += [f"경제 지표 {e}" for e in ec[:2]]
        lead = sp
    cause = cause_line(f)
    if cause:
        desc.append(cause)
    elif drv and lead:
        desc.append(f"{drv}가 지수를 {'끌어올렸습니다' if lead['d1'] >= 0 else '눌렀습니다'}.")
    if lead and bc and abs(lead["d1"]) >= 1:
        gap = bc["today"] - 50
        if (lead["d1"] > 0) and gap < 10:
            desc.append("지수는 크게 올랐지만 오른 종목 비율은 그만큼 넓지 않아 체감은 약합니다.")
        elif (lead["d1"] < 0) and gap > -10:
            desc.append("지수는 크게 내렸지만 내린 종목 비율은 그만큼 넓지 않습니다.")
    if long:
        for w in (f.get("why") or [])[:2]:
            if w.get("title"):
                opt.append(f"재료 “{w['title']}” — {w.get('source', '')} ({w.get('date', '')})")
    S.append((SECTIONS[0], box, desc[:2], opt))

    # ② 시장 체력
    box, desc, opt = [], [], []
    if bc:
        denom = (f"시총 1,000억+ {bc['universe']:,}종" if kr_mode else f"시총 $3억+ {bc['universe']:,}종") if bc.get("universe") else "대상 종목"
        box.append(f"오른 종목 {bc['today']}% ({denom}" + (f" 중 {bc['up_n']:,}종" if bc.get("up_n") is not None else "") + f" · {bc['n']}일 평균 {bc['avg']}%)")
    if hilo.get("nh") is not None:
        box.append(f"주간 52주 신고가 {hilo['nh']} · 신저가 {hilo['nl']} (확정 주 {str(hilo.get('week'))[5:]} 기준)")
    if kr_mode:
        fl = ctx.get("flow") or {}
        for mk, nm in (("KOSPI", "코스피"), ("KOSDAQ", "코스닥")):
            tdy = (fl.get("today") or {}).get(mk)
            if tdy and (long or mk == "KOSPI"):
                box.append(f"{nm} 외국인 {_eok(tdy.get('외국인'))} · 기관 {_eok(tdy.get('기관'))} · 개인 {_eok(tdy.get('개인'))} (오늘 잠정)")
        cum = (fl.get("foreign_cum") or {}).get("KOSPI") or {}
        if cum.get("d20") is not None:
            tdy = (fl.get("today") or {}).get("KOSPI") or {}
            who = "기관이 사서 올린 날입니다" if (tdy.get("기관") or 0) > 0 and (tdy.get("외국인") or 0) < 0 else \
                  "외국인이 사서 올린 날입니다" if (tdy.get("외국인") or 0) > 0 and (tdy.get("기관") or 0) < 0 else \
                  "외국인과 기관이 함께 산 날입니다" if (tdy.get("외국인") or 0) > 0 and (tdy.get("기관") or 0) > 0 else \
                  "외국인과 기관이 함께 판 날입니다" if (tdy.get("외국인") or 0) < 0 and (tdy.get("기관") or 0) < 0 else ""
            desc.append((who + ". " if who else "")
                        + f"외국인은 20일 누적 {_eok(cum['d20'])}로 아직 {'파는' if cum['d20'] < 0 else '사는'} 쪽입니다 ({str(cum.get('date'))[5:]} 기준).")
        cr = fl.get("credit")
        if cr:
            opt.append(f"신용잔고 {cr['tn']:,}조 ({str(cr['date'])[5:]} 기준 · 고점 대비 {_p(cr['from_peak'])})")
        ba = _kr(f).get("breadth_all") or {}
        if ba:
            opt.append(f"참고 전 종목 상승 {ba['up']:,} · 하락 {ba['down']:,} · 상한가 {ba.get('limit_up', 0)}")
    else:
        us = f.get("us") or {}
        if us.get("assets"):
            box.append("자산 " + " · ".join(f"{a['name']} {_p(a['d1'])}" for a in us["assets"][:4 if long else 3]))
        hy = f.get("hy") or {}
        if hy.get("close") is not None:
            opt.append(f"하이일드 스프레드 {hy['close']}% ({str(hy.get('date'))[5:]} 기준 · 회사채 위험 지표)")
        if bc:
            desc.append(f"오른 종목 비율은 {bc['n']}일 평균 {bc['avg']}%보다 {'높아 상승이 넓게 퍼졌습니다' if bc['today'] > bc['avg'] else '낮아 상승이 일부 종목에 몰렸습니다'}.")
    if hilo.get("nh") is not None and hilo.get("nl") is not None:
        if hilo["nl"] > hilo["nh"] and hilo.get("nl_over_nh_weeks", 0) >= 2:
            desc.append(f"신저가가 신고가보다 많은 주가 {hilo['nl_over_nh_weeks']}주째입니다.")
    S.append((SECTIONS[1], box, desc[:2], opt))

    # ③ 업종과 종목
    box, desc, opt = [], [], []
    src = _kr(f) if kr_mode else _us(f)
    sc = src.get("sectors") or []
    if sc:
        strong = [r for r in sc if r["ret"] > 0][:3 if long else 2]
        weak = [r for r in sc[::-1] if r["ret"] < 0][:2]
        if strong:
            box.append("강세 업종 " + _join(strong, n=len(strong)))
        if weak:
            box.append("약세 업종 " + _join(weak, n=len(weak)))
    if _join(src.get("top"), n=3 if long else 2):
        box.append("상승 상위 " + _join(src.get("top"), n=3 if long else 2))
    if _join([r for r in src.get("bottom") or [] if r["ret"] < 0], n=2):
        box.append("하락 상위 " + _join([r for r in src.get("bottom") or [] if r["ret"] < 0], n=2))
    if kr_mode:
        th = (_kr(f).get("themes_top") or [None])[0]
        if th and th["ret"] > 0:
            leads = _join(th.get("lead"), n=2)
            desc.append(f"{th['name']} 테마({_p(th['ret'])})가 강했습니다" + (f". {leads}가 대표 종목입니다." if leads else "."))
        tt = _named(_kr(f).get("turnover_top"))[:1]
        if tt:
            opt.append(f"거래대금 1위 {tt[0]['name']} {_p(tt[0]['ret'])} ({tt[0]['amt_b'] / 1e4:,.1f}조)")
        lu = [r for r in _named(_kr(f).get("featured")) if r.get("tag") == "상한가"]
        if lu:
            opt.append("상한가 " + ", ".join(r["name"] for r in lu[:3]))
    else:
        feat = _join(_us(f).get("featured"), n=3)
        if feat:
            opt.append("특징주 " + feat)
        if sc:
            desc.append(f"{sc[0]['name']} 업종이 가장 강했고, {sc[-1]['name']} 업종이 가장 약했습니다.")
    S.append((SECTIONS[2], box, desc[:1], opt))

    # ④ 신고가와 필터 종목
    box, desc, opt = [], [], []
    ik = (f.get("internals_kr") or {}) if kr_mode else _us(f)
    nh = ik.get("new_high_52w") or src.get("new_high_52w") or {}
    nl = ik.get("new_low_52w") or {}
    if nh.get("n") is not None:
        top = _join(nh.get("top"), n=3 if long else 2)
        box.append(f"오늘 종가 52주 신고가 {nh['n']}종" + (f" — {top}" if top else "")
                   + (f" · 신저가 {nl['n']}종" if nl.get("n") is not None and long else ""))
    pf = _perf(f)
    if pf and pf.get("avg") is not None:
        box.append(f"우리 필터 종목 평균 {_p(pf['avg'])} ({pf['asof']} 기준 · {pf['n']}종"
                   + (f" · 오른 종목 {pf['win_n']}종" if pf.get("win_n") is not None else "") + ")")
        if pf.get("best"):
            opt.append(f"필터 종목 중 가장 오른 종목 {pf['best']['name']} {_p(pf['best'].get('ret_pct'))} ({pf['asof']} 기준)")
    desc.append("신고가 종목 전체와 우리 필터 종목은 대시보드에서 볼 수 있습니다.")
    S.append((SECTIONS[3], box, desc, opt))

    # ⑤ 내 규칙과 내일
    box, desc, opt = [], [], []
    if kr_mode:
        gates = []
        for sym in ("^KS11", "^KQ11"):
            x = _idx(f, sym) or {}
            g = x.get("gate5w") or {}
            if g.get("on") is None:
                continue
            lg = g.get("live_gap")
            ma = x["close"] / (1 + lg / 100) if lg is not None and x.get("close") else None
            gates.append((x["name"], bool(g["on"]), ma, lg))
        if gates:
            on = [g for g in gates if g[1]]
            from live import v19_pause
            halted = bool(v19_pause.why())       # 2026-12-25 — 봇이 매수를 멈춘 동안 '매수 가능'이라고 쓰지 않는다
            head = "신규 매수 가능" if len(on) == len(gates) else "신규 매수 중지" if not on else "일부만 허용"
            parts = []
            for nm, is_on, ma, lg in gates:
                if ma and is_on != ((lg or 0) >= 0):
                    parts.append(f"{nm} 매수 {'가능' if is_on else '중지'}"
                                 + (f"(지난 금요일 5주선 {'위' if is_on else '아래'} · 오늘은 {ma:,.0f} {'위' if (lg or 0) >= 0 else '아래'})"
                                    if long else "(금요일 종가 판정)"))
                else:
                    parts.append(f"{nm} 매수 {'가능' if is_on else '중지'}"
                                 + (f"(5주선 {ma:,.0f} {'위' if (lg or 0) >= 0 else '아래'})" if ma else ""))
            if halted:
                box.append("지수 신호 — " + " · ".join(f"{nm} 5주선{f' {ma:,.0f}' if ma else ''} {'위' if (lg or 0) >= 0 else '아래'}" for nm, _, ma, lg in gates))
                desc.append("5주선(최근 5주 평균 가격) 위아래로 추세를 봅니다. 지금 자동매매는 신규 매수를 멈춘 상태입니다.")
            else:
                box.append(f"{head} — " + " · ".join(parts))
                desc.append("우리 규칙은 지수가 5주선(최근 5주 평균 가격) 위에서 금요일 종가로 마감해야 그 시장 종목을 새로 삽니다.")
        if pf:
            bits = []
            if pf.get("since") and pf.get("asof"):
                bits.append(f"{pf['since']} → {pf['asof']}")
            bits.append(f"보유 {pf['n']}종")
            if pf.get("worst_peak") is not None:
                bits.append(f"고점 대비 최대 {_p(pf['worst_peak'])}")
            box.append("전략 포트폴리오 " + " · ".join(bits) + f" ({pf['asof']} 기준)")
        lgd = ctx.get("ledger") or {}
        if lgd:
            opt.append(f"실전 계좌 오늘 평균 {_p(lgd['d1_avg'])} · 보유 {lgd['n']}종 · 오늘 체결 {lgd['trades_today']}건")
    else:
        gap = (f.get("verdict") or {}).get("core_gap_200d")
        if gap is not None:
            box.append(f"S&P500 200일선 {'위' if gap >= 0 else '아래'} ({_p(gap)}) — 장기 추세 {'상승' if gap >= 0 else '하락'} 참고 지표")
            desc.append("200일선은 최근 200거래일 평균 가격입니다. 미국은 실전 매매 규칙 없이 참고 지표만 봅니다.")
        if pf:
            box.append(f"전략 포트폴리오 보유 {pf['n']}종 ({pf['asof']} 기준)")
    cps = checkpoints
    if cps is None:
        try:
            import market_narrate as _N
            cps = _N.checkpoints(f)
        except Exception:
            cps = []
    if cps:
        box.append("내일 볼 것: " + ", ".join(cps[:3 if long else 1]))
    S.append((SECTIONS[4], box, desc[:1], opt))
    return S


def _render(f, platform, intro=None, checkpoints=None, extra_opt=0):
    long, _lo, _hi = PLATFORMS[platform]
    secs = _sections(f, long, checkpoints)
    # 길이 조절 — 선택 줄을 순서대로 넣는다(긴 버전은 전부, 짧은 버전은 하한을 채울 만큼만)
    opts = [(i, o) for i, s in enumerate(secs) for o in s[3]]
    take = opts if long else opts[:extra_opt]
    chosen = {}
    for i, o in take:
        chosen.setdefault(i, []).append(o)
    lead = _idx(f, "^KS11" if f.get("kind") == "kr" else "^GSPC")
    asof = (lead or {}).get("date") or str(f.get("generated") or "")[:10]
    src = "KRX·네이버 금융" if f.get("kind") == "kr" else "Yahoo Finance"
    cta = (f"필터 종목·실전 기록은 대시보드에서 무료로 볼 수 있습니다: {SITE_URL}?src={platform}"
           if long else f"필터 종목·실전 기록 무료: {SITE_URL}?src={platform}")
    foot = f"※ 기준 {asof} 종가 · 출처 {src} · 투자 권유 아님"
    L = []
    if long:
        L += [f"**{intro or headline(f)}**", ""]
        for i, (title, box, desc, _o) in enumerate(secs):
            L.append(f"### {title}")
            L += [f"> {b}" for b in box]
            L += [f"> {o}" for o in chosen.get(i, [])]
            if desc:
                L += ["", " ".join(desc)]
            L.append("")
        L += [cta, foot]
    else:
        L += [intro or headline(f), ""]
        for i, (title, box, desc, _o) in enumerate(secs):
            L.append(f"▸ {title}")
            L += box
            L += chosen.get(i, [])
            if desc:
                L.append(" ".join(desc))
            L.append("")
        L += [cta, foot]
    return "\n".join(L).strip()


_OPT_DROP = ("재료 “", "참고 전 종목", "신용잔고", "경제 지표", "하이일드", "5일 ", "거래대금 1위", "상한가 ", "특징주 ")


def post(f, platform="site", intro=None, checkpoints=None):
    """플랫폼별 게시글 한 편. 길이 범위를 벗어나면 선택 줄 → 설명 줄 순으로 조절한다.
    핵심 박스·제목·CTA·출처는 지우지 않는다."""
    if platform not in PLATFORMS:
        raise ValueError(f"모르는 플랫폼: {platform} ({', '.join(PLATFORMS)})")
    long, lo, hi = PLATFORMS[platform]
    txt = _render(f, platform, intro, checkpoints)
    if not long and len(txt) < lo:
        for n in range(1, 12):
            cand = _render(f, platform, intro, checkpoints, extra_opt=n)
            if len(cand) > hi:
                break
            txt = cand
            if len(txt) >= lo:
                break
    if len(txt) > hi:
        desc = {" ".join(s[2]) for s in _sections(f, long, checkpoints) if s[2]}
        lines = txt.splitlines()
        for key in _OPT_DROP:
            for i, ln in enumerate(lines):
                if len(txt) <= hi:
                    break
                if key in ln and "src=" not in ln:
                    lines[i] = ""
                    txt = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
                    lines = txt.splitlines()
        for i in range(len(lines) - 1, -1, -1):
            if len(txt) <= hi:
                break
            if lines[i] in desc:
                first = lines[i].split(". ")[0] + "."
                lines[i] = first if len(first) < len(lines[i]) and len(txt) - (len(lines[i]) - len(first)) <= hi else ""
                txt = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
                lines = txt.splitlines()
    return txt


def platform_posts(f):
    """{threads, instagram, naver, site} — 같은 재료, 플랫폼별 길이·추적 파라미터만 다르다."""
    return {p: post(f, p) for p in PLATFORMS}
