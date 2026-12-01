import streamlit as st
import pandas as pd
from datetime import datetime, date
from strategy import generate_signal
from paper_engine import PaperEngine
from market_data import INDstocksMarketData

from market_data import INDstocksMarketData

@st.cache_resource
def get_indstocks_client():
    return INDstocksMarketData(
        token=st.secrets["INDSTOCKS_TOKEN"]
    )


st.set_page_config(page_title="Index Options Paper Bot", page_icon="📈", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1rem; padding-bottom: 2rem; max-width: 1100px;}
[data-testid="stMetric"] {background: rgba(120,120,120,.08); padding: 12px; border-radius: 12px;}
.stButton button {width: 100%; min-height: 2.8rem; border-radius: 10px;}
.small-note {font-size: .85rem; opacity: .75;}
</style>
""", unsafe_allow_html=True)

if "engine" not in st.session_state:
    st.session_state.engine = PaperEngine(capital=10000)
if "signals" not in st.session_state:
    st.session_state.signals = {}

engine = st.session_state.engine

st.title("📈 Index Options Algo")
st.caption("iPhone-friendly paper trading dashboard • Alice Blue data integration not connected yet")

st.warning(
    "PAPER MODE ONLY — this app does not connect to Alice Blue, fetch live prices, "
    "or place real orders. Enter verified market/option values manually for simulation."
)

with st.sidebar:
    st.header("Bot controls")
    st.success("Paper trading is ON")
    st.subheader("INDstocks API")

try:
    client = get_indstocks_client()
    st.success("API token loaded")

    if st.button("Test INDstocks connection"):
        try:
            data = client.get_quotes(["NSE_2885"])

            quote = data.get("NSE_2885", {})

            if "live_price" in quote:
                st.success("Market data connected!")
                st.metric(
                    "Reliance live price",
                    f"₹{quote['live_price']}"
                )
            else:
                st.error("Quote response is incomplete")

        except Exception as e:
            st.error(f"API request failed: {e}")

except Exception as e:
    st.error(f"API configuration error: {e}")
    st.metric("Starting capital", "₹10,000")
    st.metric("Available paper cash", f"₹{engine.cash:,.2f}")
    st.metric("Today's realized P&L", f"₹{engine.daily_pnl:,.2f}")
    st.caption("Daily limits: 2 entries • ₹300 loss lock • 1 open position")
    if st.button("Reset paper account", type="secondary"):
        st.session_state.engine = PaperEngine(capital=10000)
        st.session_state.signals = {}
        st.rerun()

tab1, tab2, tab3 = st.tabs(["📡 Signal scanner", "🧾 Open position", "📚 Trade journal"])

with tab1:
    st.subheader("Index signal scanner")
    st.caption("Enter values from a completed 5-minute candle. Indicators are not fetched automatically.")
    index = st.selectbox("Index", ["NIFTY", "BANK NIFTY", "SENSEX"])
    c1, c2 = st.columns(2)
    with c1:
        spot = st.number_input("Index close / spot", min_value=0.0, value=24000.0, step=1.0)
        ema9 = st.number_input("EMA 9", min_value=0.0, value=24010.0, step=1.0)
        ema21 = st.number_input("EMA 21", min_value=0.0, value=23990.0, step=1.0)
    with c2:
        rsi = st.number_input("RSI (14)", min_value=0.0, max_value=100.0, value=58.0, step=0.5)
        adx = st.number_input("ADX (14)", min_value=0.0, max_value=100.0, value=24.0, step=0.5)
        st_dir = st.selectbox("Supertrend direction", ["Bullish", "Bearish"])
    direction = 1 if st_dir == "Bullish" else -1

    if st.button("Analyze completed candle", type="primary"):
        sig = generate_signal({
            "close": spot, "ema9": ema9, "ema21": ema21,
            "rsi": rsi, "adx": adx, "supertrend_direction": direction
        })
        st.session_state.signals[index] = {
            "signal": sig, "spot": spot, "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    if index in st.session_state.signals:
        result = st.session_state.signals[index]
        st.markdown(f"### {index}: `{result['signal']}`")
        st.caption(f"Last analyzed: {result['time']} • Spot: {result['spot']:.2f}")
        if result["signal"] in ("BUY_CE", "BUY_PE"):
            st.info("Signal is a candidate only. Confirm contract, liquidity, spread and risk before paper entry.")
            with st.form("paper_entry_form"):
                option_symbol = st.text_input("Option contract label", placeholder="Example: NIFTY expiry strike CE")
                premium = st.number_input("Option entry premium (₹)", min_value=0.05, value=100.0, step=0.05)
                lot_size = st.number_input("Actual exchange lot size", min_value=1, value=1, step=1)
                submitted = st.form_submit_button("Simulate paper entry")
                if submitted:
                    msg = engine.enter(
                        index=index, side=result["signal"], symbol=option_symbol.strip() or f"{index} {result['signal']}",
                        premium=float(premium), lot_size=int(lot_size)
                    )
                    if msg.startswith("ENTRY"):
                        st.success(msg)
                    else:
                        st.error(msg)
        else:
            st.info("No trade. Wait for a new completed candle.")
    else:
        st.info("No signal analyzed yet for this index.")

with tab2:
    st.subheader("Open paper position")
    pos = engine.position
    if pos:
        a, b, c = st.columns(3)
        a.metric("Contract", pos["symbol"])
        b.metric("Entry premium", f"₹{pos['entry']:.2f}")
        c.metric("Stop / target", f"₹{pos['stop']:.2f} / ₹{pos['target']:.2f}")
        st.write(f"Index: **{pos['index']}** · Side: **{pos['side']}** · Lots: **{pos['lot_size']}**")
        current = st.number_input("Current option premium (manual paper mark)", min_value=0.0, value=float(pos["entry"]), step=0.05)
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
            st.success(f"Closed. P&L ₹{outcome['pnl']:.2f}")
    else:
        st.info("No open paper position.")

with tab3:
    st.subheader("Completed paper trades")
    if engine.trades:
        df = pd.DataFrame(engine.trades)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download trade journal CSV", df.to_csv(index=False), "paper_trades.csv", "text/csv")
    else:
        st.info("Your completed trades will appear here.")
    st.caption("P&L shown here excludes brokerage, taxes, slippage and market impact.")

st.divider()
st.markdown(
    '<p class="small-note">Educational simulation only. Options can lose value rapidly. '
    'Do not use this prototype to make live trading decisions. Verify official contract specifications '
    'and broker API permissions before any future integration.</p>',
    unsafe_allow_html=True
)
