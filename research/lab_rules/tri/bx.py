# 시장 전체에서 1위였던 두 개 조합을 시총 구간마다 90가지 방법으로 다시 잰다(같은 전략이 크기에 따라 다른지). t3k.py 와 같은 환경변수
import os,sys;_T=os.path.dirname(os.path.abspath(__file__))+'/';exec(open(_T+'t3k.py').read().split("if __name__=='__main__'")[0])
WANT=dict(KR=[('dy[5% 이상]','한국 10년 금리 6개월 평균 위→안삼',(0,4,7,3)),('dy[5% 이상]','미국 산업생산 6개월 평균 아래→안삼',(0,3,9,4))],US=[('opsd[80~90%]','금융여건지수 5주 평균 위→현금',(1,3,7,3)),('신호[13주 양수]','미국 통화량 3개월 평균 아래→현금',(0,2,9,5))])[m];NMS={nm(i):i for i in range(len(IT)) if IT[i][0] in 'CS'}
for a,b,w in WANT:
    if a not in NMS or b not in NMS:print('없음',a,b,[x for x in NMS if x.startswith(a[:4])][:5]);continue
    i,j=sorted((NMS[a],NMS[b]));v,o,s,I,_,_=measure([spec3((i,j,0,-1))],W2);k=[tuple(x) for x in W2.tolist()].index(w);u=np.array([measure([spec3((i,j,0,-1))],W2[[k]],q)[0][0,:2] for q in(0,1,2,3,5,8,13,21,26,34,39,47)])
    print('같은 전략',m,CB,a,b,w,f"| CAGR {np.median(u[:,0]):.1f}({u[:,0].min():.1f}~{u[:,0].max():.1f}) MDD {u[:,1].min():.0f} 5y{v[k,2]:.1f} | 지수 {I[k,0]:.1f}/{I[k,1]:.0f} | 종목 {o[k,4]*W/(W-s[k]):.1f} 매도 {o[k,2]:.0f} | 90방법 이김 {(v[:,0]>I[:,0]).mean():.0%} 가운데 {np.median(v[:,0]):.1f}/{np.median(v[:,1]):.0f}",flush=True)
