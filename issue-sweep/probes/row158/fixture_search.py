"""UNFILED 158 test fixture: a straight trace sampled at half a cell, cut into a plain box twice
as coarse as its sampling (the add-on replay's situation, no annulus). One RES line per case:
whether add_fault(level, [("F", P)], partition=False, on_shared="note") places it or refuses."""
import numpy as np

import underworld3 as uw
from underworld3.utilities.fault_split import add_fault

params = uw.Params(uw_cellsize=uw.Param(0.1, description="box cell size"),
                   uw_regular=uw.Param(1, description="1: structured box, 0: unstructured"))
H = float(params.uw_cellsize)
if int(params.uw_regular):
    n = int(round(1.0 / H))
    mesh = uw.meshing.StructuredQuadBox if False else None
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=H, regular=True, qdegree=2)
else:
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=H, qdegree=2)
for ang in (0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0):
    for frac in (0.5, 0.25):
        for off in (0.0, 0.013, 0.031):
            a = np.deg2rad(ang)
            c = np.array([0.5 + off, 0.5 + 0.7 * off])
            d = np.array([np.cos(a), np.sin(a)])
            L = 0.6
            s = np.arange(-L / 2, L / 2 + 1e-12, frac * H)
            P = c + s[:, None] * d
            try:
                add_fault(mesh, [("F", P)], partition=False, on_shared="note")
                verdict = "placed"
            except (ValueError, RuntimeError) as err:
                verdict = "REFUSED " + " ".join(str(err).split())[:110]
            uw.pprint(f"RES h={H} regular={int(params.uw_regular)} angle={ang:g} "
                      f"sampling={frac:g}h offset={off:g} {verdict}")
