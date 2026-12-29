# 릴리스에 올라온 방법별 요약(S_*.json)을 한 파일로 — python research/lab_ways/summary.py 폴더 → data/research/lab_ways.json
import sys,glob,json
q=[r for f in sorted(glob.glob(sys.argv[1]+'/S_*.json')) for r in json.load(open(f))]
n={};[n.__setitem__(r['tag'],n.get(r['tag'],0)+1) for r in q];print(n);assert set(n.values())=={105},n
json.dump(q,open('data/research/lab_ways.json','w'),ensure_ascii=False,separators=(',',':'))
