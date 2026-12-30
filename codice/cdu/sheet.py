"""Primitive per tavole: ogni foglio e' in mm carta; le viste applicano la scala, le quote sono DIMENSION native."""
from __future__ import annotations
import math
import os
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA
from . import design as d

SIZES = {"A0": (1189, 841), "A0V": (841, 1189), "A1": (841, 594)}
DATE = "2026-12-30"
LAYERS = {"CONTORNO": (7, 50, "CONTINUOUS"), "MEDIO": (7, 30, "CONTINUOUS"), "SOTTILE": (8, 13, "CONTINUOUS"), "ASSI": (1, 13, "CENTER"),
          "TRATTEGGIO": (8, 18, "DASHED"), "QUOTE": (5, 13, "CONTINUOUS"), "TESTI": (7, 18, "CONTINUOUS"), "SALDATURE": (3, 35, "CONTINUOUS"),
          "TABELLE": (8, 18, "CONTINUOUS"), "RETINI": (9, 9, "CONTINUOUS"), "PLACCATURA": (30, 35, "CONTINUOUS"), "SQUADRATURA": (7, 70, "CONTINUOUS")}


class Sheet:
    def __init__(self, no, title, size, scale_txt):
        self.no, self.title = no, title
        self.W, self.H = SIZES[size]
        self.size = size.replace("V", "")
        doc = self.doc = ezdxf.new("R2018", setup=True)
        doc.units = ezdxf.units.MM
        doc.header["$LTSCALE"] = 6.0
        for n, (c, w, lt) in LAYERS.items():
            doc.layers.add(n, color=c, lineweight=w, linetype=lt)
        doc.styles.add("UNI", font="LiberationSans-Regular.ttf")
        doc.styles.add("UNIB", font="LiberationSans-Bold.ttf")
        self.msp = doc.modelspace()
        self.frame(scale_txt)

    # --- testo e tabelle
    def text(self, x, y, t, h=2.5, al="L", rot=0, bold=False, layer="TESTI"):
        a = {"L": TA.LEFT, "C": TA.MIDDLE_CENTER, "R": TA.RIGHT, "ML": TA.MIDDLE_LEFT, "MR": TA.MIDDLE_RIGHT}[al]
        e = self.msp.add_text(str(t), height=h, rotation=rot, dxfattribs={"layer": layer, "style": "UNIB" if bold else "UNI"})
        e.set_placement((x, y), align=a)

    def line(self, a, b, layer="TABELLE"):
        self.msp.add_line(a, b, dxfattribs={"layer": layer})

    def rect(self, x, y, w, h, layer="TABELLE"):
        self.msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs={"layer": layer})

    def table(self, x, y, widths, rows, title=None, rh=5.0, h=2.2, head=1):
        """y = bordo superiore. Ritorna y inferiore."""
        W = sum(widths)
        if title:
            self.text(x, y + 1.8, title, 3.5, bold=True)
        for i, r in enumerate(rows):
            yy = y - (i + 1) * rh
            cx = x
            for w, c in zip(widths, r):
                c = str(c)
                hh = min(h, (w - 1.6) / max(len(c), 1) / 0.56)         # riduce il testo che non entra nella cella
                self.text(cx + 0.8, yy + rh / 2, c, hh, "ML", bold=i < head)
                cx += w
            self.line((x, yy), (x + W, yy))
        yb = y - len(rows) * rh
        self.line((x, y), (x + W, y))
        cx = x
        for w in [0] + list(widths):
            cx += w
            self.line((cx, y), (cx, yb))
        return yb

    def notes(self, x, y, lines, title="NOTE", h=2.5, dy=4.4):
        self.text(x, y, title, 3.5, bold=True)
        for i, l in enumerate(lines):
            self.text(x, y - 5.5 - i * dy, l, h)
        return y - 5.5 - len(lines) * dy

    def frame(self, sc):
        self.rect(0, 0, self.W, self.H, "SOTTILE")
        self.rect(20, 10, self.W - 30, self.H - 20, "SQUADRATURA")
        x, y, w = self.W - 10 - 180, 10, 180
        self.rect(x, y, w, 56, "SQUADRATURA")
        for yy in (12, 24, 40):
            self.line((x, y + yy), (x + w, y + yy))
        self.text(x + 3, y + 48, f"{d.TAG}  {d.TITLE}", 4, "ML", bold=True)
        self.text(x + 3, y + 43, "Unita' di distillazione atmosferica 50 000 BPSD", 2.5, "ML")
        self.text(x + 3, y + 32, self.title, 4.4, "ML", bold=True)
        self.line((x + 70, y), (x + 70, y + 24)), self.line((x + 115, y), (x + 115, y + 24))
        self.text(x + 3, y + 20, "Disegno n.", 2), self.text(x + 3, y + 14.5, self.no, 4, bold=True)
        self.text(x + 73, y + 20, "Scala", 2), self.text(x + 73, y + 14.5, sc, 3.2)
        self.text(x + 118, y + 20, "Formato / Rev.", 2), self.text(x + 118, y + 14.5, f"{self.size}  /  Rev. {d.REV}", 3.2)
        self.text(x + 3, y + 8, "Data", 2), self.text(x + 3, y + 3, DATE, 3)
        self.text(x + 73, y + 8, "Verificato", 2), self.text(x + 73, y + 3, "________", 3)
        self.text(x + 118, y + 8, "Stato", 2), self.text(x + 118, y + 3, "EMESSO PER APPROVAZIONE", 2.4, bold=True)

    def view(self, ox, oy, sc, title=None, tx=None, ty=None):
        if title:
            self.text(ox if tx is None else tx, oy if ty is None else ty, title, 4, "C", bold=True)
            self.text(ox if tx is None else tx, (oy if ty is None else ty) - 5.5, f"scala 1:{sc:g}", 2.8, "C")
        return View(self, ox, oy, sc)

    def save(self, out):
        os.makedirs(out + "/dxf", exist_ok=True)
        os.makedirs(out + "/pdf", exist_ok=True)
        name = f"{self.no}_{self.title.lower().replace(' ', '_').replace(',', '')}"
        self.doc.saveas(f"{out}/dxf/{name}.dxf")
        from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, pymupdf
        cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.COLOR,
                                   lineweight_scaling=1.0, lineweight_policy=config.LineweightPolicy.ABSOLUTE)
        be = pymupdf.PyMuPdfBackend()
        Frontend(RenderContext(self.doc), be, config=cfg).draw_layout(self.msp)
        pg = layout.Page(self.W, self.H, layout.Units.mm, margins=layout.Margins.all(0))
        with open(f"{out}/pdf/{name}.pdf", "wb") as f:
            f.write(be.get_pdf_bytes(pg, settings=layout.Settings(fit_page=True)))
        return name


class View:
    def __init__(self, s, ox, oy, sc):
        self.s, self.ox, self.oy, self.sc = s, ox, oy, sc

    def p(self, x, y):
        return (self.ox + x / self.sc, self.oy + y / self.sc)

    def line(self, x1, y1, x2, y2, layer="CONTORNO"):
        self.s.msp.add_line(self.p(x1, y1), self.p(x2, y2), dxfattribs={"layer": layer})

    def poly(self, pts, close=False, layer="CONTORNO", hatch=None):
        q = [self.p(*a[:2]) + ((a[2],) if len(a) > 2 else (0,)) for a in pts]
        self.s.msp.add_lwpolyline(q, format="xyb", close=close, dxfattribs={"layer": layer})
        if hatch:
            h = self.s.msp.add_hatch(color=9, dxfattribs={"layer": "RETINI"})
            if hatch == "SOLID":
                h.set_solid_fill(color=8)
            else:
                h.set_pattern_fill(hatch, scale=0.6, color=9)
            h.paths.add_polyline_path([(a[0], a[1], a[2]) for a in q], is_closed=True)

    def rect(self, x0, y0, x1, y1, layer="CONTORNO", hatch=None):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True, layer, hatch)

    def circle(self, x, y, r, layer="CONTORNO"):
        self.s.msp.add_circle(self.p(x, y), r / self.sc, dxfattribs={"layer": layer})

    def arc(self, x, y, r, a0, a1, layer="CONTORNO"):
        self.s.msp.add_arc(self.p(x, y), r / self.sc, a0, a1, dxfattribs={"layer": layer})

    def text(self, x, y, t, h=2.5, al="L", rot=0, dx=0, dy=0, bold=False):
        q = self.p(x, y)
        self.s.text(q[0] + dx, q[1] + dy, t, h, al, rot, bold)

    def _ov(self, dec=0):
        return {"dimlfac": self.sc, "dimtxt": 2.5, "dimasz": 2.0, "dimexe": 1.0, "dimexo": 1.0, "dimgap": 0.7, "dimdec": dec, "dimtad": 1, "dimclrt": 5,
                "dimclrd": 5, "dimclre": 5, "dimtxsty": "UNI", "dimtih": 0, "dimtoh": 0, "dimtix": 1, "dimblk": "", "dimtsz": 0, "dimrnd": 0 if dec else 1, "dimzin": 8}

    def dimh(self, x1, x2, y, off, y2=None, text="<>", dec=0):
        """Quota orizzontale; off = distanza carta (mm) dalla quota y."""
        a, b = self.p(x1, y), self.p(x2, y if y2 is None else y2)
        self.s.msp.add_linear_dim(base=(a[0], a[1] + off), p1=a, p2=b, angle=0, text=text, dimstyle="EZDXF", override=self._ov(dec), dxfattribs={"layer": "QUOTE"}).render()

    def dimv(self, y1, y2, x, off, x2=None, text="<>", dec=0):
        a, b = self.p(x, y1), self.p(x if x2 is None else x2, y2)
        self.s.msp.add_linear_dim(base=(a[0] + off, a[1]), p1=a, p2=b, angle=90, text=text, dimstyle="EZDXF", override=self._ov(dec), dxfattribs={"layer": "QUOTE"}).render()

    def leader(self, x, y, dx, dy, t, h=2.5, al=None):
        """Richiamo: dal punto modello (x,y) con spostamento carta (dx,dy)."""
        a = self.p(x, y)
        b = (a[0] + dx, a[1] + dy)
        r = dx >= 0
        c = (b[0] + (4 if r else -4), b[1])
        self.s.msp.add_line(a, b, dxfattribs={"layer": "QUOTE"}), self.s.msp.add_line(b, c, dxfattribs={"layer": "QUOTE"})
        self.s.msp.add_circle(a, 0.4, dxfattribs={"layer": "QUOTE"})
        for i, l in enumerate(t.split("\n")):
            self.s.text(c[0] + (0.8 if r else -0.8), c[1] - i * (h + 1.4), l, h, "ML" if r else "MR")

    def level(self, x, z, t, side=1, w=8):
        """Simbolo di quota altimetrica."""
        a = self.p(x, z)
        self.s.msp.add_line(a, (a[0] + side * w, a[1]), dxfattribs={"layer": "QUOTE"})
        self.s.text(a[0] + side * (w + 1), a[1], t, 2.2, "ML" if side > 0 else "MR")
