# 시장·매크로 상태 전부. python states.py KR|US 입력폴더  (저장소 최상위에서) → S_<M>.npz/json. 상태마다 반대쪽도 쓴다(번호 + 상태 수).
import sys,json,warnings;warnings.simplefilter('ignore')
import numpy as np,pandas as pd
m,B=sys.argv[1:3];z=np.load(f'{B}/L_{m}.npz');J=json.load(open(f'{B}/L_{m}.json'));D=pd.DatetimeIndex(z['D']);W=len(D)
F=pd.read_parquet('data/research/macro_long_fred.parquet');F['date']=pd.to_datetime(F.date);X=pd.read_parquet('data/research/macro_long_px.parquet');X.index=pd.to_datetime(X.index)
fr=lambda s:F[F.sid==s].set_index('date').v.astype(float).sort_index().dropna()
wk=pd.date_range(D[0]-pd.Timedelta(days=840),D[-1],freq='7D');IDX=wk.get_indexer(D);assert (IDX>=0).all();fri=wk+pd.Timedelta(days=4)
def at(s,lag):x=pd.Series(s.values,s.index+pd.Timedelta(days=lag)).groupby(level=0).last();return x.reindex(fri,method='ffill')
ST=[z['st'][i].astype(bool) for i in range(len(J['st']))];NM=[(n,'') for n in J['st']];INV={'지수 5주선 아래':'지수 5주선 위','지수 10주선 아래':'지수 10주선 위','지수 20주선 아래':'지수 20주선 위','지수 40주선 아래':'지수 40주선 위','VIX 20 이상':'VIX 20 미만','VIX 25 이상':'VIX 25 미만','VIX 30 이상':'VIX 30 미만','장단기 금리 역전':'장단기 금리 정상','금융여건 긴축':'금융여건 완화','실업률 상승(삼의 법칙)':'실업률 안정'};NM=[(n,INV[n]) for n in J['st']];na=[]
def put(nm,v,ref):
    na.append((nm,int((~np.isfinite(ref[IDX])).sum())));ST.append(v[IDX]);NM.append((nm+' 위',nm+' 아래'))
# 매일·매주 나오는 값: 지수와 같은 5·10·20·40주 평균 위/아래
DY=[('미국 10년 금리',fr('DGS10'),1),('미국 2년 금리',fr('DGS2'),1),('10년-2년 금리차',fr('T10Y2Y'),1),('10년-3개월 금리차',fr('T10Y3M'),1),('회사채 금리차',fr('BAA10Y'),1),('실질금리',fr('DFII10'),1),('기대물가',fr('T10YIE'),1),('금융여건지수',fr('NFCI'),5),('신규 실업수당',fr('ICSA'),5),('연준 자산',fr('WALCL'),1),('VIX',X.VIX.dropna(),0),('달러지수',X.DXY.dropna(),0),('원/달러 환율',X.USDKRW.dropna(),0),('유가',X.WTI_F.dropna(),0),('구리',X.COPPER_F.dropna(),0),('금',X.GOLD_F.dropna(),0)]
for n,s,l in DY:
    x=at(s,l)
    for k in(5,10,20,40):r=x.rolling(k,min_periods=k).mean();put(f'{n} {k}주 평균',(x>r).to_numpy(),(x-r).to_numpy())
# 매달 나오는 값: 3·6·12개월 평균 위/아래(발표까지 걸리는 날을 더해 그때 알 수 있던 값만)
def yy(s):s=s.asfreq('MS');return (s/s.shift(12,freq='MS').reindex(s.index)-1)*100   # 달력으로 12달 전. 자리로 세면 빠진 달(2025-10 미국 물가) 뒤 1년이 13달 전과 견준 값이 된다(2026-12-31 고침)
MO=[('미국 물가상승률',yy(fr('CPIAUCSL')),45),('미국 근원물가',yy(fr('CPILFESL')),45),('미국 기준금리',fr('FEDFUNDS'),33),('미국 실업률',fr('UNRATE'),38),('미국 고용 증가율',yy(fr('PAYEMS')),38),('미국 산업생산',yy(fr('INDPRO')),48),('미국 신규주문',yy(fr('NEWORDER')),65),('미국 통화량',yy(fr('M2SL')),58),('미국 경기활동지수',fr('CFNAI'),58),('한국 수출',yy(fr('XTEXVA01KRM667S')),65),('한국 10년 금리',fr('IRLTLT01KRM156N'),45)]
for n,s,l in MO:
    s=s.asfreq('MS')
    for k in(3,6,12):r=s.rolling(k,min_periods=k-1).mean().where(s.notna());put(f'{n} {k}개월 평균',at((s>r).astype(float).where(s.notna()&r.notna()).dropna(),l).fillna(0).astype(bool).to_numpy(),at((s-r).dropna(),l).to_numpy())
# 해와 미국 대통령 주기(2027-01-02 차니). 미리 아는 값이라 그 주에 정해 다음 주에 사고파는 것에 맞춰 다음 주의 해로 본다. 재임 = 그 사람이 대통령으로 지낸 해의 합(재선이면 5~8년차, 떨어져 있어도 이어 센다: 2025년 = 5년차)
import os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))+'/../..');from fill_deals import cycle_years
YR=(D+pd.Timedelta(days=7)).year.to_numpy();y0,y1=int(YR.min()),int(YR.max())
for t,u in[('홀수해','짝수해')]+[(f'미 대통령 {w} {k}년차',f'미 대통령 {w} {k}년차 외') for w,n in(('임기',4),('재임',8)) for k in range(1,n+1)]:ST.append(np.isin(YR,cycle_years(t,y0,y1)));NM.append((t,u))
A=np.stack(ST);np.savez_compressed(f'{B}/S_{m}.npz',st=A);json.dump(NM,open(f'{B}/S_{m}.json','w'),ensure_ascii=False)
print(m,A.shape,'빈 주 있는 상태',[x for x in na if x[1]],'해당 비율 최소/최대',A.mean(1).min().round(2),A.mean(1).max().round(2))
