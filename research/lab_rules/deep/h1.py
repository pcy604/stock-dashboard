# 후보들: 종목당 10%·비용 두 배에서 담는 방법 32가지 × 시작 주 4가지. 지수보다 높은 비율, 낙폭 25% 이내 비율, 1주 값 제한
exec(open('core.py').read());WZ=[(o,c,w,r) for o in(0,1) for c in(2,3) for w in(0,1) for r in(1,2,3,4)]
X=C('opm_chg','80~90%');c_=Sg('미국 근원물가 12개월 평균 위',3);c5=Sg('미국 근원물가 12개월 평균 위',2);k_=Sg('한국 10년 금리 12개월 평균 위',2);BB=[('opm_chg+근원현금',[X,c_]),('+한국금리 절반',[X,c_,k_]),('opm_chg+근원절반',[X,c5]),('vol+근원현금',[C('vol:26','30~40%'),c_]),('vol+근원+한국금리',[C('vol:26','30~40%'),c_,k_]),('고점10%+근원현금',[C('dist_hi:52','상위 10%'),c_]),('배당5%+근원현금',[C('dy','5% 이상'),c_]),('배당3~4+근원현금',[C('dy','3~4%'),c_]),('pbr0.5+근원현금',[C('pbr','0~0.5'),c_]),('조건없음+근원현금',[c_])]
PX=np.load('px_raw.npy')
def masked(ok):
    B=A.copy();q=np.zeros((W,B.shape[2]*64),bool);q[:,:N]=ok;return B&np.packbits(q,axis=1,bitorder='little').view('uint64')[None]
A5=masked(PX<=5e5);A1=masked(PX<=1e5)
for n,q in BB:
    o=[]
    for a in(A,A5,A1):
        v=run([(q,w,2) for w in WZ],A=a,cost=2*cost);b=v[:,0]>v[:,15];o.append(f'가운데 {np.median(v[:,0]):.1f}/{np.median(v[:,1]):.0f} 지수이김 {b.mean():.2f} 25%이내 {(b&(v[:,1]>=-25)).mean():.2f} 30%이내 {(b&(v[:,1]>=-30)).mean():.2f} 5년 {np.median(v[:,2]):.0f}')
    big=v if False else None
    print(n,'| 전체',o[0],'| 50만↓',o[1],'| 10만↓',o[2],flush=True)
