"""Controllo del modello 3D: validita' di ogni solido unico e masse per sottoassieme (un processo per sottoassieme)."""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

NAMES = ["involucro", "bocchelli", "interni", "supporto", "accessi", "sollevamento"]


def sub(name):
    from . import design as d, model as m
    if name in ("involucro", "bocchelli"):
        np_ = {n.tag: m.nozzle_parts(n) for n in d.NOZZLES}
        return m.shell_asm(np_) if name == "involucro" else m.nozzle_asm(np_)
    return {"interni": m.internals_asm, "supporto": m.skirt_asm, "accessi": m.access_asm, "sollevamento": m.lifting_asm}[name]()


def analyse(name):
    """Forme uniche verificate una volta sola; le istanze ne riusano massa e validita'."""
    t0 = time.time()
    a = sub(name)
    t1 = time.time()
    cache, bad, rows = {}, [], []
    def walk(node, path):
        if node.obj is not None:
            k = id(node.obj)
            if k not in cache:
                cache[k] = (node.obj.isValid(), node.obj.Volume(), len(node.obj.Solids()))
            ok, v, ns = cache[k]
            if not ok or v <= 0:
                bad.append(node.name)
            rows.append((name, node.name, v * 7.85e-6, ns))
        for c in node.children:
            walk(c, path)
    walk(a, "")
    return name, rows, bad, len(cache), t1 - t0, time.time() - t1


def run_all():
    order = ["interni", "bocchelli", "involucro", "accessi", "supporto", "sollevamento"]
    with ProcessPoolExecutor(4) as ex:
        return {r[0]: r for r in ex.map(analyse, order)}


if __name__ == "__main__":
    t = time.time()
    R = run_all()
    err = 0
    for n, (_, rows, bad, nu, tb, tc) in R.items():
        print(f"{n:14s} parti {len(rows):4d} (uniche {nu:4d}) solidi {sum(r[3] for r in rows):6d} massa {sum(r[2] for r in rows) / 1e3:7.1f} t  costruzione {tb:.1f}s controllo {tc:.1f}s  non validi {bad}")
        err += len(bad)
    g = [r for r in R["interni"][1]]
    import collections
    c = collections.Counter()
    for _, n, w, _s in g:
        if n.startswith(("P01_", "P02_", "P15_", "P16_", "P40_")) or not n.startswith("P"):
            c[n] += w
    print({k: round(v) for k, v in c.items()})
    from . import mechanical as me, design as d
    import math
    lin, conc = me.weights()
    est = {k: sum(w * (b - a) / 1e3 for a, b, w, q in lin if q == k) + sum(w for _, w, q in conc if q == k) for k in "eixl"}
    grate = sum(r[2] for r in R["accessi"][1] if "grigliato" in r[1])
    area = grate / 7.85 / 30
    acc = sum(r[2] for r in R["accessi"][1]) - grate + area * 30
    cad = {k: sum(r[2] for r in v[1]) for k, v in R.items()}
    print("stima calcolo:", {k: round(v / 1e3, 1) for k, v in est.items()})
    print("CAD: acciaio in pressione+supporto %.1f t, interni %.1f t, accessi (grigliato 30 kg/m2, %.0f m2) %.1f t" % ((cad["involucro"] + cad["bocchelli"] + cad["supporto"] + cad["sollevamento"]) / 1e3, cad["interni"] / 1e3, area, acc / 1e3))
    print("tempo totale %.1fs" % (time.time() - t))
    sys.exit(1 if err else 0)
