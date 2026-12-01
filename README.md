# Index Options iPhone Paper Bot

A mobile-friendly Streamlit prototype for paper-only NIFTY, BANK NIFTY and SENSEX option-buying strategy experiments.

## Current capabilities
- Manual completed-candle indicator input and CE/PE signal evaluation
- Paper-only option entry and exit simulation
- ₹10,000 starting paper balance
- ₹100 maximum planned stop-risk per entry
- ₹300 daily realized-loss lock
- Maximum 2 entries per day and one open position
- CSV trade journal export

## Important limitations
This prototype is NOT connected to Alice Blue. It does not fetch live market data, resolve option contracts, calculate indicators from exchange candles, or place broker orders. Option premium and lot size are entered manually. P&L excludes charges, slippage and market impact. It is not a validated profitable strategy.

## Run locally
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy free with Streamlit Community Cloud
1. Create a GitHub account and a new private repository.
2. Upload all project files (do not upload API secrets).
3. Sign in to Streamlit Community Cloud and connect the repository.
4. Deploy `app.py`.
5. Open the app URL in Safari on iPhone.
6. In Safari, use Share -> Add to Home Screen.

Free Community Cloud apps can sleep after inactivity. Do not rely on this free service for unattended continuous market monitoring.

## Alice Blue integration — later phase
1. Request API access/activation from Alice Blue.
2. Create an API application and obtain credentials through the official Alice Blue portal.
3. Review the current official API documentation and confirm the supported login/session, instrument-master, historical-data and WebSocket interfaces.
4. Store credentials only in the hosting provider's encrypted secrets manager.
5. Add a read-only market-data adapter first; verify timestamps, exchange tokens, lot sizes, expiry and option symbols.
6. Run a separate paper execution engine against live quotes for several weeks.
7. Keep live order endpoints disabled unless separately reviewed, tested and explicitly enabled.

Never paste passwords, OTPs, API secrets, session IDs or TOTP seeds into chat or commit them to GitHub.
