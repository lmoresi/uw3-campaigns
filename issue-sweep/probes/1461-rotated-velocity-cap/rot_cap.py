"""Rotated free-slip annulus: how much of the velocity error comes from velocity
sub-solves stopped at the 200 cap, and does the velocity block stay under the cap.

The rotated route's option table is rewritten in this process only (the library is
not edited): the velocity sub-solve cap reads solver._scratch_vel_cap (200 unless
set), and every sub-solve application prints its converged_reason. Loose solves use
the default tolerance; the reference is tolerance 1e-10 with a cap of 5000.
"""
import inspect, textwrap, time, warnings
import numpy as np
import sympy
from petsc4py import PETSc
import underworld3 as uw
from underworld3.utilities import rotated_bc

params = uw.Params(uw_cellsize=0.04, uw_refine=0, uw_caps="200,1000", uw_ref_cap=5000)
warnings.simplefilter("ignore")

src = textwrap.dedent(inspect.getsource(rotated_bc._solve_rotated_iterative))
old_cap = '"fieldsplit_vel_ksp_max_it": "200",'
assert src.count(old_cap) == 2
src = src.replace(old_cap, '"fieldsplit_vel_ksp_max_it": str(getattr(solver, "_scratch_vel_cap", 200)),')
old_loop = "        for k, v in cfg.items():\n            opts[pfx + k] = v"
assert src.count(old_loop) == 1
src = src.replace(old_loop, '''        cfg["fieldsplit_vel_ksp_converged_reason"] = ""
        cfg["fieldsplit_pres_ksp_converged_reason"] = ""
        for k, v in cfg.items():
            opts[pfx + k] = v''')
exec(compile(src, rotated_bc.__file__, "exec"), rotated_bc.__dict__)

refine = int(params.uw_refine) or None
mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.55, cellSize=float(params.uw_cellsize),
                          qdegree=3, refinement=refine)


def make(tag, tolerance=None, cap=200):
    x = mesh.X
    v = uw.discretisation.MeshVariable(f"V{tag}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{tag}", mesh, 1, degree=1)
    s = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    s.constitutive_model = uw.constitutive_models.ViscousFlowModel
    r = sympy.sqrt(x[0] ** 2 + x[1] ** 2)
    th = sympy.atan2(x[1], x[0])
    s.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1.0e3, r > 0.85), (1.0, True))
    s.bodyforce = -sympy.cos(4 * th) * sympy.sin(sympy.pi * (r - 0.55) / 0.45) * sympy.Matrix([[x[0] / r, x[1] / r]])
    s.add_dirichlet_bc((0.0, 0.0), "Lower")
    s.add_rotated_freeslip_bc(0, "Upper")
    if tolerance is not None:
        s.tolerance = tolerance
    s.check_pressure_error = False
    s._scratch_vel_cap = cap
    return s


def solve(s, label):
    PETSc.Sys.Print(f"MARK {label} x")
    t = time.perf_counter()
    s.solve(zero_init_guess=True)
    dt = time.perf_counter() - t
    info = s._rotated_freeslip_info
    PETSc.Sys.Print(f"ENDMARK {label} time={dt:.2f} nl={info.get('nonlinear_iterations')} "
                    f"ksp={info.get('ksp_its')} sub_capped={info.get('sub_capped')} "
                    f"vel_pc={s.snes.getKSP().getPC().getType() if False else ''}")
    return dt


ref = make("ref", tolerance=1.0e-10, cap=int(params.uw_ref_cap))
solve(ref, f"ref_cap{params.uw_ref_cap}")
ub, pb = np.asarray(ref.u.array).reshape(-1).copy(), np.asarray(ref.p.array).reshape(-1).copy()
nodes = ref.p.coords.shape[0]
for cap in [int(c) for c in str(params.uw_caps).split(",")]:
    s = make(f"c{cap}", cap=cap)
    solve(s, f"loose_cap{cap}")
    u, p = np.asarray(s.u.array).reshape(-1), np.asarray(s.p.array).reshape(-1)
    pa, pr = p - p.mean(), pb - pb.mean()
    PETSc.Sys.Print(f"RESULT cellsize={params.uw_cellsize} refine={params.uw_refine} pnodes={nodes} cap={cap} "
                    f"u_err={np.linalg.norm(u - ub) / np.linalg.norm(ub):.3e} "
                    f"p_err_total={np.linalg.norm(pa - pr) / np.linalg.norm(pr):.3e}")
