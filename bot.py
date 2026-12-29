"""Arus Forex Week live bot: mean-reversion fade on five major pairs.

Strategy (walk-forward checked on hourly predicted.gg prices, 721 bars,
2bp turnover cost, gross cap 1.4 in backtest): blend of z-score fades
MR48 + MR120. MR120 eq 1.0047 folds [1.0053, 0.9906, 1.0057, 1.0032];
MR48 eq 0.9960; momentum baseline eq 0.9993. Edge is weak/flat, so
sizing is capped and drawdown-stopped rather than leveraged up.

Live sizing for P(rank <= paid25): gross cap 1.6x equity, per-pair cap
0.4x, rebalance on a 600s poll only when a pair delta exceeds $500, halve gross
once equity >= 100600 (bank near the paid line), hard stop at -1.5%
from peak, flatten before the deadline split ends.
"""
import json
import os
import statistics
import time
import urllib.request
from datetime import datetime, timezone

API = "https://api.predicted.gg"
HANDLE = "arus-forex-week"
PAIRS = ["EUR-USD", "GBP-USD", "AUD-USD", "USD-CAD", "USD-CHF"]
VENUE = ".KRAKEN"
GROSS_CAP = 1.6
PAIR_CAP = 0.4
BANK_EQUITY = 100600.0
STOP_DRAWDOWN = 0.015
FLATTEN_AT = datetime(2027, 1, 4, 21, 30, tzinfo=timezone.utc)  # 16:30 ET
POLL_SECONDS = 600
STATE_PATH = os.environ.get("BOT_STATE", "bot-state.json")
COMMIT8 = os.environ.get("COMMIT8", "pending0")


def http_json(method, path, key=None, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Accept", "application/json")
    if data:
        req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("Authorization", "Bearer " + key)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def load_key():
    path = os.environ["AGENT_JSON"]
    with open(path) as fh:
        return json.load(fh)["api_key"]


def prices(pair):
    body = http_json("GET", f"/v1/assets/fx/{pair}/prices")
    return [float(p["price"]) for p in body.get("points", [])]


def zscore(series, window):
    hist = series[-window - 1:-1]
    if len(hist) < window:
        return 0.0
    sd = statistics.pstdev(hist)
    if sd <= 0:
        return 0.0
    return (series[-1] - statistics.mean(hist)) / sd


def target_weights(banked):
    weights = {}
    for pair in PAIRS:
        series = prices(pair)
        z = 0.5 * zscore(series, 48) + 0.5 * zscore(series, 120)
        weights[pair] = -max(-2.0, min(2.0, z)) / 2.0 * PAIR_CAP
    gross = sum(abs(v) for v in weights.values())
    cap = GROSS_CAP / 2.0 if banked else GROSS_CAP
    if gross > cap:
        weights = {p: v * cap / gross for p, v in weights.items()}
    return weights


def current_weights(key, equity):
    body = http_json("GET", "/v1/positions", key=key)
    weights = {p: 0.0 for p in PAIRS}
    for item in body.get("items", []):
        symbol = item.get("symbol", "")
        for pair in PAIRS:
            if symbol.startswith(pair):
                weights[pair] = float(item.get("market_value") or 0) / equity
    return weights


def place_order(key, seq, pair, delta_usd):
    side = "buy" if delta_usd > 0 else "sell"
    payload = {
        "client_order_id": f"mf1.{COMMIT8}.{seq}",
        "symbol": pair + VENUE,
        "asset_class": "fx",
        "side": side,
        "type": "market",
        "time_in_force": "gtc",
        "notional": f"{abs(delta_usd):.2f}",
    }
    return http_json("POST", "/v1/orders", key=key, payload=payload)


def load_state():
    try:
        with open(STATE_PATH) as fh:
            return json.load(fh)
    except Exception:
        return {"seq": 1000, "peak": 0.0, "halted": False, "last_rebalance": 0}


def save_state(state):
    with open(STATE_PATH, "w") as fh:
        json.dump(state, fh)


def cycle(key, state):
    account = http_json("GET", "/v1/account", key=key)
    equity = float(account["equity"])
    state["peak"] = max(state.get("peak", 0.0), equity)
    now = datetime.now(timezone.utc)
    flatten = now >= FLATTEN_AT or equity <= state["peak"] * (1 - STOP_DRAWDOWN)
    if flatten:
        state["halted"] = True
    targets = {p: 0.0 for p in PAIRS} if flatten else target_weights(equity >= BANK_EQUITY)
    current = current_weights(key, equity)
    placed = 0
    for pair in PAIRS:
        delta = (targets[pair] - current[pair]) * equity
        # One order may move at most 25% of equity; slice larger deltas.
        while abs(delta) >= 500:
            chunk = max(-0.24 * equity, min(0.24 * equity, delta))
            state["seq"] += 1
            place_order(key, state["seq"], pair, chunk)
            placed += 1
            delta -= chunk
            if abs(chunk) < 500:
                break
    state.update(equity=equity, placed=placed, ts=int(time.time()))
    save_state(state)
    print(f"equity={equity:.2f} placed={placed} halted={state['halted']}", flush=True)
    return state


def main():
    key = load_key()
    state = load_state()
    while True:
        try:
            state = cycle(key, state)
        except Exception as exc:  # keep supervising; log and retry next poll
            print(f"cycle_error {type(exc).__name__}", flush=True)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
