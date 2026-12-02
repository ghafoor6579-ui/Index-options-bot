import streamlit as st
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

from strategy import add_indicators, generate_signal
from paper_engine import PaperEngine
from market_data import INDstocksMarketData

IST = ZoneInfo("Asia/Kolkata")
INDEX_NAMES = ["NIFTY", "BANK NIFTY", "SENSEX"]

st.set_page_config(
    page_title="Index Options Paper Bot",
    page_icon="📈",
    layout="wide",
)

st.markdown("""
<style>
.block-container {padding-top: 1rem; padding-bottom: 2rem; max-width: 1100px;}
[data-testid="stMetric"] {background: rgba(120,120,120,.08); padding: 12px; border-radius: 12px;}
.stButton button {width: 100%; min-height: 2.8rem; border-radius: 10px;}
.small-note {font-size: .85rem; opacity: .75;}
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_indstocks_client(token):
    # Passing the token as a cache key ensures a newly rotated token
    # creates a fresh client instead of reusing an old cached client.
    return INDstocksMarketData(token=token)


def get_api_token():
    try:
        token = str(st.secrets["INDSTOCKS_TOKEN"]).strip()
    except Exception as exc:
        raise RuntimeError(
            "INDSTOCKS_TOKEN is missing from Streamlit Secrets. "
            "Add it under Settings > Secrets, then reboot the app."
        ) from exc
    if not token:
        raise RuntimeError(
            "INDSTOCKS_TOKEN is empty in Streamlit Secrets. "
            "Paste the raw access token without quotes or 'Bearer '."
        )
    return token


if "engine" not in st.session_state:
    st.session_state.engine = PaperEngine(capital=10000)
if "signals" not in st.session_state:
    st.session_state.signals = {}

engine = st.session_state.engine
st.title("📈 Index Options Algo")
st.caption("INDstocks market data • Automatic 5-minute index signals • Paper trading only")

st.warning(
    "PAPER MODE ONLY — this app reads market data and generates educational signals. "
    "It does not place broker orders. Option contract selection and option premium entry "
    "remain manual in the paper simulator."
)

with st.sidebar:
    st.header("Bot controls")
    st.success("Paper trading is ON")
    st.subheader("INDstocks API")
    st.caption("Token is read securely from Streamlit Secrets.")
    if st.button("Test INDstocks connection", key="test_api"):
        try:
            api = get_indstocks_client(get_api_token())
            index_map = api.get_index_instruments()
            if not index_map:
                st.error("Index instrument master returned no supported indices.")
            else:
                st.success("API authenticated; index master downloaded.")
                st.write("Mapped indices:", ", ".join(index_map.keys()))
                codes = [index_map[n] for n in INDEX_NAMES if n in index_map]
                quotes = api.get_quotes(codes)
                st.write("Quote response received for:", ", ".join(quotes.keys()))
        except Exception as exc:
            st.error(f"Connection test failed: {exc}")

    st.divider()
    st.subheader("Paper account")
    st.metric("Starting capital", f"₹{engine.starting_capital:,.2f}")
    st.metric("Available paper cash", f"₹{engine.cash:,.2f}")
    st.metric("Today's realized P&L", f"₹{engine.daily_pnl:,.2f}")
    st.caption("Risk controls: 2 entries/day • ₹300 daily loss lock • 1 open position")
    if st.button("Reset paper account", type="secondary", key="reset_account"):
        st.session_state.engine = PaperEngine(capital=10000)
        st.session_state.signals = {}
        st.rerun()

tab1, tab2, tab3 = st.tabs(
    ["📡 Live signal scanner", "🧾 Open position", "📚 Trade journal"]
)

with tab1:
    st.subheader("Automatic index signal scanner")
    st.caption(
        "Refreshes every 60 seconds. Signals are calculated only from completed 5-minute candles. "
        "The API candle timestamps are converted to India Standard Time."
    )

    @st.fragment(run_every="60s")
    def live_scanner():
        try:
            api = get_indstocks_client(get_api_token())
            index_map = api.get_index_instruments()
            selected = {name: index_map[name] for name in INDEX_NAMES if name in index_map}

            if not selected:
                st.error(
                    "Could not map NIFTY, BANK NIFTY or SENSEX from the INDstocks index master. "
                    "Check the downloaded index master and API access."
                )
                return

            codes = list(selected.values())
            candles_by_code = api.get_historical_candles(codes, interval="5minute", lookback_days=7)
            

    
            try:
                quotes = api.get_quotes(codes)
            except Exception:
                quotes = {}

            for index_name, code in selected.items():
                st.markdown(f"### {index_name}")
                raw_candles = candles_by_code.get(code)

                if raw_candles is None or raw_candles.empty:
                    st.warning(f"No 5-minute candles returned for {index_name} ({code}).")
                    continue

                # The API's ts is the candle OPEN time. Exclude the still-forming candle.
                now_ist = datetime.now(IST)
                completed = raw_candles[
                    raw_candles["candle_close_time"] <= pd.Timestamp(now_ist)
                ].copy()

                if len(completed) < 35:
                    st.warning(
                        f"Not enough completed candles for {index_name}: "
                        f"{len(completed)} received. Need at least 35 to warm up indicators."
                    )
                    continue

                enriched = add_indicators(completed)
                latest = enriched.iloc[-1]
                quote = quotes.get(code, {})
                live_spot = quote.get("live_price")
                candle_spot = float(latest["close"])
                display_spot = float(live_spot) if live_spot is not None else candle_spot

                candle_time = pd.Timestamp(latest["candle_close_time"])
                candle_key = candle_time.isoformat()
                previous = st.session_state.signals.get(index_name, {})

                # Do not repeatedly create a new signal for the same 5-minute candle.
                if previous.get("candle_time") != candle_key:
                    signal = generate_signal({
                        "close": float(latest["close"]),
                        "ema9": float(latest["ema9"]),
                        "ema21": float(latest["ema21"]),
                        "rsi": float(latest["rsi"]),
                        "adx": float(latest["adx"]),
                        "supertrend_direction": int(latest["supertrend_direction"]),
                    })
                    st.session_state.signals[index_name] = {
                        "signal": signal,
                        "spot": display_spot,
                        "candle_close": candle_spot,
                        "candle_time": candle_key,
                        "analyzed_at": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S %Z"),
                        "ema9": float(latest["ema9"]),
                        "ema21": float(latest["ema21"]),
                        "rsi": float(latest["rsi"]),
                        "adx": float(latest["adx"]),
                        "supertrend_direction": int(latest["supertrend_direction"]),
                    }
                result = st.session_state.signals[index_name]

                a, b, c = st.columns(3)
                a.metric("Live spot / latest quote", f"₹{display_spot:,.2f}")
                b.metric("5-minute candle close", f"₹{candle_spot:,.2f}")
                b.caption(f"Candle completed: {candle_time.strftime('%d %b %Y, %H:%M IST')}")
                c.metric("Signal", result["signal"])

                d, e, f, g = st.columns(4)
                d.metric("EMA 9", f"{result['ema9']:.2f}")
                e.metric("EMA 21", f"{result['ema21']:.2f}")
                f.metric("RSI 14", f"{result['rsi']:.2f}")
                g.metric("ADX 14", f"{result['adx']:.2f}")

                if result["signal"] in ("BUY_CE", "BUY_PE"):
                    st.success(
                        f"{result['signal']} candidate — verify the actual option contract, "
                        "expiry, lot size, liquidity and bid/ask spread before paper entry."
                    )
                    with st.form(f"paper_entry_{index_name.replace(' ', '_')}"):
                        option_symbol = st.text_input(
                            "Option contract label",
                            placeholder="Enter actual expiry, strike and CE/PE",
                            key=f"symbol_{index_name}",
                        )
                        premium = st.number_input(
                            "Option entry premium (₹)",
                            min_value=0.05,
                            value=100.0,
                            step=0.05,
                            key=f"premium_{index_name}",
                        )
                        lot_size = st.number_input(
                            "Quantity (units; use actual lot quantity)",
                            min_value=1,
                            value=1,
                            step=1,
                            key=f"qty_{index_name}",
                        )
                        submitted = st.form_submit_button("Simulate paper entry")
                        if submitted:
                            msg = engine.enter(
                                index=index_name,
                                side=result["signal"],
                                symbol=option_symbol.strip() or f"{index_name} {result['signal']}",
                                premium=float(premium),
                                lot_size=int(lot_size),
                            )
                            if msg.startswith("ENTRY"):
                                st.success(msg)
                            else:
                                st.error(msg)
                else:
                    st.info("NO TRADE — wait for the next completed 5-minute candle.")

                st.caption(
                    f"Last analyzed: {result['analyzed_at']} • "
                    f"Supertrend: {'Bullish' if result['supertrend_direction'] == 1 else 'Bearish'}"
                )
                st.divider()

        except Exception as exc:
            st.error(f"Live scanner error: {exc}")
            st.caption(
                "Check the INDstocks token, index master access and API response. "
                "No signal is generated when market data is missing or invalid."
            )

    live_scanner()

with tab2:
    st.subheader("Open paper position")
    pos = engine.position
    if pos:
        a, b, c = st.columns(3)
        a.metric("Contract", pos["symbol"])
        b.metric("Entry premium", f"₹{pos['entry']:.2f}")
        c.metric("Stop / target", f"₹{pos['stop']:.2f} / ₹{pos['target']:.2f}")
        st.write(f"Index: **{pos['index']}** · Side: **{pos['side']}** · Quantity: **{pos['lot_size']}**")
        current = st.number_input(
            "Current option premium (manual paper mark)",
            min_value=0.0,
            value=float(pos["entry"]),
            step=0.05,
        )
        unrealized = (current - pos["entry"]) * pos["lot_size"]
        st.metric("Estimated unrealized P&L", f"₹{unrealized:,.2f}")
        if current <= pos["stop"]:
            st.error("Stop-loss level reached. Close the simulated position.")
        elif current >= pos["target"]:
            st.success("Target level reached. Close the simulated position.")
        if st.button("Update price and check exit", type="primary"):
            outcome = engine.check_exit(current)
            if outcome:
                st.success(f"Position closed: {outcome['reason']} | P&L ₹{outcome['pnl']:.2f}")
            else:
                st.info("Position remains open.")
        if st.button("Close paper position at entered price"):
            outcome = engine.close(current, "MANUAL")
            if outcome:
                st.success(f"Closed. P&L ₹{outcome['pnl']:.2f}")
    else:
        st.info("No open paper position.")

with tab3:
    st.subheader("Completed paper trades")
    if engine.trades:
        df = pd.DataFrame(engine.trades)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button(
            "Download trade journal CSV",
            df.to_csv(index=False),
            "paper_trades.csv",
            "text/csv",
        )
    else:
        st.info("Your completed trades will appear here.")
    st.caption("P&L excludes brokerage, taxes, slippage and market impact.")

st.divider()
st.markdown(
    '<p class="small-note">Educational paper simulation only. This app does not select '
    'an option contract automatically and does not place live orders. Options can lose '
    'value rapidly. Validate data, signals, contract specifications and risk controls '
    'before relying on any strategy.</p>',
    unsafe_allow_html=True,
)
