# -*- coding: utf-8 -*-
"""봇·브랜드 이름 **한 곳** (2026-12-07 차니 — "봇 사용자명 변경하는게 나을 듯").

의존성이 없다. 화면(dashboard·ui_home)·설명서(manual)·계정 연결(tg_link)이 모두 이걸 쓴다 —
전에는 같은 문자열이 두 저장소 10곳에 손으로 박혀 있어서, 바꾸는 날 하나만 빠뜨려도
죽은 링크가 사이트·PDF·카드에 남게 돼 있었다.

⚠️ 봇 사용자명(@handle)은 **바꿀 수 없다.** 텔레그램 공식 문서(core.telegram.org/bots/features):
  "Unlike the bot's name, the username cannot be changed later." BotFather 에 /setname 은 있어도
  /setusername 은 없다(2026-12-07 확인). 바꾸려면 새 봇을 만들어야 하고, 그러면 토큰이 새로 나고
  **구독자 전원이 새 봇을 직접 열어야 한다**(텔레그램은 사용자가 먼저 /start 해야 봇이 말을 건다).
  자세한 대가와 절차는 buza-bot `brand.py` 주석에. 옮기기로 하면 이 HANDLE 과 거기를 같이 고친다.
"""

HANDLE = 'buza_alarm_bot'        # ← 새 봇을 만든 날 여기 + buza-bot/brand.py 를 같이
NAME = 'STOCK STUDIAN'           # 표시 이름(BotFather /setname) — 2026-12-07 변경 완료
AT = f'@{HANDLE}'
URL = f'https://t.me/{HANDLE}'
