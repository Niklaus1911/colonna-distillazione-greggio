"""Esporta STEP (per sottoassieme, completo, dettaglio piatto) e rendering PNG."""
import math
import os
import zipfile
from concurrent.futures import ProcessPoolExecutor
import cadquery as cq
from . import design as d, model as m, trays as tr
from .check3d import NAMES, sub

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
FILES = {"involucro": "C-101-01_involucro", "bocchelli": "C-101-02_bocchelli", "interni": "C-101-03_interni", "supporto": "C-101-04_supporto",
         "accessi": "C-101-05_piattaforme_scale", "sollevamento": "C-101-06_sollevamento"}


def valve():
    """Valvola mobile tipo V-1: disco d.48, tre gambe, alzata max 11 mm. z=0 filo superiore piatto, valvola aperta."""
    s = [m.cyl(24, 1.5, (0, 0, 9.5))]
    for i in range(3):
        leg = m.box(17, 18.5, -3.5, 3.5, -tr.T_DECK - 6, 9.5).fuse(m.box(18, 22, -3.5, 3.5, -tr.T_DECK - 6, -tr.T_DECK - 4.5))
        s.append(m.rotz(leg, 120 * i))
    return m.comp(s)


def tray_detail():
    """Coppia di piatti consecutivi 17 (C) e 18 (S) completi di valvole."""
    a = cq.Assembly(name="DETTAGLIO_PIATTI")
    v = valve()
    for n, z in ((17, 0.0), (18, -d.TS)):
        t = d.TRAYS[n - 1]
        s = cq.Assembly(name=f"Piatto_{n}")
        c = {"pannelli": "tray", "pannelli_ingresso": "tray", "stramazzi": "dc", "travi": "beam", "anello_supporto": "ring"}
        for k, sh in m.tray_master(t.D, t.kind, "R").items():
            s.add(sh, name=f"P{n}_{k}", color=m.COL[c[k]])
        s.add(m.aprons(t.D, t.kind, tr.apron_height(n)), name=f"P{n}_discendenti", color=m.COL["dc"])
        pts = []
        for p in tr.panels(t.D, "R"):
            for x, y in p["holes"]:
                for sx in (1, -1):
                    for sy in ((1,) if p["k"] == 0 else (1, -1)):
                        pts.append((sx * x, sy * y))
        g = cq.Assembly(name=f"P{n}_valvole_{len(pts)}")
        for i, (x, y) in enumerate(pts):
            g.add(v, name=f"V{n}_{i}", loc=cq.Location(cq.Vector(x, y, 0)), color=m.COL["pipe"])
        s.add(g, name=g.name)
        a.add(s, name=f"Piatto_{n}", loc=cq.Location(cq.Vector(0, 0, z)))
    return a


def step(name):
    os.makedirs(f"{OUT}/step", exist_ok=True)
    if name == "completo":
        a = cq.Assembly(name="C-101")
        for k in NAMES:
            s = sub(k)
            a.add(s, name=s.name)
        f = f"{OUT}/step/C-101-00_assieme_completo.step"
    elif name == "piatti":
        a, f = tray_detail(), f"{OUT}/step/C-101-07_dettaglio_piatti.step"
    else:
        a, f = sub(name), f"{OUT}/step/{FILES[name]}.step"
    a.export(f)
    if os.path.getsize(f) > 20e6:                       # file grandi: zip (limite 100 MB di GitHub)
        with zipfile.ZipFile(f + ".zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.write(f, os.path.basename(f))
        os.remove(f)
        f += ".zip"
    return f, os.path.getsize(f) / 1e6


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        for f, s in ex.map(step, ["completo", "interni", "piatti", "bocchelli", "involucro", "accessi", "supporto", "sollevamento"]):
            print(f"{os.path.basename(f):45s} {s:7.1f} MB")
