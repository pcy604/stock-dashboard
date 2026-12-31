src=open('a3.py').read().split("L=[(i,w)")[0].replace("exec(open","exec(open",1);exec(src)
def go(L,s,**k):
    z2=dict(z);z2['st']=z['st'].copy();z2['st'][row]=s;return run(L,D=Z.pack(z2),**k)
xm=x.asfreq('MS');print('빠진 달',xm[xm.isna()].index.tolist())
old=z['st'][row].astype(bool)
yo=(x/x.shift(12)-1)*100;yn=(xm/xm.shift(12)-1)*100
print(pd.DataFrame(dict(old=yo,old12=yo.rolling(12).mean(),new=yn,new12=yn.rolling(12,min_periods=11).mean())).tail(15).round(3))
def sign(k=12,lag=45,yy=yn):
    y=yy.dropna();r=yy.rolling(k,min_periods=k-1).mean().reindex(y.index);s=(y>r).astype(float);s.index=s.index+pd.Timedelta(days=lag);return s.reindex(fri,method='ffill').fillna(0).astype(bool).to_numpy()
new=sign();d=np.flatnonzero(new!=old);print('달라진 주',len(d),str(Dd[d[0]])[:10],str(Dd[d[-1]])[:10],'지금 신호 전/후',old[-1],new[-1]);np.save('core_new.npy',new)
LL=[(n,i,w) for n,i,w in K if any(t==('S',row,3) for t in i)];a=go([q[1:] for q in LL],old);b=go([q[1:] for q in LL],new)
for q,u,v in zip(LL,a,b):print(q[0],'전',f1(u),f'5y {u[2]:.0f}/{u[3]:.0f} 3y {u[4]:.0f}','후',f1(v),f'5y {v[2]:.0f}/{v[3]:.0f} 3y {v[4]:.0f}')
