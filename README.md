# 📲 DEMA Scanner Lite

Versione leggera per il telefono, da pubblicare gratis su **Streamlit Community Cloud**.

Cosa fa: solo lo **Scanner** DEMA, con parametri fissi. Mostra per ogni titolo della
tua lista il verdetto `COMPRA / ASPETTA / VALUTA / EVITA` e il prezzo trigger.

- Parametri fissi: DEMA 20/50, media volume 20, spread compresso 0.40%, esteso 1.20%, incrocio fresco 6 barre.
- La watchlist resta **salvata nella memoria del browser** del telefono (persiste tra una visita e l'altra).
- Aggiunta del singolo ticker, rimozione, **import/export** della lista in JSON.
- Timeframe: **1h / 4h / 1d**.
- Niente grafici, niente diario: tutto qui sta in una schermata.

---

## File da mettere nel repository

Tutti nella stessa cartella (la radice del repo):

- `app.py`
- `dema_engine.py`
- `config_io.py`
- `requirements.txt`
- `watchlist.json` (facoltativo: lista iniziale)

---

## Pubblicazione (una volta sola)

1. **Crea un repository su GitHub** (può essere privato) e carica i file qui sopra.
   Da telefono o PC: su github.com → *New repository* → poi *Add file → Upload files*.
2. Vai su **share.streamlit.io** e accedi con GitHub.
3. **Create app → Deploy a public app from GitHub**.
4. Seleziona il tuo repository, branch `main`, e come *Main file path* scrivi `app.py`.
5. **Deploy**. Dopo un paio di minuti ottieni un indirizzo tipo
   `https://tuonome-dema.streamlit.app`.

## Sul telefono

Apri quell'indirizzo nel browser del telefono e **aggiungilo alla schermata Home**
(Safari: *Condividi → Aggiungi a Home*; Chrome: *⋮ → Aggiungi a schermata Home*).
Così parte come un'app, a tutto schermo.

---

## La memoria della lista

La watchlist viene salvata nella memoria del browser (localStorage): se chiudi e
riapri, la ritrovi. Vale **per quel browser su quel telefono**.

Per non perderla mai o per spostarla su un altro dispositivo usa **«⬇️ Esporta lista»**:
scarichi un file `watchlist.json` che poi puoi reimportare con **«⬆️ Importa»**.
L'import accetta sia una lista semplice `["PST.MI", "TPRO.MI"]` sia i file con la
chiave `watchlist` o `tickers`.

> Nota: su Streamlit Cloud il disco del server si azzera ai riavvii, perciò la memoria
> NON sta sul server ma nel tuo browser. Per questo l'export JSON è il backup vero.

---

## Aggiornare i titoli "di default"

Il file `watchlist.json` nel repo è solo la lista iniziale (quando il browser non ha
ancora nulla in memoria). Per cambiarla, modifica quel file su GitHub: al primo avvio
su un browser pulito userà la nuova lista.

## Avvio in locale (facoltativo)

```bash
pip install -r requirements.txt
streamlit run app.py
```
