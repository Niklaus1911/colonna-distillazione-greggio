"""Tavole costruttive C-101 (DXF con quote native + PDF). Tutte le misure derivano da design.py / trays.py / model.py."""
from __future__ import annotations
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from . import design as d, trays as tr, model as m, mechanical as me
from .sheet import Sheet
from .std import flange

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
fz = lambda z: f"{z:+.0f}"
el = lambda z: f"EL. {(z - d.Z_GRADE) / 1000 + 0.2:+.3f}"      # quota impianto: piano finito +0.000, filo piastra +0.200
cosd, sind = lambda a: math.cos(math.radians(a)), lambda a: math.sin(math.radians(a))
GEN = ["Quote in mm; quote altimetriche z riferite alla linea di tangenza inferiore (TL inf. = 0).",
       "Azimut antiorario visto dall'alto; 0 = +X, 90 = +Y (Nord di impianto = 90).",
       "Costruzione: ASME BPVC Sez. VIII Div. 1; PED 2014/68/UE cat. IV mod. G (Organismo Notificato).",
       "Vedere elenco HOLD in documenti/C-101-DOC-001: vietata la costruzione prima della loro chiusura."]


def head_pts(D, t, z0, sgn, n=14):
    """Profilo destro del fondo dalla TL alla sommita', a offset t dalla faccia interna."""
    L, r, xc, zc, h, ang = m.head_profile(D, 0)
    P = [(D / 2 + t, z0)]
    for i in range(1, n + 1):
        a = ang * i / n
        P.append((xc + (r + t) * math.cos(a), z0 + sgn * (r + t) * math.sin(a)))
    for i in range(1, n + 1):
        a = ang + (math.pi / 2 - ang) * i / n
        P.append(((L + t) * math.cos(a), z0 + sgn * ((L + t) * math.sin(a) - h)))
    return P


def mirror(P):
    return [(-x, y) for x, y in P]


def shell_outline(v, inner=True):
    zt = d.Z_TOP_TL
    for s in (1, -1):
        for D, t, z0, sg in ((d.ID_TOP, d.T_HEAD_TOP, zt, 1), (d.ID_BOT, d.T_HEAD_BOT, 0, -1)):
            for off in ((0, t) if inner else (t,)):
                P = head_pts(D, off, z0, sg)
                v.poly(P if s > 0 else mirror(P))
        for c in d.COURSES:
            v.line(s * (c.ID / 2 + c.t), c.z0, s * (c.ID / 2 + c.t), c.z1)
            if inner:
                v.line(s * c.ID / 2, c.z0, s * c.ID / 2, c.z1)
        for z0, z1 in ((0, d.SF_HEAD), (zt - d.SF_HEAD, zt)):
            r = d.shell_at(z0 + 1)[0] / 2 + (d.T_HEAD_BOT if z0 == 0 else d.T_HEAD_TOP)
            v.line(s * r, z0, s * r, z1)
        v.line(s * (d.ID_BOT / 2 + d.T_CONE), d.Z_CONE_BOT, s * (d.ID_TOP / 2 + d.T_LOWER), d.Z_CONE_TOP)
        if inner:
            v.line(s * d.ID_BOT / 2, d.Z_CONE_BOT, s * d.ID_TOP / 2, d.Z_CONE_TOP)
        for z in d.STIFFENERS:
            r = m.out_radius(z)
            v.rect(s * r, z - d.STIFF_T / 2, s * (r + d.STIFF_W), z + d.STIFF_T / 2, "MEDIO")
        # mantello di supporto
        a, b = m.skirt_top(), d.Z_GRADE + d.T_BASE
        for t in ((0, d.T_SKIRT) if inner else (d.T_SKIRT,)):
            v.line(s * (d.skirt_id(a) / 2 + t), a, s * (d.skirt_id(b) / 2 + t), b)
    v.rect(-d.BASE_OD / 2, d.Z_GRADE, d.BASE_OD / 2, d.Z_GRADE + d.T_BASE)
    zc = b + d.CHAIR_H
    v.rect(-d.BASE_OD / 2 + 20, zc, d.BASE_OD / 2 - 20, zc + d.T_COMP, "MEDIO")
    v.line(0, d.Z_GRADE - 900, 0, d.Z_TOP_TL + 3000, "ASSI")


def nozzle_side(v, n, s):
    """Bocchello radiale visto di profilo (s = +1 destra, -1 sinistra)."""
    f = flange(n.nps, n.cls)
    ro, fr = m.out_radius(n.z), m.face_radius(n)
    for q in (1, -1):
        v.line(s * ro, n.z + q * n.od / 2, s * (fr - f["Y"]), n.z + q * n.od / 2)
        v.line(s * (fr - f["Y"]), n.z + q * n.od / 2, s * (fr - f["tf"]), n.z + q * f["X"] / 2)
    v.rect(s * (fr - f["tf"]), n.z - f["OD"] / 2, s * fr, n.z + f["OD"] / 2)
    if n.pad:
        v.rect(s * ro, n.z - n.pad[0] / 2, s * (ro + n.pad[1]), n.z + n.pad[0] / 2, "MEDIO")


def sheet_ga(R):
    s = Sheet("C-101-101", "Assieme generale", "A0V", "1:50")
    oy = 262
    # ---- prospetto
    v = s.view(118, oy, 50, "PROSPETTO DA AZ. 270", 118, 1150)
    shell_outline(v, inner=False)
    for c in d.COURSES:
        for z in (c.z0, c.z1):
            r = d.shell_at(z)[0] / 2 + c.t
            v.line(-r, z, r, z, "SOTTILE")
    for n in d.NOZZLES:
        if n.kind == "radial":
            sa = sind(n.az)
            f = flange(n.nps, n.cls)
            if abs(sa) < .02:
                nozzle_side(v, n, 1 if cosd(n.az) > 0 else -1)
            elif sa < 0:
                x = m.face_radius(n) * cosd(n.az)
                v.circle(x, n.z, f["OD"] / 2)
                v.circle(x, n.z, n.od / 2, "MEDIO")
                if n.pad:
                    v.circle(x, n.z, n.pad[0] / 2, "SOTTILE")
                v.text(x, n.z, n.tag, 2.5, "C", dy=-n.od / 100 - 4 if n.od < 400 else 0, bold=True)
    for p in d.PLATFORMS:
        a = [q for q in range(int(p.a0), int(p.a1) + 1) if sind(q) <= 0.01]
        x0, x1 = p.R1 * min(cosd(q) for q in a), p.R1 * max(cosd(q) for q in a)
        v.rect(x0, p.z - 150, x1, p.z, "MEDIO")
        for h in (550, 1100):
            v.line(x0, p.z + h, x1, p.z + h, "SOTTILE")
        for x in (x0, x1):
            v.line(x, p.z, x, p.z + 1100, "SOTTILE")
        v.text(p.R1, p.z, f"{p.no} {fz(p.z)}", 2.2, dx=1.5, dy=0.5)
    for z0, z1, az, r in m.ladder_plan():
        x = r * cosd(az)
        for q in (-190, 190):
            v.line(x + q, z0, x + q, z1 + 1100, "SOTTILE")
        for i in range(int((z1 - z0) // 280)):
            v.line(x - 190, z1 - 280 * i, x + 190, z1 - 280 * i, "SOTTILE")
    # ---- sezione
    v = s.view(300, oy, 50, "SEZIONE 0 - 180", 300, 1150)
    shell_outline(v)
    for t in d.TRAYS:
        g = tr.dims(t.D)
        H = tr.apron_height(t.n)
        for q in (1, -1):
            if t.kind == "C":
                v.line(q * g["xi"], t.z, q * g["Rb"], t.z)
                v.line(q * g["xi"], t.z + 50, q * g["xi"], t.z - H, "MEDIO")
            else:
                v.line(0, t.z, q * g["xo"], t.z)
                v.line(q * g["xo"], t.z + 50, q * g["xo"], t.z - H, "MEDIO")
        if t.n in (1, 5, 6, 7, 12, 13, 15, 16, 20, 22, 23, 25, 26, 30, 32, 33, 35, 36, 39, 40, 45):
            v.text(1000, t.z, f"{t.n}", 2.2, dy=0.6)
            v.level(-t.D / 2 - 60, t.z, fz(t.z), -1, 7)
    for n in d.DRAWS:
        z = d.TZ[n]
        v.rect(-200, z - 708, 200, z - 700, "MEDIO")
        v.rect(-110, z - 940, 110, z - 250, "SOTTILE")
    z = d.TZ[39]
    v.rect(-110, d.TZ[40] + 60, 110, z - 640, "MEDIO")
    h = m.HORN
    zn = d.NZ["N12"].z
    v.rect(-h["Ri"], zn + h["z0"], -h["Ri"] - 10, zn + h["z1"], "MEDIO")
    v.line(-h["Ri"], zn + h["z1"], -d.ID_TOP / 2, zn + h["z1"])
    v.poly([(-h["Ri"], zn - 480), (-h["Ri"] - 260, zn - 480), (-h["Ri"] - 260, zn + 520)], layer="MEDIO")
    for tag in ("N2", "N3", "N6", "N9"):
        n = d.NZ[tag]
        v.rect(-1700, n.z - n.od / 2, 1700, n.z + n.od / 2, "PLACCATURA")
        v.circle(0, n.z, n.od / 2, "MEDIO")
    v.circle(0, d.NZ["N13"].z, 110, "PLACCATURA")
    for n in d.NOZZLES:
        if n.kind == "radial" and abs(sind(n.az)) < .02:
            nozzle_side(v, n, 1 if cosd(n.az) > 0 else -1)
            v.text(m.face_radius(n) * cosd(n.az), n.z, n.tag, 2.5, "ML" if cosd(n.az) > 0 else "MR", dx=2 * cosd(n.az), bold=True)
    n1, n15 = d.NZ["N1"], d.NZ["N15"]
    for n, x in ((n1, 0), (n15, m.N15_R)):
        zf = d.Z_TOP_TL + m.HEAD_IN(d.ID_TOP) + d.T_HEAD_TOP + n.proj
        f = flange(n.nps, n.cls)
        v.rect(x - f["OD"] / 2, zf - f["tf"], x + f["OD"] / 2, zf)
        z0 = d.Z_TOP_TL + m.head_z(d.ID_TOP, x, d.T_HEAD_TOP)
        for q in (1, -1):
            v.line(x + q * n.od / 2, z0, x + q * n.od / 2, zf - f["tf"])
        v.text(x, zf, n.tag, 2.5, "C", dy=4, bold=True)
    n14 = d.NZ["N14"]
    xf, ze, RR = m.outlet_face(), m.OUTLET_Z, 457.2
    zb = -m.HEAD_IN(d.ID_BOT)
    for q in (1, -1):
        rr = RR - q * n14.od / 2
        v.line(q * n14.od / 2, zb, q * n14.od / 2, ze + RR)
        v.arc(RR, ze + RR, rr, 180, 270)
        v.line(RR, ze + q * n14.od / 2, xf, ze + q * n14.od / 2)
    v.rect(xf - 49, ze - 260, xf, ze + 260)
    v.text(xf, ze, "N14", 2.5, "ML", dx=2, bold=True)
    v.line(-1900, 2550, 1900, 2550, "TRATTEGGIO")
    v.text(300, 2550, "HLL +2550", 2.2, dy=.8)
    # zone di materiale
    for zn_ in d.ZONES:
        z0, z1 = max(zn_.z0, 0), min(zn_.z1, d.Z_TOP_TL)
        x = 3500
        v.dimv(z0, z1, x, 0)
        v.text(x, (z0 + z1) / 2, (f"{zn_.clad} plac. 3" if zn_.clad else "CA 3 mm") + f" / T {zn_.t_des:.0f}", 2.2, "C", 90, dx=4.5)
    v.dimv(0, d.Z_TOP_TL, 3500, 13)
    v.dimv(d.Z_GRADE, 0, 3500, 13)
    top = d.Z_TOP_TL + m.HEAD_IN(d.ID_TOP) + d.T_HEAD_TOP + 350
    v.dimv(d.Z_GRADE, top, 3500, 21)
    v.dimh(-d.ID_TOP / 2, d.ID_TOP / 2, 30200, 0, text="ID <>")
    v.dimh(-d.ID_BOT / 2, d.ID_BOT / 2, 3400, 0, text="ID <>")
    v.dimh(-d.BASE_OD / 2, d.BASE_OD / 2, d.Z_GRADE - 700, -8, text="OD <>")
    v.level(-2900, d.Z_GRADE, el(d.Z_GRADE), -1, 6)
    v.level(-2900, 0, "TL inf. " + el(0), -1, 3)
    v.level(-2900, d.Z_TOP_TL, "TL sup. " + el(d.Z_TOP_TL), -1, 3)
    # ---- orientamento
    v = s.view(620, 320, 25, "ORIENTAMENTO BOCCHELLI (pianta)", 620, 498)
    v.circle(0, 0, d.ID_TOP / 2 + 16)
    v.circle(0, 0, d.ID_BOT / 2 + 34, "TRATTEGGIO")
    v.line(-3300, 0, 3300, 0, "ASSI"), v.line(0, -3300, 0, 3300, "ASSI")
    g = {}
    for n in d.NOZZLES:
        if n.kind == "radial":
            g.setdefault(n.az, []).append(n)
    for az, ns in g.items():
        n = max(ns, key=lambda q: q.od)
        r0, r1 = d.ID_TOP / 2 + 16, m.face_radius(n)
        w = n.od / 2
        for q in (1, -1):
            v.line(r0 * cosd(az) - q * w * sind(az), r0 * sind(az) + q * w * cosd(az), r1 * cosd(az) - q * w * sind(az), r1 * sind(az) + q * w * cosd(az))
        o = flange(n.nps, n.cls)["OD"] / 2
        v.line(r1 * cosd(az) + o * sind(az), r1 * sind(az) - o * cosd(az), r1 * cosd(az) - o * sind(az), r1 * sind(az) + o * cosd(az))
        lab = [q.tag for q in ns]
        for i in range(0, len(lab), 4):
            v.text((r1 + 250) * cosd(az), (r1 + 250) * sind(az), ("%g°  " % az if i == 0 else "") + " ".join(lab[i:i + 4]), 2.6, "C", dx=16 * cosd(az), dy=(4 if sind(az) >= 0 else -4) * (1 + (len(lab) - 1) // 4 - i // 4 if sind(az) >= 0 else 1 + i // 4))
    v.text(0, 0, "Golfari 0 / 180", 2.4, "C", dy=4), v.text(0, 0, "Scale 236 / 304", 2.4, "C", dy=-4)
    # ---- tabelle
    x = 432
    rows = [("Sigla", "Servizio", "Pz", "DN / cl.", "Tipo", "z asse", "Azimut", "Faccia R", "Collo sp.", "Rinforzo OD x sp.")]
    for n in d.NOZZLES:
        zt = "assiale" if n.kind != "radial" else fz(n.z)
        fr = m.face_radius(n) if n.kind == "radial" else (m.outlet_face() if n.kind == "bottom" else "z " + fz(d.Z_TOP_TL + m.HEAD_IN(d.ID_TOP) + 18 + n.proj))
        rows.append((n.tag, n.service, 1, f'{n.nps:g}" / {n.cls}', "WN RF", zt, f"{n.az:g}", fr if isinstance(fr, str) else f"{fr:.0f}", f"{n.thk:g}", f"{n.pad[0]} x {n.pad[1]}" if n.pad else "-"))
    y = s.table(x, 1160, (12, 92, 8, 26, 18, 22, 18, 26, 20, 34), rows, "TABELLA BOCCHELLI", 5.0)
    b = R["bal"]
    rows = [("Dato", "Valore"), ("Codice", "ASME BPVC VIII Div. 1, stamp non richiesto; PED 2014/68/UE"), ("Fluido", "Idrocarburi + vapore, gruppo 1, tracce H2S / HCl"),
            ("Pressione di esercizio testa / flash", "1.05 / 1.45 bar(g)"), ("Pressione di progetto interna", f"{d.P_DES * 10:.1f} bar(g) in testa + battente"),
            ("Pressione di progetto esterna", "vuoto pieno a 150 °C"), ("Temperatura di progetto testa / centro / fondo", "250 / 360 / 400 °C"), ("MDMT", f"{d.MDMT:.0f} °C"),
            ("Efficienza giunti cat. A e B", "1.0 (RT / PAUT 100 %)"), ("Sovraspessore di corrosione", "3 mm non placcato; 0 mm + 3 mm placcatura altrove"),
            ("Prova idraulica (pressione in sommita')", f"{R['Pt'] * 10:.1f} bar(g)"), ("PWHT", "non richiesto da codice (P-No.1, t <= 38 mm); vedere HOLD 9"),
            ("Vento", "vb 25 m/s, cat. esposizione II (EN 1991-1-4 / NTC 2018)"), ("Sisma", "ag 0.10 g, suolo C, q 1.5 (NTC 2018, SLV)"),
            ("Portata greggio", f"{b['q']:.0f} m3/h std, {b['feed'] / 1e3:.0f} t/h, 33.4 API"), ("Piatti", "45 a valvole, 2 passi (39 ID 4800 + 6 ID 4200)"), ("Coibentazione", "lana minerale 100 mm + lamierino Al")]
    y = s.table(x, y - 14, (82, 115), rows, "DATI DI PROGETTO", 5.0)
    y2 = y
    rows = [("Parte", "Materiale")] + MATERIALS
    s.table(x + 203, y + len(DESROWS(rows)) * 0 + 17 * 5.0, (62, 130), rows, "MATERIALI", 5.0)
    M = R["mass"]
    W = R["base"]
    rows = [("Condizione", "Massa t", "V kN", "M base kNm"),
            ("Montaggio (solo apparecchio)", f"{M['montaggio'] / 1e3:.0f}", "", ""), ("Vuoto completo + vento", f"{M['vuoto'] / 1e3:.0f}", f"{R['wind_e']['V'][0] / 1e3:.0f}", f"{R['wind_e']['M'][0] / 1e6:.0f}"),
            ("Esercizio + vento", f"{M['esercizio'] / 1e3:.0f}", f"{R['wind']['V'][0] / 1e3:.0f}", f"{R['wind']['M'][0] / 1e6:.0f}"),
            ("Esercizio + sisma SLV (q=1.5)", f"{M['esercizio'] / 1e3:.0f}", f"{R['seis']['V'][0] / 1e3:.0f}", f"{R['seis']['M'][0] / 1e6:.0f}"),
            ("Prova idraulica + 33 % vento", f"{M['prova idraulica'] / 1e3:.0f}", f"{R['wind_h']['V'][0] / 1e3:.0f}", f"{R['wind_h']['M'][0] / 1e6:.0f}")]
    y3 = s.table(x, y2 - 14, (82, 30, 30, 40), rows, "CARICHI ALLA BASE (non fattorizzati)", 5.0)
    k = R["found"]
    s.notes(x + 203, y2 - 14, GEN + [f"Rigidezza rotazionale minima della fondazione: {k['K'] / 1e9:.0f} GN m/rad", f"  (frequenza propria su base rigida {k['n0']:.2f} Hz; minima ammessa {k['n_min']:.2f} Hz).",
                                  "Forature flange a cavallo degli assi principali."], h=2.4)
    rows = [("Virola", "z inf.", "z sup.", "ID", "Sp.", "Zona")] + [(c.no, fz(c.z0), fz(c.z1), f"{c.ID:.0f}", f"{c.t:.0f}", d.zone_at((c.z0 + c.z1) / 2).name) for c in d.COURSES]
    s.table(x, y3 - 22, (16, 22, 22, 18, 12, 60), rows, "VIROLE", 5.0)
    rows = [("Taglio", "kg/h", "T prel. °C")] + [(c.name, f"{b['m'][c.tag]:.0f}", f"{c.t_draw:.0f}") for c in m_cuts()] + [("Residuo atmosferico", f"{b['m']['AR']:.0f}", "346")]
    y4 = s.table(x + 203, y3 - 22, (76, 34, 40), rows, "BILANCIO DI MATERIA", 5.0)
    s.table(x + 203, y4 - 6, (46, 34, 34, 36), [("Pumparound", "kg/h", "MW", "T uscita/ritorno")] + [(k_, f"{b['pa_m'][k_]:.0f}", f"{b['pa_q'][k_] / 3.6e6:.1f}", f"{[c.t_draw for c in m_cuts() if c.tag == k_][0]:.0f} / {[c.t_draw for c in m_cuts() if c.tag == k_][0] - pr_dt(k_):.0f}") for k_ in ("KERO", "LGO", "HGO")], None, 5.0)
    return s


def DESROWS(r):
    return r


def m_cuts():
    from . import process as pr
    return pr.CUTS


def pr_dt(k):
    from . import process as pr
    return pr.PA_DT[k]


MATERIALS = [("Virole, fondi, cono", "SA-516 Gr. 70 normalizzato (UCS-66 curva D)"), (f"Placcatura z < {d.Z_410:+.0f}", "SA-240 410S, 3 mm, SA-264 (colaminata / esplosa)"),
             (f"Placcatura z > {d.Z_MONEL:+.0f}", "SB-127 N04400 (Monel 400), 3 mm, SA-265"), ('Colli <= 12"', "SA-106 Gr. B + riporto 309L/410S o Monel in zona placcata"),
             ('Colli 24" e 30"', "SA-516 Gr. 70 calandrato e placcato"), ("Flange", "SA-105N; faccia riportata in zona placcata"), ("Tiranti / dadi", "SA-193 B7 / SA-194 2H"),
             ("Guarnizioni", "spirometalliche AISI 316L / grafite (Monel in testa), anello int. + est."), (f"Piatti 1-{d.N_TRAY_MONEL}", "SB-127 N04400"), (f"Piatti {d.N_TRAY_MONEL + 1}-45 e interni", "SA-240 410S; valvole 410"),
             ("Mantello di supporto, base", "SA-516 Gr. 70"), ("Anelli per vuoto", "SA-516 Gr. 70"), ("Tirafondi", "ASTM F1554 Gr. 55, M56, zincati a caldo"), ("Piattaforme, scale", "S275JR zincato, grigliato 30x3"),
             ("Bulloneria interna", "A193 B6 (410) / Monel in testa"), ("Attacchi esterni", "SA-516 Gr. 70 su piastra")]


# ------------------------------------------------------------------ 102 sviluppo virole
def hole_dev(n, Rm, k=36):
    """Contorno del foro del bocchello sullo sviluppo al raggio medio."""
    r = n.od / 2
    P = []
    for i in range(k):
        a = 2 * math.pi * i / k
        P.append((Rm * math.asin(r * math.cos(a) / Rm), r * math.sin(a)))
    return P


def sheet_shell(R):
    s = Sheet("C-101-102", "Sviluppo virole e mappa saldature", "A1", "1:80")
    v = s.view(45, 60, 80)
    s.text(140, 566, "SVILUPPO MANTELLO VISTO DALL'ESTERNO (azimut 0 - 360 da sinistra)", 3.8, "C", bold=True)
    for c in d.COURSES:
        L = math.pi * (c.ID + c.t)
        v.rect(0, c.z0, L, c.z1)
        v.text(L, (c.z0 + c.z1) / 2, f"{c.no}  t={c.t:.0f}", 2.6, "ML", dx=2, bold=True)
        v.text(0, c.z0, fz(c.z0), 2, "R", dx=-1, dy=-.5)
    for c in d.COURSES:
        L = math.pi * (c.ID + c.t)
        v.line(0, c.z0, L, c.z0, "SALDATURE")
        for a in c.seam_az:
            v.line(a / 360 * L, c.z0, a / 360 * L, c.z1, "SALDATURE")
    v.line(0, d.COURSES[-1].z1, L, d.COURSES[-1].z1, "SALDATURE")
    v.text(0, d.COURSES[-1].z1, fz(d.COURSES[-1].z1), 2, "R", dx=-1, dy=-.5)
    for n in d.NOZZLES:
        if n.kind != "radial":
            continue
        ID, t = d.shell_at(n.z)
        Rm = (ID + t) / 2
        x0 = n.az / 360 * 2 * math.pi * Rm
        v.poly([(x0 + x, n.z + y) for x, y in hole_dev(n, Rm)], True, "MEDIO")
        if n.pad:
            v.circle(x0, n.z, n.pad[0] / 2, "SOTTILE")
        v.text(x0, n.z, n.tag, 2.2, "C", dy=0 if n.od > 400 else n.od / 160 + 2.3)
    for z in d.STIFFENERS:
        ID, t = d.shell_at(z)
        v.line(0, z, math.pi * (ID + t), z, "TRATTEGGIO")
    for a in range(0, 361, 45):
        v.text(a / 360 * math.pi * 4826, d.Z_TOP_TL, f"{a}°", 2.2, "C", dy=4)
    rows = [("Virola", "ID", "Sp.", "Altezza", "Sviluppo fibra media", "Lamiere", "Dim. lamiera finita", "Az. sald. long.", "Placcatura", "Massa kg")]
    tot = 0
    for c in d.COURSES:
        L = math.pi * (c.ID + c.t)
        w = L * c.t * (c.z1 - c.z0) * 7.85e-6
        tot += w
        cl = sorted({z.clad or "nessuna" for z in d.ZONES if z.z1 > c.z0 and z.z0 < c.z1})
        rows.append((c.no, f"{c.ID:.0f}", f"{c.t:.0f}", f"{c.z1 - c.z0:.0f}", f"{L:.1f}", 2, f"{L / 2:.1f} x {c.z1 - c.z0:.0f}", f"{c.seam_az[0]} / {c.seam_az[1]}", " + ".join(cl), f"{w:.0f}"))
    rows.append(("", "", "", "", "", "", "", "", "Totale", f"{tot:.0f}"))
    y = s.table(290, 555, (15, 16, 11, 18, 40, 18, 48, 34, 74, 24), rows, "DISTINTA LAMIERE MANTELLO (dimensioni finite, senza sovrametalli di cianfrino)", 5.4, 2.4)
    # dettagli giunti
    joint_details(s, 300, y - 26)
    s.notes(290, 170, ["Linee verdi: saldature. Tratteggio: anelli di irrigidimento esterni. Fori: bocchelli sulla fibra media.",
                       "Le lamiere si ordinano con sovrametallo 25 mm per lato; squadratura e cianfrino a cura dell'officina.",
                       "Tolleranze ASME UG-80: ovalizzazione <= 1 % del diametro nominale; per vuoto UG-80(b).",
                       "Circonferenza interna: +/- 6 mm. Rettilineita' complessiva: <= 1/1000, max 20 mm su TL-TL.",
                       "Disassamento giunti cat. A <= t/4 max 3 mm (cat. B: UW-33). Sulla placcatura: max 1.5 mm.",
                       "Fori dei bocchelli aperti dopo calandratura e saldatura delle virole.",
                       "Saldature longitudinali sfalsate di almeno 20° fra virole adiacenti e fuori dai discendenti laterali.",
                       "Transizione di spessore: raccordo esterno 1:3 (UW-9), allineamento sul diametro interno.",
                       "Lamiere SA-516 Gr. 70N con UT SA-578 livello B; aderenza placcatura UT SA-578 S7."], h=2.5)
    s.table(290, 98, (46, 46, 60, 82), [("Giunto", "Categoria / tipo", "Processo", "CND"), ("Long. virole", "A / tipo 1", "SAW + GMAW, riporto SMAW/ESW", "RT o PAUT 100 %, PT placcatura"), ("Circ. virole", "B / tipo 1", "SAW + GMAW", "RT o PAUT 100 %, PT placcatura"),
                                       ("Bocchelli", "D / UW-16.1", "GTAW + SMAW", "UT 100 % (NPS >= 6), MT/PT 100 %"), ("Mantello supporto-fondo", "tipo 1 con raccordo", "SMAW / FCAW", "UT 100 %, MT 100 %"), ("Attacchi interni", "cordoni", "SMAW E309L / ENiCu-7", "PT 100 %")], "GIUNTI E CONTROLLI", 5.2)
    return s


def joint_details(s, x, y):
    """Tre dettagli di cianfrino in scala 1:1 / 1:2."""
    def vj(ox, t, title, dbl, clad, sc):
        v = s.view(ox, y, sc)
        s.text(ox, y + 9, title, 2.8, "C", bold=True)
        g, f = 3, 2
        for q in (1, -1):
            if dbl:
                a = t * 2 / 3
                P = [(q * g / 2, -a), (q * (g / 2 + (a - f) * math.tan(math.radians(30))), 0), (q * 70, 0), (q * 70, -t), (q * (g / 2 + (t - a) * math.tan(math.radians(30))), -t), (q * g / 2, -a - f)]
            else:
                P = [(q * g / 2, -t), (q * g / 2, -t + f), (q * (g / 2 + (t - f) * math.tan(math.radians(30))), 0), (q * 70, 0), (q * 70, -t)]
            v.poly(P, True, "CONTORNO", "ANSI31")
            if clad:
                v.rect(q * 20, -t - 3, q * 70, -t, "PLACCATURA", "SOLID")
        v.dimv(-t, 0, 70, 6)
        v.text(0, 0, "60°", 2.5, "C", dy=3)
        if clad:
            v.dimh(-20, 20, -t - 3, -6)
            v.text(0, -t - 3, "ripristino placcatura (2 strati)", 2.3, "C", dy=-11)
        else:
            v.text(0, -t, "ripresa a rovescio", 2.3, "C", dy=-4)
    vj(x + 45, 16, "t = 16, V", False, False, 2)
    vj(x + 145, 26, "t = 26 placcata, X asimmetrica", True, True, 2)
    vj(x + 250, 34, "t = 34 placcata, X asimmetrica", True, True, 2)


# ------------------------------------------------------------------ 103 fondi e cono
def cone_dev():
    """Sviluppo del cono sulla fibra media: (r interno, r esterno, angolo totale gradi)."""
    a = math.radians(d.CONE_ALPHA)
    k = d.T_CONE / 2 / math.cos(a)
    r0, r1 = d.ID_BOT / 2 + k, d.ID_TOP / 2 + k
    return r0 / math.sin(a), r1 / math.sin(a), 360 * math.sin(a)


def skirt_dev():
    zt, zb = m.skirt_top(), d.Z_GRADE + d.T_BASE
    r0, r1 = (d.skirt_id(zt) + d.T_SKIRT) / 2, (d.skirt_id(zb) + d.T_SKIRT) / 2
    a = math.atan((r1 - r0) / (zt - zb))
    return r0 / math.sin(a), r1 / math.sin(a), 360 * math.sin(a)


def draw_head(v, D, t, z0, sg, clad):
    P0, P1 = head_pts(D, 0, z0, sg, 20), head_pts(D, t, z0, sg, 20)
    sf = z0 - sg * d.SF_HEAD
    P = [(D / 2, sf)] + P0 + P1[::-1] + [(D / 2 + t, sf)]
    v.poly(P + [], True, "CONTORNO", "ANSI31")
    v.poly(mirror(P), True, "CONTORNO", "ANSI31")
    if clad:
        for q in (1, -1):
            C = [(D / 2 - 3, sf)] + head_pts(D, -3, z0, sg, 20)
            v.poly(C if q > 0 else mirror(C), layer="PLACCATURA")
    v.line(-D / 2 - 250, z0, D / 2 + 250, z0, "ASSI"), v.line(0, z0 - sg * 300, 0, z0 + sg * (D / 4 + 500), "ASSI")


def sheet_heads(R):
    s = Sheet("C-101-103", "Fondi, cono e giunzioni", "A1", "1:25")
    L, r, xc, zc, h, ang = m.head_profile(d.ID_TOP, 0)
    v = s.view(180, 440, 25, "FONDO SUPERIORE", 180, 565)
    draw_head(v, d.ID_TOP, d.T_HEAD_TOP, 0, 1, True)
    v.dimh(-d.ID_TOP / 2, d.ID_TOP / 2, -50, -10, text="ID <>")
    v.dimv(0, m.HEAD_IN(d.ID_TOP), d.ID_TOP / 2, 14, x2=0)
    v.dimv(-50, 0, d.ID_TOP / 2 + 18, 6)
    v.leader(1500, m.head_z(d.ID_TOP, 1500), -12, -16, f"calotta R {L:.0f}", al="R")
    a = ang / 2
    v.leader(xc + r * math.cos(a), r * math.sin(a), -14, -8, f"raccordo r {r:.0f}")
    v.leader(-1500, m.head_z(d.ID_TOP, 1500, 18), -14, 12, f"sp. nom. {d.T_HEAD_TOP:.0f} / min. {d.T_HEAD_TOP_MIN:.0f} dopo formatura")
    v.leader(-700, m.head_z(d.ID_TOP, 700), 4, -20, "placcatura Monel 400 sp. 3")
    f = flange(30, 150)
    zf = m.HEAD_IN(d.ID_TOP) + 18 + 350
    for q in (1, -1):
        v.rect(q * 365, m.head_z(d.ID_TOP, 380) - 5, q * 381, zf - f["Y"], "CONTORNO")
        v.poly([(q * 365, zf), (q * 365, zf - f["Y"]), (q * 381, zf - f["Y"]), (q * f["X"] / 2, zf - f["tf"]), (q * f["OD"] / 2, zf - f["tf"]), (q * f["OD"] / 2, zf)], True)
        v.rect(q * 381, m.head_z(d.ID_TOP, 480, 18), q * 580, m.head_z(d.ID_TOP, 480, 34), "MEDIO")
    v.leader(400, zf - 40, 22, 6, 'N1 30" cl. 150')
    v.leader(m.N15_R, m.head_z(d.ID_TOP, m.N15_R, 18), 14, 12, f'N15 4" cl. 150, az. 15, R {m.N15_R:.0f}')
    v = s.view(180, 270, 25, "FONDO INFERIORE", 180, 325)
    L2, r2, xc2, _, h2, ang2 = m.head_profile(d.ID_BOT, 0)
    draw_head(v, d.ID_BOT, d.T_HEAD_BOT, 0, -1, True)
    v.dimh(-d.ID_BOT / 2, d.ID_BOT / 2, 50, 10, text="ID <>")
    v.dimv(0, -m.HEAD_IN(d.ID_BOT), d.ID_BOT / 2, 16, x2=0)
    v.leader(1400, -L2 + h2 + 260, -8, 14, f"calotta R {L2:.0f}")
    v.leader(500, -m.head_z(d.ID_BOT, 500, 36), 8, -12, f"sp. nom. {d.T_HEAD_BOT:.0f} / min. {d.T_HEAD_BOT_MIN:.0f}")
    v.leader(xc2 + r2 * math.cos(ang2 / 2), -r2 * math.sin(ang2 / 2), -14, 8, f"r {r2:.0f}")
    for q in (1, -1):
        v.line(q * (d.skirt_id(-60) / 2), -60, q * d.skirt_id(-1500) / 2, -1500)
        v.line(q * (d.skirt_id(-60) / 2 + 34), -60, q * (d.skirt_id(-1500) / 2 + 34), -1500)
    # cono
    v = s.view(440, 505, 25, "TRONCO DI CONO", 440, 565)
    z0, z1 = d.Z_CONE_BOT, d.Z_CONE_TOP
    A = lambda x, z: (x, z - z0)
    to = d.T_CONE / math.cos(math.radians(30))
    for q in (1, -1):
        r0, r1 = d.ID_BOT / 2, d.ID_TOP / 2
        v.poly([A(q * r0, z0), A(q * r1, z1), A(q * (r1 + 26), z1), A(q * (r1 + to - m.TAPER * math.tan(math.radians(30))), z1 - m.TAPER), A(q * (r0 + to), z0 + .1), A(q * (r0 + 34), z0)], True, "CONTORNO", "ANSI31")
        v.rect(q * r0, -300, q * (r0 + 34), 0, "MEDIO"), v.rect(q * r1, z1 - z0, q * (r1 + 26), z1 - z0 + 300, "MEDIO")
    v.line(0, -350, 0, 900, "ASSI")
    v.dimv(0, d.CONE_H, d.ID_TOP / 2 + 26, 10), v.dimh(-d.ID_BOT / 2, d.ID_BOT / 2, -300, -7, text="ID <>"), v.dimh(-d.ID_TOP / 2, d.ID_TOP / 2, d.CONE_H + 300, 6, text="ID <>")
    v.text(1600, 250, f"30°   t = {d.T_CONE:.0f}", 2.8, "C")
    # sviluppo cono
    ri, re_, th = cone_dev()
    v = s.view(440, 330, 80, "SVILUPPO CONO (fibra media)", 440, 455)
    for k in range(2):
        a0, a1 = 90 * k + 0, 90 * k + 90
        v.arc(0, 0, ri, a0, a1), v.arc(0, 0, re_, a0, a1)
    for a in (0, 90, 180):
        v.line(ri * cosd(a), ri * sind(a), re_ * cosd(a), re_ * sind(a), "SALDATURE")
    v.text(0, 1200, f"2 settori da {th / 2:.2f}°", 2.8, "C"), v.text(0, 700, f"r int. {ri:.1f}   r est. {re_:.1f}", 2.8, "C")
    # particolari giunzioni 1:2.5
    det(s)
    c = R["junc"]
    rows = [("Verifica", "Richiesto", "Disponibile"), ("Fondo sup. pressione interna", f"{R['heads']['top']['tr']:.1f} mm", f"{d.T_HEAD_TOP_MIN:.0f} mm"), ("Fondo inf. pressione interna", f"{R['heads']['bot']['tr']:.1f} mm", f"{d.T_HEAD_BOT_MIN:.0f} mm"),
            ("Cono pressione interna", f"{R['heads']['cone']['tr']:.1f} mm", f"{d.T_CONE - .3:.1f} mm"), ("Rinforzo est. grande App. 1-5", f"{c['grande']['Ar'] / 100:.0f} cm2", f"{c['grande']['Ae'] / 100:.0f} cm2"),
            ("Rinforzo est. piccola App. 1-5", f"{c['piccola']['Ar'] / 100:.0f} cm2", f"{c['piccola']['Ae'] / 100:.0f} cm2")]
    s.table(600, 555, (70, 32, 32), rows, "VERIFICHE", 5.4)
    s.notes(600, 505, ["Fondi 2:1 semiellittici equivalenti: R 0.9045 D, r 0.1727 D (UG-32).", "Formatura a caldo o a freddo + normalizzazione; deformazione", "  fibre UCS-79: trattamento se > 5 %.", "Fondi in spicchi + calotta o in 2 pezzi: saldature cat. A, RT 100 %.",
                       "Tolleranze di forma UG-81.", "Cono: 2 settori, saldature long. az. 90 / 270.", "Giunzioni cono raccordate a filo lato interno, R min 10;", "  bordo superiore esterno rastremato 1:3 sulla virola da 26."], h=2.4)
    return s


def det(s):
    """Particolari di giunzione."""
    v = s.view(80, 118, 4, "A - GIUNTO MANTELLO DI SUPPORTO / FONDO", 95, 190)
    D, t = d.ID_BOT, d.T_HEAD_BOT
    X0 = D / 2 - 60
    P0 = [(x, z) for x, z in head_pts(D, 0, 0, -1, 40) if x > D / 2 - 90]
    P1 = [(x, z) for x, z in head_pts(D, t, 0, -1, 40) if x > D / 2 - 90]
    v.poly([(x - X0, z) for x, z in [(D / 2, 120)] + P0 + P1[::-1] + [(D / 2 + 34, 120)]], True, "CONTORNO", "ANSI31")
    # il mantello e' smussato sulla faccia esterna del fondo; il cuneo e' tutto metallo d'apporto
    Q = [(x, z) for x, z in head_pts(D, t, 0, -1, 200) if z <= 0]
    rs = lambda z: d.skirt_id(z) / 2
    zi = min((abs(x - rs(z)), z) for x, z in Q if z < -100)[1]
    zo = zi + 75
    v.poly([(rs(zi) - X0, zi), (rs(zo) + d.T_SKIRT - X0, zo), (rs(-330) + d.T_SKIRT - X0, -330), (rs(-330) - X0, -330)], True, "CONTORNO", "ANSI37")
    W = [(x - X0, z) for x, z in Q if zi <= z <= -15]
    v.poly(W + [(rs(zi) - X0, zi), (rs(zo) + d.T_SKIRT - X0, zo), (rs(zo) + d.T_SKIRT - X0 + 4, zo + 45)], True, "SALDATURE", "SOLID")
    v.poly([(rs(zi) - X0, zi), (rs(zi) - X0 - 12, zi - 3), (rs(zi) - X0, zi - 14)], True, "SALDATURE", "SOLID")
    v.leader(rs(zo) + 34 - X0, zo + 30, 16, 14, "piena penetrazione, raccordo R >= 12\nmolato, UT + MT 100 %")
    v.leader(rs(-290) + 17 - X0, -290, 18, 4, f"mantello t {d.T_SKIRT:.0f}, smussato\nsulla curvatura del fondo")
    v.leader(rs(zi) - X0 - 6, zi - 6, -10, -12, "ripresa interna 10")
    v = s.view(255, 135, 2.5, "B - ANELLO DI SUPPORTO PIATTO", 270, 190)
    v.rect(100, -100, 126, 90, "CONTORNO", "ANSI31"), v.rect(97, -100, 100, 90, "PLACCATURA", "SOLID")
    v.rect(97 - 75, -15, 97, -3, "CONTORNO", "ANSI37"), v.rect(-60, -3, 77, 0, "MEDIO")
    for q in ((97, -3, 1), (97, -15, -1)):
        v.poly([(q[0], q[1]), (q[0] - 6, q[1]), (q[0], q[1] + 6 * q[2])], True, "SALDATURE", "SOLID")
    v.dimh(22, 97, -15, -9), v.dimh(77, 97, 0, 10)
    v.leader(-20, 0, -4, 14, "pannello 3 mm"), v.leader(50, -9, -14, -20, "anello 75 x 12\ncordone 6 sup. cont., 6 inf. 75/150")
    v = s.view(430, 110, 4, "C - ANELLO PER VUOTO", 430, 190)
    v.rect(-60, -110, -44, 110, "CONTORNO", "ANSI31"), v.rect(-44, -10, 156, 10, "CONTORNO", "ANSI37")
    for q in (1, -1):
        v.poly([(-44, q * 10), (-36, q * 10), (-44, q * 18)], True, "SALDATURE", "SOLID")
    v.dimh(-44, 156, 10, 12), v.dimv(-10, 10, 156, 6)
    v.text(-36, -10, "cordone 8, continuo sui 2 lati", 2.3, "L", dy=-9)
    v.text(-36, -10, "in 4 settori, giunti a piena penetrazione", 2.3, "L", dy=-13)
    v = s.view(570, 105, 4, "D - TRANSIZIONE 26 / 16", 570, 190)
    v.poly([(0, -120), (26, -120), (26, -30), (16, 0), (0, 0)], True, "CONTORNO", "ANSI31"), v.poly([(0, 3), (16, 3), (16, 120), (0, 120)], True, "CONTORNO", "ANSI31")
    v.rect(0, 0, 16, 3, "SALDATURE", "SOLID"), v.dimv(-30, 0, 26, 7), v.dimh(0, 26, -120, -5), v.dimh(0, 16, 120, 5)


# ------------------------------------------------------------------ 104 bocchelli
def weld_sizes(n):
    t = d.shell_at(n.z)[1] if n.kind == "radial" else (d.T_HEAD_TOP if n.kind == "top" else d.T_HEAD_BOT)
    tmin = min(19, t, n.thk)
    a1 = max(6, math.ceil(0.7 * tmin / 0.707))
    a2 = math.ceil(0.5 * min(19, n.pad[1], t) / 0.707) + 1 if n.pad else 0
    return t, a1, a2


def nozzle_section(s, ox, oy, sc, tag, title):
    n = d.NZ[tag]
    v = s.view(ox, oy, sc, title, ox + 30, oy + (n.pad[0] / 2 + 150) / sc + 12)
    ID, t = d.shell_at(n.z)
    ri = ID / 2
    f = flange(n.nps, n.cls)
    fr = m.face_radius(n)
    X = lambda r: r - ri
    yb = n.pad[0] / 2 + 130
    bore = n.od / 2 - n.thk
    clad = d.zone_at(n.z).clad
    for q in (1, -1):
        v.rect(0, q * n.od / 2, t, q * yb, "CONTORNO", "ANSI31")
        v.rect(t, q * n.od / 2, t + n.pad[1], q * n.pad[0] / 2, "CONTORNO", "ANSI37")
        xe = X(fr - f["Y"])
        v.rect(0 if not clad else -3, q * bore, xe, q * n.od / 2, "CONTORNO", "ANSI31")
        v.poly([(xe, q * bore), (X(fr), q * bore), (X(fr), q * f["RF"] / 2), (X(fr) - 2, q * f["RF"] / 2), (X(fr) - 2, q * f["OD"] / 2), (X(fr - f["tf"]), q * f["OD"] / 2), (X(fr - f["tf"]), q * f["X"] / 2), (xe, q * n.od / 2)], True, "CONTORNO", "ANSI31")
        if clad:
            v.rect(-3, q * n.od / 2, 0, q * yb, "PLACCATURA", "SOLID"), v.rect(-3, q * (bore - 3), X(fr), q * bore, "PLACCATURA", "SOLID")
        _, a1, a2 = weld_sizes(n)
        tp = t + n.pad[1]
        v.poly([(tp, q * n.od / 2), (tp + a1, q * n.od / 2), (tp, q * (n.od / 2 + a1))], True, "SALDATURE", "SOLID")
        v.poly([(t, q * n.pad[0] / 2), (tp, q * n.pad[0] / 2), (t, q * (n.pad[0] / 2 + a2))], True, "SALDATURE", "SOLID")
    v.line(-120, 0, X(fr) + 100, 0, "ASSI")
    v.dimh(0, X(fr), -yb, -6, text="<>"), v.dimv(-n.od / 2, n.od / 2, X(fr), 9, text="OD <>")
    v.dimv(-n.pad[0] / 2, n.pad[0] / 2, X(fr), 17, text="rinforzo <>"), v.dimh(0, t, yb, 5), v.dimv(-f["OD"] / 2, f["OD"] / 2, X(fr), 25, text="flangia <>")
    return v


def sheet_nozzles(R):
    s = Sheet("C-101-104", "Bocchelli e passi uomo", "A1", "indicata")
    nozzle_section(s, 70, 440, 5, "N7", 'TIPO 1 - N7 12" cl. 300')
    nozzle_section(s, 70, 190, 10, "N12", 'TIPO 2 - N12 30" cl. 300')
    v = nozzle_section(s, 330, 165, 10, "M5", 'TIPO 3 - PASSO D\'UOMO 24" cl. 300')
    n = d.NZ["M5"]
    f = flange(24, 300)
    x = m.face_radius(n) - d.shell_at(n.z)[0] / 2
    v.rect(x + 4.5, -f["OD"] / 2, x + 4.5 + f["tf"], f["OD"] / 2, "CONTORNO")
    v.line(x + 40, f["OD"] / 2 + 60, x + 40, f["OD"] / 2 + 260, "MEDIO")
    rows = [("Sigla", "Pz", "DN/cl.", "z", "Az.", "Collo OD x sp.", "Lung. collo", "Rinforzo", "Mant. t", "a1", "a2", "Ar cm2", "Adisp cm2", "Flangia OD x sp.", "BCD", "Tiranti")]
    rr = {q["n"].tag: q for q in R["rein"]}
    for n in d.NOZZLES:
        f = flange(n.nps, n.cls)
        t, a1, a2 = weld_sizes(n)
        q = rr[n.tag]
        ln = f"{m.face_radius(n) - f['Y'] - d.shell_at(n.z)[0] / 2 + 5:.0f}" if n.kind == "radial" else "svil."
        rows.append((n.tag, 1, f'{n.nps:g}"/{n.cls}', fz(n.z) if n.kind == "radial" else "assiale", f"{n.az:g}", f"{n.od:g} x {n.thk:g}", ln, f"{n.pad[0]} x {n.pad[1]}" if n.pad else "-", f"{t:.0f}", a1, a2 or "-",
                     f"{q['Ar'] / 100:.0f}" if "Ar" in q else "esente", f"{q['Aav'] / 100:.0f}" if "Ar" in q else "UG-36", f"{f['OD']} x {f['tf']}", f"{f['BC']}", f"{f['n']} x {f['bolt']}\""))
    y = s.table(240, 560, (13, 8, 22, 22, 14, 38, 24, 30, 18, 10, 10, 20, 24, 40, 22, 30), rows, "TABELLA COSTRUTTIVA BOCCHELLI", 5.6, 2.4)
    s.notes(240, y - 14, ["Collo passante (set-in) a piena penetrazione + cordone a1 (cateto) sul rinforzo; a2 = cateto cordone esterno rinforzo (UW-16).",
                          "Rinforzi: foro spia 1/4\" NPT in basso, prova con aria 1 bar prima della prova idraulica; calandrati su raggio esterno mantello.",
                          "In zona placcata: interno collo, bordo e faccia flangia riportati, min 3 mm finiti (410S / Monel 400), PT 100 %.",
                          "Lunghezza collo: grezza, dal filo interno mantello alla saldatura flangia, + 5 mm; intestare in opera sulla curvatura.",
                          "Flange NPS <= 24 ASME B16.5; NPS 30 ASME B16.47 serie A. Finitura faccia Ra 3.2 - 6.3.",
                          "Tolleranze: quota asse +/- 6 mm; azimut +/- 6 mm sull'arco; faccia +/- 5 mm; inclinazione faccia max 0.5°.",
                          "Passi d'uomo: coperchio cieco B16.5, tiranti con lubrificazione al MoS2, gruetta a bandiera (d 48), maniglie interne ed esterne.",
                          "Bocchelli DN 50: irrigiditi con 2 fazzoletti 50 x 8 a 90°; esclusi dal calcolo del rinforzo (UG-36(c)(3)).",
                          "Carichi da tubazioni: valori ammissibili da stabilire con WRC 537/297 o FEM (HOLD 5)."], h=2.6, dy=4.8)
    v = s.view(640, 130, 15, "GRUETTA COPERCHIO", 645, 215)
    v.circle(0, 0, 457), v.circle(0, 0, 406.4, "ASSI"), v.circle(0, 0, 305, "TRATTEGGIO")
    for i in range(24):
        a = 7.5 + 15 * i
        v.circle(406.4 * cosd(a), 406.4 * sind(a), 20.6, "SOTTILE")
    v.rect(505, -250, 553, 720, "MEDIO"), v.rect(0, 693, 529, 741, "MEDIO"), v.rect(-10, 517, 10, 717, "MEDIO"), v.rect(489, -230, 569, -140)
    v.dimh(0, 529, 741, 7), v.dimv(0, 717, 553, 9)
    return s


# ------------------------------------------------------------------ 105 supporto
def sheet_skirt(R):
    s = Sheet("C-101-105", "Mantello di supporto e ancoraggio", "A1", "indicata")
    zg = d.Z_GRADE
    v = s.view(125, 530, 40, "SEZIONE", 125, 572)
    Y = lambda z: z
    for q in (1, -1):
        for t in (0, d.T_SKIRT):
            v.line(q * (d.skirt_id(-60) / 2 + t), -60, q * (d.skirt_id(zg + d.T_BASE) / 2 + t), zg + d.T_BASE)
        P = head_pts(d.ID_BOT, d.T_HEAD_BOT, 0, -1)
        v.poly(P if q > 0 else mirror(P))
        v.line(q * (d.ID_BOT / 2 + 34), 0, q * (d.ID_BOT / 2 + 34), 700)
    v.rect(-d.BASE_OD / 2, zg, d.BASE_OD / 2, zg + d.T_BASE)
    zc = zg + d.T_BASE + d.CHAIR_H
    v.rect(-d.BASE_OD / 2 + 20, zc, d.BASE_OD / 2 - 20, zc + d.T_COMP, "MEDIO")
    v.line(0, zg - 300, 0, 800, "ASSI")
    a = m.ACCESS
    v.poly([(d.skirt_id(a["z"]) / 2 * cosd(45) + 300 * cosd(45) * cosd(i), a["z"] + 300 * sind(i)) for i in range(0, 360, 15)], True, "TRATTEGGIO")
    v.leader(d.skirt_id(a["z"]) / 2 * cosd(45) - 200, a["z"], -18, 14, "2 accessi d.600\naz. 45 / 225, z -5300")
    v.rect(d.skirt_id(m.OUTLET_Z) / 2 - 70, m.OUTLET_Z - 250, d.skirt_id(m.OUTLET_Z) / 2 + 130, m.OUTLET_Z + 250, "MEDIO")
    v.leader(d.skirt_id(m.OUTLET_Z) / 2, m.OUTLET_Z + 100, 20, 8, f"passaggio N14 d.500 az. 0\nz {m.OUTLET_Z:.0f}")
    v.leader(-d.skirt_id(m.VENTS["z"]) / 2, m.VENTS["z"], 14, -8, "8 sfiati d.88.9 az. 22.5 + 45 i\nz -1250")
    v.dimv(zg, 0, -d.BASE_OD / 2, -10, x2=-d.ID_BOT / 2 - 34), v.dimh(-d.BASE_OD / 2, d.BASE_OD / 2, zg, -9, text="OD <>")
    v.dimh(-d.SKIRT_ID_BASE / 2, d.SKIRT_ID_BASE / 2, zg + 1900, 0, text="ID base <>"), v.dimh(-d.SKIRT_ID_TOP / 2, d.SKIRT_ID_TOP / 2, 0, 12, text="ID a z=0 <>")
    v.text(1400, -3600, f"t = {d.T_SKIRT:.0f}  SA-516 Gr. 70", 2.6, "C")
    # pianta tirafondi
    v = s.view(400, 420, 25, "PIANTA PIASTRA DI BASE", 400, 562)
    for r, l in ((d.BASE_OD / 2, "CONTORNO"), (d.BASE_ID / 2, "CONTORNO"), (d.SKIRT_ID_BASE / 2, "MEDIO"), (d.SKIRT_ID_BASE / 2 + d.T_SKIRT, "MEDIO"), (d.BCD / 2, "ASSI")):
        v.circle(0, 0, r, l)
    gg = d.GUSSET_GAP / 2
    for i in range(d.N_BOLTS):
        az = (i + .5) * 360 / d.N_BOLTS
        v.circle(d.BCD / 2 * cosd(az), d.BCD / 2 * sind(az), d.BOLT_D / 2 + 6)
        for q in (gg, gg + d.GUSSET_T, -gg, -gg - d.GUSSET_T):
            r0, r1 = d.SKIRT_ID_BASE / 2 + 34, d.BASE_OD / 2 - 30
            v.line(r0 * cosd(az) - q * sind(az), r0 * sind(az) + q * cosd(az), r1 * cosd(az) - q * sind(az), r1 * sind(az) + q * cosd(az), "SOTTILE")
    v.line(-2950, 0, 2950, 0, "ASSI"), v.line(0, -2950, 0, 2950, "ASSI")
    st = 360 / d.N_BOLTS
    v.text(0, 350, f"{d.N_BOLTS} fori d.{d.BOLT_D + 12:.0f} per M56", 3.2, "C"), v.text(0, 100, f"su BCD {d.BCD:.0f}", 3.2, "C"), v.text(0, -200, f"passo {st:.3f}°, primo a {st / 2:.3f}° dagli assi", 2.8, "C")
    v.text(0, -500, f"piastra OD {d.BASE_OD:.0f} / ID {d.BASE_ID:.0f} x {d.T_BASE:.0f}", 2.8, "C"), v.text(0, -760, "4 settori da 90°, giunti a piena penetrazione", 2.5, "C")
    # sedia 1:5
    v = s.view(160, 125, 6, "SEDIA TIRAFONDO - SEZIONE RADIALE", 160, 250)
    R0 = d.SKIRT_ID_BASE / 2 - 100
    X = lambda r: r - R0 - 400
    v.rect(X(d.BASE_ID / 2), 0, X(d.BASE_OD / 2), d.T_BASE, "CONTORNO", "ANSI31")
    ro0 = d.skirt_id(zg + d.T_BASE) / 2 + 34
    ro1 = d.skirt_id(zc) / 2 + 34
    v.poly([(X(ro0 - 34), d.T_BASE), (X(ro0), d.T_BASE), (X(ro1 - 2), 560), (X(ro1 - 36), 560)], True, "CONTORNO", "ANSI31")
    v.poly([(X(ro0), d.T_BASE), (X(d.BASE_OD / 2 - 30), d.T_BASE), (X(d.BASE_OD / 2 - 30), d.T_BASE + d.CHAIR_H), (X(ro1), d.T_BASE + d.CHAIR_H)], True, "CONTORNO")
    v.rect(X(ro1), d.T_BASE + d.CHAIR_H, X(d.BASE_OD / 2 - 20), d.T_BASE + d.CHAIR_H + d.T_COMP, "CONTORNO", "ANSI31")
    xb = X(d.BCD / 2)
    v.rect(xb - 28, -160, xb + 28, 615, "MEDIO"), v.rect(xb - 49, 453, xb + 49, 498, "MEDIO"), v.rect(xb - 49, 500, xb + 49, 545, "MEDIO"), v.line(xb, -190, xb, 640, "ASSI")
    v.dimv(0, d.T_BASE, X(d.BASE_OD / 2), 6), v.dimv(d.T_BASE, d.T_BASE + d.CHAIR_H, X(d.BASE_OD / 2), 6), v.dimv(d.T_BASE + d.CHAIR_H, d.T_BASE + d.CHAIR_H + d.T_COMP, X(d.BASE_OD / 2), 6)
    v.dimh(X(d.SKIRT_ID_BASE / 2 + 34), xb, 0, -8), v.dimh(xb, X(d.BASE_OD / 2), 0, -8)
    v.leader(X(ro0) - 33, d.T_BASE + 2, -14, 14, "piena penetrazione\nbase-mantello, UT 100 %")
    v.leader(X(d.BASE_OD / 2) - 120, 260, 32, 10, f"2 fazzoletti sp. {d.GUSSET_T:.0f}, luce {d.GUSSET_GAP:.0f}\ncordoni 10 sui 2 lati")
    W = R["base"]
    rows = [("Combinazione", "N kN", "M kNm", "Traz./bullone kN", "sigma bull. MPa", "sigma cls MPa", "t base rich. mm")] + [(k, f"{x['W'] / 1e3:.0f}", f"{x['M'] / 1e6:.0f}", f"{max(x['F'], 0) / 1e3:.0f}", f"{x['sb']:.0f}", f"{x['fc']:.1f}", f"{x['tb']:.0f}") for k, x in W.items()]
    y = s.table(545, 560, (78, 24, 26, 36, 36, 32, 38)[:7], rows, "ANCORAGGIO", 5.4)
    s.notes(545, y - 14, [f"Tirafondi M56 ASTM F1554 Gr. 55, L = 1900 mm con piastra annegata (lunghezza: HOLD 4).", "Dado + controdado; pretensione solo di serraggio controllato, tiraggio dopo la malta.", "Malta espansiva 25 - 50 mm sotto la piastra, fck >= 40 MPa.",
                          "Dima di posa tirafondi: tolleranza +/- 1.5 mm sul singolo, +/- 3 mm sul cerchio.", "Fori anello di compressione d.64 (dopo posa: rondella saldata sp. 8).", "Resistente al fuoco: intonaco cementizio 50 mm esterno + interno (UL 1709, 2 h).", "Mantello di supporto: 2 virole coniche x 2 settori; sviluppo in DXF di taglio.",
                          "2 morsetti di terra AISI 316 M12, az. 135 / 315, z -5900.", "Verticalita' in opera: <= H/1000 e max 25 mm in sommita'."], h=2.5)
    ri, re_, th = skirt_dev()
    s.table(545, y - 74, (62, 60), [("Sviluppo mantello (fibra media)", ""), ("raggio interno", f"{ri:.1f}"), ("raggio esterno", f"{re_:.1f}"), ("angolo totale", f"{th:.4f}°"), ("generatrice", f"{re_ - ri:.1f}")], None, 5.2)
    v = s.view(420, 215, 15, "RINFORZO APERTURA ACCESSO", 420, 262)
    v.rect(-600, -17, -300, 17, "CONTORNO", "ANSI31"), v.rect(300, -17, 600, 17, "CONTORNO", "ANSI31")
    for q in (1, -1):
        v.rect(q * 280, -100, q * 300, 100, "CONTORNO", "ANSI37")
    v.dimh(-300, 300, -100, -6, text="d <>"), v.dimv(-100, 100, 600, 7, x2=600), v.text(0, 0, "manicotto 200 x 20", 2.5, "C")
    return s


# ------------------------------------------------------------------ 106/107 piatti
def draw_panel(v, p, sx, sy, holes=True, layer="MEDIO"):
    P = p["pts"]
    q = []
    for i, a in enumerate(P):
        b = P[(i + 1) % len(P)]
        bl = 0
        if a[2]:
            da = math.atan2(b[1], b[0]) - math.atan2(a[1], a[0])
            bl = math.tan(da / 4) * sx * sy
        q.append((sx * a[0], sy * a[1], bl))
    v.poly(q, True, layer)
    if holes:
        for x, y in p["holes"]:
            v.circle(sx * x, sy * y, tr.D_HOLE / 2, "SOTTILE")


def tray_plan(v, D, kind, pat):
    g = tr.dims(D)
    v.circle(0, 0, g["Rb"])
    v.arc(0, 0, g["Rb"] - tr.RING_W, 0, 360, "TRATTEGGIO")
    for p in tr.panels(D, pat):
        for sx in (1, -1):
            for sy in ((1,) if p["k"] == 0 else (1, -1)):
                draw_panel(v, p, sx, sy, holes=sx > 0)
    xi, xo, Rd = g["xi"], g["xo"], g["Rd"]
    xw = xo if kind == "S" else xi
    l = math.sqrt(Rd ** 2 - xw ** 2)
    xb = xi if kind == "S" else xo
    lb = math.sqrt((g["Rb"] - 80) ** 2 - (xb + 40) ** 2)
    for q in (1, -1):
        v.line(q * xw, -l, q * xw, l)
        for e in (-40, 40):
            v.line(q * xb + e, -lb, q * xb + e, lb, "TRATTEGGIO")
        if kind == "S":
            v.text(q * (xo + g["Rb"]) / 2, 0, "discendente", 2.4, "C", 90)
        else:
            v.text(q * (xo + Rd) / 2, 0, "ingresso", 2.4, "C", 90)
    v.text(0, 0, "ingresso" if kind == "S" else "discendente", 2.4, "C", 90)
    v.line(-g["Rb"] - 150, 0, g["Rb"] + 150, 0, "ASSI"), v.line(0, -g["Rb"] - 150, 0, g["Rb"] + 150, "ASSI")
    for p in tr.panels(D, pat):
        xs = [a[0] for a in p["pts"]]
        ys = [a[1] for a in p["pts"]]
        v.text(-(min(xs) + (.5 if max(ys) - min(ys) > 380 else .3) * (max(xs) - min(xs))), (min(ys) + max(ys)) / 2 + (55 if p["k"] == 0 else 0), p["name"] + (" (passo d'uomo)" if p["k"] == 0 else ""), 2.6, "C")
    v.dimh(xi, xo, -g["Rb"], -6), v.dimh(-xi, xi, -g["Rb"], -6), v.dimh(xo, g["Rb"], -g["Rb"], -6), v.dimh(-g["Rb"], g["Rb"], -g["Rb"], -14, text="d bore <>")


def tray_sheet(R, no, D, pats):
    s = Sheet(no, f"Piatti a valvole ID {D:.0f}", "A1", "1:20")
    g = tr.dims(D)
    main = pats[-1]
    v = s.view(150, 420, 20, "PIATTO TIPO S (pari, discendenti laterali)", 150, 570)
    tray_plan(v, D, "S", main)
    v = s.view(425, 420, 20, "PIATTO TIPO C (dispari, discendente centrale)", 425, 570)
    tray_plan(v, D, "C", main)
    # sezione
    v = s.view(150, 215, 20, "SEZIONE TIPICA", 150, 262)
    for z, k in ((0, "C"), (-610, "S"), (-1220, "C")):
        for q in (1, -1):
            if k == "C":
                v.line(q * g["xi"], z, q * g["Rd"], z), v.line(q * g["xi"], z + 50, q * g["xi"], z - 565, "MEDIO")
                xb = g["xo"]
            else:
                v.line(0, z, q * g["xo"], z), v.line(q * g["xo"], z + 50, q * g["xo"], z - 565, "MEDIO")
                xb = g["xi"]
            v.rect(q * xb - 40, z - 203, q * xb + 40, z - 3, "SOTTILE")
            v.rect(q * (g["Rb"] - 75), z - 15, q * g["Rb"], z - 3, "SOTTILE")
    for q in (1, -1):
        v.line(q * g["Rb"], -1900, q * g["Rb"], 250)
    v.dimv(-610, 0, g["Rb"], 9), v.dimv(-1220, -610, g["Rb"], 9), v.leader(-g["xi"], -588, -24, -14, "luce 45"), v.leader(g["xo"], -560, -10, 7, "stramazzo h 50")
    # valvola e bordi
    v = s.view(345, 190, 2, "VALVOLA V-1", 345, 262)
    v.rect(-60, -3, -19.5, 0, "CONTORNO", "ANSI31"), v.rect(19.5, -3, 60, 0, "CONTORNO", "ANSI31")
    v.rect(-24, 9.5, 24, 11, "CONTORNO")
    for q in (1, -1):
        v.rect(q * 17, -9, q * 18.5, 9.5), v.rect(q * 18, -9, q * 22, -7.5)
    v.rect(-24, 0, 24, 1.5, "TRATTEGGIO"), v.dimh(-19.45, 19.45, -9, -7, text="foro d 38.9"), v.dimh(-24, 24, 11, 6, text="d <>"), v.leader(24, 5, 16, 12, "alzata max 9.5")
    v = s.view(470, 190, 4, "BORDO PANNELLO (irrigidimento)", 470, 262)
    v.poly([(-150, 0), (0, 0), (0, -60), (-3, -60), (-3, -3), (-150, -3)], True, "CONTORNO"), v.poly([(3, 0), (150, 0), (150, -3), (3, -3)], True, "CONTORNO")
    v.dimv(-60, 0, 0, 14), v.leader(1.5, -1.5, -8, 12, "gioco 3"), v.leader(80, -3, 6, -12, "clip a frizione M10 passo 200")
    rows = [("Pannello", "Pz/piatto", "Ingombro x (mm)", "Ingombro y (mm)")] + [f"" for _ in ()]
    head = ["Pannello", "Pz/piatto", "Dim. x", "Dim. y"] + [f"Fori tipo {p}" for p in pats] + ["Massa kg"]
    rows = [head]
    for i, p in enumerate(tr.panels(D, main)):
        xs, ys = [a[0] for a in p["pts"]], [a[1] for a in p["pts"]]
        A = panel_area(p) - len(p["holes"]) * math.pi * tr.D_HOLE ** 2 / 4
        rows.append([p["name"], p["qty"], f"{max(xs) - min(xs):.0f}", f"{max(ys) - min(ys):.0f}"] + [len(tr.panels(D, q)[i]["holes"]) for q in pats] + [f"{A * 3 * 7.75e-6 + (p["fl"][1] - p["fl"][0] if p["fl"] else 0) * 57 * 3 * 7.75e-6:.1f}"])
    rows.append(["Totale valvole", "", "", ""] + [tr.valves(D, q) for q in pats] + [""])
    y = s.table(600, 555, (30, 20, 22, 22) + (22,) * len(pats) + (22,), rows, "PANNELLI ATTIVI", 5.4)
    use = {"A": "piatti 1-12", "R": "piatti 13-39", "E": "piatti 40-45"}
    y = s.table(600, y - 12, (24, 44, 40, 40), [("Tipo foratura", "Impiego", "Passo file (x)", "Area fori / area attiva")] + [(p, use[p], f"{tr.PITCH[p]:.0f}", f"{tr.hole_fraction(D, {'R': 'B'}.get(p, p)) * 100:.1f} %") for p in pats], None, 5.4)
    hy = [("Sezione", "Flood %", "dP mbar", "Stram. m3/h/m", "Disc. %")] + [(q["name"].split(" - ")[0] + " " + q["name"].split(" - ")[1][:22], f"{q['flood'] * 100:.0f}", f"{q['dp']:.1f}", f"{q['qw']:.0f}", f"{q['backup'] * 100:.0f}") for q in R["trays"] if (q["key"] == "E") == (D == d.ID_BOT)]
    y = s.table(600, y - 14, (64, 22, 22, 32, 22), hy, "IDRAULICA (portata 100 %)", 5.4)
    y = s.notes(600, y - 14, ["File di 5 fori su modulo pannello 400, passo y 72, sfalsamento +/- 18 mm.", "Pannelli attraversabili da passo d'uomo 24\"; P1 di ogni campata amovibile", "  sopra e sotto (passo d'uomo di piatto 397 x " + f"{g['xo'] - g['xi'] - 6:.0f}).", "Livello: +/- 3 mm su tutto il piatto; stramazzo +/- 1.5 mm, regolabile +/- 10.",
                              "Luce sotto grembiule: 45 mm. Grembiuli sp. 5 mm imbullonati a", "  barre 60 x 10 saldate al mantello.", "Travi: I saldate h 200, ali 80 x 10, anima 8; appoggi con asole.", "Fori di drenaggio d 12, 2 per zona d'ingresso.", "Prova di tenuta e di sollevamento valvole a cura del fornitore piatti.",
                              "Sagome di taglio 1:1: cartella dxf_taglio."], h=2.4)
    # dettaglio foratura
    p0 = tr.panels(D, main)[0]
    xs = [a[0] for a in p0["pts"]]
    xa, xb = min(xs), max(xs)
    v = s.view(140 - (xa + xb) / 20, 55, 10, f"PANNELLO P1 - FORATURA TIPO {main}", 140, 98)
    draw_panel(v, p0, 1, 1, layer="CONTORNO")
    v.dimv(-198.5, 198.5, xb, 8), v.dimh(xa, xb, 198.5, 6)
    hx = sorted({round(x, 2) for x, _ in p0["holes"]})
    y0 = min(y for x, y in p0["holes"] if abs(x - hx[0]) < .1)
    v.dimh(xa, hx[0], -198.5, -6), v.dimh(hx[0], hx[1], -198.5, -6), v.dimh(hx[1], hx[2], -198.5, -6)
    col = sorted(y for x, y in p0["holes"] if abs(x - hx[0]) < .1)
    v.dimv(col[0], col[1], xa, -7)
    return s


def panel_area(p):
    P = p["pts"]
    A = 0
    for i, a in enumerate(P):
        b = P[(i + 1) % len(P)]
        A += (a[0] * b[1] - b[0] * a[1]) / 2
        if a[2]:
            R2 = a[0] ** 2 + a[1] ** 2
            t = math.atan2(b[1], b[0]) - math.atan2(a[1], a[0])
            A += R2 / 2 * (t - math.sin(t))
    return A


# ------------------------------------------------------------------ 108 interni
def sheet_internals(R):
    s = Sheet("C-101-108", "Interni speciali", "A1", "indicata")
    h = m.HORN
    v = s.view(140, 430, 30, "TROMBA VAPORI ZONA FLASH (pianta)", 140, 570)
    Rb = d.ID_TOP / 2 - 3
    v.circle(0, 0, Rb)
    a0, a1 = 180 - h["half"], 180 + h["half"]
    v.arc(0, 0, h["Ri"], a0, a1), v.arc(0, 0, h["Ri"] + 10, a0, a1)
    for a in (a0, a1):
        v.line(h["Ri"] * cosd(a), h["Ri"] * sind(a), Rb * cosd(a), Rb * sind(a), "TRATTEGGIO")
    for k in (-3, -2, -1, 1, 2, 3):
        a = 180 + 22 * k
        v.line(h["Ri"] * cosd(a), h["Ri"] * sind(a), Rb * cosd(a), Rb * sind(a), "SOTTILE")
    v.poly([(-1760, 420), (-2020, 0), (-1760, -420)], layer="CONTORNO")
    for q in (1, -1):
        v.line(-Rb, q * 381, -2750, q * 381), v.circle(0, q * 800, 109.5)
    v.line(-2900, 0, 2600, 0, "ASSI"), v.line(0, -2600, 0, 2600, "ASSI")
    v.dimh(-h["Ri"], 0, -Rb, -6, text="R <>"), v.text(0, 1500, "2 calate overflash d 219.1 x 6", 2.4, "C"), v.text(700, 0, f"settore {2 * h['half']:.0f}°, sp. 10", 2.6, "C", dy=5)
    v = s.view(360, 440, 30, "TROMBA (sezione az. 180)", 360, 570)
    v.line(-Rb, -900, -Rb, 1700), v.rect(-h["Ri"] - 10, h["z0"], -h["Ri"], h["z1"]), v.rect(-Rb, h["z1"], -h["Ri"], h["z1"] + 10)
    v.poly([(-1760, 480 + 40), (-Rb, 520), (-Rb, 360), (-1820, 460), (-1760, 460)], True, "SOTTILE"), v.circle(0, 0, 1, "SOTTILE")
    for q in (1, -1):
        v.line(-2900, q * 381, -Rb, q * 381)
    v.line(-3000, 0, 300, 0, "ASSI"), v.dimv(h["z0"], h["z1"], -h["Ri"], 10), v.dimv(0, h["z1"], -h["Ri"], 18)
    # pozzetto prelievo
    v = s.view(150, 235, 25, "POZZETTO DI PRELIEVO (sez. longitudinale, piatti 15 / 25 / 35)", 150, 312)
    l = tr.chord(d.ID_TOP, 200) / 2
    v.line(-l, 0, l, 0, "TRATTEGGIO"), v.rect(-l + 15, -708, l - 15, -700)
    for q in (1, -1):
        v.line(q * l, -1100, q * l, 200)
    for y in (-1500, -500, 500, 1300):
        v.rect(y - 109.5, -940, y + 109.5, -250, "MEDIO")
    v.line(-l, -1000, l, -1000), v.rect(l, -420 - 162, l + 300, -420 + 162, "MEDIO"), v.text(l + 300, -420, "N4 / N7 / N10", 2.4, "ML", dx=1)
    v.dimv(-700, 0, -l, -8), v.dimv(-700, -250, -1500 - 109.5, -4), v.dimv(-1000, -700, -l, -8), v.dimh(-1500, -500, -940, -9), v.dimh(-500, 500, -940, -9), v.dimh(500, 1300, -940, -9)
    v.text(0, -120, "4 troppopieni d 219.1 x 6", 2.4, "C")
    v = s.view(400, 236, 40, "DISTRIBUTORE RIFLUSSO / PUMPAROUND (pianta)", 400, 312)
    v.circle(0, 0, Rb, "SOTTILE")
    for q in (1, -1):
        v.rect(q * 1700 - 84, -1000, q * 1700 + 84, 1000)
        for i in range(19):
            v.circle(q * 1730, -900 + 100 * i, 8, "SOTTILE")
    v.rect(-1700, -109.5, 1700, 109.5), v.rect(-109.5, 109.5, 109.5, Rb)
    v.dimh(-1700, 1700, -1000, -8), v.dimv(-1000, 1000, 1700, 20)
    v = s.view(150, 95, 25, "DISTRIBUTORE VAPORE DI STRIPPING N13", 150, 135)
    rb = d.ID_BOT / 2 - 3
    v.rect(-1100, -109.5, rb, 109.5), v.line(rb, -400, rb, 400), v.line(-rb, -400, -rb, 400), v.line(-rb, 0, rb + 200, 0, "ASSI")
    for i in range(38):
        v.circle(-1000 + 75 * i, -75, 9.5, "SOTTILE")
    v.dimh(-1100, rb, -109.5, -8), v.text(500, 200, "2 x 38 fori d 19 a 45° verso il basso, passo 75", 2.4, "C")
    v = s.view(400, 85, 15, "ROMPIVORTICE FONDO", 400, 135)
    z = 0
    v.rect(-330, 225, 330, 235), v.rect(-300, 25, 300, 225, "MEDIO"), v.rect(-162, -250, 162, 0, "TRATTEGGIO"), v.poly([(-700, 65), (-350, 16), (0, 0), (350, 16), (700, 65)]), v.dimh(-330, 330, 235, 5, text="d <>"), v.dimv(25, 225, 300, 14)
    rows = [("Componente", "Pz", "Materiale", "Note"), ("Distributore N2", 1, "Monel 400", "6\" sch 40 + rami 4\", 38 fori d 16"), ("Distributori N3 / N6 / N9", 3, "TP410S", "8\" + rami 6\", 38 fori d 16 a 30°"), ("Pozzetti di prelievo", 3, "SA-240 410S", "sp. 8, tenuta con saldatura continua"),
            ("Collettore overflash P39", 1, "SA-240 410S", "2 calate 8\" fino a P40"), ("Tromba vapori", 1, "SA-240 410S", "sp. 10, a settori da passo d'uomo"), ("Distributore vapore", 1, "TP410S", "8\", estremita' cieca"), ("Guardia idraulica P45", 1, "SA-240 410S", "vasca sp. 6"), ("Rompivortice", 1, "SA-240 410S", "croce 600 x 200 sp. 12")]
    s.table(560, 555, (62, 10, 40, 110), rows, "ELENCO INTERNI SPECIALI", 5.6)
    s.notes(560, 490, ["Tutti i componenti imbullonati devono passare da un passo d'uomo 24\" (ID 577).", "Tromba: deflettore a V centrale; ingresso radiale, velocita' sul bocchello N12", "  da confermare con la fase bifase effettiva (HOLD 2).", "Pozzetti: prova di tenuta con acqua, perdita max 5 l/min.", "Dilatazioni differenziali: fori asolati lato mobile, un solo punto fisso.", "Distributori: supporto a mantello lato opposto al bocchello, guida scorrevole.", "Saldature interne in zona placcata: strato tampone 309L (410S) / ERNiCu-7 (Monel)."], h=2.5)
    return s


# ------------------------------------------------------------------ 109 piattaforme
def sheet_access(R):
    s = Sheet("C-101-109", "Piattaforme, scale e sollevamento", "A1", "indicata")

    def plan(ox, oy, p, lad, title):
        v = s.view(ox, oy, 40, title, ox, oy + 118)
        full = p.a1 - p.a0 >= 359
        for r in (p.R0, p.R1):
            v.arc(0, 0, r, p.a0 % 360, (p.a1 % 360) if not full else p.a0 % 360 + 360)
        if not full:
            for a in (p.a0, p.a1):
                v.line(p.R0 * cosd(a), p.R0 * sind(a), p.R1 * cosd(a), p.R1 * sind(a))
        v.circle(0, 0, m.out_radius(min(p.z, d.Z_TOP_TL - 60)), "MEDIO")
        span = p.a1 - p.a0
        nb = max(2, math.ceil(math.radians(span) * p.R1 / 2000))
        for i in range(nb + (0 if full else 1)):
            a = m.clear_az(p, p.a0 + (span * i / nb if full else 1.2 + (span - 2.4) * i / nb))
            r0 = p.R0 if full else m.out_radius(p.z)
            v.line(r0 * cosd(a), r0 * sind(a), p.R1 * cosd(a), p.R1 * sind(a), "TRATTEGGIO")
        z0, z1, az, r = lad
        c = [(r - 60, -390), (r + 760, -390), (r + 760, 390), (r - 60, 390)]
        v.poly([(x * cosd(az) - y * sind(az), x * sind(az) + y * cosd(az)) for x, y in c], True, "CONTORNO")
        v.line(-4000, 0, 4000, 0, "ASSI"), v.line(0, -4000, 0, 4000, "ASSI")
        v.text(0, -4150, f"R int. {p.R0:.0f} - R est. {p.R1:.0f}; settore {p.a0:.0f}° - {p.a1 % 360 if not full else 360:.0f}°; botola scala az. {az:.0f}", 2.5, "C")
    lp = m.ladder_plan()
    P = d.PLATFORMS
    plan(130, 440, P[5], lp[5], "TIPO 1 - PASSI D'UOMO (P1-P3, P5, P7, P9-P11)")
    plan(340, 440, P[6], lp[6], "TIPO 2 - RIPOSO (P0, P4, P6, P8)")
    plan(130, 190, P[-1], lp[-1], "TIPO 3 - TESTA (P12)")
    # mensola e parapetto
    v = s.view(300, 175, 20, "MENSOLA E PARAPETTO", 330, 308)
    p = P[5]
    ro = m.out_radius(p.z)
    v.line(0, -1200, 0, 1200), v.rect(0, -180, p.R1 - ro - 8, -30), v.rect(p.R0 - ro, -30, p.R1 - ro, 0, "MEDIO"), v.poly([(0, -1000), (0, -850), (p.R1 - ro - 300, -180), (p.R1 - ro - 150, -180)], True)
    x = p.R1 - ro - 24
    v.rect(x - 21, 0, x + 21, 1100), v.rect(x + 10, 0, x + 16, 100, "MEDIO")
    for h in (550, 1100):
        v.circle(x, h, 17)
    v.dimv(0, 1100, x + 21, 10), v.dimv(0, 550, x + 21, 4), v.dimh(0, p.R0 - ro, -1000, -6), v.dimh(p.R0 - ro, p.R1 - ro, -1000, -6), v.dimv(-1000, 0, 0, -8)
    # golfare
    L = me.LUG
    v = s.view(440, 235, 20, "GOLFARE DI SOLLEVAMENTO (2, az. 0 / 180)", 470, 308)
    xp = L["pad"] + L["arm"] - 20
    v.rect(-16, -1600, 0, 350, "MEDIO"), v.rect(0, -L["h"] - 100, L["pad"], 100), v.poly([(20, -L["h"]), (80, -L["h"]), (xp + L["R"], -L["h"] + 700), (xp + L["R"], 0)]), v.arc(xp, 0, L["R"], 0, 180), v.line(xp - L["R"], 0, 20, 0), v.circle(xp, 0, L["pin"] / 2)
    v.dimh(20, xp, L["R"], 5), v.dimv(-L["h"], 0, xp + L["R"], 9), v.leader(xp, 0, 26, 8, f"foro d {L['pin']:.0f}, sp. {L['t']:.0f}\nR {L['R']:.0f}"), v.leader(10, -1350, 24, -4, "piastra 700 x 1500 x 20\ncordone 14 continuo")
    v.text(0, 100, f"z asse {fz(m.lug_z())}", 2.4, dx=16, dy=16)
    rows = [("N.", "z grigliato", "Quota impianto", "Settore", "R int.", "R est.", "Area m2")] + [(p.no, fz(p.z), el(p.z), f"{p.a0:.0f} - {p.a1 % 360 if p.a1 - p.a0 < 359 else 360:.0f}", f"{p.R0:.0f}", f"{p.R1:.0f}", f"{(p.a1 - p.a0) / 360 * math.pi * (p.R1 ** 2 - p.R0 ** 2) / 1e6:.1f}") for p in P]
    y = s.table(500, 555, (16, 28, 36, 34, 22, 22, 24), rows, "PIATTAFORME", 5.4)
    rows = [("Scala", "da z", "a z", "Dislivello", "Azimut", "Asse R", "Gabbia")] + [(i + 1, fz(a), fz(b), f"{b - a:.0f}", f"{c:.0f}", f"{r_ + 26:.0f}", "si'" if b - a > 3000 else "no") for i, (a, b, c, r_) in enumerate(lp)]
    y = s.table(500, y - 14, (16, 28, 28, 28, 24, 24, 24), rows, "SCALE ALLA MARINARA", 5.4)
    s.notes(690, 555, ["EN ISO 14122-2/-3/-4.", "Carico: 5 kPa (manutenzione).", "Grigliato 30x3 / 34x38, fissato con ganci.", "Zincatura a caldo EN ISO 1461.", "Cancelletto autochiudente a ogni botola.", "Tirafascia inferiore 100 mm su bordo int.", "Pioli d 25 passo 280, luce 450.", "Rampe max 6 m con cambio asse.", "Mensole saldate a piastrine 10 mm", "  applicate prima della prova idraulica."], h=2.4)
    lf = R["lift"]
    s.notes(690, 470, [f"Massa montaggio {lf['W'] / 9810:.0f} t.", f"Carico per golfare {lf['F'] / 1e3:.0f} kN", "  (dinamico 1.35, ripartizione 0.55).", "Piano di sollevamento e WRC 537:", "  HOLD 6 (ditta di montaggio)."], "SOLLEVAMENTO", h=2.4)
    return s


SHEETS = {"101": sheet_ga, "102": sheet_shell, "103": sheet_heads, "104": sheet_nozzles, "105": sheet_skirt,
          "106": lambda R: tray_sheet(R, "C-101-106", d.ID_TOP, ("A", "R")), "107": lambda R: tray_sheet(R, "C-101-107", d.ID_BOT, ("E",)), "108": sheet_internals, "109": sheet_access}


def make(k):
    return SHEETS[k](me.run()).save(OUT + "/disegni")


if __name__ == "__main__":
    want = sys.argv[1:] or list(SHEETS)
    with ProcessPoolExecutor(4) as ex:
        for n in ex.map(make, want):
            print(n)
