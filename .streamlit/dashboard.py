"""Startseite: nur das Wichtigste."""
import streamlit as st
import yfinance as yf

import design
import markt


def tag(d):
    return (d["Close"].iloc[-1] / d["Close"].iloc[-2] - 1) * 100


def ueberblick(daten):
    """Regelbasierte Sätze aus den geladenen Kursen, keine KI und keine Prognose."""
    p = {s: tag(d) for s, d in daten.items()}
    steigend = sum(x > 0 for x in p.values())
    lang = [d["Close"] for d in daten.values() if len(d) >= 50]
    ueber = sum(c.iloc[-1] > c.tail(50).mean() for c in lang)
    staerkste = max(p, key=lambda s: abs(p[s]))
    saetze = [f"{steigend} von {len(p)} beobachteten Aktien liegen über dem vorherigen Schluss."]
    if lang:
        saetze.append(f"{ueber} von {len(lang)} stehen über ihrem 50-Tage-Schnitt.")
    saetze.append(f"Größte Bewegung: {staerkste} mit {p[staerkste]:+.2f} %.")
    return saetze


@st.cache_data(ttl=900, show_spinner=False)
def meldungen():
    ergebnis = []
    for e in (yf.Ticker("^GSPC").news or [])[:3]:
        i = e.get("content") or e
        ergebnis.append((i.get("title", ""), (i.get("canonicalUrl") or {}).get("url") or i.get("link")))
    return ergebnis


def zeigen(merkliste):
    index = markt.laden(("^GDAXI", "^GSPC", "^IXIC", "BTC-EUR"))
    aktien = markt.laden(tuple(s for s in markt.AKTIEN if not s.endswith("-EUR")))
    if not index and not aktien:
        st.error("Marktdaten sind gerade nicht abrufbar. Bitte später erneut versuchen.")
        st.button("Erneut versuchen", on_click=markt.laden.clear)
        return
    kacheln = "".join(
        f'<div class="karte"><small>{markt.MAERKTE[s]}</small><b>{design.zahl(d["Close"].iloc[-1])}</b>'
        f'{design.prozent(tag(d))}</div>' for s, d in index.items())
    st.markdown(f'<div class="raster">{kacheln}</div>', unsafe_allow_html=True)

    if aktien:
        sortiert = sorted(aktien, key=lambda s: tag(aktien[s]))
        st.subheader("Bewegungen")
        design.liste([(s, "Stand " + aktien[s].index[-1].strftime("%d.%m."), aktien[s]["Close"].iloc[-1], tag(aktien[s]))
                      for s in sortiert[-3:][::-1] + sortiert[:3]])

    if merkliste:
        st.subheader("Deine Watchlist")
        eigene = markt.laden(tuple(merkliste))
        if eigene:
            werte = [tag(d) for d in eigene.values()]
            st.caption(f"{sum(w > 0 for w in werte)} im Plus, {sum(w < 0 for w in werte)} im Minus")
            design.liste([(s, "", d["Close"].iloc[-1], tag(d)) for s, d in list(eigene.items())[:4]])
        else:
            st.info("Für deine Watchlist gibt es gerade keine Daten.")

    if aktien:
        st.subheader("Marktüberblick")
        st.markdown("\n".join(f"- {x}" for x in ueberblick(aktien)))
        st.caption("Automatisch nach festen Regeln berechnet, ohne KI. Keine Prognose.")

    st.subheader("Nachrichten")
    try:
        news = meldungen()
    except Exception:
        news = []
    for titel, link in news:
        sicher = titel.replace("$", "\\$").replace("[", "(").replace("]", ")")
        st.markdown(f"[{sicher}]({link})" if link else sicher)
    if not news:
        st.caption("Gerade keine Meldungen abrufbar.")
    st.button("Daten aktualisieren", on_click=lambda: (markt.laden.clear(), meldungen.clear()))
