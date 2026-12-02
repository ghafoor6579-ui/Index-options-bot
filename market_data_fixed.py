import os
from io import StringIO
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import requests


class INDstocksMarketData:
    BASE_URL = "https://api.indstocks.com"
    IST = ZoneInfo("Asia/Kolkata")

    # Names are resolved from INDstocks' live index instrument master.
    INDEX_ALIASES = {
        "NIFTY": {"NIFTY 50", "NIFTY"},
        "BANK NIFTY": {"NIFTY BANK", "BANK NIFTY", "NIFTY BANK INDEX"},
        "SENSEX": {"SENSEX", "BSE SENSEX"},
    }

    def __init__(self, token=None):
        self.token = (token or os.getenv("INDSTOCKS_TOKEN") or "").strip()
        if not self.token:
            raise ValueError(
                "INDstocks API token missing. Add a fresh access token to "
                "Streamlit Secrets as INDSTOCKS_TOKEN."
            )

        # INDstocks expects the raw access token (no 'Bearer ' prefix).
        self.headers = {"Authorization": self.token}
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.last_historical_debug = {}

    def _get(self, path, params=None):
        response = self.session.get(
            f"{self.BASE_URL}{path}",
            params=params,
            timeout=20,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            # INDstocks includes useful diagnostic JSON in many 4xx responses.
            # Surface that message without ever printing the Authorization token.
            try:
                detail = response.json()
            except ValueError:
                detail = response.text[:1000]
            raise RuntimeError(
                f"INDstocks API returned HTTP {response.status_code} for {path}. "
                f"Response: {detail}"
            ) from exc
        return response

    def get_quotes(self, scrip_codes):
        if not scrip_codes:
            raise ValueError("No instrument codes provided")

        response = self._get(
            "/market/quotes/full",
            params={"scrip-codes": ",".join(scrip_codes)},
        )
        result = response.json()

        if result.get("status") != "success":
            raise RuntimeError(f"Market quote request failed: {result}")

        return result.get("data", {})

    def get_index_instruments(self):
        """Download the index master and map supported names to exchange scrip codes."""
        response = self._get("/market/instruments", params={"source": "index"})
        frame = pd.read_csv(StringIO(response.text), dtype=str)

        required = {"EXCH", "SEGMENT", "SECURITY_ID"}
        if not required.issubset(set(frame.columns)):
            raise RuntimeError(
                "Unexpected index master CSV format. Expected EXCH, SEGMENT, SECURITY_ID."
            )

        mapped = {}
        for _, row in frame.iterrows():
            exchange = str(row["EXCH"]).strip().upper()
            index_name = str(row["SEGMENT"]).strip().upper()
            security_id = str(row["SECURITY_ID"]).strip()

            if exchange not in {"NSE", "BSE"} or not security_id.isdigit():
                continue

            for app_name, aliases in self.INDEX_ALIASES.items():
                if index_name in aliases:
                    mapped[app_name] = f"{exchange}_{security_id}"

        return mapped

    def get_historical_candles(self, scrip_codes, interval="5minute", lookback_days=7):
        """
        Fetch OHLCV candles. API request times are epoch milliseconds;
        returned candle ts values are epoch seconds.
        """
        if not scrip_codes:
            raise ValueError("No instrument codes provided")
        if len(scrip_codes) > 5:
            raise ValueError("Historical endpoint accepts at most five scrip codes per request")
        if interval != "5minute":
            raise ValueError("This scanner currently supports only 5minute candles")
        if not 1 <= int(lookback_days) <= 7:
            raise ValueError("Historical intraday lookback must be between 1 and 7 days")

        now = datetime.now(self.IST)
        start = now - timedelta(days=int(lookback_days))
        params = {
            "scrip-codes": ",".join(scrip_codes),
            "start_time": int(start.timestamp() * 1000),
            "end_time": int(now.timestamp() * 1000),
        }

        response = self._get(f"/market/historical/{interval}", params=params)
        result = response.json()

        data = result.get("data") or {}

        self.last_historical_debug = {
            "success": result.get("success"),
            "message": result.get("message"),
            "returned_codes": list(data.keys()),
            "requested_codes": list(scrip_codes),
        }

        if result.get("success") is not True:
            raise RuntimeError(f"Historical candle request failed: {result}")

        output = {}
        data = result.get("data") or {}
        for code in scrip_codes:
            instrument_data = data.get(code) or {}
            candles = instrument_data.get("candles") or []
            if not candles:
                continue

            frame = pd.DataFrame(candles)
            required = {"ts", "o", "h", "l", "c", "v"}
            if not required.issubset(frame.columns):
                raise RuntimeError(f"Unexpected candle fields for {code}")

            frame = frame.rename(
                columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"}
            )
            frame["candle_open_time"] = pd.to_datetime(
                pd.to_numeric(frame["ts"], errors="coerce"),
                unit="s",
                utc=True,
            ).dt.tz_convert(self.IST)
            frame["candle_close_time"] = frame["candle_open_time"] + pd.Timedelta(minutes=5)

            for column in ["open", "high", "low", "close", "volume"]:
                frame[column] = pd.to_numeric(frame[column], errors="coerce")

            frame = (
                frame.dropna(subset=["candle_open_time", "open", "high", "low", "close"])
                .sort_values("candle_open_time")
                .drop_duplicates(subset=["candle_open_time"], keep="last")
                .reset_index(drop=True)
            )
            output[code] = frame

        return output
