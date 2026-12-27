"""2차: 앞뒤 기간을 나눠도 같은가 + 손절·분할매수·종목 수는 그대로 두고 매도 조건만 바꾼 안. python t2.py US 0/4 out"""
import re,sys,os
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'t.py')).read()
a=src.index("V={");b_=src.index("def seg");V2='''
def brk(s):                                  # 고른 조건이 깨지면 매도
    s=v(exposure=off)(s);inv={'>=':'<','<':'>=','<=':'>','>':'<=','==':'!='}
    s['exit']=dict(s['exit'],signals=[dict(type='field',field=x['field'],op=inv[x['op']],value=x['value']) for x in s['filters'] if x['field']!='marcap' and x['op'] in inv]);return s
V={'지금 규칙':v(),'RS70 매도 뺌':v(exit=dict(signals=[])),'RS매도+5주선 뺌':v(exit=dict(signals=[]),exposure=off),
 '위+10%상한':v(exit=dict(signals=[]),exposure=off,max_w=.1),
 '위+20종목':v(exit=dict(signals=[]),exposure=off,max_pos=20,max_w=.1),
 '위+처음부터100%':v(exit=dict(signals=[]),exposure=off,entry=one),
 '조건 깨지면 매도(5주선 없음)':brk}
'''
src=src[:a]+V2.strip('\n')+'\n'+src[b_:]
src=src.replace("r=UQ.run_raw(m,g(s),P);","r=UQ.run_raw(m,g(s),P);e=r['equity'];M='2021-01-01' if m=='US' else '2016-01-01';h1=seg(e[e.index<M],y)[0] if y<int(M[:4]) else None;h2=seg(e,int(M[:4]))[0];B=r['bench'];g1=seg(B[B.index<M],y)[0] if y<int(M[:4]) else None;g2=seg(B,int(M[:4]))[0];")
src=src.replace("n=len(q),","n=len(q),h1=h1,h2=h2,g1=g1,g2=g2,")
exec(compile(src,'t2','exec'))
