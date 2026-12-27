# -*- coding: utf-8 -*-
"""상폐사 공시 수집(2026-12-24) — 종목코드 채움 · 막히면 다음에 다시 · 패널이 읽는 파일은 안 건드림."""
import importlib.util
import json
import os

import pandas as pd
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def m(tmp_path, monkeypatch):
    sp = importlib.util.spec_from_file_location("dart_hist_t", os.path.join(HERE, "tools", "dart_hist.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    out = tmp_path / "data" / "dart_hist"
    (out / "docs").mkdir(parents=True); (tmp_path / "data/kr_bulk/dart").mkdir(parents=True); (tmp_path / "results").mkdir()
    monkeypatch.setattr(m, "ROOT", str(tmp_path)); monkeypatch.setattr(m, "OUT", str(out)); monkeypatch.setattr(m, "DOCS", str(out / "docs"))
    monkeypatch.setattr(m.time, "sleep", lambda *_: None)
    (tmp_path / "results/dart_hist_validate.json").write_text(json.dumps({"매출 어느 기준이든 맞음%": 97.9}), encoding="utf-8")
    pd.DataFrame({"corp_code": list("ABCDE"), "corp_name": list("가나다라마"),
                  "stock_code": ["000010", "000020", "000030", "000040", "000050"]}).to_csv(tmp_path / "data/kr_bulk/dart/corp_codes.csv", index=False)
    pd.DataFrame({"corp_code": ["A"]}).to_parquet(out / "index.parquet"); pd.DataFrame({"rcept_no": ["x"]}).to_parquet(out / "parsed.parquet")
    m.state = {"D": "020"}; m.asked = []

    def row(c, i, cls): return {"corp_code": c, "corp_cls": cls, "stock_code": "", "report_nm": f"사업보고서 (20{i:02d}.12)", "rcept_no": f"{c}{i}", "rcept_dt": f"20{i + 1:02d}0331"}

    class S:
        def get(self, url, timeout=0, params=None):
            c, pg = params["corp_code"], params["page_no"]; m.asked.append((c, pg))
            j = {"B": {"status": "000", "total_page": 2, "list": [row("B", 5 + pg, "E")]}, "C": {"status": "013"},
                 "D": {"status": m.state["D"], "total_page": 1, "list": [row("D", 9, "E")]}, "E": {"status": "000", "total_page": 1, "list": [row("E", 15, "K")]}}[c]
            return type("R", (), {"json": lambda _: j})()
    monkeypatch.setattr(m.requests, "Session", S)
    monkeypatch.setattr(m, "doc", lambda n, s: b"zip"); monkeypatch.setattr(m, "parse_is", lambda z, p: {"CFS": {"rev": 1.0, "op": 2.0, "ni": 3.0, "mul": 1000}})
    return m


def test_이어받기와_분리(m):
    p = lambda f: os.path.join(m.OUT, f)
    before = open(p("parsed.parquet"), "rb").read()
    m.delisted()
    i = pd.read_parquet(p("delisted_index.parquet"))
    assert ("A", 1) not in m.asked and set(i.corp_code) == {"B", "C"}          # 이미 있는 회사는 안 묻고, 한도에 막힌 D 는 기록하지 않는다
    h = pd.read_parquet(p("delisted_parsed.parquet"))
    assert set(h.rcept_no) == {"B6", "B7"} and set(h.stock_code) == {"000020"}   # 두 쪽 다 · 빈 종목코드 채움
    m.state["D"] = "000"; m.asked.clear(); m.delisted()
    assert m.asked == [("D", 1), ("E", 1)]                                      # 공시 없는 C 도 다시 안 묻는다
    h = pd.read_parquet(p("delisted_parsed.parquet"))
    assert set(h.rcept_no) == {"B6", "B7", "D9"}                                # 지금 상장사(E 회사, K)는 안 받는다
    assert open(p("parsed.parquet"), "rb").read() == before


def test_원문이_끊기면_기록하지_않는다(m, monkeypatch):
    n = {"k": 0}

    def flaky(rc, s):
        n["k"] += 1
        if n["k"] == 1:
            raise m.requests.ConnectionError("https://x?crtfc_key=SECRET")
        return b"zip"
    monkeypatch.setattr(m, "doc", flaky); m.delisted()
    assert len(pd.read_parquet(os.path.join(m.OUT, "delisted_parsed.parquet"))) == 1
    m.delisted()
    assert len(pd.read_parquet(os.path.join(m.OUT, "delisted_parsed.parquet"))) == 2


def test_파싱_결과를_통합원장이_읽는다(m):
    m.delisted()
    sp = importlib.util.spec_from_file_location("kfu_t", os.path.join(HERE, "tools", "kr_fund_unified.py"))
    u = importlib.util.module_from_spec(sp); sp.loader.exec_module(u)
    w = u.load_hist(os.path.join(m.OUT, "delisted_parsed.parquet"))
    assert set(w.sym) == {"000020"} and (w.op_income == 2000).all() and (w.known > pd.Timestamp("2007-01-01")).all()
