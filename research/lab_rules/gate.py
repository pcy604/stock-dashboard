# 새로 잰 성적을 사이트에 걸기 전에 지금 걸린 성적과 맞춰 본다. 한두 주가 더해진 만큼만 달라져야 한다. python gate.py 지금.zip 새.zip [기록.json]
import os,sys,io,json,zipfile,numpy as np
def rd(p):
    z=zipfile.ZipFile(p);f=lambda k:np.load(io.BytesIO(z.read(k+'.npy')));return json.loads(z.read('meta.json')),{k:f(k) for k in('p','c','d','n','one_p','one_c')}
(ma,a),(mb,b)=rd(sys.argv[1]),rd(sys.argv[2]);B=-32768;bad=[]
def need(x,t):
    if not x:bad.append(t)
name=lambda M,t:None if t<0 else (M['it'][t][0],tuple(M['R'][M['it'][t][1]]) if M['it'][t][0]=='C' else divmod(M['it'][t][1],M['nS']) if M['it'][t][0]=='S' else M['it'][t][1],M['it'][t][2])
same=json.dumps(ma['it'])==json.dumps(mb['it']) and ma['R']==mb['R'];I={name(mb,i):i for i in range(-1,len(mb['it']))};mp=np.array([I.get(name(ma,i),-9) for i in range(len(ma['it']))]+[-1]);P=a['p'].astype(int).copy();P[:,:2]=mp[P[:,:2]]
K=lambda p:(p[:,0]+1).astype('int64')*10**8+(p[:,1]+1)*10+p[:,2];kb=K(b['p'].astype(int));o=np.argsort(kb);j=np.searchsorted(kb[o],K(P));j=np.minimum(j,len(o)-1);hit=kb[o][j]==K(P);r=o[j][hit];lost=1-hit.mean()
x,y=a['c'][hit].astype(float),b['c'][r].astype(float);g=(x!=B)&(y!=B);e=np.abs(x-y)[g]/10;c=np.corrcoef(x[g],y[g])[0,1];fl=((x!=B)!=(y!=B)).mean();dd=np.abs(a['d'][hit].astype(float)-b['d'][r])[g]/10
wk=(np.datetime64(mb['end'])-np.datetime64(ma['end'])).astype(int)/7;k0=min(ma['ix'],key=int);ia,ib=ma['ix'][k0],mb['ix'][k0];R=dict(끝=[ma['end'],mb['end']],조합=[len(P),len(b['p'])],조건번호같음=same,없어진비율=round(float(lost),5),수익률상관=round(float(c),5),수익률차이=[round(float(np.percentile(e,q)),2) for q in(50,99,99.9)],낙폭차이99=round(float(np.percentile(dd,99)),2),기준미달바뀜=round(float(fl),5),지수=[ia[:4],ib[:4]])
need(0<=wk<=12,'기간이 뒤로 갔거나 너무 많이 늘었다');need(lost<.002,'없어진 조합이 많다');need(c>float(os.environ.get('GATE_COR') or .99),'수익률 순서가 크게 바뀌었다');lim=max(1+.15*max(wk,1),float(os.environ.get('GATE_LIM') or 0));need(R['수익률차이'][1]<lim,'수익률이 너무 많이 바뀌었다');need(fl<.02,'기준 미달 판정이 많이 바뀌었다');need(abs(ia[0]-ib[0])<.6+.05*wk and abs(ia[1]-ib[1])<8,'지수가 이상하다');need(ia[4]==ib[4],'시작일이 바뀌었다')
ra={int(mp[t]):i for i,t in enumerate(a['one_p'])};rb={int(t):i for i,t in enumerate(b['one_p'])};both=[(i,rb[t]) for t,i in ra.items() if t in rb]      # 새 조건이 더해진 판에서는 두 판에 다 있는 조건끼리만 견준다
need(len(both)>=.998*len(ra) and ((a['one_c'][[i for i,_ in both]]!=B)!=(b['one_c'][[j for _,j in both]]!=B)).mean()<.02,'조건 한 개짜리 표가 달라졌다');R['문제']=bad;print(json.dumps(R,ensure_ascii=False))
if len(sys.argv)>3:json.dump(R,open(sys.argv[3],'w'),ensure_ascii=False)
sys.exit(bool(bad))
