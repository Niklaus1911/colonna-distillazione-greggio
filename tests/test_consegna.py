"""Controllo dei file consegnati: si rileggono da disco e si confrontano col modello."""
import glob
import math
import os
import re
import zipfile
import ezdxf
import pytest
from cdu import cutting as cu, design as d

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")


def inside(x, y, P):
    r = False
    for (x1, y1), (x2, y2) in zip(P, P[1:] + P[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            r = not r
    return r


def dist(x, y, P):
    m = 1e9
    for (x1, y1), (x2, y2) in zip(P, P[1:] + P[:1]):
        L = (x2 - x1) ** 2 + (y2 - y1) ** 2
        t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L)) if L else 0
        m = min(m, math.hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1)))
    return m


@pytest.fixture(scope="module")
def parts():
    return cu.parts()


def test_dxf_taglio(parts):
    assert len(glob.glob(f"{OUT}/dxf_taglio/*.dxf")) == len(parts) == len({p.code for p in parts})
    for p in parts:
        doc = ezdxf.readfile(f"{OUT}/dxf_taglio/C-101_{p.code}_sp{p.t:g}_pz{p.qty}.dxf")
        assert doc.header["$INSUNITS"] == 4
        cut = [e for e in doc.modelspace() if e.dxf.layer == "TAGLIO"]
        pl = [e for e in cut if e.dxftype() == "LWPOLYLINE"]
        assert all(e.closed for e in pl)
        a = [abs(cu.area([tuple(v) for v in e.get_points("xyb")])) for e in pl]
        A = 2 * max(a) - sum(a) - sum(math.pi * e.dxf.radius ** 2 for e in cut if e.dxftype() == "CIRCLE")
        assert A == pytest.approx(p.area, rel=1e-6), p.code


def test_fori_nel_contorno(parts):
    for p in parts:
        P = cu.flat(p.outline)
        for x, y, D in p.holes:
            assert inside(x, y, P) and dist(x, y, P) > D / 2 + 5, (p.code, x, y)
        for i, a in enumerate(p.holes):
            assert all(math.hypot(a[0] - b[0], a[1] - b[1]) > (a[2] + b[2]) / 2 + 5 for b in p.holes[i + 1:]), p.code


def test_masse_taglio_contro_cad(parts):
    """Le sagome piane pesano quanto i solidi 3D corrispondenti."""
    from cdu.bom import volumes
    cad = {n: v * 7.85e-6 for s in ("supporto", "involucro") for n, v in volumes(s)[1]}
    m = lambda *k: sum(p.mass * p.qty for p in parts if p.code.startswith(k))
    assert m("BASE") == pytest.approx(cad["Piastra_di_base"], rel=1e-3)
    assert m("COMP") == pytest.approx(cad["Anello_di_compressione"], rel=1e-3)
    assert m("FAZZ") == pytest.approx(sum(v for n, v in cad.items() if n.startswith("Fazzoletto")), rel=0.02)
    assert m("ANV") == pytest.approx(sum(v for n, v in cad.items() if n.startswith("Anello_vuoto")), rel=1e-3)
    assert m("SK") == pytest.approx(cad["Mantello_supporto"], rel=0.02)      # meno lo smusso sul fondo
    assert m("CONO") == pytest.approx(cad["Cono"], rel=0.02)                  # meno il raccordo 1:3
    fori = sum(math.pi * (n.od / 2) ** 2 * d.shell_at(n.z)[1] * 7.85e-6 for n in d.NOZZLES if n.kind == "radial")
    assert m("V") == pytest.approx(sum(v for n, v in cad.items() if n.startswith("Virola")) + fori, rel=2e-3)


def test_tavole():
    f = sorted(glob.glob(f"{OUT}/disegni/dxf/*.dxf"))
    assert [os.path.basename(x)[6:9] for x in f] == [str(i) for i in range(101, 110)]
    for x in f:
        assert os.path.getsize(x.replace("dxf", "pdf")) > 10000
        msp = ezdxf.readfile(x).modelspace()
        W, H = max(((e.get_points()[2][0], e.get_points()[2][1]) for e in msp.query("LWPOLYLINE") if e.dxf.layer == "SOTTILE"), key=lambda q: q[0])
        for t in msp.query("TEXT"):                                 # nessun testo fuori squadratura
            q = t.dxf.align_point if t.dxf.hasattr("align_point") else t.dxf.insert
            px, py = q.x, q.y
            assert 20 <= px <= W - 10 and 10 <= py <= H - 10, (x, t.dxf.text)
        for q in msp.query("DIMENSION"):
            assert q.dxf.text or q.get_measurement() > 0


def test_quote_di_assieme():
    """Le quote native del DXF misurano le dimensioni di progetto."""
    msp = ezdxf.readfile(glob.glob(f"{OUT}/disegni/dxf/C-101-101*.dxf")[0]).modelspace()
    v = {round(abs(q.get_measurement()) * (q.override().get("dimlfac") or 1)) for q in msp.query("DIMENSION")}
    assert {round(d.Z_TOP_TL), 6500, 4800, 4200, 5500} <= v


def test_step():
    f = glob.glob(f"{OUT}/step/*")
    assert len(f) == 8
    for x in f:
        assert os.path.getsize(x) < 95e6
        if x.endswith(".zip"):
            z = zipfile.ZipFile(x)
            assert z.testzip() is None
            head = z.open(z.namelist()[0]).read(400)
        else:
            head = open(x, "rb").read(400)
        assert b"ISO-10303-21" in head


def test_step_riletto():
    """Il supporto riletto da STEP ha lo stesso volume del modello, in millimetri."""
    import cadquery as cq
    from cdu.bom import volumes
    s = cq.importers.importStep(glob.glob(f"{OUT}/step/C-101-04*.step")[0])
    assert sum(q.Volume() for q in s.solids().vals()) == pytest.approx(sum(v for _, v in volumes("supporto")[1]), rel=1e-4)


def test_distinta():
    from openpyxl import load_workbook
    w = load_workbook(f"{OUT}/documenti/C-101-BOM-001_distinta_materiali.xlsx")
    assert w.sheetnames == ["Riepilogo", "Distinta", "Taglio", "Bocchelli", "Piatti"]
    for s in w:
        for r in s.iter_rows(values_only=True):
            assert not any(isinstance(c, str) and re.match(r"#(REF|NAME|VALUE|DIV)", c) for c in r)


def test_documenti_senza_verifiche_negative():
    import pymupdf
    t = "".join(p.get_text() for p in pymupdf.open(glob.glob(f"{OUT}/documenti/*CAL-001*.pdf")[0]))
    assert "380 verifiche su 380 soddisfatte" in t.replace("\n", " ")


def test_visualizzatore_web():
    """Ogni parte ha geometria valida e l'ingombro in scena coincide con quello di progetto."""
    import base64
    import json
    import numpy as np
    R = json.load(open(f"{OUT}/web/model.json"))
    M = [r for r in R if "p" in r]
    P = [r for r in R if "k" in r]
    pts = []
    for r in M:
        v = np.frombuffer(base64.b64decode(r["p"]), "<u2").reshape(-1, 3)
        i = np.frombuffer(base64.b64decode(r["i"]), "<u2" if r["w"] == 2 else "<u4")
        assert len(i) % 3 == 0 and i.max() < len(v)
        pts.append(v * r["s"] + r["o"])
    ids = {p["id"] for p in P}
    assert len(ids) == len(P) and {n.tag for n in d.NOZZLES} <= ids and {f"Piatto_{i:02d}" for i in range(1, 46)} <= ids
    base = next(p for p in P if p["id"] == "Piastra_di_base")
    q = pts[base["k"][0][0]]
    assert q[:, 2].min() == pytest.approx(d.Z_GRADE, abs=1) and q[:, 0].max() == pytest.approx(d.BASE_OD / 2, abs=5)
    n = sum((len(pts[i]) // 8) for p in P for i, c, _ in p["k"] if c == "8a6a4c")
    from cdu import trays as tr
    assert n == sum(tr.valves(t.D, tr.pattern(t.section)) for t in d.TRAYS)
