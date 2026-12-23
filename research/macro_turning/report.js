{
document.querySelectorAll('.stack').forEach(t=>{const h=[...t.rows[0].cells].map(c=>c.innerText.split('\n')[0]);[...t.tBodies[0].rows].forEach(r=>[...r.cells].forEach((c,i)=>c.dataset.l=h[i]))});
const s=document.getElementById('dd'),tip=document.body.appendChild(Object.assign(document.createElement('div'),{id:'tip'}));
const marks=[[1974.7,'1973~74 석유파동',-46],[1987.9,'1987 블랙먼데이',-33],[2002.7,'2000~02 IT 버블',-47],[2009.2,'2008 금융위기',-55],[2020.2,'2020',-34]];
let X,Y,W,H;const L=38,R=10,T=10,B=26;
const draw=()=>{W=s.clientWidth;H=s.clientHeight;const a=DD[0][0],b=DD.at(-1)[0];X=v=>L+(v-a)/(b-a)*(W-L-R);Y=v=>T+(-v/60)*(H-T-B);
const path=i=>DD.map((d,j)=>(j?'L':'M')+X(d[0]).toFixed(1)+' '+Y(d[i]).toFixed(1)).join('');
const yr=W<560?[1960,1980,2000,2020]:[1960,1970,1980,1990,2000,2010,2020];
s.innerHTML=[0,-20,-40,-60].map(v=>`<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${L-7}" y="${Y(v)+5}" text-anchor="end" font-size="13" fill="var(--mut)">${v?'−'+-v:0}</text>`).join('')+yr.map(v=>`<text x="${X(v)}" y="${H-6}" text-anchor="middle" font-size="13" fill="var(--mut)">${v}</text>`).join('')
+`<path d="${path(1)}L${X(b)} ${Y(0)}L${X(a)} ${Y(0)}Z" fill="var(--c0)" opacity=".28"/><path d="${path(1)}" fill="none" stroke="var(--c0)" stroke-width="1.5"/><path d="${path(2)}" fill="none" stroke="var(--c1)" stroke-width="2" stroke-linejoin="round"/>`
+(W<560?marks.filter((_,i)=>i==0||i==3):marks).map(m=>`<text x="${X(m[0])+(m[0]==2009.2&&W<560?-9:m[0]==1974.7||m[0]==2009.2?9:0)}" y="${Math.min(Y(m[2])+17,H-B-4)}" text-anchor="${m[0]==2009.2&&W<560?'end':m[0]==1974.7||m[0]==2009.2?'start':'middle'}" font-size="13" fill="var(--ink)">${m[1]}</text>`).join('')+'<line id="cx" y1="10" stroke="var(--ink)" opacity="0"/>'};
const ro=new ResizeObserver(draw);ro.observe(s);
s.addEventListener('pointermove',e=>{const x=e.clientX-s.getBoundingClientRect().left;let k=0;DD.forEach((d,i)=>{if(Math.abs(X(d[0])-x)<Math.abs(X(DD[k][0])-x))k=i});const d=DD[k],c=document.getElementById('cx');c.setAttribute('x1',X(d[0]));c.setAttribute('x2',X(d[0]));c.setAttribute('y2',H-B);c.setAttribute('opacity','.5');
tip.innerHTML=`${Math.floor(d[0])}년 ${Math.round((d[0]%1)*12+.5)}월<br>보유 ${d[1]}%<br>200일선 ${d[2]}%`;tip.style.display='block';tip.style.left=Math.min(e.clientX+12,innerWidth-150)+'px';tip.style.top=e.clientY+12+'px'});
s.addEventListener('pointerleave',()=>{tip.style.display='none';document.getElementById('cx').setAttribute('opacity','0')});
}
