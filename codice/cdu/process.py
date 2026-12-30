"""Bilancio di materia/energia per zone (metodo Watkins semplificato) e idraulica dei piatti.

Unita' SI: kg/h, degC, bar(a), kJ/kg, m. Le entalpie degli idrocarburi seguono le
correlazioni NBS Misc. Publ. 97 (liquido), Kistiakowsky (latente al punto di ebollizione)
e Bahlke-Kay (cp vapore); il flooding segue Fair nella forma di
Lygeros & Magoulas; il resto segue Kister, "Distillation Design".
"""
from __future__ import annotations
import math
from dataclasses import dataclass

R = 8.314462  # kJ/kmol/K
BBL = 0.158987295


@dataclass(frozen=True)
class Cut:
    name: str
    tag: str
    vol: float      # frazione volumetrica sul greggio
    sg: float       # 15/15 degC
    mw: float
    t_draw: float   # degC
    steam: float    # kg vapore / m3 prodotto (stripper laterale)
    tb: float       # punto di ebollizione medio, degC


CAPACITY_BPSD = 50_000
SG_CRUDE = 0.858          # 33.4 API, tipo Arabian Light
CUTS = [
    Cut("Nafta totale + GPL (testa)", "OVHD", 0.24, 0.715, 95, 128, 0, 100),
    Cut("Kerosene", "KERO", 0.13, 0.795, 160, 188, 12, 200),
    Cut("Gasolio leggero (LGO)", "LGO", 0.14, 0.840, 222, 262, 15, 272),
    Cut("Gasolio pesante (HGO)", "HGO", 0.07, 0.872, 300, 330, 15, 335),
]
VOL_AR = 1 - sum(c.vol for c in CUTS)
SG_AR = (SG_CRUDE - sum(c.vol * c.sg for c in CUTS)) / VOL_AR
MW_AR = 520
OF = Cut("Overflash", "OF", 0.03, 0.900, 380, 350, 0, 385)
OVERFLASH = OF.vol          # vol sul greggio
T_FZ, T_BTM, T_REFLUX = 356.0, 346.0, 45.0
P_TOP, P_FZ, P_BTM = 2.05, 2.45, 2.50   # bar(a)
STEAM_BTM = 28.0          # kg/m3 residuo
T_STEAM = 350.0
PA_SPLIT = {"KERO": 0.27, "LGO": 0.27, "HGO": 0.22}   # quota del calore totale da asportare
PA_DT = {"KERO": 75.0, "LGO": 85.0, "HGO": 85.0}      # raffreddamento circuito, K


def h_liq(t, sg):
    return (1.685 * t + 0.0017 * t * t) / math.sqrt(sg)


def _int_cpv(t1, t2, sg):
    """Integrale del cp vapore, cp = 4.187 (4-SG)(1.8 t + 702)/6450."""
    k = 4.187 * (4 - sg) / 6450
    return k * (0.9 * (t2 ** 2 - t1 ** 2) + 702 * (t2 - t1))


def h_vap(t, c):
    tbk = c.tb + 273.15
    lam = (36.61 + 8.314 * math.log(tbk)) * tbk / c.mw
    return h_liq(c.tb, c.sg) + lam + _int_cpv(c.tb, t, c.sg)


def latent(t, c):
    return h_vap(t, c) - h_liq(t, c.sg)


def h_steam(t):
    return 2501.0 + 1.93 * t


def rho_liq(t, sg):
    """Densita' liquido a temperatura, dilatazione tipo API semplificata."""
    alpha = 0.00098 - 0.00055 * (sg - 0.70) / 0.25 * 0.6
    return sg * 999.0 * math.exp(-alpha * (t - 15) * (1 + 0.8 * alpha * (t - 15)))


def sigma(t, sg):
    """Tensione superficiale mN/m, stima lineare per tagli petroliferi."""
    return max(5.0, 28.0 * (sg / 0.85) - 0.065 * (t - 15))


def balance():
    q = CAPACITY_BPSD * BBL / 24            # m3/h standard
    m = {c.tag: q * c.vol * c.sg * 999 for c in CUTS}
    m["AR"] = q * VOL_AR * SG_AR * 999
    feed = sum(m.values())
    of = q * OVERFLASH * 0.90 * 999
    st_b = q * VOL_AR * STEAM_BTM
    st = {c.tag: q * c.vol * c.steam for c in CUTS}
    # --- calore entrante
    h_feed = sum(m[c.tag] * h_vap(T_FZ, c) for c in CUTS) + of * h_vap(T_FZ, OF) \
        + (m["AR"] - of) * h_liq(T_FZ, SG_AR)
    h_in = h_feed + st_b * h_steam(T_STEAM)
    h_side = sum(st[c.tag] * h_steam(T_STEAM) for c in CUTS)
    # --- calore uscente con riflusso nullo
    top = CUTS[0]
    h_out = m["AR"] * h_liq(T_BTM, SG_AR) + sum(m[c.tag] * h_liq(c.t_draw, c.sg) for c in CUTS[1:]) \
        + m["OVHD"] * h_vap(top.t_draw, top) + (st_b + sum(st.values())) * h_steam(top.t_draw)
    q_rem = h_in + h_side - h_out           # kJ/h da asportare (PA + riflusso)
    pa_q = {k: v * q_rem for k, v in PA_SPLIT.items()}
    q_ref = q_rem - sum(pa_q.values())
    reflux = q_ref / (h_vap(top.t_draw, top) - h_liq(T_REFLUX, top.sg))
    pa_m = {}
    for c in CUTS[1:]:
        dh = h_liq(c.t_draw, c.sg) - h_liq(c.t_draw - PA_DT[c.tag], c.sg)
        pa_m[c.tag] = pa_q[c.tag] / dh
    return dict(q=q, m=m, feed=feed, overflash=of, steam_btm=st_b, steam=st, h_in=h_in,
                q_rem=q_rem, pa_q=pa_q, pa_m=pa_m, reflux=reflux, q_ref=q_ref)


def vapour_state(streams, steam, t, p):
    """streams: [(kg/h, MW)], ritorna (kg/h, m3/s, kg/m3)."""
    n = sum(m / mw for m, mw in streams) + steam / 18.015
    mt = sum(m for m, _ in streams) + steam
    vol = n * R * 0.97 * (t + 273.15) / (p * 100) / 3600
    return mt, vol, mt / 3600 / vol


def section_loads(b):
    """Portate di vapore/liquido nelle sezioni caratteristiche, dall'alto in basso."""
    m, st = b["m"], b["steam"]
    out = []
    top = CUTS[0]
    w_all = b["steam_btm"] + sum(st.values())
    v = vapour_state([(m["OVHD"] + b["reflux"], top.mw)], w_all, top.t_draw, P_TOP)
    out.append(("A - rettifica nafta/kero", top.t_draw, P_TOP, b["reflux"], top.sg, v))
    # piani sotto ciascun prelievo laterale
    names = {"KERO": "PA1", "LGO": "PA2", "HGO": "PA3"}
    below = {"KERO": "B - rettifica kero/LGO", "LGO": "C - rettifica LGO/HGO", "HGO": "D - lavaggio"}
    for i, c in enumerate(CUTS[1:], start=1):
        t = c.t_draw + 8
        p = P_TOP + (P_FZ - P_TOP) * (t - 128) / (T_FZ - 128)
        above = CUTS[:i]                    # prodotti che salgono oltre il prelievo
        # inviluppo dal fondo fino appena sotto il prelievo c
        hin = b["h_in"] + sum(st[k.tag] * h_steam(T_STEAM) for k in CUTS[i + 1:])
        hout = m["AR"] * h_liq(T_BTM, SG_AR) + sum(m[k.tag] * h_liq(k.t_draw, k.sg) for k in CUTS[i + 1:])
        hout += sum(b["pa_q"][k.tag] for k in CUTS[i + 1:])
        up = above + [c]
        w = b["steam_btm"] + sum(st[k.tag] for k in CUTS[i + 1:])
        hout += sum(m[k.tag] * h_vap(t, k) for k in up) + w * h_steam(t)
        L = max((hin - hout) / latent(t, c), b["overflash"] if c.tag == "HGO" else 0)
        vs = vapour_state([(m[k.tag], k.mw) for k in up] + [(L, c.mw)], w, t, p)
        # zona pumparound sopra il prelievo: vapore ~ quello sotto il prelievo, liquido = L + PA + prodotto
        lpa = L + b["pa_m"][c.tag] + m[c.tag]
        out.append((f"{names[c.tag]} - pumparound {c.tag}", c.t_draw, p, lpa, c.sg, vs))
        out.append((below[c.tag], t, p, L, c.sg, vs))
    s = vapour_state([(0.06 * m["AR"], 330)], b["steam_btm"], T_BTM + 4, P_BTM)
    out.append(("E - stripping fondo", T_BTM + 4, P_BTM, m["AR"], SG_AR, s))
    return out


# ------------------------------------------------------------------ idraulica piatti
def chord(D, w):
    """Lunghezza corda e area segmento per larghezza w di un downcomer laterale."""
    r = D / 2
    l = 2 * math.sqrt(r * r - (r - w) ** 2)
    a = r * r * math.acos((r - w) / r) - (r - w) * math.sqrt(2 * r * w - w * w)
    return l, a


def tray_rating(load, D, ts, geo, foam=0.9):
    """geo: passes, w_side, w_center (m), hw, hcl (m), hole area fraction dell'area attiva."""
    name, t, p, L, sg, (vm, vs, rv) = load
    rl = rho_liq(t, sg)
    ql = L / 3600 / rl
    at = math.pi * D * D / 4
    l_side, a_side = chord(D, geo["w_side"])
    if geo["passes"] == 2:
        wc = geo["w_center"]
        l_c = 2 * math.sqrt((D / 2) ** 2 - (wc / 2) ** 2)
        a_c = 2 * (D / 2) ** 2 * math.asin(wc / D) + wc / 2 * l_c
        adc = min(2 * a_side, a_c)
        a_act = at - 2 * a_side - a_c
        lw = min(2 * l_side, 2 * l_c)
    else:
        adc, a_act, lw = a_side, at - 2 * a_side, l_side
    an = at - adc
    flv = L / vm * math.sqrt(rv / rl)
    csb = 0.0105 + 8.127e-4 * (ts * 1000) ** 0.755 * math.exp(-1.463 * flv ** 0.842)
    unf = foam * csb * (sigma(t, sg) / 20) ** 0.2 * math.sqrt((rl - rv) / rv)
    flood = vs / an / unf
    ah = geo["fh"] * a_act
    uh = vs / ah
    hd = 0.27 * uh ** 2 * rv / rl               # valvole tipo V-1 tutte aperte
    qw = ql * 3600 / lw                         # m3/h per m di stramazzo
    how = 0.664 * (ql / lw) ** (2 / 3)
    hl = 0.6 * (geo["hw"] + how)                # liquido chiaro sul piatto
    ht = hd + hl
    dp = ht * rl * 9.81 / 100                   # mbar
    uda = ql / (lw * geo["hcl"])
    hda = 0.165 * uda ** 2
    backup = ht + geo["hw"] + how + hda         # liquido chiaro nel downcomer
    udc = ql / adc
    return dict(name=name, T=t, p=p, L=L, V=vm, Vs=vs, rv=rv, rl=rl, ql=ql * 3600, flv=flv, flood=flood,
                uh=uh, fh=uh * math.sqrt(rv), qw=qw, how=how * 1000, dp=dp,
                backup=backup / 0.6 / (ts + geo["hw"]), udc=udc, tres=backup * adc / ql,
                a_act=a_act, adc=adc, ah=ah)


if __name__ == "__main__":
    b = balance()
    print({k: (round(v) if not isinstance(v, dict) else {a: round(x) for a, x in v.items()}) for k, v in b.items()})
    print("Q removed MW", b["q_rem"] / 3.6e6, {k: round(v / 3.6e6, 1) for k, v in b["pa_q"].items()}, b["q_ref"] / 3.6e6)
    g2 = dict(passes=2, w_side=0.55, w_center=0.40, hw=0.05, hcl=0.045, fh=0.13)
    for ld in section_loads(b):
        for D in ((2.6, 3.0) if ld[0].startswith("E") else (4.4, 4.6, 4.8)):
            r = tray_rating(ld, D, 0.61, g2)
            print(f"{ld[0]:28s} D={D} T={r['T']:.0f} L={r['L']/1e3:6.0f} V={r['V']/1e3:6.0f} t/h Vs={r['Vs']:5.1f} rv={r['rv']:.2f} rl={r['rl']:.0f} ql={r['ql']:5.0f} "
                  f"flood={r['flood']:.2f} uh={r['uh']:.1f} F={r['fh']:.1f} qw={r['qw']:.0f} dp={r['dp']:.1f} bk={r['backup']:.2f} udc={r['udc']:.3f}")
