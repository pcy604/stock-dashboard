#!/bin/bash
# 측정 입력 만들기: bash prep.sh KR|US 나갈폴더   (저장소 최상위에서, gh 로그인 필요. FULL=1 이면 시총 하한 없이)
#  얼린 과거 주가표(lab_panel_*) + 이번 주 표(quant_panel_*)의 새 주 → 배당·감자 보정 → 팩터 → 조건 표시. 이 작업 폴더에서만 쓰고 저장소에 남기지 않는다.
set -eo pipefail; M=$1; O=$2; L=research/lab_rules; export RW=${RW:-/home/runner/w}; mkdir -p $RW/{db,raw,new,px} $RW/nf/pk results $O
g(){ for i in 1 2 3 4 5; do gh release download $1 -p "$2" -D $3 --clobber && return; sleep 20; done; return 1; }; q(){ grep -v "WARN\|streamlit" || true; }
B=lab_panel_$M; [ $M = US ] && B=lab_panel_US2; g quant-panel $B.parquet $RW/raw; [ $M = KR ] || mv $RW/raw/$B.parquet $RW/raw/lab_panel_US.parquet; g quant-panel quant_panel_$M.parquet $RW/new
if [ $M = KR ]; then
  g quant-panel lab_fills_KR.parquet $RW/raw; g kr-bulk 'px-*.parquet' $RW/px; [ -f $RW/px/px-2026.parquet ]
  python -W ignore $L/extend.py KR $RW/raw/lab_panel_KR.parquet $RW/new/quant_panel_KR.parquet $RW/db $RW/raw/lab_fills_KR.parquet $RW/px; python -W ignore $L/haltfix.py $RW/db/lab_panel_KR.parquet $RW/px; rm -rf $RW/new $RW/px
  mkdir -p data/kr_bulk; for f in multi_acnt krx_flows krx_fund krx_short dart_hist_parsed dart_hist_delisted_parsed; do g kr-bulk $f.parquet data/kr_bulk; done
  python -c "import pandas as pd;d='data/kr_bulk/dart_hist_';pd.concat([pd.read_parquet(d+'parsed.parquet'),pd.read_parquet(d+'delisted_parsed.parquet')],ignore_index=True).to_parquet(d+'parsed.parquet')"
  python tools/kr_fund_unified.py --dl data/kr_bulk | tail -3; U=data/kr_fund_unified.parquet; mv data/kr_bulk/{multi_acnt,krx_flows,krx_fund,krx_short}.parquet $RW/db/
  python -W ignore $L/dividend.py $RW/db/krx_fund.parquet $RW/db/lab_panel_KR.parquet $RW/db/lab_fills_KR.parquet $RW/raw data/research/kr_tr.parquet; python -W ignore $L/fix5.py $RW/raw results
  python -W ignore $L/qoq_new.py KR $U $RW/db/lab_panel_KR.parquet data/research/qoq_KR.parquet | q
else
  python -W ignore $L/extend.py US $RW/raw/lab_panel_US.parquet $RW/new/quant_panel_US.parquet $RW/db; rm -rf $RW/new; cp $RW/db/lab_panel_US.parquet results/
  g sec-fsds 'fsds_*.parquet' $RW/db; g hist-data us_actions.parquet $RW/db; g hist-data sec_insider_ps.parquet $RW/db; g market-db market.db.gz $RW/db; gunzip -f $RW/db/market.db.gz; U=
  g quant-panel lab_us_fw.parquet $RW/db; python -W ignore $L/fw_add.py $RW/db   # 2027-01-02 과거를 채운 종목의 주간 재무(운영 DB 에는 새 주만 있다)
  python -W ignore $L/qoq_new.py US $RW/db $RW/db/lab_panel_US.parquet data/research/qoq_US.parquet | q
fi
rm -rf $RW/raw; cp $L/sim2.py $RW/nf/; cp $L/sim2.py $RW/nf/pk/
python -W ignore $L/newf.py $M $RW/db $RW/nf $U 2>&1 | q | tail -3 | cut -c1-300; python -W ignore $L/data2.py $M $RW/nf 2>&1 | q | grep -v 채움 | cut -c1-400; python -W ignore $L/fills.py $M 2>&1 | q; python -W ignore $L/pack3.py $M 2>&1 | q | cut -c1-300; python -W ignore $L/states.py $M $RW/nf/pk
python -W ignore $L/deal.py $M $RW/nf/pk $RW/db/lab_panel_$M.parquet $O/lab_deal_${M}_${FULL:-0}.zip   # 화면에서 매매 내역을 다시 계산할 입력
mv $RW/nf/pk/[LS]_$M.* $O/; ls -la $O
