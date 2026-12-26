"""#1448 review: the pressure-error check must change nothing. Run each case with the
check on (the default) and off, in separate processes; compare the printed digests.
usage: p1448.py <case> <on|off> <transcript dir>"""
import sys, os, gc, json, hashlib, resource, warnings, weakref
import numpy as np, sympy
import underworld3 as uw
from petsc4py import PETSc

print("uw3:", uw.__file__, flush=True)
CASE, MODE, TDIR = sys.argv[1], sys.argv[2], sys.argv[3]
ON = MODE == "on"
model = uw.get_default_model()
model.transcript_file = os.path.join(TDIR, f"{CASE}_{MODE}.jsonl")
OUT = []
WARN = []


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(np.asarray(a)).tobytes()).hexdigest()[:16]


def S(st):
    if not ON:
        st.check_pressure_error = False
    return st


def rep(st):
    r = st.solve_report
    if r is not None and hasattr(r, "__dataclass_fields__"):
        import dataclasses
        r = {f: getattr(r, f) for f in r.__dataclass_fields__ if f != "pressure_error"}
    try:
        r = json.loads(json.dumps(r, default=str))
    except Exception:
        r = str(r)
    return sha(json.dumps(r, sort_keys=True).encode()) if r is not None else None


def solve(st, tag, **kw):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with model.step(kw.get("timestep", 0.01), label=tag):
            st.solve(**kw)
    WARN.extend(str(w.message)[:90] for w in caught if "pressure error" in str(w.message))
    row = dict(tag=tag, u=sha(st.u.array), p=sha(st.p.array),
               its=int(st.snes.getIterationNumber()), lin=int(st.snes.getLinearSolveIterations()),
               reason=int(st.snes.getConvergedReason()), report=rep(st),
               name=st.name, est=getattr(st, "pressure_error_estimate", None))
    if getattr(st, "_rotated_freeslip_info", None):
        i = st._rotated_freeslip_info
        row.update(rot_its=i.get("nonlinear_iterations"), rot_ksp=str(i.get("ksp_its")),
                   rot_rnorm=float(i.get("rnorm") or 0))
    OUT.append(row)


def box(refinement=1, regular=False, cell=0.1):
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=cell, refinement=refinement, qdegree=3,
                                             regular=regular)


def stokes(mesh, tag, eta=None, walls="free", ve=False, nullspace=True):
    x, y = mesh.X
    v = uw.discretisation.MeshVariable(f"V{tag}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{tag}", mesh, 1, degree=1)
    if ve:
        st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
        cm = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
        cm.Parameters.shear_viscosity_0 = eta if eta is not None else 1.0
        cm.Parameters.shear_modulus = 1.0
        cm.Parameters.dt_elastic = 0.1
        st.constitutive_model = cm
    else:
        st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
        st.constitutive_model = uw.constitutive_models.ViscousFlowModel
        st.constitutive_model.Parameters.shear_viscosity_0 = (
            eta if eta is not None else sympy.Piecewise((1e3, x > 0.5), (1.0, True)))
    st._h7_L = uw.function.expression(rf"L_{{{tag}}}", sympy.Float(1.0), "load")
    st.bodyforce = st._h7_L * sympy.Matrix([[0, -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
    if walls == "rotated":
        for w in ("Left", "Right", "Bottom", "Top"):
            st.add_rotated_freeslip_bc(0, w)
    else:
        for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)),
                     ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
            st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = nullspace
    return S(st)


def poisson(mesh, tag):
    T = uw.discretisation.MeshVariable(f"T{tag}", mesh, 1, degree=2)
    ps = uw.systems.Poisson(mesh, u_Field=T)
    ps.constitutive_model = uw.constitutive_models.DiffusionModel
    ps.constitutive_model.Parameters.diffusivity = 1.0
    x, y = mesh.X
    ps.f = x * y
    for w in ("Bottom", "Top"):
        ps.add_dirichlet_bc(0.0, w)
    return ps, T


def psolve(ps, T, tag):
    with model.step(0.01, label=tag):
        ps.solve()
    OUT.append(dict(tag=tag, T=sha(T.array), its=int(ps.snes.getIterationNumber()),
                    lin=int(ps.snes.getLinearSolveIterations()), name=ps.name, report=rep(ps)))


x0 = None
if CASE in ("snap", "snapw", "snapr"):  # in-memory round trip; disk written in one mode, read in the other
    from underworld3 import checkpoint as ck
    m = box(); st = stokes(m, "sn", ve=True)
    if CASE == "snapr":
        other = "off" if ON else "on"
        for k in range(2):                # the same variables as the writer (VE evaluation work variables)
            solve(st, f"pre{k}", timestep=0.05, zero_init_guess=(k == 0))
        st._h7_L.sym = sympy.Float(3.0)   # a different state, so the read must restore it
        solve(st, "pre-other", timestep=0.05)
        st._h7_L.sym = sympy.Float(1.0)
        ck.read_snapshot(model, os.path.join(TDIR, f"snap_{other}.h5"))
        OUT.append(dict(tag="read", u=sha(st.u.array), p=sha(st.p.array)))
        for k in range(2):
            solve(st, f"after-read{k}", timestep=0.05)
    else:
        for k in range(2):
            solve(st, f"step{k}", timestep=0.05, zero_init_guess=(k == 0))
        if CASE == "snapw":
            ck.write_snapshot(model, os.path.join(TDIR, f"snap_{MODE}.h5"))
        snap = ck.snapshot(model)
        ex = getattr(snap, "expressions", None)
        OUT.append(dict(tag="snapshot", solvers=sorted(snap.solver_states),
                        attrs=sorted(k for k in vars(snap) if not k.startswith("_")),
                        n_expr=len(ex) if ex is not None else None,
                        keys=sha(json.dumps(sorted(map(str, ex))).encode()) if ex is not None else None))
        solve(st, "step2", timestep=0.05)
        u2 = sha(st.u.array)
        ck.restore(model, snap)
        OUT.append(dict(tag="restored", u=sha(st.u.array), p=sha(st.p.array)))
        solve(st, "step2-again", timestep=0.05)
        OUT.append(dict(tag="repeat", same_as_first_step2=OUT[-1]["u"] == u2))
elif CASE == "difficulty":               # a bounded probe: is the estimate made, does its report go stale?
    m = box(); st = stokes(m, "dif")
    solve(st, "cold", zero_init_guess=True)
    r = st.estimate_difficulty(1, warm=False) if hasattr(st, "estimate_difficulty") else None
    OUT.append(dict(tag="probe", returned_is_current=r is st.solve_report,
                    returned_pe=str(getattr(r, "pressure_error", "n/a"))[:120],
                    current_pe=str(getattr(st.solve_report, "pressure_error", "n/a"))[:120],
                    hist_last_is_current=(list(st.solve_history)[-1] is st.solve_report) if st.solve_history else None))
    solve(st, "after-probe")
elif CASE == "linear":
    m = box(); st = stokes(m, "a")
    solve(st, "cold", zero_init_guess=True)
    solve(st, "warm-same")
    st._h7_L.sym = sympy.Float(0.5)
    solve(st, "warm-halved")
    st.tolerance = 1e-7
    solve(st, "warm-tight")
elif CASE == "nonlinear":
    m = box(); x, y = m.X
    st = stokes(m, "n", eta=1.0)
    e = st.strainrate
    e2 = sum(e[i, j] ** 2 for i in range(2) for j in range(2)) / 2
    st.constitutive_model.Parameters.shear_viscosity_0 = (e2 + 1e-4) ** sympy.Rational(-1, 3)
    solve(st, "cold", zero_init_guess=True)
    st._h7_L.sym = sympy.Float(0.1)
    solve(st, "warm-drop")
    solve(st, "warm-again")
elif CASE == "ve":
    m = box(); st = stokes(m, "ve", ve=True)
    for k in range(5):
        solve(st, f"step{k}", timestep=0.05, zero_init_guess=(k == 0))
elif CASE == "rotated":
    m = uw.meshing.Annulus(radiusOuter=1.0, radiusInner=0.5, cellSize=0.1, qdegree=3)
    x, y = m.X
    r = sympy.sqrt(x**2 + y**2)
    v = uw.discretisation.MeshVariable("Vr", m, 2, degree=2)
    p = uw.discretisation.MeshVariable("Pr", m, 1, degree=1)
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1e2, r > 0.75), (1.0, True))
    L = uw.function.expression(r"L_{rot}", sympy.Float(1.0), "load")
    st.bodyforce = L * sympy.Matrix([x / r, y / r]) * sympy.cos(2 * sympy.atan2(y, x))
    st.add_dirichlet_bc((0.0, 0.0), "Lower")
    st.add_rotated_freeslip_bc(0.0, "Upper")
    st.petsc_use_pressure_nullspace = True
    S(st)
    solve(st, "cold", zero_init_guess=True)
    solve(st, "warm")
    L.sym = sympy.Float(0.01)
    solve(st, "warm-drop")
elif CASE == "adjoint":
    m = box(); st = stokes(m, "adj")
    st.tolerance = 1e-8
    solve(st, "solve", zero_init_guess=True)
    dual = uw.discretisation.MeshVariable("dual", m, 2, degree=2)
    X = np.asarray(dual.coords)
    dual.array[...] = np.stack([np.sin(3 * X[:, 0]), np.cos(2 * X[:, 1])], 1).reshape(np.asarray(dual.array).shape)
    mu = uw.discretisation.MeshVariable("mu", m, 2, degree=2)
    lam = uw.discretisation.MeshVariable("lam", m, 1, degree=1)
    g, reason = st.adjoint_solve((dual, None), target=(mu, lam))
    OUT.append(dict(tag="adjoint", g=sha(g), mu=sha(mu.array), lam=sha(lam.array), reason=int(reason)))
    solve(st, "after-adjoint")
elif CASE == "two":                       # two solvers on one mesh; a variable and solvers made after
    m = box(); st = stokes(m, "t1")
    ps, T = poisson(m, "t1")
    psolve(ps, T, "poisson-before")
    solve(st, "stokes1")
    psolve(ps, T, "poisson-after")
    extra = uw.discretisation.MeshVariable("extra", m, 1, degree=1)
    extra.array[...] = 1.0
    st2 = stokes(m, "t2")
    solve(st2, "stokes2-made-after")
    ps2, T2 = poisson(m, "t2")
    psolve(ps2, T2, "poisson2-made-after")
    solve(st, "stokes1-again")
    OUT.append(dict(tag="names", vars=sorted(m.vars.keys()), n_vars=len(m.vars),
                    counter=uw.utilities._api_tools.uw_object._obj_count if hasattr(uw.utilities, "_api_tools") else None))
elif CASE == "levels":                    # refinement 2: multigrid levels on the mesh
    m = box(refinement=2, cell=0.2); st = stokes(m, "mg")
    solve(st, "cold", zero_init_guess=True)
    solve(st, "warm")
    ps, T = poisson(m, "mg")
    ps.petsc_options["pc_type"] = "mg"
    psolve(ps, T, "poisson-mg")
    OUT.append(dict(tag="levels", n=len(m.dm_hierarchy)))
elif CASE == "deform":
    m = box(); st = stokes(m, "d")
    solve(st, "before", zero_init_guess=True)
    c = np.asarray(m.X.coords).copy()
    c[:, 1] = c[:, 1] * (1.0 + 0.1 * np.sin(np.pi * c[:, 0]) * c[:, 1])
    m.deform(c)
    solve(st, "after-deform")
    solve(st, "after-deform-cold", zero_init_guess=True)
elif CASE == "deform2":                  # do the held mass matrices follow the geometry?
    m = box(); st = stokes(m, "d2")
    solve(st, "before", zero_init_guess=True)
    c = np.asarray(m.X.coords).copy()
    c[:, 1] = c[:, 1] * (1.0 + 0.3 * np.sin(np.pi * c[:, 0]) * c[:, 1])
    m.deform(c)
    solve(st, "old-solver-cold-after", zero_init_guess=True)
    st2 = stokes(m, "d2b")
    solve(st2, "new-solver-cold-after", zero_init_guess=True)
    OUT.append(dict(tag="compare", same_u=OUT[-1]["u"] == OUT[-2]["u"], same_p=OUT[-1]["p"] == OUT[-2]["p"],
                    est_old=OUT[-2]["est"], est_new=OUT[-1]["est"]))
elif CASE == "adapt":
    m = box(refinement=1, cell=0.2); st = stokes(m, "ad")
    solve(st, "parent", zero_init_guess=True)
    child = m.adapt(lambda c: np.where(np.abs(np.asarray(c)[:, 0] - 0.5) < 0.1, 16.0 ** 2, 1.0), max_levels=1)
    st2 = stokes(child, "adc")
    solve(st2, "child", zero_init_guess=True)
    solve(st, "parent-again")
elif CASE == "delete":
    m = box(); st = stokes(m, "del1")
    solve(st, "first", zero_init_guess=True)
    ref = weakref.ref(st)
    try:
        mass = weakref.ref(st._pressure_error_mass) if getattr(st, "_pressure_error_mass", None) else None
    except TypeError:                     # a tuple at the lumped head: held by the solver only
        mass = None
    del st; gc.collect()
    OUT.append(dict(tag="deleted", solver_alive=ref() is not None,
                    mass_alive=(mass() is not None) if mass else None, n_vars=len(m.vars)))
    st2 = stokes(m, "del2")
    solve(st2, "second", zero_init_guess=True)
elif CASE == "many":                      # options and memory over many solves
    m = box(); st = stokes(m, "many")
    solve(st, "first", zero_init_guess=True)
    o0, r0 = len(PETSc.Options().getAll()), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    for k in range(60):
        st._h7_L.sym = sympy.Float(1.0 + 0.01 * k)
        st.solve()
    solve(st, "last")
    OUT.append(dict(tag="growth", options_added=len(PETSc.Options().getAll()) - o0,
                    rss_kb_added=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - r0,
                    n_vars=len(m.vars), n_options=len(PETSc.Options().getAll())))

path = os.path.join(TDIR, f"{CASE}_{MODE}.jsonl")
def describe(step):
    if isinstance(step, dict):
        return {k: str(step.get(k))[:60] for k in sorted(step) if k not in ("time", "timestamp", "wall", "elapsed", "started", "ended", "t0", "t1", "duration")}
    return str(getattr(step, "kind", type(step).__name__))[:60]
mem = model.transcript
try:
    mem_steps = list(mem.steps if hasattr(mem, "steps") else mem)
except Exception as exc:
    mem_steps = [f"unreadable {exc}"]
def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()
                if not any(t in str(k).lower() for t in ("time", "wall", "elapsed", "second", "duration", "clock"))}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float):
        return float(f"{o:.6e}")
    return o if isinstance(o, (int, str, bool, type(None))) else str(o)
def step_desc(s):
    ev = _clean(getattr(s, "events", None))
    txt = json.dumps(dict(label=getattr(s, "label", None), events=ev), sort_keys=True, default=str)
    parts = sorted({e.get("part") for e in (ev or []) if isinstance(e, dict)}, key=str)
    nowarn = [e for e in (ev or []) if not (isinstance(e, dict) and e.get("kind") == "warning")]
    txt2 = json.dumps(dict(label=getattr(s, "label", None), events=nowarn), sort_keys=True, default=str)
    return dict(label=getattr(s, "label", None), n_events=len(ev or []), parts=parts, sha=sha(txt.encode()),
                sha_without_warnings=sha(txt2.encode()))
kinds = [step_desc(s) for s in mem_steps]
file_lines = open(path).read().count("\n") if os.path.exists(path) else None
for row in OUT:
    print("ROW", json.dumps(row, default=str), flush=True)
print("EVENTS", json.dumps([_clean(getattr(st_, "events", None)) for st_ in mem_steps][:1], default=str)[:1500], flush=True)
print("TRANSCRIPT", json.dumps(dict(n=len(kinds), kinds=kinds, file_lines=file_lines), default=str), flush=True)
print("WARNINGS", json.dumps(WARN), flush=True)
print("PETSC_OPTIONS", len(PETSc.Options().getAll()), flush=True)
