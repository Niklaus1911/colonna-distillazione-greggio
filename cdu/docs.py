"""Documenti PDF: specifica + ipotesi + HOLD (DOC-001), relazione di calcolo (CAL-001), piano di fabbricazione e controllo (ITP-001)."""
from __future__ import annotations
import collections
import math
import os
import sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from . import design as d, mechanical as me, model_data as md, process as pr, trays as tr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output", "documenti")
FD = "/usr/share/fonts/truetype/liberation/LiberationSans-"
for n, f in (("LS", "Regular"), ("LSB", "Bold"), ("LSI", "Italic")):
    pdfmetrics.registerFont(TTFont(n, FD + f + ".ttf"))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LSB", italic="LSI", boldItalic="LSB")
INK, RULE = colors.HexColor("#1F3A4D"), colors.HexColor("#C8CED3")
P0 = ParagraphStyle("p", fontName="LS", fontSize=9.2, leading=12.6, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=P0, fontName="LSB", fontSize=13.5, leading=17, textColor=INK, spaceBefore=11, spaceAfter=5, keepWithNext=1)
H2 = ParagraphStyle("h2", parent=P0, fontName="LSB", fontSize=10.5, leading=14, spaceBefore=7, spaceAfter=3, keepWithNext=1)
TI = ParagraphStyle("ti", parent=P0, fontName="LSB", fontSize=20, leading=25, textColor=INK, spaceAfter=3)
C = ParagraphStyle("c", parent=P0, fontSize=7.8, leading=9.8, spaceAfter=0)
CB = ParagraphStyle("cb", parent=C, fontName="LSB", textColor=colors.white)
BOX = ParagraphStyle("box", parent=P0, borderColor=INK, borderWidth=.8, borderPadding=6, spaceBefore=6, spaceAfter=11, leftIndent=7, rightIndent=7)
it = lambda x, n=1: f"{float(x):,.{n}f}".replace(",", " ").replace(".", ",").replace(" ", " ")
esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(head, rows, widths, right=()):
    W = 174 * mm
    k = W / sum(widths)
    al = lambda st, j: ParagraphStyle("r", parent=st, alignment=2) if j in right else st
    data = [[Paragraph(esc(h), al(CB, j)) for j, h in enumerate(head)]] + [[Paragraph(esc(c), al(C, j)) for j, c in enumerate(r)] for r in rows]
    t = Table(data, colWidths=[w * k for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), INK), ("LINEBELOW", (0, 1), (-1, -1), .4, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
                           ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    return [t, Spacer(1, 7)]


def make(no, title, S):
    os.makedirs(OUT, exist_ok=True)
    name = f"{OUT}/{no}_{title.lower().replace(' ', '_').replace(',', '')}.pdf"

    def page(c, doc):
        c.saveState()
        c.setFont("LS", 7.8), c.setFillColor(INK)
        c.drawString(18 * mm, 285 * mm, f"{d.TAG}  {d.TITLE}"), c.drawRightString(192 * mm, 285 * mm, f"{no}  Rev. {d.REV}")
        c.setStrokeColor(RULE), c.line(18 * mm, 283 * mm, 192 * mm, 283 * mm), c.line(18 * mm, 14 * mm, 192 * mm, 14 * mm)
        c.drawString(18 * mm, 10 * mm, "Emesso per approvazione. Non valido per la costruzione finché restano HOLD aperti."), c.drawRightString(192 * mm, 10 * mm, f"pag. {doc.page}")
        c.restoreState()
    doc = SimpleDocTemplate(name, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=20 * mm, title=f"{no} {title}", author="", subject=f"{d.TAG} {d.TITLE}")
    doc.build([Paragraph(title, TI), Paragraph(f"{d.TAG} – {d.TITLE}, 50 000 BPSD", P0), Spacer(1, 4)] + S, onFirstPage=page, onLaterPages=page)
    return name


p = lambda s, st=P0: Paragraph(s, st)
SIGN = [("Redatto", "", ""), ("Verificato (ingegnere abilitato)", "", ""), ("Approvato (committente)", "", ""), ("Organismo Notificato PED", "", "")]


# ------------------------------------------------------------------ DOC-001
def doc001():
    R = me.run()
    b = R["bal"]
    M = R["mass"]
    S = [p("Il progetto è completo come ingegneria di dettaglio parametrica, ma poggia su dati di processo e di sito <b>assunti</b>. Ogni riga dell'elenco HOLD va chiusa, e i calcoli vanno verificati e firmati da un ingegnere abilitato, prima di ordinare materiali o costruire.", BOX),
         p("1. Apparecchio", H1)]
    S += T(["Dato", "Valore"], [
        ("Servizio", "Frazionamento atmosferico di greggio tipo Arabian Light, 33,4 °API"), ("Capacità", f"50 000 BPSD = {it(b['q'], 0)} m³/h standard = {it(b['feed'] / 1e3, 0)} t/h"),
        ("Diametri interni", f"{d.ID_TOP:.0f} mm (rettifica e flash), {d.ID_BOT:.0f} mm (stripping), cono 30°"), ("Altezza TL-TL / totale", f"{it(d.Z_TOP_TL / 1e3, 2)} m / {it(47.228, 1)} m dalla piastra di base alla flangia N1"),
        ("Interni", "45 piatti a valvole a 2 passi, 3 pozzetti di prelievo, 4 distributori di liquido, tromba vapori, distributore di vapore"),
        ("Pressione di progetto", "3,5 bar(g) in testa più battente; vuoto pieno a 150 °C"), ("Temperatura di progetto", "250 / 360 / 400 °C (testa / centro / fondo); MDMT -10 °C"),
        ("Masse", f"montaggio {it(M['montaggio'] / 1e3, 0)} t, esercizio {it(M['esercizio'] / 1e3, 0)} t, prova idraulica {it(M['prova idraulica'] / 1e3, 0)} t"),
        ("Codici", "ASME BPVC Sez. VIII Div. 1 (Code Case 2286 per la compressione assiale), ASME B16.5 / B16.47 A, NTC 2018 ed EN 1991-1-4 per vento e sisma, PED 2014/68/UE cat. IV modulo G, EN ISO 14122")], (45, 129))
    S += [p("2. Basi di progetto assunte", H1), p("Nessuno di questi valori è stato fornito dal committente. Sono scelte tipiche per unità di questa taglia.")]
    S += T(["Voce", "Valore adottato", "HOLD"], [
        ("Resa in volume", ", ".join(f"{c.name.split(' (')[0]} {c.vol * 100:.0f} %" for c in pr.CUTS) + f", residuo {pr.VOL_AR * 100:.0f} %, overflash {pr.OVERFLASH * 100:.0f} %", 1),
        ("Zona flash", f"{pr.T_FZ:.0f} °C, {it(pr.P_FZ, 2)} bar(a); fondo {pr.T_BTM:.0f} °C; testa {pr.CUTS[0].t_draw} °C, {it(pr.P_TOP, 2)} bar(a)", 1),
        ("Vapore di stripping", f"{pr.STEAM_BTM:.0f} kg/m³ di residuo ({it(b['steam_btm'] / 1e3)} t/h) a {pr.T_STEAM:.0f} °C", 1),
        ("Pumparound", ", ".join(f"{k} {it(b['pa_q'][k] / 3.6e6)} MW" for k in ("KERO", "LGO", "HGO")), 1),
        ("Corrosione", "3 mm di sovraspessore sulle virole V11-V12; altrove placcatura 3 mm (410S fino a z " + f"{d.Z_410:+.0f}, Monel 400 da z {d.Z_MONEL:+.0f})", 12),
        ("Vento", "vb 25 m/s, categoria di esposizione II", 3), ("Sisma", "ag 0,10 g, F0 2,5, suolo C, fattore di struttura 1,5, SLV", 3),
        ("Fondazione", f"calcestruzzo fck ≥ 25 MPa; rigidezza rotazionale ≥ {R['found']['K'] / 1e9:.0f} GN·m/rad", 4)], (32, 126, 14), (2,))
    S += [p("3. Elenco HOLD", H1), p("Il numero è lo stesso riportato sui disegni.")]
    S += T(["N.", "Punto aperto", "Che cosa serve per chiuderlo", "Effetto se cambia"], md.HOLD, (8, 46, 70, 50))
    S += [p("4. Elenco documenti", H1)]
    S += T(["Documento", "Contenuto", "Posizione"], md.DOCS, (36, 88, 50))
    S += [KeepTogether([p("5. Firme", H1)] + T(["Ruolo", "Nome e abilitazione", "Data e firma"], SIGN, (60, 60, 54)))]
    return make("C-101-DOC-001", "Specifica, ipotesi e HOLD", S)


# ------------------------------------------------------------------ CAL-001
FORM = {
    "Idraulica piatti": "Flooding secondo Fair nella forma di Lygeros e Magoulas, limite 80 %. Perdita a valvole aperte h = 0,27 u² ρv/ρl. Il discendente è riempito al massimo all'80 % con schiuma 0,6. L'area fori è quella dei fori realmente disegnati.",
    "Pressione interna UG-27": "t = P·R / (S·E − 0,6·P) + CA, R interno corroso, E = 1,0. Disponibile: nominale meno 0,3 mm di tolleranza lamiera.",
    "Pressione interna UG-32": "Fondi ellittici 2:1: t = P·D / (2·S·E − 0,2·P).",
    "Pressione interna UG-32(f)": "Cono: t = P·D / (2·cos α·(S·E − 0,6·P)), α = 30°.",
    "Pressione esterna UG-33": "Fondi: R₀ = 0,9·D₀, Pa = 0,0625·E / (R₀/t)². Richiesto 0,1013 MPa (vuoto pieno).",
    "Pressione esterna UG-28": "Campo elastico: A = 1,30·(t/D₀)^1,5 / (L/D₀ − 0,45·√(t/D₀)), B = A·E/2, Pa = 4·B / (3·D₀/t). Tratti fra linee di supporto.",
    "Pressione esterna UG-33(f)": "Cono come cilindro equivalente: t·cos α e Le = (Lc/2)·(1 + Ds/DL).",
    "Anelli di irrigidimento UG-29": "I' richiesto = D₀²·Ls·(t + As/Ls)·A / 10,9, confrontato con la sezione composta anello più lamiera collaborante 1,10·√(D₀·t).",
    "Tensioni longitudinali": "σ = 4M/(π·Dm²·t) ± W/(π·Dm·t) ± P·Dm/(4t). Trazione ≤ 1,2·S; compressione, con vuoto pieno contemporaneo, ≤ 1,2·Fc secondo Code Case 2286. Al montaggio trazione ≤ 0,9·Sy a freddo.",
    "Distacco dei vortici EN 1991-1-4 All. E": "vcrit = b·n₁/St con St = 0,18. Su base rigida la colonna è fuori dal campo di eccitazione. La cedevolezza della fondazione abbassa n₁: da qui la rigidezza minima richiesta.",
    "Mantello di supporto": "Tensione divisa per il coseno dell'inclinazione. Giunto col fondo: efficienza 0,7 in trazione.",
    "Tirafondi": "F = 4M/(N·BCD) − W/N, su area resistente.",
    "Piastra di base": "Pressione p = W/A + M/Z; piastra come mensola fra i fazzoletti, σ ≤ 165 MPa.",
    "Giunzioni cono-cilindro App. 1-5": "Area richiesta dal carico di linea Q = P·R/2 + f. L'area disponibile è l'eccesso di spessore di cono e cilindro.",
    "Bocchelli UG-45": "Spessore collo ≥ del maggiore fra pressione e minimo fra virola e tubo standard, con tolleranza 12,5 % sui tubi.",
    "Rinforzo bocchelli UG-37": "A₁ + A₂ + A₄ + A₅ ≥ d·tr, con spessori corrosi. NPS 2 esente (UG-36(c)(3)).",
    "Rating flange B16.5/B16.47": "Materiali gruppo 1.1; pressione comprensiva di battente.",
    "Prova idraulica in posizione verticale": "Pt = 1,3·P·(S freddo/S caldo) in sommità più battente d'acqua; membrana ≤ 0,9·Sy.",
    "Golfari di sollevamento": "Due golfari, fattore dinamico 1,35, ripartizione 0,55.",
    "Struttura piatti": "Trave a I 200 x 80: freccia ≤ L/900 in esercizio; tensione con uomo e attrezzi 150 kg.",
    "Deformabilita'": "Freccia in sommità ≤ H/200.",
}


def cal001():
    R = me.run()
    ck = R["checks"]
    ok = sum(c["ok"] for c in ck)
    b = R["bal"]
    g = collections.OrderedDict()
    for c in ck:
        g.setdefault(c["group"], []).append(c)
    S = [p(f"<b>{ok} verifiche su {len(ck)} soddisfatte</b> con i dati assunti nella C-101-DOC-001. Il calcolo è stato eseguito con programma proprio (cartella cdu del progetto), non con software certificato, e non è stato verificato da terzi.", BOX),
         p("1. Sintesi", H1), p("Per ogni gruppo è riportata la verifica più gravosa. L'utilizzo è il rapporto fra valore e limite.")]
    rows = []
    for k, cs in g.items():
        w = max(cs, key=lambda c: c["util"])
        rows.append((k.replace("Deformabilita'", "Deformabilità"), len(cs), w["text"], f"{it(w['val'], 2)} {'≤' if w['mode'] == '<=' else '≥'} {it(w['lim'], 2)} {w['unit']}", it(w["util"], 2)))
    S += T(["Gruppo", "N.", "Caso più gravoso", "Valore e limite", "Utilizzo"], rows, (50, 9, 62, 40, 15), (1, 4))
    S += [p("Punti con margine ridotto", H2), p("Il vuoto sulle due campate fra gli anelli 29610, 32710 e 35810 è al 99 %: gli anelli non si possono spostare e lo spessore minimo delle virole V11-V13 va controllato in accettazione. Il flooding del pumparound LGO è al 78 % contro un limite di progetto dell'80 %: la colonna non ha margine per aumentare la capacità. Il distacco dei vortici dipende dalla rigidezza della fondazione.")]
    S += [p("2. Bilancio di materia ed energia", H1), p("Metodo a inviluppi di sezione (tipo Watkins) con entalpie da correlazioni NBS, Kistiakowsky e Bahlke-Kay. Serve al dimensionamento preliminare e non sostituisce la simulazione rigorosa (HOLD 1).")]
    S += T(["Corrente", "Resa vol. %", "kg/h", "SG", "T prelievo °C"], [(c.name, it(c.vol * 100, 0), it(b["m"][c.tag], 0), it(c.sg, 3), c.t_draw) for c in pr.CUTS] + [("Residuo atmosferico", it(pr.VOL_AR * 100, 0), it(b["m"]["AR"], 0), it(pr.SG_AR, 3), f"{pr.T_BTM:.0f}")], (60, 25, 30, 25, 30), (1, 2, 3, 4))
    S += T(["Asportazione di calore", "MW", "Portata kg/h"], [(f"Pumparound {k}", it(b["pa_q"][k] / 3.6e6), it(b["pa_m"][k], 0)) for k in b["pa_q"]] + [("Riflusso di testa", it(b["q_ref"] / 3.6e6), it(b["reflux"], 0)), ("Totale", it(b["q_rem"] / 3.6e6), "")], (70, 40, 40), (1, 2))
    S += [p("3. Idraulica dei piatti", H1), p(FORM["Idraulica piatti"])]
    S += T(["Sezione", "T °C", "Vapore m³/s", "Liquido m³/h", "Flood %", "ΔP mbar", "Stramazzo m³/h/m", "Discendente %"], [(q["name"], it(q["T"], 0), it(q["Vs"]), it(q["ql"], 0), it(q["flood"] * 100, 0), it(q["dp"]), it(q["qw"], 0), it(q["backup"] * 100, 0)) for q in R["trays"]], (48, 13, 20, 20, 16, 17, 24, 22), tuple(range(1, 8)))
    S += [p("4. Tensioni ammissibili usate", H1), p("Valori MPa ricavati per interpolazione da ASME II-D. <b>Vanno confrontati con l'edizione vigente del codice</b>: non è stato possibile consultare il testo originale (HOLD 7).")]
    S += T(["Materiale", "38 °C", "150 °C", "250 °C", "360 °C", "400 °C"], [("SA-516 Gr. 70, S", *[it(me.S_516(t)) for t in (38, 150, 250, 360, 400)]), ("SA-516 Gr. 70, Sy", *[it(me.SY_516(t)) for t in (38, 150, 250, 360, 400)]), ("SA-106 Gr. B, S", *[it(me.S_106B(t)) for t in (38, 150, 250, 360, 400)]), ("Acciaio al C, E (GPa)", *[it(me.E_CS(t) / 1e3, 0) for t in (38, 150, 250, 360, 400)])], (54, 24, 24, 24, 24, 24), (1, 2, 3, 4, 5))
    S += [p("5. Pressione interna, virole", H1), p(FORM["Pressione interna UG-27"])]
    S += T(["Virola", "ID", "T °C", "P MPa", "S MPa", "CA", "t richiesto", "t adottato"], [(q["c"].no, it(q["c"].ID, 0), it(q["T"], 0), it(q["P"], 3), it(q["S"]), it(q["ca"], 0), it(q["treq"], 2), it(q["c"].t, 0)) for q in R["cyl"]], (18, 20, 18, 20, 22, 14, 24, 24), tuple(range(1, 8)))
    S += [p("6. Pressione esterna e anelli", H1), p(FORM["Pressione esterna UG-28"])]
    S += T(["Da z", "a z", "L mm", "t corr.", "A", "B MPa", "Pa MPa", "Pa / 0,1013"], [(it(q["a"], 0), it(q["b"], 0), it(q["L"], 0), it(q["t"], 0), f"{q['A'] * 1e4:.3f}e-4".replace(".", ","), it(q["B"]), it(q["Pa"], 4), it(q["Pa"] / d.P_EXT, 2)) for q in R["ext"]], (20, 20, 18, 16, 24, 20, 22, 24), tuple(range(8)))
    S += [p(FORM["Anelli di irrigidimento UG-29"])]
    w, s, v = R["wind"], R["seis"], R["vort"]
    S += [p("7. Vento, vortici e sisma", H1), p(f"La colonna è una mensola a 94 elementi con masse concentrate e rigidezza variabile. Periodo proprio in esercizio {it(R['period']['esercizio'], 2)} s. Vento: coefficiente dinamico {it(w['cscd'], 2)}, freccia in sommità {it(w['defl'][-1], 0)} mm. Sisma: analisi modale con {it(s['mass'] * 100, 0)} % di massa partecipante, Sd(T₁) = {it(s['Sd1'], 3)} g."),
          p(f"Vortici: n₁ = {it(v['n1'], 2)} Hz, vcrit = {it(v['vcr'])} m/s contro vm = {it(v['vm'])} m/s, rapporto {it(v['ratio'], 2)}. La fondazione deve mantenere n₁ ≥ {it(R['found']['n_min'], 2)} Hz, cioè una rigidezza rotazionale di almeno {R['found']['K'] / 1e9:.0f} GN·m/rad.")]
    z = [float(x) for x in R["z"]]
    import numpy as np
    zz = [d.Z_GRADE, 0] + [c.z0 for c in d.COURSES if c.no in ("V3", "V4", "V6", "V8", "V10", "V12", "V14")]
    S += T(["z mm", "V vento kN", "M vento kNm", "V sisma kN", "M sisma kNm"], [(it(q, 0), *(it(np.interp(q, z, a) / k, 0) for a, k in ((w["V"], 1e3), (w["M"], 1e6), (s["V"], 1e3), (s["M"], 1e6)))) for q in zz], (30, 36, 36, 36, 36), (0, 1, 2, 3, 4))
    S += [p("8. Tensioni longitudinali, caso sismico", H1), p(FORM["Tensioni longitudinali"])]
    S += T(["Sezione", "M kNm", "W kN", "σM", "σW", "σP", "Traz. / amm.", "Compr. / amm."], [(q["name"].replace("Base virola ", ""), it(q["Mk"], 0), it(q["Wk"], 0), it(q["sm"]), it(q["sw"]), it(q["sp"]), f"{it(q['ten'])} / {it(q['at'], 0)}", f"{it(q['comp'])} / {it(q['ac'], 0)}") for q in R["ls"]["sisma"]], (18, 20, 20, 16, 16, 16, 30, 30), tuple(range(1, 8)))
    S += [p("9. Mantello, base e tirafondi", H1), p(" ".join(FORM[k] for k in ("Mantello di supporto", "Tirafondi", "Piastra di base")))]
    S += T(["Combinazione", "N kN", "M kNm", "Traz. bullone kN", "σ bullone MPa", "σ cls MPa", "t base mm"], [(k, it(x["W"] / 1e3, 0), it(x["M"] / 1e6, 0), it(max(x["F"], 0) / 1e3, 0), it(x["sb"], 0), it(x["fc"]), it(x["tb"])) for k, x in R["base"].items()], (56, 18, 20, 24, 22, 18, 18), tuple(range(1, 7)))
    S += [p("10. Rinforzo dei bocchelli", H1), p(FORM["Rinforzo bocchelli UG-37"])]
    S += T(["Bocch.", "tr", "tn corr.", "trn", "t corr.", "Ar cm²", "A₁", "A₂", "A₅", "Adisp cm²", "Adisp/Ar"], [(q["n"].tag, it(q["tr"], 2), it(q["tn"], 1), it(q["trn"], 2), it(q["t"], 0), it(q["Ar"] / 100), it(q["A1"] / 100), it(q["A2"] / 100), it(q["A5"] / 100), it(q["Aav"] / 100), it(q["Aav"] / q["Ar"], 1)) for q in R["rein"] if "Ar" in q], (15, 13, 15, 13, 14, 17, 15, 15, 15, 20, 18), tuple(range(1, 11)))
    S += [PageBreak(), p("Allegato A. Elenco completo delle verifiche", H1)]
    done = set()
    for k, cs in g.items():
        key = "Tensioni longitudinali" if k.startswith("Tensioni long") else k
        S.append(p(k.replace("Deformabilita'", "Deformabilità"), H2))
        if key in FORM and key not in done:
            S.append(p(FORM[key]))
            done.add(key)
        S += T(["Verifica", "Valore", "", "Limite", "Unità", "Utilizzo", "Esito"], [(c["text"], it(c["val"], 3 if c["lim"] < 5 else 1), "≤" if c["mode"] == "<=" else "≥", it(c["lim"], 3 if c["lim"] < 5 else 1), c["unit"], it(c["util"], 2), "OK" if c["ok"] else "NO") for c in cs], (94, 19, 6, 19, 16, 15, 11), (1, 3, 5))
    return make("C-101-CAL-001", "Relazione di calcolo", S)


# ------------------------------------------------------------------ ITP-001
def itp001():
    R = me.run()
    S = [p("Sequenza di costruzione e piano dei controlli. H = punto di arresto, W = presenza su avviso, R = esame documentale. I punti dell'Organismo Notificato sono una proposta: li fissa l'Organismo stesso (HOLD 8).", BOX), p("1. Sequenza di costruzione", H1)]
    for i, (t, x) in enumerate(md.SEQ, 1):
        S.append(p(f"<b>{i}. {t}.</b> {x}"))
    S += [p("2. Saldatura", H1)]
    S += T(["Giunto", "Processo", "Apporto", "Preriscaldo", "Note"], md.WELD, (38, 30, 34, 28, 44))
    c = lambda t, r: 50 * t / r
    S += [p("Deformazioni di formatura", H2), p(f"Virole: 50·t/R = {it(c(34, 2117))} % (t 34) e {it(c(16, 2408))} % (t 16). Raccordo dei fondi: 75·t/R = {it(1.5 * c(36, 743.4))} % (inferiore) e {it(1.5 * c(18, 838))} % (superiore). Tutte sotto il 5 % di UCS-79: la calandratura a freddo non richiede trattamento termico. I fondi formati a caldo vanno normalizzati."),
          p("3. Tolleranze", H1)]
    S += T(["Grandezza", "Tolleranza", "Riferimento"], md.TOL, (70, 60, 44))
    S += [p("4. Piano dei controlli", H1)]
    S += T(["Fase", "Controllo", "Estensione e criterio", "Costr.", "Comm.", "O.N.", "Registrazione"], md.ITP, (23, 42, 50, 12, 14, 10, 32))
    S += [p("5. Prova idraulica", H1), p(f"Pressione in sommità {it(R['Pt'] * 10)} bar(g); al fondo {it((R['Pt'] + (d.Z_TOP_TL + 2 * d.ID_BOT / 4 + 150) * 9.81e-6) * 10)} bar(g) col battente d'acqua. In verticale la massa è {it(R['mass']['prova idraulica'] / 1e3, 0)} t: la fondazione deve essere verificata per questo carico, oppure la prova si esegue in orizzontale in officina con selle dedicate (non progettate). Acqua con cloruri ≤ 50 ppm a temperatura ≥ 15 °C; mantenimento 60 min; vuotatura con sfiato aperto e asciugatura entro 48 h. Pressurizzazione a gradini del 10 % oltre il 50 %, con ispezione visiva alla pressione di prova divisa per 1,3."),
          p("6. Dossier finale", H1), p("Certificati EN 10204 3.1 (3.2 dove richiesto) di materiali e apporti, mappa saldature con saldatori e WPS, qualifiche WPQR e saldatori, rapporti CND, grafici termici, verbali dimensionali, verbale di prova idraulica, rapporti PMI, disegni come costruito, calcoli approvati, analisi dei rischi, istruzioni operative, dichiarazione di conformità UE e targa CE.")]
    return make("C-101-ITP-001", "Fabbricazione e piano dei controlli", S)


DOC = {"DOC": doc001, "CAL": cal001, "ITP": itp001}

if __name__ == "__main__":
    for k in sys.argv[1:] or DOC:
        print(DOC[k]())
