"""Signalpult. Start: streamlit run app.py"""
import difflib
import html
import json
import random

import altair as alt
import pandas as pd
import streamlit as st
import yfinance as yf

import dashboard
import design
import extras
import markt
from analyse import backtest, heikin_ashi, indikatoren

st.set_page_config(page_title="Signalpult", page_icon="📈")

st.markdown(design.CSS, unsafe_allow_html=True)
if "gestartet" not in st.session_state:
    st.session_state["gestartet"] = True
    st.markdown("""<style>
.start {position:fixed; inset:0; z-index:1000000; background:#131519; display:flex; flex-direction:column;
  align-items:center; justify-content:center; gap:18px; animation:weg .5s ease 2s forwards;}
.start b {font-size:1.8rem; letter-spacing:.18em; color:#8cb4ff;} .start small {color:#949ba7;}
.start .balken {width:170px; height:4px; border-radius:4px; background:#2b3038; overflow:hidden;}
.start .balken i {display:block; height:100%; background:#6c9cff; animation:voll 2s ease forwards;}
@keyframes voll {from {width:0} to {width:100%}}
@keyframes weg {to {opacity:0; visibility:hidden}}
</style><div class="start"><img src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMjAgOTYiPjxkZWZzPjxsaW5lYXJHcmFkaWVudCBpZD0iZyIgeDE9IjAiIHkxPSIwIiB4Mj0iMCIgeTI9IjEiPjxzdG9wIG9mZnNldD0iMCIgc3RvcC1jb2xvcj0iIzhjYzJmZiIvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iIzI0NTdlNiIvPjwvbGluZWFyR3JhZGllbnQ+PC9kZWZzPjxwYXRoIGZpbGw9InVybCgjZykiIGQ9Ik0xMiA3MCA2IDIybDMwIDIyTDYwIDhsMjQgMzYgMzAtMjItNiA0OHoiLz48cmVjdCB4PSIxMiIgeT0iNzYiIHdpZHRoPSI5NiIgaGVpZ2h0PSIxMiIgcng9IjQiIGZpbGw9InVybCgjZykiLz48cGF0aCBkPSJNMzIgNjJsMTYtMTAgMTMgNyAyNi0yMCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTMxNTE5IiBzdHJva2Utd2lkdGg9IjUiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPjwvc3ZnPg==" width="110" alt="Krone"><b>SIGNALPULT</b><small>Märkte im Blick</small><div class="balken"><i></i></div><small>Wird geladen …</small></div>""",
                unsafe_allow_html=True)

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


st.markdown('<div class="marke" style="display:flex;align-items:center;gap:8px"><img src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMjAgOTYiPjxkZWZzPjxsaW5lYXJHcmFkaWVudCBpZD0iZyIgeDE9IjAiIHkxPSIwIiB4Mj0iMCIgeTI9IjEiPjxzdG9wIG9mZnNldD0iMCIgc3RvcC1jb2xvcj0iIzhjYzJmZiIvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iIzI0NTdlNiIvPjwvbGluZWFyR3JhZGllbnQ+PC9kZWZzPjxwYXRoIGZpbGw9InVybCgjZykiIGQ9Ik0xMiA3MCA2IDIybDMwIDIyTDYwIDhsMjQgMzYgMzAtMjItNiA0OHoiLz48cmVjdCB4PSIxMiIgeT0iNzYiIHdpZHRoPSI5NiIgaGVpZ2h0PSIxMiIgcng9IjQiIGZpbGw9InVybCgjZykiLz48cGF0aCBkPSJNMzIgNjJsMTYtMTAgMTMgNyAyNi0yMCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTMxNTE5IiBzdHJva2Utd2lkdGg9IjUiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPjwvc3ZnPg==" width="32" alt="">SIGNALPULT</div>', unsafe_allow_html=True)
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
SEITEN = {"Start": "home", "Märkte": "monitoring", "Analyse": "show_chart",
          "Labor": "science", "Depot": "account_balance_wallet"}
UNTER = {"Märkte": ["Watchlist", "Indizes", "Heatmap", "Scan"], "Analyse": ["Chart", "News", "Vergleich", "KI-Chat"],
         "Depot": ["Depot", "Journal"]}
with st.container(key="nav"):
    seite = st.segmented_control(
        "Bereich", list(SEITEN), default="Start", key="seite", label_visibility="collapsed",
        format_func=lambda x: f":material/{SEITEN[x]}: {x}") or "Start"
if seite in UNTER:
    bereich = st.segmented_control("Unterseite", UNTER[seite], default=UNTER[seite][0], key=f"unter_{seite}",
                                   label_visibility="collapsed") or UNTER[seite][0]
else:
    bereich = {"Labor": "Test"}.get(seite, seite)
if bereich in ("Chart", "News", "Test"):
    diff_tag = (c.iloc[-1] / c.iloc[-2] - 1) * 100
    farbe = "#22d3a6" if diff_tag >= 0 else "#ff6b7a"
    st.markdown(f'<div class="held"><small>{html.escape(auswahl)}</small><b>{zahl(c.iloc[-1])} {waehrung}</b>'
                f'<span style="color:{farbe};background:{farbe}22">{diff_tag:+.2f} % zum Vortag</span></div>',
                unsafe_allow_html=True)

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


if bereich == "Start":
    dashboard.zeigen(liste_lesen())
if bereich == "Indizes":
    markt.uebersicht()
if bereich == "Heatmap":
    markt.heatmap()
if bereich == "Watchlist":
    def linie(werte, farbe):
        tief, hoch = min(werte), max(werte)
        punkte = " ".join(f"{i * 60 / (len(werte) - 1):.1f},{30 - (w - tief) / ((hoch - tief) or 1) * 28:.1f}"
                          for i, w in enumerate(werte))
        return f'<svg width="60" height="32"><polyline points="{punkte}" fill="none" stroke="{farbe}" stroke-width="2"/></svg>'

    notizen, merkliste = notizen_lesen(), liste_lesen()
    if symbol not in merkliste:
        st.button(f"+ {symbol} zur Watchlist", on_click=hinzufuegen, args=(symbol,),
                  type="primary", use_container_width=True)
    zeilen = ""
    for w in merkliste:
        try:
            wc = kurse(w)["Close"]
            p = (wc.iloc[-1] / wc.iloc[-2] - 1) * 100
            farbe = "#3fbf8f" if p >= 0 else "#e5697a"
            notiz = f"<em>{design.sauber(notizen[w])}</em>" if notizen.get(w) else ""
            zeilen += (f'<div class="zeile"><div class="name"><b>{design.sauber(w)}</b>{notiz}</div>'
                       f'{linie(wc.tail(30).tolist(), farbe)}<div class="preis"><b>{zahl(wc.iloc[-1])}</b>'
                       f'<span style="color:{farbe}">{p:+.2f} % · {design.sauber(waehrung_von(w))}</span></div></div>')
        except Exception:
            zeilen += f'<div class="zeile"><div class="name"><b>{design.sauber(w)}</b><em>keine Daten</em></div></div>'
    if zeilen:
        st.markdown(f'<div class="karte">{zeilen}</div>', unsafe_allow_html=True)
        with st.expander("Öffnen, Hinweis schreiben, entfernen"):
            w = st.selectbox("Wert", merkliste)
            st.button("Chart öffnen", on_click=markt.oeffnen, args=(w,))
            st.text_area("Hinweis", notizen.get(w, ""), key=f"notiz_{w}", max_chars=200,
                         on_change=notiz_speichern, args=(w,))
            st.button("Aus Watchlist entfernen", on_click=entfernen, args=(w,))
    else:
        st.info("Noch leer. Suche oben einen Wert und füge ihn hinzu.")
    st.caption("Liste und Hinweise stecken im Link. Nach Änderungen ein neues Lesezeichen speichern.")

if bereich.endswith("Chart"):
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

if bereich == "Vergleich":
    extras.vergleich(symbol)
if bereich == "KI-Chat":
    extras.chat(symbol, daten)
if bereich == "Journal":
    extras.journal()

if bereich.endswith("Depot"):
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

if bereich.endswith("Scan"):
    markt.scanner()

if bereich.endswith("News"):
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

if bereich.endswith("Test"):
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

if bereich.endswith("Test"):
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
st.caption("Keine Anlageberatung. Daten: Yahoo Finance. Version 18")
