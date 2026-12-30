# C-101 – Colonna di distillazione atmosferica greggio, 50 000 BPSD

Progetto CAD parametrico completo: modello 3D, tavole costruttive quotate, sagome di taglio 1:1, relazione di calcolo, distinta materiali e piano dei controlli.

<p>
  <img src="output/render/01_vista_generale.png" alt="Vista generale" height="520">
  <img src="output/render/02_sezione_generale.png" alt="Sezione generale" height="520">
</p>

> **Stato: emesso per approvazione, non per costruzione.** I dati di processo e di sito sono ipotesi tipiche, non dati forniti dal committente. Prima di ordinare materiali o costruire vanno chiusi i [14 punti aperti](#punti-aperti-hold), con verifica e firma di un ingegnere abilitato e dell'Organismo Notificato PED.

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

### Ipotesi di partenza

| Voce | Valore assunto |
|---|---|
| Greggio | tipo Arabian Light, 33,4 °API, 331 m³/h |
| Pumparound | kero 6,4 MW, LGO 6,4 MW, HGO 5,3 MW |
| Vento | 25 m/s, categoria di esposizione II |
| Sisma | ag 0,10 g, suolo C, fattore di struttura 1,5 |
| Codici | ASME VIII Div. 1 e Code Case 2286, ASME B16.5 / B16.47 A, NTC 2018, EN 1991-1-4, PED 2014/68/UE |

## Che cosa c'è

| Cartella | Contenuto |
|---|---|
| `output/disegni` | 9 tavole A0/A1 in PDF e DXF, con quote native |
| `output/dxf_taglio` | 94 sagome 1:1 in mm, un file per pezzo, con materiale, spessore e quantità |
| `output/step` | Assieme completo, 6 sottoassiemi, dettaglio di due piatti con valvole (i file grandi sono in zip) |
| `output/documenti` | DOC-001 specifica e HOLD, CAL-001 calcoli, ITP-001 fabbricazione e controlli, BOM-001 distinta |
| `output/render` | 8 viste del modello |
| `output/web` | Visualizzatore 3D per browser, con sezione, livelli e misure |
| `cdu` | Codice sorgente |
| `tests` | Prove automatiche |

### Tavole

| N. | Titolo | | |
|---|---|---|---|
| 101 | Assieme generale | [PDF](output/disegni/pdf/C-101-101_assieme_generale.pdf) | [DXF](output/disegni/dxf/C-101-101_assieme_generale.dxf) |
| 102 | Sviluppo virole e mappa saldature | [PDF](output/disegni/pdf/C-101-102_sviluppo_virole_e_mappa_saldature.pdf) | [DXF](output/disegni/dxf/C-101-102_sviluppo_virole_e_mappa_saldature.dxf) |
| 103 | Fondi, cono e giunzioni | [PDF](output/disegni/pdf/C-101-103_fondi_cono_e_giunzioni.pdf) | [DXF](output/disegni/dxf/C-101-103_fondi_cono_e_giunzioni.dxf) |
| 104 | Bocchelli e passi d'uomo | [PDF](output/disegni/pdf/C-101-104_bocchelli_e_passi_uomo.pdf) | [DXF](output/disegni/dxf/C-101-104_bocchelli_e_passi_uomo.dxf) |
| 105 | Mantello di supporto e ancoraggio | [PDF](output/disegni/pdf/C-101-105_mantello_di_supporto_e_ancoraggio.pdf) | [DXF](output/disegni/dxf/C-101-105_mantello_di_supporto_e_ancoraggio.dxf) |
| 106 | Piatti a valvole, ID 4800 | [PDF](output/disegni/pdf/C-101-106_piatti_a_valvole_id_4800.pdf) | [DXF](output/disegni/dxf/C-101-106_piatti_a_valvole_id_4800.dxf) |
| 107 | Piatti a valvole, ID 4200 | [PDF](output/disegni/pdf/C-101-107_piatti_a_valvole_id_4200.pdf) | [DXF](output/disegni/dxf/C-101-107_piatti_a_valvole_id_4200.dxf) |
| 108 | Interni speciali | [PDF](output/disegni/pdf/C-101-108_interni_speciali.pdf) | [DXF](output/disegni/dxf/C-101-108_interni_speciali.dxf) |
| 109 | Piattaforme, scale e sollevamento | [PDF](output/disegni/pdf/C-101-109_piattaforme_scale_e_sollevamento.pdf) | [DXF](output/disegni/dxf/C-101-109_piattaforme_scale_e_sollevamento.dxf) |

### Documenti

- [DOC-001](output/documenti/C-101-DOC-001_specifica_ipotesi_e_hold.pdf): specifica, ipotesi e HOLD
- [CAL-001](output/documenti/C-101-CAL-001_relazione_di_calcolo.pdf): relazione di calcolo, 380 verifiche
- [ITP-001](output/documenti/C-101-ITP-001_fabbricazione_e_piano_dei_controlli.pdf): sequenza di fabbricazione, saldatura, tolleranze, controlli
- [BOM-001](output/documenti/C-101-BOM-001_distinta_materiali.xlsx): distinta materiali

### Taglio

Nei DXF di taglio il layer `MARCATURA` si traccia e non si taglia. Le dimensioni sono finite: sovrametalli, cianfrini e compensazione del taglio li aggiunge l'officina.

## Vedere il modello nel browser

```bash
cd output/web
python -m http.server 8000
```

Poi apri <http://localhost:8000>. Serve la connessione a internet, perché la libreria 3D si carica da un CDN. Si può ruotare, tagliare in sezione, cercare e isolare le parti e misurare; le misure sono indicative, per le quote valgono tavole e STEP.

## Modificare il progetto

Tutta la geometria nasce da `cdu/design.py`; portate e rese stanno in `cdu/process.py`, vento e sisma in `SITE` dentro `cdu/mechanical.py`. Dopo una modifica:

```bash
pip install -r requirements.txt     # Python 3.11 o successivo
python -m cdu.build                 # rigenera e controlla tutto, alcuni minuti
python -m cdu.build --rapido        # solo calcoli, tavole, taglio e documenti
python -m pytest tests
```

`cdu.build` termina con errore se una verifica di calcolo fallisce, se un solido non è valido o se due parti si compenetrano. Su Linux servono i font Liberation e, per le viste, `libegl1` e `libgl1-mesa-dri`.

| Modulo di `cdu` | Compito |
|---|---|
| `design`, `trays`, `std` | Geometria, piatti, flange e tiranti |
| `process`, `mechanical` | Bilancio e idraulica, verifiche di resistenza |
| `model`, `check3d`, `clash` | Modello 3D, validità dei solidi, interferenze |
| `drawings`, `sheet`, `cutting` | Tavole e sagome di taglio |
| `bom`, `docs`, `model_data` | Distinta e documenti |
| `export3d`, `render`, `web` | STEP, viste, visualizzatore |

## Punti aperti (HOLD)

| N. | Punto | Che cosa serve |
|---|---|---|
| 1 | Simulazione di processo | Analisi (assay) del greggio reale e simulazione rigorosa con casi estivo, invernale, 60 % e 110 % del carico |
| 2 | Ingresso bifase N12 | Frazione vaporizzata, densità e velocità nella transfer line; verifica della quantità di moto sulla tromba |
| 3 | Dati di sito | Coordinate, zona di vento, categoria di esposizione, pericolosità sismica, classe d'uso e suolo |
| 4 | Fondazione e ancoraggio | Relazione geotecnica, progetto del plinto, lunghezza e piastra dei tirafondi, rigidezza rotazionale minima |
| 5 | Carichi sui bocchelli | Analisi di flessibilità delle tubazioni; verifica locale WRC 537/297 o FEM |
| 6 | Sollevamento e trasporto | Piano della ditta di montaggio, verifica locale dei golfari, trasporto in un pezzo o in sezioni |
| 7 | Valori di codice | Confronto di tensioni ammissibili, formule Code Case 2286, dimensioni e rating delle flange con le edizioni vigenti; ricalcolo indipendente con software riconosciuto |
| 8 | Conformità PED | Scelta dell'Organismo Notificato, approvazione dei materiali ASME (PMA o equivalenti EN 10028), punti di ispezione |
| 9 | Trattamento termico (PWHT) | Decisione in base al servizio (H2S umido, ammine) e alla compatibilità con la placcatura 410S |
| 10 | Fornitore dei piatti | Conferma di idraulica, valvole, giochi e garanzie di prestazione; disegni di officina dei piatti |
| 11 | Protezione da sovrapressione | Scenari di scarico, taglia e posizione delle PSV, HAZOP e livelli SIL |
| 12 | Corrosione | TAN, zolfo, sali e cloruri, dosaggio di ammina e inibitore; verifica dei confini di placcatura e della resistenza HIC |
| 13 | Interfacce | Orientamenti definitivi di bocchelli, scale e piattaforme rispetto a tubazioni e strumenti; tubazioni aderenti e supporti |
| 14 | Verifica e firma | Controllo e firma dei calcoli e dei disegni da ingegnere abilitato |

## Limiti

- Il calcolo usa formule di codice programmate qui, non un software certificato. Tensioni ammissibili e Code Case 2286 vanno confrontati con le edizioni vigenti (HOLD 7).
- Il bilancio di processo è un metodo semplificato: serve la simulazione rigorosa con il greggio reale (HOLD 1).
- Non sono progettati fondazione, tubazioni collegate, valvole di sicurezza, strumentazione e impianto elettrico.
- Nel modello saldature, clip e bulloni interni non sono solidi: sono definiti sulle tavole.
- Margini stretti: vuoto fra gli anelli 29610 e 35810 al 99 % di utilizzo; flooding 78 % contro il limite dell'80 %.
