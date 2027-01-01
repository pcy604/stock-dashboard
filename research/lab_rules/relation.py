# corr_<시장>.json(corr.py) → 화면용 팩터 관계. python relation.py KR|US corr폴더 data/research/factor_relation.json
import json,sys
m,d_,f=sys.argv[1:4];J=json.load(open(f));d=json.load(open(f'{d_}/corr_{m}.json'));ok=lambda v:None if v!=v else v
n=dict(n=d['시험한구간'],ok=d['단계'][3],stocks=d['종목수'],start=d['기간'][0],end=d['기간'][1],avg=[d['시장평균'][h] for h in('4','13','26','52')],years=d['years'],groups=d['groups'],rows=[dict(f=o['f'],b=o['b'],x=[ok(v) for v in o['초과']],r5=ok(o['최근5']),r3=ok(o['최근3']),y=o['해'],n=ok(o['종목']),ok=o['단계'][3],a=o['a'],s=o['s'],w=o['w'],g=o['g']) for o in d['구간']])
assert n['n']==J[m]['n'],('구간 수가 달라졌다',n['n'],J[m]['n']);print(m,'관계가 뚜렷한 구간',J[m]['ok'],'→',n['ok'],'끝',J[m]['end'],'→',n['end']);assert abs(n['ok']-J[m]['ok'])<=max(15,.2*J[m]['ok']);J[m]=n
json.dump(J,open(f,'w'),ensure_ascii=False,separators=(',',':'))
