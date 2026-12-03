"""C2's near-surface refusals: which split tops place, on the slab workbench's own mesh and call.

The workbench (uw3-campaigns kaiju/slab-workbench 1b6e733, drivers copied beside
this file) places each fault with uw.meshing.FaultNetwork(...).build(...,
realisation="split", mesher="ladder", seams="gather"), retrying as
(margin_rings, clearance, width) = (1, 0.7, W), (1, 0.7, 1.25 W), (2, 0.7, W),
(1, 0.7, 1.5 W), W = 2 S. This repeats that on the workbench's focused annulus
(the defaults: cell 0.5, refinement 4, a uw_focus_cell_km box 750 km either side
of a centre 150 km behind the trench at theta 0, above 700 km, growth 0.3), with
a straight fault from a split top at depth top_km dipping dip degrees, at the
rung spacing S, to 400 km. One RES line per top: the first attempt that placed,
or each attempt's refusal.

    python near_surface_top_sweep.py -uw_dip 30 -uw_spacing 0.005859375 \
        -uw_top_from 20 -uw_top_to 65 -uw_top_step 2.5
"""
import os
import sys
import warnings

import numpy as np

import underworld3 as uw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "drivers-1b6e733"))
from annulus_model import annulus_radii, focused_annulus_mesh  # noqa: E402

params = uw.Params(
    uw_dip=uw.Param(30.0, description="fault dip (degrees)"),
    uw_spacing=uw.Param(0.0, description="rung spacing S (model units); 0: the focus cell"),
    uw_focus_cell_km=uw.Param(10.0, description="focused box cell (km)"),
    uw_top_from=uw.Param(20.0, description="shallowest split top (km)"),
    uw_top_to=uw.Param(65.0, description="deepest split top (km)"),
    uw_top_step=uw.Param(2.5, description="top step (km)"),
    uw_out=uw.Param("out", description="directory for the base mesh file"),
)
KM = 2900.0
r_o, r_i = annulus_radii()
FOCUS = float(params.uw_focus_cell_km) / KM
S = float(params.uw_spacing) if float(params.uw_spacing) > 0 else FOCUS
W = 2.0 * S
REFINEMENT = 4
theta_c = -150.0 / (r_o * KM)                 # the box's centre, towards the overriding plate (+theta) by -150 km
os.makedirs(str(params.uw_out), exist_ok=True)
base = focused_annulus_mesh(REFINEMENT, FOCUS * 2 ** REFINEMENT, theta_c, 750.0 / KM, 700.0 / KM, 0.3,
                            0.5, 0.5, os.path.join(str(params.uw_out), f"focused_{params.uw_focus_cell_km:g}.msh"))
cS, cE = base.dm.getHeightStratum(0)
uw.pprint(f"base: {cE - cS} cells, S {S * KM:.3f} km, W {W * KM:.3f} km, focus {params.uw_focus_cell_km:g} km")


def trace(top_km, dip):
    """A straight fault in the local frame of the trench at theta 0: from the point at depth top_km
    on the line that leaves the surface at theta 0 dipping ``dip`` towards +theta, to 400 km, at S."""
    d = np.deg2rad(dip)
    p0 = np.array([r_o, 0.0])                         # the trench on the outer wall, theta 0
    down = np.array([-np.sin(d), np.cos(d)])          # -radial is -x, along +theta is +y
    length = (400.0 / KM) / np.sin(d)
    s = np.arange(top_km / KM / np.sin(d), length + 0.5 * S, S)
    return p0 + s[:, None] * down


ATTEMPTS = [(1, 0.7, 1.0), (1, 0.7, 1.25), (2, 0.7, 1.0), (1, 0.7, 1.5)]
dip = float(params.uw_dip)
for top_km in np.arange(float(params.uw_top_from), float(params.uw_top_to) + 1e-9, float(params.uw_top_step)):
    P = trace(top_km, dip)
    refusals = []
    placed = None
    caught = []
    for n, (rings, clearance, widen) in enumerate(ATTEMPTS):
        rec = warnings.catch_warnings(record=True)
        got = rec.__enter__()
        warnings.simplefilter("always")       # every warning, not once per code location
        try:
            net = uw.meshing.FaultNetwork([("F0", P)])
            net.prepare(h=S, verbose=False)
            net.build(base=base, width=W * widen, realisation="split", mesher="ladder", max_levels=0,
                      margin_rings=rings, carve_clearance=clearance, seams="gather")
            placed = n
            break
        except (RuntimeError, ValueError) as err:
            refusals.append(f"[{n}] {type(err).__name__}: {' '.join(str(err).split())[:260]}")
        finally:
            rec.__exit__(None, None, None)
            caught += [f"[{n}] {w.category.__name__}: {' '.join(str(w.message).split())[:300]}" for w in got]
    verdict = (f"placed attempt {placed} {ATTEMPTS[placed]}" if placed is not None else "REFUSED")
    uw.pprint(f"RES dip={dip:g} S_km={S * KM:.3f} top_km={top_km:.1f} {verdict}"
              + ("" if not refusals else " | " + " | ".join(refusals))
              + ("" if not caught else f" || warnings {len(caught)}: " + " | ".join(caught)))
