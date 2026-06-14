"""
Import/export della watchlist (lista ticker + impostazioni) in formato JSON.

Logica pura, senza Streamlit: validabile e testabile da sola.
"""
from __future__ import annotations

import json
from datetime import datetime

INTERVAL_OPTIONS = ["4h", "1h", "1d"]
PERIOD_OPTIONS = ["1mo", "3mo", "6mo", "1y", "2y"]
INT_RANGES = {"fast": (2, 200), "slow": (3, 400), "vol_len": (2, 200), "fresh_bars": (1, 50)}
FLOAT_RANGES = {"comp_thr": (0.05, 5.0), "exp_thr": (0.1, 10.0)}
ALLOWED_SETTINGS = set(INT_RANGES) | set(FLOAT_RANGES) | {"interval", "period"}


def parse_tickers(text: str) -> list[str]:
    """Da testo (un ticker per riga) a lista pulita: trim, MAIUSCOLO, senza duplicati."""
    seen, out = set(), []
    for line in str(text).splitlines():
        t = line.strip().upper()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def build_config(tickers: list[str], settings: dict) -> dict:
    """Costruisce l'oggetto da esportare."""
    return {
        "app": "DEMA Trigger Scanner",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "tickers": list(tickers),
        "settings": {k: settings[k] for k in settings if k in ALLOWED_SETTINGS},
    }


def export_json(tickers: list[str], settings: dict) -> str:
    """Stringa JSON pronta per il download."""
    return json.dumps(build_config(tickers, settings), indent=2, ensure_ascii=False)


def _clamp_settings(raw: dict) -> dict:
    """Tiene solo le impostazioni note e le riporta dentro gli intervalli validi."""
    out: dict = {}
    for k, v in (raw or {}).items():
        if k == "interval" and v in INTERVAL_OPTIONS:
            out[k] = v
        elif k == "period" and v in PERIOD_OPTIONS:
            out[k] = v
        elif k in INT_RANGES:
            try:
                lo, hi = INT_RANGES[k]
                out[k] = min(max(int(v), lo), hi)
            except (TypeError, ValueError):
                pass
        elif k in FLOAT_RANGES:
            try:
                lo, hi = FLOAT_RANGES[k]
                out[k] = min(max(float(v), lo), hi)
            except (TypeError, ValueError):
                pass
    return out


def _extract_tickers(data: dict):
    """Trova la lista di ticker sotto vari nomi di campo comuni (case-insensitive).
    In mancanza, usa la prima lista di stringhe presente nell'oggetto."""
    lower = {k.lower(): k for k in data if isinstance(k, str)}
    for cand in ("tickers", "watchlist", "symbols", "list", "tickerlist", "stocks"):
        if cand in lower:
            v = data[lower[cand]]
            if isinstance(v, list):
                return v
    # fallback: la prima lista di stringhe che incontro (esclusi eventuali altri campi)
    for key, v in data.items():
        if key != "settings" and isinstance(v, list) and all(isinstance(x, str) for x in v):
            return v
    return []


def parse_import(data) -> tuple[list[str], dict]:
    """
    Interpreta un file importato. Accetta:
      - una stringa/bytes JSON, oppure un oggetto Python gia' decodificato;
      - una semplice lista di ticker  ["PST.MI", "TPRO.MI"];
      - un oggetto con la lista sotto "tickers", "watchlist", "symbols", "list"...
        ed eventuali "settings": {...}.
    Ritorna (tickers_puliti, impostazioni_validate).
    """
    if isinstance(data, (str, bytes, bytearray)):
        data = json.loads(data)

    if isinstance(data, list):
        tickers, settings = data, {}
    elif isinstance(data, dict):
        tickers = _extract_tickers(data)
        settings = data.get("settings", {})
    else:
        raise ValueError("formato JSON non riconosciuto (attesa una lista o un oggetto)")

    if not isinstance(tickers, list):
        raise ValueError("la lista dei ticker non e' valida")
    if not isinstance(settings, dict):
        settings = {}

    tickers = parse_tickers("\n".join(str(t) for t in tickers))
    return tickers, _clamp_settings(settings)
