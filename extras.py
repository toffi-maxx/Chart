"""Vergleich, Trading-Journal und KI-Chat."""
import altair as alt
import pandas as pd
import requests
import streamlit as st

import markt

SPALTEN = ["Datum", "Wert", "Strategie", "Einstieg", "Ausstieg", "Stück", "Gebühr", "Notiz"]
ZAHLEN = ["Einstieg", "Ausstieg", "Stück", "Gebühr"]


def normiert(daten, tage):
    t = pd.DataFrame({s: d["Close"] for s, d in daten.items()}).sort_index().ffill().tail(tage).dropna()
    return (t / t.iloc[0] - 1) * 100 if len(t) else t


def vergleich(symbol):
    auswahl = list(dict.fromkeys([symbol] + markt.AKTIEN + list(markt.MAERKTE)))
    werte = st.multiselect("Werte vergleichen (bis 6)", auswahl, default=auswahl[:3], max_selections=6)
    spanne = st.segmented_control("Zeitraum", ["1M", "6M", "1J"], default="6M", key="vspanne") or "6M"
    if not werte:
        st.info("Wähle mindestens einen Wert.")
        return
    daten = markt.laden(tuple(werte))
    t = normiert(daten, {"1M": 22, "6M": 126, "1J": 260}[spanne]) if daten else pd.DataFrame()
    if t.empty:
        st.error("Keine gemeinsamen Kursdaten gefunden.")
        return
    lang = t.rename_axis("Datum").reset_index().melt("Datum", var_name="Wert", value_name="Prozent")
    st.altair_chart(alt.Chart(lang).mark_line(strokeWidth=2).encode(
        x=alt.X("Datum:T", title=None), y=alt.Y("Prozent:Q", title="Veränderung in %"),
        color=alt.Color("Wert:N", title=None, legend=alt.Legend(orient="bottom")),
        tooltip=["Datum:T", "Wert:N", alt.Tooltip("Prozent:Q", format=".1f")]).properties(height=340))
    st.dataframe(t.iloc[-1].sort_values(ascending=False).round(1).rename("Veränderung %"))
    st.caption("Jeweils in der Heimatwährung, ohne Wechselkurseffekte und Dividendenvergleich.")


def auswerten(j):
    j = j.dropna(subset=["Einstieg", "Ausstieg", "Stück"]).copy()
    j["Ergebnis"] = (j["Ausstieg"] - j["Einstieg"]) * j["Stück"] - j["Gebühr"].fillna(0)
    return j


def leer():
    return pd.DataFrame({s: pd.Series(dtype="float" if s in ZAHLEN else "str") for s in SPALTEN})


def importieren():
    datei = st.session_state.get("csv")
    if datei is None:
        return
    try:
        j = pd.read_csv(datei)[SPALTEN]
        for s in SPALTEN:
            j[s] = pd.to_numeric(j[s], errors="coerce") if s in ZAHLEN else j[s].fillna("").astype(str)
        st.session_state["journal_basis"] = st.session_state["journal"] = j
        st.session_state.pop("journal_edit", None)
    except Exception:
        st.session_state["csv_fehler"] = True


def journal():
    st.warning("Das Journal wird nicht automatisch gespeichert. Sichere es unten als CSV-Datei.")
    if "journal_edit" not in st.session_state:
        st.session_state["journal_basis"] = st.session_state.get("journal", leer())
    j = st.data_editor(st.session_state["journal_basis"], num_rows="dynamic", hide_index=True, key="journal_edit",
                       column_config={s: st.column_config.NumberColumn(s, min_value=0.0) for s in ZAHLEN})
    st.session_state["journal"] = j
    e = auswerten(j)
    if len(e):
        a, b, c = st.columns(3)
        a.metric("Trades", len(e))
        b.metric("Im Plus", f"{(e['Ergebnis'] > 0).mean() * 100:.0f} %")
        c.metric("Ergebnis", f"{e['Ergebnis'].sum():+.2f}")
        st.caption("Summe in Zeilenreihenfolge")
        st.line_chart(e["Ergebnis"].cumsum().reset_index(drop=True))
        st.caption("Ergebnis je Strategie")
        st.bar_chart(e.groupby(e["Strategie"].fillna("").replace("", "ohne"))["Ergebnis"].sum())
        st.caption("Für Käufe mit späterem Verkauf. Verschiedene Währungen werden nicht umgerechnet.")
    st.download_button("Journal als CSV sichern", j.to_csv(index=False), "journal.csv", "text/csv")
    st.file_uploader("Gesichertes Journal laden", type="csv", key="csv", on_change=importieren)
    if st.session_state.pop("csv_fehler", False):
        st.error("Datei nicht lesbar. Bitte eine hier gesicherte CSV wählen.")


def chat(symbol, daten):
    st.caption("Braucht einen eigenen Anthropic-API-Schlüssel (kostenpflichtig, getrennt vom Claude-Abo).")
    schluessel = st.text_input("API-Schlüssel", type="password", key="api_key")
    verlauf = st.session_state.setdefault("chat", [])
    for n in verlauf:
        st.chat_message(n["role"]).text(n["content"])
    with st.form("frage_form", clear_on_submit=True):
        frage = st.text_input(f"Frage zu {symbol}")
        senden = st.form_submit_button("Senden", type="primary")
    if not (senden and frage.strip()):
        return
    if not schluessel:
        st.info("Bitte zuerst den API-Schlüssel eingeben.")
        return
    kurse = daten["Close"].tail(30).round(2).to_string()
    system = (f"Du erklärst auf Deutsch und einfach. Aktueller Wert: {symbol}. Letzte Tagesschlusskurse:\n{kurse}\n"
              "Trenne Daten von Vermutungen. Du hast keine Nachrichten. Keine Kauf- oder Verkaufsempfehlungen.")
    nachrichten = verlauf[-8:] + [{"role": "user", "content": frage}]
    try:
        with st.spinner("Antwort wird erstellt …"):
            r = requests.post("https://api.anthropic.com/v1/messages", timeout=90,
                              headers={"x-api-key": schluessel.strip(), "anthropic-version": "2023-06-01"},
                              json={"model": "claude-haiku-5-5", "max_tokens": 2048,
                                    "system": system, "messages": nachrichten})
        if r.status_code != 200:
            st.error(f"Anfrage abgelehnt (Fehler {r.status_code}). Prüfe Schlüssel und Guthaben.")
            return
        text = "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")
    except Exception:
        st.error("Keine Verbindung zum KI-Dienst.")
        return
    verlauf += [{"role": "user", "content": frage}, {"role": "assistant", "content": text or "Keine Antwort erhalten."}]
    st.rerun()
