"""#1461: the built-in Stokes defaults against tolerance = 1e-4 set explicitly.

The defaults run the pressure sub-solve at rtol 1e-4 and the velocity sub-solve at
1e-5; setting tolerance = 1e-4 derives 1e-5 and 3.3e-6. For one case per process
(-uw_case NAME): the true pressure and velocity errors against a solve at 1e-10,
outer and inner iterations, how many sub-solve applications stop at the 200 cap,
and the time of a cold solve (median of 3) or of a step. Inner counts come from
the sub-solves' converged_reason lines, read between markers printed through
PETSc; on the rotated route from the loop's own record.
"""
import time
import warnings

import numpy as np
import sympy
from petsc4py import PETSc

import underworld3 as uw
from underworld3.utilities import pressure_error as pe

params = uw.Params(uw_case="box")
CASE = params.uw_case
warnings.simplefilter("ignore")

def free_slip_box(stokes, dim):
    walls = (("Left", 0), ("Right", 0), ("Bottom", 1), ("Top", 1)) if dim == 2 else \
        (("Left", 0), ("Right", 0), ("Front", 1), ("Back", 1), ("Bottom", 2), ("Top", 2))
    for wall, axis in walls:
        cond = [None] * dim
        cond[axis] = 0.0
        stokes.add_dirichlet_bc(tuple(cond), wall)


def make(mesh, tag, tolerance=None, check=False):
    """The case's solver on ``mesh``."""
    x = mesh.X
    v = uw.discretisation.MeshVariable(f"V{tag}", mesh, mesh.dim, degree=2)
    p = uw.discretisation.MeshVariable(f"P{tag}", mesh, 1, degree=1)
    s = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    if CASE == "viscoelastic":
        s.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(s.Unknowns, order=1)
        cm = s.constitutive_model.Parameters
        cm.shear_viscosity_0 = sympy.Piecewise((1.0e3, x[0] > 0.5), (1.0, True))
        cm.shear_modulus = 1.0e2
        cm.dt_elastic = 0.01
    else:
        s.constitutive_model = uw.constitutive_models.ViscousFlowModel
    cmp = s.constitutive_model.Parameters
    if CASE in ("box", "penalty"):
        cmp.shear_viscosity_0 = sympy.Piecewise((1.0e4, x[0] > 0.5), (1.0, True))
        s.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x[0]) * sympy.cos(sympy.pi * x[1])]])
        free_slip_box(s, 2)
        s.petsc_use_pressure_nullspace = True
        if CASE == "penalty":
            s.penalty = 10.0
    elif CASE == "box3d":
        cmp.shear_viscosity_0 = sympy.Piecewise((1.0e3, x[0] > 0.5), (1.0, True))
        s.bodyforce = sympy.Matrix([[0, 0, -sympy.sin(sympy.pi * x[0]) * sympy.cos(sympy.pi * x[2])
                                     * sympy.cos(sympy.pi * x[1])]])
        free_slip_box(s, 3)
        s.petsc_use_pressure_nullspace = True
    elif CASE in ("annulus", "rotated"):
        r = sympy.sqrt(x[0] ** 2 + x[1] ** 2)
        th = sympy.atan2(x[1], x[0])
        cmp.shear_viscosity_0 = sympy.Piecewise((1.0e3, r > 0.85), (1.0, True))  # a stiff lid
        rhat = sympy.Matrix([[x[0] / r, x[1] / r]])
        s.bodyforce = -sympy.cos(4 * th) * sympy.sin(sympy.pi * (r - 0.55) / 0.45) * rhat
        s.add_dirichlet_bc((0.0, 0.0), "Lower")
        if CASE == "rotated":
            s.add_rotated_freeslip_bc(0, "Upper")
        else:
            s.add_dirichlet_bc((0.0, 0.0), "Upper")
            s.petsc_use_pressure_nullspace = True
    elif CASE == "viscoelastic":
        s.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x[0]) * sympy.cos(sympy.pi * x[1])]])
        free_slip_box(s, 2)
        s.petsc_use_pressure_nullspace = True
    elif CASE == "free_surface":
        # a stiff lid over a buoyant blob; the top is free and moves with the flow
        cmp.shear_viscosity_0 = sympy.Piecewise((1.0e3, x[1] > 0.8), (1.0, True))
        blob = sympy.exp(-((x[0] - 0.5) ** 2 + (x[1] - 0.3) ** 2) / 0.01)
        s.bodyforce = sympy.Matrix([[0, blob]])
        for wall, cond in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (0.0, 0.0))):
            s.add_dirichlet_bc(cond, wall)
    if tolerance is not None:
        s.tolerance = tolerance
    s.check_pressure_error = check
    return s


def mesh_for_case():
    if CASE == "box3d":
        return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0, 0.0), maxCoords=(1.0, 1.0, 1.0),
                                                 cellSize=0.12, qdegree=3)
    if CASE in ("annulus", "rotated"):
        return uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.55, cellSize=0.04, qdegree=3)
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=0.04, qdegree=3)



def true_errors(s, ref):
    """Pressure error against the reference's dynamic pressure (total where the mesh
    has no depth direction or the dynamic part is negligible), and velocity error."""
    a = np.asarray(s.p.array).reshape(-1).copy()
    b = np.asarray(ref.p.array).reshape(-1).copy()
    if s.petsc_use_pressure_nullspace:
        a -= a.mean()
        b -= b.mean()
    depth = pe._depth_coordinate(s.mesh, np.asarray(s.p.coords_nd).reshape(-1, s.mesh.cdim))
    z = (2 * depth - depth.max() - depth.min()) / (depth.max() - depth.min())
    dyn = b - np.polynomial.legendre.legval(z, np.polynomial.legendre.legfit(z, b, 8))
    part = dyn if np.linalg.norm(dyn) > 1e-6 * np.linalg.norm(b) else b
    ep = np.linalg.norm(a - b) / np.linalg.norm(part)
    u, ur = np.asarray(s.u.array).reshape(-1), np.asarray(ref.u.array).reshape(-1)
    return float(ep), float(np.linalg.norm(u - ur) / np.linalg.norm(ur))


def outer(s):
    info = getattr(s, "_rotated_freeslip_info", None)
    if info:
        return (f"rot nl={info.get('nonlinear_iterations')} ksp={info.get('ksp_its')} "
                f"vel_last={info.get('vel_its_last')} pres_last={info.get('pres_its_last')} "
                f"sub_capped={info.get('sub_capped')}")
    return f"snes={s.snes.getIterationNumber()} ksp={s.snes.getLinearSolveIterations()} reason={s.snes.getConvergedReason()}"


def build(mesh, mode):
    s = make(mesh, mode, tolerance=(1.0e-4 if mode == "explicit" else 1.0e-10 if mode == "ref" else None))
    for split in ("pressure", "velocity"):
        s.petsc_options[f"fieldsplit_{split}_ksp_converged_reason"] = None
    return s


def solve(s, mode, label, **kwargs):
    PETSc.Sys.Print(f"MARK {mode} {label}")
    t = time.perf_counter()
    s.solve(**kwargs)
    dt = time.perf_counter() - t
    PETSc.Sys.Print(f"ENDMARK {mode} {label} time={dt:.4f} {outer(s)}")
    return dt


def static():
    mesh = mesh_for_case()
    solvers = {m: build(mesh, m) for m in ("default", "explicit", "ref")}
    for m, s in solvers.items():
        solve(s, m, "setup", zero_init_guess=True)
    for k in range(3):
        for m in ("default", "explicit"):
            solve(solvers[m], m, f"cold{k}", zero_init_guess=True)
    for m in ("default", "explicit"):
        ep, eu = true_errors(solvers[m], solvers["ref"])
        PETSc.Sys.Print(f"RESULT {CASE} {m} p_err={ep:.3e} u_err={eu:.3e}")


def stepped():
    nsteps, dt = 5, 0.01
    if CASE == "free_surface":
        for m in ("default", "explicit"):
            mesh = mesh_for_case()
            s, ref = build(mesh, m), build(mesh, "ref")
            errs = []
            for k in range(nsteps):
                solve(s, m, f"step{k}", zero_init_guess=(k == 0))
                solve(ref, "ref", f"step{k}", zero_init_guess=(k == 0))
                errs.append(true_errors(s, ref))
                c = np.asarray(mesh.X.coords).copy()
                vy = np.asarray(uw.function.evaluate(s.u.sym[1], c)).reshape(-1)
                c[:, 1] += 20 * dt * vy * c[:, 1]
                mesh.deform(c)
            for k, (ep, eu) in enumerate(errs):
                PETSc.Sys.Print(f"RESULT {CASE} {m} step{k} p_err={ep:.3e} u_err={eu:.3e}")
        return
    mesh = mesh_for_case()
    solvers = {m: build(mesh, m) for m in ("default", "explicit", "ref")}
    for k in range(nsteps):
        for m, s in solvers.items():
            solve(s, m, f"step{k}", zero_init_guess=(k == 0), timestep=dt)
        for m in ("default", "explicit"):
            ep, eu = true_errors(solvers[m], solvers["ref"])
            PETSc.Sys.Print(f"RESULT {CASE} {m} step{k} p_err={ep:.3e} u_err={eu:.3e} (accumulated)")


if CASE in ("viscoelastic", "free_surface"):
    stepped()
else:
    static()
