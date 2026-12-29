"""#1450 benchmarks: run on the base build and on the branch, the same command.

usage: b1450.py <case> [route] [n] [drop]
  drop  <standard|rotated> <n> <d>  annulus, power-law exponent n, load drops by d:
         error of the default re-solve (and of an explicit warm one) against a tight
         cold solve of the dropped load; steps, linear its, time, started_from_zero
  steps <standard|rotated>          ordinary time stepping: 12 solves, the load and the
         viscosity change by a few % each step; per step: steps, its, time, a checksum
  ve                                viscoelastic run, 8 steps, load drops 10x at step 4
  cost  <standard|rotated>          time of one residual evaluation, for scale
  calibrate                         stress quartiles at load 1 (to set TAU_Y)
  loss  <route> <n3|yield> <drop|reverse|steps> [d]   default, explicit warm and
         explicit zero after a moderate drop or a reversal, or 12 nonlinear steps
MPI-safe: every norm is global, every print is rank 0."""
import sys, time, json, numpy as np, sympy
import underworld3 as uw

CASE = sys.argv[1]
ROUTE = sys.argv[2] if len(sys.argv) > 2 else "standard"
N = float(sys.argv[3]) if len(sys.argv) > 3 and CASE != "loss" else 1.0
D = float(sys.argv[4]) if len(sys.argv) > 4 and CASE != "loss" else 10.0
uw.pprint(f"uw3: {uw.__file__}  np={uw.mpi.size}  case={CASE} route={ROUTE} n={N} d={D}")


def gnorm(var, scale=1.0, ref=None):
    """Global 2-norm of scale*var - ref (MeshVariables), over owned entries."""
    if ref is None:
        vals = var.norm(1)
    else:
        diff = _work(var)
        diff.array[...] = scale * np.asarray(var.array) - np.asarray(ref.array)
        vals = diff.norm(1)
    vals = np.atleast_1d(np.asarray(vals, dtype=float))
    return float(np.sqrt(np.sum(vals ** 2)))


_WORK = {}


def _work(var):
    if var.name not in _WORK:
        _WORK[var.name] = uw.discretisation.MeshVariable(
            f"W_{var.name}", var.mesh, var.num_components, degree=var.degree)
    return _WORK[var.name]


def started(st):
    if getattr(st, "_rotated_freeslip_bcs", None):
        return (st._rotated_freeslip_info or {}).get("started_from_zero")
    return (getattr(st, "_convergence_reference", None) or {}).get("started_from_zero")


def its(st):
    if getattr(st, "_rotated_freeslip_bcs", None):
        i = st._rotated_freeslip_info
        return int(i["nonlinear_iterations"]), int(sum(i["ksp_its"]))
    return int(st.snes.getIterationNumber()), int(st.snes.getLinearSolveIterations())


import os
TAU_Y = float(os.environ.get("TAU_Y", "0.15"))   # yield stress for rheo="yield"; set it from the calibrate case (about the median stress at load 1)


def annulus(tag, n=1.0, rheo=None):
    mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.1)
    x, y = mesh.X
    r = sympy.sqrt(x**2 + y**2); th = sympy.atan2(y, x)
    v = uw.discretisation.MeshVariable(f"V{tag}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{tag}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    eta0 = uw.function.expression(rf"\eta_{{0,{tag}}}", sympy.Float(1.0), "viscosity")
    if rheo == "yield":
        E = st.strainrate
        e2 = sympy.sqrt(sum(E[i, j] ** 2 for i in range(2) for j in range(2)) / 2 + 1e-12)
        st.constitutive_model.Parameters.shear_viscosity_0 = 1 / (1 / eta0 + 2 * e2 / TAU_Y)
    elif n == 1.0:
        st.constitutive_model.Parameters.shear_viscosity_0 = eta0
    else:
        E = st.strainrate
        e2 = sympy.sqrt(sum(E[i, j] ** 2 for i in range(2) for j in range(2)) / 2 + 1e-8)
        st.constitutive_model.Parameters.shear_viscosity_0 = eta0 * e2 ** ((1 - n) / n)
    st.petsc_use_pressure_nullspace = True
    A = uw.function.expression(rf"A_{{{tag}}}", sympy.Float(1.0), "load")
    st.bodyforce = A * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th)
    st.add_dirichlet_bc((0.0, 0.0), "Lower")
    if ROUTE == "rotated":
        st.add_rotated_freeslip_bc(0.0, "Upper")
    else:
        st.add_dirichlet_bc((0.0, 0.0), "Upper")
    return st, v, p, A, eta0


def timed_solve(st, **kw):
    uw.mpi.comm.Barrier()
    t0 = time.perf_counter()
    st.solve(**kw)
    uw.mpi.comm.Barrier()
    return time.perf_counter() - t0


if CASE == "drop":
    # reference: a tight cold solve at the dropped load, in its own solver
    ref, vr, pr, Ar, _ = annulus("ref", N)
    Ar.sym = sympy.Float(1.0 / D)
    ref.tolerance = 1e-10
    ref.solve(zero_init_guess=True)
    for mode in ("default", "explicit_warm"):
        st, v, p, A, _ = annulus(mode, N)
        st.tolerance = 1e-4
        st.solve()
        U0 = np.asarray(v.array).copy(); P0 = np.asarray(p.array).copy()
        A.sym = sympy.Float(1.0 / D)
        kw = {} if mode == "default" else dict(zero_init_guess=False)
        dt = timed_solve(st, **kw)
        err = gnorm(v, 1.0, vr) / gnorm(vr)
        perr = gnorm(p, 1.0, pr) / gnorm(pr)
        k, l = its(st)
        uw.pprint("ROW " + json.dumps(dict(case="drop", route=ROUTE, n=N, d=D, mode=mode,
                  started_from_zero=started(st), steps=k, ksp=l, time=round(dt, 3),
                  err_v=float(f"{err:.3e}"), err_p=float(f"{perr:.3e}"),
                  reason=int(st.snes.getConvergedReason()) if not getattr(st, "_rotated_freeslip_bcs", None)
                  else bool(st._rotated_freeslip_info["converged"]))))

elif CASE == "steps":
    st, v, p, A, eta0 = annulus("steps", N)
    st.tolerance = 1e-5
    for k in range(12):
        A.sym = sympy.Float(1.0 + 0.05 * np.sin(k))
        eta0.sym = sympy.Float(1.0 + 0.03 * np.cos(k))
        dt = timed_solve(st)
        s, l = its(st)
        uw.pprint("ROW " + json.dumps(dict(case="steps", route=ROUTE, step=k,
                  started_from_zero=started(st), steps=s, ksp=l, time=round(dt, 3),
                  vnorm=f"{gnorm(v):.12e}", pnorm=f"{gnorm(p):.12e}")))

elif CASE == "ve":
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=0.1)
    v = uw.discretisation.MeshVariable("Vve", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable("Pve", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    cm = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
    cm.Parameters.shear_viscosity_0 = 1.0
    cm.Parameters.shear_modulus = 1.0
    st.constitutive_model = cm
    A = uw.function.expression(r"A_{ve}", sympy.Float(1.0), "load")
    x, y = mesh.X
    st.bodyforce = sympy.Matrix([0, -A * sympy.cos(sympy.pi * x)])
    st.add_dirichlet_bc((0.0, 0.0), "Bottom")
    st.add_dirichlet_bc((0.0, 0.0), "Top")
    st.add_dirichlet_bc((0.0, None), "Left")
    st.add_dirichlet_bc((0.0, None), "Right")
    for k in range(8):
        if k == 4:
            A.sym = sympy.Float(0.1)
        dt = timed_solve(st, timestep=0.1)
        s, l = its(st)
        uw.pprint("ROW " + json.dumps(dict(case="ve", step=k, started_from_zero=started(st),
                  steps=s, ksp=l, time=round(dt, 3),
                  vnorm=f"{gnorm(v):.12e}", pnorm=f"{gnorm(p):.12e}")))

elif CASE == "calibrate":
    # median and quartiles of the viscous stress invariant at load 1, linear
    st, v, p, A, _ = annulus("cal", 1.0)
    st.tolerance = 1e-8; st.solve()
    E = st.strainrate
    tau = 2 * sympy.sqrt(sum(E[i, j] ** 2 for i in range(2) for j in range(2)) / 2)
    vals = np.asarray(uw.function.evaluate(tau, np.asarray(p.coords))).ravel()
    allv = np.concatenate(uw.mpi.comm.allgather(vals))
    uw.pprint("ROW " + json.dumps(dict(case="calibrate", q25=float(np.percentile(allv, 25)),
              q50=float(np.percentile(allv, 50)), q75=float(np.percentile(allv, 75)),
              max=float(allv.max()))))

elif CASE == "loss":
    # usage: loss <route> <rheo: n3|yield> <kind: drop|reverse|steps> [d]
    # Looking for a case where starting from zero costs more than the warm start.
    RHEO = sys.argv[3]; KIND = sys.argv[4]; DD = float(sys.argv[5]) if len(sys.argv) > 5 else 2.0
    nexp = 3.0 if RHEO == "n3" else 1.0
    rh = "yield" if RHEO == "yield" else None
    if KIND == "steps":
        for mode in ("default", "explicit_warm"):
            st, v, p, A, eta0 = annulus(f"ls{mode}", nexp, rh)
            st.tolerance = 1e-5
            kw = {} if mode == "default" else dict(zero_init_guess=False)
            for k in range(12):
                A.sym = sympy.Float(1.0 + 0.05 * np.sin(k))
                eta0.sym = sympy.Float(1.0 + 0.03 * np.cos(k))
                dt = timed_solve(st, **kw)
                s_, l = its(st)
                uw.pprint("ROW " + json.dumps(dict(case="loss", route=ROUTE, rheo=RHEO, kind=KIND,
                          mode=mode, step=k, started_from_zero=started(st), steps=s_, ksp=l,
                          time=round(dt, 3), vnorm=f"{gnorm(v):.12e}", pnorm=f"{gnorm(p):.12e}")))
    else:
        new = -1.0 if KIND == "reverse" else 1.0 / DD
        ref, vr, pr, Ar, _ = annulus("lref", nexp, rh)
        Ar.sym = sympy.Float(new)
        ref.tolerance = 1e-9
        ref.solve(zero_init_guess=True)
        rk, rl = its(ref)
        uw.pprint("ROW " + json.dumps(dict(case="loss_ref", route=ROUTE, rheo=RHEO, kind=KIND,
                  d=DD, steps=rk, ksp=rl)))
        for mode in ("default", "explicit_warm", "explicit_zero"):
            st, v, p, A, _ = annulus(f"l{mode}", nexp, rh)
            st.tolerance = 1e-4
            st.solve()
            A.sym = sympy.Float(new)
            kw = {"default": {}, "explicit_warm": dict(zero_init_guess=False),
                  "explicit_zero": dict(zero_init_guess=True)}[mode]
            dt = timed_solve(st, **kw)
            err = gnorm(v, 1.0, vr) / gnorm(vr)
            perr = gnorm(p, 1.0, pr) / gnorm(pr)
            k, l = its(st)
            uw.pprint("ROW " + json.dumps(dict(case="loss", route=ROUTE, rheo=RHEO, kind=KIND,
                      d=DD, mode=mode, started_from_zero=started(st), steps=k, ksp=l,
                      time=round(dt, 3), err_v=float(f"{err:.3e}"), err_p=float(f"{perr:.3e}"),
                      reason=int(st.snes.getConvergedReason()) if not getattr(st, "_rotated_freeslip_bcs", None)
                      else bool(st._rotated_freeslip_info["converged"]))))

elif CASE == "cost":
    st, v, p, A, _ = annulus("cost", N)
    st.solve()
    gvec = st.dm.getGlobalVec(); F = gvec.duplicate()
    st.snes.computeFunction(gvec, F)
    uw.mpi.comm.Barrier(); t0 = time.perf_counter()
    for _ in range(20):
        st.snes.computeFunction(gvec, F); F.norm()
    uw.mpi.comm.Barrier()
    uw.pprint("ROW " + json.dumps(dict(case="cost", route=ROUTE,
              residual_ms=round(1e3 * (time.perf_counter() - t0) / 20, 3))))
    F.destroy(); st.dm.restoreGlobalVec(gvec)
