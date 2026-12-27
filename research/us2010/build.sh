#!/usr/bin/env bash
# 미국 연구실 주가표(2008-02~)를 처음부터 만든다. main 체크아웃 폴더에서: S=<작업 폴더> bash build.sh  → $S/us10/lab_panel_US.parquet
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); M=$PWD; D=$S/us10/dl; W=$S/us10/w
mkdir -p "$D" "$W"/{research,tools,results,data/hist,data/leaders_cache}
g() { gh release download "$1" -p "$2" -D "$D" --clobber; }
g market-db market.db.gz; g sec-fsds fsds_q.parquet; g hist-data us_actions.parquet; g quant-panel lab_panel_US.parquet; gunzip -f "$D/market.db.gz"
cp *.py *.sql "$W/"; cp research/quant_panel.py "$W/research/"; cp tools/fsds_to_fq.py "$W/tools/"
cp data/{edgar_cik.json,us_shares.csv,us_splits.csv,us_marketcap.csv,us_domicile.csv} "$W/data/"; cp "$D/us_actions.parquet" "$W/data/hist/"
python -c "
import pandas as pd;p=pd.read_parquet('$D/lab_panel_US.parquet',columns=['sym']);open('$S/us10/all.txt','w').write('\n'.join(['SPY','^GSPC','^SP500TR']+sorted(p.sym.astype(str).unique())))"
python "$H/fetch.py" "$S/us10/raw" "$S/us10/all.txt" 6 | tail -15
n=$(ls "$S/us10/raw" | wc -l); t=$(wc -l < "$S/us10/all.txt"); echo "주가 $n / $t"; [ "$n" -ge $((t * 99 / 100)) ] || { echo "주가를 덜 받았다"; exit 1; }
python "$H/prep.py"; cd "$W"
for j in 0 1 2 3; do MARKET_DB=$PWD/sh$j.db FACTOR_VER=x10 SHARD=$j NSHARD=4 python -c "import leaders_build as L;L.build(start='2008-01-01')" > sh$j.log 2>&1 & p[$j]=$!; done
for j in 0 1 2 3; do wait ${p[$j]} || { tail -5 sh$j.log; exit 1; }; done
python "$H/asm.py" | tail -8; python "$H/cmp.py"; python -W ignore "$H/fin.py"; cd "$M"
