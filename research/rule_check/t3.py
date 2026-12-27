import re,sys,os
D=os.path.dirname(os.path.abspath(__file__));s=open(D+'/t.py').read()
s=s.replace("P=UQ._lab(m)","_o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,src,*a,**k:_o(D+'/alive_KR.parquet',*a,**k));P=UQ._lab(m)")
s=s.replace("def seg","V={k:V[k] for k in('지금 규칙','RS매도+5주선 뺌')}\ndef seg",1)
exec(compile(s,'t3','exec'))
