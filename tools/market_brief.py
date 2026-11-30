# -*- coding: utf-8 -*-
"""종합 탭 요약을 한 번에 출력 — 시장·매매 판단 전에 **반드시 먼저** 실행 (2026-12-01, 차니).

왜: 종합 탭(지수·시장 폭·수급·업종·테마·신고가·특징주·실전 원장)이 매일 만들어지는데,
Claude 가 매매 판단을 하면서 토요일 계획표(지난 금요일 종가)와 원장만 보고 오늘 시장을 빼먹었다
(11-30: 코스피 +4.9%·반도체 +9%·보유 엑스게이트 +26.7% 를 모른 채 '코스피 5주선 아래'·이관 종목 판정을 함).
원천은 results/market_report.json — 종합 탭이 그리는 것과 같은 사실에서 규칙으로 쓴 문장(AI 문장 아님).

  python tools/market_brief.py          # 한국 마감 + 미국 마감
  python tools/market_brief.py kr       # 한국만
원격(코드 세션·채팅): https://raw.githubusercontent.com/pcy604/stock-dashboard/main/results/market_report.json
"""
import json, os, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(which=("kr", "daily")):
    r = json.load(open(os.path.join(BASE, "results", "market_report.json"), encoding="utf-8"))
    for k in which:
        x = r.get(f"latest_{k}") or {}
        print(f"\n===== {k} · 기준 {x.get('date')} · 작성 {x.get('generated')} · {x.get('engine')} =====")
        print(x.get("markdown") or "(없음)")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(tuple(x if x != "us" else "daily" for x in a) or ("kr", "daily"))
