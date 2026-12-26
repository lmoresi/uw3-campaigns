"""Row 6 (C1): a warm start after the load drops, judged against the old field.
usage: drop.py <route: rotated|standard> <case: linear|ve|datum> [cellSize]
linear: cold solve at load 1, then warm solves at 1/d (d = 10 .. 1e4, and 0);
        the reference is a tight cold solve (tolerance 1e-10), scaled by linearity.
ve:     Maxwell annulus (G = eta = 1, dt 0.1), 10 steps at load 1 solved tight, then
        one warm step at 1/d at the default tolerance, against the same step solved tight.
datum:  rotated only; driven by a wall datum alone, cold, default vs tight."""
import sys, json
import numpy as np, sympy, underworld3 as uw

print("uw3:", uw.__file__, flush=True)
ROUTE, CASE = sys.argv[1], sys.argv[2]
CS = float(sys.argv[3]) if len(sys.argv) > 3 else 0.1
DROPS = [10.0, 100.0, 1e3, 1e4, np.inf]
_K = [0]


def build(mesh, ve=False, datum=None):
    _K[0] += 1
    k = _K[0]
    x, y = mesh.X
    v = uw.discretisation.MeshVariable(f"V{k}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{k}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    if ve:
        st.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
        st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
        st.constitutive_model.Parameters.shear_modulus = 1.0
        st.constitutive_model.Parameters.dt_elastic = 0.1
    else:
        st.constitutive_model = uw.constitutive_models.ViscousFlowModel
        st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
    st.petsc_use_pressure_nullspace = True
    r = sympy.sqrt(x**2 + y**2)
    th = sympy.atan2(y, x)
    A = uw.function.expression(rf"A_{{{k}}}", sympy.Float(1.0), "load amplitude")
    st.bodyforce = A * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * th) + \
        A * 0.3 * sympy.Matrix([-y / r, x / r]) * sympy.sin(3 * th)
    if datum is not None:
        A.sym = sympy.Float(0.0)
    st.add_dirichlet_bc((0.0, 0.0), "Lower")
    if ROUTE == "rotated":
        st.add_rotated_freeslip_bc(0.0 if datum is None else datum * sympy.cos(2 * th), "Upper")
    else:
        st.add_dirichlet_bc((0.0, 0.0), "Upper")
    return st, v, p, A


def arr(v, p):
    u = np.asarray(v.array).ravel().copy()
    q = np.asarray(p.array).ravel().copy()
    return u, q - q.mean()


def rel(a, b):
    return float(np.linalg.norm(a - b) / np.linalg.norm(b))


def emit(**kw):
    print(json.dumps(kw), flush=True)


def report(st):
    if ROUTE == "rotated":
        i = st._rotated_freeslip_info
        return dict(conv=bool(i["converged"]), its=int(i["nonlinear_iterations"]),
                    ref=float(i["ref"] or 0), rnorm=float(i["rnorm"]))
    c = getattr(st, "_convergence_reference", {}) or {}
    return dict(conv=bool(st.snes.getConvergedReason() > 0), its=int(st.snes.getIterationNumber()),
                F_x0=c.get("F_x0"), F_0=c.get("F_0"), target=c.get("target"))


mesh = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=CS)

if CASE == "linear":
    sr, vr, pr, Ar = build(mesh)
    sr.tolerance = 1e-10
    sr.solve()
    ur, qr = arr(vr, pr)                                 # tight answer at load 1
    st, v, p, A = build(mesh)
    st.solve()
    u1, q1 = arr(v, p)
    emit(route=ROUTE, case=CASE, d=1.0, err_u=rel(u1, ur), err_p=rel(q1, qr), **report(st))
    U0, P0 = np.asarray(v.array).copy(), np.asarray(p.array).copy()
    for d in DROPS:
        v.array[...] = U0
        p.array[...] = P0
        A.sym = sympy.Float(0.0 if np.isinf(d) else 1.0 / d)
        st.solve(zero_init_guess=False)
        u, q = arr(v, p)
        if np.isinf(d):   # exact answer is zero: the leftover, relative to the old field
            emit(route=ROUTE, case=CASE, d="zero", err_u=float(np.linalg.norm(u) / np.linalg.norm(u1)),
                 err_p=float(np.linalg.norm(q) / np.linalg.norm(q1)), **report(st))
        else:
            emit(route=ROUTE, case=CASE, d=d, err_u=rel(u * d, ur), err_p=rel(q * d, qr), **report(st))

elif CASE == "ve":
    def run(d, drop_tol):
        st, v, p, A = build(mesh, ve=True)
        for k in range(11):
            if k == 10:
                A.sym = sympy.Float(0.0 if np.isinf(d) else 1.0 / d)
                st.tolerance = drop_tol
            else:
                st.tolerance = 1e-10
            st.solve(timestep=0.1, zero_init_guess=(k == 0))
        u, q = arr(v, p)
        return u, q, report(st)
    for d in DROPS:
        ur, qr, rr = run(d, 1e-10)
        u, q, r = run(d, 1e-4)
        emit(route=ROUTE, case=CASE, d=("zero" if np.isinf(d) else d), err_u=rel(u, ur), err_p=rel(q, qr),
             unorm=float(np.linalg.norm(ur)), ref_run=rr, **r)

elif CASE == "datum":
    sr, vr, pr, _ = build(mesh, datum=0.1)
    sr.tolerance = 1e-10
    sr.solve()
    st, v, p, _ = build(mesh, datum=0.1)
    st.solve()
    u, q = arr(v, p)
    ur, qr = arr(vr, pr)
    emit(route=ROUTE, case=CASE, cs=CS, err_u=rel(u, ur), err_p=rel(q, qr), **report(st))
    # the same velocity size driven by a body force, for comparison
    sb, vb, pb, Ab = build(mesh)
    sb.tolerance = 1e-10
    sb.solve()
    s2, v2, p2, A2 = build(mesh)
    s2.solve()
    u2, q2 = arr(v2, p2)
    ub, qb = arr(vb, pb)
    emit(route=ROUTE, case="bodyforce-same-mesh", cs=CS, err_u=rel(u2, ub), err_p=rel(q2, qb), **report(s2))
