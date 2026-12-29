# -*- coding: utf-8 -*-
"""상장 시장별 성적을 연구실이 읽는 파일로 바꾼다(2026-12-29).

원천: 프리릴리스 `remeasure-price` 의 board_{KOSPI,KOSDAQ,NYSE,NASDAQ}.jsonl.gz — 저장된 전략 전부를 그 시장 종목만으로 다시 잰 것(research 브랜치 by_board/).
  python research/lab_board.py KOSPI board_KOSPI.jsonl.gz <저장 폴더>   → <저장 폴더>/KOSPI/KR*.parquet · KR.json + lab_board_KOSPI_{판}.zip
zip 을 프리릴리스 `quant-panel` 에 올리면 화면(ui_exhaustive._fetch_board)이 받아 읽는다. 자료를 바꾸면 BOARD_VER 를 올린다.
검사·성적 계산은 lab_real 과 똑같다(연도별 조각과 전체 성적이 다르면 멈춘다).
"""
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab_real as R

NATION = {'KOSPI': 'KR', 'KOSDAQ': 'KR', 'NYSE': 'US', 'NASDAQ': 'US'}


def main(b, src, out):
    ver = re.search(r"^BOARD_VER = '([^']+)'", open(os.path.join(R.ROOT, 'ui_exhaustive.py'), encoding='utf-8').read(), re.M)[1]
    R.OUT = os.path.join(out, b)
    if os.path.exists(R.OUT):
        sys.exit(f'{R.OUT} 가 이미 있다')
    R.main(src, src, NATION[b])
    z = os.path.join(out, f'lab_board_{b}_{ver}.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_STORED) as q:
        for f in sorted(os.listdir(R.OUT)):
            q.write(os.path.join(R.OUT, f), f)
    print(f'{z} {os.path.getsize(z) / 1e6:.1f}MB')


if __name__ == '__main__':
    main(*sys.argv[1:4])
