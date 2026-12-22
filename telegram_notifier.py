"""
텔레그램 알림 모듈
"""
import re

import requests


def _mask(e) -> str:
    """예외 문구 속 봇 토큰 가리기 — requests 오류는 URL(/bot<토큰>/...)을 그대로 담아
    live/bot_last.txt 로 공개 저장소에 커밋됐다(2026-11-26 유출)."""
    return re.sub(r'bot\d+:[A-Za-z0-9_-]+', 'bot***', str(e))


def send_message(token: str, chat_id: str, text: str) -> bool:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        r = requests.post(url, json={
            'chat_id': chat_id,
            'text': text,
            'parse_mode': 'HTML',
        }, timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f"  [텔레그램 오류] {_mask(e)}")
        return False


def send_ops(token: str, chat_id: str, text: str) -> bool:
    """운영 경보(작업 실패·자료 정지·지표 이상). **평소에는 보내지 않는다** — 2026-12-22 차니:
    즉시 알림은 자금·규제·공개 숫자 오류만, 나머지는 운영 일보(tools/ops_report.py)로 모은다.
    일보는 이 문구를 받아 적는 것이 아니라 같은 원자료(워크플로 결과·신선도·지표 이력)를 직접 읽는다.
    되돌리기: 저장소 변수 OPS_ALERT_NOW=1 을 워크플로 env 로 넘기면 예전처럼 바로 보낸다."""
    import os
    if os.environ.get('OPS_ALERT_NOW') == '1':
        return send_message(token, chat_id, text)
    print('(즉시 알림 대상 아님 — 운영 일보로 집계)')
    return True


def send_photo(token: str, chat_id: str, photo_path: str, caption: str = '') -> bool:
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    try:
        with open(photo_path, 'rb') as f:
            r = requests.post(url, data={'chat_id': chat_id, 'caption': caption[:1024]},
                              files={'photo': f}, timeout=30)
        return r.status_code == 200
    except Exception as e:
        print(f"  [텔레그램 사진 오류] {_mask(e)}")
        return False


def build_message(hits: list, date_str: str) -> str:
    """hits: list of (market, symbol, name, result, earnings, tf_label)"""
    lines = [f"<b>📊 주식 스크리너 | {date_str}</b>"]
    lines.append(f"신호 종목 {len(hits)}개\n")

    for market, sym, name, result, earnings, tf_labels in hits:
        stars = '★' * result['total_signals']
        label = f"[{market}] {sym}" + (f" ({name})" if name != sym else '')
        lines.append(f"<b>{stars} {label}</b>")

        # 타임프레임
        if tf_labels:
            lines.append(f"  타임프레임: {' | '.join(tf_labels)}")

        # 활성 신호
        sig_map = {
            '52w_high': '52주신고가', 'ma5_ride': '5일선라이딩',
            'cup_handle': '컵위드핸들', 'ma_convergence': '이평선수렴',
            'rsi_macd': 'RSI/MACD', 'volume': '거래량폭발',
        }
        active = [sig_map[k] for k, v in result.items()
                  if isinstance(v, dict) and v.get('signal')]
        lines.append(f"  신호: {' | '.join(active)}")

        # 실적
        if earnings:
            from earnings import fmt_earnings
            e_str = fmt_earnings(earnings)
            if e_str:
                lines.append(f"  {e_str}")

        lines.append('')

    return '\n'.join(lines)


def test_connection(token: str, chat_id: str) -> bool:
    """봇 연결 테스트"""
    return send_message(token, chat_id, "✅ 스크리너 봇 연결 성공!")
