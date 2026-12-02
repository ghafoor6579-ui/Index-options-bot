from datetime import date, datetime

class PaperEngine:
    def __init__(self, capital=10000):
        self.starting_capital = float(capital)
        self.cash = float(capital)
        self.daily_pnl = 0.0
        self.daily_date = date.today()
        self.trade_count = 0
        self.position = None
        self.trades = []
        self.max_trades = 2
        self.max_daily_loss = 300.0
        self.max_risk_per_trade = 100.0
        self.stop_pct = 0.20
        self.target_pct = 0.30

    def _roll_day(self):
        if self.daily_date != date.today():
            self.daily_date = date.today()
            self.daily_pnl = 0.0
            self.trade_count = 0

    def enter(self, index, side, symbol, premium, lot_size):
        self._roll_day()
        if self.position is not None:
            return "Rejected: one position is already open."
        if self.daily_pnl <= -self.max_daily_loss:
            return "Rejected: daily loss limit reached."
        if self.trade_count >= self.max_trades:
            return "Rejected: daily trade limit reached."
        if side not in ("BUY_CE", "BUY_PE"):
            return "Rejected: invalid side."
        if premium <= 0 or lot_size <= 0:
            return "Rejected: premium and lot size must be positive."

        cost = premium * lot_size
        stop = premium * (1 - self.stop_pct)
        risk = (premium - stop) * lot_size
        if cost > self.cash:
            return f"Rejected: lot cost ₹{cost:.2f} exceeds available paper cash ₹{self.cash:.2f}."
        if risk > self.max_risk_per_trade:
            return f"Rejected: estimated stop loss ₹{risk:.2f} exceeds ₹{self.max_risk_per_trade:.2f} risk cap."

        self.position = {
            "index": index, "side": side, "symbol": symbol,
            "entry": float(premium), "lot_size": int(lot_size),
            "stop": float(stop), "target": float(premium * (1 + self.target_pct)),
            "opened_at": datetime.now().isoformat(timespec="seconds"),
            "cost": float(cost)
        }
        self.cash -= cost
        self.trade_count += 1
        return f"ENTRY simulated: {symbol} | quantity {lot_size} | cost ₹{cost:.2f}"

    def check_exit(self, current_price):
        if not self.position:
            return None
        if current_price <= self.position["stop"]:
            return self.close(current_price, "STOP_LOSS")
        if current_price >= self.position["target"]:
            return self.close(current_price, "TARGET")
        return None

    def close(self, exit_price, reason="MANUAL"):
        if not self.position:
            return None
        p = self.position
        exit_value = float(exit_price) * p["lot_size"]
        pnl = (float(exit_price) - p["entry"]) * p["lot_size"]
        self.cash += exit_value
        self.daily_pnl += pnl
        record = {
            "closed_at": datetime.now().isoformat(timespec="seconds"),
            "index": p["index"], "side": p["side"], "symbol": p["symbol"],
            "entry": p["entry"], "exit": float(exit_price),
            "quantity": p["lot_size"], "reason": reason, "pnl": round(pnl, 2)
        }
        self.trades.append(record)
        self.position = None
        return {"reason": reason, "pnl": round(pnl, 2)}
