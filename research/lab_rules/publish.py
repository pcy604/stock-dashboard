# 잰 결과를 맞춰 보고 사이트에 건다. python publish.py 받은폴더 KR US …   한 시장이라도 한 구간이 비거나 검사에서 걸리면 그 시장은 아무것도 바꾸지 않고 실패로 끝낸다.
import sys,os,io,re,json,glob,shutil,subprocess,zipfile,datetime as dt
W=sys.argv[1];MS=sys.argv[2:];F='data/research/lab_fill_info.json';I=json.load(open(F));N={'KR':7,'US':5};bad=[];LOG='data/research/lab_fill_log.jsonl';done=[]
def sh(*a,n=5):
    import time
    for i in range(n):
        if subprocess.run(a).returncode==0:return
        time.sleep(20)
    raise SystemExit(f'실패: {a}')
for m in MS:
    ks=['all','x0','x1']+[f'b{i}' for i in range(N[m])];Z={k:f'{W}/lab_fill_{m}_{k}.zip' for k in ks};miss=[k for k in ks if not os.path.exists(Z[k]) or not os.path.exists(f'{W}/lab_yr_{m}_{k}.zip')]
    if miss or not os.path.exists(f'{W}/fill_top3_{m}.npz') or not os.path.exists(f'{W}/corr_{m}.json') or not os.path.exists(f'{W}/lab_yrtop_{m}.npz'):bad.append(f'{m} 빠진 것 {miss or "상위 조합·팩터 관계"}');continue
    es={json.loads(zipfile.ZipFile(p).read('meta.json'))['end'] for p in Z.values()}
    if len(es)!=1:bad.append(f'{m} 구간마다 끝 주가 다르다 {es}');continue
    end=es.pop();v='w'+end.replace('-','');L={};fail=[]
    if v==I[m]['ver']:v+='b' if not I[m]['ver'].endswith('b') else 'c'
    # 고점 대비 매도를 산 주부터 걸도록 규칙을 바꿨다(2027-01-02 차니 "ㅇㅇ 바꾸자"). 지난 판이 옛 규칙일 때 한 번만 넓게 받는다 — 같은 자료로 두 규칙을 견준 차이는 중앙 0, 1~99% −2.7~+2.0%p, 상관 .986 이상
    dz=f'{W}/lab_deal_{m}_0.zip';first=int(json.loads(zipfile.ZipFile(dz).read('deal.json')).get('first',0)) if os.path.exists(dz) else 0;FW=bool(first) and not I[m].get('first')
    #   한국 500억 이하 구간만 10%p 까지: 거래정지 주의 시가·저가를 바로잡은 몫이 겹친다(시가 4,512칸·저가 12,551칸, 종가는 그대로). 두 판을 대조해 90개 전략 모두 '새 자료+새 규칙'이 새 성적과 같음을 확인(2027-01-03)
    for k in ks:
        if k[0]=='x' and not I[m].get('x'):continue           # 시장 구분은 2027-01-02 에 처음 재서 견줄 지난 판이 없다(매매 내역 대조는 아래에서 한다)
        o=f'{W}/old_{m}_{k}.zip';sh('gh','release','download','quant-panel','-p',f"lab_fill_{m}_{k}_{I[m]['ver']}.zip",'-O',o,'--clobber');g=f'{W}/g.json'
        # v2 의 한국 전체는 감자 5종목(010780 등)을 고치기 전 자료로 쟀다. 고친 것만으로 99% 지점이 1.8%p 달라지므로(2주가 늘어난 몫은 0.6%p) 이 판에서 넘어갈 때만 2%p 까지 받는다
        # 미국 w20261214 는 은행 등 192종목이 빠진 표로 쟀다(2027-01-02 채움). 이 판에서 넘어갈 때만 넓게 받는다 — 같은 기간 두 표를 견준 차이는 중앙 0, 1~99% −3.7~+3.3%p 이고 지수는 같다. 더한 종목의 급등락 30건·무작위 60건은 야후 주가와 일치
        NEW=(m,I[m]['ver'])==('US','w20261214');E=dict(os.environ,GATE_LIM='10' if (m,k)==('KR','b0') else '5',GATE_COR='.97') if FW else dict(os.environ,GATE_LIM='2') if (m,k,I[m]['ver'])==('KR','all','v2') else dict(os.environ,GATE_LIM='15' if k=='b0' else '9',GATE_COR='.95') if NEW else None
        r=subprocess.run([sys.executable,'research/lab_rules/gate.py',o,Z[k],g],env=E).returncode
        L[k]=json.load(open(g)) if os.path.exists(g) else {};os.remove(o)
        if r:fail.append(f"{m} {k}: {L[k].get('문제') or '검사가 멈춤'}")
        if os.path.exists(g):os.remove(g)
    import numpy as np
    a,b=np.load(f'data/research/fill_top3_{m}.npz'),np.load(f'{W}/fill_top3_{m}.npz');x,y=a['c'].astype(float),b['c'].astype(float)
    if x.shape!=y.shape:fail.append(f'{m} 상위 조합 수가 다르다')
    else:
        g=(x>-32768)&(y>-32768);e=np.abs(x-y)[g]/10;L['상위3']=dict(수익률차이=[round(float(np.percentile(e,q)),2) for q in(50,99)]);print(m,'상위 조합',L['상위3'])
        if np.percentile(e,99)>(7 if NEW else 4) or g.mean()<.97*(x>-32768).mean():fail.append(f'{m} 상위 조합 성적이 너무 많이 바뀌었다')
        if str(b['it'])!=json.dumps(json.loads(zipfile.ZipFile(Z['all']).read('meta.json'))['it']):fail.append(f'{m} 조건 번호가 서로 다르다')
    for f,k in(('0','all'),('0','x1'),('1','b2')):                     # 매매 내역 입력으로 다시 돌린 성적이 이번 성적과 같은가
        if not os.path.exists(f'{W}/lab_deal_{m}_{f}.zip') or subprocess.run([sys.executable,'research/lab_rules/deal_check.py',f'{W}/lab_deal_{m}_{f}.zip',Z[k]]).returncode:fail.append(f'{m} 매매 내역 {f}: 저장된 성적과 다르다')
    if not fail and subprocess.run([sys.executable,'research/lab_rules/relation.py',m,W,'data/research/factor_relation.json']).returncode:fail.append(f'{m} 팩터 관계가 크게 바뀌었다')
    if fail:bad+=fail;subprocess.run(['git','checkout','--','data/research/factor_relation.json']) if not done else None;continue
    if os.environ.get('DRY'):print('시험이라 올리지 않는다',m,v);continue
    for k in ks:q=f'{W}/lab_fill_{m}_{k}_{v}.zip';os.rename(Z[k],q);y=f'{W}/lab_yr_{m}_{k}_{v}.zip';os.rename(f'{W}/lab_yr_{m}_{k}.zip',y);sh('gh','release','upload','quant-panel',q,y,'--clobber')      # 새 이름으로 먼저 다 올린 뒤에야 사이트가 가리키는 판을 바꾼다
    for f in '01':q=f'{W}/lab_deal_{m}_{f}_{v}.zip';os.rename(f'{W}/lab_deal_{m}_{f}.zip',q);sh('gh','release','upload','quant-panel',q,'--clobber')
    q=f'{W}/lab_yrtop_{m}_{v}.npz';os.rename(f'{W}/lab_yrtop_{m}.npz',q);sh('gh','release','upload','quant-panel',q,'--clobber')
    shutil.copy(f'{W}/fill_top3_{m}.npz',f'data/research/fill_top3_{m}.npz');prev=I[m]['ver'];I[m]=dict(ver=v,end=end,prev=prev,on=str(dt.date.today()),x=1,first=first);done.append(m)
    with open(LOG,'a') as f:f.write(json.dumps(dict(on=str(dt.date.today()),시장=m,판=v,검사=L),ensure_ascii=False)+'\n')
if done:I['generated']=min(I[m].get('on',I['generated']) for m in N)      # 한 시장만 멈춰도 오래된 날짜가 남아 감시에 걸린다
if done:json.dump(I,open(F,'w'),ensure_ascii=False,indent=1)
open(f'{W}/done','w').write(' '.join(done))
if bad:print('::error title=연구실 주간 갱신::'+' / '.join(bad));open(f'{W}/bad','w').write('\n'.join(bad))
