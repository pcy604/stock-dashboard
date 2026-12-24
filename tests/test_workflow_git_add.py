"""워크플로의 `git add` 는 **없는 파일에 죽지 않아야 한다.**

`git add a b c` 는 셋 중 하나만 없어도 `fatal: pathspec ... did not match any files`
+ exit 128 로 죽고, **아무것도 스테이징하지 않는다.** `shell: bash -e` 라 잡 전체가 실패한다.

이 사고는 두 번 났다 —
  · weekly-profile 에 이미 같은 교훈이 주석으로 적혀 있었고(하나씩 넘기는 for 문),
  · 2026-12-16 market-report 가 `results/kr_snapshot.json` 을 한 줄에 같이 적었다가
    그날 돌린 리포트 종류(daily)가 그 파일을 안 만들어 실패했다.
규칙: 경로를 둘 이상 적으려면 **`[ -f ]` 로 하나씩 거르거나**, 글롭+`|| true` 로 받아낸다.
"""
import pathlib
import re

WF = pathlib.Path(__file__).resolve().parent.parent / '.github' / 'workflows'
#  `git add <경로…>` — 플래그(-A·-u)나 `.` 는 없는 파일에 죽지 않으니 뺀다.
ADD = re.compile(r'\bgit add\s+(?P<args>[^\n|&;]+)')


def _paths(args: str) -> list[str]:
    """`git add` 뒤의 **경로만** 추린다 — 플래그·리다이렉션은 경로가 아니다."""
    out = []
    for tok in args.split():
        #   🚨 2026-12-23 — 여기서 `-A` 를 만나면 `return []` 로 **검사를 건너뛰고 있었다.**
        #      그런데 `git add -A <없는경로>` 도 똑같이 `fatal: pathspec … did not match` 로
        #      exit 128 이다(-A 는 경로를 선택적으로 만들지 않는다). research-rollforward 의
        #      커밋 단계가 바로 그 꼴이어서 측정에 성공하고도 회차가 빨갛게 떴다.
        #      → 플래그는 **건너뛰되** 검사는 계속한다. 경로가 하나도 없을 때만 해당 없음.
        if tok.startswith('-') or tok == '--':
            continue                       # 플래그 — 경로가 아니다
        if tok == '.':
            return []                      # git add . — 전부 담기라 해당 없음
        if '>' in tok or '<' in tok:
            break                          # `2>/dev/null` 부터는 경로가 아니다
        out.append(tok)
    return out


def _joined(text: str):
    """역슬래시로 이어진 줄은 **한 줄로 합쳐** 본다 — 받아내는 `|| true` 가 다음 줄에 있다."""
    out, buf, start = [], '', 0
    for n, line in enumerate(text.split('\n'), 1):
        if not buf:
            start = n
        if line.rstrip().endswith('\\'):
            buf += line.rstrip()[:-1] + ' '
            continue
        out.append((start, buf + line))
        buf = ''
    if buf:
        out.append((start, buf))
    return out


def test_every_git_add_survives_a_missing_file():
    bad = []
    for f in sorted(WF.glob('*.y*ml')):
        for n, line in _joined(f.read_text(encoding='utf-8')):
            if line.strip().startswith('#'):
                continue                   # 주석 속 'git add' 는 설명이다
            m = ADD.search(line)
            if not m:
                continue
            ps = _paths(m.group('args'))
            #  하나뿐이거나, 글롭이거나, 변수면 죽지 않게 받아낼 수 있다.
            explicit = [p for p in ps if not any(c in p for c in '*?[$')]
            if len(explicit) < 2:
                continue
            #  `[ -f "$f" ] && git add "$f"` 처럼 걸러 주면 통과.
            if '[ -f' in line or '-e ' in line:
                continue
            if '|| true' in line or '|| :' in line:
                continue                   # 죽어도 잡은 이어진다
            bad.append(f'{f.name}:{n}  {line.strip()[:110]}')
    assert not bad, (
        '없는 파일 하나에 잡이 죽는다 — `for f in …; do [ -f "$f" ] && git add "$f"; done` 로:\n'
        + '\n'.join(bad))
