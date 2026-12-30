"""Geometria di progetto di C-101: UNICA fonte di dati per calcoli, modello 3D e disegni.

Quote in mm. z = 0 alla linea di tangenza inferiore (TL inf.); azimut antiorario visto
dall'alto, 0 gradi = +X, 90 = +Y (Nord di impianto = 90).
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field

TAG = "C-101"
TITLE = "Colonna di distillazione atmosferica greggio"
REV = "0"

# ------------------------------------------------------------------ dati di progetto
P_DES = 0.35            # MPa(g), interna in testa
P_OP_TOP = 0.105        # MPa(g)
P_EXT = 0.1013          # MPa, vuoto pieno (steam-out)
T_EXT = 150.0           # degC per vuoto
CA = 3.0                # mm, sovraspessore corrosione zone non placcate
E_JOINT = 1.0           # RT totale (UW-11a) giunti A e B
CLAD = 3.0              # mm
MDMT = -10.0
INSUL = 100.0           # mm lana minerale + lamierino
RHO_STEEL = 7850.0

# ------------------------------------------------------------------ involucro
ID_TOP = 4800.0         # diametro interno metallo base
ID_BOT = 4200.0
CONE_ALPHA = 30.0
Z_CONE_BOT = 8200.0
CONE_H = math.ceil((ID_TOP - ID_BOT) / 2 / math.tan(math.radians(CONE_ALPHA)) / 5) * 5.0
Z_CONE_TOP = Z_CONE_BOT + CONE_H
SKIRT_H = 6500.0        # da TL inf. a filo inferiore piastra di base
SKIRT_ID_BASE = 5000.0
SKIRT_ID_TOP = 4202.0
SF_HEAD = 50.0          # colletto cilindrico fondi


@dataclass
class Tray:
    n: int
    z: float            # filo superiore piatto
    kind: str           # "C" = discendente centrale (dispari), "S" = discendenti laterali (pari)
    D: float            # ID involucro
    section: str


GEO_TOP = dict(passes=2, w_side=0.55, w_center=0.40, hw=0.050, hcl=0.045)
GEO_BOT = dict(passes=2, w_side=0.36, w_center=0.34, hw=0.050, hcl=0.045)
TS = 610.0
DRAWS = {15: "KERO", 25: "LGO", 35: "HGO"}
PA_RET = {13: "KERO", 23: "LGO", 33: "HGO"}     # piatto alimentato dal ritorno PA


def _section(n):
    for lo, hi, s in ((1, 12, "A"), (13, 15, "PA1"), (16, 22, "B"), (23, 25, "PA2"), (26, 32, "C"),
                      (33, 35, "PA3"), (36, 39, "D"), (40, 45, "E")):
        if lo <= n <= hi:
            return s


def build_trays():
    t = {}
    z = 3950.0
    for n in range(45, 39, -1):
        t[n] = z
        z += TS
    z = 12100.0
    for n in range(39, 0, -1):
        t[n] = z
        # distanza verso il piatto superiore (n-1)
        up = n - 1
        z += 1000.0 if up in DRAWS else 900.0 if n in PA_RET or n == 7 else TS
    return [Tray(n, t[n], "C" if n % 2 else "S", ID_BOT if n >= 40 else ID_TOP, _section(n)) for n in range(1, 46)]


TRAYS = build_trays()
TZ = {t.n: t.z for t in TRAYS}
Z_TOP_TL = TZ[1] + 1550.0


# ------------------------------------------------------------------ materiali per zona
@dataclass(frozen=True)
class Zone:
    name: str
    z0: float
    z1: float
    t_des: float
    ca: float
    clad: str           # "" se non placcato


# i confini di zona coincidono con saldature circonferenziali: ZONES e' costruito dopo COURSES (vedi _zones)
Z_MONEL_REQ = TZ[5] - 300.0        # quota sotto la quale il Monel non e' piu' richiesto dal processo
Z_410_REQ = TZ[16] - 250.0 + TS    # il 410S deve arrivare almeno fin qui (sopra il prelievo kero)


def zone_at(z):
    for zn in ZONES:
        if zn.z0 <= z < zn.z1:
            return zn
    raise ValueError(z)


# ------------------------------------------------------------------ bocchelli
PIPE_OD = {1.5: 48.3, 2: 60.3, 3: 88.9, 4: 114.3, 6: 168.3, 8: 219.1, 10: 273.0, 12: 323.8, 16: 406.4,
           20: 508.0, 24: 609.6, 30: 762.0}


@dataclass
class Nozzle:
    tag: str
    service: str
    nps: float
    cls: int
    z: float            # quota asse (radiali) o NaN per assiali
    az: float
    thk: float          # spessore collo
    pad: tuple | None = None    # (diametro esterno, spessore) piastra di rinforzo
    proj: float = 250.0         # sporgenza faccia flangia dal filo esterno mantello
    kind: str = "radial"        # radial | top | bottom
    qty_note: str = ""
    od: float = field(init=False)

    def __post_init__(self):
        self.od = PIPE_OD[self.nps]


def _nozzles():
    N = []
    a = N.append
    a(Nozzle("N1", "Vapori di testa a condensatore", 30, 150, Z_TOP_TL, 0, 16, (1160, 16), 350, "top"))
    a(Nozzle("N2", "Riflusso freddo", 6, 150, TZ[1] + 450, 90, 10.97, (330, 14)))
    a(Nozzle("N3", "Ritorno pumparound kero", 8, 150, TZ[13] + 450, 90, 12.70, (420, 14)))
    a(Nozzle("N4", "Prelievo kero + PA kero", 12, 150, TZ[15] - 420, 90, 12.70, (600, 16)))
    a(Nozzle("N5", "Ritorno vapori stripper kero", 6, 150, TZ[15] + 330, 45, 10.97, (330, 14)))
    a(Nozzle("N6", "Ritorno pumparound LGO", 8, 300, TZ[23] + 450, 90, 12.70, (420, 16)))
    a(Nozzle("N7", "Prelievo LGO + PA LGO", 12, 300, TZ[25] - 420, 90, 12.70, (600, 16)))
    a(Nozzle("N8", "Ritorno vapori stripper LGO", 6, 300, TZ[25] + 330, 45, 10.97, (330, 14)))
    a(Nozzle("N9", "Ritorno pumparound HGO", 8, 300, TZ[33] + 450, 90, 12.70, (420, 16)))
    a(Nozzle("N10", "Prelievo HGO + PA HGO", 10, 300, TZ[35] - 420, 90, 12.70, (520, 16)))
    a(Nozzle("N11", "Ritorno vapori stripper HGO", 6, 300, TZ[35] + 330, 45, 10.97, (330, 14)))
    a(Nozzle("N12", "Alimentazione greggio (transfer line)", 30, 300, 10300, 180, 22, (1320, 20), 400))
    a(Nozzle("N13", "Vapore di stripping", 8, 300, 3150, 90, 12.70, (420, 18)))
    a(Nozzle("N14", "Residuo atmosferico", 12, 300, 0, 0, 14.27, None, 0, "bottom"))
    a(Nozzle("N15", "Sfiato / steam-out", 4, 150, Z_TOP_TL, 15, 8.56, None, 250, "top"))
    # passi d'uomo 24"
    for tag, z, cls in (("M1", TZ[1] + 900, 150), ("M2", TZ[7] + 460, 150), ("M3", TZ[13] + 460, 150),
                        ("M4", TZ[23] + 460, 300), ("M5", TZ[33] + 460, 300), ("M6", 10300, 300),
                        ("M7", 7585, 300), ("M8", 3000, 300)):
        a(Nozzle(tag, "Passo d'uomo con coperchio e gruetta", 24, cls, z, 270, 16, (1060, 20) if cls == 300 else (1000, 16), 300))
    # strumenti
    for tag, srv, z, az in (("L1A", "Livello fondo (LT) alto", 2550, 20), ("L1B", "Livello fondo (LT) basso", 450, 20),
                            ("L2A", "Livello fondo (LG) alto", 2550, 340), ("L2B", "Livello fondo (LG) basso", 450, 340),
                            ("P1", "Pressione testa", TZ[1] + 1000, 45), ("P2", "Pressione zona flash", 11400, 135),
                            ("P3", "Pressione fondo", 3300, 135),
                            ("T1", "Temperatura vapori testa", TZ[1] + 1000, 135), ("T2", "Temperatura prelievo kero", TZ[15] - 300, 120),
                            ("T3", "Temperatura prelievo LGO", TZ[25] - 300, 120), ("T4", "Temperatura prelievo HGO", TZ[35] - 300, 120),
                            ("T5", "Temperatura zona flash", 11400, 45), ("T6", "Temperatura fondo", 1300, 135)):
        a(Nozzle(tag, srv, 2, 300 if z < TZ[16] else 150, z, az, 8.74, None, 200))
    return N


NOZZLES = _nozzles()
NZ = {n.tag: n for n in NOZZLES}

# ------------------------------------------------------------------ spessori scelti (mm, metallo base)
T_BOT_SHELL = 34.0
T_CONE = 34.0
T_LOWER = 26.0          # cilindro grande, parte inferiore
T_UPPER = 16.0
Z_T_CHANGE = TZ[26]     # cambio spessore indicativo: si porta alla saldatura piu' vicina
T_HEAD_TOP = 18.0       # nominale, minimo dopo formatura 16
T_HEAD_TOP_MIN = 16.0
T_HEAD_BOT = 36.0
T_HEAD_BOT_MIN = 34.0
T_SKIRT = 34.0


@dataclass
class Course:
    no: str
    z0: float
    z1: float
    ID: float
    t: float
    seam_az: tuple       # azimut saldature longitudinali


def _forbidden(ID):
    """Intervalli di quota in cui non puo' cadere una saldatura circonferenziale."""
    out = []
    for t in TRAYS:
        if t.D == ID:
            out.append((t.z - 60, t.z + 35))            # anello di supporto
    for n in NOZZLES:
        if n.kind != "radial":
            continue
        r = (n.pad[0] if n.pad else n.od) / 2 + 50
        lo_big = n.z > Z_CONE_BOT
        if (ID == ID_TOP) == lo_big:
            out.append((n.z - r, n.z + r))
    return out


def _seams(z0, z1, ID, wmin=1450, wmax=3000):
    """Posizioni saldature: programmazione dinamica, minimo numero di virole."""
    bad = _forbidden(ID)
    ok = lambda z: all(not (a < z < b) for a, b in bad)
    grid = [z0] + [z for z in range(int(z0) + 5, int(z1), 5) if ok(z)] + [z1]
    best = {z0: (0, None)}
    for i, z in enumerate(grid[1:], 1):
        cand = None
        for y in grid[:i]:
            if y in best and wmin <= z - y <= wmax:
                c = best[y][0] + 1 + ((z - y - 2600) / 3000) ** 2 * 0.2
                if cand is None or c < cand[0]:
                    cand = (c, y)
        if cand:
            best[z] = cand
    path, z = [z1], z1
    while best[z][1] is not None:
        z = best[z][1]
        path.append(z)
    return path[::-1]


def _seam_az(z0, z1, ID, prev):
    """Due saldature longitudinali opposte, sfalsate dalla virola inferiore e lontane dai bocchelli."""
    R = ID / 2
    best = None
    for az in range(0, 180, 5):
        d = 1e9
        for n in NOZZLES:
            if n.kind != "radial":
                continue
            r = (n.pad[0] if n.pad else n.od) / 2
            if n.z + r < z0 or n.z - r > z1:
                continue
            for s in (az, az + 180):
                da = abs((n.az - s + 180) % 360 - 180)
                d = min(d, math.radians(da) * R - r)
        # le saldature non devono finire dietro i discendenti laterali (0 / 180)
        off = min(abs((az - x + 90) % 180 - 90) for x in (0,))
        d = min(d, 600 if off >= 45 else 0)
        st = 999 if prev is None else abs((az - prev + 90) % 180 - 90)
        if st < 20:
            continue
        if best is None or d > best[0]:
            best = (d, az)
    return best[1]


def build_courses():
    out, prev, k = [], None, 1
    for z0, z1, ID in ((SF_HEAD, Z_CONE_BOT, ID_BOT), (Z_CONE_TOP, Z_TOP_TL - SF_HEAD, ID_TOP)):
        s = _seams(z0, z1, ID)
        for a, b in zip(s, s[1:]):
            t = T_BOT_SHELL if ID == ID_BOT else (T_LOWER if (a + b) / 2 < Z_T_CHANGE else T_UPPER)
            az = _seam_az(a, b, ID, prev)
            prev = az
            out.append(Course(f"V{k}", a, b, ID, t, (az, az + 180)))
            k += 1
    return out


COURSES = build_courses()


def _zones():
    """Placcatura per virole intere: una lamiera ha un solo tipo di placcatura."""
    up = [c for c in COURSES if c.ID == ID_TOP]
    z410 = min(c.z1 for c in up if c.z1 >= Z_410_REQ)
    zmon = max(c.z0 for c in up if c.z0 <= Z_MONEL_REQ)
    return [
        Zone("Fondo e stripping", -2000.0, Z_CONE_BOT, 400.0, 0.0, "SA-240 410S"),
        Zone("Flash e lavaggio", Z_CONE_BOT, TZ[35], 400.0, 0.0, "SA-240 410S"),
        Zone("Rettifica LGO/HGO", TZ[35], z410, 360.0, 0.0, "SA-240 410S"),
        Zone("Rettifica kero", z410, zmon, 250.0, CA, ""),
        Zone("Testa", zmon, 1e5, 250.0, 0.0, "SB-127 N04400"),
    ]


ZONES = _zones()
Z_410, Z_MONEL = ZONES[2].z1, ZONES[3].z1
N_TRAY_MONEL = max(t.n for t in TRAYS if t.z >= Z_MONEL)      # piatti 1..n in Monel


def shell_at(z):
    """(ID, spessore base) alla quota z."""
    if z < Z_CONE_BOT:
        return ID_BOT, T_BOT_SHELL
    if z < Z_CONE_TOP:
        return ID_BOT + (ID_TOP - ID_BOT) * (z - Z_CONE_BOT) / CONE_H, T_CONE
    for c in COURSES:
        if c.ID == ID_TOP and c.z0 <= z <= c.z1:
            return ID_TOP, c.t
    return (ID_TOP, COURSES[-1].t) if z > Z_CONE_TOP + 1 else (ID_TOP, COURSES[0].t)


# ------------------------------------------------------------------ anelli di irrigidimento esterni (vuoto)
STIFF_W, STIFF_T = 200.0, 20.0


def _stiffeners():
    seams = [c.z0 for c in COURSES] + [COURSES[-1].z1]
    out = []
    lines = ((Z_CONE_TOP, Z_TOP_TL + ID_TOP / 4 / 3, 3100.0),)
    for z0, z1, lmax in lines:
        n = math.ceil((z1 - z0) / lmax)
        z = z0
        while z1 - z > lmax:
            tgt = z + lmax
            while tgt > z + 1000:
                clash = any(abs(tgt - s) < 100 for s in seams) or any(
                    abs(tgt - n_.z) < (n_.pad[0] if n_.pad else n_.od) / 2 + 60 for n_ in NOZZLES if n_.kind == "radial") or any(
                    -1040 < tgt - p.z < -700 or -220 < tgt - p.z < 40 for p in PLATFORMS)       # attacchi mensole
                if not clash:
                    break
                tgt -= 10
            out.append(tgt)
            z = tgt
    return out



# ------------------------------------------------------------------ mantello di supporto e ancoraggio
N_BOLTS = 28
BOLT_D = 56.0            # M56
BOLT_AS = 2030.0         # mm2, area resistente
BCD = 5280.0
BASE_OD = 5500.0
BASE_ID = 4800.0
T_BASE = 55.0
T_COMP = 40.0            # anello superiore di compressione
CHAIR_H = 350.0
GUSSET_T = 20.0
GUSSET_GAP = 120.0       # luce fra i due fazzoletti di un tirafondo

# ------------------------------------------------------------------ piattaforme e scale
PLAT_W = 1100.0


def skirt_id(z):
    """Diametro interno del mantello di supporto tronco-conico alla quota z (<0)."""
    return SKIRT_ID_TOP + (SKIRT_ID_BASE - SKIRT_ID_TOP) * (-z) / SKIRT_H


@dataclass
class Platform:
    no: str
    z: float            # filo superiore grigliato
    a0: float
    a1: float           # settore da a0 a a1 (antiorario)
    R0: float
    R1: float


def _platforms():
    out = []
    gap = STIFF_W + 40
    levels = [("P0", -2300), ("P1", NZ["M8"].z - 1000), ("P2", NZ["M7"].z - 900), ("P3", NZ["M6"].z - 1050), ("P4", 12400),
              ("P5", NZ["M5"].z - 1000), ("P6", (NZ["M5"].z + NZ["M4"].z) / 2 - 1000), ("P7", NZ["M4"].z - 1000),
              ("P8", (NZ["M4"].z + NZ["M3"].z) / 2 - 1000), ("P9", NZ["M3"].z - 1000), ("P10", NZ["M2"].z - 1000),
              ("P11", NZ["M1"].z - 1000)]
    for no, z in levels:
        ID, t = shell_at(z) if z > 0 else (skirt_id(z), T_SKIRT)
        r0 = ID / 2 + t + gap
        full = no in ("P3",)
        rest = no in ("P0", "P4", "P6", "P8")
        a0, a1 = (225, 315) if rest else (200, 480)
        out.append(Platform(no, round(z / 10) * 10.0, a0, a1, r0, r0 + PLAT_W))
    out.append(Platform("P12", Z_TOP_TL + 1330.0, 0, 360, 750.0, out[-1].R1))
    return out


PLATFORMS = _platforms()
STIFFENERS = _stiffeners()
Z_GRADE = -SKIRT_H

if __name__ == "__main__":
    print("TL-TL", Z_TOP_TL, "cone", Z_CONE_BOT, Z_CONE_TOP)
    for t in TRAYS:
        print(t.n, t.z, t.kind, t.section, end=" | ")
    print()
    for c in COURSES:
        print(c.no, c.z0, c.z1, c.z1 - c.z0, c.ID, c.t, c.seam_az)
    print("stiff", STIFFENERS)
    pz = Z_GRADE
    for p in PLATFORMS:
        print(p.no, p.z, "dislivello", p.z - pz)
        pz = p.z
