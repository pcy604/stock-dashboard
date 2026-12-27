# 무작위 시험 채점. python rand_judge.py KR 폴더 씨앗들 [KODEX200]
import sys,pickle,glob;m,out,seeds=sys.argv[1:4];K2=sys.argv[4] if len(sys.argv)>4 else None;sys.argv=['',m,'0',out,'0']
from rand import *
rows=[];X=[]
for s in seeds.split(','):
    a,r=pickle.load(open(f'{out}/rand_{m}_{s}.pkl','rb'));rows+=a;X.append(r)
X=np.concatenate(X).astype(float);T=pd.DataFrame(rows);Dw=D[t0+1:];Y0={'KR':2012,'US':2015}[m];w0=int((Dw.year<Y0).sum());FN=__import__('json').load(open(f'{out}/meta_{m}.json'));bm={'지수':b}
if K2:bm['KODEX200']=pd.read_parquet(K2)['야후배당'].reindex(Dw).ffill().pct_change().fillna(0).to_numpy()
P=X[:,w0:];ok=np.isfinite(P).all(1);print(m,len(T),'가지, 채점 구간',str(Dw[w0])[:10],'~',str(Dw[-1])[:10],'자료 충분',ok.sum());T['c']=np.nan;T['d']=np.nan
e=np.cumprod(1+P[ok],1);T.loc[ok,'c']=(e[:,-1]**(52/P.shape[1])-1)*100;T.loc[ok,'d']=(e/np.maximum.accumulate(np.maximum(e,1),1)-1).min(1)*100;ref=list(bm)[-1];B=cagr(bm[ref][w0:]);BD=mdd(bm[ref][w0:]);T=T.assign(w=T.c>B,g=(T.c>B)&(T.d>BD))
for k,v in bm.items():print(k,'%.1f/%.0f'%(cagr(v[w0:]),mdd(v[w0:])))
V=T[ok];print('전 기간을 다 본 뒤: 중간 %.1f, %s보다 많이 번 비율 %.1f%%, 덜 잃기까지 %.1f%%, 상위 1%% 경계 %.1f, 최고 %.1f'%(V.c.median(),ref,V.w.mean()*100,V.g.mean()*100,V.c.quantile(.99),V.c.max()))
lab=dict(R='교체(주)',n='종목 수',bf='탈락 기준',st='손절',py='나눠 사기',ma='지수 이평',fill='빈자리 바로',eq='비중 맞춤',u='범위')
for k,n in lab.items():print('  ',n,{(FN['U'][UU[int(x)]] if k=='u' else ST[int(x)] if k=='st' else int(x)):f'{g.c.median():.1f}/{g.w.mean()*100:.0f}%' for x,g in V.groupby(k)})
print('   팩터(내 방향 → 반대)',{f:'/'.join(f'{V.c[[any(a==i and b_==q for a,b_ in zip(x,y)) for x,y in zip(V.f,V.s)]].median():.1f}' for q in(0,1)) for i,f in enumerate(FN['F'])})
# 해마다 그 전 자료만으로 상위 20
Y=np.asarray(Dw.year);o_=[];pk=[]
for y in range(Y0,2027):
    h=(Y<y);A=X[:,h]-b[h];n=np.isfinite(A).sum(1);t=np.where(n>=260,np.nanmean(A,1)/np.nanstd(A,1),-9);i=np.argsort(-t)[:20];o_.append(X[i][:,Y==y].mean(0));pk.append(i)
r=np.concatenate(o_);f=lambda x:pd.Series(np.log1p(x)).groupby(Y[w0:]).sum()
g=np.random.default_rng(1);dl=np.log1p(r)-np.log1p(bm[ref][w0:]);n=len(dl);ix=((g.integers(0,n,(3000,n//26+1))[:,:,None]+np.arange(26))%n).reshape(3000,-1)[:,:n]
print('과거만 보고 고름: 연 %.1f 낙폭 %.0f, ~2024 %.1f, 이긴 해 %d/%d, 재추출 %.0f%%'%(cagr(r),mdd(r),cagr(r[Y[w0:]<2025]),(f(r)>f(bm[ref][w0:])).sum(),2027-Y0,(dl[ix].mean(1)>0).mean()*100),((np.exp(f(r))-1)*100).round(0).to_dict())
Q=T.loc[np.concatenate(pk)];print('   고른 것',{lab[k]:Q[k].value_counts(normalize=True).mul(100).round(0).to_dict() for k in lab},{FN['F'][i]+s:c for (i,s),c in pd.Series([(a,'+-'[z]) for x,y in zip(Q.f,Q.s) for a,z in zip(x,y)]).value_counts().head(8).items()})
# 전반 상위 1%가 후반에도 이기나
H=(P.shape[1])//2;a=np.log1p(P[ok][:,:H]).sum(1);c=np.log1p(P[ok][:,H:]).sum(1);z=bm[ref][w0:];q=a>=np.quantile(a,.99);print('앞 절반 상위 1%% → 뒤 절반 연 %.1f (전체 중간 %.1f, 지수 %.1f), 뒤에서도 이긴 비율 %.0f%%, 앞뒤 순위 상관 %.2f'%((np.exp(np.median(c[q])*52/(P.shape[1]-H))-1)*100,(np.exp(np.median(c)*52/(P.shape[1]-H))-1)*100,cagr(z[H:]),(c[q]>np.log1p(z[H:]).sum()).mean()*100,pd.Series(a).corr(pd.Series(c),method='spearman')))
