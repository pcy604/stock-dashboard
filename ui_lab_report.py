# -*- coding: utf-8 -*-
"""연구실 → 리포트. report/build.py 가 만든 문서(report/out/index.html) 하나를 그대로 보여 준다(2026-12-28 차니).

글과 숫자는 report/ 에서만 고친다. 이 화면은 내용을 갖지 않는다. 결과 파일이 바뀌면 living-report 워크플로가 새 판을 만들고 여기에도 반영된다.
"""
from __future__ import annotations

import os
import re

import streamlit as st

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'report', 'out')
JS = '''export default function({parentElement:P}){
 P.querySelectorAll('nav a').forEach(a=>{a.onclick=e=>{e.preventDefault();const t=P.querySelector('[id="'+a.getAttribute('href').slice(1)+'"]');if(t)t.scrollIntoView({behavior:'smooth',block:'start'})}});
}'''


@st.cache_data(ttl=3600, show_spinner=False, max_entries=1)
def _doc(mtime: float) -> tuple[str, str]:
    """(본문, 꾸밈). 문서 전체에 걸던 꾸밈을 이 화면 안으로 좁힌다."""
    s = open(os.path.join(DIR, 'index.html'), encoding='utf-8').read()
    css = re.search(r'<style>(.*?)</style>', s, re.S)[1]
    css = re.sub(r'@font-face\{.*?\}|@page\{.*?\}', '', css).replace('html{', ':host{').replace('body{', '.doc{')
    return '<div class="doc">' + re.search(r'<main>.*</main>', s, re.S)[0] + '</div>', css + '.doc{border-radius:12px}section{scroll-margin-top:52px}'


def render() -> None:
    p, pdf = os.path.join(DIR, 'index.html'), os.path.join(DIR, 'report.pdf')
    if not os.path.exists(p):
        st.info('리포트가 아직 만들어지지 않았습니다.')
        return
    if os.path.exists(pdf):
        with open(pdf, 'rb') as f:
            st.download_button('PDF 받기', f, 'StockStudian_report.pdf', 'application/pdf', key='rep_pdf', on_click='ignore')
    html, css = _doc(os.path.getmtime(p))
    st.components.v2.component('lab_report', html=html, css=css, js=JS)(key='rep_doc')
