# 이번 주에 잴 것이 있는지. python plan.py [all] → GITHUB_OUTPUT 에 go·prep·site·tops(작업 목록). 새 주가 없는 시장은 건너뛴다(all 이면 모두 잰다)
import json,os,sys
I=json.load(open('data/research/lab_fill_info.json'));Q=json.load(open('results/quant_panel_info.json'));al=len(sys.argv)>1 and sys.argv[1]=='all'
B={'KR':['','0 500','500 1000','1000 3000','3000 6000','6000 10000','10000 100000','100000 1e12','KOSPI','KOSDAQ'],'US':['','0 3','3 10','10 30','30 100','100 1e12','SP500','NASDAQ']}
NM={'':'all','KOSPI':'x0','KOSDAQ':'x1','SP500':'x0','NASDAQ':'x1'};M=[m for m in('KR','US') if al or Q[m]['end']>I[m]['end']];print({m:(I[m]['end'],Q[m]['end']) for m in B},'잴 시장',M)
o=dict(go=str(bool(M)).lower(),prep=json.dumps([dict(m=m,f=f) for m in M for f in('0','1')]),site=json.dumps([dict(m=m,b=b,k=NM.get(b) or f'b{i-1}') for m in M for i,b in enumerate(B[m])]),tops=json.dumps(M))
with open(os.environ.get('GITHUB_OUTPUT','/dev/stdout'),'a') as f:f.write(''.join(f'{k}={v}\n' for k,v in o.items()))
