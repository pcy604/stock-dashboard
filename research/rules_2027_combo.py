# -*- coding: utf-8 -*-
"""통과한 변경을 모두 합친 판(사전 등록) — python research/rules_2027_combo.py <일봉 폴더> <임시 이어하기 파일>. rules_2027_bot.json 에 한 줄 더한다."""
import sys,os,json,copy; sys.path[:0]=[os.path.dirname(os.path.abspath(__file__))]
import rules_2027 as R, rules_2027_bot as B, numpy as np
R.load(); B.O5,B.C5,B.L5=B.build(sys.argv[1]); R.Q=B.engine(); R.CKPT=sys.argv[2]
def combo(rs,th,cd,tr):
    s=copy.deepcopy(R.base())
    if tr: s['exit']['trail']=[[0,tr]]
    if cd is not None: s['exit']['cooldown']=cd
    if rs: s['filters'][R.RS]['value']=rs
    if th: s['filters'].insert(R.OP+1,dict(field='oi_g',op='>=',value=th)); s['logic']='1 AND 2 AND (3 OR 4) AND 5'
    return s
V={'현행 v1.9':('현행',None,R.base()),'합침(손절15·RS70·4주·이익7.5)':('합침',None,combo(70,7.5,4,15))}
D=R.judge(R.execute(V,lots=())); r=D['합침(손절15·RS70·4주·이익7.5)']
p='results/rules_2027_bot.json'; o=json.load(open(p)); o['results']['합침(손절15·RS70·4주·이익7.5)']=json.loads(json.dumps(r,default=lambda v:v.item())); json.dump(o,open(p,'w'),ensure_ascii=False)
print(r['main']['all'],{g:r['main'][g] for g in 'abc'},r['cost'],r['wins'],r['tests'],r['pass'])
