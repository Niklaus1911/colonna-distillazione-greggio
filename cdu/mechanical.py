"""Verifiche meccaniche C-101: ASME BPVC VIII-1, Code Case 2286 (compressione assiale),
EN 1991-1-4 / NTC 2018 (vento), NTC 2018 (sisma). Unita': N, mm, MPa, salvo indicazione.

Ogni verifica produce una riga (gruppo, descrizione, valore, limite, unita') con esito.
"""
from __future__ import annotations
import math
import numpy as np
from . import design as d
from . import process as pr
from . import trays

G = 9.81
KSI = 6.894757
F2C = lambda f: (f - 32) / 1.8


def _tab(f, v):
    x, y = [F2C(a) for a in f], [b * KSI for b in v]
    return lambda t: float(np.interp(t, x, y))


# Tensioni ammissibili ASME II-D Tab. 1A e snervamento Tab. Y-1 (ksi, degF)
S_516 = _tab([100, 500, 600, 650, 700, 750, 800], [20.0, 20.0, 19.4, 18.8, 18.1, 14.8, 12.0])
SY_516 = _tab([100, 200, 300, 400, 500, 600, 650, 700, 750, 800], [38, 34.8, 33.6, 32.5, 31.0, 29.1, 28.2, 27.2, 26.3, 25.5])
S_106B = _tab([100, 650, 700, 750, 800], [17.1, 17.1, 15.6, 13.0, 10.8])
E_CS = lambda t: float(np.interp(t, [25, 100, 150, 200, 250, 300, 350, 400], [202e3, 198e3, 195e3, 192e3, 189e3, 185e3, 179e3, 171e3]))

# ------------------------------------------------------------------ sito (assunzioni, da confermare)
SITE = dict(vb=25.0, z0=0.05, kr=0.19, zmin=4.0, ag=0.10, F0=2.5, Tc=0.28, soil="C", q=1.5)

CHECKS: list[dict] = []


def chk(group, text, val, lim, unit="MPa", mode="<="):
    ok = val <= lim * 1.0000001 if mode == "<=" else val >= lim * 0.9999999
    CHECKS.append(dict(group=group, text=text, val=val, lim=lim, unit=unit, mode=mode, ok=ok,
                       util=(val / lim if mode == "<=" else lim / val) if lim and val else 0))
    return ok


# ------------------------------------------------------------------ pressione
def liquid_head(z):
    """Pressione aggiuntiva MPa per liquido in esercizio (livello max 2550 mm sul fondo)."""
    return max(0.0, 2550.0 - z) * 900e-9 * G


def t_cyl(P, R, S, E):
    return P * R / (S * E - 0.6 * P)


def cone_cyl_rows():
    out = []
    for c in d.COURSES:
        zm = (c.z0 + c.z1) / 2
        zs = [d.zone_at(c.z0 + 1), d.zone_at(c.z1 - 1), d.zone_at(zm)]
        T = max(z.t_des for z in zs)
        ca = max(z.ca for z in zs)
        P = d.P_DES + liquid_head(c.z0)
        S = S_516(T)
        tr = t_cyl(P, c.ID / 2 + ca, S, d.E_JOINT)
        out.append(dict(c=c, T=T, ca=ca, P=P, S=S, tr=tr, treq=tr + ca, sigma=P * (c.ID / 2 + ca + 0.6 * (c.t - ca)) / (c.t - ca)))
        chk("Pressione interna UG-27", f"Virola {c.no}: spessore minimo + CA", tr + ca, c.t - 0.3, "mm")
    return out


def heads():
    r = {}
    S = S_516(250)
    r["top"] = dict(P=d.P_DES, S=S, tr=d.P_DES * d.ID_TOP / (2 * S * 1 - 0.2 * d.P_DES))
    chk("Pressione interna UG-32", "Fondo superiore ellittico 2:1", r["top"]["tr"], d.T_HEAD_TOP_MIN, "mm")
    P = d.P_DES + liquid_head(-800)
    S = S_516(400)
    r["bot"] = dict(P=P, S=S, tr=P * d.ID_BOT / (2 * S - 0.2 * P))
    chk("Pressione interna UG-32", "Fondo inferiore ellittico 2:1", r["bot"]["tr"], d.T_HEAD_BOT_MIN, "mm")
    a = math.radians(d.CONE_ALPHA)
    tr = d.P_DES * d.ID_TOP / (2 * math.cos(a) * (S - 0.6 * d.P_DES))
    r["cone"] = dict(P=d.P_DES, S=S, tr=tr)
    chk("Pressione interna UG-32(f)", "Tronco di cono 30 gradi", tr, d.T_CONE - 0.3, "mm")
    # vuoto sui fondi UG-33: Ro equivalente 0.9 Do
    for k, D, t in (("top", d.ID_TOP, d.T_HEAD_TOP_MIN), ("bot", d.ID_BOT, d.T_HEAD_BOT_MIN)):
        Ro = 0.9 * (D + 2 * t)
        Pa = 0.0625 * E_CS(d.T_EXT) / (Ro / t) ** 2
        r[k]["Pa"] = Pa
        chk("Pressione esterna UG-33", f"Fondo {'superiore' if k == 'top' else 'inferiore'}", d.P_EXT, Pa)
    return r


def ext_pressure():
    """UG-28, campo elastico: A da formula di Southwell/Windenburg, B = A E / 2."""
    E = E_CS(d.T_EXT)
    out = []
    h_top, h_bot = d.ID_TOP / 4, d.ID_BOT / 4
    lines = [d.Z_CONE_TOP] + d.STIFFENERS + [d.Z_TOP_TL + h_top / 3]
    spans = [(-h_bot / 3, d.Z_CONE_BOT, d.ID_BOT, d.T_BOT_SHELL, 0)]
    for a, b in zip(lines, lines[1:]):
        ts = [(c.t - max(d.zone_at(c.z0 + 1).ca, d.zone_at(c.z1 - 1).ca)) for c in d.COURSES if c.ID == d.ID_TOP and c.z1 > a and c.z0 < b]
        spans.append((a, b, d.ID_TOP, min(ts), 0))
    for a, b, ID, t, _ in spans:
        Do = ID + 2 * t
        L = b - a
        A = 1.30 * (t / Do) ** 1.5 / (L / Do - 0.45 * math.sqrt(t / Do))
        B = min(A * E / 2, 0.4 * SY_516(d.T_EXT))        # tetto prudenziale fuori dal ramo elastico
        Pa = 4 * B / (3 * Do / t)
        out.append(dict(a=a, b=b, L=L, Do=Do, t=t, A=A, B=B, Pa=Pa))
        chk("Pressione esterna UG-28", f"Tratto {a:.0f} / {b:.0f} mm (L={L:.0f})", d.P_EXT, Pa)
    # cono come cilindro equivalente UG-33(f)
    a = math.radians(d.CONE_ALPHA)
    te = d.T_CONE * math.cos(a)
    DL, Ds = d.ID_TOP + 2 * d.T_CONE, d.ID_BOT + 2 * d.T_CONE
    Le = d.CONE_H / 2 * (1 + Ds / DL)
    A = 1.30 * (te / DL) ** 1.5 / (Le / DL - 0.45 * math.sqrt(te / DL))
    B = min(A * E / 2, 0.45 * SY_516(d.T_EXT))
    chk("Pressione esterna UG-33(f)", "Tronco di cono", d.P_EXT, 4 * B / (3 * DL / te))
    # anelli UG-29 (sezione composta anello + lamiera collaborante)
    w, th = d.STIFF_W, d.STIFF_T
    rings = []
    for i, z in enumerate(d.STIFFENERS):
        Ls = (lines[i + 2] - lines[i]) / 2
        t = min(spans[i + 1][3], spans[i + 2][3])
        Do = d.ID_TOP + 2 * t
        As = w * th
        A = (1.5 * d.P_EXT * Do / (t + As / Ls)) / E      # B=0.75 P Do/(t+As/Ls); A=2B/E
        Ireq = Do ** 2 * Ls * (t + As / Ls) * A / 10.9
        beff = min(1.10 * math.sqrt(Do * t), Ls)
        a1, y1, a2, y2 = beff * t, t / 2, As, t + w / 2
        yb = (a1 * y1 + a2 * y2) / (a1 + a2)
        I = beff * t ** 3 / 12 + a1 * (yb - y1) ** 2 + th * w ** 3 / 12 + a2 * (yb - y2) ** 2
        rings.append(dict(z=z, Ls=Ls, Ireq=Ireq, I=I))
        chk("Anelli di irrigidimento UG-29", f"Anello a quota {z:.0f}: I composta (cm4)", Ireq / 1e4, I / 1e4, "cm4")
    return out, rings


# ------------------------------------------------------------------ masse
def weights():
    """Distribuzione masse [kg] su nodi; ritorna funzione m(z) lineare + concentrate per 3 condizioni."""
    lin, conc = [], []       # lin: (z0,z1,kg/m, cond) ; conc: (z, kg, cond)
    A = lambda ID, t: math.pi * (ID + t) * t * 1e-6 * d.RHO_STEEL
    for c in d.COURSES:
        z = d.zone_at((c.z0 + c.z1) / 2)
        lin.append((c.z0, c.z1, A(c.ID, c.t) + (A(c.ID - 6, 3) if z.clad else 0), "e"))
    lin.append((d.Z_CONE_BOT, d.Z_CONE_TOP, (A((d.ID_BOT + d.ID_TOP) / 2, d.T_CONE) + A((d.ID_BOT + d.ID_TOP) / 2 - 6, 3)) / math.cos(math.radians(30)), "e"))
    for z, D, t in ((d.Z_TOP_TL + d.ID_TOP / 12, d.ID_TOP, d.T_HEAD_TOP + d.CLAD), (-d.ID_BOT / 12, d.ID_BOT, d.T_HEAD_BOT + d.CLAD)):
        conc.append((z, 1.084 * D * D * t * 1e-9 * d.RHO_STEEL + math.pi * D * t * 50e-9 * d.RHO_STEEL, "e"))
    lin.append((d.Z_GRADE, 0, A((d.SKIRT_ID_TOP + d.SKIRT_ID_BASE) / 2, d.T_SKIRT), "e"))
    conc.append((d.Z_GRADE + 100, 7200, "e"))       # piastra di base, sedie, tirafondi
    for t in d.TRAYS:
        a = math.pi * t.D ** 2 / 4e6
        conc.append((t.z, a * 55, "i"))
        conc.append((t.z, a * (45 if t.D == d.ID_TOP else 60), "l"))
    for n in d.DRAWS:
        conc.append((d.TZ[n], 700, "i"))
        conc.append((d.TZ[n], 1000, "l"))
    conc.append((10600, 1200, "i"))                 # tromba vapori zona flash
    for n in d.NOZZLES:
        w = {2: 12, 4: 40, 6: 60, 8: 95, 10: 135, 12: 190, 24: 1150 if n.cls == 300 else 850, 30: 1000 if n.cls == 300 else 620}[n.nps]
        conc.append((n.z, w, "e"))
    for p in d.PLATFORMS:
        a = (p.a1 - p.a0) / 360 * math.pi * (p.R1 ** 2 - p.R0 ** 2) * 1e-6
        conc.append((p.z, a * 95 + 40 * 4.5, "x"))
    lin.append((d.Z_GRADE, d.Z_TOP_TL, 260, "x"))   # tubazioni aderenti e scale
    lin.append((0, d.Z_CONE_BOT, math.pi * (d.ID_BOT / 1000 + 0.17) * 24, "x"))
    lin.append((d.Z_CONE_BOT, d.Z_TOP_TL + 1000, math.pi * (d.ID_TOP / 1000 + 0.15) * 24, "x"))
    rb, rt = d.ID_BOT / 2000, d.ID_TOP / 2000
    lin.append((-d.ID_BOT / 6, 2550, math.pi * rb ** 2 * 900, "l"))
    for z in d.STIFFENERS:
        conc.append((z, math.pi * (d.ID_TOP / 1000 + 0.04 + d.STIFF_W / 1000) * d.STIFF_W * d.STIFF_T * 1e-6 * d.RHO_STEEL, "e"))
    lin.append((-d.ID_BOT / 6, d.Z_CONE_BOT, math.pi * rb ** 2 * 1000, "w"))
    lin.append((d.Z_CONE_BOT, d.Z_CONE_TOP, math.pi * ((rb + rt) / 2) ** 2 * 1000, "w"))
    lin.append((d.Z_CONE_TOP, d.Z_TOP_TL + d.ID_TOP / 6, math.pi * rt ** 2 * 1000, "w"))
    return lin, conc


COND = {"montaggio": "ei", "esercizio": "eixl", "vuoto": "eix", "prova idraulica": "eixw"}


class Beam:
    """Mensola verticale a masse concentrate con rigidezza variabile."""

    def __init__(self, cond, n=94):
        self.zt = d.Z_TOP_TL + d.ID_TOP / 4
        self.z = np.linspace(d.Z_GRADE, self.zt, n + 1)
        lin, conc = weights()
        m = np.zeros(n + 1)
        for a, b, w, k in lin:
            if k in COND[cond]:
                zz = np.linspace(a, b, 201)
                zz = (zz[1:] + zz[:-1]) / 2
                self._add(m, zz, np.full(200, w * (b - a) / 1000 / 200))
        for a, w, k in conc:
            if k in COND[cond]:
                self._add(m, np.array([a]), np.array([w]))
        self.m = np.maximum(m, 1.0)
        T = 25 if cond in ("montaggio", "prova idraulica") else None
        EI = []
        for a, b in zip(self.z, self.z[1:]):
            zm = (a + b) / 2
            if zm < 0:
                ID, t = d.skirt_id(zm), d.T_SKIRT
                E = E_CS(T or 100)
            elif zm > d.Z_TOP_TL:
                ID, t, E = d.ID_TOP, d.T_HEAD_TOP_MIN, E_CS(T or 130)
            else:
                ID, t = d.shell_at(zm)
                E = E_CS(T or float(np.interp(zm, [0, d.TZ[35], d.TZ[15], d.TZ[1]], [350, 330, 188, 128])))
                t -= 0 if cond == "montaggio" or cond == "prova idraulica" else d.zone_at(zm).ca
            EI.append(E * math.pi / 8 * (ID + t) ** 3 * t)
        self.EI = np.array(EI)
        self._modes()

    def _add(self, m, z, w):
        h = self.z[1] - self.z[0]
        x = np.clip((z - self.z[0]) / h, 0, len(self.z) - 1.000001)
        i = x.astype(int)
        np.add.at(m, i, w * (1 - (x - i)))
        np.add.at(m, i + 1, w * (x - i))

    def _modes(self):
        n = len(self.z) - 1
        K = np.zeros((2 * n + 2,) * 2)
        for e in range(n):
            L = self.z[e + 1] - self.z[e]
            k = self.EI[e] / L ** 3 * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L],
                                                [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])
            ix = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
            K[np.ix_(ix, ix)] += k
        K = K[2:, 2:]
        t, r = np.arange(0, 2 * n, 2), np.arange(1, 2 * n, 2)
        Kc = K[np.ix_(t, t)] - K[np.ix_(t, r)] @ np.linalg.solve(K[np.ix_(r, r)], K[np.ix_(r, t)])
        self.F = np.linalg.inv(Kc)                      # flessibilita' mm/N
        M = self.m[1:] / 1000.0                          # t  (N, mm, s)
        s = np.sqrt(M)
        w2, V = np.linalg.eigh(Kc / np.outer(s, s))
        self.T = 2 * math.pi / np.sqrt(w2)
        self.phi = V / s[:, None]                        # normalizzati a massa modale 1

    def moment(self, f):
        """f: forze orizzontali [N] ai nodi 1..n -> (V, M) ai nodi 0..n."""
        z = self.z
        ff = np.concatenate([[0], f])
        V = np.array([ff[i:].sum() for i in range(len(z))])
        M = np.array([(ff[i:] * (z[i:] - z[i])).sum() for i in range(len(z))])
        return V, M

    def weight_above(self):
        return np.array([self.m[i:].sum() for i in range(len(self.z))]) * G


# ------------------------------------------------------------------ vento
def vm(z_m):
    s = SITE
    z = max(z_m, s["zmin"])
    return s["vb"] * s["kr"] * math.log(z / s["z0"]), 1 / math.log(z / s["z0"])


def qp(z_m):
    v, iv = vm(z_m)
    return (1 + 7 * iv) * 0.5 * 1.25 * v * v              # Pa


def eff_width(z):
    """Larghezza efficace m: diametro isolato + scala + tubazione di testa + piattaforme (mediate)."""
    if z < 0:
        D = d.skirt_id(z) + 2 * d.T_SKIRT + 100
    elif z < d.Z_CONE_TOP:
        D = d.shell_at(max(z, 1))[0] + 48 + 2 * d.INSUL
    else:
        D = d.ID_TOP + 40 + 2 * d.INSUL
    return D / 1000 * 0.70 + 0.75 * 0.70 * 0.6 + 0.45 + 0.30   # m2/m gia' moltiplicati per i coefficienti di forma


def wind(beam, factor=1.0):
    h, b = (beam.zt - d.Z_GRADE) / 1000, 5.0
    zs = 0.6 * h
    v, iv = vm(zs)
    n1 = 1 / beam.T[-1]
    Lz = 300 * (zs / 200) ** (0.67 + 0.05 * math.log(SITE["z0"]))
    B2 = 1 / (1 + 0.9 * ((b + h) / Lz) ** 0.63)
    fL = n1 * Lz / v
    SL = 6.8 * fL / (1 + 10.2 * fL) ** (5 / 3)
    Rf = lambda e: 1 / e - (1 - math.exp(-2 * e)) / (2 * e * e)
    me = beam.m[len(beam.m) * 2 // 3:].sum() / (h / 3)
    delta = 0.02 + 0.7 * 1.25 * v * b / (2 * n1 * me)
    R2 = math.pi ** 2 / 2 / delta * SL * Rf(4.6 * h / Lz * fL) * Rf(4.6 * b / Lz * fL)
    nu = max(n1 * math.sqrt(R2 / (B2 + R2)), 0.08)
    kp = math.sqrt(2 * math.log(nu * 600)) + 0.6 / math.sqrt(2 * math.log(nu * 600))
    cscd = max(1.0, (1 + 2 * kp * iv * math.sqrt(B2 + R2)) / (1 + 7 * iv))
    f = []
    dz = (beam.z[1] - beam.z[0]) / 1000
    for i, z in enumerate(beam.z[1:]):
        w = dz * (0.5 if i == len(beam.z) - 2 else 1)
        f.append(qp((z - d.Z_GRADE) / 1000) * eff_width(z) * w * cscd * factor)
    f = np.array(f)
    V, M = beam.moment(f)
    return dict(cscd=cscd, V=V, M=M, defl=beam.F @ f, n1=n1, me=me, delta=delta)


def seismic(beam):
    s = SITE
    Ss = min(1.5, max(1.0, 1.7 - 0.6 * s["F0"] * s["ag"]))
    TC = 1.05 * s["Tc"] ** -0.33 * s["Tc"]
    TB, TD = TC / 3, 4 * s["ag"] + 1.6

    def Sd(T):
        a, q, F0 = s["ag"] * Ss, s["q"], s["F0"]
        if T < TB:
            v = a * q * (1 / q * 1) * (T / TB * F0 / q * 1 + (1 - T / TB)) if False else a * (T / TB * F0 / q + (1 - T / TB))
        elif T < TC:
            v = a * F0 / q
        elif T < TD:
            v = a * F0 / q * TC / T
        else:
            v = a * F0 / q * TC * TD / T ** 2
        return max(v, 0.2 * s["ag"])

    M = beam.m[1:] / 1000
    V2, M2, me_tot = 0, 0, 0
    order = np.argsort(-beam.T)[:8]
    for k in order:
        phi = beam.phi[:, k]
        gam = (M * phi).sum()
        f = gam * M * phi * Sd(beam.T[k]) * 9810
        V, Mo = beam.moment(f)
        V2, M2 = V2 + V ** 2, M2 + Mo ** 2
        me_tot += gam ** 2
    return dict(V=np.sqrt(V2), M=np.sqrt(M2), T=[beam.T[k] for k in order[:3]], mass=me_tot / M.sum(), Sd1=Sd(beam.T[order[0]]), Ss=Ss)


def vortex(beam, n1=None):
    """EN 1991-1-4 All. E, metodo 1."""
    b = (d.ID_TOP + 40 + 2 * d.INSUL) / 1000
    h = (beam.zt - d.Z_GRADE) / 1000
    n1 = n1 or 1 / beam.T.max()
    St = 0.18
    vcr = b * n1 / St
    vml = vm(h - 3 * b)[0]
    phi = beam.phi[:, np.argmax(beam.T)]
    phi = phi / phi[-1]
    M = beam.m[1:]
    me = (M * phi ** 2).sum() / (phi ** 2).sum() / ((beam.z[1] - beam.z[0]) / 1000)
    ds = 0.025                                            # acciaio saldato + liquido sui piatti
    Sc = 2 * me * ds / (1.25 * b * b)
    Re = b * vcr / 15e-6
    clat = 0.2 if Re < 5e6 else min(0.3, 0.2 + 0.1 * (Re - 5e6) / 5e6)
    r = vcr / vml
    clat *= 1 if r <= 0.83 else max(0, (3 - 2.4 * r))
    K, Kw = 0.13, 0.6
    y = b * clat * K * Kw / St ** 2 / Sc
    f = (M / 1000) * (2 * math.pi * n1) ** 2 * phi * y * 1000
    V, Mo = beam.moment(f)
    return dict(n1=n1, vcr=vcr, vm=vml, me=me, Sc=Sc, Re=Re, clat=clat, y=y * 1000, M=Mo, V=V, ratio=r)


# ------------------------------------------------------------------ tensioni longitudinali
def F_comp(Do, t, T):
    """Code Case 2286 / VIII-2 4.4.12.2: ammissibile a compressione assiale per flessione e peso."""
    Sy, E = SY_516(T), E_CS(T)
    r = Do / t
    Fic1 = Sy if r <= 135 else 466 * Sy / (331 + r) if r < 600 else 0.5 * Sy
    cx = min(409 / (389 + r), 0.9)
    Fic2 = cx * E * t / Do
    Fic = min(Fic1, Fic2)
    FS = 2.0 if Fic <= 0.55 * Sy else 1.667 if Fic >= Sy else 2.407 - 0.741 * Fic / Sy
    return min(Fic / FS, S_516(T))


def long_stress(beam, M, V, cond, lab):
    W = beam.weight_above()
    rows = []
    sect = []
    for c in d.COURSES:
        sect.append((c.z0, c.ID, c.t, f"Base virola {c.no}"))
    for z, ID, t, name in sect:
        w, m = np.interp(z, beam.z, W), np.interp(z, beam.z, M)
        zn = d.zone_at(z + 1)
        cold = cond in ("prova idraulica", "montaggio")
        ca = 0 if cold else zn.ca
        T = 25 if cold else zn.t_des
        tc = t - ca
        Dm = ID + 2 * ca + tc
        sm = 4 * m / (math.pi * Dm ** 2 * tc)
        sw = w / (math.pi * Dm * tc)
        P = 0 if cond == "montaggio" else (1.3 * d.P_DES * 20 / 14.8 if cond == "prova idraulica" else d.P_DES)
        sp = P * Dm / 4 / tc
        svac = 0 if cold else d.P_EXT * Dm / 4 / tc
        # in prova idraulica il peso dell'acqua e' portato dal fondo: trazione, non compressione, sopra il fondo
        ten = sp + sm - sw
        comp = sm + sw + svac
        at = 1.2 * S_516(T) if not cold else 0.9 * SY_516(25)
        ac = F_comp(Dm + tc, tc, T) * (1.2 if not cold else 1.2)
        rows.append(dict(z=z, name=name, sm=sm, sw=sw, sp=sp, ten=ten, comp=comp, at=at, ac=ac, Mk=m / 1e6, Wk=w / 1e3))
        chk(f"Tensioni longitudinali - {lab}", f"{name} (z={z:.0f}) trazione", ten, at)
        chk(f"Tensioni longitudinali - {lab}", f"{name} (z={z:.0f}) compressione", comp, ac)
    return rows


# ------------------------------------------------------------------ mantello, base, tirafondi
def skirt_base(cases):
    """cases: lista (nome, W sopra base N, M base Nmm, W giunto, M giunto, T giunto)."""
    out = {}
    Dt = d.SKIRT_ID_TOP + d.T_SKIRT
    Db = d.SKIRT_ID_BASE + d.T_SKIRT
    t = d.T_SKIRT
    ca = math.cos(math.atan((d.SKIRT_ID_BASE - d.SKIRT_ID_TOP) / 2 / d.SKIRT_H))
    res = []
    for nm, W, M, Wj, Mj, T in cases:
        for z, D, w, m, Tz, lab in ((0, Dt, Wj, Mj, T, "giunto con fondo"), (d.Z_GRADE, Db, W, M, 50, "base")):
            sc = (4 * m / (math.pi * D * D * t) + w / (math.pi * D * t)) / ca
            st = (4 * m / (math.pi * D * D * t) - w / (math.pi * D * t)) / ca
            chk("Mantello di supporto", f"{nm}, {lab}: compressione", sc, 1.2 * F_comp(D + t, t, Tz))
            chk("Mantello di supporto", f"{nm}, {lab}: trazione su saldatura (E=0.7)", max(st, 0.01), 1.2 * 0.7 * S_516(Tz))
            res.append(dict(case=nm, sec=lab, sc=sc, st=st))
        # sezione indebolita: 2 accessi DN 600 + uscita tubo DN 500, con manicotti collaboranti al 100% della sezione rimossa
        z = d.Z_GRADE + 1100
        D = d.skirt_id(z) + t
        mz, wz = M - (M - Mj) * 1100 / d.SKIRT_H, W
        lost = 2 * 600 + 500
        A = (math.pi * D - lost) * t
        Zs = math.pi * D * D * t / 4 - D / 2 * 600 * t * 2 * 0.95
        sc = (mz / Zs + wz / A) / ca
        chk("Mantello di supporto", f"{nm}, sezione con aperture (senza contributo manicotti)", sc, 1.2 * F_comp(D + t, t, 60))
        # tirafondi: anello equivalente (Brownell & Young semplificato)
        N, bcd = d.N_BOLTS, d.BCD
        F = 4 * M / (N * bcd) - W / N
        sb = max(F, 0) / d.BOLT_AS
        chk("Tirafondi", f"{nm}: trazione per bullone M56 (ASTM F1554 Gr.55, 0.33 Fu)", sb, 172.0)
        # pressione sul calcestruzzo
        A = math.pi / 4 * (d.BASE_OD ** 2 - d.BASE_ID ** 2)
        Zb = math.pi / 32 * (d.BASE_OD ** 4 - d.BASE_ID ** 4) / d.BASE_OD
        fc = W / A + M / Zb
        chk("Piastra di base", f"{nm}: pressione su calcestruzzo C25/30", fc, 10.0)
        # piastra di base fra fazzoletti: mensola esterna l con passo b (Moss)
        l = (d.BASE_OD - d.SKIRT_ID_BASE - 2 * t) / 2
        b = math.pi * bcd / N / 2
        Mx = fc * l * l / 2 * min(1, 1 / (0.35 + 0.65 * (l / b) ** 1.5))
        tb = math.sqrt(6 * Mx / 165.0)
        chk("Piastra di base", f"{nm}: spessore richiesto", tb, d.T_BASE, "mm")
        # anello superiore di compressione (Moss, fra due fazzoletti)
        Fb = max(F, 0.33 * 379 * d.BOLT_AS * 0.6)
        a, bw, hole = d.GUSSET_GAP, (d.BASE_OD - d.SKIRT_ID_BASE - 2 * t) / 2, d.BOLT_D + 8
        tc = math.sqrt(Fb * (0.375 * a - 0.22 * d.BOLT_D) / (165.0 * (bw - hole)))
        chk("Sedie tirafondi", f"{nm}: spessore anello superiore", tc, d.T_COMP, "mm")
        out[nm] = dict(F=F, sb=sb, fc=fc, tb=tb, tc=tc, W=W, M=M)
    return res, out


# ------------------------------------------------------------------ bocchelli
def reinforcement():
    rows = []
    for n in d.NOZZLES:
        if n.kind == "radial":
            ID, t = d.shell_at(n.z)
            zn = d.zone_at(n.z)
        elif n.kind == "top":
            ID, t, zn = d.ID_TOP, d.T_HEAD_TOP_MIN, d.zone_at(n.z)
        else:
            ID, t, zn = d.ID_BOT, d.T_HEAD_BOT_MIN, d.zone_at(0)
        P = d.P_DES + liquid_head(n.z)
        S, Sn = S_516(zn.t_des), S_106B(zn.t_des)
        if n.od > 330:
            Sn = S                                          # collo calandrato da lamiera SA-516 Gr.70
        ca = zn.ca
        if n.kind == "radial":
            tr = t_cyl(P, ID / 2 + ca, S, 1)
        else:
            tr = P * 0.9 * ID / (2 * S - 0.2 * P)            # UG-37 fondi 2:1, K1 = 0.9
        tn = n.thk * (0.875 if n.od <= 330 else 1) - ca if n.nps > 2 else n.thk * 0.875 - ca
        dd = n.od - 2 * tn
        trn = P * dd / 2 / (Sn - 0.6 * P)
        # UG-45
        tb1 = tr
        std = {2: 3.42, 4: 5.27, 6: 6.22, 8: 7.16, 10: 8.11, 12: 8.34, 24: 8.34, 30: 8.34}[n.nps]
        ug45 = max(trn, min(max(tb1, 1.5), std))
        chk("Bocchelli UG-45", f"{n.tag} {n.nps}\": spessore collo (senza CA)", ug45, tn, "mm")
        row = dict(n=n, tr=tr, tn=tn, trn=trn, t=t - ca, P=P)
        if n.nps > 2:
            fr1 = min(1, Sn / S)
            tt = t - ca
            Ar = dd * tr + 2 * tn * tr * (1 - fr1)
            A1 = max(dd * (tt - tr), 2 * (tt + tn) * (tt - tr)) - 2 * tn * (tt - tr) * (1 - fr1)
            te = n.pad[1] if n.pad else 0
            A2 = min(5 * (tn - trn) * fr1 * tt, 2 * (tn - trn) * (2.5 * tn + te) * fr1)
            lim = 2 * max(dd, dd / 2 + tn + tt)
            A5 = max(0, min(n.pad[0], lim) - n.od) * te if n.pad else 0
            A4 = 2 * 10 ** 2 * fr1
            row.update(Ar=Ar, A1=A1, A2=A2, A5=A5, Aav=A1 + A2 + A4 + A5)
            chk("Rinforzo bocchelli UG-37", f"{n.tag} {n.nps}\"", Ar / 100, row["Aav"] / 100, "cm2")
        rows.append(row)
    return rows


def flange_rating():
    """ASME B16.5 gruppo 1.1, pressioni bar per classe."""
    T = [38, 100, 150, 200, 250, 300, 325, 350, 375, 400]
    c = {150: [19.6, 17.7, 15.8, 13.8, 12.1, 10.2, 9.3, 8.4, 7.4, 6.5], 300: [51.1, 46.6, 45.1, 43.8, 41.9, 39.8, 38.7, 37.6, 36.4, 34.7]}
    for n in d.NOZZLES:
        t = d.zone_at(n.z).t_des
        chk("Rating flange B16.5/B16.47", f"{n.tag} {n.nps}\" cl.{n.cls} a {t:.0f} degC", (d.P_DES + liquid_head(n.z)) * 10,
            float(np.interp(t, T, c[n.cls])), "bar")


# ------------------------------------------------------------------ giunzioni cono-cilindro App. 1-5
def cone_junction(beam, Mwind):
    a = math.radians(d.CONE_ALPHA)
    S = S_516(400)
    W = beam.weight_above()
    out = {}
    for lab, z, R, tc_, ts_ in (("grande", d.Z_CONE_TOP, d.ID_TOP / 2, d.T_CONE, d.T_LOWER), ("piccola", d.Z_CONE_BOT, d.ID_BOT / 2, d.T_CONE, d.T_BOT_SHELL)):
        w, m = np.interp(z, beam.z, W), np.interp(z, beam.z, Mwind)
        f = -w / (2 * math.pi * R) + m / (math.pi * R * R)
        Q = d.P_DES * R / 2 + f
        t = t_cyl(d.P_DES, R, S, 1)
        tr = t / math.cos(a)
        x = d.P_DES / S
        if lab == "grande":
            D = np.interp(x, [.001, .002, .003, .004, .005, .006, .007, .008, .009], [11, 15, 18, 21, 23, 25, 27, 28.5, 30])
            Ar = Q * R / S * (1 - D / d.CONE_ALPHA) * math.tan(a)
            Ae = (ts_ - t) * math.sqrt(R * ts_) + (tc_ - tr) * math.sqrt(R * tc_ / math.cos(a))
        else:
            D = np.interp(x, [.002, .005, .010, .02, .04, .08, .10, .125], [4, 6, 9, 12.5, 17.5, 24, 27, 30])
            Ar = Q * R / S * (1 - D / d.CONE_ALPHA) * math.tan(a)
            Ae = 0.78 * math.sqrt(R * ts_) * ((ts_ - t) + (tc_ - tr) / math.cos(a))
        out[lab] = dict(Q=Q, f=f, Delta=D, Ar=Ar, Ae=Ae)
        chk("Giunzioni cono-cilindro App. 1-5", f"Estremita' {lab}: area di rinforzo", Ar / 100, Ae / 100, "cm2")
    return out


# ------------------------------------------------------------------ prova idraulica, sollevamento, travi piatti
def hydrotest():
    ratio = S_516(38) / S_516(400)
    Pt = 1.3 * d.P_DES * ratio
    top = d.Z_TOP_TL + d.ID_TOP / 4
    rows = []
    for c in d.COURSES:
        P = Pt + (top - c.z0) * 1e-6 * G
        s = P * (c.ID + c.t) / 2 / c.t
        rows.append((c.no, P, s))
        chk("Prova idraulica in posizione verticale", f"Virola {c.no}: membrana (P={P:.2f} MPa)", s, 0.9 * SY_516(25))
    P = Pt + (top + d.ID_BOT / 4) * 1e-6 * G
    chk("Prova idraulica in posizione verticale", "Fondo inferiore", P * (0.9 * d.ID_BOT + 0.1 * d.T_HEAD_BOT_MIN) / d.T_HEAD_BOT_MIN, 1.5 * 0.9 * SY_516(25))
    return Pt, rows


def foundation(beam, n_min):
    """Rigidezza rotazionale minima della fondazione [N m/rad] perche' n1 non scenda sotto n_min (Dunkerley)."""
    n0 = 1 / beam.T.max()
    J = (beam.m * ((beam.z - d.Z_GRADE) / 1000) ** 2).sum()
    return dict(n0=n0, n_min=n_min, J=J, K=4 * math.pi ** 2 * J / (1 / n_min ** 2 - 1 / n0 ** 2))


LUG = dict(t=60.0, pin=140.0, R=180.0, arm=230.0, h=1300.0, pad=20.0, z=0.0)


def lifting(beam):
    """Due golfari a piastra a 0/180 gradi, fattore dinamico 1.35 e ripartizione 0.55."""
    W = beam.m.sum() * G
    F = W * 1.35 * 0.55
    L = LUG
    net = (2 * L["R"] - L["pin"]) * (L["t"])
    chk("Golfari di sollevamento", "Trazione su sezione netta al perno", F / net, 0.6 * 260)
    chk("Golfari di sollevamento", "Pressione di contatto perno", F / (L["pin"] * L["t"]), 0.9 * 260)
    a_w = 2 * 0.707 * 20 * L["h"]
    Zw = 2 * 0.707 * 20 * L["h"] ** 2 / 6
    tau = math.hypot(F / a_w, F * L["arm"] / Zw)
    chk("Golfari di sollevamento", "Saldature a cordone 20 mm (taglio + momento)", tau, 0.4 * 260 * 1.0)
    return dict(W=W, F=F, tau=tau)


def tray_beams():
    out = []
    for lab, L, trib in (("trave piatti ID 4800", 4700.0, 1050.0), ("trave piatti ID 4200", 4100.0, 950.0)):
        h, b, tw, tf = 200.0, 80.0, 8.0, 10.0
        I = (b * h ** 3 - (b - tw) * (h - 2 * tf) ** 3) / 12
        Zx = I / (h / 2)
        E = E_CS(345) * 1.0
        q = (0.09 * 7.0 + 0.75 + 0.55) * 1e-3 * trib       # liquido 90 mm + pp + deltaP
        de = 5 * q * L ** 4 / 384 / E / I
        s = (q * L * L / 8 + 1500 * L / 4) / Zx
        out.append((lab, q, de, s))
        chk("Struttura piatti", f"{lab}: freccia in esercizio", de, L / 900, "mm")
        chk("Struttura piatti", f"{lab}: tensione con uomo+attrezzi 150 kg", s, 0.6 * 170)
    return out


# ------------------------------------------------------------------ esecuzione
def tray_table():
    b = pr.balance()
    rows = []
    for ld in pr.section_loads(b):
        k = ld[0].split(" ")[0]
        D = d.ID_BOT if k == "E" else d.ID_TOP
        fh = trays.hole_fraction(D, k)          # dai fori realmente presenti nei pannelli
        geo = dict(d.GEO_BOT if k == "E" else d.GEO_TOP, fh=fh)
        r = pr.tray_rating(ld, D / 1000 - 0.006, d.TS / 1000, geo)
        r["key"], r["fh_frac"], r["nv"] = k, fh, trays.valves(D, trays.pattern(k))
        rows.append(r)
        chk("Idraulica piatti", f"Sez. {ld[0]}: flooding", r["flood"] * 100, 80, "%")
        chk("Idraulica piatti", f"Sez. {ld[0]}: riempimento discendente", r["backup"] * 100, 80, "%")
        chk("Idraulica piatti", f"Sez. {ld[0]}: carico stramazzo", r["qw"], 90, "m3/h/m")
        chk("Idraulica piatti", f"Sez. {ld[0]}: fattore F fori (valvole aperte)", r["fh"], 7.0, "Pa^0.5", ">=")
    return b, rows


def run():
    CHECKS.clear()
    R = {}
    R["bal"], R["trays"] = tray_table()
    R["cyl"] = cone_cyl_rows()
    R["heads"] = heads()
    R["ext"], R["rings"] = ext_pressure()
    beams = {k: Beam(k) for k in COND}
    R["mass"] = {k: b.m.sum() for k, b in beams.items()}
    R["period"] = {k: b.T.max() for k, b in beams.items()}
    op, em, hy, er = beams["esercizio"], beams["vuoto"], beams["prova idraulica"], beams["montaggio"]
    wo, we, wh, wr = wind(op), wind(em), wind(hy, 0.33), wind(er)
    se = seismic(op)
    vo = vortex(op)
    R.update(wind=wo, wind_e=we, wind_h=wh, seis=se, vort=vo, z=op.z)
    chk("Deformabilita'", "Freccia in sommita' per vento (H/200)", wo["defl"][-1], (op.zt - d.Z_GRADE) / 200, "mm")
    Mv = np.sqrt((wo["M"] * (min(vo["vcr"], vo["vm"]) / vo["vm"]) ** 2) ** 2 + vo["M"] ** 2)
    R["Mvort"] = Mv
    R["ls"] = {
        "vento": long_stress(op, wo["M"], wo["V"], "esercizio", "esercizio + vento"),
        "sisma": long_stress(op, se["M"], se["V"], "esercizio", "esercizio + sisma SLV"),
        "vortici": long_stress(op, Mv, vo["V"], "esercizio", "esercizio + distacco vortici"),
        "montaggio": long_stress(er, wr["M"], wr["V"], "montaggio", "montaggio + vento"),
    }
    # la prova idraulica verticale e' verificata per membrana e per il mantello
    b_ = (d.ID_TOP + 40 + 2 * d.INSUL) / 1000
    R["found"] = foundation(op, 1.20 * vo["vm"] * 0.18 / b_)
    chk("Distacco dei vortici EN 1991-1-4 All. E", "vcrit su base rigida >= 1.25 vm (nessuna eccitazione)", vo["vcr"], 1.25 * vo["vm"], "m/s", ">=")
    vf = vortex(op, R["found"]["n_min"])                    # fondazione alla rigidezza minima ammessa
    Mv2 = np.sqrt((wo["M"]) ** 2 + vf["M"] ** 2)
    R["vort_f"] = vf
    R["ls"]["vortici_fond"] = long_stress(op, Mv2, vf["V"], "esercizio", "vortici con fondazione alla rigidezza minima")
    cases = []
    for nm, bm, M in (("Esercizio+vento", op, wo["M"]), ("Esercizio+sisma", op, se["M"]), ("Vuoto+vento", em, we["M"]), ("Esercizio+vortici (fondazione minima)", op, Mv2),
                      ("Prova idraulica+33% vento", hy, wh["M"])):
        W = bm.weight_above()
        cases.append((nm, W[0], M[0], np.interp(0, bm.z, W), np.interp(0, bm.z, M), 60 if "Prova" in nm else 340))
    R["skirt"], R["base"] = skirt_base(cases)
    Mg = np.maximum(wo["M"], se["M"])
    R["junc"] = cone_junction(op, Mg)
    R["rein"] = reinforcement()
    flange_rating()
    R["Pt"], R["hyd"] = hydrotest()
    R["lift"] = lifting(er)
    R["tb"] = tray_beams()
    R["checks"] = list(CHECKS)
    return R


if __name__ == "__main__":
    R = run()
    print("masse t", {k: round(v / 1e3, 1) for k, v in R["mass"].items()}, "periodi", {k: round(v, 2) for k, v in R["period"].items()})
    print("vento cscd %.2f V=%.0f kN M=%.0f kNm freccia %.0f mm" % (R["wind"]["cscd"], R["wind"]["V"][0] / 1e3, R["wind"]["M"][0] / 1e6, R["wind"]["defl"][-1]))
    print("sisma V=%.0f kN M=%.0f kNm massa %.2f Sd %.3f" % (R["seis"]["V"][0] / 1e3, R["seis"]["M"][0] / 1e6, R["seis"]["mass"], R["seis"]["Sd1"]))
    v = R["vort"]
    print("vortici", {k: (round(float(x), 2)) for k, x in v.items() if k not in ("M", "V")}, "M=%.0f kNm" % (v["M"][0] / 1e6))
    print("Pt", R["Pt"], R["junc"], R["lift"], R["tb"])
    print("vortici fond.", R["vort_f"]["y"], R["vort_f"]["M"][0] / 1e6)
    print("fondazione", R["found"])
    ok = sum(c["ok"] for c in R["checks"])
    print(f"verifiche {ok}/{len(R['checks'])}")
    for c in R["checks"]:
        if not c["ok"]:
            print("KO", c["group"], "|", c["text"], f"{c['val']:.2f} {c['mode']} {c['lim']:.2f} {c['unit']}")
    g = {}
    for c in R["checks"]:
        if c["util"] > g.get(c["group"], (0,))[0]:
            g[c["group"]] = (c["util"], c["text"], c["val"], c["lim"])
    for k, x in g.items():
        print(f"  {k:52s} max {x[0]:.2f}  {x[1]}  {x[2]:.1f}/{x[3]:.1f}")
    raise SystemExit(0 if ok == len(R["checks"]) else 1)
