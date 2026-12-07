# -*- coding: utf-8 -*-
"""봇·브랜드 이름 **한 곳** (2026-12-07 차니 — "봇 사용자명 변경하는게 나을 듯").

의존성이 없다. 화면(dashboard·ui_home)·설명서(manual)·계정 연결(tg_link)이 모두 이걸 쓴다 —
전에는 같은 문자열이 두 저장소 10곳에 손으로 박혀 있어서, 바꾸는 날 하나만 빠뜨려도
죽은 링크가 사이트·PDF·카드에 남게 돼 있었다.

바꾸는 절차 (차니가 직접 — BotFather 는 사람만 쓸 수 있다)
  ① 텔레그램 @BotFather → /setusername → 이 봇 선택 → 새 사용자명.
     전 세계에서 유일해야 하고 반드시 `bot` 으로 끝난다.
  ② 아래 HANDLE 과 buza-bot `brand.HANDLE` 을 **같은 값으로** 고친다.
  ③ ⚠️ 옛 사용자명은 즉시 풀려 누구나 가져갈 수 있다. 이미 뿌린 링크(설명서 PDF·SNS)는
     그 순간부터 남의 봇으로 갈 수 있으니, 옛 이름을 여분 봇으로 선점해 두는 편이 안전하다.
  ④ 토큰·chat_id·구독자는 그대로다 — 이름표만 바뀐다.
"""

HANDLE = 'buza_alarm_bot'        # ← BotFather 에서 바꾼 뒤 여기 + buza-bot/brand.py 를 같이
NAME = 'STOCK STUDIAN'           # 표시 이름(BotFather /setname) — 2026-12-07 변경 완료
AT = f'@{HANDLE}'
URL = f'https://t.me/{HANDLE}'
