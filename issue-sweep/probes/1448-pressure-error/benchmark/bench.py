"""Pressure-error estimate: check on against off, and the estimate against the
true error, for one case per process (-uw_case NAME).

Static cases: one setup solve, then 3 cold solves (zero initial guess) and 3 warm
re-solves, timed, with the check off and on (two solvers, same mesh). Time-stepped
cases (viscoelastic, free surface): 5 steps; the first is not timed. The true error
is ||p - p_ref|| against a solve at tolerance 1e-10 (static and free surface: the
same mesh and step; viscoelastic: a separate run at 1e-10, so the error is
accumulated over the steps), measured against the same reference part (dynamic or
total) the estimate chose. The estimate is also timed directly after each solve.
"""
import time
import warnings

import numpy as np
import sympy

import underworld3 as uw
from underworld3.utilities import pressure_error as pe

params = uw.Params(uw_case="box", uw_first_tight=0)
CASE = params.uw_case
warnings.simplefilter("ignore")

TIMES = {"report": []}
_report = pe.report_pressure_error


def timed_report(solver):
    t = time.perf_counter()
    _report(solver)
    TIMES["report"].append(time.perf_counter() - t)


pe.report_pressure_error = timed_report


def free_slip_box(stokes, dim):
    walls = (("Left", 0), ("Right", 0), ("Bottom", 1), ("Top", 1)) if dim == 2 else \
        (("Left", 0), ("Right", 0), ("Front", 1), ("Back", 1), ("Bottom", 2), ("Top", 2))
    for wall, axis in walls:
        cond = [None] * dim
        cond[axis] = 0.0
        stokes.add_dirichlet_bc(tuple(cond), wall)


def make(mesh, tag, tolerance=None, check=True):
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


def true_error(loose, reference, relative_to):
    a = np.asarray(loose.p.array).reshape(-1).copy()
    b = np.asarray(reference.p.array).reshape(-1).copy()
    if loose.petsc_use_pressure_nullspace:
        a -= a.mean()
        b -= b.mean()
    part = b
    if relative_to == "dynamic pressure":
        depth = pe._depth_coordinate(loose.mesh, np.asarray(loose.p.coords_nd).reshape(-1, loose.mesh.cdim))
        z = (2 * depth - depth.max() - depth.min()) / (depth.max() - depth.min())
        part = b - np.polynomial.legendre.legval(z, np.polynomial.legendre.legfit(z, b, 8))
    return float(np.linalg.norm(a - b) / np.linalg.norm(part))


def iterations(s):
    info = getattr(s, "_rotated_freeslip_info", None)
    if info:
        return f"{info.get('nonlinear_iterations', '?')}nl"
    return f"{s.snes.getIterationNumber()}/{s.snes.getLinearSolveIterations()}"


def timed_solve(s, **kwargs):
    t = time.perf_counter()
    s.solve(**kwargs)
    return time.perf_counter() - t


def static():
    mesh = mesh_for_case()
    off, on = make(mesh, "off", check=False), make(mesh, "on")
    ref = make(mesh, "ref", tolerance=1.0e-10, check=False)
    for s in (off, on, ref):
        s.solve(zero_init_guess=True)
    rows = {}
    for mode, kwargs in (("cold", dict(zero_init_guess=True)), ("warm", dict(zero_init_guess=False))):
        t_off, t_on, t_est, its = [], [], [], set()
        for _ in range(3):
            t_off.append(timed_solve(off, **kwargs))
            TIMES["report"].clear()
            t_on.append(timed_solve(on, **kwargs))
            t_est += TIMES["report"]
            its.add((iterations(off), iterations(on)))
        rows[mode] = (np.median(t_off), np.median(t_on), np.median(t_est), its)
    est, rel = on.pressure_error_estimate, on.pressure_error_relative_to
    true = true_error(on, ref, rel) if est is not None else float("nan")
    out(mesh, rows, [(est, true, rel, on.pressure_error_skipped)])


def stepped():
    nsteps, dt = 5, 0.01
    if CASE == "free_surface":
        runs = {}
        for check in (False, True):
            mesh = mesh_for_case()
            s, ref = make(mesh, f"s{int(check)}", check=check), make(mesh, f"r{int(check)}", tolerance=1.0e-10, check=False)
            times, ests, its = [], [], set()
            for k in range(nsteps):
                TIMES["report"].clear()
                t = timed_solve(s, zero_init_guess=(k == 0))
                ref.solve(zero_init_guess=(k == 0))
                if k:
                    times.append((t, sum(TIMES["report"])))
                its.add(iterations(s))
                if check and s.pressure_error_estimate is not None:
                    ests.append((s.pressure_error_estimate, true_error(s, ref, s.pressure_error_relative_to),
                                 s.pressure_error_relative_to, None))
                elif check:
                    ests.append((None, float("nan"), None, s.pressure_error_skipped))
                c = np.asarray(mesh.X.coords).copy()
                vy = np.asarray(uw.function.evaluate(s.u.sym[1], c)).reshape(-1)
                c[:, 1] += 20 * dt * vy * c[:, 1]              # the bottom stays, the top moves most
                mesh.deform(c)
            runs[check] = (times, ests, its)
        rows = {"step": (np.median([t for t, _ in runs[False][0]]), np.median([t for t, _ in runs[True][0]]),
                         np.median([e for _, e in runs[True][0]]), {(str(runs[False][2]), str(runs[True][2]))})}
        out(mesh, rows, runs[True][1])
        return
    # viscoelastic: loose runs with the check off and on, and a reference run
    mesh = mesh_for_case()
    solvers = {"off": make(mesh, "off", check=False), "on": make(mesh, "on"),
               "ref": make(mesh, "ref", tolerance=1.0e-10, check=False)}
    times = {"off": [], "on": []}
    t_est, ests, its = [], [], set()
    for k in range(nsteps):
        for name, s in solvers.items():
            if params.uw_first_tight and name != "ref":
                s.tolerance = 1.0e-10 if k == 0 else 1.0e-4
            TIMES["report"].clear()
            t = timed_solve(s, zero_init_guess=(k == 0), timestep=dt)
            if k and name in times:
                times[name].append(t)
                if name == "on":
                    t_est += TIMES["report"]
        on = solvers["on"]
        its.add((iterations(solvers["off"]), iterations(on)))
        if on.pressure_error_estimate is not None:
            ests.append((on.pressure_error_estimate, true_error(on, solvers["ref"], on.pressure_error_relative_to),
                         on.pressure_error_relative_to, None))
        else:
            ests.append((None, float("nan"), None, on.pressure_error_skipped))
    rows = {"step": (np.median(times["off"]), np.median(times["on"]), np.median(t_est), its)}
    out(mesh, rows, ests)


def out(mesh, rows, ests):
    n = uw.discretisation.MeshVariable("Pcount", mesh, 1, degree=1).coords.shape[0]
    for mode, (t_off, t_on, t_est, its) in rows.items():
        print(f"BENCH {CASE} {mode} pnodes={n} off={t_off:.4f} on={t_on:.4f} est={t_est:.4f} "
              f"est_pct={100 * t_est / t_off:.1f} its={sorted(its)}", flush=True)
    for k, (est, true, rel, skipped) in enumerate(ests):
        if est is None:
            print(f"BENCHE {CASE} {k} skipped={skipped}", flush=True)
        else:
            print(f"BENCHE {CASE} {k} est={est:.3e} true={true:.3e} ratio={(est / true if true > 0 else float("nan")):.2f} rel={rel} "
                  f"warn={est > pe.PRESSURE_ERROR_WARNING_THRESHOLD}", flush=True)


if CASE in ("viscoelastic", "free_surface"):
    stepped()
else:
    static()
