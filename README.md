# C-101 – Colonna di distillazione atmosferica greggio

Progetto CAD completo di una colonna da 50 000 barili al giorno: modello 3D, tavole costruttive, sagome di taglio, calcoli, distinta materiali e piano dei controlli.

> **Stato: emesso per approvazione, non per costruzione.** I dati di processo e di sito sono ipotesi tipiche, non dati forniti dal committente. Prima di ordinare materiali o costruire vanno chiusi i [14 punti aperti](#punti-aperti-hold), con verifica e firma di un ingegnere abilitato e dell'Organismo Notificato PED.

<p>
  <img src="5_immagini/01_vista_generale.png" alt="Vista generale" height="520">
  <img src="5_immagini/02_sezione_generale.png" alt="Sezione generale" height="520">
</p>

## Dove trovo…

| Se cerchi | Apri |
|---|---|
| Ipotesi, specifica e punti aperti | [Specifica (DOC-001)](1_documenti/C-101-DOC-001_specifica_ipotesi_e_hold.pdf) |
| I calcoli | [Relazione di calcolo (CAL-001)](1_documenti/C-101-CAL-001_relazione_di_calcolo.pdf) |
| Come si fabbrica e si controlla | [Fabbricazione e controlli (ITP-001)](1_documenti/C-101-ITP-001_fabbricazione_e_piano_dei_controlli.pdf) |
| Materiali, quantità e masse | [Distinta (BOM-001)](1_documenti/C-101-BOM-001_distinta_materiali.xlsx) |
| Il disegno d'insieme | [Tavola 101](2_tavole/pdf/C-101-101_assieme_generale.pdf) |
| Un pezzo da tagliare | [Elenco delle sagome](4_taglio/README.md) |
| Il modello per un programma CAD | [Assieme STEP](3_modello_3d/C-101-00_assieme_completo.step.zip) |
| Il codice che genera tutto | [codice](codice/README.md) |

## Cartelle

```
1_documenti/        specifica, calcoli, piano dei controlli, distinta
2_tavole/           9 tavole A0/A1: pdf/ da stampare, dxf/ da aprire nel CAD
3_modello_3d/       STEP: assieme, 6 sottoassiemi, dettaglio di due piatti
4_taglio/           94 sagome DXF 1:1, divise per tipo di pezzo
5_immagini/         8 viste del modello
6_visualizzatore/   modello 3D da vedere nel browser
codice/             programma Python che genera tutto, con le prove
```

## Tavole

| N. | Titolo | | |
|---|---|---|---|
| 101 | Assieme generale | [PDF](2_tavole/pdf/C-101-101_assieme_generale.pdf) | [DXF](2_tavole/dxf/C-101-101_assieme_generale.dxf) |
| 102 | Sviluppo virole e mappa saldature | [PDF](2_tavole/pdf/C-101-102_sviluppo_virole_e_mappa_saldature.pdf) | [DXF](2_tavole/dxf/C-101-102_sviluppo_virole_e_mappa_saldature.dxf) |
| 103 | Fondi, cono e giunzioni | [PDF](2_tavole/pdf/C-101-103_fondi_cono_e_giunzioni.pdf) | [DXF](2_tavole/dxf/C-101-103_fondi_cono_e_giunzioni.dxf) |
| 104 | Bocchelli e passi d'uomo | [PDF](2_tavole/pdf/C-101-104_bocchelli_e_passi_uomo.pdf) | [DXF](2_tavole/dxf/C-101-104_bocchelli_e_passi_uomo.dxf) |
| 105 | Mantello di supporto e ancoraggio | [PDF](2_tavole/pdf/C-101-105_mantello_di_supporto_e_ancoraggio.pdf) | [DXF](2_tavole/dxf/C-101-105_mantello_di_supporto_e_ancoraggio.dxf) |
| 106 | Piatti a valvole, ID 4800 | [PDF](2_tavole/pdf/C-101-106_piatti_a_valvole_id_4800.pdf) | [DXF](2_tavole/dxf/C-101-106_piatti_a_valvole_id_4800.dxf) |
| 107 | Piatti a valvole, ID 4200 | [PDF](2_tavole/pdf/C-101-107_piatti_a_valvole_id_4200.pdf) | [DXF](2_tavole/dxf/C-101-107_piatti_a_valvole_id_4200.dxf) |
| 108 | Interni speciali | [PDF](2_tavole/pdf/C-101-108_interni_speciali.pdf) | [DXF](2_tavole/dxf/C-101-108_interni_speciali.dxf) |
| 109 | Piattaforme, scale e sollevamento | [PDF](2_tavole/pdf/C-101-109_piattaforme_scale_e_sollevamento.pdf) | [DXF](2_tavole/dxf/C-101-109_piattaforme_scale_e_sollevamento.dxf) |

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

## Ipotesi di partenza

| Voce | Valore assunto |
|---|---|
| Greggio | tipo Arabian Light, 33,4 °API, 331 m³/h |
| Pumparound | kero 6,4 MW, LGO 6,4 MW, HGO 5,3 MW |
| Vento | 25 m/s, categoria di esposizione II |
| Sisma | ag 0,10 g, suolo C, fattore di struttura 1,5 |
| Codici | ASME VIII Div. 1 e Code Case 2286, ASME B16.5 / B16.47 A, NTC 2018, EN 1991-1-4, PED 2014/68/UE |

## Vedere il modello nel browser

```bash
cd 6_visualizzatore
python -m http.server 8000
```

Poi apri <http://localhost:8000>. Serve internet, perché la libreria 3D si carica da un CDN. Le misure sono indicative: per le quote valgono tavole e STEP.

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
