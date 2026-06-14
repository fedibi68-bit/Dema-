"""
Motore di calcolo dell'algoritmo DEMA Trigger + Spread + Verdetto.

Nessuna dipendenza da Streamlit o dalla rete: pura logica, testabile.
Replica fedelmente l'indicatore Pine Script.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def ema(series: pd.Series, length: int) -> pd.Series:
    """EMA ricorsiva con alpha = 2/(length+1), come ta.ema di Pine."""
    return series.ewm(span=length, adjust=False).mean()


def compute_dema(close: pd.Series, length: int):
    """DEMA = 2*EMA1 - EMA2. Ritorna (dema, ema1, ema2)."""
    e1 = ema(close, length)
    e2 = ema(e1, length)
    dema = 2 * e1 - e2
    return dema, e1, e2


def barssince(condition: pd.Series) -> pd.Series:
    """Barre trascorse dall'ultima volta che la condizione era True (come ta.barssince)."""
    idx = np.arange(len(condition))
    last_true = np.where(condition.to_numpy(), idx, np.nan)
    last_true = pd.Series(last_true).ffill().to_numpy()
    return pd.Series(idx - last_true, index=condition.index)


def trigger_price(e1f, e2f, e1s, e2s, fast: int, slow: int):
    """
    Prezzo di chiusura che alla candela successiva fa coincidere le due DEMA.

    DEMA della prossima candela = A * Prezzo + B, con A e B noti oggi.
    Imponendo DEMA_fast = DEMA_slow si ricava un unico prezzo.
    """
    aF = 2.0 / (fast + 1)
    aS = 2.0 / (slow + 1)
    AF = aF * (2 - aF)
    BF = (1 - aF) * ((2 - aF) * e1f - e2f)
    AS = aS * (2 - aS)
    BS = (1 - aS) * ((2 - aS) * e1s - e2s)
    return (BS - BF) / (AF - AS)


def verdict_at(i, downtrend, compressed, volOk, recentCrossUp, priceUp, regimeBull, extended) -> str:
    """Albero decisionale identico al Pine Script."""
    if bool(downtrend.iloc[i]):
        return "EVITA"
    if bool(compressed.iloc[i]) and not bool(volOk.iloc[i]):
        return "EVITA"
    if bool(recentCrossUp.iloc[i]) and bool(priceUp.iloc[i]) and bool(volOk.iloc[i]):
        return "COMPRA"
    if (not bool(regimeBull.iloc[i])) and bool(compressed.iloc[i]):
        return "ASPETTA"
    if bool(recentCrossUp.iloc[i]) and bool(priceUp.iloc[i]) and not bool(volOk.iloc[i]):
        return "VALUTA"
    if bool(extended.iloc[i]) and bool(regimeBull.iloc[i]):
        return "VALUTA"
    return "VALUTA"


def analyze(
    df: pd.DataFrame,
    fast: int = 20,
    slow: int = 50,
    vol_len: int = 20,
    comp_thr: float = 0.4,
    exp_thr: float = 1.2,
    fresh_bars: int = 6,
) -> dict:
    """
    Calcola tutti i segnali sul DataFrame OHLCV.
    Ritorna lo stato dell'ULTIMA candela + le serie complete (chiave 'series').
    """
    if df is None or len(df) < max(slow, vol_len) + 5:
        raise ValueError("Storico insufficiente per il calcolo.")

    df = df.copy()
    close = df["Close"].astype(float)
    volume = df["Volume"].astype(float)

    demaFast, e1f, e2f = compute_dema(close, fast)
    demaSlow, e1s, e2s = compute_dema(close, slow)
    trigger = trigger_price(e1f, e2f, e1s, e2s, fast, slow)

    spread = demaFast - demaSlow
    spreadPct = spread / close * 100.0
    velo = spread.diff().rolling(3).mean()
    conv = (spread / velo) < 0  # linee in convergenza
    barsToCross = (spread / velo).abs().where(conv)

    volSma = volume.rolling(vol_len).mean()
    regimeBull = demaFast > demaSlow
    priceUp = close > demaSlow
    volOk = volume > volSma
    compressed = spreadPct.abs() < comp_thr
    extended = spreadPct > exp_thr
    downtrend = (~regimeBull) & (close < demaSlow)
    crossUp = regimeBull & (demaFast.shift(1) <= demaSlow.shift(1))
    bs_cross = barssince(crossUp)
    recentCrossUp = regimeBull & (bs_cross <= fresh_bars)

    verdicts = pd.Series(
        [verdict_at(i, downtrend, compressed, volOk, recentCrossUp, priceUp, regimeBull, extended)
         for i in range(len(df))],
        index=df.index,
    )

    series = df.copy()
    series["demaFast"] = demaFast
    series["demaSlow"] = demaSlow
    series["trigger"] = trigger
    series["spreadPct"] = spreadPct
    series["verdict"] = verdicts

    last = -1
    btc = barsToCross.iloc[last]
    return {
        "last_price": float(close.iloc[last]),
        "demaFast": float(demaFast.iloc[last]),
        "demaSlow": float(demaSlow.iloc[last]),
        "trigger": float(trigger.iloc[last]),
        "spreadPct": float(spreadPct.iloc[last]),
        "compressed": bool(compressed.iloc[last]),
        "extended": bool(extended.iloc[last]),
        "regimeBull": bool(regimeBull.iloc[last]),
        "priceUp": bool(priceUp.iloc[last]),
        "volOk": bool(volOk.iloc[last]),
        "barsToCross": (None if pd.isna(btc) else round(float(btc), 1)),
        "verdict": str(verdicts.iloc[last]),
        "series": series,
    }
