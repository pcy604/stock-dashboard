# -*- coding: utf-8 -*-
"""v1.9 신규·추가 매수 일시 중지 스위치 — live/v19_pause.json (저장소에 있는 파일이라 main 반영만으로 켜고 끈다).

{"paused": true, "since": "YYYY-MM-DD", "why": "..."}   끄려면 false 로 바꾸거나 파일을 지운다.
  · 막는 것: v1.9 신규 매수와 불타기. 계획표(plan.py)와 주문 봇(bot.py) 두 곳에서 각각 막는다.
  · 그대로 두는 것: 손절 · 주도주 탈락 매도 · 상한 덜기 · 이관 종목 매도 · 리버모어 랩 전부.
  · 파일이 깨져 읽을 수 없으면 '중지'로 본다 — 모르면 사지 않는다. 파일이 없으면 평소대로.
"""
import json
from pathlib import Path

FILE = Path(__file__).resolve().parent / 'v19_pause.json'


def why(path=None) -> str:
    """중지 중이면 이유(빈 문자열 = 평소대로)."""
    p = Path(path or FILE)
    if not p.exists():
        return ''
    try:
        d = json.loads(p.read_text(encoding='utf-8'))
        if d['paused'] is False:
            return ''
        return f"{d.get('why') or '이유 미기재'} ({d.get('since') or '날짜 미기재'}~)"
    except Exception as e:
        return f'중지 파일을 읽지 못함({type(e).__name__}) — 안전하게 매수 보류'


def drop_buys(orders, reason):
    """주문 목록에서 매수만 뺀다 → (남은 주문, 뺀 종목 이름)."""
    if not reason:
        return orders, []
    return [o for o in orders if o['side'] != 'BUY'], [o.get('name') or o['sym'] for o in orders if o['side'] == 'BUY']
