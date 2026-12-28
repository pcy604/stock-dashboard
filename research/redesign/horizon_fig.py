# 팩터 × 투자 기간 색 지도. python horizon_fig.py 폴더 글꼴 출력png
import sys,json,html,pandas as pd,subprocess,os
D,font,out=sys.argv[1:4];BN=json.load(open(f'{D}/bins.json'));H=(1,2,4,8,12,26,52,104)
NM={'per':'PER','psr':'PSR','pbr':'PBR','rev_yoy':'매출 증가율(1년)','op_yoy':'영업이익 증가율(1년)','ni_yoy':'순이익 증가율(1년)','rev_qoq':'매출 증가율(분기)','opm':'영업이익률','roe':'ROE','oi_g':'이익 개선폭','rs':'상대강도(RS)','rs_chg:13':'RS 변화(13주)','ma_gap:5':'5주선 대비','ma_gap:20':'20주선 대비','ma_x:10-40':'10주선÷40주선','dist_hi:52':'52주 신고가','ret:13':'13주 수익률','rsi:14':'RSI','macd_hist':'MACD','vol_x:4':'거래량 증가','vol:26':'변동성(26주)','debt':'부채비율'}
def lab(f,j):
    b=BN[f][1][j]
    if b[0]=='pct':return '하위 10%' if j==0 else '상위 10%'
    if b[0]=='flag':return '적자' if f=='per' else '자본잠식'
    if b[1]=='None':return '적자' if f in('opm','roe') else f'{b[2]} 미만'
    g=lambda x:str(float(x)).rstrip('0').rstrip('.');return f'{g(b[1])} 이상' if b[2]=='None' else f'{g(b[1])}~{g(b[2])}'
def col(v):
    x=max(-1,min(1,v/12));a=(36,83,200) if x<0 else (201,66,16);k=abs(x)**.8*.85;return '#%02x%02x%02x'%tuple(round(246+(c-246)*k) for c in a),('#fff' if k>.55 else '#1d2430')
def panel(k,t):
    d=pd.read_parquet(f'{D}/H_{k}.parquet');ew=d[d.f=='전체'].set_index('R');o=f'<div class=p><h2>{t}</h2><p>전부 산 평균 <b>연 {ew["all"].min():.1f}~{ew["all"].max():.1f}%</b> · 지수 <b>연 {ew.all_ix.iloc[0]:.1f}%</b></p><table><tr><th></th><th></th>'+''.join(f'<th>{ {1:"1주",2:"2주",4:"4주",8:"8주",12:"12주",26:"6개월",52:"1년",104:"2년"}[r]}</th>' for r in H)+'</tr>'
    for f in NM:
        z=d[(d.f==f)&(d.hold>=10)];js=sorted(z.j.unique());pick=[js[0],js[-1]] if len(js)>1 else js
        if f in('per','pbr'):pick=[[x for x in js if x>0][0],js[-1]]
        for n,j in enumerate(pick):
            q=z[z.j==j].set_index('R');o+=f'<tr class={"a" if n==0 else ""}>'+(f'<td class=f rowspan={len(pick)}>{NM[f]}</td>' if n==0 else '')+f'<td class=l>{lab(f,j)}</td>'
            for r in H:
                if r not in q.index:o+='<td></td>';continue
                v=q['all'][r]-q.all_ew[r];s=(q.a[r]-q.a_ew[r])*(q.b[r]-q.b_ew[r])>0;c,i=col(v);o+=f'<td class=c style="background:{c};color:{i}">{abs(v):.0f}{"" if s else "<i>?</i>"}</td>'
            o+='</tr>'
    return o+'</table></div>'
h=f'''<meta charset=utf-8><style>@font-face{{font-family:P;src:url(file://{font});font-weight:100 900}}*{{box-sizing:border-box}}body{{margin:0;padding:26px 30px;width:1240px;font:13px P;color:#1d2430;background:#fff}}h1{{font-size:23px;margin:0 0 6px}}.s{{color:#4a5361;margin:0 0 16px;font-size:14px;line-height:1.55}}.k{{display:flex;gap:22px;align-items:center;font-size:17px;font-weight:700;margin:8px 0 14px}}.k b{{display:inline-block;width:26px;height:15px;border-radius:3px;vertical-align:-2px;margin-right:7px}}.k b.q{{width:auto;height:auto;font-size:14px;vertical-align:0}}.n{{color:#4a5361;font-size:12.5px;margin:14px 0 0}}h1 small{{font-size:15px;font-weight:500;color:#4a5361;margin-left:8px}}.w{{display:flex;gap:28px}}.p{{flex:1}}h2{{font-size:16px;margin:0}}.p p{{margin:3px 0 8px;color:#4a5361}}table{{border-collapse:separate;border-spacing:2px;width:100%}}th{{font-weight:600;color:#4a5361;font-size:12px}}.f{{font-weight:650;white-space:nowrap}}.l{{color:#4a5361;white-space:nowrap;font-size:12px}}.c{{text-align:center;height:22px;font-size:14px;font-weight:600;border-radius:3px;font-variant-numeric:tabular-nums;width:41px}}i{{font-style:normal;opacity:.75;font-size:10px;margin-left:1px}}</style>
<h1>팩터와 투자 기간의 관계 <small>종목 평균 대비 연수익률 차이, %p</small></h1><div class=k><span><b style="background:{col(9)[0]}"></b>+</span><span><b style="background:{col(-9)[0]}"></b>−</span></div><div class=w>{panel('KR_2','한국 전체 종목')}{panel('US_0','미국 30억 달러 이상 (상장폐지 종목 없음)')}</div><p class=n>구간에 드는 종목을 같은 금액으로 전부 사고 투자 기간마다 교체함. 비용 포함. 한국 2004년, 미국 2010년부터 2026-12-07까지. ? = 2015년 이전과 2016년 이후의 결과가 엇갈리거나 이전 자료가 부족함.</p>'''
open('/tmp/claude-0/s/669558434916/scratchpad/rr/h.html','w').write(h)
