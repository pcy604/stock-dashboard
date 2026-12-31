"""리포트 한 건을 만든다: 목차(outline.yml) + 장별 글(sections/*.md) + 숫자(numbers.json) → out/index.html, out/report.pdf.

글 쓰는 법
  {{키}} · {{키|.1f}} · {{키|,}}   결과 파일에서 온 숫자. 결과가 바뀌면 같이 바뀐다.
  {{키|형식|기준}}                 기준.hi 이상이면 빨강, 기준.lo 이하이면 파랑(튀는 숫자)
  [[2026-05-17]]                   바뀌지 않는 사실(날짜·개수). 표시 없는 숫자가 있으면 만들기가 실패한다.
  {% 키 > 키 %} 문장 {% end %}     그 조건이 깨지면 문장에 '재검토 필요'가 붙고 새 판이 확정되지 않는다.
  {fig 이름 | 제목 | 출처}         figs.py 의 그림 또는 fig/이름.webp
  {tab 제목 | 출처}                바로 아래 표의 제목
python report/build.py [--pdf] [--confirm]   끝 코드 0 정상 · 1 오류 · 2 재검토 필요
"""
import sys, os, re, json, html, base64, subprocess, datetime as dt
import yaml
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
P = lambda *a: os.path.join(H, *a)
BAN = [(r'우리는|우리가', "'우리' 표현"), (r'(했|였|었|았|한|인|된|는|이|있|없|같|크|작|높|낮)다[.\s]*(?=$|\n|\|)', "'~다' 문장"), (r'(습|합|입|됩|냅|옵)니다|(해|예|어|아|네|죠)요[.\s]', '존댓말·구어체'), (r'^#+ .*(\?|까$|나$)', '질문형 제목')]


def fmt(v, f):
    if not isinstance(v, (int, float)):
        return html.escape(str(v))
    s = format(round(v) if f in ('', ',', 'd') else v, f or 'd')
    if f and re.fullmatch(r'-0(\.0+)?', s):
        s = s[1:]
    return s.replace('-', '−')


class Doc:
    def __init__(self, nums, figs=None):
        self.N, self.F, self.err, self.warn, self.used, self.nt, self.nf = nums, figs, [], [], set(), 0, 0

    def val(self, k):
        k = k.strip()
        if re.fullmatch(r'-?\d+(\.\d+)?', k):
            return float(k)
        if k not in self.N:
            self.err.append(f'없는 숫자 이름표: {k}')
            return 0
        self.used.add(k)
        return self.N[k]['v'] if isinstance(self.N[k], dict) else self.N[k]

    def check(self, cond):
        m = re.fullmatch(r'\s*(\S+)\s*(>=|<=|>|<)\s*(\S+)\s*', cond)
        if not m:
            self.err.append(f'읽을 수 없는 조건: {cond}')
            return True
        a, b = self.val(m[1]), self.val(m[3])
        return {'>': a > b, '<': a < b, '>=': a >= b, '<=': a <= b}[m[2]]

    def lint(self, t, name):
        t = re.sub(r'^\{(fig|tab) .*$', '', t, flags=re.M); t = re.sub(r'\{%.*?%\}', '', t)
        for i, l in enumerate(re.sub(r'\{\{.*?\}\}|\[\[.*?\]\]', '¤', t).split('\n'), 1):
            if re.search(r'\d', l):
                self.err.append(f'{name}:{i} 이름표 없는 숫자: {l.strip()[:60]}')
            for p, w in BAN:
                if re.search(p, l):
                    self.err.append(f'{name}:{i} 문체({w}): {l.strip()[:60]}')

    def inline(self, s):
        def cond(m):
            cs = [c for c in m[1].split('&&')]
            if all([self.check(c) for c in cs]):
                return m[2].strip()
            self.warn.append(re.sub(r'\{\{.*?\}\}', '…', m[2]).strip()[:80])
            return f'⟪{m[2].strip()}⟫'
        def num(m):                                              # {{키|형식|기준}} = 기준.lo 이하는 파랑, 기준.hi 이상은 빨강
            k, f, c = (re.split('[|\x01]', m[1]) + ['', ''])[:3]; v = self.val(k); c = c.strip()
            t = '' if not c else ' up' if v > 0 and v >= self.val(c + '.hi') else ' dn' if v < 0 and v <= self.val(c + '.lo') else ''
            return f'<span class="q{t}">' + fmt(v, f.strip()) + '</span>'
        s = re.sub(r'\{%(?!\s*end)(.*?)%\}(.*?)\{%\s*end\s*%\}', cond, s, flags=re.S)
        s = html.escape(s, quote=False)
        s = re.sub(r'\{\{(.*?)\}\}', num, s)
        s = re.sub(r'\[\[(.*?)\]\]', r'\1', s); s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s); s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
        return s.replace('⟪', '<mark class="re"><b>재검토 필요</b> ').replace('⟫', '</mark>')

    def body(self, t, name):
        self.lint(t, name); t = re.sub(r'\{\{.*?\}\}', lambda m: m[0].replace('|', '\x01'), t); out = []  # 표의 칸 나누기와 섞이지 않게
        out = []; cap = None
        for b in re.split(r'\n\s*\n', t.strip()):
            b = b.strip('\n')
            m = re.match(r'\{(fig|tab) (.+)\}$', b.split('\n')[0])
            if m and m[1] == 'fig':
                a = [x.strip() for x in m[2].split('|')]; self.nf += 1; pic = P('fig', a[0] + '.webp')
                fn = getattr(self.F, a[0], None)
                if fn:
                    im = fn(self.N)
                elif os.path.exists(pic):
                    im = f'<img src="data:image/webp;base64,{base64.b64encode(open(pic, "rb").read()).decode()}" alt="{html.escape(re.sub(r"[][]", "", a[1]))}">'
                else:
                    self.err.append(f'{name} 없는 그림: {a[0]}'); im = ''
                cls = 'shot' if not fn else ''
                out.append(f'<figure class="{cls}"><figcaption><b>그림 {self.nf}.</b> {self.inline(a[1])}</figcaption><div class="sc">{im}</div><p class="src">{self.inline(a[2]) if len(a) > 2 else ""}</p></figure>'); continue
            if m:
                a = [x.strip() for x in m[2].split('|')]; self.nt += 1; cap = (f'<b>표 {self.nt}.</b> {self.inline(a[0])}', self.inline(a[1]) if len(a) > 1 else ''); b = '\n'.join(b.split('\n')[1:])
            if b.startswith('#'):
                k = len(b) - len(b.lstrip('#')); out.append(f'<h{k + 1}>{self.inline(b.lstrip("# "))}</h{k + 1}>')
            elif b.startswith('|'):
                R = [[self.inline(c.strip()) for c in l.strip().strip('|').split('|')] for l in b.split('\n')]; al = [c.endswith(':') for c in R[1]]; td = lambda t_, r: '<tr>' + ''.join(f'<{t_}{" class=n" if al[i] else ""}>{c}</{t_}>' for i, c in enumerate(r)) + '</tr>'
                if any(len(r) != len(R[0]) for r in R):
                    self.err.append(f'{name} 표의 칸 수가 다름: {b[:40]}')
                    continue
                out.append('<div class="tw">' + (f'<p class="cap">{cap[0]}</p>' if cap else '') + f'<div class="sc"><table><thead>{td("th", R[0])}</thead><tbody>{"".join(td("td", r) for r in R[2:])}</tbody></table></div>' + (f'<p class="src">{cap[1]}</p>' if cap else '') + '</div>'); cap = None
            elif b.startswith('- '):
                out.append('<ul>' + ''.join(f'<li>{self.inline(x.strip())}</li>' for x in re.split(r'\n- ', b[2:])) + '</ul>')
            elif b:
                out.append(f'<p>{self.inline(b)}</p>')
        return '\n'.join(out)


def diff(old, new):
    g = lambda x: x['v'] if isinstance(x, dict) else x
    return {k: [g(old[k]) if k in old else None, g(new[k]) if k in new else None] for k in sorted(set(old) | set(new)) if (g(old[k]) if k in old else None) != (g(new[k]) if k in new else None)}


def render(nums, today, ver, status, outline=None, figs=None, read=None):
    o = outline or yaml.safe_load(open(P('outline.yml'), encoding='utf-8')); read = read or (lambda f: open(P('sections', f + '.md'), encoding='utf-8').read())
    if figs is None:
        import figs
    d = Doc(nums, figs); S = [(c, d.body(read(c['file']), c['file'])) for c in o['chapters'] if c.get('on', True)]
    st = '재검토 필요 · 확정 전' if d.warn else status
    toc = ''.join(f'<a href="#{c["file"]}">{c["title"]}</a>' for c, _ in S)
    page = f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{o["title"]}</title><style>{open(P("style.css"), encoding="utf-8").read()}</style></head><body><main>
<header><p class="kick">{o["org"]}</p><h1>{o["title"]}</h1><p class="sub">{o["subtitle"]}</p><p class="meta">제{ver}판 · {st} · 작성 {today} · 자료 기준일 {fmt(nums["asof"]["v"], "")}</p><nav>{toc}</nav></header>
''' + '\n'.join(f'<section id="{c["file"]}"><h2>{c["title"]}</h2>{b}</section>' for c, b in S) + f'\n<footer>{o["notice"]}</footer></main></body></html>'
    return page, d


def main():
    nums = json.load(open(P('numbers.json'), encoding='utf-8')); vf = P('versions.json'); V = json.load(open(vf, encoding='utf-8')) if os.path.exists(vf) else []
    last = V[-1] if V else None; src = lambda: {f: open(P('sections', f), encoding='utf-8').read() for f in sorted(os.listdir(P('sections'))) if f.endswith('.md')}
    import hashlib
    tx = hashlib.sha1((json.dumps(src(), ensure_ascii=False) + open(P('outline.yml'), encoding='utf-8').read()).encode()).hexdigest()[:12]
    ch = diff(last['numbers'], nums) if last else {}; new = last is None or bool(ch) or last['text'] != tx
    ver = 1 if last is None else last['ver'] + int(new); today = dt.date.today().isoformat() if new else last['date']
    page, d = render(nums, today, ver, '확정')
    if d.err:
        print('\n'.join('오류 ' + e for e in dict.fromkeys(d.err))); return 1
    os.makedirs(P('out'), exist_ok=True); open(P('out', 'index.html'), 'w', encoding='utf-8').write(page)
    if new:
        V = [dict(v, numbers=None) for v in V] + [dict(ver=ver, date=today, asof=nums['asof']['v'], status='재검토 필요' if d.warn else '확정', changed=ch, claims=d.warn, text=tx, numbers=nums)]
        json.dump(V, open(vf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if '--pdf' in sys.argv:
        ch_ = os.environ.get('CHROME') or next((c for c in ('/opt/pw-browsers/chromium', '/usr/bin/google-chrome', '/usr/bin/chromium') if os.path.exists(c)))
        subprocess.run([ch_, '--headless=new', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=4000', '--print-to-pdf=' + P('out', 'report.pdf'), 'file://' + P('out', 'index.html')], check=True, stderr=subprocess.DEVNULL)
    print(f'제{ver}판 · 숫자 {len(d.used)}개 사용 · 바뀐 숫자 {len(ch)}개 · 표 {d.nt} · 그림 {d.nf}')
    for w in d.warn:
        print('재검토 필요:', w)
    return 2 if d.warn else 0


if __name__ == '__main__':
    sys.exit(main())
