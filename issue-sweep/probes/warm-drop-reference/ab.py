"""#1450 (Louis's question): the warm-start reference, by emulation in a driver.
today : F_ref = max(||F(x0)||, ||F(0)||)                         (development)
A     : F_ref = ||F(0)|| plus floor min(1e-9, rtol)*max(F0, Fx0), PETSc's own rtol off
A-naive (standard route only): A's reference, PETSc's rtol left on (item 2)
B     : when ||F(x0)|| > ||F(0)||, start from zero (zero_init_guess=True), default rule
Standard route: A and A-naive patch _apply_convergence_reference on the instance (the
library code with the reference changed). Rotated route: A through the loop's tolerance,
exact there (its test is its own, rtol*ref + atol, no PETSc relative test).
usage: ab.py <route: standard|rotated> <case>"""
import sys, json, time, types
import numpy as np, sympy, underworld3 as uw
import underworld3.cython.generic_solvers as G

print("uw3:", uw.__file__, flush=True)
ROUTE, CASE = sys.argv[1], sys.argv[2]
CAP = len(sys.argv) > 3 and sys.argv[3] == "cap"
mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.1)
x, y = mesh.X
r = sympy.sqrt(x**2 + y**2)
th = sympy.atan2(y, x)
_K = [0]


def build(model, L0=1.0, E0=1.0, D0=1e-1, tauy=0.02, datum=None):
    _K[0] += 1
    k = _K[0]
    v = uw.discretisation.MeshVariable(f"V{k}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{k}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    L = uw.function.expression(rf"L_{{{k}}}", sympy.Float(L0), "load")
    E = uw.function.expression(rf"E_{{{k}}}", sympy.Float(E0), "viscosity factor")
    D = uw.function.expression(rf"D_{{{k}}}", sympy.Float(D0), "yield smoothing")
    e = st.strainrate
    e2 = sum(e[i, j] ** 2 for i in range(2) for j in range(2)) / 2
    if model == "lin":
        eta = E
    elif model.startswith("pl"):
        n = int(model[2:])
        eta_pl = E * (e2 + 1e-14) ** (sympy.Rational(1, 2) * (sympy.Rational(1, n) - 1))
        eta = 1 / (1 / eta_pl + 1 / (1e3 * E)) if CAP else eta_pl     # a viscosity cap, 1e3
    elif model == "yield":
        eta = 1 / (1 / E + 2 * sympy.sqrt(e2 + D**2) / tauy)
    st.constitutive_model.Parameters.shear_viscosity_0 = eta
    st.petsc_use_pressure_nullspace = True
    st.bodyforce = (0 if datum is not None else L) * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th)
    st.add_dirichlet_bc((0.0, 0.0), "Lower")
    if model != "lin":              # direct for the nonlinear cases (the iterative route ground)
        if ROUTE == "rotated":
            st._rotated_use_lu = True
        else:
            st.petsc_options["pc_type"] = "lu"
            st.petsc_options["pc_factor_mat_solver_type"] = "mumps"
    if ROUTE == "rotated":
        st.add_rotated_freeslip_bc(0.0 if datum is None else L * datum * sympy.cos(2 * th), "Upper")
    else:
        st.add_dirichlet_bc((0.0, 0.0), "Upper")
    return st, v, p, dict(L=L, E=E, D=D)


def patched_apply(variant):
    def _apply(self, gvec):
        ksp = self.snes.getKSP()
        saved = (self.snes.getTolerances(), ksp.getTolerances())
        rtol, atol, _s, _m = saved[0]
        F = gvec.duplicate()
        self.snes.computeFunction(gvec, F)
        F_x0 = F.norm()
        F.destroy()
        F_0 = self._reference_residual(gvec)
        if self._resolved_reference_rule() == "stationary":
            F_ref, fl = F_0, min(1e-9, rtol) * max(F_0, F_x0)
        else:
            F_ref, fl = max(F_x0, F_0), 0.0
        target = max(rtol * F_ref + fl, atol)
        if target == 0.0:
            target = np.finfo(float).tiny
        self.snes.setTolerances(atol=target)
        if variant == "A":
            self.snes.setTolerances(rtol=0.0)
        floor = None
        if not self._user_sets_outer_ksp_rtol() and self._install_linear_floor_test(ksp):
            floor = G._LINEAR_TARGET_FRACTION * target
        self._linear_floor = floor
        self._convergence_reference = {"F_x0": F_x0, "F_0": F_0, "F_ref": F_ref,
                                       "target": target, "linear_floor": floor}
        return saved
    return _apply


def report(st):
    if ROUTE == "rotated":
        i = st._rotated_freeslip_info
        return dict(conv=bool(i["converged"]), newton=int(i["nonlinear_iterations"]),
                    lin=int(sum(i["ksp_its"])), Fx0=float(i["rnorm0"]),
                    F0=float(i["fnorm_rest"]) if i["fnorm_rest"] is not None else None,
                    ref=float(i["ref"] or 0), fnorm=float(i["rnorm"]))
    c = st._convergence_reference
    return dict(conv=bool(st.snes.getConvergedReason() > 0), newton=int(st.snes.getIterationNumber()),
                lin=int(st.snes.getLinearSolveIterations()), Fx0=float(c["F_x0"]), F0=float(c["F_0"]),
                target=float(c["target"]), reason=int(st.snes.getConvergedReason()),
                fnorm=float(st.snes.getConvergenceHistory()[0][-1]) if len(st.snes.getConvergenceHistory()[0]) else None,
                tols=[float(t) for t in st.snes.getTolerances()])


def arr(v, p):
    q = np.asarray(p.array).ravel()
    return np.asarray(v.array).ravel().copy(), (q - q.mean()).copy()


def rel(a, b):
    nb = np.linalg.norm(b)
    return float(np.linalg.norm(a - b) / nb) if nb > 0 else float("nan")


def run(case, model, p0, p1, **kw):
    """Old state at p0 (cold, default), then the problem at p1 by each rule."""
    st, v, p, P = build(model, **kw)
    for key, val in p0.items():
        P[key].sym = sympy.Float(val)
    st.solve()
    old_rep = report(st)
    U0, Q0 = np.asarray(v.array).copy(), np.asarray(p.array).copy()
    uold, _ = arr(v, p)
    for key, val in p1.items():
        P[key].sym = sympy.Float(val)
    # reference: a fresh solver at p1, tight, cold
    sr, vr, pr, Pr = build(model, **kw)
    for key, val in {**p0, **p1}.items():
        Pr[key].sym = sympy.Float(val)
    sr.tolerance = 1e-9
    if ROUTE == "standard":
        sr.petsc_options["snes_max_it"] = 100
    sr.solve()
    ref_conv = report(sr)["conv"]
    ur, qr = arr(vr, pr)
    zero_answer = np.linalg.norm(ur) <= 1e-12 * max(np.linalg.norm(uold), 1e-300)

    def one(rule):
        v.array[...] = U0
        p.array[...] = Q0
        st.tolerance = 1e-4
        if "_apply_convergence_reference" in st.__dict__:
            del st._apply_convergence_reference
        zig = False
        if rule == "B":
            zig = True
        elif rule in ("A", "A-naive") and ROUTE == "standard":
            st._apply_convergence_reference = types.MethodType(patched_apply(rule), st)
        elif rule == "A":                 # rotated: through the loop's tolerance
            t = today_rep
            F0 = t["F0"] or 0.0
            st.tolerance = (1e-4 * F0 + 1e-9 * max(F0, t["Fx0"])) / t["ref"]
        t0 = time.perf_counter()
        st.solve(zero_init_guess=zig)
        dt = time.perf_counter() - t0
        rep = report(st)
        u, q = arr(v, p)
        if zero_answer:
            eu, eq = float(np.linalg.norm(u) / np.linalg.norm(uold)), float("nan")
        else:
            eu, eq = rel(u, ur), rel(q, qr)
        if "_apply_convergence_reference" in st.__dict__:
            del st._apply_convergence_reference
        return dict(rule=rule, err_u=eu, err_p=eq, t=round(dt, 3), **rep)

    today_rep = None
    rows = []
    for rule in ("today", "A", "A-naive", "B"):
        if rule == "A-naive" and ROUTE == "rotated":
            continue
        out = one(rule)
        if rule == "today":
            today_rep = out
        rows.append(out)
    trig = (today_rep["F0"] is not None) and today_rep["Fx0"] > (today_rep["F0"] or 0.0)
    for o in rows:
        print(json.dumps(dict(route=ROUTE, case=case + ("-cap" if CAP else ""), model=model, B_triggers=bool(trig),
                              old_conv=old_rep["conv"], old_newton=old_rep["newton"],
                              ref_conv=ref_conv, **o)), flush=True)


if CASE == "debug":
    run("drop1e2", "lin", {}, {"L": 1e-2})
elif CASE == "linear":
    run("drop1e2", "lin", {}, {"L": 1e-2})
    run("drop1e4", "lin", {}, {"L": 1e-4})
    run("drop-to-zero", "lin", {}, {"L": 0.0})
    run("visc1e2", "lin", {}, {"E": 1e2})
    run("visc1e4", "lin", {}, {"E": 1e4})
elif CASE == "pl3":
    run("pl3-drop10", "pl3", {}, {"L": 0.1})
elif CASE == "pl5":
    run("pl5-drop10", "pl5", {}, {"L": 0.1})
elif CASE == "yield":
    run("yield-drop10", "yield", {}, {"L": 0.1})
elif CASE == "sharpen1":
    run("yield-sharpen-0.1to0.01", "yield", {"D": 1e-1}, {"D": 1e-2})
elif CASE == "sharpen2":
    run("yield-sharpen-0.01to0.001", "yield", {"D": 1e-2}, {"D": 1e-3})
elif CASE == "datum":
    # item 3: flow driven only by a wall datum (rotated): F(0) without the datum is 0
    run("datum-drop10", "lin", {}, {"L": 0.1}, datum=0.1)
