# 세 개 조합·시총 구간 결과 → 리포트 숫자(tri.json). python rep3.py out 폴더 → 표준 출력 폴더의 tri.json
import re,json,sys
src=open(__file__.rsplit('/',2)[0]+'/deep/rep.py').read();exec('import re\n'+next(l for l in src.split('\n') if l.startswith('NM=')));O=sys.argv[1]
D=dict(NM,**{'dist_hi:52':'52주 고점 근접도','dps_g':'주당배당금 증가율','ins4':'기관 순매수(4주)','ins13':'기관 순매수(13주)','frg13':'외국인 순매수(13주)','beta52':'베타','rev_yoy':'매출 증가율(전년)','op_yoy':'영업이익 증가율(전년)','rev_qoq':'매출 증가율(전 분기)','op_qoq':'영업이익 증가율(전 분기)','opm':'영업이익률','oi_g':'이익 개선폭','iss':'주식 수 증가율','vol_x:4':'거래량 증가 배수','psr':'PSR'})
EN={'고점-10':'고점 대비 10% 하락','고점-15':'고점 대비 15% 하락','고점-20':'고점 대비 20% 하락','고점-25':'고점 대비 25% 하락','고점-30':'고점 대비 30% 하락','4주':'4주 뒤','13주':'13주 뒤','26주':'26주 뒤','52주':'52주 뒤'}
PAT=r'([\d.-]+)\(([\d.-]+)~([\d.-]+)\)/(-?\d+) 5y([\d.-]+) 3y([\d.-]+) 지수([\d.-]+)/(-?\d+).*?시작(\d+) 매도(\d+) 투자([\d.]+) 종목([\d.]+)';miss=set()
def one(t):
    x=re.match(r'([a-z_0-9:신호]+)\[(.+)\]$',t)
    if x:
        if x[1]=='신호':return {'13주 양수':'13주 수익률이 양수'}.get(x[2],x[2])
        if x[1] not in D:miss.add(x[1])
        b=x[2].replace('하위 10%','0~10%').replace('상위 10%','90~100%');p=b.endswith('%') and '~' in b
        return f"{D.get(x[1],x[1])} {'순위 ' if p and x[1]!='dy' else ''}{b}"
    for a,b in(('→안삼',' 시 신규 매수 중단'),('→절반',' 시 투자 비중 50%'),('→현금',' 시 전량 현금화')):t=t.replace(a,b)
    t=re.sub(r' 위 시',' 상회 시',t);t=re.sub(r' 아래 시',' 하회 시',t)
    return f"{t[2:].replace('·',', ')}월 현금 보유" if t.startswith('쉼 ') else t
def name(t):
    p=[];s=t
    for a in re.split(r'( \+ | 또는 |^\(|\)$|\)(?= \+ ))',s):
        if a:p.append(a if a in('(',')',' + ',' 또는 ') else one(a))
    return ''.join(p)
def rd(f):
    o={};g=None
    for l in open(f):
        if l.startswith('##'):g=' '.join(l.split()[2:-1]);o[g]=[];continue
        if x:=re.match(r'.. 잰 것 (\d+)',l):
            o['n']=int(x[1]);h=[json.loads(a) for a in re.findall(r'\[[\d, ]+\]',l)];h=[a for a in h if len(a)==9];o['win'],o['both']=(sum(i*v for i,v in enumerate(a)) for a in h[:2]);o['all8']=[a[8] for a in h[:2]];continue
        if g and ' | ' in l and not l.startswith('같은 전략'):
            n,w,r=l.rstrip('\n').split(' | ',2);x=re.match(PAT,r);assert x,l;c,cl,ch,d,c5,c3,ic,id_,yr,ns,iv,nh=x.groups()
            a,k,e=w.split(' ');o[g].append(dict(name=name(n),way=f"시총 {'큰' if a=='큰' else '작은'} 순, {k}종목, {EN[e]}",c=float(c),cl=float(cl),ch=float(ch),dl=int(d),c5=float(c5),c3=float(c3),ic=float(ic),id=int(id_),yr=yr,ns=int(ns),inv=round(float(iv)*100)))
    return o
J={}
for m in('KR','US'):
    o=rd(f'{O}/tri/t3k_{m}.txt');J[m]=j=dict(n=o['n'],s=o['n']*8,win=round(o['win']/o['n']/8*100,1),both=round(o['both']/o['n']/8*100,1),all8=o['all8'][1],h={f'{e}{i+1}':x for g,e in(('수익','r'),('낙폭','d'),('종합','t')) for i,x in enumerate(o[g][:3])},b={})
    for b in range(7 if m=='KR' else 5):
        o=rd(f'{O}/band/t3k_{m}_b{b}.txt');j['b'][f'b{b}']=dict(n=o['n'],both=round(o['both']/o['n']/8*100,1),all8=o['all8'][1],**{e:o[g][0] for g,e in(('수익','r'),('낙폭','d'),('종합','t')) if o.get(g)})
J['tot']=sum(J[m]['s'] for m in('KR','US'));J['btot']=sum(x['n']*8 for m in('KR','US') for x in J[m]['b'].values())
json.dump(J,open('tri.json','w'),ensure_ascii=False,indent=1);print('모르는 이름',miss);print({m:{k:v for k,v in J[m].items() if k not in('h','b')} for m in('KR','US')},J['tot'],J['btot'])
for m in('KR','US'):
    for x in J[m]['h'].values():print(m,x['name'],'|',x['way'],x['c'],x['dl'])
    for b,x in J[m]['b'].items():print(b,x['n'],x['both'],x['all8'],[ (x[e]['name'],x[e]['c'],x[e]['dl'],x[e]['yr']) if e in x else None for e in 'rdt'])
