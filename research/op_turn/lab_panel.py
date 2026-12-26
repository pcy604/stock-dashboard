# -*- coding: utf-8 -*-
"""연구실 전용 한국 주가표를 만든다(2026-12-26) — 저장된 성적과 사이트의 즉석 계산이 같은 표를 쓰게.
재료: build_kr.py 가 만든 표(상폐사 재무 1999~2016 포함 · 펀드·리츠 제외) + 하한가 주의 일봉 체결표.
폭락 주의 시·고·저가는 일봉에서 되돌려 표에 바로 적고, 2003년부터만 남긴다(측정 시작 2004-08).
main 체크아웃에서: python lab_panel.py <일봉 폴더> <나갈 폴더>"""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import pandas as pd
import fills
def finger(d): return format(int(pd.util.hash_pandas_object(d.astype({c: str for c in d.columns if d[c].dtype == object}), index=False).sum()) & (2 ** 64 - 1), "016x")
def main(px, out):
    src = "results/quant_panel_KR.parquet"; os.makedirs(out, exist_ok=True); tmp = os.path.join(out, "f.parquet"); fills.build(px, src, tmp)
    d = pd.read_parquet(src); d["date"] = pd.to_datetime(d.date); f = pd.read_parquet(tmp); os.remove(tmp)
    q = f[(f.Open > 0) & (f.High > 0) & (f.Low > 0)]; g = q.groupby(["sym", "date"]); w = pd.DataFrame(dict(o=g.Open.first(), h=g.High.max(), l=g.Low.min(), live=(q.High != q.Low).groupby([q.sym, q.date]).any())).reset_index()
    m = d[["sym", "date", "open", "high", "low", "close"]].astype({"sym": str}).merge(w, on=["sym", "date"], how="left"); assert len(m) == len(d)
    z = ((m.live == True) & (m.open == m.close) & (m.high == m.close) & (m.low == m.close)).to_numpy()
    for a, b in (("open", "o"), ("high", "h"), ("low", "l")): v = d[a].to_numpy(copy=True); v[z] = m[b].to_numpy()[z]; d[a] = v
    d = d[d.date >= "2003-01-01"].reset_index(drop=True); f = f[f.date >= "2003-01-01"].reset_index(drop=True)
    d.to_parquet(os.path.join(out, "lab_panel_KR.parquet"), index=False, compression="zstd"); f.to_parquet(os.path.join(out, "lab_fills_KR.parquet"), index=False, compression="zstd"); print("되돌린 주", int(z.sum()), "행", len(d), "지문", finger(d), finger(f), flush=True)
if __name__ == "__main__": main(*sys.argv[1:3])
