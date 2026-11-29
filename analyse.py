"""Indikatoren und Backtest. Alle Werte nutzen nur vergangene Daten."""
import pandas as pd


def ema(c, n):
    return c.ewm(span=n, adjust=False).mean()


def rsi(c, n=14):
    d = c.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    v = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return (100 * g / (g + v)).fillna(50)


def indikatoren(d, n=20):
    d = d.copy()
    c, h, l = d["Close"], d["High"], d["Low"]
    d["SMA"], d["EMA"] = c.rolling(n).mean(), ema(c, n)
    d["BB oben"] = d["SMA"] + 2 * c.rolling(n).std()
    d["BB unten"] = d["SMA"] - 2 * c.rolling(n).std()
    d["RSI"] = rsi(c)
    d["MACD"] = ema(c, 12) - ema(c, 26)
    d["Signal"] = ema(d["MACD"], 9)
    spanne = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    d["ATR"] = spanne.ewm(alpha=1 / 14, adjust=False).mean()
    tief, hoch = l.rolling(14).min(), h.rolling(14).max()
    d["Stochastik"] = 100 * (c - tief) / (hoch - tief)
    tag = d.index.date
    wert = ((h + l + c) / 3 * d["Volume"]).groupby(tag).cumsum()
    d["VWAP"] = wert / d["Volume"].groupby(tag).cumsum()
    return d


def heikin_ashi(d):
    d = d.copy()
    schluss = (d["Open"] + d["High"] + d["Low"] + d["Close"]) / 4
    offen = [(d["Open"].iloc[0] + d["Close"].iloc[0]) / 2]
    for x in schluss.iloc[:-1]:
        offen.append((offen[-1] + x) / 2)
    d["Open"], d["Close"] = offen, schluss
    d["High"] = d[["High", "Open", "Close"]].max(axis=1)
    d["Low"] = d[["Low", "Open", "Close"]].min(axis=1)
    return d


def signale(d, art):
    """Ein- und Ausstieg, jeweils am Tagesschluss erkannt."""
    c = d["Close"]
    if art == "RSI-Erholung":
        r = rsi(c)
        return (r > 30) & (r.shift() <= 30), r > 60
    if art == "MACD":
        a = ema(c, 12) - ema(c, 26)
        b = ema(a, 9)
    else:
        a, b = ema(c, 10), ema(c, 30)
    return (a > b) & (a.shift() <= b.shift()), (a < b) & (a.shift() >= b.shift())


def backtest(d, art, stop, ziel, gebuehr, slippage, start=50, ende=None):
    """Order zur nächsten Eröffnung. Treffen Stop und Ziel am selben Tag, zählt der Stop.
    Alle Angaben in Prozent, Gebühr und Slippage je Order."""
    rein, raus = signale(d, art)
    ende = ende or len(d)
    geld, stueck, einsatz, einstieg, gebuehren = 10000.0, 0.0, 0.0, 0.0, 0.0
    trades, kurve = [], []
    f, s = gebuehr / 100, slippage / 100
    for i in range(start, ende):
        o, h, l, c = d[["Open", "High", "Low", "Close"]].iloc[i]
        preis = None
        if stueck and raus.iloc[i - 1]:
            preis = o
        elif not stueck and rein.iloc[i - 1]:
            einstieg, einsatz = o * (1 + s), geld
            gebuehren += geld * f
            stueck, geld = geld * (1 - f) / einstieg, 0.0
        if stueck and preis is None:
            unten, oben = einstieg * (1 - stop / 100), einstieg * (1 + ziel / 100)
            if l <= unten:
                preis = min(o, unten)
            elif h >= oben:
                preis = max(o, oben)
            elif i == ende - 1:
                preis = c
        if stueck and preis is not None:
            brutto = stueck * preis * (1 - s)
            gebuehren += brutto * f
            geld, stueck = brutto * (1 - f), 0.0
            trades.append((geld / einsatz - 1) * 100)
        kurve.append(geld + stueck * c)
    k = pd.Series(kurve, index=d.index[start:ende])
    gut = [t for t in trades if t > 0]
    schlecht = [t for t in trades if t <= 0]
    gewinne, verluste, stand = 0.0, 0.0, 10000.0
    for t in trades:
        betrag = stand * t / 100
        stand += betrag
        gewinne += max(betrag, 0)
        verluste -= min(betrag, 0)
    return {
        "Trades": len(trades),
        "Trefferquote %": 100 * len(gut) / len(trades) if trades else 0,
        "Ø Gewinn %": sum(gut) / len(gut) if gut else 0,
        "Ø Verlust %": sum(schlecht) / len(schlecht) if schlecht else 0,
        "Profit Factor": gewinne / verluste if verluste else None,
        "Rendite %": (k.iloc[-1] / 10000 - 1) * 100,
        "Kaufen und Halten %": (d["Close"].iloc[ende - 1] / d["Open"].iloc[start] - 1) * 100,
        "Max. Drawdown %": min(0, (k / k.cummax().clip(lower=10000) - 1).min() * 100),
        "Gebühren": gebuehren,
    }, k
