"""Start: streamlit run app.py   (pip install streamlit yfinance)"""
import random

import streamlit as st
import yfinance as yf

POSITIV = ["beats", "record", "upgrade", "surge", "growth", "raises"]
NEGATIV = ["misses", "lawsuit", "downgrade", "plunge", "recall", "warning"]


@st.cache_data(ttl=600)
def kurse(symbol):
    return yf.Ticker(symbol).history(period="2y").dropna(subset=["Close"])


def abgeschlossen(d):
    if d.empty:
        return d
    return d[d.index.date < d.index[-1].now(d.index.tz).date()]


st.title("Signalpult")
st.caption("Keine Anlageberatung. Daten von Yahoo Finance, eventuell verzögert.")
symbol = st.text_input("Symbol (z. B. AAPL, SAP.DE, BTC-EUR)", "AAPL").strip().upper()
chart, scan, news, sim = st.tabs(["Chart", "Scanner", "News", "Simulation"])

try:
    daten = kurse(symbol)
except Exception as e:
    st.error(f"Abruf fehlgeschlagen: {e}")
    st.stop()
if len(daten) < 101:
    st.error("Zu wenig Daten. Bitte Symbol prüfen.")
    st.stop()
c = daten["Close"]

with chart:
    st.metric("Letzter Kurs", f"{c.iloc[-1]:.2f}", f"{(c.iloc[-1] / c.iloc[-2] - 1) * 100:+.2f} %")
    t = c.to_frame("Kurs")
    t["Schnitt 10"] = c.rolling(10).mean()
    t["Schnitt 30"] = c.rolling(30).mean()
    st.line_chart(t.tail(120))
    diff = c.diff().tail(14)
    plus, minus = diff.clip(lower=0).sum(), -diff.clip(upper=0).sum()
    rsi = 100 * plus / (plus + minus) if plus + minus else 50
    st.write("Trend:", "aufwärts" if t["Schnitt 10"].iloc[-1] > t["Schnitt 30"].iloc[-1] else "nicht aufwärts")
    st.write(f"RSI: {rsi:.0f}")

with scan:
    liste = st.text_area("Watchlist", "AAPL MSFT NVDA TSLA AMD AMZN GOOGL META")
    if st.button("Ausbrüche suchen"):
        treffer = 0
        for s in liste.upper().split():
            try:
                d = abgeschlossen(kurse(s))
                if len(d) < 21:
                    st.warning(f"{s}: zu wenig Daten")
                    continue
                vor, x = d.iloc[-21:-1], d.iloc[-1]
                if x["Close"] > vor["High"].max() and x["Volume"] > 1.5 * vor["Volume"].mean():
                    st.success(f"{s}: Ausbruch bei {x['Close']:.2f}")
                    treffer += 1
            except Exception as e:
                st.warning(f"{s}: {e}")
        st.write(f"{treffer} Ausbrüche gefunden.")

with news:
    try:
        eintraege = yf.Ticker(symbol).news or []
        for e in eintraege[:8]:
            titel = (e.get("content") or e).get("title", "")
            wert = sum(w in titel.lower() for w in POSITIV) - sum(w in titel.lower() for w in NEGATIV)
            st.write("🟢" if wert > 0 else "🔴" if wert < 0 else "⚪", titel)
        if not eintraege:
            st.write("Keine Nachrichten gefunden.")
    except Exception as e:
        st.warning(f"Nachrichten nicht abrufbar: {e}")

with sim:
    stop = st.slider("Stop-Loss %", 1, 30, 5)
    ziel = st.slider("Kursziel %", 1, 50, 10)
    tage = st.slider("Handelstage", 1, 60, 20)
    if st.button("10.000-mal durchspielen"):
        renditen = abgeschlossen(daten)["Close"].pct_change().dropna().tolist()
        gewonnen = verloren = 0
        for _ in range(10_000):
            wert = 1.0
            for r in random.choices(renditen, k=tage):
                wert *= 1 + r
                if wert <= 1 - stop / 100:
                    verloren += 1
                    break
                if wert >= 1 + ziel / 100:
                    gewonnen += 1
                    break
        st.metric("Ziel erreicht", f"{gewonnen / 100:.1f} %")
        st.metric("Stop ausgelöst", f"{verloren / 100:.1f} %")
        st.metric("Weder noch", f"{(10_000 - gewonnen - verloren) / 100:.1f} %")
        st.caption("Aus vergangenen Tagesschlusskursen, ohne Gebühren. Keine Vorhersage.")
