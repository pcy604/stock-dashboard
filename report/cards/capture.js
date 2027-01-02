// node capture.js 나갈폴더 — 카드 6번에 들어갈 연구실 실제 화면(종목명이 나오는 매매 내역은 찍지 않는다)
const {chromium}=require('playwright');(async()=>{const W=900,b=await chromium.launch(),p=await b.newPage({viewport:{width:W,height:6000},deviceScaleFactor:2.5});
await p.goto('https://stockstudian.streamlit.app/~/+/',{timeout:60000});
const w=async t=>{await p.waitForTimeout(1000);for(let i=0;i<80;i++){if(!await p.locator('[data-testid="stStatusWidget"]').count())break;await p.waitForTimeout(500)}await p.waitForTimeout(t||600)};await w(2000);
await p.getByText('연구실').filter({visible:true}).first().click();await p.getByText('상위 전략',{exact:true}).waitFor({timeout:80000});await w(3000);
const bx=async t=>(await p.getByText(t,{exact:true}).first().boundingBox()),y=async t=>(await bx(t)).y,X=(await bx('팩터와 수익률의 관계')).x-8;
const s=async(n,a,z)=>p.screenshot({path:`${process.argv[2]}/n_${n}.png`,clip:{x:X,y:a,width:W-2*X,height:z-a}});
await s('rel',await y('팩터와 수익률의 관계')-8,await y('전략 성과')-34);await s('perf',await y('전략 성과')-8,await y('상위 전략')-34);
await p.getByText('조건 설정').first().click();await w(1500);await s('cond',(await p.getByText('조건 설정').first().boundingBox()).y-14,await y('팩터와 수익률의 관계')-10);
await p.getByText('조건 설정').first().click();await w(1500);
for(const f of p.frames()){const t=await f.evaluate(()=>document.body?.innerText||'').catch(()=>'');if(/CAGR/.test(t)&&/조건/.test(t)&&await f.locator('.ag-center-cols-container .ag-row').count()){await f.locator('.ag-center-cols-container .ag-row').nth(0).locator('.ag-cell').nth(2).click({timeout:8000});break}}
await p.getByText('낙폭과 회복 기간').first().waitFor({timeout:60000});await w(4000);
await s('chart',await y('자산 그래프')-90,await y('낙폭과 회복 기간')-110);await b.close()})()
