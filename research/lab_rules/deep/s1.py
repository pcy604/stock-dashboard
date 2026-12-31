# 시작 주 문제의 원인과 해법. ① 모든 시작 주 ② 그 시작 주들을 똑같이 나눠 담기(매주 1/R 씩) ③ 원인
exec(open('core.py').read());import time
KK=[q for q in K if not q[0].startswith('종합')]+([q for q in KN if q[0][:2]=='종합' and '균등' not in q[0]] if m=='KR' else [KN[0]]+[q for q in K if q[0] in('종합2','종합3','종합4','종합5')])
if m=='KR':KK.append(('후보20',[C('opm_chg','80~90%'),Sg('미국 근원물가 12개월 평균 위',3),Sg('한국 10년 금리 12개월 평균 위',2)],(0,3,0,4)))
RP=(1,4,13,26,52);sh=[int(np.where(spec(i,w)[0]>=0,S0[spec(i,w)[0]],0).max()) for _,i,w in KK]
EE={i:[] for i in range(len(KK))}
for k in range(52):
    use=[i for i,q in enumerate(KK) if k<RP[q[2][3]]]
    if not use:break
    if k==0:_,E=run([KK[i][1:] for i in use],eq=True)
    else:
        z2={q:(z[q][k:] if z[q].shape[:1]==(W,) and q!='ye' else z[q]) for q in z};z2['st']=z['st'][:,k:];z2['bl']=z['bl'][:,k:];y2=ye-k;y2=y2[y2>0];_,E=run([KK[i][1:] for i in use],A=A[:,k:],od=od[:,k:],D=Z.pack(z2),ix=ix[k:],ye=y2,S0=np.maximum(S0-k,0),eq=True)
    for a,i in enumerate(use):EE[i].append(np.r_[np.ones(k),E[a]])
def cm(e,s):e=e[s:]/e[s];y=(len(e)-1)/PY;return ((e[-1])**(1/y)-1)*100,(e/np.maximum.accumulate(e)-1).min()*100
OUT={}
for i,(n,it,w) in enumerate(KK):
    E=np.array(EE[i]);r=RP[w[3]];s=sh[i]+r;v=np.array([cm(e,s) for e in E]);I=cm(ix,s);b=(v[:,0]>I[0]);mix=cm((E/E[:,s:s+1]).mean(0),s)      # 모든 시작 주를 같은 돈으로
    q4=[cm((E[[(p+int(r*j/4))%r for j in range(4)]]/E[[(p+int(r*j/4))%r for j in range(4)]][:,s:s+1]).mean(0),s) for p in range(max(r//4,1))];q4=np.array(q4)
    OUT[n]=dict(all=v.round(1).tolist(),mix=[round(float(x),1) for x in mix],idx=[round(float(x),1) for x in I]);print(f'{n} R{r}주 | 원래 {v[0,0]:.1f}/{v[0,1]:.0f} | 시작 주 {r}가지: 가운데 {np.median(v[:,0]):.1f}/{np.median(v[:,1]):.0f} 범위 {v[:,0].min():.1f}~{v[:,0].max():.1f}, 낙폭 {v[:,1].min():.0f}~{v[:,1].max():.0f}, 지수 이김 {b.mean():.0%} | 전부 나눠 담기 {mix[0]:.1f}/{mix[1]:.0f} | 4번 나눠 담기 {q4[:,0].min():.1f}~{q4[:,0].max():.1f} 낙폭 {q4[:,1].min():.0f}~{q4[:,1].max():.0f} | 지수 {I[0]:.1f}/{I[1]:.0f}',flush=True)
json.dump(OUT,open(f's1_{m}.json','w'),ensure_ascii=False)
