# Supabase 잠금 — 공개 키 3주, 그리고 한 달 열려 있던 표 (2026-12-13)

차니 지시: "state_files 랑 BUZA_ALARM 표에 RLS 켜고 service_role 만 읽기/쓰기, anon 외부 접근은
막는 SQL 만들어줘. 그리고 두 저장소 워크플로가 실제로 service_role 키를 쓰는지 코드 점검해줘."

점검해 보니 **증상 두 개가 서로 다른 원인**이었다. 하나는 정책이 아니라 키 문제였고,
다른 하나는 진짜로 열려 있었다.

## 1. live-plan 401 (42501) — 정책이 없어서가 아니라 **키가 틀렸다**

`state_files` 는 처음부터 RLS 가 켜져 있었고 정책이 없는 것도 **의도**다
(RLS on + 정책 없음 = service_role 전용. `vaults`·`voc` 주석에 그렇게 적혀 있다).
그러니 "정책을 만들면 되는" 문제가 아니었다. 거부당한 쪽이 service_role 이 아닌 것이다.

실측 (2026-12-13):

| 사실 | 값 |
|---|---|
| `state_files` 행 | 7 — **전부 buza-bot 것**(`user_prefs.json`·`ir_state.json` …) |
| `stock-dashboard/` 접두사 행 | **0개** (seed 를 한 번도 성공한 적 없다) |
| buza-bot 마지막 쓰기 | 2026-12-13 06:01 (`ir_state.json`) — 같은 표에 잘 쓰고 있다 |
| live-plan 최근 5회 | 12-05 성공 1회 · **12-05·12-07·12-07·12-13 실패 4회** |
| 12-13 로그 | `원장 내려받기 0/7개` → 초록 / `push 401 {"code":"42501"}` → 빨강 |

같은 Supabase 프로젝트에 buza-bot 은 쓰고 stock-dashboard 는 못 쓴다 →
**두 저장소의 GitHub Secret `SUPABASE_KEY` 값이 다르다.** stock-dashboard 쪽이 공개 키다.

### 왜 3주 동안 몰랐나 — 공개 키의 SELECT 는 **거부가 아니라 빈 배열**이다

RLS 는 "권한 없음"이 아니라 "보이는 행이 없음"으로 동작한다. 그래서

- `pull` → `200 []` → `⬇️ 원장 내려받기 0/7개` → **exit 0, 초록불**
- `push` → `42501` → 빨강

읽기가 조용히 0건이었다. 12-07 에 `continue-on-error` 를 걷어내고 끝값을 2(자격없음)/1(실패)로
가른 수리는 옳았지만, **'자격이 있는데 역할이 틀린' 세 번째 경우**를 보지 못했다.

게다가 감시가 이 사실을 한 번 잡았다가 놓쳤다. `platform_watch` R4 는 11-23 부터 매일
'자격 거부'를 울렸는데, 11-27 에 그걸 **오경보로 판정**하고 프로브를 `/auth/v1/health`
(아무 키나 200)로 바꿔 조용히 만들었다. 오경보 근거는 "앱은 멀쩡히 쓴다(usage_events 98건)"
였는데 — 그건 Streamlit Secrets 의 service_role 키였다. **Actions 의 키는 그때부터 공개 키였다.**
경보가 맞았고 진단이 틀렸다.

> 교훈: 경보를 끄기 전에 **경보가 보는 경로와 반례가 보는 경로가 같은지** 확인할 것.
> 여기서는 '앱'과 'Actions' 가 서로 다른 키를 쓰고 있었다.

### 수리
- `tools/state_store.py` — `key_role()`: 요청을 보내기 전에 키 생김새로 역할을 판별
  (`sb_secret_`·`sb_publishable_`·옛 JWT 의 `role` 클레임). 공개 키면 `::error::` + **exit 1**.
  서명은 검증하지 않는다 — 설정 실수를 잡는 용도지 위조를 막는 용도가 아니다.
- `tools/platform_watch.py` — R4 가 '살아 있나'와 '우리 키가 쓸 수 있는 키인가'를 **따로** 본다.
  살아 있는데 키가 공개면 `authfail`(연속 실패를 기다리지 않고 즉시 경보).
- buza-bot `tools/state_store.py` — `_sb()` 가 공개 키면 예외. 거기선 빈 상태를 받아 그대로
  병합·push 하면 **관심종목·명령 기록을 덮는다.**
- 테스트: stock-dashboard `tests/test_state_store.py` ⑥ · buza-bot `tests/test_state_store.py`.

### 차니가 해야 하는 것 (코드로 못 고친다)
GitHub → `pcy604/stock-dashboard` → Settings → Secrets and variables → Actions →
`SUPABASE_KEY` 를 **BUZA_ALARM 프로젝트의 service_role(또는 `sb_secret_`) 키**로 바꾼다.
(`SUPABASE_URL` 은 맞다. buza-bot 쪽 Secret 은 손대지 않는다 — 그건 잘 돌고 있다.)
그 다음에야 PC 에서 `python tools/state_store.py seed` 가 의미가 있다 — 지금 돌리면 같은 42501 이다.

## 2. `social_posts` — 한 달 동안 **정말로** 열려 있었다

BUZA_ALARM 16개 표 중 RLS 가 꺼진 유일한 표였다. `sql/social_posts.sql`(11-12)에
`alter table … enable row level security` 가 빠졌다. 공개 키만 있으면 SNS 초안·발행 기록
60행을 **누구나 읽고 고칠 수 있었다**(payload 에 발행 예정 문안이 들어간다).

공개 키는 웹에 나가는 값이 아니지만(이 제품에는 공개 키를 쓰는 프런트가 없다), 열려 있던 것은
사실이고 '우연히 아무도 안 들어왔다'는 보안이 아니다.

## 3. 나머지 15개 표 — 막혀는 있었지만 **조용히** 막혀 있었다

RLS 는 켜져 있는데 anon 에게 테이블 GRANT 가 남아 있었다(`vaults` 만 예외 — 거기만 회수돼 있었다).
GRANT 가 남아 있으면 ①의 '200 + 빈 배열'이 되고, 회수하면 `42501 permission denied` 가 된다.
이 저장소의 원칙("0건 저장을 ✅로 찍지 말 것")대로 **시끄러운 쪽**을 고른다.

또 `public` 스키마의 기본 권한이 anon 에게 전부 주도록 돼 있어 — **새 표를 만들 때마다
`social_posts` 가 되풀이된다.** 그 기본값도 바꾼다.

## 적용할 SQL
`buza-bot/sql/rls_lockdown.sql` (한 파일로 프로젝트 전체 · 다시 실행해도 안전).
① 16개 표 RLS on + anon·authenticated GRANT 회수 ② 트리거 함수 EXECUTE 회수 + search_path 고정
③ 앞으로 만드는 표의 기본 권한 ④ 0행이어야 하는 확인 쿼리.

적용 전 확인한 것: 이 프로젝트에 붙는 코드 중 anon 키를 쓰는 곳 **0곳**(Edit Function 0개,
정책 0개). Storage 버킷 `social`·`voc` 는 공개인 채로 둔다 — SNS 플랫폼이 이미지 URL 을
직접 받아 가야 한다. 버킷 공개는 객체 읽기만이고 표와 무관하다.

## 4. SQL 을 쓰면서 실측으로 잡은 함정

일회용 스키마(`_rls_probe`)를 만들어 revoke 문을 그대로 돌려 보고 바로 지웠다. 두 가지가 나왔다.

- **표·시퀀스**: `revoke all … from anon, authenticated` 로 충분하다
  (ACL 에 PUBLIC 항목이 없다 — `{postgres=…,anon=…,authenticated=…,service_role=…}`).
  회수 뒤 `has_table_privilege('anon', …)` = false. 목표 상태는 `vaults` 와 같아진다.
- **함수**: 같은 문장이 **안 먹는다.** 함수는 PostgreSQL 기본으로 **PUBLIC 에도** EXECUTE 가 있고
  (ACL 의 `=X/postgres`), anon·authenticated 만 회수하면
  `has_function_privilege('anon', …, 'EXECUTE')` 가 **그대로 true** 다. `from public, anon, authenticated`
  라야 false 가 된다. 처음 쓴 SQL 은 이 줄이 틀렸고, 돌려 보지 않았으면 "닫았다"고 보고했을 것이다.

또 `create or replace function` 은 `set search_path` 설정을 **지운다.** 그래서 `docs/sql/gov.sql`
의 함수 정의 자체에 `set search_path = public, pg_temp` 를 적어 뒀다 — 그 파일을 다시 돌려도
린트 0011 이 되살아나지 않게.

## 5. 적용 순서 (차니)

1. GitHub Secret `SUPABASE_KEY` 교체 (stock-dashboard 만) → live-plan 수동 실행으로 확인.
2. 노트북에서 `python tools/state_store.py seed` 1회 → `status` 로 7개 확인.
3. `sql/rls_lockdown.sql` 적용 → ④ 확인 쿼리가 **0행**.

1→2 를 먼저 하는 이유: 3을 먼저 하면 공개 키가 보던 '빈 배열'이 `42501` 로 바뀔 뿐, 원장은
여전히 안 올라간다. 다만 **열려 있는 표(`social_posts`)를 생각하면 3을 미룰 이유도 없다** —
세 가지는 서로를 막지 않는다. 순서는 '무엇이 먼저 고쳐지는지'를 보려는 것뿐이다.
