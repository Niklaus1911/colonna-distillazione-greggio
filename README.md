# C-101 – Colonna di distillazione atmosferica greggio, 50 000 BPSD

Progetto CAD parametrico completo: modello 3D, tavole costruttive quotate, sagome di taglio 1:1, relazione di calcolo, distinta materiali e piano dei controlli.

![Vista generale](output/render/01_vista_generale.png)

> **Stato: emesso per approvazione, non per costruzione.** I dati di processo e di sito sono ipotesi tipiche, non dati forniti dal committente. Prima di ordinare materiali o costruire vanno chiusi i 14 punti aperti (HOLD) elencati in [C-101-DOC-001](output/documenti/C-101-DOC-001_specifica_ipotesi_e_hold.pdf), con verifica e firma di un ingegnere abilitato e dell'Organismo Notificato PED.

## Dati principali

| | |
|---|---|
| Diametri interni | 4800 mm (rettifica e flash), 4200 mm (stripping), cono 30° |
| Altezza | 39,16 m fra le tangenti, 47,2 m in totale |
| Spessori | 34 mm fondo e supporto, 26 mm parte bassa, 16 mm parte alta |
| Piatti | 45 a valvole V-1, 2 passi |
| Progetto | 3,5 bar(g) e vuoto pieno; 250 / 360 / 400 °C |
| Materiali | SA-516 Gr. 70N, placcatura 410S e Monel 400 |
| Masse | 220 t al montaggio, 348 t in esercizio, 965 t in prova idraulica |

## Che cosa c'è

| Cartella | Contenuto |
|---|---|
| `output/disegni` | 9 tavole A0/A1 in PDF e DXF, con quote native |
| `output/dxf_taglio` | 94 sagome 1:1 in mm, un file per pezzo, con materiale, spessore e quantità |
| `output/step` | Assieme completo, 6 sottoassiemi, dettaglio di due piatti con valvole (i file grandi sono in zip) |
| `output/documenti` | DOC-001 specifica e HOLD, CAL-001 calcoli, ITP-001 fabbricazione e controlli, BOM-001 distinta |
| `output/render` | 8 viste del modello |
| `output/web` | Visualizzatore 3D per browser, con sezione, livelli e misure (va aperto da un server web, per esempio `python -m http.server`) |
| `cdu` | Codice sorgente |
| `tests` | Prove automatiche |

Nei DXF di taglio il layer `MARCATURA` si traccia e non si taglia. Le dimensioni sono finite: sovrametalli, cianfrini e compensazione del taglio li aggiunge l'officina.

## Modificare il progetto

Tutta la geometria nasce da `cdu/design.py`; portate e rese stanno in `cdu/process.py`, vento e sisma in `SITE` dentro `cdu/mechanical.py`. Dopo una modifica:

```bash
pip install -r requirements.txt     # Python 3.11 o successivo
python -m cdu.build                 # rigenera e controlla tutto, alcuni minuti
python -m cdu.build --rapido        # solo calcoli, tavole, taglio e documenti
python -m pytest tests
```

`cdu.build` si ferma con errore se una verifica di calcolo fallisce, se un solido non è valido o se due parti si compenetrano. Su Linux servono i font Liberation e, per le viste, `libegl1` e `libgl1-mesa-dri`.

## Limiti

- Il calcolo usa formule di codice programmate qui, non un software certificato. Tensioni ammissibili e Code Case 2286 vanno confrontati con le edizioni vigenti (HOLD 7).
- Il bilancio di processo è un metodo semplificato: serve la simulazione rigorosa con il greggio reale (HOLD 1).
- Non sono progettati fondazione, tubazioni collegate, valvole di sicurezza, strumentazione e impianto elettrico.
- Nel modello saldature, clip e bulloni interni non sono solidi: sono definiti sulle tavole.
- Margini stretti: vuoto fra gli anelli 29610 e 35810 al 99 % di utilizzo; flooding 78 % contro il limite dell'80 %.
