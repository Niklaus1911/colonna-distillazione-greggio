"""Modello 3D CadQuery di C-101 in scala 1:1 (mm). Vedi design.py per i dati.

build() ritorna un cq.Assembly con sottoassiemi nominati; esecuzione diretta: esporta STEP/GLB.
"""
from __future__ import annotations
import math
import cadquery as cq
from cadquery import Vector, Location, Solid, Workplane, Compound
from . import design as d
from . import trays as tr
from .std import flange, RF

COL = {
    "shell": cq.Color(0.62, 0.66, 0.70), "head": cq.Color(0.55, 0.60, 0.66), "clad": cq.Color(0.80, 0.76, 0.62),
    "nozzle": cq.Color(0.36, 0.45, 0.56), "skirt": cq.Color(0.48, 0.52, 0.55), "tray": cq.Color(0.83, 0.84, 0.86),
    "dc": cq.Color(0.70, 0.75, 0.82), "beam": cq.Color(0.45, 0.50, 0.58), "plat": cq.Color(0.93, 0.74, 0.18),
    "grate": cq.Color(0.50, 0.52, 0.52), "pipe": cq.Color(0.72, 0.52, 0.34), "bolt": cq.Color(0.25, 0.26, 0.28),
    "pad": cq.Color(0.50, 0.56, 0.62), "ring": cq.Color(0.42, 0.47, 0.52),
}


# ------------------------------------------------------------------ utilita'
def cyl(r, h, p=(0, 0, 0), v=(0, 0, 1)):
    return Solid.makeCylinder(r, h, Vector(*p), Vector(*v))


def tube(ro, ri, h, p=(0, 0, 0), v=(0, 0, 1)):
    return cyl(ro, h, p, v).cut(cyl(ri, h, p, v))


def box(x0, x1, y0, y1, z0, z1):
    return Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, Vector(x0, y0, z0))


def revolve(pts):
    """Rivoluzione attorno a Z di un profilo (r, z)."""
    return Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0)).val()


def polar(r, az, z=0.0):
    a = math.radians(az)
    return (r * math.cos(a), r * math.sin(a), z)


def rotz(s, az):
    return s.rotate(Vector(0, 0, 0), Vector(0, 0, 1), az)


def sector(ri, ro, a0, a1, z0, h):
    """Settore di corona circolare."""
    if a1 - a0 >= 359.9:
        return tube(ro, ri, h, (0, 0, z0))
    am = (a0 + a1) / 2
    w = (Workplane("XY").moveTo(*polar(ri, a0)[:2]).threePointArc(polar(ri, am)[:2], polar(ri, a1)[:2])
         .lineTo(*polar(ro, a1)[:2]).threePointArc(polar(ro, am)[:2], polar(ro, a0)[:2]).close().extrude(h))
    return w.val().translate(Vector(0, 0, z0))


def comp(shapes):
    out = []
    for s in shapes:
        out += s.Solids() if hasattr(s, "Solids") else [s]
    return Compound.makeCompound(out)


def cut_all(s, tools):
    tools = [t for t in tools if t is not None]
    return s.cut(*tools) if tools else s


# ------------------------------------------------------------------ fondi (2:1 equivalente torosferico)
def head_profile(D, t):
    """Punti notevoli interno/esterno del fondo: L=0.9045 D, r=0.1727 D. z=0 alla TL, colletto SF verso -z."""
    L, r = 0.9045 * D, 0.1727 * D
    xc = D / 2 - r
    zc = 0.0
    h = math.sqrt((L - r) ** 2 - xc ** 2)       # centro calotta a z=-h
    ang = math.atan2(h, xc)                      # direzione centro calotta -> centro raccordo
    return L, r, xc, zc, h, ang


def head(D, t, off=0.0):
    """Fondo di spessore t; off sposta la faccia interna (placcatura: t=3, off=-3)."""
    L, r, xc, zc, h, ang = head_profile(D, t)
    L, r, D = L + off, r + off, D + 2 * off
    P = lambda R, a: (xc + R * math.cos(a), R * math.sin(a))
    ti = lambda R: (0.0, R - h)
    ro, Lo = r + t, L + t
    a2 = (ang) / 2
    s = lambda R: (R * math.cos((ang + math.pi / 2) / 2), R * math.sin((ang + math.pi / 2) / 2) - h)
    w = (Workplane("XZ").moveTo(D / 2, -d.SF_HEAD).lineTo(D / 2, 0).threePointArc(P(r, a2), P(r, ang)).threePointArc(s(L), ti(L))
         .lineTo(*ti(Lo)).threePointArc(s(Lo), P(ro, ang)).threePointArc(P(ro, a2), (D / 2 + t, 0)).lineTo(D / 2 + t, -d.SF_HEAD).close()
         .revolve(360, (0, 0, 0), (0, 1, 0)))
    return w.val()


HEAD_IN = lambda D: (lambda q: q[0] - q[4])(head_profile(D, 0))      # altezza interna fondo


# ------------------------------------------------------------------ bocchelli
def wn_flange(nps, cls, bore):
    """Flangia WN con asse Z, faccia di tenuta a z=0, saldatura a z=-Y."""
    f = flange(nps, cls)
    od = d.PIPE_OD[nps]
    pts = [(bore / 2, 0), (f["RF"] / 2, 0), (f["RF"] / 2, -RF), (f["OD"] / 2, -RF), (f["OD"] / 2, -f["tf"]),
           (f["X"] / 2, -f["tf"]), (od / 2, -f["Y"] + 6), (od / 2, -f["Y"]), (bore / 2, -f["Y"])]
    s = revolve(pts)
    holes = [cyl(f["dh"] / 2, f["tf"] + 2, (*polar(f["BC"] / 2, 180 / f["n"] + i * 360 / f["n"])[:2], -f["tf"] - 1)) for i in range(f["n"])]
    return s.cut(*holes)


def blind(nps, cls):
    f = flange(nps, cls)
    s = cyl(f["OD"] / 2, f["tf"] - RF, (0, 0, 4.5 + RF)).fuse(cyl(f["RF"] / 2, RF, (0, 0, 4.5)))
    holes = [cyl(f["dh"] / 2, f["tf"] + 10, (*polar(f["BC"] / 2, 180 / f["n"] + i * 360 / f["n"])[:2], 0)) for i in range(f["n"])]
    return s.cut(*holes)


def studs(nps, cls):
    f = flange(nps, cls)
    db = f["dh"] - 3.2
    out = []
    for i in range(f["n"]):
        x, y, _ = polar(f["BC"] / 2, 180 / f["n"] + i * 360 / f["n"])
        out.append(cyl(db / 2, 2 * f["tf"] + 4.5 + 2.4 * db, (x, y, -f["tf"] - 1.2 * db)))
        for z in (-f["tf"] - db, f["tf"] + 4.5):
            hx = Workplane("XY").polygon(6, 1.8 * db).extrude(db).val().translate(Vector(x, y, z))
            out.append(hx)
    return comp(out)


def gasket(nps, cls):
    f = flange(nps, cls)
    return tube(f["RF"] / 2, f["RF"] / 2 - 25, 4.5)


def out_radius(z):
    if z < 0:
        return d.skirt_id(z) / 2 + d.T_SKIRT
    ID, t = d.shell_at(z)
    return ID / 2 + t


def face_radius(n):
    """Raggio (radiali) della faccia flangia dall'asse colonna."""
    Y = flange(n.nps, n.cls)["Y"]
    return math.ceil((out_radius(n.z) + max(n.proj, Y + (n.pad[1] if n.pad else 0) + 60)) / 10) * 10


def radial_loc(n):
    """Trasforma l'asse Z locale nella direzione radiale del bocchello con origine sulla faccia flangia."""
    r = face_radius(n)
    p = cq.Plane(origin=polar(r, n.az, n.z), xDir=(-math.sin(math.radians(n.az)), math.cos(math.radians(n.az)), 0),
                 normal=polar(1, n.az))
    return Location(p)


def head_z(D, r, t=0.0):
    """Quota della superficie (interna se t=0) del fondo superiore al raggio r, relativa alla TL."""
    L, rk, xc, zc, h, ang = head_profile(D, 0)
    R = L + t
    return math.sqrt(R * R - r * r) - h


N15_R = 1300.0


def nozzle_parts(n):
    """Ritorna dict di solidi in coordinate globali: collo, flangia, piastra, foro (utensile)."""
    out = {}
    bore = n.od - 2 * n.thk
    if n.kind == "radial":
        ID, t = d.shell_at(n.z)
        ri, ro = ID / 2 - (d.CLAD if d.zone_at(n.z).clad else 0), ID / 2 + t
        fr = face_radius(n)
        Y = flange(n.nps, n.cls)["Y"]
        u = polar(1, n.az)
        p0 = polar(ri - 200, n.az, n.z)
        neck = tube(n.od / 2, bore / 2, fr - Y - ri + 200, p0, u)
        out["neck"] = neck.cut(cyl(ri, n.od + 40, (0, 0, n.z - n.od / 2 - 20)))
        out["hole"] = cyl(n.od / 2, t + 400, polar(ri - 200, n.az, n.z), u)
        out["flange"] = wn_flange(n.nps, n.cls, bore).locate(radial_loc(n))
        if n.pad:
            dp, tp = n.pad
            band = tube(ro + tp, ro, dp + 10, (0, 0, n.z - dp / 2 - 5))
            pl = cyl(dp / 2, 700, polar(ro - 500, n.az, n.z), u)
            pad = band.intersect(pl).cut(cyl(n.od / 2, 700, polar(ro - 500, n.az, n.z), u))
            out["pad"] = max(pad.Solids(), key=lambda s: s.Volume())
    else:
        top = n.kind == "top"
        D, t = (d.ID_TOP, d.T_HEAD_TOP) if top else (d.ID_BOT, d.T_HEAD_BOT)
        rx = 0.0 if n.tag in ("N1", "N14") else N15_R          # N15 eccentrico
        x, y, _ = polar(rx, n.az)
        if top:
            zs = d.Z_TOP_TL + head_z(D, rx)
            zf = d.Z_TOP_TL + HEAD_IN(D) + t + n.proj
            Y = flange(n.nps, n.cls)["Y"]
            neck = tube(n.od / 2, bore / 2, zf - Y - zs + 400, (x, y, zs - 400))
            ball = Solid.makeSphere(head_profile(D, 0)[0], Vector(0, 0, d.Z_TOP_TL - head_profile(D, 0)[4]))
            out["neck"] = neck.cut(ball)
            out["hole"] = cyl(n.od / 2, 700, (x, y, zs - 400))
            out["flange"] = wn_flange(n.nps, n.cls, bore).translate(Vector(x, y, zf))
            if n.pad:
                dp, tp = n.pad
                L, _, _, _, h, _ = head_profile(D, 0)
                c = Vector(0, 0, d.Z_TOP_TL - h)
                shell = Solid.makeSphere(L + t + tp, c).cut(Solid.makeSphere(L + t, c))
                pl = cyl(dp / 2, 900, (0, 0, zs - 100)).cut(cyl(n.od / 2, 900, (0, 0, zs - 100)))
                out["pad"] = shell.intersect(pl)
        else:
            zi = -HEAD_IN(D)
            R = 1.5 * 304.8
            ze = OUTLET_Z
            v = cyl(n.od / 2, zi - (ze + R) + 200, (0, 0, ze + R)).cut(cyl(bore / 2, zi - (ze + R) + 200, (0, 0, ze + R)))
            ball = Solid.makeSphere(head_profile(D, 0)[0], Vector(0, 0, head_profile(D, 0)[4]), Vector(0, 0, 1), -90, 90, 360)
            v = v.cut(ball)
            prof = lambda r: Workplane("XY", origin=(0, 0, ze + R)).circle(r).revolve(90, (R, 1, 0), (R, 0, 0)).val()
            elb = prof(n.od / 2).cut(prof(bore / 2))
            xf = outlet_face()
            Y = flange(n.nps, n.cls)["Y"]
            hz = tube(n.od / 2, bore / 2, xf - Y - R, (R, 0, ze), (1, 0, 0))
            out["neck"] = comp([v, elb, hz])
            out["hole"] = cyl(n.od / 2, 400, (0, 0, zi - 200))
            loc = Location(cq.Plane(origin=(xf, 0, ze), xDir=(0, 1, 0), normal=(1, 0, 0)))
            out["flange"] = wn_flange(n.nps, n.cls, bore).locate(loc)
    return out


OUTLET_Z = -1950.0


def outlet_face():
    return math.ceil((d.skirt_id(OUTLET_Z) / 2 + d.T_SKIRT + 350) / 10) * 10


# ------------------------------------------------------------------ involucro
TAPER = 40.0            # raccordo esterno 1:3 fra cono e virola superiore (UW-9)


def shell_asm(np_):
    a = cq.Assembly(name="01_INVOLUCRO")
    rad = [n for n in d.NOZZLES if n.kind == "radial"]

    def holes(z0, z1):
        return [np_[n.tag]["hole"] for n in rad if n.z + n.od / 2 > z0 and n.z - n.od / 2 < z1]

    for c in d.COURSES:
        s = cut_all(tube(c.ID / 2 + c.t, c.ID / 2, c.z1 - c.z0, (0, 0, c.z0)), holes(c.z0, c.z1))
        a.add(s, name=f"Virola_{c.no}", color=COL["shell"])
        for i, zn in enumerate(d.ZONES):
            z0, z1 = max(c.z0, zn.z0), min(c.z1, zn.z1)
            if zn.clad and z1 - z0 > 1:
                k = cut_all(tube(c.ID / 2, c.ID / 2 - d.CLAD, z1 - z0, (0, 0, z0)), holes(z0, z1))
                a.add(k, name=f"Placcatura_{c.no}_{i}", color=COL["clad"])
    a_ = math.radians(d.CONE_ALPHA)
    r0, r1 = d.ID_BOT / 2, d.ID_TOP / 2
    to = d.T_CONE / math.cos(a_)
    z0, z1 = d.Z_CONE_BOT, d.Z_CONE_TOP
    a.add(revolve([(r0, z0), (r0 + d.T_BOT_SHELL, z0), (r0 + to, z0 + 0.1), (r1 + to - TAPER * math.tan(a_), z1 - TAPER), (r1 + d.T_LOWER, z1), (r1, z1)]),
          name="Cono", color=COL["shell"])
    a.add(revolve([(r0 - 3.4, z0), (r0, z0), (r1, z1), (r1 - 3.4, z1)]), name="Placcatura_cono", color=COL["clad"])
    top = head(d.ID_TOP, d.T_HEAD_TOP).translate(Vector(0, 0, d.Z_TOP_TL)).cut(np_["N1"]["hole"], np_["N15"]["hole"])
    a.add(top, name="Fondo_superiore", color=COL["head"])
    bot = head(d.ID_BOT, d.T_HEAD_BOT).rotate(Vector(0, 0, 0), Vector(1, 0, 0), 180).cut(np_["N14"]["hole"])
    a.add(bot, name="Fondo_inferiore", color=COL["head"])
    kt = head(d.ID_TOP, d.CLAD, -d.CLAD).translate(Vector(0, 0, d.Z_TOP_TL)).cut(np_["N1"]["hole"], np_["N15"]["hole"])
    a.add(kt, name="Placcatura_fondo_superiore", color=COL["clad"])
    kb = head(d.ID_BOT, d.CLAD, -d.CLAD).rotate(Vector(0, 0, 0), Vector(1, 0, 0), 180).cut(np_["N14"]["hole"])
    a.add(kb, name="Placcatura_fondo_inferiore", color=COL["clad"])
    for i, z in enumerate(d.STIFFENERS):
        ro = out_radius(z)
        a.add(tube(ro + d.STIFF_W, ro, d.STIFF_T, (0, 0, z - d.STIFF_T / 2)), name=f"Anello_vuoto_{i + 1}", color=COL["ring"])
    return a


def nozzle_asm(np_):
    a = cq.Assembly(name="02_BOCCHELLI")
    for n in d.NOZZLES:
        s = cq.Assembly(name=f"{n.tag}")
        p = np_[n.tag]
        s.add(p["neck"], name=f"{n.tag}_collo", color=COL["nozzle"])
        s.add(p["flange"], name=f"{n.tag}_flangia_WN_{n.nps}in_{n.cls}", color=COL["nozzle"])
        if "pad" in p:
            s.add(p["pad"], name=f"{n.tag}_piastra_rinforzo", color=COL["pad"])
        if n.tag.startswith("M"):
            loc = radial_loc(n)
            s.add(blind(n.nps, n.cls), name=f"{n.tag}_coperchio", loc=loc, color=COL["nozzle"])
            s.add(gasket(n.nps, n.cls), name=f"{n.tag}_guarnizione", loc=loc, color=COL["bolt"])
            s.add(studs(n.nps, n.cls), name=f"{n.tag}_tiranti", loc=loc, color=COL["bolt"])
            s.add(davit(n), name=f"{n.tag}_gruetta", color=COL["plat"])
        a.add(s, name=n.tag)
    return a


def davit(n):
    """Gruetta a bandiera: montante laterale, braccio curvo semplificato, golfare."""
    f = flange(n.nps, n.cls)
    r = face_radius(n) + f["tf"] / 2
    off = f["OD"] / 2 + 60
    h = f["OD"] / 2 + 260
    b = [cyl(24, h + 250, (r, off, -250)), cyl(24, off + 60, (r, off, h), (0, -1, 0)), Solid.makeSphere(24, Vector(r, off, h)),
         cyl(10, 200, (r, 0, h - 200)), tube(40, 26, 90, (r, off, -230)), box(r - 130, r - 38, off - 12, off + 12, -225, -145)]
    return rotz(comp(b), n.az).translate(Vector(0, 0, n.z))


# ------------------------------------------------------------------ piatti
def _panel(p):
    w = Workplane("XY").moveTo(p["pts"][0][0], p["pts"][0][1])
    P = p["pts"]
    R = max(math.hypot(q[0], q[1]) for q in P if q[2]) if any(q[2] for q in P) else 0
    for i in range(1, len(P) + 1):
        q, prev = P[i % len(P)], P[i - 1]
        if prev[2]:
            am = (math.atan2(prev[1], prev[0]) + math.atan2(q[1], q[0])) / 2
            w = w.threePointArc((R * math.cos(am), R * math.sin(am)), (q[0], q[1]))
        elif i < len(P):
            w = w.lineTo(q[0], q[1])
    w = w.close()
    if p["holes"]:
        w = w.pushPoints(p["holes"]).circle(tr.D_HOLE / 2)
    s = w.extrude(-tr.T_DECK).val()
    # bordi ripiegati (irrigidimento integrale) lungo i lati y dei pannelli rettangolari
    if p["fl"]:
        y1 = P[0][1]
        s = comp([s, box(*p["fl"], y1, y1 + tr.T_DECK, -60, -tr.T_DECK)])
    return s


def _ibeam(L, x, y0, z):
    b = tr.BEAM
    return comp([box(x - b["b"] / 2, x + b["b"] / 2, y0, y0 + L, z - b["tf"], z), box(x - b["tw"] / 2, x + b["tw"] / 2, y0, y0 + L, z - b["h"] + b["tf"], z - b["tf"]),
                 box(x - b["b"] / 2, x + b["b"] / 2, y0, y0 + L, z - b["h"], z - b["h"] + b["tf"])])


def tray_master(D, kind, pat):
    """Piatto completo a z=0 (filo superiore pannelli): pannelli, pannelli ingresso, stramazzi, travi, anello."""
    g = tr.dims(D)
    a = {}
    ps = []
    for p in tr.panels(D, pat):
        s = _panel(p)
        qs = [s] if p["k"] == 0 else [s, s.mirror("XZ")]
        for q in qs:
            ps += [q, q.mirror("YZ")]
    a["pannelli"] = comp(ps)
    Rd, xi, xo, Rb = g["Rd"], g["xi"], g["xo"], g["Rb"]
    disc = cyl(Rd, tr.T_DECK, (0, 0, -tr.T_DECK))
    ring = tube(Rb, Rb - tr.RING_W, tr.RING_T, (0, 0, -tr.T_DECK - tr.RING_T))
    big = 2 * Rb
    zt = -tr.T_DECK
    if kind == "S":
        a["pannelli_ingresso"] = disc.intersect(box(-xi + 2, xi - 2, -big, big, -10, 10))
        ring = ring.intersect(box(-xo, xo, -big, big, -50, 10))
        xs, xb = xo, xi
    else:
        a["pannelli_ingresso"] = disc.cut(box(-xo - 2, xo + 2, -big, big, -10, 10))
        ring = ring.cut(box(-xi, xi, -big, big, -50, 10))
        xs, xb = xi, xo
    a["anello_supporto"] = ring
    lw = 2 * math.sqrt(Rd ** 2 - (xs + 6) ** 2)
    a["stramazzi"] = comp([box(s * xs - 3, s * xs + 3, -lw / 2, lw / 2, 0, g["hw"]) for s in (1, -1)])
    lb = 2 * math.sqrt((Rb - tr.RING_W - 5) ** 2 - (xb + 40) ** 2)
    a["travi"] = comp([_ibeam(lb, s * xb, -lb / 2, zt) for s in (1, -1)])
    return a


def aprons(D, kind, H):
    """Grembiuli verticali del discendente, piu' barre di imbullonatura saldate al mantello."""
    g = tr.dims(D)
    x = g["xo"] if kind == "S" else g["xi"]
    x += 0 if kind == "S" else 0
    l = 2 * math.sqrt(g["Rb"] ** 2 - x * x)
    out = []
    for s in (1, -1):
        xx = s * (x + (tr.T_APRON / 2 + 3 if kind == "S" else -(tr.T_APRON / 2 + 3)) * 0)
        out.append(box(xx - tr.T_APRON / 2, xx + tr.T_APRON / 2, -l / 2 + 15, l / 2 - 15, -H, -tr.T_DECK))
        for e in (1, -1):
            xo_ = xx + (6 if s > 0 else -16) * (1 if kind == "S" else -1)
            if kind == "C":
                xo_ = xx - 14 if s > 0 else xx + 4
            y0 = e * (l / 2 - 15) if e > 0 else -(l / 2 - 15)
            ya, yb = sorted((y0 - e * 60, y0 + e * 8))
            out.append(box(xo_, xo_ + 10, ya, yb, -H, -tr.T_DECK - 14))
    return comp(out)


def draw_sump(nps, H=700.0, zout=-420.0, n_stand=4, standpipe=219.1, zpipe=None):
    """Pozzetto di prelievo nel discendente centrale con tubi di troppopieno."""
    g = tr.dims(d.ID_TOP)
    x = g["xi"]
    l = 2 * math.sqrt(g["Rb"] ** 2 - x * x)
    out = [box(-x, x, -l / 2 + 15, l / 2 - 15, -H - 8, -H)]
    ys = [-1500, -500, 500, 1300][:n_stand] if n_stand == 4 else [-800, 800]
    zb = zpipe if zpipe is not None else -1000 + 60
    top = -250.0 if zpipe is None else -H + 60
    holes = []
    for y in ys:
        out.append(tube(standpipe / 2, standpipe / 2 - 6, top - zb, (0, y, zb)))
        holes.append(cyl(standpipe / 2, 60, (0, y, -H - 30)))
    out[0] = out[0].cut(*holes)
    return comp(out)


def seal_pan(H=620.0):
    g = tr.dims(d.ID_BOT)
    x = g["xi"] + 90
    l = 2 * math.sqrt(g["Rb"] ** 2 - x * x) - 40
    return comp([box(-x, x, -l / 2, l / 2, -H - 58, -H - 50), box(-x - 6, -x, -l / 2, l / 2, -H - 58, -H + 60), box(x, x + 6, -l / 2, l / 2, -H - 58, -H + 60)])


def distributor(n, zt):
    """Distributore a doppio ramo per riflusso / ritorno PA, assi globali."""
    od, t = n.od, 6.3
    r_in = d.shell_at(n.z)[0] / 2 - d.CLAD
    z = 0.0                      # costruito all'origine: evita errori booleani a quote elevate
    xl, lh = 1700.0, 1000.0
    lat = 84.15 if od > 170 else 57.15          # rami 6" (4" sul riflusso)

    def body(k, cap):
        """Unione main + traversa + rami, ridotta di k sul raggio e di cap alle estremita' chiuse."""
        q = [cyl(od / 2 - k, r_in - 20, (0, 0, z), (0, 1, 0)), cyl(od / 2 - k, 2 * (xl - cap), (-xl + cap, 0, z), (1, 0, 0))]
        q += [cyl(lat - k, 2 * (lh - cap), (s_ * xl, -lh + cap, z), (0, 1, 0)) for s_ in (1, -1)]
        return q[0].fuse(*q[1:])

    # fori d.16 a 30 gradi dalla verticale, singoli cilindri che attraversano una sola parete
    holes = [cyl(8, 60, (s_ * (xl + 30), -900 + i * 100, z - 52), (s_ * 0.5, 0, -0.866)) for s_ in (1, -1) for i in range(19)]
    w = body(0, 0).cut(body(t, t)).cut(*holes)
    return max(w.Solids(), key=lambda q: abs(q.Volume())).translate(Vector(0, 0, n.z))


def steam_sparger(n):
    od, t = n.od, 6.3
    r_in = d.ID_BOT / 2 - d.CLAD
    L = r_in + 1100
    p = cyl(od / 2, L, (0, -1100, n.z), (0, 1, 0)).cut(cyl(od / 2 - t, L, (0, -1100 + 10, n.z), (0, 1, 0)))
    holes = [cyl(9.5, 200, (0, -1000 + i * 75, n.z), (sx * 0.707, 0, -0.707)) for i in range(38) for sx in (1, -1)]
    return p.cut(*holes)


HORN = dict(Ri=1750.0, z0=-480.0, z1=520.0, half=70.0, t=10.0)


def feed_horn():
    n = d.NZ["N12"]
    h = HORN
    R = d.ID_TOP / 2 - d.CLAD
    a0, a1 = n.az - h["half"], n.az + h["half"]
    out = [sector(h["Ri"], h["Ri"] + h["t"], a0, a1, n.z + h["z0"], h["z1"] - h["z0"]), sector(h["Ri"], R, a0, a1, n.z + h["z1"], h["t"])]
    # fazzoletti di sostegno sotto il cielo della tromba
    for k in range(-3, 4):
        az = n.az + k * 22
        if abs(k) < 1:
            continue
        g = Workplane("XZ").polyline([(h["Ri"] + h["t"], h["z1"]), (R, h["z1"]), (R, h["z1"] - 160), (h["Ri"] + h["t"] + 60, h["z1"] - 60), (h["Ri"] + h["t"], h["z1"] - 60)]).close().extrude(10).val()
        out.append(rotz(g, az).translate(Vector(0, 0, n.z)))
    # deflettore a V davanti all'ingresso
    v = Workplane("XY").polyline([(-h["Ri"] - h["t"], 420), (-h["Ri"] - h["t"] - 260, 0), (-h["Ri"] - h["t"], -420)]).close().extrude(h["z1"] - h["z0"]).val()
    v2 = Workplane("XY").polyline([(-h["Ri"] - h["t"], 402), (-h["Ri"] - h["t"] - 245, 0), (-h["Ri"] - h["t"], -402)]).close().extrude(h["z1"] - h["z0"]).val()
    out.append(v.cut(v2).translate(Vector(0, 0, n.z + h["z0"])))
    return comp(out)


def vortex_breaker():
    z = -HEAD_IN(d.ID_BOT)
    out = [box(-300, 300, -6, 6, z + 25, z + 225), box(-6, 6, -300, -6, z + 25, z + 225), box(-6, 6, 6, 300, z + 25, z + 225)]
    out.append(cyl(330, 10, (0, 0, z + 225)))
    return comp(out)


def internals_asm():
    a = cq.Assembly(name="03_INTERNI")
    masters, aps = {}, {}
    for t in d.TRAYS:
        key = (t.D, t.kind, tr.pattern(t.section))
        if key not in masters:
            masters[key] = tray_master(*key)
        H = tr.apron_height(t.n)
        ak = (t.D, t.kind, H)
        if ak not in aps:
            aps[ak] = aprons(*ak)
        s = cq.Assembly(name=f"Piatto_{t.n:02d}")
        c = {"pannelli": "tray", "pannelli_ingresso": "tray", "stramazzi": "dc", "travi": "beam", "anello_supporto": "ring"}
        for k, sh in masters[key].items():
            s.add(sh, name=f"P{t.n:02d}_{k}", color=COL[c[k]])
        s.add(aps[ak], name=f"P{t.n:02d}_discendenti", color=COL["dc"])
        a.add(s, name=f"Piatto_{t.n:02d}", loc=Location(Vector(0, 0, t.z)))
    ds = draw_sump(12)
    for n in d.DRAWS:
        a.add(ds, name=f"Pozzetto_prelievo_{d.DRAWS[n]}", loc=Location(Vector(0, 0, d.TZ[n])), color=COL["dc"])
    a.add(draw_sump(8, n_stand=2, zpipe=d.TZ[40] + 60 - d.TZ[39]), name="Collettore_overflash", loc=Location(Vector(0, 0, d.TZ[39])), color=COL["dc"])
    a.add(seal_pan(), name="Guardia_idraulica_P45", loc=Location(Vector(0, 0, d.TZ[45])), color=COL["dc"])
    for tag, t in (("N2", 1), ("N3", 13), ("N6", 23), ("N9", 33)):
        a.add(distributor(d.NZ[tag], d.TZ[t]), name=f"Distributore_{tag}", color=COL["pipe"])
    a.add(steam_sparger(d.NZ["N13"]), name="Distributore_vapore", color=COL["pipe"])
    a.add(feed_horn(), name="Tromba_vapori_flash", color=COL["dc"])
    a.add(vortex_breaker(), name="Rompivortice", color=COL["dc"])
    return a


# ------------------------------------------------------------------ mantello di supporto
ACCESS = dict(D=600.0, z=-5300.0, az=(45.0, 225.0), t=20.0, l=200.0)
VENTS = dict(D=88.9, z=-1250.0, n=8)


def skirt_top():
    """Quota superiore del mantello di supporto, a filo del raccordo del fondo."""
    return -60.0


def skirt_asm():
    a = cq.Assembly(name="04_SUPPORTO")
    zt, zb = skirt_top(), d.Z_GRADE + d.T_BASE
    t = d.T_SKIRT
    ri = lambda z: d.skirt_id(z) / 2
    s = revolve([(ri(zt), zt), (ri(zb), zb), (ri(zb) + t, zb), (ri(zt) + t, zt)])
    s = s.cut(head(d.ID_BOT, d.T_HEAD_BOT).rotate(Vector(0, 0, 0), Vector(1, 0, 0), 180))
    cuts, sl = [], []
    for az in ACCESS["az"]:
        r = ri(ACCESS["z"]) + t / 2
        cuts.append(cyl(ACCESS["D"] / 2, 600, polar(r - 300, az, ACCESS["z"]), polar(1, az)))
        sl.append(tube(ACCESS["D"] / 2, ACCESS["D"] / 2 - ACCESS["t"], ACCESS["l"], polar(r - 100, az, ACCESS["z"]), polar(1, az)))
    r = ri(OUTLET_Z) + t / 2
    cuts.append(cyl(250, 600, (r - 300, 0, OUTLET_Z), (1, 0, 0)))
    sl.append(tube(250, 234, 200, (r - 100, 0, OUTLET_Z), (1, 0, 0)))
    for i in range(VENTS["n"]):
        az = 22.5 + i * 45
        cuts.append(cyl(VENTS["D"] / 2, 400, polar(ri(VENTS["z"]) - 150, az, VENTS["z"]), polar(1, az)))
    s = s.cut(*cuts)
    a.add(max(s.Solids(), key=lambda q: q.Volume()), name="Mantello_supporto", color=COL["skirt"])
    a.add(comp(sl), name="Manicotti_aperture", color=COL["pad"])
    R0 = d.BCD / 2
    g0 = d.Z_GRADE
    bh = [cyl(d.BOLT_D / 2 + 6, 200, polar(R0, (i + 0.5) * 360 / d.N_BOLTS, g0 - 20)) for i in range(d.N_BOLTS)]
    a.add(tube(d.BASE_OD / 2, d.BASE_ID / 2, d.T_BASE, (0, 0, g0)).cut(*bh), name="Piastra_di_base", color=COL["skirt"])
    zc = g0 + d.T_BASE + d.CHAIR_H
    ro = ri(zc) + t
    bh2 = [cyl(d.BOLT_D / 2 + 4, 200, polar(R0, (i + 0.5) * 360 / d.N_BOLTS, zc - 20)) for i in range(d.N_BOLTS)]
    a.add(tube(d.BASE_OD / 2 - 20, ro, d.T_COMP, (0, 0, zc)).cut(*bh2), name="Anello_di_compressione", color=COL["skirt"])
    rb = ri(g0) + t
    gs = Workplane("XZ").polyline([(rb - 1, 0), (d.BASE_OD / 2 - 30, 0), (d.BASE_OD / 2 - 30, d.CHAIR_H), (ro, d.CHAIR_H)]).close().extrude(d.GUSSET_T / 2, both=True).val().translate(Vector(0, 0, g0 + d.T_BASE))
    gg = d.GUSSET_GAP / 2 + d.GUSSET_T / 2
    bolt = comp([cyl(d.BOLT_D / 2, d.T_BASE + d.CHAIR_H + d.T_COMP + 170 + 600, (0, 0, -600)), Workplane("XY").polygon(6, 98).extrude(45).val().translate(Vector(0, 0, d.T_BASE + d.CHAIR_H + d.T_COMP + 8)),
                 Workplane("XY").polygon(6, 98).extrude(45).val().translate(Vector(0, 0, d.T_BASE + d.CHAIR_H + d.T_COMP + 55)), tube(62, 30, 8, (0, 0, d.T_BASE + d.CHAIR_H + d.T_COMP))])
    for i in range(d.N_BOLTS):
        az = (i + 0.5) * 360 / d.N_BOLTS
        L = Location(Vector(0, 0, 0), Vector(0, 0, 1), az)
        a.add(gs, name=f"Fazzoletto_{i + 1}A", loc=L * Location(Vector(0, gg, 0)), color=COL["skirt"])
        a.add(gs, name=f"Fazzoletto_{i + 1}B", loc=L * Location(Vector(0, -gg, 0)), color=COL["skirt"])
        a.add(bolt, name=f"Tirafondo_{i + 1}", loc=L * Location(Vector(R0, 0, g0)), color=COL["bolt"])
    return a


# ------------------------------------------------------------------ piattaforme, scale, sollevamento
LAD_OFF = 480.0         # asse scala dal bordo interno piattaforma


def ladder_plan():
    """[(z partenza, z arrivo, azimut, raggio)]"""
    out = []
    zs = [(d.Z_GRADE, None)] + [(p.z, p) for p in d.PLATFORMS]
    for i in range(len(zs) - 1):
        p = zs[i + 1][1]
        r_lo = out_radius(zs[i][0] if i else d.Z_GRADE) + (0 if i else 260)
        r = max(p.R0 + LAD_OFF, d.BASE_OD / 2 + 300 if i == 0 else 0)
        if i:
            r = max(r, zs[i][1].R0 + LAD_OFF)
        out.append((zs[i][0], p.z, 236.0 if i % 2 else 304.0, r))
    return out


def ladder(z0, z1, az, r):
    """Scala alla marinara EN ISO 14122-4: luce 450, pioli 25 passo 280, gabbia da 2300 mm, sbarco +1100."""
    b = []
    top = z1 + 1100
    for s in (1, -1):
        b.append(box(r - 6, r + 59, s * 230 - 5, s * 230 + 5, z0, top))
    n = int((z1 - z0) // 280)
    for i in range(n + 1):
        b.append(cyl(12.5, 460, (r + 26, -230, z1 - i * 280), (0, 1, 0)))
    if z1 - z0 > 3000:
        z = z0 + 2300
        hoops = []
        while z < top - 50:
            h = tube(380, 374, 50, (r + 350, 0, z)).cut(box(r - 100, r + 60, -500, 500, z - 5, z + 60))
            hoops.append(h)
            z += 900
        hoops.append(tube(380, 374, 50, (r + 350, 0, top - 50)).cut(box(r - 100, r + 60, -500, 500, top - 60, top + 5)))
        b += hoops
        for q in (-100, -50, 0, 50, 100):
            x, y, _ = polar(372, q)
            b.append(rotz(box(-3, 3, -20, 20, 0, top - z0 - 2300), q).translate(Vector(r + 350 + x, y, z0 + 2300)))
    for z in range(int(z0 + 500), int(z1), 2000):
        while any(abs(z + 30 - q) < 70 for q in d.STIFFENERS):
            z += 20
        for s in (1, -1):
            rs = out_radius(z) if z < d.Z_TOP_TL else r - 200
            b.append(box(rs, r, s * 230 - 5, s * 230 + 5, z, z + 60))
    return rotz(comp(b), az)


def clear_az(p, az, w=70.0):
    """Sposta la mensola di quanto basta per non interferire con bocchelli, piastre e flange."""
    for _ in range(4):
        moved = False
        for n in d.NOZZLES:
            if n.kind != "radial" or p.z > d.Z_TOP_TL + 0 and n.z < p.z - 2400:
                continue
            r = max(n.pad[0] if n.pad else n.od, flange(n.nps, n.cls)["OD"]) / 2 + w
            lo = p.z - (1650 if p.z > d.Z_TOP_TL else 1000)
            if n.z + r < lo or n.z - r > p.z:
                continue
            half = math.degrees(r / out_radius(min(n.z, d.Z_TOP_TL - 60)))
            da = (az - n.az + 180) % 360 - 180
            if abs(da) < half:
                az = n.az + math.copysign(half + 0.1, da if da else 1)
                moved = True
        for lug in (0.0, 180.0):                    # piastre dei golfari di sollevamento
            z1 = lug_z() + 100
            half = math.degrees((350 + w) / out_radius(d.Z_TOP_TL - 60))
            da = (az - lug + 180) % 360 - 180
            if abs(da) < half and p.z > z1 - 1600 and p.z - 1650 < z1:
                az = lug + math.copysign(half + 0.1, da if da else 1)
                moved = True
        if not moved:
            break
    return az


def platform(p, hatch):
    a = cq.Assembly(name=f"Piattaforma_{p.no}")
    full = p.a1 - p.a0 >= 359.9
    gr = sector(p.R0, p.R1, p.a0, p.a1, p.z - 30, 30)
    cuts = []
    for az, r in hatch:
        cuts.append(rotz(box(r - 60, r + 760, -390, 390, p.z - 200, p.z + 200), az))
    for n in d.NOZZLES:                                  # passaggio bocchelli e anelli
        if n.kind == "radial" and abs(n.z - p.z) < n.od / 2 + 250:
            cuts.append(cyl(flange(n.nps, n.cls)["OD"] / 2 + 60, 2500, polar(p.R0 - 400, n.az, n.z), polar(1, n.az)))
    if p.z > d.Z_TOP_TL:
        cuts.append(cyl(150, 400, (*polar(N15_R, d.NZ["N15"].az)[:2], p.z - 200)))
    a.add(cut_all(gr, cuts), name=f"{p.no}_grigliato", color=COL["grate"])
    fr = [sector(p.R0, p.R0 + 8, p.a0, p.a1, p.z - 150, 120), sector(p.R1 - 8, p.R1, p.a0, p.a1, p.z - 150, 120)]
    a.add(cut_all(comp(fr), cuts), name=f"{p.no}_profili", color=COL["plat"])
    span = p.a1 - p.a0
    nb = max(2, math.ceil(math.radians(span) * p.R1 / 2000))
    br = []
    for i in range(nb + (0 if full else 1)):
        az = clear_az(p, p.a0 + (span * i / nb if full else 1.2 + (span - 2.4) * i / nb))
        if p.z > d.Z_TOP_TL:
            x = p.R0 + 60
            w = [box(p.R0, p.R1 - 8, -5, 5, p.z - 180, p.z - 30)]
            for rr in (1000.0, 1900.0):
                zh = d.Z_TOP_TL + (head_z(d.ID_TOP, rr, d.T_HEAD_TOP) if rr < 1500 else 600.0)
                if rr < 1500:
                    w.append(box(rr - 40, rr + 40, -40, 40, zh - 5, p.z - 180))
            k = Workplane("XZ").polyline([(2424, p.z - 1650), (2424, p.z - 1500), (p.R1 - 250, p.z - 180), (p.R1 - 100, p.z - 180)]).close().extrude(5, both=True).val()
            w.append(k)
        else:
            ro = out_radius(p.z - 400)
            w = [box(out_radius(p.z - 90), p.R1 - 8, -5, 5, p.z - 180, p.z - 30)]
            w.append(Workplane("XZ").polyline([(ro, p.z - 1000), (ro, p.z - 850), (p.R1 - 300, p.z - 180), (p.R1 - 150, p.z - 180)]).close().extrude(5, both=True).val())
        br.append(rotz(comp(w), az))
    a.add(comp(br), name=f"{p.no}_mensole", color=COL["plat"])
    hr = []
    for r in [p.R1 - 24]:
        for dz in (1100, 550):
            hr.append(sector(r - 17, r + 17, p.a0, p.a1, p.z + dz - 17, 34))
        hr.append(sector(r + 10, r + 16, p.a0, p.a1, p.z, 100))
    m = math.ceil(math.radians(span) * p.R1 / 1300)
    for i in range(m + (0 if full else 1)):
        az = p.a0 + (span * i / m if full else 0.4 + (span - 0.8) * i / m)
        hr.append(cyl(21, 1100, polar(p.R1 - 24, az, p.z)))
    if not full:
        for az in (p.a0 + 0.4, p.a1 - 0.4):
            for dz in (1100, 550):
                hr.append(cyl(17, p.R1 - p.R0 - 30, polar(p.R0, az, p.z + dz), polar(1, az)))
    a.add(comp(hr), name=f"{p.no}_parapetto", color=COL["plat"])
    return a


def access_asm():
    a = cq.Assembly(name="05_PIATTAFORME_SCALE")
    lp = ladder_plan()
    for i, p in enumerate(d.PLATFORMS):
        a.add(platform(p, [(lp[i][2], lp[i][3])]), name=f"Piattaforma_{p.no}")
        a.add(ladder(*lp[i]), name=f"Scala_{i + 1}", color=COL["plat"])
    return a


LUG_Z = None


def lug_z():
    from .mechanical import LUG
    return d.COURSES[-1].z1 - 350.0


def lifting_asm():
    from .mechanical import LUG as L
    a = cq.Assembly(name="06_SOLLEVAMENTO")
    ro = out_radius(d.Z_TOP_TL - 100)
    z = lug_z()
    tp = L["pad"]
    x0 = ro + tp
    xp = x0 + L["arm"] - 20
    pl = (Workplane("XZ").polyline([(x0, -L["h"]), (x0 + 60, -L["h"]), (xp + L["R"], -L["h"] + 700), (xp + L["R"], 0), (xp, 0), (x0, 0)]).close().extrude(L["t"] / 2, both=True)).val()
    pl = pl.fuse(cyl(L["R"], L["t"], (xp, L["t"] / 2, 0), (0, -1, 0))).cut(box(x0 - 400, x0, -200, 200, -2000, 600)).cut(cyl(L["pin"] / 2, 200, (xp, 100, 0), (0, -1, 0)))
    pad = tube(ro + tp, ro, L["h"] + 200, (0, 0, -L["h"] - 100)).intersect(box(0, 3000, -350, 350, -2000, 2000))
    for az in (0, 180):
        loc = Location(Vector(0, 0, z), Vector(0, 0, 1), az)
        a.add(pl, name=f"Golfare_{az}", loc=loc, color=COL["pad"])
        a.add(pad, name=f"Piastra_golfare_{az}", loc=loc, color=COL["pad"])
    # golfare di coda sulla piastra di base
    xb = d.BASE_OD / 2
    tl = Workplane("XZ").polyline([(xb - 5, 0), (xb + 180, 0), (xb + 330, 150), (xb + 330, 450), (xb + 180, 600), (xb - 40, 600), (xb - 40, d.T_BASE + d.CHAIR_H + d.T_COMP), (xb - 5, d.T_BASE + d.CHAIR_H)]).close().extrude(30, both=True).val()
    tl = tl.cut(cyl(65, 200, (xb + 160, 100, 300), (0, -1, 0))).translate(Vector(0, 0, d.Z_GRADE))
    a.add(rotz(tl, 90), name="Golfare_di_coda", color=COL["pad"])
    np1 = rotz(comp([box(d.skirt_id(-4900) / 2 + 34, d.skirt_id(-4900) / 2 + 134, -110, 110, -4950, -4942), box(d.skirt_id(-4900) / 2 + 134, d.skirt_id(-4900) / 2 + 142, -150, 150, -5050, -4850)]), 270)
    a.add(np1, name="Targa_CE", color=COL["bolt"])
    return a


def build():
    np_ = {n.tag: nozzle_parts(n) for n in d.NOZZLES}
    A = cq.Assembly(name="C-101")
    subs = dict(involucro=shell_asm(np_), bocchelli=nozzle_asm(np_), interni=internals_asm(), supporto=skirt_asm(), accessi=access_asm(), sollevamento=lifting_asm())
    for k, s in subs.items():
        A.add(s, name=s.name)
    return A, subs
