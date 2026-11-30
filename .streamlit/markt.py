"""Marktübersicht, Heatmap und Scanner."""
import pandas as pd
import streamlit as st
import yfinance as yf

from analyse import rsi, signale

MAERKTE = {"^GDAXI": "DAX", "^GSPC": "S&P 500", "^IXIC": "NASDAQ", "^DJI": "Dow Jones",
           "BTC-EUR": "Bitcoin", "ETH-EUR": "Ethereum", "SOL-EUR": "Solana",
           "GC=F": "Gold", "SI=F": "Silber", "CL=F": "Öl (WTI)"}
BRANCHEN = {
    "Technologie": "AAPL MSFT NVDA AMD GOOGL META SAP.DE",
    "Konsum": "AMZN TSLA KO MCD ADS.DE BMW.DE",
    "Finanzen": "JPM V BAC ALV.DE DBK.DE",
    "Gesundheit": "LLY JNJ PFE BAYN.DE",
    "Industrie und Energie": "SIE.DE RHM.DE XOM CVX",
    "Krypto": "BTC-EUR ETH-EUR SOL-EUR XRP-EUR ADA-EUR DOGE-EUR",
}
AKTIEN = " ".join(BRANCHEN.values()).split()


@st.cache_data(ttl=600, show_spinner="Lade Marktdaten …")
def laden(symbole):
    roh = yf.download(list(symbole), period="1y", group_by="ticker", auto_adjust=True, progress=False)
    daten = {}
    for s in symbole:
        try:
            d = roh[s].dropna(subset=["Close"])
            if len(d) > 1:
                daten[s] = d
        except KeyError:
            pass
    return daten


def kennzahlen(d):
    c, v = d["Close"], d["Volume"]
    ema_rein, ema_raus = signale(d, "EMA-Kreuzung")
    macd_rein, macd_raus = signale(d, "MACD")
    schnitt = v.iloc[-21:-1].mean()
    return {
        "Kurs": c.iloc[-1],
        "Heute %": (c.iloc[-1] / c.iloc[-2] - 1) * 100,
        "Volumen x": v.iloc[-1] / schnitt if schnitt > 0 else 0,
        "Schwankung %": c.pct_change().tail(20).std() * 100,
        "RSI": rsi(c).iloc[-1],
        "20 Tage %": (c.iloc[-1] / c.iloc[-21] - 1) * 100 if len(c) > 20 else 0,
        "EMA": "oben" if ema_rein.iloc[-1] else "unten" if ema_raus.iloc[-1] else "-",
        "MACD": "oben" if macd_rein.iloc[-1] else "unten" if macd_raus.iloc[-1] else "-",
        "Neues Hoch": c.iloc[-1] > c.iloc[:-1].max(),
        "Neues Tief": c.iloc[-1] < c.iloc[:-1].min(),
    }


FILTER = {
    "Größte Gewinner": lambda t: t[t["Heute %"] > 0].sort_values("Heute %", ascending=False),
    "Größte Verlierer": lambda t: t[t["Heute %"] < 0].sort_values("Heute %"),
    "Ungewöhnliches Volumen": lambda t: t[t["Volumen x"] > 1.5],
    "Hohe Schwankung": lambda t: t.sort_values("Schwankung %", ascending=False).head(10),
    "RSI über 70": lambda t: t[t["RSI"] > 70],
    "RSI unter 30": lambda t: t[t["RSI"] < 30],
    "EMA-Kreuzung heute": lambda t: t[t["EMA"] != "-"],
    "MACD-Signal heute": lambda t: t[t["MACD"] != "-"],
    "Neues Jahreshoch (Schluss)": lambda t: t[t["Neues Hoch"]],
    "Neues Jahrestief (Schluss)": lambda t: t[t["Neues Tief"]],
    "Starker Trend (20 Tage)": lambda t: t[t["20 Tage %"].abs() > 10],
}


def oeffnen(symbol):
    st.session_state["suche"] = symbol
    st.session_state["seite"] = "Analyse"
    st.session_state["unter_Analyse"] = "Chart"


def auswahl_oeffnen(symbole, key):
    s = st.selectbox("Analyse öffnen für", symbole, key=key)
    st.button("Chart öffnen", on_click=oeffnen, args=(s,), key=f"{key}_knopf")


def uebersicht():
    daten = laden(tuple(MAERKTE))
    if not daten:
        st.error("Marktdaten sind gerade nicht abrufbar.")
    for s, d in daten.items():
        x, vor = d.iloc[-1], d["Close"].iloc[-2]
        with st.container(border=True):
            st.metric(MAERKTE[s], f"{x['Close']:,.2f}", f"{(x['Close'] / vor - 1) * 100:+.2f} %",
                      chart_data=d["Close"].tail(30).tolist(), chart_type="area")
            menge = f", Volumen {x['Volume']:,.0f}" if x["Volume"] > 0 else ""
            st.caption(f"Hoch {x['High']:,.2f}, Tief {x['Low']:,.2f}{menge}. Stand {d.index[-1]:%d.%m.%Y}")
    st.button("Aktualisieren", on_click=laden.clear)


def heatmap():
    daten = laden(tuple(AKTIEN))
    for branche, liste in BRANCHEN.items():
        kacheln = ""
        for s in liste.split():
            if s not in daten:
                continue
            c = daten[s]["Close"]
            p = (c.iloc[-1] / c.iloc[-2] - 1) * 100
            farbe = "#4b5563" if abs(p) < 0.3 else "#15803d" if p > 0 else "#b91c1c"
            kacheln += (f'<div style="background:{farbe};color:#fff;border-radius:6px;padding:8px 2px;'
                        f'text-align:center;font-size:13px"><b>{s}</b><br>{p:+.2f} %</div>')
        st.markdown(f"**{branche}**")
        st.markdown('<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:4px">'
                    f"{kacheln}</div>", unsafe_allow_html=True)
    st.caption("Veränderung zum vorherigen Tagesschluss. Grau: unter 0,3 %.")
    if daten:
        auswahl_oeffnen(list(daten), "heat")


def scanner():
    art = st.selectbox("Filter", list(FILTER))
    text = st.text_area("Liste (Kürzel)", " ".join(AKTIEN))
    if st.button("Jetzt scannen", type="primary"):
        st.session_state["scan_liste"] = tuple(text.upper().replace(",", " ").split())
    liste = st.session_state.get("scan_liste")
    if not liste:
        return
    daten = laden(liste)
    zeilen = {s: kennzahlen(d) for s, d in daten.items() if len(d) > 35}
    fehlt = [s for s in liste if s not in zeilen]
    if fehlt:
        st.warning("Ohne ausreichende Daten: " + ", ".join(fehlt))
    if not zeilen:
        return
    treffer = FILTER[art](pd.DataFrame(zeilen).T.infer_objects())
    st.write(f"**{len(treffer)} Treffer**")
    if len(treffer):
        st.dataframe(treffer[["Kurs", "Heute %", "Volumen x", "RSI", "20 Tage %", "EMA", "MACD"]].round(2))
        auswahl_oeffnen(list(treffer.index), "scan")
    st.caption("Am laufenden Handelstag sind Werte und Volumen noch unvollständig.")
