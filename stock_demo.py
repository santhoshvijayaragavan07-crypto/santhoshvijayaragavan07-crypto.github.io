"""Stock research AI - key-free demo.

A rule-based version of Santhosh's bull / bear / judge stock research app.
Prices come from Yahoo Finance through yfinance, pulled fresh on every run.
No API key, no LLM: the three "agents" are deterministic rules, and the page says so.
"""

import datetime as dt

import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Stock research AI - demo", page_icon="📈", layout="centered")

st.title("Stock research AI — demo mode")
st.caption(
    "Bull, bear and judge on one ticker. Prices from Yahoo Finance via yfinance, "
    "fetched fresh each time you run it. No API key and no LLM here: the three views "
    "are rules, not a language model. The full version runs the same structure with "
    "Gemini and Tavily search."
)

st.info(
    "This is a demo of the structure, not investment advice. Nothing here is a "
    "recommendation, and no accuracy is claimed.",
    icon="ℹ️",
)

RANGES = {
    "1 month": ("1mo", 21),
    "3 months": ("3mo", 63),
    "6 months": ("6mo", 126),
    "1 year": ("1y", 252),
    "2 years": ("2y", 504),
    "5 years": ("5y", 1260),
}

col1, col2, col3 = st.columns([2, 2, 1])
ticker = col1.text_input("Ticker", value="AAPL", help="Examples: AAPL, MSFT, RELIANCE.NS, INFY.NS")
range_label = col2.selectbox("History", list(RANGES.keys()), index=3)
refresh = col3.button("Refresh prices", help="Pull the prices again, same ticker and range")

ticker = ticker.strip().upper()
period, lookback = RANGES[range_label]

if not ticker:
    st.warning("Enter a ticker symbol.")
    st.stop()

with st.spinner(f"Fetching {range_label} of {ticker} prices from Yahoo Finance…"):
    try:
        hist = yf.Ticker(ticker).history(period=period, auto_adjust=True)
    except Exception as exc:
        st.error(f"Could not fetch prices for {ticker}: {exc}")
        st.stop()

if hist is None or hist.empty or "Close" not in hist:
    st.error(
        f"No price history came back for {ticker}. Check the symbol "
        "(for Indian listings add .NS or .BO, for example RELIANCE.NS)."
    )
    st.stop()

close = hist["Close"].dropna()
if len(close) < 10:
    st.error("Not enough history for this ticker to run the rules on this range.")
    st.stop()

last = float(close.iloc[-1])
prev = float(close.iloc[-2])
last_day = close.index[-1]
try:
    last_day_text = last_day.strftime("%d %b %Y")
except Exception:
    last_day_text = str(last_day)

st.markdown(
    f"**Prices as of {last_day_text}** (last close in the data) · "
    f"{len(close)} trading days · pulled {dt.datetime.now().strftime('%d %b %Y, %H:%M')}"
)

# ---------- indicators, all on the chosen range ----------
window = min(len(close), lookback)
scoped = close.tail(window)

sma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else float(close.mean())
sma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None

delta = close.diff()
gain = delta.clip(lower=0).rolling(14).mean().iloc[-1]
loss = (-delta.clip(upper=0)).rolling(14).mean().iloc[-1]
rsi = 100.0 if (loss == 0 or loss != loss) else float(100 - (100 / (1 + gain / loss)))

hi_r, lo_r = float(scoped.max()), float(scoped.min())
pos_r = 0.0 if hi_r == lo_r else (last - lo_r) / (hi_r - lo_r) * 100

first_r = float(scoped.iloc[0])
ret_r = (last / first_r - 1) * 100 if first_r else 0.0

vol_note = None
if "Volume" in hist:
    vol = hist["Volume"].dropna()
    if vol.shape[0] > 20:
        recent = float(vol.tail(10).mean())
        base = float(vol.mean())
        if base > 0:
            vol_note = recent / base

# ---------- headline numbers ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Last close", f"{last:,.2f}", f"{(last / prev - 1) * 100:+.2f}%")
c2.metric(f"Return over {range_label}", f"{ret_r:+.1f}%")
c3.metric("RSI (14)", f"{rsi:.0f}")
c4.metric(f"Range {lo_r:,.0f} – {hi_r:,.0f}", f"{pos_r:.0f}% up the range")

st.line_chart(close.rename("Close"))

# ---------- bull agent ----------
bull = []
if last > sma20:
    bull.append(f"Price ({last:,.2f}) is above its 20-day average ({sma20:,.2f}), so the short trend is up.")
if sma50 and sma20 > sma50:
    bull.append("The 20-day average sits above the 50-day average: the medium trend agrees with the short one.")
if ret_r > 0:
    bull.append(f"The stock is up {ret_r:+.1f}% over the chosen {range_label}.")
if pos_r > 70:
    bull.append(f"It sits in the top of its {range_label} range ({pos_r:.0f}% up from the low).")
if rsi < 35:
    bull.append(f"RSI is {rsi:.0f}, which is oversold territory, so a pullback may be stretched.")
if vol_note and vol_note > 1.2:
    bull.append(f"Recent volume is {vol_note:.1f}x the average for this range, which suggests real interest behind the move.")

# ---------- bear agent ----------
bear = []
if last < sma20:
    bear.append(f"Price ({last:,.2f}) is below its 20-day average ({sma20:,.2f}), so the short trend is down.")
if sma50 and sma20 < sma50:
    bear.append("The 20-day average is below the 50-day average: the medium trend is weaker than the short one.")
if ret_r < 0:
    bear.append(f"The stock is down {ret_r:+.1f}% over the chosen {range_label}.")
if pos_r < 30:
    bear.append(f"It sits near the bottom of its {range_label} range ({pos_r:.0f}% up from the low).")
if rsi > 70:
    bear.append(f"RSI is {rsi:.0f}, which is overbought, so a pause or pullback would not be unusual.")
if vol_note and vol_note > 1.4 and ret_r < 0:
    bear.append("Heavy recent volume on a falling price can mean holders are selling out.")

bull_n = len(bull)
bear_n = len(bear)
if not bull:
    bull = ["No bullish rule fires on this data. That is the honest reading, not a gap in the list."]
if not bear:
    bear = ["No bearish rule fires on this data. That is the honest reading, not a gap in the list."]

st.subheader(f"The debate ({range_label})")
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
score = bull_n - bear_n
if score >= 2:
    verdict, tone = "The rules lean bullish on this data.", "🟢"
elif score <= -2:
    verdict, tone = "The rules lean bearish on this data.", "🔴"
else:
    verdict, tone = "The rules are mixed: no clear lean either way.", "🟡"

st.subheader("The judge")
st.markdown(f"### {tone} {verdict}")
st.caption(
    f"Bull signals: {bull_n} · Bear signals: {bear_n} · "
    "Verdict is a simple count of fired rules, nothing more. "
    "Every number above is recomputed on the range you picked."
)
st.caption(
    "Demo mode: prices from Yahoo Finance through yfinance, indicators computed in the app, "
    "no API key used anywhere. The full version of this project replaces the rules with a "
    "Gemini bull agent, a Gemini bear agent and a Gemini judge, with Tavily search for news. "
    "Nothing here is investment advice."
)
st.caption(f"Ticker {ticker} · range {range_label} · prices as of {last_day_text}")
