"""🏠 종합 탭 — 결론 배너 · 시장 카드 · 시장 폭·업종 · 사용법 패널 (2026-11-10 개편).

설계 원칙(대시보드 설계의 정석 — 역피라미드 · 5초 규칙 · 점진적 공개):
  1층 결론(5초)  : 이번 주 실전 규칙(v1.9)이 신규 매수를 허락하나 + 오늘 시장 한 줄
  2층 상태(30초) : 지수·환율·금리·원자재 카드, 한국 시장 폭·업종 강약
  3층 근거(필요 시): 할 일 표 · 시황 리포트 원문 · 챗봇 (dashboard.py)
사용법은 3탭(개요 · 운용 루틴 · 설명서) — 문구·숫자는 manual.py 단일 원천(2026-11-14).

데이터는 전부 파일에서만 읽는다(results/market_report.json · live/plan_latest.json). 여기서 외부 호출 없음.
숫자 없으면 '-' — 지어내지 않는다.
"""
from __future__ import annotations

import html
import re

import streamlit as st
import brand as _BRAND

# dashboard.py 가 이 값과 다르면 importlib.reload — 클라우드가 옛 모듈을 메모리에 들고 있던 사고(2026-11-12 배포 화면
# 'module ui_home has no attribute account') 재발 방지. 이 파일을 고치면 반드시 올린다.
VERSION = '2026-12-22a'

CSS = """
<style>
  .hm { font-family:'Pretendard',-apple-system,'Malgun Gothic',system-ui,sans-serif; color:var(--ink); }
  .hm, .hm * { word-break:keep-all; overflow-wrap:anywhere; }
  .hm-hero { position:relative; overflow:hidden; border-radius:16px; padding:20px 24px 18px; color:var(--ink);
             border:1px solid var(--line); border-left:6px solid var(--tone,#64748B);
             background:linear-gradient(120deg, color-mix(in srgb, var(--tone,#64748B) 9%, var(--surface)) 0%, var(--surface) 62%); }
  .hm-kick { font-size:11.5px; font-weight:700; letter-spacing:.06em; color:var(--tone,#64748B); margin-bottom:6px; }
  .hm-hero h3 { font-size:22px !important; font-weight:800 !important; letter-spacing:-.03em; margin:0 0 8px;
             color:var(--ink) !important; line-height:1.3; }
  .hm-hero .gl { display:flex; flex-wrap:wrap; gap:6px 18px; font-size:12.5px; color:var(--ink-2); margin:0 0 6px;
             font-variant-numeric:tabular-nums; }
  .hm-hero .gl b { color:var(--ink); font-weight:700; }
  /* 한 줄(코스피 5,241.50 · 5주선 5,075.50 (위))이 폰 폭을 넘으면 flex 아이템은
     min-width:auto 때문에 줄이지 못하고 오른쪽이 잘려 나간다 — 2026-12-10 쇼츠 5페이지가
     '… 5,075.50 (위' 에서 끊겼다. 줄일 수 있게 열어 주고, 한글은 낱말째 넘긴다. */
  .hm-hero .gl > span { min-width:0; word-break:keep-all; overflow-wrap:anywhere; }
  .hm-hero p { font-size:14px; color:var(--ink-2); margin:6px 0 0; max-width:900px; line-height:1.65; }
  .hm-chips { display:flex; flex-wrap:wrap; gap:6px; margin-top:12px; }
  .hm-chip { font-size:12px; padding:4px 10px; border-radius:999px; border:1px solid var(--line); background:var(--surface);
             color:var(--ink-2); font-variant-numeric:tabular-nums; }
  .hm-chip b.p { color:var(--pos); } .hm-chip b.n { color:var(--neg); }
  .hm-sec { display:flex; align-items:baseline; justify-content:space-between; margin:18px 2px 8px; }
  .hm-sec b { font-size:15px; font-weight:750; letter-spacing:-.02em; }
  .hm-sec span { font-size:12px; color:var(--ink-3); }
  .hm-grid { display:grid; gap:8px; grid-template-columns:repeat(7,minmax(0,1fr)); }
  /* 2026-12-07 차니 — **글로벌 마켓은 7 × 2 다.** 1200px·980px 에서 4열·3열로 접던 두 줄을 걷어냈다.
     이 폭은 브라우저가 아니라 **컴포넌트 iframe(본문 칸)** 폭이라, 창을 조금만 좁혀도(브라우저 ~1050px)
     980px 규칙에 걸려 사이트가 3열이 돼 있었다. 세로로 늘리는 건 쇼츠·폰 전용이지 사이트가 아니다.
     대신 좁아지면 열 수를 줄이지 않고 **글자만 줄인다**(아래 1100px 띠). 폰(≤560px)은 11-27 승인분 유지. */
  @media (max-width:1100px) { .hm-grid .hm-card { padding:8px 9px 7px; }
    .hm-grid .hm-card .nm { font-size:10.5px; } .hm-grid .hm-card .px { font-size:15.5px; }
    .hm-grid .hm-card .d1 { font-size:11.5px; } .hm-grid .hm-card .sub { font-size:10px; line-height:1.45; }
    .hm-grid { gap:6px; } }
  @media (max-width:840px) { .hm-grid .hm-card { padding:7px 7px 6px; }
    .hm-grid .hm-card .nm { font-size:9.5px; } .hm-grid .hm-card .px { font-size:13.5px; }
    .hm-grid .hm-card .d1 { font-size:10.5px; } .hm-grid .hm-card .sub { font-size:9px; }
    .hm-grid .hm-card .sub .l200 { display:none; } .hm-grid { gap:5px; } }
  /* 2026-11-27 차니 — 폰·쇼츠(세로)에서 글로벌 마켓 7×2 → 3열 × N 행. 세로 공간을 쓰고 카드를 작게(숫자 우선). */
  @media (max-width:560px) { .hm-grid { grid-template-columns:repeat(3,minmax(0,1fr)); gap:6px; }
    .hm-card { padding:8px 8px 7px; } .hm-card .nm { font-size:10.5px; } .hm-card .px { font-size:15px; }
    .hm-card .d1 { font-size:11.5px; } .hm-card .sub { font-size:10px; line-height:1.4; } .hm-card svg { max-width:100%; height:auto; }
    .hm-card .sub .u { display:block; white-space:nowrap; } .hm-card .sub .sp { display:none; } .hm-card .sub br { display:none; }
    .hm-card .sub .l200 { display:none; } .hm-card .sub .u span[style] { margin-left:4px; }
    .hm-sec { flex-direction:column; align-items:flex-start; gap:2px; } .hm-sec b { white-space:nowrap; } }
  /* 인라인 grid-template-columns 는 미디어쿼리를 이겨서 폰에서 4열이 찌그러졌다(매크로 국면) — 클래스로 */
  .hm-g-auto { grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); }
  .hm-g4 { grid-template-columns:repeat(4,minmax(0,1fr)); }
  /* 2026-11-28 차니 — 글로벌 마켓 7×2(글자 작음) → 3열 × N행, 카드·글자 크게. 세로 공간을 쓴다(쇼츠·모바일과 같은 모양) */
  /* 2026-12-07 차니 — 글로벌 마켓은 **7 × 2** 다. 11-28 에 3열 큰 카드로 바뀐 것은
     지시한 적 없는 변경이라 되돌렸다(.hm-g3 삭제). 14칸을 두 줄로 본다. */
  @media (max-width:560px) { .hm-g-auto, .hm-g4 { grid-template-columns:repeat(2,minmax(0,1fr)) !important; } }
  .hm-card { border:1px solid var(--line); border-radius:10px; background:var(--surface); padding:10px 12px 9px; }
  /* 상승 비율 막대 밑 가로축 — 시작·중간·끝 세 눈금 (2026-12-06) */
  .hm-ax { display:flex; justify-content:space-between; margin-top:3px;
           font-size:10.5px; color:var(--ink-3); font-variant-numeric:tabular-nums; }
  .hm-card .nm { font-size:12px; color:var(--ink-3); font-weight:600; display:flex; justify-content:space-between; }
  .hm-card .nm i { font-style:normal; font-size:10.5px; padding:1px 6px; border-radius:999px; }
  .hm-card .nm i.up { background:var(--pos-bg); color:var(--pos); } .hm-card .nm i.dn { background:var(--neg-bg); color:var(--neg); }
  /* 2026-12-15 차니 — 쇼츠 2페이지에서 '34' 와 '%' 가 두 줄로 갈라졌다. 큰 숫자는 한 덩이다. */
  .hm-card .px { font-size:19px; font-weight:780; letter-spacing:-.02em; margin:2px 0 0;
                 font-variant-numeric:tabular-nums; white-space:nowrap; }
  .hm-card .d1 { font-size:13px; font-weight:700; font-variant-numeric:tabular-nums; }
  .hm-card .sub { font-size:11px; color:var(--ink-3); margin-top:3px; font-variant-numeric:tabular-nums; }
  /* 범례 — 막대 색이 무슨 뜻인지 글로 설명하지 않는다 (2026-12-15 차니 "범주를 넣어서 간단명료하게"). */
  /* 2026-12-15 — `nowrap` 하나로 두니 수급 범례('… · 기타법인 제외')가 카드 밖으로 나갔다.
     묶음 단위로만 안 끊기게 한다(색칠 네모와 그 설명이 갈리지 않게). */
  .hm-lg { display:flex; align-items:center; gap:4px; margin-top:4px; flex-wrap:wrap;
           row-gap:2px; font-size:10.5px; color:var(--ink-3); }
  .hm-lg b { font-weight:400; white-space:nowrap; }
  .hm-lg i { display:inline-block; width:9px; height:9px; border-radius:2px; font-style:normal; margin-left:9px; }
  .hm-lg i:first-child { margin-left:0; }
  .hm-lg i.up { background:var(--pos); } .hm-lg i.dn { background:var(--neg); }
  .hm-lg i.ds { width:15px; height:0; border-radius:0; border-top:1.5px dashed var(--ink-3); }
  /* 수급 — 투자자 1명 = 1줄(라벨 · 막대 띠 · 기간 합계). 2026-12-15 차니 (3p).
     합계 칸은 폭을 고정한다 — 값에 따라 띠가 늘었다 줄었다 하면 세 줄을 눈으로 못 견준다. */
  .hm-flow { display:flex; align-items:center; gap:8px; margin:3px 0; }
  .hm-flow .w { flex:0 0 46px; font-size:11.5px; color:var(--ink-2); }
  .hm-flow .s { flex:1 1 auto; min-width:0; }
  .hm-flow .t { flex:0 0 74px; text-align:right; font-size:12px; font-weight:650;
                font-variant-numeric:tabular-nums; white-space:nowrap; }
  .p { color:var(--pos); } .n { color:var(--neg); } .z { color:var(--ink-2); }
  .hm-two { display:grid; gap:10px; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); }
  .hm-box { border:1px solid var(--line); border-radius:10px; background:var(--surface); padding:12px 14px; }
  .hm-box h5 { font-size:13px !important; font-weight:750 !important; margin:0 0 8px !important; color:var(--ink) !important; }
  .hm-bar { display:flex; height:10px; border-radius:6px; overflow:hidden; background:var(--line-2); margin:6px 0 6px; }
  .hm-bar span { display:block; height:100%; }
  .hm-kv { font-size:12px; color:var(--ink-2); line-height:1.7; font-variant-numeric:tabular-nums; }
  /* word-break:keep-all — 기본값이면 한글은 **아무 글자 사이에서나** 끊긴다. 그래서 업종 줄의
     '▶' 가 혼자 다음 줄로 내려가고 회사 이름이 가운데서 잘렸다(2026-12-10 쇼츠 3페이지 실물).
     띄어쓰기에서만 끊되, 띄어쓰기 없는 긴 이름은 넘치지 않게 anywhere 로 받아 준다. */
  .hm-row { display:flex; justify-content:space-between; font-size:12.5px; padding:3px 0; border-bottom:1px dashed var(--line-2);
            font-variant-numeric:tabular-nums; word-break:keep-all; overflow-wrap:anywhere; }
  .hm-sep { font-size:11px; font-weight:700; color:var(--ink-3); margin:7px 0 2px;
            border-top:1px solid var(--line-2); padding-top:6px; }
  .hm-sep.t { border-top:0; margin-top:0; padding-top:0; }
  .hm-row:last-child { border-bottom:0; } .hm-row em { font-style:normal; color:var(--ink-3); font-size:11.5px; }
  .hm-mega { display:grid; gap:6px; grid-template-columns:repeat(5,minmax(0,1fr)); }
  .hm-mega > span { font-size:12px; padding:5px 10px; border-radius:8px; border:1px solid var(--line); background:var(--surface);
            font-variant-numeric:tabular-nums; display:flex; justify-content:space-between; gap:6px; white-space:nowrap; overflow:hidden; }
  .hm-four { display:grid; gap:10px; grid-template-columns:repeat(4,minmax(0,1fr)); }
  .hm-three { display:grid; gap:10px; grid-template-columns:repeat(3,minmax(0,1fr)); }
  @media (max-width:1100px) { .hm-four, .hm-three { grid-template-columns:repeat(2,minmax(0,1fr)); } }
  @media (max-width:560px) { .hm-four, .hm-three { grid-template-columns:1fr; } .hm-mega { grid-template-columns:repeat(2,minmax(0,1fr)); } }
  .hm-steps { border:1px solid var(--line); border-radius:10px; background:var(--surface); overflow:hidden; }
  .hm-step { display:grid; grid-template-columns:22px 118px 1fr; gap:10px; align-items:start; padding:10px 14px;
            border-bottom:1px solid var(--line-2); font-size:13px; }
  .hm-step:last-child { border-bottom:0; }
  .hm-step .dot { width:10px; height:10px; border-radius:50%; margin-top:5px; }
  .hm-step .k { font-weight:700; color:var(--ink); } .hm-step .v { color:var(--ink-2); line-height:1.55; }
  .hm-step .v em { font-style:normal; color:var(--ink-3); font-size:12px; margin-left:8px; }
  .hm-step .v em::before { content:'· '; }
  .hm-acc { display:grid; gap:8px; grid-template-columns:repeat(6,minmax(0,1fr)); }
  @media (max-width:980px) { .hm-acc { grid-template-columns:repeat(2,minmax(0,1fr)); } }
  .hm-mcs { display:flex; flex-wrap:wrap; gap:6px; align-items:center; margin-top:10px; font-size:12.5px; }
  .hm-mcs > b { font-size:12.5px; color:var(--ink-2); margin-right:4px; }
  .hm-mc { border:1px solid var(--line); border-radius:999px; padding:3px 10px; white-space:nowrap; font-variant-numeric:tabular-nums; }
  details.hm-det { border-bottom:1px dashed var(--line-2); }
  details.hm-det:last-child { border-bottom:0; }
  details.hm-det > summary { list-style:none; cursor:pointer; display:flex; justify-content:space-between; gap:8px;
            font-size:12.5px; padding:3px 0; font-variant-numeric:tabular-nums;
            word-break:keep-all; overflow-wrap:anywhere; }
  details.hm-det > summary::-webkit-details-marker { display:none; }
  details.hm-det > summary em { font-style:normal; color:var(--ink-3); font-size:11.5px; }
  details.hm-det > summary:hover { background:var(--line-2); border-radius:4px; }
  details.hm-det > summary .cv { color:var(--ink-3); font-size:10px; margin-left:4px; transition:transform .15s; display:inline-block; }
  details.hm-det[open] > summary .cv { transform:rotate(90deg); }
  .hm-mem { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:2px 12px; padding:4px 6px 8px;
            font-size:11.5px; color:var(--ink-2); font-variant-numeric:tabular-nums; background:var(--line-2); border-radius:6px; margin:2px 0 6px; }
  .hm-mem span { display:flex; justify-content:space-between; gap:6px; white-space:nowrap; overflow:hidden; }
  .hm-tile { border:1px solid var(--line); border-radius:9px; padding:8px 10px; display:flex; flex-direction:column; gap:1px;
            font-variant-numeric:tabular-nums; }
  .hm-tile .t1 { font-size:12.5px; font-weight:650; color:var(--ink); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .hm-tile .t2 { font-size:15px; font-weight:780; }
  .hm-tile .t3 { font-size:11px; color:var(--ink-3); }
  .hm-tiles { display:grid; gap:6px; grid-template-columns:repeat(5,minmax(0,1fr)); }
  @media (max-width:560px) { .hm-tiles { grid-template-columns:repeat(2,minmax(0,1fr)); } }
  .hm-trend { position:relative; height:64px; margin-top:6px; margin-left:30px; }
  .hm-trend i { position:absolute; top:0; height:100%; transform:translateX(-50%); }   /* 마우스 올리면 값 */
  .hm-trend .yt { position:absolute; left:-30px; width:26px; text-align:right; font-size:10px;
                  color:var(--ink-3); font-variant-numeric:tabular-nums; transform:translateY(-50%); white-space:nowrap; }
  .hm-lg i.ln { width:15px; height:0; border-radius:0; border-top:2px solid var(--pos); }
  .hm-legend { display:flex; flex-wrap:wrap; gap:4px; align-items:center; font-size:11.5px; color:var(--ink-3); margin:2px 2px 8px; }
  .hm-legend b { font-weight:650; color:var(--ink-2); padding:1px 7px; border-radius:999px; background:var(--line-2); }
  .hm a.hm-a { color:inherit; text-decoration:none; border-bottom:1px dotted var(--ink-3); cursor:pointer; }
  .hm a.hm-a:hover { color:var(--accent); border-bottom-color:var(--accent); }
  @media (max-width:980px) { .hm-two[style*="repeat(4"] { grid-template-columns:repeat(2,minmax(0,1fr)) !important; } }
  .hm-why { margin:0 0 12px !important; padding:0 !important; list-style:none; display:grid; gap:6px; }
  .hm-why li { font-size:13.5px; line-height:1.6; color:var(--ink-2); padding:8px 12px; background:var(--line-2); border-radius:8px; }
  .hm-why li b { color:var(--ink); margin-right:6px; }
  .hm-src { font-size:11.5px; color:var(--ink-3); margin:6px 2px 0; }
  /* 사용법 패널 */
  .hm-cap { border:1px solid var(--line); border-radius:10px; background:var(--surface); padding:13px 15px; height:100%; box-sizing:border-box; }
  .hm-cap .t { font-size:14.5px; font-weight:780; letter-spacing:-.02em; }
  .hm-cap .q { font-size:12px; color:var(--accent); font-weight:650; margin:2px 0 8px; }
  .hm-cap ul { margin:0; padding-left:16px; } .hm-cap li { font-size:12.5px; color:var(--ink-2); line-height:1.6; }
  .hm-tag { display:inline-block; font-size:10.5px; font-weight:700; padding:0 6px; border-radius:999px; margin-left:4px; vertical-align:1px; }
  .hm-tag.g { background:var(--pos-bg); color:var(--pos); } .hm-tag.y { background:var(--warn-bg); color:var(--warn); }
  .hm-tag.r { background:var(--neg-bg); color:var(--neg); } .hm-tag.k { background:var(--line-2); color:var(--ink-2); }
  .hm-rt { border-left:4px solid var(--accent); }
  .hm-rt .when { font-size:11px; font-weight:700; letter-spacing:.08em; color:var(--ink-3); }
  .hm-rt ol { margin:6px 0 0; padding-left:18px; } .hm-rt li { font-size:12.5px; color:var(--ink-2); line-height:1.65; }
</style>
"""

# 비율·금리·변동성처럼 '오르면 좋다'가 아닌 지표 — 부호로 색칠하면 뜻이 뒤집힌다(CLAUDE.md 표 규칙)
_NEUTRAL = {'VIX', '원/달러', '미국 10년물(%)', '달러인덱스', 'WTI 유가', '하이일드 스프레드'}
# 2026-11-14 차니 순서: 윗줄 = 주가·위험자산(미국 → 한국 → 반도체 → 비트코인), 아랫줄 = 변동성·환율·금리·달러·원자재·신용
_CARD_ORDER = ['S&P500', '나스닥', '다우', '코스피', '코스닥', '필라델피아 반도체', '비트코인',
               'VIX', '원/달러', '미국 10년물(%)', '달러인덱스', '금', 'WTI 유가', '하이일드 스프레드']



# 2026-11-28 차니 '주석 위치 통일' — 머리줄 오른쪽(hm-sec span)·위·아래에 흩어져 있던 설명을
#   **박스 맨 아래 왼쪽 한 줄**(hm-src)로 모은다. 그리는 곳마다 고치지 않고 출력 직전에 한 번에 옮긴다.
_SEC = re.compile(r'(<div class=["\']hm-sec["\'][^>]*>\s*<b>.*?</b>)\s*<span>(.*?)</span>\s*(</div>)', re.S)


def _fix_notes(h: str) -> str:
    notes = []

    def cut(m):
        if m.group(2).strip():
            notes.append(m.group(2).strip())
        return m.group(1) + m.group(3)
    h = _SEC.sub(cut, h)
    if not notes:
        return h
    note = ''.join(f'<div class="hm-src">{n}</div>' for n in notes)
    j = h.find('<div class="hm-src">')                     # 출처 줄이 있으면 그 바로 위(설명 → 출처 순)
    i = j if j > max(h.rfind('class="hm-sec"'), h.rfind("class='hm-sec'")) else h.rfind('</div>')
    return h[:i] + note + h[i:] if i >= 0 else h + note


def _html(h: str):
    return st.html(_fix_notes(h))

def _e(x) -> str:
    return html.escape(str(x if x is not None else '-'))


def _pct(v, cls=True, neutral=False, nd=2) -> str:
    if v is None:
        return '<span class="z">-</span>'
    c = 'z' if (neutral or not cls or v == 0) else ('p' if v > 0 else 'n')
    return f'<span class="{c}" style="white-space:nowrap">{v:+.{nd}f}%</span>'


def _num(v) -> str:
    if v is None:
        return '-'
    return f"{v:,.0f}" if abs(v) >= 10000 else f"{v:,.2f}"


# ── 데이터 조립 ──────────────────────────────────────────────────────────
def gate(plan: dict) -> dict:
    """실전 v1.9 지수 게이트 — 규칙상 판정(rule_ok)과 봇이 실제로 쓰는 값(ok, 오버라이드 포함)을 따로."""
    rows = []
    for k, lab in (('KR', '코스피'), ('KQ', '코스닥')):
        x = ((plan or {}).get('index') or {}).get(k) or {}
        if not x:
            continue
        last, ma = x.get('last'), x.get('ma200')
        rule_ok = (last is not None and ma is not None and last > ma)
        rows.append(dict(lab=lab, last=last, ma=ma, rule_ok=rule_ok, ok=bool(x.get('ok')),
                         date=x.get('date'), override=x.get('override')))
    ov = next((r['override'] for r in rows if r.get('override')), None)
    n_ok = sum(r['rule_ok'] for r in rows)
    if not rows:
        head, tone = '실전 규칙 판정 불가 — 이번 주 계획표가 없습니다', 'k'
    elif n_ok == len(rows):
        head, tone = '신규 매수 가능 — 코스피·코스닥 모두 주봉 5주선 위', 'g'
    elif n_ok == 0:
        head, tone = '신규 매수 중지 — 코스피·코스닥 모두 주봉 5주선 아래', 'r'
    else:
        on = [r['lab'] for r in rows if r['rule_ok']]
        head, tone = f"부분 허용 — {'·'.join(on)} 소속 종목만 신규 매수", 'y'
    return dict(rows=rows, head=head, tone=tone, override=ov, made=(plan or {}).get('made'))


def one_liner(rep: dict) -> tuple[str, str]:
    """시황 리포트의 '한 줄 요약' 문단 → (문장, 날짜). 한국 장 마감(latest_kr)이 있으면 그걸 먼저."""
    for k in ('latest_kr', 'latest_daily'):
        r = (rep or {}).get(k) or {}
        m = re.search(r'##\s*한 줄 요약\s*\n+(.+?)(?:\n\s*\n|\n##|$)', r.get('markdown') or '', flags=re.S)
        if m:
            return m.group(1).strip().replace('\n', ' '), str(r.get('date') or '')
    return '', ''


def indices(rep: dict) -> list[dict]:
    """지수·자산 카드용 — 같은 이름이면 날짜가 늦은 쪽(한국 장 마감 리포트)을 쓴다."""
    by = {}
    for k in ('latest_daily', 'latest_kr'):
        f = ((rep or {}).get(k) or {}).get('facts') or {}
        for x in (f.get('indices') or []) + ((f.get('us') or {}).get('assets') or []) + ([f['hy']] if f.get('hy') else []):
            n = x.get('name')
            if n and (n not in by or str(x.get('date') or '') >= str(by[n].get('date') or '')):
                old = by.get(n) or {}
                by[n] = dict(x)
                for kk in ('spark', 'ma200', 'pulse'):        # 2026-11-15 한국 장 마감판엔 추이선이 없어 코스피·코스닥 칸이 비었다
                    if by[n].get(kk) is None and old.get(kk) is not None:
                        by[n][kk] = old[kk]
    return [by[n] for n in _CARD_ORDER if n in by]


# ── 그리기 ──────────────────────────────────────────────────────────────
_TONE = {'g': '#16A34A', 'r': '#DC2626', 'y': '#D97706', 'k': '#64748B'}


def hero(g: dict, line: str, line_date: str, chips: list[str], live: str = ''):
    """이번 주 시장 신호 — 밝은 카드(2026-11-14: 검은 배경이 무겁다는 지적). 운영 정보(오버라이드·데이터 점검)는 경영실로."""
    wk = next((r.get('date') for r in g['rows'] if r.get('date')), None)
    # 2026-11-15 — '확정(지난 금요일 주봉)'과 '진행 중(최근 종가)'을 이름으로 구분(날짜만 다른 숫자 두 벌이 헷갈렸다)
    gl = (f"<span><b>확정</b> ({_e(str(wk or '')[5:])} 주봉)</span>" if wk else '') + ''.join(
        f"<span>{_e(r['lab'])} <b>{_num(r['last'])}</b> · 5주선 {_num(r['ma'])} "
        f"<span class='{'p' if r['rule_ok'] else 'n'}'>({'위' if r['rule_ok'] else '아래'})</span></span>" for r in g['rows'])
    body = (f"<p><b style='color:var(--ink)'>오늘 시장</b> — {_e(line)} <span style='color:var(--ink-3);font-size:12px'>(AI 요약 · {_e(line_date)})</span></p>"
            if line else "<p>오늘 시황 요약 준비 중 — 평일 15:50(KST) 한국 장 마감 후 갱신.</p>")
    _html(CSS + f"""<div class="hm"><div class="hm-hero" style="--tone:{_TONE.get(g['tone'], '#64748B')}">
      <div class="hm-kick">이번 주 시장 신호 · 한국 주봉 5주선{f' · {_e(wk)} 주봉 기준' if wk else ''}</div>
      <h3>{_e(g['head'])}</h3>
      <div class="gl">{gl}</div>
      {f'<div class="gl">{live}</div>' if live else ''}
      {body}
      <div class="hm-chips">{''.join(f'<span class="hm-chip">{c}</span>' for c in chips)}</div>
    </div></div>""")


def _bp(v) -> str:
    return '<span class="z">-</span>' if v is None else f'<span class="z">{v:+.0f}bp</span>'


# 그림(data URI) 안에서는 페이지의 var(--pos) 가 안 먹는다 — dashboard.py 테마와 같은 값(tests/test_ui_home_svg 가 대조)
C_POS, C_NEG, C_INK3 = '#15803D', '#DC2626', '#4B5563'


def _svg_bg(svg: str, height: int, cls: str = 'hm-svg', margin: str = '0', inner: str = '') -> str:
    """SVG → 배경 이미지 span(다른 span 안에도 들어간다). ⚠️ st.html 은 <svg> 태그를 오류 없이 지운다 — 이 파일의 그림은 전부 여기를 거친다.
    (2026-12-22: 상승 종목 비율·수급 띠·신용잔고가 인라인 <svg> 라 배포 화면에서 비어 있었다)"""
    from urllib.parse import quote
    svg = svg.replace('<svg ', "<svg xmlns='http://www.w3.org/2000/svg' preserveAspectRatio='none' ", 1)
    return (f"<span class='{cls}' style=\"display:block;position:relative;height:{height}px;margin:{margin};"
            f"background:url('data:image/svg+xml,{quote(svg)}') no-repeat center/100% 100%\">{inner}</span>")


def _dot(x: float, y: float, color: str, d: float = 4.4) -> str:
    """둥근 점 — 그림을 가로로 늘려도 타원이 되지 않는다(<circle> 은 넓은 화면에서 납작해진다)."""
    return (f"<path d='M{x:.1f} {y:.1f}h.01' stroke='{color}' stroke-width='{d}' stroke-linecap='round' "
            f"vector-effect='non-scaling-stroke'/>")


def _spark(vals, color: str) -> str:
    """최근 3개월(≈63거래일) 종가 스파크라인 — 2026-11-15. 축·눈금 없이 모양만."""
    v = [float(x) for x in (vals or []) if x is not None]
    if len(v) < 5:
        return "<div style='height:30px'></div>"
    lo, hi = min(v), max(v)
    rg = (hi - lo) or 1
    W, H = 200, 30
    pts = ' '.join(f"{i / (len(v) - 1) * (W - 3):.1f},{H - 3 - (x - lo) / rg * (H - 6):.1f}" for i, x in enumerate(v))
    ly = H - 3 - (v[-1] - lo) / rg * (H - 6)
    svg = (f"<svg viewBox='0 0 {W} {H}'>"
           f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='1.6' vector-effect='non-scaling-stroke'/>"
           f"{_dot(W - 3, ly, color)}</svg>")
    return _svg_bg(svg, H, 'hm-spk', '4px 0 2px')


_PKEY = {'d1': ('d1', '1일'), 'w1': ('d5', '5일'), 'm1': ('m1', '1개월')}


_IDX_ETF = {'S&P500': 'SPY', '나스닥': 'QQQ', '다우': 'DIA', '필라델피아 반도체': 'SOXX', '코스피': '069500', '코스닥': '229200',
            '금': 'GLD', '미국 10년물(%)': 'IEF', 'WTI 유가': 'USO'}


def market_cards(rows: list[dict], asof: str = '', period: str = 'd1'):
    """글로벌 마켓 — 7 × 2. 큰 등락 = 고른 기간(일·주·월), 스파크라인 = 최근 3개월. 없는 값은 '-'(지어내지 않음).
    2026-11-15: 기간 전환 연동 + 스파크라인."""
    key, lab = _PKEY.get(period, _PKEY['d1'])
    others = [(k, l) for k, l in (('d1', '1일'), ('d5', '5일'), ('m1', '1개월')) if k != key]
    cards = []
    for x in rows:
        nm = x.get('name')
        neu = nm in _NEUTRAL
        bp = x.get('unit') == 'bp'
        f = (lambda k: _bp(x.get(k))) if bp else (lambda k: _pct(x.get(k), neutral=neu, nd=1))
        ab = x.get('above_200d')
        sub = "<i class='sp'> · </i>".join(f"<span class='u'>{l} {f(k)}</span>" for k, l in others)   # 폰: 단위마다 한 줄
        if bp:
            t1 = f"1년 저점 {x['from_52w_low']:+.0f}bp" if x.get('from_52w_low') is not None else '1년 저점 -'
        else:
            t1 = f"고점 {x['from_52w_high']:+.1f}%" if x.get('from_52w_high') is not None else '고점 -'
        if ab is None:     # 12-20 폰에선 .sp·.l200 을 숨겨 '고점 -31.1%200일선 -' 처럼 붙어 보였다 → 같은 클래스로 감싼다
            t2 = "<span class='l200'>200일선 -</span>"
        else:
            dot = 'var(--ink-3)' if (neu or bp) else ('var(--pos)' if ab else 'var(--neg)')
            t2 = f"<span style='color:{dot}'>●</span><span class='l200'> 200일선 {'위' if ab else '아래'}</span>"
        px = f"{x['close']:.2f}%" if bp and x.get('close') is not None else _num(x.get('close'))
        big = _bp(x.get(key)) if bp else _pct(x.get(key), neutral=neu)
        mv = x.get(key)
        col = '#94A3B8' if (neu or bp or mv is None) else ('#16A34A' if mv > 0 else '#DC2626')
        _etf = _IDX_ETF.get(nm)       # 2026-11-28 지수 이름 → 대표 ETF 종목 분석(구성 비중·PER·PBR)
        _nm = (f"<a class='hm-a' href='{LINK_BASE}?sym={_etf}' target='_blank' rel='noopener' title='대표 ETF {_etf} 분석 — 구성 종목·비중'>{_e(nm)} ↗</a>"
               if _etf else _e(nm))
        cards.append(f"""<div class="hm-card"><div class="nm">{_nm}</div>
          <div class="px">{px}</div><div class="d1">{big} <span style='font-size:11px;color:var(--ink-3);font-weight:500'>{lab}</span></div>
          {_spark(x.get('spark'), col)}
          <div class="sub">{sub}<br><span class='u'>{t1}<i class='sp'> · </i>{t2}</span></div></div>""")
    _html(CSS + f"""<div class="hm"><div class="hm-sec"><b>글로벌 마켓</b>
      <span>큰 숫자 = 고른 기간 등락 · 선 = 최근 3개월 · 고점 = 52주 고점 대비 · VIX·환율·금리·달러·유가·스프레드는 오르면 위험이라 색 없음 · bp = 0.01%p</span></div>
      <div class="hm-grid">{''.join(cards) or '<div class="hm-src">지수 데이터 없음</div>'}</div>
      <div class="hm-src">출처: Yahoo Finance · FRED(하이일드 스프레드 = ICE BofA US High Yield OAS) · market_report.py · 마지막 갱신: {_e(asof)}</div></div>""")


LINK_BASE = ''      # dashboard 가 넣는다 — 종목 이름 링크(새 창 → 종목 분석)의 앱 주소. 2026-11-14


def _a(name, sym=None) -> str:
    """종목 이름 → 새 창으로 종목 분석(?sym=). 코드가 없으면 글자만."""
    if not sym:
        return _e(name)
    return f"<a class='hm-a' href='{LINK_BASE}?sym={_e(sym)}' target='_blank' rel='noopener' title='새 창에서 종목 분석'>{_e(name)}</a>"


def _lead2(s: dict) -> str:
    mem = s.get('members') or []
    names = [m['name'] for m in mem[:2]] if mem else [s.get('lead')]
    return '·'.join(_e(n) for n in names if n)


def _sec_rows(ss: list[dict]) -> str:
    """**집계 묶음 줄** — 업종·테마가 같이 쓴다. 누르면 구성 종목이 펼쳐진다(<details>, 서버 왕복 없음).

    2026-12-16 차니 "테마등락만 포맷이 좀 다르지 않니?" — 같았다고 생각한 건 카드 구조뿐이고
    **줄 서식은 달랐다**: 업종은 한 줄에 `이름 · 보조 · ▶ … 오른쪽 끝에 등락률`,
    테마는 두 줄에 `이름 등락률` / `대표주 세 개`. 같은 질문이면 같은 모양이어야 한다.
    보조 문구만 다르므로(업종 `12종` · 테마 `10/12종 상승`) `sub` 로 갈아 끼운다.
    """
    out = []
    for s in ss:
        sub = s.get('sub') or (f"{s['n']}종" if s.get('n') else '')
        head = (f"<span>{_e(s['name'])} <em>{sub} · {_lead2(s)}</em>"
                # 2026-12-15 차니 — `▶` 가 혼자 다음 줄로 내려갔다(쇼츠 3페이지 'LG씨엔에스' 뒤).
                #   `.hm-row` 의 `overflow-wrap:anywhere` 가 이름과 화살표 사이를 끊을 수 있다.
                #   둘 사이를 **끊기지 않는 공백**으로 묶으면 화살표가 마지막 이름을 따라다닌다.
                f"{'&nbsp;<i class=cv>▶</i>' if s.get('members') else ''}</span>{_pct(s['ret'], nd=1)}")
        mem = s.get('members') or []
        if mem:
            body = ''.join(f"<span>{_a(m['name'], m.get('sym'))}{_pct(m.get('ret'), nd=1)}</span>" for m in mem[:20])
            #   2026-12-16 — 20 을 빼던 것을 **실제로 보여 준 개수**로. 테마는 구성 종목을
            #   다 들고 오지 않고 대표주 3개만 준다 — 그때 '외 N종' 이 틀린 수가 됐다.
            rest = (s.get('n') or 0) - len(mem[:20])
            more = f"<span style='color:var(--ink-3)'>외 {rest}종</span>" if rest > 0 else ''
            out.append(f"<details class='hm-det'><summary>{head}</summary><div class='hm-mem'>{body}{more}</div></details>")
        else:
            out.append(f"<div class='hm-row'>{head}</div>")
    return ''.join(out) or "<div class='hm-kv'>-</div>"


def _breadth_box(m: dict, kr: bool, extra: dict | None = None) -> str:
    b = m.get('breadth_all') or {}
    up, dn, fl = b.get('up') or 0, b.get('down') or 0, b.get('flat') or 0
    tot = up + dn + fl
    if not tot:
        return "<div class='hm-box'><h5>오른 종목 비율</h5><div class='hm-kv'>등락 종목 수 없음</div></div>"
    bar = (f'<div class="hm-bar"><span style="width:{up / tot * 100:.1f}%;background:var(--pos)"></span>'
           f'<span style="width:{fl / tot * 100:.1f}%;background:#CBD5E1"></span>'
           f'<span style="width:{dn / tot * 100:.1f}%;background:var(--neg)"></span></div>')
    #  2026-12-16 #5 — 상승 비율만 적던 것을 **하락 비율도 같이** 적는다. 시황 문장은
    #  하락 쪽을 말하는데(급락일) 화면은 상승 쪽만 말해, 둘을 나란히 본 사람이 분모가
    #  다르다고 읽었다('상승 34%' 와 '하락 64%'). 분모는 하나(보합 포함)이고, 두 비율을
    #  같이 적으면 보합이 어디로 갔는지 한눈에 보인다.
    kv = [f"상승 <b class='p'>{up:,}</b> · 보합 {fl:,} · 하락 <b class='n'>{dn:,}</b> — "
          f"상승 {up / tot * 100:.0f}% · 하락 {dn / tot * 100:.0f}% ({tot:,}종 전체 기준)"]
    tt = m.get('turnover_txt') or (f"${m['turnover_bn']:,.0f}B" if m.get('turnover_bn') else None)
    kv.append(f"거래대금 합계 {tt}" if tt else '거래대금 -')
    if m.get('big_n'):
        kv.append(f"{'시총 1,000억+' if kr else '시총 $3억+'} {m['big_n']:,}종 중 상승 {m.get('breadth_up', '-')}%")
    eb = (extra or {}).get('breadth_all') or {}
    if eb.get('up') is not None:      # 한국 일간 — 네이버 전 종목(1,000억 미만 포함) 보조 숫자
        # 2026-11-23 — 한 카드 안에 분모가 셋(1,212 · 286 · 2,611)인데 관계를 안 적어
        #   "종목 수가 안 맞는다"는 지적을 받았다. 전부 맞는 숫자지만 **포함 관계와 출처가 다르다.**
        #   위 두 줄 = Yahoo 일봉 · 시총 1,000억+ / 이 줄 = 네이버 전 종목. 그걸 글로 밝힌다.
        _en = (eb['up'] or 0) + (eb.get('down') or 0) + (eb.get('flat') or 0)
        kv.append(f"<em>참고 · 코스피+코스닥 <b>전</b> 종목{f' {_en:,}종' if _en else ''}(네이버 · 위 {tot:,}종을 포함한 더 넓은 집합): "
                  f"상승 {eb['up']:,} · 하락 {eb.get('down', 0):,} · "
                  f"상한가 {eb.get('limit_up', '-')} · 하한가 {eb.get('limit_down', '-')}</em>")
    # ⭐ 2026-12-15 차니 "'시장 폭' 이라는 이름이 최선인가?" — 업계 용어(market breadth)라
    #   뜻이 바로 안 읽힌다. **카드가 크게 말하는 숫자가 곧 제목**이 되게 바꿨다(상승 비율).
    #   리포트 본문의 '시장 폭' 은 애널리스트 문체라 그대로 둔다 — 카드 제목만 일상어.
    #   ⚠️ 쇼츠가 이 <h5> 글자로 카드를 찾는다(buza-bot social/shot.py CARDS['breadth']).
    #      여기를 고치면 거기도 같이 고친다. 2026-11-23 에 안 고쳐서 두 장이 통째로 빠졌다.
    lab = (f"오른 종목 비율 — {'시총 1,000억+' if kr else '시총 $3억+'} {tot:,}종"
           + (' <span style="font-weight:500;color:var(--ink-3);font-size:11.5px">'
              '(Yahoo 일봉 · 우선주 포함)</span>' if kr else ''))
    return f"<div class='hm-box'><h5>{lab}</h5>{bar}<div class='hm-kv'>{'<br>'.join(kv)}</div></div>"


def _rank_box(title: str, rows: list[dict], tag_key: str | None = None, note: str = '') -> str:
    li = ''.join(f"<div class='hm-row'><span>{_a(x['name'], x.get('sym'))}"
                 f"{f' <em>{_e(x.get(tag_key))}</em>' if tag_key and x.get(tag_key) else ''}"
                 f"{' <em>상장 1년 미만</em>' if x.get('young') else ''}</span>{_pct(x.get('ret'), nd=1)}</div>" for x in rows)
    return f"<div class='hm-box'><h5>{title}</h5>{li or '<div class=hm-kv>해당 없음</div>'}{note}</div>"


def _go(text: str, go: str, mkt: str) -> str:
    """상자 제목 → 새 창에서 🧭 종목 발굴의 해당 재료 목록(?go=). 2026-11-15 — 옛 '→ 종목 발굴' 버튼 3개 대체."""
    return (f"<a class='hm-a' href='{LINK_BASE}?go={go}&mkt={mkt}' target='_blank' rel='noopener' "
            f"title='새 창에서 종목 발굴 목록 전체'>{text} ↗</a>")


_SUB = "<span style='font-weight:500;color:var(--ink-3);font-size:11.5px'>{}</span>"
PERIOD_LABEL = {'d1': '1일', 'w1': '최근 5거래일', 'm1': '최근 21거래일'}


def flow_period_box(sm: dict, period: str) -> str:
    """수급(주간·월간) — 외국인 5일·20일 누적 순매수 + 신용잔고 20일 변화(kr_flow.summary). 기관 누적은 원천에 없어 뺀다."""
    k, lab = ('d5', '5일') if period == 'w1' else ('d20', '20일')
    lines = []
    for mk, nm in (('KOSPI', '코스피'), ('KOSDAQ', '코스닥')):
        s = sm.get(mk) or {}
        v = s.get(k)
        lines.append(f"<div class='hm-row'><span><b>{nm}</b> 외국인 {lab} 누적</span>{_sgn(v, _jo(v))}</div>")
    cr = sm.get('credit') or {}
    if cr.get('v') is not None:
        lines.append(f"<div class='hm-row' style='display:block'><b>신용잔고</b> {cr['v'] / 1e4:,.1f}조 "
                     f"<em>20일 {cr.get('chg20', 0):+.1f}% · 고점 대비 {cr.get('from_peak', 0):+.1f}%</em></div>")
    when = (sm.get('KOSPI') or {}).get('date') or '-'
    return (f"<div class='hm-box'><h5>수급 — 외국인 누적 {_SUB.format(f'({lab} · {_e(when)}까지)')}</h5>"
            f"{''.join(lines)}<div class='hm-kv' style='margin-top:4px'>기관 누적은 원천(네이버 모바일)에 없어 일간에만 표시</div></div>")


def _theme_box(m: dict) -> str:
    """테마 등락 — 강세 3 · 약세 3. **줄 서식은 업종과 같다**(`_sec_rows`).

    2026-12-16 차니 A안: 전까지 강세만 큰 블록이고 약세는 꼬리에 작은 한 줄이라,
    제목이 '강세 테마' 인데 그 밑에 마이너스가 달리고 약세 쪽은 구성 종목도 못 봤다.
    우리 규칙은 **고점 대비 손절**이라 '내 테마가 빠지고 있나' 를 봐야 한다.
    같은 날 두 번째 지적: "테마등락만 포맷이 좀 다르지 않니?" — 맞다. 카드 구조만
    맞추고 줄 서식은 그대로였다. 이제 업종과 **같은 함수**로 그린다.
    """
    def rows(ts):
        out = []
        for t in ts:
            xs = list(t.get('lead') or [])
            # 2026-12-16 — 산출물의 `lead` 는 테마 부호와 상관없이 **많이 오른 순**이다.
            #   약세가 꼬리 한 줄이던 때는 안 보였는데 대등하게 올리니 드러났다:
            #   '딥페이크 -4.8%' 의 대표가 '아이씨티케이 +7.2%'. 빠지는 테마의 대표는
            #   많이 빠진 종목이다 — 화면에서 부호에 맞춰 뒤집는다(산출물은 그대로).
            if (t.get('ret') or 0) < 0:
                xs.sort(key=lambda x: (x.get('ret') is None, x.get('ret')))
            up, n = t.get('up'), t.get('n')
            out.append(dict(name=t.get('name'), ret=t.get('ret'), n=n,
                            # 업종의 `12종` 자리에 테마는 **묶음 안의 상승 비율**을 쓴다
                            sub=(f'{up}/{n}종 상승' if (up is not None and n) else (f'{n}종' if n else '')),
                            members=xs[:3]))
        return _sec_rows(out)

    tt, tb = m.get('themes_top') or [], m.get('themes_bottom') or []
    th = f"<div class='hm-sep t'>강세</div>{rows(tt[:3])}"
    if tb:
        th += f"<div class='hm-sep'>약세</div>{rows(tb[:3])}"
    return f"<div class='hm-box'><h5>테마 등락 {_SUB.format('(시장 테마 · 종목 단순평균)')}</h5>{th}</div>"


def market_today(m: dict, kr: bool, asof: str, flow: dict | None = None, period: str = 'd1', extra: dict | None = None):
    """시장 내부(한국·미국 × 일간·주간·월간 같은 모양). 2026-11-15 재배치.
    한국: 오른 종목 비율 · 수급 · 업종 등락 / 테마 등락 · 52주 신고가 · 특징주(일간)·급등주 · 대형주 상승 상위
    미국: 오른 종목 비율 · 돈이 몰린 종목 · 업종 등락 / 급등주 · 52주 신고가 · 대형주 상승 상위 · 대형주 하락 상위
    마지막 줄: 시총 상위 10(한 줄). 상자 제목 ↗ = 새 창 종목 발굴 목록. extra = 한국 일간 네이버 전 종목 숫자(보조)."""
    mk = 'KR' if kr else 'US'
    sec = sorted([s for s in (m.get('sectors') or []) if s.get('ret') is not None], key=lambda s: -s['ret'])
    if kr:
        mid = (flow_box(flow or {}, _snapshot()) if period == 'd1'
               else flow_period_box((flow or {}).get('summary') or {}, period))
    else:
        mid = _rank_box('돈이 몰린 종목 ' + _SUB.format('(거래대금 상위)'),
                        [dict(x, tag=x.get('tag') or (f"${x['amt_b']:,.1f}B" if x.get('amt_b') is not None else None))
                         for x in (m.get('turnover_top') or [])[:6]], 'tag')
    row1 = (_breadth_box(m, kr, extra) + mid +
            # 2026-12-06 차니: "강세업종, 약세 업종이랑 강세 테마가 뭐가 다른건지 잘 모르겠음".
            #   업종 = 공식 산업분류(KSIC) · 시총가중 / 테마 = 시장이 부르는 이름 · 단순평균.
            #   둘 다 '강세' 라고만 써 두니 같은 걸 두 번 보여 주는 것처럼 읽혔다.
            # ⭐ 2026-12-16 차니 — 강세·약세를 **한 상자**로. 두 상자였던 것은 같은 질문
            #   ("오늘 업종은 어디가 셌나")을 부호로만 갈라 둔 것이고, 양쪽을 나란히 봐야
            #   '오늘은 어느 쪽으로 기울었나'가 한눈에 읽힌다. 행 수(5+5)는 그대로 — 정보는
            #   하나도 안 줄었다. 쇼츠 컷③도 세 칸 → 두 칸이 되어 약세 업종이 화면에서
            #   빠지던 문제가 같이 풀린다(실측: 수급 0.498 + 합본 0.707 + 간격 = 1.223 < 자리 1.306).
            #   ⚠️ 쇼츠가 이 <h5> 글자로 카드를 찾는다(buza-bot social/shot.py CARDS['sector']).
            f"<div class='hm-box'><h5>업종 등락 {_SUB.format('(산업분류 · 시총가중)')}</h5>"
            f"<div class='hm-sep t'>강세</div>"
            f"{_sec_rows(sec[:SEC_N])}"
            f"<div class='hm-sep'>약세</div>"
            f"{_sec_rows(sorted(sec[-SEC_N:], key=lambda s: s['ret']))}</div>")
    nh = m.get('new_high_52w') or {}
    nh_t = _go(f"52주 신고가 {nh.get('n', '-')}종", 'h52', mk) + (
        f" {_SUB.format(f"/ {nh['universe']:,}종")}" if isinstance(nh.get('universe'), int) else '')
    nh_box = _rank_box(nh_t, (nh.get('top') or [])[:6])
    th_ = {'d1': 7, 'w1': 14, 'm1': 28}.get(period, 7)
    _cap = '(시총 1,000억+)' if kr else '(시총 $3억+)'
    if kr:
        # 2026-12-07 차니 승인 — '급등주' 와 '상승 상위' 는 **정렬 순서만 다른 같은 질문**이었다.
        #   12-04 실측: 여섯 줄 중 셋이 같은 종목(한국정보인증·신성델타테크·한컴위드),
        #   한국정보인증은 52주 신고가까지 세 박스 모두에 있었다. 하나로 합치고,
        #   빈 자리에 **하락 주도**를 넣는다(미국판엔 있는데 한국판엔 없었다).
        #   '돈이 몰렸다'는 사실은 사라지지 않는다 — 거래대금 꼬리표로 같은 줄에 붙인다.
        #   2026-12-15 차니 — 머리줄의 '· 돈이 몰린 곳은 꼬리표' 설명은 뺐다(꼬리표가 스스로
        #   '거래대금 37위' 라고 말한다). 이름도 '하락 주도' → **'하락 상위'** 로, 상승 쪽과 같은 꼴.
        _tag = {}
        for x in (m.get('featured') or []) + (m.get('turnover_top') or []) + ((extra or {}).get('featured') or []):
            if x.get('sym') and x.get('tag') and x['sym'] not in _tag:
                _tag[x['sym']] = x['tag']
        up_rows = [dict(x, tag=_tag.get(x.get('sym'))) for x in (m.get('top') or [])[:6]]
        up_box = _rank_box(_go('상승 상위', 'cap', mk) + ' ' + _SUB.format(_cap),
                           up_rows, 'tag')
        dn_rows = [dict(x, tag=_tag.get(x.get('sym'))) for x in (m.get('bottom') or [])[:6]]
        dn_box = _rank_box(_go('하락 상위', 'cap', mk) + ' ' + _SUB.format(_cap), dn_rows, 'tag')
        row2 = _theme_box(m) + nh_box + up_box + dn_box
    else:
        # 2026-12-07 — 미국판도 한국판과 **같은 네 칸**이다. 테마를 직접 만들면서 맞췄다
        #   (data/us_themes.json). 급등주·상승 상위 합치기도 한국판과 같은 이유로 적용.
        _tag = {x['sym']: x['tag'] for x in (m.get('featured') or []) + (m.get('turnover_top') or [])
                if x.get('sym') and x.get('tag')}
        up_box = _rank_box(_go('상승 상위', 'cap', mk) + ' ' + _SUB.format(_cap),
                           [dict(x, tag=_tag.get(x.get('sym'))) for x in (m.get('top') or [])[:6]], 'tag')
        dn_box = _rank_box(_go('하락 상위', 'cap', mk) + ' ' + _SUB.format(_cap),
                           [dict(x, tag=_tag.get(x.get('sym'))) for x in (m.get('bottom') or [])[:6]], 'tag')
        row2 = _theme_box(m) + nh_box + up_box + dn_box
    # 시총 상위 10 — 한 줄 칩(2026-11-15: 타일 2줄이 화면을 너무 차지)
    sat = {'d1': 4, 'w1': 8, 'm1': 16}.get(period, 4)
    chips = []
    for x in (m.get('megacaps') or [])[:10]:
        r = x.get('ret')
        a = min(abs(r or 0) / sat, 1) * 0.22
        bg = (f"color-mix(in srgb, var({'--pos' if (r or 0) > 0 else '--neg'}) {a * 100:.0f}%, var(--surface))" if r else 'var(--surface)')
        chips.append(f"<div class='hm-mc' style='background:{bg}'>{_a(x.get('name'), x.get('sym'))} {_pct(r, nd=1)}</div>")
    if kr:
        src = ("Yahoo Finance 일봉 · 대상 = 코스피·코스닥 시총 1,000억+ 중 일봉이 오늘·1일·5일·21일 전 모두 있는 종목(상장 1개월 미만 제외 → 일·주·월 같은 종목) · "
               "업종 = KSIC · 테마 = 네이버 테마 · "
               "수급·특징주·전 종목 등락 = 네이버 금융(market_report.py · tools/kr_flow.py)")
    else:
        src = ("Yahoo Finance 일봉 · 대상 = SEC 공시 미국 상장사 중 시총 $3억+ · Yahoo 일봉이 오늘·1일·5일·21일 전 모두 있는 종목"
               "(상장 1개월 미만·시세 이상치 제외 → 일·주·월 같은 종목) · 업종 = Yahoo industry(3종+ 묶음) · "
               "테마 = 직접 만든 목록(data/us_themes.json · 3종+ 묶음 · 단순평균) — "
               "유니버스가 SEC 공시 미국 상장사라 외국기업 ADR(TSM·ASML·NVO 등)은 빠진다")
    src += ' · market_internals.py'
    if not kr:
        src += _overnight_note()
    if period != 'd1' and m.get('since'):
        src += f" · 기간 {m['since']} 종가 → {m.get('asof')} 종가"
    _html(CSS + f"""<div class="hm">{_date_guard(asof, kr, period)}
      <div class="hm-three">{row1}</div>
      <div class="hm-four" style="margin-top:10px">{row2}</div>
      <div class="hm-mcs"><b>시총 상위 10</b>{''.join(chips) or '<span>-</span>'}</div>
      <div class="hm-src">출처: {src} · 마지막 갱신: {_e(asof)} · 상자 제목 ↗ = 새 창에서 종목 발굴 목록 전체 · 종목 이름 = 새 창 종목 분석</div></div>""")


def _date_guard(asof: str, kr: bool, period: str, snap: dict | None = None) -> str:
    """한 화면 두 날짜 금지(2026-12-20) — 위 지수 줄은 정본 스냅샷(kr_snapshot.asof), 이 상자들은
    시황 리포트(asof)에서 온다. 두 날짜가 다르면 **숨기지 않고 상자 위에 날짜를 박는다**
    (12-16: 같은 장을 두고 쇼츠·시황·화면이 다른 숫자를 말했다). 같으면 아무것도 그리지 않는다."""
    if not kr or period != 'd1':
        return ''
    sd = str(((snap if snap is not None else _snapshot()) or {}).get('asof') or '')[:10]
    md = str(asof or '')[:10]
    if not sd or not md or sd == md:
        return ''
    return (f"<div class='hm-kv' style='margin:0 0 8px;padding:6px 10px;border-radius:8px;"
            f"background:color-mix(in srgb,var(--neg) 10%,var(--surface))'>⚠️ 아래 상자는 <b>{_e(md)}</b> 자료입니다 — "
            f"위 지수(<b>{_e(sd)}</b>)와 날짜가 다릅니다. 다음 시황 갱신(평일 15:50) 때 맞춰집니다.</div>")


def _overnight_note(now=None) -> str:
    """미국 야간장이 지금 열려 있나 — 캡션 한 줄 (2026-12-07).

    나스닥·NYSE Arca 가 2026-12-06 부터 **21:00~04:00 ET** 에도 거래한다(한국 11:00~18:00).
    화면 숫자는 **16:00 ET 종가** 기준이고 야간 체결은 다음 거래일에 붙는다 — 한국 낮에
    보는 사람이 "지금 시세랑 다른데?" 하지 않게 그 사실을 적는다. 숫자를 새로 만들지 않는다.
    """
    try:
        import datetime as _dt
        from zoneinfo import ZoneInfo
        et = now or _dt.datetime.now(ZoneInfo('America/New_York'))
    except Exception:
        return ''
    h, wd = et.hour, et.weekday()          # 월=0 … 일=6
    # 한 주의 첫 세션은 **일요일 밤 21:00 ET** 에 열린다(= 한국 월요일 11:00). 마지막은
    #   금요일 저녁이라 **금요일 밤장은 없다.** 밤 21~24시는 일·월·화·수·목, 새벽 0~4시는 월~금.
    night = (h >= 21 and wd in (6, 0, 1, 2, 3)) or (h < 4 and wd in (0, 1, 2, 3, 4))
    if not night:
        return ''
    return (' · 🌙 지금 미국 <b>야간장</b>이 열려 있다(21:00~04:00 ET) — 이 표의 숫자는 '
            '16:00 ET <b>종가</b> 기준이고, 야간 체결은 다음 거래일에 붙는다')


def sector_table(m: dict) -> list[dict]:
    """업종 전체 표(누락 없이) — 업종·종목 수·등락·대표 종목 2개."""
    return [{'업종': s['name'], '종목 수': s.get('n'), '등락(%)': s.get('ret'),
             '대표 종목': ', '.join(x['name'] for x in (s.get('members') or [])[:3]) or s.get('lead')}
            for s in sorted([s for s in (m.get('sectors') or []) if s.get('ret') is not None], key=lambda s: -s['ret'])]


def _jo(v):
    """억원 → '±1.23조' 또는 '±4,567억'."""
    if v is None:
        return '-'
    return f"{v / 1e4:+.1f}조" if abs(v) >= 1e4 else f"{v:+,.0f}억"


def _sgn(v, txt):
    if v is None or v == 0:
        return f"<span class='z'>{txt}</span>"
    return f"<span class='{'p' if v > 0 else 'n'}'>{txt}</span>"


def _credit_chart(dep: list, w: int = 300, h: int = 72) -> str:
    """신용잔고 추이 — SVG 꺾은선(서버 왕복 없음). 자료가 모자라면 빈 문자열.

    2026-12-06 차니: "신용잔고 누르면 신용잔고 그래프 볼 수 있어야 함".
    원천 = results/kr_flow.json 의 deposit[] (날짜 · 고객예탁금 · 신용잔고, 억원).
    """
    pts = [(str(d.get('date'))[:10], float(d['신용잔고'])) for d in dep
           if isinstance(d, dict) and d.get('신용잔고') is not None]
    if len(pts) < 5:
        return ''
    pts.sort(key=lambda x: x[0])
    vs = [v for _, v in pts]
    lo, hi = min(vs), max(vs)
    rng = (hi - lo) or 1.0
    pad = 6
    step = (w - pad * 2) / (len(vs) - 1)
    xy = [(pad + i * step, pad + (h - pad * 2) * (1 - (v - lo) / rng)) for i, v in enumerate(vs)]
    line = ' '.join(f"{x:.1f},{y:.1f}" for x, y in xy)
    area = f"{xy[0][0]:.1f},{h - pad:.1f} " + line + f" {xy[-1][0]:.1f},{h - pad:.1f}"
    up = vs[-1] >= vs[0]
    col = C_POS if up else C_NEG               # 전에는 어디에도 정의되지 않은 --up/--down 이었다
    svg = (f"<svg viewBox='0 0 {w} {h}'>"
            f"<polygon points='{area}' fill='{col}' opacity='.10'/>"
            f"<polyline points='{line}' fill='none' stroke='{col}' stroke-width='1.8' "
            f"stroke-linejoin='round' stroke-linecap='round' vector-effect='non-scaling-stroke'/>"
            f"{_dot(*xy[-1], col, 5.2)}</svg>")
    return (_svg_bg(svg, h, margin='6px 0 2px') +
            f"<div class='hm-kv'>{_e(pts[0][0][5:])} → {_e(pts[-1][0][5:])} · "
            f"최고 {hi / 1e4:,.1f}조 · 최저 {lo / 1e4:,.1f}조</div>")


# ⭐ 2026-12-15 차니 (3p) — "외국인, 기관, 개인 각각 차트로 표현해서 (최근 5거래일 혹은
#   20거래일쯤으로) 해당 기간 동안의 추이와 기간 합계로 표현하는 건 어떻게 생각해?"
#   글자 줄('외국인 -2.5조 · 기관 +0.1조 · 개인 +1.6조')은 **오늘 하루**만 말한다. 수급은
#   하루가 아니라 흐름이다 — 외국인이 20일 내내 팔았는지, 오늘만 팔았는지가 전혀 다른 말이다.
# 업종 등락 카드에 한쪽당 몇 줄을 보여 줄까 (2026-12-16 차니 — 5 → 4).
#   5+5 는 쇼츠 컷③에서 자리를 7.6% 넘겨 화면 전체가 그만큼 작아졌다(실측 1.405 vs 1.306).
#   4+4 면 1.288 로 전폭이 나온다. 폰에서 엄지만 한 글씨로 보는 매체라 그 7.6% 가
#   열 번째 업종보다 비싸다. 전체 업종은 바로 아래 히트맵에 다 있다.
SEC_N = 4

def _snapshot() -> dict:
    """단일 정본(results/kr_snapshot.json)을 읽는다 — **화면에서 디스크를 읽는 유일한 자리**.

    아래 계산 함수들은 이 값을 인자로 받는다. 저마다 읽으면 한 카드 안에서도 시각이
    갈리고, 테스트는 레포에 파일이 있느냐에 따라 결과가 바뀐다(2026-12-16 실제로 겪음).
    """
    try:
        import kr_snapshot as _KS
        return _KS.load() or {}
    except Exception:
        return {}


_FLOW_WHO = ('외국인', '기관', '개인')
FLOW_DAYS = 20


def _sealed_flow(iv: dict, snap: dict | None = None) -> dict:
    """수급 시계열의 **마지막 날을 마감 확정치로 덮는다** (2026-12-16 #2).

    `results/kr_flow.json` 의 마지막 행은 그 수집 워크플로가 **몇 시에 돌았느냐**에 달려
    있다. 12-16 은 12:58 KST(장중)에 돌아 외국인 -8,617억이 들어갔고, 마감 뒤 확정치는
    -9,364억이었다. 그런데 시황은 마감 뒤에 만들어져 -9,385억을 말했고, 쇼츠는 그 둘을
    섞어 '외국인 -8,617억 · 기관 +2,157억' 이라고 적었다 — 한 화면에 두 시각이 섞였다.

    고치는 자리는 **읽는 쪽이 아니라 하나의 정본**이다(kr_snapshot). 여기서는 그 정본이
    있으면 같은 날짜의 행만 갈아 끼운다. 정본이 없으면 있는 대로 쓴다(옛 동작).

    ⚠️ 스냅샷은 **인자로 받는다** — 여기서 디스크를 읽으면 인자가 있으나 마나가 되고,
    화면에 뭐가 나올지 파일의 유무에 달린다(테스트가 실제로 그렇게 깨졌다).
    """
    fl = (snap or {}).get('flow') or {}
    if not fl or not snap.get('sealed'):
        return iv or {}
    out = {}
    for mk, rows in (iv or {}).items():
        sealed = fl.get(mk) or {}
        if not sealed.get('date') or sealed.get('prov'):
            out[mk] = rows
            continue
        out[mk] = [(dict(r, **{w: sealed.get(w, r.get(w)) for w in _FLOW_WHO})
                    if str((r or {}).get('date') or '')[:10] == sealed['date'] else r)
                   for r in (rows or [])]
    return out


def _flow_series(iv: dict, days: int = FLOW_DAYS) -> list:
    """코스피+코스닥 **합산** 일별 순매수(억원). 오래된 날부터, 최근 `days` 거래일.

    왜 합산인가 — 시장별로 그리면 3명 × 2시장 = 6줄이라 카드가 두 배가 되고, 쇼츠 한 장에
    넣으면 아무것도 안 읽힌다. 시장별 숫자는 아래 접기(`코스피 · 코스닥 따로`)에 남긴다.
    """
    agg: dict = {}
    for rows in (iv or {}).values():
        for r in rows or []:
            d = str((r or {}).get('date') or '')[:10]
            if len(d) != 10:
                continue
            a = agg.setdefault(d, {})
            for w in _FLOW_WHO:
                v = r.get(w)
                if v is not None:
                    a[w] = a.get(w, 0.0) + float(v)
    return [(d, agg[d]) for d in sorted(agg)][-days:]


def _flow_strip(series: list, who: str, scale: float, w: int = 300, h: int = 26) -> str:
    """하루치 순매수 막대 띠 — 0선 위 초록(순매수) · 아래 빨강(순매도).

    ⚠️ 세 띠는 **같은 자**(`scale`)로 그린다. 각자 최대값에 맞춰 늘리면 '기관이 외국인만큼
    샀다' 로 보인다 — 실제로는 한 자릿수 차이인 날이 흔하다. 눈금이 다른 그림을
    나란히 놓으면 그림이 거짓말을 한다.
    """
    n = len(series)
    if not n or scale <= 0:
        return ''
    mid = h / 2
    bw = max(1.5, (w / n) * 0.66)
    bars = []
    for i, (_, a) in enumerate(series):
        v = a.get(who)
        if v is None:
            continue
        x = (i + 0.5) * (w / n) - bw / 2
        ln = min(mid - 1, abs(v) / scale * (mid - 1))
        y = mid - ln if v >= 0 else mid
        col = C_POS if v >= 0 else C_NEG
        # 마지막 막대(가장 최근)는 진하게 — '오늘이 어디인가' 가 한눈에 보여야 한다
        bars.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{bw:.1f}' height='{max(ln, 0.8):.1f}' "
                    f"fill='{col}' opacity='{1.0 if i == n - 1 else 0.62}'/>")
    return _svg_bg(f"<svg viewBox='0 0 {w} {h}'>"
                   f"<line x1='0' y1='{mid}' x2='{w}' y2='{mid}' stroke='{C_INK3}' stroke-width='.6' "
                   f"stroke-dasharray='3 3' opacity='.55' vector-effect='non-scaling-stroke'/>{''.join(bars)}</svg>", h)


def _flow_chart(iv: dict, days: int = FLOW_DAYS) -> str:
    """외국인·기관·개인 세 줄 — 라벨 · 막대 띠 · 기간 합계. 자료가 모자라면 빈 문자열."""
    ser = _flow_series(iv, days)
    if len(ser) < 5:
        return ''
    scale = max((abs(a.get(w) or 0) for _, a in ser for w in _FLOW_WHO), default=0.0)
    if scale <= 0:
        return ''
    rows = []
    for who in _FLOW_WHO:
        # ⭐ 2026-12-16 차니 — 오른쪽 숫자는 **마지막 거래일**이다(전에는 20일 합계).
        #   쇼츠 컷③ 실물에서 카드가 '외국인 -6.8조'(20일), 자막이 '2.8조원을 팔았습니다'(당일)
        #   라고 동시에 말했다. 둘 다 맞는 숫자지만 보는 사람은 어느 쪽이 오늘인지 모른다
        #   (2026-10-19 '종목 수가 안 맞는다' 와 같은 종류). 오늘 시황이니 오늘 숫자를 크게,
        #   며칠째인지는 띠가 말한다.
        day = ser[-1][1].get(who)
        strip = _flow_strip(ser, who, scale)
        if not strip:
            continue
        rows.append(f"<div class='hm-flow'><span class='w'>{who}</span>"
                    f"<span class='s'>{strip}</span>"
                    f"<span class='t'>{_sgn(day, _jo(day)) if day is not None else '-'}</span></div>")
    if not rows:
        return ''
    # 원천(네이버)이 주는 것은 세 주체뿐이다 — 남는 몫은 접기 안 '기타(잔차)' 로 적는다.
    return (''.join(rows) + "<div class='hm-lg'><i class='up'></i><b>순매수</b>"
            "<i class='dn'></i><b>순매도</b><i class='ds'></i><b>0선</b>"
            f"<b>· {_e(ser[0][0][5:])}→{_e(ser[-1][0][5:])} {len(ser)}거래일</b>"
            f"<b>· 오른쪽 = {_e(ser[-1][0][5:])} 하루</b><b>· 개인·외국인·기관 (기타는 접기에)</b></div>")


def flow_box(fl: dict, snap: dict | None = None) -> str:
    """수급 박스 — 오늘(잠정) 외국인·기관 + 5·20일 누적(kr_flow) + 신용잔고. 날짜를 같이 적고 3일 넘게 묵으면 경고.
    입력 = dict(today={'KOSPI':{개인,외국인,기관},...}, today_date=, summary=kr_flow.summary, asof=오늘)."""
    import datetime as _dt
    sm = fl.get('summary') or {}
    td = fl.get('today') or {}
    lines = []
    # ⭐ 2026-12-15 차니 (3p) — 맨 위는 **세 투자자의 20거래일 추이 + 기간 합계**다.
    #   아래 시장별 숫자 줄은 접기로 내렸다 — 글자 줄은 '오늘' 만 말하는데, 수급에서 알고 싶은
    #   것은 '며칠째인가' 다. 쇼츠가 이 카드를 그대로 찍으므로 높이도 이 쪽이 작다.
    chart = _flow_chart(_sealed_flow(fl.get('investor') or {}, snap))
    if chart:
        lines.append(chart)
    mkt_rows = []
    #  2026-12-16 #2 — 시장별 숫자도 **마감 확정 정본**을 먼저 본다. 위 차트(_sealed_flow)와
    #  아래 시장별 줄이 다른 시각의 값을 말하면 한 카드 안에서 숫자가 어긋난다.
    _snap_fl = (snap or {}).get('flow') or {}
    for mk, lab in (('KOSPI', '코스피'), ('KOSDAQ', '코스닥')):
        t, s = td.get(mk) or {}, sm.get(mk) or {}
        _sf = _snap_fl.get(mk) or {}
        if _sf.get('date') and not _sf.get('prov'):
            t = dict(t or {}, **{k: _sf[k] for k in ('개인', '외국인', '기관', '기타') if _sf.get(k) is not None})
        # 2026-12-06 — 오늘 잠정치가 없는 날에도 kr_flow.investor 의 마지막 거래일에
        #   개인·외국인·기관이 다 들어 있다. 박스가 그걸 안 쓰고 외국인만 보여 줬다.
        if not t:
            _iv = (fl.get('investor') or {}).get(mk) or []
            if _iv and str(_iv[-1].get('date'))[:10] == str(s.get('date'))[:10]:
                t = _iv[-1]
        f1 = t.get('외국인') if t else s.get('d1')
        i1 = t.get('기관') if t else None
        bits = [f"외국인 {_sgn(f1, _jo(f1))}"]
        # 2026-12-06 차니: "박스 내 내용은 외국인 순매수 추이밖에 없어" — 기관·개인도 원천에 있다.
        if i1 is not None:
            bits.append(f"기관 {_sgn(i1, _jo(i1))}")
        p1 = t.get('개인') if t else None
        if p1 is not None:
            bits.insert(2, f"개인 {_sgn(p1, _jo(p1))}")
        #  2026-12-16 — 네이버는 세 주체만 준다. 남는 몫(= -(개인+외국인+기관))을 '기타(잔차)'
        #  로 적는다. 4분류(개인·외국인·기관·기타법인) 합이 0 이면 이게 기타법인이지만, 이
        #  API 로는 '기관' 이 기관계인지 확인할 길이 없어 **기타법인이라 단정하지 않는다.**
        e1 = t.get('기타') if t else None
        if e1 is not None:
            bits.insert(3, f"기타(잔차) {_sgn(e1, _jo(e1))}")
        if s.get('d5') is not None:
            # 2026-12-06 차니: "코스닥 줄바꿈 맘에 안 듦" — '외국인' 을 되풀이하면 줄이 길어
            # 20일 값만 혼자 다음 줄로 넘어간다. 위 줄에 이미 '외국인' 이 있다.
            bits.append(f"<em style='white-space:nowrap'>5일 {_sgn(s['d5'], _jo(s['d5']))}"
                        f" · 20일 {_sgn(s.get('d20'), _jo(s.get('d20')))}</em>")
        _top = ' · '.join(b for b in bits if not b.startswith('<em'))
        _sub = next((b for b in bits if b.startswith('<em')), '')
        mkt_rows.append(f"<div class='hm-row' style='display:block'><b>{lab}</b> {_top}<br>{_sub}</div>")
    if mkt_rows:
        if chart:
            lines.append("<details class='hm-det'><summary>코스피 · 코스닥 따로 보기"
                         "<i class='cv'>▶</i></summary>" + ''.join(mkt_rows) + "</details>")
        else:                      # 추이 자료가 없는 판 — 옛 글자 줄이 그대로 본문이 된다
            lines += mkt_rows
    cr = sm.get('credit') or {}
    if cr.get('v') is not None:
        head = (f"<b>신용잔고</b> {cr['v'] / 1e4:,.1f}조 "
                f"<em>(고점 대비 {cr.get('from_peak', 0):+.1f}% · {_e(cr.get('date'))})</em>")
        # 2026-12-06 차니: "신용잔고 누르면 신용잔고 그래프 볼 수 있어야 함".
        chart = _credit_chart(fl.get('deposit') or [])
        if chart:
            lines.append(f"<details class='hm-det'><summary>{head}<i class='cv'>▶</i></summary>{chart}</details>")
        else:
            lines.append(f"<div class='hm-row' style='display:block'>{head}</div>")
    when = fl.get('today_date') if td else (sm.get('KOSPI') or {}).get('date')
    stale = ''
    try:
        gap = (_dt.date.fromisoformat(str(fl.get('asof'))[:10]) - _dt.date.fromisoformat(str(when)[:10])).days
        if gap > 3:
            stale = f"<div class='hm-kv' style='color:var(--warn)'>⚠️ {gap}일 전 자료 — 수집 정지 확인 필요</div>"
    except Exception:
        pass
    tag = '오늘 잠정' if td else '최근 거래일'
    return (f"<div class='hm-box'><h5>수급 — 투자자별 매매 "
            f"{_SUB.format('(' + ('코스피+코스닥 · ' if chart else f'{tag} · ') + str(_e(when)) + ')')}</h5>{''.join(lines) or '<div class=hm-kv>수급 자료 없음</div>'}{stale}</div>")


def steps(rows: list[tuple]):
    """할 일 체크리스트 — (단계, 톤 g/y/r/k, 본문, 보조) . 표가 아니라 순서 목록이라 카드 목록으로(같은 디자인)."""
    col = {'g': 'var(--pos)', 'y': '#D97706', 'r': 'var(--neg)', 'k': '#CBD5E1'}
    body = ''.join(f"""<div class="hm-step"><span class="dot" style="background:{col.get(t, '#CBD5E1')}"></span>
        <span class="k">{_e(k)}</span><span class="v">{v}{f' <em>{sub}</em>' if sub else ''}</span></div>"""
                   for k, t, v, sub in rows)
    _html(CSS + f'<div class="hm"><div class="hm-steps">{body}</div></div>')


def account(led: dict, plan: dict, sectors: dict | None = None) -> dict:
    """실전 원장(한국) 요약. 2026-11-12: **토스 스냅샷(led['toss'])이 있으면 수량·평단·현재가·현금은 토스가 정답**
    (원장 현금은 11-11 손 입력 추정치였다 — 61,370 vs 토스 45,031). 고점·손절가·불타기 횟수는 원장(봇 상태).
    원장과 토스 수량이 다르면 mismatch 에 담는다(주문 직후 미체결·이중 체결을 화면에서 바로 보이게)."""
    kr = (led or {}).get('KR') or {}
    pos = kr.get('positions') or {}
    tz = (led or {}).get('toss') or {}
    th = {str(h.get('sym')): h for h in (tz.get('holdings') or [])}
    use_t = bool(th)
    dep = sum(float(d[1]) for d in (kr.get('deposits') or []) if len(d) > 1)
    cash = float(tz['cash_krw']) if use_t and tz.get('cash_krw') is not None else float(kr.get('cash_krw') or 0)
    rows, ev, cost, mism = [], 0.0, 0.0, []
    for code in sorted(set(pos) | set(th)):
        p, h = pos.get(code) or {}, th.get(code) or {}
        sh = float(h['qty']) if h.get('qty') is not None else float(p.get('shares') or 0)
        avg = h.get('avg_cost') if h.get('avg_cost') is not None else p.get('avg')
        px = h.get('last_price') if h.get('last_price') is not None else p.get('last_px')
        if use_t and float(p.get('shares') or 0) != sh:
            mism.append(f"{p.get('name') or h.get('name')} 원장 {float(p.get('shares') or 0):g}주 · 토스 {sh:g}주")
        ev += (px or avg or 0) * sh
        cost += (avg or 0) * sh
        # 고점은 **원장값(보유 중 최고 종가)** 그대로 쓴다. 2026-11-13: 여기서 현재가와 max 를 씌우는 바람에
        # 장중 신고가 종목은 고점만 올라가고 손절가(원장)는 그대로라 '손절 여유'가 규칙(-20%)과 어긋나 보였다.
        peak, stop = p.get('peak'), p.get('stop')
        mval = (px or avg or 0) * sh                       # 평가액
        pnl = (px - avg) * sh if (px is not None and avg is not None) else None
        sd = (sectors or {}).get(code) or {}
        rows.append(dict(종목=p.get('name') or h.get('name'), 코드=code, 업종=sd.get('upjong'), **{
            '수량(주)': sh, '평단(원)': avg, '현재가(원)': px, '평가액(원)': mval, '평가손익(원)': pnl,
            '수익률(%)': (px / avg - 1) * 100 if px and avg else None,
            '보유 고점(원)': peak, '손절가(원)': stop,
            # 손절 여유 = **지금 가격에서 손절가까지 남은 하락폭.** 고점에 있을 때 정확히 20.0 이 된다.
            # (옛 식 px/stop-1 은 분모가 손절가라 같은 상태에서 25% 로 나왔다 — 2026-11-13 정정)
            '손절 여유(%)': (1 - stop / px) * 100 if px and stop else None,
            '불타기': p.get('adds') or 0, '매수일': p.get('opened')}))
    tot = ev + cash
    # 업종 쏠림 — 평가액 기준 업종 비중 + 2종 이상 겹치는 테마(같이 빠질 위험)
    by, th_cnt = {}, {}
    for r in rows:
        v = (r['현재가(원)'] or r['평단(원)'] or 0) * r['수량(주)']
        by[r['업종'] or '미분류'] = by.get(r['업종'] or '미분류', 0) + v
        for t in ((sectors or {}).get(r['코드']) or {}).get('themes') or []:
            th_cnt.setdefault(t, []).append(r['종목'])
    top_sec = max(by.items(), key=lambda kv: kv[1]) if by else (None, 0)
    shared = sorted([(t, n) for t, n in th_cnt.items() if len(n) >= 2], key=lambda x: -len(x[1]))
    return dict(rows=sorted(rows, key=lambda r: -(r['수익률(%)'] if r['수익률(%)'] is not None else -1e9)), n=len(rows),
                ev=ev, cash=cash, tot=tot, dep=dep, pnl=tot - dep if dep else None,
                pnl_pct=(tot / dep - 1) * 100 if dep else None, unreal=ev - cost,
                cash_pct=cash / tot * 100 if tot else None,
                near=[r for r in rows if r['손절 여유(%)'] is not None and r['손절 여유(%)'] < 5],
                src='토스 스냅샷' if use_t else '봇 원장', at=tz.get('at'), mismatch=mism,
                top_sector=(top_sec[0], top_sec[1] / ev * 100 if ev else None), shared=shared[:4])


def health(rows: list[tuple]):
    """실행 건강 한 줄 — (이름, 톤, 값). 봇이 돌았나·토스 동기화·원장 대조. 11-09 이중 체결·11-10 미실행을 화면에서 바로."""
    col = {'g': 'var(--pos)', 'y': '#D97706', 'r': 'var(--neg)', 'k': 'var(--ink-3)'}
    chips = ''.join(f"<span style='display:inline-flex;gap:6px;align-items:center;font-size:12px;padding:4px 10px;border:1px solid var(--line);"
                    f"border-radius:999px;background:var(--surface)'><i style='width:8px;height:8px;border-radius:50%;background:{col.get(t)}'></i>"
                    f"<b style='font-weight:650'>{_e(k)}</b> {v}</span>" for k, t, v in rows)
    _html(CSS + f"<div class='hm' style='display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 2px'>{chips}</div>")


def account_cards(a: dict, kospi_since: float | None, since: str):
    def card(nm, big, sub, cls='z'):
        return f'<div class="hm-card"><div class="nm">{nm}</div><div class="px">{big}</div><div class="sub {cls}">{sub}</div></div>'
    c = [card('계좌 평가액', f"{a['tot']:,.0f}원", f"입금 {a['dep']:,.0f}원"),
         card('손익(입금 대비)', '-' if a['pnl'] is None else f"{a['pnl']:+,.0f}원",
              '-' if a['pnl_pct'] is None else f"{a['pnl_pct']:+.2f}%" + (f" · 코스피 {kospi_since:+.2f}%" if kospi_since is not None else ''),
              'z' if not a['pnl'] else ('p' if a['pnl'] > 0 else 'n')),
         card('보유', f"{a['n']}종", f"평가 {a['ev']:,.0f}원 · 평가손익 {a['unreal']:+,.0f}원",
              'z' if not a['unreal'] else ('p' if a['unreal'] > 0 else 'n')),
         card('현금', f"{a['cash']:,.0f}원", '-' if a['cash_pct'] is None else f"비중 {a['cash_pct']:.1f}%"),
         card('손절선 5% 이내', f"{len(a['near'])}종", ' · '.join(r['종목'] for r in a['near'][:3]) or '없음',
              'n' if a['near'] else 'z'),
         card('업종 쏠림(최대)', '-' if a['top_sector'][1] is None else f"{a['top_sector'][1]:.0f}%",
              f"{_e(a['top_sector'][0])} · 겹치는 테마 " + (', '.join(f"{t} {len(n)}종" for t, n in a['shared'][:2]) or '없음'),
              'n' if (a['top_sector'][1] or 0) > 30 else 'z')]
    _html(CSS + f"""<div class="hm"><div class="hm-sec"><b>🔐 내 실전 계좌 (토스 한국 · 소유자만)</b>
      <span>{_e(a['src'])} {_e(a.get('at') or '')} 기준 · 실시간 아님 · {since}부터 운용</span></div><div class="hm-acc">{''.join(c)}</div></div>""")


def events_box(ev: list[dict], days: int):
    """🗓️ 다가오는 일정 — 보유 종목에 걸린 것(실적 기한) · 내 규칙(오버라이드 종료·계획표) · 한국 · 미국."""
    tag = {'보유': ('#B91C1C', '#FEE2E2'), '실전 규칙': ('#1D4ED8', '#DBEAFE'), '내 규칙': ('#1D4ED8', '#DBEAFE'), '한국': ('#374151', '#F3F4F6'),
           '미국': ('#374151', '#F3F4F6')}
    rows = []
    for e in ev[:12]:
        fg, bg = tag.get(e.get('kind'), ('#374151', '#F3F4F6'))
        dd = '오늘' if e['dday'] == 0 else f"D-{e['dday']}"
        hot = e.get('hot') or e['dday'] <= 1
        rows.append(f"""<div class="hm-step" style="grid-template-columns:96px 52px 64px 1fr">
          <span class="k" style="font-variant-numeric:tabular-nums">{e['date'][5:]} ({e['wd']}){f"<br><em style='font-style:normal;font-weight:500;color:var(--ink-3);font-size:11.5px'>{_e(e['time'])} KST</em>" if e.get('time') else ''}</span>
          <span style="font-size:12px;font-weight:700;color:{'var(--neg)' if hot else 'var(--ink-2)'}">{dd}</span>
          <span><i style="font-style:normal;font-size:11px;font-weight:700;padding:2px 7px;border-radius:999px;color:{fg};background:{bg}">{_e(e.get('kind'))}</i></span>
          <span class="v"><b style="color:var(--ink)">{_e(e['name'])}</b>{f"<br>{_e(e['detail'])}" if e.get('detail') else ''}</span></div>""")
    body = ''.join(rows) or "<div class='hm-step'><span></span><span></span><span></span><span class='v'>예정된 일정 없음</span></div>"
    _html(CSS + f"""<div class="hm"><div class="hm-sec"><b>🗓️ 다가오는 일정 — {days}일</b>
      <span>날짜순 · 시각은 한국 시간</span></div><div class="hm-steps">{body}</div></div>""")


_PULSE_HELP = """<details style="margin:0 2px 8px"><summary style="cursor:pointer;font-size:12px;color:var(--accent);font-weight:650">
  오닐 방식이란? — 지수에 남은 '큰손의 매도 흔적'으로 시장 방향을 읽는 법</summary>
  <div class="hm-kv" style="padding:6px 2px 2px;max-width:980px">
  윌리엄 오닐(IBD 창업자, CAN SLIM 저자)은 개별 종목보다 <b>시장 방향</b>을 먼저 본다. 판단 재료는 지수의 가격과 거래량 두 가지.<br>
  ① <b>분배일</b> — 지수가 0.2% 이상 떨어졌는데 거래량은 전날보다 많은 날(기관이 판 흔적). 최근 25거래일 안에 5개 이상 쌓이면 상승세가 <b>압력</b>을 받는다.<br>
  ② <b>조정 → 반등 시도</b> — 고점 대비 7% 이상 밀린 뒤, 저점 다음 날부터 '반등 시도 n일째'를 센다. 저점을 다시 깨면 처음부터.<br>
  ③ <b>팔로스루 데이</b> — 반등 4일째 이후 지수가 1.25% 이상 오르고 거래량이 늘면 <b>상승 확인</b>. 오닐은 이때부터 신규 매수를 시작한다.<br>
  <span style="color:var(--ink-3)">이 사이트의 신규 매수 신호(주봉 5주선)와는 별개인 참고 지표 — 이 사이트에서 백테스트하지 않음.</span></div></details>"""
_PULSE_LEGEND = ("<div class='hm-legend'>단계: <b>조정 중</b>→<b>반등 시도 n일째</b>→<b>상승 확인</b>→<b>상승 추세</b>"
                 " · 상승 중 분배일 5개+ = <b>압력 받는 상승</b></div>")


_TU = {'d1': (30, '거래일', '날'), 'w1': (26, '주', '주'), 'm1': (12, '개월', '달')}


def _trend_card(label: str, pts: list[tuple], basis: str, period: str = 'd1') -> str:
    """상승 비율 막대 — 가로 폭을 꽉 채운다(2026-11-14: 막대 2개가 왼쪽에 몰려 빈칸이 컸다). 50% 점선 = 반반."""
    if not pts:
        return f"<div class='hm-card'><div class='nm'>{_e(label)}</div><div class='sub' style='margin-top:8px'>자료 준비 중 — 다음 시황 갱신부터 표시</div></div>"
    # 칸은 언제나 30개 — 기록이 짧으면 앞을 빈 칸으로(막대 2개가 폭을 다 차지해 '꽉 찬 자료'처럼 보이지 않게)
    slots, unit, day = _TU.get(period, _TU['d1'])
    pts = pts[-slots:]
    # 2026-12-17 차니 — 쇼츠와 같은 모양으로: 막대 → 꺾은선(신고가·신저가 차트와 같은 선 굵기).
    #   y축 0·50·100% 눈금, 50% 점선 기준선 유지. 빈 앞 구간은 선을 그리지 않는다.
    _off = slots - len(pts)
    _xy = [(300 * (_off + i) / max(slots - 1, 1), 62 - p / 100 * 60) for i, (_, p) in enumerate(pts)]
    _line = ' '.join(f'{x:.1f},{y:.1f}' for x, y in _xy)
    _dots = ''.join(_dot(x, y, C_POS) for x, y in _xy)
    # 그림은 배경이라 마우스를 못 받는다 — 투명 칸을 덮어 날짜·값을 띄운다
    _hover = ''.join(f"<i title='{_e(d)} 상승 {p:.0f}%' style='left:{(x + 3) / 306 * 100:.2f}%;width:{100 / slots:.2f}%'></i>"
                     for (x, _), (d, p) in zip(_xy, pts))
    bars = (f"<span class='yt' style='top:2px'>100%</span><span class='yt' style='top:32px'>50%</span>"
            f"<span class='yt' style='top:62px'>0%</span>"
            + _svg_bg(f"<svg viewBox='-3 0 306 64'>"          # 좌우 3 여백 — 양 끝 점이 잘리지 않게
                      f"<line x1='0' y1='32' x2='300' y2='32' stroke='{C_INK3}' stroke-width='1' stroke-dasharray='4 3' "
                      f"opacity='.55' vector-effect='non-scaling-stroke'/>"
                      f"<polyline points='{_line}' fill='none' stroke='{C_POS}' stroke-width='2' "
                      f"stroke-linejoin='round' stroke-linecap='round' vector-effect='non-scaling-stroke'/>{_dots}</svg>",
                      64, inner=_hover))
    last = pts[-1][1]
    avg = sum(p for _, p in pts) / len(pts)
    upd = sum(p >= 50 for _, p in pts)
    _md = lambda d: str(d)[5:].replace('-', '/')          # 2026-12-04 → 12/04
    ticks = ([_md(pts[0][0]), _md(pts[len(pts) // 2][0]), _md(pts[-1][0])] if len(pts) >= 3
             else [_md(d) for d, _ in pts])
    return (f"<div class='hm-card'><div class='nm' style='justify-content:flex-start;gap:0'>{_e(label)}<span style='font-weight:500'>{_e(basis)}</span></div>"
            f"<div style='display:flex;gap:14px;align-items:baseline;margin-top:2px'><span class='px {'p' if last >= 50 else 'n'}'>{last:.0f}%</span>"
            # ⭐ 2026-12-15 차니 "설명도 더 간결하게 — 범주를 넣어서 간단명료하게".
            #   전에는 색이 무슨 뜻인지 **글로** 설명했다('오른 종목이 더 많은 날 14번 · 점선 50%').
            #   글은 길고, 폰에서 줄이 깨졌고(12-10 에 `.u`/`.sp` 로 땜질했다), 그래도 색과 글이
            #   따로 놀았다. 색의 뜻은 **범례가 말한다** — 글은 숫자만 남긴다.
            f"<span class='sub'>최근 {len(pts)}{unit} · 평균 {avg:.0f}% · 과반 {upd}{day}</span></div>"
            f"<div class='hm-trend'>{bars}</div>"
            f"<div class='hm-lg'><i class='ln'></i><b>상승 종목 비율</b>"
            f"<i class='ds'></i><b>기준선 50%</b></div>"
            # 가로축 (2026-12-06 차니: "가로축 개선해야 돼 … 간결하고 가시성 좋게").
            #   전에는 '시작 → 끝' 한 줄이라 가운데 막대가 언제인지 읽을 수 없었다.
            #   시작·중간·끝 세 눈금이면 축으로 읽히고, 글자 수는 오히려 준다.
            f"<div class='hm-ax'>{''.join(f'<span>{_e(t)}</span>' for t in ticks)}</div></div>")


def pulse_box(idx_rows: list[dict]):
    """시장 추세 판정(오닐 방식, 참고) — 한·미 지수 카드 + 대형주 상승 비율 30거래일(한·미)."""
    tone = {'상승 추세': 'p', '상승 확인': 'p', '압력 받는 상승': 'n'}
    cards = []
    for x in idx_rows:
        pz = x.get('pulse') or {}
        if not pz:
            continue
        st_ = pz.get('state', '-')
        cls = tone.get(st_, 'z' if '반등' in st_ else 'n')
        sub = [f"분배일 {pz.get('dist_n', '-')}개(25거래일)"]
        if pz.get('ftd_date'):
            sub.append(f"팔로스루 {pz['ftd_date'][5:]}")
        elif '반등' in st_:   # 2026-11-24 — '다음에 볼 것'이 없었다
            n = pz.get('rally_day') or 0
            sub.append("상승 확인 조건: 4일째부터 +1.25%↑·거래량 증가" + (f" ({4 - n}거래일 뒤부터)" if n < 4 else " (지금 해당)"))
        if pz.get('low_date'):   # 2026-11-24 — '저점 (-48%)'가 저점 값처럼 읽혔다. 괄호 값은 고점 대비 낙폭
            sub.append(f"이번 조정 저점 {pz['low_date'][5:]} · 고점 대비 {pz.get('corr_dd', 0):+.1f}%")
        cards.append(f"""<div class="hm-card"><div class="nm">{_e(x.get('name'))}</div>
          <div class="px {cls}" style="font-size:17px">{_e(st_)}</div><div class="sub">{' · '.join(sub)}</div></div>""")
    if not cards:
        return
    _html(CSS + f"""<div class="hm"><div class="hm-sec"><b>시장 추세 판정 — 오닐 방식 (참고)</b>
      <span>지수의 가격·거래량으로 본 상승·조정 단계 · 매수 신호(주봉 5주선)와 별개 · 일봉 판정이라 기간 전환과 무관</span></div>{_PULSE_HELP}{_PULSE_LEGEND}
      <div class="hm-grid hm-g-auto">{''.join(cards)}</div></div>""")


def trend_box(trends: list[tuple], period: str = 'd1'):
    """대형주 상승 비율 — 일간 30거래일 · 주간 26주 · 월간 12개월(2026-11-15 기간 전환)."""
    tr = ''.join(_trend_card(*t, period=period) for t in trends)
    if tr:
        _html(CSS + f"<div class='hm'><div class='hm-two' style='margin-top:4px'>{tr}</div></div>")


def trend_points(hist: list[dict]) -> list[tuple]:
    """[{date,up,down,flat}] → [(date, 상승 비율 %)]"""
    out = []
    for h in hist or []:
        t = (h.get('up') or 0) + (h.get('down') or 0) + (h.get('flat') or 0)
        if t and h.get('up') is not None:
            out.append((str(h['date']), h['up'] / t * 100))
    return out


def macro_cards(V: dict):
    """매크로 국면 요약(2026-11-14 옛 '참고 — 미국 코어 스위치·옛 목표 비중' 접이식 대체). 매매 신호 아님 — 근거는 🌍 매크로."""
    c, ph, g, fl, ec = (V.get(k) or {} for k in ('core', 'phase', 'greed', 'flow', 'econ'))

    def card(nm, big, sub, cls='z'):
        return f'<div class="hm-card"><div class="nm">{nm}</div><div class="px {cls}" style="font-size:17px">{big}</div><div class="sub">{sub}</div></div>'
    cs = [card('경기 사이클 국면', f"{_e(ph.get('emoji', ''))} {_e(ph.get('name') or '-')}",
               f"과열 경고 {g.get('n', '-')}/3 — 우라가미 4계절 기준" if g else '우라가미 4계절 기준'),
          card('돈의 흐름', _e(fl.get('word') or '-'), '유동성·신용 스프레드·달러 종합'),
          card('경기', _e(ec.get('word') or '-'), '선행·동행 지표 종합'),
          card('미국 장기 추세', '-' if not c else ('200일선 위' if c.get('on') else '200일선 아래'),
               '-' if not c else f"S&P500 200일선 대비 {c.get('gap', 0):+.1f}%",
               'z' if not c else ('p' if c.get('on') else 'n'))]
    _html(CSS + f"""<div class="hm"><div class="hm-sec"><b>매크로 국면</b>
      <span>경기·유동성의 큰 그림 · 매매 신호 아님 · 근거는 🌍 매크로 탭</span></div>
      <div class="hm-grid hm-g4">{''.join(cs)}</div></div>""")


def heatmap_fig(rows: list[dict], unit: str = '조'):
    """업종 히트맵(시총 1조+) — 면적 = 시총, 색 = 등락(±5% 에서 포화, 0 = 회색). 봇 이미지는 작아서 기각됐지만 웹은 확대·호버 가능."""
    import plotly.graph_objects as go
    rows = [r for r in rows or [] if r.get('mc') and r.get('ret') is not None]
    if not rows:
        return None
    secs = sorted({r['sec'] or '기타' for r in rows})
    ids = [f"s:{x}" for x in secs] + [f"{r['sec'] or '기타'}/{r['sym']}" for r in rows]
    labels = secs + [r['name'] for r in rows]
    parents = [''] * len(secs) + [f"s:{r['sec'] or '기타'}" for r in rows]
    vals = [sum(r['mc'] for r in rows if (r['sec'] or '기타') == x) for x in secs] + [r['mc'] for r in rows]
    sec_ret = []
    for x in secs:
        rr = [r for r in rows if (r['sec'] or '기타') == x]
        sec_ret.append(sum(r['ret'] * r['mc'] for r in rr) / sum(r['mc'] for r in rr))
    col = sec_ret + [r['ret'] for r in rows]
    # finviz 식: 0% = 짙은 회색, ±5% 에서 포화 — 흰 글자가 어느 칸에서나 읽힌다(밝은 회색 중앙은 흰 글자가 안 보였다)
    fig = go.Figure(go.Treemap(ids=ids, labels=labels, parents=parents, values=vals, branchvalues='total', customdata=col,
                               marker=dict(colors=col, colorscale=[[0, '#B91C1C'], [0.5, '#4B5563'], [1, '#15803D']],
                                           cmid=0, cmin=-5, cmax=5, line=dict(width=1, color='#fff')),
                               textfont=dict(color='#fff'), root_color='#fff',
                               texttemplate='%{label}<br>%{customdata:+.1f}%',
                               hovertemplate='%{label}<br>시총 ' + ('$%{value:,.0f}B' if unit == '$B' else '%{value:,.1f}조') + '<br>%{customdata:+.2f}%<extra></extra>',
                               tiling=dict(pad=2), pathbar=dict(visible=False)))
    fig.update_layout(height=520, margin=dict(l=0, r=0, t=0, b=0), font=dict(family='Pretendard, Malgun Gothic, sans-serif', size=12))
    return fig


def today_box(me: list[tuple], bot: list[str], asof: str):
    """오늘 — '내가 할 일'(대부분 없음이어야 정상) + '봇이 한 일'. 1억 손실의 원인은 규율 → 화면이 '손대지 마라'를 먼저 말한다."""
    col = {'g': 'var(--pos)', 'y': '#D97706', 'r': 'var(--neg)'}
    mine = ''.join(f"<div style='display:flex;gap:8px;align-items:baseline;font-size:13.5px;margin:3px 0'>"
                   f"<i style='width:9px;height:9px;border-radius:50%;background:{col.get(t, '#9CA3AF')};flex:none;transform:translateY(1px)'></i>"
                   f"<span>{v}</span></div>" for t, v in me)
    done = ''.join(f"<div class='hm-row'><span>{_e(b)}</span></div>" for b in bot[:6]) or "<div class='hm-kv'>오늘 매매 없음</div>"
    _html(CSS + f"""<div class="hm"><div class="hm-two" style="grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);margin-top:10px">
      <div class="hm-box" style="border-left:4px solid var(--accent)"><h5>🙋 오늘 내가 할 일</h5>{mine}</div>
      <div class="hm-box"><h5>🤖 오늘 봇이 한 일 <span style='font-weight:500;color:var(--ink-3)'>({_e(asof)})</span></h5>{done}</div>
    </div></div>""")


def last_session(now) -> str:
    """지금(KST) 기준 '이미 끝난' 마지막 한국 거래일(주말만 보정, 휴장일 미보정). 15:30 전이면 전 거래일."""
    import datetime as _dt
    d = now.date() if hasattr(now, 'date') else now
    if not (now.weekday() < 5 and (now.hour, now.minute) >= (15, 30)):
        d -= _dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= _dt.timedelta(days=1)
    return str(d)


def date_items(now, kr: str, us: str, plan: str, bot: str | None = None) -> list[tuple]:
    """홈 '기준 시각' 한 줄(2026-11-12) — 상자마다 흩어진 날짜를 한 곳에. (라벨, 값, 낡음 여부).
    낡음 = 한국 종가가 마지막 장보다 앞 / 계획표가 8일+ / 봇이 평일 09:20 이후인데 오늘 안 돎."""
    import datetime as _dt
    ls = last_session(now)
    today = str(now.date())
    kr10, pl10, bt10 = str(kr or '')[:10], str(plan or '')[:10], str(bot or '')[:10]
    try:
        pl_old = (now.date() - _dt.date.fromisoformat(pl10)).days > 8
    except Exception:
        pl_old = True
    bot_due = now.weekday() < 5 and (now.hour, now.minute) >= (9, 20)
    return [('한국 종가', kr10 or '-', not kr10 or kr10 < ls),
            ('미국 종가', str(us or '-')[:10], False),
            ('주간 판정', pl10 or '-', pl_old)] + \
           ([('봇 실행', str(bot)[:16], bool(bot_due and bt10 != today))] if bot is not None else []) + \
           [('지금', now.strftime('%m-%d %H:%M KST'), False)]


def dates_strip(items: list[tuple]):
    bits = ''.join(f"<span style='margin-right:14px;white-space:nowrap'>{'📅 ' if i == 0 else ''}{_e(k)} <b style='color:{'#D97706' if old else 'var(--ink-1)'}'>"
                   f"{_e(v)}{' ⚠' if old else ''}</b></span>" for i, (k, v, old) in enumerate(items))
    _html(CSS + f"<div class='hm'><div style='font-size:12.5px;color:var(--ink-3);padding:6px 2px 2px;"
                  f"font-variant-numeric:tabular-nums'>{bits}<span style='color:var(--ink-3);white-space:nowrap'>⚠ = 늦음(주말만 보정·휴장일 미보정)</span></div></div>")


def rule_checkpoints(idx_rows: list[dict], kr: dict, flow_sum: dict | None, events: list[dict] | None) -> list[str]:
    """이번에 볼 것 — 숫자 조건(2026-11-12). 계산은 market_report.rule_checks 한 곳 — 봇 '확인할 것'과 같은 문장."""
    import re
    import importlib
    import market_report as _mr
    if not hasattr(_mr, 'rule_checks'):          # 배포 서버가 옛 모듈을 메모리에 들고 있는 일이 있었다(11-12 ui_home)
        _mr = importlib.reload(_mr)
    return [re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', _e(r)) for r in _mr.rule_checks(idx_rows, kr, flow_sum, events)]


def checkpoints_box(rows: list[str], asof: str):
    if not rows:
        return
    li = ''.join(f"<div class='hm-row' style='display:block;padding:5px 0'>{r}</div>" for r in rows)
    _html(CSS + f"""<div class="hm"><div class="hm-box"><h5>🎯 이번에 볼 것 — 숫자 조건 <span style='font-weight:500;color:var(--ink-3)'>({_e(asof)} 기준)</span></h5>{li}
      <div class="hm-src">출처: 시황 리포트 facts(지수 주봉 5주선·시장 폭) · tools/kr_flow.py · events.py — 규칙 계산, AI 아님 · 마지막 갱신: {_e(asof)}</div></div></div>""")


def report_card(date: str, kind: str, summary: str, why: list[str], checks: list[str], rules: list[str], engine: str):
    """시황 리포트(2026-11-14 2차) — 결론(한 줄) → 해설(지수·수급·업종·종목) → 다음에 볼 것. 숫자 표는 위 카드가 이미 보여 주므로 싣지 않는다."""
    import re as _re

    def _b(x):          # **굵게** 만 허용
        return _re.sub(r'\*\*(.+?)\*\*:?', r'<b>\1</b>', _e(x))
    wy = ''.join(f"<li>{_b(w)}</li>" for w in why[:5])
    ck = ''.join(f"<li>{_e(c)}</li>" for c in checks[:4])
    ru = ''.join(f"<div class='hm-row' style='display:block;padding:4px 0'>{r}</div>" for r in rules)
    _html(CSS + f"""<div class="hm"><div class="hm-box" style="padding:18px 20px">
      <div style="font-size:11.5px;font-weight:700;letter-spacing:.06em;color:var(--ink-3)">{_e(date)} · {_e(kind)}</div>
      {f'<div style="font-size:17px;font-weight:750;line-height:1.55;margin:6px 0 12px;color:var(--ink);letter-spacing:-.01em;max-width:980px">{_e(summary)}</div>' if summary else '<div style="font-size:12.5px;color:var(--ink-3);margin:6px 0 10px">AI 요약이 아직 없는 날입니다 — 아래 숫자 조건만 표시합니다.</div>'}
      {f'<ul class="hm-why">{wy}</ul>' if wy else ''}
      <div class="hm-two" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px">
        {f'<div><h5>다음 거래일에 볼 것 <span style="font-weight:500;color:var(--ink-3);font-size:11.5px">(AI)</span></h5><ol style="margin:0;padding-left:18px;font-size:12.5px;color:var(--ink-2);line-height:1.7">{ck}</ol></div>' if ck else ''}
        {f'<div><h5>숫자 조건 — 규칙 계산</h5>{ru}</div>' if ru else ''}
      </div>
      <div class="hm-src">작성: {_e(engine)} · 문장은 이 사이트 숫자만 근거(뉴스·전망 없음) · 숫자 조건 = 한국은 지수 5주선·시장 폭·수급, 미국은 200일선·분배일·시장 폭, 공통 7일 일정(규칙 계산) · 투자 권유 아님</div></div></div>""")


# ── 사용법 패널 (2026-11-14 재편: 한눈에 · 활용 루틴 · 전체 설명서) ─────────────────
# 문구·규칙 값·갱신 시각은 전부 manual.py 한 곳에서 온다(화면과 PDF 가 같은 원천). 여기는 그리기만.
import manual as MN

_MN_VER = '2026-12-22a'                     # manual.VERSION 과 같아야 함(tests/test_manual) — 클라우드 옛 모듈 재적재
if getattr(MN, 'VERSION', None) != _MN_VER:
    import importlib as _il
    MN = _il.reload(MN)


# 카드 전체가 버튼 — 컨테이너(key=obc_N) 안에 카드와 투명 버튼을 겹친다(2026-11-15 '열기' 버튼 줄 삭제).
_TOUR_CSS = """<style>
  [class*="st-key-obc_"] { position:relative; }
  [class*="st-key-obc_"] [data-testid="stElementContainer"]:has(.stButton) { position:absolute; inset:0; z-index:3; margin:0; width:auto !important; }
  [class*="st-key-obc_"] .stButton, [class*="st-key-obc_"] .stButton > *, [class*="st-key-obc_"] .stButton button { width:100% !important; height:100% !important; }
  [class*="st-key-obc_"] .stButton button { opacity:0; cursor:pointer; min-height:0; }
  [class*="st-key-obc_"] .stButton button:disabled { cursor:default; }
  [class*="st-key-obc_"]:hover .mn-tour:not(.on) { border-color:var(--accent); background:var(--accent-2); }
  .mn-tour { transition:border-color .12s, background .12s; }
  .mn-tour.on { border-color:var(--accent); box-shadow:0 0 0 3px var(--accent-2); }
  .mn-tour .k b { float:right; font-weight:600; letter-spacing:0; color:var(--accent); }
  @media (min-width:900px) { .mn-tour { min-height:224px; } }
  .mn-row { display:flex; justify-content:space-between; align-items:center; gap:6px 16px; flex-wrap:wrap; margin:0 2px; }
</style>"""


def _bot_link() -> str:
    return (f'{MN.tg_icon(15)}텔레그램 <a href="{MN.BOT}" target="_blank" style="color:var(--accent);font-weight:650;text-decoration:none">'
            f'{_BRAND.AT}</a> — 장 마감 시황 · 관심 종목 공시 알림')


def tour_head():
    """한 줄 규칙(굵게) → 풀이 한 줄 → [신뢰 등급 범례 | 텔레그램] 한 줄."""
    _html(CSS + MN.CSS + _TOUR_CSS + f"""<div class="mn"><div class="mn-lead" style="margin-bottom:6px">
      <div style="font-size:16px;font-weight:780;color:var(--ink);letter-spacing:-.02em;line-height:1.5">{_e(MN.lead())}</div>
      <div style="font-size:12.5px;margin-top:2px">{_e(MN.lead_sub())}</div></div>
      <div class="mn-row mn-src" style="margin-top:0"><span>{MN._legend()}</span><span>{_bot_link()}</span></div></div>""")


def tour_card(i: int, tab: str, q: str, d: str, feats: list, on: bool):
    """탭 하나 = 카드 하나: 탭 이름 → 질문 → 한 줄 → 기능(등급). 카드를 누르면 그 탭으로(dashboard 가 투명 버튼을 겹친다)."""
    li = ''.join(f"<li>{_e(f.split(' — ')[0])}{MN._tag(g)}</li>" for f, g in feats)
    _html(CSS + MN.CSS + _TOUR_CSS + f"""<div class="mn"><div class="mn-card mn-tour{' on' if on else ''}">
      <div class="k">{i} · {_e(tab)}<b>{'현재 탭' if on else '이동 →'}</b></div><div class="t">{_e(q)}</div><ul>{li}</ul></div></div>""")


def routines_panel():
    _html(CSS + MN.CSS + f'<div class="mn">{MN.sec_routines()}</div>')


# 사용법 상위 탭(2026-11-16 4차) — '전체 설명서' 탭을 없애고 하위 절을 상위로 올렸다. 개요 = 카드 + 운용 루틴 + PDF.
SECTION_TABS = [('rules', '📐 실전 규칙'), ('data', '🗄️ 데이터'), ('bot', '텔레그램 봇')]   # 봇 탭 아이콘 = 로고(tab_icon_css)


def tab_icon_css() -> str:
    """사용법 상위 탭 4번째(텔레그램 봇) 이름 앞에 공식 로고 — 탭 이름은 글자만 받으므로 CSS 로 붙인다."""
    u = MN.tg_icon_uri()
    if not u:
        return ''
    # Streamlit 탭은 div[role=tab](react-aria) — 옛 button[data-baseweb] 선택자는 안 맞았다(2026-11-16 배포 확인)
    return ('<style>.st-key-mn_tabs [role="tab"]:nth-child(4) [data-testid="stMarkdownContainer"] p::before'
            '{content:"";display:inline-block;width:15px;height:15px;margin-right:6px;vertical-align:-2px;'
            f'background:url("{u}") center / contain no-repeat;}}</style>')


def section_panel(sid: str):
    """상위 탭 하나 = 설명서 절 하나. 맨 위 제목 줄 형식은 개요의 '운용 루틴'과 같다(2026-11-16 디자인 일관성)."""
    sec = {x[0]: x for x in MN.SECTIONS}[sid]
    _html(CSS + MN.CSS + f'<div class="mn"><div class="mn-h"><b>{_e(sec[1])}</b><span>{_e(sec[2])}</span></div>{sec[3]()}</div>')


def pdf_row():
    import os
    pdf = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'docs', 'manual.pdf')
    c1, c2 = st.columns([5, 1.2], vertical_alignment='center')
    c1.caption("PDF — 개요 · 운용 루틴 · 실전 규칙 · 데이터 · 텔레그램 봇 합본, 규칙 값·백테스트 수치 자동 반영. " + MN.DISCLAIMER)
    if os.path.exists(pdf):
        with open(pdf, 'rb') as f:
            c2.download_button("PDF 내려받기", f.read(), file_name="stock-dashboard_사용설명서.pdf",
                               mime='application/pdf', key='mn_pdf', width='stretch')


def manual_internal():
    """🏛️ 경영실 — 공개 설명서에서 뺀 절(개선 내역 · 검증·한계). 2026-11-15."""
    for tab, (_sid, title, lead, fn) in zip(st.tabs([x[1] for x in MN.INTERNAL]), MN.INTERNAL):
        with tab:
            _html(CSS + MN.CSS + f'<div class="mn"><div class="mn-src" style="margin:0 2px 10px">{_e(lead)}</div>{fn()}</div>')
