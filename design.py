"""Designsystem: Farben, Abstände und Bausteine an einer Stelle."""
import html

import streamlit as st

GUT, SCHLECHT = "#3fbf8f", "#e5697a"

CSS = """<style>
:root {--karte:#1c1f25; --rand:#2b3038; --leise:#949ba7; --akzent:#6c9cff;}
.stApp {background:#131519;} [data-testid="stHeader"] {background:transparent;}
[data-testid="stMainBlockContainer"] {padding-top:3.5rem; padding-bottom:11rem; max-width:760px;}
h1 {font-size:1.6rem !important;} h2 {font-size:1.3rem !important;} h3 {font-size:1.05rem !important;}
.marke {font-size:1.05rem; font-weight:800;}
[data-testid="stMetric"], [data-testid="stExpander"] details, .karte, .held
  {background:var(--karte); border:1px solid var(--rand); border-radius:14px;}
[data-testid="stMetric"], .held {padding:14px;} .karte {padding:2px 14px;}
.held small {color:var(--leise);} .held b {display:block; font-size:1.9rem;}
.stButton button {border-radius:10px; font-weight:600;}
.raster {display:grid; grid-template-columns:repeat(2,1fr); gap:8px;}
.raster .karte {padding:10px 14px;} .raster small, .raster b, .raster span {display:block;}
.raster small {color:var(--leise); font-size:.75rem;}
.zeile {display:flex; align-items:center; gap:10px; padding:11px 0; border-bottom:1px solid var(--rand);}
.zeile:last-child {border:0;}
.name {flex:1; min-width:0;}
.name b, .name em {display:block; overflow:hidden; white-space:nowrap; text-overflow:ellipsis;}
.name em {color:var(--leise); font-size:.75rem; font-style:normal;}
.preis {text-align:right;} .preis b, .preis span {display:block; white-space:nowrap;}
.preis span {font-size:.75rem;}
.st-key-nav {position:fixed !important; left:0; right:0; bottom:48px; z-index:999990;
  width:100% !important; background:#1a1d22; border-top:1px solid var(--rand); padding:6px 2px !important;}
.st-key-nav div {width:100% !important; max-width:100% !important; min-width:0 !important;}
.st-key-nav div:has(> button) {display:grid !important; grid-template-columns:repeat(5,minmax(0,1fr)); gap:0 !important;}
.st-key-nav button {width:100% !important; min-width:0 !important; margin:0 !important; padding:4px 0 !important;
  min-height:48px; border:0 !important; background:transparent !important; color:var(--leise) !important;}
.st-key-nav button, .st-key-nav button div, .st-key-nav button p {display:flex !important;
  flex-direction:column !important; align-items:center !important; justify-content:center !important;}
.st-key-nav button * {margin:0 !important; gap:2px !important;}
.st-key-nav button p {font-size:11px;}
.st-key-nav button[kind$="Active"], .st-key-nav button[data-testid$="Active"],
.st-key-nav button[aria-checked="true"] {color:var(--akzent) !important; background:#232936 !important;}
.stApp {background:linear-gradient(180deg,#18213a 0,#131519 340px) fixed;}
.karte, [data-testid="stMetric"], .held {box-shadow:0 6px 18px #0005;}
.held {background:linear-gradient(135deg,#22345f,#1c1f25);}
.raster .karte {border-top:2px solid var(--akzent);}
h3 {padding-top:.6rem !important;}
.stButton button, .stDownloadButton button {min-height:44px;}
</style>"""


def sauber(text):
    return html.escape(" ".join(str(text).split())).replace("$", "&#36;")


def prozent(p):
    return f'<span style="color:{GUT if p >= 0 else SCHLECHT}">{p:+.2f} %</span>'


def zahl(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def liste(zeilen):
    """zeilen: (Titel, Untertitel, Wert, Veränderung in %)"""
    inhalt = "".join(
        f'<div class="zeile"><div class="name"><b>{sauber(t)}</b><em>{sauber(u)}</em></div>'
        f'<div class="preis"><b>{zahl(w)}</b>{prozent(p)}</div></div>' for t, u, w, p in zeilen)
    st.markdown(f'<div class="karte">{inhalt}</div>', unsafe_allow_html=True)
