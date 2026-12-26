"""#1450 (Louis's question): the warm-start reference, by emulation in a driver.
today : F_ref = max(||F(x0)||, ||F(0)||)                         (development)
A     : F_ref = ||F(0)|| plus floor min(1e-9, rtol)*max(F0, Fx0), PETSc's own rtol off
A-naive (standard route only): A's reference, PETSc's rtol left on (item 2)
B     : when ||F(x0)|| > ||F(0)||, start from zero (zero_init_guess=True), default rule
Standard route: A and A-naive patch _apply_convergence_reference on the instance (the
library code with the reference changed). Rotated route: A through the loop's tolerance,
exact there (its test is its own, rtol*ref + atol, no PETSc relative test).
q3: n = 3, drop 10, standard route: a fresh user's first solve at the reduced load, and today's error against a tight solve. usage: q3.py [cap]"""
import sys, json, time, types
import numpy as np, sympy, underworld3 as uw
import underworld3.cython.generic_solvers as G

print("uw3:", uw.__file__, flush=True)
ROUTE, CASE = "standard", "q3"
CAP = len(sys.argv) > 1 and sys.argv[1] == "cap"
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



def stats(st, v, p, dt):
    r = report(st)
    return dict(conv=r["conv"], newton=r["newton"], fn_over_F0=(r["fnorm"] / r["F0"]) if r["F0"] else None,
                reason=r["reason"], t=round(dt, 2))

def solve(st, **kw):
    t0 = time.perf_counter(); st.solve(**kw); return time.perf_counter() - t0

tag = "pl3" + ("-cap" if CAP else "")
# 1. a fresh user at L = 0.1: new solver, default tolerance and options
for maxit in (None, 200):
    st, v, p, P = build("pl3"); P["L"].sym = sympy.Float(0.1)
    if maxit: st.petsc_options["snes_max_it"] = maxit
    dt = solve(st)
    print(json.dumps(dict(case=tag, what=f"fresh user L=0.1 max_it={maxit or 50}", **stats(st, v, p, dt))), flush=True)
    if maxit: uf, qf = arr(v, p); fresh_conv = report(st)["conv"]
# 2. tight references: (a) continuation L=1 -> 0.1 at tol 1e-9, max_it 200; (b) fresh cold at tol 1e-9, max_it 200
refs = {}
st, v, p, P = build("pl3"); st.solve()
P["L"].sym = sympy.Float(0.1); st.tolerance = 1e-9; st.petsc_options["snes_max_it"] = 200
dt = solve(st, zero_init_guess=False)
refs["continuation"] = (arr(v, p), report(st)["conv"])
print(json.dumps(dict(case=tag, what="tight via continuation", **stats(st, v, p, dt))), flush=True)
st, v, p, P = build("pl3"); P["L"].sym = sympy.Float(0.1); st.tolerance = 1e-9; st.petsc_options["snes_max_it"] = 200
dt = solve(st)
refs["cold"] = (arr(v, p), report(st)["conv"])
print(json.dumps(dict(case=tag, what="tight cold", **stats(st, v, p, dt))), flush=True)
(uc, qc), _ = refs["continuation"]; (ud, qd), _ = refs["cold"]
print(json.dumps(dict(case=tag, what="tight refs agree", du=rel(ud, uc), dp=rel(qd, qc))), flush=True)
# 3. today: old state at L=1 (cold, default), warm at L=0.1 by the default rule
st, v, p, P = build("pl3"); st.solve()
P["L"].sym = sympy.Float(0.1)
dt = solve(st)
u, q = arr(v, p)
print(json.dumps(dict(case=tag, what="today warm", err_u_vs_cont=rel(u, uc), err_p_vs_cont=rel(q, qc),
                      err_u_vs_cold=rel(u, ud), **stats(st, v, p, dt))), flush=True)
# 4. B / fresh user at max_it 200 against the reference
print(json.dumps(dict(case=tag, what="fresh user max_it=200 vs tight", conv=fresh_conv,
                      err_u_vs_cont=rel(uf, uc), err_p_vs_cont=rel(qf, qc))), flush=True)
