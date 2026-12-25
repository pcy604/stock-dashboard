"""미국 매출 고르기 — 한 곳에서만 정한다 (2026-12-24, 차니 승인).

왜: SEC 공시에는 매출이 여러 항목으로 나뉘어 올라온다. 예전 규칙은 '고객계약 매출'을 '총매출(Revenues)'보다
    먼저 집어서, 임대료·이자·보험료가 본업인 회사의 매출이 일부만 담겼다(크라운캐슬 0.41억 달러, 실제 10.1억).
    같은 규칙이 sec_fsds · leaders_build · edgar_client 세 곳에 따로 있어 한 곳만 고치면 화면마다 달라진다.

규칙 (같은 날 나온 공시 안에서만 비교한다 — 나중에 고쳐 적은 값을 그때 알았다고 하지 않는다)
  ① 총매출(Revenues)이 있으면 그것. 단 고객계약 매출의 절반도 안 되면 총매출이 아니라 일부에 붙은 이름이다 → 고객계약 매출.
     총매출이 조금 작은 것은 정상이다(에너지 회사의 헤지 손실, 주세 차감 전·후).
  ② 총매출이 없고 은행 이자수익이 고객계약 매출의 1.5배를 넘으면 이자수익(고객계약 매출은 수수료뿐이다).
  ③ 나머지는 우선순위 순.
4분기 = 연간 − 3개 분기는 **같은 항목끼리** 뺀다. 항목이 섞이면 앞 세 분기 평균의 0.5~2배일 때만 쓰고,
0 이하는 비운다(매각 뒤 다시 적은 연간에서 옛 분기를 빼면 음수가 나온다).
"""
TOTAL = "Revenues"
PART = "RevenueFromContractWithCustomerExcludingAssessedTax"
BANK = "InterestAndDividendIncomeOperating"
BASE = [PART, TOTAL, "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax"]


def choose(vals, tags=BASE):
    """{항목: 값}(한 공시 안) → 고른 항목 이름. 고를 것이 없으면 None."""
    have = [t for t in tags if vals.get(t) is not None]
    if not have:
        return None
    part = vals.get(PART)
    if TOTAL in have and (part is None or vals[TOTAL] >= 0.5 * part):
        return TOTAL
    if TOTAL not in have and BANK in have and part is not None and vals[BANK] > 1.5 * part:
        return BANK
    return PART if PART in have else have[0]


def q4_value(annual, same, mixed):
    """연간 − 3개 분기. same = 연간과 같은 항목의 세 분기, mixed = 분기마다 고른 값 세 개. 못 구하면 None."""
    if len(same) == 3:
        v = annual - sum(same)
        return v if v > 0 else None
    if len(mixed) == 3:
        v, m = annual - sum(mixed), sum(mixed) / 3
        return v if v > 0 and 0.5 * m <= v <= 2 * m else None
    return None


def merge(series, tags=BASE):
    """{항목: {기간: 값}} → {기간: 값}. 공시일이 없는 화면용(edgar_client)."""
    out = {}
    for p in {p for d in series.values() for p in d}:
        vals = {t: d[p] for t, d in series.items() if d.get(p) is not None}
        t = choose(vals, tags)
        if t:
            out[p] = vals[t]
    return out
