"""토스증권 Open API — 조회(TossReader) + 주문(TossTrader, 기본 모의).

확인된 사양(2026-10, 원칙 v1 §8 + 공개 가이드 대조):
  · 토큰  POST /oauth2/token  form(grant_type=client_credentials, client_id, client_secret)
          → {access_token, token_type:"Bearer", expires_in}   (24시간)
  · 계좌  GET /api/v1/accounts → result[]{accountNo, accountSeq, accountType}
          이후 모든 계좌 요청 헤더 X-Tossinvest-Account: accountSeq (accountNo 아님)
  · 보유  GET /api/v1/holdings → result{items[]{symbol,name,marketCountry,currency,quantity,
          lastPrice,averagePurchasePrice,marketValue{purchaseAmount,amount},profitLoss{rate}},
          krw/usd 요약}. 금액·수량은 **문자열**, rate 는 소수(0.1077=10.77%). 현금 미포함.
  · 현금  GET /api/v1/buying-power?currency=KRW|USD → result{currency, cashBuyingPower}
  · 주문  POST /api/v1/orders … (P2)
  · 요청 한도: 계좌 초당 1건 · 자산 초당 5건 · 주문정보 초당 6건(국내 09:00~09:10 3건)
  · ⚠️ **허용 IP 등록 필수**(미등록 403). 고정 IP 에서만 부를 수 있다 →
       Streamlit Cloud·GitHub Actions(유동 IP)에서는 못 부른다. 노트북에서 부른다.
  · ⚠️ 키에 '조회 전용' 권한 구분이 없다 — client_secret 이 새면 주문까지 가능.
       그래서 키는 노트북 data/.toss_* (gitignore) 에만 둔다.
  · 모의투자 없음 → broker_paper 로 P1 을 대신한다
"""
import json, time
from pathlib import Path

BASE = "https://openapi.tossinvest.com"
_ROOT = Path(__file__).resolve().parent.parent
_TOKEN_CACHE = _ROOT / "data" / ".toss_token"


def _num(x):
    try:
        return float(x) if x not in (None, "") else None
    except (TypeError, ValueError):
        return None


class TossError(RuntimeError):
    pass


class TossReader:
    """읽기 전용 클라이언트. session 주입은 테스트용."""

    def __init__(self, client_id: str, client_secret: str, session=None, token_cache: Path = _TOKEN_CACHE):
        if not client_id or not client_secret:
            raise TossError("토스 client_id / client_secret 이 없습니다")
        import requests
        self.cid, self.secret = client_id, client_secret
        self.s = session or requests.Session()
        self.cache = token_cache
        self._tok = None
        self._last_acct_call = 0.0

    # ── 인증 ──────────────────────────────────────────────────────────
    def token(self) -> str:
        if self._tok:
            return self._tok
        try:
            c = json.loads(self.cache.read_text())
            if c.get("cid") == self.cid and c.get("exp", 0) > time.time() + 300:
                self._tok = c["access_token"]
                return self._tok
        except Exception:
            pass
        r = self.s.post(BASE + "/oauth2/token", timeout=15, data={
            "grant_type": "client_credentials", "client_id": self.cid, "client_secret": self.secret})
        if r.status_code != 200:
            raise TossError(self._why(r, "토큰 발급"))
        d = r.json()
        self._tok = d["access_token"]
        try:
            self.cache.parent.mkdir(parents=True, exist_ok=True)
            self.cache.write_text(json.dumps({"cid": self.cid, "access_token": self._tok,
                                              "exp": time.time() + float(d.get("expires_in") or 3600)}))
        except Exception:
            pass
        return self._tok

    @staticmethod
    def _why(r, what):
        hint = {401: "키가 틀렸거나 만료", 403: "허용 IP 미등록일 가능성 큼 — 토스 설정 › Open API › 허용 IP 에 이 PC 공인 IP 등록",
                429: "요청 한도 초과"}.get(r.status_code, "")
        return f"{what} 실패 HTTP {r.status_code} {hint} · {r.text[:200]}"

    def _get(self, path, account=None, params=None, what=""):
        import requests
        h = {"Authorization": f"Bearer {self.token()}"}
        if account is not None:
            h["X-Tossinvest-Account"] = str(account)
        for attempt in range(3):
            try:                                            # 2026-11-09: 09:10 보유 조회 15초 타임아웃으로 봇 전체가 죽음 → 조회는 30초·3회
                r = self.s.get(BASE + path, headers=h, params=params, timeout=30)
            except requests.exceptions.RequestException as e:
                if attempt < 2:
                    time.sleep(3 * (attempt + 1)); continue
                raise TossError(f"{what or path} 응답 없음({type(e).__name__}) — 3회 시도")
            if r.status_code == 429 and attempt < 2:
                time.sleep(1.2 * (attempt + 1))
                continue
            if r.status_code == 401 and attempt == 0:      # 캐시 토큰이 죽었으면 1회 재발급
                self._tok = None
                try:
                    self.cache.unlink()
                except Exception:
                    pass
                h["Authorization"] = f"Bearer {self.token()}"
                continue
            if r.status_code != 200:
                raise TossError(self._why(r, what or path))
            return r.json().get("result")
        raise TossError(f"{what or path} 재시도 초과")

    # ── 조회 ──────────────────────────────────────────────────────────
    def accounts(self):
        return self._get("/api/v1/accounts", what="계좌 목록") or []

    def holdings(self, account_seq):
        res = self._get("/api/v1/holdings", account=account_seq, what="보유 종목") or {}
        out = []
        for it in res.get("items") or []:
            mv = it.get("marketValue") or {}
            pl = it.get("profitLoss") or {}
            out.append({
                "sym": str(it.get("symbol") or "").strip(),
                "name": it.get("name") or "",
                "market": (it.get("marketCountry") or "").upper() or ("KR" if it.get("currency") == "KRW" else "US"),
                "currency": it.get("currency") or "",
                "qty": _num(it.get("quantity")) or 0.0,
                "avg_cost": _num(it.get("averagePurchasePrice")),
                "last_price": _num(it.get("lastPrice")),
                "value": _num(mv.get("amount")),
                "cost": _num(mv.get("purchaseAmount")),
                "pnl_pct": (_num(pl.get("rate")) * 100) if _num(pl.get("rate")) is not None else None,
            })
        return out

    def cash(self, account_seq):
        out = {}
        for cur in ("KRW", "USD"):
            try:
                r = self._get("/api/v1/buying-power", account=account_seq,
                              params={"currency": cur}, what=f"현금({cur})") or {}
                out[cur] = _num(r.get("cashBuyingPower")) or 0.0
            except TossError as e:
                out[cur] = None
                out.setdefault("_errors", []).append(str(e)[:160])
        return out

    def snapshot(self) -> dict:
        """전 계좌 보유+현금 한 번에. 계좌 API 는 초당 1건이라 간격을 둔다."""
        snap = {"asof": time.strftime("%Y-%m-%d %H:%M"), "source": "toss_openapi", "accounts": []}
        for a in self.accounts():
            seq = a.get("accountSeq")
            no = str(a.get("accountNo") or "")
            snap["accounts"].append({
                "seq": seq, "type": a.get("accountType"),
                "no_masked": ("*" * max(0, len(no) - 4) + no[-4:]) if no else "",
                "holdings": self.holdings(seq),
                "cash": self.cash(seq),
            })
            time.sleep(1.05)
        return snap


class TossTrader(TossReader):
    """주문 클라이언트 (2026-11-03). **live=False 면 POST 를 절대 보내지 않는다** — 보낼 요청만 돌려준다.

    사양(공개 가이드 대조, 공식 문서로 첫 실주문 전 재확인):
      POST /api/v1/orders  JSON{symbol, side BUY|SELL, orderType MARKET|LIMIT, price?, quantity | orderAmount(미국 USD 금액),
                                timeInForce DAY, clientOrderId}  — 숫자는 전부 문자열
      GET  /api/v1/orders/{orderId}  → 체결 내역 포함 · POST /api/v1/orders/{orderId}/cancel
    """

    def __init__(self, client_id, client_secret, live=False, **k):
        super().__init__(client_id, client_secret, **k)
        self.live = bool(live)
        self.sent = []          # 보냈거나(실전) 보낼 뻔한(모의) 요청 기록

    @staticmethod
    def body(symbol, side, client_order_id, quantity=None, amount_usd=None, order_type="MARKET", price=None):
        if (quantity is None) == (amount_usd is None):
            raise TossError("quantity 와 amount_usd 중 정확히 하나만")
        b = {"symbol": str(symbol), "side": side, "orderType": order_type, "timeInForce": "DAY",
             "clientOrderId": str(client_order_id)[:64]}
        if quantity is not None:
            b["quantity"] = f"{float(quantity):.6f}".rstrip("0").rstrip(".")
        else:
            b["orderAmount"] = f"{float(amount_usd):.2f}"
        if order_type == "LIMIT":
            b["price"] = f"{float(price):.4f}".rstrip("0").rstrip(".")
        return b

    def place(self, account_seq, **kw):
        b = self.body(**kw)
        self.sent.append(b)
        if not self.live:
            return {"orderId": None, "dry_run": True, "body": b}
        h = {"Authorization": f"Bearer {self.token()}", "X-Tossinvest-Account": str(account_seq),
             "Content-Type": "application/json"}
        r = self.s.post(BASE + "/api/v1/orders", headers=h, json=b, timeout=15)
        if r.status_code not in (200, 201):
            raise TossError(self._why(r, f"주문 {b['side']} {b['symbol']}"))
        return (r.json() or {}).get("result") or {}

    def order(self, account_seq, order_id):
        return self._get(f"/api/v1/orders/{order_id}", account=account_seq, what="주문 상세") or {}


# ── 주문·거래내역 조회 (2026-11-11 — 공식 스펙 1.2.28 대조) ─────────────────
#   GET /api/v1/orders?status=OPEN|CLOSED&symbol=&from=&to=&cursor=&limit=  → result{orders[], hasNext, nextCursor}
#       OPEN 은 전량 반환(limit·cursor 무시). 체결은 orders[].execution{filledQuantity, averageFilledPrice, commission, filledAt}
#   GET /api/v1/transactions?transactionTypes=BUY,SELL,…&from=&to=&cursor=&limit=  → result{transactions[], hasNext, nextCursor}
#       from/to 는 **결제일** 기준(미결제는 예상 결제일) — 오늘 산 건 to=오늘+3일 이상으로 받아야 보인다.
#   ⚠️ clientOrderId 멱등은 **10분만** 유효 — 그 뒤 같은 값은 새 주문이 된다(11-09 이중 체결 원인).
def _pages(reader, path, account, params, key, what, max_pages=20):
    out, cur = [], None
    for _ in range(max_pages):
        q = dict(params)
        if cur:
            q["cursor"] = cur
        res = reader._get(path, account=account, params=q, what=what) or {}
        out += res.get(key) or []
        if not res.get("hasNext") or not res.get("nextCursor"):
            break
        cur = res["nextCursor"]
    return out


def list_orders(reader, account_seq, status="OPEN", symbol=None, frm=None, to=None):
    q = {"status": status}
    if status == "CLOSED":
        q["limit"] = 100
    q.update({k: v for k, v in (("symbol", symbol), ("from", frm), ("to", to)) if v})
    return _pages(reader, "/api/v1/orders", account_seq, q, "orders", f"주문 목록({status})")


def list_transactions(reader, account_seq, frm, to, types=("BUY", "SELL", "DEPOSIT", "WITHDRAWAL", "FEE", "DIVIDEND")):
    q = {"from": frm, "to": to, "limit": 100, "transactionTypes": ",".join(types)}
    return _pages(reader, "/api/v1/transactions", account_seq, q, "transactions", "거래내역")


# ── 투자 원금 = 입출금 내역 (2026-12-23 차니 — "토스 계좌 입금 내역이 곧 원금이지") ─────────
#   실제 응답으로 확인한 것: DEPOSIT 의 amount 는 양수 문자열. 조회 기간 상한은 문서로 확인하지 못해
#   봇이 매일 쓰는 폭(약 30일)으로 나눠 받는다. 못 받은 구간이 있으면 complete=False — 원금으로 쓰지 않는다.
FLOWS_SINCE = "2021-03-01"        # 토스증권 서비스 시작(2021-03)


def _cur(x):
    return str(x.get("currency") or ("USD" if (x.get("marketCountry") or "").upper() == "US" else "KRW")).upper()


def summarize_flows(tx: list, holdings: list) -> dict:
    """거래내역 + 현재 보유 → 통화별 입금·출금·옮겨 온 주식 값, 보유 종목의 매수 시작일.

    옮겨 온 주식(다른 증권사 → 토스)은 입금으로 찍히지 않는다. 빼고 재면 그 값이 전부 수익으로 둔갑한다.
      · 이미 판 것  = 산 기록 없이 판 수량 × 매도 단가 − 수수료·세금(토스 앱에 찍히는 정산 금액)
      · 아직 든 것  = 계좌의 매입금액 − 거래내역으로 설명되는 매입금액 (주식 분할은 매입금액이 그대로라 0)
    결제 전(T+2) 거래는 transactionTime·filledPrice 가 비어 온다(2026-12-25 실제 응답) — **가장 최근**으로 본다.
    맨 앞에 두면 샀다가 판 종목이 '산 기록 없이 판 것'이 돼 원금이 부푼다.
    """
    out = {k: {} for k in ("deposit", "withdraw", "xfer")}
    lots, buy_date, items, n = {}, {}, {}, 0

    def add(kind, cur, v):
        out[kind][cur] = out[kind].get(cur, 0.0) + v

    def moved(sym, cur, v):
        add("xfer", cur, v)
        items[sym] = items.get(sym, 0.0) + v

    def order(x):                                            # 같은 시각이면 매수 먼저 — 판 것이 산 것보다 앞설 수 없다
        return str(x.get("transactionTime") or "9999"), x.get("transactionType") == "SELL"

    for x in sorted(tx, key=order):
        t, cur, amt = x.get("transactionType"), _cur(x), abs(_num(x.get("amount")) or 0.0)
        sign = -1 if x.get("isCancellation") else 1          # 취소 행은 원래 행을 되돌린다
        if t in ("DEPOSIT", "WITHDRAWAL"):
            add("deposit" if t == "DEPOSIT" else "withdraw", cur, sign * amt)
            n += 1
        elif t in ("BUY", "SELL") and x.get("symbol") and sign > 0:
            s, q = str(x["symbol"]), abs(_num(x.get("quantity")) or 0.0)
            px = _num(x.get("filledPrice")) or (amt / q if q else 0.0)
            have, cost = lots.get(s, (0.0, 0.0))
            if t == "BUY":
                if have <= 1e-9:
                    buy_date[s] = str(x.get("transactionTime") or "")[:10]
                lots[s] = (have + q, cost + q * px)
            else:
                m = min(q, have)
                if q - m > 1e-6:
                    fee = (_num(x.get("commission")) or 0.0) + (_num(x.get("tax")) or 0.0)
                    moved(s, cur, (q - m) * px - fee * (q - m) / q)
                lots[s] = (have - m, cost * (1 - m / have) if have > 0 else 0.0)
    for h in holdings:
        s, q, avg = str(h.get("sym")), float(h.get("qty") or 0), float(h.get("avg_cost") or 0)
        gap = q * avg - lots.get(s, (0.0, 0.0))[1]
        if q > lots.get(s, (0.0, 0.0))[0] + 1e-6 and gap > 0.02 * q * avg:      # 2% 이하는 수수료·반올림
            moved(s, str(h.get("currency") or "KRW").upper(), gap)
    held = {str(h.get("sym")) for h in holdings}
    return dict(out, n=n, xfer_items=items, buy_date={s: d for s, d in buy_date.items() if s in held})


def account_flows(reader, account_seq, holdings, since=FLOWS_SINCE, today=None, step=30) -> dict:
    """계좌 개설 이후 거래내역을 최근부터 거슬러 받아 요약한다. 못 받은 구간이 하나라도 있으면 complete=False."""
    from datetime import date, timedelta
    day = date.fromisoformat(str(today)) if today else date.today()
    lo, hi, tx, err = date.fromisoformat(since), day + timedelta(days=5), [], []
    while hi >= lo:
        a = max(hi - timedelta(days=step - 1), lo)
        try:
            tx += list_transactions(reader, account_seq, str(a), str(hi))
        except TossError as e:
            err.append(f"{a}~{hi}: {str(e)[:120]}")
            if len(err) >= 3:                                # 막힌 채 수십 번 더 두드리지 않는다
                break
        hi = a - timedelta(days=1)
        time.sleep(0.25)
    return dict(summarize_flows(tx, holdings), since=since, complete=not err, errors=err[:3])


def add_flows(reader, snap: dict) -> dict:
    """snapshot() 결과의 계좌마다 'flows' 를 붙인다. 실패해도 잔고는 살린다."""
    for a in snap.get("accounts") or []:
        try:
            a["flows"] = account_flows(reader, a.get("seq"), a.get("holdings") or [])
        except Exception as e:
            a["flows"] = dict(complete=False, errors=[f"{type(e).__name__}: {str(e)[:120]}"])
    return snap


def principal_krw(snap: dict, usdkrw: float) -> dict | None:
    """원화 투자 원금 = 입금 − 출금 + 옮겨 온 주식. 한 계좌라도 내역이 불완전하면 None. 달러는 현재 환율."""
    accts = (snap or {}).get("accounts") or []
    if not accts or not all((a.get("flows") or {}).get("complete") for a in accts):
        return None
    tot = {k: sum(v * (usdkrw if c == "USD" else 1) for a in accts for c, v in (a["flows"].get(k) or {}).items())
           for k in ("deposit", "withdraw", "xfer")}
    p = tot["deposit"] - tot["withdraw"] + tot["xfer"]
    return dict(tot, principal=p, n=sum(a["flows"].get("n") or 0 for a in accts)) if p > 0 else None
