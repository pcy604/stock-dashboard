"""야후 일봉(원가·수정종가·배당·분할)을 종목마다 받아 저장. 같은 종목은 다시 받지 않는다."""
import sys,os,json,time,urllib.request,urllib.error,concurrent.futures as F
out,lst=sys.argv[1],[x.strip() for x in open(sys.argv[2]) if x.strip()];w=int(sys.argv[3]);os.makedirs(out,exist_ok=True)
def one(s):
    p=os.path.join(out,s+'.json')
    if os.path.exists(p):return 'have'
    u=f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1167609600&period2=1893456000&interval=1d&events=div%2Csplit'
    for k in range(5):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read()
            json.loads(b)['chart']['result'][0];open(p+'.t','wb').write(b);os.rename(p+'.t',p);return 'ok'
        except urllib.error.HTTPError as e:
            if e.code==404:return '404'
            if e.code==429:time.sleep(20*(k+1));r='429'
            else:time.sleep(3);r=str(e.code)
        except Exception as e:r=type(e).__name__;time.sleep(3)
    return r
t=time.time();c={}
with F.ThreadPoolExecutor(w) as x:
    for i,(s,r) in enumerate(zip(lst,x.map(one,lst)),1):
        c[r]=c.get(r,0)+1
        if r not in('ok','have'):print(s,r,flush=True)
        if i%200==0:print(i,c,round(time.time()-t),'s',flush=True)
print('끝',c,round(time.time()-t),'s')
