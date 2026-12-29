"""#1450: four rules for a default warm start, side by side (probe only; C and C'
are not on the branch).
  A   development: keep the old field, target rtol*max(||F(x0)||, ||F(0)||)
  B   the branch: start from zero when ||F(x0)|| > ||F(0)|| > 0
  C   keep the old field, target rtol*min(||F(x0)||, ||F(0)||)
  Cp  keep the old field, target rtol*||F(0)|| (the issue's proposal; H8's 'keep')
On the rotated route C and Cp need the probe line in the installed rotated_bc.py
(solver._probe_rule picks the reference); run probe_rotated.sh first.
usage: rules1450.py <case> <route> [args]
  drop  <route> <rheo: n1|n3|yield> <d|reverse> [tau]
  steps <route> <rheo> [tau]          12 ordinary solves, load and viscosity change a few %
  hyield <ys> <emin> <cap>            H8's yielding box, its sequence of 12 loads
  convect <gamma> <dt>                H8's moving anomaly, 12 steps
Each solve: ROW json with rule, newton steps, krylov its, failure, started_from_zero,
error against a tight cold solve. Serial."""
import sys, json, warnings, numpy as np, sympy
import underworld3 as uw
warnings.filterwarnings("ignore")
CASE = sys.argv[1]
print("uw3:", uw.__file__, sys.argv[1:], flush=True)
RULES = ("A", "B", "C", "Cp")
E = uw.function.expression


def apply_rule(s, rule):
    s._probe_rule = rule
    if rule == "B":
        return
    s._may_start_from_zero = False
    if rule == "A":
        return
    old = s._apply_convergence_reference

    def new(gvec):
        saved = old(gvec)
        c = s._convergence_reference
        if s._start_from_zero_if_worse and c["F_0"] > 0:
            ref = min(c["F_x0"], c["F_0"]) if rule == "C" else c["F_0"]
            if ref > 0:
                t = max(saved[0][0] * ref, saved[0][1])
                s.snes.setTolerances(rtol=1e-300, atol=t)
                if s._linear_floor:
                    s._linear_floor *= t / c["target"]
                c["target"] = t
        return saved
    s._apply_convergence_reference = new


def rotated(s):
    return bool(getattr(s, "_rotated_freeslip_bcs", None))


def stats(s):
    if rotated(s):
        i = s._rotated_freeslip_info
        return int(i["nonlinear_iterations"]), int(sum(i["ksp_its"])), (not i["converged"]), bool(i.get("started_from_zero"))
    c = getattr(s, "_convergence_reference", None) or {}
    return (int(s.snes.getIterationNumber()), int(s.snes.getLinearSolveIterations()),
            s.snes.getConvergedReason() < 0, bool(c.get("started_from_zero")))


def err(u, U):
    a, b = np.asarray(u.data), np.asarray(U)
    n = np.linalg.norm(b)
    return float(np.linalg.norm(a - b) / n) if n > 0 else float(np.linalg.norm(a))


def row(**kw):
    print("ROW " + json.dumps(kw), flush=True)


def annulus(route, rheo, tau, tol):
    mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.1)
    x, y = mesh.X
    r = sympy.sqrt(x**2 + y**2); th = sympy.atan2(y, x)
    A = E(r"A_{rl}", 1.0, "load", _unique_name_generation=True)
    eta0 = E(r"\eta_{rl}", 1.0, "visc", _unique_name_generation=True)

    def make(t=tol):
        st = uw.systems.Stokes(mesh)
        st.tolerance = t
        st.constitutive_model = uw.constitutive_models.ViscousFlowModel
        Ed = st.strainrate
        e2 = sympy.sqrt(sum(Ed[i, j] ** 2 for i in range(2) for j in range(2)) / 2 + 1e-8)
        if rheo == "n3":
            st.constitutive_model.Parameters.shear_viscosity_0 = eta0 * e2 ** (-2.0 / 3.0)
        elif rheo == "yield":
            st.constitutive_model.Parameters.shear_viscosity_0 = 1 / (1 / eta0 + 2 * e2 / tau)
        else:
            st.constitutive_model.Parameters.shear_viscosity_0 = eta0
        st.petsc_use_pressure_nullspace = True
        st.bodyforce = A * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th)
        st.add_dirichlet_bc((0.0, 0.0), "Lower")
        if route == "rotated":
            st.add_rotated_freeslip_bc(0.0, "Upper")
        else:
            st.add_dirichlet_bc((0.0, 0.0), "Upper")
        return st
    return make, A, eta0


if CASE in ("drop", "steps"):
    route, rheo = sys.argv[2], sys.argv[3]
    if CASE == "drop":
        kind = sys.argv[4]; tau = float(sys.argv[5]) if len(sys.argv) > 5 else 0.04
    else:
        kind = "steps"; tau = float(sys.argv[4]) if len(sys.argv) > 4 else 0.04
    make, A, eta0 = annulus(route, rheo, tau, 1e-4)
    S = {}
    for rule in RULES:
        S[rule] = make(); apply_rule(S[rule], rule)
    tight = make(1e-9)
    if CASE == "drop":
        loads = [1.0, -1.0 if kind == "reverse" else 1.0 / float(kind)]
        visc = [1.0, 1.0]
    else:
        loads = [1.0 + 0.05 * np.sin(k) for k in range(12)]
        visc = [1.0 + 0.03 * np.cos(k) for k in range(12)]
    for k, (a, e) in enumerate(zip(loads, visc)):
        A.sym, eta0.sym = float(a), float(e)
        tight.solve(zero_init_guess=True)
        U = np.asarray(tight.u.data).copy(); tf = stats(tight)[2]
        for rule, s in S.items():
            s.solve()
            n, l, f, z = stats(s)
            if k:
                row(case=CASE, route=route, rheo=rheo, kind=kind, tau=tau, k=k, rule=rule,
                    newton=n, krylov=l, fail=f, from_zero=z, err=err(s.u, U), tight_fail=tf)

elif CASE == "hyield":
    ys, emin, cap = float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.12, qdegree=3)
    X = mesh.X; amp = E("amp_h", 1.0, "l", _unique_name_generation=True)

    def make(tol=1e-5):
        s = uw.systems.Stokes(mesh); s.tolerance = tol
        s.constitutive_model = uw.constitutive_models.ViscoPlasticFlowModel; P = s.constitutive_model.Parameters
        P.shear_viscosity_0 = 1.0; P.yield_stress = ys; P.shear_viscosity_min = emin
        s.bodyforce = amp * sympy.Matrix([0, sympy.sin(2 * sympy.pi * X[0]) * sympy.cos(sympy.pi * X[1])])
        s.add_essential_bc((0., 0.), "Bottom"); s.add_essential_bc((0., None), "Left"); s.add_essential_bc((0., None), "Right")
        s.petsc_options["snes_max_it"] = cap
        return s
    S = {}
    for rule in RULES:
        S[rule] = make(); apply_rule(S[rule], rule)
    tight = make(1e-9); tight.petsc_options["snes_max_it"] = 200
    for k, a in enumerate((1, .45, .4, .2, 1, .6, .3, 1, -.5, -.5, 1, .4)):
        amp.sym = float(a)
        tight.solve(zero_init_guess=True)
        tf = tight.snes.getConvergedReason() < 0
        if tf:   # the tight cold solve failed: polish the best converged answer instead
            good = next((s for s in S.values() if s.snes.getConvergedReason() > 0), None)
        U = None
        res = {}
        for rule, s in S.items():
            s.solve(); res[rule] = stats(s)
        if tf:
            ok = [r for r in RULES if not res[r][2]]
            if ok:
                tight.u.data[...] = S[ok[0]].u.data; tight.solve(zero_init_guess=False)
        U = np.asarray(tight.u.data).copy(); tf2 = tight.snes.getConvergedReason() < 0
        for rule, s in S.items():
            n, l, f, z = res[rule]
            if k:
                row(case="hyield", ys=ys, emin=emin, cap=cap, amp=a, k=k, rule=rule, newton=n, krylov=l,
                    fail=f, from_zero=z, err=err(s.u, U), tight_fail=bool(tf and tf2))

elif CASE == "convect":
    g, dt = float(sys.argv[2]), float(sys.argv[3])
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.08, qdegree=3)
    X = mesh.X; t = E(r"\psi_{rl}", 0.0, "centre angle", _unique_name_generation=True)
    c = (0.5 + 0.25 * sympy.cos(t), 0.45 + 0.2 * sympy.sin(t))
    T = sympy.exp(-((X[0] - c[0]) ** 2 + (X[1] - c[1]) ** 2) / 0.015)

    def make(tol=1e-4):
        s = uw.systems.Stokes(mesh); s.tolerance = tol; s.constitutive_model = uw.constitutive_models.ViscousFlowModel
        s.constitutive_model.Parameters.shear_viscosity_0 = sympy.exp(-g * T); s.bodyforce = sympy.Matrix([0, T])
        s.add_essential_bc((0., 0.), "Bottom"); s.add_essential_bc((0., None), "Left"); s.add_essential_bc((0., None), "Right")
        return s
    S = {}
    for rule in RULES:
        S[rule] = make(); apply_rule(S[rule], rule)
    tight = make(1e-9)
    for k in range(12):
        t.sym = dt * k
        tight.solve(zero_init_guess=True); U = np.asarray(tight.u.data).copy()
        for rule, s in S.items():
            s.solve(); n, l, f, z = stats(s)
            if k:
                row(case="convect", gamma=g, dt=dt, k=k, rule=rule, newton=n, krylov=l, fail=f, from_zero=z, err=err(s.u, U))
