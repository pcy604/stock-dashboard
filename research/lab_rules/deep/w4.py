# 늦게 시작해도 원래 길과 같은가: 13주마다 새로 시작 → 같은 기간의 원래 성적과 연수익률 차이, 5년 보유 결과
s=open('w2.py').read();exec(s[:s.index('KS=(')])
pick=[('후보20',(0,3,7,5)),('후보20',(0,3,9,5)),('종합1',(0,3,7,5)),('수익1',(0,3,7,5))] if m=='KR' else [('종합1',(1,3,7,5)),('종합2',(1,3,9,4)),('낙폭5',(0,3,7,5)),('낙폭3',(0,3,7,5)),('수익1',(0,3,7,5)),('수익4',(0,3,9,5))]
nn_=[q[0] for q in KK]
for nm_,w in pick:
    i=nn_.index(nm_);q=i*NW+WW.index(w);res=[];KL=list(range(0,W-s00[i]-262,13));L=len(KL);CC=np.repeat(CA0[i:i+1],L,0)
    for a,k in enumerate(KL):CC[a,:,:s00[i]+k]=-1
    st=np.array([s00[i]+k for k in KL]);R_=np.repeat(r[q:q+1],L,0);o=np.zeros((L,6));E=np.zeros((L,W));Y.run(CC,1,R_,D2,cost,st,ye,o,np.full((L,NY),np.nan),np.zeros((L,NY)),E)
    a=np.array([win(E[x],st[x]) for x in range(L)]);b=np.array([win(E[0],x) for x in st]);I=np.array([win(ix,x) for x in st]);df=a[:,0]-b[:,0];h=[(E[x][s_+261]/E[x][s_]>ix[s_+261]/ix[s_]) for x,s_ in enumerate(st)]
    print(m,nm_,w,f'새 시작 {L}번 | 같은 기간 원래와 차이 연 {np.percentile(df,5):+.1f}~{np.percentile(df,95):+.1f}%p, 가운데 {np.median(df):+.1f} | 끝까지 지수보다 높음 {(a[:,0]>I[:,0]).mean():.0%} | 최대 낙폭 최악 {a[:,1].min():.0f} | 5년 뒤 지수보다 높음 {np.mean(h):.0%}',flush=True)
