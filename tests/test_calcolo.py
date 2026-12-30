"""Bilancio, verifiche meccaniche e coerenza geometrica (veloci, senza CAD)."""
import math
import pytest
from cdu import design as d, mechanical as me, process as pr, trays as tr


@pytest.fixture(scope="module")
def R():
    return me.run()


def test_bilancio_chiuso():
    b = pr.balance()
    assert b["feed"] == pytest.approx(b["q"] * pr.SG_CRUDE * 999, rel=1e-6)
    assert sum(b["pa_q"].values()) + b["q_ref"] == pytest.approx(b["q_rem"], rel=1e-9)


def test_tutte_le_verifiche(R):
    assert len(R["checks"]) == 380
    assert [c["text"] for c in R["checks"] if not c["ok"]] == []


def test_virola_a_mano(R):
    """UG-27 rifatta a mano per V1: P 3,5 bar + battente 2,5 m, S a 400 gradi C."""
    P = 0.35 + 2.5 * 900 * 9.81e-6
    q = R["cyl"][0]
    assert q["treq"] == pytest.approx(P * 2100 / (q["S"] - 0.6 * P), rel=1e-3)


def test_acqua_di_prova(R):
    """Massa d'acqua = volume geometrico del recipiente (cilindri + cono + fondi 2:1), entro 1 %."""
    v = math.pi / 4 * (4.2 ** 2 * 8.2 + 4.8 ** 2 * (d.Z_TOP_TL - d.Z_CONE_TOP) / 1e3) + math.pi * 0.52 / 12 * (4.2 ** 2 + 4.2 * 4.8 + 4.8 ** 2) + math.pi / 24 * (4.2 ** 3 + 4.8 ** 3)
    acqua = (R["mass"]["prova idraulica"] - R["mass"]["vuoto"]) / 1e3
    assert acqua == pytest.approx(v, rel=0.01)


def test_equilibrio_vento(R):
    """Il momento alla base coincide con l'integrale del taglio."""
    z, V, M = R["z"], R["wind"]["V"], R["wind"]["M"]
    assert M[0] == pytest.approx(sum(V[i + 1] * (z[i + 1] - z[i]) for i in range(len(z) - 1)), rel=1e-6)


def test_saldature_libere():
    for c in d.COURSES:
        for n in d.NOZZLES:
            if n.kind == "radial" and (n.z > d.Z_CONE_BOT) == (c.ID == d.ID_TOP):
                r = (n.pad[0] if n.pad else n.od) / 2
                assert not (n.z - r < c.z0 < n.z + r) and not (n.z - r < c.z1 < n.z + r), (c.no, n.tag)
                if c.z0 < n.z < c.z1:
                    for s in c.seam_az:
                        a = abs((n.az - s + 180) % 360 - 180)
                        assert math.radians(a) * c.ID / 2 > r + 50, (c.no, n.tag)


def test_virole_continue():
    for a, b in zip(d.COURSES, d.COURSES[1:]):
        assert a.z1 == b.z0 or (a.z1 == d.Z_CONE_BOT and b.z0 == d.Z_CONE_TOP)
        assert abs((a.seam_az[0] - b.seam_az[0] + 90) % 180 - 90) >= 20


def test_placcatura_per_virole_intere():
    for z in (d.Z_410, d.Z_MONEL):
        assert z in [c.z0 for c in d.COURSES]
    assert d.zone_at(d.NZ["N4"].z).clad and d.zone_at(d.TZ[1]).clad.startswith("SB-127")


@pytest.mark.parametrize("D,p", [(d.ID_TOP, "A"), (d.ID_TOP, "R"), (d.ID_BOT, "E")])
def test_pannelli(D, p):
    g = tr.dims(D)
    for q in tr.panels(D, p):
        ys = [a[1] for a in q["pts"]]
        assert max(ys) - min(ys) < 577                              # passa da un passo d'uomo 24"
        for x, y in q["holes"]:
            assert g["xi"] + 40 < x < g["xo"] - 40 and math.hypot(x, y) < g["Rb"] - tr.RING_W
            assert min(ys) + 25 < y < max(ys) - 20
        if q["fl"]:                                                 # ala libera da travi e anello
            assert q["fl"][0] >= g["xi"] + 40 and math.hypot(q["fl"][1], q["pts"][0][1]) < g["Rb"] - tr.RING_W
