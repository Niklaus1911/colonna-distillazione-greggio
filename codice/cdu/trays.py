"""Geometria dei piatti a valvole a 2 passi. Assi: x = direzione di flusso, y = parallela agli stramazzi.

Ogni piatto e' composto da pannelli che passano da un passo d'uomo 24" (larghezza 400 mm).
Tipo "C": discendente centrale, ingresso laterale. Tipo "S": discendenti laterali, ingresso centrale.
"""
from __future__ import annotations
import math
from functools import lru_cache
from . import design as d

D_HOLE = 38.9           # foro valvola V-1 (1 17/32")
MOD = 400.0             # modulo larghezza pannelli
GAP = 3.0               # gioco fra pannelli
T_DECK = 3.0            # 410S / Monel, 10-11 gauge
RING_W, RING_T = 75.0, 12.0
CLR = 20.0              # gioco radiale pannelli-mantello
BEAM = dict(h=200.0, b=80.0, tw=8.0, tf=10.0)
T_APRON = 5.0
PITCH = {"A": 145.0, "R": 98.0, "E": 680.0}      # passo file valvole lungo il flusso


def pattern(section):
    return section if section in ("A", "E") else "R"


def dims(D):
    """D = ID involucro. Ritorna raggi e ascisse caratteristiche."""
    g = d.GEO_TOP if D == d.ID_TOP else d.GEO_BOT
    Rb = D / 2 - d.CLAD
    return dict(Rb=Rb, Rd=Rb - CLR, xi=g["w_center"] * 500, xo=Rb - g["w_side"] * 1000, hw=g["hw"] * 1000, hcl=g["hcl"] * 1000)


def clip(x1, x2, y1, y2, R):
    """Rettangolo (x1>0, y1>=0) intersecato col cerchio R: vertici [(x, y, arco_verso_prossimo)]."""
    if x1 * x1 + y1 * y1 >= R * R:
        return None
    if x2 * x2 + y2 * y2 <= R * R:
        return [(x1, y1, 0), (x2, y1, 0), (x2, y2, 0), (x1, y2, 0)]
    pts = [(x1, y1, 0)]
    if x2 * x2 + y1 * y1 < R * R:
        pts += [(x2, y1, 0), (x2, math.sqrt(R * R - x2 * x2), 1)]
    else:
        pts += [(math.sqrt(R * R - y1 * y1), y1, 1)]
    if x1 * x1 + y2 * y2 < R * R:
        pts += [(math.sqrt(R * R - y2 * y2), y2, 0), (x1, y2, 0)]
    else:
        pts += [(x1, math.sqrt(R * R - x1 * x1), 0)]
    return pts


@lru_cache(None)
def panels(D, pat):
    """Pannelli attivi del quadrante x>0: dict(name, pts, holes, y0, mirror_y). I pannelli y<0 e x<0 sono speculari."""
    g = dims(D)
    R, x1, x2 = g["Rd"], g["xi"] + GAP, g["xo"] - GAP
    lim = g["Rb"] - RING_W - 25 - D_HOLE / 2
    s = PITCH[pat]
    out = []
    k = 0
    while True:
        yc = k * MOD
        y1, y2 = yc - MOD / 2 + GAP / 2, yc + MOD / 2 - GAP / 2
        if k == 0:
            pts = [(x1, y1, 0), (x2, y1, 0), (x2, y2, 0), (x1, y2, 0)]
        else:
            pts = clip(x1, x2, y1, y2, R)
        if pts is None:
            break
        ext = max(p[1] for p in pts) - y1
        if ext < 60:
            # striscia residua troppo stretta: inglobata nel pannello precedente
            prev = out[-1]
            y1p = prev["yc"] - MOD / 2 + GAP / 2
            prev["pts"] = clip(x1, x2, y1p, y2, R)
            break
        holes, x, i = [], x1 + 85, 0
        while x <= x2 - 75:
            off = 18 if i % 2 else -18
            for c in (-144, -72, 0, 72, 144):
                y = yc + c + off
                if math.hypot(x, abs(y)) <= lim:
                    holes.append((x, y))
            x += s
            i += 1
        if len(holes) < 5:
            holes = []
        out.append(dict(name=f"P{k + 1}", yc=yc, k=k, pts=pts, holes=holes, qty=2 if k == 0 else 4))
        k += 1
    for p in out:
        p["fl"] = flange_span(p, g)
    return out


def flange_span(p, g):
    """Tratto (xa, xb) dell'ala piegata h 60 sul bordo y minore, libero da travi, stramazzi e anello di supporto."""
    y = max(abs(p["pts"][0][1]), abs(p["pts"][0][1] + T_DECK))
    r = g["Rb"] - RING_W - 10
    if y >= r:
        return None
    xa = g["xi"] + BEAM["b"] / 2 + 10
    xb = min(g["xo"] - BEAM["b"] / 2 - 10, math.sqrt(r * r - y * y))
    return (xa, xb) if xb - xa > 300 else None


def valves(D, pat):
    return sum(len(p["holes"]) * p["qty"] for p in panels(D, pat))


def seg_area(R, x):
    return R * R * math.acos(x / R) - x * math.sqrt(R * R - x * x)


def active_area(D):
    g = dims(D)
    R = g["Rb"]
    return math.pi * R * R - 2 * seg_area(R, g["xo"]) - (math.pi * R * R - 2 * seg_area(R, g["xi"]))


def hole_fraction(D, section):
    return valves(D, pattern(section)) * math.pi * D_HOLE ** 2 / 4 / active_area(D)


def chord(D, x):
    return 2 * math.sqrt(dims(D)["Rb"] ** 2 - x * x)


def apron_height(n):
    """Altezza grembiuli discendente dal piatto n (sotto filo piatto)."""
    if n in d.DRAWS or n == 39:
        return 700.0
    if n == 45:
        return 620.0
    return d.TZ[n] - d.TZ[n + 1] - 45.0


if __name__ == "__main__":
    for D, p in ((d.ID_TOP, "A"), (d.ID_TOP, "R"), (d.ID_BOT, "E")):
        print(D, p, "valvole", valves(D, p), "fh %.3f" % hole_fraction(D, {"R": "B"}.get(p, p)), "Aatt %.2f m2" % (active_area(D) / 1e6),
              [(q["name"], len(q["holes"]), round(max(a[1] for a in q["pts"]) - min(a[1] for a in q["pts"]))) for q in panels(D, p)])
