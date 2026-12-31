# corr_<시장>.json → report/data/corr.json (팩터마다 좋은 구간·나쁜 구간) + 본문
import json,re,sys
NM={'per':('PER','배'),'psr':('PSR','배'),'pbr':('PBR','배'),'rev_yoy':('매출 증가율(전년)',0),'op_yoy':('영업이익 증가율(전년)',0),'ni_yoy':('순이익 증가율(전년)',0),'rev_qoq':('매출 증가율(전 분기)',0),'op_qoq':('영업이익 증가율(전 분기)',0),'opm':('영업이익률','%'),'roe':('ROE','%'),'oi_g':('이익 개선폭',0),'ma_gap:5':('5주선 대비 괴리',0),'ma_gap:20':('20주선 대비 괴리',0),'ma_x:10-40':('10주선과 40주선 간격',0),'dist_hi:52':('52주 고점 근접도',0),'ret:13':('13주 상승률',0),'rsi:14':('RSI',''),'macd_hist':('MACD',0),'vol_x:4':('거래량 증가 배수',0),'vol:26':('변동성(26주)',0),'debt':('부채비율',0),'size':('시가총액',0),'mom12_1':('12개월 상승률(최근 1개월 제외)',0),'ret4':('4주 상승률',0),'beta52':('베타',0),'maxw13':('13주 중 최대 주간 상승률',0),'illiq':('비유동성',0),'turn4':('회전율(4주)',0),'opm_chg':('영업이익률 변화',0),'roa':('ROA',0),'ato':('자산회전율',0),'ag':('자산 증가율',0),'opsd':('이익률 흔들림',0),'cr':('유동비율',0),'frg4':('외국인 순매수(4주)',0),'frg13':('외국인 순매수(13주)',0),'ins4':('기관 순매수(4주)',0),'ins13':('기관 순매수(13주)',0),'short_chg':('공매도 변화',0),'npm':('순이익률',''),'dy':('배당수익률',''),'dps_g':('주당배당금 증가율',''),'iss':('주식 수 증가율',''),'short':('공매도 잔고 비율',''),'cb':('전환사채 비율',''),'streak':('연속 흑자 분기',''),'sector':('업종',''),'신호':('신호',''),'ma':('이동평균선',''),'board':('시장 구분',''),'gpa':('총자산 대비 매출총이익',0),'er':('실적 발표 반응',0),'gpm':('매출총이익률',0),'insd':('내부자 매매','')}
def rng(b):
    b=b.replace('하위 10%','0~10%').replace('상위 10%','90~100%');q=re.fullmatch(r'(-?[\d.]+)~(-?[\d.]+)(%?)',b);return (float(q[1]),float(q[2]),q[3]) if q else None
g_=lambda x:f'{x:g}'
def text(f,bs):
    u=NM[f][1];out=[];R=[(rng(b),b) for b in bs];R=[x for x in R if x[0]]+[x for x in R if not x[0]];R[:len([x for x in R if x[0]])]=sorted([x for x in R if x[0]],key=lambda x:x[0][0]);cur=None
    for r,b in R:
        if r and cur and cur[1]==r[0]:cur[1]=r[1];continue
        if cur:out.append(cur)
        cur=[r[0],r[1],r[2]] if r else None
        if not r:out.append(b)
    if cur:out.append(cur)
    s=[]
    for c in out:
        if isinstance(c,str):s.append(c.replace('이내',' 이내').replace('  ',' '))
        elif u==0:s.append(f'순위 {g_(c[0])}~{g_(c[1])}%')
        else:s.append(f'{g_(c[0])}~{g_(c[1])}{c[2] or u}')
    return ', '.join(s)
J={};D={}
for m in('KR','US'):
    d=json.load(open(f'corr_{m}.json'));D[m]=d;G=[o for o in d['구간'] if o['단계'][3]]
    j=J[m]=dict(n=d['시험한구간'],same=d['단계'][0],stat=d['단계'][1],recent=d['단계'][2],ok=len(G),good=sum(o['초과'][1]>0 for o in G),bad=sum(o['초과'][1]<0 for o in G),stocks=d['종목수'],avg13=d['시장평균']['13'],idx=dict(c=d['지수굴림'][0],mdd=d['지수굴림'][1],c5=d['지수굴림'][2],c3=d['지수굴림'][4]),all=dict(c=d['시장굴림'][0],mdd=d['시장굴림'][1],c5=d['시장굴림'][2],c3=d['시장굴림'][4]),f={},b={},ic={})
    for f in dict.fromkeys(o['f'] for o in G):
        a=[o['b'] for o in G if o['f']==f and o['초과'][1]>0];b=[o['b'] for o in G if o['f']==f and o['초과'][1]<0];j['f'][f.replace(':','').replace('.','')]=dict(name=NM[f][0],good=text(f,a) or '–',bad=text(f,b) or '–')
    for f,v in d['IC'].items():
        if v[1] is not None and v[1]==v[1]:j['ic'][f.replace(':','')]=dict(name=NM[f][0],ic=v[0]*100,t=v[1],w=v[2]*100)
    for o in G:j['b'][f"i{o['i']}"]=dict(name=NM[o['f']][0],bin=text(o['f'],[o['b']]),x4=o['초과'][0],x13=o['초과'][1],x26=o['초과'][2],x52=o['초과'][3],r5=o['최근5'],y=o['해'][0],yn=o['해'][1],c=o['굴림'][0],mdd=o['굴림'][1],c5=o['굴림'][2],c3=o['굴림'][4],k=o['지수'][0],n=o['종목'])
if __name__=='__main__':
    json.dump(J,open('corr.json','w'),ensure_ascii=False,indent=1)
    for f,v in J['KR']['f'].items():print(v['name'],'| 좋음',v['good'],'| 나쁨',v['bad'])
    print({k:J[m][k] for m in J for k in('n','same','stat','ok','good','bad','stocks')});print(J['US']['b'])
    print(sorted([(v['name'],round(v['ic'],1),v['t']) for v in J['KR']['ic'].values()],key=lambda x:-abs(x[1]))[:16])
