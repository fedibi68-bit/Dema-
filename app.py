"""
📲 DEMA Trigger Scanner — LITE (mobile)

Versione leggera, pensata per il telefono via GitHub + Streamlit Community Cloud.
- Solo lo Scanner (niente diario, niente grafici).
- Parametri FISSI (quelli di default): DEMA 20/50, media volume 20,
  spread compresso 0.40%, spread esteso 1.20%, incrocio fresco 6 barre.
- La watchlist resta in MEMORIA DEL BROWSER (persiste sul telefono).
- Import / export della lista in JSON + aggiunta del singolo ticker.
- Timeframe selezionabile: 1h / 4h / 1d.
"""
import json

import pandas as pd
import streamlit as st

from dema_engine import analyze
from config_io import parse_tickers, parse_import

# ── Parametri FISSI (default) ──
FAST, SLOW, VOL_LEN = 20, 50, 20
COMP_THR, EXP_THR, FRESH_BARS = 0.40, 1.20, 6
LISTA_DEFAULT = ["PST.MI", "TPRO.MI"]
LS_KEY = "dema_lite_watchlist"

VERDICT_COLOR = {"COMPRA": "#16a34a", "ASPETTA": "#f59e0b", "VALUTA": "#3b82f6", "EVITA": "#dc2626"}
VERDICT_RANK = {"COMPRA": 0, "ASPETTA": 1, "VALUTA": 2, "EVITA": 3}

st.set_page_config(page_title="Dema", page_icon="📲", layout="centered")


# ─────────── Memoria del browser (con fallback) ───────────
@st.cache_resource
def _get_local_storage():
    """Istanza unica del gestore di localStorage; None se non disponibile."""
    try:
        from streamlit_local_storage import LocalStorage
        return LocalStorage()
    except Exception:
        return None


def carica_lista() -> list:
    """Legge la watchlist: prima la sessione, poi la memoria del browser, infine il default."""
    if "watchlist" in st.session_state:
        return st.session_state["watchlist"]
    ls = _get_local_storage()
    salvata = None
    if ls is not None:
        try:
            raw = ls.getItem(LS_KEY)
            if raw:
                salvata = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            salvata = None
    lista = salvata if isinstance(salvata, list) and salvata else list(LISTA_DEFAULT)
    st.session_state["watchlist"] = lista
    return lista


def salva_lista(lista: list) -> None:
    """Salva la watchlist in sessione e nella memoria del browser."""
    st.session_state["watchlist"] = lista
    ls = _get_local_storage()
    if ls is not None:
        try:
            ls.setItem(LS_KEY, json.dumps(lista), key=f"set_{LS_KEY}")
        except Exception:
            pass


# ─────────── Dati ───────────
@st.cache_data(ttl=300, show_spinner=False)
def fetch(ticker: str, interval: str, period: str):
    import yfinance as yf
    base = {"1d": "1d", "1h": "60m", "4h": "60m"}[interval]
    if base == "60m" and period in ("2y", "5y"):
        period = "1y"
    df = yf.download(ticker, period=period, interval=base, auto_adjust=False, progress=False)
    if df is None or df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    if interval == "4h":
        agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
        df = df.resample("4h").agg(agg).dropna()
    return df


# ════════════════════════ UI ════════════════════════
st.title("📲 DEMA Scanner Lite")
st.caption(f"DEMA {FAST}/{SLOW} · parametri fissi · la tua lista resta salvata sul telefono.")

lista = carica_lista()

# ── Timeframe + storico ──
c1, c2 = st.columns(2)
interval = c1.selectbox("Timeframe", ["1h", "4h", "1d"], index=1)
period = c2.selectbox("Storico", ["1mo", "3mo", "6mo", "1y"], index=2)

# ── Gestione watchlist ──
with st.expander(f"🗂️ La mia lista ({len(lista)} titoli)", expanded=(len(lista) == 0)):
    # aggiungi singolo ticker
    ac1, ac2 = st.columns([3, 1])
    nuovo = ac1.text_input("Aggiungi un ticker", placeholder="es. ENI.MI, NVDA…",
                           key="add_one", label_visibility="collapsed").strip().upper()
    if ac2.button("➕ Aggiungi", use_container_width=True):
        if not nuovo:
            st.warning("Scrivi prima un ticker.")
        elif nuovo in lista:
            st.info(f"{nuovo} è già in lista.")
        else:
            salva_lista(lista + [nuovo])
            st.success(f"{nuovo} aggiunto.")
            st.rerun()

    # rimuovi
    if lista:
        togli = st.multiselect("Rimuovi titoli", lista, key="rimuovi")
        if togli and st.button("🗑️ Rimuovi selezionati", use_container_width=True):
            salva_lista([t for t in lista if t not in togli])
            st.rerun()

    st.divider()

    # import / export
    ie1, ie2 = st.columns(2)
    ie1.download_button("⬇️ Esporta lista", data=json.dumps(lista, ensure_ascii=False, indent=2),
                        file_name="watchlist.json", mime="application/json",
                        use_container_width=True)
    up = ie2.file_uploader("⬆️ Importa", type=["json"], key="imp", label_visibility="collapsed")
    if up is not None:
        uid = getattr(up, "file_id", None) or f"{up.name}:{up.size}"
        if st.session_state.get("_imp_id") != uid:
            st.session_state["_imp_id"] = uid
            try:
                tickers, _ = parse_import(up.getvalue())
                if tickers:
                    salva_lista(tickers)
                    st.success(f"Importati {len(tickers)} titoli.")
                    st.rerun()
                else:
                    st.warning("Nessun ticker valido nel file.")
            except Exception as e:  # noqa: BLE001
                st.error(f"File non valido: {e}")

    st.caption("La lista è salvata nella memoria di questo browser. L'export JSON è il "
               "backup per cambiare telefono o non perderla mai.")

st.divider()

# ── Scansione ──
if not lista:
    st.info("Lista vuota: aggiungi qualche titolo qui sopra.")
    st.stop()

if st.button("🔄 Cerca segnali", type="primary", use_container_width=True):
    rows, errors = [], []
    prog = st.progress(0.0)
    for k, tk in enumerate(lista):
        try:
            df = fetch(tk, interval, period)
            if df is None:
                errors.append(tk)
                continue
            r = analyze(df, fast=FAST, slow=SLOW, vol_len=VOL_LEN,
                        comp_thr=COMP_THR, exp_thr=EXP_THR, fresh_bars=FRESH_BARS)
            rows.append({"Ticker": tk, "Verdetto": r["verdict"],
                         "Prezzo": round(r["last_price"], 2),
                         "Trigger": round(r["trigger"], 2),
                         "Spread %": round(r["spreadPct"], 2)})
        except Exception:  # noqa: BLE001
            errors.append(tk)
        prog.progress((k + 1) / len(lista))
    prog.empty()
    st.session_state["scan_rows"] = rows
    st.session_state["scan_errors"] = errors

rows = st.session_state.get("scan_rows")
if rows is not None:
    if rows:
        table = pd.DataFrame(rows)
        table["_r"] = table["Verdetto"].map(VERDICT_RANK).fillna(9)
        table = table.sort_values(["_r", "Spread %"]).drop(columns="_r").reset_index(drop=True)

        cc = st.columns(4)
        for c, v in zip(cc, ["COMPRA", "ASPETTA", "VALUTA", "EVITA"]):
            n = int((table["Verdetto"] == v).sum())
            c.markdown(
                f"<div style='text-align:center;padding:6px;border-radius:8px;"
                f"background:{VERDICT_COLOR[v]}22;border:1px solid {VERDICT_COLOR[v]}'>"
                f"<div style='font-size:20px;font-weight:700;color:{VERDICT_COLOR[v]}'>{n}</div>"
                f"<div style='font-size:11px;color:{VERDICT_COLOR[v]}'>{v}</div></div>",
                unsafe_allow_html=True)

        def color_v(val):
            c = VERDICT_COLOR.get(val, "#666")
            return f"background-color:{c};color:white;font-weight:700;text-align:center;"

        st.dataframe(table.style.map(color_v, subset=["Verdetto"]),
                     use_container_width=True, hide_index=True)
    else:
        st.warning("Nessun titolo analizzabile.")

    err = st.session_state.get("scan_errors")
    if err:
        st.caption("Non scaricati: " + ", ".join(err) + " — riprova fra poco.")
else:
    st.info("Premi «Cerca segnali» per analizzare la tua lista.")

st.divider()
st.caption("Trigger = prezzo a cui la prossima candela incrocia le DEMA. Il 4h è ricostruito dai "
           "dati 60m di Yahoo. Strumento di lettura, non un consiglio.")
