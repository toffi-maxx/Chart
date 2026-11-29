"""Signalpult. Start: streamlit run app.py"""
import difflib
import random

import altair as alt
import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Signalpult", page_icon="📈")

BEKANNT = {
    "apple": "AAPL", "microsoft": "MSFT", "nvidia": "NVDA", "tesla": "TSLA",
    "amazon": "AMZN", "google": "GOOGL", "alphabet": "GOOGL", "meta": "META",
    "amd": "AMD", "netflix": "NFLX", "sap": "SAP.DE", "siemens": "SIE.DE",
    "allianz": "ALV.DE", "volkswagen": "VOW3.DE", "bmw": "BMW.DE",
    "mercedes": "MBG.DE", "rheinmetall": "RHM.DE", "adidas": "ADS.DE",
    "deutsche telekom": "DTE.DE", "bitcoin": "BTC-EUR", "ethereum": "ETH-EUR",
    "solana": "SOL-EUR",
}
POSITIV = ["beats", "record", "upgrade", "surge", "soar", "growth", "raises", "rally"]
NEGATIV = ["misses", "lawsuit", "sues", "countersu", "downgrade", "plunge",
           "recall", "warning", "falls", "drops"]


@st.cache_data(ttl=600, show_spinner="Lade Kurse …")
def kurse(symbol):
    return yf.Ticker(symbol).history(period="2y").dropna(subset=["Close"])


@st.cache_data(ttl=3600, show_spinner="Suche …")
def suche(text):
    """Liefert {Anzeigename: Symbol}. Verzeiht kleine Tippfehler bei bekannten Namen."""
    ergebnis = {}
    nah = difflib.get_close_matches(text.lower(), list(BEKANNT), n=1, cutoff=0.8)
    if nah:
        ergebnis[f"{nah[0].title()} ({BEKANNT[nah[0]]})"] = BEKANNT[nah[0]]
    try:
        for t in yf.Search(text, max_results=8).quotes:
            s = t.get("symbol")
            if s and s not in ergebnis.values() and t.get("quoteType") in ("EQUITY", "CRYPTOCURRENCY", "ETF"):
                name = t.get("longname") or t.get("shortname") or s
                ergebnis[f"{name} ({s})"] = s
    except Exception:
        pass
    return ergebnis


def abgeschlossen(d):
    if d.empty:
        return d
    return d[d.index.date < pd.Timestamp.now(tz=d.index.tz).date()]


def zahl(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


st.title("📈 Signalpult")
eingabe = st.text_input("Firma oder Coin suchen", "Apple", placeholder="z. B. Nvidia, Siemens, Bitcoin").strip()
if not eingabe:
    st.stop()
treffer = suche(eingabe)
if not treffer:
    treffer = {eingabe.upper(): eingabe.upper()}
auswahl = st.selectbox("Treffer", list(treffer))
symbol = treffer[auswahl]

try:
    daten = kurse(symbol)
except Exception:
    st.error("Kurse konnten nicht geladen werden. Bitte später erneut versuchen.")
    st.stop()
if len(daten) < 101:
    st.error("Zu wenig Daten. Bitte anderen Treffer wählen oder Schreibweise prüfen.")
    st.stop()

c = daten["Close"]
kurz, lang = c.rolling(10).mean(), c.rolling(30).mean()
diff = c.diff().tail(14)
plus, minus = diff.clip(lower=0).sum(), -diff.clip(upper=0).sum()
rsi = 100 * plus / (plus + minus) if plus + minus else 50
try:
    waehrung = yf.Ticker(symbol).fast_info["currency"]
except Exception:
    waehrung = ""

chart_tab, scan_tab, news_tab, sim_tab = st.tabs(["📊 Chart", "🔎 Scanner", "📰 News", "🎲 Test"])

with chart_tab:
    a, b = st.columns(2)
    a.metric(f"Kurs {waehrung}", zahl(c.iloc[-1]), f"{(c.iloc[-1] / c.iloc[-2] - 1) * 100:+.2f} %")
    b.metric("RSI (0–100)", f"{rsi:.0f}")
    st.caption(f"Stand: {c.index[-1]:%d.%m.%Y}, eventuell verzögert")
    spanne = st.radio("Zeitraum", ["1 Monat", "6 Monate", "1 Jahr"], index=1, horizontal=True)
    n = {"1 Monat": 22, "6 Monate": 126, "1 Jahr": 252}[spanne]
    t = pd.DataFrame({"Kurs": c, "Schnitt 10": kurz, "Schnitt 30": lang}).tail(n)
    t.index = t.index.tz_localize(None)
    t = t.rename_axis("Datum").reset_index().melt("Datum", var_name="Linie", value_name="Preis")
    st.altair_chart(
        alt.Chart(t).mark_line().encode(
            x=alt.X("Datum:T", title=None),
            y=alt.Y("Preis:Q", title=None, scale=alt.Scale(zero=False)),
            color=alt.Color("Linie:N", title=None, legend=alt.Legend(orient="bottom")),
            tooltip=["Datum:T", "Linie:N", alt.Tooltip("Preis:Q", format=".2f")],
        ).properties(height=320)
    )
    with st.container(border=True):
        st.subheader("Kurz erklärt")
        if kurz.iloc[-1] > lang.iloc[-1]:
            st.write("🟢 **Aufwärtstrend:** Der 10-Tage-Schnitt liegt über dem 30-Tage-Schnitt.")
        else:
            st.write("🔴 **Kein Aufwärtstrend:** Der 10-Tage-Schnitt liegt nicht über dem 30-Tage-Schnitt.")
        if rsi > 70:
            st.write("🟠 **Stark gestiegen** (RSI über 70). Ein Rücksetzer ist möglich.")
        elif rsi < 30:
            st.write("🟠 **Stark gefallen** (RSI unter 30). Eine Erholung ist möglich.")
        else:
            st.write("⚪ **RSI neutral:** weder überkauft noch überverkauft.")
        jahr = c.tail(252)
        st.write(f"📏 Abstand zum Jahreshoch (Schlusskurse): {(c.iloc[-1] / jahr.max() - 1) * 100:.1f} %")

with scan_tab:
    st.write("Welche Aktie liegt über ihrem 20-Tage-Hoch, bei viel Handel?")
    liste = st.text_area("Watchlist (Kürzel)", "AAPL MSFT NVDA TSLA AMD AMZN GOOGL META SAP.DE SIE.DE")
    if st.button("Jetzt prüfen", type="primary"):
        zeilen = []
        for s in liste.upper().replace(",", " ").split():
            try:
                d = abgeschlossen(kurse(s))
                vor, x = d.iloc[-21:-1], d.iloc[-1]
                abstand = (x["Close"] / vor["High"].max() - 1) * 100
                volumen = x["Volume"] / vor["Volume"].mean()
                status = "🚀 Ausbruch" if abstand > 0 and volumen > 1.5 else "👀 nah dran" if abstand > -2 else "–"
                zeilen.append({"Aktie": s, "Status": status, "Zum Hoch %": round(abstand, 1), "Volumen x": round(volumen, 1)})
            except Exception:
                st.warning(f"{s}: keine ausreichenden Daten")
        if zeilen:
            st.dataframe(pd.DataFrame(zeilen).sort_values("Zum Hoch %", ascending=False), hide_index=True)

with news_tab:
    try:
        eintraege = yf.Ticker(symbol).news or []
    except Exception:
        eintraege = []
    if not eintraege:
        st.info("Keine Nachrichten gefunden.")
    for e in eintraege[:8]:
        inhalt = e.get("content") or e
        titel = inhalt.get("title", "")
        link = (inhalt.get("canonicalUrl") or {}).get("url") or inhalt.get("link")
        wert = sum(w in titel.lower() for w in POSITIV) - sum(w in titel.lower() for w in NEGATIV)
        with st.container(border=True):
            st.caption("🟢 eher positiv" if wert > 0 else "🔴 eher negativ" if wert < 0 else "⚪ nicht eingeordnet")
            sicher = titel.replace("$", "\\$").replace("[", "(").replace("]", ")")
            st.markdown(f"[{sicher}]({link})" if link else sicher)
    st.caption("Einordnung nur nach Stichwörtern, sie kann falsch liegen.")

with sim_tab:
    st.write(f"Was wäre bei einem Kauf von **{symbol}** möglich?")
    stop = st.slider("Stop-Loss % (hier steigst du mit Verlust aus)", 1, 30, 5)
    ziel = st.slider("Kursziel %", 1, 50, 10)
    tage = st.slider("Haltedauer in Handelstagen", 1, 60, 20)
    if st.button("10.000-mal durchspielen", type="primary"):
        renditen = abgeschlossen(daten)["Close"].pct_change().dropna().tolist()
        gut = schlecht = 0
        for _ in range(10_000):
            wert = 1.0
            for r in random.choices(renditen, k=tage):
                wert *= 1 + r
                if wert <= 1 - stop / 100:
                    schlecht += 1
                    break
                if wert >= 1 + ziel / 100:
                    gut += 1
                    break
        x, y, z = st.columns(3)
        x.metric("Ziel", f"{gut / 100:.0f} %")
        y.metric("Stop", f"{schlecht / 100:.0f} %")
        z.metric("Offen", f"{(10_000 - gut - schlecht) / 100:.0f} %")
        st.caption("Aus vergangenen Schlusskursen, ohne Gebühren. Keine Vorhersage.")
    st.divider()
    st.subheader("Wie viel kaufen?")
    risiko = st.number_input("Höchster Verlust, den du riskieren willst", 1, 100000, 50)
    st.write(f"Bei {stop} % Stop-Loss wäre die Positionsgröße etwa **{zahl(risiko / (stop / 100))}** (in der Währung deines Betrags).")
    st.caption("Bei Kurssprüngen kann der Verlust höher ausfallen.")

st.divider()
st.caption("Keine Anlageberatung. Daten: Yahoo Finance.")
