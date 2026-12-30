"""Visualizzatore 3D da condividere: output/web/index.html + model.json (geometria tassellata dal modello CAD).

model.json e' un vettore con un record per riga: prima le mesh uniche {o, s, p, i, open}, poi le parti {id, g, n, d, k, a}.
Posizioni in interi a 16 bit (scala s in mm), indici a 16 o 32 bit, codificati base64 per restare un file di testo.
"""
import base64
import json
import math
import os
import re
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location
import cadquery as cq
from . import design as d, trays as tr
from .bom import classify, rho
from .check3d import NAMES, sub

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "output", "web")
SECT = {"A": "rettifica nafta/kero", "PA1": "pumparound kero", "B": "rettifica kero/LGO", "PA2": "pumparound LGO",
        "C": "rettifica LGO/HGO", "PA3": "pumparound HGO", "D": "lavaggio", "E": "stripping"}

VALVE_D, LIFT = 47.6, 9.0       # disco della valvola V-1 aperta (vedi export3d.valve)


def it(v, dec=0):
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")


def tri(faces):
    P, T, base = [], [], 0
    for f in faces:
        loc = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(f.wrapped, loc)
        if t is None:
            continue
        m, n = loc.Transformation(), t.NbNodes()
        for i in range(1, n + 1):
            q = t.Node(i).Transformed(m)
            P.append((q.X(), q.Y(), q.Z()))
        rev = (f.wrapped.Orientation() == TopAbs_REVERSED) != m.IsNegative()
        for i in range(1, t.NbTriangles() + 1):
            a, b, c = t.Triangle(i).Get()
            T.append((base + a - 1, base + (c if rev else b) - 1, base + (b if rev else c) - 1))
        base += n
    return P, T


def tessellate(shape, defl):
    """[(mesh, aperta, colore o None)]. Pannelli forati: solo la faccia superiore, con il disco della valvola al posto di ogni foro."""
    fs = shape.Faces()
    deck = [f for f in fs if f.geomType() == "PLANE" and any(abs(w.Length() - math.pi * tr.D_HOLE) < 0.01 for w in f.innerWires())]
    if not deck:
        BRepMesh_IncrementalMesh(shape.wrapped, defl, False, 0.45)
        return [(tri(fs), 0, None)]
    ids = {hash(f) for f in deck}
    P, T, rest = [], [], []
    for f in fs:
        if hash(f) in ids:
            if f.normalAt().z < 0:
                continue
            f, ws = cq.Face.makeFromWires(f.outerWire()), f.innerWires()
            for w in ws:
                c, n = w.Center(), len(P)
                P += [(c.x + VALVE_D / 2 * math.cos(i * math.pi / 4), c.y + VALVE_D / 2 * math.sin(i * math.pi / 4), c.z + LIFT) for i in range(8)]
                T += [(n, n + i, n + i + 1) for i in range(1, 7)]
        else:
            s = BRepAdaptor_Surface(f.wrapped)
            if s.GetType() == GeomAbs_Cylinder and abs(s.Cylinder().Radius() - tr.D_HOLE / 2) < 0.01:
                continue
        BRepMesh_IncrementalMesh(f.wrapped, defl, False, 0.45)
        rest.append(f)
    return [(tri(rest), 1, None), ((P, T), 1, "8a6a4c")]


def pack(PT, open_):
    P, T = np.array(PT[0], float), np.array(PT[1], int)
    lo, hi = P.min(0), P.max(0)
    s = max((hi - lo).max() / 65535, 1e-6)
    q = np.round((P - lo) / s).astype("<u2")
    b = lambda a: base64.b64encode(a.tobytes()).decode()
    r = {"o": [round(float(x), 3) for x in lo], "s": round(float(s), 7), "p": b(q), "i": b(T.astype("<u2" if len(P) < 65536 else "<u4")), "w": 2 if len(P) < 65536 else 4}
    return dict(r, open=1) if open_ else r


def describe(sub_, top, leaf, mass):
    """(id, nome, dati) della parte selezionabile cui appartiene un solido."""
    if sub_ == "bocchelli":
        n = d.NZ[top]
        D = [["Servizio", n.service], ["Diametro", f'{n.nps:g}" classe {n.cls}']]
        if n.kind == "radial":
            D += [["Quota asse", f"+{it(n.z)} mm"], ["Azimut", f"{n.az:g}°"]]
        if n.pad:
            D.append(["Piastra di rinforzo", f"Ø {it(n.pad[0])} × {n.pad[1]:g} mm"])
        return top, ("Passo d'uomo " if top[0] == "M" else "Bocchello " if top[0] == "N" else "Strumento ") + top, D
    if m := re.match(r"Piatto_(\d+)", top):
        t = d.TRAYS[int(m[1]) - 1]
        g = classify(sub_, f"P{t.n:02d}_pannelli")
        return top, f"Piatto {t.n}", [["Sezione", SECT[t.section]], ["Quota", f"+{it(t.z)} mm"], ["Discendenti", "centrale" if t.kind == "C" else "laterali"], ["Valvole", it(tr.valves(t.D, tr.pattern(t.section)))], ["Materiale", g[2]]]
    if m := re.match(r"Piattaforma_(P\d+)", top):
        p = next(p for p in d.PLATFORMS if p.no == m[1])
        return top, f"Piattaforma {p.no}", [["Piano di calpestio", f"{p.z - d.Z_GRADE:+,.0f} mm dal suolo".replace(",", " ")], ["Settore", f"{(p.a1 - p.a0):g}°"], ["Raggi", f"{it(p.R0)} – {it(p.R1)} mm"]]
    if top.startswith("Scala_"):
        return top, top.replace("_", " "), [["Tipo", "alla marinara con gabbia"]]
    c = classify(sub_, leaf)
    pid = re.sub(r"_\d+[AB]?$", "", leaf) if re.match(r"Fazzoletto|Tirafondo", leaf) else leaf
    nm = {"Fazzoletto": "Fazzoletti di ancoraggio", "Tirafondo": "Tirafondi M56"}.get(pid) or (c[1][:1].upper() + c[1][1:] if sub_ == "involucro" else leaf.replace("_", " "))
    D = [["Materiale", c[2]]]
    if m := re.match(r"Virola_(V\d+)", leaf):
        q = next(q for q in d.COURSES if q.no == m[1])
        nm = f"Virola {q.no}"
        D = [["Diametro interno", f"{it(q.ID)} mm"], ["Spessore", f"{q.t:g} mm"], ["Quote", f"+{it(q.z0)} / +{it(q.z1)} mm"], ["Saldature longitudinali", " / ".join(f"{a:g}°" for a in q.seam_az)]] + D
    elif sub_ != "involucro" and c[1] and c[1] != nm:
        D.insert(0, ["Descrizione", c[1]])
    return pid, nm, D


def job(k):
    a, cache, meshes, parts = sub(k), {}, [], {}

    def walk(n, loc, col, top):
        L, col = loc * n.loc, n.color or col
        if n.obj is not None:
            q = id(n.obj)
            if q not in cache:
                v = n.obj.Volume()
                ix = []
                for PT, op, own in tessellate(n.obj, 1.5 if k in ("bocchelli", "sollevamento") else 3.0):
                    if PT[1]:
                        meshes.append(pack(PT, op))
                        ix.append((len(meshes) - 1, own))
                cache[q] = (ix, v)
            ix, v = cache[q]
            leaf = n.name
            pid, nm, D = describe(k, top or leaf, leaf, v)
            p = parts.setdefault(pid, {"id": pid, "g": k, "n": nm, "d": D, "k": [], "m": 0.0, "q": 0})
            p["m"] += v * rho(classify(k, leaf)[2]) * 1e-6
            p["q"] += 1
            T = L.wrapped.Transformation()
            M = [round(T.Value(r, c), 7) for r in (1, 2, 3) for c in (1, 2, 3, 4)]
            hexc = "".join(f"{round(x * 255):02x}" for x in col.toTuple()[:3])
            for i, own in ix:
                p["k"].append([i, own or hexc, 0 if M == [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0] else M])
        for c in n.children:
            walk(c, L, col, top or (c.name if c.children else None))
    walk(a, cq.Location(), cq.Color(0.7, 0.7, 0.7), None)
    return k, meshes, list(parts.values())


def build():
    from . import model as m
    os.makedirs(OUT, exist_ok=True)
    meshes, parts = [], []
    with ProcessPoolExecutor(3) as ex:
        for k, ms, ps in ex.map(job, NAMES):
            for p in ps:
                p["k"] = [[i + len(meshes), c, M] for i, c, M in p["k"]]
                mass, q = p.pop("m"), p.pop("q")
                p["d"] = [x for x in p["d"] if x[1]] + ([["Massa", f"{it(mass)} kg" + (f" ({q} pezzi)" if p["id"] in ("Tirafondo", "Fazzoletto") else "")]] if k != "accessi" and mass >= 1 else [])
                if k == "bocchelli" and d.NZ[p["id"]].kind == "radial":
                    n = d.NZ[p["id"]]
                    r, a = m.face_radius(n), math.radians(n.az)
                    p["a"] = [round(r * math.cos(a)), round(r * math.sin(a)), n.z]
            meshes += ms
            parts += ps
    f = f"{OUT}/model.json"
    with open(f, "w") as h:
        h.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in meshes + parts) + "\n]\n")
    with open(f"{HERE}/web_viewer.html") as h, open(f"{OUT}/index.html", "w") as w:
        w.write(h.read().replace("/*TOT*/8e6", str(os.path.getsize(f))))
    nt = [len(base64.b64decode(x["i"])) // x["w"] // 3 for x in meshes]
    print(f"{len(meshes)} mesh, {len(parts)} parti, triangoli unici {sum(nt)}, in scena {sum(nt[i] for p in parts for i, *_ in p['k'])}, {os.path.getsize(f) / 1e6:.1f} MB")


if __name__ == "__main__":
    build()
