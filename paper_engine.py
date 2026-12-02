from datetime import datetime
from math import isfinite
from zoneinfo import ZoneInfo


class PaperEngine:
    """In-memory paper-trading ledger. It never sends broker orders."""

    IST = ZoneInfo("Asia/Kolkata")

    def __init__(self, capital=10000):
        capital = float(capital)
        if not isfinite(capital) or capital <= 0:
            raise ValueError("Starting capital must be a positive finite amount.")

        self.starting_capital = capital
        self.cash = capital
        self.daily_pnl = 0.0
        self.daily_date = datetime.now(self.IST).date()
        self.trade_count = 0
        self.position = None
        self.trades = []

        # Paper risk limits; adjust only after validating the intended lot size.
        self.max_trades = 2
        self.max_daily_loss = 300.0
        self.max_risk_per_trade = 100.0
        self.stop_pct = 0.20
        self.target_pct = 0.30

    def _roll_day(self):
        today_ist = datetime.now(self.IST).date()
        if self.daily_date != today_ist:
            self.daily_date = today_ist
            self.daily_pnl = 0.0
            self.trade_count = 0

    @staticmethod
    def _valid_positive_number(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        return number if isfinite(number) and number > 0 else None

    def enter(self, index, side, symbol, premium, lot_size):
        self._roll_day()

        premium_value = self._valid_positive_number(premium)
        quantity_value = self._valid_positive_number(lot_size)

        if self.position is not None:
            return "Rejected: one position is already open."
        if self.daily_pnl <= -self.max_daily_loss:
            return "Rejected: daily loss limit reached."
        if self.trade_count >= self.max_trades:
            return "Rejected: daily trade limit reached."
        if side not in ("BUY_CE", "BUY_PE"):
            return "Rejected: invalid side."
        if premium_value is None or quantity_value is None:
            return "Rejected: premium and quantity must be positive numbers."
        if not float(quantity_value).is_integer():
            return "Rejected: quantity must be a whole number."
        if not str(symbol).strip():
            return "Rejected: enter the option contract label."

        quantity = int(quantity_value)
        cost = premium_value * quantity
        stop = premium_value * (1 - self.stop_pct)
        risk = (premium_value - stop) * quantity

        if cost > self.cash:
            return (
                f"Rejected: lot cost ₹{cost:.2f} exceeds available "
                f"paper cash ₹{self.cash:.2f}."
            )
        if risk > self.max_risk_per_trade:
            return (
                f"Rejected: estimated stop loss ₹{risk:.2f} exceeds "
                f"₹{self.max_risk_per_trade:.2f} risk cap. "
                "Check the actual contract quantity or revise the paper risk limit."
            )

        self.position = {
            "index": str(index),
            "side": side,
            "symbol": str(symbol).strip(),
            "entry": premium_value,
            "lot_size": quantity,
            "stop": stop,
            "target": premium_value * (1 + self.target_pct),
            "opened_at": datetime.now(self.IST).isoformat(timespec="seconds"),
            "cost": cost,
        }
        self.cash -= cost
        self.trade_count += 1
        return (
            f"ENTRY simulated: {self.position['symbol']} | quantity {quantity} "
            f"| cost ₹{cost:.2f}"
        )

    def check_exit(self, current_price):
        if not self.position:
            return None

        price = self._valid_positive_number(current_price)
        if price is None:
            return None

        if price <= self.position["stop"]:
            return self.close(price, "STOP_LOSS")
        if price >= self.position["target"]:
            return self.close(price, "TARGET")
        return None

    def close(self, exit_price, reason="MANUAL"):
        if not self.position:
            return None

        price = self._valid_positive_number(exit_price)
        if price is None:
            raise ValueError("Exit premium must be a positive finite number.")

        position = self.position
        exit_value = price * position["lot_size"]
        pnl = (price - position["entry"]) * position["lot_size"]
        self.cash += exit_value
        self.daily_pnl += pnl

        record = {
            "closed_at": datetime.now(self.IST).isoformat(timespec="seconds"),
            "index": position["index"],
            "side": position["side"],
            "symbol": position["symbol"],
            "entry": position["entry"],
            "exit": price,
            "quantity": position["lot_size"],
            "reason": str(reason),
            "pnl": round(pnl, 2),
        }
        self.trades.append(record)
        self.position = None
        return {"reason": str(reason), "pnl": round(pnl, 2)}
