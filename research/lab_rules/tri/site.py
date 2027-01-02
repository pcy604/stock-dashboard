# 연구실 화면용: 조건 1·2개 전부 × 담는 방법 8가지, 조건 1개 × 90가지의 성적을 낱개로 저장. M Q CLEAN=1 [BAND TAG] python site.py 나갈폴더 [시험용 개수]
import sys,os;O_=sys.argv[1];LIM=int(sys.argv[2]) if len(sys.argv)>2 else 0;T_=os.path.dirname(os.path.abspath(__file__))+'/';exec(open(T_+'core3.py').read());assert CLEAN
no=isrs|bad;T=P[~((P[:,:2]>=0)&no[np.maximum(P[:,:2],0)]).any(1)];T=np.column_stack([T,np.full(len(T),-1)]).astype(int);T=T[np.lexsort((T[:,2],T[:,1],T[:,0]))]
if LIM:T=T[np.sort(np.random.default_rng(3).permutation(len(T))[:LIM])]
ONE=T[T[:,1]<0];EX_=[(7,1),(7,2),(7,3),(7,4),(7,5),(9,1),(9,3),(9,4),(9,5)];W90=np.array([(o,c,a,b) for o in(0,1) for c in(1,2,3,4,5) for a,b in EX_]);T0=time.time();last=T0
def go(T,WY):
    global last
    n=len(T);w=len(WY);o_={'c':np.zeros((n,w),'int16'),'d':np.zeros((n,w),'uint16'),'u':np.zeros((n,w),'uint8'),'c5':np.zeros((n,w),'int16'),'c3':np.zeros((n,w),'int16'),'n':np.zeros((n,w),'uint16'),'s':np.zeros(n,'int16'),'y':np.zeros((len(YS),w,n),'int16')};BS=max(1,256//w)
    for b in range(0,n,BS):
        g=T[b:b+BS];L=len(g);sp=[spec3(p) for p in g];v,o,s,I,_,E=measure(sp,WY);o_['y'][:,:,b:b+L]=yrs(E,s).reshape(L,w,-1).transpose(2,1,0);_,ok,_=crit(v,o,s,I);q=lambda x:np.clip(np.round(np.nan_to_num(x,nan=-3200)*10),-32000,32000).astype('int16').reshape(L,w)
        c=q(v[:,0]);c[~ok.reshape(L,w)]=-32768;o_['c'][b:b+L]=c;o_['d'][b:b+L]=np.clip(np.round(-v[:,1]*10),0,1000).reshape(L,w);o_['u'][b:b+L]=(ok*((v[:,0]>I[:,0])*1+(v[:,1]>I[:,1])*2+(v[:,2]>I[:,2])*4+(v[:,4]>I[:,4])*8)).reshape(L,w);o_['c5'][b:b+L]=q(v[:,2]);o_['c3'][b:b+L]=q(v[:,4]);o_['n'][b:b+L]=np.clip(o[:,2],0,65000).reshape(L,w);o_['s'][b:b+L]=[x[2] for x in sp]
        if time.time()-last>60:last=time.time();print(b,n,round(last-T0),flush=True)
    return o_
os.makedirs(O_,exist_ok=True);a=go(T,W8);b=go(ONE,W90);YO=O_.replace('lab_fill_','lab_yr_')+('' if 'lab_fill_' in O_ else '_yr');os.makedirs(YO,exist_ok=True);np.save(f'{YO}/y.npy',a.pop('y'));np.save(f'{YO}/one_y.npy',b.pop('y'));json.dump(yrmeta(a['s']),open(f'{YO}/yr.json','w'))
for k,v in a.items():np.save(f'{O_}/{k}.npy',v)
for k,v in b.items():np.save(f'{O_}/one_{k}.npy',v)
np.save(f'{O_}/p.npy',T[:,:3].astype('int16'));np.save(f'{O_}/one_p.npy',ONE[:,0].astype('int16'))
ix_={int(q):[round(float(x),2) for x in np.asarray(IXM(int(q)))[[0,1,2,4]]]+[str(z['D'][int(q)])[:10]] for q in np.unique(a['s'])}
json.dump(dict(m=m,band=os.environ.get('BAND',''),it=IT,R=[list(map(str,r)) for r in R],st=json.load(open(f'{Q}/S_{m}.json')),nS=int(z['st'].shape[0]),w8=W8.tolist(),w90=W90.tolist(),ix=ix_,end=str(z['D'][-1])[:10],n=len(T)),open(f'{O_}/meta.json','w'),ensure_ascii=False,default=lambda x:x.item() if hasattr(x,'item') else str(x));print('끝',m,os.environ.get('BAND'),len(T),len(ONE),round(time.time()-T0),'초',flush=True)
