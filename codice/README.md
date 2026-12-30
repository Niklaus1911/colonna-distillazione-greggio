# Codice del progetto C-101

Programma Python che genera modello, tavole, sagome, calcoli e documenti. I file prodotti finiscono nelle cartelle numerate del livello superiore.

## Avvio

Da questa cartella, con Python 3.11 o successivo:

```bash
pip install -r requirements.txt
python -m cdu.build                 # rigenera e controlla tutto, alcuni minuti
python -m cdu.build --rapido        # solo calcoli, documenti, taglio, tavole e distinta
python -m pytest tests
```

Su Linux servono i font Liberation e, per le immagini, `libegl1` e `libgl1-mesa-dri`. Con la variabile `C101_OUT=/altra/cartella` i file si generano altrove, senza toccare quelli consegnati.

`cdu.build` termina con errore se una verifica di calcolo fallisce, se un solido non è valido o se due parti si compenetrano.

## Dove modificare

| Per cambiare | Modifica |
|---|---|
| Diametri, quote, spessori, bocchelli, piattaforme | `cdu/design.py` |
| Portate, rese, temperature | `cdu/process.py` |
| Vento e sisma | `SITE` in `cdu/mechanical.py` |
| HOLD, tolleranze, piano dei controlli | `cdu/model_data.py` |

## Moduli

| Modulo di `cdu` | Compito |
|---|---|
| `design`, `trays`, `std` | Geometria, piatti, flange e tiranti |
| `process`, `mechanical` | Bilancio e idraulica, verifiche di resistenza |
| `model`, `check3d`, `clash` | Modello 3D, validità dei solidi, interferenze |
| `drawings`, `sheet`, `cutting` | Tavole e sagome di taglio |
| `bom`, `docs`, `model_data` | Distinta e documenti |
| `export3d`, `render`, `web` | STEP, viste, visualizzatore |
| `paths`, `build` | Cartelle di consegna, avvio di tutte le fasi |
