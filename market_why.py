"""시황의 '왜' — 그날 가장 큰 움직임에 붙일 뉴스 제목과 출처(2026-11-24 차니: "이유 붙이면 당연히 좋죠").

원칙
- **요약하지 않는다.** 뉴스 제목을 그대로, 언론사 이름과 함께 붙인다. 지어낼 여지를 없앤다.
- 리포트 날짜 기준 36시간 안에 나온 기사만. 못 찾으면 비운다(빈칸이 틀린 이유보다 낫다).
- 출처: Google News RSS(한국어). 해외 서버(GitHub Actions)에서 닿는다.
"""
import html
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

import requests

_JUNK = re.compile(r"\[포토\]|\[사진\]|\[영상\]|광고|이벤트|무료|리딩방|급등주 추천|특징주 TOP|오늘의 운세|\[공시\]|코인|비트코인 시세")
_UA = {"User-Agent": "Mozilla/5.0 (market-report)"}


def _rss(q: str, hours=36, timeout=12, lang="ko", on: str | None = None) -> list:
    """구글 뉴스 RSS. `hours` 는 **지금부터** 거슬러 센 창이고, `on` 은 **그 날짜(KST)** 만 남긴다.

    ⚠️ 2026-12-16 #6 — 창이 실행 시각에 매달려 있었다. 리포트가 다루는 장의 날짜와
    실행 시각이 갈리면(늦은 재실행·MR_PREVIEW·휴장 다음 날) 어제 기사가 오늘 재료로
    붙는다. 날짜를 알면 날짜로 자른다 — 창보다 이 쪽이 틀릴 수 없다.
    """
    loc = "&hl=ko&gl=KR&ceid=KR:ko" if lang == "ko" else "&hl=en-US&gl=US&ceid=US:en"
    url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:2d") + loc
    r = requests.get(url, headers=_UA, timeout=timeout)
    r.raise_for_status()
    now = datetime.now(timezone.utc)
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        t = html.unescape(it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and t.endswith(" - " + src):
            t = t[: -len(" - " + src)].strip()
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            continue
        kst = dt.astimezone(timezone(timedelta(hours=9)))
        if on and str(kst.date()) != str(on)[:10]:
            continue
        if now - dt > timedelta(hours=hours) or _JUNK.search(t) or len(t) < 12:
            continue
        out.append(dict(title=t, source=src or "-", url=it.findtext("link"), date=kst.strftime("%m-%d %H:%M")))
    return out


_UPW = ("급등", "상승", "강세", "랠리", "반등", "치솟", "↑")
_DNW = ("급락", "하락", "약세", "폭락", "추락", "↓")


# 2026-11-26 차니: "'왜'에 대한 얘기가 전혀 없음 — PCE 예상 상회로 나스닥 -4%까지 갔다가 살아 돌아왔는데"
#   '뉴욕증시 혼조 마감' 같은 결과 기사보다 원인 단어가 든 제목을 먼저 고른다.
_CAUSE = re.compile(r"숏|공매도|청산|커버링|버리|반전|PCE|CPI|PPI|물가|고용|실업|금리|연준|Fed|파월|FOMC|국채|관세|실적|가이던스|전망|우려|기대|쇼크|예상|"
                    r"반발|매수세|저가|반등|낙폭|회복|장중|급반등|만회|지정학|전쟁|협상|규제")


def _pick(items, must=(), sign=None, prefer=None):
    """제목에 must 단어가 든 기사 하나. sign(+1/-1)이 있으면 **지수와 같은 방향**을 먼저 고른다.

    2026-11-25 — 엔비디아 -5.9% 날에 전날 '31% 급등' 기사가 붙었다(날짜 창 36시간 + 방향 무검사).
    ⚠️ 2026-12-16 #6 — 그때 넣은 게이트는 **반대 방향만 버렸다.** 방향 낱말이 아예 없는
    제목은 그냥 통과한다. 그래서 코스피 +0.59% 인 날에 'AI 규제 우려에…코스피, 5000선
    턱걸이 마감' 이 재료로 뽑혔다 — 같은 날 '0.59% 상승 반전…5,039.69 마감' 기사가
    목록에 있는데도('턱걸이' 는 상승도 하락도 아니라 게이트를 그대로 지나간다).
    이제 **고르는 순서**가 있다:
      ① 지수와 같은 방향을 말하는 제목   ② 방향을 말하지 않는 제목   (반대 방향은 버린다)
    같은 등급 안에서는 원인 낱말(prefer)이 든 제목이 먼저다 — 결과 기사보다 원인 기사가 낫다.
    """
    cand = []
    for it in items:
        if must and not any(m in it["title"] for m in must):
            continue
        up = any(w in it["title"] for w in _UPW)
        dn = any(w in it["title"] for w in _DNW)
        same = None
        if sign:
            if sign > 0 and dn and not up:
                continue
            if sign < 0 and up and not dn:
                continue
            same = (up if sign > 0 else dn)
        cand.append((0 if (same or sign is None) else 1,                       # ① 방향 일치 먼저
                     0 if (prefer is not None and prefer.search(it["title"])) else 1,   # ② 원인 낱말
                     len(cand), it))
    cand.sort(key=lambda x: x[:3])
    return cand[0][3] if cand else None


def find(targets: list, on: str | None = None) -> list:
    """targets = [(라벨, 검색어, 제목에 있어야 할 단어들, 시간 창(h), 방향 ±1|None)] → [{label, title, source, url, date}].

    `on` = 리포트가 다루는 장의 날짜(KST). 주면 그날 기사만 본다 (2026-12-16 #6).
    """
    out = []
    seen = set()
    for label, q, must, hours, sign in targets:
        try:
            items = [x for x in _rss(q, hours=hours, on=on) if x["title"] not in seen]
            it = _pick(items, must, sign, prefer=_CAUSE)
        except Exception as e:
            print(f"  이유 뉴스 실패({q}):", str(e)[:80])
            it = None
        if it:
            seen.add(it["title"])
            out.append(dict(label=label, **it))
        time.sleep(0.5)
    return out


def headlines(f: dict, n=14) -> list:
    """해설용 기사 제목 묶음 — 그날 시장 기사 여러 개(원인 단어 든 것 먼저). 2026-11-26 '재료 설명이 없다'(차니).
    2026-11-28 — 8개·마감 기사만으로는 장중 반전의 원인(PCE 부진 → 버리 숏 청산 반등)이 빠졌다.
    반전·급변 기사 + 그날 나온 경제지표 이름 + (미국판) 영어 기사까지 모아 14개."""
    q, hours = ("뉴욕증시", 12) if f.get("kind") != "kr" else ("코스피", 9)
    out, seen = [], set()
    econ = [r.get("name", "") for r in (((f.get("ctx") or {}).get("econ") or {}).get("today") or [])][:2]
    qs = [q + " 마감", q + " 장중", q + " 이유", q + " 반등", q + " 급락"] + [f"{e.split('(')[0].strip()} {q}" for e in econ if e]
    for qq in qs:
        try:
            for it in _rss(qq, hours=hours):
                if it["title"] not in seen:
                    seen.add(it["title"])
                    out.append(it)
        except Exception as e:
            print(f"  해설용 기사 실패({qq}):", str(e)[:60])
        time.sleep(0.4)
    if f.get("kind") != "kr":                       # 미국 장 원인은 영어 기사가 먼저·자세히 쓴다
        try:
            for it in headlines_en(n=6, hours=hours):
                if it["title"] not in seen:
                    seen.add(it["title"])
                    out.append(it)
        except Exception as e:
            print("  영어 기사 실패:", str(e)[:60])
    out.sort(key=lambda it: not (_CAUSE.search(it["title"]) or _CAUSE_EN.search(it["title"])))
    return out[:n]


def targets_for(f: dict) -> list:
    """리포트 사실에서 '이유를 붙일 대상'을 고른다 — 지수 하나 + 가장 큰 움직임 1~2개."""
    kind = f.get("kind")
    T = []
    if kind == "kr":
        ks = next((x for x in f.get("indices") or [] if x.get("sym") == "^KS11"), {})
        if ks.get("d1") is not None:
            T.append(("코스피", "코스피 마감", ("코스피",), 9, 1 if ks["d1"] > 0 else -1))   # 한국 장 09~15:30 → 07시 이후 기사
            if ks.get("lo_pct") is not None and (ks["d1"] - ks["lo_pct"] >= 1.5 or ks.get("hi_pct", 0) - ks["d1"] >= 1.5):
                T.append(("장중 흐름", "코스피 장중", ("코스피", "장중"), 9, None))
        kr = (f.get("stocks") or {}).get("KR") or {}
        th = (kr.get("themes_top") or [{}])[0]
        if th.get("name") and abs(th.get("ret") or 0) >= 3:
            lead = (th.get("lead") or [{}])[0].get("name")
            T.append((f"{th['name']} 테마", f"{lead or th['name']} 주가", tuple(x for x in (lead, th["name"].split("/")[0]) if x),
                      9, 1 if th["ret"] > 0 else -1))
    else:
        # 미국 장 = KST 23:30~06:00 → 발행(06:10) 기준 12시간 안 기사만. 지수는 혼조가 흔해 방향 검사 안 함
        T.append(("뉴욕증시", "뉴욕증시 마감", ("뉴욕증시", "다우", "나스닥", "S&P"), 12, None))
        # 장중에 크게 흔들린 날은 그 이유를 한 번 더 — '장중' 기사
        nq = next((x for x in f.get("indices") or [] if x.get("sym") == "^IXIC"), {})
        if nq.get("lo_pct") is not None and nq.get("d1") is not None and (nq["d1"] - nq["lo_pct"] >= 1.5 or nq.get("hi_pct", 0) - nq["d1"] >= 1.5):
            T.append(("장중 흐름", "뉴욕증시 장중 나스닥", ("나스닥", "뉴욕증시", "장중"), 12, None))
        mc = (f.get("us") or {}).get("megacaps") or []
        big = max(mc, key=lambda r: abs(r.get("d1") or 0), default=None)
        if big and abs(big.get("d1") or 0) >= 5:
            T.append((big["name"], f"{big['name']} 주가", (big["name"],), 12, 1 if big["d1"] > 0 else -1))
    return T


if __name__ == "__main__":
    import json, sys
    f = json.load(open("results/market_report.json", encoding="utf-8"))[f"latest_{sys.argv[1] if len(sys.argv) > 1 else 'kr'}"]["facts"]
    print(json.dumps(find(targets_for(f)), ensure_ascii=False, indent=1))


_CAUSE_EN = re.compile(r"short|cover|Burry|PCE|CPI|inflation|jobs|payroll|yield|Fed|Powell|rate|tariff|earnings|guidance|AI|selloff|rebound|"
                       r"rally|intraday|reverse|recover|slump|surge|plunge|data|treasur", re.I)


def headlines_en(n=8, hours=12) -> list:
    """English headlines for the US close (global edition)."""
    out, seen = [], set()
    for q in ("stock market today", "stocks close Nasdaq", "Wall Street stocks"):
        try:
            for it in _rss(q, hours=hours, lang="en"):
                if it["title"] not in seen:
                    seen.add(it["title"])
                    out.append(it)
        except Exception as e:
            print(f"  EN headlines failed({q}):", str(e)[:60])
        time.sleep(0.4)
    out.sort(key=lambda it: not _CAUSE_EN.search(it["title"]))
    return out[:n]
