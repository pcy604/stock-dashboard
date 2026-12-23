"""화면 언어 (2026-12-23) — 코드의 한국어 문구는 그대로 두고, **브라우저로 나가는 마지막 길목**에서만 바꾼다.

왜 문구마다 t('…') 를 씌우지 않나: 화면 문구가 6천 개가 넘고 여러 세션이 같은 파일을 매일 고친다. 전부 감싸면 계속 충돌하고,
새 문구를 넣을 때마다 감싸는 걸 잊는다. 길목에서 바꾸면 새 문구는 사전에 없을 뿐이고(한국어로 보인다) 환경변수 I18N_MISS=파일 로 누락 문구를 모을 수 있다.

규칙
- 기본은 한국어다. 한국어일 때 이 모듈은 메시지를 **건드리지 않는다**(첫 줄에서 돌아간다).
- 코드 안의 값(탭 이름·필터 값·표 열 이름)은 항상 한국어다. 나가는 사본만 바뀌고, 눌러서 돌아오는 값은 한국어로 되돌린다.
- 사전에 없는 문구는 한국어 그대로 둔다. 반만 바뀐 문장을 만들지 않는다.
- 숫자는 사전이 아니라 원문에서 가져온다: 사전 열쇠에는 숫자 자리가 # 로 들어가고(예: '최근 #년'), 번역문의 #1·#2 가 그 숫자다.
- 억·조는 단위만 갈아 끼우지 않고 환산한다: 4,562억원 → ₩456.2bn · 3.23조원 → ₩3.23tn.
사전 = locales/<언어>.json {한국어 열쇠: 번역}. 용어 = locales/glossary.md.
"""
from __future__ import annotations

import functools
import html as _html
import json
import os
import re
import sys

VERSION = 3                     # 이 파일의 동작을 고치면 올린다(dashboard 의 _I18N_REQ 와 같이) — 클라우드는 배포해도 옛 모듈을 들고 있다
ROOT = os.path.dirname(os.path.abspath(__file__))
LANGS = {'ko': '한국어', 'en': 'English'}
HAN = re.compile('[가-힣]')
MISS: dict = {}                 # 사전에 없던 문구 → 횟수. I18N_MISS=파일 이면 거기에 쌓는다(점검용)
BACK: dict = globals().get('BACK', {})                 # 번역된 탭 이름 → 원래 이름

# ── 언어 고르기 ─────────────────────────────────────────


def lang() -> str:
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx
        if get_script_run_ctx(suppress_warning=True) is None:
            return 'ko'
        return st.session_state.get('_lang') or 'ko'
    except Exception:
        return 'ko'


def begin(st) -> str:
    """실행마다 맨 앞에서 한 번 — 주소의 ?lang= 이 이긴다."""
    q = str(st.query_params.get('lang') or '').lower()
    if q in LANGS:
        st.session_state['_lang'] = q
    return st.session_state.setdefault('_lang', 'ko')


def choose(st, code: str):
    st.session_state['_lang'] = code
    if code == 'ko':
        if 'lang' in st.query_params:
            del st.query_params['lang']
    else:
        st.query_params['lang'] = code


# ── 사전 ───────────────────────────────────────────────

@functools.lru_cache(maxsize=4)
def _load(code: str, mtime: float) -> tuple:
    with open(os.path.join(ROOT, 'locales', f'{code}.json'), encoding='utf-8') as f:
        d = json.load(f)
    pats: dict = {}
    for k, v in d.items():
        if '{}' in k:                                   # {} = 값이 들어가는 자리(종목명 등). 번역문의 {1}·{2} 가 그 값이다
            lit = max(k.split('{}'), key=len)
            rx = '(.+?)'.join(re.escape(p) for p in k.split('{}'))
            pats.setdefault(lit[:2], []).append((len(k), lit, re.compile(rx, re.S), v))
    flat = sorted((x for a in pats.values() for x in a), key=lambda x: -x[0])
    return d, flat


def _dict(code: str) -> tuple:
    p = os.path.join(ROOT, 'locales', f'{code}.json')
    try:
        return _load(code, os.path.getmtime(p))
    except (OSError, ValueError):
        return {}, []


# 보통 낱말과 글자가 같은 회사 이름 — 표의 종목 칸에서만 회사로 읽는다
_AMBIG = {'대상', '신흥', '동서', '원'}


@functools.lru_cache(maxsize=2)
def _names(code: str) -> dict:
    """한글 회사 이름 → 영문(tools/build_names_en.py). 사람이 다듬은 사전 쪽 이름이 이긴다."""
    try:
        with open(os.path.join(ROOT, 'locales', f'names_{code}.json'), encoding='utf-8') as f:
            n = json.load(f)
    except (OSError, ValueError):
        return {}
    d = _dict(code)[0]
    return {k: d[k] if k in d and k not in _AMBIG else v for k, v in n.items()}


def company(s, code: str | None = None):
    """표의 종목 칸 — 회사 이름으로만 찾는다. 없으면 한국어 그대로."""
    code = code or lang()
    return s if code == 'ko' or not isinstance(s, str) else _names(code).get(s.strip(), s)


# ── 숫자·금액 ──────────────────────────────────────────

_N = r'\d[\d,]*(?:\.\d+)?'
_MONEY = re.compile(rf'(?P<s>[-+−]?)(?P<w>₩?)(?:(?P<jo>{_N})\s?조\s?)?(?:(?P<eok>{_N})\s?억)?(?P<u>\s?(?:원|달러))?')
_NUM = re.compile(r'\x01[^\x02]*\x02|[-+−]?\d[\d,]*(?:[.:/]\d+)*%?')


def money(m) -> str:
    """조·억 → tn·bn(환산). 1조 = 1tn, 1억 = 0.1bn. 소수 자릿수는 원문만큼 지킨다."""
    jo, eok, u = m['jo'], m['eok'], (m['u'] or '').strip()
    if not (jo or eok):
        return m[0]
    num = lambda s: float(s.replace(',', '')) if s else 0.0
    dp = lambda s: len(s.split('.')[1]) if s and '.' in s else 0
    if jo:
        v, unit, d = num(jo) + num(eok) / 1e4, 'tn', max(dp(jo), 2 if eok else 0)
    else:
        v, unit, d = num(eok) / 10, 'bn', dp(eok) + 1
        if v >= 1000:
            v, unit, d = v / 1000, 'tn', 2
    out = f'{v:,.{d}f}'
    if unit == 'bn' and '.' in out:
        out = out.rstrip('0').rstrip('.')
    cur = '$' if u == '달러' else '₩'                     # 단위 없는 조·억은 원화다(달러 자료는 $·B 로 적는다)
    return f"\x01{m['s']}{cur}{out}{unit}\x02"


def split_nums(s: str) -> tuple:
    """'외국인 5일 -3.23조원' → ('외국인 #일 #', ['5', '-₩3.23tn'])."""
    s = _MONEY.sub(money, s)
    vals = [x.strip('\x01\x02') for x in _NUM.findall(s)]
    return _NUM.sub('#', s), vals


def _fill(v: str, vals: list) -> str:
    """번역문의 #1·#2 = 원문 n번째 숫자. 번호 없는 # 는 차례대로."""
    it = iter(vals)
    r = re.sub(r'#(\d?)', lambda m: vals[int(m[1]) - 1] if m[1] and int(m[1]) <= len(vals) else next(it, ''), v)
    r = re.sub(r'%(?: ?pp|p)\b', ' pp', r)                                    # 1.2%p = 1.2 pp
    r = re.sub(r'\b((?:19|20)\d\d)(?:Y| yrs?)\b', r'\1', r)                  # '#년' 은 기간(5Y)이지만 2026년은 해 이름이다
    return re.sub(r'(?<![\d.,/–~-])1 (quarter|stock|point|run|exit|entry|trade|note|segment)s\b', r'1 \1', r)


# ── 문장 하나 ──────────────────────────────────────────

SEPS = ('\n', ' · ', ' | ', ' / ', ' — ', ' + ', '+', ', ', ' → ', ': ', '·', '~')
_SIGN = re.compile(r'\+\s?\d[^+]*[가-힣]')        # '+10%·+20%에 25%씩' 의 + 는 나열이 아니라 부호다 — 쪼개면 뜻이 깨진다
FREE = ('\n', ' · ', ' + ', '+', '~')            # 깊이를 세지 않는 나열
_LEAD = re.compile(r'^((?:[^\w가-힣₩#+\-−(\[<{"\'“‘*`]|\ufe0f|\u20e3)*)(.*?)(\s*[→↗↘]?\s*)$', re.S)      # 끝의 추세 화살표도 떼고 찾는다


def _one(s: str, code: str, depth: int = 0):
    """문구 하나의 번역. 없으면 None."""
    d, pats = _dict(code)
    n = s.strip()
    if n not in d and n not in _AMBIG and n in _names(code):
        return s.replace(n, _names(code)[n])
    m = _MONTH.fullmatch(n) if code == 'en' else None         # 나열 속의 '10월, 12월'
    if m:
        return s.replace(n, MONTHS[int(m[1]) - 1])
    key, vals = split_nums(s)
    if not HAN.search(key):
        return _fill(key, vals) if vals else s
    if key in ('월 #', '일 #', '토 #') and ':' not in vals[0]:      # 요일이 아니라 '월 1.2%'(한 달에)
        return f'{vals[0]} a month' if key[0] == '월' else None
    if key.strip() == '#주' and ',' in vals[0]:                    # '674,356주' 는 주(week)가 아니라 주식 수다
        return f'{vals[0]} shares'
    if key in d:
        return _fill(d[key], vals)
    lead, core, tail = _LEAD.match(key).groups()        # 앞의 이모지·기호는 떼고 다시 찾는다
    if core != key and core in d:
        return lead + _fill(d[core], vals) + tail
    if depth < 2:
        for _n, lit, rx, v in pats:
            if lit in key:
                m = rx.fullmatch(key)
                if not m:
                    continue
                i, parts, ok = 0, [], True
                # 값 자리마다 그 안의 숫자 몫을 떼어 되돌린다
                pos = [key[:m.start(g)].count('#') for g in range(1, len(m.groups()) + 1)]
                used = set()
                for g, p0 in zip(m.groups(), pos):
                    k = g.count('#'); used |= set(range(p0, p0 + k))
                    parts.append(tr(_fill(g, vals[p0:p0 + k]), code, depth + 1))
                rest = [x for j, x in enumerate(vals) if j not in used]
                v2 = _fill(v, rest)
                return re.sub(r'\{(\d)\}', lambda q: parts[int(q[1]) - 1], v2)
        for sep in SEPS:                                # 나열은 조각이 **모두** 있을 때만
            if sep in s and not (sep.strip() == '+' and _SIGN.search(s)):
                ps = [x if not HAN.search(x) else _one(x, code, depth + (sep not in FREE)) for x in s.split(sep)]
                if all(p is not None for p in ps):
                    return sep.join(ps)
    return None


def _miss(s: str):
    for sep in (' · ', ' + ', '+'):                     # 나열이면 없는 조각만 적는다
        if sep in s:
            for x in s.split(sep):
                if HAN.search(x) and _one(x, lang(), 1) is None:
                    _miss(x)
            return
    _note(_LEAD.match(split_nums(s)[0].strip()).group(2))


def _note(k: str):
    MISS[k] = MISS.get(k, 0) + 1
    p = os.environ.get('I18N_MISS')
    if p and MISS[k] == 1:
        with open(p, 'a', encoding='utf-8') as f:
            f.write(json.dumps(k, ensure_ascii=False) + '\n')


@functools.lru_cache(maxsize=20000)
def _tr(s: str, code: str, depth: int, _v: float) -> str:
    r = _one(s, code, depth)
    if r is None:
        if depth == 0:
            _miss(s)
        return s
    return r


def tr(s, code: str | None = None, depth: int = 0) -> str:
    """문구(태그 없음) 하나. 사전에 없으면 원문 그대로."""
    code = code or lang()
    if code == 'ko' or not isinstance(s, str) or not HAN.search(s) or s in LANGS.values():     # 언어 이름은 그 나라 말로
        return s
    m = _MONTH.fullmatch(s) if code == 'en' else None
    if m:
        return MONTHS[int(m[1]) - 1]
    m = _DATE.fullmatch(s) if code == 'en' else None        # '2026년 11월 3일' → 'Nov 3, 2026'
    if m and (m[1] or m[2]):
        md = (MONTHS[int(m[2]) - 1] + (f' {m[3]}' if m[3] else '')) if m[2] else ''
        return f"{md}{',' if m[3] and m[1] else ''} {m[1] or ''}".strip()
    p = os.path.join(ROOT, 'locales', f'{code}.json')
    return _tr(s, code, depth, os.path.getmtime(p) if os.path.exists(p) else 0)


# ── HTML · 마크다운 ────────────────────────────────────

_TAG = re.compile(r'(<style.*?</style>|<script.*?</script>|<!--.*?-->|<[a-zA-Z/][^>]*>)', re.S | re.I)
_ATTR = re.compile(r'\b(title|alt|aria-label|data-tip|placeholder)=(["\'])(.*?)\2', re.S)
_MONTH = re.compile(r'(1[0-2]|[1-9])월')
_DATE = re.compile(r'(?:((?:19|20)\d\d)년)?\s*(?:(1[0-2]|0?[1-9])월(?:\s*(\d{1,2})일)?)?')
MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
_CONTENT = re.compile(r'(content:\s*["\'])([^"\']*[가-힣][^"\']*)(["\'])')
_HREF = re.compile(r'(href=["\'])\?(?!lang=)')
_INLINE = re.compile(r'</?(?:b|strong|em|i|u|code)\b[^>]*>', re.I)
_BLOCK = re.compile(r'(<style.*?</style>|<script.*?</script>|<!--.*?-->|<(?!/?(?:b|strong|em|i|u|code)\b)[a-zA-Z/][^>]*>)', re.S | re.I)


def _marked(s: str, code: str):
    """굵은 글씨가 낀 문장은 토막 내지 않고 통째로 찾는다 — 열쇠에는 태그 자리가 <A>·<B> 로 들어간다."""
    tags, n = _INLINE.findall(s), iter(range(26))
    k = _INLINE.sub(lambda m: f'\x03{chr(65 + next(n))}\x04', s)
    k = re.sub('\x03(.)\x04', lambda m: f'<{m[1]}>', _html.unescape(k)).strip()
    r = _one(k, code)
    if r is None:
        return _note('§' + split_nums(k)[0])
    r = re.sub(r'<(?![A-Z]>)', '&lt;', re.sub(r'&(?!\w+;)', '&amp;', r))
    return re.sub(r'<([A-Z])>', lambda m: tags[ord(m[1]) - 65] if ord(m[1]) - 65 < len(tags) else '', r)


def tr_html(s: str, code: str) -> str:
    if _INLINE.search(s):
        ps = _BLOCK.split(s)
        for i in range(0, len(ps), 2):
            t = ps[i]
            if not HAN.search(t) or not 0 < len(_INLINE.findall(t)) <= 26:
                continue
            bare = _INLINE.split(t)
            if sum(bool(HAN.search(x)) for x in bare) > 1:            # 굵은 글씨 안팎에 다 한국어가 있을 때만
                r = _marked(t, code)
                ps[i] = t if r is None else r
        s = ''.join(ps)
    out = []
    for i, part in enumerate(_TAG.split(s)):
        if i % 2:
            if part[:6].lower() not in ('<style', '<scrip'):
                part = _ATTR.sub(lambda m: f'{m[1]}={m[2]}{_html.escape(tr(_html.unescape(m[3]), code), quote=True)}{m[2]}'
                                 if HAN.search(m[3]) else m[0], part)
                part = _HREF.sub(rf'\1?lang={code}&', part)      # 사이트 안 링크를 눌러도 언어가 풀리지 않게
            elif part[:6].lower() == '<style' and HAN.search(part):      # 단추 글자를 CSS content 로 넣은 곳('확대')
                part = _CONTENT.sub(lambda m: m[1] + tr(m[2], code).replace('"', '').replace("'", '’') + m[3], part)
            out.append(part)
        elif HAN.search(part):
            a, b, c = re.match(r'(\s*)(.*?)(\s*)$', part, re.S).groups()
            t = tr(_html.unescape(b), code)
            out.append(a + (_html.escape(t, quote=False) if t != _html.unescape(b) else b) + c)
        else:
            out.append(part)
    return ''.join(out)


_MD_LEAD = re.compile(r'^(\s*(?:#{1,6}\s+|[-*]\s+|\d+\.\s+|>\s*)?)(.*?)(\s*)$', re.S)


_MD_INL = re.compile(r'(\*\*|\[(?=[^\]]*\]\()|\]\([^)]*\))')      # 굵게 · 링크


def _md_line(b: str, code: str) -> str:
    """마크다운 한 줄 — 그대로 찾고, 없으면 이스케이프(\\$ \\~)를 풀고, 굵은 글씨 자리를 <A><B> 로 바꿔 찾고, 끝으로 토막마다(전부 있을 때만)."""
    r = tr(b, code)
    if r != b or not HAN.search(b):
        return r
    esc = [c for c in '$~' if '\\' + c in b]
    p = b
    for c in esc:
        p = p.replace('\\' + c, c)

    def back(x):
        for c in esc:
            x = x.replace(c, '\\' + c)
        return x
    r = _one(p, code) if esc else None
    if r is None and '**' in p and p.count('**') % 2 == 0 and p.count('**') <= 26:
        n = iter(range(26))
        r = _one(re.sub(r'\*\*', lambda m: f'<{chr(65 + next(n))}>', p), code)
        r = None if r is None else re.sub(r'<[A-Z]>', '**', r)
    if r is None and _MD_INL.search(p):
        ps = [x if i % 2 or not HAN.search(x) else _one(x, code) for i, x in enumerate(_MD_INL.split(p))]
        r = None if any(x is None for x in ps) else ''.join(ps)
    return b if r is None else back(r)


def tr_md(s: str, code: str) -> str:
    """마크다운 — 통째로 먼저 찾고, 없으면 줄마다(머리표·글머리표는 남긴다)."""
    if not HAN.search(s):
        return s
    if _TAG.search(s):
        return tr_html(s, code)
    if '\n' not in s:
        a, b, c = _MD_LEAD.match(s).groups()
        return a + _md_line(b, code) + c
    whole = _one(s.strip(), code)
    if whole is not None:
        return whole
    rows = []
    for ln in s.split('\n'):
        if ln.lstrip().startswith('|'):
            rows.append('|'.join(x if not HAN.search(x) else re.match(r'\s*', x)[0] + tr(x.strip(), code) + ' ' for x in ln.split('|')))
        else:
            a, b, c = _MD_LEAD.match(ln).groups()
            rows.append(a + (_md_line(b, code) if b else '') + c)
    return '\n'.join(rows)


def tr_json(o, code: str):
    """그림(plotly)·표 설정 — 문자열 값만. 열쇠는 그대로."""
    if isinstance(o, str):
        if not HAN.search(o) or '::JSCODE::' in o:
            return o
        return tr_html(o, code) if '<' in o else tr(o, code)
    if isinstance(o, list):
        return [tr_json(x, code) for x in o]
    if isinstance(o, dict):
        return {k: v if k in ('ids', 'parents', 'customdata', 'uid') else tr_json(v, code) for k, v in o.items()}   # 연결용 값은 그대로
    return o


# ── 길목 ───────────────────────────────────────────────

_SKIP = {'id', 'form_id', 'element_id', 'key', 'url', 'icon', 'fragment_id', 'group_id', 'active_script_hash', 'language'}
_USER = {('TextInput', 'value'), ('TextArea', 'value'), ('TextInput', 'default'), ('TextArea', 'default'), ('ChatInput', 'default')}


def _walk(m, code: str):
    name = m.DESCRIPTOR.name
    if name == 'ComponentInstance':
        if HAN.search(m.json_args) or '\\u' in m.json_args:
            m.json_args = json.dumps(_grid(json.loads(m.json_args), code), ensure_ascii=False)
        return
    if name == 'PlotlyChart':
        if HAN.search(m.spec) or '\\u' in m.spec:
            m.spec = json.dumps(tr_json(json.loads(m.spec), code), ensure_ascii=False)
        return
    if name in ('Arrow', 'ArrowDataFrame', 'Dataframe', 'BidiComponent'):
        return
    for f, v in m.ListFields():
        rep = f.is_repeated if hasattr(f, 'is_repeated') else f.label == f.LABEL_REPEATED
        if f.name in _SKIP or (name, f.name) in _USER:
            continue
        if f.type == f.TYPE_STRING:
            if rep:
                for i, x in enumerate(v):
                    if HAN.search(x):
                        v[i] = _out(name, f.name, x, code)
            elif HAN.search(v) or 'href="?' in v or "href='?" in v:
                setattr(m, f.name, _out(name, f.name, v, code))
        elif f.type == f.TYPE_MESSAGE:
            if f.message_type.GetOptions().map_entry:
                continue
            for x in (v if rep else [v]):
                _walk(x, code)


def _out(name: str, field: str, s: str, code: str) -> str:
    if name == 'IFrame':
        return tr_html(s, code)
    r = tr_md(s, code)
    if name in ('Tab', 'TabContainer') and r != s:
        BACK[(code, r)] = s
    return r


def _grid(a: dict, code: str) -> dict:
    """표(AgGrid) 설정 — 머리글·도움말·메뉴 글자만. 칸 값은 table_ui.render_grid 가 먼저 바꿔 온다."""
    def go(o):
        if isinstance(o, dict):
            return {k: (tr(v, code) if k in ('headerName', 'headerTooltip') and isinstance(v, str)
                        else {x: tr(y, code) for x, y in v.items()} if k == 'localeText' and isinstance(v, dict) else go(v))
                    for k, v in o.items()}
        return [go(x) for x in o] if isinstance(o, list) else o
    return go(a)


def _bare(f, var: str):
    """이미 걸린 고리를 벗긴다 → (원래 함수, 지금 이 모듈의 고리인가). 배포하면 새 모듈이 와도 streamlit 에는 옛 모듈의 고리가 남는다(실측 2026-12-23)."""
    if getattr(f, '_i18n', None) is _HOOK:
        return f, True
    while getattr(f, '_i18n', None):
        f = f.__closure__[f.__code__.co_freevars.index(var)].cell_contents
    return f, False


_HOOK = object()                # 이 모듈(다시 읽을 때마다 새것)이 건 고리라는 표시


def install():
    """한 번만. 버전이 바뀌어 길목이 없어지면 한국어로 남는다(화면을 죽이지 않는다)."""
    import streamlit.delta_generator as DG
    orig, mine = _bare(DG._enqueue_message, 'orig')
    if not mine:

        def send(msg):
            code = lang()
            if code != 'ko':
                try:
                    _walk(msg.delta, code)
                except Exception as e:
                    print(f'[i18n] {type(e).__name__}: {e}', file=sys.stderr)
            return orig(msg)
        send._i18n = _HOOK
        DG._enqueue_message = send
    from streamlit.elements import layouts as L
    T = getattr(L, '_TabsSerde', None)
    od, mine = _bare(T.deserialize, 'od') if T is not None else (None, True)
    if not mine:

        def de(self, ui_value):
            return od(self, BACK.get((lang(), ui_value), ui_value))
        de._i18n = _HOOK
        T.deserialize = de
    C = DG.DeltaGenerator
    for n in ('selectbox', 'segmented_control', 'pills', 'radio', 'multiselect', 'select_slider'):
        now = getattr(C, n, None)
        f, mine = _bare(now, 'f') if now is not None else (None, True)
        if mine:
            continue
        setattr(C, n, _options(f))
        import streamlit as st
        if getattr(getattr(st, n, None), '__func__', None) in (now, f):      # st.selectbox 는 import 때 묶인 옛 함수다
            setattr(st, n, getattr(st._main, n))


def _options(f):
    @functools.wraps(f)
    def w(self, label, options=(), *a, **k):
        code = lang()
        if code != 'ko':
            ff = k.get('format_func') or str
            opts = list(options)
            shown = [tr(str(ff(o)), code) for o in opts]
            if len(set(shown)) == len(shown):           # 번역이 겹치면(둘 다 같은 영어) 어느 것을 눌렀는지 모른다 → 한국어로 둔다
                k['format_func'] = lambda o: tr(str(ff(o)), code)
        return f(self, label, options, *a, **k)
    w._i18n = _HOOK
    return w


def pct(v: str) -> str:
    """'10분위'(백분위 값) → '10th pct'."""
    m = re.fullmatch(r'(\d+)분위', v)
    return f'{m[1]}th pct' if m and lang() == 'en' else tr(v)
