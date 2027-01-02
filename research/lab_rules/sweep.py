# 릴리스에서 두 판 넘게 지난 주간 성적 파일을 지운다(이 작업이 올린 lab_fill_*·lab_deal_*_w날짜.zip 만). python sweep.py
import json,re,subprocess,os
I=json.load(open('data/research/lab_fill_info.json'));keep={I[m].get(k) for m in('KR','US') for k in('ver','prev')};R=os.environ['GH_REPO']
A=json.loads(subprocess.check_output(['gh','api',f'repos/{R}/releases/tags/quant-panel','-q','[.assets[]|{id,name}]']))
for a in A:
    x=re.fullmatch(r'lab_(?:fill|deal|yr|yrtop)_(KR|US)_(?:(all|[bx]\d|[01])_)?(w\d{8}[bc]?)\.(?:zip|npz)',a['name'])
    if x and x[3] not in keep:print('지움',a['name']);subprocess.run(['gh','api','-X','DELETE',f"repos/{R}/releases/assets/{a['id']}"],check=True)
