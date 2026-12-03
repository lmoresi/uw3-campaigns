"""UNFILED 158: fault_mg's replay on add-on level 0 reports "the label meets itself at a
junction" for one straight trace (slab workbench annulus, dip 20, 10 km rungs, tops 27.5 and
37.5 km). This places the fault as near_surface_top_sweep.py does (attempt 0), and wraps
fault_split._fault_chain so that, when it finds a vertex with more than two labelled edges, it
prints the vertex, its labelled neighbours, and the area ratio (area / longest edge^2) of every
cell holding two of them: a flat cell (three vertices pulled onto the line) labels all three of
its edges.

    python junction_on_straight_trace.py -uw_dip 20 -uw_spacing 0 -uw_top 27.5
"""
import os
import sys

import numpy as np

import underworld3 as uw
from underworld3.utilities import fault_split

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "c2-refusals",
                                "drivers-1b6e733"))
from annulus_model import annulus_radii, focused_annulus_mesh  # noqa: E402

params = uw.Params(
    uw_dip=uw.Param(20.0, description="fault dip (degrees)"),
    uw_spacing=uw.Param(0.0, description="rung spacing S (model units); 0: the focus cell"),
    uw_top=uw.Param(27.5, description="split top (km)"),
    uw_out=uw.Param("out", description="directory for the base mesh file"),
)
KM = 2900.0
r_o, r_i = annulus_radii()
FOCUS = 10.0 / KM
S = float(params.uw_spacing) if float(params.uw_spacing) > 0 else FOCUS
W = 2.0 * S
os.makedirs(str(params.uw_out), exist_ok=True)
base = focused_annulus_mesh(4, FOCUS * 16, -150.0 / (r_o * KM), 750.0 / KM, 700.0 / KM, 0.3,
                            0.5, 0.5, os.path.join(str(params.uw_out), "focused_10.msh"))

d = np.deg2rad(float(params.uw_dip))
p0 = np.array([r_o, 0.0])
down = np.array([-np.sin(d), np.cos(d)])
s = np.arange(float(params.uw_top) / KM / np.sin(d), (400.0 / KM) / np.sin(d) + 0.5 * S, S)
P = p0 + s[:, None] * down

orig = fault_split._fault_chain
found = []


def probe(dm, fault_edges, X, vS, shared, pStart, orientation=None):
    nbr = {}
    for e in fault_edges:
        a, b = (int(p) for p in dm.getCone(e))
        nbr.setdefault(a, []).append(b)
        nbr.setdefault(b, []).append(a)
    cS, cE = dm.getHeightStratum(0)
    for v, ns in nbr.items():
        if len(ns) <= 2:
            continue
        x = X[v - vS]
        print(f"JUNCTION vertex {v} at r={np.hypot(*x):.6f} th={np.arctan2(x[1], x[0]):.6f} "
              f"depth_km={(r_o - np.hypot(*x)) * KM:.2f}, {len(ns)} labelled edges, "
              f"{len(fault_edges)} facets in all", flush=True)
        for n in ns:
            y = X[n - vS]
            dist = np.abs(np.cross(down, y - p0))      # distance of the neighbour from the line
            print(f"   nbr {n} |dx|={np.linalg.norm(y - x) * KM:.3f} km, off the trace "
                  f"{dist * KM:.3e} km", flush=True)
        star = dm.getTransitiveClosure(v, useCone=False)[0]
        for c in star:
            if not cS <= c < cE:
                continue
            vv = [p for p in dm.getTransitiveClosure(c)[0] if vS <= p < vS + len(X)]
            if sum(p in ns or p == v for p in vv) < 3:
                continue
            a, b, cc = (X[p - vS] for p in vv)
            area = 0.5 * abs(np.cross(b - a, cc - a))
            longest = max(np.linalg.norm(b - a), np.linalg.norm(cc - b), np.linalg.norm(a - cc))
            print(f"   cell {c}: all three vertices labelled, area/longest^2 = "
                  f"{area / longest ** 2:.3e}", flush=True)
        found.append(v)
    return orig(dm, fault_edges, X, vS, shared, pStart, orientation=orientation)


fault_split._fault_chain = probe
import warnings  # noqa: E402
with warnings.catch_warnings(record=True) as got:
    warnings.simplefilter("always")
    net = uw.meshing.FaultNetwork([("F0", P)])
    net.prepare(h=S, verbose=False)
    net.build(base=base, width=W, realisation="split", mesher="ladder", max_levels=0,
              margin_rings=1, carve_clearance=0.7, seams="gather")
for w in got:
    print("WARN", " ".join(str(w.message).split())[:300])
print(f"RES dip={float(params.uw_dip):g} S_km={S * KM:.3f} top_km={float(params.uw_top):g} "
      f"junctions={len(found)}")
