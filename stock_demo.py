"""Stock research AI - key-free demo.

A rule-based version of Santhosh's bull / bear / judge stock research app.
Prices come from Yahoo Finance through yfinance. No API key, no LLM: the three
"agents" are deterministic rules, and the page says so.
"""

import datetime as dt

import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Stock research AI - demo", page_icon="📈", layout="centered")

st.title("Stock research AI — demo mode")
st.caption(
    "Bull, bear and judge on one ticker. Prices from Yahoo Finance via yfinance. "
    "No API key and no LLM here: the three views are rules, not a language model. "
    "The full version runs the same structure with Gemini and Tavily search."
)

st.info(
    "This is a demo of the structure, not investment advice. Nothing here is a "
    "recommendation, and no accuracy is claimed.",
    icon="ℹ️",
)

with st.form("pick"):
    col1, col2 = st.columns([2, 1])
    ticker = col1.text_input("Ticker", value="AAPL", help="Examples: AAPL, MSFT, RELIANCE.NS, INFY.NS")
    period = col2.selectbox("History", ["6mo", "1y", "2y"], index=1)
    go = st.form_submit_button("Run the analysis")

if go:
    ticker = ticker.strip().upper()
    if not ticker:
        st.warning("Enter a ticker symbol.")
        st.stop()

    with st.spinner("Fetching prices from Yahoo Finance…"):
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period=period, auto_adjust=True)
        except Exception as exc:  # network, rate limit, bad symbol
            st.error(f"Could not fetch prices for {ticker}: {exc}")
            st.stop()

    if hist is None or hist.empty or "Close" not in hist:
        st.error(
            f"No price history came back for {ticker}. Check the symbol "
            "(for Indian listings add .NS or .BO, for example RELIANCE.NS)."
        )
        st.stop()

    close = hist["Close"].dropna()
    if len(close) < 30:
        st.error("Not enough history for this ticker to run the rules.")
        st.stop()

    last = float(close.iloc[-1])
    prev = float(close.iloc[-2])

    # ---------- indicators ----------
    sma20 = float(close.rolling(20).mean().iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean().iloc[-1]
    loss = (-delta.clip(upper=0)).rolling(14).mean().iloc[-1]
    rsi = 100.0 if loss == 0 else float(100 - (100 / (1 + gain / loss)))

    window = close.tail(min(len(close), 252))
    hi52, lo52 = float(window.max()), float(window.min())
    pos52 = 0.0 if hi52 == lo52 else (last - lo52) / (hi52 - lo52) * 100

    ret_3m = None
    if len(close) > 63:
        ret_3m = (last / float(close.iloc[-64]) - 1) * 100

    vol_note = None
    if "Volume" in hist and hist["Volume"].dropna().shape[0] > 30:
        vol = hist["Volume"].dropna()
        recent = float(vol.tail(10).mean())
        base = float(vol.tail(60).mean())
        if base > 0:
            vol_note = recent / base

    # ---------- headline numbers ----------
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Last close", f"{last:,.2f}", f"{(last / prev - 1) * 100:+.2f}%")
    c2.metric("20-day average", f"{sma20:,.2f}", f"{(last / sma20 - 1) * 100:+.1f}% vs price")
    c3.metric("RSI (14)", f"{rsi:.0f}")
    c4.metric("52-week range", f"{lo52:,.0f} – {hi52:,.0f}", f"{pos52:.0f}% up the range")

    st.line_chart(close.rename("Close"))

    # ---------- bull agent ----------
    bull = []
    if last > sma20:
        bull.append(f"Price ({last:,.2f}) is above its 20-day average ({sma20:,.2f}), so the short trend is up.")
    if sma50 and sma20 > sma50:
        bull.append("The 20-day average sits above the 50-day average: the medium trend agrees with the short one.")
    if ret_3m is not None and ret_3m > 0:
        bull.append(f"The stock is up {ret_3m:+.1f}% over the last three months.")
    if pos52 > 70:
        bull.append(f"It is trading in the top of its 52-week range ({pos52:.0f}% up from the low).")
    if rsi < 35:
        bull.append(f"RSI is {rsi:.0f}, which is oversold territory, so the pullback may be stretched.")
    if vol_note and vol_note > 1.2:
        bull.append(f"Recent volume is {vol_note:.1f}x its two-month average, which suggests real interest behind the move.")

    # ---------- bear agent ----------
    bear = []
    if last < sma20:
        bear.append(f"Price ({last:,.2f}) is below its 20-day average ({sma20:,.2f}), so the short trend is down.")
    if sma50 and sma20 < sma50:
        bear.append("The 20-day average is below the 50-day average: the medium trend is weaker than the short one.")
    if ret_3m is not None and ret_3m < 0:
        bear.append(f"The stock is down {ret_3m:+.1f}% over the last three months.")
    if pos52 < 30:
        bear.append(f"It is trading near the bottom of its 52-week range ({pos52:.0f}% up from the low).")
    if rsi > 70:
        bear.append(f"RSI is {rsi:.0f}, which is overbought, so a pause or pullback would not be unusual.")
    if vol_note and vol_note > 1.4 and ret_3m is not None and ret_3m < 0:
        bear.append("Heavy recent volume on a falling price can mean holders are selling out.")

    if not bull:
        bull = ["No bullish rule fires on this data. That is the honest reading, not a gap in the list."]
    if not bear:
        bear = ["No bearish rule fires on this data. That is the honest reading, not a gap in the list."]

    st.subheader("The debate")
    left, right = st.columns(2)
    with left:
        st.markdown("**Bull case**")
        for line in bull:
            st.markdown(f"- {line}")
    with right:
        st.markdown("**Bear case**")
        for line in bear:
            st.markdown(f"- {line}")

    # ---------- judge ----------
    score = len([b for b in bull if not b.startswith("No bullish")]) - len(
        [b for b in bear if not b.startswith("No bearish")]
    )
    if score >= 2:
        verdict, tone = "The rules lean bullish on this data.", "🟢"
    elif score <= -2:
        verdict, tone = "The rules lean bearish on this data.", "🔴"
    else:
        verdict, tone = "The rules are mixed: no clear lean either way.", "🟡"

    st.subheader("The judge")
    st.markdown(f"### {tone} {verdict}")
    st.caption(
        f"Bull signals: {len([b for b in bull if not b.startswith('No bullish')])} · "
        f"Bear signals: {len([b for b in bear if not b.startswith('No bearish')])} · "
        "Verdict is a simple count of fired rules, nothing more."
    )
    st.caption(
        "Demo mode: prices from Yahoo Finance through yfinance, indicators computed in the app, "
        "no API key used anywhere. The full version of this project replaces the rules with a "
        "Gemini bull agent, a Gemini bear agent and a Gemini judge, with Tavily search for news. "
        "Nothing here is investment advice."
    )
    st.caption(f"Data as of {dt.datetime.now().strftime('%d %b %Y, %H:%M')} · ticker {ticker}")
else:
    st.caption("Pick a ticker and press Run the analysis. The first run pulls live prices, so give it a few seconds.")
