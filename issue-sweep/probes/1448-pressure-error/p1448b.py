"""#1448 at fb620b8d: the hidden projections' numbering, register/key and the solver's
pressure. usage: p1448b.py <case> <on|off>"""
import sys, gc, json, hashlib, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.utilities import pressure_error as PE
from underworld3.utilities._api_tools import uw_object

print("uw3:", uw.__file__, flush=True)
CASE, MODE = sys.argv[1], sys.argv[2]
ON = MODE == "on"
warnings.simplefilter("ignore")


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(np.asarray(a)).tobytes()).hexdigest()[:16]


def box(cell=0.1, refinement=1, quad=False):
    if quad:
        return uw.meshing.StructuredQuadBox(elementRes=(16, 16), minCoords=(0., 0.), maxCoords=(1., 1.), qdegree=3)
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=cell,
                                             refinement=refinement, qdegree=3)


def stokes(m, tag, contrast=1e3, disc=False):
    x, y = m.X
    v = uw.discretisation.MeshVariable(f"V{tag}", m, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{tag}", m, 1, degree=1, continuous=not disc)
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((contrast, x > 0.5), (1.0, True))
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
    for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
        st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = True
    st.check_pressure_error = ON
    return st


def prefixes(st):
    out = []
    mass = getattr(st, "_pressure_error_mass", None)
    if mass:
        for pr in (mass.plain, mass.viscous):
            out.append((pr.name, pr.instance_number, pr.snes.getOptionsPrefix() if pr.snes else None))
    return out


def pstate(p):
    """What the estimate must not touch on the solver's pressure."""
    d = {}
    for obj, tag in ((p, "var"), (getattr(p, "_base_var", None), "base")):
        if obj is None:
            continue
        for k, val in sorted(vars(obj).items()):
            if isinstance(val, (bool, int, float, str, type(None))):
                d[f"{tag}.{k}"] = val
            elif hasattr(val, "handle"):          # PETSc objects: identity
                d[f"{tag}.{k}"] = f"petsc:{id(val)}"
    d["array"] = sha(p.array)
    return d


R = {}
if CASE == "numbering":          # names of every user object made after the solves
    m = box()
    sts = []
    for k in range(4):
        st = stokes(m, f"n{k}")
        st.solve(zero_init_guess=True)
        st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1e2 * (k + 1), m.X[0] > 0.4), (1.0, True))
        st.solve()                                   # viscosity changes form: the viscous projection rebuilds
        sts.append(st)
    c = np.asarray(m.X.coords).copy(); c[:, 1] *= 1.0 + 0.05 * np.sin(np.pi * c[:, 0])
    m.deform(c)
    for st in sts:
        st.solve()
    late = stokes(m, "late"); late.solve(zero_init_guess=True)
    T = uw.discretisation.MeshVariable("Tlate", m, 1, degree=1)
    e = uw.function.expression(r"e_{late}", 1.0, "late")
    R["user_names"] = [s.name for s in sts + [late]] + [T.instance_number, e.instance_number]
    R["counter"] = uw_object._obj_count
    allp = [x for s in sts + [late] for x in prefixes(s)]
    R["n_private"] = len(allp)
    R["private_unique_numbers"] = len({x[1] for x in allp}) == len(allp)
    R["private_unique_prefixes"] = len({x[2] for x in allp}) == len(allp)
    R["private_min"] = min([x[1] for x in allp], default=None)
    R["private_next"] = PE._PRIVATE_NUMBERS[0]
    allnames = [s.snes.getOptionsPrefix() for s in sts + [late]] + [x[2] for x in allp]
    R["all_prefixes_unique"] = len(set(allnames)) == len(allnames)
    R["register_has_private"] = any(v is pr for v in m._equation_systems_register._solvers.values()
                                    for s in sts for pr in (getattr(s._pressure_error_mass, "plain", None),
                                                            getattr(s._pressure_error_mass, "viscous", None))) if ON else None
elif CASE == "raise":            # building raises halfway, at the first estimate
    m = box()
    st = stokes(m, "r")
    orig = uw.systems.Projection.__init__
    calls = [0]

    def boom(self, *a, **k):
        calls[0] += 1
        orig(self, *a, **k)
        if calls[0] == 2:                            # the second (viscous) projection
            raise RuntimeError("h7 injected failure")
    uw.systems.Projection.__init__ = boom
    before = uw_object._obj_count
    try:
        st.solve(zero_init_guess=True)
        R["solve_raised"] = None
    except RuntimeError as exc:
        R["solve_raised"] = str(exc)[:60]
    uw.systems.Projection.__init__ = orig
    R["counter_restored"] = uw_object._obj_count - before
    R["u_after_failed"] = sha(st.u.array)
    R["mass_after"] = repr(st._pressure_error_mass)[:40]
    try:
        st.solve()
        R["next_solve"] = ("ok", st.pressure_error_estimate)
    except Exception as exc:
        R["next_solve"] = ("raised", str(exc)[:120])
    late = stokes(m, "rl"); R["late_name"] = late.name
elif CASE == "pstate":           # the solver's pressure before and after estimates
    m = box()
    st = stokes(m, "ps")
    st.check_pressure_error = False
    st.solve(zero_init_guess=True)
    a = pstate(st.p)
    PE.estimate_pressure_error(st)
    b = pstate(st.p)
    st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((50.0, m.X[1] > 0.5), (1.0, True))
    st.solve()
    a2 = pstate(st.p)
    PE.estimate_pressure_error(st)
    PE.estimate_pressure_error(st)
    b2 = pstate(st.p)
    R["changed_first"] = {k: (a.get(k), b.get(k)) for k in set(a) | set(b) if a.get(k) != b.get(k)}
    R["changed_after_rebuild"] = {k: (a2.get(k), b2.get(k)) for k in set(a2) | set(b2) if a2.get(k) != b2.get(k)}
    # and the next solve is the same as with no estimate in between
    st.solve(zero_init_guess=True); R["resolve"] = sha(st.p.array)
elif CASE == "key":              # does the estimate follow the mesh? old solver vs a fresh one
    m = box()
    st = stokes(m, "k1"); st.solve(zero_init_guess=True)
    out = []
    def fresh(tag):
        s = stokes(m, tag); s.solve(zero_init_guess=True); return s
    c = np.asarray(m.X.coords).copy(); c[:, 1] *= 1.0 + 0.2 * np.sin(np.pi * c[:, 0]) * c[:, 1]
    m.deform(c)
    st.solve(zero_init_guess=True); f = fresh("k2")
    out.append(("deform", st.pressure_error_estimate, f.pressure_error_estimate, sha(st.p.array) == sha(f.p.array)))
    extra = uw.discretisation.MeshVariable("extra", m, 1, degree=2); extra.array[...] = 1.0
    st.solve(zero_init_guess=True); f = fresh("k3")
    out.append(("new variable", st.pressure_error_estimate, f.pressure_error_estimate, sha(st.p.array) == sha(f.p.array)))
    m.deform(np.asarray(m.X.coords) * np.array([1.0, 1.0]))      # same coordinates: a no-op move
    st.solve(zero_init_guess=True)
    out.append(("same-coords deform", st.pressure_error_estimate, f.pressure_error_estimate, None))
    st2 = stokes(m, "k4"); st2.solve(zero_init_guess=True); st.solve(zero_init_guess=True)
    out.append(("two solvers", st.pressure_error_estimate, st2.pressure_error_estimate, None))
    try:
        mc = box(cell=0.2, refinement=1); sc = stokes(mc, "kc"); sc.solve(zero_init_guess=True)
        child = mc.adapt(lambda c: np.where(np.abs(np.asarray(c)[:, 0] - 0.5) < 0.1, 16.0 ** 2, 1.0), max_levels=1)
        s1 = stokes(child, "kc1"); s1.solve(zero_init_guess=True)
        s2 = stokes(child, "kc2"); s2.check_pressure_error = ON; s2.solve(zero_init_guess=True)
        out.append(("adapt child", s1.pressure_error_estimate, s2.pressure_error_estimate, None))
        sc.solve(zero_init_guess=True); sf = stokes(mc, "kc3"); sf.solve(zero_init_guess=True)
        out.append(("adapt parent again", sc.pressure_error_estimate, sf.pressure_error_estimate, None))
    except Exception as exc:
        out.append(("adapt", f"raised {exc}"[:120], None, None))
    try:
        m.remesh()
        out.append(("remesh", "ran", None, None))
    except Exception as exc:
        out.append(("remesh", f"unavailable: {str(exc)[:80]}", None, None))
    R["key"] = out
print("RESULT", json.dumps(R, default=str), flush=True)
