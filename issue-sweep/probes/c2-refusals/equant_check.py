"""The four tops the overlay placed only on the widened attempt (S = 16.99 km): do they place at
W = 2 S (equant) with margin_rings 2, or with the top moved by a fraction of a rung?
Same mesh, trace and call as near_surface_top_sweep.py."""
import os, sys
import numpy as np
import underworld3 as uw
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "drivers-1b6e733"))
from annulus_model import annulus_radii, focused_annulus_mesh  # noqa: E402

KM = 2900.0
r_o, r_i = annulus_radii()
FOCUS = 10.0 / KM
S = 0.005859375
W = 2.0 * S
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out_equant")
os.makedirs(out, exist_ok=True)
base = focused_annulus_mesh(4, FOCUS * 16, -150.0 / (r_o * KM), 750.0 / KM, 700.0 / KM, 0.3, 0.5, 0.5,
                            os.path.join(out, "focused_10.msh"))

def trace(top_km, dip):
    d = np.deg2rad(dip)
    p0 = np.array([r_o, 0.0]); down = np.array([-np.sin(d), np.cos(d)])
    return p0 + np.arange(top_km / KM / np.sin(d), (400.0 / KM) / np.sin(d) + 0.5 * S, S)[:, None] * down

def place(P, rings):
    try:
        net = uw.meshing.FaultNetwork([("F0", P)]); net.prepare(h=S, verbose=False)
        net.build(base=base, width=W, realisation="split", mesher="ladder", max_levels=0,
                  margin_rings=rings, carve_clearance=0.7, seams="gather")
        return "placed"
    except (RuntimeError, ValueError) as err:
        m = " ".join(str(err).split())
        i = m.find("comes within")
        return "refused" + (f" ({m[i:i + 40]})" if i >= 0 else f" ({m[:80]})")

for dip, top in [(20, 22.5), (20, 25.0), (30, 25.0), (45, 25.0)]:
    uw.pprint(f"RES dip={dip} top_km={top} W=2S rings=2: {place(trace(top, dip), 2)}")
    for dt in (-2.5, -1.25, 1.25, 2.5):
        uw.pprint(f"RES dip={dip} top_km={top + dt:g} (moved {dt:+g}) W=2S rings=1: {place(trace(top + dt, dip), 1)}")
