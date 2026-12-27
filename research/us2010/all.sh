cd $S/us10/w; . $S/env.sh; rm -f sh?.db* data/market.db* data/leaders_cache/fq_*; python $S/us10/prep.py
for j in 0 1 2 3; do MARKET_DB=$PWD/sh$j.db FACTOR_VER=x10 SHARD=$j NSHARD=4 python -c "import leaders_build as L;L.build(start='2008-01-01')" > sh$j.log 2>&1 & done; wait
grep -h "제외 —" sh?.log; python $S/us10/asm.py 2>&1 | tail -8; python $S/us10/cmp.py
