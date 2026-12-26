"""#1448 lumped head: hide a velocity gradient in the viscosity where the skip check
might not look. For every variant: the skip reason, the estimate, and whether the
estimate created any mesh variable, solver or PETSc option, or raised.
usage: p1448c.py [variant ...]   (default all)"""
import sys, gc, json, warnings
import numpy as np, sympy
import underworld3 as uw
from petsc4py import PETSc
from underworld3.utilities import pressure_error as PE

print("uw3:", uw.__file__, flush=True)
m = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.1, qdegree=3)
x, y = m.X
_K = [0]


def counts():
    gc.collect()
    mv = sv = 0
    from underworld3.cython.generic_solvers import SolverBaseClass
    for o in gc.get_objects():
        try:
            t = type(o)
            if "MeshVariable" in t.__name__ and not isinstance(o, type):
                mv += 1
            elif isinstance(o, SolverBaseClass):
                sv += 1
        except Exception:
            pass
    return dict(meshvars=mv, solvers=sv, mesh_vars=len(m.vars), options=len(PETSc.Options().getAll()))


INSIDE = {}
_orig = PE.report_pressure_error


def wrapped(solver):
    before = counts()
    try:
        _orig(solver)
        INSIDE["raised"] = None
    except Exception as exc:
        INSIDE["raised"] = f"{type(exc).__name__}: {exc}"[:160]
        raise
    finally:
        after = counts()
        INSIDE["delta"] = {k: after[k] - before[k] for k in before if after[k] != before[k]}


PE.report_pressure_error = wrapped


def mk(tag=None):
    _K[0] += 1
    k = _K[0]
    v = uw.discretisation.MeshVariable(f"V{k}", m, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{k}", m, 1, degree=1)
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
    for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
        st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = True
    st.petsc_options["snes_max_it"] = 4
    return st, v, p


def e2(st):
    e = st.strainrate
    return sum(e[i, j] ** 2 for i in range(2) for j in range(2)) / 2


def powerlaw(st):
    return (e2(st) + 1e-4) ** sympy.Rational(-1, 3)


def set_eta(st, eta):
    st.constitutive_model.Parameters.shear_viscosity_0 = eta


V = {}


def variant(name, expect):
    def deco(f):
        V[name] = (f, expect)
        return f
    return deco


@variant("powerlaw", "skip")
def _(st, v, p): set_eta(st, powerlaw(st))


@variant("piecewise", "skip")
def _(st, v, p): set_eta(st, sympy.Piecewise((powerlaw(st), x > 0.5), (1.0, True)))


@variant("piecewise-condition-only", "skip")
def _(st, v, p): set_eta(st, sympy.Piecewise((1e3, e2(st) > 1.0), (1.0, True)))


@variant("min", "skip")
def _(st, v, p): set_eta(st, sympy.Min(1e3, powerlaw(st)))


@variant("user-expression", "skip")
def _(st, v, p): set_eta(st, uw.function.expression(r"\eta_{u}", powerlaw(st), "user"))


@variant("nested-expression", "skip")
def _(st, v, p):
    inner = uw.function.expression(r"\dot\varepsilon_{u}", e2(st), "inner")
    set_eta(st, uw.function.expression(r"\eta_{n}", (inner + 1e-4) ** sympy.Rational(-1, 3), "outer"))


@variant("expression-changed-after-first-solve", "skip on 2nd")
def _(st, v, p):
    ex = uw.function.expression(r"\eta_{c}", sympy.Float(1.0), "changes")
    set_eta(st, ex)
    st._h7_change = lambda: set_eta(st, uw.function.expression(r"\eta_{c2}", powerlaw(st), "changed"))


@variant("UWDerivativeExpression", "skip")
def _(st, v, p):
    from underworld3.function.expressions import UWDerivativeExpression
    d = UWDerivativeExpression(v.sym[0], y)
    set_eta(st, 1.0 + d ** 2)


@variant("sympy-Derivative-unevaluated", "skip")
def _(st, v, p): set_eta(st, 1.0 + sympy.Derivative(v.sym[0], y, evaluate=False) ** 2)


@variant("jacobian-explicit", "skip")
def _(st, v, p):
    J = v.sym.jacobian(m.X)
    set_eta(st, 1.0 + J[0, 1] ** 2)


@variant("temperature-gradient", "skip (conservative)")
def _(st, v, p):
    T = uw.discretisation.MeshVariable(f"T{_K[0]}", m, 1, degree=2)
    T.array[...] = np.asarray(T.coords)[:, 1].reshape(np.asarray(T.array).shape)
    set_eta(st, 1.0 + T.sym[0].diff(y) ** 2)


@variant("projected-strainrate-field", "estimate")
def _(st, v, p):
    E = uw.discretisation.MeshVariable(f"E{_K[0]}", m, 1, degree=1)
    proj = uw.systems.Projection(m, E)
    proj.uw_function = e2(st)
    st._h7_pre = proj
    set_eta(st, (E.sym[0] + 1e-4) ** sympy.Rational(-1, 3))


@variant("velocity-magnitude", "estimate")
def _(st, v, p): set_eta(st, 1.0 + 10 * (v.sym[0] ** 2 + v.sym[1] ** 2))


@variant("pressure-dependent", "estimate")
def _(st, v, p): set_eta(st, sympy.exp(-0.1 * p.sym[0]) * sympy.Piecewise((1e3, x > 0.5), (1.0, True)))


@variant("TI-eta0-powerlaw", "skip")
def _(st, v, p):
    st.constitutive_model = uw.constitutive_models.TransverseIsotropicFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = powerlaw(st)
    st.constitutive_model.Parameters.shear_viscosity_1 = 0.01
    st.constitutive_model.Parameters.director = sympy.Matrix([0, 1])


@variant("TI-eta1-powerlaw", "skip?")
def _(st, v, p):
    st.constitutive_model = uw.constitutive_models.TransverseIsotropicFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
    st.constitutive_model.Parameters.shear_viscosity_1 = powerlaw(st)
    st.constitutive_model.Parameters.director = sympy.Matrix([0, 1])


@variant("TI-VEP-fault-yield", "skip?")
def _(st, v, p):
    cm = uw.constitutive_models.TransverseIsotropicVEPFlowModel(st.Unknowns, order=1)
    cm.Parameters.shear_viscosity_0 = 1.0
    cm.Parameters.shear_viscosity_1 = 1.0
    cm.Parameters.shear_modulus = 1.0e6
    cm.Parameters.dt_elastic = 1.0
    cm.Parameters.director = sympy.Matrix([0, 1])
    cm.Parameters.yield_stress = 0.01
    st.constitutive_model = cm
    st._h7_ve = True


@variant("viscoplastic-p-and-edot", "skip")
def _(st, v, p):
    st.constitutive_model = uw.constitutive_models.ViscoPlasticFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
    st.constitutive_model.Parameters.yield_stress = 0.05 + 0.5 * p.sym[0]
    st.constitutive_model.Parameters.yield_stress_min = 0.01


@variant("VEP-yield", "skip")
def _(st, v, p):
    cm = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
    cm.Parameters.shear_viscosity_0 = 1.0
    cm.Parameters.shear_modulus = 1.0
    cm.Parameters.dt_elastic = 0.1
    cm.Parameters.yield_stress = 0.01
    st.constitutive_model = cm
    st._h7_ve = True


@variant("VEP-no-yield", "estimate")
def _(st, v, p):
    cm = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
    cm.Parameters.shear_viscosity_0 = sympy.Piecewise((1e3, x > 0.5), (1.0, True))
    cm.Parameters.shear_modulus = 1.0
    cm.Parameters.dt_elastic = 0.1
    st.constitutive_model = cm
    st._h7_ve = True


@variant("multimaterial-one-powerlaw", "skip")
def _(st, v, p):
    sw = uw.swarm.Swarm(m)
    mat = uw.swarm.IndexSwarmVariable(f"mat{_K[0]}", sw, indices=2, proxy_degree=1)
    sw.populate(fill_param=2)
    X = np.asarray(sw._particle_coordinates.data)
    mat.data[:, 0] = (X[:, 0] > 0.5).astype(int)
    a = uw.constitutive_models.ViscousFlowModel(st.Unknowns); a.Parameters.shear_viscosity_0 = powerlaw(st)
    b = uw.constitutive_models.ViscousFlowModel(st.Unknowns); b.Parameters.shear_viscosity_0 = 1e3
    st.constitutive_model = uw.MultiMaterialConstitutiveModel(st.Unknowns, mat, [a, b])


@variant("swarm-variable-viscosity", "estimate")
def _(st, v, p):
    sw = uw.swarm.Swarm(m)
    eta = uw.swarm.SwarmVariable(f"eta{_K[0]}", sw, 1, proxy_degree=1)
    sw.populate(fill_param=2)
    X = np.asarray(sw._particle_coordinates.data)
    eta.data[:, 0] = np.where(X[:, 0] > 0.5, 1e3, 1.0)
    st._h7_sw = (sw, eta)
    set_eta(st, eta.sym[0])


@variant("undefined-function", "estimate fails, said once")
def _(st, v, p): set_eta(st, 1.0 + sympy.Function("f_h7")(x) ** 2)


@variant("matrix-1x1", "?")
def _(st, v, p): set_eta(st, sympy.Matrix([[powerlaw(st)]])[0, 0] * 1)


names = sys.argv[1:] or list(V)
for name in names:
    f, expect = V[name]
    row = dict(variant=name, expect=expect)
    try:
        st, v, p = mk()
        f(st, v, p)
    except Exception as exc:
        row["setup"] = f"failed {type(exc).__name__}: {exc}"[:200]
        print("ROW", json.dumps(row), flush=True)
        continue
    for k in (1, 2):
        if k == 2 and hasattr(st, "_h7_change"):
            st._h7_change()
        if hasattr(st, "_h7_pre"):
            st._h7_pre.solve()
        INSIDE.clear()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                if getattr(st, "_h7_ve", False):
                    st.solve(zero_init_guess=(k == 1), timestep=0.1)
                else:
                    st.solve(zero_init_guess=(k == 1))
                esc = None
            except Exception as exc:
                esc = f"{type(exc).__name__}: {exc}"[:200]
        rep = getattr(st.solve_report, "pressure_error", None) if st.solve_report is not None else None
        row[f"solve{k}"] = dict(escaped=esc, skipped=st.pressure_error_skipped, est=st.pressure_error_estimate,
                                inside_delta=INSIDE.get("delta"), inside_raised=INSIDE.get("raised"),
                                report=rep is not None and rep.get("skipped") == st.pressure_error_skipped,
                                pe_warn=[str(w.message)[:120] for w in caught
                                         if "pressure" in str(w.message) and "estimate" in str(w.message)])
    print("ROW", json.dumps(row, default=str), flush=True)
