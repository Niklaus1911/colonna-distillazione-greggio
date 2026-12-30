"""Ricerca interferenze: coppie di solidi di gruppi diversi con volume comune > soglia.

Le unioni saldate previste (collo-mantello, mensole-mantello...) sono escluse per costruzione dei gruppi.
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from cadquery import Location

TOL = 500.0     # mm3


def flat(a):
    """[(nome, solido in posizione globale, bbox)]"""
    out = []

    def walk(n, loc):
        L = loc * n.loc
        if n.obj is not None:
            for i, s in enumerate(n.obj.Solids()):
                q = s.moved(L)
                b = q.BoundingBox()
                out.append((n.name, q, (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)))
        for c in n.children:
            walk(c, L)
    walk(a, Location())
    return out


def hits(A, B):
    r = {}
    for na, sa, ba in A:
        for nb, sb, bb in B:
            if ba[0] < bb[1] and bb[0] < ba[1] and ba[2] < bb[3] and bb[2] < ba[3] and ba[4] < bb[5] and bb[4] < ba[5]:
                try:
                    v = sa.intersect(sb).Volume()
                except Exception:
                    v = -1
                if v > TOL or v < 0:
                    r[(na, nb)] = r.get((na, nb), 0) + v
    return r


def job(k):
    from . import check3d as c
    t = time.time()
    if k == "interni-interni":
        F = flat(c.sub("interni"))
        A = [f for f in F if f[0].startswith(("Distributore", "Tromba", "Pozzetto", "Collettore", "Guardia"))]
        B = [f for f in F if f[0].startswith("P") and not f[0].startswith("Pozz")]
        # sfiorano per progetto: vasche dentro il proprio discendente
        r = {k_: v for k_, v in hits(A, B).items()}
        A2 = [f for f in F if f[0].startswith("Distributore")]
        r.update(hits(A2, [f for f in F if f[0].startswith(("Tromba", "Pozzetto", "Collettore", "Guardia"))]))
    elif k == "interni-bocchelli":
        N = [f for f in flat(c.sub("bocchelli")) if "collo" in f[0]]
        F = [f for f in flat(c.sub("interni")) if not f[0].startswith("Distributore")]
        r = hits(N, F)
    elif k == "accessi-bocchelli":
        r = hits(flat(c.sub("accessi")), flat(c.sub("bocchelli")))
    else:
        E = [f for f in flat(c.sub("involucro")) if not f[0].startswith("Placc")] + flat(c.sub("supporto")) + flat(c.sub("sollevamento"))
        A = flat(c.sub("accessi"))
        r = hits([f for f in A if "mensole" not in f[0]], E)
        r.update(hits([f for f in A if "mensole" in f[0]], [f for f in E if f[0].startswith(("Anello_vuoto", "Golfare", "Piastra_golf"))]))
    return k, r, time.time() - t


if __name__ == "__main__":
    n = 0
    with ProcessPoolExecutor(4) as ex:
        for k, r, t in ex.map(job, ["interni-interni", "interni-bocchelli", "accessi-bocchelli", "accessi-involucro"]):
            print(f"== {k}: {len(r)} interferenze ({t:.0f}s)")
            for q, v in sorted(r.items(), key=lambda x: -x[1])[:25]:
                print("  ", q, f"{v / 1e3:.1f} cm3")
            n += len(r)
    sys.exit(1 if n else 0)
