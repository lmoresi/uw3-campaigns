"""#1448 review: the estimate against the true pressure error (a default solver at 1e-11),
and a lumped variant (no mass solves) for comparison. Serial.
usage: acc1448.py <config>"""
import sys, json, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.utilities import pressure_error as PE

print("uw3:", uw.__file__, flush=True)
CFG = sys.argv[1]
_K = [0]
TOLS = (1e-3, 1e-4, 1e-5, 1e-6, 1e-7)


def mesh_for(cfg):
    if cfg.startswith("quad"):
        return uw.meshing.StructuredQuadBox(elementRes=(20, 20), minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), qdegree=3)
    if cfg.startswith("edge"):
        return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                                 cellSize=0.1, refinement=1, qdegree=3, regular=True)
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=0.1, refinement=1, qdegree=3)


def build(mesh, cfg, contrast, direct):
    _K[0] += 1
    k = _K[0]
    x, y = mesh.X
    disc = cfg.startswith("dgp") or cfg.startswith("quaddgp")
    vdeg, pdeg = (3, 2) if cfg.startswith("p2") else (2, 1)
    v = uw.discretisation.MeshVariable(f"V{k}", mesh, 2, degree=vdeg)
    p = uw.discretisation.MeshVariable(f"P{k}", mesh, 1, degree=pdeg, continuous=not disc)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    if cfg.startswith("smooth"):
        eta = sympy.exp(sympy.log(contrast) * y)
    elif cfg.startswith("incl"):
        eta = sympy.Piecewise((contrast, (x - 0.5) ** 2 + (y - 0.5) ** 2 < 0.04), (1.0, True))
    else:                                   # cut, edge, dgp, penalty, compr, free, hydro
        eta = sympy.Piecewise((contrast, x > 0.5), (1.0, True))
    st.constitutive_model.Parameters.shear_viscosity_0 = eta
    st.petsc_options["snes_type"] = "ksponly"
    f = -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)
    if cfg.startswith("hydro"):            # a large hydrostatic part, small dynamic part
        st.bodyforce = sympy.Matrix([[0, -1.0e3 + f]])
    else:
        st.bodyforce = sympy.Matrix([[0, f]])
    walls = [("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0))]
    if not cfg.startswith("free"):
        walls.append(("Top", (None, 0.0)))
    for w, c in walls:
        st.add_dirichlet_bc(c, w)
    nullspace = not (cfg.startswith("free") or cfg.startswith("compr"))
    if cfg.startswith("compr"):
        st.constraints = sympy.Matrix([st.div_u + p.sym[0] / 1.0e2])
    if cfg.startswith("penalty"):
        st.penalty = {"penalty": 10.0, "penalty1": 1.0, "penalty100": 100.0}[cfg]
    st.petsc_use_pressure_nullspace = nullspace
    if direct:                              # the reference: the default solver, tight
        st.check_pressure_error = False
        st.tolerance = 1e-11
    return st, v, p, nullspace


def reference_norm(st, pvals, nullspace):
    """The module's reference: dynamic pressure where the mesh has a depth direction
    and the dynamic part is resolved, else total."""
    q = pvals - pvals.mean() if nullspace else pvals.copy()
    total = np.linalg.norm(q)
    depth = PE._depth_coordinate(st.mesh, np.asarray(st.p.coords_nd).reshape(-1, 2))
    dyn = PE._depth_profile_removed(q, depth)
    dn = np.linalg.norm(dyn)
    return (dn, "dynamic") if dn > float(st.tolerance) * total else (total, "total")


def lumped(st):
    """M1_lumped^-1 Me_lumped M1_lumped^-1 r_p, with the same reference."""
    from underworld3.utilities.rotated_bc import _gather_fields_to_global
    pis, pdm = st._subdict["pressure"]
    X = _gather_fields_to_global(st)
    F = X.duplicate()
    st.snes.computeFunction(X, F)
    r = F.getSubVector(pis).copy()
    masses = st._pressure_error_mass
    M1 = PE._assembled_mass(masses.plain)
    Me = PE._assembled_mass(masses.viscous)
    local = st.p.vec.duplicate()
    pdm.globalToLocal(r, local)
    rl = local.getArray().copy()
    def to_g(dm, vals):
        local.setArray(vals); g = dm.createGlobalVec(); dm.localToGlobal(local, g); return g
    def to_l(dm, g):
        dm.globalToLocal(g, local); return local.getArray().copy()
    ones1 = to_g(masses.plain.dm, np.ones_like(rl)); d1 = ones1.duplicate(); M1.mult(ones1, d1)
    onese = to_g(masses.viscous.dm, np.ones_like(rl)); de = onese.duplicate(); Me.mult(onese, de)
    d1l, del_ = to_l(masses.plain.dm, d1), to_l(masses.viscous.dm, de)
    zl = rl * del_ / d1l ** 2
    zg = to_g(pdm, zl).getArray().copy()
    if st.petsc_use_pressure_nullspace:
        zg -= zg.mean()
    return np.linalg.norm(zg)


if CFG == "cost":
    import time
    for label, mk in (("2d cell .05 ref 1", lambda: uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.05, refinement=1, qdegree=3)),
                      ("3d cell .15", lambda: uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0., 0.), maxCoords=(1., 1., 1.), cellSize=0.15, qdegree=3))):
        m = mk(); d = m.dim
        X = m.X
        v = uw.discretisation.MeshVariable(f"Vc{d}", m, d, degree=2)
        p = uw.discretisation.MeshVariable(f"Pc{d}", m, 1, degree=1)
        st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
        st.constitutive_model = uw.constitutive_models.ViscousFlowModel
        st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1e3, X[0] > 0.5), (1.0, True))
        g = [0] * d; g[-1] = -sympy.sin(sympy.pi * X[0]) * sympy.cos(sympy.pi * X[-1])
        st.bodyforce = sympy.Matrix([g])
        names = ("Left", "Right", "Bottom", "Top") if d == 2 else ("Left", "Right", "Front", "Back", "Bottom", "Top")
        for w in names:
            st.add_dirichlet_bc(0.0 if False else tuple(0.0 for _ in range(d)), w)
        st.check_pressure_error = False
        t0 = time.perf_counter(); st.solve(zero_init_guess=True); ts = time.perf_counter() - t0
        t0 = time.perf_counter(); e1 = PE.estimate_pressure_error(st); t1 = time.perf_counter() - t0
        t0 = time.perf_counter(); e2 = PE.estimate_pressure_error(st); t2 = time.perf_counter() - t0
        st.solve(); t0 = time.perf_counter(); st.solve(); tw = time.perf_counter() - t0
        print(json.dumps(dict(cfg="cost", mesh=label, n_p=int(st.p.vec.getSize()), solve_s=round(ts, 2),
                              warm_solve_s=round(tw, 3), first_estimate_s=round(t1, 2), later_estimate_s=round(t2, 3),
                              est=e1[0])), flush=True)
    sys.exit()
contrasts = {"smooth": (1e2, 1e4), "incl": (1e3,), "compr": (1e2, 1e4), "free": (1e2, 1e4),
             "hydro": (1e2, 1e4), "penalty": (1e2, 1e4), "penalty1": (1e2, 1e4), "penalty100": (1e2, 1e4),
             "dgp": (1e2, 1e4), "quad": (1e2, 1e4), "quaddgp": (1e2, 1e4), "p2": (1e2, 1e4)}.get(CFG, (1e2, 1e4, 1e6))
mesh = mesh_for(CFG)
for c in contrasts:
    sr, vr, pr, ns = build(mesh, CFG, c, True)
    sr.solve(zero_init_guess=True)
    pref = np.asarray(pr.array).ravel().copy()
    s2, v2, p2, _ = build(mesh, CFG, c, True); s2.tolerance = 1e-12; s2.solve(zero_init_guess=True)
    q2 = np.asarray(p2.array).ravel() - pref
    if ns: q2 = q2 - q2.mean()
    print(json.dumps(dict(cfg=CFG, contrast=c, ref_check_1e11_vs_1e12=float(np.linalg.norm(q2) / reference_norm(s2, pref, ns)[0]),
                          ref_converged=bool(sr._last_solve_converged))), flush=True)
    for tol in TOLS:
        st, v, p, ns = build(mesh, CFG, c, False)
        st.tolerance = tol
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            st.solve(zero_init_guess=True)
        warned = any("pressure error" in str(w.message) for w in caught)
        pv = np.asarray(p.array).ravel()
        e = pv - pref
        if ns:
            e = e - e.mean()
        refn, kind = reference_norm(st, pref, ns)
        true = float(np.linalg.norm(e) / refn)
        est = st.pressure_error_estimate
        print(json.dumps(dict(cfg=CFG, contrast=c, tol=tol, true=true, est=est, skipped=st.pressure_error_skipped,
                              ratio=(est / true) if true > 0 and est is not None else None,
                              rel_to=st.pressure_error_relative_to, ref_kind=kind, warned=warned,
                              converged=bool(st._last_solve_converged),
                              its=int(st.snes.getLinearSolveIterations()),
                              false_alarm=bool(warned and true < 3e-3),
                              missed=bool((not warned) and true > 1e-2 and bool(st._last_solve_converged)))), flush=True)
