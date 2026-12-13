# -*- coding: utf-8 -*-
"""실전 계좌 원장을 git 대신 Supabase 에 보관 — 2026-11-30

왜
  저장소가 **공개**다(github.com/pcy604/stock-dashboard). `live/ledger.json` 에는 보유 수량·평균단가와
  함께 **현금 잔고·입금액**이 들어 있고 `live/trades.jsonl` 에는 체결 수수료까지 있다.
  화면(`dashboard._home_account`)은 소유자 로그인에만 보이게 막혀 있지만 **파일은 누구나 읽는다** —
  앱 레벨 접근제어만 있고 저장소 레벨이 없었다.

  2026-11-22 차니 결정("실전 원장 성과를 전부 공개한다")과 충돌하지 않는다. 공개하는 것은 **성과**고
  (수익률 %·종목명·규칙 때문에 무엇을 샀나), 빼는 것은 **계좌 규모**(현금·입금·수수료)다.
  공개분은 `live/public_perf.json` · `live/plan_public.json` 으로 따로 커밋한다(tools/publish_live.py).

  같은 문제를 buza-bot 이 2026-11-20 에 똑같이 풀었다(`buza-bot/tools/state_store.py`). 설계를 그대로 가져왔다.

쓰는 법
  python tools/state_store.py pull    # 실행 전 — 실패하면 exit 1(빈 상태로 돌다가 덮어쓰는 사고 방지)
  python tools/state_store.py push    # 실행 후 — 바뀐 파일만(크게 줄었으면 --force 를 요구)
  python tools/state_store.py seed    # 1회 이전용 — 지금 디스크 파일을 그대로 올림
  python tools/state_store.py status  # 원격에 무엇이 있나(값은 안 찍는다)

붙는 법: `supabase` 패키지가 아니라 **PostgREST + requests** 다(2026-12-07 — `_sb` 주석 참고).

자격 증명 (아래 순서로 찾는다)
  ① 환경변수 SUPABASE_URL · SUPABASE_KEY(service_role)
  ② .streamlit/secrets.toml 의 [store] url/key   ← 로컬 PC·Streamlit Cloud 가 이미 쓰는 자리(user_store.py)
  없으면 아무것도 하지 않고 1 을 돌려준다. **키가 없다고 원장을 지우지 않는다.**

표 만들기 (Supabase → SQL Editor, 한 번)
  create table if not exists state_files (
    name text primary key, data jsonb not null, updated_at timestamptz not null default now());
  alter table state_files enable row level security;   -- 정책을 만들지 않는다 → service_role 전용
  revoke all on table state_files from anon, authenticated;   -- 2026-12-13 추가

  RLS 만 켜면 공개 키의 SELECT 가 거부가 아니라 **200 + 빈 배열**로 온다 — '막혔다'가 아니라
  '없다'로 보인다. GRANT 까지 회수해야 42501 로 시끄럽게 실패한다. 프로젝트 전체 잠금은
  buza-bot/sql/rls_lockdown.sql · 근거 docs/research/2026-12-13_Supabase_RLS_잠금.md
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / '.state_base'
TABLE = os.environ.get('LIVE_STATE_TABLE', 'state_files')

# 저장소에서 빼고 Supabase 로 옮기는 파일 — 여기 있는 이름은 .gitignore 에도 있어야 한다.
#   ⚠️ 새 파일을 live/ 에 만들면 **여기에 올릴지 먼저 판단할 것.** 금액·체결·사람이 들어가면 올린다.
PRIVATE = [
    'live/ledger.json',        # 보유·평균단가·현금·입금·토스 스냅샷
    'live/trades.jsonl',       # 체결 내역(수량·단가·수수료)
    'live/plan_latest.json',   # 다음 주 계획 — 매수 금액·수량이 들어 있다
    'live/plan_latest.md',
    'live/bot_last.txt',       # 주문 봇 실행 로그
    'live/switch.json',
    'live/rs_snap.jsonl',
]
# 원격 키 앞에 붙인다 — buza-bot 과 같은 Supabase 프로젝트를 써도 이름이 겹치지 않게
PREFIX = 'stock-dashboard/'


def _creds():
    u, k = os.environ.get('SUPABASE_URL'), os.environ.get('SUPABASE_KEY')
    if u and k:
        return u, k
    p = ROOT / '.streamlit' / 'secrets.toml'
    if p.exists():
        try:
            try:
                import tomllib
            except ModuleNotFoundError:
                import tomli as tomllib
            s = (tomllib.loads(p.read_text(encoding='utf-8')).get('store') or {})
            if s.get('url') and s.get('key'):
                return s['url'], s['key']
        except Exception as e:
            print(f'⚠️ secrets.toml 읽기 실패: {e}')
    try:                                     # Streamlit 안에서 부를 때
        import streamlit as st
        s = st.secrets.get('store') or {}
        if s.get('url') and s.get('key'):
            return s['url'], s['key']
    except Exception:
        pass
    return None, None


def key_role(key: str) -> str:
    """키가 **어느 역할로** 붙는지 — 네트워크 없이, 키 생김새만으로 판별한다.

    'service'(RLS 통과) · 'anon'(공개 키 — 이 프로젝트의 표에는 아무것도 못 한다) · 'unknown'.

    왜 이게 필요한가 (2026-12-13)
      이 프로젝트의 표는 **RLS on · 정책 없음** 이다. service_role 만 통과한다. 그런데 공개 키로
      SELECT 를 하면 거부가 아니라 **200 + 빈 배열**이 온다. 그래서 `pull` 이
      `⬇️ 원장 내려받기 0/7개` 를 찍고 **초록불로** 지나갔다 — 11-23 ~ 12-13, 3주 내내.
      드러난 건 `push` 뿐이었다(42501: new row violates row-level security policy).
      `tools/platform_watch.py` 의 R4 감시도 `/auth/v1/health` 를 쓰는 탓에 '키가 유효함'까지만
      보고 '키의 역할'은 못 봤다. → 요청을 보내기 전에 키부터 본다.

    한계: 서명을 검증하지 않는다. 키가 **스스로 주장하는** 역할을 읽을 뿐이다
          (설정 실수를 잡는 용도지, 위조를 막는 용도가 아니다).
    """
    k = (key or '').strip()
    if k.startswith('sb_secret_'):
        return 'service'
    if k.startswith('sb_publishable_'):
        return 'anon'
    if k.startswith('eyJ'):                         # 옛 JWT 키 — payload 의 role 클레임
        import base64
        try:
            pay = k.split('.')[1]
            pay += '=' * (-len(pay) % 4)
            role = json.loads(base64.urlsafe_b64decode(pay.encode())).get('role', '')
        except Exception:
            return 'unknown'
        if role == 'service_role':
            return 'service'
        return 'anon' if role else 'unknown'
    return 'unknown'


def ready() -> bool:
    return all(_creds())


def _sb():
    """(엔드포인트, 헤더) — `supabase` 패키지가 아니라 **PostgREST 를 requests 로** 부른다.

    2026-12-07 사고: 여기서 `from supabase import create_client` 를 했는데 그 패키지가
    `requirements.txt` 에 없었다. 11-30 이관 뒤로 CI 는 **단 한 번도** 원장을 못 읽고 못 썼다
    (live-plan 로그 `ModuleNotFoundError: No module named 'supabase'`). pull 은
    `continue-on-error`, push 는 `|| echo ::warning` 이라 빨갛게 뜨지도 않았고, 그 사이
    `live/public_perf.json` 은 일주일 내내 '보유 0종' 으로 커밋됐다.
    같은 저장소의 `user_store.py` 는 처음부터 requests 로만 붙었다 — 그 방식으로 맞춘다.
      · 새 의존성이 없다(화면 부팅도 안 무거워진다).
      · 2026-10-21 에 배운 URL 함정을 그대로 물려받는다 — Data API 화면이 주는 URL 은
        `…supabase.co/rest/v1` 까지 들어 있다. `create_client` 는 그걸 받으면 그냥 죽는다.
    """
    u, k = _creds()
    if not (u and k):
        raise RuntimeError('Supabase 자격이 없다 — SUPABASE_URL/SUPABASE_KEY 또는 .streamlit/secrets.toml [store]')
    base = str(u).strip().rstrip('/')
    for suf in ('/rest/v1', '/rest'):
        if base.endswith(suf):
            base = base[: -len(suf)]
    h = {'apikey': k, 'Content-Type': 'application/json'}
    if str(k).startswith('eyJ'):      # 옛 JWT 키만 Bearer — 새 sb_secret_ 키는 apikey 헤더만 받는다
        h['Authorization'] = f'Bearer {k}'
    return base + f'/rest/v1/{TABLE}', h


def _req(method: str, sb, **kw):
    import requests
    url, h = sb
    r = requests.request(method, url, headers={**h, **kw.pop('extra_headers', {})},
                         timeout=kw.pop('timeout', 30), **kw)
    if r.status_code >= 400:
        raise RuntimeError(f'Supabase {method} {r.status_code}: {r.text[:300]}')
    return r


def _remote(sb, names=None):
    names = [PREFIX + n for n in (names or PRIVATE)]
    r = _req('GET', sb, params={'select': 'name,data',
                                'name': 'in.(' + ','.join(f'"{n}"' for n in names) + ')'})
    return {x['name'][len(PREFIX):]: (x['data'] or {}).get('text', '') for x in (r.json() or [])}


def _upsert(sb, rows: list):
    _req('POST', sb, json=rows,
         extra_headers={'Prefer': 'resolution=merge-duplicates,return=minimal'})


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def pull() -> int:
    """원격 → 디스크. 받은 내용을 .state_base 에도 적어 둔다(push 가 '바뀐 것만' 가리게)."""
    got = _remote(_sb())
    BASE.mkdir(parents=True, exist_ok=True)
    for n in PRIVATE:
        p, b = ROOT / n, BASE / n.replace('/', '__')
        if n in got:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(got[n], encoding='utf-8')
            b.write_text(got[n], encoding='utf-8')
        else:
            b.with_suffix(b.suffix + '.none').write_text('', encoding='utf-8')
    print(f'⬇️ 원장 내려받기 {len(got)}/{len(PRIVATE)}개')
    return 0


SHRINK_OK = 0.3      # 원격의 30% 밑으로 줄어든 파일은 사고로 본다


def push(force: bool = False) -> int:
    """디스크 → 원격.

    pull 을 안 했어도 올린다 — **차니 PC 가 원장의 주인**이고 거기선 pull 할 일이 없다
    (CI 는 pull → 수정 → push 로 돈다). 대신 사고를 두 겹으로 막는다:
      · 빈 파일은 안 올린다.
      · 원격보다 크게 줄어든 파일(30% 미만)은 멈추고 `--force` 를 요구한다
        — 쓰다 만 파일이 멀쩡한 원장을 덮는 것이 이 저장소에서 제일 무서운 사고다.
    """
    sb = _sb()
    remote = _remote(sb)
    rows, warn = [], []
    for n in PRIVATE:
        f, b = ROOT / n, BASE / n.replace('/', '__')
        if not f.exists():
            continue
        mine = f.read_text(encoding='utf-8')
        if not mine.strip():
            warn.append(f'{n}: 빈 파일 — 올리지 않음')
            continue
        if b.exists() and b.read_text(encoding='utf-8') == mine:
            continue                                   # pull 한 그대로면 올릴 것이 없다
        cur = remote.get(n)
        if cur and len(mine) < len(cur) * SHRINK_OK and not force:
            warn.append(f'{n}: 원격 {len(cur):,}자 → 로컬 {len(mine):,}자 로 크게 줄었다 — '
                        f'확인 후 `state_store.py push --force`')
            continue
        rows.append({'name': PREFIX + n, 'data': {'text': mine}, 'updated_at': _now()})
    for w in warn:
        print(f'::warning::{w}')
    if not rows:
        print('원장 변경 없음' if not warn else '올린 것 없음(위 경고 확인)')
        return 1 if warn else 0
    _upsert(sb, rows)
    print('⬆️ 원장 올리기: ' + ', '.join(r['name'][len(PREFIX):] for r in rows))
    return 1 if warn else 0


def seed() -> int:
    """지금 디스크에 있는 것을 그대로 올린다 — 이전할 때 한 번만."""
    rows = [{'name': PREFIX + n, 'data': {'text': (ROOT / n).read_text(encoding='utf-8')},
             'updated_at': _now()} for n in PRIVATE if (ROOT / n).exists()]
    if not rows:
        print('올릴 파일이 없다')
        return 1
    _upsert(_sb(), rows)
    print('seed:', ', '.join(r['name'][len(PREFIX):] for r in rows))
    return 0


def status() -> int:
    """원격에 무엇이 몇 바이트로 있나. **내용은 찍지 않는다.**"""
    got = _remote(_sb())
    for n in PRIVATE:
        print(f'  {"○" if n not in got else "●"} {n:28s} '
              + (f'{len(got[n]):,}자' if n in got else '(원격에 없음)')
              + ('  · 디스크에도 있음' if (ROOT / n).exists() else ''))
    return 0


def main(argv) -> int:
    cmd = argv[0] if argv else ''
    fn = {'pull': pull, 'push': (lambda: push('--force' in argv)),
          'seed': seed, 'status': status}.get(cmd)
    if not fn:
        print(__doc__)
        return 2
    # 끝값을 **구분**한다 (2026-12-07). 전에는 '자격 없음'과 '진짜 실패'가 똑같이 1 이라
    #   워크플로가 둘을 가려낼 수 없었고, 그래서 둘 다 경고로 삼켰다 — 패키지가 없어 한 주 내내
    #   원장을 못 읽은 걸 아무도 몰랐다(live-plan ModuleNotFoundError).
    #     2 = 자격이 없다(개발 PC·포크 — 건너뛰는 게 맞다)
    #     1 = 자격은 있는데 실패했다 → 워크플로는 여기서 **멈춰야 한다**
    if not ready():
        print('::warning::Supabase 자격이 없다 — 원장 동기화를 건너뛴다(파일은 건드리지 않음)')
        return 2
    role = key_role(_creds()[1])
    if role == 'anon':
        print('::error::SUPABASE_KEY 가 공개(anon·publishable) 키다 — 이 프로젝트의 표는 '
              'RLS on·정책 없음 이라 service_role 로만 읽고 쓴다. 읽기는 거부가 아니라 '
              '**빈 배열**로 와서 조용히 0건으로 보인다(3주를 그렇게 보냈다). '
              'Supabase → Project Settings → API Keys 의 service_role(또는 sb_secret_) 키로 '
              'GitHub Secrets 의 SUPABASE_KEY 를 바꿀 것.')
        return 1
    if role == 'unknown':
        print('::warning::SUPABASE_KEY 의 역할을 알아볼 수 없다(sb_secret_·sb_publishable_·JWT 중 '
              '어느 형식도 아니다) — service_role 키가 맞는지 직접 확인할 것')
    try:
        return fn()
    except Exception as e:
        print(f'::error::원장 저장소 {cmd} 실패: {type(e).__name__}: {e}')
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
