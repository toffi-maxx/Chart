"""Signalpult. Start: streamlit run app.py"""
import difflib
import html
import json
import random

import altair as alt
import pandas as pd
import streamlit as st
import yfinance as yf

import markt
from analyse import backtest, heikin_ashi, indikatoren

st.set_page_config(page_title="Signalpult", page_icon="📈")

st.markdown("""<style>
.st-key-nav {position: fixed !important; left: 0; right: 0; bottom: 48px; z-index: 999990;
  width: 100% !important; background: #111418; border-top: 1px solid #333; padding: 6px 4px;}
.st-key-nav [data-testid="stElementContainer"], .st-key-nav [data-testid="stButtonGroup"] {width: 100% !important;}
.st-key-nav [data-testid="stButtonGroup"] > div:last-child {display: flex; flex-wrap: nowrap; width: 100%; gap: 0;}
.st-key-nav button {flex: 1 1 0; min-width: 0; margin: 0; padding: 4px 0; border: 0 !important;
  background: transparent !important; color: #9aa3b2 !important;}
.st-key-nav button div, .st-key-nav button p {display: flex; flex-direction: column;
  align-items: center; gap: 2px; font-size: 11px; line-height: 1.3;}
.st-key-nav button span[data-testid="stIconMaterial"] {font-size: 22px; margin: 0;}
.st-key-nav button[kind="segmented_controlActive"] {color: #5b93ff !important;}
[data-testid="stMainBlockContainer"] {padding-bottom: 11rem;}
.st-key-nav {padding: 6px 2px !important;}
.st-key-nav div {width: 100% !important; max-width: 100% !important; min-width: 0 !important;}
.st-key-nav div:has(> button) {display: grid !important;
  grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 0 !important;}
.st-key-nav button {width: 100% !important; min-width: 0 !important; margin: 0 !important;
  padding: 4px 0 !important; min-height: 48px;}
.st-key-nav button, .st-key-nav button div, .st-key-nav button p {display: flex !important;
  flex-direction: column !important; align-items: center !important; justify-content: center !important;}
.st-key-nav button * {margin: 0 !important; gap: 2px !important;}
.st-key-nav button[kind$="Active"], .st-key-nav button[data-testid$="Active"],
.st-key-nav button[aria-checked="true"] {color: #5b93ff !important; background: #1b2540 !important;}
[data-testid="stMainBlockContainer"] {padding-top: 3.5rem;}
h1 {font-size: 1.7rem !important;} h2 {font-size: 1.4rem !important;} h3 {font-size: 1.15rem !important;}
.stApp {background: radial-gradient(900px 420px at 50% -80px, #17264f 0%, #0a0d14 70%) fixed;}
[data-testid="stHeader"] {background: transparent;}
.marke {font-size: 1.15rem; font-weight: 800; letter-spacing: .02em; display: flex; gap: 8px; align-items: center;}
.marke i {width: 12px; height: 12px; border-radius: 4px; background: linear-gradient(135deg,#4f8cff,#22d3a6);}
.held {background: linear-gradient(135deg,#1d3a8a,#111a33); border: 1px solid #2c4382;
  border-radius: 20px; padding: 18px; margin: 4px 0 8px;}
.held small {color: #a9b7da;} .held b {display: block; font-size: 2.2rem; margin: 4px 0; color: #fff;}
.held span {border-radius: 99px; padding: 3px 10px; font-size: .85rem; font-weight: 700;}
[data-testid="stMetric"] {background: #121826; border: 1px solid #222b40; border-radius: 16px; padding: 14px;}
[data-testid="stExpander"] details {background: #121826; border: 1px solid #222b40; border-radius: 14px;}
.stButton button {border-radius: 12px; font-weight: 600;}
.stButton button[kind="primary"] {background: #2f6bff; border-color: #2f6bff; color: #fff;}
div[data-baseweb="input"], div[data-baseweb="select"] > div {border-radius: 14px;}
</style>""", unsafe_allow_html=True)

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


@st.cache_data(ttl=300, show_spinner=False)
def verlauf(symbol, periode, intervall):
    d = yf.Ticker(symbol).history(period=periode, interval=intervall).dropna(subset=["Close"])
    if not d.empty:
        d.index = d.index.tz_localize(None)
    return d


@st.cache_data(ttl=3600, show_spinner=False)
def waehrung_von(symbol):
    try:
        return yf.Ticker(symbol).fast_info["currency"]
    except Exception:
        return ""


def abgeschlossen(d):
    if d.empty:
        return d
    return d[d.index.date < pd.Timestamp.now(tz=d.index.tz).date()]


def zahl(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


st.markdown('<div class="marke"><i></i>Signalpult</div>', unsafe_allow_html=True)
eingabe = st.text_input("Firma oder Coin suchen", "Apple", placeholder="Firma oder Coin suchen", key="suche", label_visibility="collapsed").strip()
if not eingabe:
    st.stop()
treffer = {eingabe: eingabe} if eingabe in markt.AKTIEN else suche(eingabe)
if not treffer:
    treffer = {eingabe.upper(): eingabe.upper()}
auswahl = st.selectbox("Treffer", list(treffer), label_visibility="collapsed")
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

waehrung = waehrung_von(symbol)
SEITEN = {"Start": ("home", "Übersicht"), "Chart": ("show_chart", "Chart"),
          "News": ("article", "Nachrichten"), "Scan": ("search", "Scanner"),
          "Test": ("science", "Simulation"), "Depot": ("account_balance_wallet", "Depot")}
with st.container(key="nav"):
    seite = st.segmented_control(
        "Bereich", list(SEITEN), default="Start", key="seite", label_visibility="collapsed",
        format_func=lambda x: f":material/{SEITEN[x][0]}: {x}") or "Start"
if seite in ("Chart", "News", "Test"):
    diff_tag = (c.iloc[-1] / c.iloc[-2] - 1) * 100
    farbe = "#22d3a6" if diff_tag >= 0 else "#ff6b7a"
    st.markdown(f'<div class="held"><small>{html.escape(auswahl)}</small><b>{zahl(c.iloc[-1])} {waehrung}</b>'
                f'<span style="color:{farbe};background:{farbe}22">{diff_tag:+.2f} % zum Vortag</span></div>',
                unsafe_allow_html=True)
else:
    st.subheader(SEITEN[seite][1])

def liste_lesen():
    roh = st.query_params.get("watch", "BTC-EUR,ETH-EUR,AAPL,NVDA,SAP.DE")
    return [x for x in roh.split(",") if x]


def notizen_lesen():
    try:
        return json.loads(st.query_params.get("notes", "{}"))
    except ValueError:
        return {}


def hinzufuegen(k):
    st.query_params["watch"] = ",".join(dict.fromkeys(liste_lesen() + [k]))


def entfernen(k):
    st.query_params["watch"] = ",".join(x for x in liste_lesen() if x != k)


def notiz_speichern(k):
    alle = notizen_lesen()
    alle[k] = st.session_state[f"notiz_{k}"].strip()
    st.query_params["notes"] = json.dumps({n: t for n, t in alle.items() if t}, ensure_ascii=False)


if seite.endswith("Start"):
    ansicht = st.segmented_control("Ansicht", ["Watchlist", "Märkte", "Heatmap"], default="Watchlist",
                                   label_visibility="collapsed", key="ansicht") or "Watchlist"
    if ansicht == "Märkte":
        markt.uebersicht()
    elif ansicht == "Heatmap":
        markt.heatmap()
    else:
        if symbol in liste_lesen():
            st.success(f"{symbol} ist in deiner Watchlist")
        else:
            st.button(f"{symbol} speichern", on_click=hinzufuegen, args=(symbol,), type="primary")
        st.subheader("Meine Watchlist")
        notizen = notizen_lesen()
        if not liste_lesen():
            st.info("Noch leer. Suche oben eine Aktie und tippe auf Speichern.")
        for w in liste_lesen():
            with st.container(border=True):
                try:
                    wc = kurse(w)["Close"]
                    st.metric(w, f"{zahl(wc.iloc[-1])} {waehrung_von(w)}",
                              f"{(wc.iloc[-1] / wc.iloc[-2] - 1) * 100:+.2f} %",
                              chart_data=wc.tail(30).tolist(), chart_type="area")
                except Exception:
                    st.warning(f"{w}: keine Daten")
                st.text_area("Hinweis", notizen.get(w, ""), key=f"notiz_{w}", max_chars=200,
                             placeholder="z. B. Bei 150 nochmal anschauen",
                             on_change=notiz_speichern, args=(w,))
                st.button("Entfernen", key=f"weg_{w}", on_click=entfernen, args=(w,))
        st.caption("Liste und Hinweise stecken im Link. Nach Änderungen ein neues Lesezeichen speichern.")

if seite.endswith("Chart"):
    with st.expander("Chart-Einstellungen"):
        zeit = st.selectbox("Kerzenlänge", ["1m", "5m", "15m", "30m", "1h", "4h", "1d", "1wk", "1mo"], index=6)
        periode = {"1m": "5d", "5m": "1mo", "15m": "1mo", "30m": "1mo", "1h": "6mo",
                   "4h": "1y", "1d": "2y", "1wk": "5y", "1mo": "10y"}[zeit]
        art = st.selectbox("Charttyp", ["Kerzen", "Heikin Ashi", "Balken", "Linie"])
        oben = st.multiselect("Im Kurschart", ["SMA", "EMA", "Bollinger", "VWAP"], default=["EMA"])
        unten = st.multiselect("Darunter", ["Volumen", "RSI", "MACD", "Stochastik", "ATR"], default=["Volumen", "RSI"])
        laenge = st.slider("Länge für SMA, EMA, Bollinger", 5, 200, 20)
        anzahl = st.slider("Sichtbare Kerzen (Zoom)", 20, 300, 80)
    try:
        v = verlauf(symbol, periode, "1h" if zeit == "4h" else zeit)
        if zeit == "4h":
            # je Handelstag in 4-Stunden-Blöcke ab der ersten Kerze
            nr = v.groupby(v.index.date).cumcount() // 4
            v = v.assign(Zeit=v.index).groupby([v.index.date, nr]).agg(
                {"Zeit": "first", "Open": "first", "High": "max", "Low": "min",
                 "Close": "last", "Volume": "sum"}).set_index("Zeit")
    except Exception:
        v = pd.DataFrame()
    if v.empty:
        st.info("Für diese Einstellung gibt es gerade keine Daten.")
    else:
        voll = indikatoren(v, laenge)
        t = voll.tail(anzahl).rename_axis("Zeit").reset_index()
        kerzen = (heikin_ashi(v) if art == "Heikin Ashi" else v).tail(anzahl).rename_axis("Zeit").reset_index()
        st.metric(f"{symbol} ({waehrung})", zahl(v["Close"].iloc[-1]))
        st.caption(f"Letzte Kerze: {v.index[-1]:%d.%m.%Y %H:%M} (Börsenzeit), eventuell verzögert")
        # Zeit als Text, damit keine Lücken für Nächte und Wochenenden entstehen
        for tabelle in (t, kerzen):
            tabelle["Zeit"] = tabelle["Zeit"].dt.strftime("%y-%m-%d %H:%M")
        x = alt.X("Zeit:O", title=None, axis=alt.Axis(labels=False, ticks=False))
        y = alt.Y("Close:Q", title=None, scale=alt.Scale(zero=False))
        basis = alt.Chart(kerzen).encode(x=x, color=alt.condition(
            "datum.Close >= datum.Open", alt.value("#16a34a"), alt.value("#dc2626")),
            tooltip=["Zeit", "Open", "High", "Low", "Close"])
        docht = basis.mark_rule().encode(y=alt.Y("Low:Q", title=None, scale=alt.Scale(zero=False)), y2="High:Q")
        if art == "Linie":
            bild = alt.Chart(kerzen).mark_line().encode(x=x, y=y)
        elif art == "Balken":
            bild = docht + basis.mark_tick(thickness=2, size=6).encode(y="Close:Q")
        else:
            bild = docht + basis.mark_bar(size=max(1, 240 // len(kerzen))).encode(y="Open:Q", y2="Close:Q")
        farben = {"SMA": "#f59e0b", "EMA": "#3b82f6", "BB oben": "#a78bfa", "BB unten": "#a78bfa", "VWAP": "#ec4899"}
        for name in oben:
            if name == "VWAP" and zeit in ("1d", "1wk", "1mo"):
                st.caption("VWAP gibt es nur bei Kerzen unter einem Tag.")
                continue
            for spalte in (["BB oben", "BB unten"] if name == "Bollinger" else [name]):
                bild += alt.Chart(t).mark_line(color=farben[spalte]).encode(x=x, y=f"{spalte}:Q")
        st.altair_chart(bild.properties(height=340))
        st.caption("SMA orange, EMA blau, Bollinger violett, VWAP pink")
        for name in unten:
            st.caption(name)
            spalten = {"Volumen": ["Volume"], "MACD": ["MACD", "Signal"]}.get(name, [name])
            lang_df = t.melt("Zeit", value_vars=spalten, var_name="Linie", value_name="Wert")
            grund = alt.Chart(lang_df).encode(x=x, y=alt.Y("Wert:Q", title=None))
            teil = grund.mark_bar() if name == "Volumen" else grund.mark_line().encode(
                color=alt.Color("Linie:N", legend=None))
            if name == "RSI":
                teil += alt.Chart(pd.DataFrame({"Wert": [30, 70]})).mark_rule(
                    color="#888", strokeDash=[4, 4]).encode(y="Wert:Q")
            if name == "Volumen":
                teil = teil.encode(y=alt.Y("Wert:Q", title=None, axis=alt.Axis(format="~s")))
            st.altair_chart(teil.properties(height=100))

if seite.endswith("Depot"):
    st.write("Trag ein, was du besitzt oder zum Üben „gekauft“ hast.")
    roh = st.text_area("Pro Zeile: Kürzel, Stückzahl, Kaufpreis",
                       st.query_params.get("depot", "").replace(";", "\n"),
                       placeholder="NVDA, 2, 150.50\nBTC-EUR, 0.01, 55000")
    st.query_params["depot"] = roh.replace("\n", ";")
    summen = {}
    for zeile in roh.splitlines():
        if not zeile.strip():
            continue
        try:
            k, menge, preis = [x.strip() for x in zeile.split(",")]
            k, menge, preis = k.upper(), float(menge), float(preis)
            jetzt, w = kurse(k)["Close"].iloc[-1], waehrung_von(k)
            wert, gewinn = menge * jetzt, menge * (jetzt - preis)
            st.metric(f"{k}: {menge:g} Stück", f"{zahl(wert)} {w}", f"{gewinn:+.2f} {w}")
            alt_wert, alt_gewinn = summen.get(w, (0, 0))
            summen[w] = (alt_wert + wert, alt_gewinn + gewinn)
        except Exception:
            st.warning(f"Nicht lesbar: {zeile} (Dezimalstellen mit Punkt)")
    for w, (wert, gewinn) in summen.items():
        st.success(f"Gesamt {w}: {zahl(wert)} (Gewinn/Verlust {gewinn:+.2f})")
    st.caption("Wird nur im Link gespeichert. Zum Behalten die Seite mit diesem Link als Lesezeichen sichern. Kaufpreis in der Währung der Aktie.")

if seite.endswith("Scan"):
    markt.scanner()

if seite.endswith("News"):
    try:
        eintraege = yf.Ticker(symbol).news or []
    except Exception:
        eintraege = []
        st.warning("Nachrichten konnten nicht geladen werden.")
    if not eintraege:
        st.info(f"Keine Nachrichten zu {symbol} gefunden.")
    for e in eintraege[:10]:
        inhalt = e.get("content") or e
        titel = inhalt.get("title", "")
        link = (inhalt.get("canonicalUrl") or {}).get("url") or inhalt.get("link")
        quelle = (inhalt.get("provider") or {}).get("displayName") or inhalt.get("publisher", "")
        datum = str(inhalt.get("pubDate", ""))[:10]
        wert = sum(w in titel.lower() for w in POSITIV) - sum(w in titel.lower() for w in NEGATIV)
        with st.container(border=True):
            st.caption(":green[●] eher positiv" if wert > 0 else
                       ":red[●] eher negativ" if wert < 0 else ":gray[●] nicht eingeordnet")
            sicher = titel.replace("$", "\\$").replace("[", "(").replace("]", ")")
            st.markdown(f"[{sicher}]({link})" if link else sicher)
            st.caption(" ".join(x for x in (quelle, datum) if x))
    st.caption("Einordnung nur nach Stichwörtern, sie kann falsch liegen.")

if seite.endswith("Test"):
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

if seite.endswith("Test"):
    st.divider()
    st.subheader("Strategie-Backtest")
    strategie = st.selectbox("Strategie", ["EMA-Kreuzung", "MACD", "RSI-Erholung"])
    st.caption({"EMA-Kreuzung": "Einstieg: EMA 10 kreuzt EMA 30 nach oben. Ausstieg: nach unten.",
                "MACD": "Einstieg: MACD kreuzt Signallinie nach oben. Ausstieg: nach unten.",
                "RSI-Erholung": "Einstieg: RSI steigt wieder über 30. Ausstieg: RSI über 60."}[strategie])
    bs = st.number_input("Stop-Loss % ", 1.0, 50.0, 8.0)
    bz = st.number_input("Take-Profit % ", 1.0, 200.0, 20.0)
    bg = st.number_input("Gebühr je Order %", 0.0, 5.0, 0.1)
    bsl = st.number_input("Slippage je Order %", 0.0, 5.0, 0.05)
    if st.button("Backtest starten", type="primary"):
        h = verlauf(symbol, "10y", "1d")
        h = h[h.index.date < pd.Timestamp.now().date()]
        if len(h) < 300:
            st.error("Zu wenig Historie für einen Backtest.")
        else:
            grenze = int(len(h) * 0.7)
            e1, k1 = backtest(h, strategie, bs, bz, bg, bsl, 50, grenze)
            e2, k2 = backtest(h, strategie, bs, bz, bg, bsl, grenze)
            tabelle = pd.DataFrame({"Früher (70 %)": e1, "Später (30 %)": e2}, dtype=float).round(2)
            st.dataframe(tabelle)
            st.caption(f"Daten: {h.index[0]:%d.%m.%Y} bis {h.index[-1]:%d.%m.%Y}. Startkapital je Abschnitt 10.000.")
            for titel, k in [("Kapitalverlauf früher", k1), ("Kapitalverlauf später", k2)]:
                st.caption(titel)
                st.line_chart(k)
            st.warning("Vergangene Ergebnisse sagen die Zukunft nicht voraus. Wenige Trades sind wenig aussagekräftig.")

st.divider()
st.caption("Keine Anlageberatung. Daten: Yahoo Finance. Version 12")
