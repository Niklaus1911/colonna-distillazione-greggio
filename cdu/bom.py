"""Distinta base (xlsx): masse lette dai solidi del modello 3D, non stimate."""
from __future__ import annotations
import collections
import math
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from . import design as d, trays as tr
from .check3d import NAMES, sub
from .std import flange

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "documenti")
CS, SS, MO, S275 = "SA-516 Gr. 70N", "SA-240 410S", "SB-127 N04400", "S275JR zincato a caldo"
RHO = {CS: 7.85, SS: 7.75, MO: 8.80, S275: 7.85}
GRATE = 30.0            # kg/m2 grigliato 30x3 maglia 34x38 (il CAD lo modella pieno, sp. 30)


def volumes(name):
    a, cache, out = sub(name), {}, []

    def walk(n):
        if n.obj is not None:
            k = id(n.obj)
            if k not in cache:
                cache[k] = n.obj.Volume()
            out.append((n.name, cache[k]))
        for c in n.children:
            walk(c)
    walk(a)
    return name, out


def classify(sub_, name):
    """nome del solido -> (gruppo, descrizione, materiale, densita')"""
    mo = lambda n: MO if n <= d.N_TRAY_MONEL else SS
    if sub_ == "involucro":
        if m := re.match(r"Virola_(V\d+)", name):
            c = next(c for c in d.COURSES if c.no == m[1])
            return "A Involucro", f"Virola {c.no}, ID {c.ID:.0f} x {c.t:.0f}, H {c.z1 - c.z0:.0f}", CS
        if m := re.match(r"Placcatura_(V\d+|cono|fondo_\w+)", name):
            z = {"cono": d.Z_CONE_BOT + 1, "fondo_superiore": d.Z_TOP_TL, "fondo_inferiore": 0}.get(m[1]) if m[1][0] != "V" else next((c.z0 + c.z1) / 2 for c in d.COURSES if c.no == m[1])
            mat = d.zone_at(z).clad
            return "A Involucro", f"Placcatura 3 mm {'Monel 400' if 'N04400' in mat else '410S'}", mat
        if name == "Cono":
            return "A Involucro", f"Tronco di cono 30 gradi, t {d.T_CONE:.0f}", CS
        if name.startswith("Fondo"):
            top = "sup" in name
            return "A Involucro", f"Fondo {'superiore' if top else 'inferiore'} 2:1, sp. nom. {d.T_HEAD_TOP if top else d.T_HEAD_BOT:.0f}", CS
        return "A Involucro", f"Anello per vuoto {d.STIFF_W:.0f} x {d.STIFF_T:.0f}", CS
    if sub_ == "bocchelli":
        tag, part = name.split("_", 1)
        n = d.NZ[tag]
        dn = f'{n.nps:g}"'
        if part == "collo":
            return "B Bocchelli", f"Collo {dn}, OD {n.od:g} x {n.thk:g}", "SA-106 Gr. B" if n.nps <= 12 else CS
        if part.startswith("flangia"):
            return "B Bocchelli", f"Flangia WN RF {dn} cl. {n.cls} ({'B16.47 A' if n.nps > 24 else 'B16.5'})", "SA-105N"
        if part == "piastra_rinforzo":
            return "B Bocchelli", f"Piastra di rinforzo OD {n.pad[0]} x {n.pad[1]}", CS
        f = flange(n.nps, n.cls)
        return "B Bocchelli", {"coperchio": f"Coperchio cieco {dn} cl. {n.cls}", "guarnizione": f"Guarnizione spirometallica {dn} cl. {n.cls}", "tiranti": f'Tiranti {f["n"]} x {f["bolt"]}" + 2 dadi, serie {dn} cl. {n.cls}',
                               "gruetta": "Gruetta coperchio"}[part], {"coperchio": "SA-105N", "guarnizione": "AISI 316L + grafite", "tiranti": "SA-193 B7 / SA-194 2H", "gruetta": S275}[part]
    if sub_ == "interni":
        if m := re.match(r"P(\d\d)_(.+)", name):
            n = int(m[1])
            D = d.TRAYS[n - 1].D
            lab = {"pannelli": "Pannelli attivi forati", "pannelli_ingresso": "Pannelli ciechi d'ingresso", "anello_supporto": "Anello di supporto 75 x 12", "stramazzi": "Stramazzi regolabili h 50 x 6",
                   "travi": "Travi a I h 200", "discendenti": "Grembiuli sp. 5 e barre 60 x 10"}[m[2]]
            return "C Piatti", f"{lab}, ID {D:.0f}", mo(n)
        return "D Interni speciali", name.replace("_", " "), MO if name.endswith("N2") else SS
    if sub_ == "supporto":
        if name.startswith("Tirafondo"):
            return "E Supporto", "Tirafondo M56 x 1900 con 2 dadi e rondella (massa del solo tratto modellato)", "ASTM F1554 Gr. 55"
        return "E Supporto", {"Mantello_supporto": f"Mantello tronco-conico t {d.T_SKIRT:.0f}", "Manicotti_aperture": "Manicotti accessi e uscita N14", "Piastra_di_base": f"Piastra di base sp. {d.T_BASE:.0f}",
                              "Anello_di_compressione": f"Anello di compressione sp. {d.T_COMP:.0f}"}.get(name, f"Fazzoletto sp. {d.GUSSET_T:.0f}"), CS
    if sub_ == "accessi":
        k = name.split("_", 1)[1] if name[0] == "P" else "scala"
        return "F Accessi", {"grigliato": "Grigliato 30x3 maglia 34x38", "profili": "Profili perimetrali", "mensole": "Mensole", "parapetto": "Parapetti h 1100 con fermapiede", "scala": "Scala alla marinara con gabbia"}[k], S275
    return "G Sollevamento", re.sub(r"_\d+$", "", name).replace("_", " "), CS if "Targa" not in name else "AISI 304"


def rho(mat):
    return RHO.get(mat, 8.8 if "N04400" in mat else 7.75 if "410" in mat else 7.85)


def rows():
    agg = collections.OrderedDict()
    with ProcessPoolExecutor(4) as ex:
        res = dict(ex.map(volumes, ["interni", "bocchelli", "involucro", "accessi", "supporto", "sollevamento"]))
    for s in NAMES:
        for name, v in res[s]:
            g, desc, mat = classify(s, name)
            w = v * rho(mat) * 1e-6
            if desc.startswith("Grigliato"):
                w = v / 30.0 * 1e-6 * GRATE                        # volume -> area -> kg
            k = (g, desc, mat)
            q = agg.setdefault(k, [0, 0.0])
            q[0] += 1
            q[1] += w
    from .export3d import valve
    vv = valve().Volume() * 7.75e-6
    for lab, mat, ns in (("Monel 400", MO, [t for t in d.TRAYS if t.n <= d.N_TRAY_MONEL]), ("410", "SA-240 410", [t for t in d.TRAYS if t.n > d.N_TRAY_MONEL])):
        nv = sum(tr.valves(t.D, tr.pattern(t.section)) for t in ns)
        agg[("C Piatti", f"Valvola mobile V-1 {lab}", mat)] = [nv, nv * vv * rho(mat) / 7.75]
    out = [(g, de, ma, q, w / q, w) for (g, de, ma), (q, w) in agg.items()]
    return sorted(out, key=lambda r: r[0])


HEAD = PatternFill("solid", fgColor="1F3A4D")
THIN = Border(bottom=Side(style="thin", color="C8CED3"))


def sheet(wb, title, head, data, widths, fmts=None, note=None):
    ws = wb.create_sheet(title)
    ws.append([f"{d.TAG} {d.TITLE} - {title} - Rev. {d.REV}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([note or ""])
    ws["A2"].font = Font(italic=True, color="555555")
    ws.append(head)
    for c in ws[3]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), HEAD, Alignment(wrap_text=True, vertical="center")
    for r in data:
        ws.append(list(r))
    for row in ws.iter_rows(min_row=4, max_row=3 + len(data)):
        for c in row:
            c.border = THIN
            if fmts and fmts.get(c.column):
                c.number_format = fmts[c.column]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:{get_column_letter(len(head))}{3 + len(data)}"
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def build():
    from . import cutting
    R = rows()
    wb = Workbook()
    wb.remove(wb.active)
    n0, n1 = 4, 3 + len(R)
    data = [(i, g, de, ma, q, u, f"=E{r}*F{r}") for r, (i, (g, de, ma, q, u, w)) in enumerate(enumerate(R, 1), 4)]
    groups = sorted({r[0] for r in R})
    ws = sheet(wb, "Riepilogo", ["Gruppo", "Massa kg", "Quota"], [(g, f"=SUMIF(Distinta!B${n0}:B${n1},A{i},Distinta!G${n0}:G${n1})", f"=B{i}/B${4 + len(groups)}") for i, g in enumerate(groups, 4)], (34, 16, 12), {2: "#,##0", 3: "0.0%"},
               "Masse nette teoriche dal modello 3D; escluse saldature, coibentazione, tubazioni, resistente al fuoco, sfridi.")
    e = 4 + len(groups)
    ws.append(["Totale", f"=SUM(B4:B{e - 1})", f"=SUM(C4:C{e - 1})"])
    for c in ws[e]:
        c.font = Font(bold=True)
    ws.cell(e, 2).number_format, ws.cell(e, 3).number_format = "#,##0", "0.0%"
    sheet(wb, "Distinta", ["Pos.", "Gruppo", "Descrizione", "Materiale", "Q.ta'", "Massa unit. kg", "Massa tot. kg"], data, (7, 22, 62, 28, 9, 15, 15), {5: "#,##0", 6: "#,##0.00", 7: "#,##0.0"},
          "Q.ta' = solidi del modello; pannelli e grembiuli sono raggruppati per piatto (pezzi singoli nel foglio Taglio).")
    P = cutting.parts()
    sheet(wb, "Taglio", ["Codice", "Descrizione", "Materiale", "Placcatura", "Sp. mm", "Pezzi", "Ingombro x", "Ingombro y", "Massa unit. kg", "Massa tot. kg", "Note"],
          [(p.code, p.descr, p.mat, p.clad, p.t, p.qty, round(p.bbox[0], 1), round(p.bbox[1], 1), round(p.mass, 2), f"=F{i}*I{i}", p.note) for i, p in enumerate(P, 4)], (15, 54, 18, 16, 8, 8, 12, 12, 14, 14, 70), {9: "#,##0.00", 10: "#,##0.0"},
          "Un file DXF 1:1 per codice in output/dxf_taglio. Dimensioni finite, senza sovrametalli ne' compensazione del taglio.")
    nz = []
    for n in d.NOZZLES:
        f = flange(n.nps, n.cls)
        zn = d.zone_at(n.z) if n.kind != "bottom" else d.zone_at(0)
        nz.append((n.tag, n.service, n.nps, n.cls, n.z if n.kind == "radial" else "assiale", n.az, f"{n.od:g} x {n.thk:g}", f"{n.pad[0]} x {n.pad[1]}" if n.pad else "-", zn.t_des, zn.clad or "nessuno", f["n"], f'{f["bolt"]}"'))
    sheet(wb, "Bocchelli", ["Sigla", "Servizio", "NPS", "Classe", "z asse mm", "Azimut", "Collo", "Rinforzo", "T prog. °C", "Riporto", "N. tiranti", "Tiranti"], nz, (8, 40, 7, 8, 12, 9, 16, 14, 11, 18, 11, 10))
    tb = []
    for t in d.TRAYS:
        p = tr.pattern(t.section)
        tb.append((t.n, t.section, "centrale" if t.kind == "C" else "laterali", t.z, t.D, p, tr.valves(t.D, p), MO if t.n <= d.N_TRAY_MONEL else SS, round(tr.apron_height(t.n), 0)))
    sheet(wb, "Piatti", ["Piatto", "Sezione", "Discendente", "z mm", "ID mm", "Foratura", "Valvole", "Materiale", "Grembiule mm"], tb, (8, 10, 14, 10, 9, 10, 10, 18, 14))
    os.makedirs(OUT, exist_ok=True)
    f = f"{OUT}/C-101-BOM-001_distinta_materiali.xlsx"
    wb.save(f)
    so = shutil.which("soffice")
    if so:                                                          # salva i valori calcolati per i visualizzatori senza motore di calcolo
        with tempfile.TemporaryDirectory() as td:
            subprocess.run([so, "--headless", f"-env:UserInstallation=file://{td}/p", "--convert-to", "xlsx", "--outdir", td, f], check=True, capture_output=True, timeout=120)
            shutil.copy(f"{td}/{os.path.basename(f)}", f)
    return R


if __name__ == "__main__":
    R = build()
    g = collections.Counter()
    for r in R:
        g[r[0]] += r[5]
    for k, v in g.items():
        print(f"{k:24s} {v / 1e3:7.1f} t")
    print(f"totale {sum(g.values()) / 1e3:.1f} t, voci {len(R)}")
