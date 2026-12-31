exec(open('core.py').read())
f=lambda i:np.unpackbits(A[i].view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool)
i0={}
for i,q in enumerate(R):i0.setdefault(q[0],[]).append(i)
def keep(M,s,d):x=M[s:-d];return (x&M[s+d:]).sum()/max(x.sum(),1)
s=max(int(S0[k]) for k in range(len(R)) if R[k][0] in('ma_gap:5','cr','ret4','ret:13','roa','opm_chg','pbr'))
for n in('ma_gap:5','ret4','ret:13','ma_gap:20','vol:26','pbr','cr','ag','ato','roa','debt','opm_chg'):
    k=i0[n];r=[[keep(f(i),s,d) for d in(1,4,13)] for i in k if A[i].any()];r=np.median(r,0);print(n,len(k),R[k[0]][2],R[k[-1]][2],'다음 주·4주·13주',[f'{x:.0%}' for x in r])
a=f(C('ma_gap:5','30~40%')[1]);b=f(C('cr','50~60%')[1]);print('한국1등: 5주선만',keep(a,s,1),'유동비율만',keep(b,s,1),'둘 다',keep(a&b,s,1))
# 5주선 괴리 30~40%에 있던 종목이 다음 주 어디로 가나
g=np.array([f(i) for i in i0['ma_gap:5'] if R[i][2] in('하위 10%','0~10%','10~20%','20~30%','30~40%','40~50%','50~60%','60~70%','70~80%','80~90%','90~100%','상위 10%')]);nm=[R[i][2] for i in i0['ma_gap:5']];print(nm)
print([(R[i][2],round(float((a[s:-1]&f(i)[s+1:]).sum()/a[s:-1].sum()),2)) for i in i0['ma_gap:5']])
# 같은 조건에 '한 번이라도 맞은' 큰 종목 20개를 매주 뽑았을 때 겹침(시총 큰 순)
M=a&b;mc=z['M'];
def top(t,k=20):
    j=np.flatnonzero(M[t]);return set(j[np.argsort(-np.nan_to_num(mc[t,j]))][:k])
ov=[len(top(t)&top(t+1))/max(len(top(t)),1) for t in range(s,W-1) if top(t)];print('시총 큰 20종목이 다음 주에도 뽑히는 비율',np.mean(ov))
c=f(C('opm_chg','80~90%')[1]);M=c;ov=[len(top(t)&top(t+1))/max(len(top(t)),1) for t in range(s,W-1) if top(t)];print('후보 opm_chg: 유지',keep(c,s,1),keep(c,s,4),keep(c,s,13),'20종목 겹침',np.mean(ov))
