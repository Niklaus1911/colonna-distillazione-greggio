"""Sagome di taglio 1:1 (DXF, mm) e relativa distinta. Un file per ogni sagoma diversa.

Layer: TAGLIO (contorno e fori da tagliare), MARCATURA (tracciatura, NON tagliare), PIEGA (asse piega), TESTO.
Le dimensioni sono finite: sovrametalli, cianfrini e compensazione del taglio (kerf) sono a cura dell'officina.
"""
from __future__ import annotations
import math
import glob
import os
import re
from dataclasses import dataclass, field
import ezdxf
from . import design as d, paths, trays as tr, model as m
from .mechanical import LUG

OUT = paths.TAGLIO
CS, SS, MO = "SA-516 Gr. 70N", "SA-240 410S", "SB-127 N04400"
RHO = {CS: 7.85, SS: 7.75, MO: 8.80}
ROOT = 3.0              # gioco radiale foro/collo nelle piastre di rinforzo
rad = math.radians


@dataclass
class Part:
    code: str
    descr: str
    mat: str
    t: float
    qty: int
    outline: list                                   # [(x, y, bulge)]
    holes: list = field(default_factory=list)       # [(x, y, d)] da tagliare
    cuts: list = field(default_factory=list)        # contorni interni chiusi [(x, y, bulge)]
    marks: list = field(default_factory=list)       # (tipo, punti, etichetta)
    note: str = ""
    clad: str = ""

    @property
    def area(self):
        return abs(area(self.outline)) - sum(abs(area(c)) for c in self.cuts) - sum(math.pi * q[2] ** 2 / 4 for q in self.holes)

    @property
    def mass(self):
        return self.area * self.t * RHO[self.mat] * 1e-6

    @property
    def bbox(self):
        P = flat(self.outline)
        xs, ys = [p[0] for p in P], [p[1] for p in P]
        return max(xs) - min(xs), max(ys) - min(ys)


# ------------------------------------------------------------------ geometria piana
def area(P):
    """Area con segno di una polilinea chiusa con bulge."""
    A = 0.0
    for i, (x, y, b) in enumerate(P):
        x2, y2, _ = P[(i + 1) % len(P)]
        A += (x * y2 - x2 * y) / 2
        if b:
            th = 4 * math.atan(b)
            r = math.hypot(x2 - x, y2 - y) / 2 / math.sin(th / 2)
            A += r * r / 2 * (th - math.sin(th))
    return A


def flat(P, n=48):
    """Vertici con archi discretizzati."""
    out = []
    for i, (x, y, b) in enumerate(P):
        out.append((x, y))
        if b:
            x2, y2, _ = P[(i + 1) % len(P)]
            th = 4 * math.atan(b)
            c = math.hypot(x2 - x, y2 - y)
            r = c / 2 / math.sin(th / 2)
            mx, my = (x + x2) / 2, (y + y2) / 2
            h = r * math.cos(th / 2)
            cx, cy = mx - h * (y2 - y) / c, my + h * (x2 - x) / c
            a0 = math.atan2(y - cy, x - cx)
            out += [(cx + abs(r) * math.cos(a0 + th * k / n), cy + abs(r) * math.sin(a0 + th * k / n)) for k in range(1, n)]
    return out


def ring_sector(ri, ro, a0, a1):
    """Settore di corona circolare, angoli in gradi."""
    b = math.tan(rad(a1 - a0) / 4)
    c = lambda r, a: (r * math.cos(rad(a)), r * math.sin(rad(a)))
    return [(*c(ro, a0), b), (*c(ro, a1), 0), (*c(ri, a1), -b), (*c(ri, a0), 0)]


def rect(x0, y0, x1, y1):
    return [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)]


def circle_on_cyl(r, Rm, k=72):
    """Sviluppo dell'intersezione di un cilindro radiale di raggio r col cilindro medio Rm."""
    return [(Rm * math.asin(r * math.cos(2 * math.pi * i / k) / Rm), r * math.sin(2 * math.pi * i / k), 0) for i in range(k)]


# ------------------------------------------------------------------ famiglie di pezzi
def shell_plates():
    out = []
    for c in d.COURSES:
        Rm = (c.ID + c.t) / 2
        H, L = c.z1 - c.z0, math.pi * Rm
        cl = d.zone_at((c.z0 + c.z1) / 2).clad
        for k, a0 in enumerate(c.seam_az):
            marks = []
            for n in d.NOZZLES:
                if n.kind != "radial" or not c.z0 < n.z < c.z1:
                    continue
                da = (n.az - a0) % 360
                if da >= 180:
                    continue
                x0, y0 = rad(da) * Rm, n.z - c.z0
                marks.append(("foro", [(x0 + x, y0 + y, 0) for x, y, _ in circle_on_cyl(n.od / 2 + 1.5, Rm)], f"{n.tag} OD {n.od:g}"))
                marks.append(("croce", [(x0, y0, n.od / 2 + 60)], ""))
            for t in d.TRAYS:                                       # filo superiore anello di supporto
                zr = t.z - tr.T_DECK
                if c.z0 < zr < c.z1 and t.D == c.ID:
                    marks.append(("linea", [(0, zr - c.z0, 0), (L, zr - c.z0, 0)], f"P{t.n} anello"))
            out.append(Part(f"{c.no}{'AB'[k]}", f"Virola {c.no} lamiera {'AB'[k]}, az. {a0} - {(a0 + 180) % 360}", CS, c.t, 1, rect(0, 0, L, H), marks=marks, clad=cl,
                            note=f"vista dall'esterno, x = 0 ad az. {a0}, y = 0 a z {c.z0:+.0f}; calandrare a ID {c.ID:.0f}; fori dopo calandratura"))
    return out


def cone_plates():
    from .drawings import cone_dev
    ri, ro, _ = cone_dev()
    return [Part("CONO", "Tronco di cono 30 gradi, settore", CS, d.T_CONE, 2, ring_sector(ri, ro, 0, 90), clad=SS, note="sviluppo sulla fibra media; saldature long. az. 90 / 270")]


def skirt_plates():
    from .drawings import skirt_dev
    ri, ro, tot = skirt_dev()
    s = tot / 360                                                   # seno del semiangolo del cono
    ca = math.sqrt(1 - s * s)
    zt, zb = m.skirt_top(), d.Z_GRADE + d.T_BASE
    r_of = lambda z: ri + (zt - z) / ca
    rm = round((ri + ro) / 2)
    ops = [("ACCESSO", a, m.ACCESS["z"], m.ACCESS["D"] / 2) for a in m.ACCESS["az"]] + [("N14", 0.0, m.OUTLET_Z, 250.0)]
    ops += [("SFIATO", 22.5 + 45 * i, m.VENTS["z"], m.VENTS["D"] / 2) for i in range(m.VENTS["n"])]
    out = []
    for nm, r0, r1, az0s in (("SK1", rm, ro, (135, 315)), ("SK2", ri, rm, (90, 270))):
        for k, a0 in enumerate(az0s):
            cuts = []
            for tag, az, z0, r in ops:
                da = (az - a0) % 360
                if da >= 180 or not r0 < r_of(z0) < r1:
                    continue
                Q = []
                for i in range(72):
                    a = 2 * math.pi * i / 72
                    z = z0 + r * math.sin(a)
                    Rm = (d.skirt_id(z) + d.T_SKIRT) / 2
                    th = rad(da * s) + math.asin(r * math.cos(a) / Rm) * s
                    Q.append((r_of(z) * math.cos(th), r_of(z) * math.sin(th), 0))
                cuts.append(Q)
            out.append(Part(f"{nm}{'AB'[k]}", f"Mantello di supporto, virola conica {nm[-1]}, az. {a0} - {(a0 + 180) % 360}", CS, d.T_SKIRT, 1, ring_sector(r0, r1, 0, 180 * s), cuts=cuts,
                            note="sviluppo sulla fibra media" + ("; bordo r minore da smussare sulla curvatura del fondo (dis. 103, det. A)" if nm == "SK2" else "; r maggiore = lato base")))
    return out


def base_parts():
    out = []
    R0 = d.BCD / 2
    st = 360 / d.N_BOLTS
    bolts = [(i + .5) * st for i in range(d.N_BOLTS) if (i + .5) * st < 90]
    pos = lambda a, D: (R0 * math.cos(rad(a)), R0 * math.sin(rad(a)), D)
    out.append(Part("BASE", "Piastra di base, settore 90 gradi", CS, d.T_BASE, 4, ring_sector(d.BASE_ID / 2, d.BASE_OD / 2, 0, 90), [pos(a, d.BOLT_D + 12) for a in bolts], note="giunti a piena penetrazione"))
    zc = d.Z_GRADE + d.T_BASE + d.CHAIR_H
    ro = d.skirt_id(zc) / 2 + d.T_SKIRT
    out.append(Part("COMP", "Anello di compressione, settore 90 gradi", CS, d.T_COMP, 4, ring_sector(ro, d.BASE_OD / 2 - 20, 0, 90), [pos(a, d.BOLT_D + 8) for a in bolts], note="bordo interno smussato sulla conicita' del mantello"))
    rb = d.skirt_id(d.Z_GRADE + d.T_BASE) / 2 + d.T_SKIRT
    x1 = d.BASE_OD / 2 - 30
    out.append(Part("FAZZ", "Fazzoletto sedia tirafondo", CS, d.GUSSET_T, 2 * d.N_BOLTS, [(0, 0, 0), (x1 - rb, 0, 0), (x1 - rb, d.CHAIR_H, 0), (ro - rb, d.CHAIR_H, 0)], note="lato obliquo verso il mantello"))
    return out


def pads():
    g = {}
    for n in d.NOZZLES:
        if n.pad:
            t = 0 if n.kind != "radial" else d.shell_at(n.z)[1]
            D = d.shell_at(n.z)[0] if n.kind == "radial" else 0
            g.setdefault((n.od, n.pad, D, t), []).append(n.tag)
    out = []
    for (od, (dp, tp), D, t), tags in g.items():
        weep = (0, -(dp / 2 + od / 2) / 2, 11.1)
        if D:
            Rm = D / 2 + t + tp / 2
            o, h = circle_on_cyl(dp / 2, Rm), circle_on_cyl(od / 2 + ROOT, Rm)
            note = f"calandrare a R int. {D / 2 + t:.0f} con asse colonna = y"
        else:
            o, h = circle_on_cyl(dp / 2, 1e7), circle_on_cyl(od / 2 + ROOT, 1e7)
            note = "formare sulla calotta R 4360; foro da rifinire in opera"
        out.append(Part("PAD-" + tags[0], "Piastra di rinforzo " + ", ".join(tags), CS, tp, len(tags), o, [weep], [h], note=note + "; foro spia 1/4\" NPT"))
    return out


def stiffeners():
    g = {}
    for i, z in enumerate(d.STIFFENERS):
        g.setdefault(m.out_radius(z), []).append(i + 1)
    return [Part(f"ANV-R{r:.0f}", "Anello per vuoto n. " + ", ".join(map(str, ids)) + ", settore 90 gradi", CS, d.STIFF_T, 4 * len(ids), ring_sector(r, r + d.STIFF_W, 0, 90), note="giunti a piena penetrazione") for r, ids in g.items()]


BEND_IN = 54.7          # sviluppo ala di irrigidimento 60 mm, t 3, raggio interno 3, k 0.42
BEND_AX = 2.7           # asse piega dal filo esterno pannello


def panel_blank(p):
    """Contorno piano del pannello con l'ala di irrigidimento sviluppata sul lato y minore."""
    P, o = p["pts"], []
    for i, a in enumerate(P):
        b = P[(i + 1) % len(P)]
        bl = math.tan((math.atan2(b[1], b[0]) - math.atan2(a[1], a[0])) / 4) if a[2] else 0
        o.append((a[0], a[1], bl))
    y1 = P[0][1]
    marks = []
    if p["fl"]:
        xa, xb = p["fl"]
        # tacche di scarico 6 mm alle estremita' della piega
        o = [o[0], (xa - 6, y1, 0), (xa - 6, y1 + 6, 0), (xa, y1 + 6, 0), (xa, y1 - BEND_IN, 0), (xb, y1 - BEND_IN, 0), (xb, y1 + 6, 0), (xb + 6, y1 + 6, 0), (xb + 6, y1, 0)] + o[1:]
        marks.append(("piega", [(xa, y1 + BEND_AX, 0), (xb, y1 + BEND_AX, 0)], "PIEGA 90 gradi in basso, r 3"))
    return o, marks


def tray_parts():
    out = []
    cnt = {}
    for t in d.TRAYS:
        k = (t.D, tr.pattern(t.section), MO if t.n <= d.N_TRAY_MONEL else SS)
        cnt.setdefault(k, []).append(t)
    for (D, pat, mat), ts in cnt.items():
        sfx = "M" if mat == MO else ""
        for p in tr.panels(D, pat):
            o, marks = panel_blank(p)
            out.append(Part(f"PT-{pat}{sfx}-{p['name']}", f"Pannello {p['name']} foratura {pat}, piatti {ts[0].n}-{ts[-1].n}", mat, tr.T_DECK, p["qty"] * len(ts), o, [(x, y, tr.D_HOLE) for x, y in p["holes"]],
                            marks=marks, note="meta' dei pezzi con piega speculare; sbavare i fori lato vapore"))
    # pannelli ciechi delle zone d'ingresso, in 3 pezzi
    for D in (d.ID_TOP, d.ID_BOT):
        g = tr.dims(D)
        R, xi, xo = g["Rd"], g["xi"], g["xo"]
        for mat in (MO, SS):
            ts = [t for t in d.TRAYS if t.D == D and (t.n <= d.N_TRAY_MONEL) == (mat == MO)]
            if not ts:
                continue
            sfx = f"{D / 100:.0f}{'M' if mat == MO else ''}"
            nS, nC = sum(t.kind == "S" for t in ts), sum(t.kind == "C" for t in ts)
            x = xi - 2
            ye = math.sqrt(R * R - x * x)
            y3 = 2 * R / 6
            out.append(Part(f"PI-{sfx}-S1", "Pannello cieco ingresso centrale, mezzeria", mat, tr.T_DECK, nS, rect(-x, -y3 + 1.5, x, y3 - 1.5), [(0, 0, 12.0)]))
            b = math.tan((math.atan2(ye, -x) - math.atan2(ye, x)) / 4)
            out.append(Part(f"PI-{sfx}-S2", "Pannello cieco ingresso centrale, estremita'", mat, tr.T_DECK, 2 * nS, [(-x, y3 + 1.5, 0), (x, y3 + 1.5, 0), (x, ye, b), (-x, ye, 0)]))
            x = xo + 2
            ye = math.sqrt(R * R - x * x)
            y3 = ye / 3
            for nm, ya, yb, q in (("C1", -y3 + 1.5, y3 - 1.5, 2), ("C2", y3 + 1.5, ye, 4)):
                xa, xb = math.sqrt(R * R - ya * ya), math.sqrt(R * R - yb * yb)
                b = math.tan((math.atan2(yb, xb) - math.atan2(ya, xa)) / 4)
                P = [(x, ya, 0), (xa, ya, b), (xb, yb, 0)] + ([(x, yb, 0)] if xb - x > 1 else [])
                out.append(Part(f"PI-{sfx}-{nm}", "Pannello cieco ingresso laterale, " + ("mezzeria" if nm == "C1" else "estremita'"), mat, tr.T_DECK, q * nC, P, [(x + 60, 0, 12.0)] if nm == "C1" else [], note="" if nm == "C1" else "meta' dei pezzi speculari (ribaltare)"))
    return out


def lugs():
    L = LUG
    xp, R = L["arm"] - 20, L["R"]
    o = [(0, -L["h"], 0), (60, -L["h"], 0), (xp + R, -L["h"] + 700, 0), (xp + R, 0, 1.0), (xp - R, 0, 0), (0, 0, 0)]
    ro = m.out_radius(d.Z_TOP_TL - 100)
    Rm = ro + L["pad"] / 2
    w = 2 * Rm * math.asin(350 / Rm)
    out = [Part("GOLF", "Golfare di sollevamento", CS, L["t"], 2, o, [(xp, 0, L["pin"])], note="UT 100 % della lamiera (SA-578 liv. C); foro lavorato a macchina"),
           Part("GOLF-P", "Piastra sotto golfare", CS, L["pad"], 2, rect(-w / 2, 0, w / 2, L["h"] + 200), note=f"calandrare a R int. {ro:.0f}")]
    zc = d.T_BASE + d.CHAIR_H
    xb = d.BASE_OD / 2 - 5                                         # origine sul filo piastra di base
    tl = [(0, 0, 0), (185, 0, 0), (335, 150, 0), (335, 450, 0), (185, 600, 0), (-35, 600, 0), (-35, zc + d.T_COMP, 0), (0, zc, 0)]
    out.append(Part("GOLF-C", "Golfare di coda (az. 90)", CS, 60.0, 1, tl, [(165, 300, 130.0)], note="asportare dopo il montaggio"))
    return out


def parts():
    return shell_plates() + cone_plates() + skirt_plates() + base_parts() + pads() + stiffeners() + tray_parts() + lugs()


# ------------------------------------------------------------------ DXF
# prefisso del codice -> (cartella, titolo)
FOLDERS = {"V": ("1_virole_e_cono", "Virole e cono"), "CONO": ("1_virole_e_cono", ""), "SK": ("2_supporto", "Supporto: mantello, base, fazzoletti"),
           "BASE": ("2_supporto", ""), "COMP": ("2_supporto", ""), "FAZZ": ("2_supporto", ""), "PAD": ("3_rinforzi_bocchelli", "Piastre di rinforzo dei bocchelli"),
           "ANV": ("4_anelli_vuoto", "Anelli di irrigidimento per il vuoto"), "PT": ("5_piatti", "Pannelli dei piatti"), "PI": ("5_piatti", ""), "GOLF": ("6_golfari", "Golfari di sollevamento")}


def path(p: Part):
    """Percorso del DXF relativo alla cartella di taglio."""
    k = re.match(r"[A-Z]+", p.code)[0]
    return f"{FOLDERS[k][0]}/C-101_{p.code}_sp{p.t:g}_pz{p.qty}.dxf"


def index(P):
    """README.md della cartella di taglio: elenco dei pezzi, apribile direttamente da GitHub."""
    it = lambda v, n=0: f"{v:,.{n}f}".replace(",", " ").replace(".", ",")
    L = ["# Sagome di taglio 1:1", "",
         f"{len(P)} file DXF in millimetri, uno per pezzo; massa totale {it(sum(p.mass * p.qty for p in P) / 1e3, 1)} t.", "",
         "**Prima di tagliare:** il progetto è emesso per approvazione, non per costruzione. Le dimensioni sono finite: sovrametalli, cianfrini e compensazione del taglio li aggiunge l'officina.", "",
         "| Layer | Uso |", "|---|---|", "| `TAGLIO` | contorni e fori da tagliare |", "| `MARCATURA` | si traccia, non si taglia |", "| `PIEGA` | linee di piega |", "| `TESTO` | codice, materiale, spessore, quantità |", "",
         "Il nome del file riporta codice, spessore (`sp`) e numero di pezzi (`pz`).", ""]
    for folder, title in [v for v in FOLDERS.values() if v[1]]:
        L += [f"## {title}", "", "| File | Descrizione | Materiale | Sp. mm | Pezzi | Ingombro mm | kg cad. |", "|---|---|---|---:|---:|---:|---:|"]
        L += [f"| [{p.code}]({path(p)}) | {p.descr.replace("estremita'", 'estremità')} | {p.mat} | {p.t:g} | {p.qty} | {it(p.bbox[0])} × {it(p.bbox[1])} | {it(p.mass, 1)} |" for p in P if path(p).startswith(folder + "/")]
        L.append("")
    with open(f"{OUT}/README.md", "w") as f:
        f.write("\n".join(L))


def write(p: Part, out=OUT):
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    for n, c in (("TAGLIO", 7), ("MARCATURA", 5), ("PIEGA", 1), ("TESTO", 3)):
        doc.layers.add(n, color=c)
    msp = doc.modelspace()
    pl = lambda P, layer, close=True: msp.add_lwpolyline(P, format="xyb", close=close, dxfattribs={"layer": layer})
    pl(p.outline, "TAGLIO")
    for c in p.cuts:
        pl(c, "TAGLIO")
    for x, y, D in p.holes:
        msp.add_circle((x, y), D / 2, dxfattribs={"layer": "TAGLIO"})
    W, H = p.bbox
    h = max(8.0, min(60.0, min(W, H) / 14))
    for k, P, lab in p.marks:
        if k == "foro":
            pl(P, "MARCATURA")
        elif k == "croce":
            x, y, r = P[0]
            msp.add_line((x - r, y), (x + r, y), dxfattribs={"layer": "MARCATURA"}), msp.add_line((x, y - r), (x, y + r), dxfattribs={"layer": "MARCATURA"})
        else:
            pl(P, "PIEGA" if k == "piega" else "MARCATURA", False)
        if lab:
            msp.add_text(lab, height=h * .6, dxfattribs={"layer": "TESTO"}).set_placement((P[0][0] + h * .3, P[0][1] + h * .3))
    P = flat(p.outline)
    x0, y0 = min(q[0] for q in P), min(q[1] for q in P)
    for i, l in enumerate([f"{d.TAG} {p.code} Rev. {d.REV} - {p.descr}", f"{p.mat}{' + placcatura 3 mm ' + p.clad if p.clad else ''}  sp. {p.t:g}  pz. {p.qty}  {p.mass:.1f} kg cad.", p.note]):
        if l:
            msp.add_text(l, height=h, dxfattribs={"layer": "TESTO"}).set_placement((x0, y0 - (2.2 + 1.7 * i) * h))
    f = f"{out}/{path(p)}"
    os.makedirs(os.path.dirname(f), exist_ok=True)
    doc.saveas(f)
    return f


if __name__ == "__main__":
    P = parts()
    for f in glob.glob(f"{OUT}/*/C-101_*.dxf"):              # niente sagome superate
        os.remove(f)
    for p in P:
        write(p)
        print(f"{p.code:14s} {p.descr[:62]:62s} t{p.t:3.0f} x{p.qty:4d}  {p.bbox[0]:8.1f} x {p.bbox[1]:7.1f}  {p.mass:8.1f} kg")
    index(P)
    print(len(P), "sagome; massa totale t", round(sum(p.mass * p.qty for p in P) / 1e3, 1))
