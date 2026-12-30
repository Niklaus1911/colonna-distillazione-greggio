"""Rendering PNG fuori schermo del modello 3D (viste intere e sezioni)."""
import os
import pickle
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
import cadquery as cq
import numpy as np
import vtk
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from OCP.BRep import BRep_Tool
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from . import design as d
from .check3d import NAMES, sub

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "render")
MID = (d.Z_GRADE + d.Z_TOP_TL + 1500) / 2
S4 = ["involucro", "bocchelli", "interni", "supporto"]
# nome: (sottoassiemi, fuoco, posizione camera relativa, semi-altezza inquadrata, normale piano di taglio o None, dimensioni)
VIEWS = {
    "01_vista_generale": (NAMES, (0, 0, MID), (0.75, -1, 0.32), 25500, None, (900, 2400)),
    "02_sezione_generale": (S4, (0, 0, MID), (0.0, -1, 0.0), 25500, (0, 1, 0), (800, 2400)),
    "03_zona_flash": (S4, (0, 0, 9900), (0.35, -1, 0.35), 4300, (0, 1, 0), (1500, 1500)),
    "04_testa": (NAMES, (0, 0, 38700), (0.7, -1, 0.55), 4600, None, (1500, 1500)),
    "05_base": (NAMES, (0, 0, -3700), (0.8, -0.9, 0.35), 4200, None, (1500, 1500)),
    "06_sezione_testa": (S4, (0, 0, 37700), (0.35, -1, 0.35), 3900, (0, 1, 0), (1500, 1500)),
    "07_dettaglio_piatti": (["piatti"], (0, 0, -300), (0.45, -0.9, 0.75), 2300, None, (1700, 1300)),
    "08_prelievo_kero": (S4, (0, 0, 28600), (-0.9, -0.45, 0.3), 2600, (1, 0, 0), (1500, 1500)),
}


def poly(shape, defl, ang=0.25):
    """Triangolazione OCC con deflessione assoluta -> vtkPolyData con normali e spigoli vivi."""
    BRepMesh_IncrementalMesh(shape.wrapped, defl, False, ang)
    P, T, base = [], [], 0
    for f in shape.Faces():
        loc = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(f.wrapped, loc)
        if t is None:
            continue
        tr_ = loc.Transformation()
        n = t.NbNodes()
        for i in range(1, n + 1):
            q = t.Node(i).Transformed(tr_)
            P.append((q.X(), q.Y(), q.Z()))
        rev = f.wrapped.Orientation() == TopAbs_REVERSED
        for i in range(1, t.NbTriangles() + 1):
            a, b, c = t.Triangle(i).Get()
            T.append((3, base + a - 1, base + (c if rev else b) - 1, base + (b if rev else c) - 1))
        base += n
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.array(P, dtype=np.float32), deep=True))
    ca = vtk.vtkCellArray()
    ca.SetCells(len(T), numpy_to_vtkIdTypeArray(np.array(T, dtype=np.int64).ravel(), deep=True))
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(ca)
    nr = vtk.vtkPolyDataNormals()
    nr.SetInputData(pd)
    nr.SetFeatureAngle(30)
    nr.ConsistencyOff()
    nr.Update()
    return nr.GetOutput()


def mesh(k, tmp):
    """Tassella un sottoassieme una sola volta; le istanze condividono la mesh. Ritorna il file .vtp colorato."""
    if k == "piatti":
        from .export3d import tray_detail
        a = tray_detail()
    else:
        a = sub(k)
    cache, inst = {}, []
    defl = 1.0 if k in ("piatti", "bocchelli", "sollevamento") else 2.5     # mm, assoluta

    def walk(n, loc, col):
        L, col = loc * n.loc, n.color or col
        if n.obj is not None:
            if id(n.obj) not in cache:
                f = f"{tmp}/{k}_{len(cache)}.vtp"
                w = vtk.vtkXMLPolyDataWriter()
                w.SetFileName(f)
                w.SetInputData(poly(n.obj, defl, 0.7 if k in ("interni", "piatti") else 0.25))
                w.Write()
                cache[id(n.obj)] = f
            T = L.wrapped.Transformation()
            inst.append((cache[id(n.obj)], [T.Value(r, c) for r in (1, 2, 3) for c in (1, 2, 3, 4)] + [0, 0, 0, 1], col.toTuple()[:3]))
        for c in n.children:
            walk(c, L, col)
    walk(a, cq.Location(), cq.Color(0.7, 0.7, 0.7))
    with open(f"{tmp}/{k}.pkl", "wb") as f:
        pickle.dump(inst, f)
    return k


def render(args):
    name, tmp = args
    subs, foc, vec, half, cut, size = VIEWS[name]
    ren = vtk.vtkRenderer()
    maps = {}
    for k in subs:
        with open(f"{tmp}/{k}.pkl", "rb") as f:
            inst = pickle.load(f)
        for path, mat, col in inst:
            if path not in maps:
                r = vtk.vtkXMLPolyDataReader()
                r.SetFileName(path)
                maps[path] = vtk.vtkPolyDataMapper()
                maps[path].SetInputConnection(r.GetOutputPort())
                maps[path].ScalarVisibilityOff()
            ac = vtk.vtkActor()
            ac.SetMapper(maps[path])
            m4 = vtk.vtkMatrix4x4()
            m4.DeepCopy(mat)
            ac.SetUserMatrix(m4)
            ac.GetProperty().SetColor(*col)
            ren.AddActor(ac)
    if cut:
        pl = vtk.vtkPlane()
        pl.SetOrigin(0, 0, 0)
        pl.SetNormal(*cut)
        for mp in maps.values():
            mp.AddClippingPlane(pl)
    it = ren.GetActors()
    it.InitTraversal()
    for _ in range(it.GetNumberOfItems()):
        p = it.GetNextActor().GetProperty()
        p.SetAmbient(0.28)
        p.SetDiffuse(0.75)
        p.SetSpecular(0.12)
    ren.SetBackground(1, 1, 1)
    ren.SetBackground2(0.84, 0.88, 0.93)
    ren.GradientBackgroundOn()
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(*foc)
    L = 90000
    n = sum(v * v for v in vec) ** 0.5
    cam.SetPosition(*[f + v / n * L for f, v in zip(foc, vec)])
    cam.SetViewUp(0, 0, 1)
    cam.ParallelProjectionOn()
    cam.SetParallelScale(half)
    ren.ResetCameraClippingRange()
    w = vtk.vtkRenderWindow()
    w.SetOffScreenRendering(1)
    w.SetMultiSamples(8)
    w.SetSize(*size)
    w.AddRenderer(ren)
    w.Render()
    f = vtk.vtkWindowToImageFilter()
    f.SetInput(w)
    f.ReadFrontBufferOff()
    o = vtk.vtkPNGWriter()
    os.makedirs(OUT, exist_ok=True)
    o.SetFileName(f"{OUT}/{name}.png")
    o.SetInputConnection(f.GetOutputPort())
    o.Write()
    return name


if __name__ == "__main__":
    want = [v for v in VIEWS if not sys.argv[1:] or any(v.startswith(w) for w in sys.argv[1:])]
    need = sorted({k for v in want for k in VIEWS[v][0]}, key=lambda k: k not in ("interni", "piatti"))
    with tempfile.TemporaryDirectory() as tmp:
        with ProcessPoolExecutor(4) as ex:
            list(ex.map(mesh, need, [tmp] * len(need)))
        with ProcessPoolExecutor(2) as ex:                  # 2 processi: limita la memoria
          for n in ex.map(render, [(v, tmp) for v in want]):
              print(n)
