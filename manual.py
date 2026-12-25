# -*- coding: utf-8 -*-
"""📘 사용법·전체 설명서의 단일 원천 (2026-11-14).

화면 '사용법' 패널(개요 · 운용 루틴 · 설명서)과 PDF(docs/manual.pdf)가 전부 이 파일에서 나온다.
2026-11-15 2차: 공개 = 개요 · 운용 루틴 · 설명서(실전 규칙 · 데이터 · 텔레그램 봇). 3차: 규칙 명세 문체(구어체·질문형 제거)·자동매매 언급 제거.
  개선 내역 · 검증·한계는 비공개(경영실, INTERNAL) · 용어 절과 '지키는 원칙' 카드는 삭제.
같은 내용을 두 곳에 쓰지 않는다 — 옛 GUIDE.md 는 화면이 바뀔 때마다 낡았다('검은 배너'·'이번 주 할 일'·'12종 카드').

자동으로 따라오는 것(손으로 안 고친다):
  · 실전 규칙 값        ← live/plan.py RULE
  · 갱신 시각           ← .github/workflows/*.yml cron(UTC → KST)
  · 데이터 마지막 갱신   ← data_freshness.statuses()(파일 안의 날짜, 화면에서만 — PDF 는 주기만)
  · 개선 내역(비공개)   ← docs/release_notes.json (화면이 바뀌는 작업마다 한 줄 — CLAUDE.md 규칙)
  · PDF                 ← manual-pdf 워크플로가 위 파일이 바뀔 때마다 다시 만든다
손으로 고치는 것: 아래 LEAD·CAPS·ROUTINES·DATA_FLOW·BOT_CMDS·DROPPED 문구. 고치면 화면·PDF 가 같이 바뀐다.

공개 문서다 — 운영자 이름·계좌 금액·실행 인프라·사용자 수·마케팅 계획은 넣지 않는다(tests/test_manual.py 가 금칙어 검사).
streamlit 을 import 하지 않는다(CI 에서 PDF 만 만들 때도 돌아야 한다).
"""
from __future__ import annotations

import ast
import html
import json
import re
from pathlib import Path
import brand as _BRAND

ROOT = Path(__file__).resolve().parent
VERSION = '2026-12-26a'
SITE = 'https://stockstudian.streamlit.app/'
BOT = _BRAND.URL

# 신뢰 등급: g=실전 규칙(봇이 실제로 쓰는 것) · y=참고(검증 중·판단 보조) · k=사실(가공 없는 목록)
TAG_TXT = {'g': '핵심', 'y': '참고', 'k': '사실'}
TAG_DESC = {'g': '먼저 확인할 항목', 'y': '검증 중 · 해석 보조 지표', 'k': '원자료(가격·재무·공시)'}

# 첫 문장 = 실전 규칙 요약(규칙 명세 문체 — 명령형·구어체 금지). 자동매매·운영자 매매 언급은 공개 문구에서 뺀다
# (따라 하기 요청·규제 노출 — 2026-11-15 차니 결정).
# 2026-11-16 4차: 리드 = 프로젝트 목표(TSR 최대 · MDD 최소)를 한 문장으로, 근거는 백테스트 숫자(자동)로.
LEAD = "수익은 시장보다 크게, 낙폭은 시장보다 작게."
LEAD_SUB = "이 사이트가 지향하는 목표입니다. 백테스트 수치는 상장폐지 종목과 거래비용을 포함한 과거 성적이며, 앞으로의 수익을 보장하지 않습니다."

# (탭 이름, 답하는 질문, 한 줄 요약, [(기능, 등급)]) — 탭 이름은 dashboard._MAIN_TABS 와 글자까지 같아야 버튼이 작동한다
# 2026-12-26 — 카드에는 ' — ' 앞 이름만 나온다. 한 줄에 들어가게 짧게 쓰고 설명은 뒤에(PDF '탭별 기능'에 나온다).
CAPS = [
    ("🏠 종합", "오늘 시장은 어떤가", "", [
        ("주간 시장 신호 — 코스피·코스닥 주봉 종가가 {kr_ix_weeks}주선 위인지 아래인지", 'g'),
        ("글로벌 마켓 14종 — 일·주·월 등락 · 3개월 추이", 'k'),
        ("히트맵 · 시총 상위 — 한국·미국 · 일간·주간·월간·기간 설정", 'k'),
        ("신고가 · 수급 · 신용잔고 — 신고가·신저가, 상승 종목 비율, 투자자별 순매수(한국)", 'y'),
        ("업종 · 테마 · 특징주 — 많이 오르고 내린 묶음과 종목", 'k')]),
    ("🌍 매크로", "돈의 흐름과 경기는 어디쯤인가", "", [
        ("세계 증시 순위 — 나라별 상대강도", 'k'),
        ("유동성 · 경기 — 유동성 축과 경기 축(선행·동행)", 'y'),
        ("국면 지도 — 4계절·코스톨라니 달걀 · 판정 근거 · 신호 적중 이력", 'y'),
        ("금리 · 물가 — 정책금리 · 10년 국채 · 수익률곡선 · 물가 · 유동성", 'k'),
        ("한국 수급 · 신용 — 투자자별 매매와 신용잔고", 'k')]),
    ("🧭 종목 발굴", "어떤 종목을 볼까", "", [
        ("시총 · 상승률 상위 — 한국·미국 전체 또는 시장별", 'k'),
        ("52주 신고가 — 주별 신고가 종목", 'k'),
        ("이익가속 — 이익 증가 속도가 빨라진 종목", 'k'),
        ("흑자전환 — 적자에서 흑자로 바뀐 종목", 'k'),
        ("가치 발굴 — 한국 종목", 'k')]),
    ("🔍 지수/종목 분석", "이 종목, 이 지수는 어떤가", "", [
        ("결론 — 4축 카드(누르면 해당 자리로) · 한 장 요약 · 매도 점검(RS 70 · 고점 대비 −{stop}% · 지수 주봉선 · 컨센서스)", 'y'),
        ("펀더멘탈 — 분기 매출·영업이익 증가율·이익률 · 기업 요약 · 사업부문 · 재무제표 · 컨센서스 추세", 'y'),
        ("밸류에이션 — PER·PBR 밴드 · 목표주가 범위 · 재무 지표", 'y'),
        ("히스토리 — 차트 · 상승·하락 사이클 · 낙폭 매수 백테스트 · 월별 계절성", 'y'),
        ("수급·업종 — RS · 업종 내 순위 · 외국인·기관(한국) · 잠재 희석 · 내부자 거래", 'y'),
        ("지수 분석 — 14개 지수·자산 차트 · PER·PBR·CAPE 의 과거 대비 위치 · 구성 종목 비중", 'k')]),
    ("🛡️ 내 포트폴리오", "내 보유 종목은 괜찮은가", "", [
        ("총자산 · 수익률 — 원금 대비 수익률·평가손익·최대 낙폭·현금 비중 · 종목별 잔고", 'k'),
        ("손절선 · 비중 점검 — 보유 중 고점 대비 −{stop}% · 종목당 비중 한도 {cap}%", 'g'),
        ("계정별 저장 — 화면 오른쪽 위에서 구글로 로그인하면 이 탭이 생긴다", 'k'),
        ("텔레그램 연동 — 보유 종목 알림", 'k')]),
    # 여기 숫자로 매매하지 않는다 — 성과와 한계를 같이 보여 주는 화면이라 전부 'y'(참고)다.
    ("🔬 연구실", "과거에는 어떤 조건이 통했나", "", [
        ("백테스트 결과 — 측정한 전략 전부를 수익 × 낙폭 그래프 하나에. 기간·시장·조건 조합으로 좁히고, 점을 누르면 그 전략의 조건과 성적이 나온다", 'y'),
        ("팩터별 성적 — 'PER 10~15배'처럼 조건 하나만 썼을 때의 구간별 성적", 'y'),
        ("직접 돌리기 — 조건·보유 종목 수·손절 폭을 정해 그 자리에서 백테스트. 매도가 30건보다 적으면 판단을 보류한다", 'y'),
        ("종목 심층 분석 — 2배 오른 종목의 공통점과 그 조건으로 샀을 때의 결과", 'y'),
        ("해석과 한계 — 측정 방법 · 우연히 뽑힌 전략일 확률 점검", 'y')]),
    ("💬 VOC", "불편한 점, 바라는 기능", "", [
        ("의견 보내기 — 로그인 없이 가능", 'k'),
        ("화면 캡처 첨부 — Ctrl+V 붙여넣기 · 최대 3장", 'k'),
        ("처리 상태 · 답변 — 접수 → 검토 → 진행 → 완료", 'k')]),
]

# 2026-11-16 4차: 짧은 주기 → 긴 주기(일간 → 주간 → 분기), 수시 항목은 마지막에 다른 상자(kind='o').
# 텔레그램을 쓰지 않는 사람도 따라 할 수 있게 사이트 화면만으로 적는다.
# 2026-12-26 — 특정 매매 규칙(손절 후 매도·RS 탈락)을 지시하던 줄을 뺐다. 실전 규칙이 정해지기 전이고, 여기는 '어느 화면을 보나'만 적는다.
ROUTINES = [
    ("매일 · 한국 오후 4시, 미국 다음 날 오전 7시부터", "오늘 시장 확인", 'r', [
        "🏠 종합 — 오늘 오른 업종과 종목",
        "🌍 매크로 — 금리 · 세계 증시 순위",
        "🛡️ 내 포트폴리오(로그인) — 손절선에 닿은 종목"]),
    ("매주 · 주말", "다음 주 준비", 'r', [
        "🏠 종합 — 주간 시장 신호",
        "🧭 종목 발굴 — 새로 올라온 52주 신고가 · 이익가속",
        "🔍 지수/종목 분석 — 관심 종목의 결론과 매도 점검"]),
    ("분기 · 실적 시즌", "실적 변화 확인", 'r', [
        "보유 종목의 실적 발표일",
        "🧭 종목 발굴 — 이익가속 · 흑자전환 목록",
        "🔍 지수/종목 분석 — 펀더멘탈"]),
    ("궁금할 때", "종목 · 시장 들여다보기", 'o', [
        "🔍 지수/종목 분석 — 종목 이름이나 티커로 검색",
        "🌍 매크로 — 금리 · 유동성 · 경기",
        "🔬 연구실 — 떠오른 조건을 과거 주가로 시험"]),
]

# 데이터(2026-11-15): 출처 → 항목 → 갱신 시점 → 마지막 갱신(data_freshness 의 파일 안 날짜).
# (출처, [(항목, 갱신 시점(문자열) 또는 워크플로 이름들, data_freshness 경로 또는 None, 한계)])
# 2026-12-26 — 시점은 예약 시각이 아니라 **실제로 파일이 바뀐 시각**이다. 예약(cron)을 그대로 옮겼더니 '17:47' 이라 적힌 수급이
#   새벽 1시에 바뀌었다(GitHub 예약은 몇 시간씩 밀린다). 12-23~25 커밋 시각·12월 실행 기록으로 쟀다.
DATA_FLOW = [
    ("네이버 금융 · KRX", [
        ("한국 가격 · 시총 · RS", "평일 오전 7시경", 'results/screener_latest.json', "전일 종가 기준"),
        ("한국 투자자별 매매 · 신용잔고", "평일 낮 12시 · 새벽 1시경", 'results/kr_flow.json', ""),
        ("한국 컨센서스", "주 1회(월요일)", 'results/consensus_history.jsonl', ""),
        ("업종 · 테마", "주 1회(일요일 밤)", 'data/sector_detail.json', "시장에서 흔히 쓰는 분류"),
    ]),
    ("DART · 네이버", [
        ("한국 분기 재무", "새 실적이 나온 날", 'data/kr_fundamentals_q.parquet', "DART 접속이 안 되면 네이버 기업분석으로 보충"),
        ("한국 재무(시총 상위)", "평일 오전 7시경", 'results/value_kr.json', ""),
    ]),
    ("SEC EDGAR", [
        ("미국 분기 재무", "평일 낮 12시경", 'results/fund_snapshot.json', "실적 발표 후 공시까지 1~3주 걸리는 회사도 있음"),
        ("미국 주식수", "주 1회(월요일)", 'data/us_shares.csv', ""),
    ]),
    ("Yahoo Finance", [
        ("미국 가격 · 시총", "평일 오전 7시경", 'data/us_marketcap.csv', "받지 못한 종목은 빈칸"),
    ]),
    ("FRED · 미 연준", [
        ("금리 · 물가 · 신용 스프레드", "월~토 낮 12시경", 'data/research/macro_long_fred.parquet', "하루 늦은 값"),
    ]),
    ("World Bank", [
        ("국가별 증시 시가총액", "매월 2일", None, "연간 통계"),
    ]),
    ("STOCK STUDIAN 계산", [
        ("한국 시황 리포트", "평일 오후 4시경", 'results/market_report.json', "한국 장 마감 후"),
        ("미국 시황 리포트", "화~토 오전 6시 30분경", 'results/market_report.json', "미국 장 마감 후"),
        ("이익가속 종목", "주 1회(주말)", 'results/leaders_accel.json', "금요일 종가 기준"),
    ]),
    ("Google Gemini · Groq (AI)", [
        ("시황 해설 · 기업 요약 · AI 질문 문장", "리포트를 만들 때", None, "숫자는 규칙으로 계산, 문장만 AI가 씀"),
    ]),
]

# 텔레그램 봇 — 이름은 tg_link 한 곳에서. 문구는 buza-bot bot.py WELCOME 과 맞춘다.
# 2026-12-26 — /report 는 미국만(한국은 개선 중, 봇 안내와 같다) · 종목 이름만 보내면 버튼이 뜬다(12-23 봇 추가).
BOT_STEPS = [
    ("1", "봇 열기", "위 주소를 누르고 '시작'을 누릅니다."),
    ("2", "종목 이름 보내기", "예: 삼성전자 · 005930 · TSLA"),
    ("3", "버튼 누르기", "감시를 등록하면 공시와 주요 뉴스가 옵니다."),
]
BOT_CMDS = [
    ("알림 받기", [
        ("/watch 종목", "공시는 나오는 대로 · 주요 뉴스는 오전 8시와 오후 8시 요약(없으면 보내지 않음) · 한국 종목은 수급 포함"),
        ("/watchlist · /unwatch 종목", "감시 중인 종목 보기 · 감시 해제"),
        ("/market on", "장 마감 시황 자동 받기 · 끄기는 /market off"),
        ("/settings", "뉴스 받는 시각 · 시간대 · 언어 바꾸기")]),
    ("바로 보기", [
        ("/market", "가장 최근 장 마감 시황(한국은 오후 4시경, 미국은 다음 날 오전부터)"),
        ("/dashboard 종목", "종목 분석 결론 카드"),
        ("/report 티커", "기업 개요 · 사업부문 · 재무 · 경쟁사 리포트. 미국 종목만 · 처음 요청한 종목은 3~5분 걸림")]),
    ("유튜브 요약", [
        ("유튜브 링크 보내기", "영상 요약"),
        ("/add 채널주소", "채널 구독 — 새 영상 자동 요약")]),
]

FLOW = [
    ("① 원천", ["가격·시총 — 네이버·KRX·Yahoo", "재무·공시 — DART·SEC EDGAR", "매크로·수급 — FRED·네이버"]),
    ("② 가공 · 점검", ["RS·증가율·PER 을 한 곳에서 계산", "매일 기준값과 대조해 오류 점검"]),
    ("③ 화면", ["🏠 종합 — 시장", "🧭 종목 발굴 → 🔍 지수/종목 분석", "🔬 연구실 — 과거 성적"]),
    ("④ 알림", [f"텔레그램 봇 {_BRAND.AT}", "장 마감 시황 · 관심 종목 공시"]),
]

METHOD = [
    ("사전 등록", "결과를 보기 전에 합격 기준을 저장소에 먼저 커밋. 기준을 사후에 바꾸지 않음."),
    ("학습 · 검증 분할", "앞 구간에서 고른 규칙을 뒤 구간에서 다시 측정. 한국에서 통과한 규칙은 미국(독립 표본)에서도 확인."),
    ("현실 반영", "상장폐지 종목 포함 · 수정주가 · 비용 0.3%(살 때 · 팔 때 각각) · 주봉 종가 신호 → 다음 주 시가 체결 · 손절은 매일 종가 판정 → 다음 거래일 시가."),
    ("성적이 나쁜 신호도 표시", "기각된 규칙은 지우지 않고 '참고·불합격'으로 남김."),
]
LIMITS = [
    "과거 성적은 미래를 보장하지 않습니다. 같은 기간에 규칙을 여러 번 시험하면 우연히 좋은 조합을 고를 위험(과적합)이 남습니다.",
    "한국 분기 재무가 2016년부터라 백테스트는 2017-06 부터입니다 — 하락장 표본이 적습니다.",
    "손절은 하루 1회 판정 — 장중 급락 때는 정한 폭보다 깊게 체결될 수 있습니다.",
    "백테스트 매수는 다음 주 첫 시가 체결 가정 — 소액 계좌의 정수 주문·호가 차이는 반영되지 않습니다.",
    "가격은 전일 종가 기준입니다. 실시간 시세가 아닙니다.",
]

# 해보고 버린 것 (시기, 시도, 결과)
DROPPED = [
    ("2026-11", "미국에 같은 규칙 적용", "S&P500(배당 포함)에 못 미침 → 실전은 한국 단독"),
    ("2026-11", "지수 신호로 현금 비중 확대(96조합)", "합격 0 — 낙폭 개선보다 수익 손실이 큼. 방어는 종목 손절이 이미 수행"),
    ("2026-11", "과열 고점(클라이맥스) 매도", "검증 구간에서 악화 — 과열은 고점이 아니라 변동성 확대"),
    ("2026-11", "손절 후 무조건 재매수 · 월 1회 매수 · 52주 신고가 주에만 매수", "셋 다 불합격(신고가 필터는 미국에서 재현 안 됨)"),
    ("2026-11", "RS 변화·가속 지표(8종)", "전부 불합격 — RS 수준 자체가 가장 나음"),
    ("2026-10", "사이클 국면으로 비중 조절", "4계절·경고 3종 모두 비중 규칙으로는 통과 못 함 → 표시만"),
    ("2026-10", "이긴 종목에 좁은 추적 손절", "측정한 모든 폭에서 안 파는 것보다 나쁨 → 고점 −20% + RS 탈락으로 정리"),
    ("2026-09", "급등 + 거래량 규칙", "대상승의 출발점을 못 잡아 폐기"),
]

DISCLAIMER = ("정보 도구이며 투자 권유가 아닙니다 · 모든 백테스트 수치는 과거 성적이며 실현 수익이 아닙니다 · "
              "운영자는 화면에 나온 종목을 보유하고 있을 수 있습니다")

# 공개 문서에 나오면 안 되는 말 — tests/test_manual.py
FORBIDDEN = ['차니', '박찬의', '오버라이드', '노트북', '30만', '100만원', '경영실', '허용 IP', 'ledger']
# 2026-12-21 '연구실' 은 공개 탭 이름이 되어 금칙어에서 뺐다(🔭 전수 탐색 + 🔬 연구실 통합).


# ── 자동 원천 ──────────────────────────────────────────────────────────
def rule() -> dict:
    """live/plan.py 의 RULE 을 import 없이 읽는다(그 모듈은 pandas·원장을 건드린다)."""
    try:
        tree = ast.parse((ROOT / 'live' / 'plan.py').read_text(encoding='utf-8'))
        for n in tree.body:
            if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'RULE':
                return {k.arg: ast.literal_eval(k.value) for k in n.value.keywords}
    except Exception:
        pass
    return {}


def _n(x) -> str:
    """0.5 → '50', 0.2 → '20' (퍼센트 정수)."""
    return f"{x * 100:.0f}"


def ctx() -> dict:
    r = rule()
    if not r:
        return dict(rs_min='-', slots='-', stop='-', cap='-', rs_exit='-', first='-', adds='-', kr_mc='-', ma_weeks='-', kr_ix_weeks='-')
    adds = ' · '.join(f"+{_n(a)}%" for a, _ in r['add_steps'])
    sz = {_n(b) for _, b in r['add_steps']}
    adds += f"에서 {sz.pop()}%씩 추가" if len(sz) == 1 else "에서 추가"
    return dict(rs_min=r['rs_min'], slots=r['slots'], stop=_n(r['stop']), cap=_n(r['cap']), rs_exit=r['rs_exit'],
                first=_n(r['first']), adds=adds, kr_mc=f"{r['kr_min_mc'] / 1e8:,.0f}", ma_weeks=r['ma_weeks'],
                kr_ix_weeks=r['kr_ix_weeks'])


def _f(s: str, c: dict | None = None) -> str:
    try:
        return s.format(**(c or ctx()))
    except Exception:
        return s


def lead() -> str:
    return _f(LEAD)


def lead_sub() -> str:
    return LEAD_SUB


def caps() -> list:
    c = ctx()
    return [(t, q, _f(d, c), [(_f(x, c), g) for x, g in feats]) for t, q, d, feats in CAPS]


def routines() -> list:
    c = ctx()
    return [(w, why, kind, [_f(s, c) for s in steps]) for w, why, kind, steps in ROUTINES]


_DOW = ['일', '월', '화', '수', '목', '금', '토']


def _dows(spec: str) -> set:
    if spec == '*':
        return set(range(7))
    out = set()
    for part in spec.split(','):
        if '-' in part:
            a, b = part.split('-')
            out |= set(range(int(a), int(b) + 1))
        else:
            out.add(int(part) % 7)
    return out


def _dow_txt(d: set) -> str:
    if len(d) == 7:
        return '매일'
    if d == {1, 2, 3, 4, 5}:
        return '평일'
    s = sorted(d)
    if len(s) > 2 and s == list(range(s[0], s[-1] + 1)):
        return f"{_DOW[s[0]]}~{_DOW[s[-1]]}"
    return '·'.join(_DOW[i] for i in s)


def cron_kst(expr: str) -> str:
    """'30 21 * * 0-4'(UTC) → '평일 06:30'. 날짜 조건(첫 주 등)은 '월 1회'로만."""
    p = expr.split()
    if len(p) != 5:
        return expr
    m, h, dom, _mon, dow = p
    if '/' in h:
        return f"{h.split('/')[1]}시간마다"
    hours = [int(x) for x in h.split(',')]
    if len(hours) > 2:
        return f"하루 {len(hours)}회"
    days = _dows(dow)
    out = []
    for hh in hours:
        k = hh + 9
        d = {(x + 1) % 7 for x in days} if k >= 24 else days
        pre = '월 1회 ' if dom != '*' else ''
        out.append(f"{pre}{_dow_txt(d)} {k % 24:02d}:{int(m):02d}")
    return ' · '.join(out)


def schedule(names) -> str:
    """워크플로 이름들 → KST 갱신 시각. 문자열이면 그대로."""
    if isinstance(names, str):
        return names
    out = []
    for n in names:
        try:
            src = (ROOT / '.github' / 'workflows' / f'{n}.yml').read_text(encoding='utf-8')
        except Exception:
            continue
        for e in re.findall(r"cron:\s*'([^']+)'", src):
            t = cron_kst(e)
            if t not in out:
                out.append(t)
    return ' · '.join(out) if out else '수시'


def notes(limit: int | None = None) -> list:
    try:
        rows = json.loads((ROOT / 'docs' / 'release_notes.json').read_text(encoding='utf-8'))
        rows = sorted(rows, key=lambda r: r.get('date', ''), reverse=True)
        return rows[:limit] if limit else rows
    except Exception:
        return []


def updated() -> str:
    n = notes(1)
    return n[0]['date'] if n else '-'


# ── HTML 조각 (화면 st.html 과 PDF 가 같이 쓴다) ─────────────────────────
def _e(x) -> str:
    return html.escape(str(x if x is not None else '-'))


CSS = """
<style>
  .mn { font-family:'Pretendard',-apple-system,'Malgun Gothic','Noto Sans CJK KR',system-ui,sans-serif; color:var(--ink); }
  .mn, .mn * { word-break:keep-all; overflow-wrap:anywhere; box-sizing:border-box; }
  .mn-lead { font-size:13px; color:var(--ink-2); line-height:1.6; margin:0 2px 10px; }
  .mn-h { display:flex; align-items:baseline; gap:10px; margin:2px 2px 8px; }
  .mn-h b { font-size:15px; font-weight:750; letter-spacing:-.02em; }
  .mn-h span { font-size:12px; color:var(--ink-3); }
  .mn-grid { display:grid; gap:10px; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); }
  .mn-card { border:1px solid var(--line); border-radius:10px; background:var(--surface); padding:12px 14px; }
  .mn-card .k { font-size:11px; font-weight:700; letter-spacing:.06em; color:var(--ink-3); }
  .mn-card .t { font-size:14px; font-weight:750; letter-spacing:-.02em; margin:1px 0 4px; }
  .mn-card .q { font-size:12px; color:var(--accent); font-weight:650; margin-bottom:6px; }
  .mn-card p, .mn-card li { font-size:12.5px; color:var(--ink-2); line-height:1.6; margin:0; }
  .mn-card ul, .mn-card ol { margin:0; padding-left:16px; }
  .mn-card.acc { border-left:4px solid var(--accent); } .mn-card.warn { border-left:4px solid var(--warn); }
  .mn-card.pos { border-left:4px solid var(--pos); }
  .mn-big { font-size:22px; font-weight:800; letter-spacing:-.03em; font-variant-numeric:tabular-nums; }
  .mn-big small { font-size:12px; font-weight:600; color:var(--ink-3); margin-left:4px; }
  .mn-tag { display:inline-block; font-size:10.5px; font-weight:700; padding:0 6px; border-radius:999px; margin-left:4px; vertical-align:1px; white-space:nowrap; }
  .mn-tag.g { background:var(--pos-bg); color:var(--pos); } .mn-tag.y { background:var(--warn-bg); color:var(--warn); }
  .mn-tag.k { background:var(--line-2); color:var(--ink-2); }
  .mn-tbl { width:100%; border-collapse:collapse; background:var(--surface); border:1px solid var(--line); border-radius:10px; overflow:hidden; font-size:12.5px; }
  .mn-tbl th { text-align:left; font-size:11.5px; font-weight:700; color:var(--ink-3); background:var(--line-2); padding:6px 10px; white-space:nowrap; }
  .mn-tbl td { padding:6px 10px; border-top:1px solid var(--line-2); vertical-align:top; color:var(--ink-2); line-height:1.55; }
  .mn-tbl td:first-child { font-weight:700; color:var(--ink); white-space:nowrap; }
  .mn-tbl td.f { font-weight:400 !important; white-space:normal !important; color:var(--ink-2) !important; }
  .mn-tbl td.nw:last-child { width:1%; }
  .mn-tbl td.v { color:var(--ink); } .mn-tbl td.nw { white-space:nowrap; font-variant-numeric:tabular-nums; }
  .mn-wrap { overflow-x:auto; }
  .mn-tbl td.cmd { width:240px; }
  .mn-flow { display:grid; grid-template-columns:repeat(4,minmax(150px,1fr)); gap:8px; }
  .mn-flow .mn-card { position:relative; }
  @media (max-width:720px) { .mn-flow { grid-template-columns:repeat(2,minmax(0,1fr)); } .mn-tbl td:first-child { white-space:normal; } }
  /* 2026-11-16 모바일 — 3열 이상 표는 행마다 세로로 쌓는다(390px 에서 '후보 조건'이 글자 단위로 깨짐) */
  @media (max-width:600px) {
    .mn-tbl thead { display:none; }
    .mn-tbl, .mn-tbl tbody, .mn-tbl tr, .mn-tbl td { display:block; width:100% !important; }
    .mn-tbl tr { border-top:1px solid var(--line-2); padding:6px 10px; }
    .mn-tbl td { border-top:0; padding:1px 0; white-space:normal !important; }
    .mn-tbl td:first-child { font-size:13px; }
  }
  .mn-src { font-size:11.5px; color:var(--ink-3); margin:6px 2px 0; line-height:1.6; }
  .mn-gap { height:14px; }
  .mn-rt.rg { border-left:3px solid var(--accent); }
  .mn-rt.od { border-left:3px dashed #b45309; background:#fffbeb; }
  .mn-rt .t { font-size:14px; font-weight:750; color:var(--ink); margin:2px 0 6px; }
  .mn-sw { display:inline-block; width:10px; height:10px; border-radius:2px; margin:0 4px 0 2px; vertical-align:-1px; }
  .mn-sw.rg { background:var(--accent); } .mn-sw.od { background:#fbbf24; }
  .mn-ar { color:var(--ink-3); font-size:12px; }
  .mn-st { font-size:11.5px; font-weight:700; padding:1px 8px; border-radius:999px; font-variant-numeric:tabular-nums; white-space:nowrap; }
  .mn-st.ok { background:var(--pos-bg); color:var(--pos); } .mn-st.bad { background:var(--neg-bg); color:var(--neg); }
  .mn-st.na { background:var(--line-2); color:var(--ink-3); }
</style>
"""


def _tag(g: str) -> str:
    return f'<span class="mn-tag {g}">{TAG_TXT[g]}</span>'


def _legend() -> str:
    return ' · '.join(f'{_tag(g)} {_e(TAG_DESC[g])}' for g in 'gyk')


def _table(head, rows, cls=None) -> str:
    cls = cls or {}
    th = ''.join(f'<th>{_e(h)}</th>' for h in head)
    tr = ''.join('<tr>' + ''.join(f'<td class="{cls.get(i, "")}">{c}</td>' for i, c in enumerate(r)) + '</tr>' for r in rows)
    return f'<div class="mn-wrap"><table class="mn-tbl"><tr>{th}</tr>{tr}</table></div>'


def sec_overview() -> str:
    flow = ''.join(f"""<div class="mn-card"><div class="k">{_e(k)}</div><ul>{''.join(f'<li>{_e(x)}</li>' for x in xs)}</ul></div>"""
                   for k, xs in FLOW)
    return f"""<div class="mn-lead"><b style="color:var(--ink)">{_e(lead())}</b><br>{_e(lead_sub())}</div>
      <div class="mn-h"><b>데이터 흐름</b><span>원천에서 화면과 알림까지</span></div>
      <div class="mn-flow">{flow}</div>
      <div class="mn-src">구분 — {_legend()} · '-' 는 데이터 없음</div>"""


def sec_features() -> str:
    out = []
    for t, q, d, feats in caps():
        rows = [((f"<b style='color:var(--ink)'>{_e(f.split(' — ')[0])}</b> — {_e(f.split(' — ', 1)[1])}" if ' — ' in f else
                  f"<b style='color:var(--ink)'>{_e(f)}</b>"), _tag(g)) for f, g in feats]
        out.append(f'<div class="mn-h"><b>{_e(t)}</b><span>{_e(q)}</span></div>'
                   + _table(['기능', '등급'], rows, {0: 'f', 1: 'nw'}) + '<div class="mn-gap"></div>')
    return ''.join(out) + f'<div class="mn-src">{_legend()}</div>'


def sec_routines() -> str:
    cards = ''.join(f"""<div class="mn-card mn-rt {'od' if kind == 'o' else 'rg'}"><div class="k">{_e(w)}</div><div class="t">{_e(why)}</div>
        <ol>{''.join(f'<li>{_e(s)}</li>' for s in steps)}</ol></div>""" for w, why, kind, steps in routines())
    return ('<div class="mn-h"><b>운용 루틴</b><span><i class="mn-sw rg"></i>정기 점검 · <i class="mn-sw od"></i>수시 점검</span></div>'
            f'<div class="mn-grid" style="grid-template-columns:repeat(auto-fit,minmax(230px,1fr))">{cards}</div>')


_FRESH: dict = {}


def fresh_all() -> dict:
    """데이터 절에 걸린 경로만 한 번에 읽는다 — 경로마다 레지스트리 전체(파일 45개)를 다시 열면
    배포 서버에서 수십 초가 걸려 사용법 패널 뒤 화면 전체가 멈췄다(2026-11-15). 10분 메모."""
    import time
    if _FRESH.get('t', 0) > time.time() - 600:
        return _FRESH['rows']
    paths = {p for _s, items in DATA_FLOW for _i, _w, p, _l in items if p}
    try:
        import data_freshness as _df
        try:
            rows = {r['path']: r for r in _df.statuses(only=paths)}
        except TypeError:                              # 클라우드가 옛 모듈(only 인자 없음)을 들고 있을 때
            import importlib
            _df = importlib.reload(_df)
            rows = {r['path']: r for r in _df.statuses(only=paths)}
    except Exception:
        rows = {}
    _FRESH.update(t=time.time(), rows=rows)
    return rows


def fresh(path) -> dict | None:
    """data_freshness 의 파일 안 날짜·상태. 없거나 실패하면 None(화면에 '-')."""
    return fresh_all().get(path) if path else None


def _world_year() -> str:
    """World Bank 국가별 시총 — 파일 안에 날짜가 없고 통계 연도만 있다(연간 통계)."""
    try:
        d = json.loads((ROOT / 'data' / 'world_mcap.json').read_text(encoding='utf-8'))
        return f"{max(int(v.get('year')) for v in d.values() if isinstance(v, dict) and v.get('year'))}년 통계"
    except Exception:
        return '-'


# 레지스트리(data_freshness)에 날짜가 없는 항목의 갱신일 표시 — 2026-11-16 차니
FIXED_DATE = {'국가별 증시 시가총액': _world_year, '시황 해설 · 기업 요약 · AI 질문 문장': lambda: '해당 없음'}


def panel_info() -> list:
    """과거 데이터(백테스트 패널) — results/quant_panel_info.json(quant-panel 워크플로). 재무 시작 연도는 패널에서 종목 6천 행 넘게 차는 첫해(2026-12-26 측정)."""
    try:
        info = json.loads((ROOT / 'results' / 'quant_panel_info.json').read_text(encoding='utf-8'))
    except Exception:
        return []
    out = []
    for mk, lab, fin in (('KR', '한국', '2003년~ (DART · 네이버)'), ('US', '미국', '2014년~ (SEC EDGAR)')):
        x = info.get(mk) or {}
        if x:
            out.append((lab, f"{x.get('start')} ~ {x.get('end')}", f"{x.get('syms', 0):,}종",
                        '500억원 이상' if mk == 'KR' else '2억 달러 이상', fin))
    return out


def sec_data(live: bool = True) -> str:
    """항목 → 출처 → 갱신 시점 → 갱신일. 표 하나(2026-12-26 — 출처마다 상자를 따로 그려 같은 머리줄이 8번 나왔다).
    live=False(PDF)는 갱신일 칸을 뺀다."""
    rows = []
    for src, items in DATA_FLOW:
        for item, wf, path, lim in items:
            row = [_e(item), _e(src), _e(schedule(wf)), _e(lim) if lim else '']
            if live:
                r = fresh(path)
                if item in FIXED_DATE:
                    st_ = f'<span class="mn-st na">{_e(FIXED_DATE[item]())}</span>'
                elif r and r.get('date'):
                    ok = r['state'] == 'ok'
                    d = r['date']
                    lab = (f"{d[2:4]}Q{(int(d[5:7]) + 2) // 3} 분기" if str(path).endswith('fundamentals_q.parquet')
                           else d[5:].replace('-', '/'))
                    st_ = f'<span class="mn-st {"ok" if ok else "bad"}">{"✓" if ok else "!"} {_e(lab)}</span>'
                else:
                    st_ = '<span class="mn-st na">-</span>'
                row.insert(3, st_)
            rows.append(row)
    head = ('✓ 제때 갱신됨 · ! 늦어지고 있음' if live else '항목별 최신 날짜와 정상 여부는 사이트에서 확인')
    tbl = _table(['항목', '출처', '갱신 시점(한국 시간)'] + (['최신 날짜'] if live else []) + ['참고'], rows, {2: 'nw', 3: 'nw' if live else ''})
    pin = panel_info()
    past = ''
    if pin:
        past = ('<div class="mn-h" style="margin-top:14px"><b>백테스트에 쓰는 과거 자료</b>'
                '<span>주봉 · 매주 토요일 갱신</span></div>'
                + _table(['시장', '가격 기간', '종목 수', '시가총액 기준', '재무'], [tuple(_e(v) for v in r) for r in pin])
                + '<div class="mn-card" style="margin-top:8px"><ul>'
                  '<li>시가총액이 기준을 한 번 넘은 종목은 이후 작아져도 계속 포함합니다.</li>'
                  '<li>상장폐지 종목도 포함하고, 마지막 거래 가격으로 청산한 것으로 계산합니다.</li>'
                  '<li>재무는 공시된 다음 날부터 씁니다. 한국은 제출일을 모르면 분기 말 45일 뒤(4분기는 90일 뒤)부터 씁니다.</li>'
                  '<li>한국의 초기 연도는 재무가 있는 종목이 적고, 2016년 이전에 상장폐지된 회사는 재무가 빠져 있을 수 있습니다.</li></ul></div>')
    return (f'<div class="mn-src" style="margin:0 2px 8px">{head}</div>' + tbl
            + '<div class="mn-src">모두 무료로 공개된 자료입니다 · 보통 이 시각에 갱신되고, 작업이 밀리면 몇 시간 늦을 수 있습니다</div>' + past)


def tg_icon_uri() -> str:
    """assets/telegram.png(텔레그램 로고, 차니 제공 2026-11-16) → data URI. 없으면 빈 문자열."""
    import base64
    try:
        return 'data:image/png;base64,' + base64.b64encode((ROOT / 'assets' / 'telegram.png').read_bytes()).decode()
    except Exception:
        return ''


def tg_icon(px: int = 16) -> str:
    u = tg_icon_uri()
    return (f'<img src="{u}" alt="Telegram" style="width:{px}px;height:{px}px;vertical-align:-3px;margin-right:4px">' if u else '📲 ')


def sec_bot() -> str:
    steps = ''.join(f'<div class="mn-card"><div class="k">{_e(n)}</div><div class="t">{_e(t)}</div><p>{_e(d)}</p></div>' for n, t, d in BOT_STEPS)
    cmds = ''.join(f'<div class="mn-gap"></div><div class="mn-h"><b>{_e(g)}</b></div>'
                   + _table(['보낼 말', '하는 일'], [(_e(c), _e(d)) for c, d in rows], {0: 'cmd', 1: 'v'}) for g, rows in BOT_CMDS)
    return (f'<div class="mn-lead">{tg_icon(18)}<a href="{BOT}" target="_blank" '
            f'style="color:var(--accent);font-weight:700;text-decoration:none">{_BRAND.AT}</a></div>'
            f'<div class="mn-grid">{steps}</div>' + cmds
            + '<div class="mn-src">사이트의 종목 분석 화면에 있는 텔레그램 버튼으로도 등록할 수 있습니다 · 전체 명령어는 /help</div>')


def sec_method() -> str:
    c = ctx()
    m = ''.join(f'<div class="mn-card"><div class="t">{_e(t)}</div><p>{_e(d)}</p></div>' for t, d in METHOD)
    lim = ''.join(f'<li>{_e(_f(x, c))}</li>' for x in LIMITS)
    rows = [(_e(a), _e(b), _e(r)) for a, b, r in DROPPED]
    return f"""<div class="mn-h"><b>규칙을 고르는 방법</b><span>규칙을 바꾸려면 이 절차를 통과해야 합니다</span></div>
      <div class="mn-grid">{m}</div><div class="mn-gap"></div>
      <div class="mn-h"><b>알고 써야 할 한계</b></div><div class="mn-card warn"><ul>{lim}</ul></div><div class="mn-gap"></div>
      <div class="mn-h"><b>해보고 버린 것</b><span>잘 된 것만 보여주지 않습니다</span></div>
      {_table(['시기', '시도', '결과'], rows, {1: 'v'})}"""


def sec_notes(limit: int | None = 20) -> str:
    rows = [(_e(r.get('date')), _e(r.get('area')), _e(r.get('text'))) for r in notes(limit)]
    if not rows:
        return '<div class="mn-lead">기록 없음.</div>'
    return _table(['날짜', '화면', '바뀐 것'], rows, {0: 'nw', 2: 'v'}) + \
        '<div class="mn-src">화면이 바뀌는 작업마다 한 줄씩 추가됩니다.</div>'


# (id, 제목, 한 줄, 함수) — 공개. 화면 '전체 설명서' 하위 탭은 SCREEN 만, PDF 는 전부(같은 순서).
SECTIONS = [
    ('overview', '개요', '무엇을 볼 수 있나', sec_overview),
    ('features', '탭별 기능', '화면마다 있는 기능', sec_features),
    ('routines', '운용 루틴', '언제 무엇을 보나', sec_routines),
    ('data', '데이터', '어디서 언제 가져오나', sec_data),
    ('bot', '텔레그램 봇', '공시 · 시황 · 유튜브 요약을 받아 보기', sec_bot),
]
SCREEN = ('data', 'bot')            # 개요·탭별 기능·루틴은 사용법의 '개요'·'운용 루틴' 탭과 중복이라 화면에서는 뺀다
# 비공개(경영실) — 고객에게 다 보여줄 필요 없는 것. 공개 문서·PDF 에 넣지 않는다(2026-11-15).
INTERNAL = [
    ('notes', '변경 사항', '최근 변경 사항 — 배포 공지는 안정화 후', sec_notes),
    ('method', '검증 · 한계', '규칙 선정 절차 · 한계 · 기각 전략', sec_method),
]

_VARS = """:root{--ink:#111827;--ink-2:#374151;--ink-3:#4B5563;--line:#E5E7EB;--line-2:#F3F4F6;--surface:#FFFFFF;
--accent:#2453C8;--accent-2:#EEF3FF;--pos:#15803D;--pos-bg:#DCFCE7;--neg:#DC2626;--neg-bg:#FEE2E2;--warn:#B45309;--warn-bg:#FEF3C7;}"""


def build_html(font_url: str | None = None) -> str:
    """PDF·인쇄용 단독 문서(A4 세로). 화면과 같은 조각을 순서대로 이어 붙인다."""
    font = (f"@font-face{{font-family:'Pretendard';src:url('{font_url}') format('woff2');font-weight:100 900;}}" if font_url else '')
    toc = ''.join(f'<li><b>{_e(t)}</b> — {_e(d)}</li>' for _i, t, d, _fn in SECTIONS)
    body = ''.join(f"""<section><div class="pg-h"><span>{i:02d}</span><h2>{_e(t)}</h2><em>{_e(d)}</em></div>
        {fn(False) if sid == 'data' else fn()}</section>""" for i, (sid, t, d, fn) in enumerate(SECTIONS, 1))
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>STOCK STUDIAN 사용설명서</title>
<style>{font}{_VARS}
@page{{size:A4;margin:14mm 13mm 15mm}}
body{{margin:0;background:#fff;font-family:'Pretendard','Noto Sans CJK KR','Malgun Gothic',sans-serif;color:var(--ink);
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.cover{{page-break-after:always;padding-top:38mm}}
.cover .kick{{font-size:12px;font-weight:700;letter-spacing:.16em;color:var(--accent)}}
.cover h1{{font-size:30px;letter-spacing:-.04em;margin:10px 0 12px;line-height:1.35}}
.cover p{{font-size:14px;color:var(--ink-2);line-height:1.7;max-width:150mm}}
.cover ol{{margin:26px 0 0;padding-left:20px;font-size:13px;line-height:2;color:var(--ink-2)}}
.cover .meta{{margin-top:30px;font-size:12px;color:var(--ink-3);line-height:1.8;border-top:1px solid var(--line);padding-top:12px}}
section{{page-break-before:always}} section:first-of-type{{page-break-before:auto}}
.pg-h{{display:flex;align-items:baseline;gap:10px;border-bottom:2px solid var(--ink);padding-bottom:6px;margin-bottom:14px}}
.pg-h span{{font-size:12px;font-weight:800;color:var(--accent)}} .pg-h h2{{font-size:20px;margin:0;letter-spacing:-.03em}}
.pg-h em{{font-style:normal;font-size:12px;color:var(--ink-3)}}
.mn-tbl tr,.mn-card{{page-break-inside:avoid}} .mn-h{{page-break-after:avoid}}
.mn-flow{{grid-template-columns:repeat(4,1fr)!important}}
.foot{{margin-top:18px;font-size:11px;color:var(--ink-3);line-height:1.7;border-top:1px solid var(--line);padding-top:8px}}
</style>{CSS}</head><body><div class="mn">
<div class="cover"><div class="kick">STOCK STUDIAN · 사용설명서</div>
<h1>{_e(lead())}</h1>
<p>{_e(lead_sub())}<br>시장 확인 → 종목 찾기 → 종목 분석 → 보유 종목 점검.</p>
<ol>{toc}</ol>
<div class="meta">사이트의 '📘 사용법'과 같은 내용입니다.<br>
사이트 {SITE}<br>텔레그램 {BOT}</div></div>
{body}
<div class="foot">{_e(DISCLAIMER)}</div></div></body></html>"""


if __name__ == '__main__':
    # python manual.py → docs/manual.html (글꼴은 상대 경로 — docs/ 에서 열어야 한다). PDF 는 tools/build_manual_pdf.sh
    out = ROOT / 'docs' / 'manual.html'
    out.write_text(build_html('../static/fonts/PretendardVariable.woff2'), encoding='utf-8')
    print(f'wrote {out} ({out.stat().st_size:,} bytes)')
