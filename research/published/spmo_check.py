import sys;sys.argv=['','US','/tmp/claude-0/s/669558434916/scratchpad','/tmp/claude-0/s/669558434916/scratchpad/us10/lab_panel_US_2010.parquet']
src=open('/tmp/claude-0/s/669558434916/scratchpad/wt_res/research/published/rules.py').read().split('for nm,fn,R in ALL')[0];exec(src)
exec(open('/tmp/claude-0/s/669558434916/scratchpad/pub/chk.py').read().split('for m,ts')[0].split("S='")[0]);
code=open('/tmp/claude-0/s/669558434916/scratchpad/pub/chk.py').read();exec(code[code.index('def y('):code.index('for m,ts')])
rr,_,_=run(spm,26);d=y('SPMO').resample('W-FRI').last().a;s=pd.Series(rr,index=dt+pd.Timedelta(days=4));e=d.pct_change();i=s.index.intersection(e.dropna().index);bb=pd.Series(b,index=dt+pd.Timedelta(days=4))[i];f=lambda v:((1+v).prod()**(52/len(v))-1)*100
print('SPMO 실제',round(f(e[i]),1),'내 계산',round(f(s[i]),1),'지수',round(f(bb),1),'상관',round(np.corrcoef(e[i],s[i])[0,1],3),'초과수익 상관',round(np.corrcoef(e[i]-bb,s[i]-bb)[0,1],3))
