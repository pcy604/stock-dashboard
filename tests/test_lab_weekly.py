"""연구실 백테스트 주간 갱신(lab-weekly) — 이상한 판은 걸지 않는지, 잴 것이 없으면 쉬는지."""
import io
import json
import os
import subprocess
import sys
import zipfile

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, 'research', 'lab_rules', 'gate.py')


def pack(path, end='2026-12-07', bump=0., drop=0, start='2004-08-16', shuffle=False):
    rng = np.random.default_rng(1)
    it = [['C', i, 0] for i in range(60)]
    p = np.array([(i, j, 0) for i in range(60) for j in range(i + 1, 60)], 'int16')
    c = np.round(rng.normal(80, 60, (len(p), 8)) + bump).astype('int16')
    if shuffle:
        c = c[::-1]
    a = dict(p=p, c=c, d=np.full(c.shape, 400, 'uint16'), n=np.full(c.shape, 99, 'uint16'), one_p=np.arange(60), one_c=np.full((60, 8), 80, 'int16'))
    if drop:
        for k in ('p', 'c', 'd', 'n'):
            a[k] = a[k][drop:]
    M = dict(it=it, R=[['per', str(i), str(i)] for i in range(60)], ix={'0': [10.5, -52.9, 13., 28., start]}, end=end)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('meta.json', json.dumps(M))
        for k, v in a.items():
            b = io.BytesIO()
            np.save(b, v)
            z.writestr(k + '.npy', b.getvalue())
    return str(path)


@pytest.mark.parametrize('kw,ok', [(dict(end='2026-12-14', bump=3), True), (dict(end='2026-12-14', bump=40), False), (dict(end='2026-12-14', drop=50), False),
                                   (dict(end='2026-11-30'), False), (dict(end='2026-12-14', shuffle=True), False), (dict(end='2026-12-14', start='2005-01-03'), False)])
def test_한_주만큼만_달라진_판만_통과한다(tmp_path, kw, ok):
    r = subprocess.run([sys.executable, GATE, pack(tmp_path / 'a.zip'), pack(tmp_path / 'b.zip', **kw)], capture_output=True, text=True)
    assert r.stdout.startswith('{'), r.stderr
    assert (r.returncode == 0) is ok, r.stdout


def test_새_주가_없는_시장은_재지_않는다(tmp_path):
    os.makedirs(tmp_path / 'data/research')
    os.makedirs(tmp_path / 'results')
    json.dump({m: dict(ver='v2', end='2026-12-21') for m in ('KR', 'US')}, open(tmp_path / 'data/research/lab_fill_info.json', 'w'))

    def go(kr, us):
        json.dump(dict(KR=dict(end=kr), US=dict(end=us)), open(tmp_path / 'results/quant_panel_info.json', 'w'))
        o = tmp_path / 'o'
        o.unlink(missing_ok=True)
        subprocess.run([sys.executable, os.path.join(ROOT, 'research/lab_rules/plan.py')], cwd=tmp_path, env={**os.environ, 'GITHUB_OUTPUT': str(o)}, check=True, capture_output=True)
        return dict(x.split('=', 1) for x in o.read_text().splitlines())
    assert go('2026-12-21', '2026-12-21')['go'] == 'false'
    x = go('2026-12-28', '2026-12-21')
    assert x['go'] == 'true' and json.loads(x['tops']) == ['KR'] and [y['k'] for y in json.loads(x['site'])] == ['all', *(f'b{i}' for i in range(7)), 'x0', 'x1']
