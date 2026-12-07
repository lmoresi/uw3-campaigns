"""UNFILED 158/159: multigrid behaviour on the slab workbench's annulus, with the add-on levels
the fault replay leaves (welded where the replay is refused, split where it succeeds).

The fault is placed as near_surface_top_sweep.py places it (the driver's attempts, first that
places). Then one isoviscous Stokes solve on the faulted mesh: a sinking Gaussian blob beside the
fault, rotated free-slip walls (annulus_model.free_slip_walls), the frictionless contact on the
fault (FaultNetwork.apply_contact). Two multigrid set-ups:

  -uw_mg own        the solver picks up the faulted mesh's own tail (its add-on levels as the
                    replay left them): this is what the replay changes;
  -uw_mg workbench  set_custom_fmg with the base's own levels, as slab_workbench.py does
                    (1b6e733 and c1cd0fa: levels = base._coarse_level_meshes()[:-1] + [base]):
                    the replay's levels are not used, so the fix cannot change this one.

One RES line: the tail (each level static or add-on, split or welded), the rotated solve's own
counts (stokes._rotated_freeslip_info: Newton iterations, the outer Krylov count per increment,
the velocity and pressure sub-solves' counts at the last application), the vrms, and every
warning. (stokes.snes is not the rotated loop's solver: its counts read 0.)

    python mg_probe.py -uw_dip 20 -uw_spacing 0 -uw_top 40 -uw_mg own
"""
import os
import sys
import warnings

import numpy as np
import sympy

import underworld3 as uw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "c2-refusals", "drivers-1b6e733"))
from annulus_model import annulus_radii, focused_annulus_mesh, free_slip_walls  # noqa: E402

params = uw.Params(
    uw_dip=uw.Param(20.0, description="fault dip (degrees)"),
    uw_spacing=uw.Param(0.0, description="rung spacing S (model units); 0: the focus cell"),
    uw_top=uw.Param(40.0, description="split top (km)"),
    uw_mg=uw.Param("own", description="own | workbench"),
    uw_tol=uw.Param(1.0e-6, description="Stokes tolerance"),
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

caught = []
ATTEMPTS = [(1, 0.7, 1.0), (1, 0.7, 1.25), (2, 0.7, 1.0), (1, 0.7, 1.5)]
placed = None
with warnings.catch_warnings(record=True) as got:
    warnings.simplefilter("always")
    for n, (rings, clearance, widen) in enumerate(ATTEMPTS):
        try:
            net = uw.meshing.FaultNetwork([("F0", P)])
            net.prepare(h=S, verbose=False)
            net.build(base=base, width=W * widen, realisation="split", mesher="ladder",
                      max_levels=0, margin_rings=rings, carve_clearance=clearance,
                      seams="gather")
            placed = n
            break
        except (RuntimeError, ValueError):
            continue
    caught += [" ".join(str(w.message).split())[:160] for w in got
               if "deprecated" not in str(w.message)]
if placed is None:
    uw.pprint(f"RES dip={float(params.uw_dip):g} top_km={float(params.uw_top):g} REFUSED")
    sys.exit(0)
mesh = net.mesh

tail = list(getattr(mesh, "_custom_mg_coarse_meshes", None) or [])
from underworld3.utilities.fault_mg import addon_level_indices  # noqa: E402
addon = set(addon_level_indices(tail)) if tail else set()
state = [("addon-" if k in addon else "static-")
         + ("split" if any(b.name == "F0Plus" for b in m.boundaries) else "welded")
         for k, m in enumerate(tail)]

v = uw.discretisation.MeshVariable("V", mesh, mesh.dim, degree=2)
p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1, continuous=True)
stokes = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
stokes.constitutive_model = uw.constitutive_models.ViscousFlowModel
stokes.constitutive_model.Parameters.shear_viscosity_0 = 1
x, y = mesh.X
# a blob 150 km deep, 100 km behind the fault's surface point, 50 km wide, sinking
r_b = r_o - 150.0 / KM
th_b = 100.0 / (r_o * KM)
xb, yb = r_b * np.cos(th_b), r_b * np.sin(th_b)
blob = sympy.exp(-((x - xb) ** 2 + (y - yb) ** 2) / (50.0 / KM) ** 2)
stokes.bodyforce = -1.0e4 * blob * mesh.CoordinateSystem.unit_e_0
free_slip_walls(stokes, "analytic")
net.apply_contact(stokes, conds=0)
stokes.tolerance = float(params.uw_tol)
if str(params.uw_mg) == "workbench":
    from underworld3.utilities.custom_mg import set_custom_fmg
    levels = base._coarse_level_meshes()[:-1] + [base]
    set_custom_fmg(stokes, levels, field_id=0, fac_zone=None)

with warnings.catch_warnings(record=True) as got:
    warnings.simplefilter("always")
    stokes.solve()
    caught += [" ".join(str(w.message).split())[:160] for w in got
               if "deprecated" not in str(w.message)]
info = getattr(stokes, "_rotated_freeslip_info", None) or {}
vrms = float(np.sqrt(uw.maths.Integral(mesh, v.sym.dot(v.sym)).evaluate()
                     / uw.maths.Integral(mesh, 1.0).evaluate()))
fallbacks = getattr(stokes, "pc_fallbacks", None)
uw.pprint(f"RES dip={float(params.uw_dip):g} S_km={S * KM:.3f} top_km={float(params.uw_top):g} "
          f"attempt={placed} mg={params.uw_mg} tail={len(tail)} addon={state} "
          f"newton={info.get('nonlinear_iterations')} converged={info.get('converged')} "
          f"ksp_its={info.get('ksp_its')} vel_its_last={info.get('vel_its_last')} "
          f"pres_its_last={info.get('pres_its_last')} vrms={vrms:.6e} fallbacks={fallbacks}"
          + ("" if not caught else f" || warnings {len(caught)}: " + " | ".join(caught)))
